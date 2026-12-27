'use strict';
// Finish the material pass for the single projected CAD reference. Never touch generated character art.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {material}=require('../window.cjs');
const bytes=k=>fs.readFileSync(path.join(__dirname,k));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const p=JSON.parse(bytes('projection.json'));
const raw=bytes('core.png');
assert.equal(sha(raw),p.render_sha256);
const {ref}=material(raw,p),name='S17-perspective.png';
fs.writeFileSync(path.join(__dirname,name),ref);
fs.writeFileSync(path.join(__dirname,'reference.json'),JSON.stringify({
 reference:name,sha256:sha(ref),cad_sha256:p.sha256,render_sha256:p.render_sha256,projection_sha256:sha(bytes('projection.json')),
 pose:p.camera,source:p.source,views:1,native_mask:false,stage:'single_perspective_intent',dispatch:false
},null,2));
