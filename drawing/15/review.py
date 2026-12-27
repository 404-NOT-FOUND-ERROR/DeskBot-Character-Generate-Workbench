"""Build the offline S17 single-view review. No generation or upload."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from studio.common import read,digest,dump,atomic,encode
from studio.intent_window import HERE,FEED,GEOM,reference,request,check,compose

def build():
    g=read(GEOM)
    ref=reference()
    roles=read(HERE/'intent.json')['roles']
    inputs=[]
    rows=[]
    if not check(FEED)['passed']:raise ValueError('底图本身有误。')
    for role in roles:
        k=role['key']
        src=HERE/'raw'/(k+'r.png')
        dst=HERE/'art'/(k+'.png')
        job=request(role)
        job.update(output=src.relative_to(HERE).as_posix(),sha256=digest(src))
        dump(HERE/'inputs'/(k+'.json'),job)
        r=check(src)
        old=check(GEOM.parent/'raw'/(k+'q.png'))
        if old['passed']:raise ValueError('旧版有框图被错误放行。')
        if not r['passed']:raise ValueError((k,r['errors']))
        inputs.append(dict(raw=src,dst=dst,report=r))
        rows.append(dict(key=k,title=role['title'],wish=role['wish'],raw=job['output'],
            output=dst.relative_to(HERE).as_posix(),prompt='inputs/'+k+'.json',actual=r,previous=old))
    for row,material in zip(rows,compose(inputs),strict=True):row['material']=material
    H=np.array(g['camera']['P'])@np.array([g['screen_right']+[0],g['screen_up']+[0],g['glass_center_mm']+[1]]).T
    data=dict(reference=ref['reference'],ref_sha=ref['sha256'],policy=ref['policy'],mask=ref['alpha'],
        size=g['size'],items=rows,swipe_mm=[40,12],physical_verified=False,dispatch=False,stage='single_intent',
        rim=g['rim'][::4],H=H)
    dump(HERE/'audit.json',data)
    if (HERE/'page.html').exists():
        template=(HERE/'page.html').read_text(encoding='utf8')
        inline=json.dumps(data,ensure_ascii=False,default=encode,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
        atomic(HERE/'index.html',template.replace('/*DATA*/null',inline))
    for row in rows:print(row['title'],row['actual']['passed'],row['previous']['passed'],row['material'])
if __name__=='__main__':build()
