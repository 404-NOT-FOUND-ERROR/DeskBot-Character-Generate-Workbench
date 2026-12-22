"""A local diagnostic with the same engineering and verification functions as produce.py."""
import sys,shutil,gc
from pathlib import Path
from make import here,stage,install
from studio.common import *
import run,pipeline_v3,qualify
from collection_plan import snapshot
k=safe_id(sys.argv[1]);d=here/k
check=stage(d,k)
folder=d/'test-fit'
for n in ['role.json','sheet.png']: install(d/n,folder/n)
from paper07 import ports_in_geometry
with ports_in_geometry() as observation:run.prepare(folder)
dump(folder/'rear-processing.json',observation)
for n in ['raw.glb','raw.inference.json','inference.log','aligned.npz','fit.json','raw_maps.npz']:install(check/'four'/n,folder/'four'/n)
assert read(folder/'inputs.json')==read(check/'inputs.json')
assert read(folder/'four/raw.inference.json')['image_input']==read(check/'inputs.json')['four']
assert digest(folder/'four/raw.glb')==read(folder/'four/fit.json')['source_sha256']
assert read(folder/'four/fit.json')['passed']
assert pipeline_v3.protocol()==read(pipeline_v3.LOCK3)['protocol']
tmp=d/'test-magnets';install(check/'views/front.png',tmp/'precheck/views/front.png')
try:
    with snapshot(tmp):
        out=run.stage(folder,'04 Shape',lambda:pipeline_v3.adapt(folder,'four'));gc.collect()
        rec=run.stage(folder,'05 Qualification',lambda:qualify.check(folder,'four'))
        print('geometry',rec['geometry_validated'],rec['min_wall_sample_mm'])
        print('fidelity',read(out/'fidelity.json'))
finally:
    import revision07
    try:revision07.summarize(d)
    except Exception as exc:print('未能保存改稿建议。',str(exc))
