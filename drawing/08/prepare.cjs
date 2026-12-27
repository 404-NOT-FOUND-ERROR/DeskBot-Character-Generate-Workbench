'use strict';
// Make the first-stage input only. Does not call a model or change the default pipeline.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {PNG}=require('pngjs');
const dir=__dirname;
const bytes=key=>fs.readFileSync(path.resolve(dir,key));
const json=key=>JSON.parse(bytes(key));
const hash=b=>createHash('sha256').update(b).digest('hex');
const source=json('source.json'),rim=json('../06/rim.json');
const ref=json('../../assets/core.json');
const full=bytes(source.file);
const [W,H]=[source.width_px,source.height_px];
const drawing=PNG.sync.read(full);
assert.equal(hash(full),source.png_sha256);
assert.equal(drawing.width,W);assert.equal(drawing.height,H);
assert.equal(ref.source_sha256,source.sha256);
assert.equal(source.sha256,rim.hashes[source.source]);
assert.equal(source.px_per_mm,rim.scale);
assert.equal(source.tilt_deg,20);
assert.deepEqual(rim.axis_px,source.turntable_x_px);
assert.equal(rim.table_px,source.table_y_px);
assert.equal(rim.projected_rim_px.length,1152);
assert.equal(source.all_vertices,465461);
const out=path.join(dir,'feed');
const secondary=path.join(dir,'optional');
fs.mkdirSync(out,{recursive:true});fs.mkdirSync(secondary,{recursive:true});
const save=(f,data)=>fs.writeFileSync(f,typeof data==='object'&&!Buffer.isBuffer(data)?JSON.stringify(data,null,2):data);
const rows=source.raw_seam_interval_y_px.map(Math.round);
const [a,b]=rows;
const window=rim.projected_rim_px;
// The fill spans the outer bezel. The physical glass is a separate, smaller reference.
const span=axis=>{
    const values=window.map(p=>p[axis]);
    return Math.max(...values)-Math.min(...values);
};
const scale=source.px_per_mm;
const registration={
    canvas_px:[W,H],cell_px:H,px_per_mm:scale,tilt_deg:source.tilt_deg,
    front_reference:'outer_bezel',outer_bezel_span_px:[span(0),span(1)],
    front_contour:'optional/S17-bezel.json',
    outer_bezel_width_mm:span(0)/scale,glass_width_mm:source.glass_diameters_front_px[0]/scale,
    glass_center_front_px:source.glass_center_front_px,glass_center_profile_px:source.glass_center_side_px,
    table_y_px:source.table_y_px,seam_y_px:source.raw_seam_interval_y_px,
    turntable_axis_px:source.turntable_x_px,
    microphone_centres_px:source.microphones_px
};
assert.ok(rim.closed_manifold_loop);
assert.equal(source.views[0],'front');
assert.equal(W,2*H);
// Rasterise exactly one filled CAD loop. The microphones are inside it.
// Only the shared turntable gap is protected in profile.
const keep=new Uint8Array(W*H);
for(let y=0;y<H;y++){
    const ys=y+.5,xx=[];
    if(y>=a&&y<b){keep.fill(2,y*W,(y+1)*W);continue}
    for(let j=0;j<window.length;j++){
        const [x1,y1]=window[j],[x2,y2]=window[(j+1)%window.length];
        if((y1<=ys)!==(y2<=ys))xx.push(x1+(ys-y1)*(x2-x1)/(y2-y1));
    }
    if(xx.length){
        assert.equal(xx.length,2);
        const left=Math.ceil(Math.min(...xx)-.5),right=Math.ceil(Math.max(...xx)-.5);
        assert.ok(left>0&&right<H&&left<=right);
        keep.fill(1,y*W+left,y*W+right);
    }
}
const fill=[29,35,42,255];
const feed=new PNG({width:W,height:H});
const mask=new PNG({width:W,height:H});
const locked=new PNG({width:W,height:H,fill:true});
let front=0,side=0,facePixels=0;
for(let i=0;i<keep.length;i++){
    const v=keep[i],k=i*4;
    if(v===1){feed.data.set(fill,k);facePixels++}
    else feed.data.writeUInt32BE(drawing.data.readUInt32BE(k),k);
    mask.data[k]=mask.data[k+1]=mask.data[k+2]=255;
    mask.data[k+3]=v?255:0;
    if(v){
        locked.data.writeUInt32BE(drawing.data.readUInt32BE(k),k);
        if(i%W<H)front++;else side++;
    }
}
assert.equal(facePixels,88197);
assert.equal(side,(b-a)*H);
assert.equal(front,facePixels+side);
for(const [u,v] of source.microphones_px)for(let i=-4;i<=4;i++)for(let j=-4;j<=4;j++){
    const id=W*(Math.floor(v)+i)+Math.floor(u)+j;
    if(i*i+j*j<=16)assert.equal(mask.data[id*4+3],255);
}
const png=PNG.sync.write(mask);
const check=PNG.sync.read(png);
assert.deepEqual(check.data,mask.data);
const base=PNG.sync.write(feed);
const layer=PNG.sync.write(locked);
const selected=bytes('intent.txt').toString('utf8');
save(path.join(out,source.file),base);
save(path.join(out,'intent.txt'),selected);
assert.deepEqual(fs.readdirSync(out).sort(),[source.file,'intent.txt'].sort());
save(path.join(secondary,'S17-native-mask.png'),png);
save(path.join(dir,registration.front_contour),{closed:true,origin:'top_left',points_px:window});
save(path.join(secondary,'S17-original-window.png'),layer);
save(path.join(secondary,'mask.json'),{mask_only_if_supported:true,alpha_255:'retain',alpha_0:'redraw',
    measured_seam_rows_end_exclusive:rows,protected_pixels:[front,side],released_pixels:0,
    face_region:'glass + entire physical rim + both microphones',face_pixels:facePixels,
    rgb:fill.slice(0,3),sha256:hash(png),source_layer_sha256:hash(layer)});
save(path.join(dir,'request.json'),{step:'01 · 角色意向底图',mode:'unified_front',model_sent:false,
    images:['feed/'+source.file],prompt:'feed/intent.txt',sha256:hash(base),source_sha256:hash(full),
    prompt_sha256:hash(Buffer.from(selected)),registration,
    expression:'blank',style_references:[],prior_shell_references:[],frame:'true S17 two-view',
    nativeMask:'optional/S17-native-mask.png',mask_policy:'dedicated mask parameter only, never as a second image',
    require_registered_restore:true,restore_layer:'optional/S17-original-window.png'});
console.log('Single CAD window',facePixels,'Protected pixels per view',front,side,'released 0');
