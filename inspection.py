"""Browser-local inspection of calibrated views and the real projected mesh silhouettes.
The PNG files remain unmodified. All contours are computed in the fixed S17 camera frame."""
from studio.common import *
from html import escape as esc
import math,cv2
from PIL import Image
from measure import X0,Z0,PPM,SIZE,CENTER,D_GLASS,VIEWS,AXIS,SEAM,envelope
from scipy.ndimage import binary_fill_holes
DIRECTIONS={'front':'正面','left':'朝右侧面','back':'背面','right':'朝左侧面'}
def contours(mask):
    paths=[]
    for curve in cv2.findContours(np.uint8(mask),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
        a=cv2.approxPolyDP(curve,.62,True).reshape(-1,2)
        if len(a)<3:continue
        paths.append('M'+' '.join('%d,%d'%tuple(q) for q in a)+'Z')
    return ''.join(paths)
def project(k,p):
    axis,sign=AXIS[k]
    return X0+sign*p[axis]*PPM,Z0-p[2]*PPM
def hardware(k):
    guide=read(ROOT/'guides/anchors.json')
    frame=guide['frame'];guards=guide['keep_out']
    pts=[]
    unit=np.asarray(frame['axes'])
    for t in np.linspace(0,2*np.pi,141):
        p=CENTER+(unit[0]*np.cos(t)+unit[1]*np.sin(t))*D_GLASS/2
        pts.append(project(k,p))
    rim='<path class="glass" d="M'+' '.join('%.2f,%.2f'%p for p in pts)+'Z"/>'
    if k=='front':
        for mic in frame['mic']:
            u,v=project(k,mic['origin'])
            rim+=f'<circle class="mic" cx="{u:.3f}" cy="{v:.3f}" r="6"/>'
    if k=='back':
        rim=''
        u,v=project(k,guards['speaker']['center'])
        rim+=f'<circle class="glass" cx="{u:.3f}" cy="{v:.3f}" r="{guards["speaker"]["radius"]*PPM:.3f}"/>'
        for name in ['head_io','base_io']:
            j=guards[name];w=j['width']*PPM
            lo,hi=j['range_z']
            x=project(k,j['center'])[0]-w/2
            rim+=f'<rect class="glass" x="{x:.3f}" y="{Z0-hi*PPM:.3f}" width="{w:.3f}" height="{(hi-lo)*PPM:.3f}" rx="6"/>'
    y=Z0-SEAM*PPM
    return f'<g class="guards"><path class="bound" d="{contours(envelope(k))}"/><path class="neck" d="M18 {y:.2f} H{SIZE-18}"/>{rim}</g>'

def pct(v):return f'{v*100:.2f}%'
def item(d,k,rec,mesh):
    with Image.open(d/'views'/(k+'.png')) as f:w,h=f.size
    view=rec['views'][k]
    a=f'<figure><div class="art"><img src="views/{k}.png" width="{w}" height="{h}" alt="{DIRECTIONS[k]}原稿">'
    if 'px_to_camera' in view:
        t=np.asarray(view['px_to_camera'])
        assert t[0][1]==t[1][0]==0 and t[0][0]>0 and t[1][1]>0
        a+=f'<svg viewBox="0 0 {w} {h}" aria-label="投影检查"><g transform="matrix({1/t[0,0]} 0 0 {1/t[1,1]} {-t[0,2]/t[0,0]} {-t[1,2]/t[1,1]})">'
        a+=hardware(k)
        if mesh:
            for label,path in mesh.items():
                with np.load(path) as data:outline=contours(binary_fill_holes(data[k]))
                a+=f'<path class="{label} layer" d="{outline}"/>'
        a+='</g></svg>'
    a+='</div><figcaption><b>'+DIRECTIONS[k]+'</b>'
    if 'coverage_at_1p6mm' in view:
        a+='<span>容差后覆盖 '+pct(view['coverage_at_1p6mm'])+'</span><p>直接覆盖 '+pct(view['coverage'])+' · 颈线高度 %.2f mm</p>'%view['neck_z_est_mm']
    else:a+='<span>待校准</span>'
    return a+'</figcaption></figure>'
def build(d,role,rec,side=None,output=None):
    d=Path(d);title=esc(str(role.get('title','新愿望')));wish=esc(str(role.get('wish','')))
    valid=bool(rec.get('passed'))
    views=rec.get('views',{})
    mesh={};verdict='预检通过，等待三维验证' if valid else '需修订画稿，未发起推理'
    notes=[esc(str(e)) for e in rec.get('errors',[])+rec.get('warnings',[])]
    detail=''
    if output is not None:
        output=Path(output)
        meta=read(output/'manifest.json')
        if not (valid and meta['geometry_validated'] and meta['projection_validated']):raise ValueError('该模型未通过检查')
        origin=output.parents[1]
        assert read(origin/'preflight.json')['views']['front']['sha256']==rec['views']['front']['sha256']
        assert meta['design_id']==rec['views']['front']['sha256'][:16]
        assert all(digest(d/'views'/(k+'.png'))==digest(origin/'views'/(k+'.png')) for k in VIEWS)
        verdict='数字制壳通过，实机待验'
        mesh={'four':origin/'four/raw_maps.npz','final':output/'projection.npz'}
        if (origin/'external.json').is_file():
            raw=read(origin/'four/fit.json')
            assert raw['source_sha256']==read(origin/'external.json')['source']['sha256']
            series=[raw['comparison']]
            headings='<th>导入原模与画稿</th>'
            notes.append('仅导入外部四视图原模。未运行本机单图生成。')
        else:
            mesh['one']=origin/'one/raw_maps.npz'
            comparison=read(origin/'comparison.json')['reports']
            series=[comparison[k]['comparison'] for k in ('one','four')]
            headings='<th>单图与画稿</th><th>四图与画稿</th>'
        fit=read(output/'fidelity.json')
        rows=[]
        for k in [*VIEWS,'mean']:
            scores=[a['mean'] if k=='mean' else a['silhouette'][k] for a in [*series,fit['target_to_assembly']]]
            median='—' if k=='mean' else ('%.2f mm'%fit['raw_to_assembly'][k]['median_depth_change_mm'])
            rows.append('<tr><td>'+DIRECTIONS.get(k,'四向均值')+'</td>'+''.join('<td>'+pct(v)+'</td>' for v in scores)+'<td>'+median+'</td></tr>')
        detail='''<section><h2>轮廓和深度分开看</h2><div class="wrap"><table><thead><tr><th>角度</th>'''+headings+'''<th>装配与画稿</th><th>原模到装配的深度变化中位数</th></tr></thead><tbody>'''+''.join(rows)+'''</tbody></table></div>
<p class="note">各版本在同一相机和同一毫米坐标下进行正交投影，轮廓分数为填洞后的交并比。深度取两版都可见的位置，比较沿视线碰到的首个表面，包含真屏幕、声孔和接插件的影响。这里不评价颜色相似度。</p></section>'''
    if side and side.get('estimate_y_mm') is not None:
        val=side['estimate_y_mm']
        notes.append('从可见玻璃边缘估计，侧面沿前后方向相对硬件偏移 %+.2f mm。正值靠前，负值靠后。该项只用于修图提示。'%val)
    if valid:
        notes.append('圆屏估算直径 %.2f mm，内核玻璃直径 55.152 mm。外形总高约 %.2f mm。'%(rec['projected_diameter_mm'],rec['height_mm']))
    tabs=[('ink','原图'),('data','硬件参考')]
    if 'one' in mesh:tabs.append(('one','单图原模'))
    if mesh:tabs.extend([('four','四图原模' if 'one' in mesh else '导入原模'),('final','最终装配')])
    selected='final' if mesh else ('data' if valid else 'ink')
    controls=inputs=''
    for k,label in tabs:
        check=' checked' if selected==k else ''
        inputs+=f'<input id="viz-{k}" type="radio" name="viz"{check}>'
        controls+=f'<label for="viz-{k}">{label}</label>'
    css='''
    article{position:relative}article>input{position:absolute;left:2px;width:1px;height:1px;opacity:0}
    .strip{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 20px}
    .strip label{font-size:14px;border:1px solid #acc5bc;padding:7px 16px;border-radius:30px;cursor:pointer}
    .box{display:grid;grid-template-columns:repeat(2,1fr);gap:15px}
    figure{background:#fff;border:1px solid #d9e2df;border-radius:16px;overflow:hidden}
    .art{position:relative}.art img{width:100%;height:auto;border-radius:0}
    .art svg{position:absolute;inset:0;width:100%;height:100%;fill:none;pointer-events:none}
    .bound{fill:#08958f13;stroke:#0d8f82;stroke-width:2.4}.glass,.mic{stroke:#ec793b;stroke-width:3.3}
    .mic{fill:#fcf3cf}.neck{stroke:#7c4991;stroke-width:2.3;stroke-dasharray:7 4}
    .guards,.layer{display:none}.layer{stroke-width:3.5;fill:none;stroke:#d85037;stroke-linecap:round;stroke-linejoin:round}
    .layer.four{stroke:#1d769b}.layer.final{stroke:#157968}
    #viz-data:checked~.box .guards,#viz-one:checked~.box .one,#viz-four:checked~.box .four,#viz-final:checked~.box .final{display:block}
    figcaption{margin:0;padding:10px 15px 13px;border-top:1px solid #e6e6de}
    figcaption b{font-size:16px}figcaption span{margin-left:12px;color:#285857}
    figcaption p{margin:3px 0 0;font-size:13px}.fail{color:#a9411a}
    @media(max-width:650px){.box{grid-template-columns:1fr}.strip label{padding:6px 11px}}
    '''
    for k,label in tabs:
        css+=f'#viz-{k}:checked~.strip [for=viz-{k}]{{background:#154a48;color:white;border-color:#154a48}}#viz-{k}:focus-visible~.strip [for=viz-{k}]{{outline:3px solid #bd622b}}'
    tiles=''
    if set(views)==set(VIEWS):
        tiles=''.join(item(d,k,rec,mesh) for k in VIEWS)
    intro='切换参考层查看画稿。绿色为内核保护轮廓，紫色虚线是颈缝。橙线在正面标出玻璃和双麦，在侧面标出倾角，在背面标出扬声器和接口。'
    if mesh:intro+='切换到模型时，线条显示对应版本真实网格的外轮廓。'
    if not valid and not rec.get('pixels_per_mm'):intro='没有足够的校准依据。请按下方提示修订，重新预检后再比较硬件。'
    button='<a href="revision-brief.txt">读取本次修图建议</a>' if (d/'revision-brief.txt').exists() else ''
    body=f'''<!doctype html><html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · 四视图检查</title>
<style>{(ROOT/'release/book.css').read_text(encoding='utf8')}{css}</style></head>
<body><header><b>WISH LAB &nbsp; / &nbsp; S17 &nbsp; / &nbsp; VIEW CHECK</b>{button}</header>
<main><h1>{title}的四视图</h1><p>{wish}</p><div class="notice"><b class="{'' if valid else 'fail'}">{verdict}</b>
<ul>{''.join('<li>'+t+'</li>' for t in notes)}</ul></div><p>{intro}</p>
<article>{inputs}<div class="strip">{controls}</div><div class="box">{tiles}</div></article>
<p class="note">四格来自原始输入，叠加线在浏览器内独立显示。绿色硬件参考用最小外套凸包的投影，不能据此判断内部立体空间。覆盖率按直接投影或约 1.6 mm 容差分别计算。屏幕与接口的位置以 S17 三维坐标和实测为准。</p>{detail}
</main><footer>本地计算，未连接打印机。手册和试制件应整套核对。</footer></body></html>'''
    return atomic(d/'index.html',body)
if __name__=='__main__':
    import sys
    folder=ROOT/'runs'/safe_id(sys.argv[1])
    side=folder/'side-observation.json'
    print(build(folder,read(folder/'role.json'),read(folder/'preflight.json'),read(side) if side.exists() else None,Path(sys.argv[2]) if len(sys.argv)>2 else None))
