"""S17 desktop launcher. All actions are local, explicit, whole-job operations.
Art and optional GLB files are supplied by the user. No upload or external shell."""
from studio.common import *
import datetime as dt
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import secrets
import re
from PIL import Image
from produce import address,draft,brief,FEED,intent_brief
from studio import intent_window,turn_jobs

DARK='#173f3e'; BG='#f5f1e8'; MUTE='#476966'; CREAM='#fffefa'; OCHRE='#efac56'
CAPS={'title':'角色名','wish':'今天的愿望','story':'从哪段经历而来','voice':'音色','phrase':'口癖','expression':'屏幕表情'}
def latest_paper():
    for code in ('rain-09','rain-08'):
        job=ROOT/'jobs'/code
        if all((job/name).is_file() for name in ('index.html','workbench.html','result.json')):
            return job/'workbench.html',job/'index.html'
    return ROOT/'jobs/rain-08/workbench.html',ROOT/'jobs/rain-02/index.html'
PAPER_TEMPLATE,CASE_PAGE=latest_paper()
def paper_page(values):
    # Only the visual brief enters a local, transient copy. Do not include expression or voice.
    text=' '.join(values.get(k,'').strip() for k in ('title','wish','story')).strip()
    if not text:return PAPER_TEMPLATE
    marker='/*PREFILL*/null'
    page=PAPER_TEMPLATE.read_text(encoding='utf8')
    if page.count(marker)!=1:raise ValueError('请使用匹配的二维工坊模板。')
    value=json.dumps(text,ensure_ascii=True).replace('<','\\u003c').replace('>','\\u003e')
    return atomic(TEMP/'paper-preview'/'latest.html',page.replace(marker,value))
def create_job(values,rounded=False,folds=False):
    values={k:values.get(k,'').strip() for k in CAPS}
    if not values['title'] or not values['wish']:raise ValueError('请填入角色名和愿望。')
    code='wish-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)
    d=draft(code,values['title'],values['wish'],values['story'],rounded=rounded,folds=folds)
    dump(d/'role.json',{**read(d/'role.json'),**values})
    brief(d)
    dump(d/'desktop.json',{'code':code,'created':dt.datetime.now().isoformat(timespec='seconds')})
    return d

def revise_job(d):
    from studio.turn_revision import create
    code='wish-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)
    new=create(d,code)
    dump(new/'desktop.json',dict(code=code,created=dt.datetime.now().isoformat(timespec='seconds'),parent=d.name))
    return new

def locked(d):
    return any((d/p).is_file() for p in ('started.json','result.json')) or address(d.name)[1].exists()

def store_picture(d,kind,source):
    if kind not in ('oblique','concept','sheet'):raise ValueError('无法识别图片类型。')
    if locked(d):raise ValueError('这个编号已开始生成。需要改图时，请复制愿望另开一套。')
    if turn_jobs.enabled(d) and kind=='sheet':turn_jobs.handoff(d)
    origin=Path(source)
    if origin.stat().st_size>64*1024*1024:raise ValueError('请使用 64 MB 以内的原始 PNG。')
    with Image.open(origin) as art:
        if art.format!='PNG' or getattr(art,'n_frames',1)!=1:raise ValueError('请使用单张静态 PNG。')
        if kind=='oblique' and (art.width!=art.height or not 640<=art.width<=2304):
            raise ValueError('请选择方形 45° 意向图，边长 640 至 2304 像素。')
        if art.width*art.height>36_000_000:raise ValueError('图片超过 3600 万像素，请导入常规尺寸原图。')
        art.verify()
    target=d/(kind+'.png')
    if target.exists() and digest(target)==digest(origin):return target
    if target.exists():
        keep=d/'previous'/(kind+'-'+digest(target)+'.png')
        # Preserve the full digest even when the temporary suffix used by
        # atomic() would take a Windows checkout past MAX_PATH.
        if os.name=='nt':
            full=os.path.abspath(keep)
            if len(full)>=240 and not full.startswith('\\\\?\\'):
                keep=Path('\\\\?\\UNC\\'+full[2:] if full.startswith('\\\\') else '\\\\?\\'+full)
        if not keep.exists():atomic(keep,target.read_bytes())
    if kind=='concept' and (d/'intent/concept/queue.json').is_file():
        dump(d/'intent/concept/queue.json',dict(views=[],redraw=[]))
    atomic(target,origin.read_bytes())
    if turn_jobs.enabled(d):
        turn_jobs.invalidate(d)
        return target
    # Invalidate earlier acceptance after any new sheet.
    if kind=='sheet' or (d/'sheet.png').exists():dump(d/'sheet-state.json',dict(sha256=digest(d/'sheet.png'),checked=False))
    return target
def current_intent(d):
    """Expose only the active artwork and its verified handoff, never a previous export."""
    if not d:return None
    out=d/'intent/concept'
    if not (d/'concept.png').is_file() or not (out/'report.json').is_file():return None
    try:
        rec=read(out/'report.json')
        if rec['sha256']!=digest(d/'concept.png'):return None
        if 'request' not in rec:
            return rec if not str(rec.get('schema','')).startswith('S17-intent-11') else None
        from importlib import import_module
        cal=import_module('drawing.11.calibrate')
        if rec['revision']!=cal.REV or not (out/'index.html').is_file():return None
        base=out/'records'/(rec['sha256'][:16]+'-'+cal.REV[:10])
        if not base.resolve().is_relative_to(out.resolve()):return None
        if out/rec['original']!=base/'original.png' or digest(base/'original.png')!=rec['sha256']:return None
        if out/rec['request']!=base/'request.json':return None
        request=read(base/'request.json')
        passed=rec['ready_for_views']
        route='views' if passed else 'redraw'
        if request['source_sha256']!=rec['sha256'] or request['revision']!=cal.REV:return None
        if request['route']!=route or rec['route']!=route or bool(rec['errors'])==passed:return None
        if read(out/'queue.json')!={k:[rec['request']] if k==route else [] for k in ['views','redraw']}:return None
        expected=['calibrated.png'] if passed else ['original.png','S17-front-profile.png']
        if request['images']!=expected or any(request['hashes'][k]!=digest(base/k) for k in expected):return None
        if passed and (out/rec['calibrated']!=base/'calibrated.png' or rec['after']['sha']!=request['hashes']['calibrated.png']):return None
        return rec
    except (OSError,KeyError,TypeError,ValueError):
        return None

def phase(d):
    if not d:return 'empty'
    if turn_jobs.enabled(d):
        if not (d/'sheet.png').is_file():return 'draft'
        st=turn_jobs.current(d,True)
        if not st:return 'stale' if locked(d) else 'unchecked'
        if not st['passed']:return 'revise'
        if (d/'result.json').is_file():return 'complete'
        if (d/'model-state.json').exists() and not read(d/'model-state.json')['passed']:
            return 'engineering_revise' if read(d/'model-state.json')['route']=='engineering_review' else 'model_revise'
        return 'started' if locked(d) else 'ready'
    if (d/'result.json').is_file():return 'complete'
    if locked(d):return 'started'
    if not (d/'sheet.png').is_file():return 'draft'
    chk=d/'sheet-state.json'
    if not chk.is_file():return 'unchecked'
    meta=read(chk)
    if meta.get('sha256')!=digest(d/'sheet.png') or not meta.get('checked'):return 'unchecked'
    return 'ready' if meta.get('passed') else 'revise'
def stamp_check(d,sha,passed):
    if turn_jobs.enabled(d):
        st=turn_jobs.current(d,True)
        if not st or st['sha256']!=sha or st['passed']!=passed:turn_jobs.invalidate(d)
        return
    pre=d/'precheck/preflight.json'
    ok=bool(passed and pre.is_file() and read(pre).get('passed') and (d/'precheck/index.html').is_file())
    dump(d/'sheet-state.json',dict(sha256=sha,checked=True,passed=ok))
def process_cmd(action,d,render=True,external=None):
    if action not in ('oblique','intent','check','build') or address(d.name)[0]!=d:raise ValueError('未知操作或工作目录。')
    path=Path(sys.executable)
    exe=path.with_name('python.exe') if path.name.lower()=='pythonw.exe' else path
    if action=='build' and phase(d) not in ('ready','started'):raise RuntimeError('请先通过四视图预检。')
    cmd=[str(exe),'-u',str(ROOT/'produce.py'),action,d.name]
    if action=='build' and not render:cmd.append('--no-render')
    if external:
        if action!='build':raise ValueError('只有制壳步骤需要原模')
        cmd.extend(['--import-glb',str(Path(external).resolve())])
    return cmd
def engine_issues(external=False):
    missing=[]
    for program in ('blender','bambu'):
        try:exe(program)
        except FileNotFoundError:missing.append(program)
    if external:return missing
    hub=Path(os.getenv('DESKBOT_ENGINE_ROOT',cfg('local')['engine'])).resolve()
    if not (hub/'Scripts/python.exe').is_file():missing.append('混元 Python')
    if not (hub/'source/hy3dgen').is_dir():missing.append('混元源码')
    weights=ROOT/'models/Hunyuan3D-2mv/hunyuan3d-dit-v2-mv'
    for fn in ('config.yaml','model.fp16.safetensors'):
        if not (weights/fn).is_file():missing.append(fn)
    return missing
def run_worker(cmd,log_path):
    env=dict(os.environ,PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',TEMP=str(TEMP/'tmp'),TMP=str(TEMP/'tmp'))
    with log_path.open('wb') as log:
        return subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,
                       stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

def job_dirs():
    candidates=[]
    for marker in (ROOT/'jobs').glob('*/desktop.json'):
        d=marker.parent
        try:
            if d==address(d.name)[0] and d.resolve().parent==(ROOT/'jobs').resolve() and read(marker)['code']==d.name:
                if isinstance(read(d/'role.json')['title'],str):candidates.append(d)
        except (ValueError,KeyError,OSError,TypeError):continue
    return sorted(candidates,reverse=True)

class Workshop:
    def __init__(self,w):
        self.w=w;self.job=None;self.proc=None;self.buttons={};self.inputs={}
        w.title('S17  /  愿望工坊     ·     新的一整套形象')
        w.configure(bg=BG);w.protocol('WM_DELETE_WINDOW',self.close)
        w.option_add('*Font',('Microsoft YaHei UI',10));w.option_add('*TCombobox*Listbox.font',('Microsoft YaHei UI',10))
        header=tk.Frame(w,bg=DARK,padx=26,pady=12);header.pack(fill='x')
        self.label(header,'愿望工坊    /    S17',15,'white',True).pack(side='left')
        self.action(header,'closet','收藏与识别',self.closet,'right','orange')
        self.label(header,'离线制壳     ·     整套收藏     ·     不连接打印机',10,'#c6dcd4').pack(side='right')
        frame=tk.Frame(w,bg=BG);frame.pack(fill='both',expand=True)
        self.scroll=scroll=ttk.Scrollbar(frame,orient='vertical')
        self.cv=cv=tk.Canvas(frame,bg=BG,highlightthickness=0,yscrollcommand=scroll.set,width=980,height=650)
        scroll.config(command=cv.yview);scroll.pack(side='right',fill='y');cv.pack(side='left',fill='both',expand=True)
        self.main=m=tk.Frame(cv,bg=BG,padx=21,pady=15)
        interior=cv.create_window(0,0,anchor='nw',window=m)
        m.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
        cv.bind('<Configure>',lambda e:cv.itemconfigure(interior,width=max(e.width,840)))
        w.bind('<MouseWheel>',lambda e:cv.yview_scroll(-int(e.delta/120),'units') if isinstance(e.widget,(tk.Frame,tk.Canvas,tk.Label,tk.Button)) and m.winfo_height()>cv.winfo_height() else None)
        top=tk.Frame(m,bg=BG);top.pack(fill='x',pady=(0,12))
        self.action(top,'clear','＋ 新愿望',self.clear,'left','dark')
        self.action(top,'fork','复制愿望',self.fork,'left')
        self.list=ttk.Combobox(top,state='readonly',width=30)
        self.list.pack(side='left',padx=9,ipady=5)
        self.list.bind('<<ComboboxSelected>>',lambda e:self.pick(self.list.current()))
        self.action(top,'example','项目总览',lambda:self.launch(ROOT/'index.html' if (ROOT/'index.html').exists() else ROOT/'jobs/example'),'right')
        self.action(top,'folder','工作目录',lambda:self.launch(self.job),'right')
        grid=tk.Frame(m,bg=BG);grid.pack(fill='x')
        grid.grid_columnconfigure(0,weight=46,uniform='part');grid.grid_columnconfigure(1,weight=54,uniform='part')
        left=tk.Frame(grid,bg=CREAM,padx=19,pady=14)
        right=tk.Frame(grid,bg=CREAM,padx=19,pady=14)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,8));right.grid(row=0,column=1,sticky='nsew',padx=(8,0))
        self.label(left,'01     先听它讲一个愿望',14,DARK,True).pack(anchor='w')
        self.label(left,'角色名与愿望必填，其余档案可选。',9,MUTE).pack(anchor='w',pady=(3,5))
        for k,title in CAPS.items():
            self.label(left,title,9,DARK,True).pack(anchor='w',pady=(6,2))
            box=tk.Text(left,height=2 if k in ['wish','story'] else 1,width=18,wrap='char',padx=6,pady=4,undo=True,
              relief='flat',fg=DARK,bg='#f3f5f2',insertbackground=DARK,highlightbackground='#dce4de',highlightcolor='#539487',highlightthickness=1)
            box.pack(fill='x')
            box.bind('<Tab>',lambda e:(e.widget.tk_focusNext().focus_set(),'break')[1])
            if k not in ('story','wish'):box.bind('<Return>',lambda e:(e.widget.tk_focusNext().focus_set(),'break')[1])
            self.inputs[k]=box
        self.rounded=tk.BooleanVar(value=False)
        self.round_option=tk.Checkbutton(left,text='圆润坐姿 · 加查斜侧宽度',variable=self.rounded,
                 bg=CREAM,fg=DARK,activebackground=CREAM,activeforeground=DARK,selectcolor=CREAM,anchor='w')
        self.round_option.pack(fill='x',pady=(8,0))
        self.folds=tk.BooleanVar(value=False)
        self.fold_option=tk.Checkbutton(left,text='三瓣抱物 · 核对前胸两道凹槽',variable=self.folds,
                 bg=CREAM,fg=DARK,activebackground=CREAM,activeforeground=DARK,selectcolor=CREAM,anchor='w')
        self.fold_option.pack(fill='x')
        self.note(left,'按造型选用。凹槽检查仅适合前胸居中的三瓣造型。')
        self.action(left,'create','生成角色卡、画图提示和内核参考',self.create,None,'orange',8)
        self.label(right,'02     用真实投影约束画稿',14,DARK,True).pack(anchor='w')
        has_paper=PAPER_TEMPLATE.is_file()
        self.note(right,'先用一张右前 45° 底图。深色空窗包含屏幕、窄框和两侧麦位，整块留空。仅上沿可搭入额饰。')
        row=self.row(right)
        self.action(row,'oblique_guide','45° 底图',self.oblique_guide)
        self.action(row,'oblique_copy','复制斜侧提示',lambda:self.copy('intent/45/brief.txt'))
        self.action(row,'oblique','导入斜侧稿',lambda:self.picture('oblique'),'left','dark')
        row=self.row(right)
        self.action(row,'oblique_review','查看空窗稿',self.oblique_review)
        self.action(row,'oblique_demo','造型对比',lambda:self.launch(ROOT/'drawing/16/index.html'))
        self.instructions=self.note(right,'通过后，依次附上四面投影和空窗稿。左右按角色自身方向命名。')
        row=self.row(right)
        self.action(row,'guide','四面投影',lambda:self.launch(self.job/'S17-four.png' if turn_jobs.enabled(self.job) else FEED/'S17-front-profile.png'))
        self.action(row,'concept_copy','复制正侧提示',lambda:self.copy('concept-brief.txt'))
        self.action(row,'concept','导入并校准',lambda:self.picture('concept'),'left','dark')
        row=self.row(right)
        self.action(row,'intent_review','校准对照',lambda:self.launch(self.job/'intent/concept/index.html'))
        self.action(row,'intent_advice','复制重绘建议',lambda:self.copy('intent/concept/advice.txt'))
        row=self.row(right)
        if has_paper:self.action(row,'paper','S17 四面起稿',lambda:self.launch(paper_page(self.data())),'left','dark')
        self.action(row,'case','试穿烤霞',lambda:self.launch(ROOT/'drawing/18/index.html'))
        self.action(row,'feedback','重绘底图',self.feedback)
        self.action(row,'revision','带反馈重画',self.revise)
        row=self.row(right)
        self.action(row,'views_copy','复制四视提示',lambda:self.copy('views-brief.txt'))
        self.action(row,'sheet','导入四视图并预检',lambda:self.picture('sheet'),'left','dark')
        self.note(right,'正面、朝右、背面、朝左排列。白底正方形 PNG。四条缝都要贯通，背后接口随后开孔。')
        row=self.row(right)
        self.action(row,'check','再检查',lambda:self.start('check'))
        self.action(row,'review','画稿复核',lambda:self.launch(self.job/'precheck/index.html'))
        self.action(row,'advice','复制修图建议',lambda:self.copy('precheck/revision-brief.txt'))
        tk.Frame(right,height=1,bg='#dde3db').pack(fill='x',pady=12)
        self.label(right,'03     从混元网页到试制包',14,DARK,True).pack(anchor='w')
        self.note(right,'打开四张单图，按文件名放入混元。正面为主图，左右以角色自身为准。导出 GLB 后在这里导入，自动核对接缝、造型与装配。')
        row=self.row(right)
        self.action(row,'send_views','四张单图',self.handoff)
        self.action(row,'website','混元网页 ↗',self.open_web)
        self.action(row,'external','导入 GLB 制壳',self.import_model,'left','dark')
        self.render=tk.BooleanVar(value=True)
        self.want_render=tk.Checkbutton(right,text='包含 Blender 工程和涂装预览，耗时较长',variable=self.render,bg=CREAM,
                   fg=MUTE,activebackground=CREAM,activeforeground=DARK,selectcolor=CREAM,anchor='w')
        self.want_render.pack(fill='x',pady=3)
        row=self.row(right)
        self.action(row,'build','继续制壳',self.resume_build)
        self.action(row,'trace','原模回投',lambda:self.launch(self.job/'precheck/projection-review.html'))
        self.action(row,'pack','试制包',self.package)
        self.action(row,'log','运行记录',self.log)
        status=tk.Frame(m,bg='#e2ece5',padx=15,pady=10);status.pack(fill='x',pady=(13,0))
        self.state=self.label(status,'',10,DARK,True);self.state.pack(anchor='w')
        self.desc=self.label(status,'',9,MUTE);self.desc.config(wraplength=790,justify='left');self.desc.pack(anchor='w',pady=(2,0))
        self.progress=ttk.Progressbar(status,mode='indeterminate')
        w.update_idletasks()
        width=min(w.winfo_screenwidth()-40,max(974,m.winfo_reqwidth()+24))
        height=min(w.winfo_screenheight()-95,m.winfo_reqheight()+header.winfo_reqheight()+50)
        w.geometry(f'{width}x{height}');w.minsize(min(870,width),min(550,height))
        self.clear()
    def label(self,parent,text,n,color,bold=False):
        return tk.Label(parent,text=text,fg=color,bg=parent.cget('bg'),font=('Microsoft YaHei UI',n,'bold' if bold else 'normal'),anchor='w')
    def row(self,p):
        f=tk.Frame(p,bg=p.cget('bg'));f.pack(fill='x',pady=(5,0));return f
    def note(self,p,s):
        line=self.label(p,s,9,MUTE);line.config(wraplength=384,justify='left');line.pack(fill='x',pady=(6,3))
        line.bind('<Configure>',lambda e:line.configure(wraplength=max(250,e.width-5)))
        return line
    def action(self,p,key,title,handler,side='left',tone='light',margin=0):
        bg,fg={'light':('#e5eeea',DARK),'dark':(DARK,'white'),'orange':(OCHRE,DARK)}[tone]
        b=tk.Button(p,text=title,bg=bg,fg=fg,disabledforeground='#899b94',activebackground='#b6d8ce',activeforeground=DARK,
                    cursor='hand2',relief='flat',padx=9,pady=5,borderwidth=0,command=lambda:self.handle(handler),font=('Microsoft YaHei UI',10,'bold'))
        if side:b.pack(side=side,padx=(0,6))
        else:b.pack(fill='x',pady=(margin,0))
        self.buttons[key]=b
    def handle(self,func):
        try:func()
        except Exception as exc:messagebox.showerror('愿望工坊',str(exc) or type(exc).__name__,parent=self.w)
    def status(self,title,msg):
        self.state.configure(text=title);self.desc.configure(text=msg)
    def set_form(self,d,items=None):
        self.job=d
        self.jobs=job_dirs()
        self.list.configure(values=[read(j/'role.json')['title']+'    /    '+(j.name[5:20] if j.name.startswith('wish-') else j.name) for j in self.jobs])
        if d:self.list.current(self.jobs.index(d))
        else:self.list.set('打开之前的角色' if self.jobs else '还没有自己的角色')
        values=read(d/'role.json') if d else items or {}
        self.rounded.set(values.get('body_profile')=='rounded')
        self.round_option.configure(state='disabled' if d else 'normal')
        self.folds.set(bool(values.get('center_folds')))
        self.fold_option.configure(state='disabled' if d else 'normal')
        for k,e in self.inputs.items():
            e.configure(state='normal');e.delete('1.0','end');e.insert('1.0',values.get(k,''))
            if d:e.configure(state='disabled')
        self.refresh()
    def data(self):return {k:w.get('1.0','end-1c').strip() for k,w in self.inputs.items()}
    def clear(self):
        self.set_form(None);self.inputs['title'].focus_set()
    def fork(self):
        current=self.data()
        if self.rounded.get():current['body_profile']='rounded'
        if self.folds.get():current['center_folds']=True
        self.set_form(None,current);self.inputs['wish'].focus_set()
    def revise(self):
        self.set_form(revise_job(self.job))
        if turn_jobs.redraw_input(self.job):
            self.status('新稿已沿用合格的斜侧意向','点「重绘底图」复制提示，只附这一张修正参考。旧稿保留。')
        else:self.status('新稿已沿用合格的斜侧意向','复制四视提示，附四面投影和空窗稿。提示里已包含上次的建议，旧稿保留。')
    def pick(self,i):
        if 0<=i<len(self.jobs):self.handle(lambda:self.set_form(self.jobs[i]))
    def create(self):
        if not self.job:self.set_form(create_job(self.data(),rounded=self.rounded.get(),folds=self.folds.get()))
    def launch(self,p):
        if not p or not p.exists():raise FileNotFoundError('文件尚未生成。')
        if not p.resolve().is_relative_to(ROOT.resolve()):raise ValueError('只能打开本工程内的文件。')
        os.startfile(str(p))
    def oblique_guide(self):
        intent_window.reference()
        self.launch(intent_window.FEED)
    def oblique_review(self):
        rec=intent_window.current_job(self.job)
        if not rec or not rec['passed']:raise ValueError('先导入斜侧稿，核对空窗。')
        self.launch(self.job/'intent/45'/rec['output'])
    def feedback(self):
        item=turn_jobs.redraw_input(self.job)
        if not item:raise ValueError('暂无可用的校正底图。')
        file,brief=item
        self.w.clipboard_clear();self.w.clipboard_append(brief)
        self.launch(file)
        self.status('已复制本轮重绘提示','只附刚打开的校正底图。拿到新的四视原稿后导入复核。')
    def handoff(self):
        if not turn_jobs.enabled(self.job):return self.launch(self.job/'precheck/views')
        rec=turn_jobs.current(self.job,True)
        if not rec or not rec['passed']:raise ValueError('四视图已改变，请重新检查。')
        self.launch(self.job/'precheck'/read(self.job/'precheck/dispatch.json')['directory'])
    def copy(self,name):
        rec=current_intent(self.job)
        if name=='intent/45/brief.txt':
            data=intent_window.oblique_brief(read(self.job/'role.json'))
            self.w.clipboard_clear();self.w.clipboard_append(data)
            self.status('已复制斜侧提示','只附「45° 底图」一张图片。额饰可搭入上沿，两侧和中央保持纯色。')
            return
        elif name=='concept-brief.txt':
            data=intent_brief(read(self.job/'role.json'))
        elif name=='intent/concept/advice.txt':
            if not rec:raise ValueError('意向图已改变，请重新导入校准。')
            data=rec['advice'] if 'request' in rec else (self.job/name).read_text(encoding='utf8')
        else:data=(self.job/name).read_text(encoding='utf8')
        self.w.clipboard_clear();self.w.clipboard_append(data)
        if turn_jobs.enabled(self.job):
            self.status('已复制四面提示' if name=='views-brief.txt' else '已复制修图建议',
                '第一张附「四面投影」，第二张附「空窗稿」。' if name=='views-brief.txt' else '如有重绘底图，可用它校正尺寸。修订后导入新的原稿。')
            return
        first='校准图' if rec and rec.get('calibrated') else '意向图'
        self.status('已复制',{'concept-brief.txt':'只附一张 S17-front-profile.png，点击「正侧底图」查看。','views-brief.txt':f'按{first}、S17.png、S17-keep.png 的顺序附图。','intent/concept/advice.txt':'先附本次原稿，再附 S17-front-profile.png。保持角色不变，按建议出下一稿。'}.get(name,'附上当前四视图和 S17.png 重新生成，修订后再导入。'))
    def open_web(self):
        import webbrowser
        if not turn_jobs.current(self.job,True) or phase(self.job)!='ready':
            raise ValueError('请先完成本轮四张画稿的复核。')
        webbrowser.open('https://3d.hunyuan.tencent.com/studio/creation/model/high')
        self.status('已打开混元创作页','仅在确认提交后消耗额度。导入对应 GLB 后再继续。')
    def resume_build(self):
        if turn_jobs.enabled(self.job):
            task=self.job/'started.json'
            if not task.is_file() or not read(task).get('external_sha256'):
                raise ValueError('请先导入网页 GLB。')
        self.start('build')
    def import_model(self):
        path=filedialog.askopenfilename(title='选择用本套四视图生成的自包含 GLB',filetypes=[('glTF binary','*.glb')],parent=self.w)
        if path:
            from web_model import check_file
            check_file(path)
            self.start('build',path)
    def picture(self,k):
        path=filedialog.askopenfilename(title={'oblique':'导入 45° 单图','concept':'选择正侧概念图','sheet':'导入原始四视图'}[k],filetypes=[('PNG','*.png')],parent=self.w)
        if path:
            store_picture(self.job,k,path)
            self.start({'oblique':'oblique','concept':'intent','sheet':'check'}[k])
    def closet(self):
        from closet import Panel
        if getattr(self,'collection',None) is not None and self.collection.w.winfo_exists():
            self.collection.w.lift()
            return
        profile=self.job/'set.json' if self.job and phase(self.job)=='complete' else None
        self.collection=Panel(self.w,profile=profile)
    def package(self):
        d=self.job;p=d/(d.name+'-A1mini.zip')
        if not p.exists() or digest(p)!=read(d/'package.json')['sha256']:raise ValueError('试制包缺失或内容已变更，请核对工作目录。')
        self.launch(p)
    def log(self):
        files=sorted(self.job.glob('desktop-*.log'),key=lambda f:f.stat().st_mtime_ns)
        if files:self.launch(files[-1])
    def refresh(self):
        d=self.job;state=phase(d);busy=self.proc is not None
        messages={
          'empty':('从一个愿望开始','填左侧角色卡。已做过的形象可以从上方列表重新打开。'),
          'draft':('准备斜侧意向','复制斜侧提示，附一张「45° 底图」。导入斜侧稿后自动检查空窗。'),
          'unchecked':('待预检','请重新检查四视图。'),
          'ready':('画稿预检通过','用「四张单图」取得本次文件。若已经下载好模型，可直接导入。45° 意向用来比对，单独保留。'),
          'revise':('画稿需要修订','查看预检页与修图建议。未进入三维生成。'),
          'model_revise':('原模偏差过大','查看原模回投。点击「带反馈重画」可保留合格的意向，重新生成四视图。'),
          'engineering_revise':('制壳复核未通过','复制修图建议核对失败部位。如需改图可用「带反馈重画」。本次未出盘。'),
          'stale':('记录与当前稿件不同','查看运行记录，复制愿望后重新核对，不能沿用旧版通过记录。'),
          'started':('已开始过制壳','先看运行记录。环境故障可原样重试，几何不通过请复制愿望，换图再试。'),
          'complete':('试制包已生成','打开试制包查看 index.html、review 叠图与三盘 3MF。数字检查通过后仍需实物试装。')}
        if state=='complete':
            chosen=read(d/'result.json').get('selection',{})
            if chosen.get('selected')=='crown':
                detail=chosen['upper_check']
                a=detail['before']['combined']['within_one']
                b=detail['after']['combined']['within_one']
                messages['complete']=('已交付整套试制件',f'头顶两侧与原模深度相差 1 mm 以内的比例由 {a:.1%} 提升到 {b:.1%}。请先试配，实机仍待验证。')
            if chosen.get('plain_rechecked'):
                messages['complete']=('已交付整套基础造型','浮雕版最薄采样 %.2f mm，未出盘。基础版已整套复验，请查看压缩包内的预览与三盘 3MF。'%chosen['rejected_wall_mm'])
        rec=current_intent(d)
        if rec and state in ('draft','unchecked'):
            self.intent_result(rec)
        else:self.status(*messages[state])
        on={'example','closet','oblique_guide','oblique_demo'}
        if 'paper' in self.buttons:on.add('paper')
        if (ROOT/'drawing/18/index.html').exists():on.add('case')
        if not busy:on.add('clear')
        if not d:on.add('create')
        else:
            on.add('folder')
            if any(d.glob('desktop-*.log')):on.add('log')
            if not busy:
                on.update(['fork','guide','concept_copy','views_copy','oblique_copy'])
                angled=intent_window.current_job(d)
                if angled and angled['passed']:on.add('oblique_review')
                if angled and state=='draft' and not rec:self.oblique_status(angled)
                if rec and rec.get('request'):
                    on.add('intent_review')
                    if rec['errors']:on.add('intent_advice')
                elif rec and (rec['warnings'] or rec['errors']):on.add('intent_advice')
                if not locked(d):
                    on.update(['concept','sheet','oblique'])
                    if (d/'sheet.png').is_file():on.add('check')
                if (d/'precheck/index.html').exists() and state!='unchecked':on.add('review')
                if (d/'precheck/revision-brief.txt').exists() and state!='unchecked':on.add('advice')
                if state=='ready':
                    on.update(['external','send_views'])
                    if turn_jobs.enabled(d):on.add('website')
                    else:on.add('build')
                if state=='started':
                    isexternal=(d/'started.json').exists() and read(d/'started.json').get('external_sha256')
                    if isexternal:
                        on.add('external')
                        if turn_jobs.enabled(d) and (ROOT/'runs'/(d.name+'-turn')/'four/import.json').is_file():
                            on.add('build')
                    elif not turn_jobs.enabled(d):on.add('build')
                if state=='complete':on.add('pack')
        current=not d or turn_jobs.enabled(d)
        self.instructions.configure(text='空窗和转缝通过后，依次附上四面投影与空窗稿。' if current else '旧任务沿用正侧校准。白底 2:1，左格正面，右格朝右。')
        self.buttons['guide'].configure(text='四面投影' if current else '正侧底图')
        for key in ('concept','concept_copy','intent_review','intent_advice','paper'):
            if key not in self.buttons:continue
            btn=self.buttons[key]
            if current:
                on.discard(key)
                if btn.winfo_manager():btn.pack_forget()
            elif not btn.winfo_manager():btn.pack(side='left',padx=(0,6))
        if current and d and not busy:
            st=turn_jobs.current(d)
            if not turn_jobs.approved_intent(d):on.difference_update(['sheet','check','views_copy'])
            if state=='stale':on.difference_update(['review','advice'])
            if ((st and st.get('guide')) or (not (d/'sheet.png').exists() and (d/'revision/underlay.png').exists())) and turn_jobs.approved_intent(d):
                on.add('feedback')
                self.instructions.configure(text='点「重绘底图」复制提示，附这一张校正参考。新原稿需要重新复核。')
            if state in ('complete','started','model_revise','engineering_revise') and (d/'precheck/projection-review.html').exists():on.add('trace')
            if state in ('revise','model_revise','engineering_revise') and turn_jobs.approved_intent(d):on.add('revision')
            if state=='complete':on.add('send_views')
        self.list.config(state='disabled' if busy or not self.jobs else 'readonly')
        self.want_render.config(state='disabled' if busy or state=='complete' else 'normal')
        for key,b in self.buttons.items():
            valid=key in on
            b.configure(state='normal' if valid else 'disabled',bg=(DARK if key in ('sheet','paper','concept') else OCHRE if key in ('create','build') else DARK if key=='clear' else '#e5eeea') if valid else '#eef1ee')
        self.buttons['build'].configure(text='继续制壳' if current else '旧版制壳')
    def oblique_status(self,rec):
        if rec['passed'] and rec.get('joint',{}).get('review'):
            self.status('空窗通过，头身分界待看','请查看头身缝是否被手或道具挡住。深色衣领和浅色接缝会影响图像判断。')
        elif rec['passed']:self.status('斜侧空窗通过','打开「查看空窗稿」检查额前造型与头身分界。此项只检查二维外观。')
        else:self.status('请重绘斜侧稿',rec['errors'][0])
    def intent_result(self,rec):
        if rec.get('request'):
            if rec['ready_for_views']:
                self.status('校准后可扩四面','在「校准对照」核对双麦、额前和转缝，下载校准图。四视图需单独预检。')
            else:self.status('请重绘意向图',rec['errors'][0]+' 点击「复制重绘建议」。')
            return
        stats=('屏宽 %.1f mm · 底高 %.1f mm · 侧边前偏 %+.1f mm。'%(rec['screen_mm'],rec['base_by_screen_mm'],rec['side_front_mm'])) if 'screen_mm' in rec else ''
        issues=rec['errors']+rec['warnings']
        self.status('意向图比例初检通过' if rec['ready_for_views'] else '首稿建议修订',stats+(issues[0]+'。可复制首稿建议。' if issues else '可扩成四视图，仍需单独预检。'))
    def start(self,action,external=None):
        if self.proc:return
        if action=='build':
            issues=engine_issues(bool(external) or turn_jobs.enabled(self.job))
            if issues:raise RuntimeError('本机还缺少 '+'、'.join(issues)+'。请看 docs/本机引擎.md。')
        d=self.job
        self.sheet_sha=digest(d/{'intent':'concept.png','oblique':'oblique.png'}.get(action,'sheet.png'))
        self.activity=action;self.since=time.monotonic()
        self.log_file=d/('desktop-'+action+'-'+dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.log')
        self.proc=run_worker(process_cmd(action,d,self.render.get(),external),self.log_file)
        self.refresh();self.progress.pack(fill='x',pady=(6,0));self.progress.start(16);self.poll()
    def poll(self):
        code=self.proc.poll()
        sec=int(time.monotonic()-self.since)
        if code is None:
            label={'oblique':'正在核对一体空窗','intent':'正在校准并复核','check':'正在预检','build':'本机制壳中'}[self.activity]
            self.status(f'{label}    ·    {sec//60:02d} 分 {sec%60:02d} 秒','请保持本窗口打开。可查看运行记录，请勿修改这套角色的图稿。')
            self.w.after(400,self.poll);return
        self.proc=None;self.progress.stop();self.progress.pack_forget()
        if self.activity=='check':stamp_check(self.job,self.sheet_sha,code==0)
        self.refresh()
        if self.activity=='oblique' and code in (0,2):
            rec=intent_window.current_job(self.job)
            if rec and rec['sha256']==self.sheet_sha:
                self.oblique_status(rec)
                return
        if code:
            if self.activity=='check' and (self.job/'precheck/index.html').exists():return
            if self.activity=='build' and phase(self.job) in ('model_revise','engineering_revise'):return
            review=self.job/'precheck/geometry-review.json'
            if self.activity=='build' and review.is_file():
                info=read(review)
                if info['source']==self.sheet_sha and info['runs'][-1]['suggestions']:
                    self.status('制壳中止 · 已整理三维改稿建议','使用「复制修图建议」查看检测结果。改图请复制愿望另开一套，本次保留原图。')
                    return
            self.status('流程已停止，没有发布新套装','查看运行记录中的最后几行。修改造型或画稿时请复制愿望另开一套。')
    def close(self):
        if self.proc:
            messagebox.showinfo('仍在运行','请等当前步骤结束再关闭，可以先最小化。',parent=self.w);return
        self.w.destroy()

def main():
    os.chdir(ROOT)
    window=tk.Tk();Workshop(window);window.mainloop()
if __name__=='__main__':main()
