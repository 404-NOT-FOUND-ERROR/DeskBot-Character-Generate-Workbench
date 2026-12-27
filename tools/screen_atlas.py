"""Pack a four-expression sprite sheet onto the existing S17 glass, without an overlay mesh."""
import bpy
import numpy as np

def bind(scene,root,spec,src,background,ground):
    name=next(it['name'] for it in src['components'] if it['id']=='glass')
    ob=bpy.data.objects[name]
    me=ob.data
    blank=me.materials[0]
    pos=np.empty(3*len(me.vertices),'f')
    me.vertices.foreach_get('co',pos)
    frame=src['frame']
    projected=(pos.reshape(-1,3)-frame['origin'])@np.array(frame['axes']).T
    diameter=np.ptp(np.array(frame['glass_local_bounds']),axis=0)[:2]
    uv=.5+projected[:,:2]*[-1.,1.]/diameter
    ids=np.empty(len(me.loops),'i')
    me.loops.foreach_get('vertex_index',ids)
    me.uv_layers.new(name='LCD').data.foreach_set('uv',np.ascontiguousarray(uv[ids],'f').ravel())
    m=bpy.data.materials.new('屏幕 · 四格表情 · 显示用')
    m.use_nodes=True
    nodes=m.node_tree.nodes
    wire=m.node_tree.links.new
    bs=nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.21
    bs.inputs['Roughness'].default_value=.22
    bs.inputs['Emission Strength'].default_value=1.08
    xy=nodes.new('ShaderNodeTexCoord')
    scale=nodes.new('ShaderNodeVectorMath')
    scale.operation='SCALE'
    scale.inputs['Scale'].default_value=.496
    add=nodes.new('ShaderNodeVectorMath')
    add.operation='ADD'
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(root/spec['display_atlas']))
    tex.image.pack()
    tex.image.filepath='//'+spec['display_atlas']
    tex.interpolation='Linear'
    dark=nodes.new('ShaderNodeMixRGB')
    dark.inputs[0].default_value=.88
    dark.inputs[2].default_value=(0.,0.,0.,1.)
    for i,n in enumerate([xy,scale,add,tex,dark]):n.location=(-1450+260*i,230)
    wire(xy.outputs['UV'],scale.inputs[0])
    wire(scale.outputs[0],add.inputs[0])
    wire(add.outputs[0],tex.inputs['Vector'])
    wire(tex.outputs[0],bs.inputs['Emission Color'])
    wire(tex.outputs[0],dark.inputs[1])
    wire(dark.outputs[0],bs.inputs['Base Color'])
    coords=[(.002,.502,0),(.502,.502,0),(.002,.002,0),(.502,.002,0)]
    if not spec.get('still'):
        for f,i in [(1,0),(22,0),(23,1),(47,1),(48,2),(76,2),(77,3),(102,3),(103,0)]:
            add.inputs[1].default_value=coords[i]
            add.inputs[1].keyframe_insert(data_path='default_value',frame=f)
    add.inputs[1].default_value=coords[0]
    me.materials[0]=m
    me.materials.append(blank)
    # Only the glass surface facing the viewer is lit. Keep the edges and rear opaque.
    limit=frame['glass_local_bounds'][1][2]-.02
    for f in me.polygons:
        if min(projected[i,2] for i in f.vertices)<limit:f.material_index=1
    scene['屏幕']='1 陪伴 / 23 好奇 / 48 合奏 / 77 小憩 / 103 回到陪伴。使用原玻璃 UV，未新增几何。'
    ground.inputs['Base Color'].default_value=(.98,.94,.855,1)
    ground.inputs['Emission Color'].default_value=(1.,.95,.9,1)
    ground.inputs['Emission Strength'].default_value=.52
    for coating in bpy.data.materials:
        if coating.name.startswith('色稿 · '):
            surface=coating.node_tree.nodes.get('Principled BSDF')
            surface.inputs['Roughness'].default_value=.46
            surface.inputs['Coat Weight'].default_value=.035
    def before(view,camera,dome):
        me.materials[0]=blank if view.startswith('clay') else m
        add.inputs[1].default_value=coords[{'wonder':1,'joy':2,'sleep':3}.get(view,0)]
        if view in ('hero','cover','clay','wonder','joy','sleep','plain'):
            camera((89,300,84),(0,0,63.),151.)
        if view=='portrait':
            camera((67,315,94),(0,3,82.),119.)
        if view=='full':
            camera((-148,290,72),(0,0,63.),152.)
        if view=='blank':me.materials[0]=blank
        if background.visible_camera:
            dome.inputs['Color'].default_value=(1.,.95,.88,1)
            dome.inputs['Strength'].default_value=2.
    return before
