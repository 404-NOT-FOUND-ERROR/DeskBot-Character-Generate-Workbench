"""Exercise the released desktop entry point in an isolated directory, without starting inference."""
from pathlib import Path
import json,os,subprocess as sp,sys,tempfile
from zipfile import ZipFile
root=Path(__file__).resolve().parents[1]
if len(sys.argv)==1:
    with tempfile.TemporaryDirectory(dir=root/'.cache/tmp') as t:
        dst=Path(t)
        with ZipFile(root/'release/S17-WishLab-source.zip') as z:z.extractall(dst)
        if '--live' in sys.argv:raise RuntimeError()
        env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',PYTHONPATH='',TEMP=t,TMP=t)
        cp=sp.run([sys.executable,'-u',__file__,'staged'],cwd=t,env=env,capture_output=True,timeout=120)
        print(cp.stdout.decode('utf8')[-500:],cp.stderr.decode('utf8')[-600:])
        if cp.returncode:sys.exit(cp.returncode)
        (root/'audit/desktop.json').write_bytes((dst/'desktop.json').read_bytes())
else:
    sys.path.insert(0,str(Path.cwd()))
    import workshop as W
    assert W.ROOT.parent.parent==root/'.cache'
    assert not W.job_dirs()
    w=W.tk.Tk();w.withdraw()
    ui=W.Workshop(w)
    errors=[]
    def callback(t,e,trace):
        errors.append(str(e))
    w.report_callback_exception=callback
    def disabled(k):return ui.buttons[k].cget('state')=='disabled'
    assert not disabled('closet')
    ui.buttons['closet'].invoke()
    closet=ui.collection
    closet.w.withdraw()
    assert closet.actions['zero'].cget('state')=='normal'
    assert all(closet.actions[k].cget('state')=='disabled' for k in ('check','new','recall'))
    assert not closet.library.path.exists()
    closet.w.destroy()
    def wait():
        until=W.time.time()+75
        while ui.proc and W.time.time()<until:
            w.update()
            W.time.sleep(.04)
        assert not ui.proc and not errors,errors
    assert not ui.job and disabled('build')
    ui.inputs['title'].insert('1.0','雨灯 & 青团')
    ui.inputs['wish'].insert('1.0','想替每一场雨点一盏灯。')
    ui.inputs['voice'].insert('1.0','轻柔')
    ui.create();d=ui.job
    assert d and W.phase(d)=='draft' and W.job_dirs()==[d]
    assert '雨灯 & 青团' in (d/'concept-brief.txt').read_text(encoding='utf8')
    assert not disabled('sheet') and disabled('build')
    sample=W.ROOT/'jobs/example'
    W.store_picture(d,'concept',sample/'concept.png')
    W.store_picture(d,'sheet',sample/'S17-hero.png')
    ui.start('check');wait()
    assert W.phase(d)=='revise' and disabled('build')
    assert not any((W.ROOT/'runs').glob(d.name+'*'))
    W.store_picture(d,'sheet',sample/'sheet.png')
    assert (d/'previous'/('sheet-'+W.digest(sample/'S17-hero.png')+'.png')).exists()
    assert W.phase(d)=='unchecked'
    ui.start('check');wait()
    assert W.phase(d)=='ready' and not disabled('build') and not disabled('review')
    assert (d/'precheck/index.html').is_file()
    cmd=W.process_cmd('build',d)
    assert cmd[3:]==['build',d.name] and '--no-render' in W.process_cmd('build',d,False)
    assert '--reuse-raw' not in cmd
    ui.fork();assert not ui.job and ui.data()['title']=='雨灯 & 青团' and disabled('build')
    ui.pick(0);assert ui.job==d and not disabled('build')
    W.dump(d/'started.json',{'job':d.name})
    try:W.store_picture(d,'sheet',sample/'S17-hero.png')
    except ValueError:pass
    else:raise AssertionError('started job was mutable')
    ui.refresh();assert disabled('sheet') and not disabled('build')
    W.dump(d/'result.json',{'job':d.name})
    ui.refresh();assert disabled('build') and disabled('sheet')
    assert not errors
    W.dump(W.ROOT/'desktop.json',dict(workshop_py=W.digest(W.ROOT/'workshop.py'),entry_cmd=W.digest(W.ROOT/'启动愿望工坊.cmd'),fresh_job=True,invalid_stopped=True,previous_saved=True,real_check=True,build_command_uses_new_inputs=True,render_option=True,locked_on_start=True,locked_after_build=True,clone_wish=True,no_inference_in_window_test=True,window='tkinter.withdraw'))
    item=W.read(W.ROOT/'desktop.json')
    item.update(closet_py=W.digest(W.ROOT/'closet.py'),empty_registry_check=True)
    W.dump(W.ROOT/'desktop.json',item)
    w.destroy();print('PASS desktop')
