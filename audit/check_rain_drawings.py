"""Read-only audit of the artwork. Project CAD triangles independently of generated shapes."""
import sys, hashlib, json, base64
from pathlib import Path
from html import escape
import cv2
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[1]
out=root/'audit/rain-02-before3d'
out.mkdir(exist_ok=True)
job=root/'jobs/rain-02'
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,s):p.write_text(s,encoding='utf-8')
meshfile=root/'assets/s17.npz'
metadata=read(root/'assets/core.json')
assert sha(meshfile)==metadata['s17_npz_sha256']
cad=np.load(meshfile)
a=read(root/'guides/anchors.json')
pc=read(job/'precheck/preflight.json')
receipt=read(job/'web-trial.json')['jobs'][1]['inputs']
sheet=np.array(Image.open(job/'sheet.png').convert('RGB'))
assert sheet.shape==(1254,1254,3)
views=('front','left','back','right')
def outline(parts,axis):
    # 0.05 mm rasterization of actual exterior solids. Only the external boundary is kept.
    z0=110
    ppm=20
    buf=np.zeros((2220,1600),np.uint8)
    for name in parts:
        v=cad[name+'_v']
        p=np.rint(np.c_[v[:,axis]+40,z0-v[:,2]]*ppm).astype(np.int32)
        faces=p[cad[name+'_f']]
        for t in faces:
            cv2.fillConvexPoly(buf,t,1)
    lines=cv2.findContours(buf,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    c=max(lines,key=cv2.contourArea)
    return cv2.approxPolyDP(c,2.1,True).reshape(-1,2)/ppm-[40,z0]
outlines={i:[outline(['front','glass','rear'],i),outline(['base','lid'],i)] for i in (0,1)}
def section(height):
    tr=cad['rear_v'][cad['rear_f']].astype(float)
    c=tr[(tr[:,:,2].min(1)<height)&(tr[:,:,2].max(1)>=height)]
    x=c.reshape(-1,3);y=np.roll(c,1,axis=1).reshape(-1,3)
    ix=(x[:,2]<height)&(y[:,2]>=height)
    x=x[ix];y=y[ix]
    return (x+(y-x)*((height-x[:,2])/(y[:,2]-x[:,2]))[:,None])[:,1].min()
def pt(x,y):return f'{x:.2f},{y:.2f}'
def poly(pts):return 'M'+' '.join(pt(*row) for row in pts)+'Z'
def num(value):return round(float(value),3)
def dots(im):
    # Detect the two small dark dots inside the light bezel; these are drawn symbols only.
    _,_,stats,xy=cv2.connectedComponentsWithStats(np.uint8(im.mean(2)<135))
    pts=[p for p,s in zip(xy[1:],stats[1:]) if 5<=s[4]<=50 and 210<p[1]<290 and 2<=s[2]<=8 and 2<=s[3]<=8]
    assert len(pts)==2
    return np.array(sorted(pts,key=lambda p:p[0]))
G=a['keep_out']
S=np.array(a['screen'])
tilt=np.deg2rad(a['tilt'])
r=a['diameter']/2
split=G['split']
speaker_z=G['speaker']['center'][2]
cut=section(speaker_z)
rows={}
checks={}
for i,k in enumerate(views):
    file=job/'precheck/views'/(k+'.png')
    v=pc['views'][k]
    assert receipt[k]==sha(file)==v['sha256']
    im=np.asarray(Image.open(file).convert('RGB'))
    assert np.array_equal(im,sheet[(i//2)*627:(i//2+1)*627,(i%2)*627:(i%2+1)*627])
    ax,sign=a['views'][k]
    T=np.array(v['px_to_camera'])
    scale=T[0,0]/4
    ox=(304-T[0,2])/T[0,0]; oy=(552-T[1,2])/T[1,1]
    assert abs(oy-v['bbox'][3])<.001
    def world(p):return (np.asarray(p)-[ox,oy])*[scale,-scale]
    core=''.join(poly(x*[sign,1]) for x in outlines[ax])
    protect=''
    mark=''
    draft=''
    if k=='front':
        protect=f'<ellipse cx="{-S[0]:.3f}" cy="{-S[2]:.3f}" rx="{r}" ry="{r*np.cos(tilt):.3f}"/>'
        ref=sorted([(-m['origin'][0],m['origin'][2]) for m in a['frame']['mic']])
        meas=world(dots(im))
        for x,z in ref:
            protect+=f'<circle cx="{x:.2f}" cy="{-z:.2f}" r="0.75"/>'
            draft+=f'<circle cx="{x:.2f}" cy="{-z:.2f}" r="1.6"/>'
        for (x,z),(u,h) in zip(meas,ref):
            mark+=f'<circle cx="{x:.2f}" cy="{-z:.2f}" r="1.5"/><path d="M{pt(x,-z)}L{pt(u,-h)}"/>'
        checks[k]=dict(drawn_dot_heights_mm=[num(p[1]) for p in meas],mic_height_mm=num(ref[0][1]),drawn_spacing_mm=num(np.ptp(meas[:,0])),mic_spacing_mm=num(ref[1][0]-ref[0][0]),height_delta_mm=num(meas[:,1].mean()-ref[0][1]))
    elif k=='back':
        sp=G['speaker']
        protect=f'<circle cx="{sp["center"][0]}" cy="{-speaker_z}" r="{sp["radius"]}"/>'
        for name in ('head_io','base_io'):
            info=G[name];z0,z1=info['range_z']
            protect+=f'<rect x="{info["center"][0]-info["width"]/2}" y="{-z1}" width="{info["width"]}" height="{z1-z0}"/>'
        x,z=world([pc['rear_clue']['x'],pc['rear_clue']['y']])
        mark=f'<path d="M{pt(x-2,-z)}h4M{pt(x,-z-2)}v4M{pt(x,-z)}L{pt(sp["center"][0],-speaker_z)}"/>'
        draft=f'<path d="M{pt(sp["center"][0]-2,-speaker_z)}h4M{pt(sp["center"][0],-speaker_z-2)}v4"/>'
        checks[k]=dict(drawn_grille_center_mm=num(z),reference_height_mm=speaker_z,height_delta_mm=num(z-speaker_z))
    else:
        bottom=S[1]+r*np.sin(tilt);top=S[1]-r*np.sin(tilt)
        protect=f'<path d="M{pt(sign*top,-S[2]-r*np.cos(tilt))}L{pt(sign*bottom,-S[2]+r*np.cos(tilt))}"/>'
        y=round(oy-speaker_z/scale)
        cuts=[]
        for threshold in (218,230,242):
            for row in range(y-1,y+2):
                idx=np.flatnonzero(im[row].mean(1)<threshold)
                cuts.append(sign*world([idx[0 if sign>0 else -1],row])[0])
        tail=np.median(cuts)
        length=cut-tail
        mark=f'<path d="M{pt(sign*tail,-speaker_z)}H{sign*cut:.2f}M{pt(sign*tail,-speaker_z-2)}v4M{pt(sign*cut,-speaker_z-2)}v4"/>'
        checks[k]=dict(section_z_mm=speaker_z,original_back_y_mm=num(cut),drawing_back_y_mm=num(tail),extra_back_projection_mm=num(length),threshold_range=[num(cut-max(cuts)),num(cut-min(cuts))])
    pos=[num(-ox*scale),num(-oy*scale),num(im.shape[1]*scale),num(im.shape[0]*scale)]
    # Every mask is in the same orthographic frame. The seam band is a design rule, not an as-built tolerance.
    band=f'<rect x="-90" y="{-split["head_floor_z"]}" width="180" height="{split["head_floor_z"]-split["body_top_z"]:.2f}"/>'
    mask=f'<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1200" viewBox="-90 -144 180 150"><rect x="-90" y="-144" width="180" height="150" fill="white"/><g fill="black">{band}</g><g fill="black" stroke="black" stroke-width="0.45">{protect}</g></svg>'
    save(out/(k+'-zones.svg'),mask)
    save(out/(k+'-edges.svg'),f'<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="1200" viewBox="-90 -144 180 150"><rect x="-90" y="-144" width="180" height="150" fill="white"/><g fill="none" stroke="black" stroke-width="0.32"><path d="{core}"/>{protect}</g></svg>')
    rows[k]=dict(pos=pos,core=core,guard=protect,band=band,mark=mark,extra=draft)
report=dict(geometry=metadata['source'],source_mesh=sha(meshfile),source_sheet=sha(job/'sheet.png'),precheck_split_matches_rgbs=True,inputs_match_receipt=True,
            units='mm',method='沿用旧预检的逐格投影矩阵。侧视以躯干下部外轮廓的中线估轴，前后不对称会引入偏差。后伸量在扬声器高度对比原后壳三角面截线与侧图最后缘，不能作为声道长度或空腔厚度。正背对比的是图上暗点中心和冻结参考。',estimates=checks,
            templates='四个方向同一比例 8 px/mm，图幅 180 × 150 mm。edges 为 S17 实体网格投影及功能区，zones 中黑色标记拟保护区域，白色为可绘制候选。前框麦孔标记的圆为定位符。侧面仅标屏幕投影，内部可见性和通道深度须另验。不可将黑白语义直接当作任一服务的蒙版接口。',production_changed=False)
print(checks)
save(out/'audit.json',json.dumps(report,ensure_ascii=False,indent=2))
save(out/'layers.json',json.dumps(rows,ensure_ascii=False,separators=(',',':')))
