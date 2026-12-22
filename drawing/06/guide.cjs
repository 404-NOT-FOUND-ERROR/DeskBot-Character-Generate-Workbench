const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const {PNG}=require('pngjs');
const root=path.resolve(__dirname,'../..'),d=path.join(root,'jobs/rain-06'),S=912,W=S*2,H=S;
const read=f=>fs.readFileSync(path.join(root,f)),hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const rim=require('./rim.json');
const ref=n=>{const x=read('drawing/s17/'+n);assert.equal(rim.projection[n],hash(x));return x};
const core=PNG.sync.read(ref('core.png')),classes=PNG.sync.read(ref('core-classes.png'));
assert.equal(core.width,W);assert.equal(core.height,H);assert.equal(rim.scale,6);
const raw=(w=W,h=H)=>({width:w,height:h,data:Buffer.alloc(w*h*4)});
const copy=(out,i,src,j=i)=>src.data.copy(out.data,i*4,j*4,j*4+4);
const put=(out,i,r,g,b,a=255)=>{let p=i*4;out.data[p]=r;out.data[p+1]=g;out.data[p+2]=b;out.data[p+3]=a};
const png=im=>PNG.sync.write(im);
const crop=(im,view)=>{const o=raw(S);for(let y=0;y<H;y++)im.data.copy(o.data,y*S*4,(y*W+view*S)*4,(y*W+view*S+S)*4);return o};
function projectWindow(){
 const p=rim.projected_rim_px,m=new Uint8Array(W*H);
 // Even-odd inclusion at pixel centres on the measured 3D edge projected along -Y.
 for(let row=0;row<H;row++){
  const y=row+.5,xs=[];
  for(let k=0;k<p.length;k++){
   const [x1,y1]=p[k],[x2,y2]=p[(k+1)%p.length];
   if((y1<=y)!==(y2<=y))xs.push(x1+(y-y1)*(x2-x1)/(y2-y1));
  }
  if(!xs.length)continue;
  assert.equal(xs.length,2);
  m.fill(1,row*W+Math.ceil(Math.min(...xs)-.5),row*W+Math.ceil(Math.max(...xs)-.5));
 }
 return m;
}
function outerOnly(){
 const lines=new Uint8Array(W*H),segments=[];
 for(let v=0;v<2;v++){
  const rows=[];
  for(let y=0;y<H;y++){
   let l=S,r=-1;
   for(let x=0;x<S;x++){
    const k=4*(y*W+v*S+x);
    if(classes.data[k]>127||classes.data[k+1]>127){l=Math.min(l,x);r=x}
   }
   if(r<l)continue;
   // Join just the exterior endpoints across the physical clearance. No horizontal neck stroke.
   const prev=rows.at(-1);
   if(prev&&prev[0]+1<y){
    assert(y-prev[0]<8);
    for(let j=prev[0]+1;j<y;j++){
     const f=(j-prev[0])/(y-prev[0]);
     rows.push([j,Math.round(prev[1]*(1-f)+f*l),Math.round(prev[2]*(1-f)+f*r)])
    }
    segments.push({view:v,rows:[prev[0]+1,y-1]})
   }
   rows.push([y,l,r])
  }
  const fill=new Uint8Array(H*S);
  for(const [y,l,r] of rows)fill.fill(1,y*S+l,y*S+r+1);
  for(const [y,l,r] of rows)for(let x=l;x<=r;x++){
    const k=y*S+x;
    if(!fill[k-1]||!fill[k+1]||!fill[k-S]||!fill[k+S])lines[y*W+v*S+x]=1;
  }
 }
 assert.equal(segments.length,2);return {lines,segments}
}
function create(){
 const inside=projectWindow(),{lines,segments}=outerOnly();
 const out=Object.fromEntries(['input','mask','preview','outline','fixed','mask-with-glass','preview-with-glass','markup'].map(k=>[k,raw()]));
 const counts={frontKeep:0,profileKeep:0,withGlass:0,glassOutside:0};
 for(let i=0;i<W*H;i++){
  const left=i%W<S,glass=classes.data[4*i+2]>127,keep=inside[i]===1,band=keep&&!glass,edge=lines[i]||lines[i-1]||lines[i-W];
  if(band)counts[left?'frontKeep':'profileKeep']++;
  if(glass&&!keep)counts.glassOutside++;
  if(keep)counts.withGlass++;
  const val=edge?96:255;
  put(out.outline,i,val,val,val);
  if(edge)put(out.markup,i,96,96,96);
  if(left)copy(out.input,i,core);else copy(out.input,i,out.outline);
  if(band)copy(out.fixed,i,core);
  put(out.mask,i,255,255,255,band?255:0);
  put(out['mask-with-glass'],i,255,255,255,keep?255:0);
  for(const key of ['preview','preview-with-glass']){
   const retain=key==='preview'?band:keep;
   if(retain)put(out[key],i,9,95,85);
   else if(edge)put(out[key],i,105,126,132);
   else put(out[key],i,255,255,255);
  }
 }
 assert.equal(counts.glassOutside,0);assert.equal(counts.profileKeep,0);
 for(const [x,y] of rim.mic_px)assert.equal(inside[Math.floor(y)*W+Math.floor(x)],1);
 const files={'core.png':ref('core.png'),'rim.json':read('drawing/06/rim.json')};
 for(const [n,im] of Object.entries(out))files[n+'.png']=png(im);
 files['front.png']=png(crop(out.input,0));files['front-mask.png']=png(crop(out.mask,0));
 files['side.png']=png(crop(out.input,1));
 const settings={source:rim.source,firstImage:'input.png',mask:'mask.png',alpha:'0 = repaint, 255 = preserve',outlineOnlyTest:'outline.png',sideOnly:'side.png',sideMask:null,guideBridge:segments,counts,automaticExpansion:false,modelInvoked:false,hunyuan:false};
 files['settings.json']=JSON.stringify(settings,null,2);
 return {files,settings};
}
module.exports={root,d,read,hash,create,PNG};
