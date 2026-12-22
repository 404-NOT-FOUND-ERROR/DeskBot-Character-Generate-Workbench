"""Validate local links, exercise gallery interactions, then make a separate source snapshot."""
from pathlib import Path
import sys, zipfile, re, hashlib, subprocess, html.parser
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.common import *
from kit import archive
def verify():
    root=ROOT/'jobs/rain-02'
    old=ROOT/'release/S17-WishLab-source.zip'
    with zipfile.ZipFile(old) as z:
        f={p:z.read(p) for p in z.namelist() if p!='SHA256SUMS.txt'}
        for entry in z.read('SHA256SUMS.txt').decode().splitlines():
            h,k=entry.split('  ',1)
            assert hashlib.sha256(f[k]).hexdigest()==h
    def add(p):
        assert p.is_file()
        f[p.relative_to(ROOT).as_posix()]=p
    for name in ['intent_prompt.py','intent_check.py','produce.py','workshop.py','web_model.py','inspection.py',
        'docs/从意向图到混元.md','audit/intent_ui_test.py','audit/intent-ui.json','audit/web-bridge-test.json','audit/rain_gallery.py','audit/rain_gallery.template.html','jobs/rain-01/precheck/side-observation.json']:
        add(ROOT/name)
    for p in (ROOT/'jobs/rain-01/precheck/views').glob('*.png'):add(p)
    for p in root.rglob('*'):
        if p.is_file() and p.suffix in ('.txt','.png','.json','.html','.npz') and not {'previous','local','private'}&set(p.parts):
            add(p)
    assert not (root/'started.json').exists() and not (root/'result.json').exists()
    f['README.md']=('# S17 意向图与混元试验版\n\n[六次改稿](jobs/rain-02/index.html)　·　[新版操作说明](docs/从意向图到混元.md)\n\n').encode()+f['README.md']
    for n in read(root/'web-trial.json')['jobs']:
        for k,h in n['inputs'].items():assert digest(ROOT/'jobs'/n['job']/'precheck/views'/(k+'.png'))==h
    class Links(html.parser.HTMLParser):
        count=0
        def handle_starttag(self,tag,attrs):
            for k,v in attrs:
                if k in ['src','href'] and not v.startswith('#'):
                    p=(src.parent/v).resolve()
                    assert p.is_file() and p.relative_to(ROOT).as_posix() in f,p
                    self.count+=1
    parser=Links()
    for src in [root/'index.html',root/'precheck/index.html']:
        parser.feed(src.read_text(encoding='utf8'))
    script=(root/'index.html').read_text(encoding='utf8').split('<script>')[1].split('</script>')[0]
    mock="""const assert=require("node:assert/strict"), map={};
    function item(){return {children:[],classList:{toggle(k,v){this[k]=v}},setAttribute(k,v){this[k]=v},append(c){this.children.push(c)}}}
    const document={createElement:item,getElementById:k=>map[k]??=item()};
    """
    verify="""
    assert.equal(el('tabs').children.length,6);assert.equal(el('full').href,'concept-F.png');
    el('tabs').children.forEach((btn,i)=>{btn.onclick(); assert.equal(btn['aria-pressed'],'true');
    assert.equal(el('tabs').children.filter(c=>c['aria-pressed']==='true').length,1);
    assert.ok(el('lines').innerHTML.includes('ellipse'));assert.ok(el('stats').innerHTML.includes(records[i].stats[0].toFixed(2)));
    for (let key of ['prompt','full','metrics'])assert.ok(require('fs').existsSync(el(key).href))});
    for(let checked of [true,false]){el('overlay').onchange({target:{checked}});assert.equal(el('lines').classList.hide,!checked)}
    """
    subprocess.run(['node','-'],input=mock+script+verify,cwd=root,check=True,text=True,encoding='utf8')
    assert read(ROOT/'audit/intent-ui.json')['workshop']==digest(ROOT/'workshop.py')
    test=read(ROOT/'audit/web-bridge-test.json')
    assert test['operator']==digest(ROOT/'produce.py') and test['engineer']==digest(ROOT/'web_model.py')
    print('PASS gallery',parser.count,'links, six choices, calibration on/off')
    rec=archive(ROOT/'release/S17-WishLab-intent-source.zip',f)
    dump(ROOT/'audit/intent-release.json',dict(snapshot=rec,checked_links=parser.count,script_test='node_dom_stub',web_mesh=False))
    print(rec)
if __name__=='__main__':verify()
