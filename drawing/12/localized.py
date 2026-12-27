"""Follow-up experiment in drawing/12 only. Convert measured faults to local redraw instructions."""
from pathlib import Path
from importlib import import_module
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from studio.common import atomic,read,digest,dump
cal=import_module('drawing.11.calibrate')
v=cal.v
np=cal.np

def ink(bgr):
    b,g,r=bgr
    if max(bgr)-min(bgr)<25:return '深色'
    if r>g*1.6 and r>b*1.35:return '红色'
    if b>g and b>r:return '蓝色'
    if g>r and g>b:return '绿色'
    return '有颜色的'

def explain(art,r):
    m=r['before']
    n=len(art)
    assert n==m['size'][1]
    s=n/v.N
    steps=[]
    for j,g in enumerate(m['gaps']):
        if g['rows'] or not g.get('overlap_runs'):continue
        here=[]
        for x0,x1 in g['overlap_runs']:
            band=art[g['best_y'],n*j+x0:n*j+x1]
            here.append(f"横向 {x0/n:.0%}～{x1/n:.0%} 的"+ink(np.median(band,axis=0))+'突出物')
        name=['左格正面','右格侧面'][j]
        steps.append(f"{name}，只按该格自己的宽度算，"+'、'.join(here)+'伸得太高了。')
    if steps:
        steps.append('只处理下半身最上方这些小装饰。把领口两边突出的结和飘带去掉，换成一条紧贴衣领的窄平带，上边缘水平。两格最宽处也必须干净分开。头部、黑窗、手里和脚边的物件原封不动。')
    if m.get('shifted') and min(m['shifted']['bore'])<.4:
        target=round((cal.WIDTH+4)*s)
        actual=round(cal.WIDTH*s*(1+m['window_width_error_pct']/100))
        steps.append(f'只修左格正面的黑色窗口。把黑窗从约 {actual} 像素宽扩大到 {target} 像素宽，直径增加约 {100*(target/actual-1):.0f}%。左右边缘各外扩 {round((target-actual)/2)} 像素，顶缘向上扩约同样的距离，下缘保持。10 点钟和 2 点钟位置要像图二黑色面板一样宽而圆润。做法是把紧贴黑窗的一圈厚装饰往外移、变窄，不能只抬走头顶小装饰。保留黑窗原有的整块深黑，无字，不画小孔。右格和两个底座的设计全部保留。')
    assert steps
    return '\n'.join(['请局部编辑第一张图。第二张仅作尺寸定位，保留第一张角色的所有艺术风格、身份、材质、颜色和镜头。']+steps+[
        f'白底横画幅 2:1，左正面、右正侧面朝右。两格从上往下约 {100*v.seam0/v.N:.1f}% 高处保留一条上下约 {round((cal.G1-cal.G0)*s)} 像素的纯白空隙，从最左到最右全程是白底。无连线、无文字、无辅助标记。保持桌面落地高度，整体不裁切。'])

def make(key):
    art=HERE/'raw'/(key+'.png')
    r=read(HERE/'results'/key/'report.json')
    assert r['route']=='redraw' and digest(art)==r['sha256'] and r['revision']==cal.REV
    text=explain(v.image(art),r)
    out=HERE/'input'/key
    atomic(out/'localized.txt',text)
    dump(out/'request.json',dict(stage='intent_only',reference_sha256=digest(v.base),
        input_sha256=digest(art),images=[f'../../raw/{key}.png','../../../08/feed/S17-front-profile.png'],
        native_mask=False,instructions=text))
    print(key,text)

if __name__=='__main__':
    for key in sys.argv[1:]:make(key)
