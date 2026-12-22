'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {PNG,read,hash}=require('../06/guide.cjs');
const {parseHTML}=require('linkedom');
const paperMetrics=require('./inspect.js'),record=require('./plates/record.json'),params=require('./plates/rows.json');
const job=process.argv[2]||'rain-09';
assert.match(job,/^[a-z][a-z0-9_-]+$/);
require('../source-hashes.cjs')(record.sha256);
for(const [n,h] of Object.entries(record.files))assert.equal(hash(read('drawing/07/plates/'+n)),h);
const load=f=>PNG.sync.read(read(f)),a=load('drawing/07/plates/mask.png'),win=load('jobs/rain-06/mask-with-glass.png'),og=load('drawing/07/plates/original.png');
const {cell:N}=record,S=N*2;let votes=[0,0,0,0];
const rows=[load('drawing/s17/core.png'),load('drawing/s17/rear.png')];
for(let y=0;y<S;y++){
 assert(og.data.subarray(y*S*4,(y+1)*S*4).equals(rows[+(y>=N)].data.subarray(y%N*S*4,(y%N+1)*S*4)));
 for(let x=0;x<S;x++){
  const i=4*(y*S+x),v=(y>=N?2:0)+(x>=N?1:0);
  const hold=(v===0&&win.data[i+3]>127)||(y%N>=589&&y%N<594);
  assert.equal(a.data[i+3],hold?255:0);
  if(hold)votes[v]++;
 }
}
assert.deepEqual(votes,[record.frontKeepPixels+5*N,5*N,5*N,5*N]);
for(const [i,k] of record.views.entries()){
 const part=load('drawing/07/plates/'+k+'-mask.png');
 for(let y=0;y<N;y++){
  const j=((y+(i>>1)*N)*S+(i%2)*N)*4;
  assert(part.data.subarray(y*N*4,(y+1)*N*4).equals(a.data.subarray(j,j+N*4)));
 }
}
console.log('PASS projected S17 reference and all alpha pixels · retained',votes);
const page=read('jobs/'+job+'/workbench.html').toString('utf8');
const doc=parseHTML(page).document,$=id=>doc.getElementById(id);
$('guides').getContext=()=>({beginPath(){},closePath(){},stroke(){},lineTo(){},setLineDash(){},fillRect(){},clearRect(){}});
const ui=new Function('document',doc.querySelector('script').textContent+';return {project,select,show,brief}')(doc);
const click=(k,v)=>doc.querySelector('[data-'+k+'="'+v+'"]').onclick();
assert.equal(page.split('/*PREFILL*/null').length,2);
assert(!/fetch\(|XMLHttpRequest|WebSocket/.test(page));
const shown=()=>hash(Buffer.from($('sheet').src.split(',')[1],'base64'));
assert.equal(shown(),record.files['preview.png']);
for(const k of ['input','original','preview']){click('mode',k);assert.equal(shown(),record.files[k+'.png'])}
click('mode','art');
for(const k of ['0','1','2','3','all']){click('v',k);assert.equal($('sheet').style.transform,$('guides').style.transform)}
for(const t of ui.project.trials){
 click('id',t.id);
 assert.equal(shown(),t.hash);
 const src=load('drawing/07/'+t.id+'/sheet.png'),info=paperMetrics(src,params);
 assert.deepEqual(info,t.met);
 if(t.id==='v4'||t.id==='v5')assert.equal(info.issues.length,4);
 if(t.id==='v9')assert(info.issues[0].includes('屏幕'));
 if(t.id==='v3')assert($('brief').textContent.includes('壁厚'));
 if(t.id==='v15'||t.id==='v18'){
    assert(!t.completed);assert($('brief').textContent.includes('头套前片'));
 }
 if(t.id==='v17'){
    assert($('brief').textContent.includes('6.3 毫米'));
    assert(t.near>.875 && t.near<.876 && t.thin>1.44 && t.thin<1.45);
 }
 if(t.id===ui.project.active){
  assert(!info.issues.length);assert(t.completed);assert(t.pass);
  assert.equal(hash(read('jobs/'+job+'/sheet.png')),t.hash);
  assert.equal(hash(read('runs/'+job+'-fit/sheet.png')),t.hash);
 }
}
$('wish').value='纸船藏在花苞里';$('wish').oninput();assert($('brief').textContent.includes('纸船'));
assert.throws(()=>paperMetrics({width:400,height:400,data:[]},params));
console.log('PASS offline controls, original inputs, measurements, failed and selected cases',job,ui.project.active);
