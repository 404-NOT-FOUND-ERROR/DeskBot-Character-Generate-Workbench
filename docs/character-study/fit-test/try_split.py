"""Offline parting-line experiment for an existing head. Never slice, send or replace job files."""
from replay import ROOT, scratch, v, read,dump,cfg,digest,tri,cut,split,mold,cut_tools,save_np,Path,np,sys,tempfile,shutil
from studio.mechanics import manifold,open_np,clean_export,merge,split_finish,block
from studio.checks import clearance,check_set
from studio.printing import write_stl
from interface import validate_core
from audit_parts import wall_stress,analyze,reloaded
def remap(bored,sep):
    # Extend the front side to the back parting plane, decompose there.
    # When the front islands have disjoint XZ projections from the front main body,
    # keep their original roots joined to the back. The remaining front only
    # occupies Y >= sep/2, the unmodified rear only Y <= -sep/2.
    g=sep/2
    front0=split(bored.trim_by_plane((0,1,0),g))
    rear0=bored.trim_by_plane((0,-1,0),g)
    if len(front0)==1:return front0[0],rear0,dict(mode="flat")
    broad=split(bored.trim_by_plane((0,1,0),-g))
    assert len(broad)==len(front0)
    front=broad[0].trim_by_plane((0,1,0),g)
    assert abs(front.volume()-front0[0].volume())<1e-5
    assert abs((front^front0[0]).volume()-front.volume())<1e-5
    # Reunite the original components at y=-g without patch material.
    rear=merge([rear0,*broad[1:]])
    assert len(split(rear))==len(split(front))==1
    def xz(m):return m.rotate((90,0,0)).project()
    # A filled, expanded 2D projection is conservative for all points on a Y stroke.
    proj=xz(front); pads=proj.offset(sep+.01)
    islands=[]
    for cap in broad[1:]:
        q=xz(cap)
        overlap=(pads^q).area()
        assert not overlap>1e-7
        islands.append(dict(projected_mm2=q.area(),inflated_projection_overlap_mm2=overlap,
                          transferred_with_seam_mm3=cap.volume(),bounds_mm=tri(cap).bounds.round(5)))
    extra=rear.volume()-rear0.volume()
    assert abs(extra-sum(p.volume() for p in broad[1:]))<1e-5
    assert abs((rear-bored).volume())<1e-5
    save_np(scratch/'v18-old-rear.npz',rear0)
    for i,m in enumerate(front0):save_np(scratch/f'v18-old-f{i}.npz',m)
    return front,rear,dict(mode="reassign",kept_with_root=islands,volume_outside_original_mm3=(rear-bored).volume(),
                   xz_margin_mm=sep+.01,front_unchanged_mm3=(front-front0[0]).volume(),remaining_seam_mm3=bored.volume()-rear.volume()-front.volume())
def body(src):
    path=src/'drawing/07/v18/test-fit/four'
    data=read(path/'shell/source_field.json')
    assert data['sha256']==digest(path/'aligned.npz')
    field=next(p.parent for p in (src/'.cache/fields').glob('*/field.json') if read(p)==data)
    assert read(scratch/'v18-diagnosis.json')['field_sha256']==digest(field/'field.npy')
    drive=read(path/'optical-fit.json')['drive_mm']
    def query(f,meta,x,y,z):
        return v.use_offset(f,{**meta,'screen_drive':drive},x,y,z)
    v.make_shell.query_grid=query
    try:
        with tempfile.TemporaryDirectory(dir=scratch) as temp:
            local=Path(temp)
            shutil.copyfile(field/'field.npy',local/'field.npy')
            outer,meta=v.make_shell.solid('body',local,data)
    finally:v.make_shell.query_grid=v.base_query
    save_np(scratch/'v18-body.npz',outer)
    return outer
def attempt(src):
    validate_core()
    assert v.protocol()==read(v.LOCK3)['protocol']
    group='head';gap=cfg()['joint_gap_mm']
    points=read(ROOT/'drawing/07/v18/test-fit/four/shell/manifest.json')['identity']['layout']['points']
    assert read(scratch/'v18-diagnosis.json')['outer_sha256']==digest(scratch/'v18-outer.npz')
    m=manifold(open_np(scratch/'v18-outer.npz'))
    b=cut(m-mold(group),cut_tools(group,points))
    front,back,details=remap(b,gap)
    def section(a,rx):
        m=a.rotate((rx,0,0))
        z=m.bounding_box()[2]
        return {str(h):round(m.slice(z+h).area(),4) for h in (.1,.2,.4,1.)}
    details['horizontal_sections_mm2_by_height_mm']={
        'old_flat_rear':section(b.trim_by_plane((0,-1,0),gap/2),-90),
        'new_rear_same_pose':section(back,-90),
        'new_rear_neck_down':section(back,0)}
    print('seam',details,flush=True)
    parts={'head_front':clean_export(front),'head_back':clean_export(back)}
    for k,p in parts.items():save_np(scratch/(k+'.npz'),p)
    print('head join',clearance(*parts.values(),1),flush=True)
    shell=body(src)
    parts.update(split_finish(shell,'body',points))
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        files,actual=write_stl(Path(temp),parts)
        # Recheck cap clearance after the print transform and float32 STL round trip.
        q=actual['head_front'].rotate((90,0,0)).project().offset(gap+.01)
        caps=split(actual['head_back'].trim_by_plane((0,1,0),-gap/2+.001))
        assert len(caps)==2
        overlap=[(c.rotate((90,0,0)).project()^q).area() for c in caps]
        assert max(overlap)<1e-7
        details['reloaded_caps_xz_overlap_mm2']=overlap
        details['reloaded_caps_clearance_mm']=[c.min_gap(actual['head_front'],6) for c in caps]
        print('STL reload passed',flush=True)
        rpt=check_set(actual,'V18 parting study',points)
        print('geometry',rpt['geometry_ok'],rpt['errors'],rpt['motion'],flush=True)
        dump(scratch/'assembly-review.json',dict(parting=details,checks=rpt))
        stl=reloaded(Path(temp))
        sight=analyze(stl['head_front'],stl['head_back'])
        stress={k:wall_stress(a,digest(files[k])) for k,a in stl.items()}
        io=clearance(actual['body_back'],block([0,-46.5,5.9],[19.5,67.,8.8]))
        print('sight',sight['ok'],sight['passages'],io,flush=True)
        print('walls',[(k,u['min_mm']) for k,u in stress.items()],flush=True)
        dump(scratch/'assembly-review.json',dict(parting=details,checks=rpt,extended_base=io,optics=sight,thickness=stress))
        assert rpt['geometry_ok'] and sight['ok'] and io['gap_mm']>.1
        assert min(r['min_mm'] for r in stress.values())>=cfg()['minimum_skin_mm']
        assert not read(scratch/'v18-diagnosis.json')['front_pass'] and read(scratch/'v17-diagnosis.json')['front_pass']
if __name__=='__main__':attempt(Path(sys.argv[1]))
