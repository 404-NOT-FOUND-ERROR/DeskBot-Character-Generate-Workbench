"""Exercise import as an independent operator would, using a known control, never a claimed web result."""
from pathlib import Path
import sys,tempfile,shutil,zipfile,os,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.common import *
def test():
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as td:
        w=Path(td)
        with zipfile.ZipFile(ROOT/'release/S17-WishLab-source.zip') as z:z.extractall(w)
        for n in ('produce.py','intent_prompt.py','intent_check.py','web_model.py','workshop.py','inspection.py','config/local.json'):
            shutil.copyfile(ROOT/n,w/n)
        print('控制试验开始。来源为旧版已交付本机原模。',flush=True)
        env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',PYTHONPATH='',TMP=td,TEMP=td)
        sample=w/'jobs/rain-01'
        origin=ROOT/'runs/rain-01-fit/four/raw.glb'
        ref=read(ROOT/'jobs/rain-01/result.json')
        p=subprocess.run([sys.executable,'-u','produce.py','build','rain-01','--import-glb',str(origin),'--no-render'],cwd=w,env=env)
        assert p.returncode==0
        review=(sample/'precheck/index.html').read_text(encoding='utf8')
        assert '导入原模与画稿' in review and '单图原模' not in review
        generated=read(sample/'result.json')
        assert generated['external_sha256']==digest(origin) and not generated['inference']
        assert generated['parts']==ref['parts']
        f=w/generated['folder']
        assert not (f.parents[1]/'one').exists()
        assert len(generated['files'])==3 and len(generated['parts'])==8
        assert generated['package']['reopened']
        dump(ROOT/'audit/web-bridge-test.json',dict(test='archive_control_only',web_artifact=False,source=digest(origin),engineer=digest(ROOT/'web_model.py'),operator=digest(ROOT/'produce.py'),inference=False,sha_match=len(generated['parts']),plates=3,reopened=True,estimate_g=generated['grams'],seconds=generated['seconds'],physical=False))
        print('PASS EXTERNAL CONTROL')
if __name__=='__main__':test()
