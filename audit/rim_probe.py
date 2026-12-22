from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit_parts import *
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
import trimesh as tm
a=ROOT/'runs/rain-01-fit/four/shell'
b=ROOT/'runs/rain-01-final/four/shell'
w=read(b/'report.json')['parts']['body_front']['wall']
P=np.array([w['at'],w['other']]);u=P[1]-P[0];u=u/np.linalg.norm(u);mean=P.mean(0)
def shell(d):
    r=read(d/'parts.json')['body_front']
    t=tm.load_mesh(d/r['file'],process=True)
    t.apply_transform(np.asarray(r['to_design']))
    return t
def line_info(m):
    loc,idx,ff=m.ray.intersects_location([mean-15*u],[u],multiple_hits=True)
    dx=(loc-mean)@u
    order=np.argsort(dx)
    print('ray intervals',np.round(dx[order],4),'n',np.round(m.face_normals[ff[order]]@u,3))
    print('near faces reading')
    for p in P:
        d,i=cKDTree(m.triangles_center).query(p)
        print(round(d,5),i,round(m.area_faces[i],6),m.face_normals[i].round(3),m.triangles[i].round(3).tolist())
    h=m.ray.intersects_location([mean+np.array([0,24.,0])],[[0,-1.,0]],multiple_hits=True)
    print('along y',np.sort(h[0][:,1]).round(5))
if __name__=='__main__':
    for d in [a,b]:line_info(shell(d))
