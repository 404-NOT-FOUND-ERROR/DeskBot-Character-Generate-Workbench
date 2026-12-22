"""Deterministic, single-image feedback. Does not paint, upload or require an agent."""
from studio.common import *
from pathlib import Path
import math
def feedback(report,side=None):
    lines=['输入第一张为当前四视图，第二张为 S17.png。请只修正下列画面约束，维持同一角色、姿态、表面分区与配色。']
    m=report.get('views',{})
    errors=report.get('errors',[])
    if errors:
        lines+=['检测未通过，先检查这几项。']+['· '+item for item in errors]
    base='正方形纯白 2×2 无字、无网格、无落影。左上正面，右上朝右，左下背面，右下朝左。每格完整，四周留至少 5% 白边。'
    lines.append(base)
    if 'front' in m and m['front'].get('screen') and report.get('projected_diameter_mm',0)>0:
        factor=55.152/report['projected_diameter_mm']
        if abs(factor-1.)>.045:
            lines.append('保持桌面与圆屏中心不动。正面黑色玻璃的直径调到当前的 %.1f%%。'%(100*factor))
    titles={'front':'左上正面','left':'右上朝右','back':'左下背面','right':'右下朝左'}
    for k,v in m.items():
        if v.get('coverage_at_1p6mm',1.)<.965:
            lines.append(titles[k]+'检查方向和缺口，补足包住灰色内核的体积，避免削薄后脑。')
        if abs(v.get('neck_z_est_mm',40.405)-40.405)>4.5:
            lines.append(titles[k]+'的颈缝按模板重新对齐，缝线保持水平。')
    if side and side.get('estimate_y_mm') is not None:
        offset=float(side['estimate_y_mm'])
        if abs(offset)>8 and len([a for a in side['view'].values() if a['detected']])==2:
            # Advisory amount, in image-plane units. Not a CAD correction.
            a,b=('左','右') if offset>0 else ('右','左')
            n=min(12,max(2,round(abs(offset)/152*100)))
            lines.append(f'仅修改右栏的两张侧面图，左栏的正背面外形、尺寸和位置不变。以底座为固定参照。右上格头部整体向{a}，右下格头部整体向{b}，各移动约单格宽度的 {n}%。保持头顶、侧脸和下巴一同移动，身体、手脚和躯干一律保持位置。')
            if offset>0:lines.append('侧面要明显看出后脑弧面超出底座后缘，下巴退到身体前缘后面一段。保留充分的头部厚度。')
        else:
            lines.append('头部相对底座的位置对齐模板，两侧保持相同的前后深度。')
        tilted=[v['angle_deg'] for v in side['view'].values() if v['detected'] and v.get('spread_mm',99)<3 and v.get('rows',0)>=60]
        if len(tilted)==2 and abs(sum(tilted)/2-20)>5 and abs(tilted[0]-tilted[1])<5:
            lines.append(f'当前两侧的玻璃边缘相对竖直方向约为 {round(sum(tilted)/2)}°，请调整到 20°。下巴比额头更向前，严格正侧视。')
    lines.append('侧视黑色玻璃相对竖直向后仰 20°，只露窄边。露出双麦与整个正面表情。背面只需留水平缝。扬声器和两处插拔区稍后统一开孔，各段装饰不可跨缝。')
    if report.get('paper'):
        from paper07 import suggestions
        lines.append(suggestions(report['paper']))
    return '\n'.join(lines)
