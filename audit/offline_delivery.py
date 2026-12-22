"""Validation independent of the build tree. Check offline navigation, data URLs and both downloads."""
from pathlib import Path,PurePosixPath
import sys,zipfile,json,hashlib,re,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.common import ROOT,read,dump,digest
from deliver import validate_links
B=ROOT/'release/S17-WishLab-offline.zip'
def sha(data):return hashlib.sha256(data).hexdigest()
def scan(z):
    names=set(z.namelist())
    assert len(names)==len(z.namelist())
    assert not any(re.search(r'(?:^|/)(?:\.cache|local|\.venv|weights|logs|\.git)(?:/|$)|\.(?:csv|log|pyc|safetensors|blend1)$',s) for s in names)
    lookup={}
    for line in z.read('SHA256SUMS.txt').decode('utf-8').splitlines():
        stored,name=line.split('  ',1);lookup[name]=stored
    assert set(lookup)==names-{'SHA256SUMS.txt'}
    for name,v in lookup.items():
        p=PurePosixPath(name)
        assert not p.is_absolute() and '..' not in p.parts and ':' not in name and '\\' not in name
        data=z.read(name)
        assert sha(data)==v
        if name.endswith(('.html','.json','.md','.txt','.py')):
            assert not re.search(br'(?:[A-Za-z]:[\\/](?:Users|DeskBot-refinement))',data),name
    links=validate_links({n:z.read(n) if n.endswith(('.html','.md')) else b'' for n in names})
    return {'names':len(names),'links':links,'checksums':len(lookup)}
def trial():
    checks={}
    with zipfile.ZipFile(B) as z:
        checks['viewer']=scan(z)
        names=set(z.namelist())
        required=['web/vendor/OrbitControls.js','web/vendor/three.min.js','web/viewer.js','web/rain-lab.js','web/rain.js','web/data/model.js','web/data/rain-model.js']
        for k in range(3):
            for n in ('','rain-'):required.append('web/data/'+n+'plate-'+str(k)+'.js')
        for key in ('left','right','front','back','hero'):
            for arm in ('one','four','four/first-coat','four/shell'):
                required.append('runs/rain-01-fit/'+arm+'/'+key+'.png')
            required.append('runs/rain-01-fit/four/shell/'+('clay' if key=='hero' else 'clay-'+key)+'.png')
            if key!='hero':required.append('jobs/rain-01/precheck/views/'+key+'.png')
        for folder in ('round-A/','round-B/','round-C/',''):
            required.append('jobs/rain-01/'+folder+'sheet.png')
        assert set(required)<=names,sorted(set(required)-names)
        checks['dynamic_assets']=len(required)
        for path in ['release/Dawn-S17-A1mini.zip','jobs/rain-01/rain-01-A1mini.zip','release/S17-WishLab-source.zip']:
            raw=z.read(path)
            assert sha(raw)==digest(ROOT/path)
            with zipfile.ZipFile(io.BytesIO(raw)) as sub:
                checks[path]=scan(sub)
                if 'A1mini' in path:
                    profile=json.loads(sub.read('profile.json'))
                    q='release/dawn.json' if 'Dawn' in path else 'release/rain.json'
                    assert profile==json.loads(z.read(q))
                    m=json.loads(sub.read('manifest.json'))
                    assert profile['parts']==m['sha256']
                    assert all(sha(sub.read('stl/'+k+'.stl'))==v for k,v in profile['parts'].items())
                    assert len([n for n in sub.namelist() if n.endswith('.3mf')])==4
                    assert len([n for n in sub.namelist() if n.endswith('.stl')])==8
        assert json.loads(z.read('audit/rebuild.json'))['source_sha256']==sha(z.read('release/S17-WishLab-source.zip'))
        assert json.loads(z.read('audit/rebuild-rain.json'))['source_sha256']==sha(z.read('release/S17-WishLab-source.zip'))
        for item in ['release/Dawn-motion.mp4','release/Rain-motion.mp4','runs/dawn-06/four/shell/assembly.blend','runs/rain-01-fit/four/shell/assembly.blend']:
            assert sha(z.read(item))==digest(ROOT/item)
    for line in (B.parent/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines():
        v,k=line.split('  ',1)
        assert digest(B.parent/k)==v
    checks.update(no_private_registry=True,unverified_device=True,offline_sha256=digest(B))
    dump(ROOT/'audit/downloads.json',checks)
    return checks
if __name__=='__main__':print(trial())
