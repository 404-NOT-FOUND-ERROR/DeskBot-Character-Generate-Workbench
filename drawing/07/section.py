"""Collect frontmost extents of the existing universal mechanical shell, NOT character geometry."""
from pathlib import Path
import numpy as np,json,hashlib
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
d=Path(__file__).resolve().parent; root=d.parents[1]
p=json.loads((d/'plates/record.json').read_text(encoding='utf8'))
a=json.loads((root/'guides/anchors.json').read_text(encoding='utf8'))
scene=EmbreeScene();keep=[];digests={}
for name in ('head','body'):
    fn=root/'guides'/(name+'.npz')
    digests[name]=hashlib.sha256(fn.read_bytes()).hexdigest()
    with np.load(fn) as mesh:
        v=np.ascontiguousarray(mesh['v'],dtype=np.float32)
        f=np.ascontiguousarray(mesh['f'],dtype=np.int32)
    keep.append((v,f,TriangleMesh(scene,v,f)))
N=p['cell'];j,i=np.indices([N,N])
rows=[]
for side in p['views']:
    ax,s=a['views'][side];origin=np.zeros((N*N,3),dtype='f4')
    origin[:,ax]=s*((i.ravel()+.5-p['axis'])/p['scale'])
    origin[:,2]=(p['table']-j.ravel()-.5)/p['scale']
    origin[:,1-ax]=120*(s if ax==1 else -s)
    direction=np.zeros_like(origin);direction[:,1-ax]=-origin[:,1-ax]/120
    hit=scene.run(origin,direction,output=1)['geomID'].reshape(N,N)>=0
    rows.append([[int(m.argmax()),int(N-1-m[::-1].argmax())] if m.any() else None for m in hit])
out={'source':digests,'views':p['views'],'rows':rows,'screen':a['screen'],'tilt':a['tilt'],'rotationalSeam':a['keep_out']['split']}
(d/'plates/sections.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf8')
