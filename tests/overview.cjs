'use strict';
// All sample links, directional image states and archive references must resolve locally.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {parseHTML} = require('linkedom');
const root = path.resolve(__dirname, '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');
const {document} = parseHTML(read('index.html'));
const assets = new Set(read('docs/SHA256SUMS.txt').trim().split(/\r?\n/).map(line => {
  const pair = line.split('  ');
  assert.match(pair[0], /^[a-f0-9]{64}$/);
  return pair[1];
}));
assert.equal(assets.size, 9);
const current = new Set(read('docs/S17-WishLab-SHA256SUMS.txt').trim().split(/\r?\n/).map(line => {
  const [hash, name] = line.split('  ');
  assert.match(hash, /^[a-f0-9]{64}$/);
  return name;
}));
assert.equal(current.size, 20);
const ember = new Set(read('docs/S17-Ember-SHA256SUMS.txt').trim().split(/\r?\n/).map(line => {
  const [hash, name] = line.split('  ');
  assert.match(hash, /^[a-f0-9]{64}$/);
  return name;
}));
assert.equal(ember.size, 6);
function check(link, dir = root) {
  if (link.startsWith('https://')) {
    if (link.includes('/releases/download/')) {
      const [tag, name] = link.split('/').slice(-2);
      const release = tag === 's17-ember-18' ? ember : tag === 's17-wishlab-1' ? current : tag === 's17-rain-17' ? assets : null;
      assert(release && release.has(name), link);
    }
    return;
  }
  const [relative, fragment] = link.split('#');
  if (!relative) return assert(document.getElementById(fragment), link);
  const file = path.resolve(dir, decodeURIComponent(relative.split('?')[0]));
  assert(file.startsWith(root + path.sep) && fs.existsSync(file), link);
  if (fragment && file.endsWith('index.html')) {
    assert(fs.readFileSync(file, 'utf8').includes('id="' + fragment + '"'), link);
  }
}
for (const el of document.querySelectorAll('a[href],img[src]')) check(el.getAttribute('href') || el.getAttribute('src'));
const buttons = Array.from(document.querySelectorAll('[data-view]'));
assert.equal(buttons.length, 5);
new Function('document', document.querySelector('script').textContent)(document);
const states = new Set();
for (const b of buttons) {
  b.click();
  assert.equal(document.querySelectorAll('[aria-pressed="true"]').length, 1);
  assert.equal(b.getAttribute('aria-pressed'), 'true');
  states.add(document.getElementById('hint').textContent);
  const figures = document.querySelectorAll('figure');
  assert.equal(figures.length, 4);
  const side=b.dataset.view;
  const view=side==='holdout'?'intent45':side;
  const input={front:'01-front',left:'02-right',back:'03-back',right:'04-left',holdout:'intent'}[side];
  const old=side==='holdout'?'four-45':'raw-'+view;
  const expected=['drawing/18/inputs/web18-ember/'+input,
    side==='right'?'drawing/18/media/old-raw-right':'drawing/17/media/ember-crest/'+old,
    'drawing/18/media/raw-'+view,'drawing/18/media/clay-'+view];
  for (const [i, figure] of figures.entries()) {
    const src = figure.querySelector('img').getAttribute('src');
    assert.equal(src, expected[i] + '.png');
    assert.equal(src, figure.querySelector('a').getAttribute('href'));
    check(src);
  }
}
assert.equal(states.size, 5);
for (const stem of ['README','docs/QUICKSTART']) {
  const file=path.basename(stem);
  assert(read(stem+'.md').includes('[简体中文]('+file+'.zh-CN.md)'));
  assert(read(stem+'.zh-CN.md').includes('[English]('+file+'.md)'));
}
for (const p of ['README.md','README.zh-CN.md','docs/QUICKSTART.md','docs/QUICKSTART.zh-CN.md','docs/本机引擎.md','docs/PROGRESS.md','drawing/07/README.md','drawing/17/README.md','drawing/18/README.md','jobs/rain-09/READ-ME.md']) {
  for (const m of read(p).matchAll(/<img src="([^"]+)"/g)) check(m[1], path.dirname(path.join(root,p)));
  for (const m of read(p).matchAll(/\]\(([^)]+)\)/g)) check(m[1], path.dirname(path.join(root,p)));
}
console.log('PASS overview, 20 image states, documentation links and release filenames');
