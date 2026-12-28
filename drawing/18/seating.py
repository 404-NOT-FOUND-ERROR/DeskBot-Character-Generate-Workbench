"""Repeat settling tests on one or more archived profiles."""
import sys
from contours import BASE,safe_id
from studio.turn_seating import check

if __name__=='__main__':
    for case in sys.argv[1:]:
        t=check(BASE/safe_id(case))
        print(case,t['passed'],[(r['vertical_bounds_mm'],r['groups']['head']['hardware_intersection_mm3'],
            r['groups']['head']['single_axis_motion_sample_mm']) for r in t['poses']],flush=True)
