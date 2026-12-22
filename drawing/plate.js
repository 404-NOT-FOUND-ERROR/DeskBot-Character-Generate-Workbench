/* Derive all editable pixels from the captured S17 silhouettes. No synthetic body paths. */
const paperW=1824,paperH=912,ppmm=6,floorPx=834;
const defaults={head:12,rear:14,crown:29,body:15};
function rowsFromProjection(rgba,view,channel) {
 const runs=[];
 for(let y=0;y<paperH;y++){
   let l=paperH,r=-1;
   const origin=(y*paperW+view*paperH)*4+channel;
   for(let x=0;x<paperH;x++)if(rgba[origin+4*x]>127){l=Math.min(x,l);r=x}
   if(r>=l)runs.push({l,r,y});
 }
 if(!runs.length)throw Error('投影部件缺失');
 return runs;
}
function controls(a,classes,settings={}) {
 const W=paperW,H=paperH,S=ppmm,opts={...defaults,...settings};
 const fixed=0,head=1,body=2;
 const zones=new Uint8Array(W*H),outside=new Uint8Array(W*H),lock=new Uint8Array(W*H);
 const rim=a.diameter/2,cs=Math.cos(a.tilt*Math.PI/180),split=a.keep_out.split;
 const seg=[],boxes=[];
 for(let view=0;view<2;view++){
  for(const part of [head,body]){
   const rows=rowsFromProjection(classes,view,part-1);
   const dy=part===head?opts.crown*S:0;
   const dx1=(part===body?opts.body:view?opts.rear:opts.head)*S;
   const dx2=(part===body?opts.body:view?Math.min(opts.head,9):opts.head)*S;
   const minY=rows[0].y,maxY=rows.at(-1).y;
   const proj=[];
   boxes.push([view,part,Math.min(...rows.map(r=>r.l)),minY,1+Math.max(...rows.map(r=>r.r)),maxY+1]);
   for(let y=Math.max(0,minY-dy);y<=maxY;y++){
    const z=(floorPx-y-.5)/S;
    if((part===body&&(z>split.body_top_z||z<0))||(part===head&&z<split.head_floor_z))continue;
    let lo=H,hi=-1;
    for(const r of rows){
      // Dilate the measured scanlines, growing upward only above the actual crown.
      const up=part===head?dy:Math.min(4*S,dx1);
      const dz=r.y-y;
      const range=dz>=0?up:Math.min(dx1,3*S);
      if(Math.abs(dz)>range)continue;
      const fac=dz===0?1:Math.sqrt(Math.max(0,1-(dz/range)**2));
      lo=Math.min(lo,r.l-dx1*fac);hi=Math.max(hi,r.r+dx2*fac);
    }
    if(hi<lo)continue;
    lo=Math.max(0,Math.round(lo));hi=Math.min(H-1,Math.round(hi));
    const origin=y*W+view*H;
    zones.fill(part,origin+lo,origin+hi+1);
    proj.push([y,lo,hi]);
   }
   seg.push(proj);
  }
  const pins=a.frame.mic.map(m=>[view?m.origin[1]:-m.origin[0],m.origin[2]]);
  for(let y=0;y<H;y++){
   const z=(floorPx-y-.5)/S;
   for(let x=0;x<H;x++){
    const i=y*W+view*H+x, u=(x+.5-H/2)/S,firstHit=classes[i*4]>127;
    const seam=z<split.head_floor_z&&z>split.body_top_z;
    const glass=!view&&(classes[i*4+2]>0 || Math.hypot(u+a.screen[0],(z-a.screen[2])/cs)<=rim+1.05);
    const mic=z>83&&z<91&&pins.some(([v,h])=>(v-u)**2+(z-h)**2<=1.95**2);
    if(seam||glass||mic||z<0){lock[i]=glass?1:mic?2:seam?3:4;zones[i]=fixed}
    if(zones[i]&&!firstHit&&classes[4*i+1]<128)outside[i]=zones[i];
   }
  }
 }
 return {zones,outside,lock,boxes,seg}
}
function layer(data,c,mode){
 const {core,classes}=data,W=paperW,H=paperH;
 if(mode==='core')return core.slice();
 const o=new Uint8ClampedArray(W*H*4), {zones,outside,lock}=c;
 for(let i=0;i<W*H;i++){
  const j=i*4, k=zones[i],edge=classes[j+2]>127?3:classes[j]>127?1:classes[j+1]>127?2:0;
  const contour=edge&&[j+4,j-4,j-W*4,j+W*4].some(s=>classes[s+edge-1]<128);
  if(mode==='mask'){
   o[j]=o[j+1]=o[j+2]=255;o[j+3]=k?0:255;
  }else if(mode==='edges'){
   const hole=lock[i]===2&&[1,-1,W,-W].some(ds=>lock[i+ds]!==2);
   o[j]=o[j+1]=o[j+2]=contour||hole?0:255;o[j+3]=255;
  }else if(mode==='overlay'){
   if(contour||lock[i]===2){
     o[j]=edge===3||lock[i]===2?218:0;o[j+1]=edge===3||lock[i]===2?73:93;o[j+2]=edge===3||lock[i]===2?12:158;o[j+3]=255;
   }else if(lock[i]===3&&i%H>115&&i%H<H-115){o[j]=127;o[j+1]=50;o[j+2]=177;o[j+3]=115}
   else if(edge){o[j]=4;o[j+1]=114;o[j+2]=160;o[j+3]=36}
  }else if(mode==='regions'||mode==='markup'){
   const rgb=core[j]+core[j+1]+core[j+2]!==765?null:outside[i]===1?[181,223,204]:outside[i]===2?[255,204,146]:null;
   if(mode==='markup'&&!rgb)continue;
   o[j]=rgb?rgb[0]:core[j];o[j+1]=rgb?rgb[1]:core[j+1];o[j+2]=rgb?rgb[2]:core[j+2];o[j+3]=255;
  }else if(mode==='maskView'){
   const rgb=k===1?[177,220,202]:k===2?[255,207,147]:lock[i]===1||lock[i]===2?[28,46,55]:[238,241,240];
   o[j]=rgb[0];o[j+1]=rgb[1];o[j+2]=rgb[2];o[j+3]=255;
  }else throw Error('未识别的图层');
 }
 return o;
}
function makeBrief(wish,maps=true){
 const guide=maps?'Image 2 shows the same projected hardware surrounded by flat planning colors. The pale green space is available for adding to the head. Peach is available for the lower costume. They show maximum room, not contours to trace. Do not render the planning colors. If there are additional bold strokes they indicate optional ornament placement. ':'';
 return [
 'Use case: precise product design edit. Image 1 is the original uncostumed device. Dress this exact object by adding an original collectible shell over the visible surfaces. Edit in place. Keep image 1 as your canvas, retaining all white margins and the same scale. '+guide+'Produce one clean landscape 2:1 sheet with exactly the two same orthographic views, front on the left and strict right-facing profile on the right. No text, guides, extra objects, floor shadows or dimension marks.',
 'Keep the black glass and the real two microphone openings in the thin bezel stationary. In strict profile, the sloping front rim hides the display surface. Do not draw a black stripe or a duplicate face in profile. Preserve the tilt, axis, height and thin white air gap between head and base. Keep the bottom on the original baseline. Build outward from the device without shifting, rescaling or replacing its parts. The head ornament can extend forward high above the glass. Keep space in front of both microphones. A rounded back and bold silhouette are welcome. Give the two views the same material, sculpting and real occlusions. When a feature on the front turns away, show it foreshortened or hidden in profile.',
 'Character wish: '+wish.trim(),
 'Art direction: refined small-batch vinyl art toy with sculptural folds, bold simple masses, broad attachment roots, generous fillets, subtle matte textures and tactile details readable in monochrome. Keep the dark display plain. No extra identity badge.'
 ].join('\n\n')
}
function nativeBrief(wish,mode){
 if(mode==='markup')return makeBrief(wish,true).replace('Image 2 shows the same projected hardware surrounded by flat planning colors.','The separate markup layer indicates the available space outside this device. Remove all annotations in the output.');
 if(mode==='mask')return makeBrief(wish,false).replace('Edit in place.','Edit only within the transparent areas of the supplied mask. Preserve all other pixels, including the glass, microphone keep-outs and head-to-body gap.');
 throw Error('Choose one conditioning input.');
}
if(typeof module!=='undefined')module.exports={controls,layer,defaults,makeBrief,nativeBrief,rowsFromProjection};
