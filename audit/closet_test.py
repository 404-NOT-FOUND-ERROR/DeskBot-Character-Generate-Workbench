"""Offline registration tests. Only temporary synthetic captures, never the owner's collection."""
from pathlib import Path
import sys,tempfile,copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import closet as c
from studio.common import TEMP,ROOT,read,atomic,dump,digest
def run():
    checks=[]
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as t:
        f=Path(t);rng=np.random.default_rng(418)
        def csv(i,x=0,y=0,idle=1,device='test-s17'):
            data=rng.integers(-1,2,size=(60,3))+[79+x,8+y,27]
            record=c.sense.frame(device,'sim',np.arange(60)*50,data,[idle]*60)
            return atomic(f/(str(i)+'.csv'),c.sense.csv_text(record))
        def blocked(name,fn):
            prev={p.name:digest(p) for p in f.glob('*.json')}
            try:fn()
            except ValueError:pass
            else:raise AssertionError(name)
            assert prev=={p.name:digest(p) for p in f.glob('*.json')},name
            checks.append(name)
        a,b=ROOT/'release/dawn.json',ROOT/'release/rain.json'
        A,B=read(a),read(b)
        assert A==c.load_profile(a) and B==c.load_profile(b)
        data=copy.deepcopy(B)
        data['parts']['body_front']=A['parts']['body_front']
        fake=dump(f/'mixed.json',data)
        rec=c.Records(f)
        base=csv(0)
        q=[csv(i,93+i) for i in range(1,4)]
        v=[csv(i,-111,i) for i in range(4,7)]
        blocked('unpaired files',lambda:c.load_profile(fake))
        blocked('no baseline',lambda:rec.inspect(q[0]))
        rec.calibrate(base,False)
        assert not rec.path.exists()
        rec.calibrate(base,True)
        blocked('baseline overwrite',lambda:rec.calibrate(base,True))
        assert rec.inspect(base)['status']=='empty' and rec.inspect(q[0])['status']=='new'
        blocked('no user confirmation',lambda:rec.remember(a,q[1:],False))
        blocked('duplicate samples',lambda:rec.remember(a,[q[0],q[0]],True))
        blocked('different device',lambda:rec.remember(a,[q[1],csv(99,95,device='other')],True))
        blocked('mixed signals',lambda:rec.remember(a,[q[1],v[1]],True))
        z=rec.remember(a,q[1:],True)
        assert z['role']==A['role'] and z['live']==False
        k=rec.inspect(csv(11,93,idle=0))
        assert k['status']=='moving' and not k['switch']
        blocked('moving',lambda:rec.recall(True))
        assert rec.inspect(csv(12,116))['status']=='ambiguous'
        blocked('ambiguous',lambda:rec.recall(True))
        assert rec.inspect(v[0])['status']=='new'
        stale=c.Records(f)
        y=rec.remember(b,v[1:],True)
        assert y['role']==B['role'] and y['set']!=z['set']
        blocked('second window',lambda:stale.inspect(q[0]))
        reloaded=c.Records(f)
        r=reloaded.inspect(csv(13,96))
        assert r['status']=='known' and not r['switch'] and r['pair_confirmation_required']
        blocked('head not confirmed',lambda:reloaded.recall(False))
        assert read(reloaded.active)==y
        x=reloaded.recall(True)
        assert read(reloaded.active)==x and x['set']==z['set']
        assert x['shared_memory']==y['shared_memory']==z['shared_memory']
        assert len(reloaded.state['collection'])==2
        assert all(label not in rec.path.read_text(encoding='utf8') for label in ('"xyz"','"idle"','"ms"'))
        blocked('stale confirmation',lambda:reloaded.recall(True))
        temp=[z['role']['title'],y['role']['title'],x['role']['title']]
    return dict(physical_test=False,signals='synthetic',temporary_directory_removed=not f.exists(),user_registry_touched=False,
        official_profiles=True,confirmed=temp,shared_key=True,denied_unchanged=checks,successful_restart=True)
if __name__=='__main__':
    result=run()
    dump(ROOT/'audit/closet.json',result)
    print(result)
