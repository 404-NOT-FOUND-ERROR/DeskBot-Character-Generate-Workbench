/* Read only two-view paper coordinates. The only screen samples used for fitting
   are on an annulus around the glass/trim boundary. Never register to the feet. */
function inspectSheet(pixels,w,h,a,base){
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
 // The real recessed openings are pale, particularly in the projected reference.
 // Compare small patches with the actual source bevel before falling back to dark dots.
 function bevel(m){
  if(!base)return null;
  const x=-m.origin[0],z=m.origin[2],template=[];
  for(let j=-6;j<=6;j++)for(let i=-6;i<=6;i++){
   const idx=4*((Math.floor((139-z)*6)+j)*1824+Math.floor((76+x)*6)+i);
   template.push((base[idx]+base[idx+1]+base[idx+2])/3)
  }
  const avg=template.reduce((a,b)=>a+b,0)/template.length;
  const u=template.map(v=>v-avg),norm=u.reduce((a,b)=>a+b*b,0);
  let best=.73,point=null;const peaks=[];
  for(let X=col(x-2.7);X<=col(x+2.7);X++)for(let Y=row(z+2.7);Y<=row(z-2.7);Y++){
   let sum=0,sq=0,dot=0,k=0;
   for(let j=-6;j<=6;j++)for(let i=-6;i<=6;i++){
    const v=grey(0,X+Math.round(i*sx/6),Y+Math.round(j*sy/6));
    sum+=v;sq+=v*v;dot+=u[k++]*v;
   }
   const energy=sq-sum*sum/k;
   if(!(sum/k>120&&energy>k*20))continue;
   const score=dot/Math.sqrt(norm*energy);
   if(score>.65)peaks.push([x0(X),z0(Y),score]);
   if(score>best){best=score;point={x:stats(x0(X)),z:stats(z0(Y)),delta:stats(Math.hypot(x0(X)-x,z0(Y)-z)),method:'source patch',correlation:stats(score)}}
  }
  return point&&!peaks.some(([i,j,s])=>s>best-.07&&Math.hypot(i-point.x,j-point.z)>1.25)?point:null
 }
 const mics=a.frame.mic.map(m=>bevel(m)||mark(m));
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
   const z=z0(j),expected=gy-T*(z-gz);
   // Only the visible, sloping outer edge. The glass itself is occluded in profile.
   if(z>=52&&z<=86)for(let i=W-1;i>=2;i--){
    if(grey(1,i,j)<239&&grey(1,i-1,j)<239&&grey(1,i-2,j)<239){
     const edge=x0(i)+.5/sx;
     if(Math.abs(edge-expected)<4)projected.push([z,edge]);
     break;
    }
   }
   if(Math.abs(z-elevation)<.55)for(let i=0;i<W;i++)if(grey(1,i,j)<227){rear.push(x0(i));break}
 }
 let side=null;
 if(projected.length>sy*29){
   const n=projected.length,mean=f=>projected.reduce((t,[z,x])=>t+f(z,x),0)/n;
   const z0=mean(z=>z),x0=mean((z,x)=>x);
   const slope=mean((z,x)=>(x-x0)*(z-z0))/mean(z=>(z-z0)**2);
   if(mean((z,x)=>Math.abs(x-x0-slope*(z-z0)))<.32)side={type:'visible rim only',angle:stats(-Math.atan(slope)*180/Math.PI),x:stats(x0+slope*(gz-z0)),offset:stats(x0+slope*(gz-z0)-gy)}
 }
 const byGlass=ring&&lower[0].height!==null?stats(lower[0].height*a.diameter/ring.diameter):null;
 const remarks=[];
 if(!ring)remarks.push('玻璃边缘无法稳定定位');
 else if(Math.abs(ring.diameter-a.diameter)>1.5||ring.offset>1.5)remarks.push('玻璃外圈偏离底图');
 if(!side)remarks.push('未能确认足够长的侧面前缘');
 else if(Math.abs(side.angle-a.tilt)>3||Math.abs(side.offset)>2.5)remarks.push('侧面前缘位置或角度需复核');
 if(mics.some(p=>!p))remarks.push('部分麦孔在图上无法确认');
 if(mics.some(p=>p&&p.delta>1.5))remarks.push('麦孔图像标记偏离参考位置');
 if(lower.some(x=>x.height===null||Math.abs(x.seam-seam)>1.5))remarks.push('颈缝位置需复核');
 if(lower.some(x=>x.floor===null||Math.abs(x.floor)>2))remarks.push('落地线相对画幅有偏移');
 if(byGlass!==null&&Math.abs(byGlass-seam)>2)remarks.push('按屏幕直径反算，底部比例需调整');
 return {screenContentScored:false,ignoredCenterRadius:stats(limit),ring,mics,lower,side,
 rearY:rear.length?stats(med(rear)):null,bodyByGlass:byGlass,referenceBody:stats(seam),remarks,
 physicalVerified:false};
}
// Same camera frame. No fitting, content warping or repositioning. The heatmap is a
// diagnostic overlay only and is never applied to either generated source file.
function projectionCheck(im,base,c,paint=null){
 const {width:w,height:h,data:p}=im,{classes,a}=base,info=inspectSheet(p,w,h,a,base.core);
 const W=1824,H=912,stats=[],split=Math.round((139-info.referenceBody)*6);
 const radius=info.ignoredCenterRadius**2,cos=Math.cos(a.tilt*Math.PI/180);
 for(let view=0;view<2;view++){
  const pair=['head','body'].map(part=>({view:view?'profile':'front',part,required:0,uncovered:0,extra:0,overflow:0}));
  const visible=new Uint8Array(H);
  for(let y=0;y<H;y++){
   const row=Math.floor((y+.5)*h/H),row0=y*W+view*H,s=pair[y>=split?1:0];
   const dz=((139-(y+.5)/6-a.screen[2])/cos)**2;
   for(let x=0;x<H;x++){
    const k=(row*w+Math.floor((view*H+x+.5)*w/W))*4;
    visible[x]=((255-Math.min(p[k],p[k+1],p[k+2]))*p[k+3]>19*255)?1:0;
    if(!view&&dz+((x+.5)/6-76+a.screen[0])**2<radius)visible[x]=1;
   }
   let l=H,r=-1;
   for(let x=1;x<H-1;x++)if(visible[x]&&visible[x-1]&&visible[x+1]){l=Math.min(l,x-1);r=x+1}
   for(let x=0;x<H;x++){
    const i=row0+x,j=i*4,required=classes[j]>127||classes[j+1]>127;
    let flag=0;
    if(required){
     s.required++;
     if(x<l||x>r){s.uncovered++;flag=1}
    }else if(visible[x]&&x>=l&&x<=r){
     s.extra++;
     if(!c.zones[i]){s.overflow++;flag=2}
    }
    if(paint&&flag){
      paint[j]=flag===1?0:240;paint[j+1]=flag===1?133:38;paint[j+2]=flag===1?239:79;paint[j+3]=210;
    }
   }
  }
  for(const s of pair){
   s.coveredPct=+(100*(1-s.uncovered/s.required)).toFixed(2);
   s.overflowMm2=+(s.overflow/36).toFixed(2);
   if(s.overflow>360)info.remarks.push((view?'侧面':'正面')+(s.part==='head'?'头部':'底座')+'超出建议区');
   if(s.uncovered>180)info.remarks.push((view?'侧面':'正面')+(s.part==='head'?'头部':'底座')+'未包住部分原件投影');
   stats.push(s);
  }
 }
 return {width:w,height:h,...info,projection:stats};
}
if(typeof module!=='undefined')module.exports={inspectSheet,projectionCheck};
