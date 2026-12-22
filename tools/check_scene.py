"""Independent check of all 18 component vertex arrays in a saved and reopened assembly."""
import sys,json,bpy,numpy as np,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1];root=Path(bpy.data.filepath).parent
public = root.resolve() == (R/'jobs/rain-09/review').resolve()
source_dir = R/'tests/rain-09' if public else root
if not __debug__:raise RuntimeError('Scene comparison needs Python assertions')
src=json.loads((R/'assets/core.json').read_text(encoding='utf8'))
ref=dict(np.load(R/'assets/s17.npz'))
ref.update(dict(np.load(R/'assets/s17_internals.npz')))
s=bpy.context.scene
for c in s.collection.children:
    if c.name.startswith('08'):c.hide_viewport=False
s.frame_set(1)
bpy.context.view_layer.update()
def world_v(o):
    a=np.empty(len(o.data.vertices)*3,dtype=np.float32)
    o.data.vertices.foreach_get('co',a)
    t=np.array(o.matrix_world)
    return a.reshape(-1,3)@t[:3,:3].T+t[:3,3]
table={}
for c in src['components']:
    o=s.objects[c['name']]
    a=world_v(o);v=ref[c['id']+'_v']
    assert a.shape==v.shape,(c['name'],a.shape,v.shape)
    err=np.linalg.norm(a-v,axis=1).max()
    assert err<.00005,(c['name'],err)
    table[c['id']]={'n':len(v),'max_error_mm':round(float(err),7)}
records={}
still=s.get('静态试装',False)
assert not any('胸饰' in o.name or '磁吸滑块' in o.name for o in s.objects)
assert not any('原滑块' in c.name for c in s.collection.children)
spec=json.loads((source_dir/'scene.json').read_text(encoding='utf8'))
for obj in spec['objects']:
    if obj['kind'] in ('body','head','mag','pin'):
        v=world_v(s.objects[obj['name']])
        with np.load(source_dir/obj['npz']) as data:assert np.max(np.abs(v-data['v']))<.00005
sockets=[o['name'] for o in spec['objects'] if '内嵌磁铁' in o['name']]
if still:assert len(bpy.data.actions)==0
for f in ([1] if still else [1,30,60,90,118,191,230]):
    s.frame_set(f);bpy.context.view_layer.update()
    row={k:np.array(s.objects[k].matrix_world).round(6).tolist() for k in ['头套前片','头套后片','衣身前片','衣身后片'] if k in s.objects}
    if f in (1,118):assert all(np.allclose(p,np.eye(4),atol=.0002) for p in row.values()),(f,row)
    records[f]=row
if not still:
    assert records[230]['衣身前片'][1][3]>50
    assert records[230]['头套后片'][1][3]<-50
report={'original_component_alignment':table,'alignment_ok':True,'no_external_slider':True,'socket_count':len(sockets),'shell_object_match':True,'still':bool(still),'timeline':records,'assembly_sha256':hashlib.sha256((root/'assembly.blend').read_bytes()).hexdigest()}
if public:
    assert Path(bpy.data.filepath).name=='assembly.blend'
    saved=json.loads((root/'scene_check.json').read_text(encoding='utf8'))
    assert len(spec['objects'])==27 and len(table)==18
    assert sum(x['n'] for x in table.values())==465461
    assert {str(k) for k in records}==set(saved['timeline'])
    for frame,vals in records.items():
        ref=saved['timeline'][str(frame)]
        assert set(vals)==set(ref) and len(vals)==4
        for name,matrix in vals.items():
            assert np.allclose(matrix,ref[name],atol=.00005,rtol=0), (frame,name)
    for key in ('assembly_sha256','no_external_slider','alignment_ok','shell_object_match','still','socket_count'):
        assert report[key]==saved[key], key
    print('Archived sample verified against 465461 core vertices and',len(records),'timeline positions')
else:
    (root/'scene_check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('ALIGNED',len(table),'PASS')
