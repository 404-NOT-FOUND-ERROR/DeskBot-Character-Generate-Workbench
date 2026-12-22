"""Blender-side nearest triangle comparison in millimetres.
Reads one frozen trial, computes distances, never changes a Blender project.
"""
from pathlib import Path
import sys,json,re,base64,hashlib,os
import numpy as np
from mathutils.bvhtree import BVHTree
here=Path(__file__).resolve().parent
root=here.parents[1]
args=sys.argv[sys.argv.index('--')+1:]
trial='--trial' in args
job=(here/args[0]/'diagnostics' if trial else root/'jobs'/args[0])
assert (job.resolve().parent.parent==here if trial else job.resolve().parent==root/'jobs')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
folder=(job.parent/'test-fit/four' if trial else (root/read(job/'result.json')['folder']).parent)
html=(job/'changes.html').read_text(encoding='utf8')
j=json.loads(re.search(r'const payload=(.*);',html)[1])
s=j['summary'];summary=read(job/'review/change.json')
assert s==summary
N=s['size'];scale=s['ppm']
assert digest(folder/'raw.glb')==read(folder/'fit.json')['source_sha256']
assert digest(folder/'shell/projection.npz')==s['files']['projection.npz']
assert digest(folder/'raw_maps.npz')==s['files']['raw_maps.npz']
assert digest(folder/'aligned.npz') and read(folder/'fit.json')['passed']
with np.load(folder/'aligned.npz') as data:
    bvh=BVHTree.FromPolygons(data['v'].tolist(),data['f'].tolist(),all_triangles=True)
result={'raw_aligned_sha256':digest(folder/'aligned.npz'),'inputs':s['files'],'views':{},
    'definition':'对前后都命中、装配后最先看到外壳的投影点，计算它到已对齐的混元原模全部三角面的最短欧氏距离。单向测量，未命中与露出内核不计，不能证明每个细节都被保留。'}
with np.load(folder/'shell/projection.npz') as b,np.load(folder/'raw_maps.npz') as a:
    for k,v in s['views'].items():
        packed=np.frombuffer(base64.b64decode(j['values'][k]),dtype='<u4').reshape(-1,2)
        f=np.repeat(packed[:,0],packed[:,1].astype(int)).reshape(N,N)
        e=(f&56)==48
        assert int(e.sum())==v['surface_pixels']
        y,x=np.nonzero(e)
        axis,sign=v['axis']
        pts=np.zeros((len(y),3),dtype='f4')
        pts[:,axis]=(x+.5-s['axis_x'])*sign/scale
        pts[:,2]=(s['table']-y-.5)/scale
        pts[:,1-axis]=b[k+'_d'][e]*(-sign if axis==0 else sign)
        d=np.array([bvh.find_nearest(pt)[3] for pt in pts.tolist()])
        assert np.isfinite(d).all() and (d>=0).all()
        depth=np.abs(a[k+'_d'][e]-b[k+'_d'][e])
        assert np.max(d-depth)<.025
        def describe(z):
            return dict(n=len(z),median_mm=round(float(np.median(z)),4),p90_mm=round(float(np.percentile(z,90)),4),
                        p95_mm=round(float(np.percentile(z,95)),4),max_mm=round(float(np.max(z)),4),
                        within_1mm=int((z<=1).sum()),within_2mm=int((z<=2).sum()),within_4mm=int((z<=4).sum()))
        result['views'][k]=stats=describe(d)
        stats['head']=describe(d[pts[:,2]>40.405]);stats['body']=describe(d[pts[:,2]<=40.405])
        far=pts[d>4]
        if len(far):stats['over4_z_mm_q10_50_90']=np.percentile(far[:,2],[10,50,90]).round(2).tolist()
        print(k,'Overall',np.percentile(d,[50,90,95,100]).round(3),'within 2',round(np.mean(d<=2),4),'within 4',round(np.mean(d<=4),4),flush=True)
file=job/'review/surface-distance.json'
file.with_suffix('.json.tmp').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
os.replace(file.with_suffix('.json.tmp'),file)
