"""Display only STL reloads in assembly coordinates. Colour data is kept out of manufacture."""
from qualify import *
from studio.show import scene_record,render
def assemble(folder,coated):
    folder=Path(folder);dest=folder/'four/shell'
    init=require(dest)
    re=reloaded(dest)
    objs={k:re[k] for k in PANEL}
    role=dict(title=init['title'],layout=init['identity']['layout'],palette=['#C4C2BA'],still=False)
    spec=scene_record(dest,'blank',objs,init['design_id'],route='整套试装',role=role,
        custom_labels={k:np.zeros(len(t.faces),dtype='i4') for k,t in objs.items()})
    match={}
    shaped=False
    if coated:
        from crest_finish import apply
        shaped=apply(folder,dest,spec)
        if not shaped:
            from finish import frame as map_fields
            project=map_fields(folder,dest)
    for i in spec['objects']:
        k=i['id']
        if k not in objs:continue
        with np.load(dest/i['npz']) as d:match[k]=compare(re[k],d['v'],d['f'])
        if coated and not shaped:
            i['paint']=project(re[k],k)
    dump(dest/'surface-match.json',match)
    if coated and not shaped:
        from coating import refine_all
        refine_all(dest,spec)
        from accent import transfer
        transfer(folder,dest,spec)
    dump(dest/'scene.json',spec)
    return dest
if __name__=='__main__':
    folder=Path(sys.argv[1])
    if sys.argv[2]=='native':
        d=assemble(folder,False)
        render(d,'clay,clay-front,clay-left,clay-right,clay-back',False,1056,15)
    elif sys.argv[2]=='preview':
        d=assemble(folder,True)
        render(d,'hero,front,left,back,quarter',False,868,11,'neutral')
    elif sys.argv[2]=='publish':
        d=assemble(folder,True)
        render(d,'hero,clay,front,left,back,right,clay-front,clay-left,clay-right,clay-back,explode,inside,interior,quarter,rear,detail,brow',True,1344,24,'neutral')
    else:raise ValueError('view mode')
