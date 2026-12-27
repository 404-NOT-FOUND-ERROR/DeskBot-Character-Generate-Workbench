"""S17 original four-view guide + raw pixel check. No services, manual coordinates or edits."""
from studio.common import ROOT, read, dump, atomic, digest
from pathlib import Path
from contextlib import contextmanager
from threading import RLock
import json, shutil, subprocess, os
HERE=ROOT/'drawing/07'
PLATE=HERE/'plates'
VIEWS={'front':'左上正面','left':'右上朝右','back':'左下背面','right':'右下朝左'}
_profile_lock=RLock()
@contextmanager
def ports_in_geometry(enabled=True):
    """07 has a closed rear wall in the artwork. Only the physical port volumes matter.
    Preserve the old image observation as evidence, never mistake painted dots for holes.
    Called in the single-job worker. Restore the legacy detector even on exception.
    """
    evidence={'policy':'rear_ports_after_boolean','stage':'sight_and_clearance','detected_pattern':None}
    if not enabled:
        yield None
        return
    import measure
    with _profile_lock:
        old=measure.rear_clue
        def decoration(rgb,mask):
            evidence['detected_pattern']=old(rgb,mask)
            return None
        measure.rear_clue=decoration
        try:yield evidence
        finally:measure.rear_clue=old

def measure_views(sheet,out,enabled=True):
    from measure import measure
    with ports_in_geometry(enabled) as observation:
        rec=measure(sheet,out)
    if observation is not None:
        rec['rear_processing']=observation
        rec['warnings']=[s for s in rec['warnings'] if not s.startswith('背面出声阵列不可测')]
        rec['warnings'].append('背面图案仅作造型参考。按内核布尔开孔后复核声道、接口与按键。')
        dump(out/'preflight.json',rec)
    return rec
RULES=('附上角色意向图、S17.png 和 S17-keep.png。以 S17.png 的真实正交投影为底图，四个方向都重新画。'
       '参考图的深绿区域是正面空窗，包含玻璃、窄框和双麦区域，橙线是四面头身缝。保留这些区域的位置、大小和轮廓。请勿把色标画出来。'
       '正面沿最外沿合成整块纯深色空窗，不画独立边框、孔洞或五官。侧面与背面只留一条水平贯通的白缝。其余区域可自由包裹，允许外扩，无需画背面的喇叭孔、接头与螺钉，后续按实机开孔。'
       '若工具具备独立的透明蒙版输入，可将 S17-mask.png 只用于同尺寸 S17.png。透明可画，不透明保留。普通参考接口只用前述参考图。')
LAYOUT=('正方形 2×2，纯白底，无字、无边线、无落影、四周留白。左上正面、右上朝右、左下背面、右下朝左。各格严格正交，同一角色、同一比例、同一桌面线。'
        '沿用内核模板，单格高宽等效 152 毫米。屏心位于单格宽 49.84%、高 43.58%，按前框外缘确定空窗宽度，两侧完整留空。'
        '每格缝中心在距格顶 64.86% 处，白缝约占单格高度 0.54%，桌面在 91.45%。两臂、帽檐或花瓣不得跨缝。'
        '左右侧视时，前框上端后仰 20°，屏心比底座中轴向前约单格宽的 8.52%。允许帽檐适度前探。额头和后脑都要饱满。'
        '细节应有实体厚度和宽根，避免细片、悬空和分离零件。保持整套新衣的主轮廓，不加胸章、铭牌或外露磁铁。')
def attach(d):
    d=Path(d)
    table=read(PLATE/'record.json')
    files={'S17.png':'original.png','S17-keep.png':'preview.png','S17-mask.png':'mask.png','S17-input.png':'input.png'}
    for dest,name in files.items():
        if digest(PLATE/name)!=table['files'][name]:raise ValueError('投影文件需要复核 '+name)
        shutil.copyfile(PLATE/name,d/dest)
    dump(d/'paper-07.json',{'ref':table,'sheets':files,'mode':'four','nativeMaskRequired':False})
    return d
def analyze(src):
    node=shutil.which('node') or Path(os.environ.get('ProgramFiles','C:/Program Files'))/'nodejs/node.exe'
    if not Path(node).is_file():raise ValueError('缺少 Node.js，四面原图检查暂不可用。')
    p=subprocess.run([str(node),str(HERE/'check.cjs'),str(src)],cwd=ROOT,timeout=70,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                     encoding='utf8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode:raise ValueError('四面原图检查失败。'+p.stderr[:240])
    return json.loads(p.stdout)
def mark(d,out,record):
    if not (d/'paper-07.json').is_file():return record
    info=analyze(d/'sheet.png')
    info['source_sha256']=digest(d/'sheet.png')
    dump(out/'paper.json',info)
    record['paper']=info
    for issue in info['issues']:
        for k,t in VIEWS.items():issue=issue.replace(k,t)
        record['errors'].append(issue)
    for line in info.get('advice',[]):
        record['warnings'].append(line)
    record['passed']=record.get('passed',False) and not record['errors']
    dump(out/'preflight.json',record)
    return record
def suggestions(info):
    if not info:return ''
    notes=['按真实投影比对四面。优先保持已经正确的部分。']
    for k,row in info.get('views',{}).items():
        s=VIEWS[k]
        if not row['fullGap']:notes.append(s+'将遮挡处移回所属部件，留一条水平、完全贯通的白缝。')
        elif row['apparentGapMm']>2.1:notes.append(s+'收拢悬空的上下两段。')
        elif abs(row['centerDeltaMm'])>1.5:notes.append(s+'把缝向'+('上' if row['centerDeltaMm']>0 else '下')+'移约 '+str(round(abs(row['centerDeltaMm'])/152*info['cellSize']))+' 像素。')
    return '\n'.join(notes+info.get('advice',[])+[LAYOUT])
