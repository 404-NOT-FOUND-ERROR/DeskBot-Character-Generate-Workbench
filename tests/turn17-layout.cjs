'use strict'
// Optional offline layout test. Never connects to a running user browser or to a remote host.
const {chromium}=require('playwright')
const path=require('node:path'), fs=require('node:fs/promises'), assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const dir=path.join(__dirname,'..','drawing','17')
async function go(){
 const out=path.resolve(dir,'../../.cache/verify17/current')
 await fs.mkdir(out,{recursive:true})
 const browser=await chromium.launch({headless:true,channel:process.env.CHROME_CHANNEL||'chrome'})
 try{
  for(const [width,height] of [[1440,1000],[390,844],[1024,768],[320,720]]){
   const page=await browser.newPage({viewport:{width,height},offline:true})
   const failed=[]
   page.on('pageerror',e=>failed.push(String(e)))
   page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')failed.push(r.url())})
   await page.goto(pathToFileURL(path.join(dir,'index.html')).href)
   const report=async id=>{
     const state=await page.evaluate(async()=>{
       await document.fonts.ready
       const imgs=Array.from(document.images)
       await Promise.all(imgs.map(i=>{i.loading='eager';return i.decode()}))
       return {width:document.documentElement.scrollWidth,name:document.querySelector('#name').textContent,
         imgs:imgs.filter(x=>!x.naturalWidth).map(x=>x.getAttribute('src')),
         clips:Array.from(document.querySelectorAll('.card,.intro,.toggle,.actions,.case,.heroStats,.thumbs,.lead,.ribbon,.choose,.compareBottom,.package'))
           .filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>[e.id||e.className,e.clientWidth,e.scrollWidth])}
     })
     console.log(width,id,JSON.stringify(state))
     await page.screenshot({path:path.join(out,id+'-'+width+'.png')})
     assert.deepEqual(state.imgs,[])
     assert.equal(state.width,width)
     assert.deepEqual(state.clips,[])
   }
   await report('start')
   assert.match(await page.locator('#download').getAttribute('href'),/ember-crest-A1mini/)
   await page.locator('#editions [data-key="base"]').click()
   assert.match(await page.locator('#download').getAttribute('href'),/ember-fold-A1mini/)
   await page.locator('#editions [data-key="crest"]').click()
   assert.match(await page.locator('#goBlend').getAttribute('href'),/ember-crest(?:-turn\/.*\/|-)[a-z]+\.blend$/)
   if(width===1440)await page.locator('#lesson').screenshot({path:path.join(out,'crown.png')})
   if(width>330){
     await page.locator('#chooser button').nth(1).click()
     await page.locator('#stages button').last().click()
     await page.locator('#slider').fill('19')
     await report('switch')
     for(const [id,idx] of [['drawOptions',2],['cameras',2],['models',0],['assemblyTabs',3],['archiveTabs',1]]){
       await page.locator('#'+id+' button').nth(idx).click()
     }
     if(width===1440){
       for(const id of ['project','machine','matrix','print','archive']){
         await page.locator('#'+id).screenshot({path:path.join(out,id+'.png')})
       }
     }
   }
   await page.locator('#samples [data-key="dew-n"]').click()
   assert.equal(await page.locator('#chooser [aria-pressed=true]').getAttribute('data-key'),'dew-n')
   assert.match(await page.locator('#download').getAttribute('href'),/dew-n-A1mini/)
   await page.locator('#character').click()
   assert.match(await page.locator('#story').textContent(),/蜗牛/)
   await report('story')
   assert.deepEqual(failed,[])
   await page.close()
  }
 } finally{await browser.close()}
}
go().catch(err=>{console.error(err);process.exitCode=1})
