"""Read Studio's editable 3MF back into the viewer, one material index per STL face."""
from __future__ import annotations
import json,re,zipfile,base64
from pathlib import Path
from xml.etree import ElementTree as ET
import numpy as np
from scipy.spatial import cKDTree
from studio.common import ROOT,atomic,digest,read,dump
from color_trial import components,PROJECT,PLATES,SWATCH,XY
from verify_kit import mesh_match,verify

NAME='Ember-S17-4color.3mf'
SOURCE=ROOT/'.cache/hy18/colored/all'
def order(f):
    f=np.take_along_axis(f,(np.argmin(f,axis=1)[:,None]+np.arange(3))%3,axis=1)
    i=np.lexsort(f.T)
    return f[i],i

def packed(z,key,obj,shell,display,shift):
    model=z.read(obj)
    record=read(shell/'parts.json')[key]
    stl=shell/record['file']
    verify(digest(stl)==record['sha256'],'Different STL '+key)
    offset='1 0 0 0 1 0 0 0 1 '+' '.join(shift)
    mesh_match(model,offset,stl.read_bytes())
    if key.startswith('pin'):return
    # Restore the exact vertex order of the read-only 3D preview. The editor
    # reorders both solids and triangles. Indexing in file order swaps colors.
    v=np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',model),float)
    tags=re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"([^>]+)>',model)
    f=np.array([row[:3] for row in tags],np.int32)
    status={b'':0,b'8':1,b'0C':2,b'1C':3}
    def slot(txt):
        m=re.search(rb'paint_color="([^"]+)"',txt)
        return status[m[1] if m else b'']
    data=np.asarray([slot(item[-1]) for item in tags],np.uint8)
    mat=np.asarray(record['to_design'])
    with np.load(display/'objects'/(key+'.npz')) as graph:
        original,original_order=order(graph['f'])
        xyz=(v+np.asarray(shift,float))@mat[:3,:3].T+mat[:3,3]
        err,idx=cKDTree(graph['v']).query(xyz)
        restored,built_order=order(idx[f])
        verify(err.max()<.0001 and np.array_equal(original,restored),'3MF and viewport geometry diverge')
        with np.load(display/'objects'/(key+'-surface.npz')) as colors:
            ideal=colors['glaze'][graph['f']].mean(axis=1)
            intended=np.where(ideal[:,1]>=.5,3 if key.startswith('body') else 2,np.where(ideal[:,0]>=.5,1,0))
    labels=np.empty_like(data)
    labels[original_order]=data[built_order]
    verify(np.array_equal(labels,intended),'Wrong facet color in Studio')
    seq=np.pad(labels,(0,(-len(labels))%4)).reshape(-1,4)
    encoded=((seq[:,3]<<6)|(seq[:,2]<<4)|(seq[:,1]<<2)|seq[:,0]).tobytes()
    return dict(data=base64.b64encode(encoded).decode('ascii'),count=len(labels),sha256=record['sha256'])

def emit(shell,display,media,proof):
    src=SOURCE/'painted.3mf'
    rec=read(SOURCE/'checked.json')
    verify(digest(src)==rec['sha256'] and rec['paint']==digest(display/'palette.json') and
           rec['program']==digest(Path(__file__).with_name('color_trial.py')) and
           not rec['hardware_tested'] and not rec['warnings'] and rec['margin_mm']>=3 and
           rec['geometry']==read(shell/'manifest.json')['sha256'],'Unverified optional color study')
    with zipfile.ZipFile(src) as z:
        settings=json.loads(z.read(PROJECT))
        meta=ET.fromstring(z.read('Metadata/model_settings.config'))
        verify(len(meta.findall('plate'))==1 and settings['filament_colour']==SWATCH==rec['swatches'],'Color plate')
        verify(not any(n.endswith('.gcode') for n in z.namelist()),'Editable project only')
        offsets={}
        for obj in meta.findall('object'):
            k=Path(obj.find('./metadata[@key="name"]').get('value')).stem
            offsets[k]=[obj.find('./part/metadata[@key="source_offset_'+axis+'"]').get('value') for axis in 'xyz']
        matches={}
        for key,obj,transform in components(z):
            verify(np.allclose(np.fromstring(transform,sep=' '),np.eye(4)[:,:3].ravel()),'Volume transform')
            matches[key]=packed(z,key,obj,shell,display,offsets[key])
        verify(sorted(matches)==sorted(PLATES['all']),'No mixed sets')
        atomic(media/'plate.png',z.read('Metadata/top_1.png'))
    rows={k:v for k,v in matches.items() if v is not None}
    total=sum(r['count'] for r in rows.values())
    verify(total==read(display/'mesh.json')['printer_faces'] and len(rows)==4,'Panel face count')
    packet=dict(project=rec['sha256'],facets=rows,colors=SWATCH)
    atomic(media/'spools.js','window.EMBER_INKS='+json.dumps(packet,separators=(',',':'))+';\n')
    comparison=[]
    for name in ('01-head-front','01-head-back','02-body'):
        ref=ROOT/'.cache/hy18/inks'/name
        log=read(ref/'checked.json')
        verify(log['sha256']==digest(ref/'painted.3mf') and log['margin_mm']>=3 and not log['warnings'],'Three plate control')
        with zipfile.ZipFile(ref/'painted.3mf') as z:
            for k,model,offset in components(z):
                mesh_match(z.read(model),offset,(shell/'stl'/(k+'.stl')).read_bytes())
        with zipfile.ZipFile(ref/'sliced.3mf') as z:
            gg=z.read('Metadata/plate_1.gcode')
            t=re.findall(rb'(?m)^T([012])\s*$',gg)
            verify(len(t)==log['selections'],'Filament selections')
        comparison.append(dict(plate=name,grams=log['grams'],seconds=log['seconds'],swaps=sum(a!=b for a,b in zip(t,t[1:]))))
    rev=dict(project=NAME,panels=total,spools=digest(media/'spools.js'),top=digest(media/'plate.png'),
             translation_mm=XY,three_plate_control=comparison,**rec)
    dump(proof/'inks.json',rev)
    return {k:rev[k] for k in ('project','panels','grams','seconds','switches','swatches','sha256','margin_mm')},src
