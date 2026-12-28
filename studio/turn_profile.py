"""Follow the received relief while preserving the S17 mounting and access cuts."""
from contextlib import contextmanager
from pathlib import Path

import numpy as np

import make_shell
import pipeline_v3 as core
from interface import ease,XC,smax,smin
from studio import turn_fit,turn_press,turn_shop
from studio.common import CONF,read,digest,dump

def envelope(group,x,y,z,p):
    field,meta=turn_fit.mold_sdf(group)
    wall=core.base_query(field,meta,x,y,z)-1.99
    if group=='head':
        rail=smax(np.abs(x-XC)-38.90,np.abs(z-69.)-13.96,3.7)
        rail=smax(rail,np.abs(y)-4.30,3.)
        seat=smax(np.hypot(x-XC,y)-24.6,z-46.,2.)
        return smin(wall,smin(rail,seat,1.),1.12)
    rail=smax(np.abs(x+.0344)-31.88+.064*(z-7.8),np.abs(z-15.9)-12.05,3.2)
    rail=smax(rail,np.abs(y)-4.45,2.7)
    carrier=turn_fit.close_carrier(group,x,y,z)
    outside=1.-(1.-ease((np.abs(x)-15.)/7.))*ease((y-8.)/9.)
    return smin(wall,smin(rail,carrier+p['trim']*outside,1.),1.15)

@contextmanager
def press(target,p):
    old=core.use_offset,make_shell.carrier,make_shell.solid
    if old[1] is not turn_fit.previous:
        raise RuntimeError('请在独立的制壳进程中运行。')
    group=None
    tables={}
    def build(g,cache,meta):
        nonlocal group
        group=g
        try:return turn_press.form(g,cache,meta,p)
        finally:group=None
    def sample(field,meta,x,y,z):
        if group not in ('head','body'):raise RuntimeError('Missing part name')
        if group not in tables:
            table=turn_press.build_table(group,p,field,meta,meta['screen_drive'],make_shell.carrier)
            np.savez_compressed(target/(group+'-radius.npz'),delta=table[0],h0=table[1])
            tables[group]=table
        coords=turn_press.sample(tables[group],group,x,y,z,meta['screen_drive'],p)
        return core.base_query(field,meta,*coords)
    try:
        make_shell.solid=build
        make_shell.carrier=lambda g,x,y,z:envelope(g,x,y,z,p)
        core.use_offset=sample
        yield
    finally:
        core.use_offset,make_shell.carrier,make_shell.solid=old

def adapt(job):
    """Reuse the exact drawings, registration and chosen pair of ID pockets."""
    f=job/'four'
    if not (f/'import.json').is_file() or not read(f/'projection-audit.json')['passed']:
        raise ValueError('先核对导入网格与四张画稿。')
    target=job/'surface'
    turn_fit.link_inputs(job,target)
    config=read(CONF/'profile18.json')
    role=read(job/'role.json')
    p=config['settings']
    # Do not move central props or a forelock on characters that were not
    # designed around them. No landmark, material or app decision is needed.
    if not role.get('center_folds'):
        p.update(collar=0.,chest=0.,arm=0.,shoulder=0.,wing=0.)
    if role.get('upper_check')!='paired-v1':
        p.update(sweep=0.,wisp=0.,spread=0.,cheek=0.)
    record=dict(profile=config['profile'],settings=p,logic=digest(Path(__file__)),
                surface=digest(Path(turn_press.__file__)),aligned=digest(f/'aligned.npz'),
                placement=digest(job/'placement.json'),input_proof=digest(job/'input-proof.json'))
    note=target/'recipe.json'
    if note.exists() and read(note)!=record:raise ValueError('制壳设置与上次运行不符。')
    dump(note,record)
    with press(target,p):turn_shop.engineering(target)
    return target
