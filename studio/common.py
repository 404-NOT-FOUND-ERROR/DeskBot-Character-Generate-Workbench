from __future__ import annotations
from pathlib import Path
import hashlib, json, os, time, shutil, sys, subprocess, uuid
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build'
ASSETS=ROOT/'assets'
CONF=ROOT/'config'
STATE=ROOT/'local'
TEMP=ROOT/'.cache'
for p in (ASSETS,BUILD,STATE,TEMP,TEMP/'tmp'): p.mkdir(parents=True,exist_ok=True)

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def encode(obj):
    if isinstance(obj,(np.ndarray,np.generic)):return obj.tolist()
    if isinstance(obj,Path):return obj.as_posix()
    raise TypeError(type(obj).__name__)

def atomic(path,data):
    p=Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_name(p.name+'.'+uuid.uuid4().hex[:10]+'.tmp')
    try:
        if isinstance(data,str): temp.write_text(data,encoding='utf8')
        else: temp.write_bytes(data)
        temp.replace(p)
    finally:
        temp.unlink(missing_ok=True)
    return p

def dump(path,obj,compact=False):
    return atomic(path,json.dumps(obj,indent=None if compact else 2,ensure_ascii=False,default=encode,allow_nan=False))

def digest(path):
    with open(path,'rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()

def signature(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,default=encode).encode()).hexdigest()

from contextvars import ContextVar
from contextlib import contextmanager
import copy
_printer=ContextVar('deskbot_print_spec',default=None)
def cfg(name='printer'):
    if name=='printer' and _printer.get() is not None:return copy.deepcopy(_printer.get())
    return read(CONF/(name+'.json'))

@contextmanager
def trial_profile(gauge=None):
    spec=read(CONF/'printer.json')
    if gauge:
        for k,allowed in [('magnet',(.15,.25,.35)),('pin',(.26,.36,.46)),('identity',(.15,.25,.35))]:
            value=round(float(gauge.get(k,allowed[1])),2)
            if value not in allowed:raise ValueError('请使用配合片对应的三档公差')
            if k=='pin':spec['pin_play']=value
            else:
                group='latch' if k=='magnet' else 'identity'
                spec[group]['bore']=round(spec[group]['diameter']+value,2)
        fit=float(gauge.get('fit',spec['fit_mm']))
        if not .26<=fit<=.6:raise ValueError('内核配合余量必须在试制范围 0.26 至 0.6 毫米内')
        spec['fit_mm']=round(fit,3)
    token=_printer.set(spec)
    try:yield spec
    finally:_printer.reset(token)
def exe(key):
    v=os.environ.get('DESKBOT_'+key.upper()) or cfg('local').get(key,'')
    if v and Path(v).is_file():return str(Path(v).resolve())
    name={'bambu':'bambu-studio','blender':'blender'}.get(key,key)
    p=shutil.which(name)
    if p:return p
    raise FileNotFoundError('请在 config/local.json 指定 '+name+' 的程序路径')
def run(cmd,where=ROOT,env=None,timeout=600,log=None):
    environ={**os.environ,'PYTHONUTF8':'1','TEMP':str(TEMP/'tmp'),'TMP':str(TEMP/'tmp'),**(env or {})}
    proc=subprocess.run(list(map(str,cmd)),cwd=where,env=environ,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    s=proc.stdout.decode('utf8',errors='replace')
    if log:atomic(log,s)
    if proc.returncode:raise RuntimeError(f'{Path(cmd[0]).name} 返回 {proc.returncode}。{s[-900:]}')
    return s
def msg(t):print(time.strftime('%H:%M:%S'),str(t),flush=True)
def safe_id(value):
    import re
    if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,47}',str(value)): raise ValueError('编号只允许小写英文、数字、下划线和短横线')
    return str(value)
