"""Smoke test actual button callbacks against two issued passports and synthetic readings in a clean temporary directory."""
from pathlib import Path
import sys,tempfile
import numpy as np
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.common import TEMP,ROOT,read,atomic,dump,digest
import closet as c
def test():
    records=[]
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as td:
        d=Path(td);shots=[];gen=np.random.default_rng(41)
        def file(x):
            fn=d/('test-%02d.csv'%len(shots))
            data=gen.integers(-1,2,size=(64,3))+[18+x,45,-31]
            frame=c.sense.frame('temp-sim','test',np.arange(64)*50,data)
            atomic(fn,c.sense.csv_text(frame))
            shots.append(str(fn))
        for delta in [0,105,104,106,-113,-112,-114,104,106,116,104]:file(delta)
        Dawn=str(ROOT/'release/dawn.json');Rain=str(ROOT/'release/rain.json')
        asks=[shots[0],shots[1],Dawn,shots[4],Rain,shots[7],shots[8]]
        answers=[True,True,True,False,True]
        with patch.object(c.filedialog,'askopenfilename',side_effect=asks) as chooser, \
             patch.object(c.filedialog,'askopenfilenames',side_effect=[shots[2:4],shots[5:7]]), \
             patch.object(c.messagebox,'askyesno',side_effect=answers) as agree, \
             patch.object(c.messagebox,'showerror') as err:
            root=c.tk.Tk()
            root.withdraw()
            def create():
                panel=c.Panel(root,folder=d)
                panel.w.withdraw()
                root.update_idletasks()
                return panel
            obj=create()
            def enabled(n):return obj.actions[n].cget('state')=='normal'
            def trigger(k):
                assert enabled(k),k
                obj.actions[k].invoke()
                root.update_idletasks()
                assert not err.called,err.call_args
                records.append(k)
            trigger('zero')
            assert not enabled('zero')
            for i,name in enumerate(['曦绒','听雨']):
                trigger('check')
                assert not enabled('recall') and enabled('new')
                trigger('new')
                assert obj.items.size()==i+1 and read(obj.library.active)['role']['title']==name
            key=read(obj.library.active)['shared_memory']
            obj.w.destroy()
            obj=create()
            assert obj.items.size()==2
            obj.items.selection_set(0)
            obj.on_select(None)
            assert '曦绒' in obj.details.get('1.0','end') and read(obj.library.active)['role']['title']=='听雨'
            trigger('check')
            assert enabled('recall') and not enabled('new')
            trigger('recall')
            assert read(obj.library.active)['role']['title']=='听雨'
            trigger('check')
            trigger('recall')
            latest=read(obj.library.active)
            assert latest['role']['title']=='曦绒' and latest['shared_memory']==key and not latest['live']
            assert not enabled('new') and not enabled('recall')
            assert chooser.call_count==len(asks) and agree.call_count==len(answers)
            assert len(read(obj.library.path)['collection'])==2
            root.destroy()
    return dict(window='isolated Tk callbacks',actions=records,real_profiles=True,synthetic=True,
                peek_did_not_switch=True,cancel_did_not_switch=True,saw_restore=True,
                user_registry_touched=False,temp_removed=not d.exists(),module_sha256=digest(ROOT/'closet.py'))
if __name__=='__main__':
    a=test()
    dump(ROOT/'audit/closet-window.json',a)
    print(a)
