from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio.common import read,digest,atomic
from studio import intent_window as win
import produce,workshop

class SingleFrame(unittest.TestCase):
    def test_reject_raw_hardware(self):
        self.assertTrue(win.check(win.FEED)['passed'])
        self.assertFalse(win.check(win.GEOM.parent/'S17-right-front-45.png')['passed'])
        with patch.object(win,'FEED',win.GEOM.parent/'S17-right-front-45.png'):
            with self.assertRaises(ValueError):win.reference()

    def test_art_and_previous_glass(self):
        for row in read(win.HERE/'intent.json')['roles']:
            k=row['key']
            self.assertEqual(win.request(row)['prompt'],read(win.HERE/'inputs'/(k+'.json'))['prompt'])
            self.assertTrue(win.check(win.HERE/'raw'/(k+'r.png'))['passed'])
            self.assertTrue(win.check(win.HERE/'art'/(k+'.png'))['passed'])
            self.assertFalse(win.check(win.GEOM.parent/'raw'/(k+'q.png'))['passed'])

    def test_new_role_and_reimport(self):
        with tempfile.TemporaryDirectory() as tmp:
            folders=tuple(Path(tmp)/n for n in ('demo','run','final'))
            with patch.object(produce,'address',return_value=folders),patch.object(workshop,'address',return_value=folders):
                d=produce.draft('demo','白羽','想去投递梦境。','手上抱一只信封。')
                w=d/'intent/45'
                task=read(w/'request.json')
                self.assertEqual(task['images'],['S17-window-45.png'])
                self.assertEqual(task['reference_sha256'],digest(w/win.FEED.name))
                self.assertFalse(task['dispatch'])
                self.assertIn('白羽',task['prompt'])
                self.assertIn(win.FLAT_RULE,(d/'concept-brief.txt').read_text(encoding='utf8'))
                self.assertIn(win.FLAT_RULE,(d/'views-brief.txt').read_text(encoding='utf8'))
                self.assertIn('oblique',workshop.process_cmd('oblique',d))
                workshop.store_picture(d,'oblique',win.FEED)
                self.assertFalse(win.review_job(d)['passed'])
                workshop.store_picture(d,'oblique',win.HERE/'raw/emberr.png')
                rec=win.review_job(d)
                self.assertTrue(win.current_job(d)['passed'])
                self.assertEqual(digest(w/rec['output']),digest(win.HERE/'art/ember.png'))
                atomic(w/rec['output'],b'broken')
                self.assertIsNone(win.current_job(d))
                workshop.store_picture(d,'oblique',win.GEOM.parent/'raw/emberq.png')
                self.assertIsNone(win.current_job(d))
                failed=win.review_job(d)
                self.assertFalse(failed['passed'])
                self.assertIsNone(failed['output'])
                self.assertFalse((d/'sheet.png').exists())
                self.assertFalse((d/'concept.png').exists())
if __name__=='__main__':unittest.main(verbosity=2)
