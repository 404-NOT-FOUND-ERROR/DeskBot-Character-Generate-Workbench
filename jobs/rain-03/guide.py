"""S17 front/profile drawing scaffold. Same shared 3D source, no image postprocessing."""
from pathlib import Path
import bpy, json, hashlib, numpy as np, sys, math
from mathutils import Vector
from math import sin,cos,pi
here=Path(__file__).resolve().parent
root=here.parents[1]
scene=bpy.context.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=.001
scene.unit_settings.length_unit='MILLIMETERS'
def coll(n):
    c=bpy.data.collections.new(n);scene.collection.children.link(c);return c
first=coll('01 · 正面 · 形体参考')
second=coll('02 · 侧面 · 同一网格')
shot=coll('03 · 双联正投影')
def obj(name,data,c=first):
    ob=bpy.data.objects.new(name,data);c.objects.link(ob);return ob
def pivot(name,x,rot,c):
    ob=obj(name,None,c);ob.location.x=x;ob.rotation_euler.z=rot
    ob.empty_display_size=3
    return ob
A=pivot('正面 · 转轴',76,0,first);B=pivot('朝右 · 转轴',-76,pi/2,second)
def mat(n,h,rough=.49,spec=.24):
    m=bpy.data.materials.new(n);m.use_nodes=True
    rgb=tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1,)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=rgb;p.inputs['Roughness'].default_value=rough;p.inputs['Specular IOR Level'].default_value=spec
    m.diffuse_color=rgb
    return m
iris=mat('眼珠','163830',.23,.36);onyx=mat('屏幕 · 内容留空','08121B',.42,.032)
jade=mat('雨蛙','7AC6A7');leaf=mat('荷叶','B0D975');ivory=mat('瓷白','FFF0C8')
rind=mat('叶背','379C83');water=mat('水面','59AFB4');mint=mat('波峰','A6E0CE')
drop=mat('雨滴','FFAD24',.29,.37);blush=mat('脸颊','FFB57A');black=mat('接缝','24414D')
z=np.load(root/'assets/s17.npz')
metadata=json.loads((root/'assets/core.json').read_text(encoding='utf8'))
digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert digest(root/'assets/s17.npz')==metadata['s17_npz_sha256']
def mesh(name,v,f,m,d='头部'):
    me=bpy.data.meshes.new(name);me.from_pydata(list(v),[],list(f));me.update()
    me.materials.append(m);me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
    a=obj(name,me)
    a.parent=A;a['区域']=d
    return a
for part,c in [('front',ivory),('glass',onyx),('rear',rind),('base',black),('lid',black)]:
    v=z[part+'_v'];f=z[part+'_f']
    if part=='glass' and (np.cross(v[f[:100,1]]-v[f[:100,0]],v[f[:100,2]]-v[f[:100,0]])@np.asarray(metadata['frame']['axes'][2])).mean()<0:f=f[:,::-1]
    mesh('S17 · '+part,v.tolist(),f.tolist(),c,'原件')
for g,c in [('body',ivory),('head',jade)]:
    t=np.load(root/'guides'/(g+'.npz'))
    mesh('外套参考 · '+g,t['v'].tolist(),t['f'].tolist(),c,'底座' if g=='body' else '头部')
def shell(name,fn,m,body=False,loops=54,n=144):
    vv=[];ff=[]
    for j in range(loops+1):
        u=-pi/2+(pi-.0002)*j/loops+.0001
        for i in range(n):
            t=i*2*pi/n
            vv.append(fn(u,t))
            if j:
                x=(j-1)*n+i;y=(j-1)*n+(i+1)%n
                ff.append((x,x+n,y+n,y))
    ff.extend([tuple(range(n)),tuple(range(n*loops+n-1,n*loops-1,-1))])
    return mesh(name,vv,ff,m,'底座' if body else '头部')
def oval(name,center,radii,m,body=False,angle=0):
    x,y,z=center;rx,ry,rz=radii
    def pos(u,t):
        a,b=rx*cos(u)*sin(t),ry*cos(u)*cos(t)
        return x+a*cos(angle)-b*sin(angle),y+a*sin(angle)+b*cos(angle),z+rz*sin(u)
    return shell(name,pos,m,body,36,80)
# The brim is a single wavy cap. Front of the leaf lifts in the middle and stays above the glass.
def umbrella(u,t):
    rho=cos(u)**.88
    wave=.038*cos(8*t)*rho**2
    lip=1+wave-.105*math.exp(-20*(1-cos(t)))*rho**2
    x=46.3*rho*lip*sin(t);y=-6+31.2*rho*lip*cos(t)
    z=112.6+3.28*math.copysign(abs(sin(u))**.76,sin(u))-rho**2*(9.0+11.5*sin(t)**2-1.6*cos(8*t)+1.8*(1-cos(t)))
    return x,y,z
shell('意向 · 荷叶伞',umbrella,leaf,loops=72,n=224)
for sign in [-1,1]:
    oval('意向 · 眼座',(sign*21,1.8,112.6),(12,11.8,13),jade)
    oval('意向 · 蛙眼',(sign*21.4,9.45,115.8),(7.7,5.2,7.95),iris,angle=-sign*.16)
    cheek=oval('意向 · 杏色腮',(sign*34.6,14.65,70.2),(4.95,2.35,4.55),blush,angle=-sign*.44)
    for p in cheek.data.vertices:p.co.y-=.32*(p.co.z-70.2)
def bead(u,t):
    r=7.6*cos(u)*(1-.36*sin(u))
    return r*sin(t),14.1+r*cos(t),116.35+9.4*sin(u)
shell('意向 · 收集的雨滴',bead,drop)
# The low leaf wraps, leaving the rear central port free. These volumes suggest visual mass only.
def wrap(u,t):
    h=(sin(u)+1)/2
    q=cos(u)**.46*(1+.04*cos(6*t))*(1.06-.15*h)
    front=cos(t)
    r=29.1*q*(1+.19*sin(t)**2)
    edge=18.7-5*front+10.8*sin(t)**2+5.4*sin(2*t)+3.4*cos(4*t)
    return 37.5*q*sin(t),r*cos(t)+1.6+6.9*q*max(front,0),1.35+(edge-1.35)*h
shell('意向 · 抱水叶片',wrap,rind,True)
def pool(u,t):
    q=cos(u)**.6*(1+.044*cos(7*t))
    return 41*q*sin(t),1.2+(33.0+5.5*cos(t))*q*cos(t),5.4+4.61*sin(u)+.4*cos(7*t)*cos(u)
shell('意向 · 水波底',pool,water,True)
for sign in [-1,1]:
    oval('意向 · 水珠',(sign*30.5,19,11.1),(6.3,5.4,5.5),mint,True)
# Linked objects preserve the same geometry in both views.
for a in list(first.objects):
    if a.type!='MESH':continue
    b=a.copy();second.objects.link(b);b.parent=B
    assert a.data==b.data
scene.render.engine='CYCLES';scene.cycles.samples=18;scene.cycles.use_denoising=True
scene.cycles.max_bounces=5;scene.cycles.diffuse_bounces=3
try:
    p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='OPTIX';p.get_devices()
    if any(d.type=='OPTIX' for d in p.devices):
        for d in p.devices:d.use=d.type=='OPTIX'
        scene.cycles.device='GPU'
except Exception as e: print(e)
scene.view_settings.view_transform='Khronos PBR Neutral'
scene.render.resolution_x=1792;scene.render.resolution_y=896;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
world=bpy.data.worlds.new('White studio');scene.world=world;world.use_nodes=True
tree=world.node_tree;b=tree.nodes.get('Background');b.inputs[0].default_value=(.94,.98,1,1);b.inputs[1].default_value=.53
l=tree.nodes.new('ShaderNodeLightPath')
mix=tree.nodes.new('ShaderNodeMixShader');bg=tree.nodes.new('ShaderNodeBackground');bg.inputs[0].default_value=(1,1,1,1);bg.inputs[1].default_value=12
for a1,b1 in ((l.outputs[0],mix.inputs[0]),(b.outputs[0],mix.inputs[1]),(bg.outputs[0],mix.inputs[2]),(mix.outputs[0],tree.nodes.get('World Output').inputs[0])):tree.links.new(a1,b1)
def aim(o,at):o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
for name,pos,energy,size,col in [('Sun',(190,185,321),910000,220,(1,.96,.91)),('Fill',(-189,198,148),360000,215,(.84,.94,1)),('Edge',(-80,-165,275),700000,150,(1,.98,.9)),('Bounce',(0,211,15),99000,200,(1,.9,.85))]:
    lamp=bpy.data.lights.new(name,'AREA');lamp.energy=energy;lamp.shape='DISK';lamp.size=size;lamp.color=col
    o=obj(name,lamp,shot);o.location=pos;aim(o,[0,0,61])
cam=obj('S17 · 152 mm / 格',bpy.data.cameras.new('平行投影'),shot);scene.camera=cam
cam.location=(0,480,63);cam.data.type='ORTHO';cam.data.ortho_scale=304;cam.data.clip_end=2000;aim(cam,[0,0,63])
scene.render.filepath=str(here/'guide.png')
scene['用途']='双联起稿体量参考。装饰不参与生产，无打印或装配验证。'
scene['camera']='各格 152 mm，转轴居中，桌面在格高 139/152 处。'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type!='VIEW_3D':continue
        space=area.spaces.active
        space.region_3d.view_location=(0,0,63)
        space.region_3d.view_distance=250
        space.region_3d.view_perspective='CAMERA'
        space.region_3d.view_camera_zoom=15
        space.shading.type='SOLID'
        space.shading.color_type='MATERIAL'
        space.overlay.show_overlays=False
        space.clip_end=2500
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(here/'guide.blend'))
if '--layout-only' not in sys.argv:bpy.ops.render.render(write_still=True)
