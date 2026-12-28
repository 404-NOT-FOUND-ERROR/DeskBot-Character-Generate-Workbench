"""Optional Bambu paint experiment. Reopen each plate in Studio. No printer connection."""
from __future__ import annotations
from pathlib import Path
import os,sys,json,shutil,zipfile,re,argparse
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='3')
import numpy as np
from scipy.spatial import cKDTree
from studio.common import read,dump,run,exe,digest,ROOT
from studio.slicer import configset,run_slice
from studio.plate_fit import bounds,extrusion
from verify_kit import mesh_match,verify
from glaze import SWATCH

PROJECT='Metadata/project_settings.config'
PLATES={'01-head-front':('head_front',),'01-head-back':('head_back',),'02-body':('body_front','body_back','pin_30_a','pin_30_b','pin_26_a','pin_26_b')}
MODEL='3D/3dmodel.model'
XY={'head_front':(52.8,135.5),'head_back':(54.59881,46.28831),'body_front':(137.9,28.),'body_back':(137.9,75.),
    'pin_26_a':(109,102),'pin_26_b':(124,102),'pin_30_a':(139,102),'pin_30_b':(154,102)}
PLATES['all']=tuple(XY)
TOWERS={'all':(122,119),'01-head-back':(9,9)}

def pack(z):
    # The build items only move in the plate plane. No object mesh, Z
    # offset, or mounting feature changes when the eight pieces share a bed.
    table=ET.fromstring(z.read('Metadata/model_settings.config'))
    labels={o.get('id'):Path(o.find('./metadata[@key="name"]').get('value')).stem for o in table.findall('object')}
    verify(sorted(labels.values())==sorted(XY),'Whole outfit required')
    def relocate(m):
        name=labels[m.group(2).decode()]
        x,y=XY[name]
        # Turn the rear hood in-plane so the supports clear the left edge.
        rot='-0.707106781 -0.707106781 0 0.707106781 -0.707106781 0 0 0 1' if name=='head_back' else '1 0 0 0 1 0 0 0 1'
        return m.group(1)+(f'{rot} {x} {y} 0"').encode()
    data,n=re.subn(rb'(<item objectid="(\d+)" [^>]*?transform=")[^"]+"',relocate,z.read(MODEL))
    verify(n==8,'Placement list')
    plates=table.findall('plate')
    if len(plates)>1:
        for extra in plates[1:]:
            for member in extra.findall('model_instance'):plates[0].append(member)
            table.remove(extra)
    verify(len(plates[0].findall('model_instance'))==8,'Eight objects on one plate')
    return {MODEL:data,'Metadata/model_settings.config':ET.tostring(table,encoding='utf-8',xml_declaration=True)}

def components(z):
    labels={o.get('id'):o.find('./metadata[@key="name"]').get('value')
            for o in ET.fromstring(z.read('Metadata/model_settings.config')).findall('object')}
    for o in ET.fromstring(z.read(MODEL)).findall('./{*}resources/{*}object'):
        c,=o.findall('./{*}components/{*}component')
        name,=[value for k,value in c.attrib.items() if k.endswith('}path')]
        yield Path(labels[o.get('id')]).stem,name.lstrip('/'),c.get('transform')

def tint(model,offset,key,record,display,all_colors=False):
    v=np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',model),float)
    tri=re.compile(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"')
    f=np.array(tri.findall(model),np.int32)
    p=v+np.fromstring(offset,sep=' ').reshape(4,3)[3]
    mat=np.array(record['to_design'])
    xyz=p@mat[:3,:3].T+mat[:3,3]
    with np.load(display/'objects'/(key+'.npz')) as m:src=m['v']
    delta,index=cKDTree(src).query(xyz)
    verify(np.max(delta)<.0001,'Coordinates are not the plate coordinates')
    with np.load(display/'objects'/(key+'-surface.npz')) as a:pigment=a['glaze'][index]
    scores=pigment[f].mean(axis=1)
    ids=np.where(scores[:,1]>=.5,3 if all_colors and key.startswith('body') else 2,np.where(scores[:,0]>=.5,1,0))
    # BambuStudio TriangleSelector: uniform facet state, low nibble first.
    # Default has no tag. Slot 2 is 8, slot 3 is 0C.
    tags=[b'',b' paint_color="8"',b' paint_color="0C"',b' paint_color="1C"']
    labels=iter(ids)
    out=tri.sub(lambda x:x.group(0)+tags[next(labels)],model)
    count=np.bincount(ids,minlength=4 if all_colors else 3)
    return out,count.tolist()

def write_plate(shell,display,layout,wd,profile,swatches,tower,env):
    configset(wd,profile)
    pla=read(wd/'filament.json')
    profiles=[]
    for i,col in enumerate(swatches):
        profiles.append(f'ink{i}.json')
        dump(wd/profiles[-1],pla|{'filament_colour':[col]})
    parts=read(shell/'parts.json')
    names=[]
    for key in layout:
        p=shell/parts[key]['file']
        verify(p.name==key+'.stl' and digest(p)==parts[key]['sha256'],'Unexpected STL')
        shutil.copyfile(p,wd/p.name)
        names.append(p.name)
    cmd=[exe('bambu'),'--debug','2','--curr-bed-type',profile['bed_type'],'--arrange','1',
         '--load-settings','machine.json;process.json','--load-filaments',';'.join(profiles),
         '--export-3mf','plain.3mf',*names]
    (wd/'plain.3mf').unlink(missing_ok=True)
    run(cmd,where=wd,env=env,timeout=350,log=wd/'prepare.log')
    changes={};counts={}
    with zipfile.ZipFile(wd/'plain.3mf') as z:
        cfg=json.loads(z.read(PROJECT))
        verify(cfg['filament_colour']==swatches,'Loaded spools')
        m=len(swatches)
        verify(len(cfg['flush_volumes_matrix'])==m*m and all(float(q)>0 for i,q in enumerate(cfg['flush_volumes_matrix']) if i%(m+1)),'Flush matrix')
        if layout==PLATES['all']:changes.update(pack(z))
        cfg.update(wipe_tower_x=[str(tower[0])],wipe_tower_y=[str(tower[1])],enable_prime_tower='1')
        changes[PROJECT]=json.dumps(cfg,indent=4).encode()
        for key,name,offset in components(z):
            if key.startswith('pin_'):continue
            changes[name],counts[key]=tint(z.read(name),offset,key,parts[key],display,m==4)
        with zipfile.ZipFile(wd/'marks.3mf','w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as dest:
            for name in z.namelist():
                # Drop the service previews of the auto-arranged, unpainted
                # plate. Studio regenerates them on the next editable export.
                if name.endswith('.png'):continue
                b=changes[name] if name in changes else z.read(name)
                if name=='_rels/.rels':b=re.sub(rb'<Relationship Target="[^"]+\.png".*?/>',b'',b)
                if name=='Metadata/model_settings.config':b=re.sub(rb'<metadata key="[^"]+" value="[^"]+\.png"\s*/>',b'',b)
                dest.writestr(name,b)
    print('Plate',layout,tower,counts,flush=True)
    (wd/'painted.3mf').unlink(missing_ok=True)
    run([exe('bambu'),'--debug','2','--export-3mf','painted.3mf','marks.3mf'],where=wd,env=env,timeout=300,log=wd/'refresh.log')
    with zipfile.ZipFile(wd/'painted.3mf') as z:
        verify(z.testzip() is None and not any(n.endswith('.gcode') for n in z.namelist()),'Project archive')
        verify('Metadata/plate_1.png' in z.namelist() and 'Metadata/plate_2.png' not in z.namelist(),'Plate preview')
        xml=ET.fromstring(z.read('Metadata/model_settings.config'))
        verify(len(xml.findall('plate'))==1,'Studio plate count')
        shifts={}
        for obj in xml.findall('object'):
            fields={m.get('key'):m.get('value') for m in obj.find('part').findall('metadata')}
            shifts[Path(fields['name']).stem]='1 0 0 0 1 0 0 0 1 '+' '.join(fields['source_offset_'+a] for a in 'xyz')
        checks={}
        for key,n,off in components(z):
            verify(np.allclose(np.fromstring(off,sep=' '),np.eye(4)[:,:3].ravel()),'Editable volume transform')
            data=z.read(n)
            checks[key]=mesh_match(data,shifts[key],(wd/(key+'.stl')).read_bytes())
            if key in counts:
                colors=[data.count(b'paint_color="'+tag+b'"') for tag in (b'8',b'0C',b'1C')[:len(swatches)-1]]
                verify(colors==counts[key][1:],'Paint lost on '+key)
        verify(set(checks)==set(layout),'Plate list')
        print(bounds(z,np.array(profile['bed_mm'])),flush=True)
    return counts,checks

def check_slice(wd,profile,names,swatches,env):
    run_slice([exe('bambu'),'--debug','2','--slice','0','--export-3mf','sliced.3mf','painted.3mf'],wd,env,800)
    report=read(wd/'result.json')
    verify(report['return_code']==0,'Studio report')
    p,=report['sliced_plates']
    verify(sorted(o['name'] for o in p['objects'])==sorted(k+'.stl' for k in names),'Plate contains each member')
    with zipfile.ZipFile(wd/'sliced.3mf') as z:
        verify(z.testzip() is None,'Result ZIP')
        cfg=json.loads(z.read(PROJECT))
        plate,=ET.fromstring(z.read('Metadata/slice_info.config')).findall('plate')
        meta={t.get('key'):t.get('value') for t in plate.findall('metadata')}
        warnings=[x.attrib for x in plate.findall('warning')]
        verify(meta.get('outside')=='false' and not any(o.get('skipped')=='true' for o in plate.findall('object')),'Plate skipped')
        verify(cfg['filament_colour']==swatches and cfg['filament_settings_id']==[profile['filament']]*len(swatches),'Spool profile')
        verify(cfg['printer_settings_id']==profile['machine'] and float(cfg['layer_height'])==profile['layer_mm'],'Machine profile')
        verify(float(cfg['nozzle_diameter'][0])==profile['nozzle_mm'] and cfg['curr_bed_type']==profile['bed_type'],'Bed')
        verify(len(p['filaments'])==len(swatches) and all(o['total_used_g']>0 for o in p['filaments']),'Missing colour')
        g=z.read('Metadata/plate_1.gcode').decode('utf8','replace')
        bed=np.array(profile['bed_mm'])
        mesh=bounds(z,bed)
        layers=g.count('; CHANGE_LAYER')
        lines=extrusion(g,bed)
        loX,loY,hiX,hiY=json.loads(z.read('Metadata/plate_1.json'))['bbox_all']
        margin=min(loX,loY,bed[0]-hiX,bed[1]-hiY,mesh['margin_mm'],lines['centreline_margin_mm']-.55)
        grams=sum(o['total_used_g'] for o in p['filaments'])
        tools=[int(k) for k in re.findall(r'(?m)^T([0123])\s*$',g)]
        count=len(tools)
        switches=sum(a!=b for a,b in zip(tools,tools[1:]))
        print(p['filaments'],meta,lines,'layers',layers,'T',count,'warnings',warnings,flush=True)
        verify(layers>0 and count>2 and min(margin,mesh['margin_mm'])>=profile['bed_margin_mm']-.05,'Extrusion or tower clearance')
        verify(not warnings and not p.get('warning_message'),'Inspect Studio warnings')
        return dict(seconds=round(p['total_predication']),grams=round(grams,2),swatches=swatches,layers=layers,
                    selections=count,switches=switches,margin_mm=round(float(margin),3),filaments=p['filaments'],warnings=warnings,
                    sha256=digest(wd/'painted.3mf'),tower_mm=[cfg['wipe_tower_x'][0],cfg['wipe_tower_y'][0]])

def make(shell,plate,wd,xy):
    display=shell/'painted'
    swatches=SWATCH if plate=='all' else SWATCH[:2]+[SWATCH[3 if plate=='02-body' else 2]]
    xy=xy or TOWERS.get(plate,(18,12))
    profile=read(shell/'slice.json')['printer']
    wd.mkdir(parents=True,exist_ok=True)
    env={k:str(wd/j) for k,j in zip(['APPDATA','LOCALAPPDATA','USERPROFILE'],['roaming','local','user'])}
    for d in env.values():Path(d).mkdir(parents=True,exist_ok=True)
    layout=PLATES[plate]
    (wd/'checked.json').unlink(missing_ok=True)
    def run_checked(fn,*args):
        for number in range(5):
            try:return fn(*args)
            except RuntimeError as e:
                if number==4 or not any(c in str(e) for c in ('3221225477','-1073741819')):raise
                print(fn.__name__,number+1,'Studio exited abruptly. Retrying without changing settings.',flush=True)
    counts,checks=run_checked(write_plate,shell,display,layout,wd,profile,swatches,xy,env)
    result=run_checked(check_slice,wd,profile,layout,swatches,env)
    dump(wd/'checked.json',result|dict(facets=counts,comparison=checks,geometry=read(shell/'manifest.json')['sha256'],
          paint=digest(display/'palette.json'),program=digest(__file__),hardware_tested=False))
    print(plate,result,flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable all checks')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('plate',choices=PLATES)
    cli.add_argument('--tower',nargs=2,type=float)
    cli.add_argument('--work',type=Path,default=ROOT/'.cache/hy18/inks')
    cli.add_argument('--shell',type=Path,default=ROOT/'runs/web18-ember-solid-turn/biscuit/four/shell')
    a=cli.parse_args()
    make(a.shell.resolve(),a.plate,a.work.resolve()/a.plate,a.tower)
