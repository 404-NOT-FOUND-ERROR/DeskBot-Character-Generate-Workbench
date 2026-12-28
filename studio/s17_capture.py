"""Offline S17 captures. Only the timestamp and three magnetic axes leave a callback line."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
import struct

from . import magnet
from .common import safe_id

KINDS={1:'bmm150',2:'qmc6309'}
SAMPLE=re.compile(r'\bcmd\s*=\s*06\b',re.I)
PACKET=re.compile(r'\bHandle:\s*cmd\s*=\s*06\s*,\s*((?:[0-9a-f]{2}\s+){6}[0-9a-f]{2})\s*$',re.I)
ANSI=re.compile(r'\x1b\[[0-9;]*m')

class TimedFrame(dict):
    """Keep time metadata out of the validated frame, CSV and persisted data."""
    __slots__=('interval',)

def callback(text,device,*,still=False):
    """Read one time-stamped research log. These callbacks omit idle and device ID."""
    if not device or still is not True:
        raise ValueError('日志缺少设备编号和电机状态。请核对设备并确认整段保持静止。')
    device=safe_id(device)
    ts=[]
    xyz=[]
    sensor=None
    start=None
    for n,raw in enumerate(text.lstrip('\ufeff').splitlines(),1):
        line=ANSI.sub('',raw)
        if not SAMPLE.search(line):continue
        date,sep,body=line.partition('\t')
        hit=PACKET.search(body)
        if not sep or not hit or len(SAMPLE.findall(line))!=1:
            raise ValueError(f'日志第 {n} 行的三轴消息不完整。')
        try:
            stamp=dt.datetime.fromisoformat(date.replace('Z','+00:00'))
            if stamp.utcoffset() is None:raise ValueError
            stamp=stamp.astimezone(dt.timezone.utc)
        except (ValueError,OverflowError):
            raise ValueError(f'日志第 {n} 行需要带时区的时间戳。') from None
        kind,x,y,z=struct.unpack('>Bhhh',bytes.fromhex(hit[1]))
        if kind not in KINDS:
            raise ValueError('这段记录来自单轴或未知传感器。三轴识别需要 BMM150 或 QMC6309 的读数。')
        if sensor and KINDS[kind]!=sensor:raise ValueError('同一段日志混入了不同传感器。')
        sensor=KINDS[kind]
        if start is None:start=stamp
        elapsed=stamp-start
        ts.append(elapsed//dt.timedelta(milliseconds=1))
        xyz.append([x,y,z])
        if len(ts)>2400:raise ValueError('每段只需一次独立复装，最多 2400 行三轴读数。')
    if not ts:raise ValueError('未找到带时间戳的 cmd=06 三轴回调。请检查固件是否已导出遥测。')
    frame=TimedFrame(magnet.frame(device,sensor,ts,xyz,[1]*len(ts)))
    # UTC is used only in memory to guard against overlapping excerpts.
    frame.interval=(start,stamp)
    return frame

@dataclass(frozen=True)
class StationaryLog:
    file: Path
    device: str
    still: bool

def load(source):
    """Leave exported CSV timestamps and motor flags intact."""
    log=isinstance(source,StationaryLog)
    p=Path(source.file if log else source)
    if p.stat().st_size>(8_000_000 if log else 512_000):
        raise ValueError('请选用一段独立复装的短记录。')
    if log:
        return callback(p.read_text(encoding='utf-8-sig'),source.device,still=source.still)
    if p.suffix.lower()=='.log':
        raise ValueError('请为日志提供 --device，并在确认整段静止后加 --confirm-still。')
    return magnet.stream_csv(p.read_text(encoding='utf-8-sig'))

def independent_windows(frames):
    spans=sorted(c.interval for c in frames if isinstance(c,TimedFrame))
    if any(a[1]>=b[0] for a,b in zip(spans,spans[1:])):
        raise ValueError('日志采样时间重叠。请使用三次独立拆装的记录。')
