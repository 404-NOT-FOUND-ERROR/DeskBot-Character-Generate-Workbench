from .design import *
from dataclasses import dataclass

# All holes open at the parting plane for magnet/locator installation.
def fasteners(group):
    if group=='head':
        posts=[(XC+s*35.1,z) for s in [-1,1] for z in [59.0,79.0]]
        keys=[(XC-35.36,68.3,2.6),(XC+35.36,70.6,3.0)]
    else:
        posts=[(-.0344+s*x,z) for s in [-1,1] for x,z in [(27.85,7.8),(26.9,24.0)]]
        keys=[(-27.36,15.35,2.6),(27.36,16.15,3.0)]
    return posts,keys

from .layout import id_position

def cut_tools(group,codes):
    p=cfg();g=p['joint_gap_mm']/2
    h=p['latch']
    posts,keys=fasteners(group)
    items=[]
    for x,z in posts:
        items.append(yrod(x,0,z,h['bore']/2,2*(h['depth']+g)))
        for sign in [-1,1]:
            items.append(rod([x,sign*(g+h['lead']/2-.01),z],[0,sign,0],h['bore']/2+h['lead']+.01,h['lead']+.02,h['bore']/2))
    for x,z,d in keys:
        items.append(yrod(x,0,z,(d+p.get('pin_play',.36))/2,2*(2.52+g)))
        for sign in [-1,1]:
            items.append(rod([x,sign*(g+.09),z],[0,sign,0],(d+p.get('pin_play',.36))/2+.2,.24,(d+p.get('pin_play',.36))/2))
    if group=='head':
        items.extend([yrod(XC,-36,71.18,12.50,43,128),slot_y([XC,-36,43.65],23.6,22.5,44,3.1),rod([XC,0,40.6],Z,20.35,10.8,n=192)])
    else:
        items.append(slot_y([0,-35,4.1],24,15.6,44,3.3))
        # No exterior cut or thumbpiece. Only recessed internal pockets.
        for a in codes:
            x,y,z=id_position(a);p1=p['identity']
            items.append(yrod(x,(y+p1['depth']+10)/2,z,p1['bore']/2,y+p1['depth']-10))
    return items

def bolt_specs(group,codes):
    p=cfg();g=p['joint_gap_mm']/2;h=p['latch']
    posts,keys=fasteners(group)
    return dict(latch_centers=[[x,0,z] for x,z in posts],
            holes=dict(diameter=h['bore'],depth=h['depth'],mouth_chamfer=h['lead']),
            pin_centers=[[x,0,z] for x,z,d in keys],pin_diameters=[d for x,z,d in keys],pin_length=4.8,
            pin_diametral_play=p.get('pin_play',.36),pin_receiver_depth=2.52,
            pockets=[dict(index=i+1,reference_face=id_position(c),bore=p['identity']['bore'],depth=p['identity']['depth']) for i,c in enumerate(codes)] if group=='body' else [])
def insert_meshes(group,codes):
    p=cfg();g=p['joint_gap_mm']/2;h=p['latch']
    posts,keys=fasteners(group)
    for j,(x,z,d) in enumerate(keys):
        yield 'key'+str(j),pin(d).rotate([-90,0,0]).translate((x,-2.40,z))
    for i,(x,z) in enumerate(posts):
        for side,sign in [('front',1),('back',-1)]:
            yield 'mag_'+side+str(i),yrod(x,sign*(g+h['depth']-h['thickness']/2-.04),z,h['diameter']/2,h['thickness'])
    if group=='body':
        for i,c in enumerate(codes):
            x,y,z=id_position(c)
            m=p['identity']
            yield 'id_'+str(i+1),yrod(x,y+m['depth']-.04-m['thickness']/2,z,m['diameter']/2,m['thickness'])
def pin(d):
    # Flat-ended, lead-in on both ends.
    return merge([rod([0,0,.19],Z,d/2-.26,.38,d/2),
        rod([0,0,2.4],Z,d/2,4.08),
        rod([0,0,4.61],Z,d/2,.38,d/2-.26)])
def split_finish(outer,group,codes=(),relief=None):
    gap=cfg()['joint_gap_mm']/2
    inner=mold(group)
    outer=outer-inner
    if relief is not None:outer=outer-relief
    outer=cut(outer,cut_tools(group,codes))
    parts={}
    for name,side in [('front',1),('back',-1)]:
        m=outer.trim_by_plane((0,side,0),gap)
        m=keep_main(m,limit=.09,tag=group+'_'+name)
        parts[group+'_'+name]=clean_export(m)
    return parts
