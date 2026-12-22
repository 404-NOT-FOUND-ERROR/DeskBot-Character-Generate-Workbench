from pathlib import Path
import numpy as np,scipy.sparse as sp
d=Path(__file__).resolve().parents[1]/'.cache/coatTest/objects'
for key in ['head_front','head_back','body_front','body_back']:
    a=np.load(d/(key+'.npz'));v=a['v'].astype(float);f=a['f']
    tri=v[f]
    ar=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=-1)*.5
    area=np.bincount(f.ravel(),weights=np.repeat(ar/3,3),minlength=len(v))
    s=np.load(d/(key+'-paint.npz'))['arr']
    print(key)
    src=f.ravel();dst=f[:,[1,2,0]].ravel()
    conn=sp.coo_matrix((np.ones(len(src)),(src,dst)),shape=(len(v),len(v))).tocsr()
    for j,c in enumerate(s):
        t=np.flatnonzero(c>0)
        n,i=sp.csgraph.connected_components(conn[t,:][:,t],directed=False)
        r=np.bincount(i,weights=area[t])
        print(j,[(round(r[k]),v[t[i==k]].mean(0).round().astype(int).tolist(),np.ptp(v[t[i==k]],axis=0).round().astype(int).tolist()) for k in np.argsort(-r)[:12]])
