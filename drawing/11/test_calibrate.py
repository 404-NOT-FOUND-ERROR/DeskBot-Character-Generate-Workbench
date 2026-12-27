"""Offline checks for registered image bytes, routing, archival and stale job rejection."""
from pathlib import Path
import sys, tempfile, unittest
from unittest.mock import patch
import numpy as np
from importlib import import_module
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
import produce, workshop
from studio.common import read, atomic, digest
cal=import_module('drawing.11.calibrate')
v=cal.v
_,samples,extra=v.fixtures()

class Registration(unittest.TestCase):
    def test_batch_records(self):
        dst=HERE/'results'
        queue=read(dst/'queue.json')
        self.assertEqual({p.split('/')[0] for p in queue['views']},{'m07','b2','w01','r01','r02'})
        self.assertEqual(len(queue['redraw']),9)
        files={**samples,**extra}
        for route,paths in queue.items():
            for p in paths:
                with self.subTest(path=p):
                    req=read(dst/p)
                    base=(dst/p).parent
                    key=p.split('/')[0]
                    item=read(dst/key/'report.json')
                    self.assertEqual(req['source_sha256'],digest(files.pop(key)))
                    self.assertEqual(req['source_sha256'],digest(base/'original.png'))
                    self.assertEqual(req['revision'],cal.REV)
                    self.assertTrue(req['local_only'])
                    self.assertEqual(req['route'],route)
                    self.assertFalse(item['physical_verified'])
                    self.assertEqual(req['hashes'],{name:digest(base/name) for name in req['images']})
                    if route=='redraw':
                        self.assertTrue(item['errors'])
                        self.assertNotIn('calibrated',item)
                        self.assertEqual(req['images'],['original.png','S17-front-profile.png'])
                        self.assertEqual(digest(base/'S17-front-profile.png'),digest(v.base))
                        self.assertFalse((base/'calibrated.png').exists())
                    else:
                        self.assertEqual(req['images'],['calibrated.png'])
                        output=base/'calibrated.png'
                        final,err=cal.postcheck(output)
                        self.assertFalse(err)
                        self.assertEqual(final['fixed']['bore'],[1,1])
                        self.assertTrue(np.all(v.image(output)[cal.G0:cal.G1]==255))
                        self.assertEqual(final['sha'],item['after']['sha'])
                        self.assertEqual(final['cap']['outside_px'],0)
                        self.assertTrue(final['cap']['pct']<=cal.L['maximum_glass_overlap_pct'])
                        a,b=item['transform']['layout']
                        for part in ('head','body'):
                            self.assertEqual(a[part]['scale'],b[part]['scale'])
        self.assertFalse(files)
        for name,reason in [('m05','伸出过长'),('w00','玻璃前方'),('m03','麦孔'),('a1','头身缝')]:
            self.assertIn(reason,''.join(read(dst/name/'report.json')['errors']))

    def test_switch_and_output_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            dest=root/'demo',root/'base',root/'final'
            with patch.object(produce,'address',return_value=dest),patch.object(workshop,'address',return_value=dest):
                job=produce.draft('demo','白羽</script><h1>','投递星光')
                guide=job/'S17-front-profile.png'
                self.assertEqual(digest(guide),digest(v.base))
                brief=(job/'concept-brief.txt').read_text(encoding='utf8')
                self.assertIn('一整块空窗',brief)
                self.assertIn('投递星光',brief)
                self.assertNotIn('{{',brief)
                out=job/'intent/concept'
                first=workshop.store_picture(job,'concept',samples['m07'])
                a=produce.calibrate_intent(job)
                self.assertNotIn('</script><h1>',(out/'index.html').read_text(encoding='utf8'))
                self.assertTrue(workshop.current_intent(job)['ready_for_views'])
                self.assertEqual(a['before']['fixed']['bore'],[1,0])
                self.assertEqual(a['after']['fixed']['bore'],[1,1])
                self.assertEqual(a['transform']['layout'][0]['head']['end'],569)
                self.assertEqual(a['transform']['layout'][0]['body']['start'],569)
                self.assertEqual(digest(first),digest(samples['m07']))
                saved=out/a['calibrated']
                self.assertEqual(digest(saved),read(HERE/'results/m07/report.json')['after']['sha'])
                exported=saved.read_bytes()
                atomic(saved,b'changed')
                self.assertIsNone(workshop.current_intent(job))
                atomic(saved,exported)
                self.assertTrue(workshop.current_intent(job))
                workshop.store_picture(job,'concept',extra['a1'])
                self.assertIsNone(workshop.current_intent(job))
                self.assertEqual(read(out/'queue.json'),{'views':[],'redraw':[]})
                b=produce.calibrate_intent(job)
                self.assertFalse(workshop.current_intent(job)['ready_for_views'])
                self.assertEqual(read(out/'queue.json'),{'views':[],'redraw':[b['request']]})
                self.assertNotIn('calibrated',b)
                self.assertEqual(digest(job/'concept.png'),digest(extra['a1']))
                self.assertEqual(digest(job/'previous'/('concept-'+a['sha256']+'.png')),a['sha256'])
                self.assertEqual(digest(saved),a['after']['sha'])
                self.assertFalse(dest[1].exists())

    def test_wrong_layout(self):
        with tempfile.TemporaryDirectory() as d:
            r=cal.report(HERE.parent/'07/plates/original.png',Path(d))
            self.assertFalse(r['ready_for_views'])
            self.assertIn('2:1',r['errors'][0])
            self.assertNotIn('calibrated',r)

if __name__=='__main__':unittest.main(verbosity=2)
