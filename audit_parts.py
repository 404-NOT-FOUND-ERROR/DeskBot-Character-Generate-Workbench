from interface import *
from studio.printing import write_stl,sample_inserts,check_set,clearance,insert_meshes,overlap
from sight import analyze
from scipy.spatial import cKDTree
def reloaded(dest):
    record=read(dest/'parts.json')
    parts={}
    for key,s in record.items():
        path=dest/s['file']
        assert digest(path)==s['sha256']
        mesh=tm.load_mesh(path,process=True)
        mesh.apply_transform(np.asarray(s['to_design']))
        assert mesh.is_volume and mesh.body_count==1 and len(mesh.faces)==s['triangles']
        parts[key]=mesh
    return parts
def wall_stress(mesh,sha,n=212000):
    seeds=[2923,2936,2949]
    file=TEMP/'stress'/(signature([sha,seeds,n,'norm0.84-v2'])+'.json')
    if file.is_file():return read(file)
    low=1.e6;pts=[];counts=[]
    for seed in seeds:
        p,j=tm.sample.sample_surface(mesh,n,seed=seed)
        norm=mesh.face_normals[j]
        hit,a,b=mesh.ray.intersects_location(p-.003*norm,-norm,multiple_hits=False)
        w=np.linalg.norm(p[a]-hit,axis=1)
        f=np.where((w>.003)&(np.sum(norm[a]*mesh.face_normals[b],axis=1)<-.84))[0]
        h=f[np.argmin(w[f])]
        counts.append(len(f))
        if low>w[h]:
            low=w[h];pts=np.stack([p[a[h]],hit[h]]).round(5)
    out=dict(rays=len(seeds)*n,seed=seeds,opposed=sum(counts),min_mm=round(float(low),5),points=pts,sha256=sha)
    dump(file,out)
    return out
def audit_scene(dest):
    run([exe('blender'),'-b','--factory-startup','--disable-autoexec','-t','6','--python-exit-code','1',
        '-P',ROOT/'tools/mesh_audit.py','--',dest],log=dest/'audit.log')
    audit=read(dest/'audit.json')
    if not audit['passed']:raise ValueError(f'{dest.name} 自交或接触原内核，详见 audit.json')
def require(dest):
    init=read(dest/'manifest.json')
    assert init['geometry_validated']
    table=read(dest/'parts.json')
    for k,x in table.items():
        assert init['sha256'][k]==digest(dest/x['file'])==x['sha256']
    assert read(dest/'sight.json')['ok'] and read(dest/'report.json')['geometry_ok'] and read(dest/'audit.json')['passed']
    return init
def orient_faces(F):
    # Keep winding while ignoring the choice of first vertex.
    i=F.argmin(axis=1)[:,None]
    F=np.take_along_axis(F,(i+np.arange(3))%3,axis=1)
    return F[np.lexsort(F.T)]
def compare(stl,V,F,tol=.00008):
    dist,ind=cKDTree(stl.vertices).query(V)
    # Also allow repeated vertices at exact seams when both triangle soups are identical.
    ok=np.array_equal(orient_faces(ind[F]),orient_faces(stl.faces))
    if not ok or dist.max()>tol:raise ValueError(['三角面或坐标不一致',ok,float(dist.max()),len(F),len(stl.faces)])
    return dict(identical_oriented_faces=True,max_vertex_error_mm=float(dist.max()),triangles=len(F))
