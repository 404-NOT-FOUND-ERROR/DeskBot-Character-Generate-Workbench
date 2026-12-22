"""Verify the portable package alone, including offline page destinations and nested projects."""
import hashlib,io,posixpath,re,sys,json,zipfile,subprocess,tempfile
from pathlib import Path,PurePosixPath
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote
from xml.etree import ElementTree as etree
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from studio.common import ROOT,digest,dump

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.entries=[];self.citations=[]
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if tag=='a' and k=='href' and v and v.startswith('https://'):
                self.citations.append(v)
            elif k in ('src','poster','href') and v:self.entries.append(v)

def verify(z):
    assert not z.testzip()
    names=set(z.namelist())
    assert len(names)==len(z.infolist())==len({s.lower() for s in names})
    assert not any(s.endswith(('.gcode','.exe','.pyc','.npz')) for s in names)
    sums={}
    for row in z.read('SHA256SUMS.txt').decode().splitlines():
        code,path=row.split('  ',1)
        assert path not in sums and sha(z.read(path))==code
        sums[path]=code
    assert set(sums)|{'SHA256SUMS.txt'}==names
    links=set();citations=set()
    for n in names:
        s=PurePosixPath(n)
        assert not s.is_absolute() and '..' not in s.parts and '\\' not in n
        if s.suffix.lower() in ('.html','.json','.txt','.md','.svg'):
            doc=z.read(n).decode('utf8')
            assert not re.search(r'(?:[A-Z]:[\\/]Users[\\/]|[A-Z]:[\\/]DeskBot-refinement[\\/])',doc,re.I),n
            if s.suffix=='.json':json.loads(doc)
            if s.suffix=='.html':
                page=Links();page.feed(doc);hrefs=page.entries
                citations.update(page.citations)
            elif s.suffix=='.md':hrefs=re.findall(r'\]\(([^)]+)\)',doc)
            else:continue
            for url in hrefs:
                u=urlsplit(url)
                if u.scheme=='data' or not u.path:continue
                assert not u.scheme and not u.netloc,(n,url)
                target=posixpath.normpath(posixpath.join(posixpath.dirname(n),unquote(u.path)))
                assert target in names,(n,target)
                links.add(target)
    return dict(entries=len(names),hashed_files=len(sums),static_destinations=len(links),optional_web_links=sorted(citations))

def full(file):
    assert __debug__
    with zipfile.ZipFile(file) as outer:
        checks={'package':verify(outer),'sha256':digest(file)}
        project=json.loads(outer.read('review/case.json'))
        with tempfile.TemporaryDirectory(prefix='audit-offline-',dir=ROOT/'.cache/tmp') as extracted:
            for name in outer.namelist():
                assert (Path(extracted)/name).resolve().is_relative_to(Path(extracted).resolve()) and ':' not in name
            outer.extractall(extracted)
            subprocess.run(['node',str(here/'test_review.cjs'),project['case'],extracted],cwd=ROOT,check=True,timeout=120)
            checks['unpacked_dom']=True
        for key,link in [('assembly.blend','renderHash'),(project['plate'],'packageHash')]:
            prefix='review/' if key.endswith('blend') else ''
            assert sha(outer.read(prefix+key))==project[link]
        assert project['movie'] and project['digitalOnly']
        proof=json.loads(outer.read('review/motion-check.json'))
        assert proof['decoded']==230 and proof['sha256']==sha(outer.read('assembly.mp4'))
        assert sha(outer.read('sheet.png'))==project['hash']==sha(outer.read('drawings/'+project['tag']+'/sheet.png'))
        inputs=json.loads(outer.read('review/four-raw.inference.json'))
        assert inputs['local'] and inputs['glb_sha256']==sha(outer.read('review/hunyuan-original.glb'))
        with zipfile.ZipFile(io.BytesIO(outer.read(project['plate']))) as kit:
            checks['kit']=verify(kit)
            plates={}
            for f in kit.namelist():
                if not f.endswith('.3mf'):continue
                with zipfile.ZipFile(io.BytesIO(kit.read(f))) as plate:
                    assert not plate.testzip()
                    assert not any(x.lower().endswith('.gcode') for x in plate.namelist())
                    models=[x for x in plate.namelist() if x.endswith('.model')]
                    for x in models:etree.fromstring(plate.read(x))
                    root=etree.fromstring(plate.read('3D/3dmodel.model'))
                    items=len(root.findall('.//{*}item'))
                    assert items>0 and root.get('unit')=='millimeter'
                    plates[f]=items
            assert len(plates)==4 and sum(v for k,v in plates.items() if k.startswith('plates/'))==8
            checks['3mf']=plates
    checks['verified']=True
    return checks
if __name__=='__main__':
    f=ROOT/'release/S17-Rain-17-Full.zip'
    result=full(f)
    dump(ROOT/'jobs/rain-09/bundle-validation.json',result)
    print(result)
