"""Independent visibility and service checks for both parts of the new head.
Conservative outward half-planes bound each entire triangle in front of the LCD surface.
"""
from studio.mechanics import *
from studio.checks import clearance
E=core()['frame']
A=np.asarray(E['axes'])
CENTER=np.array(E['origin'])+14.0462*A[2]
GLASS_RADIUS=27.58
AZ=(-25,-12.5,0,12.5,25)
EL=(0,10,20,30,40)
def ray(az,el):
    a,b=np.deg2rad([az,el])
    return np.array([np.sin(a)*np.cos(b),np.cos(a)*np.cos(b),np.sin(b)])
def test_rays(mesh):
    # Area sample plus a 0.01 mm inset perimeter. No postprocessing of render pixels.
    plane=np.arange(-27.5,27.51,.50)
    uv=np.stack(np.meshgrid(plane,plane),axis=-1).reshape(-1,2)
    uv=uv[(uv**2).sum(1)<GLASS_RADIUS**2]
    ang=np.linspace(0,np.pi*2,1440,endpoint=False)
    uv=np.vstack([uv,(GLASS_RADIUS-.01)*np.c_[np.cos(ang),np.sin(ang)]])
    pts=CENTER+uv@A[:2]
    blocked=[]
    for el in EL:
        for az in AZ:
            w=ray(az,el)
            occ=mesh.ray.intersects_any(pts,np.tile(w,(len(pts),1)))
            blocked.append(dict(az=az,el=el,blocked=int(occ.sum())))
    return dict(points_per_view=len(uv),tested=len(uv)*len(blocked),views=blocked,blocked=int(sum(t['blocked'] for t in blocked)))
def bound(mesh):
    # Intersect the viewing cone with all exterior triangles.
    # The supporting plane per projected triangle is a lower bound for |r| at every barycentric point.
    local=(mesh.vertices-CENTER)@A.T
    tri=local[mesh.faces]
    tri=tri[tri[:,:,2].max(1)>=-1e-5]
    o=tri[:,:,:2].mean(axis=1);o/=np.maximum(np.linalg.norm(o,axis=1,keepdims=True),1e-9)
    val=np.einsum('ijk,ik->ij',tri[:,:,:2],o)-GLASS_RADIUS
    z=tri[:,:,2]
    # Exact half-space clipping at the glass. Discard only the part of each triangle behind the screen.
    zp=np.roll(z,1,axis=1)
    vp=np.roll(val,1,axis=1)
    cross=(z>0)!=(zp>0)
    intercept=val[cross]+(vp[cross]-val[cross])*z[cross]/(z[cross]-zp[cross])
    down=float(np.min(intercept,initial=1e8))
    pos=z>0
    limit=float(np.min(val[pos]/z[pos])) if down>0 else 0
    opt=max(np.arccos(np.clip(A[2]@ray(az,el),-1,1)) for az in AZ for el in EL)
    slope=np.tan(opt)
    extra=min(down,float(np.min(val[pos]-slope*z[pos])))
    ok=extra>0
    return dict(radius_mm=GLASS_RADIUS,axial_reference_mm=14.0462,triangles=int(len(tri)),
        guaranteed_cone_half_deg=round(float(np.degrees(np.arctan(limit))),3),
        desired_half_deg=round(float(np.degrees(opt)),3),lateral_margin_lower_mm=round(extra,4),
        azimuth_range=[AZ[0],AZ[-1]],elevation_range=[EL[0],EL[-1]],clear=bool(ok))
def detail(front,back):
    a=tm.util.concatenate([front,back])
    u,v,d=face_frame(*a.vertices.T)
    up=(v>25.)&(np.abs(u)<22.)
    band=(v>25.)&(np.abs(u)<4.5)
    xyz=a.vertices
    q=dict(width_mm=round(a.extents[0],3),depth_mm=round(a.extents[1],3),height_mm=round(a.extents[2],3),
        front_extent_mm=round(a.bounds[1,1],3),back_extent_mm=round(float(-a.bounds[0,1]),3),
        peak_above_glass_mm=round(float(d[up].max()-14.0462),3),
        central_brow_mm=round(float(d[band].max()-14.0462),3),max_axis_radius_mm=round(float(np.linalg.norm(xyz[:,:2],axis=1).max()),3))
    # A horizontal section through eye height. Unaffected by different hat/antenna heights.
    seg=tm.intersections.mesh_plane(a,[0,0,1],[0,0,72.76])
    q['depth_at_eye_height_mm']=round(float(np.ptp(seg[:,:,1])),3)
    return q
def aperture_tests(front,back):
    h0,h1=manifold(front),manifold(back)
    guards={'speaker_full':yrod(XC,-52.,71.18,12.,72,192),
        'USB_SD_extended':block([XC,-51.5,47.5],[20.5,73,11])}
    for i,mic in enumerate(E['mic']):
        q=np.array(mic['direction'])
        guards['mic_'+str(i)]=rod(np.array(mic['origin'])+q*32.,q,.92,64.,.92+64.*(.98/40.),128)
    gaps={key:min([clearance(k,obj) for k in (h0,h1)],key=lambda x:x['gap_mm']) for key,obj in guards.items()}
    return gaps
def analyze(front,back):
    a=tm.util.concatenate([front,back]);gaps=aperture_tests(front,back)
    r=dict(profile=detail(front,back),sight=bound(a),rays=test_rays(a),passages=gaps)
    r['ok']=r['sight']['clear'] and r['rays']['blocked']==0 and min(q['gap_mm'] for q in gaps.values())>=.1
    return r
if __name__=='__main__':
    for folder in sys.argv[1:]:
        p=Path(folder)
        r=analyze(open_np(p/'head_front.npz'),open_np(p/'head_back.npz'))
        dump(TEMP/('sight-'+str(p.parent.name)+'-'+p.name+'.json'),r)
        print(folder,r['profile'],r['sight'],r['rays']['blocked'],{k:v['gap_mm'] for k,v in r['passages'].items()},flush=True)

