"""Load the gallery and independently check kit hyperlinks after a real extraction."""
from pathlib import Path
import os,sys,re,tempfile,subprocess,zipfile,html.parser,urllib.parse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'drawing/17'))
import portable

class Page(html.parser.HTMLParser):
    def __init__(self,z,name):
        super().__init__()
        self.z=z;self.name=name
        self.feed(z.read(name).decode('utf-8'))
    def handle_starttag(self,tag,attrs):
        import posixpath
        for key,value in attrs:
            if key not in {'src','href'} or not value or value.startswith(('data:','https:','#')):continue
            path=posixpath.normpath(posixpath.join(posixpath.dirname(self.name),urllib.parse.unquote(value).split('#',1)[0]))
            if path not in self.z.namelist():raise ValueError((self.z.filename,self.name,path))

def verify(path):
    count=portable.verify(path)
    with tempfile.TemporaryDirectory(prefix='S17 verify ',dir=path.parent) as folder:
        dest=Path(folder)
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if (dest/n).resolve().is_relative_to(dest.resolve()) is False:raise ValueError(n)
            z.extractall(dest)
        print('Extracted',count,'entries',flush=True)
        subprocess.run([sys.executable,str(ROOT/'tests/turn17-packages.py')],cwd=ROOT,check=True,
                       env=dict(os.environ,DESKBOT_REVIEW_ROOT=str(dest)))
        for k in sorted(dest.glob('**/*-A1mini.zip')):
            with zipfile.ZipFile(k) as kit:
                for n in kit.namelist():
                    if n.endswith('.html'):Page(kit,n)
        code=r"""
        const fs=require('node:fs'),p=require('node:path'),assert=require('node:assert/strict')
        const {pathToFileURL,fileURLToPath}=require('node:url')
        const dir=p.resolve(process.argv[1])
        for(const part of ['16','17']){
          const test=fs.readFileSync('drawing/'+part+'/test.cjs','utf8')
          const load=s=>s.startsWith('.')?require(p.resolve('drawing',part,s)):require(s)
          new Function('require','__dirname',test)(load,p.join(dir,'drawing',part))
        }
        const {chromium}=require('playwright')
        async function main(){
          const browser=await chromium.launch({headless:true,channel:process.env.CHROME_CHANNEL||'chrome'})
          try{
            const page=await browser.newPage({offline:true})
            const errors=[]
            page.on('request',r=>{
              const link=r.url()
              if(link.startsWith('data:'))return
              if(!link.startsWith('file:')||!fileURLToPath(link).startsWith(dir+p.sep))errors.push(link)
            })
            page.on('pageerror',e=>errors.push(e.message))
            page.on('requestfailed',r=>{if(r.failure()?.errorText!=='net::ERR_ABORTED')errors.push(r.url())})
            await page.goto(pathToFileURL(p.join(dir,'index.html')).href)
            await page.locator('#chooser button').first().waitFor()
            assert.match(await page.locator('#name').innerText(),/三瓣酥/)
            for(const option of await page.locator('#chooser button').all()){
              await option.click()
              const file=await page.locator('#download').getAttribute('href')
              assert.ok(fs.existsSync(fileURLToPath(new URL(file,page.url()))))
              await page.evaluate(()=>Promise.all(Array.from(document.images,img=>{img.loading='eager';return img.decode()})))
            }
            await page.goto(pathToFileURL(p.join(dir,'drawing/16/index.html')).href)
            await page.evaluate(()=>Promise.all(Array.from(document.images,img=>{img.loading='eager';return img.decode()})))
            assert.deepEqual(errors,[])
            console.log('PASS offline extraction, nested kit HTML, 8 role switches, no outside resources')
          }finally{await browser.close()}
        }
        main().catch(e=>{console.error(e);process.exitCode=1})
        """
        subprocess.run(['node','-e',code,str(dest)],cwd=ROOT,check=True)
if __name__=='__main__':verify(Path(sys.argv[1]).resolve())
