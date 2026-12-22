"""Additional whole-sheet preflight guard. Check the projected straight edge of the display.
Use the image scale only. Do not rotate, relabel, mirror or resample either input.
Off-axis hair and hidden glass can leave the orientation unknown."""
from studio.common import *
from measure import foreground,AXIS,PPM,X0,Z0
from PIL import Image

def inspect_flank(img,fg,T,z,rows,sign):
    n,w=fg.shape
    m=fg[rows]
    if not len(rows) or len(rows)<40 or not m.any(axis=1).all():return {'edge':False,'why':'incomplete'}
    x=w-1-m[:,::-1].argmax(axis=1) if sign>0 else m.argmax(axis=1)
    y=(T[0,0]*x+T[0,2]-X0)*sign/PPM
    if np.min(y)<2.0:return {'edge':False,'why':'near-axis'}
    slope,bias=np.polyfit(z[rows],y,1)
    residual=np.abs(y-(slope*z[rows]+bias))
    angle=float(-np.degrees(np.arctan(slope)))
    p90=float(np.percentile(residual,90))
    band=max(3,round(2.4*PPM/T[0,0]))
    pt=np.clip(x[:,None]-sign*np.arange(band),0,w-1)
    pixels=img[rows[:,None],pt].astype(float)
    value=pixels.mean(axis=2)
    # The dark glass or the narrow near-neutral bezel can each be visible in a profile.
    tint=np.ptp(pixels,axis=2)
    rim=((value<230)&(tint<42)) | (value<75)
    cover=float(rim.any(1).mean())
    edge=bool(7.0<=angle<=35.0 and p90<.60 and cover>=.62)
    return {'edge':edge,'tilt_deg':round(angle,2),'straightness_p90_mm':round(p90,3),'rim_fraction':round(cover,3)}
def inspect_pair(d,report):
    rows={};faults=[];unclear=[]
    for k,cell,direction in [('left','右上格','右'),('right','右下格','左')]:
        v=report.get('views',{}).get(k,{})
        if 'px_to_camera' not in v:continue
        T=np.asarray(v['px_to_camera'])
        img=np.asarray(Image.open(d/'views'/(k+'.png')).convert('RGB'))
        fg,_=foreground(img)
        z=(Z0-T[1,2]-np.arange(fg.shape[0])*T[1,1])/PPM
        band=np.nonzero((z>=53)&(z<=88))[0]
        def probe(sign):return inspect_flank(img,fg,T,z,band,sign)
        ref=probe(AXIS[k][1]);opp=probe(-AXIS[k][1])
        def curved(x):return x.get('straightness_p90_mm',0.)>=1.0
        if ref['edge'] and curved(opp):decision='expected'
        elif opp['edge'] and curved(ref):
            decision='opposite'
            faults.append(cell+'疑似朝向反了。请让玻璃、下巴和身体的正面全部朝'+direction+'，后脑在另一边。')
        else:
            decision='unknown';unclear.append(cell)
        rows[k]=dict(expected=ref,opposite=opp,decision=decision)
    return dict(profiles=rows,errors=faults,unclear=unclear,method='在 S17 约 53–88 mm 的高度比较左右外沿的斜率、直线残差和窄边颜色。只有一侧存在可信的屏幕边缘、另一侧明显有弧度时才作判断。遮挡或证据不足保留为未知。')
def guard(d,record):
    d=Path(d)
    info=inspect_pair(d,record)
    record['side_order']=info
    record['errors']+=info['errors']
    if info['unclear']:record['warnings'].append('、'.join(info['unclear'])+'的侧向证据不足，请在叠图中确认玻璃朝向。')
    if info['errors']:
        record['passed']=False
        # A later build must never pick up an NPZ from a rejected drawing.
        for name in ('one.npz','four.npz','inputs.json'):(d/name).unlink(missing_ok=True)
    dump(d/'preflight.json',record)
    return record
if __name__=='__main__':
    for code in sys.argv[1:]:
        p=ROOT/code
        r=inspect_pair(p,read(p/'preflight.json'))
        print(code,[(k,v['decision']) for k,v in r['profiles'].items()])
