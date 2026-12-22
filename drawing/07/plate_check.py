"""Compare all oriented triangle corners in the distributed STL and Bambu 3MF.
Reapply component transforms to undo centering and check the rigid bed transform separately.
"""
import re,io,hashlib,zipfile,sys
from pathlib import Path
from xml.etree import ElementTree as et
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from studio.common import ROOT,read,dump,digest,safe_id
from studio.plate_fit import xf,bounds
binary=np.dtype([('normal','<3f'),('xyz','<9f'),('attr','<u2')])
def check(job):
    out=ROOT/'jobs'/safe_id(job)
    pkg=out/(job+'-A1mini.zip')
    ref=read(out/'result.json')
    assert ref['package']['sha256']==digest(pkg)
    sl=read(out/'review/slice.json')
    bed=np.array(sl['printer']['bed_mm'])
    result={}
    with zipfile.ZipFile(pkg) as outer:
        for q in sl['projects']:
            data=outer.read('plates/'+q['project'])
            assert hashlib.sha256(data).hexdigest()==q['sha256']
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                assert not z.testzip()
                assert not any(f.lower().endswith('.gcode') for f in z.namelist())
                root=et.fromstring(z.read('3D/3dmodel.model'))
                meta=et.fromstring(z.read('Metadata/model_settings.config'))
                assert root.get('unit')=='millimeter'
                names={o.get('id'):o.find("metadata[@key='name']").get('value') for o in meta.findall('object')}
                parts={ob.get('id'):ob for ob in root.findall('.//{*}resources/{*}object')}
                for item in root.findall('.//{*}item'):
                    obj=item.get('objectid');name=names[obj];stem=Path(name).stem
                    assert name==stem+'.stl' and stem not in result and stem in ref['parts']
                    data=outer.read('stl/'+name)
                    assert hashlib.sha256(data).hexdigest()==ref['parts'][stem]
                    n=int.from_bytes(data[80:84],'little')
                    assert 84+50*n==len(data) and n>0
                    stl=np.frombuffer(data,binary,offset=84)['xyz'].reshape(-1,3,3)
                    com,=parts[obj].findall('.//{*}component')
                    k=xf(com);t=xf(item)
                    path=next(v.lstrip('/') for key,v in com.attrib.items() if key.endswith('}path'))
                    blob=z.read(path)
                    v=np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',blob),float)
                    f=np.array(re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"',blob),int)
                    assert f.shape==(n,3) and np.max(f)<len(v)
                    diff=np.linalg.norm(stl-(v@k[:3]+k[3])[f],axis=2)
                    err=float(diff.max())
                    assert np.all(np.isfinite(diff)) and err<.00005,(name,err)
                    assert np.max(np.abs(t[:3,2]-[0,0,1]))<.00001
                    result[stem]=dict(plate=q['project'],triangles=n,ordered_corners=n*3,max_error_mm=err,sha256=ref['parts'][stem])
                verified=bounds(z,bed)
                assert verified['margin_mm']>=sl['printer']['bed_margin_mm']
    assert set(result)==set(ref['parts']) and len(result)==8
    record=dict(kit_sha256=digest(pkg),verified=True,total_faces=sum(r['triangles'] for r in result.values()),
        max_error_mm=max(r['max_error_mm'] for r in result.values()),objects=result,
        scope='解开交付的三盘 3MF，应用零件内部变换后，与对应的打印方向 STL 逐三角形、逐顶点、有序比较。独立检查摆盘为刚体变换，保留打印轴，并在热床内。')
    dump(out/'review/plate-check.json',record)
    print('STL/3MF',len(result),record['total_faces'],record['max_error_mm'])
    return record
if __name__=='__main__':check(sys.argv[1] if len(sys.argv)>1 else 'rain-09')
