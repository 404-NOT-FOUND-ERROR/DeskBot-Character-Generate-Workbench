"""Optional registration of the colour bands against the printed surface's depth.
One translation and one uniform scale per camera/group, no optical flow or vertex movement.
"""
import numpy as np, cv2
from scipy import ndimage as ndi
from alignment import PPM, SIZE, X0, Z0, SEAM

def register(height,valid,ink,head):
    # At an occluding silhouette the jump is not an embossed detail.
    h=height.copy()
    ext=np.isfinite(h)
    _,near=ndi.distance_transform_edt(~ext,return_indices=True)
    h=h[tuple(near)]
    x=(np.arange(SIZE)-X0)/PPM
    z=(Z0-np.arange(SIZE)[:,None])/PPM
    depth_valid=(cv2.distanceTransform(np.uint8(ext),cv2.DIST_L2,5)>1.2*PPM)&(h>3)
    depth_valid&=(z>43) if head else ((z<38)&(z>1.6))
    def edges(m):
        b=ndi.gaussian_filter(m,.57*PPM)
        gx,gy=np.gradient(b)
        u,v,w=(*np.gradient(gx),np.gradient(gy)[1])
        f=np.sqrt(u*u+2*v*v+w*w)
        return np.clip(f*24,0,1)
    power=ndi.gaussian_filter(np.where(depth_valid,edges(h),0),.52*PPM)
    # Tightly surrounded class transitions are more reliable than a highlight
    # or an isolated specular spot. All matching is on the STL after its cuts.
    edge=cv2.morphologyEx(np.uint8(ink),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8))>0
    edge&=ndi.binary_erosion(valid,iterations=2)
    yy,xx=np.nonzero(edge)
    if len(yy)<60:return (0.,0.,1.)
    xx=xx[::3];yy=yy[::3]
    mid=Z0-(78. if head else 22.)*PPM
    refx=X0
    top=(-1000,None)
    for scale in (.93,.965,1.,1.035,1.07):
        xx2=np.rint((xx-refx)*scale+refx).astype(int)
        yy2=np.rint((yy-mid)*scale+mid).astype(int)
        for dy in range(-18,19,2):
            xs=xx2[None,:]+np.arange(-12,13,2)[:,None]
            ys=yy2[None,:]+dy
            weights=power[ys.clip(0,SIZE-1),xs.clip(0,SIZE-1)]
            scores=weights.mean(1)-.00010*(np.arange(-12,13,2)**2+dy*dy)-3*(scale-1)**2
            index=int(np.argmax(scores))
            if scores[index]>top[0]:top=(scores[index],(float(index*2-12),float(dy),float(scale)))
    return top[1]
