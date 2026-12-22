const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {PNG}=require('pngjs');
const {controls,layer,defaults,makeBrief,nativeBrief}=require('./plate.js');
const root=path.resolve(__dirname,'..'),d=path.join(root,'jobs/rain-05');
fs.mkdirSync(d,{recursive:true});
const read=f=>fs.readFileSync(path.join(root,f)),hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const load=(name)=>fs.readFileSync(path.join(d,name));
function put(n,buf){
 const dest=path.join(d,n);
 if(['A.png','B.png'].some(k=>fs.existsSync(path.join(d,k)))&&fs.existsSync(dest)&&!['index.html','inputs.json','check.json','report.json'].includes(n)&&hash(load(n))!==hash(buf))throw Error('Use a new trial for different inputs: '+n);
 fs.writeFileSync(dest,buf);
}
const proof=JSON.parse(read('drawing/s17/proof.json')),a=JSON.parse(read('guides/anchors.json'));
for(const [n,h] of Object.entries(proof.files)){
 const x=read('drawing/s17/'+n);if(hash(x)!==h)throw Error('Geometry layer changed '+n);put(n,x)
}
put('proof.json',read('drawing/s17/proof.json'));
const base={a,core:PNG.sync.read(load('core.png')).data,classes:PNG.sync.read(load('core-classes.png')).data};
const masks=controls(a,base.classes),w=1824,h=912;
for(const mode of ['regions','edges','overlay','mask','maskView','markup']){
 const rgba=layer(base,masks,mode);
 put(mode+'.png',PNG.sync.write({width:w,height:h,data:Buffer.from(rgba)}));
}
const wish=read('drawing/wish.txt').toString().trim();
for (const arm of ['A','B'])put(arm+'.txt',makeBrief(wish,arm==='B'));
for(const mode of ['mask','markup'])put(mode+'.txt',nativeBrief(wish,mode));
put('native-inputs.json',JSON.stringify({executed:false,endpoint:'POST /v1/images/edits',select_one_only:true,variants:['markup','mask'].map(k=>({image:'core.png',[k]:k+'.png',prompt_file:k+'.txt'}))},null,2));
const info={method:'S17 正交投影对照。A 给原件投影。B 在相同原件投影之外，加一张指示允许扩展区域的辅助图。没有专用 ControlNet 或蒙版通道。',defaults,
 controlNet:false,nativeInpaint:false,agentRuntime:false,roleMesh:false,upload3d:false,variants:{}};
for(const arm of ['A','B']){
 const inputs=arm==='A'?['core.png']:['core.png','regions.png'];
 info.variants[arm]={prompt:hash(load(arm+'.txt')),references:inputs.map(k=>[k,hash(load(k))])};
 if(fs.existsSync(path.join(d,arm+'.png')))info.variants[arm].output=hash(load(arm+'.png'));
}
put('inputs.json',JSON.stringify(info,null,2));
console.log('Verified',hash(load('core.png')),masks.boxes);
require('./bundle.cjs')({d,wish,a,proof,load,put,read,base,masks,info});
