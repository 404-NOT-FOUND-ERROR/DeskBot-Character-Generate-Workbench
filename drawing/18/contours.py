"""Fit imported relief over the S17 keep-outs. Only the outer sampling coordinates
and the width of the outside return vary. All cuts and tests run in S17 coordinates."""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
import os,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4',S17_CPU_ONLY='1')
import numpy as np
from studio.common import ROOT,digest,read,dump,signature,safe_id
from studio import turn_fit,turn_shop,turn_release,turn_crown
from interface import ease,XC,smin,smax,cfg
from collection_plan import snapshot
import make_shell, pipeline_v3 as core
import flow17
from studio import turn_press as press

BASE=ROOT/'runs/web18-ember-solid-turn'
WORK=ROOT/'jobs/web18-ember-solid'
RECIPES={
    'lift':dict(cheek=11.3,shoulder=3.8,wing=0.,stock=0.,seam=1.2,trim=0.),
    'wrap':dict(cheek=12.1,shoulder=5.2,wing=1.35,stock=2.35,seam=.84,trim=1.6),
    'drape':dict(method=2,cheek=8.5,spread=3.7,shoulder=4.2,wing=1.35,stock=.93,seam=.92,trim=1.4,quiff=0.),
    'fold':dict(method=2,cheek=6.2,spread=5.5,shoulder=4.7,wing=1.65,stock=1.15,seam=.85,trim=1.6,quiff=4.5),
    'relief':dict(method=3,cheek=6.4,spread=3.15,shoulder=2.4,wing=1.7,stock=.9,seam=1.24,trim=1.10),
    'curls':dict(method=3,cheek=8.3,spread=4.,shoulder=1.4,wing=1.0,stock=1.4,seam=1.38,trim=1.50),
    'satin':dict(method=4,cheek=4.8,shoulder=.63,wing=.52,stock=1.67,seam=1.18,trim=2.1,
                 limit=5.2,reserve=1.25,gain=1.15,join=1.14,radius=.73),
    'amber':dict(method=4,cheek=6.8,shoulder=.87,wing=.95,stock=1.52,seam=1.42,trim=1.86,
                 limit=5.7,reserve=1.75,gain=1.36,join=1.35,radius=.82),
    'petal':dict(method=4,cheek=6.8,shoulder=.4,wing=.28,stock=1.75,seam=1.21,trim=2.45,
                 limit=5.45,reserve=1.45,gain=1.08,join=1.2,radius=.74,chin=1,crest=1.),
    'toffee':dict(method=4,cheek=7.5,shoulder=.65,wing=.36,stock=1.80,seam=1.32,trim=2.12,
                 limit=5.65,reserve=1.4,gain=1.19,join=1.12,radius=.73,chin=2,crest=.95),
    'brioche':dict(method=4,cheek=6.5,shoulder=.35,wing=.23,stock=1.75,seam=1.36,trim=1.95,
                 limit=5.45,reserve=1.48,gain=1.09,join=1.15,radius=.74,chin=3,crest=.87),
    'toast':dict(method=4,cheek=7.2,shoulder=.24,wing=.43,stock=1.80,seam=1.38,trim=1.99,
                 limit=5.65,reserve=1.24,gain=1.12,join=1.06,radius=.73,chin=4,crest=.64),
    'oat':dict(method=4,cheek=0.,shoulder=0.,wing=.08,stock=1.75,seam=1.21,trim=1.83,
                 limit=5.0,reserve=1.03,gain=.96,join=1.04,radius=.75,chin=3,crest=.87),
    'crumb':dict(method=4,cheek=3.6,shoulder=.19,wing=.21,stock=1.75,seam=1.34,trim=1.9,
                 limit=5.8,reserve=1.35,gain=1.12,join=1.11,radius=.74,chin=3,crest=.91,short=True),
    'butter':dict(method=4,cheek=4.5,shoulder=.2,wing=.18,stock=1.75,seam=1.49,trim=1.92,
                 limit=5.25,reserve=1.36,gain=1.02,join=1.15,radius=.77,chin=3,crest=.85),
}
RECIPES.update({
    'glaze':dict(RECIPES['butter'],collar=7.35,flare=1.25),
    'milk':dict(RECIPES['butter'],collar=8.25,flare=1.65,join_width=1.37,cheek=5.4,wisp=2.35,spread=1.3),
    'cream':dict(RECIPES['butter'],collar=6.85,flare=.75,join_width=1.11,cheek=4.9,wisp=3.7,spread=2.4,radius=.665),
    'malt':dict(RECIPES['butter'],collar=7.35,flare=1.25,sleeve=.82),
    'salt':dict(RECIPES['butter'],collar=8.60,flare=1.55,sleeve=.65,cheek=5.1,wisp=1.75,spread=1.5),
    'loaf':dict(RECIPES['butter'],collar=7.95,flare=.86,sleeve=1.1,cheek=6.1,wisp=2.45,spread=1.7,join_width=1.29,joint_body=True),
})
RECIPES.update({
    'roux':dict(RECIPES['malt'],cheek=3.4,fillet=1.28,bib_roll=.95,wisp=.9,spread=.8,collar=7.1,flare=1.03),
    'velvet':dict(RECIPES['malt'],cheek=4.8,fillet=1.76,bib_roll=1.50,wisp=2.3,spread=1.6,collar=7.7,polish=.226),
    'sugar':dict(RECIPES['malt'],cheek=2.25,fillet=1.85,bib_roll=1.2,wisp=1.15,spread=1.1,collar=7.0,flare=.75,seam=1.27),
})
RECIPES.update({
    'sunrise':dict(RECIPES['sugar'],cheek=2.85,wisp=1.5,fillet=1.48,collar=6.80,flare=.95,bib_roll=1.,settle=.42,hem=.28,sweep=6.8),
    'cacao':dict(RECIPES['sugar'],cheek=3.80,wisp=1.1,fillet=1.5,collar=7.70,flare=1.11,bib_roll=1.10,settle=.5,hem=.31,sweep=5.4),
    'dawn':dict(RECIPES['velvet'],cheek=3.45,wisp=.95,fillet=1.46,collar=7.30,flare=1.0,bib_roll=1.,settle=.43,hem=.23,sweep=7.1),
})
RECIPES.update({
    'feather':dict(RECIPES['sunrise'],sweep=0.),
    'foam':dict(RECIPES['cacao'],crown_tip=12.65,sweep=5.8),
    'bun':dict(RECIPES['sunrise'],crown_tip=11.1,sweep=6.7,fillet=1.54),
    'cake':dict(RECIPES['sugar'],crown_tip=10.45,sweep=5.25,settle=.48,hem=.275,fillet=1.51,bib_roll=.95),
})
RECIPES.update({
    'nut':dict(RECIPES['bun'],crown_tip=11.25,sweep=5.2,cheek=1.32,roll=3.0,lobe=2.7,wisp=.65,spread=.2,fillet=1.22,collar=5.9,flare=1.4,coat=1.,bib_roll=.85),
    'honey':dict(RECIPES['bun'],sweep=4.4,crown_tip=11.8,cheek=.45,roll=4.5,lobe=3.8,wisp=0.,fillet=.92,collar=6.9,flare=1.8,coat=1.8,bib_roll=.78,edge=1.8),
    'choux':dict(RECIPES['foam'],sweep=4.5,crown_tip=11.8,cheek=.92,roll=4.1,lobe=3.3,wisp=0.,fillet=1.36,collar=6.2,flare=1.2,coat=.92,bib_roll=.86,edge=2.3,seam=1.32),
})
RECIPES.update({
    'puff':dict(RECIPES['nut'],land=2.24),
    'crisp':dict(RECIPES['honey'],land=2.4),
    'flan':dict(RECIPES['choux'],land=2.5,fillet=1.02,crown_tip=11.1,sweep=5.65,roll=4.75,lobe=3.75),
})
RECIPES.update({
    'hearth':dict(RECIPES['cake'],land=2.18,cheek=1.00,lobe=2.75,roll=1.45,ear=4.35,fillet=1.14,sweep=5.55,crown_tip=11.38,arm=.65,chest=2.35,collar=6.70,flare=.85,fair=.95),
    'pearl':dict(RECIPES['bun'],land=2.27,cheek=.35,lobe=2.3,roll=1.15,ear=4.90,fillet=1.18,sweep=4.3,crown_tip=11.7,arm=.75,chest=3.1,collar=6.,flare=.80,spread=.24,fair=.95),
    'cloud':dict(RECIPES['bun'],land=2.23,cheek=1.20,lobe=3.25,roll=1.25,ear=2.9,wisp=.53,spread=.55,fillet=1.26,sweep=5.3,crown_tip=11.35,arm=.63,chest=2.0,collar=7.4,flare=.82,fair=.86),
    'glint':dict(RECIPES['cake'],land=2.24,cheek=1.38,lobe=1.3,roll=.40,ear=1.8,wisp=.65,spread=.74,fillet=1.54,sweep=5.45,crown_tip=11.57,arm=.53,chest=2.25,collar=6.9,flare=.94,fair=1.),
})
RECIPES.update({
    'bloom':dict(RECIPES['glint'],relief=.84,fillet=1.4,arm=.24,chest=1.8,ear=1.15,roll=.52,sweep=5.0),
    'saffron':dict(RECIPES['hearth'],relief=1.04,fillet=1.20,lobe=1.8,cheek=1.,ear=2.45,roll=.85,wisp=.6,spread=.4,arm=.42,collar=6.8,chest=1.98,sweep=5.3),
    'biscuit':dict(RECIPES['feather'],relief=1.18,fillet=1.58,crown_tip=11.42,sweep=4.9,land=2.28,fair=.97,arm=.24,collar=6.6,chest=1.75),
    'haze':dict(RECIPES['cake'],relief=.98,fillet=1.4,land=2.24,fair=.94,ear=1.4,lobe=.8,roll=.22,wisp=.82,spread=.55,arm=.41,chest=2.6,collar=6.7,flare=.74),
})
def mapping(group,x,y,z,drive,c):
    if c.get('method')==3:
        # Globally continuous offset, reaching its plateau behind the
        # silhouette. Preserve the minimum depth of the split at y=0.
        seam=c['seam']
        yy=y*ease((np.abs(y)-seam)/(2.45*seam))
        if group=='body':
            flank=ease((np.abs(x)-8.)/14.)
            dz=ease((z-10.)/10.)*ease((40.-z)/9.)
            heal=(1-ease((z-9.)/13.))*ease((np.abs(x)-14.)/10.)*ease((z-1)/5.)
            dx=c['wing']*flank*dz+.52*heal
            dy=c['shoulder']*ease((yy-2.)/18.)*ease((z-9.)/15.)*ease((np.abs(x)-9.)/11.)
            return x-dx*np.sign(x),yy-dy,z
        a,b,h=core.displacement(x,yy,z,drive)
        fx=np.abs(x-XC)
        _,_,d=core.face_frame(x,yy,z)
        band=ease((z-41.)/16.)*(1.-ease((z-65.)/25.))
        flank=ease((fx-19.)/14.)*ease((18.-d)/12.)
        dx=c['spread']*band*flank*ease((yy+19.)/15.)*ease((52.-fx)/13.)
        dy=c['cheek']*band*flank*ease((yy+30.)/22.)
        return a-np.sign(x-XC)*dx,b-dy,h
    if group=='body':
        flank=ease((np.abs(x)-10.)/14.)
        upper=ease((z-13.)/17.)
        roll=ease((np.abs(x)-8.)/12.)*upper
        # Offset of the arms tapers to zero before the centre of the prop.
        yy=y*ease((np.abs(y)-1.45)/3.25)
        return (x-np.sign(x)*roll*(.6+.72*c['wing']),
                yy-c['shoulder']*flank*upper*ease((yy+4.)/18.),z)
    seam=c['seam']
    yy=y*ease((np.abs(y)-seam)/(2.25*seam))
    fx=np.abs(x-XC)
    band=ease((z-43.)/25.)*(1-ease((z-81.)/19.))
    outer=ease((fx-21.)/15.)
    gate=outer*band
    a,b,h=core.displacement(x,yy,z,drive)
    if c.get('method')==2:
        # Preserve the optical cone. Carry relief towards the outside of
        # the structural rails only at grazing angles, keeping the frontal
        # rim and the very widest part of the ears in place.
        _,_,d=core.face_frame(x,yy,z)
        cheek=ease((z-43.)/16.)*(1.-ease((z-70.)/19.))
        mask=cheek*ease((fx-24.0)/14.)*ease((17.5-d)/12.)
        dx=c['spread']*mask*ease((yy+16.)/13.)*ease((51.-fx)/10.)
        dy=c['cheek']*mask*ease((yy+23.)/21.)
        hair=ease((z-94.)/12.)*ease((18.-fx)/8.)*ease((yy+16.)/15.)
        return a-np.sign(x-XC)*dx,b-dy-c['quiff']*hair,h
    # Along each side, bring the thin low-relief front surface forward of
    # the wall. An eased ramp on Y keeps the back of the cranium in place.
    dy=c['cheek']*gate*ease((yy+24.)/32.)
    dx=c['wing']*gate*ease((yy+20.)/24.)*np.sign(x-XC)
    return a-dx,b-dy,h

def stock(g,x,y,z,c):
    if c.get('method') in (3,4):
        level,info=turn_fit.mold_sdf(g)
        wall=core.base_query(level,info,x,y,z)-1.99
        # Local continuity on the fixed rail. Posts, keys, mold and cuts
        # stay in the original S17 coordinate system and retain full depth.
        if g=='head':
            post=np.abs(x-XC)-38.90
            post=smax(post,np.abs(z-69.)-13.96,3.7)
            post=smax(post,np.abs(y)-4.30,3.0)
            if c.get('chin',0)>=3:
                # A narrow ledge outside the 20.35 mm axis clearance
                # keeps the turn collar full thickness without a chin ridge.
                seat=smax(np.hypot(x-XC,y)-24.6,z-46.,2.)
                support=smin(wall,smin(post,seat,1.0),1.12)
                if c['chin']==3:return support
                rail=turn_fit.previous(g,x,y,z)+2.6+ease((np.abs(y)-2.)/13.)*5.1+4.8*turn_crown.ramp(z)
                return smin(support,rail,1.14)
            if c.get('chin')==1:
                return smin(wall,post,1.2)
            if c.get('chin')==2:
                rail=turn_fit.previous(g,x,y,z)+2.4+ease((np.abs(y)-2.)/12.)*4.4+4.8*turn_crown.ramp(z)
                return smin(wall,smin(rail,post,1.1),1.15)
            rail=turn_fit.previous(g,x,y,z)
            trim=(1.-ease((np.abs(y)-1.85)/10.))*c['stock']
            fade=ease((np.abs(y)-2.)/11.)*7.8
            rail+=ease((z-46.)/10.)*(trim+fade)+4.6*turn_crown.ramp(z)
            # Keep the lower rim continuous until the optical cut.
            return smin(wall,smin(rail,post,1.34),1.3)
        # Locating pins and closures share a short vertical rail.
        post=np.abs(x+.0344)-31.88+.064*(z-7.8)
        post=smax(post,np.abs(z-15.9)-12.05,3.2)
        post=smax(post,np.abs(y)-4.45,2.7)
        # Keep the front skin behind the blind ID pockets. On the flanks,
        # release the extra envelope so the arms, knees and tail can emerge.
        carrier=turn_fit.close_carrier(g,x,y,z)
        outside=1.-(1.-ease((np.abs(x)-15.)/7.))*ease((y-8.)/9.)
        return smin(wall,smin(post,carrier+c['trim']*outside,1.),1.15)
    if g=='head':
        level,info=turn_fit.mold_sdf(g)
        wall=core.base_query(level,info,x,y,z)-2.04
        rail=turn_fit.previous(g,x,y,z)+ease((np.abs(y)-4.8)/11.)*5.70*ease((z-46.)/10.)
        rail+=4.6*turn_crown.ramp(z)
        if c.get('method')==2:
            rail+=ease((np.abs(y)-3.7)/5.)*c['stock']*ease((z-50.)/7.)
            return smin(wall,rail,1.15)
        return smin(wall,rail+ease((np.abs(y)-3.7)/5.)*c['stock'],1.15)
    f=turn_fit.close_carrier(g,x,y,z)
    if not c['trim']:return f
    level,info=turn_fit.mold_sdf(g)
    wall=core.base_query(level,info,x,y,z)-2.00
    clear=ease((np.abs(x)-14.)/6.)*ease((np.abs(y)-4.)/9.)
    return smin(wall,f+clear*c['trim'],.85)

@contextmanager
def recipe(params,job):
    base=core.use_offset
    carry=make_shell.carrier
    build=make_shell.solid
    active=None
    tables={}
    if carry is not turn_fit.previous:raise ValueError('Use an isolated build process.')
    def scoped(group,cache,meta):
        nonlocal active
        active=group
        try:
            if params.get('method')==4:return press.form(group,cache,meta,params)
            return build(group,cache,meta)
        finally:active=None
    def query(field,meta,x,y,z):
        if active is None:raise RuntimeError('missing panel group')
        group=active
        if params.get('method')==4:
            if group not in tables:
                table=press.build_table(group,params,field,meta,meta['screen_drive'],make_shell.carrier)
                tables[group]=table
                np.savez_compressed(job/(group+'-radius.npz'),delta=table[0],h0=table[1])
            coords=press.sample(tables[group],group,x,y,z,meta['screen_drive'],params)
            return core.base_query(field,meta,*coords)
        return core.base_query(field,meta,*mapping(group,x,y,z,meta['screen_drive'],params))
    make_shell.solid=scoped
    make_shell.carrier=lambda g,x,y,z:stock(g,x,y,z,params)
    core.use_offset=query
    try:yield
    finally:
        make_shell.carrier=carry
        make_shell.solid=build
        core.use_offset=base

def experiment(tag):
    params=RECIPES[tag]
    child=BASE/safe_id(tag)
    if not read(BASE/'four/projection-audit.json')['passed']:raise ValueError('原模未通过。')
    turn_fit.link_inputs(BASE,child)
    config=dict(profile=tag,settings=params,logic=digest(Path(__file__)),surface=digest(Path(press.__file__)),aligned=digest(BASE/'four/aligned.npz'),
        placement=digest(BASE/'placement.json'),input_proof=digest(BASE/'input-proof.json'))
    # Keep the initial recipe checksum even if a later experiment adds options.
    cfgfile=child/'recipe.json'
    if cfgfile.exists():
        if read(cfgfile)['settings']!=params:raise ValueError('已有同名试验。')
    else:dump(cfgfile,config)
    partial=child/'four/shell'
    if (partial/'manifest.json').exists() and not (partial/'report.json').exists():
        m=read(partial/'manifest.json')
        if m.get('geometry_validated') or m['inputs']['source']!=digest(child/'four/raw.glb'):
            raise ValueError('请检查历史试验来源。')
        turn_shop.archive(child/'four','interrupted-'+str(len(list((child/'four/experiments').glob('interrupted-*')))))
    with snapshot(WORK),recipe(params,child):
        turn_shop.engineering(child)
    metrics=turn_release.stats(child)
    dump(child/'objective.json',metrics)
    print(tag,metrics,flush=True)
    return child
if __name__=='__main__':
    import traceback
    for tag in sys.argv[1:]:
        try:experiment(tag)
        except Exception:traceback.print_exc();sys.exitcode=1
    sys.exit(getattr(sys,'exitcode',0))
