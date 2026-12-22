"""Blender-native material fields. No displacement, no remesh, no generated reference image."""
import numpy as np,bpy
from mathutils import Vector
def lin(code):
    rgb=np.array(list(bytes.fromhex(code.lstrip('#'))))/255.
    return np.where(rgb<.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
def set_color(mesh,values):
    # Per-point colour is also included for the solid viewport.
    if len(values)==0:return
    arr=np.ones((len(mesh.vertices),4),'f')
    arr[:,:3]=values
    cc=mesh.color_attributes.new(name='样机色',type='FLOAT_COLOR',domain='POINT')
    cc.data.foreach_set('color',arr.ravel())
def tint(ob,rec,root):
    q=rec['paint'];base=lin(q['base'])
    data=ob.data
    col=np.zeros((len(data.vertices),3),'f')+base
    m=bpy.data.materials.new('色稿 · '+rec['name']);m.use_nodes=True;m.diffuse_color=(*base,1.)
    nodes=m.node_tree.nodes;links=m.node_tree.links
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.36
    bs.inputs['Specular IOR Level'].default_value=.30
    bs.inputs['Coat Weight'].default_value=.085
    bs.inputs['Coat Roughness'].default_value=.29
    prev=None
    if q['stops']:
        arr=np.load(root/'objects'/(rec['id']+'-paint.npz'))['arr']
        offset=0
        for i,(code,width,count) in enumerate(zip(q['stops'],q['widths'],q.get('sizes',[1]*len(q['stops'])))):
            col1=lin(code)
            vec=np.min(arr[offset:offset+count],axis=0)
            off=len(q['stops'])-i
            cx,cy=-350-off*460,off*330
            source=None
            for j,v in enumerate(arr[offset:offset+count]):
                name='边界 %02d.%d '%(i+1,j)+code
                field=data.attributes.new(name,'FLOAT','POINT')
                field.data.foreach_set('value',np.ascontiguousarray(v,'f'))
                att=nodes.new('ShaderNodeAttribute');att.attribute_name=name
                att.location=(cx-400-180*(count-1),cy-230-j*245)
                fac=att.outputs['Fac']
                if source is not None:
                    join=nodes.new('ShaderNodeMath');join.operation='MINIMUM'
                    join.location=(cx-400-180*(count-1-j),cy-290)
                    links.new(source,join.inputs[0]);links.new(fac,join.inputs[1])
                    source=join.outputs[0]
                else:source=fac
            offset+=count
            mapping=nodes.new('ShaderNodeMapRange')
            mapping.inputs['From Min'].default_value=-width;mapping.inputs['From Max'].default_value=width
            mapping.clamp=True;mapping.interpolation_type='SMOOTHSTEP'
            links.new(source,mapping.inputs[0])
            mix=nodes.new('ShaderNodeMixRGB')
            mix.location=(cx,cy);mapping.location=(cx-200,cy-220)
            links.new(mapping.outputs[0],mix.inputs[0])
            if prev is None:mix.inputs[1].default_value=(*base,1.)
            else:links.new(prev,mix.inputs[1])
            mix.inputs[2].default_value=(*col1,1.)
            prev=mix.outputs[0]
            f=np.clip(.5+.5*vec[:,None]/width,0.,1.)
            col=col+(col1-col)*(f*f*(3.-2.*f))
    if prev is None:bs.inputs['Base Color'].default_value=(*base,1.)
    else:links.new(prev,bs.inputs['Base Color'])
    data.materials.clear();data.materials.append(m)
    set_color(data,col)
def view_color(ob):
    m=ob.data
    if len(m.color_attributes) or not len(m.materials):return
    pal=np.array([list(k.diffuse_color)[:3] for k in m.materials])
    if len(pal)==1:set_color(m,pal[0]);return
    # Faces share vertices only where the source already welded them.
    labels=np.empty(len(m.polygons),'i');m.polygons.foreach_get('material_index',labels)
    count=np.empty(len(m.polygons),'i');m.polygons.foreach_get('loop_total',count)
    indices=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',indices)
    col=np.zeros((len(m.vertices),3),'f')
    col[indices]=pal[np.repeat(labels,count)]
    set_color(m,col)
