"""Reproducible S17 four-view trial. Read source art without changing any pixels.
The project engine verifies the original GLB inputs and all unchanged engineering checks.
"""
import sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
import argparse,shutil
from studio.common import ROOT,read,dump,atomic,digest,safe_id
import run,produce

def stage(d,key):
    from paper07 import measure_views
    from view_order import guard
    if not (d/'sheet.png').exists():raise FileNotFoundError(d/'sheet.png')
    check=d/'check'
    if (check/'fingerprint.json').exists() and read(check/'fingerprint.json')['sheet']!=digest(d/'sheet.png'):
        raise ValueError('换稿请建新目录')
    if (check/'preflight.json').exists():
        rec=read(check/'preflight.json')
        from PIL import Image
        import numpy as np
        source=np.asarray(Image.open(d/'sheet.png').convert('RGB'))
        h,w=source.shape[:2]
        for i,n in enumerate(['front','left','back','right']):
            loaded=np.asarray(Image.open(check/'views'/(n+'.png')).convert('RGB'))
            if not np.array_equal(loaded,source[i//2*h//2:(i//2+1)*h//2,i%2*w//2:(i%2+1)*w//2]):
                raise RuntimeError('会话预检与原稿不符')
        if not rec.get('passed') and 'rear_processing' not in rec:
            if not (check/'legacy-measure.json').is_file():dump(check/'legacy-measure.json',rec)
            rec=guard(check,measure_views(d/'sheet.png',check))
    else:rec=guard(check,measure_views(d/'sheet.png',check))
    import subprocess
    subprocess.run(['node',str(here/'assess.cjs'),key],cwd=ROOT,check=True)
    metric=read(d/'metrics.json')
    if metric['issues']:raise ValueError('四面画稿还需重绘。'+str(metric['issues']))
    if not rec['passed']:raise ValueError(rec['errors'])
    if not metric['front']:raise ValueError('屏幕外沿无法确认')
    for cam,info in rec['views'].items():
        assert digest(check/'views'/(cam+'.png'))==info['sha256']
    dump(check/'fingerprint.json',{'sheet':digest(d/'sheet.png'),'views':{n:x['sha256']for n,x in rec['views'].items()}})
    return check

def probe(check):
    import alignment,pipeline_v3
    run.verify()
    run.stage(check,'02 Hunyuan four',lambda:run.infer(check,'four'))
    m=run.stage(check,'03 Align',lambda:alignment.align(check,'four'))
    if not m['passed']:raise ValueError('原模投影重叠率不足')
    o=pipeline_v3.infer_offset(check/'four')
    dump(check/'four/optical-preview.json',o)
    print(m['comparison'],o,flush=True)

def install(src,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if dst.is_file():
        if digest(src)!=digest(dst):raise ValueError('已经有不同的文件 '+str(dst))
    else:shutil.copyfile(src,dst)
    if digest(src)!=digest(dst):raise OSError('副本校验失败')

def build(d,key,check,job,mode,render):
    import pipeline_v3
    out,base,_=produce.address(job)
    t=check/'four'
    raw=read(t/'raw.inference.json')
    fit=read(t/'fit.json')
    opt=pipeline_v3.infer_offset(t)
    if not raw['local'] or not fit['passed'] or not raw['glb_sha256']==fit['source_sha256']==digest(t/'raw.glb'):raise ValueError('原模来源或姿态不符')
    if not raw['image_input']==read(check/'inputs.json')['four']==digest(check/'four.npz'):raise ValueError('混元输入不一致')
    if abs(opt['tilt_fit_deg']-20)>14:raise ValueError('前框拟合角度需要上游改稿')
    if not (d/'role.json').exists():raise ValueError('请在本次图稿目录内定义角色')
    for k in ['role.json','sheet.png']:install(d/k,out/k)
    produce.brief(out)
    install(d/'prompt.txt',out/'sheet-prompt.txt')
    if (d/'reference.json').exists():install(d/'reference.json',out/'reference.json')
    if (d/'concept.png').exists():install(d/'concept.png',out/'concept.png')
    if (d/'concept-prompt.txt').exists():install(d/'concept-prompt.txt',out/'concept-prompt.txt')
    dump(out/'measured.json',{'run':key,'sheet':digest(d/'sheet.png'),'frame':read(d/'metrics.json'),'projection':fit['comparison'],'screen':opt,'verified':False})
    for k in ['raw.inference.json','raw.glb','inference.log']:install(t/k,base/'four'/k)
    return produce.build(job,mode,no_render=not render)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['measure','probe','build'])
    p.add_argument('key')
    p.add_argument('--job')
    p.add_argument('--mode',choices=['plain','relief','auto'],default='plain')
    p.add_argument('--no-render',action='store_true')
    args=p.parse_args()
    if not __debug__:raise RuntimeError('assertions disabled')
    k=safe_id(args.key)
    d=here/k
    check=stage(d,k)
    if args.action=='probe':
        import revision07
        try:probe(check)
        finally:revision07.summarize(d)
    if args.action=='build':
        if not args.job:raise ValueError('--job required')
        build(d,k,check,args.job,args.mode,not args.no_render)
