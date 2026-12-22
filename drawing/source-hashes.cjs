'use strict';
const path=require('node:path'),fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'), core=require('../assets/core.json');
const digest=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
module.exports=function checkSource(hashes) {
 const expected={[core.source]:core.source_sha256,'s17.npz':core.s17_npz_sha256,'s17_internals.npz':core.internals_sha256};
 assert.deepEqual(hashes,expected);
 for(const name of ['s17.npz','s17_internals.npz'])assert.equal(digest(path.join(root,'assets',name)),expected[name]);
 const file=process.env.DESKBOT_CORE_BLEND||path.resolve(root,'..',core.source);
 if(process.env.DESKBOT_CORE_BLEND||fs.existsSync(file)||process.env.DESKBOT_STRICT_SOURCE==='1'){
  assert.equal(digest(file),expected[core.source],'S17 source differs');
  console.log('Verified original S17 Blender file and both exported meshes');
 }else console.log('Verified both exported S17 meshes. Original CAD not present. Set DESKBOT_CORE_BLEND for full source verification.');
};
