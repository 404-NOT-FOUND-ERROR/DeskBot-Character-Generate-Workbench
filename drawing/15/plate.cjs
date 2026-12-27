'use strict';
// Opaque cut-out face material, no hardware layer. Only called AFTER the raw drawing passes.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {PNG}=require('pngjs');
const {lock,color,sha,revision,windowMask}=require('../window.cjs');
const geo=require('../14/projection.json'),r=require('./reference.json');
const masks=new Map();
function plate(bytes,report){
 assert.equal(report.policy,revision);
 assert.equal(report.reference_sha256,r.sha256);
 assert.equal(report.passed,true);
 assert.equal(report.errors.length,0);
 assert.equal(sha(bytes),report.sha256);
 const img=PNG.sync.read(bytes),n=img.width;
 assert.equal(img.height,n);assert.equal(n,report.size);
 if(!masks.has(n))masks.set(n,{alpha:lock(n,geo),face:windowMask(n,geo)});
 const {alpha,face}=masks.get(n);
 // Use the uninterrupted CAD edge if there is no actual brow occlusion (e.g. a high hat).
 // A cut at the end of an unused brow lane would otherwise leave a one-pixel ledge.
 const pad=Math.ceil(n*2.5/geo.size);
 let contact=0;
 for(let i=0;i<face.length;i++){
  if(alpha[i] || face[i]!==16 || Math.max(img.data[i*4],img.data[i*4+1],img.data[i*4+2])<70)continue;
  if([-pad,pad].every(d=>face[i+d]===16 && face[i+n*d]===16
      && face[i+n*d+pad]===16 && face[i+n*d-pad]===16))contact++;
 }
 let count=0,delta=0;
 for(let i=0;i<alpha.length;i++){
  if(!face[i])continue;
  let w=alpha[i]/16;
  // Inside the optional brow area apply the same material only to the exposed blank.
  // Keep the colored foreground. Taper the subpixel transition along its own edge.
  if(!alpha[i] && !contact)w=face[i]/16;
  else if(!alpha[i]){
   const j=4*i;
   const dist=Math.max(...color.map((v,k)=>Math.abs(img.data[j+k]-v)));
   const t=Math.min(1,Math.max(0,(43-dist)/26));
   w=face[i]/16*t*t*(3-2*t);
  }
  if(alpha[i]===16)count++;
  for(let j=0;j<3;j++){
   const k=i*4+j;
   img.data[k]=Math.round(img.data[k]*(1-w)+w*color[j]);
  }
 }
 const result=PNG.sync.write(img);
 const check=PNG.sync.read(result);
 for(let i=0;i<alpha.length;i++)if(alpha[i]===16)for(let j=0;j<3;j++){
  delta=Math.max(delta,Math.abs(check.data[i*4+j]-color[j]));
 }
 assert.equal(delta,0);
 return {result,metadata:{locked_px:count,max_fixed_delta:delta,brow_contact_px:contact,sha256:sha(result)}};
}
if(require.main===module){
 const jobs=JSON.parse(fs.readFileSync(0,'utf8'));
 const records=jobs.map(job=>{
  const {result,metadata}=plate(fs.readFileSync(job.raw),job.report);
  const filename=path.resolve(job.dst);
  assert.notEqual(path.resolve(job.raw),filename);
  fs.mkdirSync(path.dirname(filename),{recursive:true});
  fs.writeFileSync(filename,result);
  return metadata;
 });
 process.stdout.write(JSON.stringify(records));
}
module.exports={plate};
