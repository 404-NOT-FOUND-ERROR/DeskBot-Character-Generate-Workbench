"""Deterministic colour proof. Only reads the four approved orthographic views and reloads of the STL.
Approximates paint placement. No displacement, no detail geometry, no extra generated art."""
from alignment import *
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
def line_range(m):
    left=m.argmax(1).astype(float);right=SIZE-1-m[:,::-1].argmax(1).astype(float)
    exists=m.any(1)
    idx=np.arange(len(m));l=[]
    for a in [left,right]:l.append(ndi.gaussian_filter1d(np.interp(idx,idx[exists],a[exists]),2.4))
    return np.array(l)
def line(a,i):return ndi.map_coordinates(a,[i],order=1,mode='nearest',prefilter=False)
def projector(folder,dest):
    q=read(folder/'preflight.json');meta=read(dest/'manifest.json')
    orig=dict(np.load(folder/'masks.npz'));ray=dict(np.load(dest/'projection.npz'))
    field={}
    for k in VIEWS:
        inf=q['views'][k]
        rgb=np.array(Image.open(folder/'views'/f'{k}.png').convert('RGB'))
        img=project_warp(rgb,np.array(inf['px_to_camera']))
        valid=orig[k].copy()
        ii,jj=np.mgrid[:SIZE,:SIZE];z=(Z0-ii)/PPM;xx=(jj-X0)/PPM
        if k=='front':
            valid&=np.hypot(xx+CENTER[0],(z-CENTER[2])/cs)>inf['screen']['width']/q['pixels_per_mm']/2+1.8
        if k=='back':
            for u,v,r in [(XC,71.18,13.8),(XC,48.,12.5),(0.,5.,11.8)]:
                valid&=np.hypot(xx-u,(z-v)*(1 if r>13 else 1.65))>r
        valid&=~((img.max(axis=-1)<63)|((img.max(2)<164)&(np.ptp(img,2)<22)))
        sep=inf['neck_z_est_mm']
        for g in ['head','body']:
            good=valid & ((z>sep+.7) if g=='head' else (z<sep-.7))
            good=ndi.binary_erosion(good,iterations=3)
            _,N=ndi.distance_transform_edt(~good,return_indices=True)
            pigment=img[N[0],N[1]]
            # Original diffuse lighting is only guidance for colour. Limit shadow baking.
            lab=cv2.cvtColor(pigment,cv2.COLOR_RGB2LAB).astype('f4')
            sh=lab[:,:,0]
            level=ndi.percentile_filter(sh[::4,::4],70,size=7)
            upper=cv2.resize(level,(SIZE,SIZE),interpolation=cv2.INTER_LINEAR)
            lab[:,:,0]+=np.clip((upper-sh)*.55,0,22)
            pigment=cv2.cvtColor(np.uint8(np.clip(lab,0,255)),cv2.COLOR_LAB2RGB)
            field[g,k]=dict(img=pigment,range=line_range(orig[k]&((z>sep) if g=='head' else (z<sep))),
                current=line_range(ray[k]&((z>SEAM) if g=='head' else (z<SEAM))),sep=sep)
    def paint(a,key):
        g=key.split('_')[0];xyz=a.vertices
        norm=a.vertex_normals;colors=[];wts=[]
        for k in VIEWS:
            data=field[g,k];ax,sign=AXIS[k];other=1-ax;t=-sign if ax==0 else sign
            u,v=screen_image(k,xyz).T
            du=np.clip(np.rint(u-.5).astype(int),0,SIZE-1);dv=np.clip(np.rint(v-.5).astype(int),0,SIZE-1)
            cos=np.maximum(0.,norm[:,other]*t)
            real=np.nan_to_num(ray[k+'_d'][dv,du],nan=-150)
            dz=np.abs(real-xyz[:,other]*t)
            vis=np.exp(-np.square(np.clip(dz/1.9,0,9)))
            zz=np.interp(xyz[:,2],[.52,SEAM,meta['bounds'][1][2]],[.52,data['sep'],q['height_mm']])
            y=Z0-zz*PPM
            ll,rr=[line(r,v) for r in data['current']]
            aa,bb=[line(r,y) for r in data['range']]
            x=aa+(bb-aa)*np.clip((u-ll)/np.maximum(rr-ll,6),0,1)
            y=np.clip(np.rint(y),0,SIZE-1).astype(int)
            x=np.clip(np.rint(x),0,SIZE-1).astype(int)
            samples=data['img'][y,x].astype(float)
            # Prefer orthogonal front/back coverage where two drawings disagree near grazing angles.
            radial=(np.maximum(0,t*xyz[:,other])/np.maximum(1,np.linalg.norm(xyz[:,:2],axis=1)))
            suitability=np.maximum(cos,.16)*.34+radial*.66
            # Each physical half has a single master colour camera. Never superpose a second
            # decorative motif when an independently generated side image disagrees about its position.
            weight=np.full(len(xyz),1. if key.endswith(k) else 0.)
            colors.append(samples);wts.append(weight)
        w=np.array(wts);c=np.array(colors)
        rgb=(w[:,:,None]*c).sum(0)/np.maximum(w.sum(0)[:,None],1.e-6)
        good=(w.max(0)>.01)
        ids=np.where(good)[0];bad=np.where(~good)[0]
        if not len(ids):raise ValueError('没有可见的涂装参考')
        dist,ix=cKDTree(xyz[ids]).query(xyz[bad],k=1)
        rgb[bad]=rgb[ids[ix]]
        rgb[bad[dist>5.]]=[202.,201.,191.]
        # Local de-noising on the original triangle graph.
        pairs=a.edges_unique
        for _ in range(3):
            i,j=pairs.T
            diff=np.linalg.norm(rgb[i]-rgb[j],axis=1)
            wt=.025+.9*np.exp(-(diff/53)**2)
            m=coo_matrix((wt,(i,j)),shape=(len(rgb),len(rgb))).tocsr()
            m=m+m.T
            rgb=(m@rgb+rgb*2)/(np.asarray(m.sum(axis=1))+2)
        # Interior walls and magnet pockets have no paint instruction.
        in_face=np.abs(xyz[:,1])<.125
        inner=(np.sum(xyz[:,:2]*norm[:,:2],axis=1)<-8.)&(np.linalg.norm(xyz[:,:2],axis=1)<(32.55 if g=='head' else 25.))&(xyz[:,2]<101)
        rgb[inner|in_face]=[201.,198.,188.]
        return np.rint(np.clip(rgb,0,255)).astype('u1')
    return paint
