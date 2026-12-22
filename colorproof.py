"""Extract limited paint swatches and continuous boundary fields. Geometry is read only."""
from alignment import *
from pigment import line_range,line
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
def samples(d,info,masks,k):
    rgb=np.asarray(Image.open(d/'views'/f'{k}.png').convert('RGB'))
    img=project_warp(rgb,np.asarray(info['px_to_camera']))
    yy,xx=np.mgrid[:SIZE,:SIZE]
    x=(xx-X0)/PPM;z=(Z0-yy)/PPM
    valid=masks[k].copy()
    # The real face and the two connector regions do not belong to the paintable surface.
    if k=='front':valid &= np.hypot(x+XC,(z-CENTER[2])/cs)>D_GLASS/2+1.3
    if k=='back':
        valid&=np.hypot(x-XC,z-71.18)>14.7
        valid&=~((abs(x)<14.5)&((abs(z-48)<8)|(z<12.3)))
    valid&=(img.max(2)>72)&~((img.max(2)<150)&(np.ptp(img,axis=2)<27))
    valid=ndi.binary_erosion(valid,iterations=3)
    lab=cv2.cvtColor(img,cv2.COLOR_RGB2LAB).astype('f4')
    lab[:,:,0]*=.14
    return img,valid,lab,z
def palette(source):
    # 4 flat pigments are an approximation, separate from the single-colour print.
    sample=np.concatenate([lab[valid] for img,valid,lab,z in source.values()])[::4]
    rgb=np.concatenate([img[valid] for img,valid,lab,z in source.values()])[::4]
    cv2.setRNGSeed(17)
    _,labels,centers=cv2.kmeans(sample,4,None,(3,90,.04),6,cv2.KMEANS_PP_CENTERS)
    stops=[]
    for i in range(len(centers)):
        c=np.percentile(rgb[labels.ravel()==i],60,axis=0)
        stops.append('#'+''.join(f'{v:02X}'for v in np.clip(np.rint(c),0,255).astype('u1')))
    return centers,stops
def parts(color,area):
    n,l,s,_=cv2.connectedComponentsWithStats(np.uint8(color),8)
    return ((s[:,4]>area)&(np.arange(n)>0))[l]
def map_fields(d,dest):
    raw=dict(np.load(d/'masks.npz'))
    final=dict(np.load(dest/'projection.npz'))
    q=read(d/'preflight.json')
    meta=read(dest/'manifest.json')
    source={k:samples(d,q['views'][k],raw,k) for k in VIEWS}
    centers,swatches=palette(source)
    data={}
    for k in VIEWS:
        img,valid,lab,z=source[k]
        seg=np.argmin(np.sum((lab[:,:,None,:]-centers[None,None,:,:])**2,axis=3),axis=2)
        neck=q['views'][k]['neck_z_est_mm']
        for g in ('head','body'):
            region=raw[k]&((z>neck)if g=='head'else(z<neck))
            use=valid&region&(abs(z-neck)>.84)
            # Fill unknown rays from nearest observed paint *on this piece*.
            _,p=ndi.distance_transform_edt(~use,return_indices=True)
            cls=seg[p[0],p[1]]
            current=final[k]&((z>SEAM)if g=='head'else(z<SEAM))
            data[g,k]=dict(actual=line_range(current),intended=line_range(region),cls=cls,neck=neck,vis=region)
    def project(a,key):
        g,k=key.split('_'); match=data[g,k]
        pts=a.vertices.copy()
        offset=dest.parent/'optical-fit.json'
        if g=='head' and offset.exists():
            from pipeline_v3 import displacement
            X,Y,H=displacement(*pts.T,read(offset)['drive_mm'])
            pts=np.stack([X,Y,H],axis=1)
        u,v=screen_image(k,pts).T
        zz=np.interp(pts[:,2],[.52,SEAM,meta['bounds'][1][2]],[.52,match['neck'],q['height_mm']])
        y=Z0-zz*PPM
        ll,rr=[line(t,v) for t in match['actual']]
        aa,bb=[line(t,y) for t in match['intended']]
        x=aa+(bb-aa)*np.clip((u-ll)/np.maximum(rr-ll,7),0.,1.)
        x=.25*x+.75*u
        if g=='body':x=np.clip(x,aa+3.,bb-3.)
        field=match['cls']
        by_area=np.argsort(-np.bincount(field[match['vis']],minlength=len(swatches)))
        base=int(by_area[0])
        h,w=field.shape;dist=[];codes=[]
        # Opposed side-view colour evidence prevents leakage onto the back of a protrusion.
        # Use only the base / accent decision, so a single decal cannot appear twice.
        from_side=[]
        for side in ['left','right']:
            sd=data[g,side]
            base_side=np.argmax(np.bincount(sd['cls'][sd['vis']]))
            accent=parts((sd['cls']!=base_side)&sd['vis'],95)
            outside=ndi.distance_transform_edt(~accent)/PPM
            sx,sy=screen_image(side,pts).T
            from_side.append(ndi.map_coordinates(outside,[y,sx],order=1,mode='nearest'))
        unsupported=np.minimum(*from_side)
        # Interpolate boundaries across triangles, not their colours. This avoids jagged edges.
        edges=a.edges_unique;i,j=edges.T
        W=coo_matrix((np.ones(len(i)),(i,j)),shape=(len(pts),)*2).tocsr()
        W=W+W.T;count=np.asarray(W.sum(axis=1)).ravel()
        widths=[]
        active=[j for j in by_area[1:] if (match['vis']&(field==j)).sum()>=80]
        neighbours=len(active)==2 and np.linalg.norm(centers[active[0],1:]-centers[active[1],1:])<45
        if neighbours:active.sort(key=lambda u:np.linalg.norm(centers[u]-centers[base]))
        for rank,code in enumerate(active,start=1):
            if (match['vis']&(field==code)).sum()<80:continue
            m=parts(np.isin(field,active) if neighbours and rank==1 else field==code,90)
            m=ndi.binary_closing(m,iterations=2)
            m=ndi.binary_fill_holes(m)
            m=ndi.gaussian_filter(m.astype(float),sigma=2.2)>.50
            signed=(ndi.distance_transform_edt(~m)-ndi.distance_transform_edt(m))/PPM
            signed=ndi.gaussian_filter(signed,2.55)
            val=ndi.map_coordinates(signed,np.stack([y,x]),order=1,prefilter=False,mode='nearest')
            if g=='head':
                val=np.maximum(val,unsupported-1.4)
            else:
                # Leave a narrow trim of the base pigment around the unseen upper mating rim.
                val=np.maximum(val,pts[:,2]-(core()['guards']['split']['body_top_z']-1.25))
            if neighbours and rank==2 and dist:
                val=np.maximum(val,dist[0]*4.-1.8)
            val=np.clip(val,-5.,5.)
            for t in range(2):
                val=.65*val+.35*(W@val)/np.maximum(1,count)
            if val.min()<-.15:
                dist.append(val)
                codes.append(swatches[code])
                widths.append(3.9 if neighbours and rank==2 else .35)
        p=dest/'objects'/f'{key}-paint.npz'
        np.savez_compressed(p,arr=-np.asarray(dist,dtype='f4'))
        basecolor=swatches[base]
        rgb=np.broadcast_to(np.array(list(bytes.fromhex(basecolor[1:]))),(len(pts),3)).astype(float)
        for c,amount,width in zip(codes,dist,widths):
            scale=ease(.5-amount/(2*width))[:,None]
            rgb=rgb*(1.-scale)+np.array(list(bytes.fromhex(c[1:])))*scale
        np.savez_compressed(dest/'objects'/f'{key}-rgb.npz',color=np.rint(rgb).astype('u1'))
        return dict(base=basecolor,stops=codes,widths=widths)
    dump(dest/'swatches.json',dict(palette=swatches,source='四视图像素聚类。正背图分别投影到对应外片，侧图参与色板。',material='仅供涂装，STL 与试切盘为单色。',geometry=False))
    return project
