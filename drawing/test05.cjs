const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {parseHTML}=require('linkedom'),{PNG}=require('pngjs');
const {ImageData,createCanvas,loadImage}=require('@napi-rs/canvas');
const {controls,layer,makeBrief}=require('./plate'),{projectionCheck,inspectSheet}=require('./measure');
const d=path.join(__dirname,'../jobs/rain-05'),file=n=>fs.readFileSync(path.join(d,n));
const hash=v=>crypto.createHash('sha256').update(v).digest('hex'),load=n=>PNG.sync.read(file(n+'.png'));
const a=require('../guides/anchors.json'),base={a,core:load('core').data,classes:load('core-classes').data};
const maps=controls(a,base.classes),wide=controls(a,base.classes,{rear:18,head:22}),regions=load('regions').data,mask=load('mask').data;
const proof=JSON.parse(file('proof.json')),html=file('index.html').toString(),info=JSON.parse(file('inputs.json'));
assert.equal(html.split('/*PREFILL*/null').length,2);
assert(!/(fetch\(|https?:\/\/|XMLHttpRequest|WebSocket)/.test(html));
assert(!html.includes('fhead')&&!html.includes('shead'));
assert.equal(hash(file('core.png')),'6f0f22ab544c473f2cf803b567ddedbc624e2d40b823d0f5d419a8b50b9c3784');
for(const [name,sum] of Object.entries(proof.files))assert.equal(hash(file(name)),sum);
require('./source-hashes.cjs')(proof.hashes);
for(const view of Object.values(proof.measurements))for(const part of Object.values(view))assert(part.max_delta_mm<.1);
assert.deepEqual(maps.boxes,[[0,1,265,234,644,589],[0,2,313,594,599,834],[1,1,301,234,593,589],[1,2,323,594,589,834]]);
const markup=load('markup').data;
assert(!JSON.parse(file('native-inputs.json')).executed);
for(const m of ['mask','markup'])assert(!file(m+'.txt').toString().includes('Image 2'));
let changed=0,extensions=0,profileGlass=0;
for(let i=0;i<1824*912;i++){
 const j=i*4;
 if(i%1824>=912&&base.classes[j+2])profileGlass++;
 if(maps.zones[i])assert.equal(maps.zones[i],wide.zones[i]);
 if(!maps.zones[i]&&wide.zones[i])extensions++;
 if(maps.lock[i])assert.equal(maps.zones[i],0);
 assert.equal(mask[j+3],maps.zones[i]?0:255);
 assert.equal(markup[j+3],maps.outside[i]&&base.core[j]+base.core[j+1]+base.core[j+2]===765?255:0);
 for(let k=0;k<3;k++)assert.equal(markup[j+3]?markup[j+k]:base.core[j+k],regions[j+k]);
 if(regions[j]!==base.core[j]||regions[j+1]!==base.core[j+1]||regions[j+2]!==base.core[j+2]){
  assert(maps.outside[i]&&!maps.lock[i]);assert.equal(base.core[j]+base.core[j+1]+base.core[j+2],765);changed++;
 }
}
assert(extensions>10000&&changed>50000&&!profileGlass);
console.log('PASS source geometry, no changes to core pixels, locks, sliders, real profile');
const checks=JSON.parse(file('check.json')).checks;
for(const name of ['core','A','B']){
 const im=load(name),s=projectionCheck(im,base,maps);assert.deepEqual(s,checks[name]);assert(!s.screenContentScored&&!s.physicalVerified);
 if(name!=='core'){
  const run=info.variants[name];
  assert.equal(hash(file(name+'.png')),name==='A'?'ca36c8f3d6cdd483393f299b5e4daf44623f7dc9e671fb70e8d982b406acbd8b':'65b0c02224ca70b93b4a4d18dcede4314825d0865ae5ad9304e244b674bd7c79');
  assert.equal(run.output,hash(file(name+'.png')));assert.equal(hash(file(name+'.txt')),run.prompt);
  assert.equal(run.references.length,name==='A'?1:2);for(const [n,sum] of run.references)assert.equal(hash(file(n)),sum)
 }
 const {width:w,height:h,data:p}=im;
 for(let y=0;y<h;y++)for(let x=0;x<h;x++){
   const r=Math.hypot((x+.5)/h*152-76+a.screen[0],(139-(y+.5)/h*152-a.screen[2])/Math.cos(a.tilt*Math.PI/180));
   if(r<24.6)p.fill(255,(y*w+x)*4,(y*w+x+1)*4)
 }
 assert.deepEqual(projectionCheck(im,base,maps),s);
}
assert(Math.abs(checks.core.side.angle-20)<.05&&checks.core.remarks.length===0);
assert(!checks.A.side&&checks.B.side&&checks.B.ring.offset<checks.A.ring.offset);
assert(checks.B.projection.some(t=>t.overflow>1000));
const white=Buffer.alloc(960*480*4,255);assert(!inspectSheet(white,960,480,a,base.core).ring);assert.throws(()=>inspectSheet(white,480,480,a));
console.log('PASS unchanged A/B, stimulus hashes, ignored expressions, unknown and invalid input');
async function ui(prefill){
 const {document}=parseHTML(html),$=k=>document.getElementById(k);
 const make=document.createElement.bind(document);
 document.createElement=(k,...args)=>k==='canvas'?createCanvas(1824,912):make(k,...args);
 for(const id of ['pen','overlay']){
   const canvas=createCanvas(1824,912),el=$(id);
   canvas.classList=el.classList;canvas.setPointerCapture=()=>{};canvas.getBoundingClientRect=()=>({width:1824,height:912,left:0,top:0});
   const get=document.getElementById.bind(document);
   document.getElementById=k=>k===id?canvas:get(k);
 }
 const code=document.querySelector('script').textContent.replace('/*PREFILL*/null',JSON.stringify(prefill))
  .replace('const img=new Image();img.src=src;await img.decode();','const img=await loadImage(Buffer.from(src.split(",")[1],"base64"));')
  .replace('init().catch(e=>set(\'msg\',e.message));','return init().then(()=>({state,view,review,recipe,restore,get:()=>report}));');
 const c=await new Function('document','ImageData','loadImage','Buffer',code)(document,ImageData,loadImage,Buffer);
 assert(c);assert.equal(c.state.page,'source');assert.equal(hash(Buffer.from($('image').src.split(',')[1],'base64')),proof.files['core.png']);
 for(const b of document.querySelectorAll('[data-layer]')){b.onclick();assert.equal(c.state.layer,b.dataset.layer)}
 c.view('guide');
 if(prefill!==null){assert.equal($('wish').value,prefill);assert($('prompt').value.includes(prefill));assert(!$('prompt').value.includes('Hearing Rain'));return}
 for(const b of document.querySelectorAll('[data-plan]')){
  b.onclick();assert.equal($('prompt').value,file(b.dataset.plan+'.txt').toString())
 }
 $('brush').onclick();assert(c.state.pen);
 const p=$('pen');Object.defineProperty($('size'),'value',{value:'20',configurable:true});
 p.onpointerdown({button:0,clientX:0,clientY:395,pointerId:1});p.onpointermove({clientX:1824,clientY:395});p.onpointerup();
 const line=p.getContext('2d').getImageData(0,395,1824,1).data;
 assert(line[220*4+3]);assert(!line[455*4+3]&&!line[1368*4+3]&&!line[3]);
 assert.equal(c.state.strokes.length,1);$('undo').onclick();assert(!c.state.strokes.length);$('redo').onclick();assert(c.state.strokes.length);
 const v=c.recipe();$('empty').onclick();assert(!$('wish').value);c.restore(v);assert.equal(c.state.strokes.length,1);assert.throws(()=>c.restore({...v,core:'different'}));
 c.view('review');await new Promise(resolve=>setTimeout(resolve,600));
 for(const b of document.querySelectorAll('[data-mode]'))b.onclick();
 assert(c.get()?.ring);$('back').onclick();assert(c.state.archive);assert.equal($('prompt').value,file('B.txt').toString());
 c.view('guide');assert(!c.state.archive);assert.equal(c.state.strokes.length,1);
}
(async()=>{await ui(null);await ui('一只戴着月亮帽的小鸟');console.log('PASS offline DOM + canvas, A/B prompt, clipping, history, desktop prefill')})().catch(e=>{console.error(e.stack.slice(0,800));process.exitCode=1});
