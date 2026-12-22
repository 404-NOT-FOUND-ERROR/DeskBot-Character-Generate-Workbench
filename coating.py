"""Smooth signed paint distance on the unchanged print surface, in physical mm.
Both sides vote together in space so a seam cannot turn into a stray line of primer."""
from studio.common import *
from scipy.spatial import cKDTree
import scipy.sparse as sp
import math
def _linear(s):
    v=np.array(list(bytes.fromhex(s[1:])))/255.
    return np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
def smoothstep(x):
    t=np.clip(x,0,1)
    return t*t*(3-2*t)
def clean_islands(v,faces,area,field,minsize,reject_strays=False):
    edges=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[0,2]]])
    src,dst=edges.T;sel=field>0
    ids=np.where(sel[src]==sel[dst])[0]
    conn=sp.coo_matrix((np.ones(len(ids),dtype='b'),(src[ids],dst[ids])),shape=(len(v),len(v))).tocsr()
    _,cc=sp.csgraph.connected_components(conn,directed=False)
    sizes=np.bincount(cc,weights=area)
    row=field.copy()
    change=(sizes[cc]<minsize)
    if reject_strays and np.any(sel):
        # The seam itself is mostly hidden. Suppress small disconnected projections
        # there only when this pigment has much larger, supported regions elsewhere.
        top=np.max(sizes[cc[sel]])
        mean_abs_y=np.bincount(cc,weights=area*np.abs(v[:,1]))/np.maximum(sizes,.00001)
        change |= sel & (mean_abs_y[cc]<6) & (sizes[cc]<min(85.,top*.074))
    row[change]=-np.sign(row[change])*1.15
    return row
def refine(root,scene,group):
    panels=[o for o in scene['objects'] if o['kind']==group and o.get('paint')]
    if len(panels)!=2:return
    if panels[0]['paint']['base']!=panels[1]['paint']['base']:return
    hues=list(dict.fromkeys(h for o in panels for h in o['paint']['stops']))
    if not hues:return
    lengths=[];sub=[];all_faces=[];raw=[];scope=[]
    for o in panels:
        with np.load(root/o['npz']) as src:
            v=src['v'].astype(float);f=src['f'].astype(int)
        sub.append(v);all_faces.append(f+sum(lengths));lengths.append(len(v))
        a=np.load(root/'objects'/(o['id']+'-paint.npz'))['arr']
        vals=np.full((len(v),len(hues)),-3.5)
        for j,h in enumerate(o['paint']['stops']):vals[:,hues.index(h)]=a[j]
        raw.append(vals);scope.append(o['paint']['widths'])
    v=np.vstack(sub);f=np.vstack(all_faces);base=np.vstack(raw)
    tri=v[f]
    face_area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=-1)*.5
    wt=np.bincount(f.ravel(),weights=np.repeat(face_area/3,3),minlength=len(v))
    tree=cKDTree(v)
    # Integrate an area-normalized kernel across both panels. Large sparse triangles
    # near the contact plane must not dominate the vote around a printable edge.
    taper=np.clip(wt,.008,.84)
    sigma=1.4 if group=='head' else 1.06
    out=base.copy()
    for h in range(len(hues)):
        broad=any(o['paint']['widths'][o['paint']['stops'].index(hues[h])]>1 for o in panels if hues[h] in o['paint']['stops'])
        out[:,h]=clean_islands(v,f,wt,base[:,h],(15 if h==0 else 7) if group=='head' else (9 if h==0 else 1.4))
        if broad:out[:,h]=np.clip(out[:,h],-3.7,3.7)
        else:out[:,h]=np.clip(out[:,h],-2.0,2.0)
    # A slightly larger footprint for the dominant continuous colour than for
    # a secondary highlight. Re-evaluate in local neighbourhoods, no resampling of meshes.
    spans=np.array([sigma,1.95 if group=='head' else 1.12,.87,.86])[:len(hues)]
    vals=out.copy()
    for rows in np.array_split(np.arange(len(v)),math.ceil(len(v)/3000)):
        d,ids=tree.query(v[rows],k=95,distance_upper_bound=5.2,workers=2)
        ids[~np.isfinite(d)]=0
        for j in range(len(hues)):
            w=np.exp(-.5*(d/spans[j])**2)*taper[ids]
            vals[rows,j]=np.sum(w*out[ids,j],axis=1)/np.maximum(w.sum(axis=1),1.e-9)
    if group=='head':
        # Repair missing bands where an accent continues beyond the frontal silhouette.
        # Use only the colour field's own silhouette, not any role-specific landmarks.
        z=v[:,2];hi=np.max(z);lo=np.min(z)
        strip=(z>hi-.205*(hi-lo))
        if strip.sum()>150:
            zmin=z[strip].min()
            for j in range(len(hues)):
                share=np.average((out[strip,j]>0),weights=wt[strip])
                if share<.76:continue
                # Only topmost cross-sections dominated by one accent in both panels qualify.
                band=np.rint((hi-z)/.75).astype(int)
                bins=np.bincount(band,weights=wt)
                colored=np.bincount(band,weights=wt*(out[:,j]>0))
                ratio=colored/np.maximum(bins,1.e-8)
                lows=np.flatnonzero((ratio<.70)&(bins>4))
                if not len(lows):continue
                bottom=max(zmin,hi-.75*float(lows[0]))
                if hi-bottom<3.5:continue
                fade=smoothstep((z-bottom)/3.25)
                vals[:,j]=np.maximum(vals[:,j],1.5-(1-fade)*5.)
        if len(hues)>1 and any(max(w or [0])>2 for w in scope):
            vals[:,1]=np.minimum(vals[:,1],vals[:,0]*3.75-.34)
    for j in range(len(hues)):
        vals[:,j]=clean_islands(v,f,wt,vals[:,j],7.5 if j==0 else 1.4,True)
    stats={};start=0
    for n,o in enumerate(panels):
        end=start+lengths[n];paint=o['paint']
        delta=np.array([vals[start:end,hues.index(h)] for h in paint['stops']],dtype='f4')
        widths=[.19 if w<1.0 else 3.65 for w in paint['widths']]
        paint['widths']=widths
        rgb=np.repeat(_linear(paint['base'])[None],lengths[n],axis=0)
        for h,d,w in zip(paint['stops'],delta,widths):
            mix=smoothstep(.5+d/(2*w))[:,None]
            rgb=rgb*(1-mix)+_linear(h)*mix
        rgb=np.clip(np.where(rgb<.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055),0,1)
        np.savez_compressed(root/'objects'/(o['id']+'-paint.npz'),arr=delta)
        np.savez_compressed(root/'objects'/(o['id']+'-rgb.npz'),color=np.rint(rgb*255).astype('u1'))
        stats[o['id']]={'changed_sign_pct':round(100*float(np.average(np.any((vals[start:end]>0)!=(base[start:end]>0),axis=1),weights=wt[start:end])),3)}
        start=end
    return stats
def refine_all(root,scene):
    root=Path(root)
    orig={o['npz']:digest(root/o['npz']) for o in scene['objects']}
    stats={g:refine(root,scene,g) for g in ['head','body']}
    assert orig=={o['npz']:digest(root/o['npz']) for o in scene['objects']}
    dump(root/'coat-check.json',dict(treatment='按物理尺度在两侧表面联合平滑色界，剔除低面积孤岛，对颜色占优的顶部截面作延拓。',mesh_bytes_unchanged=True,stats=stats))
    return scene
if __name__=='__main__':
    from studio.show import render
    source=Path(sys.argv[1]);dest=Path(sys.argv[2])
    assert source.resolve()!=dest.resolve()
    dest.mkdir(exist_ok=True,parents=True)
    shutil.copytree(source/'objects',dest/'objects',dirs_exist_ok=True)
    refined=refine_all(dest,read(source/'scene.json'))
    dump(dest/'scene.json',refined)
    print(read(dest/'coat-check.json'),flush=True)
    render(dest,'hero,rear,quarter,explode',False,784,9)
