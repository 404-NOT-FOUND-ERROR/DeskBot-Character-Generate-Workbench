'use strict'
;(()=>{
  const D=window.EMBER,$=s=>document.querySelector(s)
  let lang=new URLSearchParams(location.search).get('lang')
  try{lang=lang||localStorage.getItem('deskbot.language')}catch{}
  let en=lang==='en',style='portrait',angle='intent45',showOld=false,step=0
  const tx=(a,b)=>en?b:a
  const word=(tag,text,cls)=>{const node=document.createElement(tag);if(text!=null)node.textContent=text;if(cls)node.className=cls;return node}
  const compact=typeof window.emberFile==='function',bundled=compact||D.kit
  const asset=compact?window.emberFile:path=>path
  const release=name=>new URL(name,D.package_url).href
  const image=(url,alt)=>{const i=new Image();i.src=asset(url);i.alt=alt;return i}
  const pct=v=>(100*v).toFixed(2)+'%'
  const minutes=seconds=>{const min=Math.round(seconds/60);return (min>=60?Math.floor(min/60)+tx(' 小时 ',' h '):'')+(min%60)+tx(' 分',' min')}
  const address=(key)=>'media/'+key+'.png'
  const localized=Array.from(document.querySelectorAll('[data-en]'),n=>[n,n.textContent])
  const picture=(path,title)=>{
    $('#large').src=asset(path);$('#large').alt=title;$('#enlarge p').textContent=title
    $('#enlarge').showModal()
  }
  $('#close').onclick=()=>$('#enlarge').close()
  for(const btn of document.querySelectorAll('[data-picture]'))btn.onclick=()=>picture(address(btn.dataset.picture),btn.textContent.trim())
  $('#enlarge').onclick=e=>{if(e.target===$('#enlarge'))$('#enlarge').close()}
  const group=(target,rows,active,action)=>{
    const root=$(target);root.replaceChildren()
    for(const [id,cn,eng] of rows){
      const b=word('button',tx(cn,eng));b.type='button';b.dataset.id=id;b.setAttribute('aria-pressed',String(active===id))
      b.onclick=()=>{const back=document.activeElement===b;action(id);if(back)root.querySelector('[data-id="'+id+'"]')?.focus({preventScroll:true})}
      root.append(b)
    }
  }
  const metrics=(target,entries)=>{
    const r=$(target);r.replaceChildren()
    for(const [value,cn,eng] of entries){const n=word('div');n.append(word('b',value),word('small',tx(cn,eng)));r.append(n)}
  }
  function finish(){
    const rows=[
      ['portrait','亮屏','Awake','涂装和屏幕表情预演。可选单色或四色打印。','Paint and screen preview. Choose plain or four-color printing.'],
      ['angle','熄屏','Asleep','关闭表情，检查屏幕边框、麦克风和涂装分界。','Paint study with the display off. Check the bezel and microphones.'],
      ['matte','单色','Plain','单色外壳的装配渲染。实际层纹和支撑痕迹需看样件。','Single-color assembly render. A print will show layer lines and support marks.'],
      ['back','背面','Rear','预留扬声器、两处 USB 和卡槽。音量与插拔手感需要实测。','Access for the speaker, two USB ports and card slot. Check fit and audio on the device.']
    ]
    group('#finishes',rows,style,id=>{style=id;finish()})
    const row=rows.find(x=>x[0]===style)
    const desc=tx(row[3],row[4])
    $('#treatment').textContent=desc
    const file=address(style);$('#photo').src=asset(file);$('#photo').alt=desc
    $('#zoom').setAttribute('aria-label',tx('放大','Enlarge ')+tx(row[1],row[2]))
    $('#zoom').onclick=()=>picture(file,desc)
  }
  function study(){
    group('#angles',[['intent45','右前 45°','45°'],['front','正面','Front'],['left','右侧','Right side'],['back','背面','Rear'],['right','左侧','Left side']],angle,id=>{angle=id;study()})
    const d=angle==='intent45',file={front:'01-front',left:'02-right',back:'03-back',right:'04-left',intent45:'intent'}[angle]
    const items=[['inputs/web18-ember/'+file+'.png',tx(d?'斜侧意向':'输入画稿',d?'Original wish':'2D input'),tx(d?'单独保留的对照角度':'四图包内的原图',d?'Reference angle outside the input pack':'From the four-view pack')]]
    if(showOld){
      const src=(bundled||angle==='right'?'media/old-':'../17/media/ember-crest/')+(d?'four-45.png':'raw-'+angle+'.png')
      items.push([src,tx('上轮本地白模','Earlier local mesh'),tx('同一套四图','Same four inputs')])
    }
    items.push([address('raw-'+angle),tx('混元网页白模','Web export'),tx('隐藏贴图，保留原始表面','Original surface, textures off')])
    items.push([address('clay-'+angle),tx('单色试装','On the S17 core'),tx('重读四片打印网格','Reloaded from the four STLs')])
    const cards=$('#shots');cards.replaceChildren();cards.classList.toggle('four',showOld)
    for(const [src,title,sub] of items){
      const fig=word('figure'),btn=word('button'),cap=word('figcaption',title)
      btn.append(image(src,title));btn.onclick=()=>picture(src,title+' · '+sub)
      cap.append(word('small',sub));fig.append(btn,cap);cards.append(fig)
    }
    const value=q=>pct(d?q.intent:q.views[angle])
    $('#assessment').textContent=tx(
      (showOld?'同稿四面平均重合度从上轮的 '+pct(D.old.orthos)+' 提高到 '+pct(D.raw.orthos)+'。':'')+
      '当前角度与画稿的轮廓重合度，网页白模 '+value(D.raw)+'，试装 '+value(D.fit)+'。这个比例只衡量外轮廓，纹路要放大检查。',
      (showOld?'Mean overlap across the four inputs rose from '+pct(D.old.orthos)+' to '+pct(D.raw.orthos)+'. ':'')+
      'At this angle the web mesh overlaps the drawing by '+value(D.raw)+' and the assembly by '+value(D.fit)+'. The score measures outlines. Zoom in to inspect the relief.')
    $('#old').setAttribute('aria-pressed',String(showOld))
    $('#old').textContent=showOld?tx('收起旧模型','Hide local model'):tx('对比上轮本地模型','Compare the local model')
  }
  $('#old').onclick=()=>{showOld=!showOld;study()}
  const poses={
    split:{mode:'split',gap:100,yaw:0,spin:66,rise:18,scale:1},
    ready:{mode:'ready',gap:0,yaw:0,spin:28,rise:13,scale:1},
    back:{mode:'back',gap:0,yaw:0,spin:163,rise:9,scale:1},
    id:{mode:'id',gap:0,yaw:0,spin:180,rise:4,scale:1},
    port:{mode:'port',gap:0,yaw:0,spin:152,rise:17,scale:1},
    reverse:{mode:'reverse',gap:0,yaw:0,spin:152,rise:17,scale:1}
  }
  let viewer=null,loading=null,failed=false,pose='split',simple=false,ink=false,colorMode=false,port='port'
  const reverse=()=>pose==='reverse'||pose==='port'
  const portText=()=>port==='reverse'?
    tx('装反 180°，红色插头被挡住。拆开两片，按缺口重新对齐。','Reversed 180°. The red plug is blocked. Separate the panels and align the cutout.') :
    tx('缺口朝后。示例插头与外壳最近相距 '+D.seat.port.regular.straight_plug_gap_mm.toFixed(2)+' mm。','Cutout at the rear. Nearest clearance to the example plug is '+D.seat.port.regular.straight_plug_gap_mm.toFixed(2)+' mm.')
  function controls(){
    group('#poses',[['ready','合拢','Assemble'],['split','拆开','Open'],['back','后部','Rear'],['id','磁铁位','ID pockets']],pose,id=>{choose(id)})
    group('#direction',[['port','对准接口','Aligned'],['reverse','试试装反','Reverse 180°']],port,id=>{port=id;choose(id)})
    $('#portview').src=asset(address(port))
    $('#portview').alt=$('#portresult').textContent=portText()
    $('#portresult').classList.toggle('alert',port==='reverse')
    $('#lens').hidden=!viewer
    $('#fallback').alt=reverse()?portText():({id:tx('衣身前片内侧','Interior of front body'),ready:tx('合拢后的整套','Complete set'),back:tx('背面开口','Rear openings'),split:tx('分开头套和衣身的前后两片','Head and body panels separated around S17')})[pose]
    $('#surfaces').setAttribute('aria-label',tx('预览材质','Preview finish'))
    $('#guidepaint').setAttribute('aria-pressed',String(!simple&&!ink))
    $('#inks').setAttribute('aria-pressed',String(ink))
    $('#clay').setAttribute('aria-pressed',String(simple))
    $('#separate').disabled=$('#yaw').disabled=!!failed
    $('#clay').disabled=$('#guidepaint').disabled=$('#inks').disabled=!!failed
    $('#viewerhelp').textContent=reverse()?portText():failed?tx('当前浏览器显示静态视图。可用上方四个按钮切换。','This browser is showing a still. Use the four buttons to switch views.'):
      ink?tx('读取 3MF 每个三角面的耗材编号。放大可见锯齿边界。金属件和定位销用图例色标记。','Colors follow the 3MF facets. Zoom in to see stepped edges. The key marks pins and magnets separately.'):
      pose==='id'?tx('从内侧看衣身前片。两枚红色磁铁固定在盲孔里。','Inside the front body panel. The two red magnets sit in blind pockets.'):
      tx('拖动看各面，用 ＋ / − 缩放。拆装先回正，转头先合拢。','Drag to orbit. Use + / − to zoom. The head centers before release.')
    $('#badge').textContent=failed?tx('静态预览','Still image'):viewer?(ink?tx('四色工程 · 3MF','4-color 3MF'):simple?tx('单色外壳 · STL','Plain STL'):tx('手涂参考 · 3D','Paint guide · 3D')):tx('装配渲染','Assembly render')
    $('#launch').textContent=loading&&!viewer?tx('正在读取…','Loading…'):tx('打开三维模型','Load 3D model')
    $('#launch').hidden=!!viewer||failed
  }
  async function load(){
    if(failed)return
    if(!loading){
      loading=window.emberInspector($('#model'),D.kit).then(v=>{
        viewer=v;$('#fallback').hidden=true;$('#launch').hidden=true
      }).catch(()=>{failed=true;$('#model').hidden=true;$('#fallback').hidden=false})
      controls()
    }
    await loading;controls()
  }
  function output(){
    $('#spreadOut').value=$('#separate').value+'%'
    $('#yawOut').value=$('#yaw').value+'°'
  }
  async function choose(id,reset=false){
    if(reset){simple=false;ink=false;port='port'}
    pose=id
    const p=poses[id]
    $('#separate').value=p.gap;$('#yaw').value=p.yaw
    $('#fallback').src=asset(address({split:'split',back:'back',ready:simple?'matte':'angle',id:'interior',port:'port',reverse:'reverse'}[id]))
    output();controls();await load()
    if(id!==pose)return
    if(viewer)viewer.show({...p,plain:simple,ink})
    controls()
  }
  $('#launch').onclick=()=>choose(pose in poses?pose:'split')
  for(const b of document.querySelectorAll('a[href="#fit"]'))b.addEventListener('click',()=>{if(!viewer&&!loading)choose('split')})
  $('#closer').onclick=()=>viewer?.show({scale:viewer.state.scale*1.17})
  $('#farther').onclick=()=>viewer?.show({scale:viewer.state.scale/1.17})
  async function material(id){
    simple=id==='clay';ink=id==='inks'
    await load()
    if(viewer)viewer.show({plain:simple,ink})
    controls()
  }
  for(const id of ['guidepaint','clay','inks'])$('#'+id).onclick=()=>material(id)
  $('#inspect').onclick=()=>{simple=false;ink=true;choose('ready')}
  $('#reset').onclick=()=>choose('split',true)
  async function adjust(rotate){
    if(rotate)$('#separate').value=0
    else $('#yaw').value=0
    output()
    const first=pose==='id'||pose==='back'||reverse()||!viewer
    pose=Number($('#separate').value)>0?'split':'ready'
    await load()
    const view=first?{...poses[pose]}:{}
    if(viewer)viewer.show({...view,mode:pose,plain:simple,ink,gap:Number($('#separate').value),yaw:Number($('#yaw').value)})
    controls()
  }
  $('#separate').oninput=()=>adjust(false)
  $('#yaw').oninput=()=>adjust(true)
  function print(){
    group('#formats',[['single','单色 · 三盘','Plain · 3 plates'],['color','四色 · 合盘','4 colors · 1 plate']],colorMode?'color':'single',id=>{colorMode=id==='color';print()})
    $('#formats').setAttribute('aria-label',tx('打印方案','Print format'))
    const quote=colorMode?D.color:D
    const total=quote.grams.toFixed(2)+' g　·　'+minutes(quote.seconds)
    $('#cost').textContent=total
    $('#guide').textContent=tx('三盘主件的切片估算，另计试片。试片上确认尺寸后，再准备整套。','Estimated for the three main plates. The fit coupon is extra. Check the fit before starting the full set.')
    $('#trystrip').hidden=D.kit
    $('#trystrip').href=compact?asset('trial/00-calibration.3mf'):release('00-calibration.3mf')
    $('#kitlink').href=D.kit?'trial/00-calibration.3mf':D.package_url
    $('#kitlink').textContent=D.kit?tx('取用试片 3MF ↓','Get fit coupon ↓'):tx('下载完整试制包 ↓','Get the trial kit ↓')
    $('#kitnote').textContent=D.kit?tx('解压后打开各盘工程。备用 STL 在 stl 文件夹。','Open the projects after extraction. The stl folder holds alternative files.'):tx('解压后打开 index.html，逐盘取用工程和装配文件。','Extract the ZIP, then open index.html to access the print and assembly files.')
    const C=D.color
    $('#plates').hidden=colorMode;$('#tray').hidden=!colorMode
    $('#getcolor').hidden=!colorMode
    $('#getcolor').href=D.kit?'optional/'+C.project:C.url
    if(colorMode){
      $('#guide').textContent=tx('适合已配备自动换色设备的 A1 mini。含支撑、换色和清料塔用料。配合试片另计。','For an A1 mini with automatic filament switching. Includes supports, purging and the prime tower. Test the separate coupon first.')
      $('#kitnote').textContent=tx('四色版已放入完整包的 optional 文件夹。试片通过后再打这盘，跳过单色三盘。','The optional folder includes this plate. After the fit test, print this or the three plain plates.')
    }
    $('#swatches').replaceChildren()
    const colors=[['杏橙','Apricot'],['奶油','Cream'],['烤橙','Ember'],['焦糖','Caramel']]
    C.swatches.forEach((color,i)=>{
      const slot=word('span',(i+1)+' · '+tx(...colors[i])),chip=word('i')
      chip.style.background=color;slot.title=color;slot.prepend(chip);$('#swatches').append(slot)
    })
    $('#explain').textContent=tx('按顺序匹配近似色。试切估算换色 '+C.switches+' 次。保持零件方向和清料塔位置，重新切片核对余量。','Match approximate spool colors in order. The slice uses '+C.switches+' changes. Keep part orientation and tower position, then check the new slice.')
    $('#plates').replaceChildren()
    const titles=[['配合试片','Fit coupon'],['头套前片','Head · Front'],['头套后片','Head · Rear'],['衣身两片与四枚销','Body halves and four pins']]
    for(const [i,meta] of [{name:'00-calibration.3mf',...D.coupon},...D.parts].entries()){
      const p=word(D.kit?'a':'div',null,'plate')
      if(D.kit){p.href=(i?'plates/':'trial/')+meta.name;p.download=meta.name}
      const title=word('span'),clock=word('output',meta.grams.toFixed(2)+' g')
      title.append(word('b',tx(...titles[i])),word('small',meta.name+(D.kit?' ↓':'')))
      clock.append(word('small',minutes(meta.seconds)))
      p.append(word('i',['00','1A','1B','02'][i]),title,clock)
      $('#plates').append(p)
    }
    const tasks=[
      ['试片、磁铁和定位销已干配','Test-fit both magnet and pin sizes'],
      ['闭合磁铁按编号异极配对，识别磁铁已固定','Check opposite poles and secure both ID magnets'],
      ['销只固定在后片，前片可以取下','Bond pins only to rear panels and check release'],
      ['后片缺口对准底座 USB 和开关','Line up the cutout with the lower USB and switch'],
      ['头部自由转动，已检查电机余量','Check free rotation and motor load'],
      ['麦克风、扬声器和触屏已实测','Test both microphones, audio and swipe'],
      ['线缆、USB 和卡槽可用','Check cables, USB and card access'],
      ['完成三次独立复装采样与确认','Record three independent fits and confirm']
    ]
    $('#checklist').replaceChildren()
    for(const [i,task] of tasks.entries()){ // Local checks follow the same outfit across print formats.
      const lab=word('label'),box=word('input')
      box.type='checkbox'
      const key='deskbot.trial.v2.'+D.id+'.'+i
      try{box.checked=localStorage.getItem(key)==='1'}catch{}
      box.onchange=()=>{try{localStorage.setItem(key,box.checked?'1':'0')}catch{$('#checklist + p').textContent=tx('当前浏览器仅在本次打开时保留勾选。','This browser keeps these selections for the current session only.')}}
      lab.append(box,word('span',tx(...task)));$('#checklist').append(lab)
    }
    for(const a of document.querySelectorAll('[data-kit]')){
      a.href=D.kit?a.dataset.kit:release('Ember-S17.blend')
    }
    $('#lab').hidden=bundled
    if(bundled)$('#lab').removeAttribute('href')
    else $('#lab').href='compare.html?lang='+(en?'en':'zh')
  }
  const sessionKey='s17.rehearse.'+D.id
  let line='',retry=false
  try{
    const saved=JSON.parse(sessionStorage.getItem(sessionKey))
    if(saved&&typeof saved.text==='string'&&Number.isInteger(saved.step)&&saved.step>=0&&saved.step<=5){
      step=saved.step;line=saved.text.slice(0,100)
    }
  }catch{}
  $('#notebook').onsubmit=e=>{
    e.preventDefault()
    const value=$('#line').value.trim()
    if(step!==2||!value)return $('#line').focus()
    line=value;$('#line').value='';memory()
  }
  $('#erase').onclick=()=>{line='';$('#line').value='';memory()}
  function memory(){
    try{sessionStorage.setItem(sessionKey,JSON.stringify({step,text:line}))}catch{}
    const frames=[
      ['还没穿上','Bare core','先在安静、稳定的状态记住设备自己的磁场。','Start with a stationary baseline from the uncovered device.','模拟穿上烤霞','Try Ember'],
      ['发现一件新衣裳','A new outfit','读数稳定，和已有记录有足够的区别。确认头套和衣身是同一套。','The reading is stable and distinct. Check that the head matches the body.','确认整套并模拟三次复装','Confirm and replay three fits'],
      ['烤霞已收藏','Ember saved','「快，趁热抱一下。」留句话，再把整套换成值夜班的眠梭。','“Quick, give it a hug while it’s warm.” Leave a note for Sprig on the night shift.','换上眠梭','Try Sprig'],
      ['换上眠梭','Wearing Sprig','眠梭提着一盏小灯来交班，翻到了烤霞的那一页。','Sprig arrives with a lantern and opens the journal to Ember’s page.','再穿上烤霞','Bring Ember back'],
      ['认出衣身，等待配对','Body recognized','先确认这是配套的烤霞头套，确认前保留原角色。','Check that this is Ember’s matching head. Sprig stays active until you confirm.','确认头套','Confirm the head'],
      ['又见面了','Welcome back','烤霞眯起眼睛。「还热着呢，给你留的。」同一份经历，熟悉的语气。','Ember smiles. “Still warm. I saved it for you.” The day continues in the same journal.','再演练一次','Replay']
    ]
    const r=retry?(step===1?
      ['还在晃动','Still moving','先不登记。等电机停下，保持原来的姿态，再读一次。','Enrollment paused. Let the motor settle and keep the same pose for another reading.','等它停稳','Read again']:
      ['头套还没换好','Head mismatch','目前还是眠梭。装上烤霞的头套后再确认。','Sprig stays active. Fit Ember’s head before confirming.','重新核对','Check again']):frames[step]
    $('#moment').textContent=en?r[1]:r[0];$('#what').textContent=en?r[3]:r[2];$('#next').textContent=en?r[5]:r[4]
    $('#again').hidden=step===0||step===5
    $('#exception').hidden=retry||![1,4].includes(step)
    $('#exception').textContent=step===1?tx('读数在晃动','Try a moving sample'):tx('头套不匹配','Wrong head')
    $('#diary').hidden=step<2||(!line&&step!==2)
    $('#notebook').hidden=!!line||step!==2
    $('#line').placeholder=tx('明早的第一只，留给我们。','Save the first one for us tomorrow.')
    $('#letter').textContent=line
    $('#entry').hidden=!line
    $('.life img').src=asset(address(['split','matte','portrait','rest','angle','goodnight'][step]))
    if(step===3)$('.life img').src=asset(bundled?'media/sprig.png':'../17/media/sprig-b/intent45.png')
    $('.life img').alt=tx(r[0],r[1])
  }
  $('#exception').onclick=()=>{retry=true;memory()}
  $('#next').onclick=()=>{if(!retry)step=(step+1)%6;retry=false;memory()}
  $('#again').onclick=()=>{step=0;retry=false;memory()}
  function render(){
    for(const [n,orig] of localized)n.textContent=en?n.dataset.en:orig
    document.documentElement.lang=en?'en':'zh-CN'
    $('#fit .links a').href=asset(en?'media/map-en.svg':'media/map.svg')
    $('#finishes').setAttribute('aria-label',tx('预览状态','View the finish'))
    $('#angles').setAttribute('aria-label',tx('观察角度','Camera angle'))
    $('#model').setAttribute('aria-label',tx('方向键旋转，加减键缩放','Arrow keys to rotate, plus and minus for zoom'))
    $('#poses').setAttribute('aria-label',tx('装配视角','Assembly views'))
    $('#closer').setAttribute('aria-label',tx('放大模型','Zoom in'))
    $('#farther').setAttribute('aria-label',tx('缩小模型','Zoom out'))
    $('#close').setAttribute('aria-label',tx('关闭大图','Close photo'))
    $('#real').href='https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/blob/main/docs/QUICKSTART'+(en?'':'.zh-CN')+'.md'
    document.title=tx('烤霞的第一只可颂','Ember’s first croissant')+' · DeskBot S17'
    $('#lang').textContent=en?'简体中文':'English';$('#lang').lang=en?'zh-CN':'en'
    metrics('#numbers',[[tx('4 片 + 4 销','4 + 4'),'磁吸外壳与定位销','Shell pieces + pins'],[D.size[2].toFixed(1)+' mm','外壳包围盒高度','Shell height'],[D.grams.toFixed(2)+' g','三盘用料估算','Est. filament'],[minutes(D.seconds),'A1 mini 试切估时','A1 mini estimate']])
    metrics('#fitNotes',[[D.components+' / '+D.components,'原内核部件对位一致','Core components aligned'],[D.wall.toFixed(2)+' mm','最小对壁采样','Smallest wall sample'],[D.motion.shell_to_shell_vertical_mm.toFixed(2)+' mm','头套与衣身的垂直间距','Shell-to-shell vertical gap'],['+'+D.head.toFixed(2)+' g','头部新增质量估算','Est. extra head mass']])
    $('#set').textContent=D.id
    $('#fitinfo').textContent=tx('滑杆演示 ±50° 转头。模拟吸合、下沉及衣身上移 '+D.seat.rise.toFixed(2)+' mm 时，整圈垂直余量下界为 '+D.seat.lower.toFixed(2)+' mm。另将衣身上抬 1 mm，距头部内核仅余 '+D.seat.probe.body_vs_head_vertical_mm.toFixed(2)+' mm。搬动时托住内核，试装后确认转角和负载。',
      'The slider shows ±50°. A full sweep with closure, settling and '+D.seat.rise.toFixed(2)+' mm of body lift leaves at least '+D.seat.lower.toFixed(2)+' mm vertically. At 1 mm of lift the body sits just '+D.seat.probe.body_vs_head_vertical_mm.toFixed(2)+' mm below the head core. Support the core when moving it. Check travel and load on the device.')
    finish();study();controls();print();memory()
  }
  $('#lang').onclick=()=>{
    en=!en
    const value=en?'en':'zh'
    try{localStorage.setItem('deskbot.language',value)}catch{}
    try{const u=new URL(location.href);u.searchParams.set('lang',value);history.replaceState(null,'',u)}catch{}
    render()
  }
  render()
})()
