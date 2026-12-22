"""Signed inspection data for local HTML. All measurements from matched orthographic mesh rays."""
from web_data import F,ROOT,W,pack,js
from studio.common import *
import math
def export():
    cfgcam=cfg('rules')['camera']
    n=int(round(cfgcam['frame_mm']/cfgcam['pixel_mm']))
    ppm=1/cfgcam['pixel_mm']
    out=dict(n=n,ppm=ppm,z0=n*.5+cfgcam['z_center']*ppm,scale=100,miss=-32768,views={})
    proof=read(F/'fidelity.json')['raw_to_assembly']
    result={}
    data=[ROOT/'runs/dawn-04/four/raw_maps.npz',ROOT/'runs/dawn-05/four/shell/projection.npz',F/'projection.npz']
    with np.load(data[0]) as raw,np.load(data[1]) as plain,np.load(data[2]) as assembly:
        for k in ('front','left','back','right'):
            valid0=raw[k];valid1=plain[k];valid2=assembly[k]
            a=raw[k+'_d'];b=plain[k+'_d'];c=assembly[k+'_d']
            assert np.array_equal(valid0,np.isfinite(a)) and np.array_equal(valid1,np.isfinite(b)) and np.array_equal(valid2,np.isfinite(c))
            assert a.shape==b.shape==c.shape==(n,n)
            row={};deltas=[];valid=[]
            for i,old in enumerate((a,b)):
                use=np.isfinite(old)&np.isfinite(c)
                d=c-old
                diff=np.abs(d[use])
                if not i:
                    t=proof[k]
                    assert len(diff)==t['pixels_compared']
                    assert abs(float(np.median(diff))-t['median_depth_change_mm'])<1.e-5
                    assert abs(float(np.percentile(diff,90))-t['p90_depth_change_mm'])<1.e-5
                mm=lambda v:round(float(v),5)
                stat=dict(common=int(use.sum()),median=mm(np.median(diff)),p90=mm(np.percentile(diff,90)),
                     within1=mm(np.mean(diff<1)),recede1=mm(np.mean(d[use]<-1)),
                     rise025=mm(np.mean(d[use]>.25)),added_mm2=mm((~np.isfinite(old)&np.isfinite(c)).sum()/ppm**2),
                     removed_mm2=mm((np.isfinite(old)&~np.isfinite(c)).sum()/ppm**2))
                row['fit' if not i else 'relief']=stat
            quant=[]
            for d in (a,b,c):
                mask=np.isfinite(d)
                q=np.full_like(d,out['miss'],dtype='<i2')
                q[mask]=np.rint(d[mask]*out['scale']).astype('<i2')
                assert np.max(abs(q[mask].astype('f8')/out['scale']-d[mask]))<=.00501
                assert np.array_equal(q!=out['miss'],mask)
                quant.append(q)
            block=np.stack(quant).tobytes()
            buf=pack(block)
            import base64,zlib
            assert zlib.decompress(base64.b64decode(buf))==block
            result[k]=row
            out['views'][k]=dict(**row,buffer=buf)
    js(W/'depth.js','S17_DEPTH',out)
    dump(ROOT/'audit/depth-proof.json',dict(measurement='共同可见像素的首交点深度差。深度朝向相机为正，沿每个方向取正交射线。侧面不表示壁厚。',sources={str(k.relative_to(ROOT)):digest(k) for k in data},statistics=result,
        tested_rays=n*n*3*4,pixel_mm=1/ppm,max_single_depth_quantization_error_mm=.00501,media_sha256=digest(W/'depth.js')))
    print(result['front'],(W/'depth.js').stat().st_size,flush=True)
if __name__=='__main__':export()
