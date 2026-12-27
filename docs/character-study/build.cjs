'use strict';
// Regenerate both exports from the reviewed catalogue. No API, images or model services needed.
const fs = require('node:fs');
const path = require('node:path');
const file = name => path.join(__dirname, name);
const read = name => fs.readFileSync(file(name), 'utf8');
const data = JSON.parse(read('library.json'));
const source = read('page.tpl').replace('__LIBRARY__', () => JSON.stringify(data).replaceAll('<', '\\u003c'))
  .replace('__READER__', () => read('reader.js').trim() + '\nshow(false);');
const q = value => '"' + String(value ?? '').replaceAll('"', '""') + '"';
const rows=[['索引','角色','系列','中文短名（研究用）','款式','角色背景（官方转述）','角色方法（研究解读）','系列观察方向','系列观察问题','精读标题','单款解读','S17 转译','关联方案','故事出处','官方系列页','单款图源']];
for (const item of data.items) {
  const s=data.series[item.series],ip=data.ips[s.ip],n=data.studies[item.key] || {};
  rows.push([item.key,ip.name,s.name,s.zh,item.name,ip.story,ip.design,s.tag,s.question,n.title,n.observation,n.transfer,n.route,ip.url,s.url,item.image]);
}
fs.writeFileSync(file('catalog.csv'), '\ufeff' + rows.map(row=>row.map(q).join(',')).join('\r\n') + '\r\n');
fs.writeFileSync(file('index.html'),source);
console.log('Exported', rows.length-1, 'entries,',Object.keys(data.studies).length,'close readings.');
