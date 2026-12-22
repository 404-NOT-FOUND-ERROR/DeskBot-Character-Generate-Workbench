"""Read the original bezel/fillet junction in S17. This script never edits the mesh or renders images."""
import json,hashlib,os
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
root=Path(__file__).resolve().parents[2]
read=lambda p: json.loads(p.read_text(encoding='utf8'))
def sha(p):
    with p.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
src=read(root/'drawing/s17/proof.json')
a=read(root/'guides/anchors.json')
m=read(root/'assets/core.json')
assert a['frame']==m['frame'] and src['orthographic'] and a['views']['front']==[0,-1]
assert src['hashes'][src['source']]==sha(Path(os.getenv('DESKBOT_CORE_BLEND',root.parent/src['source'])))==m['source_sha256']
path=root/'assets/s17.npz'
assert src['hashes'][path.name]==sha(path)==m['s17_npz_sha256']
frame=a['frame']
axes=np.array(frame['axes'])
assert abs(np.degrees(np.arctan2(*axes[2,[2,1]]))-a['tilt'])<1e-6
with np.load(path) as z:
    v=z['front_v'].astype(float)
    triangles=z['front_f'].astype('i8')
loc=(v-frame['origin'])@axes.T
# From build_core_09.py, width(), profile(), cusp() and the 1152-sample loop "edge".
# Locate matching vertices; projected positions below use the actual S17 coordinates.
t=np.arange(1152)*2*np.pi/1152
u=np.arctan2(np.sin(t),abs(np.cos(t)))-np.arctan2(14.513,23.4827)
g=np.cos(np.minimum(np.pi/2,np.abs(u)*np.pi*.5/np.radians(37.5)))**3.05
width=.8+1.76*g
h=14.04932-.724*(1-(1-g)**2.6)*(width-.22*(1.-np.exp(-width/.22)))
ref=np.c_[(27.75+width)*np.cos(t),(27.75+width)*np.sin(t),h]
dist,ids=cKDTree(loc).query(ref)
assert dist.max()<.00005 and len(set(ids))==1152
all_edges=np.sort(np.concatenate([triangles[:,[k,(k+1)%3]] for k in range(3)]),axis=1)
actual=np.sort(np.c_[ids,np.roll(ids,-1)],axis=1)
pairs=lambda e:e[:,0]*len(v)+e[:,1]
values,count=np.unique(pairs(all_edges),return_counts=True)
assert np.isin(pairs(actual),values[count==2]).all()
def proj(p):
    return np.stack((src['axis_px'][0]-p[:,0]*src['px_per_mm'],src['table_px']-p[:,2]*src['px_per_mm']),axis=1).round(6).tolist()
p=proj(v[ids])
assert len(p)==len(set(map(tuple,p)))
radii=np.linalg.norm(loc[ids,:2],axis=1)-27.75
result=dict(source=src['source'],scene=src['scene'],hashes=src['hashes'],projection=src['files'],locator='build_core_09.py | edge = addpoints(face(tt,er),fnormal(tt,er))',locator_sha256=sha(root.parent/'build_core_09.py'),slope_deg=a['tilt'],axes=frame['axes'],axis_px=src['axis_px'],table_px=src['table_px'],scale=src['px_per_mm'],matching_error_mm=float(dist.max()),min_bezel_mm=float(radii.min()),max_bezel_mm=float(radii.max()),edge_count=len(p),closed_manifold_loop=True,vertex_ids=ids.tolist(),projected_rim_px=p,mic_px=proj(np.array([o['origin'] for o in frame['mic']])))
Path(__file__).with_name('rim.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
print(len(p),dist.max(),result['mic_px'],radii.min(),radii.max())
