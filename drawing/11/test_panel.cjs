'use strict';
const fs=require('node:fs'),path=require('node:path');
const assert=require('node:assert/strict');
const {parseHTML}=require('linkedom');
const root=path.join(__dirname,'results');
const {document,window}=parseHTML(fs.readFileSync(path.join(root,'index.html'),'utf8'));
const by=id=>document.getElementById(id), list=s=>[...document.querySelectorAll(s)];
const location={hash:''};
by('title').scrollIntoView=()=>{};
by('show').checked=true;
new Function('document','window','location',document.querySelector('script').textContent)(document,window,location);
const visible=()=>list('[data-key]').filter(b=>!b.hidden);
assert.equal(visible().length,14);
assert.match(by('title').textContent,/白羽/);
assert.match(by('photo').src,/calibrated\.png$/);
function check(el,attr='href'){
    assert.ok(fs.existsSync(path.join(root,el.getAttribute(attr))),el.outerHTML.slice(0,160))
}
for(const card of visible()){
    card.click();
    const ok=card.dataset.route==='views';
    check(by('original'));check(by('request'));check(by('photo'),'src');
    assert.equal(by('get').hidden,!ok);
    assert.equal(by('copy').hidden,ok);
    if(ok)check(by('get'));
    else assert.equal(by('get').getAttribute('href'),null);
    by('raw').click();assert.match(by('photo').src,/original\.png$/);
    assert.equal(by('metrics').children.length,8);
    assert.equal(by('markers').getAttribute('d').split('M').length-1,2);
    assert.equal(by('silhouette').getAttribute('d').split('M').length-1,4);
    for(const opt of list('[data-view]')){
        opt.click();
        const width=+by('marks').getAttribute('viewBox').split(' ')[2];
        assert.equal(width,{all:1824,mic:520,gap:285}[opt.dataset.view]);
    }
    if(ok){by('placed').click();assert.match(by('photo').src,/calibrated\.png$/)}
    else assert.ok(by('issues').children.length>0);
}
for(const b of list('[data-filter]')){
    b.click();assert.equal(visible().length,{any:14,views:5,redraw:9}[b.dataset.filter]);
}
by('show').checked=false;by('show').onchange();
assert.equal(by('marks').style.display,'none');
console.log('PASS 14 cases, filters, PNG and request links, raw/placed toggle, overlays and rejection controls');
