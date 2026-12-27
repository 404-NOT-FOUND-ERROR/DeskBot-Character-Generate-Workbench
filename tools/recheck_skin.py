"""Non-destructive trial for a local thin wall measured on a split shell.
Run from repository root. Writes a new run and uses the original S17 qualification.
No change to frozen baseline or to the accepted mask, GLB, mating faces or mount points.
"""
import os, sys, argparse, gc
from pathlib import Path
from contextlib import contextmanager
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.common import ROOT, cfg
from studio.common import read, dump, digest, safe_id, msg, CONF, shutil, np
from studio.solid import open_np, smin
import pipeline_v3 as v3
import qualify, lightweight
from collection_plan import snapshot

def candidates(shell):
    limit=cfg()['minimum_skin_mm']
    r=read(shell/'report.json')
    stress=read(shell/'stress.json')
    pts=[]
    for key,part in r['parts'].items():
        a=part['wall']
        if a['min_mm'] < limit:
            if not ('at' in a and 'other' in a): raise ValueError('Need measured opposite points')
            pts.append((key,np.mean([a['at'],a['other']],axis=0),a['min_mm']))
        s=stress[key]
        if s['min_mm'] < limit:
            p=np.mean(s['points'],axis=0)
            if not any(np.linalg.norm(p-q)<limit for _,q,_ in pts):
                pts.append((key,p,s['min_mm']))
    if not pts or len(pts)>4: raise ValueError('No isolated thin feature')
    if any('对壁采样' not in e for e in r['errors']): raise ValueError(r['errors'])
    # A minimum in the original report need not be the only thin point.
    meshes=qualify.reloaded(shell)
    for key in sorted(set(row[0] for row in pts)):
        a=meshes[key]
        c,n=a.triangles_center,a.face_normals
        hit,i,j=a.ray.intersects_location(c-.003*n,-n,multiple_hits=False)
        d=np.linalg.norm(c[i]-hit,axis=1)
        thin=(d>.003)&(d<limit)&((n[i]*n[j]).sum(1)<-.84)
        for t in np.flatnonzero(thin):
            mid=(c[i[t]]+hit[t])/2
            if not any(k==key and np.linalg.norm(mid-q)<limit for k,q,_ in pts):
                pts.append((key,mid,float(d[t])))
    if len(pts)>4:raise ValueError('Widespread thinning. Revisit the drawing.')
    return pts

@contextmanager
def reinforcing(pts, radius):
    original=v3.use_offset
    def query(field,meta,x,y,z):
        f=original(field,meta,x,y,z)
        for key,p,t in pts:
            blend=radius*.66
            if abs(p[1])<radius+cfg()['joint_gap_mm']+blend+2:
                raise ValueError('Close to split. Inspect part ownership first.')
            if p[2]+radius+blend+4<z.min() or p[2]-radius-blend-4>z.max():continue
            dist=np.sqrt((x-p[0])**2+(y-p[1])**2+(z-p[2])**2)-radius
            for label,q,_ in pts:
                axis=q-p;span=np.linalg.norm(axis)
                if key!=label or not 0<span<4*cfg()['minimum_skin_mm']:continue
                if p[2]>q[2]:continue
                # Connect nearby samples along a narrow defective ridge.
                t=np.clip(((x-p[0])*axis[0]+(y-p[1])*axis[1]+(z-p[2])*axis[2])/span**2,0.,1.)
                dist=np.minimum(dist,np.sqrt((x-p[0]-t*axis[0])**2+(y-p[1]-t*axis[1])**2+(z-p[2]-t*axis[2])**2)-radius)
            f=smin(f,dist,blend)
        return f
    v3.use_offset=query
    try:yield
    finally:v3.use_offset=original

def make(job,src,dest,radius):
    if dest.exists():raise FileExistsError(dest)
    if not __debug__ or not 1.0<=radius<=2.4:raise ValueError('Invalid radius or disabled assertions')
    original=src/'four/shell'
    assert v3.protocol()==read(v3.LOCK3)['protocol']
    for name in ['sheet.png','role.json']:
        assert digest(src/name)==digest(job/name)
    assert digest(job/'sheet.png')==read(job/'started.json')['artwork']
    assert read(src/'preflight.json')['passed'] and read(original/'fidelity.json')['passed']
    assert read(original/'manifest.json')['inputs']['rules']==digest(CONF/'rules.json')
    pts=candidates(original)
    shutil.copytree(src,dest,ignore=shutil.ignore_patterns('shell','execution.jsonl','*.log'))
    info=dict(source=src.name,sha256=digest(Path(__file__)),points=pts,radius_mm=radius,
              operation='smooth union in surface field before all S17 keep-outs, offsets and cuts',
              original_source=digest(src/'four/raw.glb'),generated=False)
    dump(dest/'treatment.json',info)
    with snapshot(job) as layout,reinforcing(pts,radius):
        out=v3.adapt(dest,'four')
    assert read(out/'manifest.json')['identity']['layout']==layout
    gc.collect()
    delta={}
    for k in qualify.PANEL:
        before=open_np(original/(k+'.npz')); after=open_np(out/(k+'.npz'))
        delta[k]=float(after.volume-before.volume)
    dump(dest/'treatment.json',{**info,'delta_mm3':delta})
    msg(delta)
    if any(abs(d)>max(60,35*len(pts)) for d in delta.values()):raise ValueError('Change is not local')
    rec=qualify.check(dest,'four')
    assert rec['geometry_validated'] and rec['projection_validated']
    dump(out/'selection.json',dict(selected='reinforced',reason='沿用四视图混元原模。对抽检薄点做局部圆滑补厚，再按原参数切空、开孔、分件并复核。',printed=False))
    shutil.copyfile(dest/'treatment.json',out/'treatment.json')
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('job');p.add_argument('dest');p.add_argument('--radius',type=float,default=1.65)
    p.add_argument('--slice',action='store_true')
    a=p.parse_args()
    src=ROOT/'runs'/(safe_id(a.job)+'-fit')
    dest=ROOT/'runs'/safe_id(a.dest)
    out=make(ROOT/'jobs'/a.job,src,dest,a.radius)
    if a.slice: lightweight.recipe(out,8)
