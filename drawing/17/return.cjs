// Draw a registration underlay ONLY. A returned image still has to be redrawn and remeasured.
// Never used for registration, dispatch, qualification, or as evidence of a model.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const crypto=require('node:crypto'),{PNG}=require('pngjs')
const hash=b=>crypto.createHash('sha256').update(b).digest('hex')
const plate=JSON.parse(fs.readFileSync(path.join(__dirname,'guide/plate.json'),'utf8'))
const r=fs.readFileSync(path.join(__dirname,'guide/S17-four.png'))
assert.equal(hash(r),plate.files['S17-four.png'])
const fixed=PNG.sync.read(r)
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x))
const smooth=x=>{x=clamp(x,0,1);return x*x*(3-2*x)}
const tan=d=>Math.tan(d*Math.PI/180)
const n=plate.frame,m=plate.px_per_mm
function layout(source,rec,opts={}){
  assert.equal(hash(source),rec.sha256)
  const src=PNG.sync.read(source),s=src.width/2,ppm=s/152,stride=2*s
  assert.equal(s*2,src.height);assert.ok(rec.window&&plate.views.every(k=>!!rec.views[k]))
  const [wx,wy]=rec.window.center_px,[ww,wh]=rec.window.size_mm
  const ox=454.57,oy=397.42
  const hX=(opts.head_mm?57.18:58.12)/ww,hY=54.25/wh
  assert.ok([hX,hY].every(t=>t>=.84&&t<=1.18),'Head cannot be used for re-drawing')
  const scaleHead=clamp(hY,.95,1.1)
  const out=new PNG({width:2*n,height:2*n});out.data.fill(255)
  const report={stage:'reference_only',dispatch:false,source:rec.sha256,core:rec.plate,cells:{},use:'提供给重绘模型。不可交付混元。'}
  function readData(idx,x,y){return 4*((y+(idx>>1)*s)*stride+x+(idx%2)*s)}
  const bodySpan=plate.views.map((key,id)=>{
    const data=rec.views[key],y0=data.gap[1],y1=data.floor
    let l=s,r=0
    for(let y=y0;y<y1;y++)for(let x=0;x<s;x++){
      const u=readData(id,x,y)
      if(Math.min(src.data[u],src.data[u+1],src.data[u+2])<220){l=Math.min(x,l);r=Math.max(x,r)}
    }
    return (r-l+1)/ppm
  })
  // Preserve the scale of a deliberately compact frontal silhouette. The
  // two profiles independently need space in front of the hardware envelope.
  const avgWidth=(bodySpan[0]+bodySpan[2])/2,avgDepth=(bodySpan[1]+bodySpan[3])/2
  const factor=opts.factor||1
  assert.ok(Number.isFinite(factor)&&factor>=.8&&factor<=1.28)
  // Fit prospective side details around real connector rings before asking
  // for a new drawing. Neither this underlay nor these guide offsets are used
  // by the delivery transform. All four views still have to be remeasured.
  const headExtra=opts.head_mm??0,bodyExtra=opts.body_mm??0
  assert.ok([headExtra,bodyExtra].every(t=>Number.isFinite(t)&&t>=0&&t<=10))
  if(headExtra||bodyExtra)report.reserve={head_mm:headExtra,body_mm:bodyExtra}
  const width=opts.width||clamp(Math.max(avgWidth*factor,bodyExtra>0?avgWidth+2*bodyExtra:0),62,77)
  const depth=opts.depth||clamp(avgDepth*factor,64,Math.max(68,Math.min(76,width+2)))
  if(factor!==1)report.volumeGuideFactor=factor
  report.guideSpanMm={width,depth}
  for(const [idx,k] of plate.views.entries()){
    const a=rec.views[k],sign=idx===1?1:-1,[yt,yb]=a.gap,{first,endExclusive}=plate.seams[idx]
    const kx=idx%2?scaleHead:hX
    // Guide only. A wide cocoon may need to come in as well as expand.
    const scaleBody=clamp((idx%2?depth:width)/bodySpan[idx],.8,1.28)
    const side=a.profile
    const shiftHead=a.axis+a.axis_delta_mm*ppm/2
    const shiftBody=a.axis-a.axis_delta_mm*ppm/2
    const front=rec.views.front
    const headY=(first-oy)/((front.gap[0]-wy)/ppm*m)
    const ky=clamp(headY*(front.gap[0]-front.top)/(yt-a.top),.87,1.16)
    const scaleLower=(plate.desk-endExclusive)/(a.floor-yb)
    const sy=ky*m/ppm,sx=kx*m/ppm,sb=m/ppm*scaleBody
    if(side)assert.ok(side.tilt>=14&&side.tilt<=26&&side.front_allowance_mm>=-1&&side.front_allowance_mm<=12,'Profile direction unsafe')
    report.cells[k]={sx,sy,sb,scaleLower,sourceGap:a.gap,bodySpan:bodySpan[idx],previousProfile:side}
    for(let y=0;y<n;y++){
      if(y>=first&&y<endExclusive)continue
      const head=y<first
      const yy=head?yt+(y+.5-first)/sy:yb+(y+.5-endExclusive)/scaleLower
      if(yy<0||yy>=s)continue
      const lo=clamp(yy-.5,head?0:yb,head?yt-1:s-1),i=Math.floor(lo),j=Math.min(head?yt-1:s-1,i+1),t=lo-i
      // The aperture is frozen. Move only the cheeks outside that boundary.
      // Both profiles stay in the measured 20-degree frame.
      const z=(plate.desk-y-.5)/m
      const flare=headExtra*smooth((z-42)/15)*smooth((104-z)/23)
      let rim=0
      if(head&&idx===0&&flare>0){
        let q=Math.round(ox)
        while(q<n&&fixed.data[4*(y*2*n+q)]===27)q++
        rim=Math.max(0,(q-ox)/m)
      }
      for(let x=0;x<n;x++){
        const dst=4*((y+(idx>>1)*n)*2*n+(idx%2)*n+x)
        let xx=(x+.5-n/2)/(head?sx:sb)+(head?shiftHead:shiftBody)
        if(head&&idx===0)xx=wx+(x+.5-ox)/sx
        if(head&&flare>0&&(idx===0||idx===2)){
          const u=(x+.5-(idx===0?ox:n/2))/m
          const ramp=idx===0?Math.max(rim,12):0
          const step=Math.max(3.8,((idx===0?34.8:35.4)-ramp))
          const delta=clamp((Math.abs(u)-ramp)/(step+flare),0,1)
          xx-=Math.sign(u)*flare*delta*m/sx
        }
        if(head&&side){
          // Inverse map an observed sloped profile to the 20 degree target. Protect neck and back.
          const z=(plate.desk-y-.5)/m,rawZ=(.5*(yt+yb)-yy)/ppm+40.4166667
          const edge=(12.95576279+side.front_allowance_mm-(rawZ-72.76235)*tan(side.tilt))*kx
          const expected=12.95576279+3.85-(z-72.76235)*tan(20)
          const u=sign*(x+.5-n/2)/m
          const w=smooth((z-42)/11)*smooth((113-z)/14)*smooth((u-expected+32)/30)
          xx+=sign*(edge-expected)*w*m/sx
        }
        if(xx<0||xx>=s)continue
        const v=clamp(xx-.5,0,s-1),l=Math.floor(v),h=Math.min(l+1,s-1),q=v-l
        const p=readData(idx,l,i),du=4*(h-l),dv=4*stride*(j-i),rgb=src.data
        for(let c=0;c<3;c++){
          const b=p+c
          out.data[dst+c]=Math.round((1-t)*((1-q)*rgb[b]+q*rgb[b+du])+t*((1-q)*rgb[b+dv]+q*rgb[b+dv+du]))
        }
        // The only fixed dark area is the unified real bezel + mics + glass.
        if(idx===0&&head&&fixed.data[dst]===27&&fixed.data[dst+1]===32)out.data.set([27,32,39],dst)
      }
    }
  }
  return {underlay:PNG.sync.write(out),report}
}
if(require.main===module){
  const [src,audit,dir,factor,head,body]=process.argv.slice(2)
  const obj=layout(fs.readFileSync(src),JSON.parse(fs.readFileSync(audit,'utf8')),
       {factor:factor?Number(factor):1,head_mm:Number(head||0),body_mm:Number(body||0)})
  fs.mkdirSync(dir,{recursive:true})
  fs.writeFileSync(path.join(dir,'underlay.png'),obj.underlay)
  fs.writeFileSync(path.join(dir,'underlay.json'),JSON.stringify({...obj.report,sha256:hash(obj.underlay)},null,2)+'\n')
}
module.exports={layout}
