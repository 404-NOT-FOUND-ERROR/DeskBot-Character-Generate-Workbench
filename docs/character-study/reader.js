'use strict';
const $=id=>document.getElementById(id), app=$('app'), dialog=$('dialog');
const db=JSON.parse($('catalog').textContent), {items,series,ips,studies,plans}=db;
const records=new Map(items.map(it=>[it.key,it]));
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const href=(url,label)=>'<a target="_blank" rel="noreferrer noopener" href="'+esc(url)+'">'+esc(label)+' ↗</a>';
const state={section:'read',theme:0,angle:1,route:0,picks:[],page:0,search:'',ip:'',sid:'',tag:'',only:false};
const feed=[
 ['雨与情绪',['1532:10','9:0','1296:5'],'如果只能保留一滴雨','青蛙装告诉人它扮成了谁，受力才告诉人水滴有多重。一个地方下陷，另一边跟着翘，才看得出它在努力接住什么。','A'],
 ['藏与露',['1172:7','1385:11','867:3'],'让圆屏成为一处地方','花盆、鸟笼和纸火箭都能容下一个人，却各有不同的安全感。先决定它住在哪里，玻璃才有可能变成那里的入口。','B'],
 ['重心与动作',['1436:0','1317:2','1252:6'],'少一个道具，多一个动作','看道具受力的方向、身体压到哪一侧、底面怎样承重。头身各自完整，即使转开，也别留下半只手。','C'],
 ['底座与反差',['1448:7','1499:7','2491:2'],'把底座从花盆变成主角','月亮可以坐，毛线可以滚，抓娃娃机可以藏一个愿望。我们的底座在这个瞬间究竟干了什么？','B']
];
function intro(n,title,sub){
 return '<div class="intro"><div><div class="eyebrow">'+n+'</div><h1>'+title+'</h1></div><p>'+sub+'</p></div>';
}
function plan(){
 const v=plans[state.route];
 app.innerHTML=intro('04　/　重绘讨论　　 尚未生图','同一场音乐会，<em>三个结尾</em>','那一晚，荷塘音乐会被雨打断。它想把没唱完的那一段留给你。只改变它决定怎么做，整套身体就应该跟着变。')+
 '<div class="plans">'+plans.map((p,i)=>'<button data-route="'+p.key+'" aria-pressed="'+(i===state.route)+'"><span>'+p.key+'　/　'+p.tag+'</span><b>'+p.title+'</b></button>').join('')+'</div>'+
 '<article class="planhero"><div><div class="eyebrow">它想变成</div><h2>'+v.name+'</h2><blockquote class="quote">'+v.quote+'</blockquote><p>'+v.story+'</p><div class="swatches" aria-label="配色方向">'+v.colors.map(([n,c])=>'<div><b style="background:'+c+'"></b><span>'+n+'</span></div>').join('')+'</div></div>'+
 '<div class="design">'+[['定格',v.moment],['正面',v.body],['侧背',v.side],['亮屏',v.off]].map(([h,t])=>'<p><b>'+h+'</b>'+t+'</p>').join('')+'</div></article>'+
 '<div class="recipe"><div><h3>'+v.gate+'</h3><p>'+v.say+'</p></div><button class="soft" data-brief>查看讨论稿</button></div>'+
 '<div class="grid two reading"><article><h3>让它能被打印</h3><p>'+v.touch+'</p></article><article><h3>什么情况下退回重画</h3><p>'+v.risk+'</p></article></div>'+
 '<div class="chapter"><h2>这条路看哪三款</h2><p>下方均为泡泡玛特参考款，用于讨论造型手法。拟议桌宠没有生成新图。</p></div><div class="grid">'+v.focus.map(note).join('')+'</div>'+
 '<div class="chapter"><h2>达成共识后，重绘分五步</h2><p>先定一个动作。看到第一轮画，再决定要不要做四面。每套独立收藏，无外露识别件。</p></div>'+
 '<div class="steps">'+db.steps.map(([h,p,t],i)=>'<article class="step"><span class="num">0'+(i+1)+'</span><h3>'+h+'</h3><p>'+p+'</p><p class="gate">'+t+'</p></article>').join('')+'</div>'+
 '<div class="recipe"><div><h3>这一次先讨论到这里</h3><p>想要它竭力保住那一滴、悄悄把一整晚藏起来，还是等你敲最后一拍？选的是伙伴的行为。造型方向确认后再生成意向图。</p></div><a href="#rain">回看旧稿 →</a></div>'+bar();syncPicks();
}
function brief(){
 const v=plans[state.route];$('dt').textContent='方向 '+v.key+' · 待讨论';
 $('dc').innerHTML='<article class="reading"><h2>'+v.title+'</h2><p>'+v.story+'</p><h3>绝对不能画丢的瞬间</h3><p>'+v.moment+'</p><p>'+v.body+v.side+'</p><h3>相同条件</h3><p>现有 S17 内核投影。屏幕保持熄屏，双麦留在原框。保留头身转缝与真实玻璃斜率。侧后可以继续长，头部不可压成平面。完整一套独立外壳，标识藏在内壁。不要跨缝零件、悬浮道具、贴纸式角色特征或外露标识。先讨论单色形状。</p><h3>验收时先问</h3><p>'+v.gate+'</p><p class="small">本页只帮助讨论，不调用生成服务，不改动内核或试制参数。</p></article>';
 dialog.showModal();dialog.scrollTop=0;
}
function show(top=true){
 if(dialog.open)dialog.close();
 let [where,opt]=(location.hash.slice(1)||'read').split('/');
 if(!['read','library','rain','plan'].includes(where))where='read';
 state.section=where;
 document.querySelectorAll('nav a').forEach(el=>{if(el.getAttribute('href')==='#'+where)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current')});
 if(where==='plan')state.route=Math.max(0,plans.findIndex(p=>p.key===(opt||'B')));
 if(where==='library'){
  Object.assign(state,{page:0,ip:'',sid:'',search:'',tag:'',only:opt==='notes'});
  if(opt?.startsWith('ip-')&&ips[opt.slice(3)])state.ip=opt.slice(3);
  if(opt?.startsWith('s-')&&series[opt.slice(2)]){state.sid=opt.slice(2);state.ip=series[state.sid].ip}
 }
 ({read,library,plan,rain})[where]();
 if(top)window.scrollTo(0,0);
}
function go(hash){if(location.hash===hash)show();else location.hash=hash}
document.addEventListener('error',e=>{if(e.target.tagName==='IMG')e.target.closest('.shot')?.classList.add('miss')},true);
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b||b.disabled)return;
 const d=b.dataset;
 if('close'in d){dialog.close();return}
 if('brief'in d){brief();return}
 if(d.view){showDialog([d.view]);return}
 if(d.collection){go('#library/s-'+d.collection);return}
 if('compare'in d){if(state.picks.length===2)showDialog(state.picks);return}
 if('clear'in d){state.picks=[];syncPicks();return}
 if(d.pick){
  if(state.picks.includes(d.pick))state.picks=state.picks.filter(k=>k!==d.pick);
  else state.picks=[...state.picks.slice(0,1),d.pick];
  syncPicks();if(dialog.open)dialog.close();return;
 }
 if(d.theme){state.theme=+d.theme;read();return}
 if(d.angle){state.angle=+d.angle;rain();return}
 if(d.route){go('#plan/'+d.route);return}
 if('reset'in d){go('#library');return}
 if('only'in d){state.only=!state.only;state.page=0;filter();return}
 if(d.page){state.page+=+d.page;filter();$('nav1').scrollIntoView({block:'start'});return}
});
document.addEventListener('input',e=>{if(e.target.id==='search'){state.search=e.target.value;state.page=0;filter()}});
document.addEventListener('change',e=>{
 const id=e.target.id;if(!['ip','tag','sid'].includes(id))return;
 state[id]=e.target.value;state.page=0;
 if(id==='ip'){state.sid='';refreshSeries()}
 filter();
});
window.addEventListener('hashchange',()=>show());
function buttons(entries,current,action){
 return '<div class="tabs">'+entries.map((x,i)=>'<button data-'+action+'="'+i+'" aria-pressed="'+(i===current)+'">'+esc(x)+'</button>').join('')+'</div>';
}
function art(key,full=false){
 const t=records.get(key),s=series[t.series],name=esc(t.name),url=esc(t.image);
 const content='<img '+(full?'':'loading="lazy" ')+'referrerpolicy="no-referrer" src="'+url+'" alt="'+esc(ips[s.ip].name)+' · '+name+'"><span class="fallback"><b>'+name+'</b>图片暂不可用 · 请查看官方出处</span><span class="zoom" aria-hidden="true">↗</span>';
 return full?'<a class="shot full" aria-label="查看单款大图" href="'+url+'" target="_blank" rel="noreferrer noopener">'+content+'</a>':'<button class="shot" aria-label="查看 '+name+' 的研究卡" data-view="'+key+'">'+content+'</button>';
}
function credit(key){
 const t=records.get(key),s=series[t.series];
 return '<div class="meta"><span class="ipline">'+esc(ips[s.ip].name)+'　/　'+esc(s.zh)+'</span><small>'+esc(t.name)+'</small></div>';
}
function note(key){
 const n=studies[key],s=series[records.get(key).series];
 return '<article class="card">'+art(key)+credit(key)+'<h3>'+esc(n.title)+'</h3><p>'+esc(n.observation)+'</p><p><strong>给 S17　</strong>'+esc(n.transfer)+'</p><div class="bottom"><small>'+href(s.url,'官方系列')+'</small>'+pickButton(key)+'</div></article>';
}
const bar=()=>'<div class="compare" id="compare" hidden></div>';
function pickButton(key){
 const on=state.picks.includes(key);return '<button class="tiny" data-pick="'+key+'" aria-pressed="'+on+'">'+(on?'已选 ✓':'＋ 对比')+'</button>';
}
function syncPicks(){
 const box=$('compare');if(!box)return;
 const sel=state.picks;
 box.hidden=sel.length===0;
 box.innerHTML='<strong>'+sel.map(key=>esc(records.get(key).name)).join('　×　')+'</strong><span>'+(sel.length===1?'再选一款':'已选两款')+'</span><button data-clear>清空</button><button data-compare '+(sel.length===2?'':'disabled')+'>并排看</button>';
 document.querySelectorAll('[data-pick]').forEach(b=>{
  const on=sel.includes(b.dataset.pick);b.setAttribute('aria-pressed',String(on));b.textContent=on?'已选 ✓':sel.length===2?'替换右侧':'＋ 对比';
 });
}
function detail(key,paired){
 const item=records.get(key),s=series[item.series],i=ips[s.ip],n=studies[key];
 return '<article class="entry '+(paired?'':'detail')+'">'+art(key,true)+'<div><div class="ipline">'+esc(i.name)+' · '+esc(s.zh)+'</div><h2>'+esc(item.name)+'</h2><small>'+esc(s.name)+'</small><h4>角色背景 · 官方资料转述</h4><p>'+esc(i.story)+'</p><h4>系列观察 · '+esc(s.topic)+'</h4><p>'+esc(s.question)+'</p>'+(n?'<h4>单款精读 · '+esc(n.title)+'</h4><p>'+esc(n.observation)+'</p><h4>转到 S17</h4><p>'+esc(n.transfer)+'</p>':'<h4>从这个角色可以学什么</h4><p>'+esc(i.design)+'</p><small>此款只做索引，未加单款解读。</small>')+'<div class="row">'+href(i.url,'官方故事')+href(s.url,'商品页')+href(item.image,'大图')+'</div><div class="row">'+pickButton(key)+'<button class="tiny" data-collection="'+item.series+'">看本系列</button></div></div></article>';
}
function showDialog(keys){
 const both=keys.length===2;
 $('dt').textContent=both?'放在一起看 · 先看轮廓，再看谁在用力':'参考卡 · '+ips[series[records.get(keys[0]).series].ip].name;
 $('dc').innerHTML='<div class="'+(both?'cols':'')+'">'+keys.map(k=>detail(k,both)).join('')+'</div>';
 if(!dialog.open)dialog.showModal();dialog.scrollTop=0;syncPicks();
}
function read(){
 const [,keys,title,question,route]=feed[state.theme];
 const [headline,sub]=[
  ['同一场雨，<em>三种心事</em>','青蛙、雨衣、乌云都在说下雨。仔细看，谁在哭，谁在享受，谁在拥抱自己的坏天气？'],
  ['它把自己<em>藏在哪儿？</em>','先看见住客，还是先看见它的小窝？留意眼睛从哪里露出来，再想想黑色的圆屏能成为哪一种入口。'],
  ['它在往<em>哪边用力？</em>','暂时遮住脸，沿身体的倾斜方向找到支点。如果拿掉道具，角色的姿态还能成立吗？'],
  ['谁在<em>托住谁？</em>','把每张图的上半部分遮住。单看下面那一截，能不能猜到它在做什么？']
 ][state.theme];
 app.innerHTML=intro('01　/　造型精读　　 22 款选读',headline,sub)+
 '<div class="topline">'+buttons(feed.map(a=>a[0]),state.theme,'theme')+'<a href="#library/notes">看全部 22 款精读 →</a></div><div class="grid">'+keys.map(note).join('')+'</div>'+
 '<div class="recipe"><div><h3>'+title+'</h3><p>'+question+'</p></div><a href="#plan/'+route+'">看对应提案 '+route+' →</a></div>'+
 '<div class="chapter"><h2>三段值得带回工作台的访谈与报道</h2><p>以下为研究解读。点击来源可回看上下文。</p></div><div class="grid">'+db.essays.map(([t,p,l,url,key],i)=>'<article class="reading"><span class="num">0'+(i+1)+'</span><h3>'+t+'</h3><p>'+p+'</p>'+href(url,l)+'<br><button class="tiny" data-view="'+key+'">看关联单款</button></article>').join('')+'</div>'+
 '<div class="chapter"><h2>九个角色世界</h2><p>第一段转述官方设定，第二段是我们可以借用的造型方法。</p></div><div class="allip">'+Object.entries(ips).map(([id,i])=>'<article class="bio"><div class="ipline">'+esc(i.name)+'</div><h3>'+i.headline+'</h3><p>'+i.story+'</p><p class="small">'+i.design+'</p><div class="bottom">'+href(i.url,'官方故事')+'<a href="#library/ip-'+id+'">查款式 →</a></div></article>').join('')+'</div>'+bar();syncPicks();
}
function options(arr,current,all){
 return '<option value="">'+all+'</option>'+arr.map(([id,n])=>'<option value="'+esc(id)+'" '+(id===current?'selected':'')+'>'+esc(n)+'</option>').join('');
}
function refreshSeries(){
 $('sid').innerHTML=options(Object.entries(series).filter(([k,s])=>!state.ip||s.ip===state.ip).map(([k,s])=>[k,s.zh]),state.sid,'全部系列');
}
function library(){
 app.innerHTML=intro('02　/　款式索引　　 09 IP　 19 系列','盲盒<em>参考库</em>','248 条官方款式索引，含隐藏款。点图看角色来历，任选两款并排比较。带有「精读」标记的 22 款另附单款解读。')+
 '<div class="tools"><label>搜索<input type="search" id="search" placeholder="蛙、庇护所、Moon…" value="'+esc(state.search)+'"></label><label>角色<select id="ip">'+options(Object.entries(ips).map(([k,i])=>[k,i.name]),state.ip,'全部角色')+'</select></label><label>系列<select id="sid"></select></label><label>造型问题<select id="tag">'+options([...new Set(Object.values(series).map(i=>i.tag))].map(t=>[t,t]),state.tag,'所有问题')+'</select></label><button class="soft" data-reset>清除筛选</button></div>'+
 '<div class="pagebar"><div class="row"><button class="tiny" id="only" aria-pressed="'+state.only+'" data-only>只看精读</button><span id="count" aria-live="polite"></span></div><div id="nav1"></div></div><div id="summary"></div><div class="archive" id="grid"></div><div class="pagination" id="nav2"></div>'+bar();
 refreshSeries();filter();
}
function filter(){
 const words=state.search.trim().toLowerCase().split(/\s+/);
 const selected=items.filter(t=>{
  const s=series[t.series],bio=ips[s.ip],n=studies[t.key],text=[t.name,s.name,s.zh,s.topic,s.question,s.tag,bio.name,bio.headline,n?.title,n?.observation,n?.transfer].join(' ').toLowerCase();
  return (!state.only||n)&&(!state.tag||s.tag===state.tag)&&(!state.ip||s.ip===state.ip)&&(!state.sid||state.sid===t.series)&&words.every(w=>text.includes(w));
 });
 const total=selected.length,pages=Math.max(1,Math.ceil(total/24));state.page=Math.max(0,Math.min(pages-1,state.page));
 const start=state.page*24;
 $('only').setAttribute('aria-pressed',String(state.only));
 $('count').textContent=total+' 款 · '+new Set(selected.map(t=>t.series)).size+' 个系列';
 const buttonRow='<button class="tiny" data-page="-1" '+(!start?'disabled':'')+'>上一页</button>　'+(state.page+1)+' / '+pages+'　<button class="tiny" data-page="1" '+(state.page===pages-1?'disabled':'')+'>下一页</button>';
 $('nav1').innerHTML=$('nav2').innerHTML=pages>1?buttonRow:'';
 const s=series[state.sid],i=ips[state.ip||s?.ip];
 $('summary').innerHTML=i?'<aside class="box"><p><b>'+esc(i.name)+'　</b>'+i.story+' '+href(i.url,'官方故事')+'</p>'+(s?'<p><b>'+esc(s.zh)+'　</b>'+s.question+' '+href(s.url,'官方系列')+'</p>':'')+'</aside>':'';
 $('grid').innerHTML=total?selected.slice(start,start+24).map(t=>{
  const s=series[t.series],n=studies[t.key];
  return '<article class="card">'+art(t.key)+'<div class="meta"><span class="ipline">'+esc(ips[s.ip].name)+' · '+s.zh+'</span></div><h3>'+esc(t.name)+'</h3><div class="bottom"><button class="tiny" data-view="'+t.key+'">'+(n?'精读 · ':'')+s.tag+'</button>'+pickButton(t.key)+'</div></article>';
 }).join(''):'<p>没有匹配项。可清除筛选后再试。</p>';
 syncPicks();
}
function rain(){
 const [side,title,score,caption]=db.frames[state.angle],folder='../../jobs/rain-09/';
 const photo=(src,name,cl='')=>'<figure><figcaption>'+name+'</figcaption><a href="'+folder+src+'" target="_blank" rel="noopener" class="crop '+cl+'"><img src="'+folder+src+'" alt="'+name+'"></a></figure>';
 const orig=state.angle<2;
 app.innerHTML=intro('03　/　听雨　　 原始文件复盘','叶檐是在哪一步<em>消失的？</em>','原故事里，荷塘的音乐会被大雨打断。水珠落到卷叶上，成了余下的曲子。最该被留下的形状，就是那片接住声音的叶子。')+
 '<div class="topline">'+buttons(db.frames.map(f=>f[1]),state.angle,'angle')+'<a href="../../jobs/rain-09/index.html#compare">原工作台四面对照 →</a></div>'+
 '<div class="grid four stage">'+(orig?photo('concept.png','01　早期意向','orig '+(state.angle?'right':'')):'')+photo('precheck/views/'+side+'.png','02　第十七稿原画')+photo('review/four-'+side+'.png','03　混元原模')+photo('review/clay-'+side+'.png','04　单色装配')+(!orig?photo('review/'+side+'.png','05　配色预览'):'')+'</div>'+
 '<small>原图按各自画幅展示，仅对形态。早期意向只有正面与朝右面，其他方向改列配色预览。点图查看原件。</small>'+
 '<div class="recipe"><div><h3>'+title+' · 第十七稿原画与成壳轮廓交并比 '+score+'</h3><p>'+caption+'</p></div><a href="../../jobs/rain-09/changes.html">核对改动分布 →</a></div>'+
 '<div class="record"><article class="reading"><h3>一条错误的创作指令</h3><p>最初允许檐口在玻璃上方适度前伸。第十七稿的要求变成了 “NO overhang”。这会直接抹掉侧影中最有表现力的部分。重绘应该保留上翘与负重，遇到明确干涉才局部让位。</p><div class="row"><a href="'+folder+'concept-prompt.txt">意向提示词</a><a href="'+folder+'drawings/v17/prompt.txt">第十七稿提示词</a></div></article>'+
 '<article class="reading"><h3>一个测量值被用错了地方</h3><p>程序只在屏幕中央 61% 半径内估计前后位置，测到约 8.25 mm 偏移，回收了约 6.30 mm。这个数不能证明上方帽檐干涉。旧版反馈却把它直接写成额头后退的建议。应把屏幕定位、可视范围、麦克风通道分开判。</p><div class="row"><a href="'+folder+'review/optical-fit.json">实际测量</a><a href="../../revision07.py">旧反馈规则</a><a href="'+folder+'review/sight.json">功能复核</a></div></article>'+
 '<article class="reading"><h3>两张脸、一枚皇冠、一个花盆</h3><p>顶上有一双高亮瞳孔，屏幕又有一双眼。亮起时不知道该看谁。正中水滴脱离了兜住它的折口，容易像一枚冠饰。下身只剩均匀交叠的包边，拿掉也不影响情节。</p><a href="'+folder+'review/hero.png">查看亮屏实物几何渲染</a></article>'+
 '<article class="reading"><h3>第十八稿可以换一种切法</h3><p>四面平均轮廓交并比约 92.5% 的第十七稿通过了平面分件。第十八稿按同一平面切，蛙眼前端就成了两块孤立件。在独立复核中，把它们连根留给后壳，四片都通过了数字装入检查。打印朝向还需试切。</p><div class="row"><a href="'+folder+'drawings/v18/feedback.json">原始失败记录</a><a href="fit-test/assembly-review.json">数字复核</a></div></article></div>'+
 '<div class="chapter"><h2>换一条分缝，保住两只蛙眼</h2><a href="fit-test/README.md">分件实验记录 →</a></div><a href="fit-test/split-comparison.png"><img style="display:block;width:100%" src="fit-test/split-comparison.png" alt="第十八稿的两种分法，左图橙色蛙眼前端断开，右图完整留在后壳"></a><div class="recipe"><p>拆解图使用同一份模型。绿色是后壳，蓝色是前框。这里仅重放旧稿，未生成新角色。</p><a href="#plan">讨论三个方向 →</a></div>';
}
