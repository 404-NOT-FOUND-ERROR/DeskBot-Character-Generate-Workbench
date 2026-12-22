"""Continuous placement in the inner front sheet. Coordinates never identify a wearer."""
from .common import *
import math
from functools import lru_cache

@lru_cache(maxsize=1)
def planes():
    with np.load(ASSETS/'body_planes.npz') as f:
        n,h=f['n'],f['h']
    use=n[:,1]>1e-5
    return n[use],h[use]

def id_position(pt,pr=None):
    pr=pr or cfg()
    x,z=map(float,pt)
    n,h=planes()
    r=pr['identity']['bore']/2
    # A supporting plane bounds every point on the pocket mouth including the rim.
    y=(h+pr['fit_mm']-n[:,0]*x-n[:,2]*z+r*np.hypot(n[:,0],n[:,2]))/n[:,1]
    return [x,float(y.min()+.08),z]

def valid(pt,prev=()):
    x,z=pt
    if not (-15.9<=x<=15.9 and 6.8<=z<=29.9):return False
    if min(math.hypot(x+.0344,z-q) for q in (19.06,30.8))<9.4:return False
    if any(math.dist(pt,other)<10.0 for other in prev):return False
    # Stay inside the envelope even on a minimal, undecorated shell.
    pr=cfg()
    X,Y,Z=id_position(pt,pr)
    r=pr['identity']['bore']/2+1.45
    needed=pr['identity']['depth']+1.68
    for i in range(24):
        a=i*math.pi/12
        u=x+r*math.cos(a);w=z+r*math.sin(a)
        b=32.65-.015*w-.0023*w*w-.021*max(w-27,0)**2
        limit=(b-1.45)*max(0,1-abs((u+.0344)/b)**2.32)**(1/2.32)
        if limit-Y<needed:return False
    return True

def plan(key,count='auto',variant=0):
    if isinstance(variant,bool) or not str(variant).isdigit() or not 0<=int(variant)<2**31:
        raise ValueError('排布种子应为 0 到 2147483647 的整数')
    if str(count) not in ('auto','0','1','2'):raise ValueError('内嵌磁铁只支持 0、1、2 枚或自动')
    seed=signature(['s17-inner-v2',key,int(variant)])
    rng=np.random.default_rng(int(seed[:16],16))
    num=int(rng.integers(1,3)) if str(count)=='auto' else int(count)
    points=[]
    for i in range(256):
        if len(points)==num:break
        x,z=np.round(rng.uniform([-15.9,6.8],[15.9,29.9]),2).tolist()
        if valid([x,z],points):points.append([x,z])
    if len(points)!=num:raise ValueError('内壁可用深度不足，调整丰满度或磁铁数量')
    return dict(algorithm='inner-xz-v2',points=points,count=num,variant=int(variant),
                side='body_front',mount='沿 +Y 从衣身内侧压入盲孔并固持，外观面连续',
                meaning='坐标只用于制造。安装后在各自设备上测量三轴磁场，确认后登记。')

def stock(design,route):
    role=cfg('roles')[design]
    return plan([design,route],role.get('magnet_count','auto'))

def validate(layout):
    pts=layout['points']
    if layout['algorithm']!='inner-xz-v2' or len(pts)!=layout['count'] or len(pts)>2:
        raise ValueError('无效磁铁排布')
    for i,p in enumerate(pts):
        if not valid(p,pts[:i]):raise ValueError('内置磁位过近、越界或缺少外壁')
    return pts
