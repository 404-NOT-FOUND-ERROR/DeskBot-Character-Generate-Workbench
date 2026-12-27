"""Reconstruct clean bands of paint on a verified mesh from the admitted orthos.
Only quantities used: swatch populations, projected distances, visible mesh, adjacency.
Do not emboss and do not feed the preview back into assembly or manufacture.
"""
import numpy as np, cv2
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from studio.common import read,dump,digest
from colorproof import samples,palette
from alignment import VIEWS,PPM,SIZE,Z0,X0,SEAM,screen_image,AXIS
from pigment import line_range,line
from interface import ease
from studio.turn_edges import register

def flat_swatches(source):
    centers,stops=palette(source)
    sw=np.uint8([list(bytes.fromhex(t[1:])) for t in stops])
    hsv=cv2.cvtColor(sw[None],cv2.COLOR_RGB2HSV)[0].astype(int)
    # Avoid counting highlights and shadow on the same clay as new materials.
    labels=np.arange(len(sw))
    for a in range(len(sw)):
        for b in range(a):
            h,s,v=abs(hsv[a]-hsv[b])
            if min(h,180-h)<=11 and s<49 and v<=(42 if max(hsv[a,1],hsv[b,1])>182 else 75):
                labels[labels==labels[b]]=labels[a]
    paints={}
    for i in sorted(set(labels)):
        part=sw[labels==i]
        bright=part[part.max(1).argmax()]
        c=np.rint(.66*bright+.34*part.mean(0)).clip(0,255).astype('u1')
        paints[int(i)]='#'+bytes(c).hex().upper()
    return centers,labels,paints

def clean(m):
    a=m.astype('uint8')
    a=cv2.morphologyEx(a,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5)))
    a=cv2.morphologyEx(a,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(7,7)))
    _,l,s,_=cv2.connectedComponentsWithStats(a)
    return (np.r_[False,s[1:,4]>=PPM**2*5])[l]

def sdf(m):
    a=cv2.distanceTransform(m.astype('u1'),2,5)-cv2.distanceTransform((~m).astype('u1'),2,5)
    return cv2.GaussianBlur(a,(0,0),PPM*.74)/PPM

def filter_edges(mesh):
    i,j=mesh.edges_unique.T
    xyz=mesh.vertices
    d=np.linalg.norm(xyz[i]-xyz[j],axis=1)
    w=1./(.24+d)
    m=coo_matrix((w,(i,j)),shape=(len(xyz),len(xyz))).tocsr()
    m+=m.T
    W=np.asarray(m.sum(1))[:,0]
    weights=np.bincount(mesh.faces.ravel(),np.repeat(mesh.area_faces/3,3),minlength=len(xyz))
    def scrub(f):
        f=np.clip(f,-5,5)
        for _ in range(7):f=.5*f+.5*((m@f)/np.maximum(W,1.e-6))
        idx=np.nonzero(f>0)[0]
        if len(idx):
            _,zones=connected_components(m[idx][:,idx],directed=False)
            w=np.bincount(zones,weights=weights[idx])
            f[idx[w[zones]<max(14.,min(38.,.08*w.max()))]]=-1.
        for _ in range(2):f=.5*f+.5*((m@f)/np.maximum(W,1.e-6))
        return f
    return scrub

def contrast_bands(source,flat,mask,group,k,inks):
    """Recover a dark, high-chroma accent hidden among contact shadows.

    Only apply this split if one dominant material has a dark swatch of the
    same hue and the front actually has a large, isolated central mark.
    For example, baked dough, orange fur and pale horns share the same hue.
    """
    hsv={i:cv2.cvtColor(np.frombuffer(bytes.fromhex(col[1:]),'u1').reshape(1,1,3),
                        cv2.COLOR_RGB2HSV)[0,0].astype(int) for i,col in inks.items()}
    main=max(inks,key=lambda i:np.count_nonzero((flat==i)&mask))
    h,s,v=hsv[main]
    for i,(a,b,c) in hsv.items():
        if not (s>112 and c<v-45 and b>s+28 and min(abs(h-a),180-abs(h-a))<6):continue
        y,x=np.nonzero(mask)
        cols=(np.arange(SIZE)-(x.min()+x.max())/2.)/(.5*np.ptp(x))
        zz=(y.max()-np.arange(SIZE)[:,None])/np.ptp(y)
        ih,iss,iv=cv2.split(cv2.cvtColor(source,cv2.COLOR_RGB2HSV))
        search=mask&(iss>s+14)&(iv>60)&(ih<=h)&(ih>=min(a,h)-5)
        top=group=='head'
        region=((abs(cols)<.36)&(zz>.805)) if top else ((abs(cols)<.566)&(zz>.245)&(zz<.71))
        zone=clean(search&region)
        if top:
            # A dark tuft is inseparable from the shadow, keep its relief.
            flat[flat==i]=main
        elif k=='front' and zone.sum()>mask.sum()*.018:
            zone=ndi.binary_fill_holes(ndi.binary_closing(zone,iterations=6))
            zone=ndi.gaussian_filter(zone.astype('f4'),3.8)>.39
            flat[flat==i]=main
            flat[zone&mask]=i
        elif k!='front':
            flat[flat==i]=main
    return flat

def separated_accent(source,surface,body_center,main_hex):
    """A dark stripe within a largely monochrome material can be merged by k-means.
    Keep it only when a coherent compact area has stronger chroma than its surrounds
    and projects onto a raised surface in the calibrated front view.
    """
    rgb,valid,_,z=source
    h,s,v=cv2.split(cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV).astype('i2'))
    main=np.frombuffer(bytes.fromhex(main_hex[1:]),'u1').reshape(1,1,3)
    hue,sat,lux=cv2.cvtColor(main,cv2.COLOR_RGB2HSV)[0,0].astype(int)
    if sat<100:return None
    region=valid&(z>body_center*.14)&(z<body_center*.82)
    foreground=region&(abs((h-hue+90)%180-90)<10)&(s>=sat+26)&(v>=112)
    foreground=ndi.binary_fill_holes(ndi.binary_closing(foreground,iterations=6))
    count,labels,stats,c=cv2.connectedComponentsWithStats(clean(foreground).astype('u1'))
    if count<=1:return None
    j=1+int(np.argmax(stats[1:,4]))
    seed=labels==j
    if not .13<seed.sum()/max(1,region.sum())<.55:return None
    if abs(c[j,0]-X0)>10*PPM:return None
    other=region&~ndi.binary_dilation(seed,iterations=6)
    if other.sum()<200 or np.median(s[seed])-np.median(s[other])<55:return None
    if np.nanmedian(surface[seed])<=np.nanmedian(surface[other])+1.:return None
    pigment=seed&(s>sat+36)&(v<lux-17)
    if np.count_nonzero(pigment)<80:return None
    accent=np.uint8(np.percentile(rgb[pigment],46,axis=0))
    zone=ndi.binary_fill_holes(ndi.binary_closing(seed,iterations=5))
    return '#'+bytes(accent).hex().upper(),zone,round(float(np.nanmedian(surface[seed])),2)

def directions(job,shell,folder,recover=False):
    q=read(job/'preflight.json')
    top=read(shell/'manifest.json')['bounds'][1][2]
    raw=dict(np.load(job/'masks.npz')); plates=dict(np.load(shell/'projection.npz'))
    source={k:samples(job,q['views'][k],raw,k) for k in VIEWS}
    centers,labels,inks=flat_swatches(source)
    extra=None
    if recover and 2<=len(inks)<=4:
        primary=labels[np.argmin(((source['front'][2][:,:,None,:]-centers[None,None,:,:])**2).sum(3),axis=2)]
        main=max(inks,key=lambda k:np.count_nonzero((primary==k)&source['front'][1]))
        extra=separated_accent(source['front'],plates['front_d'],q['views']['front']['neck_z_est_mm'],inks[main])
        if extra:
            # A third baked swatch may already exist in the palette but only
            # describe its two darkest contact shadows. Keep that swatch and
            # replace its fragmented assignments with the connected relief.
            def rgb(c):return np.frombuffer(bytes.fromhex(c[1:]),'u1').astype(float)
            dist,tag=min((np.linalg.norm(rgb(c)-rgb(extra[0])),i) for i,c in inks.items() if i!=main)
            if dist>44.:
                if len(inks)>2:extra=None
                else:tag=max(inks)+1
            if extra:inks[tag]=extra[0]
    wrap=None
    a={}
    for k,(img,valid,lab,z) in source.items():
        sep=q['views'][k]['neck_z_est_mm']
        classes=labels[np.argmin(((lab[:,:,None,:]-centers[None,None,:,:])**2).sum(3),axis=2)]
        for group,is_head in [('head',True),('body',False)]:
            mask=raw[k]&((z>sep) if is_head else (z<sep))
            current=plates[k]&((z>SEAM) if is_head else(z<SEAM))
            good=mask&valid&(abs(z-sep)>.8)
            if not good.any():raise ValueError('需要更明确的角色分色。')
            _,idx=ndi.distance_transform_edt(~good,return_indices=True)
            flat=contrast_bands(img,classes[tuple(idx)],mask,group,k,inks)
            if extra and group=='body':
                flat[flat==tag]=main
                if k=='front':flat[extra[1]&mask]=tag
            if extra and len(inks)==3 and k=='front' and group=='head':
                from studio.turn_swatches import scheme
                pale=next(i for i in inks if i not in (tag,main))
                wrap=scheme(clean((classes==pale)&valid),extra[1],plates['front_d'])
            rows={}
            for i in inks:
                zone=clean((flat==i)&mask)
                area=zone.sum()/PPM**2
                if area<9:continue
                # Extend colour a limited distance to the edge, to allow for the
                # difference in silhouette caused by an optical cut or a fillet.
                _,n=ndi.distance_transform_edt(~mask,return_indices=True)
                field=sdf(zone[tuple(n)])
                rows[i]=dict(area=area,field=field)
            a[group,k]=dict(tones=rows,neck=sep,actual=line_range(current),source=line_range(mask),
                registration=register(plates[k+'_d'],good,flat,is_head))
    groups={}
    for group in ['head','body']:
        size={i:sum(a[group,k]['tones'].get(i,{}).get('area',0.) for k in VIEWS) for i in inks}
        ranked=sorted(size,key=size.get,reverse=True)
        groups[group]=dict(primary=ranked[0],order=ranked[1:],est_area=size)
    rec=dict(palette=inks,groups=groups,policy='four_direction/3',roles={},note='对应单色件的自动涂装预演。非多色切片。')
    rec['camera_offsets_px']={g+'_'+k:tr['registration'] for (g,k),tr in a.items()}
    if extra:rec.update(policy='four_direction/4',restored_accent=dict(ink=extra[0],depth_mm=extra[2]))
    if wrap:rec.update(policy='matched_swatches/1',regions=wrap)
    crest=None
    if wrap and (job/'recipe.json').is_file() and read(job/'recipe.json').get('algorithm')=='crown-return/1':
        from studio.turn_crown_color import landmarks
        bright={}
        for name,(_,valid,lab,_) in source.items():
            ids=labels[np.argmin(((lab[:,:,None,:]-centers[None,None,:,:])**2).sum(3),axis=2)]
            bright[name]=clean((ids==pale)&valid)
        crest=landmarks(source,bright,wrap,plates['back_d'],inks[groups['head']['primary']])
        if crest:rec.update(policy='matched_swatches/2',upper=crest)
    def paint(mesh,key):
        group,face=key.split('_')
        main=groups[group]['primary']
        p=mesh.vertices
        x,y,z=p.T
        norm=mesh.vertex_normals
        blend=filter_edges(mesh)
        lookup={};out=[];stops=[]
        for k in VIEWS:
            item=a[group,k]
            u,v=screen_image(k,p).T
            ll,rr=[line(ndi.gaussian_filter1d(t,PPM*1.9),v) for t in item['actual']]
            yy=Z0-np.interp(z,[.52,SEAM,top],[.52,item['neck'],q['height_mm']])*PPM
            aa,bb=[line(ndi.gaussian_filter1d(t,PPM*1.9),yy) for t in item['source']]
            uu=aa+(bb-aa)*np.clip((u-ll)/np.maximum(rr-ll,8),0,1)
            dx,dy,stretch=item['registration']
            mid=Z0-(78. if group=='head' else 22.)*PPM
            use=.65 if group=='head' else 1.
            xx=(u-X0-dx*use)/(1.+use*(stretch-1.))+X0+np.clip(uu-u,-PPM*4,PPM*4)*.14
            yy=(v-mid-dy*use)/(1.+use*(stretch-1.))+mid
            vals={i:ndi.map_coordinates(prop['field'],[yy-.5,xx-.5],order=1,mode='nearest',prefilter=False) for i,prop in item['tones'].items()}
            lookup[k]=vals
        paired=None
        tuft=None
        if wrap and main==groups['head']['primary'] and main not in (tag,pale):
            from studio.turn_swatches import fields
            paired=fields(p,group,wrap)
            if crest:
                from studio.turn_crown_color import refine
                paired,tuft=refine(p,group,wrap,crest,paired)
        for i in groups[group]['order']:
            if groups[group]['est_area'][i]<18:continue
            left=lookup['left'].get(i,-40.)
            right=lookup['right'].get(i,-40.)
            flank=np.where(x>0,left,right)
            front=lookup['front'].get(i,-40.)
            back=lookup['back'].get(i,-40.)
            master=np.where(y>0,front,back)
            flank_area=sum(a[group,k]['tones'].get(i,{}).get('area',0) for k in ('left','right'))
            main_area=sum(a[group,k]['tones'].get(i,{}).get('area',0) for k in ('front','back'))
            if extra and i==tag:
                f=np.minimum(front+.24,y-extra[2]+5.)
            elif flank_area<1 and main_area>25 and i not in lookup['back']:
                f=np.minimum(front,y-5.)
            elif group=='body':
                # A single frontal accessory must never be duplicated at the side.
                # The same cut continues outward on a wide band only when the side agrees.
                f=master
                rim=np.abs(x)-.59*np.abs(y)-12
                if i in lookup[face] and flank_area>main_area*.24 and main_area>450:
                    w=ease((rim+2.)/10.)*ease((z-12.)/8.)
                    f=master*(1.-w)+flank*w
                    f=np.minimum(f,np.maximum(np.abs(y)-.8*abs(x)+1.,z-20.))
                elif main_area<.17*flank_area:
                    f=np.minimum(flank,abs(x)-17.5)
                else:
                    f=np.minimum(f,abs(y)-.68*abs(x)+4.)
            elif main_area<max(22.,.32*flank_area):
                # Recognisable side-only motif. No duplicate on the opposite cheek.
                f=np.minimum(flank,abs(x)-28.5)
            elif flank_area<.15*main_area:
                f=np.minimum(master,np.abs(y)-4.)
            else:
                # One continuous field across both halves. If the side is visible,
                # favour its outline to keep the nape and forehead unpainted.
                axial=front*ease((y+5.)/10.)+back*(1.-ease((y+5.)/10.))
                f=np.maximum(axial,np.minimum(master,abs(y)-6.))
                f=np.minimum(f,flank+6.)
                f=np.maximum(f,np.minimum(flank,abs(x)-33.))
                f=np.maximum(f,np.minimum(master,z-99.))
                f=np.minimum(f,np.maximum(11.-abs(y),z-102.)+np.maximum(0.,abs(x)-24.)*.7+3.)
                if groups[group]['est_area'][i]>.24*sum(groups[group]['est_area'].values()):
                    # Avoid extending a side-view wing onto the face when
                    # viewed at 45 degrees. Top accents take the front view.
                    f=np.where(z>96.,np.maximum(np.minimum(master,abs(y)-3.),
                        np.minimum(flank,7.-abs(y))),np.minimum(f,abs(x)-24.))
            # Keep seam lines clean. No paint in bores, on the inner fit or on real hardware.
            if paired is not None:
                if i==pale:f=paired[0]
                elif i==tag and paired[1] is not None:f=paired[1]
            t=(x*norm[:,0]+y*norm[:,1])
            interior=(np.hypot(x,y)<(32 if group=='head' else 24.))&(t< -9)&(z<99.)
            # Smooth analytical paint already crosses the split in mm.
            # A graph filter on irregular triangles would ripple its edge.
            f=np.where(interior,-2.,f) if paired is not None else blend(np.where(interior,-2.,f))
            if f.max()>.16:
                out.append(f)
                stops.append(inks[i])
        if tuft is not None and tuft.max()>.16:
            stops.append(crest['accent'])
            out.append(tuft)
        np.savez_compressed(folder/'objects'/(key+'-paint.npz'),arr=np.array(out,dtype='f4'))
        setting=dict(base=inks[main],stops=stops,widths=[.26]*len(stops),finish='matte')
        rec['roles'][key]=setting
        dump(folder/'color.json',rec)
        return setting
    return paint
