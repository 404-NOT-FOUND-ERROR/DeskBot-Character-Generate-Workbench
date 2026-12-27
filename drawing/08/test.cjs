'use strict';
// Check the single reference, dedicated mask and original appearance in one coordinate system.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {PNG}=require('pngjs'),{createHash}=require('node:crypto');
const read=p=>fs.readFileSync(path.join(__dirname,p));
const load=p=>JSON.parse(read(p));
const digest=p=>createHash('sha256').update(read(p)).digest('hex');
const d=load('source.json'),spec=load('request.json'),params=load('optional/mask.json');
const proof=load('../s17/proof.json'),plates=load('../07/plates/record.json');
assert.equal(spec.model_sent,false);
assert.deepEqual(spec.images,['feed/'+d.file]);
assert.equal(digest(d.file),d.png_sha256);
assert.equal(digest(spec.images[0]),spec.sha256);
assert.equal(digest(spec.prompt),spec.prompt_sha256);
assert.equal(digest('intent.txt'),spec.prompt_sha256);
const cal=spec.registration;
assert.equal(cal.front_reference,'outer_bezel');
assert.ok(Math.abs(cal.outer_bezel_width_mm-57.17715)<.001);
assert.ok(Math.abs(cal.glass_width_mm-55.15152)<.001);
const contour=load(cal.front_contour);
assert.equal(contour.closed,true);
assert.deepEqual(contour.points_px,load('../06/rim.json').projected_rim_px);
assert.equal(digest(spec.nativeMask),params.sha256);
assert.equal(digest(spec.restore_layer),params.source_layer_sha256);
assert.equal(digest('../s17/core-classes.png'),proof.files['core-classes.png']);
assert.equal(digest('../07/plates/mask.png'),plates.files['mask.png']);
const [original,feed,mask,layer,classes,fullMask]=[d.file,spec.images[0],spec.nativeMask,spec.restore_layer,
    '../s17/core-classes.png','../07/plates/mask.png'].map(p=>PNG.sync.read(read(p)));
const W=1824,H=912;
assert.deepEqual(cal.canvas_px,[W,H]);
assert.deepEqual(cal.seam_y_px,d.raw_seam_interval_y_px);
assert.deepEqual(cal.microphone_centres_px,d.microphones_px);
let minX=H,maxX=-1,minY=H,maxY=-1;
for(const p of [original,feed,mask,layer,classes]){
    assert.equal(p.width,W); assert.equal(p.height,H);
}
assert.equal(fullMask.width,W);
const rgb=Buffer.from([...params.rgb,255]).readUInt32BE(0);
let windowPixels=0,glass=0,seam=0,changes=0;
const back=Buffer.from(feed.data);
for(let y=0;y<H;y++){
    const gap=y>=589&&y<594;
    let edgeCount=0,last=false;
    for(let x=0;x<W;x++){
        const j=(y*W+x)*4,protect=mask.data[j+3]===255;
        assert.equal(mask.data[j+3],fullMask.data[j+3]);
        assert.equal(layer.data[j+3],mask.data[j+3]);
        assert.ok(protect||mask.data[j+3]===0);
        assert.equal(feed.data[j+3],255);
        if(gap){assert.ok(protect);seam++}
        if(x>=H)assert.equal(protect,gap);
        if(!gap&&protect!==last)edgeCount++;
        last=protect;
        if(classes.data[j+2]>127&&x<H){glass++;assert.ok(protect)}
        if(protect&&!gap){
            windowPixels++;
            minX=Math.min(minX,x);maxX=Math.max(maxX,x);
            minY=Math.min(minY,y);maxY=Math.max(maxY,y);
            assert.equal(feed.data.readUInt32BE(j),rgb);
        }else assert.equal(feed.data.readUInt32BE(j),original.data.readUInt32BE(j));
        if(protect)back.writeUInt32BE(layer.data.readUInt32BE(j),j);
        if(back.readUInt32BE(j)!==original.data.readUInt32BE(j))changes++;
    }
    assert.ok(edgeCount===0||edgeCount===2);
}
assert.equal(changes,0);assert.equal(windowPixels,88197);assert.equal(seam,9120);
assert.ok(glass>80000);
assert.equal(params.released_pixels,0);
const span=[maxX-minX+1,maxY-minY+1];
span.forEach((n,i)=>assert.ok(Math.abs(n-cal.outer_bezel_span_px[i])<1));
const scale=span[0]/cal.outer_bezel_width_mm;
const baseHeight=(cal.table_y_px-cal.seam_y_px[1])/scale;
assert.ok(Math.abs(baseHeight-(d.table_y_px-d.raw_seam_interval_y_px[1])/d.px_per_mm)<.1);
const at=(x,y)=>mask.data[(Math.floor(y)*W+Math.floor(x))*4+3];
for(const [x,y] of cal.microphone_centres_px)assert.equal(at(x,y),255);
const chinY=Math.floor((Math.max(...contour.points_px.map(p=>p[1]))+cal.seam_y_px[0])/2);
assert.equal(at(cal.glass_center_front_px[0],chinY),0);
console.log('PASS', {windowPixels,glass,seam,span,baseHeight,restorationErrors:changes,unlocked:params.released_pixels});
