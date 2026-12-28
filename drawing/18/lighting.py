"""Blender helper. Read corner normals from the shipped file in its neutral pose."""
from pathlib import Path
import json,hashlib
import bpy,numpy as np
p=Path(bpy.data.filepath).resolve()
scene=bpy.context.scene
scene.frame_set(1)
spec=json.loads((p.parent/'scene.json').read_text(encoding='utf8'))
repo=Path(__file__).resolve().parents[2]
core=json.loads((repo/'assets/core.json').read_text(encoding='utf8'))
rows={}
for item in spec['objects']+core['components']:
    mesh=scene.objects.get(item['name'])
    if mesh is None or mesh.type!='MESH':continue
    name=item['id']
    data=mesh.data
    normals=np.empty((len(data.loops),3),np.float32)
    data.corner_normals.foreach_get('vector',normals.ravel())
    indices=np.empty(len(data.loops),np.int32)
    data.loops.foreach_get('vertex_index',indices)
    assert np.isfinite(normals).all()
    rows[name+'_ids']=indices
    rows[name+'_n']=np.rint(np.clip(normals,-1.,1.)*32767).astype(np.int16)
rows['source']=hashlib.sha256(p.read_bytes()).hexdigest()
np.savez_compressed(p.parent/'lighting.npz',**rows)
