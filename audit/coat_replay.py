"""Check the *shipped* appearance path on the independent, cold-manufacture replay."""
from pathlib import Path
import sys,json,os,subprocess as sub,hashlib
import numpy as np
base=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def run(folder,code,original):
    tmp=base/'.cache'/folder
    assert tmp.resolve().parent==(base/'.cache').resolve() and folder.startswith('replay-')
    app=tmp/load(tmp/'jobs'/code/'result.json')['folder']
    assert digest(tmp/'accent.py')==digest(base/'accent.py') and digest(tmp/'look.py')==digest(base/'look.py')
    env=dict(os.environ,PYTHONPATH='',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2',TMP=str(tmp),TEMP=str(tmp))
    c=[sys.executable,'-u','-c','from look import assemble;from pathlib import Path;import sys;print(assemble(Path(sys.argv[1]),True))',str(app.parents[1])]
    result=sub.run(c,cwd=tmp,env=env,timeout=300,stdout=sub.PIPE,stderr=sub.PIPE)
    if result.returncode:raise RuntimeError(result.stderr.decode('utf8')[-900:])
    real=base/'runs'/original/'four/shell'
    current=load(app/'scene.json')
    saved=load(real/'scene.json')
    assert [o['id'] for o in current['objects']]==[o['id'] for o in saved['objects']]
    diffs=[]
    for item,old in zip(current['objects'],saved['objects']):
        assert digest(app/item['npz'])==digest(real/old['npz'])
        if 'paint' not in old:continue
        assert old.get('paint')==item.get('paint'),item['id']
        for name,k in [('paint','arr'),('rgb','color')]:
            path=Path('objects')/(item['id']+'-'+name+'.npz')
            with np.load(real/path) as a,np.load(app/path) as b:
                assert a[k].shape==b[k].shape
                diff=np.max(np.abs(a[k].astype(float)-b[k].astype(float)),initial=0)
                assert diff<1.e-5,(item['id'],name,diff)
                diffs.append(float(diff))
    assert len(diffs)==8
    assert load(real/'surface-match.json')==load(app/'surface-match.json')
    return dict(parts_equal=True,objects=len(saved['objects']),paint_buffers=8,max_delta=max(diffs),geometry_source='reloaded STL',source_digest=digest(tmp/'look.py'))
if __name__=='__main__':
    checks={}
    for f,c,r in [(sys.argv[1],'example','dawn-06'),(sys.argv[2],'rain-01','rain-01-fit')]:
        checks[r]=run(f,c,r)
        print(r,checks[r],flush=True)
    (base/'audit/coat-replay.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
