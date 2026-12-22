"""Replay registration of both real manufacturing passports, using only synthetic signals."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wardrobe import *
def test():
    rng=np.random.default_rng(2148)
    def sample(x=0,y=0,at_rest=True):
        wave=rng.integers(-1,2,size=(60,3))+[78+x,-19+y,22]
        return sense.stream_csv(sense.csv_text(sense.frame('virtual-s17','virtual',np.arange(60)*50,wave,[int(at_rest)]*60)))
    store=begin(sample())
    a=read(ROOT/'release/dawn.json')
    b=read(ROOT/'jobs/rain-01/set.json')
    assert a['id']!=b['id'] and a['role']!=b['role']
    for file,folder in [(a,'runs/dawn-06'),(b,'runs/rain-01-fit')]:
        assert file==passport(ROOT/folder/'four/shell',read(ROOT/folder/'role.json'))
    steps=[]
    def step(label,result):
        steps.append({'step':label,'status':result['status'],'switch':result['switch'],
                      'set_id':result.get('set'),'name':result.get('role',{}).get('title'),
                      'pair_required':result.get('pair_confirmation_required',False),'context':result['shared_memory']})
    for kit,x,y in [(a,96,0),(b,-110,33)]:
        record=probe(store,sample(x,y))
        assert record['status']=='new' and not record['switch']
        step('初次发现',record)
        confirm(store,kit,[sample(x+j,y) for j in range(3)],True)
        record=signal(store,sample(x,y))
        assert record['status']=='known' and not record['switch'] and record['pair_confirmation_required']
        step('等待整套确认',record)
        load=signal(store,sample(x,y),True)
        assert load['switch'] and load['role']==kit['role'] and load['set']==kit['id']
        step('加载确认后的整套',load)
        motion=signal(store,sample(x,y,False),True)
        assert not motion['switch']
        step('运动时不切换',motion)
        store=json.loads(json.dumps(store,ensure_ascii=False))
    prev=signal(store,sample(95),True)
    assert prev['role']==a['role'] and prev['switch'] and prev['set']==a['id']
    step('重启后重新装上最初一套',prev)
    assert len({o['context'] for o in steps})==1 and len(store['collection'])==2
    return {'synthetic_signals':True,'real_manufacturing_profiles':True,'physical_test':False,
            'voice_or_memory_runtime':False,'wrote_to_user_registry':False,'steps':steps,
            'loaded':[o['name'] for o in steps if o['switch']],'shared_context_key':True}
if __name__=='__main__':
    rec=test();dump(ROOT/'audit/recall.json',rec)
    print(rec['loaded'])
