"""Estimate added load from actual deposited paths in Bambu Studio trial slices.

Only PLA bead travel in a print feature is charged to the moving mass; purge,
brim, support and retractions never contribute. Hardware is added separately.
"""
from .mechanics import *
from .slicer import zipfile,et,re
from collections import Counter,defaultdict
from scipy.spatial import ConvexHull
from functools import lru_cache

PARAM=re.compile(r'([XYEIJ])([+\-.0-9]+)')
def gcode_beads(text):
    part=None; feat=''; z=0;h=.2; x=y=0.
    start=text.index('; CHANGE_LAYER')
    if 'M83' not in text[start-1200:start]:raise ValueError('无法确认相对挤出模式')
    for cmd in text[start:].splitlines():
        if cmd.startswith('; Z_HEIGHT:'):z=float(cmd.split()[-1])
        elif cmd.startswith('; LAYER_HEIGHT:'):h=float(cmd.split()[-1])
        elif cmd.startswith('; FEATURE:'):feat=cmd.split(': ',1)[1]
        elif cmd.startswith('; OBJECT_ID:'):part=cmd.split()[-1]
        elif cmd.startswith('; MACHINE_END_GCODE_START'):break
        elif cmd.startswith('M82'):raise ValueError('意外切换为绝对挤出')
        elif cmd.startswith(('G1 ','G2 ','G3 ','G0 ')):
            q={k:float(v) for k,v in PARAM.findall(cmd.split(';',1)[0])}
            xx,yy=x,y
            x=q.get('X',x);y=q.get('Y',y)
            if 'E' not in q or q['E']<=0 or (xx==x and yy==y) or not feat or feat=='Custom':continue
            cx=(x+xx)/2;cy=(y+yy)/2
            if 'I' in q and 'J' in q:
                # Centroid of an arc, including sweeps greater than pi.
                x0=xx+q['I'];y0=yy+q['J']
                s=1 if cmd.startswith('G3') else -1
                a=math.atan2(yy-y0,xx-x0);b=math.atan2(y-y0,x-x0)
                delta=((b-a)*s)%(2*math.pi)*s
                if abs(delta)>1.e-6:
                    cx=x0+(y-yy)/delta;cy=y0+(xx-x)/delta
            yield part,feat,q['E'],cx,cy,z-h*.5

def metadata(row):return {t.get('key'):t.get('value') for t in row.findall('metadata')}
def collect(src,parts,profile):
    table=defaultdict(list);weights=Counter()
    with zipfile.ZipFile(src) as lib:
        settings=et.fromstring(lib.read('Metadata/model_settings.config'))
        transforms={item.get('objectid'):np.array(item.get('transform').split(),dtype=float).reshape(4,3) for item in et.fromstring(lib.read('3D/3dmodel.model')).findall('.//{*}item')}
        labels={item.get('id'):metadata(item)['name'].removesuffix('.stl') for item in settings.findall('object')}
        origin={item.get('id'):np.array([float(metadata(item.find('part')).get('source_offset_'+a,0)) for a in 'xyz']) for item in settings.findall('object')}
        for plate in settings.findall('plate'):
            lookup={metadata(it)['identify_id']:metadata(it)['object_id'] for it in plate.findall('model_instance')}
            text=lib.read(metadata(plate)['gcode_file']).decode()
            dia=float(re.search(r'; filament_diameter: ([0-9.]+)',text)[1])
            vol_g=math.pi*dia**2/4*profile['density_g_cm3']/1000
            for idx,feat,e,x,y,z in gcode_beads(text):
                w=e*vol_g
                if 'Support' in feat or 'Brim' in feat or 'Skirt' in feat:
                    weights['support' if 'Support' in feat else 'brim']+=w
                else:
                    key=lookup[idx];weights[labels[key]]+=w
                    table[key].append([x,y,z,w])
    info={}
    for key,points in table.items():
        k=labels[key]
        a=np.array(points);w=a[:,3]
        t=transforms[key]
        local=(a[:,:3]-t[3])@t[:3].T+origin[key]
        mat=np.array(parts[k]['to_design'])
        design=local@mat[:3,:3].T+mat[:3,3]
        if not k.startswith('pin'):
            bounds=np.array(parts[k]['bbox_mm'])
            if np.max(np.maximum(bounds[0]-local.max(0),local.min(0)-bounds[1]))>.1:raise ValueError('切片未能对应到模型坐标')
        center=np.average(design,axis=0,weights=w)
        inertia=np.sum((design[:,:2]**2).sum(1)*w)
        info[k]=dict(g=round(w.sum(),4),center_mm=center.round(3),izz_g_mm2=round(inertia,3),segments=len(w))
    return {k:round(v,4) for k,v in weights.items()},info

def cache_index():
    table={}
    for q in (TEMP/'bambu').glob('*/verified.json'):
        src=q.parent/'sliced.3mf'
        if src.is_file():table[read(q)['sha256']]=src
    return table

def summary(folder):
    folder=Path(folder)
    sl=read(folder/'slice.json');parts=read(folder/'parts.json')
    if not sl.get('slice_ok'):return {}
    manifest=read(folder/'manifest.json')
    profile=sl['printer']
    cache=cache_index();weights=Counter();data={};plates=[]
    for p in sl['projects']:
        if p['sha256'] not in cache:raise ValueError('试切片缓存缺失，需重新切片以估算负载')
        src=cache[p['sha256']]
        if p.get('sliced_sha256') and p['sliced_sha256']!=digest(src):
            raise ValueError('试切片与负载估算输入不一致')
        w,objects=collect(src,parts,profile)
        if set(objects)!=set(o['name'][:-4] for plate in p['plates'] for o in plate['objects']):raise ValueError('切片挤出物件数不符')
        data.update(objects);weights.update(w)
        diff=sum(w.values())-p['grams']
        if abs(diff)>max(.22,.035*p['grams']):raise ValueError('切片质量与挤出统计不符 '+str(diff))
        plates.append(dict(name=p['project'],grams=p['grams'],accounted_g=round(sum(w.values()),3),residual_g=round(diff,3),
                    support_g=w.get('support',0),brim_g=w.get('brim',0)))
    pins={2.6:weights['pin_26_a'],3:weights['pin_30_a']}
    # Slots are filled with the same nominal cylindrical magnets in all roles.
    density=7.5
    def case(g):
        entries=[];mass=0;first=np.zeros(3);izz=0
        def load(name,w,com,j=None):
            nonlocal mass,first,izz
            mass+=w;first+=np.array(com)*w
            izz+=float(j if j is not None else np.sum(np.array(com)[:2]**2)*w)
            entries.append({'id':name,'g':round(w,4),'center_mm':np.array(com).round(3)})
        for k in (g+'_front',g+'_back'):
            p=data[k];load(k,p['g'],p['center_mm'],p['izz_g_mm2'])
        for name,m in insert_meshes(g,manifest['identity']['layout']['points']):
            if name.startswith('key'):
                d=fasteners(g)[1][int(name[-1])][-1]
                load(name,pins[d],tri(m).center_mass)
            else:
                load(name,m.volume()*.001*density,tri(m).center_mass)
        ctr=first/mass
        return dict(g=round(mass,3),center_mm=ctr.round(3),eccentricity_mm=round(np.linalg.norm(ctr[:2]),3),
                    izz_g_mm2=round(izz,1),izz_kg_m2=round(izz*1e-9,10),items=entries)
    head=case('head');body=case('body')
    a=reference();vs=np.vstack([a[k].vertices for k in GROUPS['body']])
    bottom=vs[vs[:,2]<vs[:,2].min()+.12,:2]
    hull=ConvexHull(bottom)
    dist=(-hull.equations[:,2]).min()
    # Conservative shell-only bound for all yaw angles.
    r=(head['eccentricity_mm']*head['g']+body['eccentricity_mm']*body['g'])/(head['g']+body['g'])
    report=dict(estimated_only=True,hardware_tested=False,head=head,body=body,plates=plates,
      printed_pla_g=round(sum(v['g'] for v in data.values()),3),magnet_g_cm3_assumed=density,
      support_g=round(weights.get('support',0),3),brim_g=round(weights.get('brim',0),3),segments=data,
      support_hull=dict(inscribed_mm=round(dist,3),shell_com_radius_upper_mm=round(r,3),
                  shell_only_overhang_margin_mm=round(dist-r,3),full_device_com=None),
      note='按试切片中相对挤出路径估算，包含销和磁铁，未计胶、软垫及涂装。以底座最低 0.12 mm 的凸包估计支承，实物重心和电机负载需称重标定。')
    dump(folder/'load.json',report)
    return report
if __name__=='__main__':
    for k in sys.argv[1:] or ['blank','frog','frog-a','baker','cloud']:
        q=summary(BUILD/safe_id(k))
        print(k,'PLA',q['printed_pla_g'],'support',q['support_g'],'moving',q['head']['g'],q['head']['center_mm'],'base',q['body']['g'],q['support_hull'])
