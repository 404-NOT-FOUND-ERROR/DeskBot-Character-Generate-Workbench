"""Frozen S17 reference, conservative mold volumes and tested keep-out shapes."""
from .solid import *
from scipy.spatial import ConvexHull
from functools import lru_cache
import math

GROUPS={'head':['front','glass','rear'],'body':['base','lid']}
Y=[0,1,0]; Z=[0,0,1]
# No geometry from head or base is included in print meshes.
def reference():
    with np.load(ASSETS/'s17.npz') as d:
        return {k:tm.Trimesh(d[k+'_v'],d[k+'_f'],process=False) for k in ['front','glass','rear','base','lid','mag_hi','mag_lo']}

def set_core():
    data=read(ASSETS/'s17_source.json')
    p=cfg(); ref=reference()
    frame=data['frame'];O=np.array(frame['origin']); u,v,w=np.array(frame['axes'])
    headbottom=min(ref[i].bounds[0,2] for i in GROUPS['head'])
    bodytop=max(ref[i].bounds[1,2] for i in GROUPS['body'])
    data.update(
        id='S17',coordinates='+Y 向前，+Z 向上。XY 原点在转轴，Z 原点在桌面。单位 mm。',
        nominal_gap_mm=float(headbottom-bodytop),
        provisional={'kind':'yaw','planning_sweep_deg':[-180,180],
                     'hardware_limits_deg':None,'bearing_runout_mm':None,'torque_limit':None,
                     'notes':'全圈仅用于模型包络验证。实际转角、装配偏摆和可用扭矩待测。'},
        guards={
            'face':dict(center=O+w*14.05,axis=w,radius=28.0,depth=50,source='圆屏正面及边框'),
            'speaker':dict(center=[.238,-16,71.18],radius=12.0,source='后壳声孔阵列与扬声器'),
            'head_io':dict(center=[.238,-15,48.0],width=20.5,range_z=[42,53.0],source='头部背面 Type-C 与卡槽'),
            'base_io':dict(center=[0,-16,5.65],width=19.5,range_z=[1.5,10.3],source='圆孔、Type-C、拨杆和插头外壳'),
            'slide':dict(centers=[[0,26.80,19.38],[0,25.05,31.2]],radius=6.0,
                        source='原厂 ball only STEP 包围盒。中心外移量与轨迹为估算，需实机拟合。'),
            'split':dict(head_floor_z=41.23,body_top_z=39.58,source='外壳设计值')
        },outer={},assembly='先装身体后装头套，主体分片沿正负 Y 直线合拢。两片拼缝面法向为 Y。')
    o={q['id']:q for q in data['components']}
    for name,keys in GROUPS.items():
        verts=np.vstack([ref[k].vertices for k in keys])
        lo=verts.min(0);hi=verts.max(0)
        # The projection to the split plane prevents undercuts during straight assembly.
        xz=verts[:,[0,2]]
        av=xz[ConvexHull(xz).vertices]
        proj=np.c_[av[:,0],np.zeros(len(av)),av[:,1]]
        norm,supp=tangent_planes(np.vstack([verts,proj]),4)
        ctr=(lo+hi)/2
        # Re-project the *polyhedral* outer approximation as well. A finite set of
        # tangent planes can protrude beyond the exact vertex silhouette at the seam.
        raw=planes_solid(norm,supp,ctr)
        r=tri(raw).vertices.copy()
        r[:,1]=0
        supp=np.maximum(supp,np.max(r@norm.T,axis=0))
        raw=M.hull_points(np.vstack([tri(raw).vertices,r]))
        np.savez_compressed(ASSETS/(name+'_planes.npz'),n=norm,h=supp,ctr=ctr)
        report={}
        for title,d in [('raw',0),('fit',p['fit_mm']),('min',p['fit_mm']+p['minimum_skin_mm']+.18)]:
            a=planes_solid(norm,supp,ctr,d) if d else raw
            assert not a.is_empty()
            save_np(ASSETS/(name+'_'+title+'.npz'),a)
            report[title]=round(a.volume(),2)
        data['outer'][name]=dict(objects=keys,bounds=[lo,hi],dimensions=hi-lo,centroid_box=ctr,
            fit_mm=p['fit_mm'],support_planes=len(norm),conservative_volume_mm3=report)
        msg(f'{name} {np.round(hi-lo,3)} · {len(norm)} 个外包络约束面')
    data['s17_npz_sha256']=digest(ASSETS/'s17.npz')
    data['internals_sha256']=digest(ASSETS/'s17_internals.npz')
    data['printer_config_sha256']=digest(CONF/'printer.json')
    dump(ASSETS/'core.json',data)
    return data

def core():return read(ASSETS/'core.json')
def mold(group,kind='fit'):
    p=cfg();data=core()['outer'][group]
    if kind in ('fit','min') and abs(data['fit_mm']-p['fit_mm'])>1e-7:
        with np.load(ASSETS/(group+'_planes.npz')) as d:
            margin=p['fit_mm']+(0 if kind=='fit' else p['minimum_skin_mm']+.18)
            return planes_solid(d['n'],d['h'],d['ctr'],margin)
    return manifold(open_np(ASSETS/f'{group}_{kind}.npz'))
def guard_solids(group):
    g=core()['guards']
    # independent reference cylinders/boxes, smaller than the cut tools
    if group=='head':
        f=g['face']; w=np.array(f['axis']); s=g['speaker']
        parts={'screen':rod(np.array(f['center'])+24.995*w,w,28.0,50.0,n=144),
            'speaker':yrod(s['center'][0],-36,s['center'][2],s['radius'],40,112),
            'head_usb_sd':block([.238,-35,47.5],[20.5,40,11])}
        for k,q in zip(('mic_left','mic_right'),core()['frame']['mic']):
            w=np.array(q['direction'])
            parts[k]=rod(np.array(q['origin'])+20*w,w,.92,40,1.9,64)
        return parts
    return {'base_io':block([0,-36,5.9],[19.5,40,8.8])}
def main():
    if not (ASSETS/'s17.npz').is_file():
        run([exe('blender'),'-b',ROOT/cfg('local')['source'],'-t','8','--disable-autoexec','--python-exit-code','1','-P',ROOT/'tools/extract_core.py'],log=TEMP/'extract.log')
    msg('建立内核基准'); d=set_core()
    msg('高度差 %.3f mm'%d['nominal_gap_mm'])
if __name__=='__main__':main()
