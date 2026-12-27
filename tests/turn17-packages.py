"""Check all eight released sets and exercise registration with synthetic readings only."""
import io,sys,json,hashlib,zipfile,unittest,os
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
REVIEW=Path(os.environ.get('DESKBOT_REVIEW_ROOT',ROOT)).resolve()
sys.path.insert(0,str(ROOT))
import wardrobe as w
from studio.common import digest,read

def sha(data):return hashlib.sha256(data).hexdigest()

def gallery(with_variant=False):
    d=REVIEW/'drawing/17'
    records=json.loads((d/'data.js').read_text(encoding='utf8').split('=',1)[1].strip().rstrip(';'))
    for r in records['roles']+([records['crest']] if with_variant else []):
        yield r,(d/r['files']['kit']).resolve()

class Kits(unittest.TestCase):
    def test_archives(self):
        unique_sets=set()
        positions=set()
        for r,file in gallery(True):
            with self.subTest(role=r['id']):
                summary=read(file.parent/'result.json')
                self.assertTrue(summary['passed'] and summary['rendered'])
                self.assertFalse(any(summary[k] for k in ['physical_verified','magnet_measured','approved_for_production','head_motor_verified']))
                self.assertEqual(file.name,summary['package']['file'])
                self.assertEqual(digest(file),summary['package']['sha256'])
                self.assertEqual(digest(file),r['files']['sha'])
                with zipfile.ZipFile(file) as z:
                    names=z.namelist()
                    self.assertEqual(len(names),len(set(names)))
                    self.assertFalse(any('..' in Path(x).parts or Path(x).is_absolute() for x in names))
                    self.assertEqual(len(names)-1,summary['package']['files'])  # digest list excludes itself
                    lines=z.read('SHA256SUMS.txt').decode('utf8').splitlines()
                    sums={name:h for h,name in (s.split('  ',1) for s in lines)}
                    self.assertEqual(set(sums),set(names)-{'SHA256SUMS.txt'})
                    for name,h in sums.items():self.assertEqual(sha(z.read(name)),h,name)
                    load=lambda k:json.loads(z.read(k))
                    kit=load('set.json')
                    unique_sets.add(kit['id'])
                    self.assertEqual(kit,read(file.parent/'set.json'))
                    self.assertEqual(kit['parts'],summary['parts'])
                    self.assertEqual(kit['role']['title'],r['title'])
                    self.assertEqual(kit['parts'],{Path(m).stem:h for m,h in sums.items() if m.endswith('.stl')})
                    self.assertEqual(len(kit['parts']),8)
                    self.assertEqual(sums['assembly.blend'],digest((REVIEW/'drawing/17'/r['files']['blend']).resolve()))
                    a=load('review/assembly/manifest.json')
                    self.assertTrue(a['geometry_validated'] and a['projection_validated'])
                    self.assertFalse(a['physical_verified'] or a['automatic_printing'])
                    self.assertEqual(a['sha256'],kit['parts'])
                    self.assertFalse(a['identity']['measured'] or a['identity']['registered'])
                    if r['id']=='ember-crest':
                        reference=read(REVIEW/'jobs/ember-fold/result.json')
                        control=load('review/controlled-replay.json')
                        self.assertFalse(control['independent_character'])
                        self.assertEqual(control['reference_zip'],reference['package']['sha256'])
                        self.assertEqual(control['variants'],summary['selection'])
                        self.assertEqual(control['source_glb'],load('review/raw/import.json')['sha256'])
                        self.assertTrue(all(control['variants']['upper_check']['tests'].values()))
                        self.assertEqual({k for k in kit['parts'] if kit['parts'][k]!=reference['parts'][k]},
                                         {'head_front','head_back'})
                    sites=a['identity']['layout']
                    self.assertEqual(sites['side'],'body_front')
                    self.assertEqual(len(sites['points']),2)
                    positions.add(tuple(sorted(map(tuple,sites['points']))))
                    self.assertTrue(load('review/assembly/report.json')['geometry_ok'])
                    for k in ['raw','assembly']:
                        self.assertTrue(load('review/'+k+'/projection-audit.json')['passed'])
                    selection=load('review/selection.json')
                    self.assertTrue(selection['variants'][selection['selected']]['passed'])
                    audit=load('review/plate-audit.json')
                    self.assertEqual(len(audit),3)
                    self.assertEqual({m for m in names if m.endswith('.3mf')},
                        {'plates/'+n for n in audit}|{'trial/00-calibration.3mf'})
                    self.assertEqual({Path(t).stem for e in audit.values() for t in e['objects']},set(kit['parts']))
                    for p in [n for n in names if n.endswith('.3mf')]:
                        with zipfile.ZipFile(io.BytesIO(z.read(p))) as plate:
                            self.assertIsNone(plate.testzip())
                            self.assertFalse(any(n.lower().endswith('.gcode') for n in plate.namelist()))
                            s=json.loads(plate.read('Metadata/project_settings.config'))
                            for k,v in dict(printer_model='Bambu Lab A1 mini',nozzle_diameter=['0.4'],layer_height='0.12',
                                filament_settings_id=['Bambu PLA Matte @BBL A1M'],wall_loops='3',sparse_infill_density='12%').items():
                                self.assertEqual(s[k],v)
                            if p.startswith('plates/'):
                                tested=audit[Path(p).name]
                                self.assertGreater(tested['layers'],0)
                                self.assertEqual(sums[p],tested['archive_sha256'])
                                for m,h in tested['xml'].items():self.assertEqual(sha(plate.read(m)),h)
        self.assertEqual(len(unique_sets),9)
        self.assertEqual(len(positions),8)
    def test_synthetic_wardrobe(self):
        # These deliberately well-separated numbers are fixtures, never predictions from magnet coordinates.
        rng=np.random.default_rng(1717)
        def capture(dx=0,flag=1):
            v=rng.integers(-1,2,size=(60,3))+[80+dx,-14,21]
            s=w.sense.frame('simulator','virtual',np.arange(60)*50,v,[flag]*60)
            return w.sense.stream_csv(w.sense.csv_text(s))
        state=w.begin(capture())
        memory=state['shared_memory']
        kits=[read(file.parent/'set.json') for r,file in gallery()]
        self.assertEqual(len(kits),8)
        mock={95*(i+1):t for i,t in enumerate(kits)}
        for x,t in mock.items():
            self.assertEqual(w.probe(state,capture(x))['status'],'new')
            measurements=[capture(x) for i in range(3)]
            with self.assertRaises(ValueError):w.confirm(state,t,measurements,False)
            with self.assertRaises(ValueError):w.confirm(state,t,[measurements[0]]*3,True)
            w.confirm(state,t,measurements,True)
        self.assertEqual(len(state['collection']),8)
        for x,t in reversed(list(mock.items())):
            with self.assertRaises(ValueError):w.confirm(state,t,[capture(x) for i in range(3)],True)
            self.assertFalse(w.signal(state,capture(x),False)['switch'])
            result=w.signal(state,capture(x),True)
            self.assertTrue(result['switch'])
            self.assertEqual((result['set'],result['role'],result['shared_memory']),(t['id'],t['role'],memory))
            self.assertFalse(w.signal(state,capture(x,0),True)['switch'])
            self.assertEqual(w.signal(state,capture(),True)['status'],'empty')
        self.assertFalse(w.signal(state,capture(2000),True)['switch'])

if __name__=='__main__':unittest.main(verbosity=2)
