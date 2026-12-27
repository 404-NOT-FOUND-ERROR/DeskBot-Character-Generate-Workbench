'use strict';
// Engineering review, separate from the feed. Use the native camera and the measured closed loop.
const {Resvg}=require('@resvg/resvg-js');
const fs=require('node:fs'),path=require('node:path');
const read=name=>fs.readFileSync(path.resolve(__dirname,name));
const ref=JSON.parse(read('source.json')),job=JSON.parse(read('request.json'));
const rim=JSON.parse(read('../06/rim.json'));
const outline='M'+rim.projected_rim_px.map(pt=>pt.join(',')).join('L')+'Z';
const draw=(x,name,boundary)=>`
<svg x="${x}" y="0" width="690" height="618" viewBox="229 204 451 404" overflow="hidden">
  <image width="${ref.width_px}" height="${ref.height_px}" href="data:image/png;base64,${read(name).toString('base64')}"/>
  ${boundary?'<path d="'+outline+'" fill="none" stroke="#1686dc" stroke-width="1.45"/>':''}
</svg>`;
const diagram=`<svg xmlns="http://www.w3.org/2000/svg" width="1380" height="618" viewBox="0 0 1380 618">
  <rect width="1380" height="618" fill="white"/>
  ${draw(0,ref.file,true)}${draw(690,job.images[0],false)}
</svg>`;
fs.writeFileSync(path.join(__dirname,'S17-frame-review.png'),new Resvg(diagram).render().asPng());
