"""Run only in Blender after tools/check_scene.py has reopened the assembly.

These photos do not save or modify the source .blend. On-screen expressions are
evaluated as a shader on the stock glass. Stock objects and printer geometry
are never replaced or deformed.
"""
from pathlib import Path
import sys, math, json, argparse
import bpy, numpy as np
from mathutils import Vector
from math import sin,cos,radians
options=argparse.ArgumentParser()
options.add_argument('target',type=Path)
options.add_argument('--views',default='portrait,goodnight,matte,angle,back')
options.add_argument('--size',type=int,default=1080)
options.add_argument('--samples',type=int,default=28)
options.add_argument('--finish',action='store_true')
opt=options.parse_args(sys.argv[sys.argv.index('--')+1:])
opt.target.mkdir(parents=True,exist_ok=True)
scene=bpy.context.scene
spec=json.loads((Path(bpy.data.filepath).parent/'scene.json').read_text(encoding='utf8'))
assert spec['blank_window'] and spec['paint_only']
source=json.loads((Path(__file__).resolve().parents[2]/'assets/core.json').read_text(encoding='utf8'))
old=next(obj for obj in source['components'] if obj['id']=='glass')
screen=scene.objects[old['name']]
glass=screen.data.materials[0]
scene.frame_set(1)
cam=scene.camera
cam.animation_data_clear()
cam.data.animation_data_clear()
cam.data.clip_end=28000.
scene.view_settings.view_transform='Khronos PBR Neutral'
scene.view_settings.look='None'
scene.view_settings.exposure=-.32
scene.render.resolution_percentage=100
scene.render.resolution_x=scene.render.resolution_y=opt.size
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.render.film_transparent=False
scene.cycles.samples=opt.samples
scene.cycles.use_denoising=True
scene.cycles.adaptive_threshold=.018
scene.cycles.max_bounces=6
scene.cycles.device='CPU'
scene.render.use_persistent_data=True
def aim(obj,pt):
    obj.rotation_euler=(Vector(pt)-obj.location).to_track_quat('-Z','Y').to_euler()
def tone(h):
    return tuple(((k/255+.055)/1.055)**2.4 for k in bytes.fromhex(h.strip('#')))+(1.,)
def lamp(name,position,power,size,col):
    l=scene.objects[name]
    l.location=position
    l.data.energy=power
    l.data.shape='DISK'
    l.data.size=size
    l.data.color=col
    aim(l,(0,2,54))
lamp('左上柔光',(76,132,203),535000,135,(1.,.955,.91))
lamp('右侧柔光',(-144,81,101),118000,154,(.91,.945,1.))
lamp('轮廓光',(-81,-142,171),567000,131,(1.,.91,.79))
lamp('前侧反光板',(148,162,16),52600,171,(.99,.91,.87))
floor=scene.objects['地面']
floor.visible_camera=True
floor.scale=(30.,30.,1.)
floorbs=floor.data.materials[0].node_tree.nodes.get('Principled BSDF')
floorbs.inputs['Base Color'].default_value=tone('D6CABE')
floorbs.inputs['Emission Color'].default_value=tone('FFEEE0')
floorbs.inputs['Emission Strength'].default_value=.116
floorbs.inputs['Roughness'].default_value=.76
# Match the background to the sweep with a radial falloff, preserving
# contact shadows and the small air gap at the bottom of the slipcover.
ft=floor.data.materials[0].node_tree
geom=ft.nodes.new('ShaderNodeNewGeometry')
length=ft.nodes.new('ShaderNodeVectorMath');length.operation='LENGTH'
ft.links.new(geom.outputs['Position'],length.inputs[0])
fade=ft.nodes.new('ShaderNodeMapRange');fade.interpolation_type='SMOOTHERSTEP'
ft.links.new(length.outputs['Value'],fade.inputs[0])
for i,val in enumerate([48.,225.,.115,.992],1):
    fade.inputs[i].default_value=val
ft.links.new(fade.outputs[0],floorbs.inputs['Emission Strength'])
world=scene.world.node_tree
for n in world.nodes:
    if n.type=='BACKGROUND':
        visible=n.inputs['Strength'].default_value>1
        n.inputs['Color'].default_value=tone('FFEEE0') if visible else tone('F6F1EB')
        n.inputs['Strength'].default_value=1.068 if visible else .181
panels={scene.objects[v['name']]:scene.objects[v['name']].data.materials[0] for v in spec['objects'] if v['kind'] in ('head','body')}
for m in panels.values():
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.248
    bs.inputs['Roughness'].default_value=.565
    bs.inputs['Coat Weight'].default_value=.026
def tint_panels():
    sw=json.loads((opt.target/'color.json').read_text(encoding='utf8'))['swatches']
    for item in spec['objects']:
        if not item.get('projection'):continue
        ob=scene.objects[item['name']]
        tree=panels[ob].node_tree
        bs=tree.nodes.get('Principled BSDF')
        with np.load(opt.target/item['projection']) as p:
            rgb=p['color'].astype('f4')/255.
            glaze=p['glaze']
        linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
        rgba=np.ones((len(rgb),4),'f4')
        rgba[:,:3]=linear
        for col in ob.data.color_attributes:
            if col.domain=='POINT':col.data.foreach_set('color',rgba.ravel())
            elif col.domain=='CORNER':
                ids=np.empty(len(ob.data.loops),'i4')
                ob.data.loops.foreach_get('vertex_index',ids)
                col.data.foreach_set('color',rgba[ids].ravel())
        inp=None
        for idx,key in enumerate(('Milk','Toast')):
            att=ob.data.attributes.new(name=key,type='FLOAT',domain='POINT')
            att.data.foreach_set('value',np.ascontiguousarray(glaze[:,idx]))
            src=tree.nodes.new('ShaderNodeAttribute')
            src.attribute_name=att.name
            ramp=tree.nodes.new('ShaderNodeMapRange');ramp.interpolation_type='SMOOTHSTEP'
            tree.links.new(src.outputs['Fac'],ramp.inputs[0])
            ramp.inputs[1].default_value=.472
            ramp.inputs[2].default_value=.528
            layer=tree.nodes.new('ShaderNodeMixRGB')
            tree.links.new(ramp.outputs[0],layer.inputs[0])
            if inp is None:layer.inputs[1].default_value=tone(sw[0])
            else:tree.links.new(inp,layer.inputs[1])
            layer.inputs[2].default_value=tone(sw[1 if idx==0 else (2 if item['kind']=='head' else 3)])
            inp=layer.outputs[0]
            src.location=(-1050+idx*360,640-idx*250)
            ramp.location=(-865+idx*360,640-idx*250)
            layer.location=(-670+idx*360,320-idx*250)
        tree.links.new(inp,bs.inputs['Base Color'])
    scene['Ember finish']='Milk and Toast / 2'
if opt.finish:
    # Save a material-only copy. Keep the validated camera animation, neutral
    # inspection lights, dark screen and object matrices of the source file.
    source_path=Path(bpy.data.filepath)
    dest=opt.target/'assembly.blend'
    if dest.exists():raise FileExistsError(dest)
    bpy.ops.wm.open_mainfile(filepath=str(source_path),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    panels={scene.objects[v['name']]:scene.objects[v['name']].data.materials[0] for v in spec['objects'] if v['kind'] in ('head','body')}
    tint_panels()
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
    sys.exit(0)
if not scene.get('Ember finish'):tint_panels()
clay=bpy.data.materials.new('Single filament · trial')
clay.use_nodes=True
bs=clay.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=tone('EEDECB')
bs.inputs['Roughness'].default_value=.59
bs.inputs['Specular IOR Level'].default_value=.18
def expression(laugh):
    m=glass.copy()
    t=m.node_tree
    def node(k):return t.nodes.new('ShaderNode'+k)
    def plug(n,ix,v):
        if isinstance(v,(float,int,tuple)):n.inputs[ix].default_value=v
        else:t.links.new(v,n.inputs[ix])
    def op(mode,a,b=None):
        n=node('Math')
        n.operation=mode
        plug(n,0,a)
        if b is not None:plug(n,1,b)
        return n.outputs[0]
    def plus(x,y):return op('ADD',x,y)
    def mul(x,y):return op('MULTIPLY',x,y)
    def sq(a):return mul(a,a)
    def flat(x):return op('MAXIMUM',0.,x)
    def ab(a):return op('ABSOLUTE',a)
    def dot(x,y,r):return op('LESS_THAN',plus(sq(x),sq(y)),r*r)
    def arc(x,y,width,bend,thick):
        px=op('MINIMUM',ab(x),width)
        return dot(flat(plus(ab(x),-width)),plus(y,mul(sq(px),bend)),thick)
    coord=node('TexCoord').outputs['Object']
    n=node('SeparateXYZ');plug(n,0,coord)
    u=ab(plus(n.outputs[0],-.23799))
    z=plus(mul(plus(n.outputs[2],-72.76235),cos(radians(20))),
           mul(plus(n.outputs[1],-12.95576),-sin(radians(20))))
    if laugh:
        eyes=arc(plus(u,-9.45),plus(z,-1.8),2.42,.275,.815)
    else:
        eyes=dot(plus(u,-9.45),flat(plus(ab(plus(z,-1.12)),-.90)),1.83)
    smile=arc(u,plus(z,3.4 if laugh else 2.85),2.46,-.225,.635)
    blush=dot(mul(plus(u,-13.4),.51),plus(z,3.82),1.22)
    def ink(amount,c):
        s=node('VectorMath');s.operation='SCALE';plug(s,0,tone(c)[:3]);plug(s,3,amount);return s.outputs[0]
    glow=node('VectorMath');glow.operation='ADD'
    plug(glow,0,ink(plus(eyes,smile),'FFE6BA'))
    plug(glow,1,ink(blush,'EE8360'))
    b=t.nodes.get('Principled BSDF')
    t.links.new(glow.outputs[0],b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value=1.65
    return m
awake=expression(False)
laughing=expression(True)
def pose(yaw,up,scale,at=(0,0,56.75),ortho=False):
    # Scale at the target is fixed regardless of resolution.
    a=radians(yaw);b=radians(up)
    cam.data.type='ORTHO' if ortho else 'PERSP'
    cam.data.ortho_scale=scale
    cam.data.lens=90.
    cam.data.sensor_width=36.
    cam.data.sensor_fit='HORIZONTAL'
    distance=scale*cam.data.lens/cam.data.sensor_width
    cam.location=Vector(at)+Vector((sin(a)*cos(b),cos(a)*cos(b),sin(b)))*distance
    aim(cam,at)
def compare_port(reversed_body):
    # A deliberately reversed configuration for the dressing instructions.
    # Only the outfit turns. The base connector remains in the same place.
    parts={v['name'] for v in source['components'] if v['group']=='head'}
    for ob in scene.objects:
        if ob.name in parts:ob.hide_render=True
    for v in spec['objects']:
        if v['name'] not in scene.objects:continue
        ob=scene.objects[v['name']]
        if v['group']=='head':
            ob.hide_render=True
        elif v['group']=='body':
            ob.rotation_euler.z=math.pi if reversed_body else 0.
    tag='Straight USB plug clearance example'
    plug=scene.objects.get(tag)
    if not plug:
        bpy.ops.mesh.primitive_cube_add(size=1.,location=(0.,-43.,5.6))
        plug=bpy.context.object
        plug.name=tag
        plug.dimensions=(11.,41.,5.4)
        m=bpy.data.materials.new(tag)
        m.use_nodes=True
        plug.data.materials.append(m)
    plug.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=tone('D63418' if reversed_body else '178473')
    pose(152.,17.,104.,(0,-10,17.),True)

render_list=opt.views.split(',')
for view in sorted(render_list,key=lambda v:v in ('port','reverse')):
    scene.frame_set({'split':230,'worn':157,'tilt':30}.get(view,1))
    bpy.context.view_layer.update()
    for obj,paint in panels.items():
        obj.data.materials[0]=clay if view in ('matte','grain','rawside') else paint
    screen.data.materials[0]=awake if view in ('portrait','tilt','front') else laughing if view in ('goodnight','rest') else glass
    if view in ('portrait','matte','angle','goodnight','tilt'):
        pose(21.,13.,149.,(0,1.2,57.6))
    elif view=='rest':
        pose(-34.,13.,146.)
    elif view=='front':
        pose(0.,13.,145.)
    elif view=='back':
        pose(151.,12.,144.)
    elif view in ('detail','grain'):
        pose(54.,12.,64.,(26,10,61))
    elif view=='bake':
        pose(21.,11.,66.,(0,14,23.4))
    elif view in ('split','worn'):
        scene.render.resolution_x=round(opt.size*1.54)
        pose(64.,20.,288.,(0,0,56.),True)
    elif view=='rawside':
        pose(90.,9.,146.,(0,0,56.),True)
    elif view in ('port','reverse'):
        compare_port(view=='reverse')
    elif view.startswith('turn'):
        pose(float(view[4:]),12.,147.,(0,0,57.))
    else:raise ValueError(view)
    scene.render.filepath=str(opt.target/(view+'.png'))
    bpy.ops.render.render(write_still=True)
    scene.render.resolution_x=opt.size
