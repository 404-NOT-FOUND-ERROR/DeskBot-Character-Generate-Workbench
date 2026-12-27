"""Make a self-contained review archive. No directories of jobs or machine settings are copied."""
from pathlib import Path
import hashlib,json,subprocess,zipfile,sys,shutil,tempfile,os,re
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
TITLE='DeskBot-S17-Workbench.zip'
LANDING='''<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="0;url=drawing/17/index.html"><title>DeskBot · 愿望工坊</title>
<body style="font:18px/1.7 system-ui;margin:8vw"><h1>DeskBot · 愿望工坊</h1><a href="drawing/17/index.html">打开八版交互对照</a>
<p>请先把压缩包全部解压到本地，再打开此页。</p></body></html>'''
NOTES='''DeskBot  S17   /   愿望工坊 · 八版数字试制

先将整个压缩包解压到路径较短的目录。保留文件夹层级，双击 index.html。
浏览器禁止自动跳转时，打开 drawing/17/index.html。
从顶部选择角色。拖动滑块，对照意向、原模、单色装配和配色。
“试制文件”指向当前角色的独立 ZIP。请再解压一次再使用。
共八款造型和九个试制包。三瓣酥有两种接缝，页首切换，选一套登记即可。
“配合试片”适用于此次 A1 mini 0.4 mm 喷嘴、哑光 PLA 配置。

本包供离线审阅和取件，不含生成器权重、打印指令或设备登记信息。
主件为单色 3MF。涂装是配色预览。装配、电机、声学和识别仍需验证。
方法和测量限制见 drawing/17/README.md。
SHA256SUMS.txt 记录本包内每份文件的校验值，清单本身除外。
'''
def sources():
    listing=json.loads(subprocess.check_output(['node',str(HERE/'test.cjs'),'--files'],cwd=ROOT))
    paths=set(listing)-{'index.html'}
    def extra(f):
        f=f.resolve(strict=True)
        paths.add(f.relative_to(ROOT).as_posix())
    for k in ['marks.json','gates.json','personas.json','guide/plate.json','guide/S17-keep.png']:
        extra(HERE/k)
    for k in ['volume/*/evidence.json','reserve/*/evidence.json','cases/*/generation.json','volume/*/underlay.json','reserve/*/underlay.json']:
        for f in HERE.glob(k):extra(f)
    prev=HERE.parent/'16'
    for k in ['index.html','README.md','adjust.json','audit.json','profiles.json','intent.json']:
        extra(prev/k)
    for folder,ext in [('raw','*.png'),('art','*.png'),('inputs','*.json')]:
        for p in (prev/folder).glob(ext):extra(p)
    for r in json.loads((prev/'audit.json').read_text(encoding='utf8'))['rows']:
        extra(prev/r['baseline'])
    for f in (HERE/'README.md',prev/'README.md'):
        for ref in re.findall(r'\]\(([^)]+)\)',f.read_text(encoding='utf8')):
            if ref.startswith(('https://','http://','#')):continue
            extra(f.parent/re.split('[?#]',ref)[0])
    for f in listing:
        if f.endswith('-A1mini.zip'):extra((ROOT/f).parent/'result.json')
    extra(ROOT/'release/S17-17/gauge/calibration.json')
    # Include only files with explicit review roles. Refuse symlinks, sibling directories or private files.
    allowed={'.js','.css','.svg','.html','.png','.json','.md','.glb','.blend','.stl','.zip','.3mf'}
    for k in paths:
        f=ROOT/k
        if (not k.startswith(('jobs/','release/S17-17/','runs/','drawing/15/','drawing/16/','drawing/17/'))
            or not f.is_file() or f.resolve()!=f or f.suffix not in allowed or '..' in Path(k).parts):
            raise ValueError('Unexpected review file '+k)
        if f.suffix in {'.json','.html','.js','.md','.css'} and re.search(br'(?i)\b[a-z]:[\\/]',f.read_bytes()):
            if k!='drawing/17/README.md':raise ValueError('Review local path in '+k)
    return sorted(paths)

def sha256(stream,target=None):
    h=hashlib.sha256()
    for block in iter(lambda:stream.read(1024*1024),b''):
        h.update(block)
        if target is not None:target.write(block)
    return h.hexdigest()

def verify(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        checks={k:h for h,k in (x.split('  ',1) for x in z.read('SHA256SUMS.txt').decode().splitlines())}
        if len(names)!=len(checks)+1 or set(names)!=set(checks)|{'SHA256SUMS.txt'}:
            raise ValueError('Invalid file list')
        for name,h in checks.items():
            with z.open(name) as f:
                if sha256(f)!=h:raise ValueError('Archive mismatch '+name)
        for name in ('index.html','drawing/17/index.html','drawing/17/README.md','drawing/17/data.js','drawing/17/studio.js'):
            if name not in checks:raise ValueError('Missing '+name)
        if len([k for k in names if k.endswith('-A1mini.zip')])!=9:raise ValueError('Kit count')
        return len(names)

def build(dst):
    dst=dst.resolve()
    if dst.suffix.lower()!='.zip' or dst.exists():raise FileExistsError('Choose a new .zip name')
    files=sources()
    total=sum((ROOT/k).stat().st_size for k in files)
    if shutil.disk_usage(dst.parent).free<total+600*1024**2:raise OSError('Please choose a volume with more free space')
    print('Packing',len(files),'assets,',round(total/1e6,1),'MB uncompressed',flush=True)
    digests={}
    with tempfile.TemporaryDirectory(dir=dst.parent,prefix='s17-review-') as stage:
        tmp=Path(stage)/TITLE
        with zipfile.ZipFile(tmp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
            for k,s in [('index.html',LANDING),('如何使用.txt',NOTES)]:
                data=s.encode('utf8')
                digests[k]=hashlib.sha256(data).hexdigest()
                z.writestr(k,data)
            for k in files:
                f=ROOT/k
                if k=='drawing/17/index.html':
                    data=f.read_bytes().replace(b' data-assets="github"',b'',1)
                    z.writestr(k,data)
                    digests[k]=hashlib.sha256(data).hexdigest()
                    continue
                info=zipfile.ZipInfo.from_file(f,arcname=k)
                info.compress_type=zipfile.ZIP_STORED if f.suffix in {'.zip','.png','.3mf','.blend'} else zipfile.ZIP_DEFLATED
                with f.open('rb') as src,z.open(info,'w') as output:digests[k]=sha256(src,output)
            z.writestr('SHA256SUMS.txt',''.join(h+'  '+k+'\n' for k,h in sorted(digests.items())))
        count=verify(tmp)
        if dst.exists():raise FileExistsError(dst)
        os.rename(tmp,dst)
    with dst.open('rb') as f:print(count,'entries',dst.stat().st_size,'bytes',sha256(f),dst)
if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'release/S17-17'/TITLE
    build(out)
