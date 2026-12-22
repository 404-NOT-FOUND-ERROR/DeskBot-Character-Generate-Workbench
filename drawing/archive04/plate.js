/* Flat drawing in millimetres. All coordinates live on the two paper panels.
   No geometry engine or artwork is required by the browser. */
function createPlate(data, settings={}, lines=[], mode='guide'){
  const {a,layers}=data;
  const {diameter,screen,tilt,keep_out,frame}=a;
  const options=Object.assign({width:41,back:37,base:34,front:32},settings);
  const num=x=> +Number(x).toFixed(4),rad=tilt*Math.PI/180,cs=Math.cos(rad),sn=Math.sin(rad);
  const r=diameter/2,cx=-screen[0],cy=-screen[2];
  const H=keep_out.split.head_floor_z, B=keep_out.split.body_top_z;
  const path=(d,f,s='none',w=0)=>'<path d="'+d+'" fill="'+f+'" stroke="'+s+'" stroke-width="'+w+'" stroke-linecap="round" stroke-linejoin="round"/>';
  const el=(x,y,rx,ry,fill,stroke='none',w=0)=>'<ellipse cx="'+num(x)+'" cy="'+num(y)+'" rx="'+num(rx)+'" ry="'+num(ry)+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+w+'"/>';
  const rect=(x,y,w,h,f)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+f+'"/>';
  const paper=rect(0,0,304,152,'#FFFFFF');
  const panel=(i,content)=>'<g transform="translate('+(76+152*i)+' 139)">'+content+'</g>';
  let body='',defs='',paint='';
  const edge='#536265', fill='#b3ccca',line='#586663',face='#101e29',neck='#fbfcfb';
  const x=+options.width,b=+options.back,c=+options.base,t=+options.front;
  const fhead='M-21 -'+H+' C-31 -'+H+' -'+x+' -51 -'+x+' -70 C-'+x+' -94 -25 -110 0 -110 C25 -110 '+x+' -94 '+x+' -70 C'+x+' -51 31 -'+H+' 21 -'+H+' Z';
  const shead='M-19 -'+H+' C-'+(b-5)+' -'+H+' -'+b+' -54 -'+b+' -71 C-'+b+' -95 -21 -110 -9 -110 Q1 -110 4.45 -100.6 L24.55 -45.4 Q25.6 -'+H+' 20 -'+H+' Z';
  const torso=(u,v)=>'M-'+(u-6)+' 0 C-'+(u-1)+' 0 -'+u+' -2 -'+u+' -7 C-'+u+' -26 -25 -'+B+' -19 -'+B+' L19 -'+B+' C25 -'+B+' '+v+' -26 '+v+' -7 Q'+v+' 0 '+(v-6)+' 0 Z';
  const holes=(f,buffer=0)=>frame.mic.map(m=>el(-m.origin[0],-m.origin[2],m.diameter_mm/2+buffer,m.diameter_mm/2+buffer,f)).join('');
  const A=[screen[1]-r*sn,cy-r*cs],Z=[screen[1]+r*sn,cy+r*cs];
  const sideedge='M'+A.map(num).join(' ')+' L'+Z.map(num).join(' ');
  const aperture=el(cx,cy,r,r*cs,face);
  const bezel=el(cx,cy,r+3.35,(r+3.35)*cs,'#fcf1d9',line,.27);
  const pins=holes('#15262b');
  const gap=rect(-76,-H,152,H-B,'#000');
  const rim=panel(0,aperture+pins)+panel(1,path(sideedge,'none',face,.76));
  const builtInShape=panel(0,path(fhead,fill,edge,.35)+path(torso(c,c),'#e3dcca',line,.35))+panel(1,path(shead,fill,edge,.35)+path(torso(t,t),'#e3dcca',line,.35));
  const guard=panel(0,el(cx,cy,r+3.35,(r+3.35)*cs,'#000')+holes('#000',.8)+gap)+panel(1,path(sideedge,'none','#000',2.2)+gap);
  const screenArea=panel(0,el(cx,cy,r-2.85,(r-2.85)*cs,'#000'));
  // Doodles are overlaid on the flat blocking only, below the fixed glass, holes and gap.
  for(const stroke of lines){
    if(!/^#[0-9a-f]{6}$/i.test(stroke.color)||!(stroke.size>=.4&&stroke.size<=22)||!Array.isArray(stroke.points))continue;
    const p=stroke.points.filter(q=>q.length===2&&q.every(Number.isFinite)).map(q=>q.map(num).join(' '));
    if(p.length)paint+=path('M'+p.join(' L')+(p.length===1?'l0.001 0':''),'none',stroke.color,stroke.size);
  }
  defs='<clipPath id="art-area"><rect width="304" height="'+num(139-H)+'"/><rect y="'+num(139-B)+'" width="304" height="'+B+'"/></clipPath>';
  const hint=panel(0,bezel)+panel(1,path(sideedge,'none','#fef0d3',2.5));
  const axes=panel(0,path('M0 -137V3M-68 0H68','none','#4564a2',.26))+panel(1,path('M0 -137V3M-68 0H68','none','#4564a2',.26));
  const contours=['front','left'].map((k,i)=>panel(i,path(layers[k].core,'#138c8d26','#087477',.48))).join('');
  const features=panel(0,el(cx,cy,r,r*cs,'none','#dd712b',.42)+frame.mic.map(m=>el(-m.origin[0],-m.origin[2],1.3,1.3,'none','#cf430d',.51)).join(''))+panel(1,path(sideedge,'none','#dd712b',.53));
  const strip=rect(0,num(139-H),304,num(H-B),'#7967ce5c');
  if(mode==='guide')body=paper+builtInShape+'<g clip-path="url(#art-area)">'+paint+'</g>'+hint+rim;
  if(mode==='protect')body=paper+guard;
  if(mode==='ignore')body=paper+screenArea;
  if(mode==='base')body=paper+panel(0,path(layers.front.core,'#bbc9cb')+bezel)+panel(1,path(layers.left.core,'#bbc9cb')+path(sideedge,'none','#fcf1d9',1.55))+rim;
  if(mode==='overlay')body=axes+contours+features+strip;
  if(mode==='edge')body=paper+panel(0,path(fhead+torso(c,c),'none','#000',.35)+el(cx,cy,r,r*cs,'none','#000',.42)+holes('#000'))+panel(1,path(shead+torso(t,t),'none','#000',.35)+path(sideedge,'none','#000',.42));
  if(mode==='preview')body=panel(0,el(cx,cy,r-.57,(r-.57)*cs,'#0b151d'));
  if(!body)throw new Error('Unknown layer');
  return '<svg xmlns="http://www.w3.org/2000/svg" width="1824" height="912" viewBox="0 0 304 152"><defs>'+defs+'</defs>'+body+'</svg>';
}
function makeBrief(wish){
  const description=String(wish).trim();
  return [
  'Use case: sketch-to-render. Refine the one supplied flat blocking sheet into ONE imaginative designer vinyl collectible for a screen-faced desktop companion. Reference 1 is the exact layout to work directly over. Make a wide horizontal 2:1 white sheet with just the same two orthographic views, front on the left and true profile facing right on the right, same scale, fully in frame. Retain the generous white margins and panel positions exactly. No writing, grid, dimensions, labels or cast shadows.',
  'Keep the existing thin ivory display rim and the two tiny dark microphone pinpricks in their exact locations. The display itself can stay plain dark glass. In profile the glass is a narrow back-tilted straight edge facing right. Keep the exact white horizontal slit and the baseline in BOTH views. Keep the rear head curve close to the given profile and the head centered over the lower piece. Leave the microphone openings uncovered. No feature joins the parts across the white gap.',
  'The filled masses in this rough sketch are scaffolding. Explore rich, characterful new silhouettes and details around them. Use the open area ABOVE the head creatively. The same visible forms and colors must agree across both views. Make a small number of memorable, thick, well-attached sculptural elements with pillowy rounded edges. Deep soft occlusion in the folds, broad highlights, softly matte finish and precise molded details. Replace all construction lines with finished surfaces.',
  'Character wish: '+description
  ].join('\n\n');
}
if(typeof module!=='undefined')module.exports={createPlate,makeBrief};
