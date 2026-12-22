"""Run the delivered source in a separate tree without weights or a pre-warmed geometry cache."""
from pathlib import Path
from zipfile import ZipFile
import subprocess as sub, json, os, sys, hashlib, time, uuid
root=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf8'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
archive=root/'release/S17-WishLab-source.zip'
cache=root/'.cache'
rain='--rain' in sys.argv
if rain:sys.argv.remove('--rain')
code,prior,original=('rain-01','rain-reference','rain-01-fit') if rain else ('example','dawn-04','dawn-06')
if len(sys.argv)==1:
    dest=cache/('replay-'+uuid.uuid4().hex[:6])
    dest.mkdir()
    print('REBUILD',dest.name,flush=True)
    with ZipFile(archive) as src:
        assert src.testzip() is None
        src.extractall(dest)
    assert not (dest/'.cache').exists() and not (dest/'models/Hunyuan3D-2mv/hunyuan3d-dit-v2-mv').exists()
    cfg=read(root/'config/local.json')
    cfg['engine']='no-engine-for-replay'
    (dest/'config/local.json').write_text(json.dumps(cfg,ensure_ascii=False),encoding='utf8')
    out=dest/'cold.log'
    env=dict(os.environ,DESKBOT_ENGINE_ROOT=str(dest/'no-engine'),PYTHONPATH='',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2',TMP=str(dest),TEMP=str(dest),S17_CPU_ONLY='1')
    start=time.monotonic()
    with out.open('wb') as f:
        cp=sub.run([sys.executable,'-u','produce.py','build',code,'--reuse-raw',prior,'--no-render'],env=env,cwd=dest,stdout=f,stderr=sub.STDOUT,timeout=2400)
    print('finished',cp.returncode,round(time.monotonic()-start,2),flush=True)
    if cp.returncode:
        print(out.read_text(encoding='utf8',errors='replace')[-2000:])
        sys.exit(cp.returncode)
else:
    dest=(cache/sys.argv[1]).resolve()
    assert dest.parent==cache.resolve() and dest.name.startswith('replay-')
job=dest/'jobs'/code
meta=read(job/'result.json')
F=dest/meta['folder'];raw=F.parents[1]
D=root/'runs'/original/'four/shell'
assert meta['agent_runtime']==False and meta['reuse_raw']==prior
assert read(job/'set.json')==read(root/('jobs/rain-01/set.json' if rain else 'release/dawn.json'))
if rain:
    assert meta['selection']['plain_rechecked'] and meta['selection']['rejected_wall_mm']==.1226
    assert not list((dest/'runs/rain-01-final').rglob('*.3mf'))
else:assert meta['selection']['selected']=='relief'
assert meta['parts']==read(D/'manifest.json')['sha256']
assert all(sha(F/'stl'/(k+'.stl'))==v for k,v in meta['parts'].items())
assert (job/'precheck/index.html').read_bytes()==(root/('jobs/rain-01/precheck/index.html' if rain else 'runs/dawn-04/index.html')).read_bytes()
assert all(sha(raw/k/'raw.glb')==sha(root/'runs'/original/k/'raw.glb') for k in ['one','four'])
zpath=job/(code+'-A1mini.zip')
assert sha(zpath)==read(job/'package.json')['sha256']
ref=D/'study/infill-8/plates'
plates=[]
with ZipFile(zpath) as kit:
    assert kit.testzip() is None and kit.read('review/index.html')==(job/'precheck/index.html').read_bytes()
    assert len([k for k in kit.namelist() if k.endswith('.stl')])==8
    for original in sorted(ref.glob('*.3mf')):
        replay=F/'study/infill-8/plates'/original.name
        assert kit.read('plates/'+original.name)==replay.read_bytes()
        with ZipFile(original) as a,ZipFile(replay) as b:
            names={k for k in a.namelist() if k.endswith('.model')}
            assert names=={k for k in b.namelist() if k.endswith('.model')}
            same=all(a.read(k)==b.read(k) for k in names)
            c='Metadata/project_settings.config'
            assert same and json.loads(a.read(c))==json.loads(b.read(c))
            plates.append(dict(name=original.name,model_xml_equal=same,settings_equal=True))
assert len(plates)==3
print('PASS',len(plates),meta['grams'],meta['seconds'])
report=dict(source_sha256=sha(archive),empty_cache=True,render=False,ai_inference=False,prior=prior,inputs='jobs/'+code,command=f'produce.py build {code} --reuse-raw {prior} --no-render',started=meta['start_utc'],finished=meta['finish_utc'],stl=meta['parts'],grams=meta['grams'],seconds=meta['seconds'],profile_equal=True,projection_review_equal=True,pack_reopened=True,plates=plates,selection=meta['selection'])
(root/('audit/rebuild-rain.json' if rain else 'audit/rebuild.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
