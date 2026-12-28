"""Compare a released Blender assembly against the approved S17 at rest. Read-only."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys
import bpy
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def check(ok,why):
    if not ok:raise ValueError(why)

def extract(scene,components,origin):
    bpy.context.window.scene=scene
    bpy.context.view_layer.update()
    result={}
    for spec in components:
        obj=scene.objects[spec['name']]
        xyz=np.empty((len(obj.data.vertices),3),np.float32)
        obj.data.vertices.foreach_get('co',xyz.ravel())
        matrix=np.asarray(obj.matrix_world)
        obj.data.calc_loop_triangles()
        f=np.empty((len(obj.data.loop_triangles),3),np.int32)
        obj.data.loop_triangles.foreach_get('vertices',f.ravel())
        result[spec['id']]=(xyz@matrix[:3,:3].T+matrix[:3,3]-origin,f)
    return result

def compare(assembly):
    core=json.loads((ROOT/'assets/core.json').read_text(encoding='utf8'))
    src=Path(bpy.data.filepath)
    original=digest(src)
    check(original==core['source_sha256'],'The original S17 drawing is required')
    target=digest(assembly)
    check(target==json.loads((HERE/'evidence/public-scene.json').read_text(encoding='utf8'))['public'],
          'The released Blender assembly is required')
    a=extract(bpy.data.scenes[core['scene']],core['components'],np.array(core['origin_in_blender']))
    bpy.ops.wm.open_mainfile(filepath=str(assembly),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    scene.frame_set(1)
    b=extract(scene,core['components'],np.zeros(3))
    rows={}
    for spec in core['components']:
        key=spec['id']
        v0,f0=a[key]
        v1,f1=b[key]
        check(v0.shape==v1.shape and len(v1)==spec['count'],key+' vertex count')
        error=float(np.linalg.norm(v1-v0,axis=1).max())
        check(error<.00005,key+' vertex positions')
        # tools/scene.py may reverse the original screen normals for display.
        # Allow this one exact reversal only, preserving triangle and vertex order.
        reverse=key=='glass' and np.array_equal(f0[:,::-1],f1)
        check((reverse or np.array_equal(f0,f1)) and hashlib.sha256(f0.tobytes()).hexdigest()==spec['topology_sha256'],
              key+' indexed triangle mismatch')
        rows[key]=dict(vertices=len(v0),triangles=len(f0),max_error_mm=round(error,9),
                       same_triangle_vertices=True,display_winding_reversed=reverse)
    check(len(rows)==18 and digest(src)==original and digest(assembly)==target,'Input changed')
    return dict(original=original,assembly=target,frame=1,components=rows,vertices=sum(x['vertices'] for x in rows.values()),
                triangles=sum(x['triangles'] for x in rows.values()),maximum_world_error_mm=max(x['max_error_mm'] for x in rows.values()))

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    result=compare(Path(args[0]).resolve())
    if len(args)>1:
        output=Path(args[1])
        check(output.suffix=='.json','Choose a JSON report path')
        output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n')
    print('CORE CHECK',result['vertices'],result['triangles'],result['maximum_world_error_mm'])