"""Optional local engine weights. Only safetensors, size + SHA-256 checked."""
import hashlib,os,json,sys,time,requests,pathlib
base=pathlib.Path(__file__).resolve().parents[1]
url='https://modelscope.cn/api/v1/models/Tencent-Hunyuan/Hunyuan3D-2mv/repo/'
dest=base/'models'/'Hunyuan3D-2mv'
files=requests.get(url+'files?Revision=master&Recursive=true',timeout=30).json()['Data']['Files']
def get(name,sha=None):
    item=next(j for j in files if j['Path']==name)
    p=dest/name;p.parent.mkdir(parents=True,exist_ok=True)
    sha=sha or item['Sha256']
    def good(path):
        if not path.exists() or path.stat().st_size!=item['Size']:return False
        with open(path,'rb') as source:return hashlib.file_digest(source,'sha256').hexdigest()==sha
    if good(p):
        print('present',name);return
    t=p.with_suffix(p.suffix+'.part')
    if good(t):t.replace(p);return
    for i in range(5):
        try:
            start=t.stat().st_size if t.is_file() and t.stat().st_size<item['Size'] else 0
            with requests.get(url+'?Revision=master&FilePath='+name,headers={'Range':f'bytes={start}-'} if start else {},stream=True,timeout=(15,90)) as r:
                r.raise_for_status()
                if r.status_code==206 and not r.headers.get('Content-Range','').startswith('bytes %s-'%start):raise ValueError('range mismatch')
                if r.status_code==200:start=0
                with t.open('ab' if start else 'wb') as f:
                    for j,block in enumerate(r.iter_content(1024*1024)):
                        f.write(block)
                        if j and j%200==0:print(name,round(f.tell()/item['Size']*100,1),'%',flush=True)
            if good(t):
                t.replace(p);print('ok',name,flush=True);return
            print('length',t.stat().st_size)
        except Exception as e:
            print(type(e).__name__,str(e)[:100],flush=True)
            time.sleep(2+i)
    raise ValueError(name+' hash or network failure')
for f in ['LICENSE','NOTICE','README.md','hunyuan3d-dit-v2-mv/config.yaml']:get(f)
if '--weights' in sys.argv:get('hunyuan3d-dit-v2-mv/model.fp16.safetensors','d36f5881bcdc56726b73e517cd444c13c60732431622da7268145355c8d38e9c')

