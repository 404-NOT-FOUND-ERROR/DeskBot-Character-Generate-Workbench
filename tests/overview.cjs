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
function check(link, dir = root) {
  if (link.startsWith('https://')) {
    if (link.includes('/releases/download/')) {
      assert(link.includes('/releases/download/s17-rain-17/'));
      assert(assets.has(link.split('/').at(-1)), link);
    }
    return;
  }
  const [relative, fragment] = link.split('#');
  if (!relative) return assert(document.getElementById(fragment), link);
  const file = path.resolve(dir, decodeURIComponent(relative));
  assert(file.startsWith(root + path.sep) && fs.existsSync(file), link);
  if (fragment && file.endsWith('index.html')) {
    assert(fs.readFileSync(file, 'utf8').includes('id="' + fragment + '"'), link);
  }
}
for (const el of document.querySelectorAll('a[href],img[src]')) check(el.getAttribute('href') || el.getAttribute('src'));
const buttons = Array.from(document.querySelectorAll('[data-view]'));
assert.equal(buttons.length, 4);
new Function('document', document.querySelector('script').textContent)(document);
const states = new Set();
for (const b of buttons) {
  b.click();
  assert.equal(document.querySelectorAll('[aria-pressed="true"]').length, 1);
  assert.equal(b.getAttribute('aria-pressed'), 'true');
  states.add(document.getElementById('hint').textContent);
  const figures = document.querySelectorAll('figure');
  assert.equal(figures.length, 4);
  for (const figure of figures) {
    const src = figure.querySelector('img').getAttribute('src');
    assert(src.endsWith(b.dataset.view + '.png'));
    assert.equal(src, figure.querySelector('a').getAttribute('href'));
    check(src);
  }
}
assert.equal(states.size, 4);
for (const p of ['README.md', 'docs/PROGRESS.md', 'drawing/07/README.md', 'jobs/rain-09/READ-ME.md']) {
  for (const m of read(p).matchAll(/\]\(([^)]+)\)/g)) check(m[1], path.dirname(path.join(root,p)));
}
console.log('PASS overview, 16 image states, documentation links and release filenames');
