"""Audit the actual exported STL triangle soup reloaded by the pipeline using Blender BVHs."""
import sys,json,numpy as np,bpy,hashlib
from pathlib import Path
from mathutils.bvhtree import BVHTree
from mathutils import Matrix
folder=Path(sys.argv[sys.argv.index('--')+1]).resolve()
parts=json.loads((folder/'parts.json').read_text(encoding='utf8'))
records={}
raw=np.load(Path(__file__).resolve().parents[1]/'assets/s17.npz')
refs={}
def bvh(v,f):
    return BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True,epsilon=0)
for name in ['front','rear','glass','base','lid']:
    refs[name]=bvh(raw[name+'_v'],raw[name+'_f'])
for key,data in parts.items():
    p=folder/data['file'];file=p.read_bytes()
    assert hashlib.sha256(file).hexdigest()==data['sha256']
    dtype=np.dtype([('n','<3f4'),('v','<9f4'),('attr','<u2')])
    coords=np.frombuffer(file,offset=84,dtype=dtype)['v'].reshape(-1,3)
    v,ids=np.unique(coords,axis=0,return_inverse=True)
    f=ids.reshape(-1,3)
    t=np.array(data['to_design'])
    v=v@t[:3,:3].T+t[:3,3]
    tree=bvh(v,f)
    hits=np.array([(a,b) for a,b in tree.overlap(tree) if a<b],dtype=int)
    if len(hits):
        hits=hits[~(f[hits[:,0]][:,:,None]==f[hits[:,1]][:,None,:]).any(axis=(1,2))]
    record=dict(non_adjacent_self_pairs=len(hits),first_pairs=hits[:6].tolist(),original_contact_pairs={})
    if key.startswith(('head_','body_')):
        for obj,ref in refs.items():record['original_contact_pairs'][obj]=len(tree.overlap(ref))
    records[key]=record
out=dict(parts=records,passed=all(v['non_adjacent_self_pairs']==0 and not any(v['original_contact_pairs'].values()) for v in records.values()),blender=bpy.app.version_string)
(folder/'audit.json').write_text(json.dumps(out,indent=2),encoding='utf8')
print(out['passed'])
