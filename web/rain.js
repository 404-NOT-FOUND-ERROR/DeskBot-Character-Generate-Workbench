(() => {
"use strict"
const by=id=>document.getElementById(id)
const trial="../runs/rain-01-fit/", shell=trial+"four/shell/", job="../jobs/rain-01/"
function group(id,fn) {
 const host=by(id)
 host.addEventListener("click",e=>{
  const el=e.target.closest("button[data-v]")
  if (!el || !host.contains(el))return
  mark(id,el.dataset.v)
  fn(el.dataset.v)
 })
}
function mark(id,key){
 by(id).querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.v===key)))
}
function show(link,id,path,alt) {
 by(link).href=path
 const img=by(id)
 img.alt=alt
 img.src=path
}
const stages={
 art:["D 稿","单色装配","看叶檐的厚度、短手和腹部水波。黑色圆屏与双麦位置由内核确定。眼斑和腮红的边界要靠涂装来表达。"],
 views:["单图混元","四图混元","同样的模型、尺度基准和推理参数。两次均为本机真实推理，未挖内腔。侧视更容易看到身形差异。"],
 make:["四图混元","单色装配","程序把实心的模拟屏面切开，换回 S17 本体，建立内腔和分缝。背面能看到重新让出的功能窗口。"],
 color:["单色装配","自动涂装","左右采用同一批 STL。绿色、黄色和眼斑仅存在于预览材质。实际单色打印保留造型，配色需另做。"],
 touch:["初次投色","修正投色","原四色聚类将深色眼斑当成阴影。增加封闭高光检测和可见深度检查后，眼斑、腮红与下巴分开处理。只更改表面颜色。"]
}
let view="front",mode="art"
const angleNames={hero:"斜视",front:"正面",left:"朝右侧视",back:"背面",right:"朝左侧视"}
function compare() {
 const img=view+".png",ref=view==="hero"?job+"concept.png":job+"precheck/views/"+img
 const clay=shell+(view==="hero"?"clay.png":"clay-"+img)
 const pair={art:[ref,clay],views:[trial+"one/"+img,trial+"four/"+img],make:[trial+"four/"+img,clay],color:[clay,shell+img],touch:[trial+"four/first-coat/"+img,shell+img]}[mode]
 let [a,b,note]=stages[mode]
 if(mode==="art" && view==="hero"){
  a="概念图"
  note="最早的概念图与实物网格的斜角不同。回到正面与两侧可以对照最终四视图。"
 } else if(mode==="art" && view==="back"){
  note="背部开孔按 S17 实际位置和插拔空间重新生成。画稿中缺失或简化的细节由工程步骤补回。"
 } else if(mode==="art" && (view==="left"||view==="right")) {
  note="叶檐向前，后脑留出出声空间。此角度的剪影重合度为 "+(view==="left"?"90.57%":"86.44%")+"。关注侧面头身的前后关系。"
 }
 ;[a,b].forEach((tag,j)=>{
   const k=j?"R":"L",label=tag+" · "+angleNames[view]
   by("name"+k).textContent=label
   show("link"+k,"pic"+k,pair[j],label)
 })
 by("compareNote").textContent=note
 mark("angle",view)
 mark("mode",mode)
}
group("mode",v=>{
 mode=v
 if(mode==="views" && !["left","right"].includes(view))view="left"
 if(["touch","color"].includes(mode))view="hero"
 if(mode==="art" && view==="hero")view="front"
 if(mode==="make")view="back"
 compare()
})
group("angle",v=>{view=v;compare()})
const rounds={
 idea:["concept.png","概念稿","形象先从它的愿望出发。叶檐、蹲坐姿势、掌心和水波给出角色特征。概念图本身不作为试装依据。"],
 a:["round-A/sheet.png","A 稿","两侧互相镜像得分很高，却都朝向错误。屏幕投影只有 44.47 mm。尺寸检查当场拦下，后来补做的朝向复核也报错。"],
 b:["round-B/sheet.png","B 稿","人补充纠偏要求。屏幕约 55.32 mm，朝向修正。按投影估算，头部相对底座仍前移约 14.89 mm。"],
 c:["round-C/sheet.png","C 稿","把 B 稿与 S17 参考图送入图像工具，逐字使用程序修图建议。侧图估计前偏降到约 10.42 mm，仍高于 8 mm 的经验预警线。"],
 d:["sheet.png","D 稿","画稿中的屏幕约 55.41 mm，内核约 55.15 mm。两侧估计前偏分别为 2.36 和 7.79 mm，三维阶段还要再测。"]
}
group("edits",key=>{
 const [file,label,note]=rounds[key]
 show("drawingLink","drawing",job+file,"听雨 "+label)
 by("drawingNote").textContent=note
})
const profiles={
 first:["images/hero.png","曦绒","我给你留了一点光。","轻柔、略带气声，兴奋时语速稍快","暖白杏仁眼，微笑，入夜慢眨","曦绒的整套档案已确认。两枚识别磁铁藏在衣身内侧。","dawn.json"],
 second:[shell+"hero.png","听雨","嘘，又落了一滴。","清亮而慢，句尾微微上扬","淡黄弧形眼，听到雨声时眨两下","切换到听雨的整套档案，曦绒仍被收藏。两个档案保留相同的共同记忆标识。",job+"set.json"]
}
group("profiles",key=>{
 const [pic,title,saying,voice,expression,info,file]=profiles[key==="return"?"first":key]
 show("profileLink","portrait",pic,title+"整套涂装预览")
 by("phrase").textContent="“"+saying+"”"
 by("voice").textContent=voice
 by("expression").textContent=expression
 by("record").textContent=key==="return"?"重启后读到曦绒的已登记磁场。确认整套后恢复原音色、口癖和表情档案，共同记忆标识保持不变。":info
 by("passport").href=file
})
compare()
mark("edits","d");mark("profiles","first")
})()
