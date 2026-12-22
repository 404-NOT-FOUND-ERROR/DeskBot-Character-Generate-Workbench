"""Check the printed vertices and extrusion paths in an actual single-bed Bambu slice.
Bounds are calculated after rotation, not from the empty corners of an oriented bounding box.
"""
import numpy as np, re, math
from xml.etree import ElementTree as et
from functools import lru_cache
coord=re.compile(r'([XYEIJ])([+\-.0-9]+)')
def xf(node):
    raw=np.array(node.get('transform','1 0 0 0 1 0 0 0 1 0 0 0').split(),float).reshape(4,3)
    assert np.allclose(raw[:3]@raw[:3].T,np.eye(3),atol=.000001) and np.linalg.det(raw[:3])>.99999
    return raw
def bounds(z,bed):
    model=et.fromstring(z.read('3D/3dmodel.model'))
    lookup={k.get('id'):k for k in model.findall('.//{*}resources/{*}object')}
    found=[]
    for item in model.findall('.//{*}item'):
        assert item.get('printable')=='1'
        T=xf(item)
        chunks=lookup[item.get('objectid')].findall('.//{*}component')
        assert len(chunks)==1
        comp=chunks[0];K=xf(comp)
        ref=next(v for k,v in comp.attrib.items() if k.endswith('}path')).lstrip('/')
        V=np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',z.read(ref)),float)
        U=(V@K[:3]+K[3])@T[:3]+T[3]
        lo,hi=U.min(0),U.max(0)
        assert lo[2]>=-.001 and lo[2]<.03 and hi[2]<=bed[2]+.001
        found.append([lo,hi])
    pts=np.asarray(found).reshape(-1,3)
    a,b=pts.min(0)[:2],pts.max(0)[:2]
    return dict(obj_count=len(found),extents_xyz_mm=np.asarray(found).round(5),margin_mm=round(float(min(*a,*(bed[:2]-b))),5))

def extrusion(g,bed):
    # Include all positive moving extrusions after the first layer change, including supports
    # and brims. Skip printer start/purge and shutdown macros. Test circular arc extrema too.
    idx=g.index('; CHANGE_LAYER')
    assert 'M83' in g[idx-1200:idx]
    X=Y=None;kind='';points=[];n=arcs=0
    for line in g[idx:].splitlines():
        if line.startswith('; FEATURE:'):kind=line.split(': ',1)[-1]
        elif line.startswith('; MACHINE_END_GCODE_START'):break
        elif line.startswith('M82'):raise ValueError('切换到绝对挤出，需重新解析')
        elif line.startswith(('G1 ','G0 ','G2 ','G3 ')):
            arg={k:float(v) for k,v in coord.findall(line.split(';',1)[0])}
            x0,y0=X,Y;X=arg.get('X',X);Y=arg.get('Y',Y)
            if not kind or kind=='Custom' or arg.get('E',0.)<=0 or (X==x0 and Y==y0 and 'I' not in arg):continue
            assert None not in (X,Y,x0,y0)
            n+=1
            points.extend([(x0,y0),(X,Y)])
            if 'I' in arg and 'J' in arg:
                arcs+=1
                a=x0+arg['I'];b=y0+arg['J']
                s=1 if line.startswith('G3') else -1
                begin=math.atan2(y0-b,x0-a)
                end=math.atan2(Y-b,X-a)
                span=(s*(end-begin))%math.tau
                radius=max(math.hypot(arg['I'],arg['J']),math.hypot(X-a,Y-b))
                for t in [0,math.pi/2,math.pi,math.pi*1.5]:
                    if (s*(t-begin))%math.tau<=span+1e-6 or span<1e-6:
                        points.append((a+radius*math.cos(t),b+radius*math.sin(t)))
    pts=np.asarray(points)
    lo=pts.min(0);hi=pts.max(0)
    return dict(segments=n,arcs=arcs,extents_xy_mm=np.asarray([lo,hi]).round(4),
                centreline_margin_mm=round(float(min(*lo,*(bed[:2]-hi))),4))
