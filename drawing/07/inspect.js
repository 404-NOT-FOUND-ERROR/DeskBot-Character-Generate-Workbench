/* Measures an untouched four-view output in the S17 paper frame. No registration,
   cropping, mirroring or filling the white gaps before the measurement. */
function paperMetrics(image,params){
 const {data:p,width:w,height:h}=image;
 if(Math.abs(w-h)>2||Math.min(w,h)<940)throw Error('需要 2 × 2 正方形白底图，保留画幅四边。');
 const N=Math.floor(w/2),ppm=N/152,cell=['front','left','back','right'],result={},issues=[],round=v=>v==null?null:Math.round(v*1000)/1000;
 const split=(589+594)/2/912*N,refZ=139-(589+594)/12;
 const sum=a=>a.reduce((r,n)=>r+n,0),avg=a=>sum(a)/a.length;
 const range=(a,b)=>Array.from({length:b-a},(_,i)=>i+a);
 function regression(points){
  if(points.length<ppm*15)return null;
  // A small area of the rolled brim can interrupt the visible side rim.
  // Take a robust initial fit without prescribing the desired inclination.
  const median=a=>a.sort((x,y)=>x-y)[Math.floor(a.length/2)],slope=[];
  for(let j=0;j<points.length;j+=2)for(let i=0;i<j;i+=2){
   const dz=points[i][0]-points[j][0];
   if(Math.abs(dz)>5)slope.push((points[i][1]-points[j][1])/dz);
  }
  if(!slope.length)return null;
  const m=median(slope),y0=median(points.map(t=>t[1]-m*t[0]));
  const straight=points.filter(t=>Math.abs(t[1]-m*t[0]-y0)<.62);
  if(straight.length<Math.max(points.length*.75,15*ppm))return null;
  points=straight;
  const z=avg(points.map(t=>t[0])),x=avg(points.map(t=>t[1]));
  const k=sum(points.map(t=>(t[0]-z)*(t[1]-x)))/sum(points.map(t=>(t[0]-z)**2));
  const res=points.map(t=>Math.abs(t[1]-x-k*(t[0]-z))).sort((a,b)=>a-b);
  if(res[Math.floor(res.length*.9)]>.48)return null;
  return {deg:round(-Math.atan(k)*180/Math.PI),measuredLength:round(points.length/ppm),p90:round(res[Math.floor(res.length*.9)]),paperYAtScreenMm:round(x+k*(72.76234794718101-z))}
 }
 let ring;
 for(let v=0;v<4;v++){
  const o=(v>>1)*N*w+(v%2)*N;
  const gray=(x,y)=>{const j=4*(o+w*y+x);return 255-(255-(p[j]+p[j+1]+p[j+2])/3)*p[j+3]/255};
  const runs=[],nfill=[];
  for(let y=0;y<N;y++){
   let lo=N,hi=-1,n=0;
   for(let x=0;x<N;x++){
    const i=4*(o+w*y+x);
    if((255-Math.min(p[i],p[i+1],p[i+2]))*p[i+3]>18*255){
     if(lo===N)lo=x;hi=x;n++;
    }
   }
   runs.push(n>=Math.max(3,N*.005)?[lo,hi]:null);nfill.push(n);
  }
  const rows=range(0,N).filter(y=>!!runs[y]);if(!rows.length)throw Error('有一格未检测到主体');
  const top=rows[0],floor=rows.at(-1)+1;
  const allGaps=[];
  for(let y=Math.floor(split-ppm*10);y<split+ppm*10;y++){
   if(nfill[y]<=Math.max(1,N*.002)){
    const g=allGaps.at(-1);if(g&&g[1]===y)g[1]++;else allGaps.push([y,y+1]);
   }
  }
  const gap=allGaps.length===1?allGaps[0]:null;
  const center=gap?(gap[0]+gap[1])/2:null;
  const edges=[],sgn=v===1?1:-1;
  if(v%2)for(let y=top;y<floor;y++){
    const z=(floor-y-.5)/ppm;
    if(z<51||z>81||!runs[y])continue;
    const x=sgn===1?runs[y][1]:runs[y][0];
    if(x<2||x>N-3)continue;
    let rim=false;
    for(let i=0;i<Math.ceil(2*ppm);i++){
      const j=4*(o+y*w+x-sgn*i),rgb=[p[j],p[j+1],p[j+2]];
      if(Math.max(...rgb)-Math.min(...rgb)<42&&gray(x-sgn*i,y)<237){rim=true;break}
    }
    if(rim)edges.push([z,sgn*((x+.5)/ppm-76)]);
  }
  let missing=0,area=0,missingX=0,matched=0;
  for(const [y,s] of params.rows[v].entries())if(s){
    const ty=Math.floor((y+.5)/912*N),r=runs[ty];
    const l=s[0],h=s[1],nr=h-l+1;
    area+=nr;
    if(!r)missing+=nr;
    else{
     const a=Math.max(0,r[0]*912/N-l),b=Math.max(0,h+1-(r[1]+1)*912/N);
     missing+=Math.min(nr,a+b);
     // Keep the unmodified coverage count above. Report lateral errors separately
     // from the ends of each component and the horizontal separation.
     if(nr>90&&Math.abs(y-591.5)>12&&y<822&&r[1]-r[0]>N*.15)missingX=Math.max(missingX,a/6,b/6);
     matched++;
    }
  }
  const target=cell[v];
  const baseRows=range(Math.floor(floor-ppm*12),Math.floor(floor-ppm*4)).map(y=>runs[y]).filter(Boolean);
  const baseAxis=baseRows.length?avg(baseRows.map(t=>(t[0]+t[1]+1)/2)):null;
  result[target]={top,floor,blankRows:gap,fullGap:!!gap,apparentGapMm:gap?round((gap[1]-gap[0])/ppm):null,centerDeltaMm:gap?round((center-split)/ppm):null,baseToSeamMm:gap?round((floor-center)/ppm):null,baseOffsetMm:round((floor/ppm-139)),rim:v%2?regression(edges):null,frameCoveragePct:round(100*(1-missing/area)),maxLocalShortfallMm:round(missingX)};
  const measurement=result[target];
  if(v%2&&measurement.rim&&baseAxis!=null){
   measurement.rim.baseAxisPx=round(baseAxis);
   measurement.rim.relativeOffsetMm=round(measurement.rim.paperYAtScreenMm-sgn*(baseAxis/ppm-76)-12.955762790083028);
  }
  if(!gap)issues.push(target+' 未找到贯通的白缝');
  else if((gap[1]-gap[0])/ppm>2.1)issues.push(target+' 头身留空过宽');
  else if(Math.abs((center-split)/ppm)>1.5)issues.push(target+' 白缝偏离原位置超过 1.5 mm');
  if(!v){
    // Sample only the elliptical perimeter. A blank glass and an expression are equivalent.
    const C=Math.cos(Math.PI/9),a=76-.23799,b=139-72.76234794718101,points=[];
    for(let k=0;k<360;k++){
      const t=k*Math.PI/180;let best=0,d=0;
      for(let rho=20;rho<=34;rho+=.09){
       const g=r=>gray(Math.floor((a+r*Math.cos(t))*ppm),Math.floor((b+r*C*Math.sin(t))*ppm));
       const u=g(rho-.22),v=g(rho+.22);if(u<120&&v>135&&v-u>best){best=v-u;d=rho}
      }
      if(best>58)points.push([d*Math.cos(t),d*Math.sin(t)]);
    }
    let ps=points;
    for(let iter=0;iter<3&&ps.length>255;iter++){
      const x=avg(ps.map(p=>p[0])),y=avg(ps.map(p=>p[1])),rr=avg(ps.map(([i,j])=>i*i+j*j));
      let A=0,B=0,C2=0,D=0,E=0;
      for(const [u,v] of ps){const h=u-x,k=v-y,l=(u*u+v*v-rr)/2;A+=h*h;B+=h*k;C2+=k*k;D+=l*h;E+=l*k}
      const m=A*C2-B*B;if(m<1)break;
      const dx=(D*C2-B*E)/m,dy=(A*E-B*D)/m,r=Math.sqrt(rr-2*dx*x-2*dy*y+dx*dx+dy*dy);
      ps=ps.filter(([i,j])=>Math.abs(Math.hypot(i-dx,j-dy)-r)<.94);
      if(ps.length>255)ring={centerMm:[round(dx),round(-C*dy)],offsetMm:round(Math.hypot(dx,C*dy)),frameDiameterMm:round(r*2),supportPct:round(ps.length/3.6)};
    }
    if(!ring)issues.push('无法稳定定位玻璃外沿');
    else if(ring.offsetMm>1.2||Math.abs(ring.frameDiameterMm-55.152)>1.5)issues.push('屏幕位置或大小需要回到正面重绘');
  }
 }
 const advice=[];
 for(const [v,caption] of [['left','右上格'],['right','右下格']]){
  const r=result[v].rim;
  if(!r){advice.push(caption+'的边框受遮挡或证据不足，保留侧面自由度，交给三维复核。');continue}
  if(Math.abs(r.deg-20)>3.5)advice.push(caption+'可见窄边的倾角约 '+r.deg+'°，核对是否后仰 20°。');
  if(Math.abs(r.relativeOffsetMm)>3){
   const towardRight=(r.relativeOffsetMm>0)===(v==='left');
   advice.push(caption+'按底座中点估算，建议保持头部不动，将底座向'+(towardRight?'右':'左')+'移约 '+Math.round(Math.abs(r.relativeOffsetMm)*ppm)+' 像素，避免把后脑压薄。');
  }
 }
 return {cellSize:N,referenceSeamZ:round(refZ),referenceScreen:55.152,front:ring||null,views:result,issues,advice};
}
if(typeof module!=='undefined')module.exports=paperMetrics;
