"""Local preservation witnesses. A crest score is a finite difference over
a fixed 5 mm span, not a physical minimum wall or a general meaning detector.
"""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from studio.common import read,digest,signature
from studio.turnaround import boxes,N,MM,SPEC

PROFILE='center_two_grooves/1'
LEVELS=[18.,26.]
WINDOW=[4.5,11.5]
BASELINE=2.5
SIGMA=.50
CONTRAST=18.
GEOMETRY=.25

def rule():
    return signature([PROFILE,LEVELS,WINDOW,BASELINE,SIGMA,CONTRAST,GEOMETRY])

def measure(A,ppm,x0,z0,photo=False):
    x=(np.arange(A.shape[1])+.5-x0)/ppm
    z=(z0-np.arange(A.shape[0])-.5)/ppm
    pts=(z>=LEVELS[0])&(z<LEVELS[1])
    active=np.ix_((z>14.)&(z<30.),abs(x)<18.)
    if not np.isfinite(A[active]).all():
        return dict(available=False,passed=False,tip='前胸指定范围不连续，无法确认两道凹槽。')
    # Both directions use the same raster and coordinate frame. No feature alignment.
    grid=gaussian_filter(A.astype('f8'),SIGMA*ppm,mode='nearest')
    h=round(BASELINE*ppm)
    B=.5*(np.roll(grid,h,1)+np.roll(grid,-h,1))-grid
    m=[]
    for side in [-1.,1.]:
        it=(x*side>WINDOW[0])&(x*side<=WINDOW[1])
        peak=B[pts][:,it].max(1)
        m.append(round(float(np.median(peak)),3))
    limit=CONTRAST if photo else GEOMETRY
    ok=min(m)>=limit
    result=dict(available=True,passed=ok,response=m,interval=LEVELS,region=WINDOW,window_mm=2*BASELINE,
        sigma_mm=SIGMA,unit='luminance_0_255' if photo else 'mm',minimum=limit,
        samples=int(pts.sum()),rule=rule(),tip='' if ok else
        ('胸前分层阴影不清楚，请让中间一瓣明显高于两侧，两条圆槽都有接触阴影。' if photo else
         '胸前两侧未同时测到清晰的起伏。请回到四面重绘，让侧面也看见凸起的中瓣和压低的两道分界。'))
    if not photo:
        spread=grid[pts][:,abs(x)<3.].mean(1)-grid[pts][:,(abs(x)>=10.5)&(abs(x)<13.5)].mean(1)
        result['central_projection_mm']=round(float(np.median(spread)),3)
        result['interpretation']='每行左右各找一处向内弯折，取 5 mm 跨距中点相对弦的落差，再对各行取中位数。不是凹槽绝对深度。'
    return result

def art(plate):
    im=boxes(plate)['front']
    if im.shape[:2]!=(N,N):raise ValueError('凹槽检查需要已校准的四面稿。')
    gray=np.rint(im@np.array([.299,.587,.114]))
    return dict(measure(gray,MM,N*.5,SPEC['desk'],True),source=digest(plate))

def relief(path):
    from alignment import X0,Z0,PPM
    with np.load(path) as data:
        return dict(measure(data['front_d'],PPM,X0,Z0),source=digest(path))

def difference(a,b):
    """Compare pairs of identical rays, never filling missing or removed pixels."""
    from alignment import X0,Z0,PPM
    with np.load(a) as before,np.load(b) as after:
        y,x=np.indices(before['front'].shape)
        z=(Z0-y-.5)/PPM
        col=(x+.5-X0)/PPM
        def region(keys,mask):
            hits=[]
            for key in keys:
                visible=mask&before[key]&after[key]
                hits.append(np.abs(before[key+'_d'][visible]-after[key+'_d'][visible]))
            D=np.concatenate(hits)
            if not np.isfinite(D).all() or not len(D):raise ValueError('缺少有效局部深度。')
            return dict(count=len(D),coverage=round(len(D)/(len(keys)*mask.sum()),5),
                median_mm=round(float(np.median(D)),3),p90_mm=round(float(np.percentile(D,90)),3),
                within_one=round(float(np.mean(D<=1.)),6))
        return dict(before=digest(a),after=digest(b),pitch=1./PPM,
            side=region(('left','right'),(z>55)&(z<95)&(abs(col)<18)),
            cheek=region(('front',),(z>65)&(z<88)&(abs(col)>=29)&(abs(col)<=39)),
            note='只统计原模和装配后同时命中的投影射线。侧面取高度 55 至 95 mm、前后各 18 mm。正面取高度 65 至 88 mm、距中心 29 至 39 mm。')

def study(job):
    q=Path(job)/'four'
    a=q/'raw_maps.npz';b=q/'shell/projection.npz'
    for src in (a,b):
        if digest(src)!=read(src.parent/'projection-audit.json')['from_maps']:
            raise ValueError('局部深度依据变化。')
    return dict(comparison=difference(a,b),drawing=art(Path(job)/'sheet.png'),raw=relief(a),final=relief(b))
