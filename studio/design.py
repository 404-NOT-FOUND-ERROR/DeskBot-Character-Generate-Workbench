"""Parametric blank and sculpting primitives. All art is clipped by the shared interface."""
from .core import *
from functools import lru_cache
from scipy.ndimage import map_coordinates

XC=.23799
O=np.array([XC,-.243347700,67.95826461])
sn,cs=math.sin(math.radians(20)),math.cos(math.radians(20))
def face_frame(x,y,z):
    x=x-O[0]; y=y-O[1]; z=z-O[2]
    return x,-sn*y+cs*z,cs*y+sn*z
def world_point(x,v,d):
    return np.array([x+O[0],-sn*v+cs*d+O[1],cs*v+sn*d+O[2]])
def opening(x,y,z):
    x,v,d=face_frame(x,y,z)
    r=np.sqrt(x*x+v*v+1e-7)
    # Splay the opening locally along the two diagonal microphone axes.
    da=(np.abs(x)*.5257-v*.8507)/r
    db=(np.abs(x)*.8507+v*.5257)/r
    w=np.exp(-((da/.247)**2))*np.clip(db*3,0,1)
    radius=29.91+1.06*w+(.225+.68*w)*(.5*((d-13.02)+np.sqrt((d-13.02)**2+.16)))
    return np.maximum(r-radius,5.5-d)
def bare_head(x,y,z):
    u,v,d=face_frame(x,y,z)
    r=np.sqrt(u*u+(v/1.006)**2+1e-6)+.0088*np.minimum(v+10,0)**2
    b=((r/40.7)**2.55+(np.abs(d)/31.6)**2.55)**(1/2.55)
    g=(b-1)*34.3
    # Round shoulders, keeping the LCD shallow.
    g=smax(g,d-17.05+.016*(r-31),9.0)
    return g
def bare_body(x,y,z):
    u=np.clip(z,0,40)
    a=32.65-.015*u-.0023*u*u-.021*np.maximum(u-27,0)**2
    b=a-1.45
    return ((np.abs((x+.0344)/a)**2.32+np.abs(y/b)**2.32)**(1/2.32)-1)*b
def input_shape(group,x,y,z):
    return (bare_head if group=='head' else bare_body)(x,y,z)
def limits(group,f,x,y,z):
    if group=='head':
        f=smax(f,41.23-z,3.85)
        f=smax(f,-opening(x,y,z),1.58)
    else:
        f=smax(f,.52-z,2.5)
        f=smax(f,z-39.58,1.05)
    return f

def feature(f,label,shape,k=0,colors=None):
    if colors is not None:
        colors[shape<=f+k*.03]=label
    return smin(f,shape,k)

def recipe(group,design,x,y,z,colors=None):
    f=input_shape(group,x,y,z)
    return f

def bake(group,design='blank',resolution=.48):
    box=[(-54,-44,37),(54,48,139)] if group=='head' else [(-51,-46,-3),(51,49,45)]
    if design=='blank':box=([(-43,-36,39),(44,37,113)] if group=='head' else [(-36,-35,-2),(36,35,42)])
    return field_mesh(lambda x,y,z:limits(group,recipe(group,design,x,y,z),x,y,z),box,resolution,.014)
