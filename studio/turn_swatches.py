"""Optional wrap of simple connected paint regions over a reloaded print.

Infer colour landmarks from the frontal swatches. Only use this when the
actual picture has three consistent pairs (above the window, extending below
the window, and at the floor), an uninterrupted collar and a central raised
accent. Keep the four-direction transfer as fallback. These scalar fields
are used for MATERIAL only. Neither a cut nor a generated triangle is added.
"""
import cv2
import numpy as np
from alignment import PPM,X0,Z0,SEAM
from interface import ease,smin,smax

def components(mask):
    count,_,st,cent=cv2.connectedComponentsWithStats(mask.astype('uint8'))
    blobs=[]
    for (left,top,w,h,area),(x,y) in zip(st[1:],cent[1:]):
        if area<PPM**2*22:continue
        blobs.append(dict(x=round(float((X0-x-.5)/PPM),3),z=round(float((Z0-y-.5)/PPM),3),
            w=float(w/PPM),h=float(h/PPM),mm2=float(area/PPM**2)))
    return blobs

def pair(marks,level,width):
    candidates=[a for a in marks if level[0]<=a['z']<=level[1] and width[0]<=abs(a['x'])<=width[1]]
    a=sorted(candidates,key=lambda r:r['x'])
    if len(a)!=2 or a[0]['x']>=0 or a[1]['x']<=0 or abs(a[0]['z']-a[1]['z'])>4.:return None
    if abs(a[0]['x']+a[1]['x'])>6.:return None
    return {k:round(float(.5*(abs(a[0][k])+abs(a[1][k]))),3) for k in a[0]}

def scheme(bright,accent,depth):
    items=components(bright)
    top=pair(items,(95.,125.),(11.,32.))
    side=pair(items,(48.,77.),(27.,56.))
    low=pair(items,(12.5,25.),(12.,32.))
    bottom=pair(items,(1.,11.),(6.,25.))
    bands=[a for a in items if abs(a['x'])<6. and 28.<a['z']<SEAM and a['w']>32.]
    if not all([top,side,low,bottom,bands]):return None
    if not 6.<low['w']<17. or not 10.<bottom['w']<27. or not 9.<top['w']<24.:return None
    # Measure the real pose of the central raised element and feet on this kit.
    py,px=np.indices(depth.shape)
    X=(X0-px-.5)/PPM
    Z=(Z0-py-.5)/PPM
    def peak(x,z,w,h):
        region=np.isfinite(depth)&(abs(X-x)<w)&(abs(Z-z)<h)
        if region.sum()<50:return None
        ids=region&(depth>=np.percentile(depth[region],88))
        return [round(float(np.median(q[ids])),3) for q in (X,depth,Z)]
    mid=peak(0,SEAM*.59,10.,7.)
    if not mid:return None
    if abs(mid[0])>7 or mid[1]<27. or mid[1]>49.:return None
    if np.nanmedian(depth[accent])<24.:return None
    paws=[];feet=[]
    for sign in [-1,1]:
        paws.append(peak(sign*low['x']+mid[0],low['z'],6.,5.))
        feet.append(peak(sign*bottom['x']+mid[0],bottom['z'],8.,4.))
    if None in paws+feet:return None
    return dict(top=top,side=side,low=low,feet=bottom,band=bands[0],mid=mid,paws=paws,toes=feet)

def blob(u,v,w,rx,ry,rz):
    return (1.-np.sqrt((u/rx)**2+(v/ry)**2+(w/rz)**2))*min(rx,ry,rz)

def fields(points,group,r):
    """Smooth labels in model millimetres. Use the same field across the seam."""
    x,y,z=points.T
    if group=='head':
        top,side=r['top'],r['side']
        # Keep an uninterrupted, open cap above the measured root. The small
        # medial exclusion follows the tapered top of the central tuft.
        xx=abs(x)-top['x']
        height=top['z']-.25*top['h']
        floor=height+.017*xx**2+.019*(y+11.)**2
        inside=abs(x)-(top['x']-.43*top['w'])-.035*(z-height)
        crown=smin(z-floor,inside,2.1)
        # Pale paired cheek or ear patch. Round lobes reach the outer tangent,
        # retaining a clean edge across the physical parting plane.
        arc=abs(x)-side['x']
        u=y-2.2
        za=z-side['z']+.18*u-.14*arc
        tip=blob(arc,u,za,.55*side['w'],.73*side['w'],.46*side['h'])
        return smax(crown,tip,1.2),None
    b,hand,foot,mid=r['band'],r['low'],r['feet'],r['mid']
    # The upper and lower borders of a continuous light band follow the
    # neck all round. Bring only the front portion down into a rounded bib.
    top=min(SEAM-.8,b['z']+.45*b['h'])
    bottom=top-np.clip(.33*b['h'],2.7,4.3)
    front=ease((y-11.)/9.)
    lower=bottom-6.6*front*ease((b['w']*.46-abs(x-mid[0]))/10.)
    cream=np.minimum(z-lower,top-z)
    for (hx,hy,hz),(tx,ty,tz) in zip(r['paws'],r['toes']):
        # Grow from a peak on the physical surface, not the pixel centroid.
        grip=blob(x-hx,y-hy+1.3,z-hz,.56*hand['w'],5.3,.54*hand['h'])
        toe=blob(x-tx,y-ty+2.9,z-tz+1.45,.545*foot['w'],10.,.64*foot['h'])
        cream=np.maximum(cream,np.maximum(grip,toe))
    # Limit the darkest ink to the projecting front, allowing the side lobes
    # of the held object to fall gently away. The paws interrupt its outline.
    flank=np.abs(x-mid[0])
    gate=mid[1]-(10.1-.01*flank**2)
    width=hand['x']-.3*hand['w']
    upper=SEAM-2.2-7.3*ease((flank-5.)/9.)
    belt=smin(width-flank,z-(foot['z']+.57*foot['h']),3.7)
    belt=smin(belt,upper-z,3.4)
    belt=smin(belt,y-gate,2.6)
    belt=smin(belt,15.-16.*ease((cream+1.)/2.)+18.*front*ease((z-24.)/4.),2.)
    # Only the two lowest pairs can interrupt the food, not the collar behind it.
    return cream,belt
