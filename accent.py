"""Reproject compact, dark markings and their enclosed glints on a bright hood.
This display-only, deterministic pass neither sculpts relief nor paints the display.
It is gated by a measured topology, not a character label or stored landmarks."""
from colorproof import *
from coating import smoothstep,_linear
from pipeline_v3 import displacement

def hue_distance(h,h0):
    return abs((np.asarray(h,dtype='f4')-float(h0)+90)%180-90)
def hsvhex(code):
    return cv2.cvtColor(np.array(list(bytes.fromhex(code[1:])),dtype='u1').reshape(1,1,3),cv2.COLOR_RGB2HSV)[0,0].astype(float)
def swatch(img,mask,at=55):
    return '#'+''.join('%02X'%v for v in np.rint(np.percentile(img[mask],at,axis=0)).astype('u1'))
def regions(mask,mm2):
    n,lb,st,c=cv2.connectedComponentsWithStats(mask.astype('u1'),8)
    for j in range(1,n):
        if st[j,4]>=mm2*PPM**2:yield (lb==j),st[j],c[j]
def sdf(mask,blur):
    f=ndi.distance_transform_edt(mask)-ndi.distance_transform_edt(~mask)
    return ndi.gaussian_filter(f/PPM,blur*PPM)
def ellipses(mask):
    found=[]
    for m,box,c in regions(mask,10):
        X,Y,W,H,A=box
        if min(W,H)<.60*max(W,H) or A<.57*W*H:return []
        found.append((X+.5*W,Y+.5*H,.5*W/PPM,.5*H/PPM))
    return found
def reduce_close_colors(dest,spec):
    # Subtle changes of the base hue are lighting on the input, not paint.
    for o in spec['objects']:
        if o['kind']!='body' or not o.get('paint'):continue
        p=o['paint'];h0,s0,l0=hsvhex(p['base'])
        use=[j for j,c in enumerate(p['stops']) if hue_distance(hsvhex(c)[0],h0)>6 or abs(hsvhex(c)[2]-l0)>48]
        if len(use)==len(p['stops']):continue
        q=dest/'objects'/(o['id']+'-paint.npz')
        with np.load(q) as a:fields=a['arr'][use]
        p['stops']=[p['stops'][j] for j in use]
        p['widths']=[.47 for j in use]
        rgb=np.repeat(_linear(p['base'])[None],fields.shape[1],axis=0)
        for c,f,w in zip(p['stops'],fields,p['widths']):
            mix=smoothstep(.5+f/(2*w))[:,None]
            rgb=rgb*(1-mix)+_linear(c)*mix
        rgb=np.clip(np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055),0,1)
        np.savez_compressed(q,arr=fields)
        np.savez_compressed(dest/'objects'/(o['id']+'-rgb.npz'),color=np.rint(rgb*255).astype('u1'))
def identify(d):
    q=read(d/'preflight.json')
    info=q['views']['front']
    rgb=np.asarray(Image.open(d/'views/front.png').convert('RGB'))
    img=project_warp(rgb,np.asarray(info['px_to_camera']))
    v,u=np.mgrid[:SIZE,:SIZE]
    x=(X0-u-.5)/PPM;z=(Z0-v-.5)/PPM
    with np.load(d/'masks.npz') as m:mask=m['front'].copy()
    hood=mask&(z>info['neck_z_est_mm']+1.3)
    valid=ndi.binary_erosion(hood,iterations=3)&(np.hypot(x-XC,(z-CENTER[2])/cs)>D_GLASS/2+1.8)
    h,s,l=cv2.split(cv2.cvtColor(img,cv2.COLOR_RGB2HSV))
    high=float(np.percentile(l[valid],80))
    if high<184:return
    ink=(l<min(high*.55,124))&valid
    ink=ndi.binary_closing(ink,iterations=2)
    marks=np.zeros_like(valid);glints=marks.copy();obs=[]
    for m,box,ctr in regions(ink,12):
        fill=ndi.binary_fill_holes(m)
        w,a=box[2:4]
        if min(w,a)<.48*max(w,a) or fill.sum()<.42*w*a or fill.sum()>.12*valid.sum():continue
        islands=fill&~m&(l>max(185,high*.87))
        gloss=parts(islands,int(.67*PPM*PPM))
        if gloss.sum() < .013*fill.sum() or gloss.sum()>.45*fill.sum():continue
        marks |= fill
        glints |= gloss
        obs.append({'projected_area_mm2':round(float(fill.sum())/PPM**2,3),'center_xz_mm':[round(float((X0-ctr[0]-.5)/PPM),3),round(float((Z0-ctr[1]-.5)/PPM),3)],'glint_mm2':round(float(gloss.sum())/PPM**2,3)})
    if not obs:return
    return q,img,hood,valid,z,h.astype(float),s,l,marks,glints,obs

def transfer(d,dest,spec):
    d,dest=Path(d),Path(dest)
    panels=[o for o in spec['objects'] if o['kind']=='head' and o.get('paint')]
    if len(panels)!=2 or len(set(o['paint']['base'] for o in panels))!=1:return False
    base=panels[0]['paint']['base']
    h0,s0,v0=hsvhex(base)
    if s0<50 or v0<155:return False
    signal=identify(d)
    if signal is None:return False
    q,img,hood,valid,z,h,s,l,marks,glints,info=signal
    sw=read(dest/'swatches.json')
    ref=q['views']['front']
    meta=read(dest/'manifest.json')
    off=d/'four/optical-fit.json'
    drive=read(off)['drive_mm'] if off.exists() else 0.
    with np.load(dest/'projection.npz') as proj:
        front=proj['front']&((z>SEAM))
        depth=proj['front_d'].copy()
    curr=line_range(front);refline=line_range(hood)
    # Only permit refreshing a predominantly solid hood with concentrated front decals.
    if np.mean((hue_distance(h,h0)<7.0)[valid])<.40:return False
    before={o['npz']:digest(dest/o['npz']) for o in spec['objects']}
    layers=[];medallions={}
    for code in sw['palette']:
        hc,sc,vc=hsvhex(code)
        if hue_distance(hc,h0)<7 or sc<60:continue
        col=((hue_distance(h,hc)<min(6.5,hue_distance(hc,h0)*.59))&(s>sc*.38)&(l>vc*.50)&valid&~marks)
        col=parts(ndi.binary_opening(ndi.binary_closing(col,iterations=3),iterations=5),int(19*PPM**2))
        if col.any():
            col=ndi.binary_fill_holes(col)
            medallions[code]=ellipses(col)
            layers.append((code,sdf(col,.97),.23,'色块'))
    # A distinct saturated raised border above the display, isolated from shadows.
    upper=valid&(z>CENTER[2]+D_GLASS*.32)&~ndi.binary_dilation(marks,iterations=2)
    alt=((hue_distance(h,h0)>4)&(hue_distance(h,h0)<18)&(s>s0*.59)&(l>v0*.30)&upper)
    alt=parts(ndi.binary_closing(alt,iterations=3),int(46*PPM**2))
    if alt.any() and np.sum(alt)<.23*np.sum(valid) and hue_distance(np.median(h[alt]),h0)>11:
        code=swatch(img,alt,69)
        layers.append((code,sdf(ndi.binary_fill_holes(alt),.69),.23,'对比边'))
    dark=swatch(img,marks&~glints,50)
    light=swatch(img,glints,66)
    layers.extend([(dark,sdf(marks,.43),.14,'暗纹'),(light,sdf(glints,.27),.13,'亮点')])
    # Cast both front and back panels into the very same camera, including points
    # behind the physical parting seam. Reject back-facing rays and inner surfaces.
    _,nn=ndi.distance_transform_edt(~front,return_indices=True)
    depth=depth[nn[0],nn[1]]
    medallions[dark]=ellipses(marks)
    # Compute aligned depths at each island. Extending the disks behind a projecting
    # rim avoids copying the jagged depth discontinuity onto the enamel edge.
    rear=float(np.median(depth[marks]))
    sizes=[min(m[2:]) for m in medallions[dark]]
    radius=float(np.median(sizes)) if sizes else 5.
    large_depth=ndi.gaussian_filter(depth,PPM*2.5)
    stats={}
    for o in panels:
        with np.load(dest/o['npz']) as ob:pts=ob['v'].astype(float);faces=ob['f'].copy()
        mapped=np.stack(displacement(*pts.T,drive),axis=1)
        u,v=screen_image('front',pts).T
        X,Y=screen_image('front',mapped).T
        zz=np.interp(mapped[:,2],[.52,SEAM,meta['bounds'][1][2]],[.52,ref['neck_z_est_mm'],q['height_mm']])
        vv=Z0-zz*PPM
        ll,rr=[line(row,v) for row in curr]
        aa,bb=[line(row,vv) for row in refline]
        uu=X*.72+.28*(aa+(bb-aa)*np.clip((u-ll)/np.maximum(rr-ll,4),0.,1.))
        near=ndi.map_coordinates(large_depth,[v-.5,u-.5],order=1,mode='nearest')
        gap=near-pts[:,1]
        gate=4.6-gap
        mesh=tm.Trimesh(pts,faces,process=False)
        normals=mesh.vertex_normals
        edges=mesh.edges_unique
        i,j=edges.T
        w=np.clip(.87/(np.linalg.norm(pts[i]-pts[j],axis=1)+.24),.2,2.2)
        g=coo_matrix((w,(i,j)),shape=(len(pts),)*2).tocsr()
        g=g+g.T
        count=np.maximum(.1,np.asarray(g.sum(axis=1)).ravel())
        def smooth(a,n):
            for _ in range(n):a=.52*a+.48*g@a/count
            return a
        front_n=smooth(normals[:,1],7)
        rgb_gate=(front_n+.36)*9.
        raw_v=Z0-np.interp(pts[:,2],[SEAM,meta['bounds'][1][2]],[ref['neck_z_est_mm'],q['height_mm']])*PPM
        rgb=np.repeat(_linear(base)[None],len(pts),axis=0)
        fields=[]
        for code,dist,width,label in layers:
            val=ndi.map_coordinates(dist,[vv-.5,uu-.5],order=1,mode='nearest')
            if medallions.get(code):
                patches=[]
                for cx,cy,rx,ry in medallions[code]:
                    sy=ry*(1.0 if code==dark else .94)
                    sx=rx*(.80 if code!=dark else 1.)
                    elev=cy+(.19*ry*PPM if code==dark else 0.)
                    # Smooth a round motif on the physical plane instead of stretching
                    # its profile to the screen's tapered border.
                    if code!=dark:cx+=.25*rx*PPM*np.sign(cx-X0)
                    tx=(u-cx)/(PPM*sx);tz=(raw_v-elev)/(PPM*sy)
                    patches.append((1.-np.hypot(tx,tz))*min(sx,sy))
                val=np.maximum.reduce(patches)
            if code in (dark,light):
                if code==dark:
                    support=radius*.34-np.abs(pts[:,1]-rear)
                    field=np.minimum(val,support)
                    field=np.minimum(field,(front_n-.05)*6.)
                    edge=field
                else:
                    field=np.minimum(val,edge)
            else:
                field=np.minimum(val,gate)
                if label=='色块':
                    if not medallions.get(code):
                        c=ndi.map_coordinates(dist,[.24*vv+.76*raw_v-.5,.25*uu+.75*u-.5],order=1,mode='nearest')
                        edge_limit=pts[:,1]-2.9
                        # A rounded meeting between the broad colour patch and the
                        # required return onto the flank, with no painted seam.
                        blend=np.maximum(0.,5.6-abs(c-edge_limit))
                        field=np.minimum(np.minimum(c,edge_limit)-blend*blend/22.4,rgb_gate)
                    else:
                        field=np.minimum(field,pts[:,1]-2.5)
                        field=np.minimum(field,rgb_gate)
            fields.append(np.clip(field,-5,5))
            mix=smoothstep(.5+field/(2*width))[:,None]
            rgb=rgb*(1-mix)+_linear(code)*mix
        assert np.isfinite(fields).all()
        o['paint']=dict(base=base,stops=[c for c,*_ in layers],widths=[i[2] for i in layers])
        rgb=np.clip(np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055),0,1)
        np.savez_compressed(dest/'objects'/(o['id']+'-paint.npz'),arr=np.asarray(fields,'f4'))
        np.savez_compressed(dest/'objects'/(o['id']+'-rgb.npz'),color=np.rint(rgb*255).astype('u1'))
        stats[o['id']]=[int((f>0).sum()) for f in fields]
    reduce_close_colors(dest,spec)
    assert before=={o['npz']:digest(dest/o['npz']) for o in spec['objects']}
    sw['palette']=list(dict.fromkeys(sw['palette']+[v[0] for v in layers]))
    sw['source']='衣身和基色取自四视图。头套探测到封闭高光，按正视图投射暗纹、亮点和独立色块，依据实物网格深度排除背面。'
    dump(dest/'swatches.json',sw)
    record=read(dest/'coat-check.json')
    record['contrast']={'components':info,'palette':[{'name':lab,'hex':c} for c,_,_,lab in layers],'vertices':stats,'geometry_changed':False}
    dump(dest/'coat-check.json',record)
    return True
