"""Trial a second engineering recipe on the exact same admitted, registered GLB.
At the seam preserve the guaranteed rails. Outside the rails, use the inner mold
itself as the reference for a minimum wall. Evaluate every printable and functional
gate on both outputs. Do not warp the face, redraw or move a device component.
"""
from studio.turn_shop import *
from studio.common import ASSETS,TEMP
from interface import ease
import make_shell
from functools import lru_cache

@lru_cache(2)
def mold_sdf(group):
    f=ASSETS/(group+'_fit.npz')
    h=signature(['mold-wall/1',digest(f),digest(ROOT/'tools/levelset.py'),make_shell.E])
    wd=TEMP/'turn-vdb'/h[:18]
    if not (wd/'field.json').is_file():make_shell.import_field(f,wd)
    m=read(wd/'field.json')
    if m['sha256']!=digest(f):raise ValueError('内腔缓存失效。')
    return np.load(wd/'field.npy',mmap_mode='r'),m

def close_carrier(g,x,y,z):
    field,meta=mold_sdf(g)
    stand=v3.base_query
    std=previous(g,x,y,z)
    # Keep the reliable body stock at the face of the identification sockets.
    # The band Y axis runs along the actual assembly direction, not the image.
    if g=='body':
        # Keep the complete structural bridge behind the front band, including
        # the highest row of the continuous-skin witnesses, without a flat boss.
        contraction=np.where(y>0,.130-.117*ease((z-19.)/18.),.145)
        yy=y*(1.+contraction*ease((np.abs(y)-5.)/15.))
        slim=previous(g,x,yy,z)
        # Prevent any extra stock in front of a port. Leave the magnets behind an unbroken skin.
        f=stand(field,meta,x,y,z)-1.98
        return smin(f,slim,1.20)
    f=stand(field,meta,x,y,z)-2.08
    # Keep an uninterrupted ring around the optical cut. The high curvature of
    # a rigid shoulder must not be confused with a painted film or a free void.
    # The undersurface wraps around the rotation axis. Blending the front
    # aperture with the mold here can leave a knife edge. Preserve that return.
    rail=std+ease((np.abs(y)-4.8)/11.)*5.70*ease((z-46.)/10.)
    return smin(f,rail,1.35)
previous=make_shell.carrier

@contextmanager
def fitted():
    if make_shell.carrier is not previous:raise RuntimeError('请使用独立进程制壳。')
    make_shell.carrier=close_carrier
    try:yield
    finally:make_shell.carrier=previous

def link_inputs(base,job):
    links=['sheet.png','role.json','concept.png','masks.npz','preflight.json','input-proof.json','inputs.json',
           'four.npz','start.json']+['views/'+k+'.png' for k in qualify.VIEWS]+[
           'four/'+f for f in ('raw.glb','fit.json','aligned.npz','aligned.glb','raw_maps.npz','raw.inference.json','import.json')]
    for name in links:
        root=base/name;copy=job/name
        if not root.exists() and name in ('four/import.json','four/raw.inference.json'):continue
        if not copy.exists():
            copy.parent.mkdir(exist_ok=True,parents=True)
            try:os.link(root,copy)
            except OSError:shutil.copyfile(root,copy)
        if digest(copy)!=digest(root):raise ValueError('对照试验的源文件不符。')
    if (base/'placement.json').exists():atomic(job/'placement.json',(base/'placement.json').read_bytes())

def adapt(job):
    target=job/'contour'
    if not read(job/'four/projection-audit.json')['passed']:raise ValueError('禁止处理未通过原模回投的样本。')
    link_inputs(job,target)
    meta=dict(algorithm='s17-inner-stock/2',inputs=digest(job/'input-proof.json'),geometry=digest(job/'four/raw.glb'),
              carrier=signature([digest(ASSETS/(g+'_fit.npz')) for g in ['body','head']]),reference=digest(Path(__file__)))
    note=target/'recipe.json'
    if note.exists() and read(note)!=meta:raise ValueError('工程试验版本不一致。')
    dump(note,meta)
    with fitted():engineering(target)
    return target
