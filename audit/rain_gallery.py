"""Build a local review page from unmodified first concepts and independent calibration data."""
import sys, json, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from measure import *
from studio.common import ROOT,read,digest,atomic,dump

d=ROOT/'jobs/rain-02'
notes=[
('底座显高','先定下蛙眼、托住水珠的荷叶和肚皮涟漪。用真屏幕作尺，首稿的颈缝以下多出约 11 mm。'),
('放大过头','屏幕占了太多位置，也被拉成了横椭圆。玻璃和底座用两种标尺反算，可以看出哪里失衡。'),
('调回圆屏','正面两处比例已经接近内核。侧面仍然探出去太多，整机也偏高。'),
('收低头顶','后脑保持饱满，压低冠部，让玻璃更接近 20°。投影里还有三个疑似麦孔暗点，玻璃前偏也很明显。'),
('调整重心','保留荷叶的挑檐，减少多余暗点。头身相对位置逐渐靠近硬件，前偏仍超过本次 8 mm 的初筛线。'),
('保留圆背','把侧面的下半身整体向前挪，维持头部体量和颈缝高度。正侧比例初检通过，选这张扩展成四视图。')]
all_views=[]
for i,key in enumerate('ABCDEF'):
    path=d/f'concept-{key}.png'
    report=read(d/f'intent/concept-{key}/report.json')
    assert digest(path)==report['sha256']
    with Image.open(path) as im:
        W,H=im.size; w=W//2
        rgb=np.array(im.convert('RGB'))
    a,b=rgb[:,:w],rgb[:,w:]
    ma,_=foreground(a);mb,_=foreground(b)
    sc=get_screen(a,ma)
    L,T,R,F=bbox(ma);l,t,r,f=bbox(mb)
    h=(F-sc['y'])/CENTER[2]
    s=(f-t)/report['height_mm']
    ax=w+center(mb,neck(b,mb)['row'])
    # Glass projection and neck are independently registered to the same floor.
    def pt(z):return (ax+(CENTER[1]-(z-CENTER[2])*sn/cs)*s,f-z*s)
    x1,y1=pt(CENTER[2]+D_GLASS/2*cs)
    x2,y2=pt(CENTER[2]-D_GLASS/2*cs)
    def fmt(p):return round(float(p),2)
    guides=f'''<ellipse cx="{sc['x']:.1f}" cy="{sc['y']:.1f}" rx="{D_GLASS*h/2:.1f}" ry="{D_GLASS*cs*h/2:.1f}"/>
<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}"/>
<path class="datum" d="M{L-14} {F-SEAM*h:.1f}H{R+14} M{l+w-14} {f-SEAM*s:.1f}H{r+w+14}"/>
<path class="axis" d="M{ax:.1f} {f:.1f}V{f-SEAM*s:.1f}"/>'''
    all_views.append(dict(key=key,title=notes[i][0],text=notes[i][1],box=f'0 0 {W} {H}',svg=guides,
                          stats=[fmt(report[k]) for k in ('screen_mm','base_by_screen_mm','height_mm','side_edge_angle','side_front_mm')],
                          ready=report['ready_for_views']))
assert [m['key'] for m in all_views if m['ready']]==['F']
assert digest(d/'concept.png')==digest(d/'concept-F.png')
pre=read(d/'precheck/preflight.json')
assert pre['passed']
assert (read(d/'precheck/side-observation.json')['estimate_y_mm'],read(d.parent/'rain-01/precheck/side-observation.json')['estimate_y_mm'])==(1.5975,5.072)
receipt=[]
for n,faces,vertices,file in [('01',1990996,1141372,'20261220162131_71892dfe.glb'),('02',1997690,1174853,'20261220170511_2ca2357a.glb')]:
    folder=d.parent/('rain-'+n)
    receipt.append(dict(job=folder.name,model='Tencent Hunyuan 3D Studio V3.6',mode='multiview 2M texture',observed_web_faces=faces,observed_web_vertices=vertices,
        name_seen_in_viewer=file,downloaded=False,assembly_verified=False,
        inputs={k:digest(folder/'precheck/views'/(k+'.png')) for k in ('front','back','left','right')}))
dump(d/'web-trial.json',dict(source='页面查看，未取得网格文件',jobs=receipt,balance_at_review=3,printed=False))
control=ROOT/'runs/rain-01-fit/four/front.png'
if control.exists():atomic(d/'local-control.png',control.read_bytes())
html=(ROOT/'audit/rain_gallery.template.html').read_text(encoding='utf8')
atomic(d/'index.html',html.replace('/*DATA*/[]',json.dumps(all_views,ensure_ascii=False)))
print('Wrote six stages, two web receipts and original links.')
