/* The four CAD views share a coordinate system. Derive the editing region from
   the measured empty scanlines and the original front window. Never edit artwork. */
const fs=require('fs'),path=require('path'),assert=require('assert/strict');
const {PNG,root,hash,read,create}=require('../06/guide.cjs');
const d=path.join(root,'drawing/07/plates');
const src=JSON.parse(read('drawing/s17/proof.json')),rim=JSON.parse(read('drawing/06/rim.json'));
const take=name=>{const b=read('drawing/s17/'+name);assert.equal(hash(b),src.files[name]);return PNG.sync.read(b)};
const M=912,W=2*M,views=src.order;
const primary=[take('core.png'),take('rear.png')],labels=[take('core-classes.png'),take('rear-classes.png')];
const windowPixels=PNG.sync.read(create().files['mask-with-glass.png']).data;
const output={},panels={};
const blank=(w=W,h=W)=>({width:w,height:h,data:Buffer.alloc(w*h*4)});
const put=(o,i,r,g,b,a=255)=>{const v=o.data;v[4*i]=r;v[4*i+1]=g;v[4*i+2]=b;v[4*i+3]=a};
const rgba=g=>[g,g,g,255];
const sheet={},rows=[],seams=[];
for(const name of ['original','input','mask','preview','fixed','line','matte'])sheet[name]=blank();
for(const [v,name] of views.entries()){
 const b=v>>1,c=v%2,lo=c*M,offset=b*M,view=primary[b].data,cls=labels[b].data;
 const head=src.measurements[name].head,body=src.measurements[name].body;
 const y0=Math.round(src.table_px-head.raster_xz[1]*src.px_per_mm),y1=Math.round(src.table_px-body.raster_xz[3]*src.px_per_mm);
 assert(y0<y1&&Math.abs((y1-y0)/src.px_per_mm-src.physicalGap)<1/src.px_per_mm);
 seams.push({name,first:y0,endExclusive:y1,globalStart:y0+offset,globalEnd:y1+offset});
 const runs=[];
 for(let y=0;y<M;y++){
  const start=(y*W+lo)*4;
  let l=M,r=-1;
  for(let x=0;x<M;x++)if(cls[start+x*4]>127||cls[start+x*4+1]>127){l=Math.min(l,x);r=x}
  if(y>=y0&&y<y1)assert.equal(r,-1);
  runs.push(r>=l?[l,r]:null)
 }
 rows.push(runs);
 const top=runs.findIndex(z=>z!==null);
 const hit=(x,y)=>runs[y]&&runs[y][0]<=x&&x<=runs[y][1];
 for(let y=0;y<M;y++)for(let x=0;x<M;x++){
  const k=((y*W+lo+x)*4),i=(offset+y)*W+lo+x;
  const f=v===0&&windowPixels[k+3]>127,split=y>=y0&&y<y1;
  const inside=!!hit(x,y),edge=inside&&(!hit(x-1,y)||!hit(x+1,y)||!hit(x,y-1)||!hit(x,y+1));
  const rgb=[view[k],view[k+1],view[k+2]];
  put(sheet.original,i,...rgb);
  if(split)assert(Math.min(...rgb)>249,'unexpected solid at the rotational gap');
  if(f||split)put(sheet.fixed,i,...rgb);
  put(sheet.mask,i,255,255,255,(f||split)?255:0);
  if(f)put(sheet.preview,i,9,95,85);
  else if(split)put(sheet.preview,i,220,109,35);
  else put(sheet.preview,i,...rgba(edge?106:inside?237:255));
  // A uniform, unperforated proxy is derived from the original projected scanline
  // for views whose openings are cut only after fitting. No body scaling.
  if(f){for(const n of ['input','line','matte'])put(sheet[n],i,...rgb)}
  else if(!inside){for(const n of ['input','line','matte'])put(sheet[n],i,255,255,255)}
  else{
   const [l,r]=runs[y],u=(x-l)/Math.max(1,r-l),d=Math.min(x-l,r-x),bodyPart=y>=y1;
   const t=(y-(bodyPart?y1:top))/(bodyPart?src.table_px-y1:y0-top);
   const shade=Math.max(0,Math.min(1,.99-.18*(2*u-1)**2-.13*u-.13*t-.1*Math.exp(-d/5)));
   const color=(bodyPart?[225,234,228]:[229,239,235]).map(val=>Math.round(shade*val));
   put(sheet.input,i,...(v===0?rgb:color));
   put(sheet.line,i,...rgba(edge?80:253));
   put(sheet.matte,i,...color)
  }
 }
}
for(const [k,value] of Object.entries(sheet)){
 output[k+'.png']=PNG.sync.write(value);
 if(['input','mask','original'].includes(k))for(const [v,name] of views.entries()){
  const pic=blank(M,M);
  for(let y=0;y<M;y++){const j=(((v>>1)*M+y)*W+v%2*M)*4;value.data.copy(pic.data,y*M*4,j,j+4*M)}
  output[name+'-'+k+'.png']=PNG.sync.write(pic)
 }
}
fs.mkdirSync(d,{recursive:true});
for(const [k,p] of Object.entries(output)){
 const file=path.join(d,k);
 if(fs.existsSync(file)&&hash(fs.readFileSync(file))!==hash(p))throw Error('Different template at '+file);
 fs.writeFileSync(file,p)
}
let frontKeepPixels=0;
for(let i=3;i<windowPixels.length;i+=4)frontKeepPixels+=Number(windowPixels[i]>127);
const record={source:src.source,sha256:src.hashes,cell:M,views,scale:src.px_per_mm,axis:src.axis_px[0],table:src.table_px,glass:rim.slope_deg,seams,rawGapMm:src.physicalGap,frontKeepPixels,alpha:'0 edit / 255 retain',files:Object.fromEntries(Object.entries(output).map(([k,b])=>[k,hash(b)]))};
fs.writeFileSync(path.join(d,'record.json'),JSON.stringify(record,null,2));
fs.writeFileSync(path.join(d,'rows.json'),JSON.stringify({rows}));
console.log(seams);
