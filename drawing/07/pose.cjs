const fs=require('fs'),{PNG}=require('pngjs');
const path=require('path'),folder=path.join(__dirname,'plates'),plate=require('./plates/record.json'),assembly=require('./plates/sections.json');
const original=PNG.sync.read(fs.readFileSync(path.join(folder,'original.png'))),locks=PNG.sync.read(fs.readFileSync(path.join(folder,'mask.png')));
const raw=require('./plates/rows.json').rows;
const N=plate.cell,W=N*2,out={width:W,height:W,data:Buffer.alloc(W*W*4,255)},tag={width:W,height:W,data:Buffer.alloc(W*W*4,255)};
for(let v=0;v<4;v++){
 const sign=v===1?1:-1;
 for(let y=0;y<N;y++){
  const z=(plate.table-y-.5)/plate.scale;
  let span=assembly.rows[v][y],low=raw[v][y]; if(!span&&!low)continue;
  const l=Math.min(span?.[0]??N,low?.[0]??N),r=Math.max(span?.[1]??0,low?.[1]??0);
  const plane=assembly.screen[1]-(z-assembly.screen[2])*Math.tan(assembly.tilt*Math.PI/180);
  for(let x=l;x<=r;x++){
   const j=4*((y+(v>>1)*N)*W+(v%2)*N+x),keep=locks.data[j+3]>0;
   if(keep){original.data.copy(out.data,j,j,j+4);original.data.copy(tag.data,j,j,j+4);continue}
   const u=(x-l)/(r-l+1),mx=Math.min(r-x,x-l),base=y>=594;
   const normal=Math.sqrt(Math.max(0,1-(u*2-1)**2)),f=.72+.27*normal+.049*(.5-u)-.04*y/N;
   const front=(sign*(x+.5-N/2)/6)-plane;
   const rim=v%2&&z<99.5&&z>45.6&&front>-3.0;
   const palette=rim?[248,246,226]:base?[241,218,170]:[173,219,181];
   const values=palette.map(c=>Math.round(c*(rim?Math.min(1,.86+.09*(z-47)/54):f)));
   out.data.set(values,j);
   tag.data.set(mx<1?[93,134,151]:rim?[254,152,58]:[236,241,244],j);
   if(v%2&&z>46&&z<100&&Math.abs(front)<.38)tag.data.set([183,50,18],j);
  }
 }
}
for(const [n,im] of Object.entries({support:out,pose:tag})){
 const target=path.join(folder,n+'.png'),b=PNG.sync.write(im);if(fs.existsSync(target)&&!b.equals(fs.readFileSync(target)))throw Error('Source inputs changed');
 fs.writeFileSync(target,b)
}
