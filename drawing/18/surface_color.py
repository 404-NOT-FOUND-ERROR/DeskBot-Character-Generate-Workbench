"""Project albedo samples from an imported textured GLB onto the audited STLs.
Nothing here is sent to a slicer. The paint guide and single-filament parts are separate."""
from __future__ import annotations
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4',S17_CPU_ONLY='1')
from contours import BASE,WORK,RECIPES,mapping,ease
import numpy as np
import trimesh as tm
from scipy.spatial import cKDTree
from studio.common import ROOT,digest,read,dump,atomic,TEMP
from studio.turn_shop import inspect_result
from studio.show import scene_record,render
from audit_parts import reloaded,PANEL
import pipeline_v3 as V
from web_model import check_file

def original():
    record=read(WORK/'web/file.json')
    archive=ROOT/'jobs/web18-ember/web'
    f=WORK/'web/original.glb'
    if not f.is_file():
        f=archive/read(archive/'receipt.json')['original']
        if not f.resolve().is_relative_to(archive.resolve()):raise ValueError('原模路径无效。')
    if check_file(f)!=record['original'] or record['weld']['result']!=digest(BASE/'four/raw.glb'):
        raise ValueError('请使用交接页记录的原始彩色模型。')
    return f

def texture(p):
    # Keep UV splits while reading the incoming material. Work only on a validated embedded static mesh.
    raw=tm.load_mesh(p,process=False,allow_remote=False)
    pos=np.array(raw.vertices)
    T=np.array(read(BASE/'four/fit.json')['pose'])
    pos=pos@T[:3,:3].T+T[:3,3]
    uv=raw.visual.uv
    rgb=np.asarray(raw.visual.material.baseColorTexture.convert('RGB'))
    if uv is None or uv.shape!=(len(pos),2):raise ValueError('原文件缺少纹理坐标。')
    yy,xx=rgb.shape[:2]
    i=np.clip(((1-uv[:,1])*yy).astype(int),0,yy-1)
    j=np.clip((uv[:,0]*xx).astype(int),0,xx-1)
    return pos,rgb[i,j]

def index():
    p=original()
    xyz,rgb=texture(p)
    # Avoid painting the placeholder black screen on the printable lip.
    u,v,d=V.face_frame(*xyz.T)
    mask=(rgb[:,0]>108)&~((np.hypot(u,v)<25.85)&(d>7))
    xyz,rgb=xyz[mask],rgb[mask]
    return cKDTree(xyz),rgb

def mapped(job,group,pts):
    params=read(job/'recipe.json')['settings']
    drive=read(job/'four/optical-fit.json')['drive_mm']
    if params.get('method')==4:
        from studio import turn_press as press
        with np.load(job/(group+'-radius.npz')) as f:
            return np.column_stack(press.sample((f['delta'],float(f['h0'])),group,*pts.T,drive,params))
    return np.column_stack(mapping(group,*pts.T,drive,params))

def near(query,library):
    tree,rgb=library
    dist,k=tree.query(query,k=8,workers=4)
    weight=1./(dist+.08)**1.65
    weight/=np.sum(weight,1,keepdims=True)
    data=np.einsum('ijk,ij->ik',rgb[k],weight)
    return data,dist[:,0]

PALETTE={'apricot':'#F7A55D','milk':'#FFE2AE','ember':'#E9712C','crust':'#C46B32'}
def dye(points,swatch,sigma=1.12):
    # Soft spatial vote limits compression shadows at the boundaries of the material.
    # The neighbours are evaluated on the assembled pair to avoid a colour step at a seam.
    tree=cKDTree(points)
    out=[]
    # Remove the sampling bias from dense, high curvature triangles.
    density=tree.query(points,k=[9],workers=4)[0].ravel()**2
    density=np.clip(density,.075,3.25)
    for chunk in np.array_split(points,1+len(points)//5000):
        dist,k=tree.query(chunk,k=174,workers=4)
        w=np.exp(-.5*(dist/sigma)**2)*density[k]
        w/=w.sum(1,keepdims=True)
        out.append(np.einsum('ijk,ij->ik',swatch[k],w))
    voted=np.vstack(out)
    from scipy.ndimage import gaussian_filter,map_coordinates
    pitch=.68
    coords=(points-points.min(0)).T/pitch+2.
    cells=np.rint(coords).astype(np.int32)
    shape=tuple(cells.max(1)+3)
    at=np.ravel_multi_index(cells,shape)
    def spread(values):
        grid=np.bincount(at,weights=values,minlength=np.prod(shape)).reshape(shape)
        return map_coordinates(gaussian_filter(grid,.99/pitch),coords,order=1)
    total=spread(density)
    return np.column_stack([spread(col*density)/np.maximum(total,1.e-8) for col in voted.T])

def mapped_color(job,pts,group,library):
    query=mapped(job,group,pts)
    color,dist=near(query,library)
    r,g,b=color.T
    x,y,z=query.T
    # Work in normalized chroma so the downloaded albedo's baked-in shadows
    # aren't painted onto the new window, seam, rear port or touchscreen.
    cream=ease((b/np.maximum(r,1)-.422)/.14)
    brown=ease((.221-b/np.maximum(r,1))/.135)
    valid=ease((5.65-dist)/2.35)
    if group=='head':
        u,v,d=V.face_frame(*query.T)
        band=ease((np.hypot(u,v)-29.7)/4.)+(1-ease((d-3.)/7.))
        cream*=np.minimum(band,1.)*ease((z-46.)/5.)
        lift=ease((z-98.)/4.)*ease((16.-np.abs(x))/6.)
        brown=lift*ease((.365-b/np.maximum(r,1))/.18)
    else:
        brown*=ease((y-16.)/7.)*ease((z-9.)/5.)*ease((23.-np.abs(x))/5.)
    cream,brown=dye(pts,np.column_stack((cream*valid,brown*valid)),1.51).T
    cream=ease((cream-.34)/.202)
    brown=ease((brown-.305)/.191)
    if group=='body':
        # At a fused object/collar the nearest-sample boundary can run
        # straight down the relief. Fit its visible top edge in front view
        # from the transferred material votes before finishing the guide.
        edge=[]
        for lane in np.arange(-15.,15.1,.75):
            band=(np.abs(x-lane)<.76)&(y>23.)&(z>23.)&(brown>=.62)&(cream<.5)
            if band.any():edge.append((lane,np.percentile(z[band],99)))
        if len(edge)>26:
            xx,zz=np.array(edge).T
            coef=np.polyfit(xx,zz,2)
            if coef[0]<0 and np.median(abs(np.polyval(coef,xx)-zz))<1.:
                top=np.polyval(coef,x)
                converge=ease((17.-np.abs(x))/3.2)*ease((y-19.)/5.)*ease((z-22.)/4.)
                hot=ease((top-z+.32)/.77)
                cream=cream*(1-converge)+(1-hot)*converge
                brown=brown*(1-converge)+hot*converge
    cream=cream[:,None];brown=brown[:,None]
    def rgba(k):return np.asarray(list(bytes.fromhex(PALETTE[k][1:])),float)
    base=rgba('apricot')*(1-brown)+rgba('ember' if group=='head' else 'crust')*brown
    return np.rint(base*(1-cream)+rgba('milk')*cream).astype('uint8')

def prepare(job,td,library):
    shell=job/'four/shell'
    record=inspect_result(job,'four')
    parts={k:v for k,v in reloaded(shell).items() if k in PANEL}
    role=dict(title=record['title'],palette=['#F4A853'],layout=record['identity']['layout'])
    spec=scene_record(td,'blank',parts,job.name,'S17',role=role,
        custom_labels={k:np.zeros(len(m.faces),np.int32) for k,m in parts.items()})
    spec.update(blank_window=True,paint_only=True)
    by_part={}
    for group in ('head','body'):
        names=[k for k in parts if k.startswith(group+'_')]
        pts=np.vstack([parts[k].vertices for k in names])
        rgb=mapped_color(job,pts,group,library)
        for n,v in zip(names,np.split(rgb,np.cumsum([len(parts[k].vertices) for k in names[:-1]]))):
            by_part[n]=v
    for entry in spec['objects']:
        k=entry['id']
        if entry['kind']=='pin':
            # These are the 4.80 mm pins from the print kit. Fix 2.48 mm
            # in the rear socket. Against the nominal 0.24 mm gap this leaves
            # 2.08 mm engaged at the front, and 2.32 mm at full closure.
            p=td/entry['npz']
            with np.load(p) as data:
                mesh={name:data[name] for name in data.files}
            mesh['v'][:,1]-=.20
            np.savez_compressed(p,**mesh)
            entry['rear_embed_mm']=2.48
        if k not in parts:continue
        mesh=parts[k]
        with np.load(td/entry['npz']) as pts:
            if not(np.allclose(pts['v'],mesh.vertices,atol=.00001,rtol=0) and np.array_equal(pts['f'],mesh.faces)):
                raise ValueError('预览没有使用同一套打印面。')
        entry['stl_sha256']=record['sha256'][k]
        rgb=by_part[k]
        entry['projection']='objects/'+k+'-surface.npz'
        np.savez_compressed(td/entry['projection'],color=rgb)
    dump(td/'scene.json',spec)
    dump(td/'color.json',dict(approach='Surface transfer, four-paint study',palette=PALETTE,source=digest(original()),printed_color=False,stl=record['sha256']))

def preview(job,library,views='front,intent45,left,clay-intent45',resolution=780,save=False):
    td=job/'four/shell'/('paint' if save else 'preview18')
    td.mkdir(exist_ok=True)
    prepare(job,td,library)
    render(td,views,save,resolution,16 if save else 7,'neutral')
    print(td,flush=True)

if __name__=='__main__':
    lib=index()
    for name in sys.argv[1:]:
        preview(BASE/name,lib)
