"""S17 orthographic inputs. Fail closed on unregistered source images.
All spatial measurements use millimetres. Four distinct cameras, no symmetry synthesis.
"""
from pathlib import Path
from functools import lru_cache
import json, math, shutil, subprocess
import cv2
import numpy as np
from scipy import ndimage
from PIL import Image
from studio.common import ROOT, atomic, dump, read, digest, signature, encode
from studio import intent_window

BASE = ROOT/'drawing/17'
PLATE = BASE/'guide'
SPEC = read(PLATE/'plate.json')
RIM = read(ROOT/'drawing/06/rim.json')
CAD = read(ROOT/'assets/core.json')
ORDER = ('front', 'left', 'back', 'right')  # project camera names (faces right, then faces left)
LABEL = dict(zip(ORDER,('正面','朝右侧面','背面','朝左侧面')))
MM = SPEC['px_per_mm']
N = SPEC['frame']
DESK = SPEC['desk']/MM
SEAM = np.mean([SPEC['seams'][0][k] for k in ('first','endExclusive')])/MM
HEIGHT = DESK-SEAM
FACE = np.array(RIM['projected_rim_px'])/MM
CENTER = (FACE.min(0)+FACE.max(0))/2.
DIAM = np.ptp(FACE,axis=0)
MC = np.array(RIM['mic_px'])/MM
MIC = sorted(CAD['frame']['mic'],key=lambda a:a['origin'][0])
PROFILE=12.955762790083028
TILT=float(RIM['slope_deg'])
LIMITS=read(BASE/'gates.json')
policy='s17-print-turn/1'
class Reject(ValueError):pass

def refs():
    if (digest(ROOT/'drawing/06/rim.json')!=SPEC['rim'] or CAD['source_sha256']!=SPEC['source'][CAD['source']]
        or list(ORDER)!=SPEC['views'] or len(FACE)!=1152 or not np.allclose(
            MC,[[76-b['origin'][0],DESK-b['origin'][2]] for b in MIC],atol=.001)):
        raise Reject('前框、双麦或内核版本与四视底图不一致。')
    for name,sha in SPEC['files'].items():
        if digest(PLATE/name)!=sha:raise Reject('请从定型投影重建四视底图。')
    return SPEC['files']['S17-four.png']

def rnd(z):return round(float(z),4)
def fail(test,errors,message):
    if not test:errors.append(message)
def runs(ok):
    return np.flatnonzero(np.diff(np.r_[False,ok,False].astype('i1'))).reshape(-1,2)
def spans(m):
    return np.argmax(m,axis=1),m.shape[1]-np.argmax(m[:,::-1],axis=1)
def boxes(path):
    with Image.open(path) as f:
        if (f.format!='PNG' or f.width!=f.height or f.width%2 or not 960<=f.width<=4096
            or f.mode not in ('RGB','RGBA') or f.n_frames!=1 or (f.mode=='RGBA' and f.getextrema()[3]!=(255,255))):
            raise Reject('四视原稿必须是白底、等分四格的方形 PNG，偶数边长 960 至 4096 像素。')
        a=np.asarray(f)[:,:,:3]
    s=len(a)//2
    return {k:np.ascontiguousarray(a[j//2*s:(j//2+1)*s,j%2*s:(j%2+1)*s]) for j,k in enumerate(ORDER)}

def view(a,k,errors):
    """Dimensions before any placement, trim or color normalization."""
    s=len(a);p=s/152
    lum=a.min(2)
    tag=LABEL[k]
    if min(lum[:2].min(),lum[-2:].min(),lum[:,:2].min(),lum[:,-2:].min())<240:
        raise Reject(tag+'触边或有底色，保留四边纯白。')
    # Account for antialiasing, but never allow a bridge to be severed.
    body=lum<218
    rows=body.any(1)
    if rows.sum()<.4*s:raise Reject(tag+'缺少完整主体。')
    top,end=np.flatnonzero(rows)[[0,-1]]+[0,1]
    gaps=[(int(x),int(y)) for x,y in runs(~rows) if s*.50<x<s*.78 and y<end-20*p]
    if len(gaps)!=1:raise Reject(tag+'要有一条完整的白缝，收回跨缝附属物。')
    lo,hi=gaps[0];cy=(lo+hi)/2
    fail(np.max(lum[lo:hi].min(1))>=235,errors,tag+'缝上仍有连续的颜色或阴影。')
    fail(abs(cy/p-SEAM)<=LIMITS['seam_center_mm'],errors,tag+f'原稿转缝偏移 {cy/p-SEAM:+.2f} mm，按底图位置重画。')
    fail((hi-lo)/p<=LIMITS['gap_max_mm'],errors,tag+'白缝过宽。')
    fail(abs((end-cy)/p-HEIGHT)<=LIMITS['body_delta_mm'],errors,tag+f'衣身高 {(end-cy)/p:.1f} mm，目标 {HEIGHT:.1f} mm。')
    fail(101<(end-top)/p<140,errors,tag+'总高不在 101 到 140 mm 范围内。')
    fg=ndimage.binary_fill_holes(lum<237)
    cnt,lab,stats,_=cv2.connectedComponentsWithStats(fg.astype('uint8'))
    ids=np.argsort(-stats[1:,4])+1
    fail(len(ids)>=2 and not (len(ids)>2 and stats[ids[2],4]>p*p*1.5),errors,tag+'检查悬浮碎件、底色和头身分隔。')
    m=np.isin(lab,ids[:2])
    l,r=spans(m)
    cyx=[];width=[]
    for sign in [-1,1]:
        z=sign*(np.arange(s)+.5-cy)/p
        select=(z>=1.0)&(z<=2.3)&m.any(1)
        if not select.any():raise Reject(tag+'找不到转缝两侧的轴线。')
        cyx.append(float(np.median((l+r)[select]*.5)));width.append(rnd(np.median((r-l)[select])/p))
    axis=np.mean(cyx)
    fail(abs(cyx[0]-cyx[1])/p<=LIMITS['joint_delta_mm'],errors,tag+'转缝上、下部件的轴心不一致。')
    fail(abs(axis/p-76)<=LIMITS['margin_shift_mm'],errors,tag+'整格偏移过大，重新居中。')
    fail(all(w>=32 for w in width),errors,tag+'转缝一侧过窄，请加宽颈部。')
    profile=None
    if k in ('left','right'):
        # Measure the outermost edge, without assuming it must be glass colored.
        direction=1 if k=='left' else -1
        z=(cy-np.arange(s)-.5)/p+HEIGHT
        y=(r-axis if direction>0 else axis-l)/p
        sel=(z>=53)&(z<=84)&m.any(1)
        if sel.sum()<20*p:raise Reject(tag+'侧面斜边检测范围不足。')
        slope,offset=np.polyfit(z[sel]-72.76235,y[sel],1)
        yerr=np.abs(y[sel]-offset-slope*(z[sel]-72.76235))
        angle=-np.rad2deg(np.arctan(slope))
        profile=dict(tilt=rnd(angle),p90_mm=rnd(np.percentile(yerr,90)),front_allowance_mm=rnd(offset-PROFILE))
        fail(abs(angle-TILT)<=LIMITS['tilt_delta_deg'] and profile['p90_mm']<=LIMITS['edge_p90_mm'],errors,
          tag+f'侧沿约 {angle:.1f}°，检查朝向和 20° 直边。')
        fail(-.8<=offset-PROFILE<=LIMITS['profile_excess_mm'],errors,tag+f'前沿与原机相差 {offset-PROFILE:+.1f} mm，调整头身相对位置。')
    return dict(gap=[lo,hi],axis=float(axis),top=int(top),floor=int(end),width_mm=width,axis_delta_mm=rnd((cyx[0]-cyx[1])/p),
         seam_y_mm=rnd(cy/p),gap_mm=rnd((hi-lo)/p),body_height_mm=rnd((end-cy)/p),height_mm=rnd((end-top)/p),profile=profile),m

def front(a,v,errors):
    n=len(a); p=n/152
    mid=np.mean(v['gap'])
    pos=(int(mid+(CENTER[1]-SEAM)*p),round(v['axis']))
    m=a.max(2); tint=np.ptp(a,axis=2)
    win=[]
    for t in (56,68,80):
        _,l=cv2.connectedComponents(np.uint8((m<t)&(tint<29)),8)
        if l[pos]==0:raise Reject('正面中央没有与前框连成一体的纯深色空窗。')
        win.append(l==l[pos])
    j=win[1]
    y,x=np.nonzero(j); left,right=x.min(),x.max()+1
    xc=(left+right)/2
    span=(right-left)/p
    # Fit the lower exposed contour only. An expressive fringe is allowed above.
    yy=np.arange(n)+.5;xx=np.arange(n)+.5
    bottom=n-np.argmax(j[::-1],axis=0)
    base=(abs((xx-xc)/p)<10)&j.any(0)
    if not base.any():raise Reject('无法定位下窗沿。')
    rise=np.interp((xx[base]-xc)/p+ CENTER[0],*ordered_lower())
    # Bias is zero for an exact projected rim. Align lower and central extents jointly.
    by=float(CENTER[1]*p+np.median(bottom[base]-rise*p))
    yc=((float(y.min()+y.max()+1)/2)*.35+by*.65)
    fail(abs(span-DIAM[0])<=LIMITS['raw_width_mm'],errors,f'空窗宽 {span:.2f} mm，需靠近 {DIAM[0]:.2f} mm。')
    fail(abs((mid-yc)/p-(SEAM-CENTER[1]))<LIMITS['raw_screen_y_mm'],errors,'空窗与下巴距离偏离，调整额发和下颌。')
    fail(abs(xc-v['axis'])/p<=2.4,errors,'正面空窗和转轴横向错位。')
    return dict(center_px=[rnd(xc),rnd(yc)],size_mm=[rnd(span),rnd((y.max()+1-y.min())/p)],offset_to_neck_mm=rnd((mid-yc)/p)),win

@lru_cache(1)
def ordered_lower():
    pts=FACE[FACE[:,1]>CENTER[1]]
    return pts[pts[:,0].argsort()].T

@lru_cache(1)
def core_masks():
    from measure import envelope
    rows=read(ROOT/'drawing/07/plates/rows.json')['rows']
    xx=np.arange(N)
    masks=[]
    for entry,k in zip(rows,ORDER):
        a=np.array([pair if pair is not None else [N,-1] for pair in entry])
        m=(xx>=a[:,:1])&(xx<=a[:,1:])
        masks.append((m,cv2.resize(envelope(k).astype(np.uint8),(N,N),interpolation=cv2.INTER_NEAREST)>0))
    return masks

@lru_cache(1)
def apertures():
    # Full rim + two true projected 1.5 mm circular apertures, not just their centres.
    a=np.linspace(0,2*np.pi,192,endpoint=False)
    projected=[]
    for m,xy in zip(MIC,MC):
        w=np.array(m['direction']); e=np.cross(w,[0,0,1]); e/=np.linalg.norm(e); u=np.cross(e,w)
        ring=xy-.5*m['diameter_mm']*(np.outer(np.cos(a),e)+np.outer(np.sin(a),u))[:,[0,2]]
        projected.append(np.vstack([xy+(ring-xy)*r for r in [.0,.5,1.]]))
    return np.array(projected)

def sample(mask,xy):
    idx=np.int32(xy)
    return mask[idx[...,1],idx[...,0]]

@lru_cache(1)
def screen_fields():
    q=np.arange(N)+.5
    x=(q[None,:]/MM-CENTER[0])
    z=(q[:,None]/MM-CENTER[1])/np.cos(np.deg2rad(TILT))
    glass=np.hypot(x,z)<=27.576
    brow=(abs(x)<=16.5)&(q[:,None]<309)
    ref=cv2.imdecode(np.frombuffer((PLATE/'S17-keep.png').read_bytes(),'uint8'),cv2.IMREAD_UNCHANGED)
    # Use the actual full rim even though the native keep-mask opens up the central brow.
    ref2=boxes(PLATE/'S17-four.png')['front'].max(2)<56
    keep=ref[:N,:N,3].astype(bool)&ref2
    if int(ref2.sum())!=SPEC['window_px'] or np.any(keep & brow):raise Reject('底图保护区不一致。')
    central=(abs(x)<=20)&(abs(z)<=6)
    return ref2,keep,glass,brow,central

def plan(src,v,w,win):
    """Only shared isotropic scale of two already separated parts and placement on paper.
    No resculpting, truncation, reflection, or filling an invalid aperture."""
    s=len(src['front']); ppm=s/152
    sizes=np.array([(b['floor']-b['gap'][1])/ppm for b in v.values()])
    body_k=float((DESK-SPEC['seams'][0]['endExclusive']/MM)/np.mean(sizes))
    if abs(body_k-1)*100>LIMITS['max_scale_delta_pct']:raise Reject('四面衣身共同等比校准超限。')
    gap0=SPEC['seams'][0]['first'];gap1=SPEC['seams'][0]['endExclusive']
    ax,ay=w['center_px']
    cand=[]
    for k in np.linspace(.96,1.04,81):
        span=k*w['size_mm'][0]
        if abs(span-DIAM[0])>LIMITS['reg_width_mm']:continue
        for lift in range(7):
            bottom=gap0-lift
            dy=bottom/MM-(v['front']['gap'][0]-ay)*k/ppm-CENTER[1]
            if abs(dy)>LIMITS['reg_center_mm']:continue
            for off in [0,-1,1,-2,2,-3,3]:
                dx=off/MM
                if np.hypot(dx,dy)>LIMITS['reg_center_mm']:continue
                score=1.6*math.hypot(dx,dy)+.34*abs(span-DIAM[0])+lift*.025+abs(k-1)*5
                cand.append((score,k,off,bottom))
    # Predict the exact bilinear *sample* used by the renderer at every output
    # pixel touched by a bore. A nearest-neighbour boolean mask is optimistic on
    # the curved edge (especially when the input is coarser than 6 px/mm).
    tap=np.unique((apertures()*MM).astype(int).reshape(-1,2),axis=0)+.5
    def predicted_rgb(uv):
        ij=np.floor(uv).astype(int)
        x,y=ij.T
        a,b=(uv-ij).T[:,:,None]
        im=src['front']
        rgb=(1-b)*((1-a)*im[y,x]+a*im[y,x+1])+b*((1-a)*im[y+1,x]+a*im[y+1,x+1])
        return np.floor(rgb+.5)
    def lens(k,off,bottom):
        trans=np.array([CENTER[0]*MM+off,bottom])-np.array([ax,v['front']['gap'][0]])*k*MM/ppm
        return (apertures()*MM-trans)/(k*MM/ppm)
    for score,k,off,bottom in sorted(cand):
        mic=lens(k,off,bottom)
        if not sample(win[0],mic).all():continue
        u=MM/ppm*k
        delta=np.array([CENTER[0]*MM+off,bottom])-np.array([ax,v['front']['gap'][0]])*u
        probe=predicted_rgb((tap-delta)/u-.5)
        if probe.max()>=56 or np.ptp(probe,axis=1).max()>=29:continue
        filt=cv2.warpAffine(np.uint8(win[0]),np.array([[u,0,delta[0]+(u-1)/2],[0,u,delta[1]+(u-1)/2]]),(N,N),flags=cv2.INTER_NEAREST)>0
        if screen_out(filt)['errors']:continue
        break
    else:raise Reject('不能在等比校准范围内同时保住双麦、玻璃和窗沿，请增宽空窗上半段、收回两侧发束。')
    layout={}
    for name,z in v.items():
        parts={}
        for part,scale,start,end,level,goal in [('head',k,0,z['gap'][0],z['gap'][0],bottom),('body',body_k,z['gap'][1],s,z['gap'][1],gap1)]:
            scale=scale*MM/ppm
            tx=N/2-z['axis']*scale
            if name=='front':tx=CENTER[0]*MM+off-ax*scale
            ty=goal-level*scale
            y,x=np.nonzero(src[name][start:end].min(2)<218)
            if (x.min()*scale+tx<=1 or (x.max()+1)*scale+tx>=N-1 or (y.min()+start)*scale+ty<=1 or (y.max()+1+start)*scale+ty>=N-1):
                raise Reject('校准会裁去造型，退回重新绘制。')
            parts[part]=dict(scale=scale,dx=tx,dy=ty,start=start,end=end)
        layout[name]=parts
    return dict(source_cell=s,cell=N,head_scale=rnd(k),body_scale=rnd(body_k),layout=layout,gap=[bottom,gap1],raw_mic_probe_pct=100.)

def screen_out(mask):
    rim,keep,glass,brow,swipe=screen_fields()
    lost=~mask
    cover=sample(mask,apertures()*MM).mean(1)
    # Signed distance from each original microphone sample to nearest non-window.
    miss=(lost&glass&~brow).sum()
    cap=100*(glass&lost&brow).sum()/glass.sum()
    iou=(mask&rim).sum()/(mask|rim).sum()
    y,x=np.nonzero(mask)
    if not len(y):raise Reject('未测到正面留白。')
    taken=int((lost&swipe).sum())
    errors=[]
    fail(not taken,errors,'中央滑动区域被挡。')
    fail(min(cover)>=LIMITS['mic_coverage'],errors,'至少一个实体麦孔的正投影受阻。')
    fail(miss==0,errors,'额饰以外仍有屏幕被遮。')
    fail(cap<=LIMITS['glass_brow_cap_pct'],errors,'额饰盖住玻璃过多。')
    fail(iou>=LIMITS['mask_min_iou'],errors,'空窗轮廓与前框不符。')
    return dict(iou=rnd(iou),bore_pct=[rnd(100*c) for c in cover],swipe_lost_px=taken,
        swipe_total_px=int(swipe.sum()),outside_brow_px=int(miss),brow_pct=rnd(cap),errors=errors)

def place(raw,layout,out):
    st=signature(layout)
    req=dict(**layout,sha=digest(raw),input=str(raw.resolve()),output=str(out.resolve()))
    node=shutil.which('node')
    if not node:raise Reject('需要 Node.js 执行四格排版。')
    p=subprocess.run([node,str(BASE/'place.cjs')],input=json.dumps(req,default=encode).encode(),cwd=ROOT,stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE,timeout=60,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode:raise Reject(p.stderr.decode('utf8',errors='replace')[-500:])
    return dict(transform_hash=st,sha256=digest(out))

def compare(a,b):
    u=a|b
    if not u.any():raise Reject('没有可比较的轮廓。')
    return float((a&b).sum()/u.sum())

def registered(path,errors):
    imgs=boxes(path);masks={};post={};probes=[];pairs={}
    from measure import foreground
    for i,(key,img) in enumerate(imgs.items()):
        cad,env=core_masks()[i]
        mask,info=foreground(img)
        masks[key]=mask
        cov=(cad&mask).sum()/cad.sum()
        tol=cv2.dilate(mask.astype('uint8'),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(21,21)))>0
        coverage=(env&tol).sum()/env.sum()
        end=np.where(mask)[0].max()+1
        g0,g1=SPEC['seams'][i]['first'],SPEC['seams'][i]['endExclusive']
        fail(img[g0:g1].min()>242,errors,LABEL[key]+'白缝没有完整保留。')
        fail(abs(end-SPEC['desk'])<=6,errors,LABEL[key]+'落地线偏移超过 1 mm。')
        fail(cov*100>=LIMITS['core_min_pct'] and coverage*100>=LIMITS['environment_pct'],errors,LABEL[key]+'给原机预留的体积不足。')
        post[key]=dict(core_pct=rnd(cov*100),envelope_at_1p67mm_pct=rnd(coverage*100),floor_mm=rnd(end/MM),components=info['components'])
    w,all_m=front(imgs['front'],dict(gap=[589,594],axis=456),errors)
    for t,m in zip((56,68,80),all_m):
        q=screen_out(m);errors.extend(q['errors'])
        probes.append(dict(threshold=t,**q))
    dist=np.linalg.norm(np.array(w['center_px'])/MM-CENTER)
    fail(dist<=LIMITS['reg_center_mm'] and abs(w['size_mm'][0]-DIAM[0])<=LIMITS['reg_width_mm'],errors,'复核后的窗宽或屏心偏离原机。')
    keep=screen_fields()[1]
    safe=cv2.erode((keep&all_m[0]).astype('uint8'),np.ones((5,5),'uint8'))>0
    face=imgs['front'][safe].astype(float)
    delta=np.max(abs(face-np.median(face,axis=0)))
    fail(delta<=22,errors,'空窗有单独的点、内圈或反光。')
    for a,b in [('front','back'),('left','right')]:
        l,r=masks[a],masks[b][:,::-1]
        item={'whole':compare(l,r),'head':compare(l[:589],r[:589]),'body':compare(l[594:],r[594:])}
        fail(item['whole']>=LIMITS['opposed_min_iou'] and min(item.values())>=LIMITS['opposed_part_min_iou'],
             errors,LABEL[a]+'与'+LABEL[b]+'在同一坐标上轮廓不一致。')
        pairs[a+'_'+b]={k:rnd(v) for k,v in item.items()}
    return dict(views=post,opposed=pairs,window=w,center_mm=rnd(dist),delta_rgb=rnd(delta),probes=probes)

def review(path,dest):
    """Preserve the submitted sheet. Emit an input only after independent post-measurement."""
    path=Path(path); dest=Path(dest); dest.mkdir(parents=True,exist_ok=True)
    r=dict(version=policy,sha256=digest(path),plate=refs(),limits=signature(LIMITS),passed=False,dispatch=False,
           physical_verified=False,views={},errors=[],route='redraw',output=None)
    errors=r['errors']; views=r['views']
    work=dest/('check-'+r['sha256'][:16]+'.png')
    dump(dest/'turn.json',r)
    try:
        imgs=boxes(path)
        for k,img in imgs.items():
            try:views[k],_=view(img,k,errors)
            except Reject as ex:errors.append(str(ex))
        if len(views)!=4:raise Reject('请从 S17 四格重新绘制有问题的角度。')
        w,windows=front(imgs['front'],views['front'],errors)
        r['window']=w
        heights=[v['height_mm'] for v in views.values()]
        fail(np.ptp(heights)/np.mean(heights)*100<=LIMITS['height_spread_pct'],errors,'四格角色总高度不一致。')
        diff=abs(views['left']['profile']['front_allowance_mm']-views['right']['profile']['front_allowance_mm'])
        fail(diff<=LIMITS['profile_pair_delta_mm'],errors,'左右屏幕边缘与转轴前后位置不一致。')
        if errors:return r
        r['registration']=plan(imgs,views,w,windows)
        r['render']=place(path,r['registration'],work)
        r['post']=registered(work,errors)
        if not errors:
            if digest(path)!=r['sha256'] or digest(work)!=r['render']['sha256']:raise Reject('复核时图像已变化。')
            r.update(passed=True,route='identity',output=work.name)
    except (ValueError, OSError, subprocess.SubprocessError) as ex:
        errors.append(str(ex))
    finally:
        errors[:]=list(dict.fromkeys(errors))
        dump(dest/'turn.json',r)
    return r
