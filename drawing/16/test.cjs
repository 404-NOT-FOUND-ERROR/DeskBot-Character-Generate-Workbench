'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {parseHTML}=require('linkedom'),{sha}=require('../window.cjs');
const read=p=>fs.readFileSync(path.resolve(__dirname,p));
const data=JSON.parse(read('audit.json'));
const {document}=parseHTML(read('index.html').toString());
const dom=new Function('document',document.querySelector('script').textContent+'\nreturn D')(document);
assert.deepEqual(dom,data);
assert.equal(data.reference_sha256,sha(read(data.reference)));
assert.equal(data.dispatch,false);assert.equal(data.physical_verified,false);
const all=x=>Array.from(document.querySelectorAll(x));
assert.deepEqual(data.profiles.profiles.map(p=>p.outer_wall_line_width),['0.42','0.42','0.22','0.22']);
assert.equal(all('tbody tr').length,4);
for(const r of data.rows){
 assert.ok(r.first.checks.joint.review);
 assert.ok(!r.second.checks.joint.review && r.second.checks.passed && r.post.passed);
 assert.equal(r.render.max_fixed_delta,0);
 assert.equal(sha(read(r.art)),r.render.sha256);
 assert.deepEqual(r.post.joint,r.second.checks.joint);
 for (const t of [r.first,r.second]){
  assert.equal(t.checks.sha256,sha(read(t.image)));
  const q=JSON.parse(read(t.request));
  assert.equal(q.reference_sha256,data.reference_sha256);
  assert.deepEqual(q.images,['S17-window-45.png']);
  assert.equal(q.sha256,t.checks.sha256);
 }
 assert.ok(r.second.checks.probes.every(t=>t.swipe_lost===0 && t.ports.every(c=>c.ok)));
}
assert.equal(all('button[data-mode]').length,5);
assert.equal(all('button[data-zoom]').length,4);
for(const button of all('button[data-mode]')){
 button.click();
 const mode=button.dataset.mode,match=data.rows.find(r=>r.key===mode);
 const expected=match?[match.baseline,match.first.image,match.art]:data.rows.map(r=>mode==='audit'?r.second.image:r.art);
 assert.deepEqual(all('article img').map(i=>i.getAttribute('src')),expected);
 assert.equal(all('article rect').length,mode==='audit'?3:0);
 for(const option of all('button[data-zoom]')){
  option.click();
  assert.equal(document.getElementById('cards').dataset.zoom,option.dataset.zoom);
  assert.equal(all('button[aria-pressed=true]').length,2);
 }
 for(const a of all('img[src],a[href]')){
  const key=a.getAttribute('src')||a.getAttribute('href');
  if(key.startsWith('https:'))continue;
  if(key.startsWith('#'))assert.ok(document.querySelector(key));
  else assert.ok(read(key).length,key);
 }
 assert.ok(!/undefined|NaN/.test(document.getElementById('cards').innerHTML));
}
console.log('PASS 6 prompts, one shared reference, 3 new drawings, two-stage inspection, 4 local profiles, 20 viewing combinations');
