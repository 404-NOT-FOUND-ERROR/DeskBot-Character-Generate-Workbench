// Register four independent images. Only a single scale per row of parts.
// The gap must already be clear. No relabelling, mirroring or erasing overlap.
const {PNG}=require('pngjs'),fs=require('fs'),crypto=require('crypto'),assert=require('assert/strict')
const a=JSON.parse(fs.readFileSync(0,'utf8')),buf=fs.readFileSync(a.input)
assert.equal(crypto.createHash('sha256').update(buf).digest('hex'),a.sha)
const pic=PNG.sync.read(buf),s=a.source_cell,n=a.cell
assert.equal(pic.width,2*s);assert.equal(pic.height,2*s);assert.equal(n,912)
const out=new PNG({width:2*n,height:2*n});out.data.fill(255)
for(const [i,k] of ['front','left','back','right'].entries()){
 const vp=a.layout[k]
 const ox=s*(i%2),oy=s*(i>>1)
 for(let y=vp.head.end;y<vp.body.start;y++)for(let x=0;x<s;x++){
    const p=4*((oy+y)*2*s+ox+x)
    assert(Math.min(pic.data[p],pic.data[p+1],pic.data[p+2])>=218)
 }
 for(const part of ['head','body']){
  const {scale,dx,dy,start,end}=vp[part]
  assert(scale>0&&start>=0&&end<=s&&start<end)
  assert(scale===a.layout.front[part].scale)
  assert(Math.abs(scale*s/n-1)<.041)
  for(let y=part==='head'?0:a.gap[1];y<(part==='head'?a.gap[0]:n);y++){
   const yy=(y+.5-dy)/scale
   if(yy<start||yy>=end)continue
   const row=Math.max(start,Math.min(end-1,yy-.5)),lo=Math.floor(row),hi=Math.min(end-1,lo+1),t=row-lo
   for(let x=0;x<n;x++){
    const xx=(x+.5-dx)/scale
    if(xx<0||xx>=s)continue
    const col=Math.max(0,Math.min(s-1,xx-.5)),l=Math.floor(col),r=Math.min(l+1,s-1),u=col-l
    const src=4*((oy+lo)*2*s+ox+l),dv=8*s*(hi-lo),du=4*(r-l),dst=4*((y+(i>>1)*n)*2*n+x+i%2*n)
    const rgb=pic.data
    for(let c=0;c<3;c++){
      const z=src+c
      out.data[dst+c]=Math.round((1-t)*((1-u)*rgb[z]+u*rgb[z+du])+t*((1-u)*rgb[z+dv]+u*rgb[z+dv+du]))
    }
   }
  }
 }
}
fs.writeFileSync(a.output,PNG.sync.write(out))
