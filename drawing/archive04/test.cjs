const fs=require('node:fs'), crypto=require('node:crypto'), path=require('node:path'),assert=require('node:assert/strict');
const {PNG}=require('pngjs'),{parseHTML}=require('linkedom'),{Resvg}=require('@resvg/resvg-js');
const dir=path.join(__dirname,'../../jobs/rain-04');
const {createPlate,makeBrief}=require('./plate.js'),{inspectSheet}=require('./measure.js');
const a=require('../../guides/anchors.json'),layers=require('../../audit/rain-02-before3d/layers.json');
const file=p=>fs.readFileSync(path.join(dir,p)),hash=v=>crypto.createHash('sha256').update(v).digest('hex');
const html=file('index.html').toString(),meta=JSON.parse(file('inputs.json').toString());
assert(!html.includes('fetch(')&&!html.includes('XMLHttpRequest')&&!html.includes('WebSocket')&&!html.includes('https://'));
assert.equal(hash(file('concept.png')),'8a65cdb0d13b26e532dcb621147ddab8f9fdf21cbab1dc1726ca712457547dac');
assert.equal(hash(file('guide.png')),'3165836b206eac9c77f8a3a63ba0555d749492f4261c4004afc3a029a53f75d5');
assert.equal(hash(file('concept-prompt.txt')),meta.prompt_sha256);
const result={method:'正侧各占一格。每格宽 152 mm，轴居中，桌面距顶 139 mm。玻璃沿 360 个方向找暗亮边缘，以 20° 的投影比例拟合。侧边沿直线单独测角。颈缝只检查中间 32 mm。落地线按可见轮廓测。整体偏移用画幅标尺，另以玻璃直径反算颈缝距地。',limits:'中心不评分。检测只读取设计外圈附近的过渡，无法测出时保留未知。读数是图纸估算，不是实物尺寸。未检验三维、背面和装配。',methodVersion:'S17-paper-1',newImages:1,postEdited:false,modeling:false,upload3d:false};
function stats(im){return inspectSheet(im.data,im.width,im.height,a)}
for(const name of ['guide','concept']){
 const raw=file(name+'.png'),im=PNG.sync.read(raw),info=stats(im);
 result[name]={sha256:hash(raw),width:im.width,height:im.height,...info};
 assert(info.ring.coverage>.95);assert(info.side);assert(info.mics.every(m=>m));assert.equal(info.screenContentScored,false);
 const n=im.height,idx=[];
 for(let y=0;y<n;y++)for(let x=0;x<n;x++){
  const d=Math.hypot(((x+.5)/n-.5)*152+a.screen[0],(139-(y+.5)/n*152-a.screen[2])/Math.cos(20*Math.PI/180));
  if(d<24.72)idx.push(4*(x+y*im.width))
 }
 assert(idx.length>50000);
 // Synthetic test arrays never leave memory and are not used as image outputs.
 for(const pixel of [()=>0,()=>255,(x,c)=>(x*41+13*c)%256]){
  const sample=Buffer.from(im.data);
  for(const p of idx)for(let c=0;c<3;c++)sample[p+c]=pixel(p,c);
  assert.deepEqual(inspectSheet(sample,im.width,n,a),info)
 }
 result[name].ignoredCenterTests=3;
}
assert.deepEqual(result.guide.remarks,[]);
assert(result.concept.bodyByGlass-result.concept.referenceBody>2);
const empty=Buffer.alloc(2*480*480*4,255),unknown=inspectSheet(empty,960,480,a);
assert(!unknown.ring&&!unknown.side&&unknown.mics.every(m=>!m)&&unknown.remarks.length);
assert.throws(()=>inspectSheet(empty,480,480,a));
const strokes=[{size:16,points:[[0,52],[304,52]],color:'#c2323b'},{size:21,points:[[0,98],[304,98]],color:'#2512fa'}];
const base=PNG.sync.read(file('guide.png'));
const ink=PNG.sync.read(new Resvg(createPlate({a,layers},{},strokes)).render().asPng());
const sample=(im,x,y)=>[...im.data.slice((Math.floor(y*6)*1824+Math.floor(x*6))*4,(Math.floor(y*6)*1824+Math.floor(x*6))*4+3)];
for(const [x,y] of [[76,52],[101,52],[51,52],[76,98.5],[228,98.5],[236,52]])assert.deepEqual(sample(base,x,y),sample(ink,x,y));
assert.notDeepEqual(sample(base,45,52),sample(ink,45,52));
for(const key of ['base','edge','protect','ignore','guide','overlay'])assert.equal(hash(file(key+'.png')),meta.template[key]);
async function inspectUI(prefill){
 const {document}=parseHTML(html);
 const $=id=>document.getElementById(id);
 const fake={drawImage(){},getImageData(){return PNG.sync.read(file('concept.png'))}};
 document.createElement=new Proxy(document.createElement.bind(document),{apply:(fn,self,args)=>args[0]==='canvas'?{getContext:()=>fake}:fn(...args)});
 class TestImage{async decode(){assert.equal(hash(Buffer.from(this.src.split(',')[1],'base64')),result.concept.sha256);this.naturalWidth=1774;this.naturalHeight=887}}
 const app=new Function('document','Image',document.querySelector('script').textContent.replace('/*PREFILL*/null',JSON.stringify(prefill))+';return {step,openImage,state}');
 const c=app(document,TestImage);await new Promise(done=>setImmediate(done));
 if(prefill!==null){
   assert.equal(c.state.step,'sketch');assert.equal($('wish').value,prefill);assert(!$('fullprompt').value.includes('Hearing Rain'));
   c.step('check');assert($('concept').hidden&&$('compare').hidden);
   return;
 }
 assert.equal(c.state.step,'check');assert.deepEqual(c.state.report,stats(PNG.sync.read(file('concept.png'))));
 assert.equal($('fullprompt').value,file('concept-prompt.txt').toString());
 $('trace').onclick();assert($('outline').innerHTML.includes('ellipse'));
 $('blank').onclick();assert($('outline').innerHTML.includes('101b22'));
 $('reference').onclick();assert.equal(c.state.step,'ref');assert.equal($('paper').querySelector('svg').getAttribute('width'),'1824');
 c.step('base');
 for(const b of document.querySelectorAll('[data-layer]')){b.onclick();assert.equal(c.state.mode,b.dataset.layer);assert($('paper').querySelector('svg'))}
 c.step('sketch');
 $('draw').onclick();assert.equal($('ink').hidden,false);
 $('ink').getBoundingClientRect=()=>({left:0,top:0,width:608,height:304});$('ink').setPointerCapture=()=>{};
 $('ink').onpointerdown({button:0,clientX:20,clientY:65,pointerId:1});$('ink').onpointerup();
 assert.equal(c.state.lines.length,1);
 $('undo').onclick();assert.equal(c.state.lines.length,0);$('redo').onclick();assert.equal(c.state.lines.length,1);
 $('undo').onclick();$('new').onclick();assert.equal($('wish').value,'');assert(!c.state.report);
}
(async()=>{
 await inspectUI(null);await inspectUI('一只戴着月亮帽的小鸟');
 result.test='PASS · 模板摘要、屏内变化、越界笔画、未知输入、本地控件和角色预填逻辑';
 fs.writeFileSync(path.join(dir,'check.json'),JSON.stringify(result,null,2));
 console.log(result.test);console.log(result.concept);
})().catch(e=>{console.error(e);process.exitCode=1});
