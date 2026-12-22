const $=id=>document.getElementById(id),els=key=>Array.from(document.querySelectorAll('[data-'+key+']'));
const {a,photos,proof,info}=project,W=paperW,H=paperH,srcHash=proof.files['core.png'];
const surface=()=>{const el=document.createElement('canvas');el.width=W;el.height=H;return el};
const area=$('overlay'),pen=$('pen'),brushCtx=pen.getContext('2d'),draw=area.getContext('2d'),off=surface(),ctx=off.getContext('2d',{willReadFrequently:true});
const clip=surface(),vectors=surface(),vctx=vectors.getContext('2d');
const fields={head:['头部两侧',2,28],rear:['后脑',2,28],crown:['头顶',3,36],body:['底座两侧',2,30]};
const sourceLabels={core:'原件投影',rear:'背面核对',edges:'可见外轮廓', 'core-depth':'原件深度',maskView:'默认重绘区'};
const labels={core:'左为正面，右为严格朝右的侧面。两格同高、同尺度。',rear:'左为背面，右为朝左的侧面。保留扬声器与上下接口，仅供核对。',edges:'黑线来自原件分区边界。麦孔周围另画有保护圈。','core-depth':'近处更亮。深度来自原件表面的首次相交位置。',maskView:'绿为头壳，橙为底座。深色保护屏幕和双麦，灰色留空。'};
const state={page:'source',layer:'core',plan:'B',trial:'B',mode:'trace',pen:false,settings:{...defaults},strokes:[],redo:[],archive:false};
let base,guide,standard,custom,report,timer,stroke,activeURL,renderID=0;
const results={};
const select=(key,value)=>els(key).forEach(b=>{b.classList.toggle('on',b.dataset[key]===value);b.setAttribute('aria-pressed',String(b.dataset[key]===value))});
const msg=s=>{$('msg').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('msg').textContent='',3500)};
const set=(id,t)=>$(id).textContent=t;
const clear=x=>x.clearRect(0,0,W,H);
const put=(x,d)=>x.putImageData(new ImageData(new Uint8ClampedArray(d),W,H),0,0);
function save(name,src){
 const a=document.createElement('a');a.href=src;a.download=name;document.body.appendChild(a);a.click();a.remove();
}
function blob(name,data,type='application/json'){
 const url=URL.createObjectURL(new Blob([data],{type}));save(name,url);setTimeout(()=>URL.revokeObjectURL(url),5000)
}
const json=(name,v)=>blob(name+'.json',JSON.stringify(v,null,2));
const raw=async src=>{const img=new Image();img.src=src;await img.decode();return img};
async function pixels(src){
 const img=await raw(src),w=img.naturalWidth,h=img.naturalHeight;
 if(Math.abs(w-2*h)>2||h<400||w*h>24000000)throw Error('请选择未经裁剪的 2∶1 正侧图，每格至少 400 像素，总计不超过 2400 万像素。');
 const cv=surface();cv.width=w;cv.height=h;
 const g=cv.getContext('2d');g.drawImage(img,0,0);return g.getImageData(0,0,w,h);
}
function rebuild(){
 guide=controls(a,base.classes,state.settings);
 const clipData=new Uint8ClampedArray(W*H*4);
 for(let i=0;i<W*H;i++){
   const j=i*4;
   if(guide.outside[i]&&base.core[j]+base.core[j+1]+base.core[j+2]===765)clipData[j+3]=255;
 }
 put(clip.getContext('2d'),clipData);
 for(const k of Object.keys(fields)){
  $('f-'+k).value=state.settings[k];set('v-'+k,state.settings[k]+' mm')
 }
 if(state.page==='guide'&&!state.archive&&state.plan==='B')showGuide()
}
function paintStroke(g,s){
 g.lineJoin=g.lineCap='round';g.strokeStyle=s.color;g.lineWidth=s.size;g.beginPath();
 const [x,y]=s.points[0];g.moveTo(x,y);g.lineTo(x+.01,y+.01);
 for(let i=1;i<s.points.length;i++)g.lineTo(...s.points[i]);
 g.stroke();
}
function ink(){
 clear(brushCtx);
 if(state.page!=='guide'||state.plan!=='B'||state.archive)return;
 clear(vctx);for(const s of state.strokes)paintStroke(vctx,s);
 if(stroke)paintStroke(vctx,stroke);
 brushCtx.drawImage(vectors,0,0);
 brushCtx.globalCompositeOperation='destination-in';brushCtx.drawImage(clip,0,0);brushCtx.globalCompositeOperation='source-over';
 $('undo').disabled=!state.strokes.length;$('redo').disabled=!state.redo.length;
}
function defaultGuide(){return state.archive||(!state.strokes.length&&Object.keys(defaults).every(k=>defaults[k]===state.settings[k]))}
function showGuide(){
 if(defaultGuide())$('image').src=photos.regions;
 else{put(ctx,layer(base,guide,'regions'));$('image').src=off.toDataURL()}
 ink();
}
function showBrief(){
 $('prompt').value=makeBrief($('wish').value,state.plan==='B');
}
function planView(){
 const B=state.plan==='B',arch=state.archive;
 select('plan',state.plan);
 $('tools').hidden=!B||arch;$('resetRow').hidden=!B||arch;$('sliders').hidden=!B||arch;$('second').hidden=!B;
 $('empty').hidden=arch;$('wish').readOnly=arch;$('loadRecipe').disabled=arch;$('saveRecipe').disabled=arch;
 set('viewName',B?'第二张 · 分区辅助图':'第一张 · 原件投影');
 set('planTitle',(arch?'历史输入 · ':'')+(B?'B　原件 + 分区':'A　只用原件'));
 set('planNote',B?'第一张为原件，第二张为当前辅助图。按顺序将两图和提示词交给图像模型。':'只发送原件正侧图和提示词。');
 set('inkHint',arch?'原始输入只读。点上方「准备输入」回到你的草稿。':B?'绿色扩展头部　·　橙色扩展底座':'未附加辅助图');
 set('detail',B?'色块由真实投影逐行外扩生成':'保留原画幅与硬件位置');
 set('caption',B?'绿色与橙色提示可发挥的范围。图像模型可能超出分区。涂鸦只影响第二张，不会写回原件。':'回传双联图时请保留白边。工作台按同一画幅度量偏移。');
 if(B)showGuide();else $('image').src=photos.core;
 pen.classList.toggle('paint',state.pen&&B&&!arch);$('brush').classList.toggle('on',state.pen);showBrief()
}
const fmt=(v,d=2)=>v==null?'待确认':Number(v).toFixed(d);
function table(rows){
 return '<table>'+rows.map((r,i)=>'<tr>'+r.map(v=>i?'<td>'+v+'</td>':'<th>'+v+'</th>').join('')+'</tr>').join('')+'</table>'
}
function statsView(check){
 const r=check.ring,s=check.side,m=check.mics,units=(v,u=' mm',d=2)=>v==null?'待确认':fmt(v,d)+u;
 const stat=(t,x)=>'<div class="stat"><span>'+t+'</span><b>'+x+'</b></div>';
 $('metrics').innerHTML='<div class="features">'+stat('屏幕中心偏移',units(r?.offset))+stat('前缘倾角',units(s?.angle,'°',1))+stat('左麦标记偏移',units(m[1]?.delta))+stat('右麦标记偏移',units(m[0]?.delta))+'</div>'+
 table([['图面估测 / mm','正面','侧面'],['颈缝中心',...check.lower.map(t=>fmt(t.seam))],['可见白缝',...check.lower.map(t=>fmt(t.visible_gap))],['落地线',...check.lower.map(t=>fmt(t.floor))]])+
 table([['轮廓','覆盖原件','越区 mm²'],...check.projection.map((t,i)=>[['正面头部','正面底座','侧面头部','侧面底座'][i],fmt(t.coveredPct)+'%',fmt(t.overflowMm2,1)])]);
 set('warnings',check.remarks.length?check.remarks.join(' · ')+'。请切换「看越区」复核。':'未触发提醒。仍需核对装饰、运动和接口。')
}
async function review(id){
 const trial=state.trial,example=trial!=='custom',src=example?photos[trial]:custom.url;
 $('image').src=src;select('trial',trial);select('mode',state.mode);
 $('run').hidden=!example;$('back').hidden=!example;
 set('viewName',example?'听雨蛙 · '+trial+' 组原稿':'导入原稿');
 set('reviewTitle',example?(trial==='B'?'B　附加分区':'A　仅投影'):'我的原稿');
 if(example){
  $('used').value=makeBrief(project.wish,trial==='B');set('hashes',JSON.stringify(info.variants[trial],null,2));
 }
 let pair=example?results[trial]:custom;
 if(!pair){
  pair={im:await pixels(src)};results[trial]=pair;
 }
 if(id!==renderID)return;
 if(!example||!pair.check){
   pair.heat=new Uint8ClampedArray(W*H*4);
   pair.check=projectionCheck(pair.im,base,example?standard:guide,pair.heat);
 }
 report=pair.check;statsView(report);
 set('trialNote',report.width+' × '+report.height+' px　·　'+(example?'按本次实际默认分区复核。':'按当前草稿分区复核。')+'中心表情不计分。');
 set('detail',example?(trial==='B'?'前框保留较好，帽檐仍需复核':'前框被包覆，颊片在两视图落位不同'):'检查原件轮廓、颈缝及同一装饰在两格的位置');
 set('caption',example?'原稿来自 ImageGen，每组仅一次。对照时只按画幅缩放，不拉伸角色、不纠正偏移。红色越界是设计提示，不直接判定能否安装。':'请使用白底正侧图。显示的检查层不会改写导入文件。');
 const mode=state.mode;
 if(mode==='trace')put(draw,layer(base,standard,'overlay'));
 if(mode==='heat')put(draw,pair.heat);
 if(mode==='black'&&report.ring){
  const r=report.ring;draw.fillStyle='#0a141b';draw.beginPath();draw.ellipse((76+r.cx)*6,(139-r.z)*6,r.diameter*3,r.diameter*3*Math.cos(a.tilt*Math.PI/180),0,0,2*Math.PI);draw.fill()
 }
 $('key').innerHTML=({trace:'<i style="background:#005d9e"></i>原件轮廓　<i style="background:#da490c"></i>玻璃和麦孔保护圈　<i style="background:#8349b5"></i>壳体留缝',
 heat:'<i style="background:#f0264f"></i>超出建议区　<i style="background:#0085ef"></i>未覆盖的内核外缘',raw:'未经修补的图像原件',black:report.ring?'只在此处遮盖屏幕，不改原图':'外圈无法确认，保持原图'})[mode];
}

let ownWish='';
function view(page=state.page,archive=false){
 if(!base)return;
 if(!state.archive&&archive){ownWish=$('wish').value;$('wish').value=project.wish}
 if(state.archive&&!archive)$('wish').value=ownWish;
 state.archive=archive;state.page=page;renderID++;
 clear(draw);clear(brushCtx);pen.classList.remove('paint');
 select('page',page);els('show').forEach(el=>el.hidden=el.dataset.show!==page);
 set('headline',{source:'从定型内核起稿',guide:'准备图像模型的输入',review:'把原稿叠回原件'}[page]);
 if(page==='source'){
   const k=state.layer;select('layer',k);
   if(k==='maskView'){put(ctx,layer(base,standard,k));$('image').src=off.toDataURL()}else $('image').src=photos[k];
   set('viewName',sourceLabels[k]);set('legend',labels[k]);
   set('detail',k==='core'?'严格侧视时，玻璃被原前框遮住':'这些图层共用同一组相机和坐标');
   set('caption',k==='core'?'右图只看得到前框和麦孔。第一张输入始终是这份原件投影。没有添加黑线、画装饰轮廓或提前制作角色模型。':'背面、深度、轮廓和蒙版供本地检查。本轮只使用正侧投影和可选的分区辅助图。')
 }else if(page==='guide')planView();
 else review(renderID).catch(e=>msg(e.message));
}
function recipe(){
 return {version:'S17-05',core:srcHash,wish:$('wish').value,settings:state.settings,strokes:state.strokes,plan:state.plan};
}
function restore(v){
 const ok=v&&v.version==='S17-05'&&v.core===srcHash&&['A','B'].includes(v.plan)&&typeof v.wish==='string'&&
 Object.entries(fields).every(([k,[,min,max]])=>Number.isInteger(v.settings?.[k])&&v.settings[k]>=min&&v.settings[k]<=max)&&
 Array.isArray(v.strokes)&&v.strokes.every(s=>/^#[a-f0-9]{6}$/i.test(s.color)&&[9,20,42].includes(s.size)&&s.points.length>0&&s.points.every(p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)));
 if(!ok)throw Error('草稿与当前 S17 投影不匹配。');
 state.settings={...v.settings};state.strokes=v.strokes;state.redo=[];state.plan=v.plan;$('wish').value=v.wish;rebuild();view('guide');
}
function startEvents(){
 const click=(k,f)=>els(k).forEach(el=>el.onclick=()=>f(el.dataset[k]));
 click('page',p=>view(p));click('go',p=>view(p));click('layer',k=>{state.layer=k;view('source')});
 click('plan',k=>{state.plan=k;view('guide',state.archive)});
 click('trial',k=>{state.trial=k;view('review')});click('mode',k=>{state.mode=k;view('review')});
 $('back').onclick=()=>{state.plan=state.trial;view('guide',true)};
 for(const [k,[name,lo,hi]] of Object.entries(fields)){
  const el=document.createElement('label');el.className='slider';
  el.innerHTML='<span>'+name+'</span><input type="range" min="'+lo+'" max="'+hi+'" id="f-'+k+'"><output id="v-'+k+'"></output>';
  $('sliders').appendChild(el);
  $('f-'+k).oninput=e=>{state.settings[k]=Number(e.target.value);set('v-'+k,e.target.value+' mm');cancelAnimationFrame(activeURL);activeURL=requestAnimationFrame(rebuild)};
 }
 $('reset').onclick=()=>{state.settings={...defaults};rebuild()};
 $('saveCore').onclick=$('first').onclick=()=>save('core.png',photos.core);
 $('saveLayer').onclick=()=>save(state.layer+'.png',$('image').src);
 $('proof').onclick=()=>json('proof',proof);
 $('saveMask').onclick=()=>{put(ctx,layer(base,guide,'mask'));save('mask.png',off.toDataURL())};
 $('saveMarkup').onclick=()=>{put(ctx,layer(base,guide,'markup'));ctx.drawImage(pen,0,0);save('markup.png',off.toDataURL())};
 for(const m of ['mask','markup'])$(m+'Text').onclick=()=>blob(m+'.txt',nativeBrief($('wish').value,m),'text/plain;charset=utf-8');
 $('second').onclick=()=>{
   if(defaultGuide())return save('regions.png',photos.regions);
   put(ctx,layer(base,guide,'regions'));ctx.drawImage(pen,0,0);save('regions.png',off.toDataURL())
 };
 $('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('prompt').value);msg('已复制提示词')}catch{$('prompt').parentElement.open=true;$('prompt').select();msg('已选中提示词，请按 Ctrl+C')}};
 $('saveText').onclick=()=>blob(state.plan+'.txt',$('prompt').value,'text/plain;charset=utf-8');
 $('wish').oninput=showBrief;
 $('empty').onclick=()=>{$('wish').value='';state.strokes=[];state.redo=[];state.settings={...defaults};rebuild();showBrief();$('wish').focus()};
 $('saveRecipe').onclick=()=>json('S17-draft',recipe());
 $('loadRecipe').onchange=async e=>{const f=e.target.files[0];if(f)try{restore(JSON.parse(await f.text()))}catch(ex){msg(ex.message)}e.target.value=''};
 $('brush').onclick=()=>{state.pen=!state.pen;view('guide')};
 $('undo').onclick=()=>{if(state.strokes.length)state.redo.push(state.strokes.pop());ink()};
 $('redo').onclick=()=>{if(state.redo.length)state.strokes.push(state.redo.pop());ink()};
 $('clear').onclick=()=>{state.redo=state.strokes.reverse();state.strokes=[];ink()};
 const pos=e=>{const b=pen.getBoundingClientRect();return [Math.round((e.clientX-b.left)*W/b.width),Math.round((e.clientY-b.top)*H/b.height)]};
 pen.onpointerdown=e=>{if(e.button||!state.pen||state.archive)return;pen.setPointerCapture(e.pointerId);stroke={color:$('color').value,size:+$('size').value,points:[pos(e)]};ink()};
 pen.onpointermove=e=>{if(stroke){stroke.points.push(pos(e));ink()}};
 pen.onpointerup=pen.onpointercancel=()=>{if(stroke){state.strokes.push(stroke);state.redo=[];stroke=null;ink()}};
 $('upload').onchange=async e=>{
  const f=e.target.files[0];if(!f)return;
  let url=URL.createObjectURL(f);
  try{
   const im=await pixels(url);if(custom)URL.revokeObjectURL(custom.url);custom={url,im,name:f.name};
   $('custom').hidden=false;state.trial='custom';view('review')
  }catch(ex){URL.revokeObjectURL(url);msg(ex.message)}
  e.target.value=''
 };
 $('saveCheck').onclick=()=>json('S17-'+state.trial,{reference:srcHash,guide:state.trial==='custom'?state.settings:defaults,report});
 $('saveResult').onclick=()=>state.trial==='custom'?save(custom.name,custom.url):save(state.trial+'.png',photos[state.trial]);
}
async function init(){
 $('image').src=photos.core;
 const [core,classes]=await Promise.all([pixels(photos.core),pixels(photos['core-classes'])]);
 base={a,core:core.data,classes:classes.data};standard=controls(a,base.classes);
 $('wish').value=prefill||project.wish;set('sourceProof',proof.source+'\n'+proof.scene+'\n\nSHA-256\n'+JSON.stringify(proof.hashes,null,2)+'\n\ncore.png\n'+srcHash);
 startEvents();rebuild();view('source');
}
init().catch(e=>set('msg',e.message));
