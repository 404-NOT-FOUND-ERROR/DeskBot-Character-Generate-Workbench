"""Run a withdrawn Tk window against temporary jobs, without opening web, printer or download dialogs."""
from pathlib import Path
import sys,time,tempfile,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import workshop as W
from web_model import check_file

def test():
    assets=root/'jobs/rain-02'
    window=W.tk.Tk()
    window.withdraw()
    app=W.Workshop(window)
    def run(action):
        app.start(action)
        end=time.monotonic()+120
        while app.proc is not None and time.monotonic()<end:
            window.update()
            time.sleep(.04)
        assert not app.proc, action
        print(action,app.state.cget('text'))
        print(app.log_file.read_text(encoding='utf8')[-255:])
    def enabled(*keys):return all(str(app.buttons[k].cget('state'))=='normal' for k in keys)
    with tempfile.TemporaryDirectory(dir=root/'jobs',prefix='test-ui-') as work:
        d=Path(work)
        W.dump(d/'role.json',W.read(assets/'role.json'))
        W.dump(d/'desktop.json',dict(code=d.name,created='2026-01-01'))
        W.brief(d)
        assert '双联画' in (d/'concept-brief.txt').read_text(encoding='utf8')
        assert '无表情' in (d/'views-brief.txt').read_text(encoding='utf8')
        app.set_form(d)
        for step in ('A','F'):
            W.store_picture(d,'concept',assets/('concept-'+step+'.png'))
            run('intent')
            assert W.read(d/'intent/concept/report.json')['ready_for_views']==(step=='F')
            assert enabled('intent_advice')==(step=='A')
            assert not enabled('external')
        W.store_picture(d,'sheet',assets/'sheet.png')
        run('check')
        assert W.phase(d)=='ready' and enabled('external','send_views','build','review')
        bad=d/'bad.glb'
        bad.write_bytes(bytes(100))
        assert W.process_cmd('build',d,False,bad)[-2:]==['--import-glb',str(bad)]
        try:check_file(bad)
        except ValueError:pass
        else:raise AssertionError('invalid file accepted')
        W.store_picture(d,'concept',assets/'concept-B.png')
        app.refresh()
        assert W.phase(d)=='unchecked' and not enabled('external') and not enabled('build')
        assert {W.digest(path) for path in (d/'previous').glob('concept-*.png')}=={W.digest(assets/('concept-'+s+'.png')) for s in 'AF'}
        app.clear()
    window.destroy()
    W.dump(root/'audit/intent-ui.json',dict(first_advisory=True,approved_drawing=True,precheck=True,import_control=True,bad_glb_rejected=True,old_input_invalidated=True,workshop=W.digest(root/'workshop.py')))
    print('PASS UI')
if __name__=='__main__':test()
