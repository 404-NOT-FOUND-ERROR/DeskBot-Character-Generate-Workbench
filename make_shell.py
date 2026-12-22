"""Sample the aligned generated surface in mm. Only the common interface can add material.
The same predicates are used for all roles, including the unadorned control."""
from alignment import *
import tempfile, gc
from skimage.measure import marching_cubes
E=RULE['engineering']
def import_field(path,cache):
    # Signed distance in a narrow band, Blender reading arrays only.
    a=open_np(path)
    pitch=E['field_pitch_mm']
    lo,hi=a.bounds+np.array([-1,1])[:,None]*4.75
    shape=np.ceil((hi-lo)/pitch).astype(int)+1
    if np.prod(shape)>68000000:raise ValueError('超出场采样容量')
    cache.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as d:
        f=Path(d)/'mesh.npz'
        np.savez(f,v=a.vertices-lo,f=a.faces,shape=shape,pitch=pitch)
        del a
        run([exe('blender'),'-b','--factory-startup','--disable-autoexec','-t','5','--python-exit-code','1','-P',ROOT/'tools/levelset.py','--',f],timeout=420,log=cache/'vdb.log')
        field=np.load(f.with_suffix('.npy'))
    solid=ndi.binary_fill_holes(field<0)
    ids,num=ndi.label(solid);vols=np.bincount(ids.ravel())[1:]*pitch**3
    if not num or vols.max()<20000:raise ValueError('无法可靠划分混元几何内外')
    # Separate head and body volumes are expected. Do not discard the smaller of the two.
    field[solid&(field>0)]=-pitch*2.8
    del solid,ids
    ndi.gaussian_filter(field,.295/pitch,output=field)
    np.save(cache/'field.npy',field)
    info=dict(pitch_mm=pitch,lo=lo,shape=shape,components=int(num),volumes_mm3=np.round(np.sort(vols)[::-1][:16],2),
        sha256=digest(path),method='OpenVDB',smoothing_mm=.295)
    dump(cache/'field.json',info)
    return info
def query_grid(field,meta,x,y,z):
    coord=np.broadcast_arrays(*[(u-v)/meta['pitch_mm'] for u,v in zip([x,y,z],meta['lo'])])
    return ndi.map_coordinates(field,coord,order=1,mode='constant',cval=3.4,prefilter=False)
def from_grid(A,lo,step):
    if not np.isfinite(A).all() or min(float(np.min(A.take([0,-1],axis=i))) for i in range(3))<=0:
        raise ValueError('装饰触及计算域边缘')
    v,f,_,_=marching_cubes(A,0,spacing=(step,)*3,allow_degenerate=False,gradient_direction='ascent')
    a=tm.Trimesh(v.astype('f8')+lo,f,process=False)
    if a.volume<0:a.invert()
    tm.smoothing.filter_taubin(a,lamb=.49,nu=.5,iterations=6)
    return manifold(a).simplify(.010)
def solid(g,cache,meta):
    field=np.load(cache/'field.npy',mmap_mode='r')
    step=E['sampling_mm']
    lo=np.asarray(meta['lo']);hi=lo+np.array(meta['shape'])*meta['pitch_mm']
    lo=np.minimum(lo,[-44,-40,0]);hi=np.maximum(hi,[44,40,114])
    if g=='head':lo[2]=38.0
    else:lo[2]=-2.6;hi[2]=43.
    x,y,z=[np.arange(b,t+step,step,dtype='f8') for b,t in zip(lo,hi)]
    F=np.empty((len(x),len(y),len(z)),np.float32)
    for i in range(0,len(z),9):
        u,v,h=x[:,None,None],y[None,:,None],z[None,None,i:i+9]
        a=query_grid(field,meta,u,v,h)
        base=carrier(g,u,v,h)
        # Keep the true front, even when it projects beyond the screen plane, until the functional cut.
        f=smin(a,base,2.0)
        F[:,:,i:i+9]=openings(g,u,v,h,f)
    # A small separable 3D opening rounds the rim of fragile projecting slivers.
    # This is applied identically to both halves BEFORE the exact inner envelope and bores.
    radius=round(.84/step)
    box=2*radius+1
    F=ndi.minimum_filter(ndi.maximum_filter(F,box,mode='nearest'),box,mode='nearest')
    ndi.gaussian_filter(F,.205/step,output=F)
    m=from_grid(F,lo,step)
    parts=sorted(m.decompose(),key=lambda p:-abs(p.volume()))
    dropped=sum(abs(p.volume()) for p in parts[1:])
    stats=dict(before_mm3=m.volume(),retained_mm3=parts[0].volume(),discarded_mm3=dropped,
        disconnected=[round(p.volume(),4) for p in parts[1:21]],shape=bounds_info(parts[0]))
    if dropped>min(E['max_fragment_mm3'],E['max_discard_fraction']*abs(m.volume())):
        dump(cache/(g+'-disconnected.json'),stats)
        raise ValueError('生成物出现较大分离件，退回造型阶段 '+str(stats['disconnected']))
    return parts[0],stats
def engineering(folder,arm='four',test=False):
    validate_core()
    folder=Path(folder);out=folder/arm
    fit=read(out/'fit.json')
    if not fit['passed']:raise ValueError('原模与四视图不符，退回上游')
    if not test and digest(out/'raw.glb')!=fit['source_sha256']:raise ValueError('原模已变化')
    role=read(folder/'role.json') if (folder/'role.json').exists() else {'title':'工程基准'}
    plan=magnet_layout(digest(folder/'views/front.png'))
    dest=out/'shell'
    dest.mkdir(parents=True,exist_ok=True)
    manifest=dict(title=role['title'],design_id=digest(folder/'views/front.png')[:16],interface='S17',
             inputs={'fit':digest(out/'fit.json'),'source':fit['source_sha256'],'rules':digest(CONF/'rules.json')},
             identity={'layout':plan,'registered':False,'measured':False},printer=cfg(),complete_set_only=True,automatic_printing=False,
             geometry_validated=False,physical_verified=False,mechanics={},test_control=test)
    dump(dest/'manifest.json',manifest)
    p=out/'aligned.npz';cache=TEMP/'fields'/signature([digest(p),E,digest(ROOT/'make_shell.py')])[:16]
    if (cache/'field.json').is_file() and (cache/'field.npy').is_file():meta=read(cache/'field.json')
    else:meta=import_field(p,cache)
    dump(dest/'source_field.json',meta)
    msg([arm,meta['volumes_mm3'][:4]])
    for g in ['head','body']:
        outer,stats=solid(g,cache,meta);gc.collect()
        msg([g,round(outer.volume()),stats['disconnected']])
        built=split_finish(outer,g,plan['points'])
        for name,part in built.items():
            save_np(dest/f'{name}.npz',part)
            msg([name,part.num_tri(),round(part.volume())])
        manifest['mechanics'][g]=stats
        dump(dest/'manifest.json',manifest)
        del built,outer
        gc.collect()
    return dest
if __name__=='__main__':engineering(sys.argv[1],sys.argv[2],'--control' in sys.argv)
