"""Read only the approved original S17 assembly in Blender. No generated shell, extra mesh or facial graphics."""
from pathlib import Path
import bpy, json, math, hashlib, sys
import numpy as np
from mathutils import Vector,Matrix

here=Path(__file__).resolve().parent
flat45='--right-front-45' in sys.argv
if flat45:
    here=here.parent/'14'
    here.mkdir(exist_ok=True)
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
scene.cycles.samples=28
scene.cycles.use_denoising=False
scene.cycles.use_auto_tile=True
scene.cycles.tile_size=256
scene.cycles.max_bounces=3
scene.cycles.diffuse_bounces=2
scene.cycles.glossy_bounces=1
scene.cycles.device='CPU'
scene.view_settings.view_transform='Standard'
scene.view_settings.look='None'
scene.render.dither_intensity=0
scene.render.resolution_percentage=100
scene.render.resolution_x=1024
scene.render.resolution_y=1024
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

yaw,el,radius=34.,11.,315.
if flat45:yaw,el,radius=45.,0.,376.
a,e=math.radians(yaw),math.radians(el)
target=Vector((0,0,58.5))
cam=bpy.data.objects.new('S17 perspective',bpy.data.cameras.new('S17 lens'))
cam.data.type='PERSP'
cam.data.lens=84. if flat45 else 70.
cam.data.sensor_width=36.
cam.data.sensor_fit='HORIZONTAL'
cam.data.clip_end=2000
cam.location=target+radius*Vector((math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e)))
aim(cam,target)
scene.collection.objects.link(cam)
scene.camera=cam
pose=Matrix.Translation(-origin)
for q in meta['components']:
    src_ob=source.objects[q['name']]
    # Instances point to the actual source mesh. Only the view transform and material are different.
    dest=bpy.data.objects.new('projection '+q['name'],src_ob.data)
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
file=here/('S17-right-front-45.png' if flat45 else 'core.png')
scene.render.filepath=str(file)
bpy.ops.render.render(write_still=True,scene=scene.name)
assert sha(src)==meta['source_sha256']
rim=json.loads((here.parent/'06/rim.json').read_text(encoding='utf8'))
assert rim['hashes'][src.name]==meta['source_sha256']
poly=ref['front_v'][rim['vertex_ids']]
np.testing.assert_allclose(np.c_[456-6*poly[:,0],834-6*poly[:,2]],rim['projected_rim_px'],atol=.001)
W=scene.render.resolution_x
import bpy_extras.object_utils as objutils
def conv(p):
    q=objutils.world_to_camera_view(scene,cam,Vector(p))
    return [q[0]*W,(1-q[1])*W]
def outline(arr):return np.round([conv(p) for p in arr],4).tolist()
f=meta['frame']
X,U,A=np.array(f['axes'])
centre=np.array(f['origin'])+A*f['glass_local_bounds'][1][2]
rim3=outline(poly)
# Perspective transform of the real physical glass. Local x points to the viewer's right, y up.
def point(x,y):return centre-x*X+y*U
theta=np.arange(360)*np.pi/180
rad=np.ptp(np.array(f['glass_local_bounds']),axis=0)[:2]/2
glass=outline([point(x,y) for x,y in zip(rad[0]*np.cos(theta),rad[1]*np.sin(theta))])
def circle(m):
    d=np.array(m['direction']);d/=np.linalg.norm(d)
    tangent=np.cross(d,[0,1,0]);tangent/=np.linalg.norm(tangent)
    ring=np.outer(np.cos(theta),tangent)+np.outer(np.sin(theta),np.cross(d,tangent))
    return outline(m['origin']+ring*m['diameter_mm']/2)
optical=np.array(cam.matrix_world.inverted())
K=W*cam.data.lens/cam.data.sensor_width
P=np.array([[K,0,-W/2,0],[0,-K,-W/2,0],[0,0,-1,0]])@optical
test=np.c_[poly,np.ones(len(poly))]@P.T
assert np.max(abs(test[:,:2]/test[:,2:3]-rim3))<.01
out=dict(source=src.name,sha256=sha(src),scene=source.name,checked=audit,vertices=sum(q['vertices'] for q in audit.values()),
    camera=dict(model='perspective',azimuth=yaw,elevation=el,focal_mm=cam.data.lens,sensor_mm=36,mm_from_target=radius,
    position=list(cam.location),lookat=list(target),P=P.tolist()),size=W,render_sha256=sha(file),
    rim=rim3,glass=glass,down_seam_mm=meta['outer']['body']['bounds'][1][2],up_seam_mm=meta['outer']['head']['bounds'][0][2],
    glass_center_mm=centre.tolist(),screen_right=(-X).tolist(),screen_up=U.tolist(),radius=rad.tolist(),
    mic=[dict(center=conv(m['origin']),rim=circle(m)) for m in sorted(f['mic'],key=lambda q:-q['origin'][0])],
    centre_px=conv(centre),origin_px=conv([0,0,0]),joint_px=conv([0,0,40.44]))
(here/'projection.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf8')
print('S17, verified and projected',out['vertices'],out['centre_px'],file)
