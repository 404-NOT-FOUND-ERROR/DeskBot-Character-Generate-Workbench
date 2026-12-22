"""Drawing comparison in the orthographic guide's coordinate system only. Never fits to body / feet."""
from pathlib import Path
import numpy as np,cv2,json,hashlib
from PIL import Image
d=Path(__file__).resolve().parent
root=d.parents[1]
anchors=json.loads((root/'guides/anchors.json').read_text(encoding='utf8'))
cs=np.cos(np.deg2rad(anchors['tilt']))
diam=anchors['diameter']
seam=0.5*(anchors['keep_out']['split']['head_floor_z']+anchors['keep_out']['split']['body_top_z'])
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def num(a):return round(float(a),3)
def checks(rgb, test_ignore=False):
    size=rgb.shape[0];assert rgb.shape[1]==2*size
    scale=size/152
    y,x=np.mgrid[0:size,0:size];x=(x+.5-size*.5)/scale;y=139-(y+.5)/scale
    front=rgb[:,:size].astype(float).mean(axis=2);side=rgb[:,size:].astype(float).mean(axis=2)
    cx,_,cz=anchors['screen']
    # Only the thin perimeter is relevant to the display. Never inspect or compare its expression.
    radial=np.hypot(x+cx,(y-cz)/cs)
    if test_ignore:front[radial<26.3]=np.nan
    phi=np.linspace(0,2*np.pi,360,endpoint=False)
    samples=np.arange(26.55,29.01,.04)[None,:]
    u=(-cx+np.cos(phi)[:,None]*samples)*scale+.5*size-.5
    v=(139-cz-np.sin(phi)[:,None]*samples*cs)*scale-.5
    vals=cv2.remap(front,u.astype('f4'),v.astype('f4'),cv2.INTER_LINEAR)
    jumps=vals[:,8:]-vals[:,:-8]
    accepted=jumps.max(1)>65
    radii=samples[0,jumps.argmax(1)+4][accepted]
    pts=np.c_[np.cos(phi[accepted])*radii-cx,np.sin(phi[accepted])*radii*cs+cz]
    glass={'rim_fraction':num(accepted.mean()),'content_scored':False}
    if accepted.mean()>.8:
        p,ab,angle=cv2.fitEllipse(pts.astype('f4'))
        glass.update(diameter_mm=num(max(ab)),center_error_mm=num(np.linalg.norm(np.asarray(p)-[-cx,cz])))
    dots=[]
    for anchor in anchors['frame']['mic']:
        a,_,b=anchor['origin']
        col=round(size*.5-a*scale-.5);row=round((139-b)*scale-.5)
        pad=round(2.2*scale)
        patch=np.s_[row-pad:row+pad+1,col-pad:col+pad+1]
        picks=[]
        for cutoff in range(90,191,5):
            n,lab,st,xy=cv2.connectedComponentsWithStats(np.uint8((front[patch]<cutoff)&(radial[patch]>26.4)))
            for rect,p in zip(st[1:],xy[1:]):
                # A cropped edge of the bezel is not an isolated microphone mark.
                if min(rect[:2])<1 or max(rect[:2]+rect[2:4])>pad*2:continue
                if not .35*scale**2<rect[4]<2.3*scale**2 or min(rect[2:4])<.54*max(rect[2:4]):continue
                px,py=p+[col-pad,row-pad]
                pos=np.array([(px+.5-.5*size)/scale,139-(py+.5)/scale])
                picks.append((-int(rect[4]),num(np.linalg.norm(pos-[-a,b])),list(map(num,pos))))
        dots.append(dict(target_xz_mm=[num(-a),num(b)],error_mm=min(picks)[1] if picks else None,detected_xz_mm=min(picks)[2] if picks else None))
    seams={}
    for name,im in [('front',front),('profile',side)]:
        rows=np.flatnonzero(np.abs(y[:,0]-seam)<2.0)
        values=np.mean(im[rows,:][:,np.abs(x[0])<10]>228,axis=1)
        good=rows[values>.9]
        seams[name]=num(y[good,0].mean())if len(good) else None
    height=anchors['keep_out']['speaker']['center'][2]
    rows=np.flatnonzero(np.abs(y[:,0]-height)<.36)
    back=np.median([x[0,np.flatnonzero(side[i]<230)[0]] for i in rows])
    ground=[]
    for field in (front,side):
        ids=np.flatnonzero((field<223).sum(axis=1)>size*.08);ground.append(num(y[ids[-1],0]))
    return dict(screen=glass,mic_marks=dots,neck_light_strip_z_mm=seams,rear_contour_y_mm=num(back),ground_z_mm=ground)
rec={}
for filename in ['guide.png','concept.png']:
    rgb=np.array(Image.open(d/filename).convert('RGB'))
    result=checks(rgb)
    assert checks(rgb,True)==result
    rec[filename]=dict(file_sha256=digest(d/filename),px=[rgb.shape[1],rgb.shape[0]],**result)
info=dict(method='每格 152 mm，轴在格宽的 50%，桌面距顶 139 mm。按整张图的画幅映射，不用脚、肚子或头的外形重新居中。角度沿用草模相机。屏幕仅拟合外圈明暗边界，内侧半径 26.3 mm 内的像素不评分。孔位为图上暗点，颈缝仅量中央 20 mm 的亮带中线。',scope='二维布局对照。侧面没有独立可见的玻璃直边，未测其倾角。没有验证背面、声道、插拔、转动、打印或安装。',anchor_hash=digest(root/'guides/anchors.json'),reference=dict(diameter=diam,split_center_mm=seam,reference_tilt_deg=anchors['tilt'],rear_section_z_mm=anchors['keep_out']['speaker']['center'][2]),drawings=rec,expression_ignore_test=True,cloud_3d=False)
(d/'check.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
print(rec)
