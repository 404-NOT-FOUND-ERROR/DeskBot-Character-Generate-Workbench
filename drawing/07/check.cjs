'use strict';
// Public file-to-metrics entry point. Never resizes, crops or writes artwork.
const fs=require('node:fs'),{PNG}=require('pngjs');
const paperMetrics=require('./inspect.js'),params=require('./plates/rows.json');
try {
 const b=fs.readFileSync(process.argv[2]);
 if(b.length<24||Math.max(b.readUInt32BE(16),b.readUInt32BE(20))>8192)throw Error('请用 940–8192 像素的正方形原图');
 const a=paperMetrics(PNG.sync.read(b),params);
 process.stdout.write(JSON.stringify(a));
}catch(e){process.stderr.write(String(e.message));process.exitCode=1}
