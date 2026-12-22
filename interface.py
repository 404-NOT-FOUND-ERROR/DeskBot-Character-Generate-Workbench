"""One S17 interface in world mm. No names, silhouettes, colours or landmarks from a role."""
from studio.mechanics import *
from studio import layout
from functools import lru_cache
from studio.show import scene_record,render
from scipy.ndimage import map_coordinates
PANEL=('head_front','head_back','body_front','body_back')
VIEWS=('front','left','back','right')
AXIS={'front':(0,-1),'left':(1,1),'back':(0,1),'right':(1,-1)} # horizontal on camera
CENTER=world_point(0,0,14.0462)
D_GLASS=55.152
SEAM=(41.23+39.58)/2
ROOT_G=ROOT/'guides'

def validate_core():
    c=core()
    for file,key in [(ASSETS/'s17.npz','s17_npz_sha256'),(ASSETS/'s17_internals.npz','internals_sha256'),(CONF/'printer.json','printer_config_sha256')]:
        if digest(file)!=c[key]:raise ValueError('硬件或工艺基线发生变化 '+str(file))
    assert len(c['components'])==18 and np.allclose(c['frame']['origin'],O,atol=1e-4)

def ease(u):
    t=np.clip(u,0.,1.)
    return t*t*(3.-2.*t)

def front_window(x,y,z):
    u,v,d=face_frame(x,y,z)
    r=np.sqrt(u*u+v*v+1.e-6)
    a=(np.abs(u)*.52573-v*.85065)/r
    b=(np.abs(u)*.85065+v*.52573)/r
    mic=np.exp(-(a/.29)**2)*ease(b*2.6)
    rise=smax(d-13.05,0.,1.8)
    # Expand continuously beyond the optical cone. No upper bound for a crown above it.
    aperture=30.10+.93*mic+(.518+.414*mic)*rise+.152*smax(rise-12.,0.,5.)
    return np.maximum((r-aperture)*.87,5.5-d)

def openings(g,x,y,z,f):
    if g=='head':
        f=smax(f,41.23-z,3.1)
        f=smax(f,-front_window(x,y,z),1.72)
        extra=smax(-y-28.,0.,4.2)
        spread=.21-.163*ease((71.18-z)/11.)
        bore=smax(np.hypot(x-XC,z-71.18)-12.62-spread*extra,y+14.,1.4)
        plug=roundrect(x-XC,z-43.30,24.2,22.1,3.25)-.036*extra
        f=smax(f,-bore,2.15)
        f=smax(f,-np.maximum(plug,y+14.),1.65)
    else:
        f=smax(f,.52-z,2.5)
        f=smax(f,z-39.58,1.05)
        slot=roundrect(x,z-4.1,24.3,15.8,3.36)-.09*smax(-y-28.,0.,4.)
        f=smax(f,-np.maximum(slot,y+13.2),1.7)
    return f

def carrier(g,x,y,z):
    if g=='head': return bare_head(x,y,z)
    return bare_body(x,y,z)-.22

def magnet_layout(key):
    hist=read(CONF/'history.json')
    def separation(q):
        a=np.asarray(q['points'])
        return min(np.linalg.norm(a-b) for h in hist.values() for b in [np.asarray(h['points']),np.asarray(h['points'])[::-1]])
    result=max([layout.plan(['S17',key],2,i) for i in range(64)],key=separation)
    layout.validate(result)
    result['separation_prior_pairs_xz_mm']=round(float(separation(result)),3)
    result['compared_sets']=len(hist)
    return result

def build_guide():
    validate_core()
    raw={}
    for g,box in [('head',[(-45,-38,38),(45,39,116)]),('body',[(-37,-36,-3),(37,36,43)])]:
        m=field_mesh(lambda x,y,z:openings(g,x,y,z,carrier(g,x,y,z)),box,.385,.013,3)
        save_np(ROOT_G/f'{g}.npz',m)
        raw.update(split_finish(m,g,[]))
    role=dict(still=True,title='S17 结构投影',layout={'points':[]},palette=['#BCBFD0'])
    spec=scene_record(ROOT_G,'blank',raw,'guide',route='正投影',role=role,custom_labels={k:np.zeros(len(tri(m).faces),dtype='i4') for k,m in raw.items()})
    for obj in spec['objects']:
        if obj['kind']=='body':obj['colors']=['#89A9AE']
    dump(ROOT_G/'scene.json',spec)
    dump(ROOT_G/'anchors.json',dict(screen=CENTER,diameter=D_GLASS,tilt=20,frame=core()['frame'],keep_out=core()['guards'],
          projection_width_mm=152,z_center_mm=62,views=AXIS,parts={k:bounds_info(m) for k,m in raw.items()}))
    render(ROOT_G,'front,left,back,right,hero',False,768,10)
    # Contact sheet of native, unmodified orthographic Blender renders, no generated image is repainted.
    from PIL import Image
    page=Image.new('RGB',(1536,1536),'white')
    for i,k in enumerate(VIEWS):
        q=Image.open(ROOT_G/(k+'.png'))
        assert q.size==(768,768)
        page.paste(q,(i%2*768,i//2*768))
    page.save(ROOT_G/'S17.png')
if __name__=='__main__':build_guide()
