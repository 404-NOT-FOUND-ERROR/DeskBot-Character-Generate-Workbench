const {PNG}=require('pngjs'),fs=require('fs'),path=require('path');
const paperMetrics=require('./inspect.js'),params=require('./plates/rows.json');
for(const id of process.argv.slice(2)){
 const d=path.join(__dirname,id),data=paperMetrics(PNG.sync.read(fs.readFileSync(path.join(d,'sheet.png'))),params);
 fs.writeFileSync(path.join(d,'metrics.json'),JSON.stringify(data,null,2));
 console.log(id,data.front,data.issues);
 for(const [name,v] of Object.entries(data.views))console.log(name,v.blankRows,v.centerDeltaMm,v.baseToSeamMm,v.rim?.deg,v.frameCoveragePct,v.maxLocalShortfallMm);
}
