"""Optional pigment-to-relief pass. Read a previous certified surface as a depth buffer.
Only adds material before recutting S17 interfaces. No reference to any character or accessory."""
import pipeline_v3 as prior
from pipeline_v3 import *
from colorproof import map_fields
from types import SimpleNamespace
from scipy import ndimage as ndi
LOCK4=ROOT/'audit/protocol-v4.json'
cut=make_shell.openings
def protocol():
    assert prior.protocol()==read(prior.LOCK3)['protocol']
    return dict(baseline=prior.protocol(),delta={n:digest(ROOT/n) for n in ['pipeline_v4.py','colorproof.py','pigment.py']},
                change='以已通过的投影为深度缓冲。将面积足够的次色区域转换为浅浮雕，按可见性和硬件位置衰减，再重做开口和内腔。')
def signed(b):
    return (ndi.distance_transform_edt(b)-ndi.distance_transform_edt(~b))/PPM
def clean(a,minarea):
    n,l,s,_=cv2.connectedComponentsWithStats(np.uint8(a),8)
    return ((s[:,4]>=minarea*PPM*PPM)&(np.arange(n)>0))[l]
def height_maps(d,source):
    origin=source/'four/shell'
    cert=read(origin/'manifest.json')
    assert cert['geometry_validated'] and cert['projection_validated'] and not cert['test_control']
    assert cert['inputs']['source']==digest(d/'four/raw.glb') and digest(source/'sheet.png')==digest(d/'sheet.png')
    assert read(source/'revision.json')['protocol']==prior.protocol()
    assert digest(d/'four/fit.json')==cert['inputs']['fit']
    stage=d/'four/relief';s=stage/'buffer'
    (s/'objects').mkdir(parents=True,exist_ok=True)
    for f in ['projection.npz','manifest.json']:shutil.copyfile(origin/f,s/f)
    shutil.copyfile(source/'four/optical-fit.json',stage/'optical-fit.json')
    lookup=map_fields(d,s);q={}
    fields={};info={}
    Z,X=np.indices((SIZE,SIZE))
    z=(Z0-Z-.5)/PPM
    with np.load(s/'projection.npz') as a:
        for name in PANEL:
            g,k=name.split('_');sign=1 if k=='front' else -1
            depth=a[k+'_d'];x=sign*(X0-X-.5)/PPM
            m=a[k]&np.isfinite(depth)&((z>SEAM) if g=='head' else (z<SEAM))&(depth>2)
            pts=np.c_[x[m],sign*depth[m],z[m]]
            # Connect the visible surface locally in image space for the same boundary smoothing as the colour proof.
            index=np.zeros(m.shape,dtype=np.int32)-1;index[m]=np.arange(len(pts))
            edges=[]
            for j in [0,1]:
                pairs=np.stack([index.ravel(),np.roll(index,1,j).ravel()],axis=1)
                edges.append(pairs[np.min(pairs,axis=1)>=0])
            colors=lookup(SimpleNamespace(vertices=pts,edges_unique=np.vstack(edges)),name)
            dist=np.load(s/'objects'/(name+'-paint.npz'))['arr']
            if not len(dist):
                q[name]=(np.zeros_like(depth),np.zeros_like(depth))
                continue
            b=np.zeros(m.shape,float)-8
            b[m]=np.max(dist,0)
            region=clean((b>.05)&m,14.)
            region=ndi.binary_closing(region,iterations=2)
            # Interior accent islands can add an inlaid line if they are large enough to print.
            support=ndi.binary_fill_holes(region)
            d0=ndi.gaussian_filter(signed(support),.39*PPM)
            band=.84*ease((d0+.6)/1.8)+.51*np.exp(-((d0-1.3)/.97)**2)
            inset=np.zeros_like(depth)
            for sdist in dist:
                sel=np.zeros_like(m);sel[m]=sdist>0.
                sel=clean(sel,32.)
                if sel.any():
                    di=ndi.gaussian_filter(signed(ndi.binary_fill_holes(sel)),.38*PPM)
                    inset=np.maximum(inset,np.exp(-(di/.56)**2)*ease((d0-1.3)/2.3))
            offset=band*(1.-.56*inset)
            dep=np.where(m,depth,0.)
            # Disallow texture folds on grazing surfaces and abrupt changes at occlusions.
            blur=ndi.gaussian_filter(dep,PPM*.52)
            slope=np.hypot(*np.gradient(blur))*PPM
            weight=(1.-ease((slope-.82)/2.2))*ease((signed(m)-.9)/2.0)*ease((dep-3.)/5.8)
            if g=='head':
                weight*=ease((z-42.)/2.5)
                if k=='front':
                    weight*=ease((front_window(x,dep,z)-1.1)/2.3)
                else:
                    weight*=ease((np.hypot(x-XC,z-71.18)-19.)/3.7)
                    weight*=ease((roundrect(x-XC,z-43.3,32,27,4.))/3.0)
            else:
                weight*=ease((z-1.3)/2.3)*ease((38.9-z)/2.1)
                if k=='back':weight*=ease(roundrect(x,z-4.1,34.,24.,5.)/3.3)
            offset=ndi.gaussian_filter(offset*weight,.33*PPM)
            q[name]=(offset,dep)
            fields[name]=offset.astype('f4')
            info[name]={'projected_mm2_above_025':round(float((offset>.25).sum()/PPM**2),2),
                        'max_field_mm':round(float(offset.max()),4),'colors':colors}
    np.savez_compressed(stage/'offset.npz',**fields)
    dump(stage/'summary.json',dict(projection_sha256=digest(s/'projection.npz'),source=source.name,
        reference_only=True,regions=info,ref=digest(stage/'offset.npz')))
    msg(info)
    return q
def embossed(q,g,x,y,z,f):
    new=f.copy()
    for k,sign in [('front',1),('back',-1)]:
        offset,dep=q[g+'_'+k]
        coords=np.broadcast_arrays(Z0-z*PPM-.5,X0-sign*x*PPM-.5)
        a=ndi.map_coordinates(offset,coords,order=1,mode='constant',cval=0.,prefilter=False)
        r=ndi.map_coordinates(dep,coords,order=1,mode='constant',cval=0.,prefilter=False)
        new-=a*ease((sign*y-r+4.)/3.)*ease((sign*y-3.2)/3.8)
    return cut(g,x,y,z,new)
def start4(dest,source,op='all'):
    d=Path(dest).resolve();s=Path(source).resolve();lock=read(LOCK4)
    assert protocol()==lock['protocol']
    seed(d,s)
    rev=d/'revision.json'
    if rev.is_file():assert read(rev)['protocol']==lock['protocol']
    else:dump(rev,dict(protocol=lock['protocol'],started_utc=frozen.timestamp(),first_blind=False))
    def make(folder,arm='four',test=False):
        q=height_maps(d,s)
        make_shell.openings=lambda g,x,y,z,f:embossed(q,g,x,y,z,f)
        try:return prior.adapt(folder,arm,test)
        finally:make_shell.openings=cut
    make_shell.engineering=make
    try:frozen.process(d,op)
    finally:make_shell.engineering=make_unadapted
    assert protocol()==lock['protocol']
    if op=='all':
        tr=d/'trace.json'
        dump(tr,dict(**read(tr),revision=read(rev)))
if __name__=='__main__':
    if sys.argv[1]=='freeze':
        if LOCK4.exists():raise ValueError('已冻结')
        dump(LOCK4,dict(at_utc=frozen.timestamp(),protocol=protocol()))
    else:
        assert sys.argv[1] in ('geometry','all')
        start4(sys.argv[2],sys.argv[3],sys.argv[1])
