'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {material,sha,color,revision,alphaMask,brow}=require('../window.cjs');
const base=path.resolve(__dirname,'../14');
const read=f=>fs.readFileSync(path.join(base,f));
const put=(f,b)=>fs.writeFileSync(path.join(__dirname,f),b);
const geom=read('projection.json'),p=JSON.parse(geom);
const cad=JSON.parse(read('../../assets/core.json'));
assert.equal(p.sha256,cad.source_sha256);
assert.equal(p.vertices,465461);
assert.equal(p.camera.azimuth,45);
assert.equal(p.camera.elevation,0);
const raw=read('S17-right-front-45.png');
const {ref,mask}=material(raw,p);
const name='S17-window-45.png';
put(name,ref);
put('window-coverage.png',mask);
const alpha=alphaMask(p,raw);
put('S17-keep-45.png',alpha);
put('reference.json',JSON.stringify({
 policy:revision,reference:name,sha256:sha(ref),color,coverage_sha256:sha(mask),
 alpha_sha256:sha(alpha),brow,alpha:'S17-keep-45.png',alpha_semantics:'opaque_keep',
 cad_sha256:p.sha256,projection_sha256:sha(geom),render_sha256:p.render_sha256,
 camera:p.camera,views:1,native_mask:false,dispatch:false
},null,2)+'\n');
console.log('Prepared',name,sha(ref));
