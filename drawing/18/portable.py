"""Bundle the checked Ember release as a single offline fitting room, with the coupon."""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import re
import zipfile

from verify_kit import audit, sha, verify

MIME={'.png':'image/png','.svg':'image/svg+xml','.zip':'application/zip',
      '.3mf':'application/octet-stream','.json':'application/json;charset=utf-8',
      '.html':'text/html;charset=utf-8'}

def inline(src):
    verify('</script' not in src.lower(),'Cannot inline this script')
    return '<script>\n'+src+'\n</script>\n'

def build(archive:Path,output:Path):
    verify(output.suffix.lower()=='.html','Expected an HTML output')
    report=audit(archive,full=True)
    with zipfile.ZipFile(archive) as z:
        text=lambda key:z.read(key).decode('utf-8')
        d=json.loads(text('evidence/bench.json'))
        d['kit']=False
        html=text('index.html')
        scripts=re.findall(r'<script defer src="([^"]+)"></script>',html)
        verify(scripts==['data.js','turntable.js','work.js'],'Unexpected boot sequence')
        html=re.sub(r'<script defer src="[^"]+"></script>\n','',html)
        html=html.replace('<link rel="stylesheet" href="work.css">','<style>\n'+text('work.css')+'\n</style>')
        html=html.replace('id="lab" href="compare.html"','id="lab" hidden')
        files=set()
        def route(m):
            attr,name=m.groups()
            if name.startswith(('#','https://')):return m[0]
            files.add(name)
            return 'data-embedded-'+attr+'="'+name+'"'
        html=re.sub(r'\b(src|href)="([^"]+)"',route,html)
        files.update(n for n in z.namelist() if n.startswith(('media/','inputs/')) and n.endswith(('.png','.svg'))
                     and n not in ('media/tilt.png','media/front.png'))
        files.update(('trial/00-calibration.3mf','evidence/assembly/projection-audit.json'))
        blobs={name:[MIME[Path(name).suffix],base64.b64encode(z.read(name)).decode('ascii')]
               for name in sorted(files)}
        loader="""
        ;(()=>{
          const data=__FILES__,urls=new Map()
          window.emberFile=key=>{
            if(urls.has(key))return urls.get(key)
            const [type,base64]=data[key]
            let input=Uint8Array.from(atob(base64),v=>v.charCodeAt(0))
            if(key==='evidence/assembly/projection-review.html'){
              const detail=window.emberFile('evidence/assembly/projection-audit.json')
              input=new TextDecoder().decode(input).replace('href="projection-audit.json"','href="'+detail+'"')
            }
            const url=URL.createObjectURL(new Blob([input],{type}))
            urls.set(key,url)
            delete data[key]
            return url
          }
          for(const item of document.querySelectorAll('[data-embedded-src]')){
            item.src=window.emberFile(item.dataset.embeddedSrc)
          }
          for(const item of document.querySelectorAll('[data-embedded-href]')){
            item.href=window.emberFile(item.dataset.embeddedHref)
            if(!item.hasAttribute('download')){
              item.target='_blank'
              item.rel='noopener'
            }
          }
        })()
        """.replace('__FILES__',json.dumps(blobs,separators=(',',':')))
        bundle=[inline('window.EMBER='+json.dumps(d,ensure_ascii=False)+';'),
                inline(loader),inline('/*\n'+text('vendor/THREE-LICENSE.txt')+'\n*/\n'+text('vendor/three.min.js'))]
        bundle.extend(inline(text(p)) for p in ['media/mesh.js','media/spools.js',*scripts[1:]])
        html=html.replace('</body>',''.join(bundle)+'</body>')
        verify('window.emberFile=key' in html and 'window.emberInspector=' in html,'Boot scripts missing')
        output.write_text(html,encoding='utf8',newline='\n')
        print(json.dumps(dict(original=report['sha256'],sha256=sha(output.read_bytes()),
                              bytes=output.stat().st_size,embedded=len(blobs)),indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('archive',type=Path)
    ap.add_argument('output',type=Path)
    opt=ap.parse_args()
    build(opt.archive,opt.output)
