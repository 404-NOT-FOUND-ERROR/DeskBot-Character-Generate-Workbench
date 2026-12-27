"""Regression fixtures for S17. Pure measurements, including intentionally broken test arrays."""
import unittest
import numpy as np
from verify import (base, fixtures, read, ROOT, evaluate, angle, aperture,
                    slit, window, image, N, cx, cy, R, probes, bore_fraction)
prev,samples,extra=fixtures()
class TestProjection(unittest.TestCase):
    def test_input(self):
        actual=evaluate(base)
        self.assertTrue(actual["fixed"]["bore"]==[1,1])
        self.assertTrue(all(g["at_target"] and g["rows"]==5 for g in actual["gaps"]))
        self.assertTrue(actual["fixed"]["glass_out_pct"]==0)
        self.assertIsNone(actual["tilt"]) # no visible dark strip in native grayscale profile

    def test_off_center_bridge(self):
        a=np.zeros((N,N),dtype=np.uint8)
        a[589:594,:]=255
        self.assertEqual(slit(a,1)["rows"],5)
        a[589:594,680]=0
        r=slit(a,1)
        self.assertEqual(r["mid"],591.5)
        self.assertEqual(r["rows"],0)
        self.assertEqual(r["overlap_runs"],[(680,681)])

    def test_mic_periphery(self):
        mask=np.ones((N,N),dtype=bool)
        x,y=probes[1].astype(int)
        mask[y,x+2]=False
        trial=aperture(mask,1,[cx,cy])
        self.assertEqual(trial["mic_center"],[True,True])
        self.assertLess(trial["bore"][1],1.)
        self.assertEqual(trial["bore"][0],1.)

    def test_shift(self):
        ref=image(base)[:,:N]
        mask,_,_=window(ref,1,cy)
        shift=np.roll(mask,-16,axis=1)
        self.assertEqual(aperture(shift,1,[cx,cy])["mic_center"],[True,False])
        self.assertEqual(aperture(shift,1,[cx-16,cy])["bore"],[1,1])

    def test_free_side_fit(self):
        y,x=np.mgrid[0:N,0:N]
        for deg in (0,10,20,28):
            strip=abs(x-530-(y-390)*np.tan(np.deg2rad(deg)))<4
            data=np.repeat(np.where(strip,25,255).astype(np.uint8)[:,:,None],3,axis=2)
            self.assertAlmostEqual(angle(data,1)["deg"],deg,delta=.18)

    def test_corpus(self):
        r=read(ROOT/'results.json')
        self.assertEqual(set(r),set(samples)|set(extra)|{'s17'})
        self.assertEqual(len(set(v["sha"] for v in r.values())),len(r))
        for name in samples:
            item=r[name]
            self.assertEqual(prev[name]["upper_overlap_pct"],item["shifted"]["upper_pct"])
            self.assertTrue(np.allclose(prev[name]["mic_dark_fraction_left_right"],item["shifted"]["mic_disc"],atol=.001))
            self.assertEqual(len(set(item['full_gap_at_195_210_225'])),1)
        for k in ['a1','a2']:
            self.assertIsNone(r[k]['shifted'])
        self.assertEqual(r['m07']['fixed']['bore'],[1.,0.])
        self.assertEqual(r['m07']['shifted']['bore'],[1.,1.])
if __name__=='__main__':
    unittest.main(verbosity=2)
