'use strict'
// Exercise the published reader without a local job, slicer, device or browser.
const assert=require('node:assert/strict')
const {readFileSync}=require('node:fs')
const path=require('node:path')
const {createHash}=require('node:crypto')
const {gunzipSync}=require('node:zlib')
const raw=p=>readFileSync(path.join(__dirname,p))
const sha=p=>createHash('sha256').update(raw(p)).digest('hex')
const json=p=>JSON.parse(raw('evidence/'+p+'.json'))
function variable(file,key){
  const text=raw(file).toString().trim()
  const prefix='window.'+key+'='
  assert.ok(text.startsWith(prefix)&&text.endsWith(';'))
  return JSON.parse(text.slice(prefix.length,-1))
}
const bench=json('bench'),role=json('set'),alignment=json('alignment'),colors=json('inks')
const source=json('model'),photos=json('photos'),check=json('public-scene'),mesh=json('mesh')
const seating=json('seating'),replay=json('replay'),variants=json('selection'),manifest=json('assembly/manifest')
const records=Object.fromEntries(raw('../../docs/S17-Ember-SHA256SUMS.txt').toString().trim().split(/\r?\n/).map(s=>{
  const [h,p]=s.split('  ')
  assert.match(h,/^[a-f0-9]{64}$/)
  return [p,h]
}))
assert.equal(Object.keys(records).length,6)
assert.deepEqual(variable('data.js','EMBER'),{...bench,kit:false})
assert.equal(bench.id,role.id)
assert.equal(bench.id,'s17-'+bench.stl.slice(0,16))
assert.equal(bench.hardware_verified,false)
assert.equal(records['Ember-S17-geometry.glb'],source.result)
assert.equal(records['Ember-S17.blend'],check.public)
assert.equal(records['00-calibration.3mf'],json('calibration').slice.projects[0].sha256)
assert.equal(records[colors.project],colors.sha256)
for(const href of [bench.package_url,bench.color.url]){
  const url=new URL(href)
  assert.equal(url.origin,'https://github.com')
  assert.ok(url.pathname.includes('/releases/download/s17-ember-18/')&&records[path.basename(url.pathname)])
}
assert.ok(records['Ember-S17.html'])
assert.equal(source.source,bench.source)
assert.equal(source.after.faces,source.before.faces-source.deleted_zero_area)
assert.ok(source.identical_retained_ordered_triangles&&source.watertight&&source.winding_consistent)
for(const [folder,metrics] of [['raw',bench.raw],['assembly',bench.fit]]){
  const audit=json(folder+'/projection-audit')
  assert.ok(audit.passed)
  assert.equal(audit.submitted,source.result)
  assert.equal(audit.mean,metrics.orthos)
  assert.equal(audit.holdout.oblique_iou,metrics.intent)
  for(const side of ['front','left','right','back','intent45']){
    assert.ok(raw('media/'+(folder==='raw'?'raw':'clay')+'-'+side+'.png').length>1000)
  }
}
assert.equal(seating.script,sha('../../studio/turn_seating.py'))
assert.equal(seating.stl,bench.stl)
assert.ok(seating.passed&&seating.orientation.reversed.usb_keepout_mm3>0)
assert.ok(!seating.orientation.self_keying&&seating.orientation.regular.usb_keepout_mm3===0)
assert.ok(variants.variants[variants.selected].seat_passed&&bench.seat.lower>=1)
assert.equal(manifest.min_wall_sample_mm,bench.wall)
assert.deepEqual(manifest.sha256,role.parts)
assert.deepEqual(role.parts,replay.parts)
assert.equal(replay.runs.length,2)
for(const [p,h] of Object.entries(replay.production))assert.equal(sha('../../'+p),h,p)
for(const r of replay.runs)assert.ok(r.pass_digital&&r.matching_parts===8&&r.part_set===bench.stl&&r.geometry===source.result)
assert.equal(sha('media/mesh.js'),mesh.sha256)
assert.equal(mesh.source,photos.assembly)
assert.equal(photos.assembly,check.source)
assert.equal(check.public,alignment.assembly_sha256)
assert.ok(check.reopened&&alignment.alignment_ok&&alignment.shell_object_match)
assert.deepEqual(check.animation_frames,Object.keys(alignment.timeline))
assert.equal(Object.keys(alignment.original_component_alignment).length,18)
const original=JSON.parse(raw('source-check.json'))
const master=JSON.parse(raw('../../assets/core.json'))
assert.equal(original.original,master.source_sha256)
assert.equal(original.assembly,check.public)
assert.equal(original.frame,1)
assert.equal(original.maximum_world_error_mm<0.00005,true)
assert.equal(original.vertices,465461)
assert.equal(original.triangles,930213)
for(const {id,count} of master.components){
  const result=original.components[id]
  assert.equal(result.vertices,count)
  assert.equal(result.same_triangle_vertices,true)
  assert.equal(result.display_winding_reversed,id==='glass')
}
for(const [name,hash] of Object.entries(photos.photos))assert.equal(sha('media/'+name+'.png'),hash,name)
const model=variable('media/mesh.js','DESK_MESH')
assert.equal(model.parts.length,33)
assert.equal(gunzipSync(Buffer.from(model.data,'base64')).length,model.bytes)
assert.equal(colors.spools,sha('media/spools.js'))
assert.equal(colors.top,sha('media/plate.png'))
assert.deepEqual(colors.geometry,role.parts)
assert.equal(colors.program,sha('color_trial.py'))
const packet=variable('media/spools.js','EMBER_INKS')
assert.equal(packet.project,colors.sha256)
assert.deepEqual(packet.colors,colors.swatches)
let total=0
for(const [name,section] of Object.entries(packet.facets)){
  const part=model.parts.find(p=>p.id===name)
  assert.equal(part.sha256,role.parts[name])
  assert.equal(part.sha256,section.sha256)
  assert.equal(part.f[1],3*section.count)
  const histogram=[0,0,0,0]
  const labels=Buffer.from(section.data,'base64')
  assert.equal(labels.length,Math.ceil(section.count/4))
  for(let i=0;i<section.count;i++)histogram[(labels[i>>2]>>(2*(i%4)))&3]++
  assert.deepEqual(histogram,colors.facets[name])
  total+=section.count
}
assert.equal(total,colors.panels)
assert.equal(json('recognition-simulation').tests.length,bench.tests)
for(const part of ['ember','sprig','dew-wide']){
  const folder='inputs/web18-'+part+'/'
  const info=JSON.parse(raw(folder+'handoff.json'))
  assert.ok(JSON.parse(raw(folder+'gate.json')).passed)
  assert.equal(sha(folder+'intent.png'),info.excluded_45)
  assert.equal(sha(folder+'four.zip'),info.zip_sha256)
  assert.equal(new Set(info.orthos.map(o=>o.sha256)).size,4)
  for(const o of info.orthos){
    assert.equal(o.sha256,sha(folder+o.file))
    assert.notEqual(o.sha256,info.excluded_45)
  }
}
console.log('PASS Ember, 3 drawing packs, 5 cameras, 2 replays, 18 original parts and '+total+' colored facets')
