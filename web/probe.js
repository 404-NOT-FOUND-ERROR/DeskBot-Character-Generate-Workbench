'use strict';
(()=>{
 const $=id=>document.getElementById(id),panel=$('depth'),map=$('depth-map'),line=$('d-line');
 const c=map.getContext('2d'),g=line.getContext('2d');
 let cam='front',mode='fit',cross=[303,260],request=0,page,planes,backdrop,pending;
 const names={front:'正面',left:'朝右侧面',right:'朝左侧面',back:'背面'};
 function load(){
  if(!pending)pending=new Promise((yes,no)=>{
   const tag=document.createElement('script');tag.src='web/data/depth.js';
   tag.onload=()=>yes(window.S17_DEPTH);tag.onerror=no;document.head.append(tag);
  });
  return pending
 }
 const buffers={};
 async function planesFor(key){
  if(buffers[key])return buffers[key];
  const raw=atob(page.views[key].buffer),bytes=new Uint8Array(raw.length);
  for(let i=0;i<bytes.length;i++)bytes[i]=raw.charCodeAt(i);
  const z=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
  const v=new Int16Array(await new Response(z).arrayBuffer()),L=page.n*page.n;
  if(v.length!==L*3)throw new Error('Invalid view record')
  buffers[key]=[v.subarray(0,L),v.subarray(L,2*L),v.subarray(2*L)];return buffers[key]
 }
 function toMM(u){return u/page.scale}
 function signed(d){return (d>0?'+':'')+d.toFixed(2)}
 function xFor(col){return 70+(col+.5)*888/page.n}
 function yFor(value){return 233-value*3.4}
 function inspect(){
  if(!planes||!backdrop)return;
  const [i,j]=cross,miss=page.miss,N=page.n,pos=j*N+i;
  c.putImageData(backdrop,0,0);
  c.lineWidth=1.75;c.strokeStyle='rgba(5,42,45,.62)';c.setLineDash([5,6]);c.beginPath();c.moveTo(4,j+.5);c.lineTo(N-4,j+.5);c.stroke();c.setLineDash([]);
  c.beginPath();c.arc(i+.5,j+.5,8,0,2*Math.PI);c.lineWidth=6;c.strokeStyle='#fff';c.stroke();c.strokeStyle='#163b3c';c.lineWidth=3;c.stroke();
  const [a,b]=planes,old=a[pos],now=b[pos],d=toMM(now-old);
  const msg=old===miss&&now===miss?'该点在轮廓外':old===miss?'仅在 06 可见':now===miss?'仅在原表面可见':
     Math.abs(d)<.01?'变化小于 0.01 mm':(d>0?'向外凸出 ':'向内退让 ')+Math.abs(d).toFixed(2)+' mm';
  $('d-amount').textContent=msg;
  const ht=(page.z0-j-.5)/page.ppm,offset=(i+.5-.5*N)/page.ppm;
  $('d-location').textContent=names[cam]+'　距桌面 '+ht.toFixed(2)+' mm　图中水平偏移 '+signed(offset)+' mm';
  g.clearRect(0,0,line.width,line.height);
  g.font='24px Consolas, monospace';g.textBaseline='middle';g.textAlign='right';
  for(let z=-60;z<=60;z+=20){
   const y=yFor(z);g.lineWidth=z===0?2:1;g.strokeStyle=z===0?'#91aaa3':'#cdd6ca';g.beginPath();g.moveTo(70,y);g.lineTo(958,y);g.stroke();g.fillStyle='#55716b';g.fillText(z+'',58,y)
  }
  for(let x=-60;x<=60;x+=30){
   const u=xFor(Math.round(page.n/2+x*page.ppm)-.5);g.strokeStyle='#cdd6ca';g.lineWidth=1;g.beginPath();g.moveTo(u,29);g.lineTo(u,437);g.stroke();g.textAlign='center';g.fillText(x+'',u,475)
  }
  g.textAlign='right';g.fillText('mm',952,475);
  g.save();g.beginPath();g.rect(70,9,890,445);g.clip();
  g.setLineDash([9,8]);g.beginPath();g.lineWidth=2;g.moveTo(xFor(i),10);g.lineTo(xFor(i),452);g.strokeStyle='#173b38';g.stroke();g.setLineDash([]);
  [a,b].forEach((ar,q)=>{
   const shade=['#b95d30','#167971'][q];g.lineJoin='round';g.lineCap='round';
   g.lineWidth=q===0?6:4;g.strokeStyle=shade;g.beginPath();
   let last=miss;
   for(let u=0;u<N;u++){
    const v=ar[j*N+u];if(v===miss){last=miss;continue}
    const X=xFor(u),Y=yFor(toMM(v));
    if(last===miss||Math.abs(toMM(last-v))>5)g.moveTo(X,Y);else g.lineTo(X,Y);
    last=v
   }
   g.stroke();
   if(ar[pos]!==miss){g.fillStyle=shade;g.beginPath();g.arc(xFor(i),yFor(toMM(ar[pos])),9,0,2*Math.PI);g.fill();g.strokeStyle='#fff';g.lineWidth=2;g.stroke()}
  });g.restore();
 }
 async function show(reset=false){
  const stamp=++request;
  try{
   if(!panel.open)return;
   page=await load();
   if(stamp!==request)return;
   const src=await planesFor(cam);
   if(stamp!==request)return;
   const fit=mode==='fit',limit=fit?10:1.5;
   planes=[src[fit?0:1],src[2]];
   if(reset){cross=fit?[303,260]:({front:[203,438],back:[274,476],left:[403,447],right:[204,447]})[cam].slice()}
   const [a,b]=planes,L=page.n**2,miss=page.miss;
   const img=c.createImageData(page.n,page.n),pixels=img.data;
   const inner=[17,105,145],neutral=[236,235,220],outer=[223,94,32],bg=[255,253,248],edge=[135,142,143];
   for(let p=0;p<L;p++){
    const k=p*4,added=a[p]===miss,gone=b[p]===miss;
    if(added||gone){
      const col=added&&gone?bg:edge;
      for(let j=0;j<3;j++)pixels[k+j]=col[j];
    }else{
      const d=toMM(b[p]-a[p]),col=d>0?outer:inner;
      const t=Math.min(1,Math.abs(d)/limit)**.74;
      for(let j=0;j<3;j++)pixels[k+j]=Math.round(neutral[j]+(col[j]-neutral[j])*t);
    }
    pixels[k+3]=255;
   }
   backdrop=img;
   $('near-in').textContent='退让 ≥ '+limit+' mm';
   $('near-out').textContent='凸出 ≥ '+limit+' mm';
   $('d-before').textContent=fit?'混元原模':'05 平滑版';
   const row=page.views[cam][mode];
   $('d-stats').textContent=fit?
      '此方向共有 '+row.common.toLocaleString('en-US')+' 个共同可见点。深度变化绝对值的中位数为 '+row.median.toFixed(2)+' mm，90 分位为 '+row.p90.toFixed(2)+' mm。':
      '此方向有 '+(100*row.rise025).toFixed(1)+'% 的共同可见点向外增加超过 0.25 mm。两版的开孔和屏幕位置沿用同一内核。';
   inspect()
  }catch(e){$('d-amount').textContent='浏览器未能读取深度数据';$('d-location').textContent='请在新版浏览器中打开完整的工坊目录。';console.error(e)}
 }
 panel.addEventListener('toggle',()=>show(!backdrop));
 for(const key of ['probe-camera','probe-source']){
  $(key).addEventListener('click',e=>{
   const b=e.target.closest('button');if(!b)return;
   for(const el of $(key).querySelectorAll('button'))el.setAttribute('aria-pressed',String(el===b));
   if(key==='probe-camera')cam=b.dataset.probe;else mode=b.dataset.probe;
   show(true)
  })
 }
 const bound=v=>Math.min(map.width-1,Math.max(0,Math.floor(v)));
 function click(e){const r=map.getBoundingClientRect();cross=[bound((e.clientX-r.left)*map.width/r.width),bound((e.clientY-r.top)*map.height/r.height)];inspect()}
 map.addEventListener('click',click);
 map.addEventListener('pointermove',e=>{if(e.pointerType==='mouse'&&e.buttons===1)click(e)});
 map.addEventListener('keydown',e=>{
  const change={ArrowRight:[1,0],ArrowLeft:[-1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];if(!change)return;
  e.preventDefault();cross=cross.map((x,i)=>bound(x+change[i]*(e.shiftKey?10:1)));inspect();
 });
 function openFromHash(){if(location.hash==='#depth')panel.open=true}
 window.addEventListener('hashchange',openFromHash);
 openFromHash();
})();
