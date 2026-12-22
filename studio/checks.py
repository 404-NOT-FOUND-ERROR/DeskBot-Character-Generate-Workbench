"""Independent test gates. Exported float32 STL is loaded again before these run."""
from __future__ import annotations
from .ornaments import *
from .solid import *
import itertools, math
from scipy.spatial import ConvexHull

def thin_wall(a,samples=63000):
    # Use opposing patches. Grazing rays across a rim are not wall-thickness measurements.
    # Additional fixed seeds reduce misses at localized details.
    p,i=tm.sample.sample_surface(a,samples,seed=1707)
    if len(a.faces)>0:
        p=np.vstack((p,a.triangles_center));i=np.r_[i,np.arange(len(a.faces))]
    n=a.face_normals[i]
    hit,ix,j=a.ray.intersects_location(p-n*.003,-n,multiple_hits=False)
    length=np.linalg.norm(p[ix]-hit,axis=1)
    opp=np.einsum('ij,ij->i',n[ix],a.face_normals[j])<-.84
    keep=(length>.003)&opp
    if not keep.any():return {'min_mm':0,'samples':len(p),'opposed':0}
    f=np.where(keep)[0]
    ind=f[np.argmin(length[f])]
    return dict(samples=len(p),opposed=int(len(f)),min_mm=round(length[ind],4),
                p01_mm=round(np.percentile(length[f],1),4),at=p[ix[ind]].round(4),
                other=hit[ind].round(4),method='法向反射方向采样，筛选两面法向点积小于 −0.84 的对应面，含全部面心')

def overlap(a,b):
    l1=np.array(a.bounding_box());l2=np.array(b.bounding_box())
    if np.any(l1[:3]>=l2[3:]) or np.any(l1[3:]<=l2[:3]):return 0.
    return float(abs((a^b).volume()))
def clearance(a,b,upto=6):
    v=overlap(a,b)
    return dict(collision_mm3=round(v,5),gap_mm=round(a.min_gap(b,upto) if v<1e-6 else 0,5),limit_mm=upto)
def swept_yaw(verts,pad=1.0,n=160):
    """Conservative convex cover of every yaw, offset in the radial plane.
    Each supporting line bounds all radii at the given z. A circumscribed
    regular polygon is used instead of an inscribed circular approximation.
    """
    a=np.asarray(verts);rz=np.c_[np.linalg.norm(a[:,:2],axis=1),a[:,2]]
    rz=rz[ConvexHull(rz).vertices]
    z0=rz[:,1].min()-pad
    z1=rz[:,1].max()+pad
    theta=np.linspace(-np.pi/2,0,130)[1:]
    normal=np.c_[np.cos(theta),np.sin(theta)]
    support=(rz@normal.T).max(0)+pad
    z=np.linspace(z0,z1,max(35,math.ceil((z1-z0)/.34)))
    # Tangent envelope at each section. Include plane crossing heights so no inward chords.
    m=-normal[:,1]/normal[:,0];b=support/normal[:,0]
    zc=(b[1:]-b[:-1])/(m[:-1]-m[1:])
    z=np.unique(np.r_[z,zc[(zc>=z0)&(zc<=z1)]])
    r=(z[:,None]*m+b).min(1)
    # Adjacent sampled normals can support the same point. Remove redundant interior collinear points.
    use=np.where(np.r_[True,np.diff((z[:,None]*m+b).argmin(1))!=0,True][:-1])[0]
    ix=np.unique(np.clip(np.r_[use-1,use,len(z)-1],0,len(z)-1))
    t=np.arange(n)*2*np.pi/n
    radius=(r[ix]+.001)/np.cos(np.pi/n)
    pts=np.stack([radius[:,None]*np.cos(t),radius[:,None]*np.sin(t),np.repeat(z[ix,None],n,axis=1)],axis=2)
    return M.hull_points(pts.reshape(-1,3))

def fit_motion(heads,bodies,margin=1.0):
    head=tri(mold('head','raw'))
    def vs(ms):return np.vstack([tri(x).vertices for x in ms])
    vh=vs(heads);vb=vs(bodies)
    env=swept_yaw(np.vstack([head.vertices,vh]),margin)
    hits=[round(overlap(q,env),6) for q in bodies]
    shell_v_body=vh[:,2].min()-tri(mold('body','raw')).bounds[1,2]
    shell_v_head=head.bounds[0,2]-vb[:,2].max()
    shell_v_shell=vh[:,2].min()-vb[:,2].max()
    return dict(axis='Z',degrees=[-180,180],min_requested_mm=margin,
                head_shell_vs_body_core_vertical_mm=round(shell_v_body,4),
                body_shell_vs_head_core_vertical_mm=round(shell_v_head,4),
                shell_to_shell_vertical_mm=round(shell_v_shell,4),
                sweep_intersection_mm3=hits,pass_clearance=(max(hits)<1e-5 and shell_v_body>=margin),
                note='竖直轴整圈连续保守包络。含装好的外壳、定位销及磁体。衣身正面封闭，原外置滑块取下。实机回差和负载另测。')
def seat_wall(group,m,side,codes):
    # Inspect fixed radii around each latch, plus a solid backing annulus.
    posts,keys=fasteners(group)
    cfgp=cfg();n=80;t=np.arange(n)*2*math.pi/n
    gap=cfgp['joint_gap_mm']/2
    body=tri(m)
    samples=[]
    for x,z in posts:
        for yy in [gap+.25,gap+1.2,gap+2.05,gap+2.4]:
            r=cfgp['latch']['bore']/2+1.18
            samples.extend(np.c_[x+r*np.cos(t),np.full(n,side*yy),z+r*np.sin(t)])
        samples.append([x,side*(gap+cfgp['latch']['depth']+1.18),z])
    for x,z,d in keys:
        for yy in [.48,1.5,2.5]:
            r=(d+cfgp.get('pin_play',.36))/2+1.18
            samples.extend(np.c_[x+r*np.cos(t),np.full(n,side*yy),z+r*np.sin(t)])
    if group=='body' and side==1:
        for q in codes:
            x,y,z=id_position(q)
            samples.extend(np.c_[x+1.45*np.cos(t),np.full(n,y+cfgp['identity']['depth']+1.20),z+1.45*np.sin(t)])
    vals=body.contains(samples)
    return dict(total=len(samples),missing=int((~vals).sum()),
        first_miss=np.array(samples)[~vals][:3].round(4),test_wall_mm=1.18)

def travel_sweep_y(solid,sign,span):
    # For convex obstacles, the union during linear motion is the convex hull of both endpoints.
    a=tri(solid)
    return M.hull_points(np.vstack([a.vertices,a.vertices+[0,sign*span,0]]))

def sealed_front(m,points):
    """The STL must contain a continuous skin where the V1 aperture was.
    Also prove a full backing disk and a straight approach from inside each blind bore.
    """
    def line(z,y):return [[x,q,z] for x in (-7.6,7.6) for q in (y,y+1.22)]
    tiers=[line(10.,24.45),line(27.,24.45),line(37.9,21.8)]
    witnesses=[M.hull_points(np.array(a+b)) for a,b in zip(tiers,tiers[1:])]
    missing=[round(max(0.,(q-m).volume()),8) for q in witnesses]
    spec=cfg()['identity']
    rows=[]
    for i,p in enumerate(points):
        x,y,z=id_position(p)
        end=y+spec['depth']
        cap=yrod(x,end+.62,z,spec['bore']/2+.13,1.22,96)
        approach=yrod(x,(end+9.98)/2,z,spec['diameter']/2,end-10.02,96)
        empty=max(0.,(cap-m).volume())
        blocked=overlap(m,approach)
        rows.append(dict(index=i+1,backing_mm=1.22,missing_mm3=round(empty,8),
                    insertion_overlap_mm3=round(blocked,8),reference_face=[x,y,z]))
    ok=sum(missing)<1e-5 and all(q['missing_mm3']+q['insertion_overlap_mm3']<1e-5 for q in rows)
    return dict(continuous=ok,region_x_mm=[-7.6,7.6],region_z_mm=[10.,37.9],test_thickness_y_mm=1.22,
                missing_mm3=missing,pockets=rows,through_slot=False if ok else None,
                note='STL 回读后核对原胸前槽区域的连续实体、盲孔外壁与从内侧装入路径。')

def check_set(parts,role,code,samples=67000):
    p=cfg()
    issues=[];results={};tests={}
    mm=core()
    def gate(ok,text):
        if not ok:issues.append(text)
    by_group={}
    for group in ('body','head'):
        inner=mold(group,'raw')
        featured=guard_solids(group)
        by_group[group]=[]
        inserts=dict(insert_meshes(group,code))
        for side,sgn in [('front',1),('back',-1)]:
            label=group+'_'+side
            m=parts[label];a=tri(m)
            wall=thin_wall(a,samples)
            gate(wall['min_mm']>=p['minimum_skin_mm'],f'{label} 对壁采样 {wall["min_mm"]} mm，低于最小壁厚')
            shape=bounds_info(m)
            gate(a.is_volume and len(m.decompose())==1,label+' 需要单一封闭实体')
            fit=clearance(m,inner,1.5)
            gate(fit['collision_mm3']==0 and fit['gap_mm']>=p['fit_mm']-.003,label+' 内腔间隙不足')
            func={key:clearance(m,g) for key,g in featured.items()}
            for key,r in func.items():gate(r['collision_mm3']==0 and r['gap_mm']>=.10,label+' 遮挡 '+key)
            if group=='body' and side=='front':
                sealed=sealed_front(m,code)
                gate(sealed['continuous'],'衣身正面不连续、磁孔底缺料或嵌入路径受阻')
            seats=seat_wall(group,m,sgn,code)
            gate(seats['missing']==0,label+' 磁座或销孔周边缺料')
            # Sweep the core backwards through the fixed half. This tests the entire approach, not just endpoints.
            approach=travel_sweep_y(inner,-sgn,65)
            path=clearance(m,approach,2)
            gate(path['collision_mm3']==0 and path['gap_mm']>=p['fit_mm']-.003,label+' 装入路径被阻挡')
            by_group[group].append(m)
            r={'shape':shape,'wall':wall,'mold':fit,'functions':func,'seats':seats,'insertion':path}
            results[label]=r
        other=[*inserts.values()]
        cross=clearance(*by_group[group],1)
        gate(cross['gap_mm']>=p['joint_gap_mm']-.001,group+' 对合间隙不足')
        pairs=list(itertools.combinations([*by_group[group],*other],2))
        touch=[round(overlap(x,y),7) for x,y in pairs]
        gate(max(touch)<1e-5,group+' 磁铁或定位销与外壳相交')
        blocked=0
        for k,x in inserts.items():
            sign=-1 if 'back' in k or k.startswith('key') else 1
            blocked+=overlap(x,travel_sweep_y(inner,-sign,65))
            if k.startswith('key'):
                # Pins stay in the rear when the front moves off. The front bore must clear the pin.
                blocked+=overlap(travel_sweep_y(x,-1,8),by_group[group][0])
        gate(blocked<1e-5,group+' 销或磁铁运动干涉')
        by_group[group]+=other
        tests[group]=dict(join=cross,hardware_pairs=len(pairs),max_intersection_mm3=max(touch),
                          insert_intersection_mm3=round(blocked,7),fasteners=bolt_specs(group,code))
    motion=fit_motion(by_group['head'],by_group['body'],p['rotation_min_mm'])
    gate(motion['pass_clearance'],'整圈转动包络干涉')
    return dict(role=role,units='mm',geometry_ok=not issues,errors=issues,parts=results,motion=motion,
            joins=tests,front=sealed,physical_status='待试装',release_status='试制' if not issues else '禁止出件',
            limitations=['穿壳时取下原外置磁吸滑块，内核双磁铁保留。磁场识别需实测','原转台已有接触需核对，未验证电机、线束、配重和转动范围',
                         '壁厚为对面法向采样，未覆盖全部锐边、弹性和支撑清理难度','声学、温升和打印机尺寸误差需实物验证'])
