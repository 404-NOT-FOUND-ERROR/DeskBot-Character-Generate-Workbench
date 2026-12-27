"""Orthographic exploded view of existing solids, no geometry alteration."""
from pathlib import Path
import bpy, numpy as np, mathutils, math,sys
from mathutils import Vector,Matrix
base=Path(sys.argv[sys.argv.index('--')+1])
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.cycles.samples=12
s.cycles.use_denoising=True
s.cycles.max_bounces=3
s.render.resolution_x=1880
s.render.resolution_y=782
s.render.resolution_percentage=100
s.view_settings.view_transform='Standard'
world=bpy.data.worlds.new("Paper");world.use_nodes=True;s.world=world
world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.61
def link(o):s.collection.objects.link(o);return o
cam=link(bpy.data.objects.new('Orthographic',bpy.data.cameras.new('Ortho')))
cam.location=(0,0,640);cam.data.type='ORTHO';cam.data.ortho_scale=464;cam.data.clip_end=2000;s.camera=cam
def color(c):
 return [((int(c[i:i+2],16)/255+.055)/1.055)**2.4 for i in [0,2,4]]+[1]
def material(h,ink=False):
 m=bpy.data.materials.new(h);m.use_nodes=True;t=m.node_tree
 n=t.nodes.new('ShaderNodeEmission' if ink else 'ShaderNodeBsdfDiffuse')
 n.inputs[0].default_value=color(h)
 t.links.new(n.outputs[0], t.nodes.get('Material Output').inputs[0]);return m
def flat(x,y,w,h,z,hex):
 mesh=bpy.data.meshes.new('line')
 mesh.from_pydata([(x,y,z),(x+w,y,z),(x+w,y+h,z),(x,y+h,z)],[],[(0,1,2,3)])
 o=link(bpy.data.objects.new('line',mesh));o.data.materials.append(material(hex,True))
 o.visible_diffuse=False;o.visible_shadow=False
flat(-241,-100,482,200,-160,'F7F6F2')
flat(-.09,-86,.18,171,-152,'D3D5D2')
for a in [-116,116]:flat(a-99,65,198,.24,-152,'C7CDC9')
def light(loc,power,rad):
 d=bpy.data.lights.new('softbox','AREA');d.energy=power;d.shape='DISK';d.size=rad
 o=link(bpy.data.objects.new('softbox',d));o.location=loc;o.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
light((-185,340,265),1850000,270)
light((215,105,105),530000,290)
light((10,160,-140),680000,195)
view=Vector((.815,.58,.28)).normalized();u=Vector((0,0,1)).cross(view).normalized();v=view.cross(u)
R=Matrix((u,v,view)).to_4x4()
def solid(x,src,dy,hex):
 with np.load(base/(src+'.npz')) as file:verts=file['v'];faces=file['f']
 mesh=bpy.data.meshes.new(src)
 mesh.from_pydata(verts.tolist(),[],faces.tolist())
 mesh.update()
 # Keep the cut planes crisp without changing triangles.
 for p in mesh.polygons:p.use_smooth=abs(p.normal[1])<.99999
 o=link(bpy.data.objects.new(src,mesh))
 o.matrix_world=Matrix.Translation((x,-5,0))@R@Matrix.Translation((0,dy,-84))
 o.data.materials.append(material(hex))
ink="23393C";red="C14B2F";green="22675C"
for x,old in [(-116,True),(116,False)]:
 solid(x,'v18-old-rear' if old else 'head_back',-23,'66A298')
 solid(x,'v18-old-f0' if old else 'head_front',51,'99A9C1')
 if old:
  for i in (1,2):solid(x,'v18-old-f'+str(i),51,'EF6644')
fonts=[bpy.data.fonts.load('C:/Windows/Fonts/msyh'+s+'.ttc') for s in ['','bd']]
def text(x,y,st,size,hex=ink,bold=0):
 c=bpy.data.curves.new('txt','FONT');c.body=st;c.font=fonts[bold];c.size=size;c.align_y='CENTER'
 o=link(bpy.data.objects.new('Label',c));o.location=(x,y,176)
 o.data.materials.append(material(hex,True));o.visible_diffuse=False;o.visible_shadow=False
text(-215,79,'01    平面直切',13,ink,1)
text(17,79,'02    蛙眼留在后壳',13,ink,1)
text(-215,-79,'橙色两块与前框断开',9.8,red,1)
text(17,-79,'后壳与前框各为一件',9.8,green,1)
text(-85,-79,'头套共 4 块',8.4)
text(147,-79,'头套共 2 块',8.4)
text(-65,79,'听雨   /   V18',7.5)
text(161,79,'数字试验',7.5)
s.render.filepath=str(base/'split-comparison.png')
bpy.ops.render.render(write_still=True)
