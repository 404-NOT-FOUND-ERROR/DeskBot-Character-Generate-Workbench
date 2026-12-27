"""S17 single-intent check. The feed is the unmodified Blender render. No shell, four views or generation API."""
from pathlib import Path
import sys,json
from scipy.ndimage import binary_fill_holes
import cv2,numpy as np
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
sys.path.insert(0,str(BASE))
from studio.common import read,digest,dump,atomic
meta=read(BASE/'assets/core.json')
g=read(HERE/'projection.json')
plan=read(HERE/'intent.json')
ref=HERE/plan['reference']
old=read(HERE.parent/'13/projection.json')
def area(pts):return cv2.contourArea(np.array(pts,np.float32))
def image(f):
    p=cv2.imdecode(np.fromfile(f,np.uint8),cv2.IMREAD_COLOR)
    assert p is not None and p.shape[0]==p.shape[1]
    return p
def black(im,t=68):
    b=(im.max(2)<t)&(np.ptp(im,2)<26)
    _,a,s,_=cv2.connectedComponentsWithStats(b.astype('uint8'))
    j=s[1:,4].argmax()+1
    assert s[j,4]>.025*len(im)**2
    return a==j
assert meta['source_sha256']==g['sha256']==old['sha256']
assert digest(ref)==g['render_sha256']
assert digest(BASE/'assets/s17.npz')==meta['s17_npz_sha256']
assert g['vertices']==465461 and max(r['max_export_delta_mm'] for r in g['checked'].values())<.0001
cam=g['camera']
A=np.array(cam['position'])-cam['lookat']
assert abs(np.degrees(np.arctan2(A[0],A[1]))-45)<.0001 and abs(A[2])<.0001
assert cam['model']=='perspective' and plan['camera']=='right_front'
P=np.array(cam['P'])
H=P@np.array([g['screen_right']+[0],g['screen_up']+[0],g['glass_center_mm']+[1]]).T
def project(x,y):
    q=H@np.array([x.ravel(),y.ravel(),np.ones(x.size)])
    return q[:2]/q[2]
def projected_mesh(key):
    with np.load(BASE/'assets/s17.npz') as meshes: v=meshes[key+'_v']
    w=P@np.c_[v,np.ones(len(v))].T
    return (w[:2]/w[2]).T
glass=projected_mesh('glass')
front=projected_mesh('front')[read(HERE.parent/'06/rim.json')['vertex_ids']]
assert np.max(abs(front-g['rim']))<.01
norm=np.array(meta['frame']['axes'][-1])
with np.load(BASE/'assets/s17.npz') as meshes:
    pts=meshes['glass_v']
z=pts@norm
hull=cv2.convexHull(glass[z>z.max()-.01].astype('float32'))
check=area(hull)
assert abs(check/area(g['glass'])-1)<.01
mic=[]
for item,q in zip(sorted(meta['frame']['mic'],key=lambda m:-m['origin'][0]),g['mic']):
    eye=np.array(cam['position'])-item['origin']
    dot=float(eye@np.array(item['direction'])/np.linalg.norm(eye))
    mic.append(dict(dot=round(dot,4),front_facing=bool(dot>0),center=q['center']))
assert mic[0]['front_facing'] and not mic[1]['front_facing']
Z=g['size']
base=image(ref)
assert len(base)==Z
sil=binary_fill_holes(base.min(2)<240)
rows,cols=np.indices(sil.shape)
backplane=black(base)
# Compare locations at pixel centers. Equal areas alone would miss a shifted window.
def compare_glass(hull,dark):
    lo=np.floor(hull[:,0,:].min(0)).astype(int)
    hi=np.ceil(hull[:,0,:].max(0)).astype(int)
    mesh=np.zeros_like(dark)
    for j in range(lo[1],hi[1]):
        mesh[j,lo[0]:hi[0]]=[cv2.pointPolygonTest(hull,(i+.5,j+.5),False)>=0 for i in range(lo[0],hi[0])]
    iou=(mesh&dark).sum()/(mesh|dark).sum()
    offset=np.linalg.norm(np.array(np.where(mesh)).mean(1)-np.array(np.where(dark)).mean(1))
    assert iou>.99 and offset<1, 'Glass and dark region do not align on the source render'
    return dict(mesh_center_pixels=int(mesh.sum()),xor_pixels=int((mesh^dark).sum()),
                iou_pct=round(float(iou*100),3),centroid_shift_px=round(float(offset),3))
location=compare_glass(hull,backplane)
def edge(mask):
    contours,_=cv2.findContours(mask.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    p=cv2.approxPolyDP(max(contours,key=cv2.contourArea),1.15,True)
    return ((p[:,0,:]+.5)).tolist()
x,y=np.meshgrid((np.arange(560)-279.5)/10.,(np.arange(560)-279.5)/10.)
pix=project(x,y)/Z
disk=(x/g['radius'][0])**2+(y/g['radius'][1])**2<1
bar=(abs(x)<=20)&(abs(y)<=6)
def measure(im,t):
    screen=black(im,t)
    a,b=(pix*len(im)).astype(int)
    sampled=screen[b,a].reshape(x.shape)
    vis=sampled&disk
    return dict(covered_pct=round(100*float((disk&~vis).sum())/disk.sum(),3),swipe_clear=bool(vis[bar].all()),
        swipe_samples=int(bar.sum()),lost=int((bar&~vis).sum()),outside_pct=round(100*float(sampled[~disk].sum())/disk.sum(),3))
def coverage(im):
    out=[]
    p=np.floor((np.arange(Z)+.5)*len(im)/Z).astype(int)
    for t in (232,240,247):
        fg=binary_fill_holes(im.min(2)<t)[p[:,None],p[None,:]]
        out.append([round(float(fg[sil&row].mean()*100),2) for row in (rows<=630,rows>630)])
    return out
def run():
    items=[]
    for r in plan['roles']:
        k=r['key']
        f=HERE/'raw'/(k+'q.png')
        im=image(f)
        prompt='\n'.join([plan['shared'],'「'+r['title']+'」'+r['wish'],r['design'],plan['style']])
        job=dict(image=ref.name,reference_sha256=digest(ref),prompt=prompt,native_mask=False,already_generated=True,
                 source_sha256=g['sha256'],camera='right_front',single_view=True,dispatch=False,output='raw/'+f.name,sha256=digest(f))
        dump(HERE/'inputs'/(k+'.json'),job)
        trials=[measure(im,t) for t in (56,68,80)]
        cover=coverage(im)
        items.append({**r,**job,'threshold_probes':trials,'visible_screen_test':trials[1],
            'clear_all':all(t['swipe_clear'] for t in trials),'silhouette_pct':cover[1],'silhouette_probes':cover})
    audit=dict(phase='single_intent',physical_verified=False,consumes_hunyuan=False,source=g['source'],source_sha256=g['sha256'],
        camera=cam,source_file=ref.name,unmodified_render=digest(ref)==g['render_sha256'],P_screen=H.tolist(),
        model_frame='Y forward, Z up, +X object right. The right_front camera sees the subject facing image right.',
        old_area=dict(glass=area(old['glass']),with_rim=area(old['rim']),larger_pct=round(100*(area(old['rim'])/area(old['glass'])-1),3)),
        render_location=location,
        new_area=dict(mesh=round(check,2),glass=round(area(g['glass']),2),dark_pixels=int(backplane.sum()),
                     residual_pct=round(100*(backplane.sum()/check-1),3),diameter_mm=2*g['radius'][0]),
        swipe_width_mm=40,swipe_height_mm=12,sample_mm=.1,mic=mic,baseline=measure(base,68),items=items)
    dump(HERE/'audit.json',audit)
    print(audit['old_area'],audit['new_area'],audit['baseline'])
    for r in items:
        print(r['key'],r['visible_screen_test'],r['silhouette_pct'],r['clear_all'])
    if (HERE/'page.html').is_file():
        data=dict(audit,n=Z,glass=g['glass'][::3],near=g['mic'][0]['rim'][::4],core=edge(sil))
        inline=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
        atomic(HERE/'index.html',(HERE/'page.html').read_text(encoding='utf8').replace('/*PROJECT*/null',inline))
    return audit
if __name__=='__main__':run()
