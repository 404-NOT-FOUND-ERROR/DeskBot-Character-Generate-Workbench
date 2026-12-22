const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {createPlate,makeBrief}=require('./plate.js');
const root=path.resolve(__dirname,'../..');
const read=f=>fs.readFileSync(path.join(root,f),'utf8');
const hash=f=>crypto.createHash('sha256').update(f).digest('hex');
const data={a:JSON.parse(read('guides/anchors.json')),layers:JSON.parse(read('audit/rain-02-before3d/layers.json'))};
data.layers=Object.fromEntries(['front','left'].map(k=>[k,{core:data.layers[k].core}]));
const dir=path.join(root,'jobs','rain-04');
const wish=read('drawing/archive04/wish.txt').trim();
fs.mkdirSync(dir,{recursive:true});
const write=(p,t)=>fs.writeFileSync(path.join(dir,p),t);
const {Resvg}=require('@resvg/resvg-js');
if(fs.existsSync(path.join(dir,'concept.png'))&&hash(makeBrief(wish))!==hash(fs.readFileSync(path.join(dir,'concept-prompt.txt'))))throw Error('Do not change the prompt of an archived trial.');
const receipt={renderer:'flat SVG via resvg',art_source:'guide.png',prompt:'concept-prompt.txt',agents:false,modeling:false,inputs:{},template:{},generation:{tool:'ImageGen built-in',reference:['guide.png'],maskSupplied:false,controlNet:false,postEdit:false}};
if(fs.existsSync(path.join(dir,'concept.png')))receipt.output_sha256=hash(fs.readFileSync(path.join(dir,'concept.png')));
for(const src of ['guides/anchors.json','audit/rain-02-before3d/layers.json','drawing/archive04/wish.txt','drawing/archive04/plate.js'])receipt.inputs[src]=hash(read(src));
for(const mode of ['base','edge','protect','ignore','guide','overlay']){
 const svg=createPlate(data,{},[],mode);
 const png=new Resvg(svg).render().asPng();
 if(mode==='guide'&&fs.existsSync(path.join(dir,'concept.png'))&&hash(png)!==hash(fs.readFileSync(path.join(dir,'guide.png'))))throw Error('An image has been created with a different template. Use a new revision.');
 write(mode+'.svg',svg);write(mode+'.png',png);receipt.template[mode]=hash(png)
}
write('concept-prompt.txt',makeBrief(wish));
receipt.prompt_sha256=hash(makeBrief(wish));
write('inputs.json',JSON.stringify(receipt,null,2));
if(fs.existsSync(path.join(__dirname,'panel.html'))){
 const esc=o=>JSON.stringify(o).replace(/</g,'\\u003c');
 const inject=(p,v,txt)=>txt.replace(p,()=>v);
 const view=read('drawing/archive04/panel.html');
 let file=inject('/*FUNCTIONS*/',read('drawing/archive04/plate.js'),view);
 file=inject('/*MEASURE*/',read('drawing/archive04/measure.js'),file);
 file=inject('/*DATA*/{}',esc(data),file);
 file=inject('/*WISH*/""',esc(wish),file);
 file=inject('/*EXAMPLE*/""',esc(fs.existsSync(path.join(dir,'concept.png'))?'data:image/png;base64,'+fs.readFileSync(path.join(dir,'concept.png')).toString('base64'):''),file);
 write('index.html',file);
}
console.log('2D only',dir,receipt.template.guide);
