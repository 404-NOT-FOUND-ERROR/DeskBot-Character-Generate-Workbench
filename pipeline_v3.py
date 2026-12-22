"""Fit a generated virtual face to the actual S17 face before performing the exact optical cut.
A scalar drive is measured on the raw GLB. There is no per-role landmark file."""
import pipeline_v2 as previous
from pipeline_v2 import frozen,make_shell,base_query,seed
from alignment import *
from scipy import stats
LOCK3=ROOT/'audit/protocol-v3.json'
make_unadapted=make_shell.engineering
def infer_offset(out):
    with np.load(out/'raw_maps.npz') as maps:y=maps['front_d']
    c=core()['frame']
    z=(Z0-np.arange(SIZE)[:,None]-.5)/PPM
    x=(X0-np.arange(SIZE)[None,:]-.5)/PPM
    reference_y=CENTER[1]-(z-CENTER[2])*sn/cs
    e=y-reference_y
    r=np.hypot(x-XC,(z-CENTER[2])/cs)
    sel=(r<.61*D_GLASS/2)&np.isfinite(e)
    if sel.sum()<5000:raise ValueError('玻璃基准可见样本不足')
    mid=np.median(e[sel])
    mad=np.median(np.abs(e[sel]-mid))
    h,w=np.nonzero(sel)
    linear=stats.linregress(z[h,0],y[sel])
    # Preserve a small rim reveal, drive only when the generated screen looks locally planar.
    if mad>2.7 or mid>19:raise ValueError('虚拟脸面定位不可靠，退回视图')
    shift=round(float(np.clip(mid-1.95,0,16)),5)
    return dict(center_y_offset_mm=round(float(mid),5),samples=int(sel.sum()),mad_mm=round(float(mad),5),
            tilt_fit_deg=round(float(-np.degrees(np.arctan(linear.slope))),3),drive_mm=shift,
            definition='正面深度图中真实屏幕中央 61% 半径内，生成面到目标玻璃沿 Y 的距离中位数。')
def displacement(x,y,z,shift):
    u,v,d=face_frame(x,y,z)
    r=np.sqrt(u*u+v*v+1.e-6)
    # The opening formula is inherited from S17. Spread the artwork outwards locally,
    # leaving the existing microphone and line-of-sight clearances untouched.
    wing=np.exp(-(((np.abs(u)*.52573-v*.85065)/r)/.29)**2)*ease((np.abs(u)*.85065+v*.52573)/r*2.6)
    rise=smax(d-13.05,0.,1.8)
    gate=30.10+.93*wing+(.518+.414*wing)*rise+.152*smax(rise-12.,0.,5.)
    reach=1.-ease((r-gate)/16.)
    k=ease((z-40.6)/11.5)
    inset=np.clip(gate-D_GLASS/2+.55,0,10.6)*reach*ease((d-7.8)/8.5)*k*ease(r/24.)
    # Roll back the frontal plane only. Gradually switch off in the outer and occipital regions.
    drive=shift*ease((d+21.)/35.)*(1.-ease((r-29.)/24.))*k
    return x-inset*u/r,y+drive+sn*inset*v/r,z-cs*inset*v/r
def use_offset(field,meta,x,y,z):
    if z.max()<44:return previous.guarded_query(field,meta,x,y,z)
    g=cfg()
    seat=g['joint_gap_mm']*.5+g['minimum_skin_mm']+g['nozzle_mm']
    yy=y*ease((np.abs(y)-seat)/(3.*seat))
    # Skip the parts of the grid guaranteed to be unaffected.
    if z.min()>131:return base_query(field,meta,x,yy,z)
    X,Y,H=displacement(x,yy,z,meta['screen_drive'])
    return base_query(field,meta,X,Y,H)
def adapt(folder,arm='four',test=False):
    folder=Path(folder);out=folder/arm
    measured=infer_offset(out)
    dump(out/'optical-fit.json',measured);msg(measured)
    def query(field,meta,x,y,z):
        return use_offset(field,{**meta,'screen_drive':measured['drive_mm']},x,y,z)
    make_shell.query_grid=query
    try:return make_unadapted(folder,arm,test)
    finally:make_shell.query_grid=base_query
def protocol():
    prev=previous.protocol()
    assert prev==read(previous.LOCK)['protocol']
    return dict(baseline=prev,delta_sha256=digest(Path(__file__)),change='自动拟合原模虚拟屏幕相对玻璃的前后偏移，先将周边造型向外让出光学窗口，再做相同开口与分缝保护。')
def start(d,op='all',source=None):
    lock=read(LOCK3)
    assert protocol()==lock['protocol']
    if source:seed(d,source)
    rev=Path(d)/'revision.json'
    if rev.is_file():assert read(rev)['protocol']==lock['protocol']
    else:dump(rev,dict(protocol=lock['protocol'],started_utc=frozen.timestamp(),first_blind=False if source else None))
    make_shell.engineering=adapt
    try:frozen.process(d,op)
    finally:make_shell.engineering=make_unadapted
    assert protocol()==lock['protocol']
    if op=='all':
        tr=Path(d)/'trace.json'
        dump(tr,dict(**read(tr),revision=read(rev)))
if __name__=='__main__':
    if sys.argv[1]=='freeze':
        if LOCK3.exists():raise ValueError('已冻结')
        dump(LOCK3,dict(at_utc=frozen.timestamp(),protocol=protocol()))
    else:
        assert sys.argv[1] in ('check','align','geometry','all')
        start(sys.argv[2],sys.argv[1],sys.argv[3] if len(sys.argv)>3 else None)
