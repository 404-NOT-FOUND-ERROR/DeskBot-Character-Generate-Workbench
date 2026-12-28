"""Offline inspection mesh. Same faces and float32 coordinates as the assembly.
No model inference, decimation, network service or STEP approximation.
"""
from __future__ import annotations
from pathlib import Path
from base64 import b64encode
import gzip, json
import numpy as np
from studio.common import ROOT, read, atomic, digest

def write(display,output,lighting=None):
    check=read(display/'scene_check.json')
    spec=read(display/'scene.json')
    if not (check['shell_object_match'] and check['alignment_ok'] and
            check['assembly_sha256']==digest(display/'assembly.blend') and len(check['original_component_alignment'])==18):
        raise ValueError('未核对装配文件。')
    rows=[]
    buf=bytearray()
    def channel(a):
        while len(buf)%4:buf.append(0)
        data=a.tobytes()
        start=len(buf);buf.extend(data)
        return [start,a.size]
    def add(key,name,group,kind,v,f,color,delta=0,paint=None,stl=None):
        v=np.ascontiguousarray(v,'<f4');f=np.ascontiguousarray(f,'<u4')
        if not (np.isfinite(v).all() and f.ndim==2 and f.shape[1]==3 and f.max()<len(v)):raise ValueError('Invalid geometry')
        if lighting is not None:
            assert lighting['source'].item()==check['assembly_sha256']
            assert np.array_equal(f.ravel(),lighting[key+'_ids']),key
            # Split the shading vertices at Blender's sharp edges, keeping
            # the original triangle positions, order and winding bit-identical.
            n=lighting[key+'_n']
            _,idx,remap=np.unique(np.column_stack((f.ravel().astype(np.int32),n)),axis=0,return_index=True,return_inverse=True)
            pick=f.ravel()[idx]
            order=remap.reshape(f.shape).astype('<u4')
            assert np.array_equal(v[pick][order],v[f])
            if paint is not None:paint=paint[pick]
            v,f=v[pick],order
        rec=dict(id=key,name=name,group=group,kind=kind,v=channel(v),f=channel(f),color=color,delta=delta)
        if lighting is not None:rec['normal']=channel(np.ascontiguousarray(n[idx],'<i2'))
        if paint is not None:
            if paint.shape!=v.shape:raise ValueError('Invalid palette')
            rec['paint']=channel(np.ascontiguousarray(paint,'u1'))
        if stl:
            if stl!=digest(display.parent/'stl'/(key+'.stl')):raise ValueError('打印件与装配面不符。')
            rec['sha256']=stl
        rows.append(rec)
    for ob in spec['objects']:
        if ob['kind']=='screen':continue
        colors=None
        if ob.get('projection'):
            with np.load(display/ob['projection']) as n:colors=n['color']
        c=ob['colors'][0] if not ob['id'].startswith('body_id_') else '#F44128'
        with np.load(display/ob['npz']) as m:
            add(ob['id'],ob['name'],ob['group'],ob['kind'],m['v'],m['f'],c,ob.get('delta',[0,0,0])[1],
                colors,ob.get('stl_sha256'))
    # The viewer only needs the outer reference components. The .blend holds
    # the internals as a separate hidden collection.
    with np.load(ROOT/'assets/s17.npz') as a:
        for ob in read(ROOT/'assets/core.json')['components']:
            key=ob['id']
            if key+'_v' not in a:continue
            v=a[key+'_v'];f=a[key+'_f']
            if key=='glass':
                n=np.mean(np.cross(v[f[:100,1]]-v[f[:100,0]],v[f[:100,2]]-v[f[:100,0]]),0)
                if n@np.array(read(ROOT/'assets/core.json')['frame']['axes'][2])<0:f=f[:,::-1]
            add(key,ob['name'],ob['group'],'core',v,f,{'glass':'#161D28','front':'#E7DECF'}.get(key,'#B1BCC3'))
    assert len(rows)==33 and sum('sha256'in row for row in rows)==4
    binary=gzip.compress(bytes(buf),compresslevel=6,mtime=0)
    assert gzip.decompress(binary)==buf
    atomic(output,'window.DESK_MESH='+json.dumps(dict(parts=rows,bytes=len(buf),data=b64encode(binary).decode()),
        ensure_ascii=False,separators=(',',':'))+';\n')
    return dict(bytes=output.stat().st_size,sha256=digest(output),parts=len(rows),
        printer_faces=sum(q['f'][1]//3 for q in rows if 'sha256' in q),
        source=check['assembly_sha256'],inner_parts='Blender collection 08')
