"""One perspective concept at a time. All coordinates are from the unmodified S17. No service or next stage."""
from pathlib import Path
import sys, json
import numpy as np
import cv2
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from studio.common import read,dump,digest,atomic
D=read(HERE/'study.json')
G=read(HERE/'projection.json')
F=read(HERE/'reference.json')
ref=HERE/F['reference']
assert F['views']==1 and F['pose']['model']=='perspective'
assert F['projection_sha256']==digest(HERE/'projection.json') and F['sha256']==digest(ref)
assert digest(HERE/'core.png')==G['render_sha256']
assert F['cad_sha256']==G['sha256']==read(HERE.parents[1]/'assets/core.json')['source_sha256']
assert G['vertices']==465461 and len(G['checked'])==18 and len(G['rim'])==1152
P=np.array(G['camera']['P'])
M=np.stack([G['screen_right']+[0],G['screen_up']+[0],G['glass_center_mm']+[1]],axis=1)
H=P@M
def project(x,y):
    uv=H@np.array([np.asarray(x).ravel(),np.asarray(y).ravel(),np.ones(np.size(x))])
    return (uv[:2]/uv[2]).T
assert np.linalg.norm(project(0,0)[0]-G['centre_px'])<.001
assert np.max(abs(project(G['radius'][0]*np.cos(np.deg2rad(np.arange(360))),G['radius'][1]*np.sin(np.deg2rad(np.arange(360))))-G['glass']))<.002
GRID=600
MID=GRID//2
UNITS=10
x,y=np.meshgrid((np.arange(GRID)-MID+.5)/UNITS,(np.arange(GRID)-MID+.5)/UNITS)
valid=(x/G['radius'][0])**2+(y/G['radius'][1])**2<=1
uv=project(x,y)/G['size']
def photo(path):
    im=cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_UNCHANGED)
    assert im is not None and im.shape[0]==im.shape[1] and im.shape[2] in (3,4)
    if im.shape[2]==4:
        assert im[:,:,3].min()==255
        im=im[:,:,:3]
    return im
def window(im,level=68):
    binary=((im.max(2)<level)&(np.ptp(im,axis=2)<26)).astype('uint8')
    count,labels,stats,_=cv2.connectedComponentsWithStats(binary)
    if count<2:raise ValueError('未找到空窗')
    i=1+np.argmax(stats[1:,4])
    if stats[i,4]<len(im)**2*.018:raise ValueError('未识别到可靠的屏幕')
    return labels==i
def footprint(win):
    u,v=np.floor(uv*len(win)).astype(np.int32).T
    return win[v,u].reshape(x.shape)&valid
def region(mask,w,h,cx=0,cy=0):
    hw=round(w*UNITS*.5);hh=round(h*UNITS*.5)
    i=MID+round(cy*UNITS);j=MID+round(cx*UNITS)
    return mask[i-hh:i+hh,j-hw:j+hw]
def band(mask,cx,cy,w=40,h=12):
    cells=region(mask,w,h,cx,cy)
    assert cells.size==w*h*UNITS**2
    return dict(center_mm=[cx,cy],size_mm=[w,h],clear=bool(cells.all()),clear_pct=round(100*float(cells.mean()),3))
def find_shared(masks,w,h):
    # Search the same X/Y placement for every character; maximise worst silhouette clearance.
    mask=np.logical_and.reduce(masks)
    dist=cv2.distanceTransform(mask.astype('uint8'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    scores=cv2.erode(dist,np.ones((h*UNITS,w*UNITS),np.uint8))
    options=[]
    for off_y in range(-60,61,5):
        for off_x in range(-60,61,5):
            score=scores[MID+off_y,MID+off_x]
            if score>0:options.append((score,-off_x**2-off_y**2,off_x,off_y))
    if not options:return None
    best,_,u,v=max(options)
    return dict(center_mm=[u/UNITS,v/UNITS],size_mm=[w,h],approx_mask_margin_mm=round(float(best/UNITS),2))
def mic_info(win):
    # Visual marks only. A real microphone bore can be oblique or self-occluded.
    out=[]
    for m in G['mic']:
        contour=np.array(m['rim'])*len(win)/G['size']
        c=np.array(m['center'])*len(win)/G['size']
        u,v=np.mgrid[-40:41,-40:41]/41.
        pu=c[0]+u*(contour[0,0]-c[0])+v*(contour[90,0]-c[0])
        pv=c[1]+u*(contour[0,1]-c[1])+v*(contour[90,1]-c[1])
        hits=win[pv.astype(int),pu.astype(int)][u*u+v*v<=1]
        out.append('窗内' if hits.all() else '装饰区' if not hits.any() else '贴边')
    return out
def runs(mask):
    # Each row is stored as alternating start/end indices. No derived edits to the render.
    return [np.flatnonzero(np.diff(np.r_[0,row,0].astype(np.int8))).tolist() for row in mask]
def prompt(role):
    return '\n'.join([D['feed'],'「'+role['title']+'」'+role['wish'],role['story'],role['accent'],D['rule']])
def build():
    assert np.array_equal(footprint(window(photo(ref))),valid)
    items=[];masks=[];bounds=[];packed=[]
    w=D['reserved_swipe_mm']['width'];h=D['reserved_swipe_mm']['height']
    for role in D['roles']:
        k=role['key']
        raw=HERE/'raw'/(k+'p.png')
        im=photo(raw)
        win=window(im)
        space=footprint(win)
        masks.append(space)
        variants=[footprint(window(im,j)) for j in [56,68,80]]
        bounds.append(variants)
        cover=lambda m:round(float(100-100*m.sum()/valid.sum()),2)
        args=dict(input=[ref.name],prompt=prompt(role),reference_sha256=digest(ref),
                  native_mask=False,output=raw.relative_to(HERE).as_posix(),output_sha256=digest(raw))
        dump(HERE/'inputs'/(k+'.json'),args)
        item=dict(key=k,title=role['title'],wish=role['wish'],image=args['output'],sha256=digest(raw),
           file_size=list(im.shape[:2]),uncovered_by_dark_pct=cover(space),
           threshold_range_pct=[min(map(cover,variants)),max(map(cover,variants))],
           center=band(space,0,0,w,h),mic_projection=mic_info(win),prompt=args['prompt'])
        packed.append(runs(space))
        items.append(item)
    # Re-evaluate against three dark thresholds. No changes to the art or camera pose.
    best=find_shared([m for group in bounds for m in group],w,h)
    for item,mask,variants in zip(items,masks,bounds):
        if best:
            item['shift']=band(mask,*best['center_mm'],w,h)
            assert all(band(m,*best['center_mm'],w,h)['clear'] for m in variants)
        print(item['title'],item['uncovered_by_dark_pct'],item['center'],item.get('shift'),item['mic_projection'])
    summary=dict(stop='oblique_concept',dispatch=False,generated_multiview=False,physical_verified=False,
                 camera=G['camera'],source_sha256=G['sha256'],reference_sha256=digest(ref),
                 sample_pitch_mm=.1,mask_thresholds=[56,68,80],shared=best,items=items)
    dump(HERE/'measurements.json',summary)
    print('Shared',best)
    data=dict(**summary,spans=packed,side=GRID,units=UNITS,homography=H.tolist(),ref=ref.name,n=G['size'],
              mic=G['mic'],rim=G['rim'][::4],glass=G['glass'][::3])
    if (HERE/'review.html').is_file():
        msg=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
        atomic(HERE/'index.html',(HERE/'review.html').read_text(encoding='utf8').replace('/*STUDY*/null',msg))
    return summary
if __name__=='__main__':build()
