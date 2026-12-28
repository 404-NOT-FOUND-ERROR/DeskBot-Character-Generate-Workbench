"""Learned, device-local magnetic fingerprints. No CAD position or role is an input."""
from __future__ import annotations
import io,csv,math,re
from .common import *

BLOCK=12
SIZE=BLOCK*3
RAW_LIMIT=32767
MIN_DT=20
MAX_DT=180
MIN_SPAN=1400
MAX_TEMPLATES=128
DEFAULTS=dict(min_radius=12.,max_noise=12.,range_raw=RAW_LIMIT)
HEADERS=('device','sensor','ms','x','y','z','idle')
def positive(raw,name,lo,hi):
    n=float(raw)
    if not math.isfinite(n) or not lo<=n<=hi:raise ValueError(name+' 超出有效范围')
    return n

def frame(device,sensor,ms,xyz,idle=None):
    """A capture is from a single device at one known stationary pose, in int16 raw units."""
    if not isinstance(device,str) or not isinstance(sensor,str):raise ValueError('设备或传感器编号错误')
    if len(ms)>2400 or len(ms)<SIZE or len(xyz)!=len(ms):raise ValueError('每段需 36 至 2400 行同设备数据')
    if idle is None:idle=[1]*len(ms)
    a=np.asarray(xyz);t=np.asarray(ms);still=np.asarray(idle)
    if (a.shape!=(len(t),3) or t.ndim!=1 or still.shape!=t.shape or a.dtype.kind not in 'iuf' or
        t.dtype.kind not in 'iu' or still.dtype.kind not in 'biu' or not np.all((still==0)|(still==1))):
        raise ValueError('三轴或电机静止标记格式无效')
    if (t<0).any() or (t>4294967295).any() or not np.isfinite(a).all() or np.any(a!=np.floor(a)):
        raise ValueError('时间戳或三轴原始整数值无效')
    if (a<=-RAW_LIMIT).any() or (a>=RAW_LIMIT).any():raise ValueError('原始读数可能饱和')
    dt=np.diff(t.astype(np.int64))
    if dt.min()<MIN_DT or dt.max()>MAX_DT or t[-1]-t[-SIZE]<MIN_SPAN:
        raise ValueError('需要连续采样，建议 10 至 20 Hz。请检查时间戳和采样间隔。')
    return dict(device=safe_id(device),sensor=safe_id(sensor),ms=t.tolist(),xyz=a.astype(int).tolist(),idle=still.astype(int).tolist())

def stream_csv(text):
    if len(text)>500000:raise ValueError('CSV 太大，请只上传一段静止采样')
    reader=csv.reader(io.StringIO(text.lstrip('\ufeff')),strict=True)
    try:
        if next(reader,None)!=list(HEADERS):raise ValueError('CSV 表头应为 '+','.join(HEADERS))
        who=None;ms=[];xyz=[];idle=[]
        for i,row in enumerate(reader,2):
            if len(row)!=7 or any(not re.fullmatch('-?[0-9]{1,10}',p) for p in row[2:]):
                raise ValueError(f'CSV 第 {i} 行列数或数值无效')
            if who is not None and row[:2]!=who:raise ValueError('同一段不能混合设备或传感器')
            who=row[:2];ms.append(int(row[2]));xyz.append(list(map(int,row[3:6])));idle.append(int(row[6]))
        if not ms:raise ValueError('没有采样')
        return frame(*who,ms,xyz,idle)
    except csv.Error as exc:raise ValueError('CSV 解析失败') from exc
def csv_text(f):
    dest=io.StringIO()
    w=csv.writer(dest,lineterminator='\n');w.writerow(HEADERS)
    for ms,p,idle in zip(f['ms'],f['xyz'],f['idle']):w.writerow([f['device'],f['sensor'],ms,*p,idle])
    return dest.getvalue()

def stats(f,limits=None):
    """3 consecutive medians. Reject spikes, ramps, motor motion, frozen values and clipping."""
    f=frame(**f)
    lim={**DEFAULTS,**(limits or {})}
    a=np.asarray(f['xyz'][-SIZE:],float)
    reason=''
    if not all(f['idle'][-SIZE:]):reason='电机尚未静止'
    elif np.max(np.abs(a))>=lim['range_raw']:reason='传感器达到量程边界'
    elif not np.any(np.ptp(a,axis=0)):reason='三轴完全不变，需检查数据流'
    c=np.median(a.reshape(3,BLOCK,3),axis=1)
    center=np.median(c,axis=0)
    dev=np.linalg.norm(a-center,axis=1)
    noise=float(np.median(dev))
    wander=float(np.max(np.linalg.norm(c-center,axis=1)))
    if noise>lim['max_noise'] or wander>max(3.,lim['min_radius']*.32) or np.max(dev)>max(lim['min_radius']*.85,3.8*noise):
        reason=reason or '窗口内漂移或振动过大'
    return dict(stable=not reason,reason=reason,raw=center.tolist(),noise=round(noise,5),
                drift=round(wander,5),span_ms=f['ms'][-1]-f['ms'][-SIZE],size=SIZE,
                capture=signature([f['device'],f['sensor'],a.astype(int).tolist()]))

def baseline(f,**opts):
    if set(opts)-set(DEFAULTS):raise ValueError('未知传感器选项')
    limits={**DEFAULTS,**opts}
    for k,lo,hi in [('range_raw',100,32767),('min_radius',3,500),('max_noise',1,80)]:limits[k]=positive(limits[k],k,lo,hi)
    q=stats(f,limits)
    if not q['stable']:raise ValueError('空机基准不稳定。'+q['reason'])
    r=round(max(limits['min_radius'],q['noise']*4.5),3)
    limits['min_radius']=r
    state=dict(device=f['device'],sensor=f['sensor'],unit='raw16',schema=2,zero=q['raw'],radius=r,limits=limits,noise=q['noise'],
               baseline_sample=q['capture'])
    return dict(**state,calibration=signature(state)[:20],fields={},revision=0)

def decide(d,delta):
    """Separate accepted windows from a wider exclusion band. Never guess a nearest role."""
    dist=math.dist(delta,[0,0,0])
    hits=sorted((math.dist(delta,q['delta']),fid) for fid,q in d['fields'].items())
    r=d['radius']
    nearest=hits[0][0] if hits else None
    out=dict(magnitude=round(dist,3),nearest=None if nearest is None else round(nearest,3),radius=r)
    if dist<=r:return dict(out,status='empty',reason='已取下衣身')
    if hits and hits[0][0]<=r and dist>=2*r and (len(hits)==1 or hits[1][0]>2*r):
        return dict(out,status='known',field_id=hits[0][1],reason='与已登记的实物相符')
    if dist<3.25*r or (hits and nearest<3.25*r):
        return dict(out,status='ambiguous',reason='与空机或已登记的磁场过近，保持原角色。请复装或更换内嵌位置')
    return dict(out,status='new',reason='发现稳定的新磁场，请确认是否登记')
def observe(d,f):
    if f['device']!=d['device'] or f['sensor']!=d['sensor']:raise ValueError('设备与采样不对应，请核对传感器和空机标定')
    q=stats(f,d['limits'])
    q.update(device=d['device'],calibration=d['calibration'])
    if not q['stable'] or q['noise']>d['radius']*.36:
        return dict(q,status='moving',reason=q['reason'] or '噪声偏高，保持原角色')
    delta=[v-z for v,z in zip(q['raw'],d['zero'])]
    return {**q,**decide(d,delta),'delta':delta}

def learn(d,observed,uid):
    if (observed.get('calibration')!=d['calibration'] or observed.get('device')!=d['device'] or
        not observed.get('stable') or observed.get('status')!='new' or decide(d,observed['delta'])['status']!='new'):
        raise ValueError('读数已失效或与已有记录太接近，请重新采样')
    if len(d['fields'])>=MAX_TEMPLATES:raise ValueError('这台设备的指纹已满，请先解除不用的登记')
    if any(uid==q['print_id'] for q in d['fields'].values()):raise ValueError('该实物已有指纹，需先解除原记录')
    fid='f-'+uuid.uuid4().hex[:16]
    d['fields'][fid]=dict(print_id=safe_id(uid),delta=observed['delta'],noise=observed['noise'],
                          capture=observed['capture'],created=int(time.time()),checks=[])
    d['revision']+=1
    return fid
