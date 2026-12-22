"""Explain Bambu's extra height events. Count exact model and support paths per slice."""
from pathlib import Path
import sys,json,zipfile,base64,zlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.common import *
def check(name,d):
    folder=ROOT/'runs'/d/'four/shell/study/infill-8'
    samples=read(ROOT/'audit'/(name+'web-plates.json'))
    out=[]
    for p in samples:
        source=ROOT/'web/data'/(name+'plate-'+str(p['index'])+'.js')
        assert digest(source)==p['web_sha256']
        js=read_js=source.read_text(encoding='utf-8')
        a=json.loads(read_js.split('=',1)[1].rstrip('\n; '))
        coords=np.frombuffer(zlib.decompress(base64.b64decode(a['xy'])),dtype='<u2').reshape((-1,5))
        assert coords.shape[0]==a['offsets'][-1] and len(a['z'])==p['layers']
        print_obj=[];support=[];edge=[]
        for i,z in enumerate(a['z']):
            tags=set(coords[a['offsets'][i]:a['offsets'][i+1],0])
            assert tags and tags.issubset({0,1,2,3,4})
            if tags&{0,1,2}:print_obj.append(z)
            if 3 in tags:support.append(z)
            if 4 in tags:edge.append(z)
        with zipfile.ZipFile(folder/'plates'/p['name']) as z:
            s=json.loads(z.read('Metadata/project_settings.config'))
        row=dict(plate=p['name'],events=len(a['z']),object_levels=len(print_obj),support_levels=len(support),
            support_only=len(set(support)-set(print_obj)),brim_levels=len(edge),max_z_mm=max(a['z']),
            nominal_mm=float(s['layer_height']),support_enabled=s['enable_support'],height_events_with_decimal_offset=int(sum(abs(t/.2-round(t/.2))>.002 for t in a['z'])))
        assert row['events']==row['object_levels']+row['support_only']
        out.append(row)
        print(row['plate'], row['events'],row['object_levels'],row['support_only'],row['max_z_mm'],row['nominal_mm'])
    return out
r={k:check(prefix,d) for k,prefix,d in [('dawn','','dawn-06'),('rain','rain-','rain-01-fit')]}
dump(ROOT/'audit/plate-counts.json',r)
