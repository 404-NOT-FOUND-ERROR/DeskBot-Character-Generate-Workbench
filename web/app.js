'use strict';
(() => {
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const F=window.S17_FACTS, shell='runs/dawn-06/four/shell/', original='runs/dawn-04/', first='runs/dawn-01/';
if(!F){$('.status').textContent='请保留工坊目录下的 web 与 runs 文件夹，再从 index.html 打开。';return}
const pct=n=>(100*n).toFixed(2)+'%', minutes=n=>Math.round(n/60),time=n=>Math.floor(n/3600)+' 时 '+Math.floor(n%3600/60)+' 分 '+n%60+' 秒';
const listen=(s,fn)=>$(s).addEventListener('click',fn);
const activate=(s,v)=>$$(s+' button[data-id]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.id===v?'true':'false'));
const choice=(s,fn)=>listen(s,e=>{const b=e.target.closest('button[data-id]');if(!b)return;activate(s,b.dataset.id);fn(b.dataset.id)});
const fill=(s,t)=>{$(s).textContent=t};
function table(dest,head,rows,highlight=-1) {
 const wrapper=document.createElement('div');wrapper.className='scroll-table';
 const out=document.createElement('table');const line=out.createTHead().insertRow();
 head.forEach(h=>{const th=document.createElement('th');th.textContent=h;line.append(th)});
 const body=out.createTBody();
 rows.forEach((row,i)=>{const tr=body.insertRow();if(i===highlight)tr.className='recommend';
 row.forEach(k=>{const td=tr.insertCell();td.textContent=k;if(k==='拦截')td.className='stop';if(k==='通过')td.className='ok'})});
 wrapper.append(out);$(dest).replaceChildren(wrapper);
}
const focus=$('#zoom');
function zoom(src,alt){
 focus.querySelector('img').src=src;focus.querySelector('img').alt=alt;
 focus.querySelector('p').textContent=alt;focus.showModal();
}
document.addEventListener('click',e=>{const b=e.target.closest('[data-zoom]');if(b){const img=$(b.dataset.zoom);zoom(img.src,img.alt)}});
focus.addEventListener('click',e=>{if(e.target===focus)focus.close()});
function galleryImage(src,alt,caption){
 const f=document.createElement('figure'),b=document.createElement('button'),img=new Image();
 b.type='button';b.setAttribute('aria-label','放大'+alt);img.loading='lazy';img.src=src;img.alt=alt;
 b.append(img);b.onclick=()=>zoom(src,alt);f.append(b);
 const cap=document.createElement('figcaption');cap.innerHTML=caption;f.append(cap);
 return f;
}
const hero={
 paint:[shell+'hero.png','STL 回读渲染 · 实际打印为单色'],
 raw:[shell+'clay.png','真实外形 · 显示屏和内核沿用原件'],
 concept:[first+'concept.png','ImageGen 最初构想 · 还没有验证装配']
};
choice('#hero-mode',v=>{$('#hero').src=hero[v][0];$('#hero').alt=hero[v][1];fill('#hero-hint',hero[v][1])});
const steps=[
 ['角色愿望','由伙伴提出 · 用户选择',first+'concept.png','先给它一个想做的事','想把第一缕日光留给夜班朋友。于是它长出像晨光一样的触角，披风的两枚日纹可以在双翼合拢时藏起。这次只做一整套新外形。','概念由内置 ImageGen 生成，整套重新设计。','查看概念提示词',first+'concept-prompt.txt'],
 ['硬件参照','确定性程序 · Blender','guides/S17.png','先确定什么不能挡','用选定 S17 的真实投影约束头身、圆屏和背部。前额可以伸出玻璃，后脑可以饱满。双麦和屏幕视野保留，各接口从内核坐标重新开口。','玻璃直径 55.152 mm，后仰 20°。模板仅用作画图参考。','查看硬件投影','guides/S17.png'],
 ['四视图纠偏','ImageGen · 审图修订',original+'sheet.png','给混元可信的侧面','第一版轮廓预检就通过了，但侧图里头部偏前。第二轮保持本体设计，让头相对底座后移、触角在侧面收短，把日纹放回折翼前方。','两张侧图估计的玻璃前偏均值从 11.40 降到 6.70 mm。仍需三维校正。','查看第二轮提示词',original+'sheet-prompt.txt'],
 ['混元对照','本机推理 · Hunyuan3D-2mv',original+'four/hero.png','同一模型，只改输入视图数','以同一正面做对照，另一组追加两个侧面和背面。两组用同一权重、种子和步数，自动拟合旋转、位置和整体比例。这里的脸还是封闭的虚拟曲面。','种子 17，40 步，分辨率 384，引导系数 5。制壳固定使用四图原模。','取用混元原始 GLB',original+'four/raw.glb'],
 ['工程加工','确定性程序 · 三维几何',shell+'clay.png','保留外形，挖出真实内腔','先对准玻璃，在分缝两侧收平切面。依据图中连续色块为外表面加浅浮雕，重新切出屏幕和接口，再分件、开磁孔、留销位。所有版本使用相同装配门槛。','头身垂直间距 1.648 mm。原模有些额发和颊羽较浅，实物不会自动得到画稿里的细纹。','检查装配记录',shell+'report.json'],
 ['试装与收藏','程序验证 · 实机待测',shell+'explode.png','完成一套，再登记一次','检查运动包络、视野、插拔和壁厚，重新读入 STL，再输出三盘 A1 mini 项目。装上后采集稳定读数，经本人确认才关联这套角色。','无外露识别件。两枚身份磁铁藏入衣身前片，尚未写入实测磁场。','打开装配图解','release/guide.html']
];
steps.forEach((x,i)=>{const b=document.createElement('button');b.type='button';b.dataset.id=''+i;b.innerHTML='<i>0'+(i+1)+'</i>'+x[0];$('#steps').append(b)});
function step(id){
 const a=steps[+id];$('#step-img').src=a[2];$('#step-img').alt=a[3];
 ['#step-type','#step-title','#step-desc','#step-fact','#step-link'].forEach((s,j)=>fill(s,a[[1,3,4,5,6][j]]));
 $('#step-link').href=a[7];$('#step-link').textContent+=' ↗';
}
choice('#steps',step);activate('#steps','2');step('2');
let round='B',dir='left';
const direction={front:'正面',left:'朝右侧面',back:'背面',right:'朝左侧面'};
function compare(){
 const A=round==='A',r=F.arms[round],pair='runs/'+r.folder+'/',e=F.traces[A?1:5],target='runs/dawn-'+e.tag+'/four/shell/';
 const views=[
 ['四视图输入',pair+'views/'+dir+'.png','画稿 '+round],
 ['单图原模',pair+'one/'+dir+'.png',pct(r.one.silhouette[dir])],
 ['四图原模',pair+'four/'+dir+'.png',pct(r.four.silhouette[dir])],
 ['单色试装 '+e.tag,target+'clay-'+dir+'.png',pct(e.target.silhouette[dir])]
 ];
 $('#gallery').replaceChildren(...views.map(([t,src,sub])=>galleryImage(src,t+' · '+direction[dir],t+'<small>'+sub+'</small>')));
 const mean=x=>(x.silhouette.left+x.silhouette.right)/2;
 $('#lift').innerHTML='两侧平均轮廓 IoU · 单图到四图<strong>'+pct(mean(r.one))+' <span>→</span> '+pct(mean(r.four))+'</strong>';
 fill('#verdict',A?'初稿 A 的单图结果低估了头部纵深。多加三个角度后剪影更接近画稿，但拟合出的虚拟脸仍前偏 13.24 mm。最初制壳在后片分缝处过薄，图中只展示通过修正的 02 版。':'修订稿 B 的四图原模在这个样本里更接近目标。开窗后，颊羽和刘海向外让位。试装轮廓均值降到 '+pct(e.target.mean)+'，换来了能放入的内腔、可见的真屏幕和转动间隔。');
 table('#iou-table',['对象','正面','朝右侧面','背面','朝左侧面','四向平均'],[r.one,r.four,e.target].map((a,i)=>[['单图原模','四图原模','试装 '+e.tag][i],...Object.values(a.silhouette).map(pct),pct(a.mean)]),1);
}
choice('#round',v=>{round=v;compare()});choice('#direction',v=>{dir=v;compare()});compare();
const wipes={
 shell:[original+'four/hero.png',shell+'clay.png','混元原模','工程白模','混元给出的是一个整体造型。程序要为真实的玻璃、双麦和颈部让出空间，并把内腔和连接结构做进四个独立壳片。'],
 relief:['runs/dawn-05/four/shell/clay.png',shell+'clay.png','05 平滑版','06 浮雕版','看衣身的太阳圆环和波浪边。程序从色块边缘计算起伏，最后重新开口和检查。图中的光泽、细羽分界和额卷仍比原画弱。'],
 paint:[shell+'clay.png',shell+'hero.png','打印形体','配色参考','两张图来自相同网格。青绿色、渐变和高光均为自动配色，单色试切不含这些颜色。靠近分缝和遮挡处的色边仍可能需要手工调整。']
};
function wipe(v){const a=wipes[v];['#before','#after'].forEach((k,n)=>{$(k).src=a[n];$(k).alt=a[n+2]});
 fill('#legend-before',a[2]);fill('#legend-after',a[3]);fill('#wipe-desc',a[4])}
choice('#wipe-options',wipe);wipe('shell');
$('#wipe-slider').oninput=e=>$('#wipe').style.setProperty('--slider',e.target.value+'%');
const stages=['首次按冻结规则制壳，后片分缝过薄','在两侧平缓回接分型面','增加屏幕定位修正，前片过薄','修订侧图，沿用 02 的制壳方法','新侧图与自动屏幕定位组合','沿图稿色界增加浅浮雕，重新切出功能区'];
table('#track',['版本','输入','主要变化','采样最薄处','对原图 IoU','检查'],F.traces.map((q,i)=>[q.tag,q.input,stages[i],q.wall.toFixed(3)+' mm',pct(q.target.mean),q.passed?'通过':'拦截']),5);
const P=F.checks;
$('#proofs').replaceChildren(...[
 ['brow','双麦与视野','25 个方向共 '+P.rays.toLocaleString('en-US')+' 条视线均无遮挡，双麦通道保留。'],
 ['clay-left','头身间隙','整圈几何检查中，上下壳之间保留 '+P.motion.shell_to_shell_vertical_mm.toFixed(3)+' mm。'],
 ['rear','背部通道','保留扬声器、Type-C、存储卡和底座接口的通路。'],
 ['inside','原内核与装拆','18 个原件重新打开核对。四片用磁铁闭合，粗细定位销区分左右。']
].map(([k,title,text])=>galleryImage(shell+k+'.png',title,'<b>'+title+'</b><p>'+text+'</p>')));
table('#check-data',['项目','结果','含义'],[
 ['内核余量 / 合缝','0.38 mm / 0.24 mm','设计名义值，需先试配和检查松紧'],
 ['最小对壁采样',F.traces[5].wall+' mm','要求至少 1.20 mm，采样不能穷尽锐边'],
 ['双麦 / 扬声器',Math.min(P.passages.mic_0.gap_mm,P.passages.mic_1.gap_mm).toFixed(3)+' mm / '+P.passages.speaker_full.gap_mm.toFixed(3)+' mm','距预留通道的最近间隙'],
 ['头部 USB 与卡槽 / 底座接口','1.136 mm / 1.431 mm','距插拔检测体的间隙'],
 ['闭合磁铁','16 枚 Ø4 × 2 mm','头、身各 4 对，前后片相向吸合'],
 ['隐蔽识别磁铁','2 枚 Ø3 × 1 mm','衣身前片内侧盲孔，不能替代现场登记'],
 ['定位销','Ø2.6 和 Ø3.0 mm 各 2 枚','长 4.8 mm。每对壳各用一粗一细']
]);
table('#infill',['填充','三盘耗材','试切时间','新增头部质量','偏心距','头部转动惯量估算'],F.infill.map(q=>[q.pct+'%',q.mass.toFixed(2)+' g',time(q.seconds),q.head.toFixed(2)+' g',q.com.toFixed(2)+' mm',Math.round(q.izz).toLocaleString('en-US')+' g·mm²']),1);
const memo={};
function script(path){
 if(memo[path])return memo[path];
 memo[path]=new Promise((ok,fail)=>{const t=document.createElement('script');t.src=path;t.onload=ok;t.onerror=()=>{delete memo[path];fail(new Error('读取失败 '+path))};document.head.append(t)});
 return memo[path];
}
async function unpack(code){
 const str=atob(code);let bytes=new Uint8Array(str.length);
 for(let i=0;i<str.length;i++)bytes[i]=str.charCodeAt(i);
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
 return new Response(stream).arrayBuffer()
}
let plateId=-1,selected=null,paths=null;
const colors=['#154a47','#218a80','#cd7229','#8275af','#9c7651'],names=['外壁','内壁与悬垂','填充与表面','支撑','边缘'],vis=names.map(()=>true);
const plateNames=['头套前片','头套后片','衣身和四枚销'],letters=['A','B','C'];
F.plates.forEach((q,i)=>{
 const button=document.createElement('button');button.type='button';button.dataset.id=''+i;
 button.innerHTML='<b>'+letters[i]+' &nbsp; '+plateNames[i]+'</b><span>'+q.grams.toFixed(2)+' g<br>'+q.layers+' 层 · '+minutes(q.seconds)+' 分</span>';$('#plate-btns').append(button);
});
names.forEach((name,i)=>{const b=document.createElement('button');b.type='button';b.setAttribute('aria-pressed','true');
 b.innerHTML='<i style="background:'+colors[i]+'"></i>'+name;
 b.onclick=()=>{vis[i]=!vis[i];b.setAttribute('aria-pressed',String(vis[i]));draw()};$('#legend').append(b)});
const slider=$('#layer');
function draw(){
 if(!selected||!paths)return;
 const n=Number(slider.value)-1;
 fill('#layer-name',letters[plateId]+' 盘 · 第 '+(n+1)+' / '+selected.z.length+' 层');fill('#z-height','Z '+selected.z[n].toFixed(2)+' mm');
 $('#prev').disabled=n===0;$('#next').disabled=n===selected.z.length-1;
 const canvas=$('#path-canvas'),ctx=canvas.getContext('2d');
 ctx.setTransform(5,0,0,-5,0,900);ctx.fillStyle='#f7f8f3';ctx.fillRect(0,0,180,180);
 for(let i=0;i<=180;i+=10){ctx.lineWidth=i%30?.12:.23;ctx.strokeStyle=i%30?'#e0e4dc':'#c8cfc4';ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i,180);ctx.moveTo(0,i);ctx.lineTo(180,i);ctx.stroke()}
 ctx.lineCap='round';
 for(let c=4;c>=0;c--){
  if(!vis[c])continue;
  ctx.lineWidth=c===0?.56:.38;ctx.strokeStyle=colors[c];ctx.beginPath();
  for(let j=selected.offsets[n]*5;j<selected.offsets[n+1]*5;j+=5){if(paths[j]!==c)continue;
    ctx.moveTo(paths[j+1]/100,paths[j+2]/100);ctx.lineTo(paths[j+3]/100,paths[j+4]/100)}
  ctx.stroke();
 }
}
async function plate(i){
 plateId=i;selected=null;paths=null;slider.disabled=true;fill('#layer-name','正在读取本地试切数据…');
 const q=F.plates[i];
 $('#plate-note').innerHTML='<strong>'+letters[i]+' / '+plateNames[i]+' · '+time(q.seconds)+'</strong><p>'+[
 '屏幕开口、双麦与触角集中在这一片。清理内沿时留意窄边、柱孔和凸起。',
 '这一片消耗最多。先确认扬声器通道和接口窗的支撑能取出，再实际插拔。',
 '两片衣身与两种直径的定位销同盘。先量销径，认清内侧的两个浅盲孔。'
 ][i]+'</p><a class="simple" download href="'+shell+'study/infill-8/plates/'+q.name+'">取用 '+letters[i]+' 盘 3MF ↓</a>';
 try{
 await script('web/data/plate-'+i+'.js');const record=window['PLATE_'+i];const a=new Uint16Array(await unpack(record.xy));
 if(i!==plateId)return;selected=record;paths=a;
 slider.max=record.z.length;slider.value=Math.round(record.z.length*[.22,.49,.33][i]);slider.disabled=false;draw();
 }catch(e){fill('#layer-name','切片预览需要新版浏览器与完整目录，可直接取用 3MF。');console.error(e)}
}
choice('#plate-btns',id=>plate(+id));activate('#plate-btns','0');plate(0);
slider.oninput=draw;listen('#prev',()=>{slider.stepDown();draw()});listen('#next',()=>{slider.stepUp();draw()});
let loading=false,mounted=false;
async function loadModel(){
 if(loading||mounted)return;
 loading=true;fill('#load','正在载入几何…');
 try{
   if(!('DecompressionStream' in window))throw new Error('无解压接口');
   await script('web/vendor/three.min.js');await script('web/vendor/OrbitControls.js');
   await script('web/viewer.js');
   await window.startS17({$,fill,listen,activate,choice,script,unpack,shell});
   $('#load').hidden=true;$('#live-tools').disabled=false;mounted=true;
 }catch(ex){
  console.warn('使用本地静态拆解图',ex);
  fill('#load','重新载入交互模型');fill('#view-guide','当前图形环境未能加载三维视图。上方保留拆解图，下方可放大角度实图。可用 Blender 打开装配文件。')
 }finally{loading=false}
}
listen('#load',loadModel);listen('#reset',()=>{if(!mounted)loadModel()});
const nav=$$('nav a');const observer=new IntersectionObserver(entries=>{for(const e of entries)if(e.isIntersecting)nav.forEach(a=>a.classList.toggle('current',a.hash==='#'+e.target.id))},{rootMargin:'-16% 0% -68% 0%'});
nav.forEach(a=>observer.observe($(a.hash)));
if(location.hash==='#assembly')loadModel();
function showFilm(){
  const panel=document.getElementById('film');
  if(panel&&location.hash==='#film')panel.open=true
}
showFilm();window.addEventListener('hashchange',showFilm);
document.getElementById('film')?.addEventListener('toggle',function(){
  if(!this.open)this.querySelector('video')?.pause()
});
$('a[href="#assembly"]').addEventListener('click',loadModel);$('.cta a[href="#assembly"]').addEventListener('click',loadModel);
})();
