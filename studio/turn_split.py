"""Two independent multi-view inferences from the *same* validated four-view painting.
Only change which connected part is visible to the encoder. No mixed costumes.
Each raw output keeps its own calibration and is never stretched, joined or sculpted.
"""
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation
import trimesh
from studio.common import ROOT,read,dump,atomic,digest,signature
from studio.turnaround import ORDER,SPEC,SEAM,DESK,MM
from studio.solid import save_np
import run,alignment as al

def ensure(job):
    data=read(job/'input-proof.json')
    if data['ready']!=digest(job/'sheet.png') or data['intent']!=digest(job/'concept.png'):
        raise ValueError('分体输入与通过的画稿不匹配。')
    original=job/'four.npz'
    if digest(original)!=read(job/'inputs.json')['four']:raise ValueError('四个角度的输入已变化。')
    root=job/'pair'
    root.mkdir(exist_ok=True)
    with np.load(original) as z:
        if list(z.files)!=list(ORDER):raise ValueError('原图顺序错误。')
        parts={'head':{},'body':{}}
        for k in z.files:
            a=z[k]
            if a.shape!=(SPEC['frame'],SPEC['frame'],4):raise ValueError('需要经过排版检查的透明输入。')
            y=int(round(SEAM*MM))
            if a[y-1:y+1,:,3].any():raise ValueError('图片分隔不完整，不能分件送入混元。')
            for g in parts:
                p=a.copy()
                if g=='head':p[y:,:,3]=0
                else:p[:y,:,3]=0
                if np.count_nonzero(p[:,:,3])<9000:raise ValueError('独立部件过小。')
                parts[g][k]=p
            assert np.array_equal(a[:,:,3],parts['head'][k][:,:,3]|parts['body'][k][:,:,3])
    for g in parts:
        folder=root/g;folder.mkdir(exist_ok=True)
        np.savez_compressed(folder/'four.npz',**parts[g])
        dump(folder/'inputs.json',{'four':digest(folder/'four.npz')})
        dump(folder/'preflight.json',{'passed':True,'source':data,'segment':g,'parent_sha256':digest(original),
            'policy':'同稿全幅 RGBA，只有另一侧的透明度置零，交给原版编码器居中。'})
    return root

def target(job,key):
    # Fit to the CAD-aligned S17 frame rather than rescaling each angle to its own height.
    masks={}
    for k in ORDER:
        from PIL import Image
        from measure import foreground
        array=np.asarray(Image.open(job/'views'/(k+'.png')).convert('RGB'))
        m,_=foreground(array)
        if key=='head':m[int(round(SEAM*MM)):]=False
        else:m[:int(round(SEAM*MM))]=False
        masks[k]=m
    return masks

def bounds(masks):
    # Target uses common units, so symmetric decorations are not double counted.
    boxes=[]
    for k,m in masks.items():
        y,x=np.nonzero(m)
        xx=al.AXIS[k][1]*((x+.5)/MM-76)
        z=DESK-(y+.5)/MM
        boxes.append([xx.min(),xx.max(),z.min(),z.max()])
    q=np.array(boxes)
    box=np.array([[q[::2,0].mean(),q[1::2,0].mean(),q[:,2].mean()],
                  [q[::2,1].mean(),q[1::2,1].mean(),q[:,3].mean()]])
    return box

def position(raw,masks):
    b=bounds(masks); ref=b.mean(0)
    xyz=raw.vertices@al.GLTF.T
    lo,hi=np.percentile(xyz,[.01,99.99],axis=0)
    ctr=(lo+hi)*.5
    scale=np.median(np.ptp(b,axis=0)/(hi-lo))
    v=(xyz-ctr)*scale
    rng=np.random.default_rng(271828)
    small=v[rng.choice(len(v),min(55000,len(v)),replace=False)]
    def extrema(coords):
        return np.stack([coords.min(axis=0),coords.max(axis=0)])
    # Fit directional 2D supports across both axes. Continuous rotations, one uniform scale.
    theta=np.linspace(-np.pi,np.pi,80,endpoint=False)
    cs=np.cos(theta);sn=np.sin(theta)
    target=[];mats=[]
    import cv2
    for ax,views in [(0,['front','back']),(1,['left','right'])]:
        M=np.zeros((3,len(cs)))
        M[ax]=cs;M[2]=sn;mats.append(M)
        one=[]
        for k in views:
            hull=cv2.convexHull(np.column_stack(np.nonzero(masks[k])).astype('int32')).reshape(-1,2)
            x=al.AXIS[k][1]*((hull[:,1]+.5)/MM-76)
            z=DESK-(hull[:,0]+.5)/MM
            one.append((x[:,None]*cs+z[:,None]*sn).max(axis=0))
        target.append(np.mean(one,axis=0))
    from scipy.spatial import ConvexHull
    witness=small[ConvexHull(small).vertices]
    U=np.hstack(mats); ideal=np.concatenate(target)
    def rot(p):return Rotation.from_euler('xyz',p[:3],degrees=True).as_matrix()
    def loss(p):
        w=witness@(rot(p).T*p[3])+p[4:]+ref
        ends=extrema(w)-b
        err=(w@U).max(0)-ideal
        return np.mean(np.hypot(err,1)-1)+.12*np.abs(ends[:,2]).sum()+.002*(p[:3]@p[:3])+.4*abs(1-p[3])
    start=np.array([0.,0.,0.,1.,0.,0.,0.])
    opt=minimize(loss,start,method='Powell',bounds=[(-12,12),(-9,9),(-12,12),(.91,1.09),(-7,7),(-8,8),(-4,4)],
                 options={'ftol':.0002,'xtol':.0005,'maxiter':14})
    p=opt.x if loss(opt.x)<loss(start) else start
    T=np.eye(4); T[:3,:3]=rot(p)@al.GLTF*(scale*p[3])
    T[:3,3]=p[4:]+ref-T[:3,:3]@al.GLTF.T@ctr
    return T,dict(rotation_deg_xyz=p[:3],uniform_scale=scale*p[3],center=p[4:]+ref,unfitted=loss(start),cost=loss(p),axis_warp=False)

def build(job):
    root=ensure(job); outs=[];proofs={}
    for group in ('body','head'):
        d=root/group;raw=d/'four/raw.glb'
        meta=run.stage(root,'混元分体 '+group,lambda:run.infer(d,'four'))
        mesh=al.read_glb(raw)
        masks=target(job,group)
        T,report=position(mesh,masks)
        mesh.apply_transform(T)
        print(group,report,mesh.bounds,flush=True)
        proofs[group]=dict(sha256=digest(raw),rgba=meta['image_input'],T=T,parameters=report)
        outs.append(mesh)
    surface=trimesh.util.concatenate(outs)
    combined=root/'four';combined.mkdir(exist_ok=True)
    # This GLB is an assembly of two transformed originals, never labelled as a raw provider response.
    p=combined/'raw.glb';atomic(p,surface.export(file_type='glb'))
    atomic(combined/'aligned.glb',p.read_bytes())
    save_np(combined/'aligned.npz',surface)
    for f in ('concept.png','sheet.png','masks.npz','preflight.json','role.json','input-proof.json'):
        atomic(root/f,(job/f).read_bytes())
    for k in ORDER:atomic(root/'views'/(k+'.png'),(job/'views'/(k+'.png')).read_bytes())
    with np.load(root/'masks.npz') as masks:
        metrics=al.score_projection(surface,masks,combined/'raw_maps.npz')
    passed=metrics['mean']>=al.A['min_mean_iou'] and metrics['worst']>=al.A['worst_iou']
    fit=dict(arm='four',source_sha256=digest(p),pose=np.eye(4),parameters={'mode':'paired_similarity','parts':proofs},
           shape=al.bounds_info(surface),comparison=metrics,passed=passed)
    dump(combined/'fit.json',fit)
    dump(combined/'composition.json',dict(original=job.name,sheet=digest(root/'sheet.png'),parts=proofs,
         raw_glb_is_aligned_assembly=True,producer='本机混元独立生成同一稿的头和身，按四面投影做两次刚性对位和统一缩放。'))
    print(metrics,flush=True)
    return root
