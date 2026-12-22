"""v1 + a uniform seam-normal return. No new sampling coordinates depend on a role."""
import run as frozen
from studio.common import *
import make_shell
LOCK=ROOT/'audit/protocol-v2.json'
base_query=make_shell.query_grid
def guarded_query(field,meta,x,y,z):
    # Both mating rims arrive perpendicular to the split plane, even where the source is tangent to it.
    # Apply on the external artwork only. The mold, bores, openings and verification stay in world space.
    g=cfg()
    seat=g['joint_gap_mm']*.5+g['minimum_skin_mm']+g['nozzle_mm']
    t=np.clip((np.abs(y)-seat)/(3*seat),0.,1.)
    yy=y*t*t*(3.-2.*t)
    return base_query(field,meta,x,yy,z)
def protocol():
    return dict(baseline=frozen.verify(),delta_sha256=digest(Path(__file__)),change='外形查询在分型面两侧采用同一平缓回接，其余实体、校验门槛、输入和生成设置沿用 v1。')
def seed(dest,source):
    d=Path(dest).resolve();s=Path(source).resolve()
    assert s!=d and all(p.is_relative_to(ROOT/'runs') for p in [d,s])
    assert d!=ROOT/'runs'
    d.mkdir(parents=True,exist_ok=True)
    for file in ['sheet.png','role.json','concept.png','concept-prompt.txt','sheet-prompt.txt']+[f'{k}/{f}' for k in ['one','four'] for f in ['raw.glb','raw.inference.json','inference.log']]:
        if not (s/file).exists():continue
        if (d/file).exists():assert digest(s/file)==digest(d/file)
        else:
            (d/file).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(s/file,d/file)
    dump(d/'reused.json',dict(source=s.name,sha={k:digest(s/k/'raw.glb') for k in ['one','four']}))
def start(d,op='all',source=None):
    lock=read(LOCK)
    assert protocol()==lock['protocol']
    if source:seed(d,source)
    make_shell.query_grid=guarded_query
    rev=Path(d)/'revision.json'
    if rev.is_file():assert read(rev)['protocol']==lock['protocol']
    else:dump(rev,dict(protocol=lock['protocol'],started_utc=frozen.timestamp(),first_blind=False if source else None))
    frozen.process(d,op)
    assert protocol()==lock['protocol']
    if op=='all':
        tr=Path(d)/'trace.json'
        dump(tr,dict(**read(tr),revision=read(rev)))
if __name__=='__main__':
    if sys.argv[1]=='freeze':
        if LOCK.exists():raise ValueError('已冻结')
        dump(LOCK,dict(at_utc=frozen.timestamp(),protocol=protocol()))
    else:
        assert sys.argv[1] in ('check','align','geometry','all')
        start(sys.argv[2],sys.argv[1],sys.argv[3] if len(sys.argv)>3 else None)
