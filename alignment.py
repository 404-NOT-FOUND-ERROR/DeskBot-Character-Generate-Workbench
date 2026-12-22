"""Registration against silhouettes in physical coordinates, then full-mesh orthographic ray tests."""
from measure import *
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation
import gc
A=RULE['alignment']
GLTF=np.array([[-1.,0,0],[0,0,1],[0,1,0]])
def read_glb(file):
    # Local generated GLB only. Ignore materials, reject any linked image or buffer.
    import struct
    with open(file,'rb') as fp:
        magic,rev,sz,n,t=struct.unpack('<4sIII4s',fp.read(20))
        assert (magic,rev,t)==(b'glTF',2,b'JSON') and sz==Path(file).stat().st_size and n<12e6
        d=json.loads(fp.read(n))
        assert not any('uri' in o for k in ('buffers','images') for o in d.get(k,[]))
    a=tm.load_mesh(file,process=False,skip_materials=True,allow_remote=False)
    assert 800<len(a.faces)<=2500000 and np.isfinite(a.vertices).all()
    return a
def rays(mesh,k,depth=False):
    axis,sign=AXIS[k]; ortho=1-axis
    ray=np.zeros(3);ray[ortho]=sign if axis==0 else -sign
    # World +Y toward front. Look from +Y, +X, -Y, -X respectively.
    ids=np.arange(SIZE*SIZE)
    p=np.zeros((len(ids),3));p[:,axis]=(ids%SIZE+.5-X0)*sign/PPM;p[:,ortho]=-180*ray[ortho];p[:,2]=(Z0-ids//SIZE-.5)/PPM
    hit=np.concatenate([mesh.ray.intersects_first(s,np.broadcast_to(ray,s.shape).copy()) for s in np.array_split(p,6)])
    ok=hit>=0; mask=ok.reshape(SIZE,SIZE)
    if not depth:return mask
    hits=hit[ok]
    n=mesh.face_normals[hits]
    pt=mesh.vertices[mesh.faces[hits,0]]
    dist=(np.einsum('ij,ij->i',pt-p[ok],n)/(n@ray))
    h=np.full(len(ids),np.nan,dtype='f4')
    h[ok]=180.-dist
    return mask,h.reshape(SIZE,SIZE)
def profile(p,bins,low,step):
    idx=np.clip(np.floor((p[:,2]-low)/step).astype('int32'),0,bins-1)
    r=np.full((bins,4),-1e4)
    for j in range(2):
        np.maximum.at(r[:,j*2],idx,-p[:,j]);np.maximum.at(r[:,j*2+1],idx,p[:,j])
    return r
def target_lines(masks,H,bins):
    rows=[]
    for k in VIEWS:
        y,x=np.nonzero(masks[k])
        ax,s=AXIS[k]
        u=(x+.5-X0)*s/PPM
        pp=np.stack([u,u,(Z0-y-.5)/PPM],1)
        rows.append(profile(pp,bins,0,H/bins)[:,:2])
    return np.column_stack([(rows[0]+rows[2])/2,(rows[1]+rows[3])/2])
def fit(raw,q,masks):
    H=q['height_mm']; bins=64
    target=target_lines(masks,H,bins)
    def rot(p):return Rotation.from_euler('xyz',p[:3],degrees=True).as_matrix()
    V=raw.vertices@GLTF.T
    lo,hi=np.percentile(V,[.01,99.99],axis=0)
    center=(hi+lo)*.5
    s=H/(hi[2]-lo[2])
    # Chosen once for every model, no stored per-character landmarks.
    rng=np.random.default_rng(314159)
    v=(V[rng.choice(len(V),min(len(V),36000),replace=False)]-center)*s
    w=(target[:,1]-target[:,0])*.5;d=(target[:,3]-target[:,2])*.5
    guess=np.r_[0.,0.,0.,1.,np.median(w),np.median(d),H/2]
    pitch=A['max_pitch_deg'];yaw=A['max_yaw_deg']
    bounds=[(-pitch,pitch),(-6,6),(-yaw,yaw),(.94,1.06),(-14,14),(-18,18),(H/2-5,H/2+5)]
    def objective(p):
        a=v@(rot(p).T*p[3])+p[4:]
        lines=profile(a,bins,0,H/bins)
        covered=(lines>-500)&(target>-500)
        err=np.where(covered,lines-target,6)
        loss=(np.sqrt(err*err+1)-1).mean()
        ends=np.array([a[:,2].min(),a[:,2].max()-H])
        return loss+.07*np.abs(ends).sum()+.00082*(p[0]**2+2*p[1]**2+p[2]**2)+5.0*abs(p[3]-1)
    opt=minimize(objective,guess,method='Powell',bounds=bounds,options={'ftol':.0005,'xtol':.002,'maxiter':12})
    p=opt.x if objective(opt.x)<objective(guess) else guess
    T=np.eye(4); T[:3,:3]=rot(p)@GLTF*(s*p[3]);T[:3,3]=p[4:]-T[:3,:3]@GLTF.T@center
    return T,dict(rotation_deg_xyz=p[:3],uniform_scale=s*p[3],mm_center=p[4:],fit_cost_mm=objective(p),
                  unaligned_cost_mm=objective(guess),manual_landmarks=0,axis_warp=False)
def score_projection(mesh,masks,save):
    fields={}; scores={}; pixel_scores={}
    for k in VIEWS:
        m,d=rays(mesh,k,True);fields[k]=m;fields[k+'_d']=d
        m=ndi.binary_fill_holes(m)
        scores[k]=round(iou(m,masks[k]),5)
        pixel_scores[k]=round(iou(fields[k],masks[k]),5)
    np.savez_compressed(save,**fields)
    return dict(silhouette=scores,mean=round(float(np.mean(list(scores.values()))),5),worst=min(scores.values()),including_holes=pixel_scores)
def align(folder,arm,out=None,rawfile=None):
    folder=Path(folder);out=Path(out or folder/arm)
    out.mkdir(parents=True,exist_ok=True)
    file=Path(rawfile or out/'raw.glb')
    raw=read_glb(file)
    q=read(folder/'preflight.json')
    if not q['passed']:raise ValueError('前置视图未通过')
    with np.load(folder/'masks.npz') as m:T,info=fit(raw,q,m)
    raw.apply_transform(T)
    atomic(out/'aligned.glb',raw.export(file_type='glb'))
    save_np(out/'aligned.npz',raw)
    with np.load(folder/'masks.npz') as m:metrics=score_projection(raw,m,out/'raw_maps.npz')
    passed=metrics['mean']>=A['min_mean_iou'] and metrics['worst']>=A['worst_iou']
    dc=dict(arm=arm,source_sha256=digest(file),pose=T,parameters=info,shape=bounds_info(raw),comparison=metrics,passed=passed)
    dump(out/'fit.json',dc)
    msg([arm,metrics['silhouette'],info['rotation_deg_xyz'],raw.bounds.round(2)])
    return dc
if __name__=='__main__':
    if sys.argv[1]=='guide':
        for k in sys.argv[2:]:align(ROOT/'audit/control',k,rawfile=ROOT_G/f'{k}.glb')
    else:align(sys.argv[1],sys.argv[2])
