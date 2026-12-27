"""Blender headless — a clean assembly scene, with non-print layers separated."""
import bpy, math, numpy as np, json, sys, os, argparse
from pathlib import Path
from mathutils import Vector,Matrix
from math import radians,sin,cos,pi
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'tools'))
from matte import tint,view_color,set_color
read=lambda p:json.loads(Path(p).read_text(encoding='utf8'))
args=sys.argv[sys.argv.index('--')+1:]
parser=argparse.ArgumentParser()
parser.add_argument('folder')
parser.add_argument('--save',action='store_true')
parser.add_argument('--resolution',type=int,default=800)
parser.add_argument('--samples',type=int,default=10)
parser.add_argument('--views',default='hero,rear,inside')
parser.add_argument('--style',default='studio')
parser.add_argument('--raw',action='store_true')
opt=parser.parse_args(args)
root=Path(opt.folder).resolve()
spec=read(root/'scene.json')
src=read(R/'assets/core.json')
opt.raw=spec.get("id")=="raw" or opt.raw; bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='DeskBot · '+spec['title']
s.unit_settings.system='METRIC'
s.unit_settings.length_unit='MILLIMETERS'
s.unit_settings.scale_length=.001
s.render.fps=24
still=spec.get('still',False)
s.frame_start=1;s.frame_end=1 if still else 230
s['静态试装']=still
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.render.engine='CYCLES'
s.cycles.samples=opt.samples;s.cycles.use_denoising=True
s.cycles.max_bounces=5
s.cycles.diffuse_bounces=3
s.cycles.glossy_bounces=2
s.cycles.use_adaptive_sampling=True
s.cycles.adaptive_threshold=.03
s.render.use_persistent_data=True
s.render.resolution_percentage=100
s.view_settings.exposure=-.08
if opt.style=='neutral':
    s.view_settings.look='None'
    s.view_settings.view_transform='Khronos PBR Neutral'
    s.view_settings.exposure=-.35
import os
s.cycles.device='CPU'
if hasattr(s.cycles,'denoising_use_gpu'):s.cycles.denoising_use_gpu=False
if os.environ.get('S17_CPU_ONLY')!='1':
    try:
        p=bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type='OPTIX';p.get_devices()
        if any(d.type=='OPTIX' for d in p.devices):
            for d in p.devices:d.use=d.type=='OPTIX'
            s.cycles.device='GPU'
    except Exception as e:print('cycles device',e)
def coll(name):
    c=bpy.data.collections.new(name);s.collection.children.link(c);return c
def empty(name,col,parent=None):
    o=bpy.data.objects.new(name,None);col.objects.link(o);o.empty_display_size=4;o.parent=parent;return o
rig=coll('00 · 装拆与偏航')
head=coll('01 · 头套 · 可打印')
body=coll('02 · 衣身 · 可打印')
acc=coll('03 · 定位销 · 可打印')
corecol=coll('04 · 方案 17 内核 · 只读参照')
hw=coll('05 · 闭合及内嵌识别磁铁 · 不打印')
lcd=coll('06 · 屏幕表情 · 不打印')
stage=coll('07 · 摄影棚')
rootH=empty('头部偏航 · 绕 Z',rig)
roots={'head':rootH,'body':None}
def rgb(v):
    h=v.strip('#')
    def conv(v):return ((v+.055)/1.055)**2.4 if v>.04045 else v/12.92
    return tuple(conv(int(h[i:i+2],16)/255) for i in (0,2,4))+(1,)
mats={}
def mat(color,kind='shell'):
    k=(color,kind)
    if k in mats:return mats[k]
    a=bpy.data.materials.new(kind+' '+color)
    a.diffuse_color=rgb(color);a.use_nodes=True
    bs=a.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=rgb(color)
    bs.inputs['Roughness'].default_value={'shell':.39,'core':.41,'metal':.27,'glass':.29,'eyes':.35}.get(kind,.62)
    if color=="#75C5E9":
        bs.inputs["Roughness"].default_value=.20
        bs.inputs["Coat Weight"].default_value=.44
    if kind=="metal":bs.inputs['Metallic'].default_value=.75
    if kind=='glass':
        bs.inputs['Specular IOR Level'].default_value=.16
        bs.inputs['Roughness'].default_value=.19
        # A very soft reflection in the upper curve of the real glass.
        nodes=a.node_tree.nodes;links=a.node_tree.links
        xyz=nodes.new('ShaderNodeTexCoord')
        grad=nodes.new('ShaderNodeVectorMath');grad.operation='DOT_PRODUCT'
        grad.inputs[1].default_value=(.38,0.,.81)
        ramp=nodes.new('ShaderNodeValToRGB')
        c=ramp.color_ramp;c.interpolation='EASE'
        c.elements[0].position=.24;c.elements[0].color=rgb('#090B18')
        c.elements[1].position=1.;c.elements[1].color=rgb('#262C47')
        e=c.elements.new(.87);e.color=rgb('#101422')
        links.new(xyz.outputs['Generated'],grad.inputs[0]);links.new(grad.outputs['Value'],ramp.inputs[0]);links.new(ramp.outputs['Color'],bs.inputs['Base Color'])
        xyz.location=(-800,500);grad.location=(-570,500);ramp.location=(-330,500)
    if kind=='shell':bs.inputs['Specular IOR Level'].default_value=.26
    if kind=='eyes':
        bs.inputs['Emission Color'].default_value=rgb(color)
        bs.inputs['Emission Strength'].default_value=2.5
    mats[k]=a
    return a
def make(name,v,f,col,materials,indices=None,parent=None):
    mesh=bpy.data.meshes.new(name)
    mesh.vertices.add(len(v));mesh.vertices.foreach_set('co',np.ascontiguousarray(v,dtype=np.float32).ravel())
    mesh.loops.add(f.size);mesh.loops.foreach_set('vertex_index',np.ascontiguousarray(f,dtype=np.int32).ravel())
    mesh.polygons.add(len(f));mesh.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype=np.int32))
    for m in materials:mesh.materials.append(m)
    if indices is not None:mesh.polygons.foreach_set('material_index',np.asarray(indices,dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool))
    mesh.set_sharp_from_angle(angle=radians(36))
    ob=bpy.data.objects.new(name,mesh);col.objects.link(ob);ob.parent=parent;ob.color=materials[0].diffuse_color
    return ob
coreMesh=np.load(R/'assets/s17.npz')
coreobjs=[]
for q in ([] if opt.raw else src['components']):
    id=q['id']
    if id+'_v' not in coreMesh:continue
    typ='glass' if id=='glass' else ('metal' if id.startswith('mag_') else 'core')
    cc={'glass':'#131420','front':'#D6D1C7','rear':'#B0B4BD','base':'#AFAEB4','lid':'#B9BBC1'}.get(id,'#9fadb0')
    v=coreMesh[id+'_v'];f=coreMesh[id+'_f']
    if id=='glass' and np.mean(np.cross(v[f[:100,1]]-v[f[:100,0]],v[f[:100,2]]-v[f[:100,0]])@np.asarray(src['frame']['axes'][2]))<0:
        f=f[:,::-1]
    obj=make(q['name'],v,f,corecol,[mat(cc,typ)],parent=roots[q['group']])
    obj.hide_select=True
    coreobjs.append(obj)
# The hidden internals use baked world coordinates just like the seven outer references.
if opt.save:
    inside=coll('08 · 原内核组件 · 内部对照')
    with np.load(R/'assets/s17_internals.npz') as srcInside:
        for q in ([] if opt.raw else src['components']):
            id=q['id']
            if not id.startswith('internal_'):continue
            parent=rootH if q['group']=='head' or id in ('internal_11','internal_12','internal_15') else None
            obj=make(q['name'],srcInside[id+'_v'],srcInside[id+'_f'],inside,
                     [mat(c,'core') for c in q['colors']],srcInside[id+'_mat'],parent)
            obj.hide_select=True
    inside.hide_viewport=True;inside.hide_render=not bool(spec.get('display_atlas'))
parts=[]; keyed=[]
for item in spec['objects']:
    a=np.load(root/item['npz'])
    group=item['group'];kind=item['kind']
    col={'head':head,'body':body,'pin':acc,'mag':hw,'screen':lcd}[kind]
    materials=[mat(c,{'mag':'metal','screen':'eyes'}.get(kind,'shell')) for c in item['colors']]
    ob=make(item['name'],a['v'],a['f'],col,materials,a['labels'] if 'labels' in a else None,roots.get(group))
    parts.append((ob,item))
    if 'paint' in item:
        tint(ob,item,root)
        if item['paint'].get('finish')=='matte':
            shader=bpy.data.materials['色稿 · '+item['name']].node_tree.nodes.get('Principled BSDF')
            shader.inputs['Roughness'].default_value=.57
            shader.inputs['Coat Weight'].default_value=.012
            shader.inputs['Specular IOR Level'].default_value=.21
    if 'projection' in item:
        colors=np.load(root/item['projection'])['color'].astype('f4')/255.
        linear=np.where(colors<=.04045,colors/12.92,((colors+.055)/1.055)**2.4)
        set_color(ob.data,linear)
        material=mat('#DAD7CF').copy()
        material.name='色稿 · '+item['name']
        bs=material.node_tree.nodes.get('Principled BSDF')
        source=material.node_tree.nodes.new('ShaderNodeVertexColor')
        source.layer_name='样机色';source.location=(-360,185)
        material.node_tree.links.new(source.outputs['Color'],bs.inputs['Base Color'])
        ob.data.materials[0]=material
    ob['打印件']=kind not in ('mag','screen')
    if kind=='screen':
        ob.hide_select=True
        if spec.get('blank_window',False):
            ob.hide_render=True
            ob.hide_viewport=True
    if item.get('delta') and not still:
        a,b=item.get('frames',[128,180])
        ob.location=(0,0,0);ob.keyframe_insert(data_path='location',frame=a)
        ob.location=tuple(item['delta']);ob.keyframe_insert(data_path='location',frame=b)
        keyed.append(ob)
for frame,yaw in ([] if still else [(1,0),(30,-50),(60,0),(90,50),(118,0)]):
    rootH.rotation_euler[2]=radians(yaw);rootH.keyframe_insert(data_path='rotation_euler',frame=frame)
for title,frame in ([] if still else [('装好',1),('转动',30),('回正',118),('拆头套',155),('拆衣身',195),('分件',230)]):
    s.timeline_markers.new(title,frame=frame)
s.frame_set(1)
world=bpy.data.worlds.new('柔暖灰天光');s.world=world;world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.90,.89,1.,1)
world.node_tree.nodes.get('Background').inputs[1].default_value=.33
tree=world.node_tree
bg_node=tree.nodes.get('Background')
path=tree.nodes.new('ShaderNodeLightPath')
dome=tree.nodes.new('ShaderNodeBackground')
dome.inputs['Color'].default_value=(.89,.897,.98,1)
dome.inputs['Strength'].default_value=1.76
mix=tree.nodes.new('ShaderNodeMixShader')
tree.links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
tree.links.new(bg_node.outputs[0],mix.inputs[1])
tree.links.new(dome.outputs[0],mix.inputs[2])
tree.links.new(mix.outputs[0],tree.nodes.get('World Output').inputs['Surface'])
def aim(o,at):
    o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,pos,max_w,r,color):
    a=bpy.data.lights.new(name,'AREA');a.energy=max_w;a.shape='DISK';a.size=r;a.color=color
    o=bpy.data.objects.new(name,a);stage.objects.link(o);o.location=pos;aim(o,[0,0,52])
light('左上柔光',(151,122,238),651000,132,(1,.94,.86))
light('右侧柔光',(-139,146,119),182000,141,(.83,.91,1))
light('轮廓光',(-44,-106,193),518000,103,(1,.92,.81))
light('前侧反光板',(10,186,21),64000,165,(1,.85,.81))
bg=make('地面',np.array([[-3000,-3000,-.05],[3000,-3000,-.05],[3000,3000,-.05],[-3000,3000,-.05]]),np.array([[0,1,2],[0,2,3]]),stage,[mat('#F0EEF8','ground')])
ground=bg.data.materials[0].node_tree.nodes.get('Principled BSDF')
ground.inputs['Emission Color'].default_value=(.82,.80,1.,1.)
ground.inputs['Emission Strength'].default_value=.21
cam=bpy.data.objects.new('产品相机',bpy.data.cameras.new('产品相机'));stage.objects.link(cam);s.camera=cam
cam.data.type='ORTHO';cam.data.clip_end=5000
def camera(vec,center,scale,ratio=1):
    cam.location=Vector(center)+Vector(vec);aim(cam,center);cam.data.ortho_scale=scale
    s.render.resolution_x=round(opt.resolution*ratio);s.render.resolution_y=opt.resolution
height=max([100]+[z[2] for ob,item in parts for z in ob.bound_box if item['kind']=='head'])
bpy.context.view_layer.update()
height=max([100]+[z[2] for ob,item in parts for z in ob.bound_box if item['kind']=='head'])
scale=max(height*1.21,136)
camera(((-104 if spec["id"]=="whale" else 95),256,67),(-9 if spec["id"]=="whale" else 0,1,height*.488),scale*1.055)
def frame_scene(vec,ratio,extra=1.11):
    # Set the crop from the current, fully evaluated positions, including detached accessories.
    bpy.context.view_layer.update()
    rot=(-Vector(vec)).to_track_quat('-Z','Y')
    xyz=np.vstack([[tuple(rot.inverted()@(ob.matrix_world@Vector(v))) for v in ob.bound_box] for ob in list(coreobjs)+[q[0] for q in parts] if not ob.hide_render])
    pivot=rot@Vector((xyz.max(0)+xyz.min(0))/2)
    size=max(np.ptp(xyz[:,0]),np.ptp(xyz[:,1])*ratio)*extra
    camera(vec,pivot,size,ratio)
s.render.film_transparent=False
stage.hide_viewport=True
height=144.
scale=166.
high=spec.get('head') in ('whale','beacon')
hero_pivot=(3.2 if spec.get('head')=='whale' else 0.,0.,71.5 if high else 66.)
hero_scale=171. if high else 161.
camera((107,300,87),hero_pivot,hero_scale)
s['工艺说明']='颜色仅用于涂装预演。原位保留 18 件 S17 部件，内核与磁铁不入打印件。'
atlas_view=None
if spec.get('display_atlas'):
    from screen_atlas import bind
    atlas_view=bind(s,root,spec,src,bg,ground)
    camera((89,300,84),(0,0,63.),151.)
if opt.save:
    for ob in s.objects:
        if ob.type=='MESH' and not ob.name=='地面':view_color(ob)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.shading.type='SOLID';space.shading.color_type='VERTEX';space.shading.light='STUDIO'
            space.overlay.show_overlays=False;space.clip_end=2000;space.clip_start=.1
            v=space.region_3d;v.view_perspective='ORTHO';v.view_location=(0,0,height*.5)
            v.view_rotation=cam.rotation_euler.to_quaternion();v.view_distance=height*1.36
            if atlas_view:
                space.shading.type='MATERIAL'
                v.view_location=(0,0,63.);v.view_distance=161.
    original=(cam.location.copy(),cam.rotation_euler.copy(),cam.data.ortho_scale)
    for frame in ([] if still else [1,102,156,230]):
        s.frame_set(frame)
        if frame==1 or frame==102:
            cam.location,cam.rotation_euler,cam.data.ortho_scale=original
        else:
            s.frame_set(1 if still else 230);frame_scene((305,144,131),1.0)
        cam.keyframe_insert(data_path='location',frame=frame)
        cam.keyframe_insert(data_path='rotation_euler',frame=frame)
        cam.data.keyframe_insert(data_path='ortho_scale',frame=frame)
    s.frame_set(1)
    s.render.filepath='//study/' if still else '//animation/deskbot-'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'assembly.blend'),compress=True)
    cam.animation_data_clear();cam.data.animation_data_clear()
for view in opt.views.split(','):
    if not view:continue
    if opt.style=='neutral':
        # Match the original grey-model reference when doing a geometry comparison.
        grey=view.startswith('clay')
        s.view_settings.look='None'
        s.view_settings.view_transform='AgX' if grey else 'Khronos PBR Neutral'
        if grey:s.view_settings.look='AgX - Medium High Contrast'
        s.view_settings.exposure=-.08 if grey else -.35
    bg.visible_camera=view!='cover'
    s.render.film_transparent=view=='cover'
    s.render.image_settings.color_mode='RGBA' if view=='cover' else 'RGB'
    s.frame_set(1);corecol.hide_render=lcd.hide_render=hw.hide_render=False
    for ob,item in parts:
        ob.hide_render=bool(spec.get('blank_window') and item['kind']=='screen')
        if still:ob.location=tuple(item.get('delta') or [0,0,0]) if view in ('explode','inside') else (0,0,0)
    if view in ('hero','cover'):camera(((-104 if spec["id"]=="whale" else 95),256,67),(-9 if spec["id"]=="whale" else 0,1,height*.488),scale*1.055)
    s.view_layers[0].material_override=None
    for ob,item in parts:
        if item['kind'] in ('head','body') and ('paint' in item or 'projection' in item):
            ob.data.materials[0]=mat("#C4C2BA") if view.startswith('clay') else bpy.data.materials['色稿 · '+item['name']]
    if view in ('hero','cover','clay'):camera((107,300,87),hero_pivot,hero_scale)
    if view in ('front','clay-front'):camera((0,260,0),(0,0,72.),166)
    if view=='interior':
        for ob,item in parts:
            ob.hide_render=item['id']!='body_front' and not item['id'].startswith(('body_id_','body_mag_front'))
        corecol.hide_render=lcd.hide_render=True
        camera((0,-255,40),(0,17,20),94)
    if view=='rear':camera((-36,-260,43),(0,0,72.),168)
    if view in ('back','clay-back'):camera((0,-260,0),(0,0,72.),166)
    if view in ('side','clay-side'):camera((245,0,0),(0,-6,72.),166)
    if view=='mirror':camera((-245,0,0),(0,-6,72.),166)
    if view=='quarter':camera((-177,247,75),(0,0,72.),169)
    if view=='brow':camera((147,247,110),(0,1,83.5),115)
    if view=='detail':camera((-73,-244,44),(0,-30,62.),97)
    if view in ('front','clay-front','back','clay-back','side','clay-side','mirror','brow','detail','rear','interior'):bg.visible_camera=False
    if view=='inside':
        s.frame_set(1 if still else 230);corecol.hide_render=lcd.hide_render=True
        for ob,item in parts:
            if item['kind']=='screen':ob.hide_render=True
        frame_scene((238,92,127),1.47)
    if view=='explode':
        s.frame_set(1 if still else 230);frame_scene((315,125,125),1.46)
    if opt.style=='solid':
        s.render.engine='BLENDER_WORKBENCH';sh=s.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_shadows=True
    s.render.filepath=str(root/(view+'.png'))
    if view not in ("hero","clay"):
        s.render.resolution_percentage=92
        s.cycles.samples=min(opt.samples,18)
    else:
        s.render.resolution_percentage=100
        s.cycles.samples=opt.samples
    if view in ('front','left','back','right','clay-front','clay-left','clay-back','clay-right'):
        bg.visible_camera=False
        camera({'front':(0,260,0),'left':(260,0,0),'back':(0,-260,0),'right':(-260,0,0)}[view.split('-')[-1]],(0,0,62.),152.)
        dome.inputs['Color'].default_value=(1.,1.,1.,1.)
        dome.inputs['Strength'].default_value=25.
        s.render.resolution_percentage=100
    elif view=='hero' and spec['id']=='guide':
        camera((140,288,65),(0,0,60),143.)
    if atlas_view:
        if opt.save:inside.hide_render=corecol.hide_render
        atlas_view(view,camera,dome)
    if view in ('intent45','clay-intent45'):
        # The fifth view is not a fifth input to the local reconstruction.
        # Compare with the approved perspective artwork without refitting the camera.
        rec=json.loads((Path(__file__).resolve().parents[1]/'drawing/14/projection.json').read_text(encoding='utf8'))['camera']
        cam.data.type='PERSP'
        cam.data.lens=rec['focal_mm']
        cam.data.sensor_width=rec['sensor_mm']
        cam.data.sensor_fit='HORIZONTAL'
        cam.location=Vector(rec['position'])
        aim(cam,rec['lookat'])
        s.render.resolution_x=s.render.resolution_y=opt.resolution
        s.render.resolution_percentage=100
        bg.visible_camera=False
        dome.inputs['Color'].default_value=(1.,1.,1.,1.)
        dome.inputs['Strength'].default_value=25.
    bpy.ops.render.render(write_still=True)
    cam.data.type='ORTHO'





