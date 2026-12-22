"""Read two projections of the first concept directly. No editing or rescaling of artwork.
This is a design screen, not a metrology report or a replacement for a four-view check."""
from measure import *
from view_order import inspect_flank
from scipy.stats import theilslopes
from intent_prompt import tell_brief
def probe(path):
    im=Image.open(path)
    if im.width*im.height>36_000_000:raise ValueError('图片尺寸过大')
    if not 1.82<=im.width/im.height<=2.18 or im.height<380:raise ValueError('需要白底 2:1 双联意向图，左格正面，右格朝右侧面。')
    rgb=np.asarray(im.convert('RGB'))
    w=im.width//2
    a,b=rgb[:,:w],rgb[:,w:]
    ma,fa=foreground(a);mb,fb=foreground(b)
    sc=get_screen(a,ma)
    if not sc:raise ValueError('左格未定位黑玻璃，请检查遮挡、透视和正面位置。')
    na=neck(a,ma);nb=neck(b,mb)
    L,T,R,F=bbox(ma);l,t,r,f=bbox(mb)
    h=(F-sc['y'])/CENTER[2]
    if h<=0:raise ValueError('玻璃与落地关系无效')
    est=sc['width']/h;H=(F-T)/h
    base=(F-na['row'])*D_GLASS/sc['width']
    s=(f-t)/H
    ax=center(mb,nb['row'])
    z=(f-np.arange(len(mb)))/s
    rows=np.where((z>=52)&(z<=88))[0]
    x=b.shape[1]-1-mb[rows,::-1].argmax(1)
    y=(x-ax)/s
    slope,intercept,*_=theilslopes(y,z[rows])
    residual=np.percentile(np.abs(y-slope*z[rows]-intercept),90)
    offset=np.median(y-(CENTER[1]-(z[rows]-CENTER[2])*sn/cs))
    tilt=-np.rad2deg(np.arctan(slope))
    v,u=np.indices(ma.shape); dx=(u-sc['x'])/(sc['width']/2);dy=(v-sc['y'])/(sc['height']/2)
    rim=(np.hypot(dx,dy)>1.022)&(np.hypot(dx,dy)<1.12)&(dy<-.23)
    c,ids,stats,pos=cv2.connectedComponentsWithStats(np.uint8((a.mean(axis=2)<132)&rim),8)
    dots=[list(map(int,pt)) for block,pt in zip(stats[1:],pos[1:]) if 0.004<min(block[2:4])/sc['width'] and max(block[2:4])/sc['width']<.047 and block[4]>.00004*sc['width']**2 and block[4]>.42*block[2]*block[3] and min(block[2:4])>=.57*max(block[2:4])]
    issues=[];warn=[]
    if abs(est/D_GLASS-1)>.07:issues.append(f'调整玻璃宽度约 {(D_GLASS/est-1)*100:+.0f}%，屏幕中心不动')
    if abs(sc['aspect']-cs)>.067:issues.append('把玻璃修成接近正圆的竖向轻微压缩形，高宽比约 0.94')
    if abs(base-SEAM)>4:issues.append(f'按玻璃定标，躯干估高 {base:.1f} mm，颈缝以下高度目标为 {SEAM:.1f} mm')
    if H>140 or H<101:issues.append(f'按屏心定标估高 {H:.1f} mm，请调整头顶体量，目标 121–136 mm')
    if min(na['contrast'],nb['contrast'])<P['min_neck_score'] or abs((f-nb['row'])/s-SEAM)>5.5:issues.append('明确两格颈缝，正侧对齐')
    if min(L,T,w-R,len(a)-F,l,t,b.shape[1]-r,len(b)-f)<2 or max(fa['components'],fb['components'])>2:issues.append('主体完整入画，各部分有连续的根部')
    if abs(s/h-1)>.05:issues.append('正侧视图统一标尺')
    if residual>1.45:warn.append('侧面直边无法可靠确认，需要检查真实倾角')
    else:
        if abs(tilt-20)>6:issues.append('右格只露屏幕薄边，顶端向左倾 20°')
        if abs(offset)>8:issues.append('下半身固定，右格头部整体向'+('左后' if offset>0 else '右前')+f'约 {round(abs(offset)*s/w*100)}% 格宽，保留后脑深度')
    if len(dots)!=2 or sum(u<sc['x'] for u,v in dots)!=1:warn.append(f'上边框检出 {len(dots)} 处疑似暗点，双麦以 S17 坐标为准，重新出图时去除多余点')
    return dict(screen_mm=est,screen_ratio=sc['aspect'],height_mm=H,base_by_screen_mm=base,neck_by_center_mm=(F-na['row'])/h,
                side_height_mm=(f-t)/h,side_front_mm=offset,side_residual_mm=residual,side_edge_angle=tilt,top_rim_dark_spots=dots,
                drawing_targets=dict(screen=D_GLASS,neck=SEAM,screen_center=CENTER[2],side_center=CENTER[1]),
                limits='两种标尺用于检查比例是否自洽。正面按屏心与桌距估屏宽，按玻璃直径估底高。侧面取衣身下部中轴和外边缘，仅作估算。暗点不是实孔。',errors=issues,warnings=warn)
def report(path,dest=None):
    path=Path(path)
    try:rec=probe(path)
    except (ValueError,IndexError,OSError) as e:rec=dict(errors=[str(e)],warnings=[])
    rec.update(source=path.name,sha256=digest(path),ready_for_views=not rec['errors'],physical_verified=False)
    d=Path(dest or path.parent/'intent'/path.stem)
    dump(d/'report.json',rec)
    atomic(d/'advice.txt','以原图为第一参考，保持角色、配色与体块，用 S17.png 上排复核，只修正下列问题。\n'+'\n'.join(rec['errors']+rec['warnings'])+'\n'+tell_brief())
    return rec
if __name__=='__main__':
    for p in sys.argv[1:]:
        r=report(p); print(r['source'],r['ready_for_views'],{k:round(float(v),2)for k,v in r.items() if k.endswith('_mm') or k.endswith('_angle')},r['errors'],r['warnings'])
