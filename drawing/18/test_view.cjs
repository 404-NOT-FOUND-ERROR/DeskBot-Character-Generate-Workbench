const {chromium}=require('playwright')
const path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
async function main(){
 const out=path.resolve(__dirname,'../../.cache/hy18')
 fs.mkdirSync(out,{recursive:true})
 const browser=await chromium.launch({channel:'chrome',headless:true})
 try{
  const page=await browser.newPage({viewport:{width:1420,height:1060}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',r=>r.request().url().startsWith('file:')?r.continue():r.abort())
  // Exercise path-copy without writing to the operator's system clipboard.
  await page.addInitScript(()=>{
    Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{window.copied=t}}})
  })
  await page.goto(pathToFileURL(path.join(__dirname,'compare.html')).href,{waitUntil:'load'})
  await page.addStyleTag({content:'*{transition:none!important;scroll-behavior:auto!important}'})
  const check=async()=>{
    await page.evaluate(async()=>{
      await Promise.all(Array.from(document.images).filter(img=>img.src).map(img=>img.decode()))
      await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))
    })
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    assert.equal(await page.locator('#cards img').count(),4)
    assert.deepEqual(errors,[])
  }
  await check()
  await page.screenshot({path:path.join(out,'desktop.png'),fullPage:true})
  for(let i=0;i<3;i++){
   await page.locator('#selector button').nth(i).click()
   await check()
   for(let m=0;m<4;m++){
    await page.locator('#cards .copy').nth(m).click()
    const copied=await page.evaluate(()=>window.copied)
    assert.ok(fs.existsSync(copied))
    assert.equal(path.basename(copied),['01-front.png','02-right.png','03-back.png','04-left.png'][m])
    assert.ok(copied.includes(['web18-ember\\','web18-sprig\\','web18-dew-wide\\'][i]))
   }
   for(const tab of await page.locator('#angles button').all()){
     await tab.click();await check()
   }
   for(const spot of await page.locator('#focus button').all()){
     await spot.click();await check()
   }
   await page.locator('.picture').first().click()
   assert.ok(await page.locator('#magnify').isVisible())
   await page.keyboard.press('Escape')
   for(const mode of (await page.locator('#mode button').all()).slice(1)){
     await mode.click();await check()
     const fresh=await mode.evaluate(b=>b===b.parentNode.children[2])
     assert.equal(await page.locator('#angles button').count(),fresh?5:4)
     for(const n of await page.locator('#angles button').all()){await n.click();await check()}
     for(const spot of await page.locator('#focus button').all()){
       await spot.click();await check()
     }
     await page.keyboard.press('ArrowRight');await check()
     await page.keyboard.press('ArrowLeft');await check()
   }
   await page.locator('#mode button').first().click();await check()
  }
  await page.locator('#selector button').first().click()
  await page.locator('#focus button').nth(2).click()
  await check()
  await page.locator('#compare').screenshot({path:path.join(out,'ear.png')})
  await page.locator('#mode button').nth(1).click();await check()
  await page.locator('#compare').screenshot({path:path.join(out,'shell.png')})
  for(let size of [1024,768,390,320]){
    await page.setViewportSize({width:size,height:850})
    for(let i=0;i<3;i++){await page.locator('#selector button').nth(i).click();await check()}
    if(size===390){
     await page.locator('#selector button').first().click();await check()
     await page.screenshot({path:path.join(out,'mobile.png'),fullPage:true})
    }
  }
  await page.goto(pathToFileURL(path.join(__dirname,'compare.html')).href+'?lang=en')
  await check()
  for(let size of [1300,768,390,320]){
    await page.setViewportSize({width:size,height:900})
    for(let i=0;i<3;i++){
      await page.locator('#selector button').nth(i).click()
      for(const m of await page.locator('#mode button').all()){
        await m.click();await check()
        assert.ok(!/[\u4e00-\u9fff]/.test((await page.locator('main').innerText())),'Missing translation')
      }
      if(size===390&&i===0)await page.screenshot({path:path.join(out,'en.png'),fullPage:true})
    }
  }
  await page.click('#language')
  await page.waitForFunction(()=>document.documentElement.lang==='zh-CN')
  await check()
  console.log('3 cases, all angles, zoom presets, enlarged view, 5 widths & two languages passed')
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
