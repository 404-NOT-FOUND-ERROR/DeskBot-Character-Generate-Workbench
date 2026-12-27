"""Validate unmodified two-view sketches. Computation only; never rewrite the source images."""
from pathlib import Path
from hashlib import sha256
import json, csv, sys
import numpy as np
import cv2
from scipy.stats import theilslopes
from scipy.ndimage import binary_fill_holes
ROOT = Path(__file__).resolve().parent
REF, ORIG = ROOT.parent/'08', ROOT.parent/'09'
def read(f):
    return json.loads(f.read_text(encoding='utf8'))
def image(p):
    return cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
def digest(p):
    return sha256(p.read_bytes()).hexdigest()
job=read(REF/'request.json')
src=read(REF/'source.json')
R=job['registration']
N=R['cell_px']
base=REF/job['images'][0]
cx,cy=R['glass_center_front_px']
px=R['glass_center_profile_px'][0]
rx,ry=np.array(src['glass_diameters_front_px'])/2
seam0=float(np.mean(R['seam_y_px']))
sy=np.tan(np.deg2rad(R['tilt_deg']))
rim=read(REF/R['front_contour'])['points_px']
probes=np.array(sorted(R['microphone_centres_px']))
cad=read(ROOT.parents[1]/'assets/core.json')
assert cad['source_sha256']==src['sha256']
bores=sorted(cad['frame']['mic'],key=lambda p:-p['origin'][0])
project=lambda m: [R['turntable_axis_px'][0]-R['px_per_mm']*m['origin'][0],
                   R['table_y_px']-R['px_per_mm']*m['origin'][2]]
assert np.allclose(probes,[project(b) for b in bores])
truth=ROOT.parent/'s17'/'core-classes.png'
proof=read(truth.parent/'proof.json')
assert digest(base)==job['sha256'] and digest(truth)==proof['files'][truth.name]
assert proof['hashes'][src['source']]==src['sha256'] and R['front_reference']=='outer_bezel'
assert len(rim)==1152 and np.allclose(np.ptp(rim,0),R['outer_bezel_span_px'])
core=image(truth).max(2)>127
def fixtures():
    # Production measurement must not require the historical experiment or load its PNGs.
    prev=read(ORIG/'review.json')
    ab=read(ROOT/'ab/brief.json')
    assert ab['prompts']['B']==read(ORIG/'concepts.json')['m07']['prompt']
    assert (ROOT/'ab'/ab['reference']).resolve()==base.resolve()
    samples={code:ORIG/'raw'/(code+'.png') for code in read(ORIG/'concepts.json')}
    assert all(digest(f)==prev[k]['sha256'] for k,f in samples.items())
    extra={k:ROOT/'ab'/(k+'.png') for k in ('a1','a2','b2')}
    return prev,samples,extra

def runs(mask):
    starts=np.flatnonzero(np.diff(np.r_[False,mask,False].astype(int))!=0)
    return [(int(i),int(j)) for i,j in starts.reshape(-1,2)]

def slit(ch,s,cut=210):
    """Keep central visibility, full-width blank rows and their locations separate."""
    n=len(ch)
    a,b=round((seam0-32)*s),round((seam0+25)*s)
    white=ch[a:b]>cut
    central=white[:,round(.42*n):round(.58*n)].mean(axis=1)>=.92
    groups=runs(central)
    if not groups:
        return {'mid':None,'rows':0,'at_target':False,'overlap_runs':[]}
    i,j=min(groups,key=lambda z:abs(a+sum(z)/2-seam0*s))
    mid=a+(i+j)/2
    # Full rows must lie within the central candidate gap, including remote decorations.
    rows=white[i:j].all(axis=1)
    full=max((q-p for p,q in runs(rows)),default=0)
    best=i+np.argmax(white[i:j].sum(1))
    ymin,ymax=R['seam_y_px']
    y=np.arange(n)+.5
    expected=(y>=s*ymin)&(y<s*ymax)
    return dict(mid=mid,rows=full,at_target=bool((ch[expected]>cut).all()),
                overlap_runs=runs(~white[best]),best_y=int(a+best))

def bore_fraction(win,s,anchor,idx):
    """Projected circular section normal to the CAD axis at its mouth; 8x8 subpixel quadrature."""
    m=bores[idx]
    normal=np.asarray(m['direction'])
    normal=normal/np.linalg.norm(normal)
    radius=m['diameter_mm']*R['px_per_mm']*s/2
    x0,y0=anchor+s*(probes[idx]-[cx,cy])
    ar=np.arange(-int(np.ceil(radius))-1,int(np.ceil(radius))+2)
    x=np.floor(x0).astype(int)+ar
    y=np.floor(y0).astype(int)+ar
    assert x.min()>=0 and y.min()>=0 and x.max()<len(win) and y.max()<len(win)
    d=(np.arange(8)+.5)/8
    xx=(x[:,None]+d-x0).ravel()[None,:]
    yy=(y[:,None]+d-y0).ravel()[:,None]
    depth=(xx*normal[0]+yy*normal[2])/normal[1]
    visible=win[y[:,None],x[None,:]].repeat(8,axis=0).repeat(8,axis=1)
    area=(xx**2+yy**2+depth**2<=radius**2)
    return round(float(visible[area].mean()),5)

def aperture(win,s,anchor):
    """Probe the same real glass ellipse and bezel in fixed or translated CAD coordinates."""
    n=len(win)
    x=(np.arange(n)+.5-anchor[0])/s
    y=(np.arange(n)+.5-anchor[1])/s
    disk=(x[None,:]/rx)**2+(y[:,None]/ry)**2<=1
    missing=disk&~win
    top=missing&(y[:,None]<0)
    md=[]; mid=[]
    for mx,my in probes:
        patch=(x[None,:]-(mx-cx))**2+(y[:,None]-(my-cy))**2<=R['px_per_mm']**2
        md.append(round(float(win[patch].mean()),4))
        mid.append(bool(win[np.argmin(abs(y-(my-cy))),np.argmin(abs(x-(mx-cx)))]))
    return dict(mic_center=mid,mic_disc=md,bore=[bore_fraction(win,s,anchor,i) for i in range(2)],
                upper_pct=round(100*int(top.sum())/int(disk.sum()),2),
                glass_out_pct=round(100*int(missing.sum())/int(disk.sum()),2))

def angle(view,s):
    """Fit the measured right edge freely. Do not use nominal 20 degrees as a fitted value."""
    n=len(view)
    ys=np.arange(round(368*s),round(519*s))
    estimates=[]
    for threshold in (80,90,105):
        dark=((view[ys].max(2)<threshold)&(np.ptp(view[ys],2)<36))
        dark[:,:round(n*.515)]=False
        active=dark.any(1)
        if active.mean()<.80:continue
        xs=2*n-dark[active,::-1].argmax(1)
        yy=ys[active]+.5
        fit=theilslopes(xs,yy,method='joint')
        res=np.percentile(abs(xs-fit.slope*yy-fit.intercept),90)
        estimates.append((float(np.degrees(np.arctan(fit.slope))),threshold,round(float(res),2),float(fit.slope*cy*s+fit.intercept)))
    if not estimates: return None
    best=min(estimates,key=lambda t:abs(t[1]-90))
    return dict(deg=round(best[0],2),p90_px=best[2],threshold_range=[round(f([q[0] for q in estimates]),2) for f in (min,max)],
                at_glass_center_x=round(best[3],2))

def window(face,s,ymid):
    dark=(face.max(2)<68)&(np.ptp(face,axis=2)<26)
    _,lab,stats,_=cv2.connectedComponentsWithStats(np.uint8(dark))
    k=1+np.argmax(stats[1:,4])
    assert stats[k,4]>.035*len(face)**2
    win=lab==k
    rows=win[round(ymid-.12*ry*s):round(ymid+.12*ry*s)]
    assert rows.any(axis=1).all()
    start,end=rows.argmax(1),len(face)-rows[:,::-1].argmax(1)
    return win,float(np.median((start+end)/2)),float(np.median(end-start))

def floor(ch,spread):
    """Last row with a substantial dark/colored contact, suppressing faint neutral shadows."""
    def measure(t):
        f=(ch<t)|((spread>30)&(ch<210))
        y=np.flatnonzero(f.sum(1)>.015*len(ch))
        return int(y[-1]+1) if y.size else None
    return [measure(t) for t in (135,155,175)]

def occupancy(ch,j,s,off):
    # Sample the CAD projection at pixel centers without rescaling or warping the generated PNG.
    inside=binary_fill_holes(ch<234)
    n=len(ch)
    u=(np.arange(n)+.5-off[0])/s
    v=(np.arange(n)+.5-off[1])/s
    idx=(u>=0)&(u<N)
    idy=(v>=0)&(v<N)
    silicon=core[np.clip(v.astype(int),0,N-1)[:,None],(np.clip(u.astype(int),0,N-1)+j*N)[None,:]]
    silicon &= idy[:,None]&idx[None,:]
    return [round(100*float(inside[mask].mean()),2) for mask in (silicon&(v[:,None]<seam0),silicon&(v[:,None]>seam0))]

def evaluate(path):
    raw=image(path)
    h,w,_=raw.shape
    assert w==2*h
    s=h/N
    halves=(raw[:,:h],raw[:,h:])
    lum=[t.min(2) for t in halves]
    gaps=[slit(t,s) for t in lum]
    floor_px=[floor(ch,np.ptp(t,2)) for ch,t in zip(lum,halves)]
    nominal=np.array([[cx*s,cy*s],[px*s,cy*s]])
    mids=[g['mid'] for g in gaps]
    ym=nominal[0,1]+(mids[0]-seam0*s if mids[0] is not None else 0)
    win,x,width=window(halves[0],s,ym)
    wd=100*(width/(s*R['outer_bezel_span_px'][0])-1)
    tilt=angle(halves[1],s)
    nominal_height=(R['table_y_px']-seam0)*s
    floor_error=[round(f[1]-s*R['table_y_px'],2) for f in floor_px]
    # The original 09 registration is retained ONLY for comparison.
    before=aperture(win,s,nominal[0])
    after=aperture(win,s,[x,ym]) if mids[0] is not None else None
    across=[all(slit(t,s,t0)['rows']>0 for t in lum) for t0 in (195,210,225)]
    result=dict(sha=digest(path),size=[w,h],window_width_error_pct=round(wd,2),
        x_shift_px=round(x-nominal[0,0],2),glass_center_x=x,
        tilt=tilt,gaps=gaps,full_gap_at_195_210_225=across,ground=floor_px,floor_error_px=floor_error,
        body_error_pct=[round(100*((f[1]-m)/nominal_height-1),2) if m is not None else None for m,f in zip(mids,floor_px)],
        fixed=before,shifted=after,nominal_core_pct=[occupancy(t,j,s,[0,0]) for j,t in enumerate(lum)])
    if None not in mids and (tilt or path==base):
        # One common Z shift for the object, one offset in X and one in Y; no independent scale.
        dz=float(np.mean(mids)-s*seam0)
        dx=x-nominal[0,0]
        dy=(tilt['at_glass_center_x']-nominal[1,0]+np.tan(np.deg2rad(tilt['deg']))*dz) if tilt else 0.
        offsets=[[dx,dz],[dy,dz]]
        result['rigid_offsets_px']=np.round(offsets,2).tolist()
        result['aligned_core_pct']=[occupancy(t,j,s,offsets[j]) for j,t in enumerate(lum)]
        result['aligned']=aperture(win,s,nominal[0]+offsets[0])
    return result

def main():
    prev,samples,extra=fixtures()
    records={k:evaluate(p) for k,p in {'s17':base,**samples,**extra}.items()}
    for k,r in records.items():
        print(k, r['x_shift_px'],r['window_width_error_pct'],[int(q*100) for q in r['fixed']['mic_disc']],
              r['fixed']['glass_out_pct'],r['tilt']['deg'] if r['tilt'] else '-', [g['rows'] for g in r['gaps']],
              r['floor_error_px'],r['body_error_pct'],r.get('aligned_core_pct','--'))
    (ROOT/'results.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
    with (ROOT/'measurements.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file)
        writer.writerow(['样本','窗心水平偏移 px','窗宽偏差 %','侧面暗边角度 °','正面全宽白缝 px','侧面全宽白缝 px',
           '原位左麦点','原位右麦点','原位玻璃外露不足 %','对齐后左麦点','对齐后右麦点','对齐后额前重叠 %',
           '正面底线偏移 px','侧面底线偏移 px','正面底座高度偏差 %','侧面底座高度偏差 %',
           '原位左麦孔投影露出 %','原位右麦孔投影露出 %','平移后左麦孔投影露出 %','平移后右麦孔投影露出 %'])
        label=lambda z:['露出' if q else '覆盖' for q in z]
        for k,r in records.items():
            al=r['shifted']
            writer.writerow([k,r['x_shift_px'],r['window_width_error_pct'],r['tilt']['deg'] if r['tilt'] else '',
                *[g['rows'] for g in r['gaps']],*label(r['fixed']['mic_center']),r['fixed']['glass_out_pct'],
                *(label(al['mic_center']) if al else ['','']),al['upper_pct'] if al else '',*r['floor_error_px'],*r['body_error_pct'],
                *[round(100*q,2) for q in r['fixed']['bore']],*([round(100*q,2) for q in al['bore']] if al else ['',''])])
if __name__=='__main__':main()
