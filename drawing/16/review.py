"""Single-view S17 sketch comparison. Six archived originals. Nothing is sent to a service."""
from pathlib import Path
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from studio.common import atomic,digest,dump,read,encode
from studio.intent_window import FEED,GEOM,check,compose,reference,request

def run():
    r=reference()
    g=read(GEOM)
    data=read(HERE/'adjust.json')
    previous=read(HERE/'intent.json')
    charts=read(HERE/'profiles.json')
    before={t['key']:t for t in previous['roles']}
    rows=[];jobs=[]
    for role in data['roles']:
        k=role['key']
        old='ember' if k=='ember' else 'loom'
        entry=dict(key=k,title=role['title'],wish=role['wish'],baseline='../15/art/'+old+'.png')
        for generation,setting,brief,field in [('a','sculpt_trial',before[k],'first'),('b','sculpt',role,'second')]:
            raw=HERE/'raw'/(k+'16'+generation+'.png')
            task=request(dict(brief,intent_style=setting))
            record=check(raw)
            if task['reference_sha256']!=digest(FEED):raise ValueError('unexpected reference')
            task.update(intent_style=setting,output='raw/'+raw.name,sha256=record['sha256'])
            name='inputs/'+raw.stem+'.json'
            dump(HERE/name,task)
            entry[field]=dict(image=task['output'],request=name,checks=record)
        rec=entry['second']['checks']
        if not rec['passed'] or rec['joint']['review']:raise ValueError((k,rec))
        entry['art']='art/'+k+'.png'
        jobs.append(dict(raw=raw,dst=HERE/entry['art'],report=rec))
        rows.append(entry)
    for row,res in zip(rows,compose(jobs),strict=True):
        row['render']=res
        post=check(HERE/row['art'])
        if post['joint']!=row['second']['checks']['joint']:raise ValueError('joint changed')
        row['post']=post
        print(row['title'],row['first']['checks']['joint']['span_pct'],'->',post['joint']['span_pct'],res['locked_px'])
    H=np.array(g['camera']['P'])@np.array([g['screen_right']+[0],g['screen_up']+[0],g['glass_center_mm']+[1]]).T
    report=dict(reference='../15/'+FEED.name,reference_sha256=r['sha256'],mask_used_in_generation=False,
        size=g['size'],rim=g['rim'][::4],H=H,swipe_mm=[40,12],rows=rows,profiles=charts,
        stage='single_intent',dispatch=False,physical_verified=False)
    dump(HERE/'audit.json',report)
    if (HERE/'page.html').exists():
        template=(HERE/'page.html').read_text(encoding='utf8')
        inline=json.dumps(report,ensure_ascii=False,allow_nan=False,default=encode,separators=(',',':')).replace('<','\\u003c')
        assert template.count('/*DATA*/null')==1
        atomic(HERE/'index.html',template.replace('/*DATA*/null',inline))
if __name__=='__main__':run()
