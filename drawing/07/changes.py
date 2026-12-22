"""Measure surface changes without treating the original device as a newly painted face.
Output is tabular projection data for the offline comparison plot. Inputs are never edited.
"""
import base64,sys,json
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]))
from studio.common import ROOT,atomic,read,dump,digest,safe_id

def runs32(packed):
    a=packed.ravel().astype('<u4')
    bounds=np.r_[0,1+np.flatnonzero(a[1:]!=a[:-1]),len(a)]
    # Store (value, count) pairs as little-endian 32-bit values.
    b=np.array([(a[i],j-i) for i,j in zip(bounds[:-1],bounds[1:])],dtype='<u4')
    raw=b.tobytes()
    assert np.array_equal(np.repeat(b[:,0],b[:,1].astype(int)),a)
    return base64.b64encode(raw).decode('ascii')

def compute(code,trial=False):
    from alignment import VIEWS,PPM,SIZE,Z0,AXIS,X0,tm,rays,iou
    from audit_parts import reloaded,PANEL,reference
    from scipy.ndimage import binary_fill_holes as fill
    job=(here/safe_id(code)/'diagnostics' if trial else ROOT/'jobs'/safe_id(code))
    shell=(job.parent/'test-fit/four/shell' if trial else ROOT/read(job/'result.json')['folder'])
    folder=shell.parent
    (job/'review').mkdir(exist_ok=True,parents=True)
    sources=[folder.parent/'masks.npz',folder/'raw_maps.npz',shell/'projection.npz']
    assert all(k.is_file() for k in sources)
    pref=read(shell/'fidelity.json');fit=read(folder/'fit.json')
    p=reloaded(shell)
    outside=tm.util.concatenate([p[k] for k in PANEL])
    device=tm.util.concatenate([m for k,m in reference().items() if k in ('glass','rear','base','lid','front')])
    stats=dict(size=SIZE,ppm=PPM,axis_x=X0,table=Z0,views={},parts=read(shell/'manifest.json')['sha256'],
        files={f.name:digest(f) for f in sources},definition='正交投影。轮廓比较会填内孔。深度按相同射线在两模型上的第一个交点计算，正值靠近观察者。未命中或只露出原内核不参与外壳表面深度分组。')
    packs={}
    with np.load(sources[0]) as t,np.load(sources[1]) as a,np.load(sources[2]) as b:
        for k in VIEWS:
            panel,dp=rays(outside,k,True);core,dc=rays(device,k,True)
            target=t[k];orig=a[k];final=b[k]
            u=a[k+'_d'];v=b[k+'_d']
            # Independently recast rays at the printable STL and original hardware.
            # A shared edge can have a numerical tie between two triangles.
            union=panel|core
            assert (union^final).sum()<=2
            expected=np.fmax(dp,dc)
            diff=np.abs(v-expected)
            assert np.count_nonzero(diff>.01)<=2
            exposed=final&core&(~panel|(dc>dp))
            compared=final&orig&np.isfinite(u)&np.isfinite(v)
            s=compared&~exposed
            change=v[s]-u[s];err=np.abs(change)
            assert len(err)>10000
            f0=fill(orig);f1=fill(final)
            pairs={}
            for tag,first,second,want in [
              ('art_raw',target,f0,fit['comparison']['silhouette'][k]),
              ('art_final',target,f1,pref['target_to_assembly']['silhouette'][k]),
              ('raw_final',f0,f1,pref['raw_to_assembly'][k]['iou'])]:
                score=round(float(iou(first,second)),5)
                assert score==want,(tag,k,score,want)
                pairs[tag]={'iou':score,'added':int((second&~first).sum()),'removed':int((first&~second).sum()),'same':int((first&second).sum())}
            stats['views'][k]=dict(axis=AXIS[k],pairs=pairs,visible_core=int(exposed.sum()),surface_pixels=len(err),
                common_pixels=int(compared.sum()),case_new_pixels=int((final&~orig&~exposed).sum()),range_mm=[float(change.min()),float(change.max())],
                median_mm=round(float(np.median(err)),4),p90_mm=round(float(np.percentile(err,90)),4),
                within_1_mm=int((err<=1).sum()),within_2_mm=int((err<=2).sum()),
                farther_2_mm=int((change< -2).sum()),nearer_2_mm=int((change>2).sum()),
                recast_misses=int((union^final).sum()),recast_over_001=int(np.count_nonzero(diff>.01)))
            # Six flags for calibrated artwork, filled and open silhouettes, device.
            # Signed depths in 0.1 mm steps for the cursor only. Two extra bits
            # preserve the classification before rounding to 0.1 mm.
            flags=(target.astype('u4')+2*f0+4*f1+8*exposed+16*orig+32*final).astype('u4')
            q=np.round(change*10).astype(np.int32)
            assert np.max(np.abs(q))<32767
            flags[s]|=(q.astype('u4')&65535)<<8
            flags[s]|=np.where(err<=1,0,np.where(err<=2,1,np.where(change>0,2,3))).astype('u4')<<6
            packs[k]=runs32(flags)
            print(k,'visible core',int(exposed.sum()),'sampled new shell',len(err),'under 2mm',round(np.mean(err<=2),4),'p90',round(np.percentile(err,90),3),flush=True)
    dump(job/'review/change.json',stats)
    data=json.dumps(dict(summary=stats,values=packs),ensure_ascii=False).replace('<','\\u003c')
    page=(here/'changes.html').read_text(encoding='utf8')
    assert page.count('/*DATA*/null')==1
    atomic(job/'changes.html',page.replace('/*DATA*/null',data))
    import subprocess
    blender=read(ROOT/'config/local.json')['blender']
    subprocess.run([blender,'-b','--factory-startup','--disable-autoexec','-t','6','--python-exit-code','1',
      '-P',str(here/'surface.py'),'--',code]+(['--trial'] if trial else []),cwd=ROOT,check=True,timeout=180)
    near=read(job/'review/surface-distance.json')
    assert near['inputs']==stats['files'] and all(near['views'][k]['n']==m['surface_pixels'] for k,m in stats['views'].items())
    final=page.replace('/*DATA*/null',data).replace('/*NEAR*/null',json.dumps(near,ensure_ascii=False).replace('<','\\u003c'))
    atomic(job/'changes.html',final)
    return stats

if __name__=='__main__':
    compute(sys.argv[1] if len(sys.argv)>1 else 'rain-09','--trial' in sys.argv)
