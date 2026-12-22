/* File-compatible second trial. All data comes from the verified assembly and three Bambu plates. */
(()=>{
'use strict'
const $=s=>document.querySelector(s),fill=(s,v)=>{$(s).textContent=v}
const listen=(s,fn)=>$(s).addEventListener('click',fn)
const activate=(s,v)=>$(s).querySelectorAll('button[data-id]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.id===v)))
function choice(s,fn){listen(s,e=>{const b=e.target.closest('button[data-id]');if(!b)return;activate(s,b.dataset.id);fn(b.dataset.id)})}
const memo=new Map()
function script(file){
 if(!memo.has(file)){
  memo.set(file,new Promise((ok,fail)=>{
   const el=document.createElement('script')
   el.src=file
   el.onload=ok
   el.onerror=()=>{memo.delete(file);el.remove();fail(new Error('无法载入 '+file))}
   document.head.appendChild(el)
  }))
 }
 return memo.get(file)
}
async function unpack(code){
 const bytes=Uint8Array.from(atob(code),c=>c.charCodeAt(0))
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))
 return new Response(stream).arrayBuffer()
}
const shell='../runs/rain-01-fit/four/shell/'
let starting=false,live=false
async function loadModel(){
 if(live||starting)return
 starting=true
 fill('#load','载入听雨的网格…')
 try{
  if(!('DecompressionStream' in window))throw new Error('浏览器未提供数据解压功能')
  await script('../web/vendor/three.min.js')
  await script('../web/vendor/OrbitControls.js')
  await script('../web/viewer.js')
  await window.startS17({$,fill,listen,activate,choice,script,unpack,shell,modelPath:'../web/data/rain-model.js',character:'听雨'})
  $('#load').hidden=true
  $('#live-tools').disabled=false
  live=true
 }catch(e){
  console.warn('保留拆解图',e)
  fill('#load','重新载入交互模型')
  fill('#view-guide','当前设备不能显示交互网格，请查看拆解图和装配短片，或在 Blender 中打开工程。')
 }finally{starting=false}
}
listen('#load',loadModel)
listen('#reset',()=>{if(!live)loadModel()})
document.querySelectorAll('a[href="#assembly"]').forEach(a=>a.addEventListener('click',loadModel))
const film=$('#film'),layers=$('#layers')
film.addEventListener('toggle',()=>{if(!film.open)film.querySelector('video').pause()})
const scheme=['#13504a','#1d8d81','#c26d17','#7d68a7','#966843']
const featureNames=['外壁','内壁与悬垂','填充与表面','支撑','边缘']
const show=featureNames.map(()=>true)
const stocks=[
 ['01-head-front',14.61,2649,174,'检查前框窄边与叶檐下方支撑。'],
 ['01-head-back',57.33,7062,324,'注意扬声器与后接口的开孔，试装前移除孔内支撑。'],
 ['02-body',48.06,6894,246,'两片衣身和四枚销同盘。先确认销的直径，再嵌入识别磁铁。']]
let data,segments,selected=-1
const slider=$('#layer'),prev=$('#prev-layer'),next=$('#next-layer')
function draw(){
 if(!data||!segments)return
 const n=Number(slider.value)-1
 fill('#layer-title','第 '+(n+1)+' / '+data.z.length+' 层　·　Z '+data.z[n].toFixed(2)+' mm')
 prev.disabled=n===0
 next.disabled=n===data.z.length-1
 const ctx=$('#rain-path').getContext('2d')
 ctx.setTransform(5,0,0,-5,0,900)
 ctx.fillStyle='#f5f6ee'
 ctx.fillRect(0,0,180,180)
 for(let i=0;i<=180;i+=10){
  ctx.lineWidth=i%30?.12:.23
  ctx.strokeStyle=i%30?'#dfe5d9':'#c4d1bf'
  ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i,180);ctx.moveTo(0,i);ctx.lineTo(180,i);ctx.stroke()
 }
 ctx.lineCap='round'
 for(let c=4;c>=0;c--){
  if(!show[c])continue
  ctx.lineWidth=c===0?.56:.38
  ctx.strokeStyle=scheme[c]
  ctx.beginPath()
  for(let j=data.offsets[n]*5;j<data.offsets[n+1]*5;j+=5){
   if(segments[j]!==c)continue
   ctx.moveTo(segments[j+1]/100,segments[j+2]/100)
   ctx.lineTo(segments[j+3]/100,segments[j+4]/100)
  }
  ctx.stroke()
 }
}
featureNames.forEach((n,i)=>{
 const el=document.createElement('button')
 el.type='button'
 el.style.setProperty('--paint',scheme[i])
 el.textContent=n
 el.setAttribute('aria-pressed','true')
 el.addEventListener('click',()=>{show[i]=!show[i];el.setAttribute('aria-pressed',String(show[i]));draw()})
 $('#legend').appendChild(el)
})
async function loadPlate(i){
 selected=i;data=null;segments=null
 prev.disabled=next.disabled=slider.disabled=true
 const [name,grams,sec,levels,tip]=stocks[i]
 const label='ABC'[i]
 const h=Math.floor(sec/3600),m=Math.floor(sec/60)%60,s=sec%60
 fill('#layer-title','读取 '+label+' 盘…')
 fill('#layer-text',grams.toFixed(2)+' g　·　'+(h?h+' 时 ':'')+m+' 分 '+s+' 秒。'+tip)
 fill('#one-plate','查看 '+label+' 盘 3MF ↓')
 $('#one-plate').href=shell+'study/infill-8/plates/'+name+'.3mf'
 document.querySelectorAll('#plates button').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.p)===i)))
 try{
  await script('../web/data/rain-plate-'+i+'.js')
  const record=window['PLATE_'+i],raw=new Uint16Array(await unpack(record.xy))
  if(selected!==i)return
  if(record.z.length!==levels||record.offsets.length!==levels+1||record.offsets[levels]*5!==raw.length)throw new Error('层记录不完整')
  data=record;segments=raw
  slider.max=levels
  slider.value=Math.round(levels*[.23,.43,.32][i])
  slider.disabled=false;draw()
 }catch(e){
  if(selected!==i)return
  fill('#layer-title','无法读取路径，可直接打开对应 3MF')
  console.warn('试切预览',e)
 }
}
listen('#plates',e=>{const b=e.target.closest('button[data-p]');if(b)loadPlate(Number(b.dataset.p))})
slider.addEventListener('input',draw)
prev.addEventListener('click',()=>{slider.stepDown();draw()})
next.addEventListener('click',()=>{slider.stepUp();draw()})
layers.addEventListener('toggle',()=>{if(layers.open&&selected<0)loadPlate(0)})
function arrive(){
 if(location.hash==='#assembly')loadModel()
 if(location.hash==='#film')film.open=true
 if(location.hash==='#layers')layers.open=true
}
arrive();window.addEventListener('hashchange',arrive)
})()
