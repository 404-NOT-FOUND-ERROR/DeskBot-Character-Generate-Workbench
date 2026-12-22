"""Boundary representation and signed-field helpers. Coordinates are right handed, mm."""
from __future__ import annotations
import math
import numpy as np
import manifold3d as md
import trimesh as tm
from scipy.spatial import HalfspaceIntersection
from skimage.measure import marching_cubes
from .common import *

M=md.Manifold
def manifold(mesh):
    if isinstance(mesh,M):return mesh
    a=md.Mesh64(vert_properties=np.ascontiguousarray(mesh.vertices,dtype='float64'),tri_verts=np.ascontiguousarray(mesh.faces,dtype='uint64'))
    m=M(a)
    if m.status()!=md.Error.NoError or m.is_empty():
        raise ValueError(f'网格不是可布尔的实体 {m.status()}')
    return m
def tri(m):
    if isinstance(m,tm.Trimesh):return m
    if m.status()!=md.Error.NoError or m.is_empty():raise ValueError(f'无效实体 {m.status()}')
    raw=m.to_mesh64()
    return tm.Trimesh(raw.vert_properties[:,:3],raw.tri_verts,process=False)
def save_np(path,m):
    a=tri(m)
    np.savez_compressed(path,v=a.vertices,f=a.faces.astype(np.int32))
def open_np(path):
    with np.load(path) as d:
        return tm.Trimesh(d['v'],d['f'],process=False)
def merge(ms):
    ms=[x for x in ms if x is not None and not x.is_empty()]
    if not ms:return M()
    if len(ms)==1:return ms[0]
    return M.batch_boolean(ms,md.OpType.Add)
def cut(m,tools):
    tools=[x for x in tools if x is not None and not x.is_empty()]
    if not tools:return m
    return M.batch_boolean([m,*tools],md.OpType.Subtract)
def keep_main(m,limit=.001,tag='几何'):
    parts=sorted(m.decompose(),key=lambda p:abs(p.volume()),reverse=True)
    if not parts:raise ValueError(tag+' 为空')
    if len(parts)>1 and sum(abs(p.volume()) for p in parts[1:])>limit:
        raise ValueError(tag+' 有断开的连通体 '+str([round(p.volume(),3) for p in parts[:8]]))
    return parts[0]
def unit(a):
    return np.asarray(a)/np.linalg.norm(a)
def frame(dir):
    z=unit(dir)
    r=[1,0,0] if abs(z[0])<.95 else [0,1,0]
    y=unit(np.cross(z,r));x=np.cross(y,z)
    return np.stack([x,y,z],axis=1)
def rod(center,axis,r,h,r2=None,n=72):
    return M.cylinder(h,r,r if r2 is None else r2,n,True).transform(np.c_[frame(axis),center])
def yrod(x,y,z,r,d,n=64):
    return rod([x,y,z],[0,1,0],r,d,n=n)
def block(c,size):
    return M.cube(tuple(size),True).translate(tuple(c))
def sphere(c,rad,n=64):
    return M.sphere(1,n).scale((rad,rad,rad) if np.isscalar(rad) else rad).translate(c)
def slot_y(center,w,h,depth,r=2):
    x,y,z=center
    r=min(r,w/2,h/2)
    a=np.array([yrod(x+sx*(w/2-r),y,z+sz*(h/2-r),r,depth,n=64) for sx in [-1,1] for sz in [-1,1]],dtype=object)
    return M.hull_points(np.vstack([tri(b).vertices for b in a]))
def bounds_clip(m,x0=-120,x1=120,y0=-120,y1=120,z0=-30,z1=180):
    lo=np.array([x0,y0,z0]); hi=np.array([x1,y1,z1])
    return m ^ block((lo+hi)/2,hi-lo)
def tangent_planes(pts,sub=4):
    # Support value of ALL original vertices along each sampled normal, never just a decimated surface.
    normals=tm.creation.icosphere(subdivisions=sub).vertices.copy()
    normals[np.abs(normals)<1e-12]=0
    v=np.ascontiguousarray(pts,dtype=np.float64)
    H=np.full(len(normals),-np.inf)
    for j in range(0,len(v),4096):
        a=v[j:j+4096]@normals.T
        H=np.maximum(H,np.max(a,axis=0))
    return np.array(normals),H
def planes_solid(n,h,ctr,offset=0):
    pts=HalfspaceIntersection(np.c_[n,-h-offset],np.array(ctr,dtype=float)).intersections
    return M.hull_points(pts)
def smin(a,b,k):
    if k<=0:return np.minimum(a,b)
    t=np.maximum(k-np.abs(a-b),0)
    return np.minimum(a,b)-t*t/(4*k)
def smax(a,b,k):return -smin(-a,-b,k)
def ell(x,y,z,c,size,exp=2,ang=0,plane='xz'):
    x=x-c[0];y=y-c[1];z=z-c[2]
    if ang:
        co=math.cos(math.radians(ang));si=math.sin(math.radians(ang))
        if plane=='xz':x,z=co*x+si*z,-si*x+co*z
        elif plane=='xy':x,y=co*x+si*y,-si*x+co*y
        elif plane=='yz':y,z=co*y+si*z,-si*y+co*z
    a,b,d=size
    if exp==2:return (np.sqrt((x/a)**2+(y/b)**2+(z/d)**2)-1)*min(size)
    return ((np.abs(x/a)**exp+np.abs(y/b)**exp+np.abs(z/d)**exp)**(1/exp)-1)*min(size)
def roundrect(x,y,w,h,r):
    a=np.abs(x)-w/2+r;b=np.abs(y)-h/2+r
    return np.minimum(np.maximum(a,b),0)+np.sqrt(np.maximum(a,0)**2+np.maximum(b,0)**2)-r
def field_mesh(fun,bounds,step=.45,tol=.024,smooth=2):
    """Isosurface via Lewiner. Build small slabs to keep peak memory bounded."""
    lo,hi=np.array(bounds,dtype=float).reshape(2,3)
    u,v,w=[np.arange(a,b+step,step,dtype='f8') for a,b in zip(lo,hi)]
    grid=np.empty((len(u),len(v),len(w)),np.float32)
    for i in range(0,len(w),14):
        grid[:,:,i:i+14]=fun(u[:,None,None],v[None,:,None],w[None,None,i:i+14])
    if not np.isfinite(grid).all():raise ValueError('造型场出现无效数值')
    if min(float(np.min(grid.take([0,-1],axis=i))) for i in range(3))<=0:raise ValueError('造型超出计算范围 '+str(bounds))
    vv,ff,_,_=marching_cubes(grid,0,spacing=(step,)*3,allow_degenerate=False,gradient_direction='ascent')
    obj=tm.Trimesh(np.asarray(vv,dtype=float)+lo,ff,process=False)
    if obj.volume<0:obj.invert()
    if smooth:
        tm.smoothing.filter_taubin(obj,lamb=.49,nu=.5,iterations=smooth*2)
    m=manifold(obj)
    if tol: m=m.simplify(tol)
    return m
def bounds_info(m):
    a=tri(m)
    return dict(faces=len(a.faces),bounds=a.bounds.round(4),size_mm=a.extents.round(3),volume_mm3=round(a.volume,3),watertight=bool(a.is_watertight))
def clean_export(m):
    """Keep facets above float32 collapse threshold when writing binary STL."""
    m=m.set_tolerance(.00003).simplify(.00009)
    if m.status()!=md.Error.NoError:raise ValueError(str(m.status()))
    return m
