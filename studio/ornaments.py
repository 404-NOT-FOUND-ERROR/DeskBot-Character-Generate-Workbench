"""Only pins and fit coupons. All decoration is integral to the 4 shell parts."""
from .mechanics import *

def calibration_pieces():
    pieces={}
    # A pair of coupons mimics the actual datum in the body, including the pocket bottoms.
    for i in range(2):
        a=slot_y([0,2.15,0],47,17,4.3,2.5)
        cutters=[]
        for j,offset in enumerate([.15,.25,.35]):
            x=-15+15*j
            cutters.extend([yrod(x,4.3,3.4,2+offset/2,2*2.16),yrod(x+4.1,4.3,-3.05,1.3+(.26+.1*j)/2,2*2.52),yrod(x-3.5,4.3,-3.05,1.5+offset/2,2*1.16)])
            for tick in range(j+1):cutters.append(yrod(x-5.8+tick*1.55,4.3,5.2,.5,.9))
        pieces['coupon_'+str(i+1)]=cut(a,cutters).rotate([90,0,0])
    return pieces

def sample_inserts():
    # Pocket and calibration samples; dowels print upright, with 0.26 mm lead-in.
    return {'pin_26_a':pin(2.6),'pin_26_b':pin(2.6),'pin_30_a':pin(3.0),'pin_30_b':pin(3.0)}
