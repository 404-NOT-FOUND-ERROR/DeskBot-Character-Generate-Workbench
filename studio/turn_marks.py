"""Numerical cross-view checks for a newly invented design with no hand-labelled parts.
Small, saturated and distinct accents can be located without classifying the character.
Only a strong contradiction blocks a job. Oblique size and depth remain advisory.
"""
from itertools import product
import cv2
import numpy as np

def channels(image):
    h,s,v=cv2.cvtColor(image,cv2.COLOR_RGB2HSV).transpose(2,0,1)
    return h.astype('i2'),s,v

def components(mask,minimum):
    cnt,lab,stats,c=cv2.connectedComponentsWithStats(mask.astype('uint8'))
    area=mask.size
    for i in np.argsort(-stats[1:,4])[:8]+1:
        frac=stats[i,4]/area
        if frac<minimum:break
        yield dict(x=round(float(c[i,0]/mask.shape[1]),4),y=round(float(c[i,1]/mask.shape[0]),4),
                   pct=round(float(frac*100),4)),lab,i

def accents(photo):
    h,s,v=channels(photo)
    y=np.arange(len(s))[:,None]/len(s)
    for side,lo,hi in [('head',.07,.594),('body',.643,.90)]:
        zone=(y>lo)&(y<hi)
        # Darker secondary mass on a uniformly saturated character is a weaker cue.
        for stricter,mask in enumerate(((s>=82)&(v>96), (s>=166)&(v>=96)&(v<=218))):
            peaks=[]
            for part,lab,i in components(zone&mask,.0016):
                if part['pct']>3.2:continue
                z=lab==i
                # Hue lives on a circle; 179 and 0 are adjacent.
                hist=np.bincount(h[z],minlength=180)
                peak=int(np.argmax(sum(np.roll(hist,k) for k in range(-3,4))))
                if np.mean(np.abs((h[z]-peak+90)%180-90)<=12)<.90:continue
                minimum=max(64,int(np.percentile(s[z],10))-20)
                ceiling=int(np.percentile(v[z],90))+16
                peaks.append(dict(part,band=side,hue=peak,s_min=minimum,v_max=min(ceiling,255),
                         strong=bool(not stricter and part['pct']>=.36)))
            if peaks:
                yield from peaks[:2]
                break

def hits(hsv,seed):
    h,s,v=hsv
    y=np.arange(len(h))[:,None]/len(h)
    m=(np.abs((h-seed['hue']+90)%180-90)<=11)&(s>=seed['s_min'])&(v>=83)&(v<=seed['v_max'])
    m&=(((y>.04)&(y<.637)) if seed['band']=='head' else ((y>.65)&(y<.94)))
    m&=np.abs(y-seed['y'])<.15
    return [p for p,_,_ in components(m,max(.00035,seed['pct']*.0012))]

def opposite_pair(items):
    return bool(items and any(a['x']<.437 and b['x']>.563 and abs(a['y']-b['y'])<.072
              and min(a['pct'],b['pct'])>.35*max(a['pct'],b['pct']) for a,b in product(items,items)))

def inspect(seed,views):
    h=views
    names={'head':'头部','body':'衣身'}
    label=names[seed['band']]+'强调色'
    def main(key):
        if h[key]:return h[key][0]['x']
        return None
    x=main('front');z=main('back')
    both=any(opposite_pair(h[k]) for k in ('front','back'))
    result=dict(seed=seed,views=h,symmetric=both,issue='',warning='')
    sure=seed['strong']
    if not any(h.values()):
        result['issue' if sure else 'warning']=label+'在四面都找不到，检查是否遗失了意向中的标志物。'
    elif not (h['left'] or h['front']):
        result['warning']=label+'在正面和朝右的侧面均不可见，请核对朝向。'
    if not both and x is not None and z is not None and abs(x-.5)>.11 and abs(z-.5)>.11:
        if (x-.5)*(z-.5)>0:
            result['issue' if sure else 'warning']=label+'在正背两面落在画面的同一边，请检查是否在背面漏了换边。'
        elif seed['x']<.369 and x>.622 and z<.395 and h['right'] and not h['left']:
            result['issue' if sure else 'warning']=label+'从右前意向的近侧换到了远侧，请检查左右翻转。'
        elif seed['x']<.369 and x<.39 and z>.61 and h['left'] and h['right']:
            a,b=h['left'][0]['pct'],h['right'][0]['pct']
            if min(a,b)>.55*max(a,b):
                result['warning']=label+'在远近两侧都很显著，检查是否重复或镜像复制。'
    return result

def locate(photo,cells):
    cues=list(accents(photo))
    hsv={k:channels(v) for k,v in cells.items()} if cues else {}
    rows=[inspect(seed,{k:hits(data,seed) for k,data in hsv.items()}) for seed in cues]
    warn=list(dict.fromkeys(r['warning'] for r in rows if r['warning']))
    if not rows:warn.append('没有稳定的小块强调色，请人工确认左右标志物。')
    return dict(method='s17-salient-v1',points=rows,warnings=warn,
                errors=list(dict.fromkeys(r['issue'] for r in rows if r['issue'])),
                semantic_recognition=False)
