'use strict'
;(function(D){
  const $=id=>document.getElementById(id)
  const fmt=(n,d=1)=>Number(n).toFixed(d)
  const pct=(n,d=1)=>fmt(n*100,d)+'%'
  const time=s=>Math.floor(Math.round(s/60)/60)+' 小时 '+Math.round(s/60)%60+' 分'
  const clean=s=>String(s).replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]))
  const link=(path,name)=>`<a href="${clean(path)}" target="_blank" rel="noopener">${clean(name)} ↗</a>`
  const asset=(im,anchor,path,desc)=>{
    $(im).setAttribute('src',path);$(im).setAttribute('alt',desc)
    if(anchor)$(anchor).setAttribute('href',path)
  }
  const fill=(id,html)=>{$(id).innerHTML=html}
  const line=(id,s)=>{$(id).textContent=s}
  const item=(v,n)=>`<div><strong>${v}</strong><span>${n}</span></div>`
  const measure=rows=>rows.map(([a,b])=>`<div><span>${a}</span><b>${b}</b></div>`).join('')
  const recipes={plain:'标准包络',contour:'贴合内腔',crown:'贴合内腔 · 角纹版'}
  const meters=(rows,best)=>Object.entries(rows).map(([k,v])=>!v.passed?`<p>${recipes[k]} · 数字检查未通过</p>`:`<div class="meter ${k===best?'best':''}">${recipes[k]}${k===best?'　·　采用':''}<b>${pct(v.metrics.body)}</b><div><i style="width:${pct(v.metrics.body)}"></i></div></div>`).join('')
  const notes={
    'sprig-b':['初醒','优先看造型 · 月蛾抱星','她把没做完的梦抱住了。额发从头顶翻卷，手臂藏进毯子，只露出两只手和一颗小星。星星的闭眼纹在原模里已变浅，试制时重点看这里。'],
    'ember-g':['出炉','小牛初稿 · 用料最少','它不舍得吃第一只可颂，索性把它藏在怀里。这套的三盘总耗材最少，卷毛和短角仍然清楚。围兜的小口袋变浅，先看单色实形。'],
    'ember-halo':['黄油卷','轻量对照 · 加宽衣身','这一次，烤霞把出炉的第一只黄油卷当成了暖手炉。新稿给前爪、面包和尾巴留出纵深，头套也是八版中最轻的。耳朵和围兜比画稿浅。'],
    'ember-roll':['厚耳卷','耳侧试验 · 加厚腮部','烤霞竖起耳朵听烤箱里的声音。腮部的新宽度给磁铁座留出了空间，侧面层次保留得最好。怀里的面包有一边被抹平了。'],
    'ember-fold':['三瓣酥','建议首试 · 重画耳根和面包','烤霞把可颂烤成三瓣，最大的一瓣留着和你分享。耳根下的转折和面包的两道凹槽在装配后都能看到。围兜上的小口袋仍比画稿浅。'],
    'dew-n':['搭便车','动作试验 · 双手加厚','眠梭带着熟睡的蜗牛赶路。新稿重画了两侧毯边，双手保留得更完整。螺旋和月牙仍偏弱，额前分色也需要校正。'],
    'dew-i':['窄身','体量对照 · 窄身版','同一个愿望的纤细衣身。侧面给毯边留下的空间偏少，包覆内核时一部分起伏被填平。与「搭便车」切换对照两只手的位置。'],
    'dew-b':['宽翼','补强试验 · 宽翼版','这版的翅膀和后脑最饱满，头套也最重。分件边缘出现薄点，局部补强后再次复核。适合看加工前后的差别，建议先试装更轻的款式。']
  }
  const cams={holdout:'右前 45°',front:'正面',left:'角色右侧',back:'背面',right:'角色左侧'}
  const stageNames={raw:'混元原模','clay-intent45':'装配实形',intent45:'涂装预演'}
  const sheets={first:'原机底图',intent:'意向稿',frame:'四面投影',sheet:'四视原稿',final:'交付四面'}
  const views={clay:'单色',hero:'配色',rear:'接口',explode:'拆装',inside:'内侧',interior:'识别磁铁',map:'孔位图'}
  const viewNotes={clay:'按真实 STL 重载。孔位属于实机和工程开口。',hero:'自动投色可能跨过边缘。当前打印工程为单色。',rear:'扬声器、双层板接口及底部连接区仍需实物复核。',explode:'头套与衣身各分前后，分别沿前后方向装入。',inside:'前后片从内侧观察。定位销和闭合磁铁随壳固定。',interior:'两枚识别磁铁从衣身内侧嵌入，外表连续。',map:'从内侧看前后片。同号磁铁相吸，橙色 I1、I2 用于识别。'}
  const params=new URLSearchParams(window.location?.search||'')
  // Source checkouts use release assets. The portable bundle keeps relative paths.
  if(document.documentElement.dataset.assets==='github' && params.get('assets')!=='local'){
    const base='https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/'
    D.coupon.link=base+'00-calibration.3mf'
    for(const {id,files:f} of [...D.roles,D.crest]){
      f.kit=base+id+'-A1mini.zip'
      f.set='media/'+id+'/set.json'
      f.blend=id==='ember-crest'?base+'ember-crest-assembly.blend':f.kit
      if(f.alt)f.alt=base+id+'-accent.blend'
      if(!['sprig-b','dew-b'].includes(id)){
        f.raw=base+(id==='ember-fold'?'ember-crest':id)+'.glb'
      }
      // The print kit includes the front STL and the other seven parts.
      f.stl=f.kit
    }
  }
  const init=params.get('case')==='ember-crest'?'ember-fold':params.get('case')||'ember-fold'
  const baseFold=D.roles.find(r=>r.id==='ember-fold')
  const highFold={...D.crest,id:'ember-fold',title:baseFold.title,edition:'crest'}
  const keep=D.crest.decision.upper_check
  let edition=params.get('edition')==='base'?'base':'crest'
  const version=r=>r.id==='ember-fold'&&edition==='crest'?highFold:r
  const identity=r=>r.edition?D.crest.id:r.id
  const note=r=>r.edition?['三瓣酥','建议首试 · 保留牛角与酥皮层次','烤霞把酥皮烤成三瓣，留着最大的一瓣等你收工。调整角根接缝后，牛角轮廓更接近原模，围兜的小口袋仍比画稿浅。']:notes[r.id]
  let S={role:D.roles.find(x=>x.id===init)||D.roles[0],stage:'clay-intent45',sheet:'final',camera:'holdout',model:'final',view:'clay',list:'all',attempt:'halo-b'}
  function tabs(id,labels,active,go){
    fill(id,Object.entries(labels).map(([key,label])=>`<button type="button" data-key="${key}" aria-pressed="${key===active}">${label}</button>`).join(''))
    for(const b of $(id).querySelectorAll('button'))b.addEventListener('click',()=>{
      for(const child of $(id).querySelectorAll('button'))child.setAttribute('aria-pressed',String(child===b))
      go(b.dataset.key)
    })
  }
  function slide(){
    const value=Number($('slider').value)
    $('compare').style.setProperty('--pct',value+'%')
    $('slider').setAttribute('aria-valuetext','原意向 '+value+'%')
    document.querySelector('.before').style.opacity=value<18?'0':'1'
    $('flag').style.opacity=value>82?'0':'1'
  }
  function hero(){
    const r=S.role, info=note(r), u=r.detail
    $('editions').hidden=r.id!=='ember-fold'
    document.body.setAttribute('data-tone',r.id.split('-')[0])
    line('name',r.title);line('wish','「'+r.role.wish+'」');line('why',info[2])
    line('approval',info[1]);line('counter','STUDY　/　'+identity(r).toUpperCase())
    fill('mainMetrics',item(pct(r.final.holdout.oblique_iou),'意向与装配')+item(fmt(u.head)+' g','头部附加载荷')+item(fmt(u.wall,2)+' mm','最薄对壁采样'))
    $('goBlend').setAttribute('href',r.files.alt||r.files.blend)
    line('blendLabel',(r.files.alt||r.files.blend)===r.files.kit?'Blender 装配 · ZIP':'Blender 装配')
    asset('first',null,r.media.intent,'右前意向')
    asset('second',null,S.stage==='intent45'&&r.media.enhanced||r.media[S.stage],stageNames[S.stage])
    line('flag',stageNames[S.stage]);slide()
  }
  function draw(){
    const r=S.role,g=r.guard,m=r.media,d=D.cases.find(x=>x.id===r.id)
    const path={first:'../15/S17-window-45.png',intent:m.intent,frame:'guide/S17-four.png',sheet:d.sheet,final:d.candidate}[S.sheet]
    asset('art','artOpen',path,sheets[S.sheet])
    line('artNote',{first:'唯一的意向底图。真实 S17 相机，右前 45°，仰角 0°。',intent:'先核对深色空窗、额前造型和头身缝。',frame:'四个方向直接投影，背面保留整面供重绘。',sheet:'图像模型输出的原始白底四格。',final:'同一套头身比例校准后再量一次。点开查看整图。'}[S.sheet])
    line('artId','已核对　/　'+r.id.toUpperCase())
    line('artTitle','给'+(g.target[0]?.name||'前爪和可颂')+'留出体积')
    const seat=d.seats
    const label=d.phase==='reserve'?'本轮固定座检查':'按新规则复查旧稿'
    fill('seatNote',`${link(seat.full,label)}　${seat.passed?'已通过':'会退回'} · 24 处正背投影最少余量 ${fmt(seat.margin,2)} mm。${seat.passed?'须另查三维深度。':'旧记录按当时规则保留。'}`)
    const a=g.probes
    fill('guards',measure([
      ['空窗宽 × 高',g.screen.map(n=>fmt(n,2)).join(' × ')+' mm'],
      ['窗心偏差',fmt(g.center,2)+' mm'],
      ['两侧斜面',g.angles.map(n=>fmt(n)+'°').join(' ／ ')],
      ['前后  ·  左右轮廓',[g.opposed.front_back,g.opposed.left_right].map(n=>pct(n)).join(' ／ ')],
      ['内核最低投影覆盖',fmt(g.core)+'%'],
      ['双麦保护区覆盖',fmt(Math.min(...a.flatMap(x=>x.bore_pct)),1)+'%'],
      ['滑动区域缺失',Math.max(...a.map(x=>x.swipe_lost_px))+' px']]))
    const side=d.roll.profiles
    line('guardNote',`左右两侧衣身深度中位数约 ${fmt(side.right.depth)} 和 ${fmt(side.left.depth)} mm。${d.roll.tip||'表情留给真机。画稿里两处麦位都不额外画孔。'}`)
    fill('exportViews',Object.entries(m.angles).map(([k,path])=>`<a target="_blank" href="${path}"><img loading="lazy" src="${path}" alt="">${cams[k]}</a>`).join(''))
  }
  function svg(row){
    const layer=(lines,ink)=>`<g fill="${ink}" stroke="${ink}" stroke-width="4.5" fill-opacity=".095" stroke-linejoin="round">${lines.map(poly=>`<polygon points="${poly.map(pt=>pt.map(i=>fmt(i*1000,2)).join(',')).join(' ')}"/>`).join('')}</g>`
    return `<svg role="img" aria-label="双轮廓比较" viewBox="0 0 1000 1000">${layer(row.source_lines,'#137b70')}${layer(row.model_lines,'#bb612a')}</svg>`
  }
  function project(){
    const r=S.role,v=r[S.model],m=r.media,k=S.camera,diag=k==='holdout',raw=S.model==='raw'
    const row=diag?v.holdout:v.orthos[k]
    const ref=diag?m.intent:m.angles[k]
    const mesh=diag?(raw?m.raw:m['clay-intent45']):raw?m.rawAngles[k]:m[{front:'clay-front',left:'clay-side',back:'clay-back',right:'mirror'}[k]]
    asset('viewRef','viewRefA',ref,cams[k]+'参考')
    asset('viewMesh','viewMeshA',mesh,cams[k]+(raw?'混元原模':'装配模型'))
    line('refLabel',diag?'留作复核的意向图':'送入混元的'+cams[k]+'图')
    line('meshLabel',raw?'实际混元原模':(k==='right'?'装配 · 涂装预演':'装配 · 单色几何'))
    line('geometry',cams[k]);fill('overlay',svg(row))
    fill('scores',item(pct(diag?row.oblique_iou:row.iou),'当前方向')+item(pct(row.head),'头部重合')+item(pct(row.body),'衣身重合')+item(pct(v.mean),'四面平均'))
    line('scoreNote',`轮廓重合度为投影交并比。${diag?'右前角使用同一组相机参数。':'正交渲染仅作观察。叠线与得分采用统一毫米坐标。'}当前四面最大外沿 P95 为 ${fmt(v.max_p95_mm,2)} mm。${raw?'原模的屏幕平面拟合为 '+fmt(v.optical.tilt_fit_deg)+'°。':'接口和双麦按原内核重新开出。'}${raw&&v.advice.length?'原模有少量异常边，仅用于制壳输入。':''}`)
    fill('localScores',meters(r.decision.variants,r.decision.selected))
    if(r.edition)$('localScores').insertAdjacentHTML('beforeend',`<p>两版胸前相同。头顶两侧在 1 mm 内保留原模深度的比例从 ${pct(keep.before.combined.within_one)} 提升至 ${pct(keep.after.combined.within_one)}。${link(r.files.replay,'同稿验证')}</p>`)
    $('decision').setAttribute('href',r.files.choice)
  }
  function assembly(){
    const r=S.role,d=r.detail,v=S.view,ports=d.ports
    asset('assembly','assemblyLink',v==='hero'&&r.media.enhancedHero||r.media[v],views[v]);line('assemblyNote',viewNotes[v])
    fill('mechanics',measure([
      ['整套外形',d.dims.map(n=>fmt(n)).join(' × ')+' mm'],
      ['原内核组件',d.dials+' 件已核对坐标'],
      ['两壳轴向间距',fmt(d.seam,2)+' mm'],
      ['转动包络竖向间距下界',fmt(d.motion,2)+' mm'],
      ['两侧麦位通道间隙',fmt(ports.mic_0.gap_mm,2)+' ／ '+fmt(ports.mic_1.gap_mm,2)+' mm'],
      ['扬声器  ·  USB 与卡槽间隙',fmt(ports.speaker_full.gap_mm,2)+' ／ '+fmt(ports.USB_SD_extended.gap_mm,2)+' mm'],
      ['底座连接区间隙',fmt(ports.base.gap_mm,2)+' mm']]))
    line('actual','头身以竖轴整圈包络检查。衣身前片内侧有两处识别磁铁盲孔，正面连续。侧边螺钉和原内核接口保持原位。')
    if(d.repair)fill('actual',$('actual').textContent+`<br>已做局部补强。最小对壁采样由 ${fmt(d.repair.old,2)} mm 变为 ${fmt(d.wall,2)} mm。 ${link(d.repair.history,'补强前')}　${link(d.repair.record,'补强记录')}`)
    for(const key of ['report','access','geo'])$(key).setAttribute('href',r.files[{report:'checks',access:'sight',geo:'raw'}[key]])
  }
  function samples(){
    fill('samples',D.roles.map(version).map(r=>{
      const m=r.detail,actual=r.decision.variants[r.decision.selected].metrics
      return `<button type="button" data-key="${r.id}" aria-pressed="false" aria-label="选择 ${clean(r.title)} ${r.id}">
        <span class="code">${identity(r).toUpperCase()}</span>
        <img loading="lazy" src="${r.media.clay}" alt="${clean(r.title)} 的单色装配">
        <strong>${note(r)[0]}<i></i></strong>
        <span class="caption">${note(r)[1]}</span>
        <div class="measure">${measure([
          ['装配 45°',pct(actual.oblique)],['装配四面',pct(actual.ortho)],['头侧 ≤ 1 mm',pct(m.relief.comparison.side.within_one)],['胸前 ≤ 1 mm',pct(actual.body)],
          ['最薄采样',fmt(m.wall,2)+' mm'],['头部新增',fmt(m.head)+' g'],
          ['三盘含支撑',fmt(m.print,2)+' g'],['用时',Math.floor(Math.round(m.seconds/60)/60)+'h '+Math.round(m.seconds/60)%60+'m']
        ])}</div></button>`
    }).join(''))
    for(const b of $('samples').querySelectorAll('button'))b.addEventListener('click',()=>{
      $('chooser').querySelector('[data-key="'+b.dataset.key+'"]').click()
    })
  }
  function release(){
    const r=S.role,d=r.detail
    for(const b of $('samples').querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.key===r.id))
    const a=r.role
    line('character',r.title+'　·　愿望与角色档案')
    line('story',a.story);line('quote','「'+a.phrase+'」')
    fill('traits',[['性格',a.personality],['声音',a.voice],['表情',a.expression]].map(([k,v])=>`<p><b>${k}</b>${clean(v)}</p>`).join(''))
    line('personaNote',a.life+'。'+a.profile_status+'。')
    $('identity').setAttribute('href',r.files.set)
    line('setID','A1 MINI　/　'+identity(r).toUpperCase())
    line('packageTitle',r.title+(r.edition?' · 角纹版':' · 数字试制'))
    fill('filament',item(fmt(d.print,2)+' g','主件耗材')+item(time(d.seconds),'三盘预计用时'))
    $('download').setAttribute('href',r.files.kit);$('download').setAttribute('download',r.files.kit.split('/').pop())
    $('coupon').setAttribute('href',D.coupon.link)
    line('kitNote','试片另需 '+fmt(D.coupon.g,2)+' g · 约 '+Math.round(D.coupon.seconds/60)+' 分钟')
    fill('plates',d.plates.map((p,i)=>`<div class="plate"><span>0${i+1}　${['头套前片','头套后片','衣身与定位销'][i]}</span><b>${fmt(p.g,2)} g　·　${Math.round(p.seconds/60)} 分钟</b></div>`).join(''))
    line('kitWarning','包含 3 个主件 3MF、1 个配合试片工程、8 个 STL、装配图、Blender 工程和整套身份档案。未向打印机发送任务。')
    if(r.id==='ember-fold')line('kitWarning',$('kitWarning').textContent+' 三瓣酥两种工艺共用衣身和磁铁位。请选择其中一版登记，磁场无法区分头套。')
    if(r.files.alt)fill('kitWarning',$('kitWarning').textContent+' 包内保留首版涂装。另附 '+link(r.files.alt,'三色涂装工程')+'，把可颂和身体分开，打印件相同。')
  }
  function change(id){
    S.role=version(D.roles.find(x=>x.id===id))
    hero();draw();project();assembly();release()
  }
  function attempt(code){
    S.attempt=code
    const c=D.cases.find(x=>x.id===code),r=D.records.find(x=>x.id===code&&x.arm==='four')
    const why=c.accepted?`<p>四面预检通过。按侧面估算，衣身深度约 ${fmt(c.roll.profiles.left.depth)} 和 ${fmt(c.roll.profiles.right.depth)} mm。右前宽度估算相差 ${fmt(c.estimate.width_pct)}%。这项近似值仅供排查。${clean(c.roll.tip)}</p>`:`<ul>${c.errors.map(e=>'<li>'+clean(e)+'</li>').join('')}</ul>`
    const extra=r?`<p>混元原模　·　四向 ${pct(r.mean)}　/　右前 ${pct(r.oblique)}<br>${clean(r.reason)}</p>`:''
    fill('caseDetail',`<a class="zoom" href="${c.sheet}" target="_blank"><img src="${c.sheet}" alt="${code} 原稿"></a>
     <div><div class="eyebrow">${code.toUpperCase()}　/　${c.sha.slice(0,12)}</div>
     <h3>${c.accepted?(r?r.stage:'二维通过'):'二维退回'}</h3>${why}${extra}
     ${c.seats?`<p>${link(c.seats.full,c.phase==='reserve'?'固定座检查':'按新规则复查')}　${c.seats.passed?'通过':'这次会退回'} · 最少余量 ${fmt(c.seats.margin,2)} mm</p>`:''}
     <div class="refs">${link(c.brief,'实际提示')+link(c.raw,'原始检查')+c.refs.map((ref,i)=>link(ref,'输入 '+(i+1))).join('')+(c.guide?link(c.guide,'反馈底图'):'')+(c.candidate?link(c.candidate,'校准四面'):'')}</div></div>`)
  }
  function list(key){
    S.list=key
    const rows=D.cases.filter(c=>key==='all'||key===c.role||key==='rejected'&&!c.accepted)
    if(!rows.some(c=>c.id===S.attempt))S.attempt=rows[0].id
    tabs('attempts',Object.fromEntries(rows.map(c=>[c.id,(c.accepted?'✓ ':'↺ ')+c.id])),S.attempt,attempt)
    for(const b of $('attempts').querySelectorAll('button'))if(D.cases.find(c=>c.id===b.dataset.key).accepted)b.classList.add('pass')
    attempt(S.attempt)
  }
  function lesson(key){
    $('lessonBody').classList.toggle('crown',key==='crown')
    const r=id=>D.roles.find(a=>a.id==='ember-'+id)
    const H=r('halo'),R=r('roll'),F=r('fold')
    const m=role=>role.detail.relief.comparison.side
    const pic=(row,title)=>[row.media['clay-intent45'],title]
    const examples={
      crown:{
        title:'角根放大看，制壳时少盖住一点',
        copy:`保留接缝中心和固定件，缩短两侧高处的过渡。牛角区域的深度误差中位数从 ${fmt(keep.before.combined.median_mm,2)} 降至 ${fmt(keep.after.combined.median_mm,2)} mm，头部减轻 ${fmt(F.detail.head-D.crest.detail.head)} g。右前轮廓从 ${pct(F.final.holdout.oblique_iou)} 略降到 ${pct(D.crest.final.holdout.oblique_iou)}。`,
        pictures:[[F.media.rawAngles.front,'原模'],[F.media['clay-front'],'原接缝'],[D.crest.media['clay-front'],'角纹版']],
        links:[[D.crest.files.replay,'同稿验证'],[D.crest.files.choice,'三种工艺'],[D.crest.files.blend,'装配工程']]},
      face:{
        title:'先只看空窗和转缝',copy:'原机投影锁定 45° 角度和窗沿。首张图的深色区域出现了颜色断点，不能直接进入四面绘制。下一张先通过空窗、侧边麦位和转缝检查，再统一填色。实体装配图里仍会看到真机的孔。',
        pictures:[['../15/S17-window-45.png','原机投影'],['volume/calf-a/raw.png','退回 · 窗内有杂色'],['volume/calf-b/intent.png','通过 · 一体空窗']],
        links:[['volume/calf-a/report.json','首次检查'],['volume/calf-b/raw.png','第二次原稿'],['volume/calf-b/request.json','实际重绘要求']]},
      body:{
        title:'两边一样窄，镜像也会通过',copy:'这张稿的前后轮廓重合 95.4%，左右重合 98.3%。用四种圆润截面估算 45° 的衣身宽度，都比意向窄 13.7% 至 27.4%。加宽校正参考再重绘，估计偏差收至 −12.0% 至 +4.7%。',
        pictures:[['volume/plate-b/raw.png','退回 · 衣身偏窄'],['volume/plate-b/underlay.png','仅作重绘参考'],['volume/plate-e/raw.png','黄油卷 · 衣身加宽']],
        links:[['volume/plate-b/strict.json','体量检查'],['volume/plate-e/report.json','重绘后回测']]},
      ears:{
        title:'让耳朵长在固定件外面',copy:`黄油卷在背面离桌 59 mm 的位置，轮廓比固定座和壁厚少约 6.4 mm。只调整耳根和腮部，再重绘四面。厚耳卷最少留出 1.05 mm。两侧头部深度变化在 1 mm 内的比例，从 ${pct(m(H).within_one)} 升至 ${pct(m(R).within_one)}，头部增加 ${fmt(R.detail.head-H.detail.head)} g。`,
        pictures:[pic(H,'黄油卷 · 原装配'),['reserve/basis/underlay.png','耳侧加宽参考'],pic(R,'厚耳卷 · 新装配')],
        links:[['reserve/basis/previous.json','固定座复查'],[H.files.local,'修改前深度'],[R.files.local,'修改后深度']]},
      bread:{
        title:'把酥皮画成三瓣，有两条真凹槽',copy:'厚耳卷怀里的装饰线在原模里变浅。重绘时让中央一瓣高于两侧，侧面也画出起伏。用 5 mm 跨距复测，左右凹槽的局部落差中位数为 0.41 和 1.29 mm。这个检查只适用于前胸居中的三瓣造型。',
        pictures:[[R.media['clay-front'],'厚耳卷 · 原装配'],[F.media.angles.front,'三瓣酥 · 重画正面'],[F.media['clay-front'],'三瓣酥 · 新装配']],
        links:[[R.files.local,'旧稿剖面'],[F.files.local,'新稿剖面'],['reserve/seat-c/request.json','交给图像模型的要求']]}
    }
    const row=examples[key]
    fill('lessonBody',`<div><h3>${row.title}</h3><p>${row.copy}</p><div class="refs">${row.links.map(x=>link(...x)).join('')}</div></div>
      <div class="lessonpics">${row.pictures.map(([src,text])=>`<a href="${src}" target="_blank" rel="noopener"><div class="detailLens"><img loading="lazy" src="${src}" alt="${text}"></div><span>${text}</span></a>`).join('')}</div>`)
  }
  function history(){
    const bad=D.records.find(x=>x.id==='dew-k')
    const pair=D.records.filter(x=>x.id==='dew-i')
    line('failedNote',`搭便车 K 稿四面平均 ${pct(bad.mean)}，右前只有 ${pct(bad.oblique)}，未进入制壳。同一 I 稿用单张正面生成时，右前重合 ${pct(pair.find(x=>x.arm==='one').oblique)}，四面共同生成达到 ${pct(pair.find(x=>x.arm==='four').oblique)}。`)
    fill('badRecord',[['dew-i','one','I · 单张'],['dew-i','four','I · 四面'],['dew-k','four','K · 四面']].map(([id,arm,label])=>{
      const t=D.records.find(x=>x.id===id&&x.arm===arm)
      return `<a href="${t.photo}" target="_blank"><img src="${t.photo}" alt="${label}" loading="lazy">${label}　${pct(t.oblique)}</a>`
    }).join(''))
    line('routes',`${D.shots} 次本机混元生成，得到 ${D.records.length} 组可比原模。头身分开生成使用两次。单图和分体用于对照，成品使用整套四面输入。`)
    fill('auditLog',D.records.map(t=>`<tr><td>${t.id} · ${{'four':'整套四面','one':'单张正面','pair/four':'头身分开'}[t.arm]}</td><td>${pct(t.mean)}</td><td>${pct(t.oblique)}</td><td>${t.angle==null?'—':fmt(t.angle)+'°'}</td>
    <td><b class="${t.stage==='已试切'?'ship':'hold'}">${t.stage}</b><small>${clean(t.reason)}</small></td><td>${t.photo?link(t.photo,'看图'):''}　${link(t.audit,'记录')}</td></tr>`).join(''))
    fill('ribbon',[
      ['01','愿望','3 个角色方向','draw'],['02','四面复核',D.passed+' / '+D.cases.length+' 张通过','draw'],
      ['03','原模回投',D.records.length+' 组对照','project'],['04','工程验证',D.roles.length+' 套数字样件','machine'],
      ['05','整套试装','实机待验证','print']
    ].map(([n,h,t,k])=>`<a href="#${k}"><b>${n}</b><div>${h}<span>${t}</span></div></a>`).join(''))
  }
  const ranked=['ember-fold','ember-roll','ember-halo','ember-g','sprig-b','dew-n','dew-i','dew-b']
  D.roles.sort((a,b)=>ranked.indexOf(a.id)-ranked.indexOf(b.id))
  tabs('chooser',Object.fromEntries(D.roles.map(version).map(r=>[r.id,`<img src="${r.media.cover}" alt="">${notes[r.id][0]}`])),S.role.id,change)
  tabs('editions',{crest:'角纹版',base:'原接缝'},edition,k=>{
    edition=k
    const thumb=$('chooser').querySelector('[data-key="ember-fold"] img')
    thumb.setAttribute('src',version(baseFold).media.cover)
    samples();change('ember-fold')
  })
  tabs('stages',stageNames,S.stage,k=>{S.stage=k;hero()})
  tabs('drawOptions',sheets,S.sheet,k=>{S.sheet=k;draw()})
  tabs('cameras',cams,S.camera,k=>{S.camera=k;project()})
  tabs('models',{raw:'原模',final:'装配'},S.model,k=>{S.model=k;project()})
  tabs('assemblyTabs',views,S.view,k=>{S.view=k;assembly()})
  tabs('archiveTabs',{all:'全部',seats:'耳侧与三瓣',halo:'黄油卷',sprig:'初醒',ember:'出炉',dew:'搭便车',rejected:'二维退回'},S.list,list)
  tabs('lessonTabs',{face:'01　统一空窗',body:'02　衣身纵深',ears:'03　耳根余量',bread:'04　胸前凹槽',crown:'05　角根接缝'},'crown',lesson)
  lesson('crown')
  $('slider').addEventListener('input',slide)
  samples();change(S.role.id);list(S.list);history()
})(window.S17Review)
