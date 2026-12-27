'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {parseHTML}=require('linkedom');
const read=p=>fs.readFileSync(path.resolve(__dirname,p),'utf8');
const {document,window}=parseHTML(read('index.html'));
const $=s=>document.querySelector(s);
const all=s=>Array.from(document.querySelectorAll(s));
const data=JSON.parse($('#catalog').textContent);
assert.deepEqual(data,JSON.parse(read('library.json')));
assert.equal(data.items.length,248);
assert.equal(Object.keys(data.ips).length,9);
assert.equal(Object.keys(data.series).length,19);
assert.equal(Object.keys(data.studies).length,22);
assert.equal(new Set(data.items.map(it=>it.image)).size,248);
assert.equal(new Set(data.items.map(it=>it.key)).size,248);
assert.equal(read('catalog.csv').trim().split('\n').length,249);
for(const item of data.items){
  assert(data.ips[data.series[item.series].ip]);
  const {protocol,hostname}=new URL(item.image);
  assert.equal(protocol,'https:');
  assert(['global-static.popmart.com','prod-global-biz.popmart.com','prod-global-static.oss-us-east-1.aliyuncs.com'].includes(hostname));
}
const location={hash:''};
window.scrollTo=()=>{};
window.HTMLElement.prototype.scrollIntoView=()=>{};
const dialog=$('dialog');
dialog.showModal=()=>{dialog.open=true};
dialog.close=()=>{dialog.open=false};
const ui = new Function('document','window','location',all('script').at(-1).textContent+'\nreturn {show,showDialog,state,filter,plan,read,library,rain,refreshSeries}')(document,window,location);
const paths=new Set();
function links(){
  for (const n of all('img[src],a[href]')){
    const u=n.getAttribute('src')||n.getAttribute('href');
    if(u.startsWith('#')||u.startsWith('https://'))continue;
    const target=path.resolve(__dirname,u.split('#')[0]);
    assert(fs.existsSync(target),target);paths.add(u);
  }
}
const page=hash=>{location.hash=hash;ui.show();links()};
for(let i=0;i<4;i++){
  $('[data-theme="'+i+'"]').click();assert.equal(all('.card').length,3);links();
}
for(const k of ['A','B','C']){
  page('#plan/'+k);assert.equal($('.plans [aria-pressed="true"]').dataset.route,k);
  assert.equal(all('.step').length,5);
  $('[data-brief]').click();assert(dialog.open);$('[data-close]').click();
}
page('#rain');
for(let i=0;i<4;i++){
  $('[data-angle="'+i+'"]').click();
  assert.equal(all('.stage img').length,4);links();
}
page('#library');
const seen=new Set();
for (let n=0;n<11;n++){
  if(n)$('#nav1 [data-page="1"]').click();
  all('#grid [data-view]').forEach(b=>seen.add(b.dataset.view));
}
assert.equal(seen.size,248);
for(const key of seen){
  ui.showDialog([key]);assert(dialog.open);assert($('#dc h2').textContent);dialog.close();
}
for(const ip in data.ips){
  page('#library/ip-'+ip);assert(all('#grid .card').length);
}
for(const sid in data.series){
  page('#library/s-'+sid);assert.equal(all('#grid .card').length,data.items.filter(o=>o.series===sid).length);
}
page('#library/notes');assert.equal(all('#grid .card').length,22);
const pick=all('#grid [data-pick]');pick[0].click();pick[1].click();
assert.equal(ui.state.picks.length,2);$('[data-compare]').click();
assert.equal(all('.cols .entry').length,2);$('[data-close]').click();$('[data-clear]').click();
assert($('#compare').hidden);
const search=$('#search');search.value='WHAT A FROG';search.dispatchEvent(new window.Event('input',{bubbles:true}));assert.equal(all('#grid .card').length,1);
assert.equal($('#grid [data-view]').dataset.view,'1532:10');
$('#grid img').dispatchEvent(new window.Event('error',{bubbles:true}));assert($('#grid .miss'));
console.log('PASS 9 IP, 19 series, 248 details, 22 studies, search, pair, three plans, four views and',paths.size,'local links');
