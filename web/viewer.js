/* Offline inspection. No model simplification. Coordinates are the Blender assembly in millimetres. */
'use strict';
window.startS17=async function({$,fill,listen,activate,choice,script,unpack,shell,modelPath='web/data/model.js',character='曦绒'}){
 const T=window.THREE, host=$('#viewport');
 const renderer=new T.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power',preserveDrawingBuffer:true});
 renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.65));renderer.outputEncoding=T.sRGBEncoding;
 const scene=new T.Scene(),panels=[],body=new T.Group(),head=new T.Group();
 scene.add(body,head);
 const camera=new T.OrthographicCamera(-130,130,85,-85,.1,1500);camera.up.set(0,0,1);
 camera.position.set(180,420,190);
 const controls=new T.OrbitControls(camera,renderer.domElement);
 controls.enablePan=true;controls.enableDamping=false;controls.minZoom=.52;controls.maxZoom=5.2;controls.rotateSpeed=.82;
 controls.target.set(0,0,66);
 const hemi=new T.HemisphereLight(0xf7fafc,0xe3e3e6,.43);hemi.position.set(0,0,220);scene.add(hemi);
 function light(loc,power,color){const k=new T.DirectionalLight(color,power);k.position.fromArray(loc);k.target.position.set(0,0,55);scene.add(k,k.target)}
 light([85,155,300],.65,0xfff1dd);light([-200,100,134],.27,0xe5f4ff);light([70,-170,230],.59,0xfff5eb);
 const lin=c=>new T.Color(c).convertSRGBToLinear();
 const matte=(hex,extra={})=>new T.MeshStandardMaterial({color:lin(hex),metalness:.012,roughness:.63,side:T.DoubleSide,...extra});
 const clay=matte('#DAD6CE'),coating=matte('#ffffff',{vertexColors:true}),metal=matte('#9BA5AC',{metalness:.32,roughness:.43}),idTint=matte('#f76c32',{emissive:lin('#872700'),emissiveIntensity:.58});
 await script(modelPath);
 const records=window.S17_MODEL;
 if(!records||records.length!==45)throw new Error('模型记录不完整');
 let done=0;
 for(const item of records){
  const raw=await unpack(item.data),n=item.verts,m=item.faces;
  if(raw.byteLength!==n*18+m*12+Number(item.paint)*3*n)throw new Error('网格校验未通过');
  const vertex=new Float32Array(raw,0,n*3),index=new Uint32Array(raw,12*n,3*m);
  const normals=new Int16Array(raw,12*n+12*m,n*3);
  const geom=new T.BufferGeometry();
  geom.setAttribute('position',new T.BufferAttribute(vertex,3));geom.setIndex(new T.BufferAttribute(index,1));geom.setAttribute('normal',new T.BufferAttribute(normals,3,true));
  let mat;
  if(item.paint){
   const source=new Uint8Array(raw,18*n+12*m,3*n),color=new Float32Array(3*n);
   for(let i=0;i<color.length;i++){const t=source[i]/255;color[i]=t<.04045?t/12.92:Math.pow((t+.055)/1.055,2.4)}
   geom.setAttribute('color',new T.BufferAttribute(color,3));mat=coating;
  }else if(item.kind==='id')mat=idTint;
  else if(item.kind==='mag')mat=metal;
  else if(item.kind==='screen')mat=new T.MeshBasicMaterial({color:lin('#ffebc4'),side:T.DoubleSide});
  else if(item.key==='glass')mat=matte('#111622',{metalness:.28,roughness:.28});
  else mat=matte(item.base);
  const mesh=new T.Mesh(geom,mat);mesh.name=item.title;
  mesh.userData={key:item.key,kind:item.kind,paint:item.paint,delta:item.delta};
  (item.group==='head'?head:body).add(mesh);panels.push(mesh);
  done++;if(done%5===0)fill('#load','载入网格 '+done+' / '+records.length);
 }
 renderer.domElement.setAttribute('aria-label',character+'装配视图。用鼠标或触控拖动转向，滚轮缩放。');
 host.prepend(renderer.domElement);$('#fallback').hidden=true;
 let mode='kit',separation=0,yaw=0,playing=false,frame=0,color=true,active=true;
 const note=$('#view-guide'),split=$('#split'),axis=$('#yaw'),screen=$('#view-note'),demo=$('#demo');
 function draw(){if(active)renderer.render(scene,camera)}
 function fit(){
  const w=Math.max(1,host.clientWidth),h=Math.max(1,host.clientHeight),aspect=w/h;
  const height=mode==='pocket'?Math.max(73,118/aspect):mode==='inside'?Math.max(131,106/aspect):mode==='core'?Math.max(129,112/aspect):
    Math.max(172+separation*55,(125+separation*125)/aspect);
  const v=height*.5;
  camera.left=-aspect*v;camera.right=aspect*v;camera.top=v;camera.bottom=-v;camera.updateProjectionMatrix();
 }
 function resize(){renderer.setSize(host.clientWidth,host.clientHeight);fit();draw()}
 function home(v=mode,explode=separation){
  if(v==='pocket'){camera.position.set(-68,-392,94);controls.target.set(0,21,20)}
  else if(v==='inside'||v==='core'){camera.position.set(218,390,180);controls.target.set(0,-3,53)}
  else if(explode>.05){camera.position.set(397,160,211);controls.target.set(0,0,65)}
  else{camera.position.set(148,419,188);controls.target.set(0,-1,65)}
  camera.zoom=1;fit();controls.update();draw();
 }
 const guides={
  kit:'转头为竖直轴几何检查。实际行程、负载、线束及磁吸稳定性仍需实测。',
  core:'这是所选 S17 内核，外置滑块已取下。转动可查看双麦、扬声器和接口。',
  inside:'隐藏内核面壳与玻璃，查看 11 个内部组件和两枚原装磁铁。所有内件仍在原位。',
  pocket:'从衣身前片内侧看，橙色标识两枚 Ø3 × 1 mm 识别磁铁，银灰色是四枚闭合磁铁。'
 };
 function update(){
  head.rotation.z=yaw*Math.PI/180;
  panels.forEach(m=>{
   const d=m.userData,core=['parts','core','screen'].includes(d.kind);
   m.visible=mode==='kit'||(mode==='core'&&core)||(mode==='inside'&&(d.kind==='parts'||d.key.startsWith('mag_')))||(mode==='pocket'&&(d.key==='body_front'||d.kind==='id'||d.key.startsWith('body_mag_front')));
   m.position.set(...d.delta).multiplyScalar(mode==='kit'?separation:0);
   if(d.paint)m.material=(mode!=='pocket'&&color)?coating:clay;
  });
  split.value=Math.round(separation*100);axis.value=Math.round(yaw);
  fill('#split-val',split.value+'%');fill('#yaw-val',axis.value+'°');
  axis.disabled=mode==='pocket'||separation>0;split.disabled=mode!=='kit';$('#color').disabled=mode!=='kit';
  screen.textContent=({kit:'整套外壳',core:'S17 内核',inside:'内部组件',pocket:'衣身前片内侧'})[mode]+(separation?' · 分离 '+split.value+'%':yaw?' · '+axis.value+'°':'');
  note.textContent=guides[mode];fit();draw()
 }
 function stop(){
  if(frame)cancelAnimationFrame(frame);
  frame=0;playing=false;demo.textContent='演示转头与拆装 ▷';
 }
 function select(v){stop();mode=v;separation=0;yaw=0;activate('#view-mode',v);update();home()}
 choice('#view-mode',select);listen('#reset',()=>{stop();home()});
 split.oninput=()=>{stop();const old=separation;separation=Number(split.value)/100;yaw=0;
   if((old===0)!==(separation===0))home('kit',separation>0?1:0);update()};
 axis.oninput=()=>{stop();yaw=Number(axis.value);update()};
 $('#color').onchange=e=>{color=e.target.checked;update()};
 controls.addEventListener('change',draw);controls.addEventListener('start',stop);
 host.addEventListener('dblclick',()=>{stop();home()});
 function smooth(t){t=Math.min(1,Math.max(0,t));return t*t*(3-2*t)}
 function preview(){
  if(playing){stop();return}
  select('kit');playing=true;demo.textContent='暂停演示 Ⅱ';const begin=performance.now();
  const tick=now=>{
   const t=(now-begin)*.001;
   if(!playing)return;
   const sweep=smooth((t-3.3)/1.25)*(1.-smooth((t-9.5)/1.45));
   yaw=t<3.2?Math.sin(2*Math.PI*t/3.2)*48:0;
   separation=smooth((t-4.3)/1.8)*(1.-smooth((t-7.85)/1.65));
   const a=.3395+.876*sweep;camera.position.set(440*Math.sin(a),440*Math.cos(a),188+sweep*27);
   controls.update();update();
   if(t>=11){select('kit');return}
   frame=requestAnimationFrame(tick);
  };frame=requestAnimationFrame(tick);
 }
 demo.onclick=preview;
 renderer.domElement.addEventListener('webglcontextlost',e=>{e.preventDefault();active=false;stop();$('#fallback').hidden=false;$('#live-tools').disabled=true;note.textContent='图形上下文丢失，暂时显示分解图。'});
 renderer.domElement.addEventListener('webglcontextrestored',()=>{active=true;$('#fallback').hidden=true;$('#live-tools').disabled=false;update()});
 new ResizeObserver(resize).observe(host);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop()});
 resize();select('kit');
};
