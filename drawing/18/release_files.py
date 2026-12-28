"""Build the six public files and manifest from a verified print kit and geometry."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import json
import zipfile

from portable import build
from verify_kit import verify

MANIFEST='S17-Ember-SHA256SUMS.txt'
ZIP='Ember-S17-A1-mini.zip'
HTML='Ember-S17.html'
MESH='Ember-S17-geometry.glb'
COPY={'00-calibration.3mf':'trial/00-calibration.3mf',
      'Ember-S17.blend':'assembly.blend','Ember-S17-4color.3mf':'optional/Ember-S17-4color.3mf'}

def digest(path):
    with path.open('rb') as f:
        checksum=hashlib.sha256()
        for block in iter(lambda:f.read(1048576),b''):
            checksum.update(block)
        return checksum.hexdigest()

def prepare(archive,source):
    root=archive.parent
    verify(archive.name==ZIP,'Use the original kit name')
    with zipfile.ZipFile(archive) as z:
        m=json.loads(z.read('evidence/model.json'))
        verify(m['result']==digest(source) and m['result']!=m['source'],'Supply the geometry-only GLB')
        for name,entry in COPY.items():
            (root/name).write_bytes(z.read(entry))
    if source.resolve()!=(root/MESH).resolve():(root/MESH).write_bytes(source.read_bytes())
    build(archive,root/HTML)
    payload=''.join(f'{digest(root/name)}  {name}\n' for name in sorted([ZIP,HTML,MESH,*COPY]))
    (root/MANIFEST).write_text(payload,encoding='ascii',newline='\n')
    print(payload,end='')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archive',type=Path)
    p.add_argument('source',type=Path)
    a=p.parse_args()
    prepare(a.archive,a.source)
