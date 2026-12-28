"""Synthetic callback replay. No device access, logs or registry in the source tree."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio import s17_capture as cap
from studio.common import read,digest
from closet import Records

KIT=ROOT/'drawing/18/evidence/set.json'

def message(kind=1,t=0,x=20,count=60):
    lines=['unrelated body diagnostic','2001-01-01T00:00:00.000Z\tHandle: cmd=03, 00 00']
    for i in range(count):
        payload=struct.pack('>Bhhh',kind,x+(i%3),-938+i%2,56-i%3)
        lines.append(f'2001-01-01T00:{t:02d}:{i//10:02d}.{i%10}00+00:00\tBody Handle: cmd=06, {payload.hex(" ")}')
    return '\n'.join(lines)+'\n'

class CaptureTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)

    def stage(self,n,dt,x):
        path=self.root/(str(n)+'.log')
        path.write_text(message(2,dt,x),encoding='utf8')
        return cap.StationaryLog(path,'mock-s17',True)

    def test_signed_and_time(self):
        for k,name in cap.KINDS.items():
            f=cap.callback(message(k), 'mock-s17',still=True)
            self.assertEqual(f['sensor'],name)
            self.assertEqual(f['ms'],list(range(0,6000,100)))
            self.assertEqual(f['xyz'][0],[20,-938,56])
            self.assertEqual(f['xyz'][1],[21,-937,55])
        self.assertRaises(ValueError,cap.callback,message(),'mock-s17')
        self.assertRaises(ValueError,cap.callback,message(),None,still=True)
        for bad in (message(0),message(3),message(1,count=20),
                    message().replace('+00:00',''), message().replace('cmd=06','cmd=03'),
                    message().replace('0.200+','0.100+'),message().replace('cmd=06,','cmd=06, 01',1),
                    message().replace('06, 01','06, 02',1), message(1,x=32765)):
            self.assertRaises(ValueError,cap.callback,bad,'mock-s17',still=True)

    def test_reject_overlap_and_restore(self):
        r=Records(self.root)
        r.calibrate(self.stage('bare',0,4),True)
        start=digest(r.path)
        r.inspect(self.stage('first',1,107))
        second=self.stage('second',2,108)
        self.assertRaisesRegex(ValueError,'重叠',r.remember,KIT,[second,self.stage('overlap',1,109)],True)
        self.assertEqual(start,digest(r.path))
        result=r.remember(KIT,[second,self.stage('third',3,109)],True)
        default=read(KIT)['id']
        self.assertEqual(result['set'],default)
        reboot=Records(self.root)
        self.assertFalse(reboot.inspect(self.stage('reinstall',4,108))['switch'])
        self.assertEqual(reboot.recall(True)['set'],default)
        for file in (r.path,r.active):
            content=file.read_text(encoding='utf8')
            for private in ['2001-01-01','unrelated body','capture_interval','cmd=06',str(self.root)]:
                self.assertNotIn(private,content)

    def test_cli_requires_idle_confirmation(self):
        db=self.root/'private.json'
        bare=self.stage('bare',0,-34).file
        cmd=[sys.executable,str(ROOT/'wardrobe.py'),'zero',str(bare),'--store',str(db),'--device','desk-01']
        kw=dict(cwd=self.root,env={**os.environ,'PYTHONUTF8':'1'},capture_output=True,timeout=50)
        self.assertNotEqual(subprocess.run(cmd,**kw).returncode,0)
        self.assertFalse(db.exists())
        made=subprocess.run([*cmd,'--confirm-still'],**kw)
        self.assertEqual(made.returncode,0,made.stderr)
        self.assertEqual(json.loads(db.read_text(encoding='utf8'))['sensor']['sensor'],'qmc6309')

if __name__=='__main__':unittest.main(verbosity=2)
