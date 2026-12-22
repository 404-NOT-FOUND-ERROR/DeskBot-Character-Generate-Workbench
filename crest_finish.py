"""Optional material template for a pair of round raised eyes and a contrasting central bead.
All anchors are inferred from the 2-D source and the STL reload; no mesh changes.
Other silhouettes use the original multi-view palette.  Inputs are never repainted.
"""
from studio.common import ROOT,dump,read,digest
from measure import PPM,X0,Z0,SEAM,XC,D_GLASS,CENTER,cs,VIEWS,AXIS,screen_image
from colorproof import samples
from pathlib import Path
from scipy import ndimage as ndi
import numpy as np
import cv2

def swatch(rgb,mask,level=55):
    if mask.sum()<18:raise LookupError('no reliable sample')
    return '#'+''.join('%02X'%v for v in np.percentile(rgb[mask],level,axis=0).round().astype('u1'))

def components(mask):
    raw=cv2.morphologyEx(np.uint8(mask),cv2.MORPH_CLOSE,np.ones((max(2,PPM),)*2,dtype='u1'))
    _,labs,box,_=cv2.connectedComponentsWithStats(raw,8)
    picks=[]
    for k,(x,y,w,h,n) in enumerate(box[1:],1):
        if n<PPM*PPM*12:continue
        m=ndi.binary_fill_holes(labs==k)
        picks.append(dict(cx=(X0-x-.5*w)/PPM,cz=(Z0-y-.5*h)/PPM,rx=w*.5/PPM,rz=h*.5/PPM,fill=m.sum()/(w*h),mask=m))
    return picks

def datasets(d):
    info=read(d/'preflight.json')
    with np.load(d/'masks.npz') as npz:raw=dict(npz)
    for k in VIEWS:
        img,valid,lab,z=samples(d,info['views'][k],raw,k)
        x=(np.indices(z.shape)[1]-X0)*AXIS[k][1]/PPM
        h,s,v=cv2.cvtColor(img,cv2.COLOR_RGB2HSV).transpose(2,0,1).astype(float)
        yield k,(img,valid,z,x,h,s,v)

def paired(cands):
    ps=[]
    for a in cands:
        for b in cands:
            if not a['cx']<0<b['cx']:continue
            r=(a['rx']+b['rx'])/2
            disp=np.hypot(a['cx']+b['cx'],a['cz']-b['cz'])
            if disp>r*.55 or abs(a['rx']-b['rx'])>.42*r:continue
            ps.append((disp+.1*abs(a['cz']-b['cz']),a,b))
    if not ps:raise LookupError('no matching pair')
    _,a,b=min(ps,key=lambda v:v[0])
    return abs(a['cx']-b['cx'])/2,(a['cz']+b['cz'])/2,(a['rx']+b['rx'])/2,(a['rz']+b['rz'])/2,a['mask']|b['mask']

def detect(source):
    front,valid,z,x,h,s,v=source['front']
    glass_top=CENTER[2]+cs*D_GLASS/2
    r=D_GLASS/2
    # Small saturated circles, well above the window. Require a real bilateral
    # match and a non-overlapping central warm accent on front AND back.
    dark=valid&(v<132)&(s>76)&(h>44)&(h<100)&(z>glass_top)
    L=[o for o in components(dark) if .74<o['rx']/o['rz']<1.26 and o['fill']>.48 and .14*r<o['rx']<.49*r and o['cz']>glass_top+o['rz']*.6]
    eyeX,eyeZ,erx,erz,marks=paired(L)
    if not 1.5<eyeX/erx<4.2:raise LookupError('eyes not separated')
    warm=valid&(h<30)&(s>85)&(z>glass_top-r*.63)
    blobs=components(warm)
    drops=[m for m in blobs if abs(m['cx'])<.4*erx and m['cz']>eyeZ-.6*erz and .5*erx<m['rx']<1.5*erx]
    if not drops:raise LookupError('missing central highlight')
    drop=max(drops,key=lambda m:m['rx'])
    cheeks=[m for m in blobs if m['cz']<eyeZ-erz and abs(m['cx'])>eyeX*.88 and m['fill']>.34]
    u,w,prx,prz,patch=paired(cheeks)
    lower=valid&(z>SEAM+12)&(z<CENTER[2])&(abs(x)>r*1.19)
    rear,bv,bz,bx,bh,bs,bl=source['back']
    rb=(abs(bx)<erx)&(bz>eyeZ-erz)&(bs>70)&(bh<30)&bv
    if rb.sum()<erx*erz*PPM**2*.35:raise LookupError('bead absent at back')
    if np.sum(bv&(bz>eyeZ-erz)&(bh>54)&(bl<121)&(bs>80))>marks.sum()*.34:raise LookupError('back not a plain cap')
    head=(bz>SEAM)&bv
    leaf=head&(abs(bx)<eyeX*1.29)&(bz>glass_top-.4*erz)&(bz<eyeZ-1.1*erz)&(bs>70)&(bh>48)&(bh<95)
    # Restrict this template to contrasting lime/forest hoods. Unrelated designs
    # fall back to the general renderer. The palette itself stays image-derived.
    if np.sum(leaf)<.32*PPM**2*eyeX*erz or np.sum(lower)<100:raise LookupError('band not visible')
    if not (29<np.median(h[lower])<54 and np.median(bh[leaf])-np.median(h[lower])>12):raise LookupError('other template')
    body=valid&(z>SEAM*.14)&(z<SEAM*.42)
    collar=(z<SEAM+1)&(z>SEAM*.40)&(v>180)&(s>25)&(h<33)&valid
    if collar.sum()<200:raise LookupError('no collar')
    codes=dict(face=swatch(front,lower,61),hood=swatch(rear,leaf,54),iris=swatch(front,marks&dark,37),
      bead=swatch(front,drop['mask']&warm,50),spot=swatch(front,patch&warm,54),
      bud=swatch(front,body,51),collar=swatch(front,collar,52))
    return dict(eye_x=eyeX,eye_z=eyeZ,eye_rx=erx,eye_rz=erz,bead_rx=drop['rx'],bead_rz=drop['rz'],
                spot_x=u,spot_z=w,spot_rx=prx,spot_rz=prz,colors=codes)

def probe_shapes(source,parts,model):
    # Use a shared coordinate system so that colour is continuous at both seams.
    ex,rx,rz=[model[k] for k in ('eye_x','eye_rx','eye_rz')]
    all_head=np.concatenate([points for k,points in parts.items() if k.startswith('head')])
    x,y,z=all_head.T;u=abs(x)
    pair=(abs(u-ex)<.54*rx)
    peak=np.percentile(z[pair],99.92)
    crest=pair&(z>peak-rz*.18)
    ex2=float(np.median(u[crest]))
    ex=ex*.6+ex2*.4
    # Read the forward-facing tangent of the convex cap, not the flat sample plane.
    ring=(abs(u-ex)<rx*.55)&(z>peak-1.45*rz)&(z<peak-.35*rz)
    if ring.sum()<80:raise LookupError('side surface absent')
    ys=y[ring]; forward=np.percentile(ys,96)
    inside=ring&(y<forward+rz*.1)&(y>forward-rz*.17)
    ez=np.clip(np.median(z[inside]),peak-1.35*rz,peak-.92*rz)
    cy=np.median(y[crest])
    apex=np.percentile(z[u<rx*.38],99.9)
    amax=abs(x).max()
    bead_x=model['bead_rx'];bead_z=model['bead_rz']
    # Compute where the cap starts in each of its four orthographic drawings.
    join={}
    for k,(img,valid,hgt,a,hue,sat,val) in source.items():
        cap=(hue>54)&(hue<100)&(sat>65)&valid&(hgt>SEAM+9)&(hgt<model['eye_z']-.35*rz)
        if k=='front':cap&=(abs(a)<.52*ex)
        elif k=='back':cap&=(abs(a)<.68*ex)
        else:cap&=abs(a-cy)<.52*rx
        if cap.sum()<20:raise LookupError('not a continuous cap edge')
        join[k]=float(np.percentile(hgt[cap],5))
    if not (join['front']>join['back']+10):raise LookupError('unknown cap orientation')
    # Locate the contrast patch in each view of the collar.
    collar={}
    for k,(img,valid,hgt,a,hue,sat,val) in source.items():
        cm=(sat>25)&(hue<35)&(val>175)&(hgt>SEAM*.38)&(hgt<SEAM+1)&valid
        mid=cm&(abs(a)<.23*ex)
        collar[k]=float(np.percentile(hgt[mid],4) if mid.sum()>25 else SEAM-.6)
    # Use the unperforated back artwork for the rolled hem line. A colour
    # sampler designed for painting around the speaker excludes its centre.
    _,_,bz,bx,bh,bs,bv=source['back']
    green=(bh>54)&(bh<98)&(bs>80)&(bv>63)&(bz>SEAM+7)&(bz<model['eye_z'])
    bline=np.min(np.where(green,bz,999.),axis=0)
    center=bline[(np.abs(bx[0])<rx*.7)&(bline<900)]
    tips=bline[(np.abs(np.abs(bx[0])-ex)<rx*.55)&(bline<900)]
    if len(center)>4:join['back']=float(np.median(center))
    join['wave']=float(np.clip(np.median(tips)-join['back'],0,rx*.7)) if len(tips)>4 else 0.
    return dict(peak=peak,x=ex,cy=cy,ez=ez,y=forward,apex=apex,halfWidth=amax,join=join,collar=collar)

def neckline(dest,g):
    # The strongest depth break near the centre of the rounded leaf collar
    # gives its actual height on the manufactured mesh.
    with np.load(dest/'projection.npz') as im:
        for name in ['front','back']:
            depth=im[name+'_d'];xl=int(X0);z=np.arange(SEAM*.40,SEAM*.90,.25)
            d=np.median(depth[(Z0-PPM*z).round().astype(int),xl-5:xl+5],axis=1)
            drop=np.nan_to_num(d[:-1]-d[1:])
            if drop.max()>1:
                i=np.argmax(drop)
                g['collar'][name]=float(z[i]+.125)
                g['collar'][name+'_depth']=.5*(d[i]+d[i+1])

def tone(code,f):
    p=np.array(list(bytes.fromhex(code[1:])),float)
    return '#'+''.join('%02X'%v for v in np.clip(np.round(p*np.asarray(f)),0,255).astype('u1'))

def fields(v,part,t,g):
    x,y,z=v.T;u=np.abs(x);a=np.arctan2(u,y-g['cy']);c=np.cos(a)
    col=t['colors']
    if part.startswith('body'):
        b=g['collar'];ex=g['x']
        lip1=1.98*np.tanh((y-b.get('front_depth',.87*y.max())+.01*u*u)*.69)
        lip2=1.65*np.tanh((-y-b.get('back_depth',-.87*y.min())+.008*u*u)*.65)
        side_weight=.5+.5*np.tanh(y/5.)
        f=z-(side_weight*(b['front']+.458*(np.hypot(u,1.6)-1.4)+lip1)+(1.-side_weight)*(b['back']+.0127*u**2+lip2))
        fold=(x-.45*(b['front']-z)-.005*(b['front']-z)**2)
        mid=np.minimum(1.1*fold,y-(1.14*ex+.15*u))
        # Low-contrast overlap shadow on the wrapping leaf.
        return col['bud'],[(tone(col['bud'],[1,.90,.92]),3.8,mid),(col['collar'],.21,f)]
    ex=g['x'];rx=t['eye_rx'];rz=t['eye_rz'];cy=g['cy'];ez=g['ez'];ey=g['y'];hz=g['peak']
    # Bend the same border through the measured front, profile and rear lines.
    j=g['join'];start=j['front'];end=j['back'];side=.5*(j['left']+j['right'])
    t0=np.clip((c+1.)*.5,0,1)
    edge=end+(start-end+1.15)*t0**1.91
    edge+=j['wave']*np.sin(np.pi*u/(ex*1.88))**2*np.clip(-c*1.4,0,1)**2
    # Bring the border to the outside of the cut, leaving a rounded rolled lip.
    frontEdge=start+.26*rz-(start-end+.6*rz)*(u/g['halfWidth'])**2
    low=end+.62*rz
    frontEdge=.5*(frontEdge+low+np.hypot(frontEdge-low,.42*rx))
    a=np.clip((y-cy-2.)/(1.52*rx),0,1)
    edge=edge+(frontEdge-edge)*(a*a*(3.-2.*a))
    topLine=z-edge
    cap=topLine
    orbit=hz-2.68*rz-.357*(u-ex)+.003*(u-ex)**2
    sock=np.minimum.reduce([u-.96*t['bead_rx'],z-orbit,ey+.12*rx-y])
    amber=np.minimum.reduce([t['bead_rx']*1.01-u,z-(g['apex']-1.96*t['bead_rz'])-.007*x*x,ey+.38*rx-y,y-cy+1.45*rx])
    # Keep the painted circles on the raised shapes. The cap and orbital curves
    # sit on opposite sides of the depth break above the visor.
    pupil=((u-ex)/(rx*.92))**2+((z-ez)/(rz*.91))**2
    limit=6*np.minimum(y-(ey-.84*rx),ey+.30*rx-y)
    iris=np.minimum((1.-np.sqrt(pupil))*rx,limit)
    px=(x-np.sign(x)*ex)/rx;pz=(z-ez)/rz
    shine=np.minimum(iris-.19,(.15-np.sqrt((px-.31)**2+(pz-.31)**2))*rx)
    # The front of the rolled hood often sits behind the pupils. Anchor the
    # blush to the cap, measuring its forward hemisphere from the crown.
    du=u-min(t['spot_x']*.88,.58*g['halfWidth'])
    strip=z-t['spot_z']-.49*t['spot_rz']+.97*du-.46*(y-ey-.08*rx)
    spot=(1.-np.sqrt((du/(t['spot_rx']*.72))**2+(strip/(t['spot_rz']*.52))**2))*t['spot_rz']
    spot=np.minimum.reduce([spot,cap-.17,y-ey+.19*rx,-sock-.12])
    return col['face'],[(col['hood'],.18,cap),(col['face'],.19,sock),(col['bead'],.17,amber),(col['spot'],.18,spot),
      (col['iris'],.16,iris),(tone(col['iris'],[.52,.38,1]),1.85,iris-rx*.24),('#fffef0',.16,shine)]

def apply(d,dest,spec):
    d,dest=Path(d),Path(dest)
    src=dict(datasets(d))
    part={q['id']:q for q in spec['objects'] if q['kind'] in ('head','body')}
    pts={}
    for k,q in part.items():
        with np.load(dest/q['npz']) as a:pts[k]=a['v'].astype('f8')
    try:
        colors=detect(src)
        shape=probe_shapes(src,pts,colors)
        neckline(dest,shape)
    except LookupError as exc:
        print('使用通用表面配色',exc);return False
    fieldsByPart={}
    for k,v in pts.items():
        tone,layers=fields(v,k,colors,shape)
        stages=[(name,width,val) for name,width,val in layers if val.max()>width]
        if not stages:return False
        mat=dict(base=tone,stops=[c for c,b,f in stages],widths=[b for c,b,f in stages])
        arr=np.array([f for c,b,f in stages],dtype='f4')
        assert arr.shape[1]==len(v) and np.isfinite(arr).all()
        fieldsByPart[k]=(mat,arr)
    for k,(mat,arr) in fieldsByPart.items():
        part[k]['paint']=mat
        np.savez_compressed(dest/'objects'/(k+'-paint.npz'),arr=arr)
    dump(dest/'crest.json',{'type':'paired-round-crests','detected':colors,'fitted':shape,
      'source':{n:digest(d/'views'/(n+'.png')) for n in VIEWS},'geometry_edited':False})
    print('已识别成对的圆形顶饰与中央色块',colors)
    return True

if __name__=='__main__':
    import sys
    from look import assemble
    from studio.show import render
    d=Path(sys.argv[1]);dest=assemble(d,False)
    info=read(dest/'scene.json')
    assert apply(d,dest,info)
    dump(dest/'scene.json',info)
    render(dest,'hero,front,left,back,quarter',False,880,12,'neutral')
