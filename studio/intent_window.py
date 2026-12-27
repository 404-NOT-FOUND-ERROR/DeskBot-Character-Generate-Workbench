"""S17 drawing boundary. The optical glass is for measurements only. It is not the image-model window."""
from pathlib import Path
from studio.common import ROOT,read,atomic,dump,digest,encode
import subprocess,shutil,json
import numpy as np

HERE=ROOT/'drawing/15'
GEOM=ROOT/'drawing/14/projection.json'
FEED=HERE/'S17-window-45.png'
ALPHA=HERE/'S17-keep-45.png'
POLICY='s17-unified-window-1'
FLAT_RULE='整块深色面已经包含前框两侧，直接沿外轮廓收口。两侧和中央保持同一纯色，不画孔、亮点、五官、内圈或独立面板。只允许一片额饰从上缘自然搭入，头身缝保持贯通。'

def reference():
    r=read(HERE/'reference.json')
    meta=read(ROOT/'assets/core.json')
    if not (r['policy']==POLICY and r['views']==1 and r['reference']==FEED.name
            and r['sha256']==digest(FEED)!=r['render_sha256'] and r['cad_sha256']==meta['source_sha256']
            and r['projection_sha256']==digest(GEOM) and r['alpha_sha256']==digest(ALPHA)
            and r['coverage_sha256']==digest(HERE/'window-coverage.png')
            and r['camera']['azimuth']==45 and r['camera']['elevation']==0):
        raise ValueError('请重新生成一体空窗底图和保护范围，不能将原机照片作为输入。')
    return r

def oblique_brief(who):
    reference()
    # Old jobs retain their submitted style. Only the words change for the detail study.
    style=who.get('intent_style','classic')
    plan=read({'classic':HERE/'intent.json','sculpt':HERE.parent/'16/adjust.json',
               'sculpt_trial':HERE.parent/'16/intent.json'}[style])
    if plan['reference']!=FEED.name:raise ValueError('45° 意向只接收一体空窗底图。')
    volume=('如果是圆润坐姿，保留原灰色下半身的高度和脚底位置。让两侧软弧明显超出灰色轮廓，'
            '衣身最宽处约占整张方图的 42% 至 46%，肩颈收细，抱物和前爪留出厚度。'
            '身体与头一起朝画面右前方 45°，让胸前的主物件出现在画面中心偏右。'
            if who.get('body_profile')=='rounded' else '')
    return '\n'.join(s for s in (plan['shared'],'「'+who['title']+'」'+who['wish'],
                            who.get('design') or who.get('story',''),plan['style'],volume) if s)

def request(who):
    r=reference()
    return dict(policy=POLICY,images=[FEED.name],reference_sha256=r['sha256'],camera='right_front',
                prompt=oblique_brief(who),native_mask=False,dispatch=False,stage='single_intent')

def prepare(d,who):
    dst=Path(d)/'intent/45'
    task=request(who)
    atomic(dst/FEED.name,FEED.read_bytes())
    atomic(dst/'brief.txt',task['prompt'])
    dump(dst/'request.json',task)
    return dst

def joint_trace(brightness,locked):
    """Contrast cue in the original seam strip, never a test of 3D clearance."""
    import cv2
    n=len(locked)
    scale=len(brightness)/n
    # The lower connected part of the reference mask is the separate head/body joint.
    count,_,boxes,_=cv2.connectedComponentsWithStats(locked.astype('uint8'))
    if count<3:raise ValueError('缺少原机头身缝定位。')
    x,y,w,h,_=max(boxes[1:],key=lambda b:b[1]+b[3])
    left,right=int(np.ceil(x*scale)),int(np.floor((x+w)*scale))
    top,bottom=round((y-4)*scale),round((y+h+4)*scale)
    strip=brightness[top:bottom,left:right]
    spans=[]
    for t in (72,96,120):
        _,_,s,_=cv2.connectedComponentsWithStats((strip<t).astype('uint8'))
        spans.append(round(100*float(max(s[1:,2],default=0))/strip.shape[1],1))
    return dict(strip=[int(x),int(y-4),int(w),int(h+8)],thresholds=[72,96,120],
                span_pct=spans,review=min(spans)<95 or float(np.mean(strip<96))>.60)

def check(path):
    """Measure untouched input first. Never accept a small conventional screen with a separate front frame."""
    import cv2
    from PIL import Image
    r=reference()
    g=read(GEOM)
    with Image.open(path) as f:
        if f.format!='PNG' or f.width!=f.height or not 640<=f.width<=2304 or getattr(f,'n_frames',1)!=1:
            raise ValueError('请使用方形 45° 意向 PNG，边长 640 至 2304 像素。')
        if f.mode not in ('RGB','RGBA') or (f.mode=='RGBA' and f.getextrema()[3][0]!=255):
            raise ValueError('请使用不透明的白底意向原稿。')
        rgb=np.array(f)[:,:,:3]
    n=len(rgb)
    scale=n/g['size']
    G=np.array(g['camera']['P'])
    H=G@np.array([g['screen_right']+[0],g['screen_up']+[0],g['glass_center_mm']+[1]]).T
    def indices(pts):
        x,y=(np.array(pts)*scale).astype(int).T
        return y,x
    def project(x,y):
        q=H@np.array([x.ravel(),y.ravel(),np.ones(x.size)])
        return (q[:2]/q[2]).T
    x,y=np.meshgrid((np.arange(400)-199.5)/10,(np.arange(120)-59.5)/10)
    swipe=indices(project(x,y))
    def port(m):
        c=np.array(m['center'])
        pts=c+(np.array(m['rim'])-c)[None,:,:]*np.linspace(0,1,31)[:,None,None]
        return indices(pts.reshape(-1,2))
    # Near and far can swap when the camera changes. Only an exposed face is a visible hole.
    read_core=read(ROOT/'assets/core.json')
    centers=[]
    for m,bore in zip(g['mic'],sorted(read_core['frame']['mic'],key=lambda b:-b['origin'][0]),strict=True):
        q=G@np.r_[bore['origin'],1]
        if np.linalg.norm(q[:2]/q[2]-m['center'])>.01:raise ValueError('双麦投影次序不匹配。')
        facing=np.dot(np.array(g['camera']['position'])-bore['origin'],bore['direction'])>0
        centers.append((port(m),bool(facing)))
    # Erode only the sampling area, never the artwork. Filter aliasing at the silhouette.
    with Image.open(ALPHA) as f: locked=np.array(f)[:,:,3]>0
    with Image.open(HERE/'window-coverage.png') as f: inside=np.array(f)[:,:,0]>=128
    ids=np.floor((np.arange(n)+.5)/scale).astype(int)
    get=lambda a:a[ids[:,None],ids[None,:]]
    border=int(np.ceil(2*scale))
    protected=cv2.erode(get(inside&locked).astype('uint8'),np.ones((2*border+1,)*2,'uint8')).astype(bool)
    roi=get(inside)
    brightness=rgb.max(2)
    gray=np.ptp(rgb,axis=2)<26
    errors=[]
    probes=[]
    for t in (56,68,80):
        _,labels,sizes,_=cv2.connectedComponentsWithStats(((brightness<t)&gray).astype('uint8'))
        label=labels[int(g['centre_px'][1]*scale),int(g['centre_px'][0]*scale)]
        if label==0:raise ValueError('中央空窗缺失或被图案遮挡。')
        dark=labels==label
        samples=[]
        for pixels,facing in centers:
            hits=dark[pixels]
            if facing:
                samples.append(dict(visible=True,dark_pct=round(float(hits.mean()*100),3),ok=bool(hits.all())))
            else:
                # At grazing incidence the whole far bore is narrower than a pixel. Test distance to the boundary.
                gap=cv2.distanceTransform((~dark).astype('uint8'),cv2.DIST_L2,5)[pixels].max()/scale
                samples.append(dict(visible=False,boundary_px=round(float(gap),3),ok=bool(gap<=2.5)))
        lost=int((~dark[swipe]).sum())
        missed=int((protected&~dark).sum())
        excess=round(100*float((dark&~roi).sum())/roi.sum(),3)
        probes.append(dict(threshold=t,ports=samples,swipe_lost=lost,uncovered_fixed_px=missed,outside_pct=excess))
    if any(not p['ok'] for a in probes for p in a['ports']):errors.append('两侧没有并入同一片深色空窗，请沿底图完整外缘收口。')
    if any(a['swipe_lost'] for a in probes):errors.append('请露出中央左右滑动区。')
    if any(a['uncovered_fixed_px'] for a in probes):errors.append('空窗出现独立边框、孔点或遮挡，请保留侧边、下缘和中央。')
    if any(a['outside_pct']>3 for a in probes):errors.append('深色区域超出底图太多，请核对位置与比例。')
    # Detect a distinct dark dot, highlight or ring even if its brightness passes all thresholds.
    deviations=np.abs(rgb[protected].astype(int)-np.array(r['color'])).max(1)
    if deviations.max()>22:errors.append('空窗内部颜色不连续，请去掉点、纹理或高光。')
    return dict(sha256=digest(path),size=n,policy=POLICY,reference_sha256=r['sha256'],swipe_samples=x.size,
                probes=probes,joint=joint_trace(brightness,locked),max_color_delta=int(deviations.max()),errors=errors,passed=not errors,
                physical_verified=False,dispatch=False)

def compose(tasks):
    if not tasks:return []
    cmd=[shutil.which('node') or 'node',str(HERE/'plate.cjs')]
    p=subprocess.run(cmd,check=True,input=json.dumps(tasks,default=encode),capture_output=True,
                     encoding='utf8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    out=json.loads(p.stdout)
    for record,job in zip(out,tasks,strict=True):
        if digest(job['dst'])!=record['sha256'] or not check(job['dst'])['passed']:
            raise ValueError('合成图未通过复查。')
    return out

def review_job(d):
    src=d/'oblique.png'
    dst=prepare(d,read(d/'role.json'))
    try:
        rec=check(src)
        if rec['sha256']==rec['reference_sha256']:
            raise ValueError('导入的是底图，请改用生成的角色原稿。')
    except ValueError as exc:
        rec=dict(sha256=digest(src),policy=POLICY,reference_sha256=reference()['sha256'],
                 passed=False,errors=[str(exc)],dispatch=False,physical_verified=False)
    # No file from a previous submission is an implicit handoff.
    rec['output']=None
    dump(dst/'report.json',rec)
    if rec['passed']:
        name='window-'+rec['sha256'][:16]+'.png'
        rec['material']=compose([dict(raw=src,report=rec,dst=dst/name)])[0]
        rec['output']=name
        if digest(src)!=rec['sha256']:raise ValueError('原稿已更新，请重新核对。')
        dump(dst/'report.json',rec)
    return rec

def current_job(d):
    if not d or not (d/'oblique.png').is_file():return None
    dst=d/'intent/45'
    try:
        rec=read(dst/'report.json')
        if rec['sha256']!=digest(d/'oblique.png') or rec['policy']!=POLICY:return None
        if rec['reference_sha256']!=reference()['sha256']:return None
        if rec['passed']:
            if rec['output']!='window-'+rec['sha256'][:16]+'.png':return None
            if digest(dst/rec['output'])!=rec['material']['sha256']:return None
        return rec
    except (OSError,ValueError,KeyError,TypeError):
        return None
