"""Shape-preserving clearance pass in world mm.

Fit the low-frequency radius deficit of a horizontal profile to the S17 load
paths. Query the original field through this displacement so that a few mm of
collision don't erase the relief on the surface. Fixed mold, cut tools and all
gauges stay in world space. Only a reviewed import may supply the relief.
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage as nd
from interface import ease,XC,smin,smax
from studio.common import read,dump,digest,signature,TEMP,ROOT
import make_shell
import pipeline_v3 as v3

NA=512
STEP=.55
def deflect(group,x,y,z,drive,c):
    # Tilt and bore are taken from S17. Never feed a false ring back into a view.
    if group=='body':
        arm=ease((np.abs(x)-10.)/16.)*ease((z-12.)/12.)*ease((40.-z)/8.)
        if c.get('collar'):
            # The rigid ID area meets the illustration behind the higher collar.
            # Sweep the existing garment forward smoothly. Keep the ends of the
            # pastry and the feet close to their original registered positions.
            ax=np.abs(x)
            high=ease((z-12.)/18.)*ease((40.6-z)/3.5)
            lateral=ease((ax-2.)/14.)
            sleeve=ease((z-9.)/9.)*ease((31.-z)/11.)*ease((ax-12.)/10.)
            if c.get('sleeve'):
                # The leading surface in the middle is already proud of the
                # core. Leave both deep folds alone when lifting the collar.
                high=high*(1.-ease((20.-ax)/7.)*ease((31.-z)/7.))
                sleeve*=c['sleeve']
            cowl=high*(.49+.51*lateral)+.17*sleeve
            relief=c['collar']*cowl*ease((y+3.)/20.)*ease((40.-y)/10.)
            expand=c.get('flare',0.)*lateral*high*ease((y+18.)/17.)
            if c.get('coat'):
                # Carry the whole collar across the front, preserving the
                # valleys between the upper pastry and both sleeves.
                v=ease((z-16.)/13.)*ease((41.2-z)/3.9)
                shoulder=ease((ax-5.)/12.)
                eta=ease((y+8.)/22.)
                relief=c['collar']*v*eta*(.73+.27*shoulder)
                relief*=1.-.77*ease((y-24.)/14.)*ease((19.-ax)/7.)
                relief+=c['coat']*ease((z-4.)/7.)*ease((32.-z)/10.)*eta
                expand=c['flare']*ease((ax-7.)/15.)*ease((z-2.)/9.)*ease((42.-z)/8.)
            if c.get('chest'):
                # Raise the original bib as a whole with a broad, shallow ramp.
                # The base of the pastry stays in its registered location.
                u=ease((z-21.)/10.)*ease((40.95-z)/4.)
                v=ease((y+6.)/19.)
                lift=c['chest']*u*v*ease((38.-y)/11.)
                relief=relief*(1.-u*.45)+lift
                expand+=c.get('arm',0.)*ease((ax-6.)/12.)*ease((z-3.)/10.)*ease((40.-z)/9.)*v
            return x-np.sign(x)*(arm*c['wing']+expand),y-relief-arm*c['shoulder']*ease((y-3.)/17.),z
        return x-np.sign(x)*arm*c['wing'],y-c['shoulder']*arm*ease((y-3.)/17.),z
    u,v,h=v3.displacement(x,y,z,drive)
    flank=np.abs(x-XC)
    if c.get('crest'):
        crown=c['crest']*ease((z-94.)/9.)
        h=h+(z-h)*crown
        v=v+(y-v)*crown
        u=u+(x-u)*crown
    _,_,d=v3.face_frame(x,y,z)
    # A forward bias carries the relief out of the minimum stock near the rail.
    gate=ease((flank-18.)/17.)*ease((z-40.)/14.)*ease((90.-z)/22.)
    if c.get('short'):
        gate*=ease((78.-z)/19.)
    dy=c['cheek']*gate*ease((20.-d)/14.)*ease((y+31.)/23.)
    if c.get('wisp'):
        # Preserve the valleys between the two tips as the ear passes over
        # the edge of the structural rail. No new strokes are modeled here.
        band=ease((z-48.)/9.)*ease((77.-z)/14.)*ease((flank-24.)/13.)*ease((51.-flank)/8.)
        lift=band*ease((y+21.)/18.)*ease((15.-y)/12.)
        dy+=c['wisp']*lift
        u=u-np.sign(x-XC)*c.get('spread',0.)*lift
    if c.get('lobe'):
        # Translate the ear as a whole past the locator rail. Fade across
        # the back and the chin so the curl retains its original width.
        patch=ease((z-43.)/13.)*ease((94.-z)/16.)*ease((flank-22.)/13.)
        patch*=ease((y+31.)/20.)*ease((23.-y)/15.)
        spread=c['lobe']*patch*ease((56.-flank)/16.)
        u=u-np.sign(x-XC)*spread
        dy+=patch*c['roll']
    if c.get('ear'):
        # Take the front edge rearwards above the two waves. Preserve the
        # original silhouette near the widest point and keep a 2 mm rim.
        weight=ease((flank-23.)/12.)*ease((y+22.)/14.)*ease((19.-y)/13.)
        ear=ease((z-61.)/10.)*ease((92.-z)/17.)
        dy-=weight*ear*c['ear']
    if c.get('sweep'):
        # Pull only the raised central tuft forward. The seam now lands
        # behind its tip and the optical opening is still cut afterwards.
        if c.get('crown_tip'):
            bias=c['crown_tip']
            tip=ease((z-101.5)/7.6)*ease((bias-np.abs(x-XC+1.35))/5.3)*ease((y+14.)/14.)
            dy=dy+c['sweep']*tip
        else:
            dy=dy+c['sweep']*ease((z-99.2)/8.5)*ease((22.-flank)/9.)*ease((y+16.)/16.)
    return u,v-dy,h

def build_table(group,c,field,meta,drive,carrier):
    h0,h1=(41.,96.) if group=='head' else (.5,40.)
    z=np.arange(h0,h1+STEP,STEP)
    theta=np.arange(NA)*2*np.pi/NA
    r=np.arange(14.,53.5,.285)
    x=np.sin(theta[:,None])*r+(XC if group=='head' else -.0344)
    y=np.cos(theta[:,None])*r
    table=[]
    for block in np.array_split(z,len(z)//4):
        u=x[None];v=y[None];h=block[:,None,None]
        art=v3.base_query(field,meta,*deflect(group,u,v,h,drive,c))
        wall=carrier(group,u,v,h)
        # Ignore rays that have no incoming artwork. Let the structural shell
        # close the missing area. Tangencies don't define the radius of a rim.
        def last(f):
            idx=np.argmax((f<=0)[:,:,::-1],axis=-1)
            top=f.shape[-1]-1-idx
            q=np.take_along_axis(f,top[:,:,None],axis=-1)[:,:,0]
            b=np.take_along_axis(f,np.minimum(top+1,f.shape[-1]-1)[:,:,None],axis=-1)[:,:,0]
            r0=r[top]
            return np.where(idx!=0,r0+.285*(-q)/np.maximum(b-q,1.e-6),0.)
        target=last(wall)
        actual=last(art)
        delta=np.where((actual>15.)&(target>15.),target-actual+c['reserve'],0.)
        table.append(np.clip(delta,0.,c['limit']))
    delta=np.vstack(table)
    if group=='head':
        gate=ease((z-44.)/9.)*ease((94.-z)/13.)
        # Window and rear bore use their own returns. Do not translate the center.
        band=ease((np.abs(np.sin(theta))-.58)/.36)
        sigma=(3.6/STEP,4.1*NA/(2*np.pi*39))
    else:
        gate=ease((z-.9)/3.8)*ease((40.-z)/3.7)
        band=ease((np.abs(np.sin(theta))-.32)/.36)
        sigma=(2.9/STEP,3.1*NA/(2*np.pi*31))
    delta*=np.outer(gate,band)
    mode=('nearest','wrap')
    smooth=nd.gaussian_filter(delta,sigma,mode=mode)
    # Smooth upper estimate, then an isotropic relaxation. A sharp maximum
    # would imprint a second outline beside the very details we want to save.
    lifted=nd.gaussian_filter(np.exp(.87*delta),sigma,mode=mode)
    upper=np.log(np.maximum(1.,lifted))/.87
    out=(smooth*.24+upper*.76)*c['gain']
    if c.get('chin') and group=='body':
        out*=1.-ease((z-29.)/9.)[:,None]*.50
        out*=1.-ease((13.-z)/10.)[:,None]*.44
    out*=gate[:,None]
    return out,h0

def sample(table,group,x,y,z,drive,c):
    data,h0=table
    # Both sides have identical section at the parting plane. Keep that
    # section local so the free surface soon returns to the artwork.
    seam=c['seam']
    v=y*ease((np.abs(y)-seam)/(2.4*seam))
    if c.get('edge'):
        # Keep a flat contact zone near the rim while reducing distortion
        # three millimetres from the split.
        v=np.sign(y)*np.maximum(0.,np.abs(y)-seam*ease((6.-np.abs(y))/4.))
        v=v*ease((np.abs(y)-seam)/c['edge'])
    if c.get('fair'):
        zone=ease((z-46.)/12.)*ease((94.-z)/18.)*ease((np.abs(x-XC)-27.)/10.)
        v=v+(y-v)*zone*c['fair']
    if c.get('join_width') and (not c.get('joint_body') or group=='body'):
        # Hold the parting section parallel, then use a near-identity map.
        # Its derivative stays near one outside the seam, preserving fine relief.
        a=np.maximum(0.,np.abs(y)-.38)
        v=y*a*a/(a*a+c['join_width']**2)
    u=x-(XC if group=='head' else -.0344)
    r=np.hypot(u,v)
    theta=np.arctan2(u,v)*(NA/(2*np.pi))%NA
    ix=np.floor(theta).astype(int)
    row=np.clip((z-h0)/STEP,0.,data.shape[0]-1.00001)
    iz=np.floor(row).astype(int)
    t=theta-ix
    s=row-iz
    a=data[iz,ix]*(1-t)+data[iz,(ix+1)%NA]*t
    b=data[iz+1,ix]*(1-t)+data[iz+1,(ix+1)%NA]*t
    scale=(a*(1-s)+b*s)*ease((r-11.)/16.)/np.maximum(1.e-9,r)
    return deflect(group,x-scale*u,v*(1.-scale),z,drive,c)

def form(g,cache,meta,c):
    # The S17 integration, optical cut and checks are identical. A spherical
    # opening avoids flattening a short groove with a cubic neighbourhood.
    field=np.load(cache/'field.npy',mmap_mode='r')
    step=make_shell.E['sampling_mm']
    lo=np.asarray(meta['lo']);hi=lo+np.array(meta['shape'])*meta['pitch_mm']
    lo=np.minimum(lo,[-44,-40,0]);hi=np.maximum(hi,[44,40,114])
    if g=='head':lo[2]=38.
    else:lo[2]=-2.6;hi[2]=43.
    x,y,z=[np.arange(a,b+step,step,dtype=float) for a,b in zip(lo,hi)]
    out=np.empty((len(x),len(y),len(z)),np.float32)
    for i in range(0,len(z),9):
        u,v,h=x[:,None,None],y[None,:,None],z[None,None,i:i+9]
        a=make_shell.query_grid(field,meta,u,v,h)
        f=smin(a,make_shell.carrier(g,u,v,h),c['join'])
        out[:,:,i:i+9]=f if c.get('fillet') else make_shell.openings(g,u,v,h,f)
    if c.get('fillet'):
        # Round the entrances to deep creases, preserving the leading ridge.
        # The edits are upstream of every functional cut and the original mold.
        ax=np.abs(x[:,None,None]-(XC if g=='head' else -.0344))
        yy=y[None,:,None]
        hh=z[None,None,:]
        if g=='head':
            w=ease((ax-31.)/6.)*ease((13.-np.abs(yy-1.))/7.)*ease((hh-58.)/7.)*ease((88.-hh)/8.)
            size=c['fillet']
        else:
            w=ease((ax-9.)/6.)*ease((28.-ax)/5.)*ease((hh-16.)/6.)*ease((36.-hh)/5.)*ease((yy-10.)/10.)
            size=c.get('bib_roll',1.)
        # Smooth only inward valleys. A uniform blur sends the arm through
        # the side of the pastry and softens the thin shadow under the collar.
        for _ in range(2):
            blur=nd.gaussian_filter(out,size/step,mode='nearest')
            out-=np.minimum(np.maximum(out-blur,0.),size)*w*.8
        del blur,w
        if c.get('relief'):
            # Recover low ridges in the incoming sculpture that are otherwise
            # softened by resampling. The contrast field is local and clamped.
            # Never erode S17 stock, functional cuts all run on the result.
            if g=='head':
                horn=ease((hh-99.)/5.)*ease((ax-8.)/6.)*ease((27.-ax)/7.)
                wave=ease((ax-29.)/5.)*ease((hh-48.)/7.)*ease((80.-hh)/14.)
                weight=horn+wave*ease((17.-np.abs(yy-1.))/6.)
            else:
                food=ease((yy-22.)/7.)*ease((hh-8.)/10.)*ease((34.-hh)/9.)
                sleeve=ease((hh-22.)/6.)*ease((39.-hh)/5.)*ease((yy-4.)/14.)
                weight=np.maximum(sleeve,food)
            # Subtract the narrower-scale blur as well to avoid amplifying
            # high frequency triangulation error.
            band=nd.gaussian_filter(out,.42/step,mode='nearest')
            band-=nd.gaussian_filter(out,1.49/step,mode='nearest')
            grad=weight*ease((2.3-np.abs(out))/1.9)
            out+=grad*np.clip(c['relief']*band,-.43,.31)
            for i in range(0,len(z),9):
                ix=np.s_[:,:,i:i+9]
                out[ix]=np.minimum(out[ix],make_shell.carrier(g,x[:,None,None],yy,hh[ix]))
            del band,grad,weight
        for i in range(0,len(z),9):
            ix=np.s_[:,:,i:i+9]
            out[ix]=make_shell.openings(g,x[:,None,None],yy,hh[ix],out[ix])
    if c.get('settle'):
        # Additional rotational margin, cut from free ends only.
        edge=41.23+c['settle']-z if g=='head' else z-39.58+c.get('hem',.26)
        for k in np.where(edge> -2.5)[0]:
            out[:,:,k]=smax(out[:,:,k],edge[k],.80)
    rad=c['radius']
    n=int(np.ceil(rad/step))
    window=np.sum((np.mgrid[-n:n+1,-n:n+1,-n:n+1]*step)**2,axis=0)<=rad**2
    out=nd.minimum_filter(nd.maximum_filter(out,footprint=window,mode='nearest'),footprint=window,mode='nearest')
    nd.gaussian_filter(out,c.get('polish',.185)/step,output=out)
    if c.get('land'):
        # Cut two parallel, full-width lands after smoothing. A fillet under
        # the ear can otherwise taper into a foil at the parting plane. Match
        # the two sides by sampling the very same interpolated centre section.
        stop=c['land']
        a=np.searchsorted(y,0.)-1
        t=-y[a]/step
        plane=(1-t)*out[:,a,:]+t*out[:,a+1,:]
        gate=(ease((np.abs(x[:,None])-29.)/6.)*ease((z[None,:]-53.)/10.)*
            ease((93.-z[None,:])/11.)) if g=='head' else 0.
        for k in np.where(np.abs(y)<stop+2.4)[0]:
            blend=gate*(1.-ease((abs(y[k])-stop)/2.4))
            out[:,k,:]+=(plane-out[:,k,:])*blend
    m=make_shell.from_grid(out,lo,step)
    parts=sorted(m.decompose(),key=lambda p:-abs(p.volume()))
    dropped=sum(abs(p.volume()) for p in parts[1:])
    stats=dict(before_mm3=m.volume(),retained_mm3=parts[0].volume(),discarded_mm3=dropped,
        disconnected=[round(p.volume(),4) for p in parts[1:21]],shape=make_shell.bounds_info(parts[0]))
    rules=make_shell.E
    if dropped>min(rules['max_fragment_mm3'],rules['max_discard_fraction']*abs(m.volume())):
        raise ValueError('成形出现较大分离件。')
    return parts[0],stats
