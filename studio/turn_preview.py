"""Render the actual reloaded plate parts with a separate non-printable colour estimate."""
from studio.turn_shop import inspect_result
from studio.common import read, dump, digest, ROOT
from studio.show import scene_record,render
from audit_parts import reloaded,PANEL
import numpy as np

def show(job,views='intent45,side,hero',save=False,res=690,samples=7,method='project'):
    shell=job/'four/shell'
    record=inspect_result(job,'four')
    td=shell/('display' if save and method!='accent' else 'preview-'+method)
    parts={k:v for k,v in reloaded(shell).items() if k in PANEL}
    role=dict(title=record['title'],palette=['#DAD7CF'],layout=record['identity']['layout'])
    spec=scene_record(td,'blank',parts,job.name,'S17',role=role,
            custom_labels={k:np.zeros(len(m.faces),np.int32) for k,m in parts.items()})
    spec['blank_window']=True
    spec['paint_only']=True
    if method in ('ink','accent'):
        from studio.turn_finish import directions
        # Newly rendered sets can recover a raised, saturated central prop.
        # Existing sealed presentations are never regenerated on refresh.
        paint=directions(job,shell,td,recover=True)
    elif method=='project':
        from pigment import projector
        paint=projector(job,shell)
    else:
        from studio.turn_color import painter
        paint=painter(job,shell,td)
    for entry in spec['objects']:
        k=entry['id']
        if k not in parts:continue
        mesh=parts[k]
        pts=np.load(td/entry['npz'])
        assert np.allclose(pts['v'],mesh.vertices,atol=.00001,rtol=0) and np.array_equal(pts['f'],mesh.faces)
        entry['stl_sha256']=record['sha256'][k]
        if method in ('ink','accent'):
            entry['paint']=paint(mesh,k)
            continue
        rgb=paint(mesh,k)
        entry['projection']='objects/'+k+'-surface.npz'
        assert rgb.shape==mesh.vertices.shape
        np.savez_compressed(td/entry['projection'],color=rgb)
    dump(td/'scene.json',spec)
    render(td,views,save,res,samples,'neutral')
    if save:
        check=read(td/'scene_check.json')
        assert check['alignment_ok'] and check['shell_object_match'] and check['no_external_slider']
        assert check['socket_count']==len(role['layout']['points'])
        assert len(check['original_component_alignment'])==18
        assert digest(td/'assembly.blend')==check['assembly_sha256']
    return td
