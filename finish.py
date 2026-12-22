"""Read-only four-view colour proof for verified parts.
Interpolate pigment borders across the lateral seams with the actual visible depth maps.
No shell vertices, print files or hardware specifications can be changed by this step."""
from colorproof import *
from pipeline_v3 import displacement
def frame(d,dest):
    q=read(d/'preflight.json');meta=read(dest/'manifest.json')
    raw=dict(np.load(d/'masks.npz'))
    rendered=dict(np.load(dest/'projection.npz'))
    source={k:samples(d,q['views'][k],raw,k) for k in VIEWS}
    centers,pal=palette(source)
    data={}
    for k in VIEWS:
        img,valid,lab,z=source[k]
        seg=np.argmin(((lab[:,:,None,:]-centers[None,None,:,:])**2).sum(3),axis=2)
        neck=q['views'][k]['neck_z_est_mm']
        for g in ['head','body']:
            region=raw[k]&((z>neck) if g=='head' else (z<neck))
            use=valid&region&(abs(z-neck)>.84)
            if not use.any():raise ValueError('没有可用的表面颜色 '+k)
            _,near=ndi.distance_transform_edt(~use,return_indices=True)
            cls=seg[near[0],near[1]]
            curr=rendered[k]&((z>SEAM) if g=='head' else (z<SEAM))
            data[g,k]=dict(lines=line_range(curr),ref=line_range(region),cls=cls,neck=neck,vis=region,raw=curr)
    offset=dest.parent/'optical-fit.json'
    drive=read(offset)['drive_mm'] if offset.is_file() else 0.
    def project(mesh,key):
        group,side=key.split('_')
        pts=mesh.vertices.copy()
        mapped=np.stack(displacement(*pts.T,drive),axis=1) if drive and group=='head' else pts.copy()
        counts=np.array([np.bincount(data[group,k]['cls'][data[group,k]['vis']],minlength=len(pal)) for k in (side,'left','right')])
        order=np.argsort(-(counts[0]*2+counts[1]+counts[2]))
        base=int(order[0])
        active=[j for j in order[1:] if counts[:,j].sum()>280]
        # A neighbouring pair of warm or cool accents shares a continuous paint edge.
        related=(len(active)==2 and np.linalg.norm(centers[active[0],1:]-centers[active[1],1:])<45)
        if related:active.sort(key=lambda u:np.linalg.norm(centers[u]-centers[base]))
        alluv={};rawdepth=[];visibility=[]
        for k in VIEWS:
            t=data[group,k]
            u,v=screen_image(k,pts).T
            X,Y=screen_image(k,mapped).T
            zz=np.interp(mapped[:,2],[.52,SEAM,meta['bounds'][1][2]],[.52,t['neck'],q['height_mm']])
            y=Z0-zz*PPM
            lo,hi=[line(t1,v) for t1 in t['lines']]
            a,b=[line(t1,y) for t1 in t['ref']]
            norm=a+(b-a)*np.clip((u-lo)/np.maximum(hi-lo,6.),0.,1.)
            # Carry the camera-space centre through the optical fit. Use the boundary nearer the sides.
            factor=(.5 if group=='body' else .34) if k in ('left','right') else .25
            x=X*(1.-factor)+norm*factor
            alluv[k]=[y,np.clip(x,a+3,b-3) if group=='body' else x]
            depth=ndi.map_coordinates(np.nan_to_num(rendered[k+'_d'],nan=-100),[v-.5,u-.5],order=1,mode='nearest')
            ax=1 if k in ('front','back') else 0
            sign=1 if k in ('front','left') else -1
            dept=pts[:,ax]*sign
            err=np.abs(dept-depth)
            # Allow grazing contours to take their colour from an adjacent camera.
            visibility.append(ease((3.3-err)/2.45))
        visible=np.max(visibility,axis=0)
        edges=mesh.edges_unique
        i,j=edges.T
        w=np.clip(1.3/(np.linalg.norm(pts[i]-pts[j],axis=1)+.4),.3,2.2)
        graph=coo_matrix((w,(i,j)),shape=(len(pts),)*2).tocsr()
        graph=graph+graph.T
        count=np.maximum(1,np.asarray(graph.sum(axis=1)).ravel())
        def blur(field,n):
            for t in range(n):field=.53*field+.47*graph@field/count
            return field
        coverage=blur(visible,2)
        from scipy.sparse.csgraph import connected_components
        area=np.bincount(mesh.faces.ravel(),weights=np.repeat(mesh.area_faces/3,3),minlength=len(pts))
        def clean_patches(field):
            ids=np.flatnonzero(field>0)
            if not len(ids):return field
            net=graph[ids][:,ids]
            _,parts=connected_components(net,directed=False)
            sizes=np.bincount(parts,weights=area[ids])
            bad=ids[sizes[parts]<15.]
            field[bad]=np.minimum(-.48,-field[bad])
            return field
        # Preserve a single boundary field across the seam, using the corresponding profile view.
        mix=ease((6.-abs(pts[:,1]))/4.)*ease((abs(pts[:,0])-13.)/8.)
        if group=='head':
            mix=ease((14.-abs(pts[:,1]))/9.)*ease((abs(pts[:,0])-13.)/8.)
            mix=np.maximum(mix,.68*ease((abs(pts[:,0])-33.)/10.)*ease((16.-abs(pts[:,1]))/12.))
        fields=[];colors=[];widths=[]
        for idx,c in enumerate(active):
            layers={};border=[]
            for k in (side,'left','right'):
                t=data[group,k]
                valid=t['vis']
                accent=np.isin(t['cls'],active) if related and idx==0 else t['cls']==c
                # Do not let tiny fragments in an unobserved background become large regions.
                accent=parts(accent&valid,86 if counts[:,c].sum()>=2000 else 35)
                if k in ('left','right') and group=='head':
                    outside=ndi.distance_transform_edt(~accent)/PPM
                    border.append(ndi.map_coordinates(outside,screen_image(k,pts).T[::-1],order=1,mode='nearest'))
                if accent.any():
                    accent=ndi.binary_closing(accent,iterations=2)
                    accent=ndi.binary_fill_holes(accent)
                    _,near=ndi.distance_transform_edt(~valid,return_indices=True)
                    accent=accent[near[0],near[1]]
                    accent=ndi.gaussian_filter(accent.astype('f4'),2.95)>.51
                    dist=(ndi.distance_transform_edt(accent)-ndi.distance_transform_edt(~accent))/PPM
                    val=ndi.map_coordinates(ndi.gaussian_filter(dist,1.65),alluv[k],order=1,mode='nearest')
                    layers[k]=np.clip(val,-5,5)
                else:layers[k]=np.full(len(pts),-5.)
            tangent=np.where(pts[:,0]>0,layers['left'],layers['right'])
            field=layers[side]*(1-mix)+tangent*mix
            if group=='head':
                # The two profiles provide weak occlusion evidence for hard-to-see deep surfaces.
                if idx==0:
                    field=np.minimum(field,3.2+tangent)
                    profile_gap=np.minimum(*border)
                    field=np.minimum(field,np.where(mapped[:,2]>CENTER[2],2.8,6.5)-profile_gap)
                    # A detached projection above a convex surface must not paint the foreground twice.
                    axis_index=0 if side=='front' else 2
                    axis_conf=visibility[axis_index]
                    field=np.minimum(field,np.maximum(3.8+tangent,axis_conf*6.-3.7))
                if idx==1 and related and fields:
                    field=np.minimum(field,fields[0]*4.5-2.4)
            else:
                field=np.minimum(field,SEAM-1.65-pts[:,2])
            field=np.minimum(field,(coverage-.125)*8)
            field=blur(field,3)
            if idx==0:field=clean_patches(field)
            if field.max()>.08:
                fields.append(field)
                colors.append(pal[c])
                widths.append(3.3 if related and idx==1 else .32)
        np.savez_compressed(dest/'objects'/(key+'-paint.npz'),arr=np.asarray(fields,'f4'))
        rgb=np.broadcast_to(np.array(list(bytes.fromhex(pal[base][1:]))),(len(pts),3)).astype(float)
        for c,amount,width in zip(colors,fields,widths):
            t=ease(.5+amount/(2*width))[:,None]
            rgb=rgb*(1.-t)+np.array(list(bytes.fromhex(c[1:])))*t
        np.savez_compressed(dest/'objects'/(key+'-rgb.npz'),color=np.rint(rgb).astype('u1'))
        return dict(base=pal[base],stops=colors,widths=widths)
    dump(dest/'swatches.json',dict(palette=pal,source='四视图的颜色聚类与深度遮挡检查。前后片在分缝附近使用相应侧视图的色界。',material='自动涂装示意。STL 与试切盘均为单色。',geometry=False))
    return project
