"""Independent source -> model -> assembly checks in the S17 register.
Do not use the oblique view to fit either the CAD camera or the reconstructed mesh.
"""
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from PIL import Image
import cv2, trimesh as tm, gc
from studio.common import ROOT,read,dump,atomic,digest,signature
from studio.turnaround import ORDER, BASE, LIMITS, LABEL, HEIGHT, intent_window, rnd, compare, fail
from studio.solid import open_np
from alignment import SIZE, PPM, Z0, AXIS
from measure import foreground

def mesh45(mesh,res=640):
    """Calibrated pinhole camera, no relative crop or scale search."""
    g=read(intent_window.GEOM)
    p=np.array(g['camera']['P'])
    cam=-np.linalg.solve(p[:,:3],p[:,3])
    if not np.allclose(cam,g['camera']['position'],atol=2e-4):raise ValueError('意向相机与内核不匹配')
    y,x=np.mgrid[:res,:res]
    xy=np.array([(x.ravel()+.5)*g['size']/res,(y.ravel()+.5)*g['size']/res,np.ones(res*res)]).T
    d=xy@np.linalg.inv(p[:,:3]).T;d/=np.linalg.norm(d,axis=1)[:,None]
    hits=np.concatenate([mesh.ray.intersects_first(np.broadcast_to(cam,v.shape).copy(),v) for v in np.array_split(d,9)])
    return (hits>=0).reshape(res,res)

def intended_shape(photo,n):
    img=np.asarray(Image.open(photo).convert('RGB'))
    # Tolerate a faint floor shadow and measure sensitivity away from the object.
    result=[]
    for threshold in (220,230,240):
        m=img.min(2)<threshold
        _,lab,s,_=cv2.connectedComponentsWithStats(m.astype('uint8'))
        inds=1+np.nonzero(s[1:,4]>=.025*len(m)**2)[0]
        fill=nd.binary_fill_holes(np.isin(lab,inds))
        result.append(cv2.resize(fill.astype('uint8'),(n,n),interpolation=cv2.INTER_NEAREST)>0)
    return result

def silhouette_mark(m):
    shapes,_=cv2.findContours(m.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    return [np.round(cv2.approxPolyDP(s,.8,True).reshape(-1,2)/len(m),5).tolist()
            for s in shapes if cv2.contourArea(s)>64]

def fifth(mesh,dest,photo):
    n=640;got=mesh45(mesh,n)
    masks=intended_shape(photo,n)
    line=round(.616*n)
    rows=[compare(goal,got) for goal in masks]
    tgt=masks[1]
    return dict(oblique_iou=rnd(rows[1]),sensitivity=[rnd(a) for a in rows],intent=digest(photo),
          camera_sha256=digest(intent_window.GEOM),true_held_out=True,refit=False,
          head=rnd(compare(tgt[:line],got[:line])),body=rnd(compare(tgt[line:],got[line:])),
          source_lines=silhouette_mark(tgt),model_lines=silhouette_mark(got))

def orthos(folder,maps):
    rows={}
    with np.load(folder/'masks.npz') as ref,np.load(maps) as got:
        for k in ORDER:
            a=ref[k]
            b=got[k].astype(bool)
            assert a.shape==b.shape==(SIZE,SIZE)
            z=(Z0-np.arange(SIZE)-.5)/PPM
            body=z<HEIGHT; head=z>=HEIGHT
            edges=[m&~nd.binary_erosion(m) for m in (a,b)]
            diffs=[]
            for x,y in [edges,edges[::-1]]:
                d=nd.distance_transform_edt(~y)/PPM
                diffs.append(np.column_stack((d[x],z[np.nonzero(x)[0]])))
            ds=np.vstack(diffs)
            # An unknown internal gap at the axle may be filled by the raw model.
            # It remains in the full scores. Motion is tested by the real 3D sweep.
            periphery=ds[np.abs(ds[:,1]-HEIGHT)>2.5,0]
            seam=np.abs(z-HEIGHT)<.4
            rows[k]=dict(iou=rnd(compare(a,b)),head=rnd(compare(a[head],b[head])),
               body=rnd(compare(a[body],b[body])),outer_p95_mm=rnd(np.percentile(periphery,95)),
               all_p95_mm=rnd(np.percentile(ds[:,0],95)),all_p50_mm=rnd(np.median(ds[:,0])),
               seam_ink_mm=rnd(b[seam].sum(1).max()/PPM),source_lines=silhouette_mark(a),model_lines=silhouette_mark(b))
    return rows

def mesh_stats(m):
    f=m.faces
    idx=np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
    key=idx.min(1)+idx.max(1).astype(np.int64)*len(m.vertices)
    unique,count=np.unique(key,return_counts=True)
    return dict(faces=len(f),vertices=len(m.vertices),open_edges=int((count==1).sum()),
        nonmanifold_edge_count=int((count>2).sum()),finite=bool(np.isfinite(m.vertices).all()),
        raw_direct_print=False)

def review_model(folder,arm='four',final=False):
    import pipeline_v3
    job=Path(folder)
    data=read(job/'input-proof.json'); model=job/arm
    src=read(model/'fit.json')
    if digest(job/'concept.png')!=data['intent'] or digest(job/'sheet.png')!=data['ready']:
        raise ValueError('图稿已变化，请重新验证。')
    if src['source_sha256']!=digest(model/'raw.glb'):raise ValueError('三维来源与已对位模型不一致。')
    dest=model/'shell' if final else model
    report=dest/'projection-audit.json'
    dump(report,dict(passed=False,route='review'))
    errors=[];advice=[]
    if final:
        from audit_parts import require,PANEL,reloaded,reference
        flags=require(dest)
        pieces=reloaded(dest)
        if not flags['geometry_validated'] or not flags['mesh_audit']:raise ValueError('请先进行实体检查。')
        shell=tm.util.concatenate([pieces[k] for k in PANEL]+[m for k,m in reference().items() if k in ('glass','rear','base','lid','front')])
        mfile=dest/'projection.npz'
    else:
        shell=open_np(model/'aligned.npz')
        mfile=model/'raw_maps.npz'
    rows=orthos(job,mfile)
    hold=fifth(shell,dest,job/'concept.png')
    if (model/'import.json').exists():
        hold['true_held_out']=None
        hold['source_note']='导入的外部网格无法验证远端实际采用的参考视图。'
    stats=None if final else mesh_stats(shell)
    avg=float(np.mean([r['iou'] for r in rows.values()]))
    worst=min(r['iou'] for r in rows.values())
    minpart=min(min(r['head'],r['body']) for r in rows.values())
    outer=max(r['outer_p95_mm'] for r in rows.values())
    del shell; gc.collect()
    if final:
        fid=read(dest/'fidelity.json')
        fail(fid['passed'] and fid['raw_to_assembly_avg']>=LIMITS['final_to_raw_mean'],errors,'壳体改变了太多已通过的三维轮廓。')
        fail(avg>=LIMITS['final_iou_mean'],errors,'装配后轮廓变化过大，回查内核容纳和画稿。')
        optical=None
    else:
        fail(src['passed'] and avg>=LIMITS['raw_iou_mean'] and worst>=LIMITS['raw_iou_worst'],errors,
             '四向轮廓重合不足，按差异图回查透视、两侧形体与同一稿件。')
        fail(minpart>=LIMITS['raw_part_min'],errors,'独立头部或衣身偏差过大。检查四面白缝、衣身和脚底。')
        fail(outer<=LIMITS['raw_p95_mm'],errors,'外轮廓存在大的局部偏差，检查边缘与悬挑的造型。')
        if stats['nonmanifold_edge_count'] or stats['open_edges']:advice.append('生成原模存在异常边，仅可作为形状输入，必须经体积采样、封闭及分件检查。')
        fail(stats['finite'] and stats['open_edges']==0 and stats['nonmanifold_edge_count']<=.0005*stats['faces'],errors,
            '原模缺面或异常边过多。先检查拓扑冲突、双层饰物或不同角度的错位。')
        optical=None
        try:
            optical=pipeline_v3.infer_offset(model)
            fail(abs(optical['tilt_fit_deg']-20)<=LIMITS['raw_face_delta_deg'] and optical['mad_mm']<=LIMITS['raw_face_mad_mm']
                and abs(optical['center_y_offset_mm']-1.95)<=LIMITS['raw_face_max_fit_mm'],errors,'屏幕局部斜率或前后误差过大，重新核对两个侧面的额头和下巴。')
        except ValueError as e:errors.append(str(e))
    fail(hold['oblique_iou']>=.78 and min(hold['head'],hold['body'])>=.70,errors,
         '独立右前视图与原意向不一致，先检查侧面尺度和前伸量。')
    # Optional physical detail requested in the role card. Retain old proof
    # formats for the sealed trials that predate the local surface witness.
    detail={}
    if read(job/'role.json').get('center_folds'):
        from studio.turn_detail import relief
        folds=detail['folds']=relief(mfile)
        if not folds['passed']:
            errors.append('装配后两处凹槽未能保留，请检查突出量和最小包络。' if final else folds['tip'])
    rec=dict(passed=not errors,stage='assembly' if final else 'model',input_proof=digest(job/'input-proof.json'),
       route='redraw' if errors and not final else ('engineering_review' if errors else 'slice' if final else 'shell'),
       submitted=digest(model/'raw.glb'),registered=digest(model/'aligned.npz'),from_maps=digest(mfile),
       limits=signature(LIMITS),target=digest(job/'masks.npz'),orthos=rows,holdout=hold,mean=rnd(avg),worst=rnd(worst),
       min_part=rnd(minpart),max_p95_mm=rnd(outer),optical=optical,errors=errors,advice=advice,
       topology=stats,arm=arm,printed=False,**detail)
    dump(report,rec)
    print(job.name,arm,rec['route'],rec['mean'],rec['min_part'],rec['max_p95_mm'],[hold[t] for t in ['oblique_iou','head','body']],
          optical and [optical['tilt_fit_deg'],optical['center_y_offset_mm']],errors,flush=True)
    return rec
