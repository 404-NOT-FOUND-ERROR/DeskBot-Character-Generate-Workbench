"""Replay intent-only measurements and an isolated test of calibration order. Never call a generator."""
from pathlib import Path
import json,sys, tempfile
from importlib import import_module
from copy import deepcopy
from localized import HERE,cal,v
from studio.common import read,digest,dump,atomic
import produce
p=HERE/'results'
def diagnostic(source,second):
    # Do not alter the original rejection. Existing transforms can be tried independently of
    # a translation-only screen check. No image is released unless the original postcheck passes.
    raw=cal.checked_png(source)
    a=deepcopy(second['before'])
    why,cuts=cal.source_gates(raw,a)
    if not why or any(not m.startswith('平移后麦孔') for m in why) or not all(cuts):
        return
    try:opts,body,x=cal.solve(raw,a,cuts)
    except cal.Invalid:return
    trials=[]
    with tempfile.TemporaryDirectory() as t:
        dst=Path(t)/'result.png'
        for z,delta,rise in opts:
            try:layout=cal.layout(raw,a,cuts,(z,body,x,rise))
            except cal.Invalid:continue
            cal.place(source,dst,layout)
            post,fail=cal.postcheck(dst)
            trials.append(dict(width_delta_px=delta,rise_px=rise,errors=fail))
            if fail:continue
            d=p/'order-test'
            result=atomic(d/'diagnostic.png',dst.read_bytes())
            check,issues=cal.postcheck(result)
            assert not issues and digest(result)==post['sha']==check['sha']
            rec=dict(schema='diagnostic-only',revision=cal.REV,source_sha256=digest(source),dispatch=False,
                physical_verified=False,strict_rejection=why,after=check,trials=trials,transform=layout)
            dump(d/'diagnostic.json',rec)
            return rec

def build():
    roles=read(HERE/'roles.json')
    assert cal.REV==read(HERE.parent/'11/results/m07/report.json')['revision']
    items=[];lab=[];probes=[]
    for who in roles:
        name=who['key']
        input_dir=HERE/'input'/name
        intent=produce.intent_brief(read(input_dir/'role.json')).strip()
        assert intent==(input_dir/'intent.txt').read_text(encoding='utf8').strip()
        for step,suffix in enumerate(['','2','3']):
            k=name+suffix
            file=HERE/'raw'/(k+'.png')
            if not file.is_file():break
            if step==1:
                prev=read(p/name/'report.json')
                job=read(p/name/prev['request'])
                assert job['route']=='redraw' and job['source_sha256']==digest(HERE/'raw'/(name+'.png'))
                assert job['hashes']['S17-front-profile.png']==digest(v.base)
                text=job['instructions']
            elif step==2:
                job=read(HERE/'input'/(name+'2')/'request.json')
                assert job['reference_sha256']==digest(v.base) and job['input_sha256']==digest(HERE/'raw'/(name+'2.png'))
                text=job['instructions']
            else:text=intent
            label=who['title']+' · '+['首稿','原流程重绘','补充定位重绘'][step]
            d=p/k
            if '--replay' in sys.argv:
                cal.report(file,d,who['title'],page=False)
            rec=read(d/'report.json')
            assert rec['sha256']==digest(file)==digest(d/rec['original'])
            assert rec['revision']==cal.REV and not rec['physical_verified']
            if rec['ready_for_views']:
                assert not cal.postcheck(d/rec['calibrated'])[1]
            elif step==1:
                test=diagnostic(file,rec)
                if test:probes.append(k)
            rec.update(label=label,key=k)
            for f in ['original','request','calibrated']:
                if rec.get(f):rec[f]=k+'/'+rec[f]
            items.append(rec)
            lab.append(dict(key=k,role=name,step=step+1,title=label,raw_sha256=rec['sha256'],
                feed=digest(v.base),prompt=text,reference_count=2 if step else 1,
                visual_only=True,decision=rec['route'],errors=rec['errors'],report=k+'/report.json'))
    assert len(set(q['sha256'] for q in items))==len(items)
    summary=dict(stop='concept_only',dispatch=False,revision=cal.REV,items=lab,
        separate_diagnostics=probes,physical_verified=False)
    dump(p/'experiment.json',summary)
    cal.write_page(p,sorted(items,key=lambda c:not c['ready_for_views']))
    panel=p/'index.html'
    intro="""<details open><summary>正侧图对照实验　·　仅做意向校准</summary>
    <p>四款首稿均被退回。按原建议重绘后，「返场一秒」通过。补充装饰位置或窗口尺寸后，「烤霞」通过，「枕云站」仍需调整。10 张图包含不同轮次，不能当成 10 个独立角色。</p>
    <p>「眠梭」第二稿在原流程中仍为退回。<a href="order-test/diagnostic.png">另看先做等比校准的试验</a>，同样的输出检查能通过，结果单独存档。<a href="../../13/index.html">返回斜侧意向</a></p></details>"""
    atomic(panel,panel.read_text(encoding='utf8').replace('<main>','<main>'+intro))
    print('Original and targeted tests',[(x['key'],x['decision']) for x in lab],'calibration order only',probes)
if __name__=='__main__':build()
