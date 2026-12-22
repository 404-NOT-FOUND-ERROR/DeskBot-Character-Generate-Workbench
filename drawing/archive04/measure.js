/* Read only two-view paper coordinates. The only screen samples used for fitting
   are on an annulus around the glass/trim boundary. Never register to the feet. */
function inspectSheet(pixels,w,h,a){
 if(Math.abs(w-2*h)>2||h<400||pixels.length!==w*h*4)throw Error('仅检查正面在左、侧面朝右的 2:1 双联图，单格至少 400 像素。');
 const W=Math.floor(w/2),sx=W/152,sy=h/152,R=a.diameter/2,[gx,gy,gz]=a.screen;
 const C=Math.cos(a.tilt*Math.PI/180),T=Math.tan(a.tilt*Math.PI/180),limit=R-2.85;
 const stats=(v)=>Math.round(v*1000)/1000;
 const med=vals=>{if(!vals.length)return null;const t=vals.slice().sort((a,b)=>a-b),n=t.length;return (t[n>>1]+t[(n-1)>>1])/2};
 const x0=t=>(t+.5)/sx-76,z0=i=>139-(i+.5)/sy;
 const col=x=>Math.round((76+x)*sx-.5),row=z=>Math.round((139-z)*sy-.5);
 const grey=(side,i,j)=>{
  if(i<0||i>=W||j<0||j>=h)return NaN;
  if(!side&&(x0(i)+gx)**2+((z0(j)-gz)/C)**2<limit**2)return NaN;
  const n=(j*w+i+side*W)*4;
  return 255+((pixels[n]+pixels[n+1]+pixels[n+2])/3-255)*pixels[n+3]/255;
 };
 const radial=(ang,d)=>grey(0,col(-gx+Math.cos(ang)*d),row(gz+Math.sin(ang)*d*C));
 const edge=[];
 for(let k=0;k<360;k++){
   const angle=k*Math.PI/180;
   let best=0,d=0;
   for(let x=limit+.23;x<R+4.15;x+=.055){
    const u=radial(angle,x-.2),v=radial(angle,x+.2);
    if(u<145&&v>145&&v-u>best){best=v-u;d=x}
   }
   if(best>68)edge.push([d*Math.cos(angle),d*Math.sin(angle)]);
 }
 function circle(ps){
   if(ps.length<245)return null;
   let ax=0,ay=0,ar=0;
   for(const [x,y] of ps){ax+=x;ay+=y;ar+=x*x+y*y}
   ax/=ps.length;ay/=ps.length;ar/=ps.length;
   let a=0,b=0,c=0,d=0,e=0;
   for(const [x,y] of ps){
    const dx=x-ax,dy=y-ay,dd=(x*x+y*y-ar)*.5;
    a+=dx*dx;b+=dx*dy;c+=dy*dy;d+=dx*dd;e+=dy*dd
   }
   const det=a*c-b*b;
   if(Math.abs(det)<1e-6)return null;
   const x=(d*c-b*e)/det,y=(a*e-b*d)/det;
   const radius=med(ps.map(p=>Math.hypot(p[0]-x,p[1]-y)));
   return {x,y,radius}
 }
 let use=edge.slice(),fit=null;
 for(let n=0;n<3;n++){
  fit=circle(use); if(!fit)break;
  use=use.filter(p=>Math.abs(Math.hypot(p[0]-fit.x,p[1]-fit.y)-fit.radius)<.63)
 }
 const ring=fit&&use.length>=245&&Math.abs(fit.radius-R)<3?{
   cx:stats(-gx+fit.x),z:stats(gz+fit.y*C),diameter:stats(fit.radius*2),
   offset:stats(Math.hypot(fit.x,fit.y*C)),coverage:stats(use.length/360)
 }:null;
 function mark(m){
  const X=-m.origin[0],Z=m.origin[2];
  const box=[col(X-4),row(Z+4),col(X+4),row(Z-4)],points=new Set();
  for(let i=box[0];i<=box[2];i++)for(let j=box[1];j<=box[3];j++){
    if(grey(0,i,j)<109)points.add(j*W+i)
  }
  const candidates=[];
  while(points.size){
   const p=points.values().next().value,queue=[p],xs=[],ys=[];
   points.delete(p);
   for(let k=0;k<queue.length;k++){
    const v=queue[k];xs.push(v%W);ys.push(Math.floor(v/W));
    for(const u of [v-1,v+1,v+W,v-W])if(points.delete(u))queue.push(u)
   }
   if(queue.length<.28*sx*sy||queue.length>3.6*sx*sy)continue;
   const dx=Math.max(...xs)-Math.min(...xs)+1,dy=Math.max(...ys)-Math.min(...ys)+1;
   if(Math.max(dx,dy)>1.8*Math.min(dx,dy)||queue.length/(dx*dy)<.52||xs.includes(box[0])||xs.includes(box[2])||ys.includes(box[1])||ys.includes(box[3]))continue;
   const avg=x=>x.reduce((a,b)=>a+b,0)/x.length;
   const x=x0(avg(xs)),z=z0(avg(ys));
   if(ring&&Math.hypot(x-ring.cx,(z-ring.z)/C)<ring.diameter/2+.24)continue;
   candidates.push({x:stats(x),z:stats(z),delta:stats(Math.hypot(x-X,z-Z))})
  }
  return candidates.length===1?candidates[0]:null
 }
 const mics=a.frame.mic.map(mark);
 const seam=(a.keep_out.split.head_floor_z+a.keep_out.split.body_top_z)/2;
 const lower=[0,1].map(side=>{
   const candidates=[];
   for(let j=row(seam+6);j<=row(seam-6);j++){
    let b=0;for(let i=col(-16);i<=col(16);i++)if(grey(side,i,j)>234)b++;
    if(b>(col(16)-col(-16)+1)*.93)candidates.push(j);
   }
   const groups=[];
   for(const j of candidates){let g=groups[groups.length-1];if(!g||j!==g[g.length-1]+1){g=[];groups.push(g)}g.push(j)}
   const gap=groups.length===1&&groups[0].length<sy*5?groups[0]:null;
   let floor=null;
   for(let j=h-1;j>=row(18);j--){
    let hit=0;for(let i=0;i<W;i++)if(grey(side,i,j)<224)hit++;
    if(hit>W*.095){floor=z0(j)-.5/sy;break}
   }
   const split=gap?z0(med(gap)):null;
   return {floor:floor===null?null:stats(floor),seam:split===null?null:stats(split),
     height:split===null||floor===null?null:stats(split-floor),visible_gap:gap?stats(gap.length/sy):null}
 });
 const projected=[],rear=[],elevation=a.keep_out.speaker.center[2];
 for(let j=row(94);j<=row(51);j++){
   const z=z0(j),expected=gy-T*(z-gz),dark=[];
   for(let i=col(expected-6);i<=col(expected+6);i++)if(grey(1,i,j)<76)dark.push(x0(i));
   if(dark.length>0&&dark.length<=sx*1.9)projected.push([z,med(dark)]);
   if(Math.abs(z-elevation)<.55)for(let i=0;i<W;i++)if(grey(1,i,j)<227){rear.push(x0(i));break}
 }
 let side=null;
 if(projected.length>sy*27){
   const n=projected.length,mean=f=>projected.reduce((t,[z,x])=>t+f(z,x),0)/n;
   const z0=mean(z=>z),x0=mean((z,x)=>x);
   const slope=mean((z,x)=>(x-x0)*(z-z0))/mean(z=>(z-z0)**2);
   if(mean((z,x)=>Math.abs(x-x0-slope*(z-z0)))<.6)side={angle:stats(-Math.atan(slope)*180/Math.PI),x:stats(x0+slope*(gz-z0)),offset:stats(x0+slope*(gz-z0)-gy)}
 }
 const byGlass=ring&&lower[0].height!==null?stats(lower[0].height*a.diameter/ring.diameter):null;
 const remarks=[];
 if(!ring)remarks.push('玻璃边缘无法稳定定位');
 else if(Math.abs(ring.diameter-a.diameter)>1.5||ring.offset>1.5)remarks.push('玻璃外圈偏离底图');
 if(!side)remarks.push('侧面玻璃边线不确定');
 else if(Math.abs(side.angle-a.tilt)>3||Math.abs(side.offset)>2.5)remarks.push('侧面玻璃位置或角度需复核');
 if(mics.some(p=>!p||p.delta>1.5))remarks.push('有麦孔标记缺失或偏离');
 if(lower.some(x=>x.height===null||Math.abs(x.seam-seam)>1.5))remarks.push('颈缝位置需复核');
 if(lower.some(x=>x.floor===null||Math.abs(x.floor)>2))remarks.push('落地线相对画幅有偏移');
 if(byGlass!==null&&Math.abs(byGlass-seam)>2)remarks.push('按屏幕直径反算，底部比例需调整');
 return {screenContentScored:false,ignoredCenterRadius:stats(limit),ring,mics,lower,side,
 rearY:rear.length?stats(med(rear)):null,bodyByGlass:byGlass,referenceBody:stats(seam),remarks,
 physicalVerified:false};
}
if(typeof module!=='undefined')module.exports={inspectSheet};
