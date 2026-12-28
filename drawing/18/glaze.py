"""One paint recipe for Ember. Materials change, the four signed print surfaces stay put."""
from pathlib import Path
import json, shutil
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

# The two browns are intentionally used on different plates.
SWATCH=['#F7A55D','#FFE2AE','#E9712C','#C46B32']
RGB=np.array([list(bytes.fromhex(hex[1:])) for hex in SWATCH],float)
def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def components(v,f,a,limit):
    i=f.ravel()
    j=np.roll(f,-1,axis=1).ravel()
    pick=a[i]&a[j]
    table=csr_matrix((np.ones(pick.sum()),(i[pick],j[pick])),shape=(len(a),len(a)))
    _,tag=connected_components(table,directed=False)
    return a&(np.bincount(tag)[tag]>=limit)

def spread(xyz,weights,label):
    # Filter over physical distance across the assembled seam. Otherwise each
    # successive change of sampling density leaves a brush mark on the print.
    if not label.any():return np.zeros(len(xyz),np.float32)
    d=np.zeros(len(xyz))
    for use,k in ((label,1.),(~label,-1.)):
        tree=cKDTree(xyz[~use])
        d[use]=k*np.minimum(2.7,.5*tree.query(xyz[use],workers=4)[0])
    tree=cKDTree(xyz)
    for part in range(2):
        ans=[]
        for p in np.array_split(xyz,len(d)//3500+1):
            dist,idx=tree.query(p,k=118,workers=4)
            w=np.exp(-.5*(dist/(.88 if part else 1.14))**2)*weights[idx]
            ans.append(np.sum(w*d[idx],1)/np.maximum(1.e-14,w.sum(1)))
        d=np.concatenate(ans)
    return np.clip(.5+d/4,0,1).astype('f4')

def labels(part,v,f,color):
    milk=(color[:,1]>194)
    hot=(color[:,1]<136)
    if part.startswith('body'):
        hot=(color[:,0]<222)
        x,y,z=v.T
        u=np.abs(x+.54)
        # The radii here follow Ember's actual chest relief. The brown patch
        # needs to turn over the top of the bread before it meets the bib.
        # A front-view quadratic alone double-paints this curved surface.
        hot &= y>23.8
        if part=='body_front':
            # At the bib the projected edge must follow depth as well as height.
            central=(u<20.55)&(y>23.)&(z>18.)
            arch=35.30-11.58*(u/18.)**1.76+.34*(y-28.)
            crust=(y>np.maximum(23.45,27.95-.020*u*u))&(z<arch)
            hot[central]=crust[central]
            milk[central]=(z[central]>(24.85+.057*np.maximum(0.,u[central]-14.)**2))&~hot[central]
            # Round out the two cuffs where the bread meets the paws.
            palms=((u-21.85)/6.04)**2+((z-16.8)/5.86)**2+((y-28.85)/6.4)**2
            zone=(z>9.9)&(z<24)&(u>15.)&(y>18.)
            milk[zone]=palms[zone]<1.
            hot&=~milk
            toe=((u-10.)/11.35)**2+((z-5.65)/7.3)**2+((y-28.95)/8.8)**2
            sole=(z<13.5)&(u<24.)&(y>21.5)&(palms>=1.)
            milk[sole]=(((toe<1.)|(u<6.5))&(y>22.65)&(z<12.65)&~hot)[sole]
        # Wrap the upper edge all the way to the inner bore of the collar.
        milk|=(z>33.72)&~hot
    milk=components(v,f,milk,340)
    hot=components(v,f,hot,300)
    return milk,hot&~milk

def paint(src,out):
    expected=read(src/'color.json')
    spec=read(src/'scene.json')
    if not spec['paint_only']:raise ValueError('Expected a paint-only preview')
    if out.exists() and (out/'assembly.blend').exists():raise FileExistsError(out)
    out.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(src/'scene.json',out/'scene.json')
    shutil.copytree(src/'objects',out/'objects',dirs_exist_ok=True)
    for group in ['body','head']:
        entries=[el for el in spec['objects'] if el['kind']==group and el.get('projection')]
        if len(entries)!=2:raise ValueError(entries)
        positions=[];raw=[];areas=[]
        for el in entries:
            with np.load(src/el['npz']) as p:
                v,f=p['v'].astype(float),p['f']
            with np.load(src/el['projection']) as p:color=p['color']
            raw.append(np.column_stack(labels(el['id'],v,f,color)))
            positions.append(v)
            a,b,c=v[f].transpose(1,0,2)
            area=np.linalg.norm(np.cross(b-a,c-a),axis=1)
            areas.append(np.clip(np.bincount(f.ravel(),weights=area.repeat(3))/6.,.03,2.))
        xyz=np.vstack(positions)
        fields=np.column_stack([spread(xyz,np.concatenate(areas),a) for a in np.vstack(raw).T])
        for el,scores in zip(entries,np.split(fields,[len(positions[0])])):
            w=np.clip((scores-.386)/.228,0,1)
            w=w*w*(3.-2.*w)
            sw=RGB[[0,1,2 if group=='head' else 3]]
            colors=sw[0]*(1-w.sum(1)).clip(min=0)[:,None]+w@sw[1:]
            np.savez_compressed(out/el['projection'],color=np.rint(np.clip(colors,0,255)).astype('uint8'),
                                glaze=scores)
    expected['finish']='Ember / 02. Joined edge filtering in millimetres. Cream collar, cuffs and toasted bread.'
    expected['swatches']=SWATCH
    (out/'color.json').write_text(json.dumps(expected,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
