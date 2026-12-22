'use strict';
const path=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const {PNG}=require('pngjs');
const root=path.resolve(__dirname,'../..'),job=process.argv[2]||'rain-09';
assert.match(job,/^[a-z][a-z0-9_-]*$/);
const out=path.join(root,'jobs',job);
function read(f){return fs.readFileSync(path.resolve(__dirname,f))}
const json=f=>JSON.parse(read(f)),opt=f=>fs.existsSync(path.resolve(__dirname,f))?json(f):null;
const url=f=>'data:image/png;base64,'+read(f).toString('base64');
const hash=f=>crypto.createHash('sha256').update(read(f)).digest('hex');
const data=txt=>JSON.stringify(txt).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/\u2028/g,'\\u2028').replace(/\u2029/g,'\\u2029');
const rec=json('plates/record.json'),params=json('plates/rows.json'),paperMetrics=require('./inspect.js');
const plates={};
for(const k of ['original','input','mask','preview','support','pose']){
 const f='plates/'+k+'.png';
 if(rec.files[k+'.png'])assert.equal(rec.files[k+'.png'],hash(f));plates[k]=url(f);
}
const history=fs.readdirSync(__dirname).filter(k=>/^v\d+$/.test(k)&&fs.existsSync(path.join(__dirname,k,'sheet.png'))).sort((a,b)=>+a.slice(1)- +b.slice(1));
const trials=history.map(id=>{
 const file=id+'/sheet.png',met=paperMetrics(PNG.sync.read(read(file)),params);
 const get=f=>opt(id+'/'+f);
 const fit=get('check/four/fit.json'),pre=get('check/preflight.json'),o=get('check/four/optical-preview.json');
 const dir='test-fit/four/shell/',m=get(dir+'manifest.json'),fid=get(dir+'fidelity.json'),report=get(dir+'report.json');
 const fitReview=get('feedback.json');
 if(fitReview){assert.equal(fitReview.sheet,hash(file));assert.equal(fitReview.model,fit.source_sha256)}
 const near=(get('diagnostics/review/surface-distance.json')||(id==='v11'?opt('../../jobs/rain-08/review/surface-distance.json'):null))?.views?.front;
 const history=id+'/test-fit/execution.jsonl';
 const events=fs.existsSync(path.join(__dirname,history))?read(history).toString('utf8').trim().split(/\r?\n/).filter(Boolean).map(x=>JSON.parse(x)):[];
 const failed=events.at(-1)?.status==='failed';
 return {id,file:url(file),hash:hash(file),met,projected:pre?.projected_diameter_mm,pre:pre?.passed,match:pre?.opposed_iou,raw:fit?.comparison,measured:o,
  near:near?near.within_2mm/near.n:null,feedback:fitReview?.suggestions||[],
  completed:failed?false:m?.geometry_validated&&m?.projection_validated,thin:m?.min_wall_sample_mm,errors:report?.errors||(failed?['分件未通过检查。']:[]),
  after:fid?.target_to_assembly,kept:fid?.raw_to_assembly_avg,pass:fid?.passed,refs:json(id+'/reference.json').inputs,body:read(id+'/prompt.txt').toString('utf8')};
});
const active=opt(path.join(out,'measured.json'))?.run||trials.at(-1).id;
const chosen=trials.find(t=>t.id===active);
if(fs.existsSync(path.join(out,'sheet.png')))assert.equal(chosen.hash,hash(path.join(out,'sheet.png')));
const p={trials,active,role:json('role.json'),plates,params,rec,window:json('../06/rim.json').projected_rim_px,brief:read(path.join(out,'views-brief.txt')).toString('utf8').split('\n').slice(1).join('\n')};
const html=read('panel.html').toString('utf8').replace('/*METRICS*/',()=>read('inspect.js').toString('utf8')).replace('/*PROJECT*/null',()=>data(p));
assert.equal(html.split('/*PREFILL*/null').length,2);
fs.mkdirSync(out,{recursive:true});
fs.writeFileSync(path.join(out,'workbench.html'),html);
console.log('四面起稿 '+job,history.length+' 稿',active,(Buffer.byteLength(html)/1048576).toFixed(1)+' MB');
