"""Device-local wardrobe panel. Accept exported CSV files and stationary S17 callback logs.
No synthetic readings, CAD positions, serial device or network are used here."""
from pathlib import Path
import json
import re
import tkinter as tk
from tkinter import filedialog,messagebox,simpledialog
from studio.common import ROOT, STATE, read, dump, signature
from wardrobe import begin,probe,confirm,signal,write_note
from studio.s17_capture import StationaryLog,load as sample
from copy import deepcopy
import datetime as dt

BASE='#143f39';INK='#33594e';BG='#faf9f3';PANE='#e7eee4';ACTIVE='#f3bf69'
PARTS={'head_front','head_back','body_front','body_back','pin_26_a','pin_26_b','pin_30_a','pin_30_b'}
def load_profile(path):
    p=Path(path)
    if p.stat().st_size>512000:raise ValueError('请选用套装中的 profile.json 或 set.json。')
    k=read(p)
    if not isinstance(k,dict) or k.get('schema')!='whole-set-1' or k.get('core')!='S17' or k.get('pair')!='whole':
        raise ValueError('需要一整套 S17 制造档案。')
    parts=k.get('parts')
    if not isinstance(parts,dict) or set(parts)!=PARTS or any(not re.fullmatch('[a-f0-9]{64}',str(v)) for v in parts.values()):
        raise ValueError('档案缺少壳片或定位销。')
    if k.get('id')!='s17-'+signature(parts)[:16]:raise ValueError('这八个零件不属于所选整套。')
    role=k.get('role')
    if not isinstance(role,dict) or not isinstance(role.get('title'),str) or not role['title'].strip():
        raise ValueError('整套档案缺少角色名。')
    if not all(isinstance(role.get(field,''),str) for field in ('voice','phrase','expression')):raise ValueError('角色档案字段有误。')
    return k
class Records:
    def __init__(self,folder):
        self.path=Path(folder)/'collection.json'
        self.active=Path(folder)/'last-confirmed.json'
        self.reset()
    def reset(self):
        self.state=read(self.path) if self.path.exists() else None
        self.last=None
        self.confirmed_frame=None
        if self.state is not None:
            if self.state.get('schema')!=1 or not isinstance(self.state.get('collection'),dict) or self.state['sensor'].get('schema')!=2:
                raise ValueError('现有收藏格式无法识别。已保留原文件。')
    def current(self):
        data=read(self.path) if self.path.exists() else None
        if data!=self.state:
            self.reset()
            raise ValueError('收藏刚刚有更新，已重新读取。请重新检查本次采样。')
    def calibrate(self,path,accepted=False):
        self.current()
        if self.state is not None:raise ValueError('已有裸机基准，保留原收藏。')
        data=begin(sample(path))
        if accepted:
            self.current()
            dump(self.path,data)
            self.reset()
        return data['sensor']
    def inspect(self,path):
        self.last=None
        self.confirmed_frame=None
        self.current()
        if self.state is None:raise ValueError('请先保存裸机基准。')
        frame=sample(path)
        result=probe(self.state,frame)
        self.last=(frame,result)
        return deepcopy(result)
    def remember(self,kit_path,more,accepted):
        self.current()
        if not self.last or self.last[1]['status']!='new':raise ValueError('先读取一段稳定的新磁场。')
        if len(more)!=2:raise ValueError('请另选两次独立复装的数据。')
        kit=load_profile(kit_path)
        measurements=[self.last[0]]+[sample(p) for p in more]
        saved=deepcopy(self.state)
        confirm(saved,kit,measurements,accepted)
        answer=signal(saved,self.last[0],True)
        if not answer.get('switch') or answer.get('set')!=kit['id']:raise ValueError('复装核对未通过。')
        self.current()
        dump(self.path,saved)
        self.reset()
        self.confirmed_frame=measurements[0]
        return self.write_result(answer)
    def recall(self,accepted=False):
        self.current()
        if not accepted or not self.last or self.last[1]['status']!='known':
            raise ValueError('先识别已登记的衣身，确认头套与衣身配对。')
        answer=signal(self.state,self.last[0],True)
        if not answer.get('switch'):raise ValueError('读数未通过核验。')
        self.confirmed_frame=self.last[0]
        self.last=None
        return self.write_result(answer)
    def note(self,text):
        self.current()
        if self.confirmed_frame is None:raise ValueError('请先确认刚装上的整套。')
        saved=deepcopy(self.state)
        write_note(saved,self.confirmed_frame,True,text)
        self.current()
        dump(self.path,saved)
        self.state=saved
        return signal(saved,self.confirmed_frame,True)
    def write_result(self,answer):
        if not answer.get('switch') or not answer.get('role'):raise ValueError('没有已确认的角色。')
        # Explicitly historical: never use this file as a live sensor or a one-shot device command.
        record={k:answer[k] for k in ['role','set','shared_memory']}
        record.update(schema='s17-last-confirmed-1',confirmed_utc=dt.datetime.now(dt.timezone.utc).isoformat(),live=False)
        dump(self.active,record)
        return record

class Panel:
    def __init__(self,parent,folder=STATE,profile=None):
        self.library=Records(folder)
        self.profile=Path(profile) if profile and Path(profile).is_file() else None
        w=self.w=tk.Toplevel(parent)
        w.title('S17  /  外壳收藏与识别')
        w.geometry('760x620');w.minsize(650,530);w.configure(bg=BG)
        h=tk.Frame(w,bg=BASE,padx=24,pady=16);h.pack(fill='x')
        tk.Label(h,text='收藏与识别   /   S17',bg=BASE,fg='white',font=('Microsoft YaHei UI',15,'bold')).pack(side='left')
        tk.Label(h,text='本地收藏  ·  CSV / LOG',bg=BASE,fg='#c9dfce',font=('Microsoft YaHei UI',10)).pack(side='right')
        box=tk.Frame(w,bg=BG,padx=24,pady=14);box.pack(fill='both',expand=True)
        self.name=tk.Label(box,bg=BG,fg=BASE,font=('Microsoft YaHei UI',12,'bold'),justify='left')
        self.name.pack(anchor='w')
        self.help=tk.Label(box,bg=BG,fg=INK,justify='left',anchor='w',font=('Microsoft YaHei UI',10),
            text='先在没有角色壳的状态导入基线。穿好整套后，保持同一姿态，等电机静止，再导入一段新读数。\n发现新外壳时再独立拆装两次，各采一段。旧外壳只需确认头套和衣身配对。')
        self.help.pack(fill='x',pady=(6,10))
        row=tk.Frame(box,bg=BG);row.pack(fill='x')
        self.actions={}
        for key,title,fn in [('zero','保存裸机基线',self.zero),('check','导入一段实测',self.observe),('new','登记新套装',self.new),('recall','恢复整套档案',self.restore)]:
            b=tk.Button(row,text=title,bg=ACTIVE if key in ('check','new','recall') else PANE,fg=BASE,disabledforeground='#8c9c97',
                        relief='flat',cursor='hand2',font=('Microsoft YaHei UI',10,'bold'),padx=10,pady=7,command=lambda f=fn:self.handle(f))
            b.pack(side='left',padx=(0,6));self.actions[key]=b
        self.note=tk.Label(box,bg=PANE,fg=BASE,anchor='w',justify='left',padx=13,pady=11,font=('Microsoft YaHei UI',10,'bold'))
        self.note.pack(fill='x',pady=12)
        self.memo=tk.Button(box,text='共同留言',command=lambda:self.handle(self.edit_note),relief='flat',bg=ACTIVE,fg=BASE,
                            font=('Microsoft YaHei UI',10,'bold'),padx=12,pady=5)
        self.memo.pack(fill='x',pady=(0,8))
        tk.Label(box,bg=BG,fg=INK,anchor='w',text='已登记的整套角色',font=('Microsoft YaHei UI',10,'bold')).pack(fill='x')
        self.items=tk.Listbox(box,relief='flat',bg='white',fg=BASE,selectbackground=BASE,height=4,font=('Microsoft YaHei UI',10))
        self.items.pack(fill='x',pady=(4,8))
        self.items.bind('<<ListboxSelect>>',self.on_select)
        self.details=tk.Text(box,wrap='char',height=4,relief='flat',bg=BG,fg=INK,font=('Microsoft YaHei UI',10),state='disabled')
        self.details.pack(fill='both',expand=True)
        self.footer=tk.Label(box,bg=BG,fg=INK,justify='left',anchor='w',font=('Microsoft YaHei UI',9),
           text='CSV 表头为 device,sensor,ms,x,y,z,idle。也可选带时间戳的三轴 cmd=06 日志。\n每段至少 36 行，建议 10 至 20 Hz。先按实机标定，保持同一姿态并等电机静止。')
        self.footer.pack(fill='x',pady=(6,0))
        def resized(e):
            if e.widget is box:
                for a in (self.note,self.footer,self.help):a.configure(wraplength=max(360,e.width-68))
        box.bind('<Configure>',resized)
        self.refresh('请选择真实设备导出的数据。画稿和磁铁坐标不参与识别。')
    def handle(self,fn):
        try:fn()
        except (OSError,ValueError,TypeError,KeyError,UnicodeError,AttributeError,IndexError) as ex:
            self.refresh('未完成本次操作。请检查数据并重试。')
            messagebox.showerror('采样或档案未通过',str(ex),parent=self.w)
    def refresh(self,note,answer=None):
        rec=self.library
        known=rec.state is not None
        kind=rec.last[1]['status'] if rec.last else ''
        self.entries=list(rec.state['collection'].values()) if known else []
        self.name.configure(text=('设备 '+rec.state['sensor']['device']+'    /    '+rec.state['sensor']['sensor']+'     ·     已收藏 '+str(len(self.entries))+' 套') if known else '尚未保存实机基线')
        self.note.configure(text=note)
        enabled=rec.confirmed_frame is not None
        self.memo.configure(text='共同留言　·　'+(rec.state.get('companion_note','点这里，给两次见面留句话') if enabled else '确认整套后可读写'),
            state='normal' if enabled else 'disabled',bg=ACTIVE if enabled else PANE,wraplength=570)
        for k,v in dict(zero=not known,check=known,new=kind=='new',recall=kind=='known').items():
            self.actions[k].config(state='normal' if v else 'disabled',bg=ACTIVE if v else PANE,cursor='hand2' if v else 'arrow')
        self.items.delete(0,'end')
        for r in self.entries:self.items.insert('end','  '+r['role']['title']+'    /    '+r['id'])
        self.detail(answer['role'] if answer else None)
    def edit_note(self):
        value=simpledialog.askstring('共同留言','仅保存在这台电脑上，换装时保留。限一行 100 字，清空文字即可删除。',
            initialvalue=self.library.state.get('companion_note',''),parent=self.w)
        if value is None:return
        answer=self.library.note(value)
        self.refresh('共同留言已保存。' if answer['note'] else '共同留言已清除。',answer)
    def detail(self,r):
        text='点击收藏可查看旧角色。只有实测识别并确认配对，才会更新本机档案。'
        if r:
            text='\n'.join([r['title']+'    '+r.get('phrase',''),'音色　'+r.get('voice',''),'表情　'+r.get('expression','')])
        self.details.configure(state='normal')
        self.details.delete('1.0','end');self.details.insert('1.0',text)
        self.details.configure(state='disabled')
    def on_select(self,e):
        ix=self.items.curselection()
        if ix and ix[0]<len(self.entries):self.detail(self.entries[ix[0]]['role'])
    def recordings(self,title,multiple=False):
        pick=filedialog.askopenfilenames if multiple else filedialog.askopenfilename
        selected=pick(parent=self.w,title=title,filetypes=[('三轴读数','*.csv *.log'),('CSV','*.csv'),('三轴日志','*.log')])
        if not selected:return
        files=list(selected) if multiple else [selected]
        if multiple and len(files)!=2:raise ValueError('请选择另外两次独立复装的记录。')
        if any(Path(p).suffix.lower()=='.log' for p in files):
            sensor=(self.library.state or {}).get('sensor',{})
            name=sensor.get('device')
            if not name:
                name=simpledialog.askstring('设备编号','请为这台设备取一个本地编号，如 desk-01。只用小写英文、数字、下划线或短横线。',parent=self.w)
                if not name:return
            if not messagebox.askyesno('确认采样状态',f'三轴日志没有设备编号与电机状态。请确认来自 {name}，每段只录一次装配，采样时始终静止。',parent=self.w):
                return
            files=[StationaryLog(Path(p),name,True) if Path(p).suffix.lower()=='.log' else p for p in files]
        return files if multiple else files[0]
    def zero(self):
        src=self.recordings('裸机状态的稳定读数')
        if not src:return
        o=self.library.calibrate(src)
        if not messagebox.askyesno('保存裸机基线',f"设备 {o['device']}，传感器 {o['sensor']}。请确认已取下角色壳并保持静止。仅在本机保存。",parent=self.w):return
        self.library.calibrate(src,True)
        self.refresh('基线已保存。请穿好整套，等电机静止，导入本次读数。')
    def observe(self):
        src=self.recordings('装好外壳后的稳定读数')
        if not src:return
        q=self.library.inspect(src)
        name=q.get('role',{}).get('title','')
        self.refresh((name+'　' if name else '')+q['reason']+'。'+('确认头套与衣身配对后，可恢复档案。' if name else ''),q if name else None)
    def new(self):
        start=self.profile.parent if self.profile else ROOT
        args={'initialdir':str(start)}
        if self.profile:args['initialfile']=self.profile.name
        src=filedialog.askopenfilename(parent=self.w,title='选择本套的 set.json 或试制包中的 profile.json',filetypes=[('制造档案','*.json')],**args)
        if not src:return
        k=load_profile(src)
        extra=self.recordings('同时选择另外两次独立复装的数据',multiple=True)
        if not extra:return
        if len(extra)!=2:raise ValueError('请选择刚才那一段以外的两次复装记录。')
        agree=messagebox.askyesno('确认整套登记','将三次复装的稳定读数与「'+k['role']['title']+'」关联。请确认头套和衣身属于同一套。',parent=self.w)
        if agree:
            result=self.library.remember(src,extra,True)
            self.refresh('已登记并保存整套档案。共同记忆标识已保留。',result)
    def restore(self):
        name=self.library.last[1]['role']['title']
        if messagebox.askyesno('确认恢复','读数与「'+name+'」匹配。请确认已装好它的头套与衣身。',parent=self.w):
            result=self.library.recall(True)
            self.refresh('已恢复整套角色档案和共同留言。',result)
