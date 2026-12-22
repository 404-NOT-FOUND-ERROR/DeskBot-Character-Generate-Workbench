import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from measure import *
for d in ('runs/dawn-01','runs/dawn-04','jobs/rain-01/round-A/precheck','jobs/rain-01/round-B/precheck','jobs/rain-01/round-C/precheck','jobs/rain-01/precheck'):
    r=ROOT/d;rec=read(r/'preflight.json')
    print(d)
    for k in ['left','right']:
        view=rec['views'][k];im=np.asarray(Image.open(r/'views'/(k+'.png')).convert('RGB'))
        f,info=foreground(im);t=np.array(view['px_to_camera'])
        z=(Z0-t[1,2]-np.arange(f.shape[0])*t[1,1])/PPM
        rows=np.nonzero((z>=53)&(z<=88))[0]
        a=f[rows,:]
        vals=[]
        for sign in (AXIS[k][1],-AXIS[k][1]):
            w=a.shape[1]
            x=w-1-a[:,::-1].argmax(axis=1) if sign>0 else a.argmax(axis=1)
            y=(x*t[0,0]+t[0,2]-X0)*sign/PPM
            b,c=np.polyfit(z[rows],y,1);e=y-b*z[rows]-c
            edge=im[rows[:,None],np.clip(x[:,None]-sign*np.arange(0,11),0,w-1)]
            sat=edge.max(axis=2)-edge.min(axis=2)
            lum=edge.mean(axis=2)
            neutral=((lum<235)&(sat<42)).any(1)
            dark=(lum<75).any(1)
            vals.append([round(-np.degrees(np.arctan(b)),1),round(abs(e).mean(),2),round(np.percentile(abs(e),90),2), round(np.ptp(y),1),round(neutral.mean(),2),round(dark.mean(),2)])
        print(k,vals)
