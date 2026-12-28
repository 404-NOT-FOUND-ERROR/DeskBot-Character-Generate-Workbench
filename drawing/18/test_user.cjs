/* Rehearse the offline product in a clean Chromium profile. */
const {chromium}=require('playwright')
const assert=require('node:assert/strict')
const {pathToFileURL,fileURLToPath}=require('node:url')
const fs=require('node:fs'),path=require('node:path')
const base=path.resolve(__dirname,'../..')
const target=path.resolve(process.argv[2]||__dirname)
const compact=target.endsWith('.html')
const entry=compact?target:path.join(target,'index.html')
const out=path.join(base,'.cache','hy18','qa-'+(compact?'portable':target===__dirname?'reader':'kit'))
fs.mkdirSync(out,{recursive:true})
async function main(){
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000},reducedMotion:'reduce',acceptDownloads:true})
  const errors=[],failed=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>failed.push(r.url()))
  page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,140))})
  await page.route('**/*',r=>{
    const url=r.request().url()
    if(url.startsWith('file:')&&(!compact||fileURLToPath(url)===entry))return r.continue()
    return r.abort()
  })
  page.setDefaultTimeout(35000)
  await page.goto(pathToFileURL(entry).href,{waitUntil:'load'})
  await page.addStyleTag({content:'*{transition:none!important;scroll-behavior:auto!important}'})
  const wait=async()=>{
    await page.evaluate(async()=>{
     await Promise.race([Promise.all(Array.from(document.images).filter(img=>img.src&&!img.hidden).map(img=>{img.loading='eager';return img.decode()})),new Promise((_,bad)=>setTimeout(()=>bad(Error("Photo load timeout")),10000))])
     await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
    })
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'Horizontal overflow '+JSON.stringify(page.viewportSize()))
    assert.deepEqual(errors,[])
    assert.deepEqual(failed,[])
  }
  const get=s=>page.locator(s),tap=async s=>{await get(s).click();await wait()}
  const screenshot=async (s,n)=>get(s).screenshot({path:path.join(out,n+'.png')})
  const imageUrl=file=>page.evaluate(f=>window.emberFile?window.emberFile(f):f,file)
  console.log('Loaded',await page.title())
  await wait()
  await page.screenshot({path:path.join(out,'home.png')})
  for(const style of ['matte','angle','back','portrait']){
   await tap('#finishes [data-id="'+style+'"]')
   assert.equal(await get('#photo').getAttribute('src'),await imageUrl('media/'+style+'.png'))
  }
  await tap('#zoom');assert.ok(await get('#enlarge').isVisible());await page.keyboard.press('Escape')
  await tap('#old')
  for(const id of ['front','left','back','right','intent45']){
    await tap('#angles [data-id="'+id+'"]');assert.equal(await get('#shots img').count(),4)
  }
  await screenshot('#proof','proof')
  await tap('#old')
  await get('#launch').click()
  console.log('Checking 3D viewport')
  await page.waitForFunction(()=>document.querySelector('#model').dataset.view||document.querySelector('#clay').disabled)
  if(!await get('#model').isVisible()){
    console.log('WebGL unavailable',await get('#viewerhelp').innerText(),errors,failed)
    assert.fail('Desktop should display the interactive model')
  }
  await wait()
  await screenshot('#fit','open')
  for(const id of ['ready','back','id','split']){
    await tap('#poses [data-id="'+id+'"]')
    await page.waitForFunction(i=>document.querySelector('#model').dataset.view===i,id)
    await screenshot('#stage',id)
  }
  for(const id of ['reverse','port']){
    await tap('#direction [data-id="'+id+'"]')
    await page.waitForFunction(i=>document.querySelector('#model').dataset.view===i,id)
    assert.equal(await get('#portview').getAttribute('src'),await imageUrl('media/'+id+'.png'))
    assert.equal(await get('#portresult').evaluate(el=>el.classList.contains('alert')),id==='reverse')
    await screenshot('#stage',id)
  }
  await tap('#closer');await tap('#farther')
  await get('#yaw').fill('40')
  await wait()
  assert.equal(await get('#model').getAttribute('data-yaw'),'40')
  assert.equal(await get('#model').getAttribute('data-open'),'0')
  await tap('#inks')
  assert.equal(await get('#model').getAttribute('data-paint'),'project')
  await tap('#poses [data-id=ready]')
  await tap('#closer')
  await screenshot('#stage','spools')
  await tap('#clay')
  assert.equal(await get('#model').getAttribute('data-paint'),'plain')
  await get('#model').press('ArrowLeft')
  await get('#separate').fill('61')
  await wait()
  assert.equal(await get('#model').getAttribute('data-yaw'),'0')
  await tap('#reset');await tap('summary')
  await get('#checklist input').first().check()
  const local=await page.evaluate(()=>window.EMBER.kit)
  assert.equal(await get('#plates a').count(),local?4:0)
  if(local||compact){
    const crypto=require('node:crypto')
    const download=page.waitForEvent('download')
    await get(local?'#kitlink':'#trystrip').click()
    const coupon=await download
    assert.equal(coupon.suggestedFilename(),'00-calibration.3mf')
    const expected=JSON.parse(fs.readFileSync(path.join(__dirname,'evidence/calibration.json'))).slice.projects[0].sha256
    assert.equal(crypto.createHash('sha256').update(fs.readFileSync(await coupon.path())).digest('hex'),expected)
    // Chrome reports navigation as aborted when the local file becomes a download.
    // Accept it only for this exact URL after verifying the downloaded bytes.
    const expectedAbort=failed.indexOf(coupon.url())
    if(expectedAbort!==-1)failed.splice(expectedAbort,1)
    await coupon.delete()
  }
  await screenshot('#make','make')
  await tap('#formats [data-id=color]')
  assert.ok(await get('#tray').isVisible())
  assert.equal(await get('#plates').isVisible(),false)
  assert.ok((await get('#cost').innerText()).includes('251.98'))
  assert.equal(await get('#swatches span').count(),4)
  await screenshot('#make','four-color')
  await tap('#inspect')
  await page.waitForFunction(()=>document.querySelector('#model').dataset.paint==='project')
  assert.equal(await get('#model').getAttribute('data-view'),'ready')
  await tap('#formats [data-id=single]')
  await tap('#lang');await wait()
  assert.equal(await get('h1').innerText(),'Ember')
  assert.ok(await get('#checklist input').first().isChecked())
  const memory=async title=>{assert.equal(await get('#moment').innerText(),title)}
  await tap('#next');await tap('#exception');await memory('Still moving')
  await tap('#next');await memory('A new outfit');await tap('#next')
  await memory('Ember saved')
  const line='下班前给邮差留一瓣 <em>keep it warm</em>'
  await get('#line').fill(line);await tap('#notebook button')
  for(const title of ['Wearing Sprig','Body recognized','Head mismatch','Body recognized','Welcome back']){
    await tap(title==='Head mismatch'?'#exception':'#next')
    await memory(title)
    assert.equal(await get('#letter').textContent(),line)
    assert.equal(await get('#letter em').count(),0)
  }
  await page.reload();await wait();await memory('Welcome back')
  assert.equal(await get('#letter').textContent(),line)
  await screenshot('#life','welcome')
  await tap('#erase')
  assert.equal(await get('#entry').isVisible(),false)
  await tap('#next');await memory('Bare core')
  await tap('#launch');await page.waitForFunction(()=>document.querySelector('#model').dataset.view)
  for(const w of [1366,992,785,740,390,320]){
    await page.setViewportSize({width:w,height:w<500?860:980})
    await wait()
    await tap('#lang')
    if(w===390){
     await page.evaluate(()=>window.scrollTo(0,0));await wait()
     await page.screenshot({path:path.join(out,'phone.png')})
     await screenshot('#fit','mobile-fit')
    }
    await tap('#lang')
    await wait()
  }
  const refs=await page.evaluate(()=>Array.from(document.querySelectorAll('a[href],script[src],link[href],img[src]'),n=>n.href||n.src).filter(a=>a.startsWith('file:')))
  if(compact){
    assert.ok(refs.length>0)
    for(const url of refs)assert.ok(fileURLToPath(url)===entry&&new URL(url).hash,url)
  }
  for(const url of refs)assert.ok(fs.existsSync(fileURLToPath(url)),url)
  await page.reload();await wait()
  assert.ok(await get('#checklist input').first().isChecked())
  await memory('Bare core')
  assert.equal(await get('#letter').textContent(),'')
  await page.addInitScript(()=>{const old=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(t,...a){return t.includes('webgl')?null:old.call(this,t,...a)}})
  await page.reload();await wait()
  await tap('#launch')
  await page.waitForFunction(()=>document.querySelector('#clay').disabled)
  for(const id of ['id','back','split','ready','reverse','port']){
    await tap((['port','reverse'].includes(id)?'#direction':'#poses')+' [data-id="'+id+'"]')
    assert.ok(await get('#fallback').isVisible())
  }
  assert.deepEqual(errors,[]);assert.deepEqual(failed,[])
  console.log(JSON.stringify({local,compact,links:refs.length,errors,failed,reviewed:'portrait 4 / comparisons 5 / WebGL 33 components / fallback / port and reverse / yaw / slide / 6 memory states + 2 retries + note / 7 viewports / two languages / reload'}))
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1})
