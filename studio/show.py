from .ornaments import *
from .common import *
from .solid import *
def eyes(design):
    def point(x,v):
        return world_point(x,v,14.15)
    eyes=[]
    # Screen overlays are never included in manufacturing exports.
    def circle(x,z,rx,rz,a=0):
        p=point(x,z)
        r=np.radians(a)
        u,v,w=np.array(core()['frame']['axes'])
        T=np.column_stack([u*np.cos(r)+v*np.sin(r),-u*np.sin(r)+v*np.cos(r),-w])
        return sphere([0,0,0],[rx,rz,.062],56).transform(np.c_[T,p])
    def stroke(points,r):
        for a,b in zip(points,points[1:]):
            eyes.append(M.hull_points(np.concatenate([tri(circle(*a,r,r)).vertices,tri(circle(*b,r,r)).vertices])))
    for t in [-1,1]:
        if design in ['cloud','baker','whale']:
            z= -1 if design=='cloud' else 1
            stroke([(t*9+3.65*np.sin(a),1.1+z*2.34*np.cos(a)) for a in np.linspace(-1.32,1.32,10)],.93)
        else:
            eyes.append(circle(t*8.65,0,1.82,3.0))
        if design!='blank':
            for q in [0,1]:
                eyes.append(circle(t*(11.2+q*2.65),-4.3,.65,1.46,37))
    if design=='cloud':eyes.append(circle(0,-3,1.52,1.82))
    elif design=='unused':
        for x in [-1.7,1.7]:stroke([(x+1.7*np.sin(a),-2.9-1.2*np.cos(a)) for a in np.linspace(-1.5,1.5,9)],.53)
    elif design in ('baker','tide'):eyes.append(circle(0,-3.5,2.18,1.88))
    else:stroke([(2.35*np.sin(a),-2.2-1.5*np.cos(a)) for a in np.linspace(-1.3,1.3,10)],.56)
    return tm.util.concatenate([tri(x) for x in eyes])

def scene_record(dest,design,parts,tag,route='B',colors=None,codes=None,role=None,custom_labels=None,paint=None):
    role=role or cfg('roles')[design]
    if 'layout' not in role:
        from .layout import stock
        role={**role,'layout':stock(design,route)}
    palette=colors or role['palette']; codes=role['layout']['points'] if codes is None else codes
    spec={'title':role['title']+' · '+route,'id':tag,'objects':[],'still':design=='amiya' or role.get('still',False)}
    (dest/'objects').mkdir(parents=True,exist_ok=True)
    def obj(key,title,m,group,kind,colors,labels=None,delta=None,frames=None):
        p=dest/f'objects/{key}.npz';a=tri(m)
        data={'v':np.asarray(a.vertices,dtype='f4'),'f':np.asarray(a.faces,dtype='i4')}
        if labels is not None:data['labels']=labels
        np.savez_compressed(p,**data)
        spec['objects'].append(dict(id=key,name=title,group=group,kind=kind,colors=colors,delta=delta,frames=frames or [130,160],npz=p.relative_to(dest).as_posix()))
    for name,m in parts.items():
        g,side=name.split('_')
        back=side=='back';d=-1 if back else 1
        title=('头套' if g=='head' else '衣身')+('后片' if back else '前片')
        if custom_labels is not None:labels=custom_labels[name]
        else:m,labels=presentation_mesh(tri(m),g,design,paint or (paint_generated if route=='A' else paint_at))
        if g=='body':
            # Standardise the fitting face in the guide. No paint belongs in a pocket.
            cm=tri(m).triangles_center
            base=paint.maps[g]['prime'] if paint else (2 if design=='amiya' and route=='B' else 0)
            labels[(np.abs(cm[:,1])<19)&(np.abs(cm[:,0])<15.)&(cm[:,2]<32)]=base
        if paint:
            from palette import clean_paint
            labels=clean_paint(tri(m),labels,design,g)
        obj(name,title,m,g,g,paint.palette if paint else palette,labels,[0,d*(59 if g=='head' else 54),0],[153,190] if g=='head' else [193,228])
    for g in ('head','body'):
        for name,m in insert_meshes(g,codes):
            pinpart=name.startswith('key')
            sign=-1 if 'back' in name or pinpart else 1
            title='定位销' if pinpart else ('内嵌磁铁' if name.startswith('id_') else '闭合磁铁')
            obj(g+'_'+name,('头套' if g=='head' else '衣身')+title+' · '+name,m,g,'pin' if pinpart else 'mag',['#e5d1a1' if pinpart else ('#ef8156' if name.startswith('id_') else '#99a8b2')],None,[0,sign*(59 if g=='head' else 54),0],[153,190] if g=='head' else [193,228])
    glow='#ffdda1'
    face=eyes(design)
    a,b,c=face_frame(*face.triangles_center.T)
    marks=(np.abs(a)>10)&(b<-2.2)
    obj('expression','表情预览',face,'head','screen',[glow,'#FF9276'],marks.astype('u1'))
    dump(dest/'scene.json',spec)
    return spec
def render(folder,views='hero,rear,explode',save=True,res=880,samples=12,style='studio'):
    log=folder/'render.log'
    cmd=[exe('blender'),'-b','--factory-startup','--disable-autoexec','-t','8','--python-exit-code','1','-P',ROOT/'tools/scene.py','--',folder,'--resolution',res,'--samples',samples,'--views',views,'--style',style]
    if save:cmd.append('--save')
    run(cmd,log=log,timeout=1200)
    if save and not (folder/'assembly.blend').exists():raise ValueError('Blender 工程未生成')
    if save:
        run([exe('blender'),'-b',folder/'assembly.blend','--disable-autoexec','-t','6','--python-exit-code','1','-P',ROOT/'tools/check_scene.py'],log=folder/'scene_check.log')
        if not read(folder/'scene_check.json')['alignment_ok']:raise ValueError('内核组件坐标发生变化')
    for v in views.split(','):
        if v and not (folder/(v+'.png')).exists():raise ValueError('缺少渲染 '+v)
if __name__=='__main__':
    for name in (sys.argv[1:] or ['frog','baker','cloud']):
        parts={g+'_'+s:open_np(TEMP/((name+'_' if name!='blank' else '')+g+'_'+s+'.npz')) for g in ['head','body'] for s in ['front','back']}
        dest=TEMP/('look-'+name)
        scene_record(dest,name,parts,name)
        msg(name)
        render(dest,'hero,rear',False,680,6)

