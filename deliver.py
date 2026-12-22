"""Distribution manifest and closed-world link checks for this trial. Never includes a user database."""
from studio.common import *
from kit import examine,pack,archive
from pathlib import PurePosixPath
from urllib.parse import urlsplit,unquote
from html.parser import HTMLParser
from zipfile import ZipFile
import re,tempfile,subprocess,posixpath
REL=ROOT/'release';D='runs/dawn-06/four/shell'
F=ROOT/D;S=F/'study/infill-8'
ARTIFACTS={'print':'Dawn-S17-A1mini.zip','source':'S17-WishLab-source.zip','offline':'S17-WishLab-offline.zip'}
def add(store,*paths):
    for name in paths:
        if isinstance(name,Path):name=name.relative_to(ROOT).as_posix()
        f=ROOT/name
        assert f.is_file() and f.resolve().is_relative_to(ROOT) and not name.startswith(('local/','.cache/'))
        store[name]=f
def pattern(store,*patterns):
    for spec in patterns:
        found=sorted(x for x in ROOT.glob(spec) if x.is_file())
        assert found,spec
        add(store,*found)
class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.local=[];self.ids=[]
    def handle_starttag(self,tag,items):
        attrs=dict(items)
        if 'id' in attrs:self.ids.append(attrs['id'])
        for key in ('src','href','poster'):
            if attrs.get(key):self.local.append(attrs[key])
def validate_links(mapping):
    pages={};count=0
    def data(v):return (v if isinstance(v,bytes) else v.read_bytes()).decode('utf-8-sig')
    for name,v in mapping.items():
        if name.endswith('.html'):
            parser=Links();parser.feed(data(v));parser.close()
            assert len(parser.ids)==len(set(parser.ids)),name
            pages[name]=parser
    for name,p in pages.items():
        for href in p.local:
            u=urlsplit(href)
            if u.scheme in ('http','https'):continue
            assert not u.scheme and not u.netloc,(name,href)
            t=posixpath.normpath(posixpath.join(posixpath.dirname(name),unquote(u.path))) if u.path else name
            assert t in mapping,(name,href,t)
            if u.fragment and t in pages:assert unquote(u.fragment) in pages[t].ids,(t,u.fragment)
            count+=1
    for src in ('release/prompts.md','release/rain-prompts.md'):
        if src not in mapping:continue
        for target in re.findall(r'\]\((\.\./[^)]+)\)',data(mapping[src])):
            assert target[3:] in mapping,target
            count+=1
    return count
def verify_output():
    import pipeline_v4 as p
    assert p.protocol()==read(p.LOCK4)['protocol']
    first=ROOT/'runs/dawn-01'
    second=ROOT/'runs/dawn-04'
    proof=examine(F)
    assert proof['layer_count']==763 and proof['grams']==129.54 and proof['seconds']==17824
    assert len(proof['parts'])==8 and len(proof['plates'])==3
    for i in range(1,7):
        q=ROOT/'runs'/f'dawn-{i:02}'
        master=first if i<=3 else second
        assert digest(q/'sheet.png')==digest(master/'sheet.png')
        assert digest(q/'role.json')==digest(first/'role.json')
        assert read(q/'start.json')['inputs']==digest(q/'sheet.png')
        assert read(q/'preflight.json')['passed']
        for a in ('one','four'):
            raw=q/a/'raw.glb';j=read(q/a/'raw.inference.json')
            assert j['glb_sha256']==digest(raw)==digest(master/a/'raw.glb')
            assert j['image_input']==digest(q/(a+'.npz'))
            assert j['local'] and (j['steps'],j['resolution'],j['seed'],j['guidance'])==(40,384,17,5.)
            assert j['model_sha256']=='d36f5881bcdc56726b73e517cd444c13c60732431622da7268145355c8d38e9c'
        m=read(q/'four/shell/manifest.json')
        assert m['inputs']['source']==digest(q/'four/raw.glb')
        assert m['geometry_validated']==(i not in (1,3))
        assert bool(list((q/'four/shell/plates').glob('*.3mf')))==m['geometry_validated']
    sc=read(F/'scene_check.json')
    assert sc['alignment_ok'] and sc['no_external_slider'] and len(sc['original_component_alignment'])==18
    assert sc['assembly_sha256']==digest(F/'assembly.blend') and sc['socket_count']==2
    rep=read(ROOT/'audit/repeatability.json')
    assert all(rep['raw_glb_bytes'].values()) and all(rep['stl_bytes'].values())
    assert all(v['model_xml_equal'] and v['settings_delta_keys']==[] for v in rep['cold_slice'].values())
    assert read(ROOT/'jobs/independent/result.json')['parts']==proof['parts']
    assert digest(ROOT/'jobs/independent/set.json')==digest(REL/'dawn.json')
    assert digest(REL/'images/hero.png')==digest(F/'hero.png') and digest(REL/'images/clay.png')==digest(F/'clay.png')
    return proof
def inputs(d):
    for base,items in {
      'runs/dawn-01':'concept.png concept-prompt.txt sheet.png sheet-prompt.txt',
      'runs/dawn-04':'role.json concept.png concept-prompt.txt sheet.png sheet-prompt.txt',
      'guides':'S17.png hero.png anchors.json'}.items():
        for s in items.split():add(d,base+'/'+s)
    add(d,'release/prompts.md','docs/本机引擎.md','release/dawn.json','release/book.css')
    add(d,'release/rain-prompts.md','release/rain.json')
    for n in ('role.json','concept.png','concept-prompt.txt','sheet.png','sheet-prompt.txt','concept-brief.txt','views-brief.txt','S17.png','S17-hero.png'):
        add(d,'jobs/rain-01/'+n)
    for a in ('A','B','C'):
        folder='jobs/rain-01/round-'+a+'/'
        add(d,folder+'sheet.png',folder+'sheet-prompt.txt',folder+'precheck/revision-brief.txt',folder+'precheck/preflight.json')
        if a!='A':add(d,folder+'precheck/side-observation.json')
def source():
    d={}
    core='alignment audit_parts coating colorproof collection_plan finish gauge input_review inspection interface kit lightweight look make_shell measure pigment pipeline_v2 pipeline_v3 pipeline_v4 produce qa qualify run shop_map side_check sight wardrobe'
    core+=' view_order selection accent closet intent_prompt intent_check web_model'
    add(d,*(s+'.py' for s in core.split()),'requirements.txt','config/history.json','config/printer.json','config/rules.json','audit/protocol-v1.zip','workshop.py','启动愿望工坊.cmd')
    pattern(d,'engine/*.py','engine/*.txt','engine/*.json','assets/*.npz','assets/*.json','studio/*.py','tools/*.py','audit/protocol-v*.json')
    inputs(d)
    d['config/local.json']=json.dumps({'blender':'blender','bambu':'bambu-studio','engine':'../DeskBot-Studio/.engine','machine_fallback_profiles':''},indent=2).encode()
    add(d,'build/gauge/slice.json','build/gauge/instructions.json','build/gauge/plates/00-calibration.3mf',
        'runs/dawn-06/role.json',D+'/manifest.json')
    pattern(d,D+'/stl/*.stl','jobs/example/*.png','jobs/example/*.txt')
    add(d,'jobs/example/role.json')
    for name in ('one','four'):
        for f in ['raw.glb','raw.inference.json']:add(d,'runs/dawn-04/'+name+'/'+f)
        for f in ['raw.glb','raw.inference.json']:
            d['runs/rain-reference/'+name+'/'+f]=ROOT/'runs/rain-01-fit'/name/f
    for n in ('role.json','sheet.png','concept.png','concept-prompt.txt','sheet-prompt.txt'):
        d['runs/rain-reference/'+n]=ROOT/'runs/rain-01-fit'/n
    for n in ('LICENSE','NOTICE'):add(d,'models/Hunyuan3D-2mv/'+n)
    d['README.md']=ROOT/'docs/本机引擎.md'
    add(d,'audit/closet_test.py')
    for k,v in read(ROOT/'audit/protocol-v1.json')['files'].items():
        assert k in d and digest(d[k])==v,k
    count=validate_links(d)
    res=archive(REL/ARTIFACTS['source'],d)
    res['links']=count
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as td:
        t=Path(td)
        with ZipFile(REL/res['file']) as z:z.extractall(t)
        # No host application's paths; the ZIP must pass these in the temporary clean tree.
        env=dict(os.environ,PYTHONPATH='',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',TEMP=str(t),TMP=str(t))
        for args in (['qa.py'],['produce.py','check','example'],['produce.py','check','rain-01'],['audit/closet_test.py']):
            cp=subprocess.run([sys.executable,'-u',*args],cwd=t,env=env,capture_output=True,timeout=360)
            assert cp.returncode==0,(args,cp.stdout.decode()[-800:],cp.stderr.decode()[-800:])
        assert (t/'jobs/example/precheck/revision-brief.txt').is_file()
        assert read(t/'jobs/rain-01/precheck/preflight.json')['passed']
        assert read(t/'audit/offline-tests.json')['side_order_checked']['second_character']
        assert read(t/'audit/offline-tests.json')['source_and_raw_verified']
    res['extracted_qa_and_example']=True
    return res
RAIN='runs/rain-01-fit'
J='jobs/rain-01'
R=RAIN+'/four/shell'
def rain_check():
    src=ROOT/RAIN;out=ROOT/R;job=ROOT/J
    original=read(job/'result.json')
    mf=read(out/'manifest.json')
    rec=read(job/'selection.json')
    assert original['folder']==R and original['parts']==mf['sha256'] and not original['physical_verified']
    assert original['selection']==rec and rec['plain_rechecked'] and rec['same_input']
    assert rec['plain_wall_mm']==mf['min_wall_sample_mm']==1.47848 and rec['rejected_wall_mm']==.1226
    assert digest(job/'sheet.png')==digest(src/'sheet.png')==original['artwork']
    assert digest(job/'role.json')==digest(src/'role.json')
    assert mf['geometry_validated'] and mf['projection_validated'] and not mf.get('test_control')
    assert read(job/'placement.json')['selected']==mf['identity']['layout']
    assert mf['identity']['layout']['points']!=read(F/'manifest.json')['identity']['layout']['points']
    for arm in ('one','four'):
        x=read(src/arm/'raw.inference.json')
        assert x['glb_sha256']==digest(src/arm/'raw.glb') and digest(src/(arm+'.npz'))==x['image_input']
        assert x['local'] and (x['steps'],x['resolution'],x['seed'],x['guidance'])==(40,384,17,5.)
        assert x['model_sha256']==read(ROOT/'runs/dawn-04'/arm/'raw.inference.json')['model_sha256']
        assert x['glb_sha256']!=digest(ROOT/'runs/dawn-04'/arm/'raw.glb')
    assert mf['inputs']['source']==digest(src/'four/raw.glb')
    assert not list((ROOT/'runs/rain-01-final').rglob('*.3mf'))
    for f,h in rec['excluded'].items():assert digest(ROOT/'runs/rain-01-final/four/shell'/f)==h
    sc=read(out/'scene_check.json')
    assert sc['alignment_ok'] and len(sc['original_component_alignment'])==18 and sc['no_external_slider']
    assert sc['socket_count']==2 and sc['assembly_sha256']==digest(out/'assembly.blend')
    eyes=read(out/'coat-check.json')['contrast']
    assert len(eyes['components'])==2 and eyes['geometry_changed']==False
    for k in ('front','left','right','back','hero'):assert (src/'four/first-coat'/(k+'.png')).exists()
    assert read(ROOT/'audit/recall.json')['loaded']==['曦绒','听雨','曦绒']
    assert read(ROOT/'audit/rebuild-rain.json')['source_sha256']==digest(REL/ARTIFACTS['source'])
    assert read(ROOT/'audit/rebuild-rain.json')['stl']==mf['sha256']
    assert all(v['model_xml_equal'] and v['settings_equal'] for v in read(ROOT/'audit/rebuild-rain.json')['plates'])
    assert read(ROOT/'audit/offline-tests.json')['side_order_checked']['second_character']
    proof=examine(out)
    assert proof['grams']==120.0 and proof['seconds']==16605 and proof['parts']==original['parts']
    z=job/'rain-01-A1mini.zip'
    assert original['package']==read(job/'package.json') and original['package']['sha256']==digest(z)
    with ZipFile(z) as h:
        assert h.testzip() is None
        listing=h.namelist()
        assert len([n for n in listing if n.endswith('.3mf')])==4
        assert len([n for n in listing if n.endswith('.stl')])==8
        assert json.loads(h.read('profile.json'))==read(job/'set.json')
        assert h.read('review/index.html')==(job/'precheck/index.html').read_bytes()
        assert h.read('manifest.json')==(out/'study/infill-8/manifest.json').read_bytes()
        for name in ('hero','clay','rear','explode','inside','interior','brow','clay-back'):
            assert h.read('images/'+name+'.png')==(out/(name+'.png')).read_bytes()
        for k,v in original['parts'].items():assert hashlib.sha256(h.read('stl/'+k+'.stl')).hexdigest()==v
        for k,v in original['files'].items():assert hashlib.sha256(h.read('plates/'+k)).hexdigest()==v
        for line in h.read('SHA256SUMS.txt').decode().splitlines():
            v,k=line.split('  ',1);assert hashlib.sha256(h.read(k)).hexdigest()==v
        count=validate_links({k:h.read(k) if k.endswith('.html') else b'' for k in listing})
    return dict(original['package'],links=count,file='../jobs/rain-01/'+z.name)
def rain_files(d):
    add(d,'release/second.html','audit/rain-order.json','audit/section.json','audit/recall.json','audit/rebuild-rain.json')
    add(d,'audit/closet.json','audit/plate-counts.json','audit/closet-window.json')
    assert digest(REL/'rain.json')==digest(ROOT/J/'set.json')
    assert read(ROOT/'audit/desktop.json')['closet_py']==digest(ROOT/'closet.py')
    assert read(ROOT/'audit/desktop.json')['empty_registry_check']
    assert len(read(ROOT/'audit/closet.json')['denied_unchanged'])==12
    assert read(ROOT/'audit/closet-window.json')['saw_restore']
    assert sum(q['support_only'] for q in read(ROOT/'audit/plate-counts.json')['rain'])==173
    add(d,'release/Rain-motion.mp4','audit/rain-motion.json','audit/coat-replay.json','audit/rain-web-geometry.json','audit/rain-web-plates.json')
    pattern(d,R+'/study/infill-8/plates/*.3mf')
    c=read(ROOT/'audit/coat-replay.json')
    assert set(c)=={'dawn-06','rain-01-fit'} and all(rec['parts_equal'] and rec['max_delta']==0. and rec['paint_buffers']==8 for rec in c.values())
    motion=read(ROOT/'audit/rain-motion.json')
    assert motion['scene_sha256']==digest(ROOT/R/'assembly.blend') and motion['frames_read']==230
    assert digest(REL/'Rain-motion.mp4')==motion['mp4_sha256']
    geometry=read(ROOT/'audit/rain-web-geometry.json')
    assert geometry['sha256']==digest(ROOT/'web/data/rain-model.js') and geometry['triangle_check'] and len(geometry['items'])==45
    records=read(ROOT/'audit/rain-web-plates.json')
    assert len(records)==3 and sum(i['layers'] for i in records)==744
    for i,s in zip(records,read(ROOT/R/'study/infill-8/slice.json')['projects']):
        assert digest(ROOT/'web/data'/('rain-plate-%d.js'%i['index']))==i['web_sha256']
        assert i['plate_sha256']==s['sha256'] and i['slice_sha256']==s['sliced_sha256'] and i['name']==s['project']
        assert i['grams']==s['grams'] and i['seconds']==s['seconds']
    for n in ['selection.json','placement.json','set.json','result.json','package.json','rain-01-A1mini.zip',
               'precheck/index.html','precheck/revision-brief.txt','precheck/preflight.json','precheck/side-observation.json']:add(d,J+'/'+n)
    pattern(d,J+'/precheck/views/*.png',RAIN+'/four/first-coat/*.png',R+'/*.png')
    for k in ('one','four'):
        pattern(d,RAIN+'/'+k+'/*.png')
        add(d,*(RAIN+'/'+k+'/'+n for n in ('raw.glb','raw.inference.json','fit.json')))
    add(d,RAIN+'/comparison.json',RAIN+'/four/optical-fit.json',R+'/assembly.blend')
    for n in ('manifest','audit','report','fidelity','sight','swatches','stress','scene_check','coat-check','surface-match','study/infill-8/load','study/infill-8/manifest','study/infill-8/slice'):
        add(d,R+'/'+n+'.json')
def viewer():
    d={};inputs(d)
    rain_files(d)
    add(d,'index.html','release/guide.html','release/method.html','release/'+ARTIFACTS['print'],'release/'+ARTIFACTS['source'])
    pattern(d,'web/*.js','web/*.css','web/*.svg','web/data/*.js','web/vendor/*.js','web/vendor/*.txt','release/images/*.png','release/images/*.svg')
    add(d,'build/gauge/plates/00-calibration.3mf','runs/dawn-06/role.json','runs/dawn-04/four/raw.glb','runs/dawn-04/four/hero.png','runs/dawn-05/four/shell/clay.png')
    for v in [1,4]:
        pre=f'runs/dawn-{v:02}/'
        add(d,pre+'index.html',pre+'revision-brief.txt')
        for folder in ('views','one','four'):
            for a in ('front','left','back','right'):
                add(d,pre+folder+'/'+a+'.png')
            if folder!='views':
                add(d,pre+folder+'/raw.inference.json')
        for a in ('comparison','preflight','side-observation'):add(d,pre+a+'.json')
    for v in range(1,7):
        f=f'runs/dawn-{v:02}/four/shell/'
        for name in ('manifest','report','stress','fidelity'):add(d,f+name+'.json')
    pattern(d,'runs/dawn-02/four/shell/clay-*.png',D+'/*.png',D+'/study/infill-8/plates/*.3mf')
    add(d,D+'/assembly.blend','runs/dawn-06/four/optical-fit.json','runs/dawn-06/four/relief/summary.json',D+'/coat-check.json')
    for name in ('surface-match','scene_check','sight','audit','swatches','study/infill-8/manifest','study/infill-8/slice','study/infill-8/load'):
        add(d,D+'/'+name+'.json')
    for name in ('repeatability','reslice','identity-test','offline-tests','web-geometry','web-plates'):
        add(d,'audit/'+name+'.json')
    for name in ('release/Dawn-motion.mp4','audit/motion.json','audit/depth-proof.json','release/print-proof.json','audit/rebuild.json','audit/desktop.json'):
        if (ROOT/name).exists():add(d,name)
    assert read(ROOT/'audit/rebuild.json')['source_sha256']==digest(REL/ARTIFACTS['source'])
    assert read(ROOT/'audit/desktop.json')['workshop_py']==digest(ROOT/'workshop.py')
    assert read(ROOT/'audit/desktop.json')['entry_cmd']==digest(ROOT/'启动愿望工坊.cmd')
    motion=read(ROOT/'audit/motion.json')
    assert motion['scene_sha256']==digest(F/'assembly.blend') and motion['frames_read']==230
    assert digest(REL/'Dawn-motion.mp4')==motion['mp4_sha256']
    assert read(ROOT/'audit/web-geometry.json')['sha256']==digest(ROOT/'web/data/model.js')
    for i in read(ROOT/'audit/web-plates.json'):
        assert digest(ROOT/'web/data'/('plate-%d.js'%i['index']))==i['web_sha256']
    for n in ('LICENSE','NOTICE'):add(d,'models/Hunyuan3D-2mv/'+n)
    count=validate_links(d)
    d['README.txt']=('请完整解压到可写目录，用新版浏览器打开 index.html 或 release/second.html。无需联网。曦绒试制包在 release/Dawn-S17-A1mini.zip，听雨在 jobs/rain-01/rain-01-A1mini.zip。整套使用，请勿混件。每套解压后均有自己的 index.html 和装配说明。试切是单色，彩色仅为预览。先打印校准小样，再按实际打印机重新切片。数字试制尚未实装。源码包另见 release/S17-WishLab-source.zip。').encode('utf-8-sig')
    res=archive(REL/ARTIFACTS['offline'],d)
    res['links']=count
    return res
def print_set():
    z=REL/ARTIFACTS['print']
    if not z.is_file() or '--refresh-print' in sys.argv:pack(F,z,True)
    with ZipFile(z) as h:
        assert h.testzip() is None
        listing=h.namelist()
        ref=read(S/'manifest.json');assert h.read('manifest.json')==(S/'manifest.json').read_bytes()
        assert len([n for n in listing if n.endswith('.3mf')])==4
        assert len([n for n in listing if n.endswith('.stl')])==8
        assert h.read('guide.html')==(REL/'guide.html').read_bytes()
        assert h.read('book.css')==(REL/'book.css').read_bytes()
        assert h.read('review/index.html')==(ROOT/'runs/dawn-04/index.html').read_bytes()
        for v in ('front','left','back','right'):
            assert h.read('review/views/'+v+'.png')==(ROOT/'runs/dawn-04/views'/(v+'.png')).read_bytes()
        for n in ('explode','interior','clay-back','brow','hero','clay'):
            assert h.read('images/'+n+'.png')==(F/(n+'.png')).read_bytes()
        for name in ('profile.json','dawn.json'):assert json.loads(h.read(name))==read(REL/'dawn.json')
        for k,v in ref['sha256'].items():assert hashlib.sha256(h.read('stl/'+k+'.stl')).hexdigest()==v
        for p in read(S/'slice.json')['projects']:assert hashlib.sha256(h.read('plates/'+p['project'])).hexdigest()==p['sha256']
        for line in h.read('SHA256SUMS.txt').decode().splitlines():
            v,k=line.split('  ',1);assert hashlib.sha256(h.read(k)).hexdigest()==v
        count=validate_links({k:h.read(k) if k.endswith('.html') else b'' for k in listing})
    return dict(file=z.name,files=len(listing)-1,bytes=z.stat().st_size,sha256=digest(z),reopened=True,links=count)
def main():
    if not __debug__:raise RuntimeError('Verification requires assertions')
    if '--source' in sys.argv:
        rec=source();dump(ROOT/'audit/source.json',rec);print(rec);return
    results={'verified':verify_output(),'print':print_set()}
    results['rain']=rain_check()
    print(results['rain'],flush=True)
    print(results['print'],flush=True)
    if '--reuse-source' in sys.argv:
        info=read(ROOT/'audit/source.json');assert info['sha256']==digest(REL/ARTIFACTS['source'])
        results['source']=info
    else:
        results['source']=source()
        dump(ROOT/'audit/source.json',results['source'])
    print(results['source'],flush=True)
    results['offline']=viewer()
    print(results['offline'],flush=True)
    dump(ROOT/'audit/release.json',results)
    atomic(REL/'SHA256SUMS.txt',''.join(results[n]['sha256']+'  '+results[n]['file']+'\n' for n in [*ARTIFACTS,'rain']))
if __name__=='__main__':main()
