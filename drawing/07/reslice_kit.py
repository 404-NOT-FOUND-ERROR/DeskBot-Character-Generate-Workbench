"""Reopen the three *delivered* 3MFs in a fresh Bambu Studio CLI profile.
Check extrusion geometry. Never communicate with or produce output for a printer.
"""
from pathlib import Path
import sys,zipfile,tempfile,os,hashlib
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from studio.common import ROOT,read,dump,TEMP,exe,digest,signature,safe_id
from studio import slicer,loadcase
from studio.plate_fit import bounds,extrusion
from web_data import paths
import numpy as np
from scipy.spatial import cKDTree
from base64 import b64decode
import zlib,json

def compare(old,new):
    """Measure wall loci independently of command order or arc subdivision."""
    def unpack(v):
        return np.frombuffer(zlib.decompress(b64decode(v['xy'])),dtype='<u2').reshape(-1,5)
    def points(m):
        m=m[m[:,0]==0,1:].astype(float)/100
        a=m[:,:2];vec=m[:,2:]-a
        steps=np.maximum(np.ceil(np.linalg.norm(vec,axis=1)/.10).astype(int),1)
        i=np.repeat(np.arange(len(m)),steps+1)
        t=(np.arange(len(i))-(np.cumsum(steps+1)-steps-1)[i])/steps[i]
        return a[i]+vec[i]*t[:,None]
    assert old['z']==new['z']
    e1,e2=unpack(old),unpack(new)
    def layer(d,b,i):return b[d['offsets'][i]:d['offsets'][i+1]]
    n=stable=0;covered=0;worst=0.;changed=0
    for j,z in enumerate(old['z']):
        x,y=layer(old,e1,j),layer(new,e2,j)
        if np.array_equal(x,y):stable+=1
        a=points(x);b=points(y)
        assert (len(a)>0)==(len(b)>0)
        if not len(a):continue
        distances=np.r_[cKDTree(a).query(b)[0],cKDTree(b).query(a)[0]]
        worst=max(worst,float(distances.max()))
        covered+=int(np.sum(distances<=.2));n+=len(distances)
        changed+=int(distances.max()>.2)
    return dict(ordered_layers_identical=stable,wall_samples=n,within_point_2mm=covered,
                layers_with_larger_difference=changed,max_sample_distance_mm=round(worst,4),outer_coverage=covered/n)

def decode(f,profile):
    with zipfile.ZipFile(f) as z:
        assert not z.testzip()
        items=[k for k in z.namelist() if k.lower().endswith('.gcode')]
        assert items==['Metadata/plate_1.gcode']
        g=z.read(items[0]).decode('utf8')
        bed=np.asarray(profile['bed_mm'])
        lines=extrusion(g,bed)
        geom=bounds(z,bed)
        assert lines['centreline_margin_mm']-.55>=profile['bed_margin_mm']-.05
        d=paths(g)
        cfg=json.loads(z.read('Metadata/project_settings.config'))
        assert cfg['printer_settings_id']==profile['machine'] and cfg['curr_bed_type']==profile['bed_type']
        assert cfg['filament_settings_id'][0]==profile['filament'] and float(cfg['layer_height'])==profile['layer_mm']
        return d,{'commands':d['extrusions'],'layers':len(d['z']),'path_sha256':signature(d),
            'margin_mm':round(float(lines['centreline_margin_mm']-.55),3),'objects':int(geom['obj_count']),
            'max_z':d['z'][-1],'arcs':d['arcs']}

def run(jobname):
    assert __debug__
    job=ROOT/'jobs'/safe_id(jobname)
    project=read(job/'result.json')
    engine=ROOT/project['folder']
    sl=read(engine/'study/infill-8/slice.json')
    assert project['job']==jobname and sl['slice_ok']
    kit=job/(jobname+'-A1mini.zip')
    before=digest(kit)
    record={'kit_sha256':before,'cold_profile':True,'commercial_service':False,'hardware':False,'plates':[],
      'scope':'从交付包直接读取三盘 3MF，在空白用户配置下独立切片。核对层数、挤出段类型、顺序和量化到 0.01 毫米的端点。弧线预览的弦误差上限 0.03 毫米。未连接打印机。'}
    cached=loadcase.cache_index()
    with zipfile.ZipFile(kit) as archive,tempfile.TemporaryDirectory(prefix='verify-',dir=TEMP/'tmp') as dest:
        for row in sl['projects']:
            k=row['project'];assert Path(k).name==k
            directory=Path(dest)/Path(k).stem
            directory.mkdir()
            f=directory/'project.3mf'
            f.write_bytes(archive.read('plates/'+k))
            assert digest(f)==row['sha256']
            old=cached[row['sha256']]
            assert digest(old)==row['sliced_sha256']
            origdata,original=decode(old,sl['printer'])
            env={k:str(directory/k) for k in ('APPDATA','LOCALAPPDATA','USERPROFILE')}
            for path in env.values():Path(path).mkdir()
            cmd=[exe('bambu'),'--debug','2','--slice','0','--export-3mf','sliced.3mf',f.name]
            recovered=slicer.run_slice(cmd,directory,env,600,grace=40.)
            target=directory/'sliced.3mf'
            rep=read(directory/'result.json')
            assert rep['return_code']==0 and len(rep['sliced_plates'])==1
            p=rep['sliced_plates'][0]
            pathdata,measurement=decode(target,sl['printer'])
            g=round(sum(f['total_used_g'] for f in p['filaments']),2)
            seconds=round(p['total_predication'])
            assert measurement['objects']==len(p['objects'])
            comparison=compare(origdata,pathdata)
            verification=all(original[w]==measurement[w] for w in ('objects','layers','max_z'))
            verification&=abs(g-row['grams'])<=.05 and abs(seconds-row['seconds'])<=10
            verification&=comparison['outer_coverage']>.999 and comparison['max_sample_distance_mm']<=.40
            print('paths',original==measurement,'outer',comparison,'pass',verification,flush=True)
            record['plates'].append(dict(original=original,recheck=measurement,project=k,project_sha256=row['sha256'],
               grams=g,seconds=seconds,previous_exit_recovered=row['exit_recovered'],repeat_exit_recovered=recovered,
               repeat_return_code=rep['return_code'],paths_identical=original==measurement,
               outer= comparison,verified=verification,previous_grams=row['grams'],previous_seconds=row['seconds']))
            print(k,measurement,g,seconds,'exit_recovered',recovered,flush=True)
    assert before==digest(kit) and len(record['plates'])==3
    record['tolerance']='制造核对与命令全同分开报告。各层外墙中心线按不超过 0.10 毫米间隔双向采样，要求在 0.20 毫米以内的比例超过 99.9%，最大采样差不超过 0.40 毫米。每盘耗材允许相差 0.05 克，时间 10 秒，层高序列和对象数须相同。限值仅用于本次复切比较。'
    record['all_verified']=all(v['verified'] for v in record['plates'])
    dump(job/'review/reslice.json',record)
    assert record['all_verified']
    return record
if __name__=='__main__':run(sys.argv[1] if len(sys.argv)>1 else 'rain-09')
