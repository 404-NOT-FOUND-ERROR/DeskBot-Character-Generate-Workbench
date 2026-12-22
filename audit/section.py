"""A measured cross-section through the failed witness segment and the same datum on its accepted base."""
from rim_probe import *
import json
from html import escape
from shapely.geometry import LineString,box
from shapely.ops import polygonize,unary_union
import shapely
root=ROOT/'release'
ex=np.array([0.,1.,0.])
ez=-u+(u@ex)*ex
ez/=np.linalg.norm(ez)
assert ez[2]>0
normal=np.cross(ex,ez)
def project(p):
    t=(p-mean)@np.stack([ex,ez],axis=1)
    return np.array([274.,205.])+t*[120,-120]
def section(m):
    # Keep all closed loops and decide material by a ray winding test.
    sec=m.section(plane_origin=mean,plane_normal=normal)
    assert sec is not None
    shape=[]
    for loop in sec.discrete:
        a=project(loop)
        if not np.allclose(a[0],a[-1],atol=.002):raise RuntimeError('open contour')
        a[-1]=a[0]
        shape.append(LineString(a))
    polys=[]
    for poly in polygonize(shape):
        rpt=np.array(poly.representative_point().coords[0])
        pt=mean+ex*(rpt[0]-274)/120-ez*(rpt[1]-205)/120
        if m.contains([pt])[0]:polys.append(poly)
    region=unary_union(polys).intersection(box(-1,-1,551,411))
    assert not region.is_empty
    def draw(r):
        return 'M'+' '.join('%.2f,%.2f'%xy for xy in r.coords)+'Z'
    paths=''
    for q in (list(region.geoms) if region.geom_type=='MultiPolygon' else [region]):
        paths+=draw(q.exterior)+''.join(draw(r) for r in q.interiors)
    return paths,len(shape)
def intervals(mesh):
    points,ids,faces=mesh.ray.intersects_location([mean-60*u],[u],multiple_hits=True)
    hit=np.sort((points-mean)@u)
    assert len(hit)%2==0
    return hit.reshape(-1,2)
def svg(m,style):
    trial=style=='added'
    color='#be5646' if trial else '#007971'
    light='#f4d5c7' if trial else '#c7e5d9'
    label='附加浮雕 · 拒绝' if trial else '基础造型 · 入选'
    trace,loops=section(m)
    start,end=project(P)
    left=intervals(m)
    mid=left[(left[:,0]<0)&(left[:,1]>0)]
    if trial:
        assert len(mid)==1 and abs(float(np.diff(mid[0])[0])-.1226)<.001
    else:assert len(mid)==0
    x,y=start
    ax,ay=end
    inner=f'<path d="M{x} {y}L{ax} {ay}" stroke="#68241f" stroke-width="3"/><circle cx="{x}" cy="{y}" r="3.0" fill="#68241f"/><circle cx="{ax}" cy="{ay}" r="3.0" fill="#68241f"/>'
    guide='<path d="M267 196L366 84H467" fill="none" stroke="#833322" stroke-width="1.5"/><text x="365" y="72" fill="#722b20" font-weight="bold">0.123 mm</text>'
    if not trial:
        inner='<circle cx="274" cy="205" r="12" stroke="#8b4832" stroke-width="2" stroke-dasharray="4 3" fill="none"/>'
        guide=''
    s=f'''<svg xmlns="http://www.w3.org/2000/svg" width="550" height="410" viewBox="0 0 550 410" role="img" aria-label="{label}，1 毫米标尺">
    <defs><pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M0 0H30V30" fill="none" stroke="#e0e7e3" stroke-width="1"/></pattern></defs>
    <rect width="550" height="410" fill="#fbfcf9"/><rect width="550" height="410" fill="url(#grid)"/>
    <path d="{trace}" fill-rule="evenodd" stroke="{color}" stroke-width="2.2" fill="{light}"/>
    <g font-family="Microsoft YaHei, sans-serif" font-size="18">{inner}{guide}
    <rect x="18" y="17" width="181" height="38" rx="18" fill="#ffffff" fill-opacity=".95"/>
    <text x="108" y="43" text-anchor="middle" font-size="17" fill="{color}" font-weight="bold">{label}</text>
    <rect x="351" y="350" width="178" height="44" rx="8" fill="#ffffff" fill-opacity=".93"/>
    <path d="M379 370V382M379 376H499M499 370V382" stroke="#264a48" stroke-width="2"/>
    <text x="439" text-anchor="middle" y="370" font-size="16" fill="#264a48">1 mm</text></g></svg>'''
    atomic(root/'images'/('section-'+style+'.svg'),s)
    return dict(profile=style,material_intervals_along_witness_mm=left.round(5),loops=loops,contains_witness_center=bool(len(mid)))
def main():
    p=shell(a);f=shell(b)
    result=dict(origin=mean,normal=normal,axes_xy=[ex,ez],witness=P,witness_length_mm=float(np.linalg.norm(P[1]-P[0])),scale_px_per_mm=120,
            inputs=[read(q/'parts.json')['body_front']['sha256'] for q in [a,b]],results=[svg(p,'plain'),svg(f,'added')])
    dump(ROOT/'audit/section.json',result)
    print(result['results'])
if __name__=='__main__':main()
