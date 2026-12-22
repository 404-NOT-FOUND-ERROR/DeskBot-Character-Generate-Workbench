"""Calibrate a four-view drawing from visible S17 features. No supplied keypoints.
Only the four cell boundaries are predetermined. Input pixels are preserved."""
from interface import *
from scipy import ndimage as ndi
from PIL import Image
import cv2,hashlib
RULE=cfg('rules'); P=RULE['drawing_checks']; CAMERA=RULE['camera']
PPM=int(1/CAMERA['pixel_mm']); SIZE=int(CAMERA['frame_mm']*PPM)
X0=SIZE/2.; Z0=X0+CAMERA['z_center']*PPM
def iou(a,b):return float(np.count_nonzero(a&b)/max(1,np.count_nonzero(a|b)))
def bbox(m):
    y,x=np.nonzero(m)
    if not len(x):raise ValueError('找不到主体')
    return np.array([x.min(),y.min(),x.max()+1,y.max()+1],int)
def strip(m):
    a,b,c,d=bbox(m);return m[b:d,a:c]
def normalized(m):return cv2.resize(strip(m).astype('uint8'),(420,560),interpolation=cv2.INTER_NEAREST)>0
def foreground(rgb):
    # Isolate white background including the open space around the neck. Remove detached noise.
    h,w=rgb.shape[:2]
    border=np.concatenate([rgb[:4].reshape(-1,3),rgb[-4:].reshape(-1,3),rgb[:,:4].reshape(-1,3),rgb[:,-4:].reshape(-1,3)])
    paper=np.median(border,axis=0)
    if paper.min()<209:raise ValueError('请使用干净的白色背景')
    dev=np.max(np.abs(rgb.astype('f4')-paper.astype('f4')),axis=2)
    binary=np.uint8(dev>np.clip(np.percentile(np.max(np.abs(border-paper),axis=1),92)+9,13,31))
    binary=cv2.morphologyEx(binary,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    n,L,stats,ct=cv2.connectedComponentsWithStats(binary,8)
    ids=1+np.argsort(-stats[1:,4])
    if not len(ids):raise ValueError('图像为空')
    keep=[i for i in ids if stats[i,4]>.012*stats[ids[0],4]]
    m=np.isin(L,keep)
    # Do not treat the little bright eyes as cut-out holes.
    m=ndi.binary_fill_holes(m)
    return m,{'paper_rgb':paper,'components':len(keep),'discarded_px':int(binary.sum()-(stats[keep,4]).sum())}
def get_screen(rgb,m):
    g=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    a,b,c,d=bbox(m)
    options=[]
    for val in (49,72,94,119):
        C,_=cv2.findContours(np.uint8((g<val)&m),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
        for e in C:
            area=cv2.contourArea(e)
            if area<.033*m.sum() or len(e)<16:continue
            (x,y),(w,h),theta=cv2.fitEllipse(e)
            if not (b+.17*(d-b)<y<b+.70*(d-b) and abs(x-(a+c)*.5)<.25*(c-a)):continue
            if min(w,h)/max(w,h)<.63 or not .29<(max(w,h)/(c-a))<.93:continue
            fill=area/(np.pi*w*h*.25)
            if not .88<fill<1.08:continue
            ang=np.radians(theta)
            dx=np.hypot(w*np.cos(ang),h*np.sin(ang))
            dy=np.hypot(h*np.cos(ang),w*np.sin(ang))
            uv=(e[:,0,:]-[x,y])@np.array([[np.cos(ang),-np.sin(ang)],[np.sin(ang),np.cos(ang)]])
            residual=np.mean(np.abs(np.linalg.norm(2*uv/[w,h],axis=1)-1))
            if residual>.081:continue
            score=abs(1-fill)+1.3*residual+abs(dy/dx-cs)*.23+abs(x-(a+c)*.5)/(c-a)*.08+val*.00012
            options.append(dict(x=x,y=y,width=dx,height=dy,aspect=dy/dx,residual=residual,score=score,threshold=val))
    return min(options,key=lambda q:q['score']) if options else None
def neck(rgb,m):
    x0,y0,x1,y1=bbox(m);h=y1-y0
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype(float)
    lum=gray[:,round(x0+.35*(x1-x0)):round(x0+.65*(x1-x0))].mean(1)
    occ=m.sum(1).astype(float)
    # A visible gap, a notch in the silhouette, or a strong planar colour boundary.
    r=max(2,int(.035*h))
    v=np.maximum(ndi.maximum_filter1d(occ,2*r+1),1.)
    pinch=1.-occ/v
    edge=np.abs(np.roll(lum,r//3)-np.roll(lum,-r//3))/255.
    cert=pinch+np.abs(lum-ndi.uniform_filter1d(lum,2*r+1))/420.+edge*.56
    y=np.arange(len(m)); f=(y1-y)/h
    s=ndi.gaussian_filter1d(cert,max(.55,h*.0017))-.36*np.abs(f-.316)
    s[(f<.237)|(f>.404)]=-10
    row=int(s.argmax())
    return dict(row=row,contrast=round(float(cert[row]),4),fraction=round(float(f[row]),4),gap_fraction=round(float(1-occ[row]/(x1-x0)),4))
def center(m,n):
    x0,y0,x1,y1=bbox(m)
    a=m[round(.70*y1+.30*n):round(.9*y1+.10*n)]
    l=np.argmax(a,1);r=m.shape[1]-1-np.argmax(a[:,::-1],1)
    return float(np.median((l+r)/2))
def rear_clue(rgb,m):
    g=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    x0,y0,x1,y1=bbox(m);h=y1-y0;w=x1-x0
    best=[]
    for threshold in [58,92,127]:
        num,L,s,c=cv2.connectedComponentsWithStats(np.uint8((g<threshold)&m),8)
        t=np.arange(num)
        isdot=(t>0)&(s[:,4]>(.003*h)**2)&(s[:,4]<(.031*h)**2)&(np.abs(s[:,2]-s[:,3])<.014*h)
        p=c[isdot & (c[:,1]<y0+h*.62)&(c[:,1]>y0+h*.2)&(np.abs(c[:,0]-(x0+x1)/2)<.225*w)]
        if len(p)>len(best):best=p
    if len(best)<6:return None
    return dict(dots=len(best),x=np.median(best[:,0]),y=np.median(best[:,1]))
def project_warp(rgb,T,nearest=False):
    return cv2.warpAffine(rgb,T,(SIZE,SIZE),flags=cv2.INTER_NEAREST if nearest else cv2.INTER_LINEAR,borderValue=0 if nearest else (255,255,255))
def screen_image(view,pts):
    ax,sign=AXIS[view]
    return np.c_[X0+sign*pts[:,ax]*PPM,Z0-pts[:,2]*PPM]
def envelope(k):
    ref=np.zeros((SIZE,SIZE),np.uint8)
    for g in ['head','body']:
        a=open_np(ASSETS/(g+'_min.npz'))
        hull=cv2.convexHull(np.rint(screen_image(k,a.vertices)).astype(np.int32))
        cv2.fillConvexPoly(ref,hull,1)
    return ref>0
def tilt_edge(mask,k):
    if k not in ('left','right'):return None
    # Only an exposed straight rim can be measured this way. A hood in front of the rim is allowed.
    a=mask if k=='left' else mask[:,::-1]
    z=np.arange(54.,92.,.25)
    rows=a[np.rint(Z0-z*PPM).astype(int)]
    y=(SIZE-1-rows[:,::-1].argmax(1)-X0)/PPM
    slope,off=np.polyfit(z,y,1)
    fit=abs(y-(z*slope+off))
    return dict(outer_tangent_deg=round(float(np.degrees(np.arctan(-slope))),2),residual_mm=round(float(fit.mean()),3),
                screen_tilt_measured=False,reason='取的是侧边外轮廓。圆屏被边框遮住时，真倾角以硬件三维坐标为准。')
def extract(src,dest):
    dest.mkdir(parents=True,exist_ok=True)
    if src.is_dir(): views={k:np.asarray(Image.open(src/f'{k}.png').convert('RGB')) for k in VIEWS}
    else:
        img=np.asarray(Image.open(src).convert('RGB'))
        h,w=img.shape[:2]
        if abs(w/h-1)>.13 or min(h,w)<940:raise ValueError('需要方形 2×2 图或四个独立输入文件')
        views={k:img[(i//2)*h//2:(i//2+1)*h//2,(i%2)*w//2:(i%2+1)*w//2].copy() for i,k in enumerate(VIEWS)}
    for k,a in views.items():Image.fromarray(a).save(dest/f'{k}.png')
    return views
def measure(src,dest):
    dest=Path(dest);dest.mkdir(exist_ok=True,parents=True)
    v=extract(Path(src),dest/'views')
    err=[];warn=[];q={};m={};out={};prep={};match={}
    for k,a in v.items():
        mask,info=foreground(a);m[k]=mask
        x,y,u,b=bbox(mask)
        if min(x,y,mask.shape[0]-b,mask.shape[1]-u)<2:err.append(k+' 触边或裁切')
        if info['components']>2:err.append(k+' 有额外的独立部件')
        n=neck(a,mask)
        q[k]=dict(**info,bbox=[x,y,u,b],height_px=b-y,width_px=u-x,neck=n,axis_px=center(mask,n['row']),
                  screen=get_screen(a,mask),sha256=digest(dest/'views'/f'{k}.png'))
        out[k]=np.dstack([a,mask.astype('uint8')*255])
    if len(set(t['sha256'] for t in q.values()))<4:err.append('多个视角文件内容相同')
    for k,j in [('front','back'),('left','right')]:
        a=normalized(m[k]);b=normalized(m[j])[:,::-1]
        score=iou(a,b)
        match[k+'_'+j]=score
        if score<P['opposed_iou_min']:err.append(k+' 与 '+j+' 镜像轮廓差异过大')
    h=np.array([e['height_px'] for e in q.values()])
    if np.ptp(h)/h.mean()>P['view_height_spread']:err.append('四视图高度不一致')
    if sum(e['neck']['contrast']>=P['min_neck_score'] for e in q.values())<3:err.append('头身分界不清')
    scr=q['front']['screen']
    clue=rear_clue(v['back'],m['back'])
    if not scr:err.append('无法自动定位圆屏')
    if q['back']['screen']:err.append('背面疑似重复画了屏幕')
    report=dict(views=q,opposed_iou=match,rear_clue=clue,errors=err,warnings=warn,
        policy='白底原图按网格无损拆开。用屏幕、桌面和颈线估算三维参考尺寸。轮廓重叠不能证明装配。')
    if scr:
        cal=(q['front']['bbox'][3]-scr['y'])/CENTER[2]
        by_screen=scr['width']/D_GLASS
        scale_err=abs(cal/by_screen-1)
        if scale_err>P['scale_delta_max']:err.append('圆屏尺寸与桌面高度比例不符')
        if abs(scr['aspect']-cs)>P['max_aspect_error_screen']:err.append('屏幕透视或变形过大')
        # Scale is determined by the fixed screen centre to desk, with the glass diameter as a cross-check.
        height=q['front']['height_px']/cal
        if not 101<=height<=P['max_height_mm']:err.append('相对内核的形象高度超限')
        report.update(height_mm=height,pixels_per_mm=cal,diameter_scale_error=scale_err,projected_diameter_mm=scr['width']/cal)
        for k,e in q.items():
            f=height/e['height_px'];ax,sign=AXIS[k]
            x=e['axis_px']
            if k=='front':x=scr['x']-sign*CENTER[0]/f
            if k=='back' and clue:
                if abs(clue['x']-x)>P['rear_offset_max']*e['width_px']:err.append('后出声区偏离中轴')
                if abs((e['bbox'][3]-clue['y'])*f-71.18)>9:err.append('出声区高度与内核不符')
            if k=='back' and not clue:warn.append('背面出声阵列不可测，须以加工后的通道复核')
            T=np.array([[f*PPM,0,X0-x*f*PPM],[0,f*PPM,Z0-e['bbox'][3]*f*PPM]])
            a=project_warp(np.uint8(m[k]),T,True)>0
            expected=envelope(k)
            cover=(a & expected).sum()/expected.sum()
            near=ndi.binary_dilation(a,iterations=round(1.6*PPM))
            cover_tolerated=(near&expected).sum()/expected.sum()
            neck_z=(e['bbox'][3]-e['neck']['row'])*f
            e.update(px_to_camera=T,coverage=cover,coverage_at_1p6mm=cover_tolerated,neck_z_est_mm=neck_z,side=tilt_edge(a,k))
            if abs(neck_z-SEAM)>6.8:err.append(k+' 颈线高度偏离')
            if cover_tolerated<P['min_envelope_fraction']:err.append(k+' 预留内腔投影不足')
            if e['width_px']*f>P['max_horizontal_mm']:err.append(k+' 横向超出加工域')
            prep[k]=a
        np.savez_compressed(dest/'masks.npz',**prep)
    # Project names refer to the observer, the local model names refer to which way the face points.
    model_keys={'front':'front','left':'right','back':'back','right':'left'}
    report['model_key_to_camera']=model_keys
    report['passed']=not err
    dump(dest/'preflight.json',report)
    if report['passed']:
        for name,selection in [('one',['front']),('four',VIEWS)]:
            np.savez_compressed(dest/(name+'.npz'),**{k:out[model_keys[k]] for k in selection})
        dump(dest/'inputs.json',{n:digest(dest/(n+'.npz')) for n in ['one','four']})
    print('preflight',report['passed'],err,warn,match,flush=True)
    return report
if __name__=='__main__':
    res=measure(Path(sys.argv[1]),Path(sys.argv[2]))
    sys.exit(0 if res['passed'] else 2)
