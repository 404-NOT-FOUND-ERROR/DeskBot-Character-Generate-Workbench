'use strict';
// Project the entire face as one material. The CAD render is a source pass and is never a drawing input.
const {PNG}=require('pngjs');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const sha=buf=>crypto.createHash('sha256').update(buf).digest('hex');
const color=[26,31,38];
const revision='s17-unified-window-1';
function raster(n,projection,polys,samples=4){
 const result=new Uint8Array(n*n);
 const scale=n/projection.size;
 const pp=polys.map(poly=>poly.map(([x,y])=>[x*scale,y*scale]));
 const lows=pp.flat(),ys=lows.map(p=>p[1]);
 for(let iy=Math.max(0,Math.floor(Math.min(...ys)*samples));iy<Math.min(n*samples,Math.ceil(Math.max(...ys)*samples));iy++){
  const row=(iy+.5)/samples,spans=[];
  for (const poly of pp) {
   const xx=[];
   for(let i=0;i<poly.length;i++){
    const [x,y]=poly[i],[u,v]=poly[(i+1)%poly.length];
    if((y>row)!==(v>row))xx.push(x+(u-x)*(row-y)/(v-y));
   }
   xx.sort((a,b)=>a-b);
   assert.equal(xx.length%2,0);
   for(let i=0;i<xx.length;i+=2)spans.push([Math.ceil(xx[i]*samples-.5),Math.ceil(xx[i+1]*samples-.5)]);
  }
  spans.sort((a,b)=>a[0]-b[0]);
  let until=0;
  for(const [a,b] of spans){
   const off=n*Math.floor(iy/samples);
   for(let j=Math.max(until,a);j<Math.min(n*samples,b);j++)result[off+Math.floor(j/samples)]++;
   until=Math.max(b,until);
  }
 }
 return result;
}
function windowMask(n,p,samples=4){
 assert.equal(p.rim.length,1152);
 assert.equal(p.mic.length,2);
 return raster(n,p,[p.rim,p.glass,...p.mic.map(m=>m.rim)],samples);
}
function material(raw,p){
 assert.equal(sha(raw),p.render_sha256);
 const out=PNG.sync.read(raw),n=p.size;
 assert.equal(out.width,n);assert.equal(out.height,n);
 const coverage=windowMask(n,p);
 const keep=new PNG({width:n,height:n});
 for(let i=0;i<coverage.length;i++){
  const w=coverage[i]/16;
  for(let c=0;c<3;c++){
   out.data[4*i+c]=Math.round(w*color[c]+(1-w)*out.data[4*i+c]);
   keep.data[4*i+c]=Math.round(w*255);
  }
  keep.data[4*i+3]=255;
 }
 const ref=PNG.sync.write(out);
 assert.notEqual(sha(ref),p.render_sha256);
 return {ref,mask:PNG.sync.write(keep)};
}
// Opening the forehead is the only exception to the fixed material. Use screen millimetres,
// not a rectangular slot in the image. The front side bands and the two port footprints stay fixed.
const brow={halfWidth:26.5,bottom:16.6};
function screenPoint(p,x,y){
 const pos=p.glass_center_mm.map((e,i)=>e+p.screen_right[i]*x+p.screen_up[i]*y).concat(1);
 const q=p.camera.P.map(row=>row.reduce((a,v,i)=>a+v*pos[i],0));
 return [q[0]/q[2],q[1]/q[2]];
}
function lock(n,p){
 const w=brow.halfWidth,lo=brow.bottom;
 const head=[[-w,lo],[w,lo],[w,40],[-w,40]].map(a=>screenPoint(p,...a));
 const allowed=raster(n,p,[head],1),window=windowMask(n,p),mics=raster(n,p,p.mic.map(m=>m.rim),8);
 for(let i=0;i<window.length;i++){
  if(mics[i] && allowed[i])throw Error('Forehead crossed protected side band');
  if(allowed[i])window[i]=0;
 }
 return window;
}
function alphaMask(p,raw){
 const n=p.size,guard=lock(n,p),out=new PNG({width:n,height:n});
 const src=PNG.sync.read(raw);
 for(let i=0;i<guard.length;i++){
  const a=4*i;
  out.data[a]=out.data[a+1]=out.data[a+2]=255;
  out.data[a+3]=guard[i]>0?255:0;
 }
 // Keep the center of the short dark joint on the source. No horizontal stripe on the background.
 const cy=Math.round(p.joint_px[1]),cx=Math.round(p.joint_px[0]);
 for(const dir of [-1,1]){
  let prev=null;
  for(let x=cx;x>=0&&x<n;x+=dir){
   let y0=cy,val=Infinity;
   for(let y=cy-3;y<=cy+7;y++){
    let v=0;
    for(let dx=-3;dx<=3;dx++){
     const i=4*(y*n+x+dx);
     v+=Math.max(src.data[i],src.data[i+1],src.data[i+2])/7;
    }
    if(v<val){val=v;y0=y;}
   }
   if(val>92)break;
   if(prev!==null)y0=Math.max(prev-1,Math.min(prev+1,y0));
   prev=y0;
   for(let j=y0-1;j<=y0+1;j++)out.data[4*(j*n+x)+3]=255;
  }
 }
 return PNG.sync.write(out);
}
module.exports={sha,revision,raster,color,windowMask,material,lock,screenPoint,alphaMask,brow};
