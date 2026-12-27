'use strict';
const {parseHTML}=require('linkedom'),{PNG}=require('pngjs');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const file=p=>path.resolve(__dirname,p),bytes=p=>fs.readFileSync(file(p)),json=p=>JSON.parse(bytes(p));
const {sha,material,revision,lock,color,alphaMask,raster}=require('../window.cjs');
const {plate}=require('./plate.cjs');
const ref=json('reference.json'),audit=json('audit.json'),g=json('../14/projection.json');
assert.equal(ref.policy,revision);
const cad=bytes('../14/S17-right-front-45.png'),m=material(cad,g);
assert.equal(sha(m.ref),ref.sha256);
assert.notEqual(ref.sha256,sha(cad));
assert.equal(sha(bytes(ref.reference)),ref.sha256);
assert.equal(sha(m.mask),ref.coverage_sha256);
assert.equal(sha(alphaMask(g,cad)),ref.alpha_sha256);
const alpha=PNG.sync.read(bytes(ref.alpha));
const ports=raster(g.size,g,g.mic.map(m=>m.rim),8);
for(let i=0;i<ports.length;i++)if(ports[i])assert.equal(alpha.data[4*i+3],255,'Both projected mic areas must be protected');
const seamRows=[];
for(let x=0;x<g.size;x++){
 const y=[];
 for(let j=615;j<642;j++)if(alpha.data[4*(j*g.size+x)+3])y.push(j);
 if(y.length){
  assert.equal(y.length,3);
  const prev=seamRows.at(-1);
  if(prev)assert.ok(prev.x===x-1 && Math.abs(y[1]-prev.y)<=1);
  seamRows.push({x,y:y[1]});
 }
}
assert.ok(seamRows.length>190&&seamRows.length<230);
assert.ok(Math.abs(seamRows.find(r=>r.x===512).y-632)<=1);
assert.equal(alpha.data[4*(260*1024+515)+3],0,'Brow lane must be open');
assert.equal(sha(material(bytes('../13/core.png'),json('../13/projection.json')).ref),sha(bytes('../13/S17-perspective.png')));
assert.equal(audit.physical_verified,false);
assert.equal(audit.dispatch,false);
assert.equal(audit.items.length,3);
const guard=lock(audit.items[0].actual.size,g);
for (const r of audit.items){
 const b=json(r.prompt),data=bytes(r.output),im=PNG.sync.read(data);
 assert.equal(sha(bytes(r.raw)),r.actual.sha256);assert.equal(b.sha256,r.actual.sha256);
 assert.equal(b.reference_sha256,ref.sha256);
 assert.deepEqual(b.images,[ref.reference]);
 assert.equal(b.native_mask,false);
 assert.equal(r.actual.passed,true);assert.equal(r.previous.passed,false);
 assert.ok(r.actual.probes.every(p=>!p.uncovered_fixed_px&&!p.swipe_lost&&p.ports.every(q=>q.ok)));
 assert.equal(sha(data),r.material.sha256);
 assert.equal(r.material.locked_px,guard.filter(x=>x===16).length);
 for(let i=0;i<guard.length;i++)if(guard[i]===16){
  for(let k=0;k<3;k++)assert.equal(im.data[i*4+k],color[k]);
 }
 assert.throws(()=>plate(bytes('../14/raw/'+r.key+'q.png'),r.previous));
}
const {document}=parseHTML(bytes('index.html').toString());
const all=q=>Array.from(document.querySelectorAll(q)),by=id=>document.getElementById(id);
const d=new Function('document',document.querySelector('script').textContent+'\nreturn D')(document);
assert.deepEqual(d,audit);
assert.equal(all('[data-mode]').length,4);
for (const b of all('[data-mode]')){
 b.click();
 const mode=b.dataset.mode;
 assert.equal(all('[aria-pressed=true]').length,1);
 assert.equal(by('base').hidden,mode!=='base');
 assert.equal(all('article').length,mode==='base'?0:3);
 assert.equal(all('polygon').length,mode==='check'?6:0);
 for(const a of all('img[src],a[href]')){
  const name=a.getAttribute('src')||a.getAttribute('href');
  assert.ok(fs.existsSync(file(name)),name);
  assert.ok(!name.includes('right-front-45')&&!name.includes('../14'));
 }
 assert.ok(!/NaN|undefined/.test(by('display').innerHTML));
 by('zoom').checked=true;by('zoom').onchange();
 assert.ok(by('display').classList.contains('closeup'));
 by('zoom').checked=false;by('zoom').onchange();
 assert.ok(!by('display').classList.contains('closeup'));
}
console.log('PASS unified reference, alpha, joint, both ports, three immutable raw checks, material, four modes and zoom');
