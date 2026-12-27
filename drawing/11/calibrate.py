"""S17 intent registration: measure untouched sources, solve, then remeasure rendered bytes."""
from pathlib import Path
from importlib import import_module
import json, os, sys, subprocess, tempfile
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from studio.common import atomic,dump,read,digest,signature
v=import_module('drawing.10.verify')
L=read(HERE/'limits.json')
N=v.N
G0,G1=map(round,v.R['seam_y_px'])
RISE=max(0,G0-round(v.src['target_shell_seam_interval_y_px'][0]))
PPM=v.R['px_per_mm']
FOOT=v.R['table_y_px']
WIDTH=v.R['outer_bezel_span_px'][0]
TILT=v.R['tilt_deg']
REV=signature([L,digest(HERE/'place.cjs'),digest(Path(__file__)),digest(Path(v.__file__)),
               v.job,v.src,v.bores,v.rim,digest(v.truth)])
class Invalid(ValueError): pass

def checked_png(path):
    if path.stat().st_size>64*1024**2: raise Invalid('请导入 64 MB 以内的原始 PNG。')
    with Image.open(path) as im:
        if im.format!='PNG' or getattr(im,'n_frames',1)!=1 or im.mode not in ('RGB','RGBA'):
            raise Invalid('请用不透明的 RGB 正侧双视图 PNG。')
        if im.width!=2*im.height or not 480<=im.height<=2304:
            raise Invalid('需要 2:1 横图，左正面、右格朝右，每格边长 480 至 2304 像素。')
        if im.mode=='RGBA' and im.getextrema()[3]!=(255,255):
            raise Invalid('画面有透明区域，请导出实白背景。')
    raw=v.image(path)
    n=len(raw)
    for tile in (raw[:,:n],raw[:,n:]):
        border=np.concatenate([tile[0],tile[-1],tile[:,0],tile[:,-1]])
        if np.quantile(border.min(1),.01)<230: raise Invalid('白底四周需留白，主体不可贴边或裁切。')
        if v.floor(tile.min(2),np.ptp(tile,axis=2))[1] is None:
            raise Invalid('其中一格缺少可辨认的角色，请补齐正面和右向侧面。')
    return raw

def gap_cut(tile,record):
    """Only remove empty rows. Retain even the tiny tip of a clasp with the lower part."""
    if record['mid'] is None: return None
    y=record['best_y']
    ch=tile.min(2)
    if record['rows']:
        lo,hi=y,y+1
        while lo>0 and ch[lo-1].min()>210: lo-=1
        while hi<len(tile) and ch[hi].min()>210: hi+=1
        return lo,hi,'blank'
    # A near-white boundary can have a handful of antialiased colored pixels. Strong bridges fail.
    bad=ch[y]<=210
    if bad.mean()>L['small_edge_fraction'] or not bad.any(): return None
    if y==0 or y+1>=len(tile) or ch[y,bad].min()<125: return None
    if np.any((ch[y-1,bad]<170)&(ch[y+1,bad]<170)): return None
    # An antialiased colored tip belongs to the more strongly colored piece.
    # If both sides have comparable ink there is no safe cut.
    above,below=(float(ch[t,bad].mean()) for t in (y-1,y+1))
    if abs(above-below)<30: return None
    cut=y if below<above else y+1
    return cut,cut,'edge'

def side_excess(side,tilt,s):
    # Test for large decorations in FRONT of the lower screen separately from the fitted dark edge.
    rows=np.arange(round((v.cy-42)*s),round((v.cy+104)*s))
    x=side.shape[1]*2-np.argmax(side[rows].min(2)[:,::-1]<201,axis=1)
    line=tilt['at_glass_center_x']+(rows+.5-v.cy*s)*np.tan(np.deg2rad(tilt['deg']))
    return round(float(np.percentile(np.maximum(0,x-line),90)/(PPM*s)),2)

def obstruction(win,X,Y,k):
    x=(np.arange(len(win))+.5-X)*k
    y=(np.arange(len(win))+.5-Y)*k
    oval=(x[None,:]/v.rx)**2+(y[:,None]/v.ry)**2<=1
    half,deep=np.array(L['top_allowance_mm'])*PPM
    flexible=(np.abs(x)[None,:]<=half)&(y[:,None]<=-v.ry+deep)
    missing=oval&~win
    return {'outside_px':int((missing&~flexible).sum()),'pct':round(float(100*missing.sum()/oval.sum()),3)}

def source_gates(raw,a):
    n=len(raw);s=n/N
    errors=[];cuts=[]
    pair=[raw[:,:n],raw[:,n:]]
    for j,(name,g) in enumerate(zip(('正面','侧面'),a['gaps'])):
        cut=gap_cut(pair[j],g);cuts.append(cut)
        if g['mid'] is None: errors.append(name+'没有可辨认的头身缝，请把头和衣领分开。')
        elif not cut: errors.append(name+'有装饰或大块阴影跨缝，请把它收回头部或底座一侧。')
        elif abs(g['mid']/s-v.seam0)>L['raw_seam_shift_mm']*PPM:
            errors.append(name+'头身分界高度偏移过大，按底图重画。')
        elif cut[1]-cut[0]>L['seam_max_mm']*PPM*s: errors.append(name+'头身白缝过宽，请按底图收窄。')
    w=a['window_width_error_pct']
    if abs(w)>L['scale_change_pct']: errors.append('窗口'+('偏大' if w>0 else '偏小')+f'约 {abs(w):.0f}%，恢复底图深色面的外沿。')
    if max([abs(p) for p in a['body_error_pct'] if p is not None]+[0])>L['scale_change_pct']:
        errors.append('底座高度与原机不符，请把脚底和转缝同时对齐底图。')
    tilt=a['tilt']
    if not tilt or tilt['p90_px']/s>L['side_fit_error_px'] or abs(tilt['deg']-TILT)>L['apparent_tilt_error_deg']:
        errors.append('右格请严格朝右，保留向后倾斜 20° 的玻璃直边。')
    if tilt:
        a['side_obstacle_mm']=side_excess(pair[1],tilt,s)
        if a['side_obstacle_mm']>L['side_block_mm']:errors.append('侧面玻璃前方出现大块造型，请移到头后方。')
        y0=round((v.cy-v.ry)*s)
        rows=np.arange(y0-round(60*s),y0+round(60*s))
        sil=pair[1][rows].min(2)<215
        valid=sil.any(1)
        line=tilt['at_glass_center_x']+(rows+.5-v.cy*s)*np.tan(np.deg2rad(tilt['deg']))
        if valid.any():
            a['projection_ratio']=round(float(np.max((2*n-sil[:,::-1].argmax(1)-line)[valid])/(s*WIDTH)),3)
            if a['projection_ratio']>L['side_forward_ratio']:errors.append('额前伸出过长，请在侧面收短，保留正面的造型。')
    if a['shifted']:
        if min(a['shifted']['bore'])<.4: errors.append('平移后麦孔仍大幅被挡，请抬高两侧发束或帽沿。')
        if a['shifted']['glass_out_pct']>L['maximum_glass_overlap_pct']*1.5:
            errors.append('额前或两侧覆盖过多，请只在玻璃正上方留下短小装饰。')
    return errors,cuts

def solve(raw,a,cuts):
    n=len(raw); s=n/N
    end0=cuts[0][0]
    win,x,w=v.window(raw[:,:n],s,a['gaps'][0]['mid']+s*(v.cy-v.seam0))
    # One scale for the two body views, one for both head views. Never scale X and Y separately.
    heights=[p[1]-c[1] for p,c in zip(a['ground'],cuts)]
    if min(heights)<=0 or max(heights)-min(heights)>L['foot_tolerance_px']*s:
        raise Invalid('两个视角的底座高度不一致，请在同一条线上落地。')
    body=(FOOT-G1)/max(heights)
    limit=L['scale_change_pct']/100
    if abs(body*s-1)>limit: raise Invalid('底座需要的缩放幅度过大，请恢复底图比例。')
    # Search smallest width corrections first. Require the entire projected bore, not just the center.
    max_delta=int(L['width_error_mm']*PPM)
    options=[]
    for delta in [0]+[i*j for i in range(1,max_delta+1) for j in (1,-1)]:
        k=(WIDTH+delta)/w
        if abs(k*s-1)>limit or abs(k/body-1)*100>L['relative_scale_pct']: continue
        for rise in range(RISE+1):
            Y=end0+(v.cy-G0+rise)/k
            param=np.array([x,Y])
            if min(v.bore_fraction(win,1/k,param,j) for j in (0,1))<1:continue
            o=obstruction(win,x,Y,k)
            if o['outside_px'] or o['pct']>L['maximum_glass_overlap_pct']:continue
            spec=v.aperture(win,1/k,param)
            if min(spec['mic_disc'])<L['min_mic_probe_fraction']: continue
            options.append((k,delta,rise))
        if len(options)>=5:break
    if not options:raise Invalid('无法同时保留两枚麦孔、中央额发和窗口比例，请让开两侧并缩短发梢。')
    return options,body,x

def fit_base(tile,j,z,dx,dy):
    # Keep the base close to the projected mechanical axis, with a bounded lateral correction.
    mask=tile.min(2)<234
    y,x=np.nonzero(v.core[G1:FOOT,j*N:(j+1)*N])
    sy=np.floor((y+G1+.5-dy)/z).astype(int)
    best=(float('-inf'),dx)
    for shift in range(-round(1.2*PPM),round(1.2*PPM)+1):
        sx=np.floor((x+.5-dx-shift)/z).astype(int)
        valid=(sy>=0)&(sy<len(tile))&(sx>=0)&(sx<len(tile))
        score=mask[sy[valid],sx[valid]].sum()/len(sx)-.0002*abs(shift)
        if score>best[0]:best=(score,dx+shift)
    return best[1]

def layout(raw,a,cuts,plan):
    n=len(raw);s=n/N
    k,body,x,rise=plan
    tiles=[]
    for j,(end,start,kind) in enumerate(cuts):
        target=v.px if j else v.cx
        ay=end+(v.cy-G0+rise)/k
        local=(a['tilt']['at_glass_center_x']+(ay-v.cy*s)*np.tan(np.deg2rad(a['tilt']['deg']))-n if j else x)
        axis=v.R['turntable_axis_px'][j]-j*N
        pivot=local+(axis-(target-j*N))/k
        t=dict(split=kind)
        for part,y0,y1,z,base_y in [('head',0,end,k,G0-rise-k*end),('body',start,n,body,G1-body*start)]:
            dx=axis-z*pivot
            if part=='body':
                dx=fit_base(raw[:,j*n:(j+1)*n],j,z,dx,base_y)
            # Reject any transform that would crop painted material, including a tail or headpiece.
            mask=raw[y0:y1,j*n:(j+1)*n].min(2)<225
            ys=np.flatnonzero(mask.any(1))+y0; xs=np.flatnonzero(mask.any(0))
            if not len(xs) or min(xs[0]*z+dx,ys[0]*z+base_y,N-(xs[-1]+1)*z-dx,N-(ys[-1]+1)*z-base_y)<-1e-6:
                raise Invalid('对齐后会裁掉装饰，请留足白边。')
            t[part]=dict(start=y0,end=y1,scale=float(z),dx=float(dx),dy=float(base_y))
        tiles.append(t)
    return dict(cell=N,sourceCell=n,layout=tiles,gap=[G0,G1],sha=a['sha'])

def place(path,output,params):
    plan=dict(params,input=str(path.resolve()),output=str(output.resolve()))
    run=subprocess.run(['node',str(HERE/'place.cjs')],input=json.dumps(plan).encode(),stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE,timeout=35,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if run.returncode: raise RuntimeError(run.stderr.decode(errors='replace')[:350])

def postcheck(path):
    final=v.evaluate(path)
    rgb=v.image(path)
    win,_,_=v.window(rgb[:,:N],1,v.cy)
    site=obstruction(win,v.cx,v.cy,1)
    final['cap']=site
    errors,_=source_gates(rgb,final)
    if rgb.shape!=(N,2*N,3):errors.append('输出画布不一致。')
    if min(final['fixed']['bore'])<1 or min(final['fixed']['mic_disc'])<L['min_mic_probe_fraction']:
        errors.append('原机孔口边缘仍被遮挡，请上提两侧装饰。')
    if site['outside_px'] or site['pct']>L['maximum_glass_overlap_pct']:
        errors.append('装饰进入额前允许区以外，请露出玻璃左右及下缘。')
    if abs(final['window_width_error_pct'])*WIDTH/100>L['width_error_mm']*PPM+.01 or abs(final['x_shift_px'])>L['post_center_px']:
        errors.append('实际窗口偏离真实边界，请恢复前框比例。')
    if not all(q['at_target'] and q['rows']<=L['seam_max_mm']*PPM for q in final['gaps']) or np.min(rgb[G0:G1])!=255:
        errors.append('两格必须在指定高度保留贯通白缝。')
    if max(map(abs,final['floor_error_px']))>L['foot_tolerance_px']:errors.append('落地线偏差仍过大。')
    if not final['tilt'] or abs(final['tilt']['deg']-TILT)>L['apparent_tilt_error_deg']:
        errors.append('侧面玻璃斜度需要重绘。')
    if np.min(final['nominal_core_pct'])<L['minimum_projection_pct']:errors.append('原机投影有外露风险，请给侧面和底部补足体积。')
    return final,errors

def evaluate(path,tmp):
    raw=checked_png(path)
    a=v.evaluate(path)
    errors,cuts=source_gates(raw,a)
    trials=[]
    rec={'before':a,'errors':errors,'trials':trials,'warnings':[]}
    if errors:return rec
    try:
        choices,body,x=solve(raw,a,cuts)
        for k,delta,rise in choices:
            transform=layout(raw,a,cuts,(k,body,x,rise))
            place(path,tmp,transform)
            final,bad=postcheck(tmp)
            trials.append(dict(width_delta_px=delta,rise_px=rise,errors=bad))
            if bad:continue
            rec.update(after=final,transform=transform)
            if any(t['split']=='edge' for t in transform['layout']):
                rec['warnings'].append('分界处有细小装饰，已与相邻部件一起移动。请核对尖端。')
            if final['cap']['pct']>0:
                rec['warnings'].append('保留了额前装饰，后续检查斜视时的可见范围。')
            return rec
        errors.extend(trials[-1]['errors'])
    except Invalid as exc:
        errors.append(str(exc))
    return rec

def advice(errors):
    if not errors:
        return '以校准后的正侧图作为角色参考。保留主轮廓、配色和额前造型，四面沿用原机尺寸和完整的水平白缝。'
    return ('只改第一张意向图出现问题的区域。第二张为原机正侧投影。保持角色、配色和其余造型。\n'
            +'\n'.join('· '+e for e in errors)
            +'\n白底 2:1，左格正面，右格朝右正侧面。窗口留空，额发只可从中央轻搭，头身之间留贯通的白缝，两格平齐落地。无文字。')

def report(path,dest=None,label='当前意向图',page=True):
    source=Path(path)
    dst=Path(dest) if dest else source.parent/'intent'/'concept'
    dst.mkdir(exist_ok=True,parents=True)
    sha=digest(source)
    if page: dump(dst/'queue.json',dict(views=[],redraw=[]))
    rec=dict(schema=L['policy'],revision=REV,label=label,sha256=sha,physical_verified=False,warnings=[])
    record=dst/'records'/(sha[:16]+'-'+REV[:10])
    record.mkdir(exist_ok=True,parents=True)
    # Keep the source unchanged and publish nothing from a failed attempt.
    with tempfile.TemporaryDirectory(dir=dst) as tmp:
        out=Path(tmp)/'aligned.png'
        try:
            rec.update(evaluate(source,out))
        except (Invalid,ValueError,IndexError,AssertionError,OSError) as exc:
            if isinstance(exc,FileNotFoundError): raise
            rec['errors']=[str(exc) if isinstance(exc,Invalid) else '无法可靠定位深色空窗或侧面斜边，请恢复白底正侧构图并保留完整窗口。']
        if digest(source)!=sha:raise RuntimeError('处理期间原图已更换，未发布结果。')
        accepted=bool('after' in rec and not rec['errors'])
        rec.update(ready_for_views=accepted,route='views' if accepted else 'redraw')
        rel=record.relative_to(dst).as_posix()+'/'
        rec['original']=rel+'original.png'
        atomic(record/'original.png',source.read_bytes())
        if digest(record/'original.png')!=sha:raise RuntimeError('原图摘要不一致')
        if accepted:
            if digest(out)!=rec['after']['sha']:raise RuntimeError('校准图摘要不一致')
            atomic(record/'calibrated.png',out.read_bytes())
            rec['calibrated']=rel+'calibrated.png'
            paths=['calibrated.png']
        else:
            atomic(record/'S17-front-profile.png',v.base.read_bytes())
            paths=['original.png','S17-front-profile.png']
        rec['advice']=advice(rec['errors'])
        rec['request']=rel+'request.json'
        request=dict(route=rec['route'],source_sha256=sha,revision=REV,local_only=True,
                     images=paths,hashes={name:digest(record/name) for name in paths},instructions=rec['advice'])
        dump(record/'request.json',request)
        atomic(record/'instructions.txt',rec['advice'])
        dump(record/'report.json',dict(rec,original='original.png',request='request.json',
             calibrated='calibrated.png' if accepted else None))
        atomic(dst/'advice.txt',rec['advice'])
        if page: write_page(dst,[rec])
        dump(dst/'report.json',rec)
        if page: dump(dst/'queue.json',{k:[rec['request']] if k==rec['route'] else [] for k in ['views','redraw']})
        return rec

def projection_lines():
    contours,_=v.cv2.findContours(v.core.astype(np.uint8),v.cv2.RETR_EXTERNAL,v.cv2.CHAIN_APPROX_SIMPLE)
    outlines=[(v.cv2.approxPolyDP(loop,1,True)[:,0]+.5).tolist()
              for loop in contours if v.cv2.contourArea(loop)>1000]
    holes=[]
    theta=np.linspace(0,2*np.pi,65)[:-1]
    for centre,bore in zip(v.probes,v.bores):
        normal=np.array(bore['direction'])
        normal/=np.linalg.norm(normal)
        major=np.cross(normal,[0,1,0])
        major/=np.linalg.norm(major)
        minor=np.cross(normal,major)
        ring=np.outer(np.cos(theta),major)+np.outer(np.sin(theta),minor)
        holes.append(np.round(centre-ring[:,[0,2]]*PPM*bore['diameter_mm']/2,3).tolist())
    return dict(outlines=outlines,holes=holes)

def write_page(dst,items):
    meta={'reg':v.R,'loop':v.rim[::4],'limits':L,'items':items,**projection_lines()}
    txt=json.dumps(meta,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c')
    atomic(dst/'index.html',(HERE/'panel.html').read_text(encoding='utf8').replace('/*REPORTS*/null',txt))

def batch(dst):
    dump(dst/'queue.json',dict(views=[],redraw=[]))
    _,orig,extra=v.fixtures()
    labels=read(v.ORIG/'concepts.json')
    allfiles={**orig,**extra}
    items=[]
    for name in ['m07','b2','w01','r02','r01','m03','m06','m04','m05','m02','m01','w00','a1','a2']:
        title=labels[name]['role']+' · '+labels[name]['cut'] if name in labels else (
               '白羽 · 复测' if name=='b2' else '白羽 · 省略几何要求')
        rec=report(allfiles[name],dst/name,name.upper()+'   '+title,False)
        rec['key']=name
        for fn in ('original','calibrated','request'):
            if rec.get(fn):rec[fn]=name+'/'+rec[fn]
        items.append(rec)
        print(name,rec['route'],rec['errors'][:1],flush=True)
    write_page(dst,items)
    queue={k:[i['request'] for i in items if i['route']==k] for k in ['views','redraw']}
    dump(dst/'queue.json',queue)
    print('views',len(queue['views']),'redraw',len(queue['redraw']))
    return items

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description='S17 意向图自动校准')
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--batch',action='store_true')
    g.add_argument('--input',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    if args.batch:batch(args.out)
    else:
        r=report(args.input,args.out)
        print(r['route'],r['errors'],args.out/'index.html')
