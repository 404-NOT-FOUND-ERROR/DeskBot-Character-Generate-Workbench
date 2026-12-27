"""Depth-aware printable-part paint *preview*. Never replace or remesh STL.
Assign colours by the real depth buffer of each of the four approved views.
Recover the stripe crossing a split by favouring its orthogonal viewing direction.
"""
import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
import cv2
from studio.common import read,dump,digest
from colorproof import samples,palette
from alignment import AXIS,VIEWS,screen_image,PPM,SIZE,Z0,X0,SEAM
from pigment import line_range,line

def label_distance(cls,i,px):
    # Retain small distinctive islands, reject shadow specks.
    m=cv2.morphologyEx(np.uint8(cls==i),cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(5,5)))
    n,l,st,c=cv2.connectedComponentsWithStats(m)
    m=(np.r_[False,st[1:,4]>(2.6*px*px)])[l]
    if not m.any():return np.full(m.shape,-100.,np.float32)
    f=(cv2.distanceTransform(np.uint8(m),cv2.DIST_L2,5)-cv2.distanceTransform(np.uint8(~m),cv2.DIST_L2,5))/px
    return cv2.GaussianBlur(f,(0,0),px*.64)

def proof(job,dest):
    q=read(job/'preflight.json')
    with np.load(job/'masks.npz') as a, np.load(dest/'projection.npz') as b:
        masks=dict(a);depth=dict(b)
    source={k:samples(job,q['views'][k],masks,k) for k in VIEWS}
    centers,stops=palette(source)
    swatches=np.array([list(bytes.fromhex(t[1:])) for t in stops],float)
    # Nudge the midtones toward the illuminated finish instead of baking ambient occlusion.
    swatches=np.clip(swatches*1.025+1,0,255)
    lookup={}
    for k,(rgb,valid,field,z) in source.items():
        classes=np.argmin(((field[:,:,None]-centers[None,None])**2).sum(3),axis=2)
        level=q['views'][k]['neck_z_est_mm']
        for name,head in [('head',True),('body',False)]:
            mask=masks[k]&((z>level) if head else(z<level))
            reach=valid&mask&(abs(z-level)>1)&(rgb.max(2)>85)
            if not reach.any():raise ValueError('未取得可用色样。')
            # Never sample a screen, real opening or white gap.
            _,idx=ndi.distance_transform_edt(~reach,return_indices=True)
            flat=classes[tuple(idx)]
            dist=np.stack([label_distance(flat,n,PPM) for n in range(len(stops))])
            current=depth[k]&((z>SEAM) if head else(z<SEAM))
            lookup[name,k]=dict(dist=dist,raw=mask,actual=current,leftRight=line_range(mask),region=line_range(current),axis=level)
    return depth,swatches,lookup,q

def painter(job,dest,out):
    depth,swatches,fields,q=proof(job,dest)
    highest=read(dest/'manifest.json')['bounds'][1][2]
    steps=[];s=read(dest/'parts.json')
    def add(mesh,key):
        name=key.split('_')[0]
        p=mesh.vertices; n=mesh.vertex_normals
        colors=np.zeros((len(p),len(swatches)))
        outer=np.zeros(len(p));piv=np.array([0.,-3.3 if name=='head' else 0.,0.])
        edges=mesh.edges_unique;i,j=edges.T
        radial=(p-piv)[:,:2]
        radial/=np.maximum(2.,np.linalg.norm(radial,axis=1,keepdims=True))
        for k in VIEWS:
            row=fields[name,k];axis,sign=AXIS[k];eye=1-axis
            side=sign if axis else -sign
            u,v=screen_image(k,p).T
            b=np.clip(u.astype('i4'),0,SIZE-1)
            a=np.clip(v.astype('i4'),0,SIZE-1)
            d0=np.nan_to_num(depth[k+'_d'][a,b],nan=-300.)
            dv=np.abs(d0-p[:,eye]*side)
            inc=side*n[:,eye]; facing=(side*radial[:,eye]).clip(0.,1.)
            zz=np.interp(p[:,2],[.52,SEAM,highest],[.52,row['axis'],q['height_mm']])
            y=Z0-zz*PPM
            # Limit stretching at tiny protruding tips and near the shoulders.
            ll,rr=[line(a,v) for a in row['region']]
            aa,bb=[line(a,y) for a in row['leftRight']]
            x=aa+(bb-aa)*np.clip((u-ll)/np.maximum(rr-ll,12),0,1)
            x=u+np.clip(x-u,-5*PPM,5*PPM)*.68
            vis=np.exp(-np.square(np.minimum(7,dv/1.65)))
            gain=(.22+.78*np.clip(inc,0,1))*(.025+facing**3.3)*vis
            if k in ('left','right'):gain*=1.10
            # Give a face seen in profile a voice at a grazing split and a recessed edge.
            outer+=gain
            hints=np.stack([ndi.map_coordinates(f,[y-.5,x-.5],order=1,mode='nearest',prefilter=False) for f in row['dist']],1)
            colors+=np.clip(hints/2.4+.5,0.,1.)*gain[:,None]
        reliable=outer>.035
        colors/=np.maximum(colors.sum(1,keepdims=True),1.e-8)
        # Transfer colour only within the mesh along true edges. Never bridge a port.
        edge_d=np.linalg.norm(p[i]-p[j],axis=1)
        relation=np.sum(n[i]*n[j],1)
        weights=(.23+.77*np.clip(relation,0,1)**2)/(edge_d+.22)
        matrix=coo_matrix((weights,(i,j)),shape=(len(p),)*2).tocsr()
        matrix=matrix+matrix.T
        sums=np.asarray(matrix.sum(1))
        confidence=np.clip(outer*2.,0.,1.)[:,None]
        target=colors.copy()
        for t in range(11):
            neighbor=(matrix@colors)/np.maximum(sums,1e-8)
            colors=(.17*confidence*target+neighbor)/(1+.17*confidence)
        # Sharpen the border only after smoothing the whole soft evidence field.
        labels=colors.argmax(1)
        lead=colors.max(1)
        sharpen=np.exp((colors-lead[:,None])*14)
        raw=sharpen@swatches/np.maximum(1e-8,sharpen.sum(1))[:,None]
        visible=lead>.036
        raw[~visible]=[224,217,204]
        # Keep hardware and hidden mating walls neutral in the preview.
        inner=(np.abs(p[:,1])<.126)&(np.abs(n[:,1])>.93)
        raw[inner]=[222,215,202]
        steps.append(dict(name=key,source=s[key]['sha256'],vertices=len(p),reliable=int(reliable.sum()),
                          by_class=np.bincount(labels[visible],minlength=len(swatches))))
        dump(out/'color.json',dict(swatches=swatches.round(),method='S17 可见面分色示意',notes='预览中颜色来源于四张二维图，试制盘为单色。',per_piece=steps))
        return np.rint(raw.clip(0,255)).astype('u1')
    return add
