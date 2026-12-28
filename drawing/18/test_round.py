"""Exercise real handoffs and fail-safe paths without generating or changing a mesh."""
import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile, zipfile, hashlib
import web_round as w
from studio.common import ROOT, read, digest

class RoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs={}
        for case in ('ember','sprig','dew-wide'):
            folder=w.PAGE/'inputs'/('web18-'+case)
            cls.inputs[case]=folder,read(folder/'handoff.json')['orthos']

    def test_kit(self):
        for case,(folder,records) in self.inputs.items():
            with self.subTest(case=case):
                d,run=w.paths(case)
                data=read(folder/'handoff.json')
                z=folder/'four.zip'
                self.assertTrue(read(folder/'gate.json')['passed'])
                self.assertEqual(digest(folder/'intent.png'),data['excluded_45'])
                self.assertEqual(data['zip_sha256'],digest(z))
                self.assertNotIn(data['excluded_45'],[q['sha256'] for q in records])
                self.assertEqual(len({q['sha256'] for q in records}),4)
                with zipfile.ZipFile(z) as archive:
                    self.assertEqual(archive.namelist(),list(w.LABELS))
                    for rec in records:
                        actual=archive.read(rec['file'])
                        self.assertEqual(hashlib.sha256(actual).hexdigest(),rec['sha256'])
                        self.assertEqual(actual,(folder/rec['file']).read_bytes())
                if (d/'web/handoff.json').exists():
                    self.assertEqual(w.verify_inputs(case)[1],records)
                    self.assertFalse((run/'four/raw.inference.json').exists())

    def test_revision(self):
        orig=read(w.PAGE/'inputs/leaf-before.json')
        nxt=read(self.inputs['dew-wide'][0]/'gate.json')
        self.assertFalse(orig['passed'])
        self.assertTrue(nxt['passed'])
        self.assertEqual(orig['hero_sha256'],nxt['hero_sha256'])
        self.assertNotEqual(orig['source'],nxt['source'])
        self.assertGreater(min(x['margin_mm'] for x in nxt['reserve']['rings'] if x['group']=='body'),2)
        self.assertLess(min(x['margin_mm'] for x in orig['reserve']['rings'] if x['group']=='body'),-4.)
        if w.paths('dew')[0].exists():self.assertRaises(ValueError,w.verify_inputs,'dew')

    def test_reject_renamed_controls_before_import(self):
        case='ember'
        import trimesh
        with tempfile.TemporaryDirectory() as td:
            duplicate=Path(td)/'download.glb'
            duplicate.write_bytes(trimesh.creation.icosphere(subdivisions=3).export(file_type='glb'))
            known={'test':{'sha256':digest(duplicate)}}
            with patch.object(w,'proof',return_value='handoff'),patch.dict(w.BASELINE,controls=known),                    patch.object(w.flow17,'execute',side_effect=AssertionError('No reconstruction or import expected')):
                with self.assertRaisesRegex(ValueError,'历史本地模型'):
                    w.accept(case,duplicate)
                duplicate.write_bytes(b'not a glb')
                self.assertRaises(ValueError,w.accept,case,duplicate)

    def test_import_mandatory(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            with patch.object(w,'proof',return_value='ready'),patch.object(w,'paths',return_value=(d,d)),\
                    patch.object(w.flow17,'execute',side_effect=AssertionError('No fallback inference')):
                self.assertRaises(FileNotFoundError,w.build,'ember')
            with patch.object(w.flow17,'paths',return_value=(d,d,d)),patch.object(w.flow17,'prepare',return_value=d),\
                    patch.object(w.flow17,'model_review',side_effect=AssertionError('No fallback inference')):
                with self.assertRaisesRegex(ValueError,'GLB'):
                    w.flow17.execute('empty',action='model')
                self.assertRaises(ValueError,w.flow17.execute,'empty',external=d/'source.glb',local=True)

if __name__=='__main__':unittest.main(verbosity=2)
