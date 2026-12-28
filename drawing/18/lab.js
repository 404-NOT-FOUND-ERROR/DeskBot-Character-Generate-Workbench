'use strict'
const $=s=>document.querySelector(s)
let language=new URLSearchParams(location.search).get('lang')
try{language=language||localStorage.getItem('deskbot.language')}catch{}
const en=language==='en'
const t=(cn,eng)=>en?eng:cn
if(en){
  document.documentElement.lang='en'
  for(const n of document.querySelectorAll('[data-en]'))n.textContent=n.dataset.en
  for(const [id,title] of Object.entries({selector:'Choose a character',mode:'Stages',angles:'Views',focus:'Inspect a detail',manual:'Local file path',dismiss:'Close'}))$('#'+id).setAttribute('aria-label',title)
  $('#language').textContent='简体中文'
  $('#language').lang='zh-CN'
}
$('#back').href='index.html?lang='+t('zh','en')
$('#language').onclick=()=>{
 const u=new URL(location.href),lang=t('en','zh')
 try{localStorage.setItem('deskbot.language',lang)}catch{}
 u.searchParams.set('lang',lang)
 u.hash=item.id
 location.href=u.href
}
const angles=en?{front:'Front',left:'Right',back:'Rear',right:'Left',intent45:'Front right 45°'}:{front:'正面',left:'右侧',back:'背面',right:'左侧',intent45:'右前 45°'}
const slotNames=en?{front:'Front · primary',left:'Right · facing right',back:'Rear',right:'Left · facing left',intent45:'45° · reference'}:{front:'正面 · 主图',left:'角色右侧 · 脸朝右',back:'背面',right:'角色左侧 · 脸朝左',intent45:'右前 45° · 留作核对'}
const edition={
 ember:{
  copy:['Ember','The first croissant','Same drawings','Look for the rings on each horn, the curls under the ears and the three folds of the croissant.'],
  story:'The dough blossomed into three petals. Ember gave one to the postman, set one aside for you and held on to the plumpest one to share after work.',
  notes:['The same four files went into the comparison. The separate 45° drawing reveals changes in depth.'],
  details:['Horn rings','Ear curl','Croissant','Tail']
 },
 sprig:{
  copy:['Sprig','One last curtain call','Same drawings','Check the three tiers of the wings and the curl on the forehead. Does the star still have five points in clay?'],
  story:'After the theatre went dark, Sprig found a star that had missed its bow. “Just five more minutes,” it said. At dawn it was still asleep in her sleeping bag.',
  notes:['The projected width at the front right varies from 21.7% to 44.6% above the reference. Check depth and the head mounts where the pale wings fade into the background.'],
  details:['Forelock','Wings','Little star']
 },
 'dew-wide':{
  copy:['Hitchhiker','One leaf before dawn','Wider blanket','Follow the tiny snail to the far side. The leaf now reaches past both mounts.'],
  story:'A snail lost its way on Sprig’s walk home. She tucked it into a curl and pulled her leaf blanket up to her chin. They agreed to travel the length of one leaf before dawn.',
  notes:['The smallest projected body margin went from −4.13 mm to +2.34 mm. One head mount is close to the edge. Inspect the depth of the widened blanket.'],
  details:['Snail','Crescent','Leaf blanket']
 }
}
const cases=window.S18.map(c=>{
 if(!en)return c
 const more=edition[c.id]
 return {...c,...more,zones:c.zones.map((z,i)=>[more.details[i],...z.slice(1)])}
})
let item=cases.find(c=>c.id===location.hash.slice(1))||cases[0], view='front', zone=null, mode='views'
const views=()=>Object.keys(angles).filter(k=>mode==='views'||(mode==='old'?item.shell:item.new.shell).photos[k])
const text=(selector,value)=>$(selector).textContent=value
const pct=v=>(v*100).toFixed(1)+'%'
const signed=v=>(v>0?'+':'')+v.toFixed(2)
function piece(tag,content,cl){
  const el=document.createElement(tag)
  if(content!==undefined)el.textContent=content
  if(cl)el.className=cl
  return el
}
function btn(label,pressed,fn){
  const b=piece('button',label); b.type='button';b.setAttribute('aria-pressed',String(pressed));b.onclick=fn
  return b
}
function link(label,url,cl){
  const n=piece('a',label,cl);n.href=url;return n
}
function image(url,alt){
  const img=new Image();img.src=url;img.alt=alt;return img
}
const resize=new ResizeObserver(entries=>entries.forEach(e=>position(e.target)))
function position(el){
  const r=el.getBoundingClientRect()
  if(!r.width || !r.height)return
  let [,,cx,cy,mag]=zone||['','',.5,.52,1.08]
  if(el.dataset.assembled==='1' && mode==='old' && view==='left'){
    cy=.24+(cy-.155)*.916;cx=.54+(cx-.5)*.916
  }
  const len=Math.min(r.width,r.height)
  const x=(.5-cx)*len*mag, y=(.5-cy)*len*mag
  el.firstChild.style.transform='translate('+x+'px,'+y+'px) scale('+mag+')'
}
function stage(name,sub,url,shell=false){
  const card=piece('article',undefined,'stage')
  const head=piece('div',undefined,'stage-head'),title=piece('b',name)
  title.prepend(piece('i',undefined,'dot'));head.append(title,piece('small',sub))
  const m=piece('button',undefined,'picture'),label=item.copy[0]+' / '+name+' / '+angles[view]
  m.dataset.assembled=shell?'1':'0'
  m.setAttribute('aria-label',t('放大查看 ','Enlarge ')+label)
  m.append(image(url,label))
  m.onclick=()=>{
    text('#detail-title',label)
    $('#detail-img').src=url;$('#detail-img').alt=label
    $('#magnify').showModal()
  }
  card.append(head,m)
  $('#stages').append(card);resize.observe(m)
}
function field(title,value){
  const n=piece('div',undefined,'measure')
  n.append(piece('small',title),piece('b',value));return n
}
function paint(){
  const tab=$('#angles'),spot=$('#focus'),stages=$('#stages'),modes=$('#mode')
  modes.replaceChildren()
  const names={views:t('画稿与原模','Drawing and meshes'),old:t('上轮制壳前后','Previous shell')}
  if(item.new?.shell)names.fresh=t('本轮制壳前后','Current shell')
  for(const [k,label] of Object.entries(names)){
    modes.append(btn(label,mode===k,()=>{mode=k;if(!views().includes(view)){view='front';zone=null}paint()}))
  }
  tab.replaceChildren();spot.replaceChildren()
  resize.disconnect();stages.replaceChildren()
  for(const k of views()){
    const label=angles[k]
    tab.append(btn(label,view===k,()=>{view=k;zone=null;paint()}))
  }
  spot.append(btn(t('全貌','Full view'),!zone,()=>{zone=null;paint()}))
  for(const z of item.zones){
    if(!views().includes(z[1]))continue
    spot.append(btn(z[0],zone===z,()=>{zone=z;view=z[1];paint()}))
  }
  const n=item.new,diag=view==='intent45',revised=!item.identical
  if(mode!=='views'){
    const older=mode==='old',s=older?item.shell:n.shell
    const left=older?item.old:n.photos,caption=older?t('上轮','Previous'):t('本轮','Current')
    stages.style.setProperty('--n',2)
    stage(caption+t('原模',' mesh'),t('加工前','Original surface'),left[view])
    stage(caption+t('制壳',' shell'),t('装配预览','Assembly'),s.photos[view],true)
    text('#caption',older&&revised?t('当前显示叶毯加宽前的上轮模型。','This view shows the older, narrower leaf blanket.'):t('两侧的灯光和裁切略有不同。数值来自同一坐标下的表面深度。','Lighting and framing vary. Depth is measured in the same coordinate system.'))
    text('#mirror',t('按 ← → 键切换视角','← → to change views'))
    $('#model').replaceChildren()
    const second=older&&item.id==='ember'?t('小牛的耳下卷毛在原模中已很浅，制壳后脸颊的形状又有变化。','The ear curl was shallow before fitting and the cheek changed again during fitting.'):t('只看制壳前后同时可见的位置。','Only points visible in both stages contribute.')
    $('#metrics').replaceChildren(field(t('脸颊深度变化中位数','Cheek · median change'),s.cheek.median_mm.toFixed(2)+' mm'),field(t('头侧深度变化中位数','Side · median change'),s.side.median_mm.toFixed(2)+' mm'),field(t('脸颊变化在 1 mm 内','Cheek within 1 mm'),pct(s.cheek.within_one)),piece('p',second+t('脸颊采样点中有 '+pct(s.cheek.coverage)+' 在两个阶段都能测到。', ' Shared samples cover '+pct(s.cheek.coverage)+' of the cheek.')))
    if(item.id==='ember'&&s.raw&&s.final){
      const folds=(x)=>x.map(v=>v.toFixed(3)).join(' / ')+' mm'
      $('#model').append(piece('b',t('三瓣酥皮 · 两侧起伏','Croissant relief')),piece('span',t('原模　','Mesh　')+folds(s.raw)),piece('span',t('制壳　','Shell　')+folds(s.final)),piece('small',t('取 5 mm 跨距的局部落差。','Depth change over 5 mm.')))
    }
    return
  }
  modelLinks(item)
  const ready=n&&n.photos[view]
  stages.style.setProperty('--n',ready&&!revised?3:2)
  stage(diag?t('右前意向','45° drawing'):t('二维原稿','Drawing'),diag?t('保留视角','Separate reference'):slotNames[view],item.source[view])
  if(revised&&!ready&&!diag)stage(t('上轮画稿','Previous drawing'),t('叶毯加宽前','Narrow blanket'),item.previous[view])
  else if(!revised||!ready)stage(t('上轮白模','Local mesh'),revised?t('加宽前 · 本地','Narrow blanket'):t('本地 2mv · 制壳前','Earlier reconstruction'),item.old[view])
  if(ready)stage(t('本轮白模','Web mesh'),t('导入 GLB · 制壳前','Imported GLB'),n.photos[view])
  text('#caption',zone?t('同步放大 '+zone[0]+'　·　点图看原图','Detail · '+zone[0]+' · Select a picture to enlarge it.'):diag?t('右前 45° 用于体量核对，未包含在四图包内。','The separate 45° drawing checks volume after reconstruction.'):revised&&!ready?t('同一角色的两版画稿，白缝与接地高度保持接近。','Compare the neck gap and the floor line across two drawings.'):t('点选局部，同步放大查看。白模隐藏颜色和贴图。','Choose a detail to magnify every panel. Clay views hide textures.'))
  text('#mirror',diag?t('斜侧参考','Reference only'):t('按 ← → 键切换视角','← → to change views'))
  const metrics=$('#metrics')
  if(n){
    const now=n.stats
    metrics.replaceChildren(field(t('本轮四面重合','Mean · four views'),pct(now.mean)),field(t('本轮右前 45°','Front right · 45°'),pct(now.oblique)),field(t('最差视角重合','Lowest overlap'),pct(now.worst)),piece('p',now.passed?t('投影检查已通过。仍需检查细节、装配空间和活动范围。','Outline review passed. Inspect detail, fit and travel in the current shell study.'):now.errors.join(' ')))
  }else if(revised){
    metrics.replaceChildren(field(t('衣身改前余量','Prior body margin'),signed(item.margins.previous)+' mm'),field(t('衣身改后余量','New body margin'),signed(item.margins.body)+' mm'),field(t('头侧投影余量','Head margin'),item.margins.head.toFixed(3)+' mm'),piece('p',t('固定座投影已通过。加宽的叶毯需要再和 45° 意向核对纵深。','Mounts fit the drawing. Check the depth of the widened blanket against the 45° reference.')))
  }else{
    metrics.replaceChildren(field(t('旧白模 · 四面平均','Local · four views'),pct(item.control.mean)),field(t('旧白模 · 右前 45°','Local · front right'),pct(item.control.oblique)),field(t('两侧屏幕后仰','Screen angles'),item.tilt.map(x=>x.toFixed(2)+'°').join(' / ')),piece('p',item.copy[3]))
  }
}
function choose(c){
  item=c;view='front';zone=null;mode='views'
  $('#notice').textContent='';$('#manual').hidden=true;$('#manual').value=''
  $('#studio').href=c.service
  const tabs=$('#selector')
  tabs.replaceChildren()
  for(const row of cases){
    const b=btn('',row===item,()=>{history.replaceState(null,'','#'+row.id);choose(row)})
    b.append(image(row.hero,''),piece('b',row.copy[0]),piece('small',row.copy[2]))
    tabs.append(b)
  }
  text('#name',c.copy[0]+' · '+c.copy[1])
  text('#description',c.story)
  const top=$('#state')
  top.replaceChildren(piece('span',t('四面预检通过','Drawings passed')),piece('span',item.identical?t('同图对照','Same inputs'):t('新稿复测','New drawings')))
  const n=item.new
  if(n){
    top.append(piece('span',n.stats.passed?t('原模投影通过','Mesh outline passed'):t('原模需复核','Review the mesh'),n.stats.passed?'':'wait'))
    if(n.engineering)top.append(piece('span',t('制壳需复核','Review fit'),'wait'))
    if(n.trial)top.append(piece('span',t('试切通过','Sliced')))
  }else top.append(piece('span',t('网页版原模待回传','Awaiting web GLB'),'wait'))
  const cards=$('#cards')
  cards.replaceChildren()
  for(const [i,file] of c.files.entries()){
    const key=Object.keys(angles)[i]
    const thumb=piece('div',undefined,'thumb')
    const a=link(undefined,c.source[key],'photo-link')
    a.download=file.file
    const heading=piece('span')
    heading.append(piece('b',slotNames[key]),piece('i','↓'))
    a.append(image(c.source[key],slotNames[key]),heading,piece('small',file.file+'　·　'+file.size[0]+' px'))
    const copy=piece('button',t('复制路径','Copy path'),'copy')
    const url=new URL(c.source[key],location.href)
    if(url.protocol==='file:'&&/^\/[A-Za-z]:\//.test(url.pathname)){
      const path=decodeURIComponent(url.pathname).replace(/^\/(?=[a-zA-Z]:)/,'').replaceAll('/','\\')
      copy.setAttribute('aria-label',t('复制'+slotNames[key]+'的单图路径','Copy path for '+slotNames[key]))
      copy.onclick=async()=>{
        const m=$('#manual'),status=$('#notice')
        let ok=false
        try{await navigator.clipboard.writeText(path);ok=true}catch{}
        if(!ok){
          m.hidden=false;m.value=path;m.focus();m.select()
          try{ok=document.execCommand('copy')}catch{}
        }
        if(ok)m.hidden=true
        status.textContent=ok?t('已复制「'+c.copy[0]+' · '+slotNames[key]+'」的本机文件路径。','Copied '+c.copy[0]+' · '+slotNames[key]+'.'):t('请按 Ctrl+C 复制下方已选中的路径。','Press Ctrl+C to copy the selected path.')
        for(const b of document.querySelectorAll('.copy'))b.textContent=t('复制路径','Copy path')
        if(ok)copy.textContent=t('已复制 ✓','Copied ✓')
      }
    }else{
      copy.textContent=t('下载单图 ↓','Download ↓')
      copy.onclick=()=>a.click()
    }
    thumb.append(a,copy);cards.append(thumb)
  }
  text('#observations',c.notes.join(''))
  $('#dir').href=c.folder;$('#download').href=c.kit;$('#manifest').href=c.manifest
  $('#service').href=c.service;$('#inspection').href=c.inp
  paint()
}
function modelLinks(c){
  const extra=$('#model'),n=c.new
  extra.replaceChildren()
  if(!n)return
  extra.append(link(t('原色预览 ↗','Source colors ↗'),'media/albedo-intent45.png','light'),link(t('查看投影报告 ↗','Projection report ↗'),n.report,'light'),piece('span',n.triangles.toLocaleString()+t(' 个三角面',' triangles')))
  if(n.engineering)extra.append(piece('span',n.engineering.join(' ')))
  if(n.trial)extra.append(link(t('查看试制套装 →','See the print kit →'),'index.html?lang='+t('zh','en')+'#make','primary'))
}
$('#dismiss').onclick=()=>$('#magnify').close()
$('#magnify').onclick=e=>{if(e.target===$('#magnify'))$('#magnify').close()}
document.addEventListener('keydown',e=>{
  if($('#magnify').open || e.altKey || e.metaKey || e.ctrlKey || !['ArrowLeft','ArrowRight'].includes(e.key))return
  const list=views(),i=list.indexOf(view),dv=e.key==='ArrowLeft'?-1:1
  view=list[(i+dv+list.length)%list.length];zone=null;paint()
})
choose(item)
