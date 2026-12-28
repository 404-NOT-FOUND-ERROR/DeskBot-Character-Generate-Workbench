"""Trial checks on the desktop workflows. No model service, hardware or real diary writes."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import numpy as np
import trimesh as tm

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio import magnet,web_geometry
from studio.common import digest,read,dump
from closet import Records

EMBER=ROOT/'drawing/18/evidence/set.json'
SPRIG=ROOT/'drawing/17/media/sprig-b/set.json'

class PrivateWorkspace(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work=Path(folder.name)
        self.rng=np.random.default_rng(2108)

    def csv(self,name,dx,still=1,device='mock'):
        xyz=self.rng.integers(-1,2,(60,3))+[80+dx,-14,21]
        path=self.work/(name+'.csv')
        path.write_text(magnet.csv_text(magnet.frame(device,'virtual',np.arange(60)*50,xyz,[still]*60)),encoding='utf8')
        return path

class CollectionTests(PrivateWorkspace):
    def test_two_complete_sets_and_a_shared_note(self):
        blank=self.csv('start',0)
        a=[self.csv('a'+str(k),110+k) for k in range(3)]
        b=[self.csv('b'+str(k),-131+k) for k in range(3)]
        r=Records(self.work)
        r.calibrate(blank)
        self.assertFalse(r.path.exists())
        r.calibrate(blank,True)
        self.assertEqual(r.inspect(a[0])['status'],'new')
        first=digest(r.path)
        self.assertRaises(ValueError,r.remember,EMBER,a[1:],False)
        self.assertRaises(ValueError,r.remember,EMBER,[a[0],a[0]],True)
        self.assertEqual(first,digest(r.path))
        worn=r.remember(EMBER,a[1:],True)
        self.assertFalse(worn['live'])
        self.assertEqual(worn['set'],read(EMBER)['id'])
        note='请给明早的邮差留一瓣。'
        r.note(note)
        self.assertRaises(ValueError,r.note,'x'*101)
        self.assertRaises(ValueError,r.note,'one\ntwo')
        r.inspect(b[0])
        self.assertRaises(ValueError,r.note,'wrong outfit')
        other=r.remember(SPRIG,b[1:],True)
        self.assertNotEqual(other['role'],worn['role'])
        self.assertEqual(other['shared_memory'],worn['shared_memory'])
        self.assertEqual(r.state['companion_note'],note)
        r=Records(self.work)
        saved=digest(r.active)
        self.assertFalse(r.inspect(self.csv('busy',110,0))['switch'])
        self.assertRaises(ValueError,r.recall,True)
        self.assertFalse(r.inspect(self.csv('a4',111))['switch'])
        self.assertRaises(ValueError,r.recall,False)
        self.assertEqual(saved,digest(r.active))
        self.assertEqual(r.recall(True)['role'],worn['role'])
        self.assertEqual(r.state['companion_note'],note)
        self.assertFalse(r.note('')['note'])
        self.assertNotIn('companion_note',Records(self.work).state)

    def test_real_csv_command_path(self):
        db=self.work/'desk.json'
        def cmd(action,*args,success=True):
            result=subprocess.run([sys.executable,str(ROOT/'wardrobe.py'),action,*map(str,args),'--store',str(db)],
                cwd=self.work,env={**os.environ,'PYTHONUTF8':'1'},capture_output=True,encoding='utf8',timeout=50)
            self.assertEqual(result.returncode==0,success,result.stderr[-450:])
            return result.stdout
        cmd('zero',self.csv('init',0))
        for stem,level,role in (('ember',108,EMBER),('sprig',-120,SPRIG)):
            scans=[self.csv(stem+str(i),level+i) for i in range(3)]
            cmd('register',*scans,'--profile',role,'--confirm-pair')
            if stem=='ember':
                cmd('note',scans[0],'--text','For the first shift','--confirm-pair')
            else:
                self.assertEqual(json.loads(cmd('read',scans[0],'--confirm-pair'))['note'],'For the first shift')
        sample=self.csv('back',109)
        self.assertFalse(json.loads(cmd('read',sample))['switch'])
        active=json.loads(cmd('read',sample,'--confirm-pair'))
        self.assertEqual(active['role'],read(EMBER)['role'])
        self.assertEqual(active['note'],'For the first shift')
        before=digest(db)
        cmd('note',sample,'--text','Unconfirmed',success=False)
        self.assertEqual(digest(db),before)
        cmd('note',sample,'--text','','--confirm-pair')
        self.assertNotIn('companion_note',read(db))

class MeshTests(PrivateWorkspace):
    def split_file(self,missing=False):
        ball=tm.creation.icosphere(subdivisions=3)
        triangles=ball.triangles[:-1] if missing else ball.triangles
        positions=triangles.reshape(-1,3)
        faces=np.arange(len(positions)).reshape(-1,3)
        faces=np.vstack((faces,[0,0,1]))
        src=self.work/'source.glb'
        src.write_bytes(tm.Trimesh(positions,faces,process=False).export(file_type='glb'))
        return src

    def test_raw_texture_boundary_and_revision_protection(self):
        src=self.split_file()
        h=digest(src)
        folder=self.work/'four'
        corrected=web_geometry.receive(folder,src)
        self.assertNotEqual(corrected,src)
        shutil.copyfile(corrected,folder/'raw.glb')
        meta=read(folder/'download.json')['weld']
        self.assertEqual(meta['deleted_zero_area'],1)
        self.assertEqual(meta['after']['open_edges'],0)
        self.assertEqual(meta['coordinate_tolerance'],0)
        web_geometry.validate(folder,h)
        self.assertEqual(h,digest(src))
        self.assertEqual(web_geometry.receive(folder,src),corrected)
        tamper=read(folder/'download.json')
        tamper['weld']['coordinate_tolerance']=.1
        dump(folder/'download.json',tamper)
        self.assertRaises(ValueError,web_geometry.validate,folder,h)
        self.assertRaises(ValueError,web_geometry.receive,folder,self.split_file(missing=True))

    def test_real_holes_do_not_get_patched(self):
        src=self.split_file(missing=True)
        folder=self.work/'four'
        self.assertEqual(web_geometry.receive(folder,src),src.resolve())
        self.assertEqual(read(folder/'download.json')['method'],'inspect_original')
        self.assertFalse((folder/'geometry.glb').exists())
        dump(folder/'raw.inference.json',{})
        self.assertRaises(ValueError,web_geometry.receive,folder,src)

if __name__=='__main__':unittest.main(verbosity=2)
