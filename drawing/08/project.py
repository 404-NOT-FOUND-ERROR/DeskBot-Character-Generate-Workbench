"""Run in headless Blender with the original S17 .blend open. Read only.
The two views share one calibrated orthographic camera, scale and baseline.
No carrier mesh, character, display artwork or stored guide is loaded into the render.
"""
from pathlib import Path
import bpy, json, math, hashlib
import numpy as np
from mathutils import Vector,Matrix

here=Path(__file__).resolve().parent
root=here.parents[1]
meta=json.loads((root/'assets/core.json').read_text(encoding='utf8'))
src=Path(bpy.data.filepath)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
if sha(src)!=meta['source_sha256']:raise ValueError('Original approved S17 is required')
source=bpy.data.scenes[meta['scene']]
bpy.context.window.scene=source
bpy.context.view_layer.update()
origin=Vector(meta['origin_in_blender'])
ref={}
for filename,key in [('s17.npz','s17_npz_sha256'),('s17_internals.npz','internals_sha256')]:
    file=root/'assets'/filename
    if sha(file)!=meta[key]:raise ValueError('Export and .blend must match')
    with np.load(file) as arc:ref.update({n:arc[n] for n in arc.files if n.endswith('_v')})
audit={}
for q in meta['components']:
    ob=source.objects[q['name']]
    a=np.empty(len(ob.data.vertices)*3,'f')
    ob.data.vertices.foreach_get('co',a)
    M=np.array(ob.matrix_world)
    w=a.reshape(-1,3)@M[:3,:3].T+M[:3,3]-np.array(meta['origin_in_blender'])
    target=ref[q['id']+'_v']
    err=np.max(np.linalg.norm(w-target,axis=1))
    if err>.0001:raise ValueError((ob.name,err))
    audit[q['id']]=dict(name=q['name'],vertices=len(w),max_export_delta_mm=round(float(err),7))
assert len(audit)==18

scene=bpy.data.scenes.new('S17 neutral reference')
bpy.context.window.scene=scene
scene.render.engine='CYCLES'
scene.cycles.samples=20
scene.cycles.use_denoising=True
scene.cycles.max_bounces=3
scene.cycles.diffuse_bounces=2
scene.cycles.glossy_bounces=1
try:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    prefs.get_devices()
    if any(d.type=='OPTIX' for d in prefs.devices):
        for d in prefs.devices:d.use=d.type=='OPTIX'
        scene.cycles.device='GPU'
except Exception:pass
scene.view_settings.view_transform='Standard'
scene.view_settings.look='None'
scene.render.dither_intensity=0
scene.render.resolution_percentage=100
scene.render.resolution_x=1824
scene.render.resolution_y=912
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.film_transparent=False
scene.render.image_settings.compression=70
scene.render.filter_size=.85
scene.world=bpy.data.worlds.new('Pure white field')
scene.world.use_nodes=True
nd=scene.world.node_tree.nodes
lk=scene.world.node_tree.links.new
world=nd.get('Background')
world.inputs[0].default_value=(1,1,1,1)
mix=nd.new('ShaderNodeMixRGB')
mix.inputs[1].default_value=(.34,.359,.38,1)
mix.inputs[2].default_value=(1.,1.,1.,1.)
lk(nd.new('ShaderNodeLightPath').outputs['Is Camera Ray'],mix.inputs[0])
lk(mix.outputs[0],world.inputs[0])

def finish(title,c,rough,reflect):
    mat=bpy.data.materials.new(title)
    mat.use_nodes=True
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Specular IOR Level'].default_value=reflect
    return mat
ceramic=finish('Uniform satin',(.535,.561,.568),.55,.18)
dark=finish('Bare display',(.004,.008,.015),.35,.07)
inner=finish('Internal reference',(.06,.07,.08),.56,.2)
def aim(ob,p):
    ob.rotation_euler=(Vector(p)-ob.location).to_track_quat('-Z','Y').to_euler()
def light(name,loc,size,energy,colour):
    lamp=bpy.data.lights.new(name,'AREA')
    lamp.shape='DISK';lamp.energy=energy;lamp.size=size;lamp.color=colour
    obj=bpy.data.objects.new(name,lamp)
    scene.collection.objects.link(obj)
    obj.location=loc;aim(obj,(0,0,63))
light('key',(183,217,251),280,632000,(1,.984,.951))
light('fill',(-160,188,119),211,195000,(.95,.974,1))
light('rim',(-12,-215,186),280,193000,(1,.986,.952))
cam=bpy.data.objects.new('Ortho',bpy.data.cameras.new('Ortho'))
cam.data.type='ORTHO'
cam.data.ortho_scale=304
cam.data.clip_end=2000
cam.location=(0,500,63)
aim(cam,(0,0,63))
scene.collection.objects.link(cam)
scene.camera=cam
for dx,angle in ((76,0),(-76,90)):
    pose=Matrix.Translation((dx,0,0))@Matrix.Rotation(math.radians(angle),4,'Z')@Matrix.Translation(-origin)
    for q in meta['components']:
        src_ob=source.objects[q['name']]
        # Instances point to the actual source mesh. Only the view transform and material are different.
        dest=bpy.data.objects.new(str(angle)+' '+q['name'],src_ob.data)
        scene.collection.objects.link(dest)
        dest.matrix_world=pose@src_ob.matrix_world
        if not dest.material_slots:
            # Never add a material slot to source data.
            if q['id'] in {'glass','front','rear','base','lid'}:raise ValueError(q['id'])
            continue
        mat=dark if q['id']=='glass' else ceramic if q['id'] in {'front','rear','base','lid'} else inner
        for slot in dest.material_slots:
            slot.link='OBJECT'
            slot.material=mat
        assert dest.data==src_ob.data
bpy.context.view_layer.update()
file=here/'S17-front-profile.png'
scene.render.filepath=str(file)
bpy.ops.render.render(write_still=True,scene=scene.name)
assert sha(src)==meta['source_sha256']
frame=meta['frame']
axis=np.array(frame['axes'])
center=np.array(frame['origin'])+axis[-1]*frame['glass_local_bounds'][1][2]
diam=np.ptp(np.array(frame['glass_local_bounds']),axis=0)[:2]
out=dict(source=src.name,scene=source.name,sha256=meta['source_sha256'],checked=audit,
    all_vertices=sum(v['vertices'] for v in audit.values()),file=file.name,png_sha256=sha(file),
    width_px=1824,height_px=912,px_per_mm=6,turntable_x_px=[456,1368],table_y_px=834,
    views=['front','profile_facing_right'],appearance='neutral materials, no active screen, white background',
    glass_center_mm=center.tolist(),tilt_deg=math.degrees(math.atan2(axis[-1,2],axis[-1,1])),
    glass_center_front_px=[456-center[0]*6,834-center[2]*6],
    glass_center_side_px=[1368+center[1]*6,834-center[2]*6],
    glass_diameters_front_px=[diam[0]*6,diam[1]*6*axis[1,2]],
    microphones_px=[[456-q['origin'][0]*6,834-q['origin'][2]*6] for q in frame['mic']],
    raw_seam_interval_y_px=[834-meta['outer']['head']['bounds'][0][2]*6,834-meta['outer']['body']['bounds'][1][2]*6],
    target_shell_seam_interval_y_px=[834-meta['guards']['split'][s]*6 for s in ('head_floor_z','body_top_z')])
(here/'source.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
print('Checked',out['all_vertices'],out['raw_seam_interval_y_px'],file, file.stat().st_size)
