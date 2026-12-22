const {root,d,read,hash,create,PNG}=require('./guide.cjs'),fs=require('fs'),path=require('path');
const promptFor=require('./brief.js');
const {files,settings}=create(),wish=read('drawing/wish.txt').toString().trim();
const data={wish,settings,photos:{},runs:{}};
for(const k of ['input','mask','preview','core','side','fixed','outline','mask-with-glass','preview-with-glass']){
 const b=files[k+'.png'];data.photos[k]='data:image/png;base64,'+b.toString('base64');
 if(!k.startsWith('mask'))continue;
 const {data:rgba,width,height}=PNG.sync.read(b);
 const runs=[];
 for(let y=0;y<height;y++){
  const row=[];
  let p=0;
  for(let x=0;x<width/2;x++){
    const alpha=rgba[(y*width+x)*4+3];
    if(alpha!==p){row.push(x);p=alpha}
  }
  runs.push(row);
 }
 data.runs[k]=runs;
}
for(const k of ['rim','outline','glass'])files[k+'.txt']=promptFor(wish,k);
const page=read('drawing/06/page.html').toString().replace('/*BRIEF*/',()=>read('drawing/06/brief.js').toString()).replace('/*DATA*/null',()=>JSON.stringify(data).replaceAll('<','\\u003c'));
files['index.html']=page;
files['README.md']=read('drawing/06/README.md');
fs.mkdirSync(d,{recursive:true});
for(const [name,b] of Object.entries(files))fs.writeFileSync(path.join(d,name),b);
console.log('S17 | projected bezel',settings.counts,'mask sha256',hash(files['mask.png']));
