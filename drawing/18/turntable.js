/* Offline STL inspection in S17 world coordinates. The viewer is read-only. */
'use strict'
window.emberInspector=async function(canvas,kit){
  const script=(src)=>new Promise((ok,fail)=>{
    const tag=document.createElement('script')
    tag.src=src;tag.onload=ok;tag.onerror=fail;document.head.append(tag)
  })
  const gl=canvas.getContext('webgl2',{antialias:true,alpha:true})||canvas.getContext('webgl',{antialias:true,alpha:true})
  if(!gl||!window.DecompressionStream)throw Error('unsupported')
  if(!window.emberFile)await Promise.all([script(kit?'vendor/three.min.js':'../../web/vendor/three.min.js'),script('media/mesh.js'),script('media/spools.js')])
  const model=window.DESK_MESH,T=window.THREE
  const ink=window.EMBER_INKS
  if(ink.project!==window.EMBER.color.sha256)throw Error('Wrong print project')
  const palette=ink.colors.map(c=>new T.Color(c).convertSRGBToLinear().toArray())
  const binary=Uint8Array.from(atob(model.data),ch=>ch.charCodeAt(0))
  const decoded=await new Response(new Blob([binary]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  if(decoded.byteLength!==model.bytes||model.parts.length!==33)throw Error('Truncated mesh')
  const scene=new T.Scene(),camera=new T.OrthographicCamera(-130,130,100,-100,.1,1600)
  const renderer=new T.WebGLRenderer({canvas,context:gl,alpha:true,antialias:true})
  if('outputColorSpace' in renderer)renderer.outputColorSpace=T.SRGBColorSpace
  else renderer.outputEncoding=T.sRGBEncoding
  renderer.setClearColor(0x000000,0)
  const neck=new T.Group()
  scene.add(neck)
  const light=(x,y,z,value,hue)=>{
    const bulb=new T.DirectionalLight(hue,value)
    bulb.position.set(x,y,z);scene.add(bulb)
  }
  // The vendored Three r128 expects linear colors for both uniforms and attributes.
  scene.add(new T.HemisphereLight(0xfffaf1,0xffe3cf,.245))
  light(80,145,187,.68,0xfff5e5);light(-73,86,-34,.13,0xe3f2ff);light(-54,-135,100,.68,0xfff6ec)
  const material=(c,v=false)=>new T.MeshStandardMaterial({color:new T.Color(c).convertSRGBToLinear(),vertexColors:v,roughness:.67,metalness:0,side:T.DoubleSide})
  const cream=material(0xf2e4d3)
  const rows=model.parts.map(a=>{
    const g=new T.BufferGeometry()
    const points=new Float32Array(decoded,...a.v)
    const ids=new Uint32Array(decoded,...a.f)
    g.setAttribute('position',new T.BufferAttribute(points,3))
    g.setIndex(new T.BufferAttribute(ids,1))
    if(a.normal)g.setAttribute('normal',new T.BufferAttribute(new Int16Array(decoded,...a.normal),3,true))
    else g.computeVertexNormals()
    let shade=material(a.color)
    if(a.kind==='pin')shade=material(0xd59b44)
    if(a.paint){
      const rgb=new Uint8Array(decoded,...a.paint)
      const lin=Float32Array.from(rgb,v=>v<=10?v/3294.6:((v/255+.055)/1.055)**2.4)
      g.setAttribute('color',new T.BufferAttribute(lin,3));shade=material(0xffffff,true)
    }
    if(a.id==='glass')shade.roughness=.45
    if(a.id.startsWith('body_id_'))shade=material(0xec2d16)
    if(a.id.includes('_mag_'))shade=material(0x728697)
    const part=new T.Mesh(g,shade)
    part.name=a.id
    if(a.group==='head')neck.add(part)
    else scene.add(part)
    let printMesh
    const fab=()=>{
      if(printMesh||!a.paint)return printMesh||g
      const rec=ink.facets[a.id]
      if(rec.sha256!==a.sha256||rec.count*3!==ids.length)throw Error('Missing paint map')
      const packed=atob(rec.data),color=new Float32Array(rec.count*9)
      for(let i=0;i<rec.count;i++){
        const slot=(packed.charCodeAt(i>>2)>>((i&3)*2))&3
        const start=i*9
        for(let j=0;j<9;j++)color[start+j]=palette[slot][j%3]
      }
      printMesh=g.toNonIndexed()
      printMesh.setAttribute('color',new T.BufferAttribute(color,3))
      return printMesh
    }
    return {part,a,shade,g,fab}
  })
  // This is the same plug envelope used in the STL orientation check.
  // Never rotate any part of the S17 when demonstrating a reversed outfit.
  const dim=window.EMBER.seat.port.plug_example_mm
  const plug=new T.Mesh(new T.BoxGeometry(dim.width,dim.hi_y-dim.lo_y,dim.height),
      new T.MeshBasicMaterial({color:0x108c7a,transparent:true,opacity:.84}))
  const edge=new T.LineSegments(new T.EdgesGeometry(plug.geometry),
      new T.LineBasicMaterial({color:0x125742,depthTest:false,transparent:true}))
  edge.renderOrder=4;plug.add(edge);scene.add(plug)
  plug.position.set(0,(dim.lo_y+dim.hi_y)/2,dim.z)
  const state={spin:66,rise:18,yaw:0,gap:100,scale:1,mode:'split',plain:false,ink:false}
  const clamp=(v,a,b)=>Math.min(b,Math.max(a,v))
  const rad=x=>x*Math.PI/180
  let next=0
  const update=()=>{
    if(!next)next=requestAnimationFrame(draw)
  }
  const draw=()=>{
    next=0
    const width=canvas.clientWidth,height=canvas.clientHeight
    if(width<2||height<2)return
    const aspect=width/height
    renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.75))
    if(Math.abs(canvas.width/renderer.getPixelRatio()-width)>1||Math.abs(canvas.height/renderer.getPixelRatio()-height)>1)renderer.setSize(width,height,false)
    const q=state.gap/100
    const pins=state.mode==='id'
    const wrong=state.mode==='reverse',port=wrong||state.mode==='port'
    plug.visible=port
    plug.material.color.set(wrong?0xe2391c:0x168170).convertSRGBToLinear()
    edge.material.color.set(wrong?0xc73421:0x006254).convertSRGBToLinear()
    // Disassembly moves the head shells first. Head yaw is reset before the first translation.
    const step=(n)=>{n=clamp(n,0,1);return n*n*(3-2*n)}
    const top=step(q*2),base=step(q*2-1)
    neck.rotation.z=rad(state.yaw)
    for(const {a,part,shade,g,fab} of rows){
      const mark=a.id.startsWith('body_id_')
      part.visible=pins?(a.id==='body_front'||mark||a.id.startsWith('body_mag_front')):port?a.group==='body':true
      part.rotation.z=wrong&&a.group==='body'&&a.kind!=='core'?Math.PI:0
      part.geometry=state.ink?fab():g
      part.material=state.plain&&a.paint?cream:shade
      part.position.y=pins?0:a.delta*(a.group==='head'?top:base)
    }
    const center=new T.Vector3(0,pins?15:port?-10:0,pins?20:port?18:56.7)
    const spin=rad(state.spin),el=rad(state.rise)
    camera.up.set(0,0,1)
    camera.position.set(480*Math.sin(spin)*Math.cos(el),480*Math.cos(spin)*Math.cos(el),480*Math.sin(el)).add(center)
    const length=pins?Math.max(61,84/aspect):port?Math.max(67,103/aspect):Math.max(144+37*top*Math.abs(Math.sin(el)),(121+116*top)/aspect)
    const h=length*.5/state.scale
    camera.top=h;camera.bottom=-h;camera.left=-h*aspect;camera.right=h*aspect
    camera.lookAt(center);camera.updateProjectionMatrix()
    renderer.render(scene,camera)
    canvas.dataset.view=state.mode
    canvas.dataset.open=state.gap
    canvas.dataset.yaw=state.yaw
    canvas.dataset.scale=state.scale.toFixed(3)
    canvas.dataset.bodyAngle=wrong?'180':'0'
    canvas.dataset.coreAngle='0'
    canvas.dataset.paint=state.ink?'project':state.plain?'plain':'guide'
  }
  canvas.addEventListener('pointerdown',ev=>{
    canvas.setPointerCapture(ev.pointerId)
    last=[ev.clientX,ev.clientY]
  })
  let last=null
  canvas.addEventListener('pointermove',e=>{
    if(!last||!canvas.hasPointerCapture(e.pointerId))return
    state.spin+=(e.clientX-last[0])*.45
    state.rise=clamp(state.rise+(e.clientY-last[1])*.37,-87,87)
    last=[e.clientX,e.clientY];update()
  })
  canvas.addEventListener('lostpointercapture',()=>last=null)
  canvas.addEventListener('wheel',ev=>{
    if(document.activeElement!==canvas&&!ev.ctrlKey)return
    ev.preventDefault()
    state.scale=clamp(state.scale*Math.exp(-ev.deltaY*.0013),.6,2.75);update()
  },{passive:false})
  canvas.addEventListener('keydown',e=>{
    if(!['ArrowUp','ArrowRight','ArrowDown','ArrowLeft','+','-','='].includes(e.key))return
    e.preventDefault()
    state.spin+=e.key==='ArrowLeft'?-10:e.key==='ArrowRight'?10:0
    state.rise=clamp(state.rise+(e.key==='ArrowUp'?6:e.key==='ArrowDown'?-6:0),-87,87)
    state.scale=clamp(state.scale*(e.key==='-'?.89:['+','='].includes(e.key)?1.12:1),.6,2.75)
    update()
  })
  new ResizeObserver(update).observe(canvas)
  canvas.hidden=false
  update()
  return {state,show(o){Object.assign(state,o);state.scale=clamp(state.scale,.6,2.75);update()},count:rows.length}
}
