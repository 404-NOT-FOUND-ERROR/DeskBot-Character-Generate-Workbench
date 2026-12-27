"""Standalone projection report. No remote fonts or dependencies, works with file://."""
from studio.common import atomic
from studio.turnaround import LABEL
from html import escape

def shape(row):
    def lines(name,ink):
        def poly(points):
            s=' '.join(f'{x*1000:.2f},{y*1000:.2f}' for x,y in points)
            return '<polygon points="'+s+'"/>'
        return '<g fill="'+ink+'" stroke="'+ink+'" stroke-width="4" fill-opacity=".09">'+''.join(map(poly,row[name]))+'</g>'
    return ('<svg viewBox="0 0 1000 1000" aria-label="轮廓对照">'+
         '<g class="source">'+lines('source_lines','#128379')+'</g><g class="model">'+lines('model_lines','#d16a25')+'</g></svg>')

def trace_page(path,rec,note):
    name='装配回投' if rec['stage']=='assembly' else '原模回投'
    items=[]
    for k,row in [('holdout',rec['holdout'])]+list(rec['orthos'].items()):
        score=row.get('oblique_iou',row.get('iou'))
        title=LABEL.get(k,'右前 45°')
        items.append(f'''<figure><header>{title} <b>{score:.1%}</b></header>{shape(row)}
<figcaption>头 {row["head"]:.1%}　衣身 {row["body"]:.1%}</figcaption></figure>''')
    tag='通过' if rec['passed'] else '暂停'
    warning='' if rec['holdout']['true_held_out'] else '此模型由外部导入，远端采用的输入视图未知。'
    return atomic(path/'projection-review.html',f'''<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{name} · S17</title>
<style>body{{font:16px/1.7 system-ui;color:#183c39;margin:auto;max-width:1300px;padding:4vw;background:#f6f4ed}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:12px}}
figure{{margin:0;padding:12px;background:white;border-radius:16px}}b{{float:right}}svg{{display:block;width:100%}}
p{{white-space:pre-line}}label{{margin-right:2em}}figcaption,small{{color:#476966}}
#x:not(:checked)~section .source,#y:not(:checked)~section .model{{display:none}}</style>
<small>DESKBOT　 /　S17　 /　 {rec["submitted"][:16]}</small><h1>{name}　·　{tag}</h1>
<p>{escape(note)}</p><input type="checkbox" id="x" checked><label for="x" style="color:#09776d">参考轮廓</label>
<input type="checkbox" id="y" checked><label for="y" style="color:#ad531c">回投轮廓</label>
<section>{''.join(items)}</section><p>四面平均重合 {rec["mean"]:.1%}　·　最差一面 {rec["worst"]:.1%}　·　最大外沿 P95 {rec["max_p95_mm"]:.2f} mm</p>
<p>重合度为投影轮廓的交并比。右前意向不参与对位。{warning}这些数字只描述大形，浮雕、手势和涂装还需看真实网格。</p>
<a href="projection-audit.json">核对原始测量</a></html>''')

def side_room(plate):
    """Measure spare profile width, never infer a real clearance from a silhouette."""
    from studio.turnaround import boxes,core_masks,MM,N,SPEC,spans
    from measure import foreground
    import numpy as np
    pics=boxes(plate);rows={}
    samples=slice(SPEC['desk']-30*MM,SPEC['desk']-9*MM)
    for k,i in (('left',1),('right',3)):
        _,envelope=core_masks()[i]
        actual,_=foreground(pics[k])
        l,r=spans(actual[samples]);a,b=spans(envelope[samples])
        front=(r-b if i==1 else a-l)/MM
        rows[k]=dict(depth=round(float(np.median((r-l)/MM)),2),front=round(float(np.median(front)),2),
                     lower=round(float(np.percentile(front,20)),2))
    # A warning for figures carrying something. Simple, smooth cocoons remain valid.
    low=min(item['lower'] for item in rows.values())
    tip='胸前造型空间紧。若有持物或手势，只加厚毯边或前爪，同时核对 45° 原始宽度。' if low<4 else ''
    return dict(profiles=rows,tip=tip,band_mm=[9,30],warning_only=True)

def profile_deviation(rec):
    """Signed silhouette excess per side of the held-out reference. Ignore contour interiors."""
    import numpy as np
    rays=np.linspace(.1,.9,401)
    def limits(lines):
        left=np.full(len(rays),np.inf);right=np.full(len(rays),-np.inf)
        for line in lines:
            for (x,y),(u,v) in zip(line,line[1:]+line[:1]):
                if abs(v-y)<1e-8:continue
                hit=(rays>=min(y,v))&(rays<max(y,v))
                t=x+(u-x)*(rays[hit]-y)/(v-y)
                left[hit]=np.minimum(left[hit],t);right[hit]=np.maximum(right[hit],t)
        return left,right
    s=rec['holdout']
    a,b=limits(s['source_lines']);c,d=limits(s['model_lines'])
    good=np.isfinite(a)&np.isfinite(c)
    out={}
    for band,start,end in [('head',.20,.58),('body',.69,.86)]:
        use=(rays>=start)&(rays<=end)&good
        if not use.any():continue
        center=(c[use]+d[use]-a[use]-b[use])*.5
        size=(d[use]-c[use])/(b[use]-a[use]).clip(min=.01)-1
        out[band]=dict(offset_pct=round(float(np.median(center))*100,2),
                       width_pct=round(float(np.median(size))*100,2))
    return out

def feedback(rec):
    msg=[]
    shift=profile_deviation(rec)
    for k,title in [('head','头部'),('body','衣身')]:
        if k not in shift:continue
        r=shift[k];width=r['width_pct'];delta=r['offset_pct']
        if abs(width)>7:
            msg.append(f"右前回投的{title}比原意向偏{'宽' if width>0 else '窄'}约 {abs(width):.1f}%，请核对正面宽度和两侧纵深。")
        if abs(delta)>2.3:
            msg.append(f"右前回投的{title}中心向{'右' if delta>0 else '左'}偏了画幅的 {abs(delta):.1f}%，请核对该处相对转轴的位置。")
    return '\n'.join(msg)

def diagonal(plate,hero):
    """Prior to any model generation, estimate projected width from two pairs of 2D spans.
    Solve the tangent condition for an elliptical section at 22 scan heights. No geometry
    is exported or passed to Hunyuan. Discrete appendages need not be elliptical.
    """
    import numpy as np
    from studio.common import read,digest
    from studio.turnaround import boxes,MM,N,SPEC,spans,intent_window
    from studio.reprojection import intended_shape
    from measure import foreground
    g=read(intent_window.GEOM);P=np.array(g['camera']['P']);n=g['size']
    z=np.arange(8.,30.)
    row=np.rint(SPEC['desk']-z*MM).astype(int)
    def sample(img,flip):
        mask,_=foreground(img)
        a,b=spans(mask[row,::-1] if flip else mask[row])
        if np.min(b-a)<=0:raise ValueError('衣身采样行不完整。')
        return np.array([((a+b)/2.-N/2.)/MM,(b-a)/(2.*MM)])
    f=boxes(plate)
    x,r=(sample(f['front'],True)+sample(f['back'],False))*.5
    y,s=(sample(f['left'],False)+sample(f['right'],True))*.5
    u,v,w=P@np.array([x,y,z,np.ones_like(x)])
    a=w*w-(r*P[2,0])**2-(s*P[2,1])**2
    b=u*w-P[0,0]*P[2,0]*r*r-P[0,1]*P[2,1]*s*s
    c=u*u-(r*P[0,0])**2-(s*P[0,1])**2
    expected=np.sqrt(np.clip(b*b-a*c,0,None))*2./a
    idx=np.rint(v/w).astype(int)
    errors=[]
    for im in intended_shape(hero,n):
        l,h=spans(im[idx])
        m=h-l
        if not np.all(m>0):return dict(available=False,tip='意向衣身超出采样范围，需要目视核对。')
        errors.append(round(100.*float(np.median(expected/m-1.)),2))
    return dict(available=True,method='elliptical_span',band_mm=[8,29],width_pct=errors[1],dark_thresholds_pct=errors,
        width_px=round(float(np.median(expected)),1),size=n,calibration=digest(intent_window.GEOM),
        tip='按两对正交轮廓估算，衣身右前宽度和原意向差异较大。请核对两侧体积与正面宽度。' if abs(errors[1])>15 else '',
        warning_only=True)
