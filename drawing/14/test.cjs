'use strict';
const {parseHTML}=require('linkedom');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const bytes=p=>fs.readFileSync(path.resolve(__dirname,p));
const hash=p=>crypto.createHash('sha256').update(bytes(p)).digest('hex');
const data=JSON.parse(bytes('audit.json')),g=JSON.parse(bytes('projection.json'));
const {document}=parseHTML(bytes('index.html').toString());
const all=q=>Array.from(document.querySelectorAll(q));
const file=a=>a.getAttribute('src')||a.getAttribute('href');
const d=new Function('document',document.querySelector('script').textContent+'\nreturn D')(document);
assert.equal(data.items.length,3);
assert.equal(data.physical_verified,false);
assert.equal(data.consumes_hunyuan,false);
assert.equal(hash(data.source_file),g.render_sha256);
assert.equal(d.camera.azimuth,45);
assert.equal(d.camera.elevation,0);
assert.equal(d.unmodified_render,true);
assert.deepEqual(d.items,data.items);
assert.deepEqual(d.mic.map(m=>m.front_facing),[true,false]);
assert.ok(d.render_location.iou_pct>99&&d.render_location.centroid_shift_px<1);
for(const r of d.items){
  const input=JSON.parse(bytes('inputs/'+r.key+'.json'));
  assert.equal(input.image,data.source_file);
  assert.equal(input.reference_sha256,g.render_sha256);
  assert.equal(input.prompt,r.prompt);
  assert.equal(input.single_view,true);
  assert.equal(input.dispatch,false);
  assert.equal(hash(r.output),r.sha256);
  assert.equal(r.threshold_probes.length,3);
  assert.ok(r.threshold_probes.every(t=>t.swipe_samples===48000&&t.lost===0));
}
assert.equal(all('[data-mode]').length,4);
for (const b of all('[data-mode]')){
  b.click();
  assert.equal(all('[aria-pressed=true]').length,1);
  assert.equal(b.getAttribute('aria-pressed'),'true');
  const mode=b.dataset.mode,imgs=all('.art img');
  assert.equal(imgs.length,3);
  const src=imgs.map(file);
  assert.deepEqual(src,mode==='base'?['../13/core.png','../13/S17-perspective.png',data.source_file]:data.items.map(r=>r.output));
  assert.deepEqual(all('article a').map(file),src);
  assert.equal(all('.art svg path').length,({base:0,check:12,face:9,art:0})[mode]);
  assert.ok(!/NaN|undefined|Infinity/.test(document.querySelector('#cards').innerHTML));
  for(const a of all('img[src],a[href]'))if(!file(a).startsWith('https:'))assert.ok(fs.existsSync(path.resolve(__dirname,file(a))),file(a));
}
console.log('PASS S17 render, three reference jobs, four offline modes, projection, sample coverage, downloads and links');
