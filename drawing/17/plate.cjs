// Build the four orthographic feeds directly from the frozen S17 scanlines
// and the projected 3D rim. There is no reference sleeve or visible port.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {PNG,read,hash}=require('../06/guide.cjs')
const ref=JSON.parse(read('drawing/07/plates/record.json')), rim=require('../06/rim.json')
const {rows}=require('../07/plates/rows.json')
const size=ref.cell, w=size*2, out=new PNG({width:w,height:w}), mask=new PNG({width:w,height:w})
assert.deepEqual([size,ref.scale,ref.table],[912,6,834])
const targets=ref.views, src=JSON.parse(read('drawing/s17/proof.json'))
const blob=read('drawing/07/plates/mask.png')
assert.equal(hash(blob),ref.files['mask.png'])
const keep=PNG.sync.read(blob).data
const protectedArea=[]
for(let v=0;v<4;v++){
 const file='drawing/s17/'+(v<2?'core':'rear')+'-classes.png', initial=read(file)
 assert.equal(hash(initial),src.files[path.basename(file)])
 const cls=PNG.sync.read(initial).data
 const b=v>>1,c=v%2, seam=ref.seams[v], top=rows[v].findIndex(Boolean)
 let windowCount=0
 for(let y=0;y<size;y++){
   const row=rows[v][y], slit=y>=seam.first&&y<seam.endExclusive
   let left=size,right=-1
   for(let x=0;x<size;x++){
     const ptr=4*(w*y+c*size+x)
     if(cls[ptr]>127||cls[ptr+1]>127){left=Math.min(x,left);right=x}
   }
   assert.deepEqual(row,right<left?null:[left,right]); if(slit)assert.equal(row,null)
   for(let x=0;x<size;x++){
     const p=4*((b*size+y)*w+c*size+x)
     const blank=keep[p+3]>127&&!slit
     let rgb=[255,255,255]
     if(blank){
       assert.equal(v,0)
       rgb=[27,32,39];windowCount++
     }else if(row&&x>=left&&x<=right){
       const u=(x-left)/Math.max(1,right-left),h=y<seam.first
       const t=h?(y-top)/(seam.first-top):(y-seam.endExclusive)/(ref.table-seam.endExclusive)
       const edge=Math.min(x-left,right-x)
       const f=1-.185*(2*u-1)**2-.11*u-.12*t-.10*Math.exp(-edge/6)
       rgb=(h?[227,232,232]:[213,225,220]).map(n=>Math.round(n*f))
     }
     out.data.set([...rgb,255],p)
     // The central brow is optional foreground. Keep the mic regions and swipe unobstructed.
     const brow=blank&&Math.abs(x+.5-454.57)<=99&&y+.5<309
     mask.data.set([255,255,255,(slit||blank&&!brow)?255:0],p)
   }
 }
 protectedArea.push(windowCount)
}
assert.deepEqual(protectedArea,[ref.frontKeepPixels,0,0,0])
for(const [x,y] of rim.mic_px){
 const i=4*(Math.floor(y)*w+Math.floor(x))
 assert.deepEqual([...out.data.slice(i,i+4)],[27,32,39,255]);assert.equal(mask.data[i+3],255)
}
const files={},dest=path.join(__dirname,'guide')
fs.mkdirSync(dest,{recursive:true})
for(const [name,data] of [['S17-four.png',out],['S17-keep.png',mask]]){
 const buf=PNG.sync.write(data)
 fs.writeFileSync(path.join(dest,name),buf)
 files[name]=hash(buf)
}
const meta={format:'s17-rim-four/1',files,source:ref.sha256,frame:ref.cell,px_per_mm:ref.scale,views:targets,seams:ref.seams,desk:ref.table,rim:hash(read('drawing/06/rim.json')),window_px:protectedArea[0],mics:rim.mic_px,native_mask:'optional, alpha 255 preserve, never pass as extra image'}
fs.writeFileSync(path.join(dest,'plate.json'),JSON.stringify(meta,null,2)+'\n')
console.log(files)
