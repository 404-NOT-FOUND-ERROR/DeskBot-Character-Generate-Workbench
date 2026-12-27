'use strict';
// Reposition two already separated pieces per view. Never paint over a feature or sample across tiles.
const fs = require('node:fs');
const { PNG } = require('pngjs');
const { createHash } = require('node:crypto');
const p = JSON.parse(fs.readFileSync(0, 'utf8'));
const bytes = fs.readFileSync(p.input);
if (createHash('sha256').update(bytes).digest('hex') !== p.sha) throw Error('输入已更换');
const im = PNG.sync.read(bytes), n=im.height, N=p.cell;
if (im.width!==2*n || n!==p.sourceCell) throw Error('图幅有变');
const out = new PNG({width:2*N,height:N});
out.data.fill(255);
for (let j=0;j<2;j++) {
  const tile = p.layout[j];
  const half = j*n;
  for (const part of ['head','body']) {
    const {start,end,scale,dx,dy}=tile[part];
    const yMin=part==='head'?0:p.gap[1], yMax=part==='head'?p.gap[0]:N;
    if (!(start>=0 && end<=n && start<end && scale>0)) throw Error('无效变换');
    for(let y=yMin;y<yMax;y++){
      const sy=(y+.5-dy)/scale;
      if(sy<start || sy>=end) continue;
      const v=Math.min(end-1,Math.max(start,sy-.5)), a=Math.floor(v), b=Math.min(end-1,a+1);
      const f=v-a;
      for(let x=0;x<N;x++) {
        const sx=(x+.5-dx)/scale;
        if(sx<0 || sx>=n) continue;
        const u=Math.max(0,Math.min(n-1,sx-.5)), l=Math.floor(u), r=Math.min(n-1,l+1);
        const g=u-l, q=4*(y*2*N+j*N+x);
        const lt=4*(a*im.width+half+l),rt=4*(a*im.width+half+r);
        const lb=4*(b*im.width+half+l),rb=4*(b*im.width+half+r);
        for(let c=0;c<3;c++) out.data[q+c]=Math.round(
          (1-f)*((1-g)*im.data[lt+c]+g*im.data[rt+c])+f*((1-g)*im.data[lb+c]+g*im.data[rb+c]));
      }
    }
  }
}
fs.writeFileSync(p.output,PNG.sync.write(out));
