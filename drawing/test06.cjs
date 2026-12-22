const {root,d,read,hash,PNG}=require('./06/guide.cjs'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {parseHTML}=require('linkedom');
const file=n=>fs.readFileSync(path.join(d,n)),png=n=>PNG.sync.read(file(n+'.png'));
const rim=JSON.parse(file('rim.json')),cfg=JSON.parse(file('settings.json'));
require('./source-hashes.cjs')(rim.hashes);
assert.equal(hash(file('core.png')),rim.projection['core.png']);assert.equal(rim.edge_count,1152);assert(rim.closed_manifold_loop&&rim.matching_error_mm<.00001);
const src=png('core'),input=png('input'),out=png('outline'),m=png('mask'),mg=png('mask-with-glass'),front=png('front-mask'),side=png('side'),preview=png('preview'),fixed=png('fixed');
const classes=PNG.sync.read(read('drawing/s17/core-classes.png'));
const W=1824,H=912;let n=0;
for(let y=0;y<H;y++)for(let v=0;v<2;v++){
 const start=(y*W+v*H)*4,end=start+H*4;
 assert(input.data.subarray(start,end).equals((v?out:src).data.subarray(start,end)));
 if(v)assert(side.data.subarray(y*H*4,(y+1)*H*4).equals(out.data.subarray(start,end)));
 else assert(front.data.subarray(y*H*4,(y+1)*H*4).equals(m.data.subarray(start,end)));
 for(let j=start;j<end;j+=4){
  const k=m.data[j+3],keep=mg.data[j+3];
  assert(k===0||k===255);assert.equal(k,fixed.data[j+3]);assert.equal(k===255,preview.data[j]===9);
  if(v||classes.data[j+1]>127||y>=589)assert.equal(keep,0);
  const glass=classes.data[j+2]>127;
  if(glass)assert.equal(keep,255);
  assert.equal(k,glass?0:keep);
  if(k){assert(classes.data[j]>127);n++}
 }
}
assert.equal(n,6830);assert.equal(n,cfg.counts.frontKeep);
for(const [x,y] of rim.mic_px)assert.equal(m.data[(Math.floor(y)*W+Math.floor(x))*4+3],255);
// Independent centre-in-polygon check sampled across the front.
for(let y=230;y<580;y+=3)for(let x=250;x<662;x+=3){
 const p=rim.projected_rim_px;let flag=false;
 for(let i=0,j=p.length-1;i<p.length;j=i++){
  const [u,v]=p[i],[r,s]=p[j];
  if((v>y+.5)!==(s>y+.5)&&x+.5<(r-u)*(y+.5-v)/(s-v)+u)flag=!flag;
 }
 assert.equal(mg.data[(y*W+x)*4+3]===255,flag);
}
console.log('PASS | input from S17, glass excluded, both microphones included, no locked side pixels');
const page=file('index.html').toString();
assert.equal(page.split('/*PREFILL*/null').length,2);assert(!/(fetch\(|XMLHttpRequest|WebSocket|https?:\/\/|regions\.png)/.test(page));
const doc=parseHTML(page).document,$=k=>doc.getElementById(k);
const ui=new Function('document',doc.querySelector('script').textContent+';return {key,isFixed}') (doc);
const srcHash=()=>hash(Buffer.from($('sheet').src.split(',')[1],'base64'));
const click=(k,v)=>doc.querySelector('[data-'+k+'="'+v+'"]').onclick();
assert.equal(ui.key(),'mask');assert.equal(srcHash(),hash(file('preview.png')));
assert.equal($('prompt').value,file('rim.txt').toString());
for(let y=0;y<H;y++)for(let x=0;x<W;x++)assert.equal(ui.isFixed(x,y),!!m.data[(y*W+x)*4+3]);
click('view','input');assert.equal(srcHash(),hash(file('input.png')));
$('glass').checked=true;$('glass').onchange();assert(ui.isFixed(455,390));assert.equal(ui.key(),'mask-with-glass');assert.equal($('prompt').value,file('glass.txt').toString());
click('trial','outline');assert.equal(ui.key(),null);assert($('mask').hidden);assert.equal(srcHash(),hash(file('outline.png')));
assert(!ui.isFixed(305,312));assert.equal($('prompt').value,file('outline.txt').toString());
click('trial','rim');assert(ui.isFixed(305,312)&&!ui.isFixed(455,390));assert(!$('mask').hidden);
$('wish').value='new wish';$('wish').oninput();assert($('prompt').value.includes('new wish'));assert.equal(ui.key(),'mask');
console.log('PASS | offline UI, hover, three modes, prompt, source and download selection');
