"""Local, device-bound collection. New readings are observations until the user confirms.
The serial transport, hardware calibration and voice/expression runtime belong to the device."""
from studio import magnet as sense
from studio import s17_capture
from studio.common import *
import argparse,copy,tempfile
def passport(kit,role):
    d=Path(kit);m=read(d/'manifest.json')
    assert m['complete_set_only'] and m['geometry_validated'] and m['projection_validated']
    assert m['title']==role['title']
    parts=m['sha256']
    assert len(parts)==8
    for k,v in parts.items():
        assert v==digest(d/'stl'/(k+'.stl'))
    return dict(schema='whole-set-1',id='s17-'+signature(parts)[:16],role=role,parts=parts,core='S17',pair='whole',
        note='这是整套制造身份。现场读数独立登记，不能用几何坐标猜测传感器结果。')
def begin(capture):
    ref=sense.baseline(capture)
    return dict(schema=1,sensor=ref,collection={},shared_memory='companion-'+ref['device'],created_utc=int(time.time()))
def probe(state,capture):
    rec=sense.observe(state['sensor'],capture)
    q=dict(status=rec['status'],reason=rec['reason'],shared_memory=state['shared_memory'],switch=False)
    if rec['status']=='known':
        item=state['collection'][rec['field_id']]
        q.update(set=item['id'],role=item['role'],pair_confirmation_required=True,
                 hint='已识别衣身。请确认头套与衣身配对后加载整套表现。')
    return q
def confirm(state,kit,measurements,confirmed):
    if not confirmed:raise ValueError('需要确认整套与三次复装的实测记录')
    if kit.get('schema')!='whole-set-1' or kit.get('core')!='S17' or kit.get('pair')!='whole':raise ValueError('这份档案没有完整套装信息')
    parts=kit['parts']
    expected={'head_front','head_back','body_front','body_back','pin_26_a','pin_26_b','pin_30_a','pin_30_b'}
    if set(parts)!=expected or kit['id']!='s17-'+signature(parts)[:16]:raise ValueError('整套零件档案不匹配')
    role=kit['role']
    if not isinstance(role,dict) or not role.get('title'):raise ValueError('缺少角色名')
    if len(measurements)<3:raise ValueError('需三次或以上独立复装采样')
    s17_capture.independent_windows(measurements)
    d=copy.deepcopy(state['sensor'])
    obs=[sense.observe(d,c) for c in measurements]
    if any(o['status']!='new' for o in obs):raise ValueError('检测到空机、已有记录、噪声或过近读数，保持原档案')
    if len(set(o['capture'] for o in obs))!=len(obs):raise ValueError('请独立采样，不能重复使用同一段数据')
    centers=[o['delta'] for o in obs]
    median=np.median(centers,axis=0)
    error=np.max(np.linalg.norm(np.array(centers)-median,axis=1))
    if error>.7*d['radius']:raise ValueError('复装差异过大，先检查固定、极性、姿态和环境')
    result={**obs[0],'delta':median.tolist(),'noise':max(o['noise'] for o in obs)}
    fid=sense.learn(d,result,kit['id'])
    d['fields'][fid]['checks']=[o['capture'] for o in obs]
    if not all(sense.observe(d,c).get('field_id')==fid for c in measurements):raise ValueError('复装回验失败')
    state['sensor']=d;state['collection'][fid]=copy.deepcopy(kit)
    return fid
def signal(state,capture,paired=False):
    p=probe(state,capture)
    if p['status']=='known' and paired:
        p['switch']=True;p['pair_confirmation_required']=False
        p['hint']='可恢复整套角色档案。保留共同经历。'
        p['note']=state.get('companion_note','')
    return p

def write_note(state,capture,paired,note):
    """A single, replaceable line that belongs to the device, never the outfit."""
    decision=signal(state,capture,paired)
    if paired is not True or not decision['switch']:
        raise ValueError('请先读取已登记的衣身，并确认头套与之配对。')
    if not isinstance(note,str) or len(note)>100 or any(not c.isprintable() and c!='　' for c in note):
        raise ValueError('请写一行不超过 100 字的留言。')
    text=note.strip()
    if text:state['companion_note']=text
    else:state.pop('companion_note',None)
    return text

def demo():
    # Synthetic unit cases only. Do not create a user database or provide these readings to the device.
    rng=np.random.default_rng(917)
    def f(dx=0,flag=1,dy=0,device='simulator'):
        a=rng.integers(-1,2,size=(60,3))+[80+dx,-14+dy,21]
        return sense.stream_csv(sense.csv_text(sense.frame(device,'virtual',np.arange(60)*50,a,[flag]*60)))
    d=begin(f());r={}
    def capture(name,fn,expect):
        try:v=fn()
        except ValueError:v='rejected'
        assert v==expect,(name,v,expect)
        r[name]=v
    first=passport(ROOT/'runs/dawn-06/four/shell',read(ROOT/'runs/dawn-06/role.json'))
    another=copy.deepcopy(first)
    # Second synthetic identity for a recall test. No geometry or character is produced for it.
    another['parts']={k:signature(['stub',k]) for k in first['parts']}
    another['id']='s17-'+signature(another['parts'])[:16]
    another['role']={'title':'测试占位'}
    capture('empty',lambda:probe(d,f())['status'],'empty')
    capture('motor_motion',lambda:probe(d,f(95,0))['status'],'moving')
    capture('too_near_base',lambda:probe(d,f(20))['status'],'ambiguous')
    capture('new',lambda:probe(d,f(95))['status'],'new')
    capture('no_consent',lambda:confirm(d,first,[f(95) for i in range(3)],False),'rejected')
    capture('duplicates',lambda:confirm(d,first,[f(95)]*3,True),'rejected')
    capture('noisy_reinstall',lambda:confirm(d,first,[f(95),f(98),f(120)],True),'rejected')
    assert len(d['collection'])==0
    confirm(d,first,[f(95+j) for j in range(3)],True)
    capture('ambiguous',lambda:probe(d,f(116))['status'],'ambiguous')
    capture('pair_unknown',lambda:signal(d,f(95))['switch'],False)
    capture('wrong_device',lambda:signal(d,f(95,device='other'))['status'],'rejected')
    capture('saturation',lambda:f(32765),'rejected')
    capture('known',lambda:signal(d,f(95),True)['switch'],True)
    confirm(d,another,[f(-110,dy=j) for j in range(3)],True)
    before=signal(d,f(-110),True)
    # Test a reload across process-equivalent JSON serialization.
    saved=json.loads(json.dumps(d,ensure_ascii=False))
    after=signal(saved,f(96),True)
    assert before['set']!=after['set'] and before['shared_memory']==after['shared_memory']
    assert after['role']==first['role'] and after['switch']
    r.update(restored_after_another=True,shared_context_key=True)
    return dict(synthetic_only=True,hardware_tested=False,wrote_to_user_registry=False,tests=r)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['zero','read','register','demo','note'])
    p.add_argument('--text',help='One shared line. Pass the empty string to clear it.')
    p.add_argument('csv',nargs='*')
    p.add_argument('--store',type=Path,default=STATE/'collection.json')
    p.add_argument('--profile',type=Path,default=ROOT/'release/dawn.json')
    p.add_argument('--confirm-pair',action='store_true')
    p.add_argument('--device',help='Local device alias for time-stamped .log files')
    p.add_argument('--confirm-still',action='store_true',help='Confirm all selected .log segments are stationary')
    a=p.parse_args()
    if a.action=='demo':
        report=demo();dump(ROOT/'audit/identity-test.json',report);print(json.dumps(report,ensure_ascii=False));return
    frames=[s17_capture.load(s17_capture.StationaryLog(Path(p),a.device,a.confirm_still)
            if Path(p).suffix.lower()=='.log' else p) for p in a.csv]
    if a.action=='zero':
        if a.store.exists():raise FileExistsError('已有档案，请另选新标定目录，保留之前的记录')
        if len(frames)!=1:raise ValueError('请提供一份裸机样本')
        d=begin(frames[0]);dump(a.store,d);print('建立空机基准，未登记外壳')
    elif a.action=='note':
        if len(frames)!=1 or a.text is None:raise ValueError('请用 --text 填写一行留言，并提供一份稳定读数。')
        current=read(a.store)
        d=copy.deepcopy(current)
        note=write_note(d,frames[0],a.confirm_pair,a.text)
        if read(a.store)!=current:raise ValueError('收藏刚刚已更新，请重新读取。')
        dump(a.store,d)
        print('这句话已保存在本机。' if note else '这句话已清除。')
    elif a.action=='read':
        if len(frames)!=1:raise ValueError('请提供一份稳定读数')
        print(json.dumps(signal(read(a.store),frames[0],a.confirm_pair),ensure_ascii=False,indent=2))
    else:
        d=read(a.store);fid=confirm(d,read(a.profile),frames,a.confirm_pair)
        dump(a.store,d);print('已在本地登记整套',fid)
if __name__=='__main__':main()
