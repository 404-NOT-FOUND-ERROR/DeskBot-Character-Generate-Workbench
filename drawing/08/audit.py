"""Read back a native CAD projection and compare it with measured S17 triangles.
Optional outlines of the old carrier are for discussion only. They never enter the input.
"""
import hashlib,json,cv2
import numpy as np
from pathlib import Path
here=Path(__file__).resolve().parent
repo=here.parents[1]
def read(f):return json.loads(f.read_text(encoding='utf8'))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
d=read(here/'source.json')
old=read(repo/'drawing/s17/proof.json')
rim=read(repo/'drawing/06/rim.json')
meta=read(repo/'assets/core.json')
assert d['sha256']==old['hashes'][d['source']]==rim['hashes'][d['source']]==meta['source_sha256']
assert d['px_per_mm']==rim['scale']==6 and d['table_y_px']==rim['table_px']==834 and d['turntable_x_px']==rim['axis_px']
assert d['tilt_deg']==rim['slope_deg']==20 and len(d['checked'])==18
assert d['png_sha256']==sha(here/d['file'])
assert sha(repo/'drawing/s17/core-classes.png')==old['files']['core-classes.png']
assert sha(repo/'assets/s17.npz')==meta['s17_npz_sha256']
assert all(c['max_export_delta_mm']<.0001 for c in d['checked'].values())
front=np.load(repo/'assets/s17.npz')['front_v'][rim['vertex_ids']]
expected=np.stack([456-6*front[:,0],834-6*front[:,2]],axis=1)
assert rim['closed_manifold_loop'] and len(expected)==1152
assert np.max(np.abs(expected-rim['projected_rim_px']))<.001
assert np.max(np.abs(np.array(d['microphones_px'])-rim['mic_px']))<.001
rgb=cv2.imread(str(here/d['file']))
reference=cv2.imread(str(repo/'drawing/s17/core-classes.png'))
assert rgb.shape==reference.shape==(912,1824,3)
mask=rgb.mean(2)<235
target=reference.max(2)>127
tests={}
def box(m):
    ys,xs=np.where(m)
    return np.array([xs.min(),ys.min(),xs.max()+1,ys.max()+1])
def compare(name,a,b):
    err=np.abs(box(a)-box(b))
    iou=np.count_nonzero(a&b)/np.count_nonzero(a|b)
    assert err.max()<=1 and iou>.986,(name,err,iou)
    tests[name]={'box_error_px':int(err.max()),'iou':round(iou,6)}
for i,v in enumerate(['front','profile']):
    for a,b,label in [(0,591,'head'),(591,912,'base')]:
        c=np.s_[a:b,i*912:(i+1)*912]
        compare(v+'_'+label,mask[c],target[c])
inside=np.zeros_like(mask)
inside[250:561,280:630]=(rgb[250:561,280:630].mean(2)<65)
# Include the actual top pixels of the glass.
inside[220:250,280:630]=(rgb[220:250,280:630].mean(2)<65)
compare('dark_glass',inside,reference[:,:,0]>127)
first,end=map(round,d['raw_seam_interval_y_px'])
assert not mask[first:end].any() and not target[first:end].any()
assert (first,end)==(589,594)
assert mask[first-1].any() and mask[end].any()
for x,y in d['microphones_px']:
    a=rgb[int(y)-4:int(y)+5,int(x)-4:int(x)+5].mean(2)
    assert a.min()+16<a.max()
measurements={}
def carrier_outline(part,axis):
    # Exact intersections between the previous guide triangles and horizontal rows.
    # Only the outermost min/max are kept, at 1-pixel intervals.
    ranges=np.full((912,2),[np.inf,-np.inf],dtype='f8')
    for side in ('front','back'):
        data=np.load(repo/'guides/objects'/f'{part}_{side}.npz')
        v=data['v'].astype(float)
        f=data['f']
        u=(456-6*v[:,0]) if axis==0 else (1368+6*v[:,1])
        h=834-6*v[:,2]
        edges=f[:,[0,1,1,2,2,0]].reshape(-1,2)
        a,b=edges.T
        i=h[a]<h[b];a,b=a[i],b[i]
        start=np.ceil(h[a]-.5).astype('i')
        spans=np.ceil(h[b]-.5).astype('i')-start
        for j in range(int(spans.max())):
            act=spans>j
            l,r=a[act],b[act]
            rows=start[act]+j
            val=u[l]+(u[r]-u[l])*(rows+.5-h[l])/(h[r]-h[l])
            np.minimum.at(ranges[:,0],rows,val)
            np.maximum.at(ranges[:,1],rows,val)
    rows=np.flatnonzero(np.isfinite(ranges[:,0]))
    pts=np.concatenate((np.column_stack((ranges[rows,0],rows+.5)),np.column_stack((ranges[rows,1],rows+.5))[::-1]))
    return cv2.approxPolyDP(pts.astype('f'),.35,True).reshape(-1,2).astype(float).round(2).tolist()
for part in ('head','body'):
    v=np.vstack([np.load(repo/'guides/objects'/f'{part}_{s}.npz')['v'] for s in ('front','back')])
    dim=np.ptp(v,axis=0)
    orig=meta['outer'][part]['dimensions']
    measurements[part]={'bare_mm':np.round(orig,3).tolist(),'legacy_mm':dim.astype(float).round(3).tolist(),
        'legacy_contours':[carrier_outline(part,i) for i in [0,1]]}
record={'compared_to':'S17 triangle ray projections','pixel_comparison':tests,
        'actual_gap_mm':np.ptp(d['raw_seam_interval_y_px'])/6,'seam_rows':[first,end],
        'old_guide_for_review_only':measurements}
(here/'audit.json').write_text(json.dumps(record,ensure_ascii=False),encoding='utf8')
print(tests)
