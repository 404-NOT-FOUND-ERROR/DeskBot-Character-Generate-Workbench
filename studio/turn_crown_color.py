"""Analytical paint projection onto the verified STL. It is never a geometry input.

Pair upper swatches across the two profiles and the reverse image, and sample
a distinct frontal tuft colour only when all four drawings agree about it.
"""
import numpy as np
import cv2
from studio.turn_swatches import pair,components,blob
from interface import smin,smax,ease
from alignment import PPM,X0,Z0

def landmarks(source,colors,region,plate,primary):
    top=region['top']
    marks={k:components(v) for k,v in colors.items()}
    back=pair(marks['back'],(95.,125.),(11.,32.))
    if not back:return
    center=[]
    for view,sign in [('left',-1),('right',1)]:
        it=[a for a in marks[view] if 95.<a['z']<125. and abs(a['z']-top['z'])<6 and a['w']>8]
        if len(it)!=1:return
        center.append(sign*it[0]['x'])
    if abs(center[0]-center[1])>5. or abs(back['x']-top['x'])>5:return
    r=dict(center=round(float(np.mean(center)),3),rear=back)
    # Read a single upper accent in the source and ensure it survives on all views.
    color=np.frombuffer(bytes.fromhex(primary[1:]),'u1').reshape(1,1,3)
    hue,sat,light=cv2.cvtColor(color,cv2.COLOR_RGB2HSV)[0,0].astype(int)
    accents=[]; hues=[]
    for k in ('front','left','back','right'):
        im,valid,_,z=source[k]
        h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_RGB2HSV).astype('i2'))
        m=valid&(z>top['z']-top['h']*.5)&(abs((h-hue+90)%180-90)<9)&(s>sat+11)&(v>=114)
        m=cv2.morphologyEx(m.astype('u1'),cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5)))>0
        found=[b for b in components(m) if abs(b['x'])<8 and b['mm2']>75. and b['w']<37]
        if len(found)!=1:break
        accents.append(found[0])
        hues.append(np.percentile(im[m],39,axis=0))
    if len(accents)==4 and np.max(np.ptp(np.stack(hues),axis=0))<45.:
        r.update(accent='#'+bytes(np.uint8(np.median(hues,axis=0))).hex().upper(),spot=accents[0])
    # A small one-sided lower accent must appear on the corresponding side in the source.
    tail=[a for a in marks['back'] if 9.<a['z']<25. and abs(a['x'])>14 and 7.<a['w']<17]
    if len(tail)==1:
        t=tail[0]
        x=-t['x']
        side='left' if x>0 else 'right'
        obs=[a for a in marks[side] if abs(t['z']-a['z'])<4. and a['x']*x>0 and abs(a['x'])>15.]
        if len(obs)==1:
            v,u=np.indices(plate.shape)
            col=(u-X0+.5)/PPM
            row=(Z0-v-.5)/PPM
            band=(abs(col-x)<.5*t['w'])&(abs(row-t['z'])<.5*t['h'])&np.isfinite(plate)
            if band.sum()>50:
                outside=band&(plate>np.percentile(plate[band],65))
                tx,ty,tz=[float(np.median(a[outside])) for a in (col,-plate,row)]
                if ty< -19. and abs(tx-x)<5.:
                    r.update(reverse=dict(x=round(tx,3),y=round(ty,3),z=round(tz,3),w=t['w'],h=t['h']))
    return r

def refine(points,group,regions,matched,pair_fields):
    x,y,z=points.T
    cream,accent=pair_fields
    tuft=None
    if group=='head':
        a=regions['top'];b=matched['rear']
        half=.5*(a['w']+b['w'])
        dz=abs(x)-.5*(a['x']+b['x'])
        h=.5*(a['z']+b['z'])-.55*.5*(a['h']+b['h'])
        bottom=h-.475*dz+.019*dz**2+.011*(y-matched['center'])**2
        inner=abs(x)-(.5*(a['x']+b['x'])-.51*half)-.015*(z-h)
        base=smin(z-bottom,inner,2.1)
        base=smin(base,matched['center']+.8*half-y,2.4)
        cream=np.where(z>88.,base,cream)
        if 'accent' in matched:
            spot=matched['spot']
            width=min(.46*spot['w'],a['x']-.38*a['w'])
            mid=x-.16*spot['x']
            floor=spot['z']-spot['h']*.35+.011*mid**2+.012*(y+4.)**2
            tuft=smin(width-abs(mid),z-floor,4.8)
            tuft=smin(tuft,-cream,1.5)
    elif 'reverse' in matched:
        t=matched['reverse']
        tip=blob(x-t['x'],y-t['y']-.9,z-t['z'],.56*t['w'],6.2,.47*t['h'])
        cream=np.maximum(cream,tip)
    return (cream,accent),tuft
