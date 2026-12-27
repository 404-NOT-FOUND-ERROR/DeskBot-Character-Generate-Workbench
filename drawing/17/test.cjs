'use strict'
// Offline regression test and allow-list for the portable review folder.
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const {parseHTML}=require('linkedom')
const ROOT=path.resolve(__dirname,'../..')
const read=name=>fs.readFileSync(path.resolve(__dirname,name),'utf8')
const {window}=parseHTML(read('index.html'))
const doc=window.document
if(process.argv.includes('--files'))doc.documentElement.removeAttribute('data-assets')
const published=doc.documentElement.dataset.assets==='github'
const remote=new Set()
const publication=published?JSON.parse(read('publication.json')):null
const release='https://github.com/404-NOT-FOUND-ERROR/DeskBot-Character-Generate-Workbench/releases/download/s17-wishlab-1/'
const hashes=new Map(published?read('../../docs/S17-WishLab-SHA256SUMS.txt').trim().split(/\r?\n/).map(row=>{
  const [hash,file]=row.split('  ')
  assert.match(hash,/^[a-f0-9]{64}$/)
  return [file,hash]
}):[])
new Function('window','document',read('data.js')+'\n'+read('studio.js'))(window,doc)
const $=id=>doc.getElementById(id)
const data=window.S17Review
const files=new Set(['drawing/17/index.html'])
function track(v) {
  if(!v)return
  if(/^https?:\/\//.test(v)){
    assert.ok(published&&v.startsWith(release)&&hashes.has(v.slice(release.length)),v)
    remote.add(v)
    return
  }
  if(v.startsWith('#')){assert.ok($(v.slice(1)),v);return}
  assert.ok(!/^(?:[a-z]+:|[\\/])/i.test(v),v)
  const file=path.resolve(__dirname,decodeURI(v.split(/[?#]/)[0]))
  const rel=path.relative(ROOT,file).split(path.sep).join('/')
  assert.ok(rel!==''&&!rel.startsWith('..')&&!path.isAbsolute(rel),v)
  files.add(rel)
}
function collect(node=doc) {
  for(const e of node.querySelectorAll('a[href],link[href],[src]'))track(e.getAttribute('href')||e.getAttribute('src'))
}
function media(v) {
  if(typeof v==='string'&&/\.(?:png|json|html|svg|glb|stl|blend|zip|3mf)$/i.test(v))track(v)
  else if(typeof v==='object'&&v)Object.values(v).forEach(media)
}
function click(id,key){
  const btn=$(id).querySelector('[data-key="'+key+'"]')
  assert.ok(btn,id+'/'+key)
  btn.click()
  assert.equal(btn.getAttribute('aria-pressed'),'true')
  assert.equal($(id).querySelectorAll('[aria-pressed="true"]').length,1)
}
const keys=id=>Array.from($(id).querySelectorAll('button'),b=>b.dataset.key)
assert.deepEqual([data.roles.length,data.cases.length,data.passed,data.records.length,data.shots],[8,31,11,13,14])
assert.equal(data.cases.filter(c=>c.accepted).length,data.passed)
assert.equal(data.records.filter(r=>r.stage==='已试切').length,8)
assert.equal(keys('chooser')[0],'ember-fold')
assert.equal($('name').textContent,data.roles.find(r=>r.id==='ember-fold').title)
assert.equal(keys('cameras').length,5)
assert.equal(keys('assemblyTabs').length,7)
assert.equal(keys('stages').length,3)
assert.equal(keys('models').length,2)
assert.equal(keys('drawOptions').length,5)
assert.equal(keys('lessonTabs').length,5)
assert.equal($('download').getAttribute('href'),data.crest.files.kit)
assert.equal($('goBlend').getAttribute('href'),data.crest.files.blend)
assert.equal(data.crest.decision.upper_check.accepted,true)
if(published){
  assert.equal(hashes.get('DeskBot-S17-Workbench.zip'),publication.workbench)
  for(const r of [...data.roles,data.crest]){
    const copies=publication.kits[r.id]
    assert.equal(copies.source,r.files.sha,r.id)
    assert.equal(hashes.get(r.id+'-A1mini.zip'),copies.public,r.id)
    assert.equal(r.files.kit,release+r.id+'-A1mini.zip')
    assert.equal(JSON.parse(read(r.files.set)).role.title,r.role.title)
  }
}
assert.deepEqual(data.crest.detail.magnet,data.roles.find(r=>r.id==='ember-fold').detail.magnet)
media(data.crest.media);media(data.crest.files)
for(const t of keys('assemblyTabs')){click('assemblyTabs',t);track($('assembly').getAttribute('src'))}
for(const t of keys('stages')){click('stages',t);assert.equal($('second').getAttribute('src'),data.crest.media[t])}
collect()
click('editions','base')
assert.equal($('editions').hidden,false)
collect()
for(const r of data.roles){
  click('samples',r.id)
  assert.equal($('editions').hidden,r.id!=='ember-fold')
  assert.equal($('name').textContent,r.title)
  assert.equal($('download').getAttribute('href'),r.files.kit)
  assert.equal($('goBlend').getAttribute('href'),r.files.alt||r.files.blend)
  assert.equal($('identity').getAttribute('href'),r.files.set)
  assert.equal($('first').getAttribute('src'),r.media.intent)
  for(const k of keys('stages')){
    click('stages',k)
    assert.equal($('second').getAttribute('src'),(k==='intent45'&&r.media.enhanced)||r.media[k])
    track($('second').getAttribute('src'))
  }
  for(const k of keys('drawOptions')){
    click('drawOptions',k);track($('art').getAttribute('src'))
    assert.equal($('art').getAttribute('src'),$('artOpen').getAttribute('href'))
    if(k==='final')assert.equal($('art').getAttribute('src'),data.cases.find(c=>c.id===r.id).candidate)
  }
  for(const a of keys('models')){
    click('models',a)
    for(const k of keys('cameras')){
      click('cameras',k)
      for(const id of ['viewRef','viewMesh'])track($(id).getAttribute('src'))
      const row=k==='holdout'?r[a].holdout.oblique_iou:r[a].orthos[k].iou
      assert.ok($('scores').textContent.includes((row*100).toFixed(1)+'%'))
      assert.ok($('overlay').querySelectorAll('polygon').length>=2)
    }
  }
  for(const k of keys('assemblyTabs')){
    click('assemblyTabs',k)
    track($('assembly').getAttribute('src'))
  }
  collect();media(r.media);media(r.files)
}
for(const k of keys('lessonTabs')){
  click('lessonTabs',k)
  assert.equal($('lessonBody').querySelectorAll('img').length,3)
  collect($('lessonBody'))
}
for(const k of keys('archiveTabs')){
  click('archiveTabs',k)
  const list=keys('attempts')
  assert.ok(list.length>0)
  if(k==='rejected')assert.equal(list.length,20)
  if(k==='all'){
    assert.equal(list.length,data.cases.length)
    for(const id of list){
      click('attempts',id)
      const c=data.cases.find(c=>c.id===id)
      assert.equal($('caseDetail').querySelector('img').getAttribute('src'),c.sheet)
      assert.ok($('caseDetail').textContent.includes(c.sha.slice(0,12)))
      collect($('caseDetail'))
    }
  }
}
for(const v of ['9','87','52']){
  $('slider').value=v
  $('slider').dispatchEvent(new window.Event('input'))
  assert.equal($('compare').style.getPropertyValue('--pct'),v+'%')
}
const all=Array.from(files).sort()
const missing=all.filter(f=>!fs.existsSync(path.resolve(ROOT,f))||!fs.statSync(path.resolve(ROOT,f)).isFile())
assert.deepEqual(missing,[])
if(published)assert.deepEqual([...hashes.keys()].filter(k=>!remote.has(release+k)),['DeskBot-S17-Workbench.zip'])
if(process.argv.includes('--files'))console.log(JSON.stringify(all))
else console.log('8 款样件 · 9 个工艺包 · 31 张原稿 · 13 组回投 · 5 个迭代案例 · '+all.length+' 个本地文件 · '+remote.size+' 个发布文件通过检查')
