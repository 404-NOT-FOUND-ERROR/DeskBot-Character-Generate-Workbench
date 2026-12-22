'use strict';
// Unit tests on the published sources with an in-memory DOM. No browser, uploads or network.
const assert=require('node:assert/strict'),fs=require('fs'),path=require('path');
const {parseHTML}=require('linkedom');
const name=process.argv[2]||'rain-09';
assert.match(name,/^[a-z][a-z0-9_-]+$/);
const d=process.argv[3]?path.resolve(process.argv[3]):path.resolve(__dirname,'../../jobs',name);
const file=s=>fs.readFileSync(path.join(d,s),'utf8');
const page=file('index.html');
assert(!/fetch\(|XMLHttpRequest|WebSocket|\/\*PROJECT\*\//.test(page));
const {document}=parseHTML(page),$=id=>document.getElementById(id);
const ui=new Function('document',document.querySelector('script').textContent+';return {p};')(document);
const links=new Set();
const check=(url,base='',doc=document)=>{
 if(!url||url.startsWith('data:'))return;
 if(url.startsWith('#')){assert(doc.getElementById(url.slice(1)),url);return}
 const p=path.resolve(d,base,decodeURIComponent(url.split('#')[0]));
 assert(p.startsWith(d+path.sep),url);
 assert(fs.existsSync(p)&&fs.statSync(p).size>0,url);links.add(path.relative(d,p));
};
const scan=(doc,base='')=>{
 for(const n of doc.querySelectorAll('a[href],img[src],video[src]')){
  check(n.getAttribute(n.localName==='a'?'href':'src'),base,doc);
  if(n.hasAttribute('poster'))check(n.getAttribute('poster'),base,doc);
 }
};
const click=(parent,id)=>{
 const e=$(parent).querySelector('button[data-id="'+id+'"]');
 assert(e);e.onclick();assert.equal(e.getAttribute('aria-pressed'),'true');
 assert.equal($(parent).querySelectorAll('button[aria-pressed=true]').length,1);
};
for(const k of ['hero','clay','rear','quarter']){
 click('style',k);assert.equal($('hero').getAttribute('src'),'review/'+k+'.png');scan(document);
}
for(const k of ['keep','core','idea','output']){click('plate',k);scan(document)}
for(const v of ['front','left','back','right'])for(const model of ['four','one']){
 click('direction',v);click('source',model);
 assert.deepEqual(Array.from($('frames').querySelectorAll('img')).map(f=>f.getAttribute('src')),[
 'precheck/views/'+v+'.png','review/'+model+'-'+v+'.png','review/clay-'+v+'.png','review/'+v+'.png']);
 scan(document);
}
assert.equal($('assembly').textContent,(100*ui.p.fidelity.target_to_assembly.mean).toFixed(1)+'%');assert.equal($('gap').textContent,ui.p.gap.toFixed(2)+' 毫米');
assert.equal(ui.p.tag,JSON.parse(file('measured.json')).run);assert.equal(ui.p.hash,JSON.parse(file('result.json')).artwork);
assert.equal(ui.p.movie,!!document.querySelector('video'));
if(ui.p.movie){
 const video=document.querySelector('video');
 let paused=0;
 Object.defineProperty(video,'readyState',{value:2});
 video.pause=()=>paused++;
 for(const button of $('chapters').querySelectorAll('button')){
  button.onclick();assert.equal(Math.floor(24*video.currentTime)+1,Number(button.dataset.frame));
  assert.equal(button.getAttribute('aria-pressed'),'true');
 }
 assert.equal(paused,5);
}else assert($('chapters').hasAttribute('hidden'));
assert.equal(ui.p.tag,'v17');assert.equal(ui.p.trialCount,18);
assert.deepEqual(ui.p.finalist.map(v=>v.id),['v11','v12','v17']);
assert.equal($('finalists').querySelectorAll('img').length,3);
assert($('cost').textContent.includes(ui.p.rawPlane.drive_mm.toFixed(2)));
assert($('estimate').textContent.includes(ui.p.grams.toFixed(2)));
assert.equal(ui.p.packageHash,JSON.parse(file('review/plate-check.json')).kit_sha256);
assert.equal(ui.p.packageHash,JSON.parse(file('review/reslice.json')).kit_sha256);
assert.equal(ui.p.rawPlane.drive_mm,JSON.parse(file('drawings/v17/feedback.json')).observations.plane.drive_mm);
scan(parseHTML(file('precheck/index.html')).document,'precheck');
for(const r of file('READ-ME.md').matchAll(/\]\(([^)]+)\)/g))if(ui.p.movie||r[1]!=='assembly.mp4')check(r[1]);
const work=file('workbench.html'),b=parseHTML(work).document;
b.getElementById('guides').getContext=()=>({beginPath(){},closePath(){},stroke(){},lineTo(){},setLineDash(){},fillRect(){},clearRect(){}});
let change;
const fakeLocation={hash:'#v3'};
const bUi=new Function('document','location','window',b.querySelector('script').textContent+';return ()=>rev.id;')(b,fakeLocation,{addEventListener(k,fn){if(k==='hashchange')change=fn}});
assert.equal(bUi(),'v3');
for(const a of document.querySelectorAll('a[href^="workbench.html#v"]')){
 fakeLocation.hash='#'+a.getAttribute('href').split('#')[1];change();assert.equal(bUi(),fakeLocation.hash.slice(1));
}
const c=parseHTML(file('changes.html')).document;
const cm=c.getElementById('map');let pixels,draws=0;
cm.getContext=()=>({createImageData:(w,h)=>({data:new Uint8ClampedArray(4*w*h)}),putImageData:x=>{pixels=x.data;draws++}});
const changes=new Function('document',c.querySelector('script').textContent+';return {s,nearest,peek:()=>({codes,mode,view,key})}')(c);
assert.deepEqual(changes.nearest.views,ui.p.nearest);
assert.deepEqual(changes.s,JSON.parse(file('review/change.json')));
for(const btn of c.querySelectorAll('#v button')){
 btn.onclick();
 const v=btn.dataset.state,t=changes.s.views[v];
 for(const action of c.querySelectorAll('#stage button')){
  action.onclick();scan(c);const info=changes.peek();
  assert.equal(info.view,v);assert.equal(info.mode,action.dataset.state);
  const n=new Uint32Array(7);assert.equal(pixels.length,info.codes.length*4);
  let signed=0;
  for(let j=0;j<info.codes.length;j++){
   const code=info.codes[j],k=info.key(code);n[k]++;
   assert.equal(pixels[4*j+3],255);
   if(info.mode==='surface'&&k>0&&k<5){const x=(code<<8)>>16;if(k===3)assert(x>=20);if(k===4)assert(x<=-20);if(k===1)assert(Math.abs(x)<=10);signed+=x}
  }
  if(info.mode==='surface'){
   assert.equal(n[5],t.visible_core);assert.equal(n[1],t.within_1_mm);
   assert.equal(n[1]+n[2],t.within_2_mm);assert.equal(n[3],t.nearer_2_mm);assert.equal(n[4],t.farther_2_mm);
   assert.equal(n[3]+n[4]+n[1]+n[2],t.surface_pixels);assert(Number.isFinite(signed));
  }else{
   const z=t.pairs[info.mode];assert.equal(n[1],z.same);assert.equal(n[2],z.removed);assert.equal(n[3],z.added);
   assert.equal(c.getElementById('number').textContent,(100*z.iou).toFixed(1)+'%');
  }
 }
}
assert.equal(draws,21);
console.log('PASS local review links',links.size,'image groups, 16 measurement maps, single/four comparison, draft deep links, movie',ui.p.movie);
