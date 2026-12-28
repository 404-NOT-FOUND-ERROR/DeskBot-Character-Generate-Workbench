"""Additional reversible dressing checks on the delivered, reloaded parts.

Manufacturing clearance is a design allowance. Sample settling, lateral shift
and magnetic closure independently of the original nominal assembly report.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
from studio.common import ROOT,read,dump,digest,signature
from audit_parts import reloaded
from studio.core import guard_solids,mold,reference
from studio.solid import block,manifold
from studio.checks import overlap
from studio.mechanics import insert_meshes

def shifted(items,offset):
    return [m.translate(offset) for m in items]

def distance(items,obj,up=4.):
    return min(q.min_gap(obj,up) for q in items)

def reach(items,obj,direction,until):
    # One-dimensional rigid displacement. The datum must start clear.
    def at(x):return distance(items,obj,np.linalg.norm(direction)+.1) if not x else distance(shifted(items,direction*x),obj,.02)
    if at(until)>.0001:return float(until)
    low,high=0.,until
    for _ in range(11):
        mid=.5*(low+high)
        if at(mid)>.0001:low=mid
        else:high=mid
    return np.floor(low*1000)/1000

def perturbation_bound(group,parts,core_gap):
    """Any translation within a ball plus any axis through a fixed pivot, at rest."""
    center=np.asarray([0.,0.,70. if group=='head' else 20.])
    angle=.1
    offset=.12
    r=max(float(np.linalg.norm(np.asarray(obj.to_mesh64().vert_properties)[:,:3]-center,axis=1).max())
          for obj in parts)
    # A rigid rotation by theta moves every point by at most 2R sin(theta/2).
    # Use the maximum vertex radius because triangle points are convex combinations.
    travel=offset+2*r*np.sin(np.radians(angle)*.5)
    return dict(pivot_mm=center.tolist(),radius_upper_mm=float(np.ceil(r*10000)/10000),
        max_translation_mm=offset,max_tilt_deg=angle,displacement_upper_mm=float(np.ceil(travel*100000)/100000),
        core_clearance_lower_mm=float(np.floor((core_gap-travel)*100000)/100000),
        positive_bound=bool(core_gap>travel))

def check(job):
    s=job/'four/shell'
    info=read(s/'manifest.json')
    report=read(s/'report.json')
    if not info['geometry_validated']:raise ValueError('Finish nominal checks first')
    if not all(digest(s/'stl'/(k+'.stl'))==h for k,h in info['sha256'].items()):
        raise ValueError('STL has changed since the fit check')
    inputs=signature([digest(s/name) for name in ('manifest.json','report.json','sight.json','parts.json')]+
                     [digest(ROOT/'assets'/name) for name in ('body_raw.npz','body_fit.npz','head_raw.npz','body_planes.npz','s17.npz')])
    if (s/'seating.json').is_file():
        old=read(s/'seating.json')
        if old['script']==digest(Path(__file__)) and old['stl']==signature(info['sha256']) and old.get('inputs')==inputs:
            return old
    pair=info['identity']['layout']['points']
    shell={k:manifold(v) for k,v in reloaded(s).items() if k in ['head_front','head_back','body_front','body_back']}
    guards=guard_solids('body')
    # Same dimensions as the extended port path in qualify.py.
    service=block([0,-46.5,5.9],[19.5,67.,8.8])
    # External part of a straight plug and lead, never used as an instruction
    # to drill into or apply force to the USB connector.
    plug=block([0,-43.,5.6],[11.,41.,5.4])
    ref=reference()
    actual=[manifold(ref[k]) for k in ('base','lid')]
    front=shell['body_front'].rotate((0,0,180))
    rear=shell['body_back'].rotate((0,0,180))
    original=mold('body','raw')
    guard=guards['base_io']
    fit=mold('body','fit')
    correct=[shell['body_front'],shell['body_back']]
    reverse=[front,rear]
    def entry(members):
        return dict(body_gap_mm=round(distance(members,original),6),
            base_and_lid_gap_mm=round(min(distance(members,a) for a in actual),6),
            usb_keepout_mm3=round(sum(overlap(p,guard) for p in members),4),
            straight_plug_mm3=round(sum(overlap(p,plug) for p in members),4),
            straight_plug_gap_mm=round(distance(members,plug),4))
    witness=entry(correct)
    reversed_witness=entry(reverse)
    # Support bounds versus the original 0.38 mm cavity, including both sides.
    rotated=original.rotate((0,0,180))
    missing=max(0,(rotated-fit).volume())
    with np.load(ROOT/'assets/body_planes.npz') as planes:
        vertices=np.asarray(rotated.to_mesh64().vert_properties)[:,:3]
        excess=max(float(np.max(block_v@planes['n'].T-planes['h'])) for block_v in np.array_split(vertices,20))
    limits=read(s/'sight.json')
    motion=report['motion']
    base=dict(regular=witness,reversed=reversed_witness,
        reverse_core_outside_cavity_mm3=round(missing,6),self_keying=False,
        reverse_support_excess_mm=round(excess,6),fit_allowance_mm=.38,
        port_check_mm=dict(width=19.5,height=8.8,z=5.9,lo_y=-56.,hi_y=-16.),
        plug_example_mm=dict(width=11.,height=5.4,z=5.6,lo_y=-63.5,hi_y=-22.5),
        instruction='Align the rear U-shaped opening with the base USB before bringing the halves together. Check the actual plug after assembly.')
    ok=witness['usb_keepout_mm3']==witness['straight_plug_mm3']==0 and reversed_witness['usb_keepout_mm3']>0
    poses=[]
    for press in [0.,.12]:
        stage={'inward_per_half_mm':press,'groups':{}}
        for group in ('body','head'):
            inner=mold(group,'raw')
            half=[shell[group+'_'+side].translate((0,sign*press,0)) for side,sign in [('front',-1),('back',1)]]
            items=dict(insert_meshes(group,pair))
            # Bond the rear end only, seated 2.48 mm with 0.04 mm room at
            # the bottom. The pin and its rear half translate together.
            hardware=[m.translate((0,press-.20 if 'key' in k else press*(1 if 'back' in k else -1),0)) for k,m in items.items()]
            hardware_contact=sum(overlap(h,m) for m in half for h in hardware)
            hardware_gap=distance(hardware,inner)
            # A smaller contact distance is conservative for a given axis.
            coregap=distance(half,inner)
            shifts={}
            for k,d in (('left',(1,0,0)),('right',(-1,0,0)),('forward',(0,1,0)),('back',(0,-1,0)),('up',(0,0,1)),('down',(0,0,-1))):
                stop=min(p.bounding_box()[2] for p in half) if group=='body' and k=='down' else 1.
                shifts[k]=round(reach(half,inner,np.asarray(d),stop),4)
            fixed=[]
            for xyz in [(0,0,0),(.20,0,0),(-.20,0,0),(0,.20,0),(0,-.20,0),(0,0,.20),(0,0,-.20)]:
                move=shifted(half+hardware,xyz)
                point=dict(offset_mm=list(xyz),core_gap_mm=round(distance(move,inner),5))
                if group=='body':point.update(port_mm=round(distance(move,service),5))
                fixed.append(point)
                ok=ok and point['core_gap_mm']>0 and point.get('port_mm',1.)>.1
            settled=shifted(half+hardware,(0,0,-shifts['down']))
            record=dict(rear_pin_depth_mm=2.48,exposed_pin_mm=2.32,front_end_clearance_mm=round(2.52-2.32+.24-2*press,4),
                single_axis_motion_sample_mm=shifts,neutral_gap_mm=round(coregap,5),
                hardware_intersection_mm3=round(hardware_contact,7),hardware_core_gap_mm=round(hardware_gap,5),
                fixed=fixed,at_rest_perturbation=perturbation_bound(group,half+hardware,min(hardware_gap,coregap)))
            if group=='body':
                record['remaining_table_gap_mm']=round(min(p.bounding_box()[2] for p in settled),5)
                record['settled_port_gap_mm']=round(distance(settled,service),5)
                ok=ok and record['settled_port_gap_mm']>.1 and record['remaining_table_gap_mm']>=-.0001
            else:
                # Guaranteed lower bound by the triangle inequality on rigid translation.
                mic=limits['passages']
                travel=float(np.hypot(press,shifts['down']))
                record['settled_passage_lower_bounds_mm']={k:round(v['gap_mm']-travel,5) for k,v in mic.items()}
                record['settled_screen_lower_bound_mm']=round(limits['sight']['lateral_margin_lower_mm']-travel,5)
                ok=ok and min(record['settled_passage_lower_bounds_mm'].values())>.1 and record['settled_screen_lower_bound_mm']>0
            ok=ok and hardware_contact<.00001 and hardware_gap>0 and coregap>0
            stage['groups'][group]=record
        down=stage['groups']['head']['single_axis_motion_sample_mm']['down']
        up=stage['groups']['body']['single_axis_motion_sample_mm']['up']
        # Body rise is a lifting test, not a gravity load. Limit the lift test
        # to the largest tested free translation up to 0.38 mm.
        rise=min(up,.38)
        stage['body_lift_test_mm']=rise
        # The screening distance is not a mechanical stop. Report the margin at
        # the farther sampled position as well, separate from the seated check.
        stage['extended_lift_probe']=dict(limit_mm=1.,translation_mm=up,probe_limit_reached=up>=1.,
            body_vs_head_vertical_mm=round(motion['body_shell_vs_head_core_vertical_mm']-up,5),
            shell_vs_shell_vertical_mm=round(motion['shell_to_shell_vertical_mm']-up-down,5))
        stage['head_drop_test_mm']=down
        stage['vertical_bounds_mm']=dict(
            head_vs_base=round(motion['head_shell_vs_body_core_vertical_mm']-down,5),
            body_vs_head=round(motion['body_shell_vs_head_core_vertical_mm']-rise,5),
            shell_vs_shell=round(motion['shell_to_shell_vertical_mm']-rise-down,5))
        stage['passes_one_mm']=min(stage['vertical_bounds_mm'].values())>=1.
        ok=ok and stage['passes_one_mm']
        poses.append(stage)
    result=dict(script=digest(Path(__file__)),inputs=inputs,stl=signature(info['sha256']),nominal_geometry=info['geometry_validated'],
        passed=bool(ok),orientation=base,poses=poses,method='Single-axis translation of rigid panels to within 0.001 mm of the S17 convex keep-out, table, or 1 mm. Constant head-axis yaw preserves vertical separation. Closure translates each panel with its hardware.',
        limits='At-rest rigid motion bound and independent single-axis probes. The 0.38 mm lift case is not a mechanical stop. Support the core when lifting. Check combined settling, cable bend, retention, torque and magnetic readings on hardware.')
    dump(s/'seating.json',result)
    return result
