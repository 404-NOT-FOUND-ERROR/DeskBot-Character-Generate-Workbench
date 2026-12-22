"""Check independent local reconstruction and a subsequent cold re-slice at separate levels."""
from web_data import *
from studio.loadcase import cache_index
from collections import defaultdict
from base64 import b64decode
from zipfile import ZipFile
from scipy.spatial import cKDTree
def packet(src):
    with ZipFile(src) as z:
        text=z.read('Metadata/plate_1.gcode').decode()
    parsed=paths(text);offs=parsed['offsets']
    codes=np.frombuffer(zlib.decompress(b64decode(parsed['xy'])),dtype='<u2').reshape(-1,5)
    return [codes[x:y] for x,y in zip(offs,offs[1:])],parsed['z']
def sample(segments):
    p=segments[:,1:3].astype(float)*.01;d=segments[:,3:].astype(float)*.01-p
    n=np.maximum(1,np.ceil(np.linalg.norm(d,axis=1)/.08).astype(int))
    ind=np.repeat(np.arange(len(n)),n)
    start=np.cumsum(n)-n
    r=(np.arange(len(ind))-start[ind])/n[ind]
    return np.vstack((p[ind]+r[:,None]*d[ind],p+d))
def outer_layers(src,twice):
    a,h=packet(src);b,h2=packet(twice)
    assert h==h2
    mismatch=Counter();totals=Counter();exact=Counter();distances=[]
    for n,(i,j) in enumerate(zip(a,b),1):
        for k in range(5):
            x=i[i[:,0]==k];y=j[j[:,0]==k]
            if not len(x) and not len(y):continue
            totals[k]+=1
            if np.array_equal(x,y):exact[k]+=1;continue
            mismatch[k]+=1
            if k>0:continue
            if len(x)==0 or len(y)==0:raise ValueError('外壁层缺失')
            a1=sample(x);a2=sample(y)
            err=max(cKDTree(a1).query(a2)[0].max(),cKDTree(a2).query(a1)[0].max())
            distances.append([n,round(float(err),5)])
    return dict(layers=len(h),nonempty_layers_by_category=dict(totals),exact_layers_by_category=dict(exact),
                different_layers_by_category=dict(mismatch),outer_changed_layers=len(distances),
                biggest_outer_sample_distance_mm=max([r[1] for r in distances] or [0.]),
                worst=sorted(distances,key=lambda l:-l[1])[:6])
def run_compare():
    src=ROOT/'runs/dawn-04'
    fresh=ROOT/'runs/independent-fit'
    finished=ROOT/'runs/independent-final/four/shell/study/infill-8'
    raw={k:digest(src/k/'raw.glb')==digest(fresh/k/'raw.glb') for k in ('one','four')}
    assert not (fresh/'reused.json').exists()
    assert all(raw.values())
    main=read(D/'parts.json')
    exact={k:digest(D/item['file'])==digest(finished/item['file'])==item['sha256'] for k,item in main.items()}
    assert all(exact.values()) and len(exact)==8
    first=read(D/'slice.json');other=ROOT/read(ROOT/'audit/reslice.json')['folder'];second=read(other/'slice.json')
    earlier=cache_index()
    later={read(z)['sha256']:z.parent/'sliced.3mf' for z in (other/'bambu').glob('*/verified.json')}
    results={}
    for a,b in zip(first['projects'],second['projects']):
        name=a['project']
        assert name==b['project']
        with ZipFile(D/'plates'/name) as x, ZipFile(other/'plates'/name) as y:
            names={n for n in x.namelist() if n.endswith('.model')}
            assert names=={n for n in y.namelist() if n.endswith('.model')}
            assert all(x.read(n)==y.read(n) for n in names)
            k='Metadata/project_settings.config'
            u=json.loads(x.read(k));v=json.loads(y.read(k))
            diff=[i for i in u if u[i]!=v.get(i)]
        rec=outer_layers(earlier[a['sha256']],later[b['sha256']])
        results[name]=dict(**rec,model_xml_equal=True,settings_delta_keys=diff,grams=[a['grams'],b['grams']],seconds=[a['seconds'],b['seconds']])
        print(name,rec['outer_changed_layers'],rec['biggest_outer_sample_distance_mm'],diff)
    dump(ROOT/'audit/repeatability.json',dict(raw_glb_bytes=raw,stl_bytes=exact,cold_slice=results,original_total_seconds=first['total_seconds'],
          cold_total_seconds=second['total_seconds'],original_grams=first['total_grams'],cold_grams=second['total_grams'],
          layer_keys=['外壁','内壁和悬垂','填充和表面','支撑','边缘'],method='独立混元推理和制壳，可复用已有的距离场缓存。另从空缓存重切。比较完整 3MF 的模型 XML；外壁路径在 0.01 mm 量化、圆弧 0.03 mm 弦差的预览上取样，两次采样点间隔不超过 0.08 mm，比较双向最近距离。'))
if __name__=='__main__':run_compare()
