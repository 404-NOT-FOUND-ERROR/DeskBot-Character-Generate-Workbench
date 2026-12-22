"""One-time orthographic measurement of the frozen S17 triangles; no new mesh or role geometry."""
import cv2, hashlib, json, numpy as np
from pathlib import Path
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
W=Path(__file__).resolve().parents[1]
out=W/'drawing/s17'
out.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
m=read(W/'assets/core.json'); a=read(W/'guides/anchors.json')
import os
src=Path(os.getenv('DESKBOT_CORE_BLEND',W.parent/m['source']))
files=[src,W/'assets/s17.npz',W/'assets/s17_internals.npz']
for file,name in zip(files,['source_sha256','s17_npz_sha256','internals_sha256']):
    if sha(file)!=m[name]:raise ValueError('S17 source mismatch: '+file.name)
assert m['frame']==a['frame'] and m['guards']==a['keep_out']
parts=['front','glass','rear','base','lid','mag_hi','mag_lo']
# Only surfaces present in the actual source. Show the turntable if visible in the narrow gap.
parts+= [c['id'] for c in m['components'] if c['id'].startswith('internal_') and '电池占位' not in c['name']]
scene=EmbreeScene()
buffers=[]; mesh=[]; bounds={}
for file in files[1:]:
    with np.load(file) as chunk:
        for key in parts:
            if key+'_v' not in chunk:continue
            v=np.require(chunk[key+'_v'],dtype='f4',requirements='C')
            f=np.require(chunk[key+'_f'],dtype='i4',requirements='C')
            rec=next(c for c in m['components'] if c['id']==key)
            b=np.array([v.min(0),v.max(0)])
            assert np.allclose(rec['bounds'],b,atol=.0002),key
            assert parts[len(mesh)]==key
            buffers.append((v,f));mesh.append(TriangleMesh(scene,v,f))
            bounds[key]=b.round(5).tolist()
assert len(parts)==len(mesh)
N=912; ppm=6; origin=139; SS=2
def save(name,values):
    if values.ndim==3: values=cv2.cvtColor(values,cv2.COLOR_RGB2BGR if values.shape[2]==3 else cv2.COLOR_RGBA2BGRA)
    assert cv2.imwrite(str(out/(name+'.png')),values)
def project(view):
    ax,sign=a['views'][view]
    cam=np.array([0,0,0],'f4')
    cam[1-ax]=sign if ax==1 else -sign
    idx=np.full((N*SS,N*SS),-1,'i2')
    zbuf=np.full(idx.shape,-100.,'f4')
    colors=np.ones((N*SS,N*SS,3),'f4')*255
    base=np.array([[227,234,229],[18,28,37],[213,224,221],[204,219,216],[188,204,205]]+[[45,60,65]]*(len(parts)-5),'f4')
    for y in range(0,N*SS,96):
        y2=min(N*SS,y+96)
        j,i=np.mgrid[y:y2,0:N*SS]
        ray=np.zeros((j.size,3),'f4')
        ray[:,ax]=sign*((i.ravel()+.5)/(SS*ppm)-76)
        ray[:,2]=origin-(j.ravel()+.5)/(SS*ppm)
        ray[:,1-ax]=cam[1-ax]*120
        hit=scene.run(ray,np.tile(-cam,(j.size,1)),output=1)
        g=hit['geomID'];valid=g>=0
        idx[y:y2]=g.reshape(i.shape)
        if not valid.any():continue
        d=zbuf[y:y2].reshape(-1);d[valid]=120-hit['tfar'][valid]
        n=hit['Ng'][valid].astype('f4')
        n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
        n*=np.where((n@cam)[:,None]<0,-1.,1.)
        nv=(n@cam).clip(0,1);nx=n[:,ax]*sign;ny=n[:,2]
        light=.62+.22*nv+.25*(-.48*nx+.67*ny+.56*nv).clip(0,1)
        light+=.027*np.maximum(-nx,0)
        C=(base[g[valid]]*light[:,None]).clip(0,247)
        glass=g[valid]==1
        C[glass]=np.array([14,23,31])+np.clip((ray[valid,2][glass]-55)/38,0,1)[:,None]*[8,12,15]
        colors[y:y2].reshape((-1,3))[valid]=C
    def aa(q):return cv2.resize(q,(N,N),interpolation=cv2.INTER_AREA)
    valid=idx>=0
    shade=aa(colors).round().astype('u1')
    dep=aa(np.where(valid,np.clip((zbuf+40)*3.05,1,255),0.)).round().astype('u1')
    # Retain subpixel coverage at silhouettes and a separate per-object label map.
    ident=idx[1::SS,1::SS].astype(np.int16)+1
    exterior=np.isin(idx,[0,1,2,3,4])
    head=aa(np.uint8(np.isin(idx,[0,1,2]))*255)
    body=aa(np.uint8(np.isin(idx,[3,4]))*255)
    glass=aa(np.uint8(idx==1)*255)
    masks=np.dstack([head,body,glass])
    u=(np.arange(N)+.5)/ppm-76;z=origin-(np.arange(N)+.5)/ppm
    sizes={}
    for key,mask in [('head',head),('body',body)]:
        j,i=np.where(mask>127)
        bbox=[float(v) for v in (u[min(i)]-1/12,z[max(j)]-1/12,u[max(i)]+1/12,z[min(j)]+1/12)]
        tb=m['outer'][key]['bounds']
        target=[min(sign*v[ax] for v in tb),tb[0][2],max(sign*v[ax] for v in tb),tb[1][2]]
        err=max(abs(x-y) for x,y in zip(bbox,target))
        assert err<.23,(view,key,err,bbox,target)
        sizes[key]=dict(raster_xz=np.round(bbox,4).tolist(),source_xz=np.round(target,4).tolist(),max_delta_mm=round(err,5))
    print(view,sizes, 'glass pixels',int((glass>127).sum()),flush=True)
    return dict(shaded=shade,depth=dep,classes=masks),sizes
projections={};audit={}
for k in ['front','left','back','right']:
    projections[k],audit[k]=project(k)
for pair,keys in [('core',['front','left']),('rear',['back','right'])]:
    for name in ['shaded','depth','classes']:
        save(pair+('-'+name if name!='shaded' else ''),np.hstack([projections[k][name] for k in keys]))
proof=dict(source=m['source'],scene=m['scene'],hashes={p.name:sha(p)for p in files},
           files={p.name:sha(p) for p in out.glob('*.png') if p.name.startswith(('core','rear'))},
           coordinates=m['coordinates'],orthographic=True,px_per_mm=ppm,axis_px=[456,1368],table_px=834,
           sampled_positions='pixel centres, 2x2 subsamples',views=a['views'],order=['front','left','back','right'],parts=parts,
           physicalGap=m['nominal_gap_mm'],newShape=False,measurements=audit,
           description='core 为真实正面与朝右侧面。rear 为真实背面与朝左侧面。深度越亮越靠近相机。classes 三通道依次为头部、底部、玻璃的可见投影覆盖率。')
(out/'proof.json').write_text(json.dumps(proof,indent=2,ensure_ascii=False),encoding='utf8')
