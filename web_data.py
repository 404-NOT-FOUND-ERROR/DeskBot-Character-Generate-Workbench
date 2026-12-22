"""Create a file:// compatible, offline model and a read-only preview of each real trial slice."""
from studio.common import *
import re,struct,zipfile,math,zlib
from base64 import b64encode
from collections import Counter
W=ROOT/'web/data'
F=ROOT/'runs/dawn-06/four/shell'
D=F/'study/infill-8'
def js(path,name,obj):
    atomic(path,'window.'+name+'='+json.dumps(obj,default=encode,ensure_ascii=False,separators=(',',':'),allow_nan=False)+';\n')
def pack(data):
    return b64encode(zlib.compress(data,5)).decode('ascii')
def geometry(d=F,prefix=''):
    import trimesh as tm
    from scipy.spatial import cKDTree
    objects=read(d/'scene.json')['objects']
    frames=[]
    def append(v,f,k,name,group,kind,base,delta=None,rgb=None):
        # For sharp edges separate only vertex normals. Check a bijection of the original triangles.
        m=tm.Trimesh(v,f,process=False)
        s=tm.graph.smooth_shade(m,angle=np.deg2rad(36),facet_minarea=None)
        p=np.asarray(s.vertices,'<f4')
        t=np.asarray(s.faces,'<u4')
        ind=np.hstack(s.metadata['original_components']) if 'original_components' in s.metadata else np.arange(len(f))
        assert np.array_equal(np.sort(ind),np.arange(len(f)))
        assert np.array_equal(p[t],np.asarray(v,'<f4')[f[ind]]),k
        normals=np.rint(np.clip(s.vertex_normals,-1.,1.)*32767).astype('<i2')
        paint=b''
        if rgb is not None:
            iv=np.zeros(len(p),dtype='i4')
            iv[t.flatten()]=f[ind].reshape(-1)
            assert np.array_equal(v[iv],p)
            paint=np.asarray(rgb[iv],'u1').tobytes()
        body=p.tobytes()+t.tobytes()+normals.tobytes()+paint
        frames.append(dict(key=k,title=name,group=group,kind=kind,base=base,delta=delta or [0,0,0],paint=rgb is not None,
                         verts=len(p),faces=len(f),data=pack(body)))
    palette=dict(front='#D2CCC1',glass='#0F1924',rear='#B6B6B2',base='#BDBBB4',lid='#91A19E',
                 mag_hi='#927D63',mag_lo='#927D63',internal_02='#24887F',internal_03='#DDBE8D',internal_05='#424A55',
                 internal_06='#ADC4BF',internal_07='#179189',internal_08='#157467',internal_13='#414D52',internal_14='#366F86',internal_15='#3D7285')
    core=read(ASSETS/'core.json')
    with np.load(ASSETS/'s17.npz') as main,np.load(ASSETS/'s17_internals.npz') as aux:
        for comp in core['components']:
            k=comp['id']
            arr=main if (k+'_v') in main else aux
            append(arr[k+'_v'],arr[k+'_f'],k,comp['name'],comp['group'],'parts' if k.startswith('internal_') else 'core',
                    palette.get(k,'#86989F'))
    for row in objects:
        k=row['id']
        with np.load(d/row['npz']) as a:
            color=None
            if row.get('paint'):
                with np.load(d/'objects'/(k+'-rgb.npz')) as r:color=r['color']
            kind=row['kind']
            if kind=='mag' and k.startswith('body_id_'):kind='id'
            append(a['v'],a['f'],k,row['name'],row['group'],kind,row['colors'][0],row.get('delta'),color)
    assert Counter(r['kind'] for r in frames)['id']==2
    assert Counter(r['kind'] for r in frames)['mag']==16
    model=W/(prefix+'model.js')
    js(model,'S17_MODEL',frames)
    proof=[{k:v for k,v in r.items() if k!='data'} for r in frames]
    report=dict(items=proof,triangle_check=True,triangles=sum(x['faces'] for x in proof),
                sha256=digest(model),bytes=model.stat().st_size)
    dump(ROOT/'audit'/(prefix+'web-geometry.json'),report)
    print('model',len(proof),report['triangles'],report['bytes'])
PARAM=re.compile(r'([XYEIJ])([+\-.0-9]+)')
def paths(text):
    feat='';z=0;x=y=0.;first=text.index('; CHANGE_LAYER')
    assert 'M83' in text[first-1200:first]
    coords=[];offsets=[];heights=[];counts=Counter();arcs=0
    for cmd in text[first:].splitlines():
        if cmd.startswith('; Z_HEIGHT:'):
            z=float(cmd.split()[-1]);heights.append(z);offsets.append(len(coords))
        elif cmd.startswith('; FEATURE:'):feat=cmd.split(': ',1)[1].strip()
        elif cmd.startswith('; MACHINE_END_GCODE_START'):break
        elif cmd.startswith('M82'):raise ValueError('absolute extrusion')
        elif cmd.startswith(('G0 ','G1 ','G2 ','G3 ')):
            q={k:float(v) for k,v in PARAM.findall(cmd.split(';',1)[0])}
            xx,yy=x,y
            x=q.get('X',x);y=q.get('Y',y)
            if q.get('E',0)<=0 or (xx==x and yy==y) or not feat or feat=='Custom':continue
            if 'Support' in feat:code=3
            elif 'Brim' in feat or 'Skirt' in feat:code=4
            elif 'Outer wall' in feat:code=0
            elif 'wall' in feat or 'shell' in feat:code=1
            else:code=2
            counts[code]+=1
            if 'I' in q and 'J' in q:
                arcs+=1
                x0=xx+q['I'];y0=yy+q['J'];r=math.hypot(q['I'],q['J'])
                a=math.atan2(yy-y0,xx-x0);b=math.atan2(y-y0,x-x0)
                s=1 if cmd.startswith('G3') else -1;delta=((b-a)*s)%(2*math.pi)*s
                # 0.03 mm chord precision in the viewer. No executable paths leave the local cache.
                n=max(1,math.ceil(abs(delta)/(2*math.acos(1-min(1.,.03/max(r,.03))))))
                for step in range(1,n):
                    phi=a+delta*step/n
                    x1=x0+r*math.cos(phi);y1=y0+r*math.sin(phi)
                    coords.append((code,xx,yy,x1,y1));xx,yy=x1,y1
            coords.append((code,xx,yy,x,y))
    offsets.append(len(coords))
    a=np.array(coords);a[:,1:]*=100
    assert min(np.diff(offsets))>0 and min(np.diff(heights))>0 and a.min()>=0 and a.max()<=18000
    assert len(heights)==text.count('; CHANGE_LAYER')
    return dict(z=heights,offsets=offsets,xy=pack(np.rint(a).astype('<u2').tobytes()),extrusions=sum(counts.values()),arcs=arcs)
def plates(d=D,prefix=''):
    cup={}
    for q in (TEMP/'bambu').glob('*/verified.json'):
        src=q.parent/'sliced.3mf'
        if src.is_file():cup[read(q)['sha256']]=src
    report=[]
    rec=read(d/'slice.json')
    for i,r in enumerate(rec['projects']):
        src=cup[r['sha256']]
        assert digest(src)==r['sliced_sha256']
        assert digest(d/'plates'/r['project'])==r['sha256']
        with zipfile.ZipFile(src) as z:
            q=paths(z.read('Metadata/plate_1.gcode').decode())
        path=W/(prefix+'plate-'+str(i)+'.js')
        js(path,'PLATE_'+str(i),q)
        report.append(dict(index=i,name=r['project'],plate_sha256=r['sha256'],slice_sha256=r['sliced_sha256'],
                          grams=r['grams'],seconds=r['seconds'],layers=len(q['z']),segments=q['extrusions'],
                          arcs=q['arcs'],bytes=path.stat().st_size,web_sha256=digest(path)))
        msg([i,len(q['z']),q['extrusions'],path.stat().st_size])
    dump(ROOT/'audit'/(prefix+'web-plates.json'),report)
if __name__=='__main__':
    W.mkdir(parents=True,exist_ok=True)
    if 'plates' in sys.argv or len(sys.argv)==1:plates()
    if 'geometry' in sys.argv or len(sys.argv)==1:geometry()
    if 'rain' in sys.argv:
        d=ROOT/'runs/rain-01-fit/four/shell'
        geometry(d,'rain-')
        plates(d/'study/infill-8','rain-')
