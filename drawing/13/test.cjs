'use strict';
const {parseHTML}=require('linkedom');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
function bytes(p){return fs.readFileSync(path.resolve(__dirname,p))}
function hash(p){return crypto.createHash('sha256').update(bytes(p)).digest('hex')}
const s=JSON.parse(bytes('measurements.json')),feed=JSON.parse(bytes('reference.json'));
const {document,window}=parseHTML(bytes('index.html').toString());
const get=id=>document.getElementById(id),all=q=>Array.from(document.querySelectorAll(q));
const location={hash:''};
const src=document.querySelector('script').textContent;
const funcs=new Function('document','window','location',src+'\nreturn {score,proj,draw,jump}')(document,window,location);
assert.equal(s.dispatch,false);assert.equal(s.physical_verified,false);
assert.equal(feed.views,1);assert.equal(feed.sha256,hash(feed.reference));
assert.equal(all('[data-role]').length,4);
assert.equal(get('all').textContent,'3 / 4 款完整露出');
for(const [i,r] of s.items.entries()){
  assert.equal(hash(r.image),r.sha256);
  assert.equal(r.prompt,JSON.parse(bytes('inputs/'+r.key+'.json')).prompt);
  all('[data-role]')[i].click();
  assert.equal(get('name').textContent,r.title);
  assert.equal(get('photo').getAttribute('src'),r.image);
  assert.equal(location.hash,r.key);
  get('home').click();
  const a=funcs.score(i,0,0,40,12);
  assert.equal(+a.percent.toFixed(3),r.center.clear_pct);
  assert.equal(a.ok,r.center.clear);
  assert.equal(get('fit').textContent.includes('完整'),a.ok);
  get('shared').click();
  assert.equal(get('fit').textContent,'完整露出');
  assert.equal(get('all').textContent,'4 / 4 款完整露出');
  assert.ok(!get('bar').getAttribute('points').includes('NaN'));
}
get('w').value='48';get('x').value='8';get('x').oninput();
assert.equal(get('all').textContent,'0 / 4 款完整露出');
all('[data-mode]')[2].click();
assert.equal(get('photo').getAttribute('src'),feed.reference);
get('zoom').checked=true;get('zoom').onchange();
assert.match(get('plane').style.transform,/scale/);
location.hash='#loom';funcs.jump();assert.equal(get('name').textContent,'眠梭');
get('home').click();assert.equal(get('all').textContent,'3 / 4 款完整露出');
for(const a of all('a[href]'))assert.ok(fs.existsSync(path.join(__dirname,a.getAttribute('href'))));
const center=JSON.parse(bytes('projection.json')).centre_px;
const ref=funcs.proj(0,0);assert.ok(Math.hypot(ref[0]-center[0],ref[1]-center[1])<.001);
console.log('PASS intent-only, reference and art hashes, four swipe masks, center and shared presets, negative test, zoom and links');
