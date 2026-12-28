"""Check an actual Ember ZIP independently of any job directory or installed slicer."""
from __future__ import annotations
import argparse
import base64
import gzip
import hashlib
import io
import json
import re
from pathlib import Path, PurePosixPath
import xml.etree.ElementTree as XML
import zipfile

def verify(ok, label):
    if not ok:
        raise ValueError(label)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def mesh_match(model, offset, stl):
    """Allow floating point roundoff in the 3MF translation. Preserve triangle winding."""
    import numpy as np
    from scipy.spatial import cKDTree
    count=int.from_bytes(stl[80:84],'little')
    verify(len(stl)==84+count*50,'STL size')
    raw=np.frombuffer(stl,dtype=[('normal','<3f'),('tri','<9f'),('attr','<u2')],offset=84)
    pts=np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',model),dtype=np.float64)
    tris=np.array(re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"',model),dtype=np.int32)
    verify(len(pts)>0 and tris.shape==(count,3) and tris.min()>=0 and tris.max()<len(pts),'3MF triangles')
    off=np.fromstring(offset,sep=' ').reshape((4,3))
    verify(np.allclose(off[:3],np.eye(3),rtol=0,atol=1e-6),'Component rotation or scale')
    restored=pts+off[3]
    rawfaces=raw['tri'].reshape(-1,3)
    distances,ids=cKDTree(restored).query(rawfaces)
    err=float(distances.max())
    verify(err<.0001,'3MF differs from STL by %.6f mm'%err)
    def order(t):
        # Sort rotations only, an inverted facet must fail.
        r=np.take_along_axis(t,(np.argmin(t,axis=1)[:,None]+np.arange(3))%3,axis=1)
        return r[np.lexsort(r.T)]
    verify(np.array_equal(order(ids.reshape(-1,3)),order(tris)),'Triangle correspondence')
    return dict(triangles=count,max_vertex_delta_mm=err)

def payload(z, name, namespace):
    value=z.read(name)
    prefix=('window.'+namespace+'=').encode()
    verify(value.startswith(prefix) and value.rstrip().endswith(b';'),name)
    return json.loads(value[len(prefix):].rstrip()[:-1])

def color_check(model, offset, record, part, graph, packet):
    """Match native Studio paint codes to the decoded viewer, including triangle reordering."""
    import numpy as np
    from scipy.spatial import cKDTree
    count=packet['count']
    v=np.frombuffer(graph,dtype='<f4',offset=part['v'][0],count=part['v'][1]).reshape(-1,3)
    f=np.frombuffer(graph,dtype='<u4',offset=part['f'][0],count=part['f'][1]).reshape(-1,3)
    verify(count==len(f) and packet['sha256']==part['sha256']==record['sha256'],'Panel in viewer')
    paint=np.frombuffer(base64.b64decode(packet['data'],validate=True),dtype=np.uint8)
    verify(len(paint)==(count+3)//4,'Paint packet length')
    colors=((paint[:,None]>>np.arange(0,8,2))&3).ravel()[:count]
    vertices=np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',model),float)
    transform=np.asarray(record['to_design'])
    design=(vertices+np.asarray(offset,float))@transform[:3,:3].T+transform[:3,3]
    err,idx=cKDTree(v).query(design)
    verify(err.max()<.0001,'Viewer position mismatch')
    # Different vertex duplicates can exist at crisp edges in the lighting mesh.
    # Compare canonicalized positions for both sides of the correspondence.
    _,equiv=cKDTree(v).query(v)
    def row(facet,slot):
        i=int(facet.argmin())
        return (*facet[i:],*facet[:i],slot)
    def native():
        codes={b'':0,b'8':1,b'0C':2,b'1C':3}
        for match in re.finditer(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"([^>]*)>',model):
            attr=re.search(rb'paint_color="([^"]+)"',match[4])
            yield row(equiv[idx[[int(match[i]) for i in (1,2,3)]]],codes[attr[1] if attr else b''])
    verify(sorted(row(t,c) for t,c in zip(equiv[f],colors))==sorted(native()),'Paint or orientation mismatch')
    return np.bincount(colors,minlength=4).tolist()

def audit(zip_path, full=False, extract=None):
    def readj(k):return json.loads(z.read(k))
    with zipfile.ZipFile(zip_path) as z:
        names=z.namelist()
        verify(len(set(n.casefold() for n in names))==len(names) and z.testzip() is None,'ZIP structure')
        for name in names:
            path=PurePosixPath(name)
            verify(not path.is_absolute() and '..' not in path.parts and not re.search(r'[\\:\0]',name) and
                   path.as_posix()==name and not name.lower().endswith(('.gcode','.exe','.bat','.ps1','.cmd')),'Path '+name)
        sums={line[66:]:line[:64] for line in z.read('SHA256SUMS.txt').decode().splitlines()}
        verify(sorted(names)==sorted([*sums,'SHA256SUMS.txt']),'Checksum list')
        for key,value in sums.items():
            b=z.read(key)
            verify(sha(b)==value,key)
            if key.endswith(('.txt','.json','.html','.svg','.js','.css')):
                verify(not re.search(rb'(?i)([a-z]:[\\/]+(users|deskbot)|file:/+|gh[pousr]_[A-Za-z0-9]{32})',b),'Private path '+key)
        d=readj('evidence/bench.json')
        role=readj('set.json')
        v=readj('evidence/mesh.json')
        a=readj('evidence/alignment.json')
        verify(d['hardware_verified'] is False and d['experimental'] and d['watertight'],'Trial status')
        verify(d['id']==role['id'] and role==readj('evidence/set.json'),'Role ID')
        verify(v['sha256']==sums['media/mesh.js'] and v['parts']==33,'Viewer geometry')
        verify(a['assembly_sha256']==sums['assembly.blend'] and a['alignment_ok'] and a['shell_object_match'],'Blender assembly')
        verify(len(a['original_component_alignment'])==18 and all(o['max_error_mm']<.00005 for o in a['original_component_alignment'].values()),'Core')
        model=readj('evidence/model.json')
        verify(model['source']==d['source'] and model['watertight'] and model['winding_consistent'] and
               model['identical_retained_ordered_triangles'] and model['coordinate_tolerance']==0 and
               model['after']['faces']==d['faces']==d['originalFaces']-model['deleted_zero_area'],'Source')
        verify(payload(z,'data.js','EMBER')==dict(d,kit=True),'Site and evidence')
        verify(sha(json.dumps(role['parts'],sort_keys=True,ensure_ascii=False).encode())==d['stl'],'Set signature')
        photos=readj('evidence/photos.json')
        public=readj('evidence/public-scene.json')
        verify(public['public']==sums['assembly.blend'] and public['reopened'] and
               public['animation_frames']==list(a['timeline']) and public['reset_directories'] in (0,1),'Public copy')
        verify(photos['assembly']==v['source']==public['source'] and
               all(sums['media/'+n+'.png']==h for n,h in photos['photos'].items()),'Rendering sources')
        seating=readj('evidence/seating.json')
        choice=readj('evidence/selection.json')
        ports=seating['orientation']
        verify(seating['passed'] and seating['stl']==d['stl'] and choice['selected']==d['variant'] and
               choice['variants'][d['variant']]['seat_passed'] and ports==d['seat']['port'] and
               ports['regular']['usb_keepout_mm3']==0 and ports['reversed']['usb_keepout_mm3']>0,'Seating')
        replay=readj('evidence/replay.json')
        verify(replay['parts']==role['parts'] and replay['stl']==d['stl'] and replay['id']==role['id'] and
               [r['input'] for r in replay['runs']]==[model['source'],model['result']] and
               all(r['geometry']==model['result'] and r['part_set']==d['stl'] and r['matching_parts']==8 and
                   r['pass_digital'] and r['zip_reopened'] and not r['physical_verified'] for r in replay['runs']),'Replay')
        ink=readj('evidence/inks.json')
        packet=payload(z,'media/spools.js','EMBER_INKS')
        verify(ink['geometry']==role['parts'] and all(ink[k]==v for k,v in d['color'].items() if k!='url') and
               sums['media/spools.js']==ink['spools'] and packet['project']==ink['sha256'] and
               packet['colors']==ink['swatches'] and ink['top']==sums['media/plate.png'] and
               ink['panels']==v['printer_faces']==sum(r['count'] for r in packet['facets'].values()) and
               len(packet['facets'])==4 and not ink['warnings'] and not ink['hardware_tested'],'Color evidence')
        if full:
            graph=payload(z,'media/mesh.js','DESK_MESH')
            buf=gzip.decompress(base64.b64decode(graph['data'],validate=True))
            preview={item['id']:item for item in graph['parts']}
            verify(len(buf)==graph['bytes'] and len(preview)==33,'Viewer structure')
            stl_records=readj('evidence/assembly/parts.json')
        calib=readj('trial/calibration.json')
        verify(calib==readj('evidence/calibration.json') and len(calib['checks'])==4 and not calib['calibrated'],'Coupon')
        projects=[('trial/'+p['project'],p['sha256']) for p in calib['slice']['projects']]
        projects.extend(('plates/'+p['name'],p['hash']) for p in d['parts'])
        verify(len(projects)==4,'Number of projects')
        projects.append(('optional/'+ink['project'],ink['sha256']))
        plain={}
        color={}
        for_paint={}
        plate_proof=readj('evidence/plate-audit.json')
        for archived,sig in projects:
            optional=archived.startswith('optional/')
            checks=color if optional else plain
            verify(sums[archived]==sig,archived)
            if archived.startswith('plates/'):
                verify(plate_proof[Path(archived).name]['archive_sha256']==sig,'Plate verification')
            with zipfile.ZipFile(io.BytesIO(z.read(archived))) as plate:
                verify(not any(n.lower().endswith(('.gcode','.gcode.3mf')) for n in plate.namelist()),'Toolpath found')
                verify(plate.testzip() is None,'Embedded project')
                for n in plate.namelist():
                    if n.endswith(('.config','.model','.xml','.rels')):
                        verify(not re.search(rb'(?i)([a-z]:[\\/]+(users|deskbot)|file:/+|targetmode="external")',plate.read(n)),'External path '+archived)
                profile=json.loads(plate.read('Metadata/project_settings.config'))
                verify(profile['printer_settings_id']=='Bambu Lab A1 mini 0.4 nozzle' and float(profile['layer_height'])==.12 and
                       profile['filament_settings_id'][0]==d['filament'] and int(profile['wall_loops'])==3 and
                       profile['sparse_infill_density']=='12%','Print profile')
                objects=XML.fromstring(plate.read('Metadata/model_settings.config')).findall('object')
                labels={ob.get('id'):ob.find('./metadata[@key="name"]').get('value') for ob in objects}
                if archived.startswith('trial/'):
                    verify(len(labels)==8 and all(k+'.stl' in labels.values() for k in calib['checks']),'Coupon parts')
                    continue
                if optional:
                    verify(profile['filament_colour']==ink['swatches'] and profile['filament_settings_id']==[d['filament']]*4 and
                           sha(plate.read('Metadata/top_1.png'))==ink['top'],'Palette or preview')
                    offsets={ob.get('id'):[ob.find('./part/metadata[@key="source_offset_'+axis+'"]').get('value')
                                            for axis in 'xyz'] for ob in objects}
                scene=XML.fromstring(plate.read('3D/3dmodel.model'))
                verify(scene.get('unit')=='millimeter','Millimeters')
                for obj in scene.findall('.//{*}object'):
                    name=labels[obj.get('id')]
                    sk='stl/'+name
                    verify(name not in checks and sums[sk]==role['parts'][Path(name).stem],'STL list')
                    node=obj.find('./{*}components/{*}component')
                    loc=next(v for k,v in node.attrib.items() if k.endswith('}path'))
                    key=Path(name).stem
                    off=node.get('transform')
                    if optional:
                        verify(list(map(float,off.split()))==[1,0,0,0,1,0,0,0,1,0,0,0],'Color plate component')
                        shift=offsets[obj.get('id')]
                        off='1 0 0 0 1 0 0 0 1 '+' '.join(shift)
                    if full:
                        mesh=plate.read(loc.lstrip('/'))
                        checks[name]=mesh_match(mesh,off,z.read(sk))
                        if optional and key in packet['facets']:
                            for_paint[key]=color_check(mesh,shift,stl_records[key],preview[key],buf,packet['facets'][key])
                    else:
                        checks[name]=True
        verify(len(plain)==len(color)==len(role['parts'])==8 and set(plain)==set(color),'Printed objects')
        if full:verify(for_paint==ink['facets'],'Viewer color counts')
        if extract:
            directory=Path(extract)
            directory.mkdir(parents=True,exist_ok=False)
            z.extractall(directory)
        return dict(sha256=sha(Path(zip_path).read_bytes()),kit=d['id'],files=len(sums),matching=plain,optional=color,facet_paint=for_paint,
                    verified_geometry=full,print_estimate_g=d['grams'],real_device=False)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('zip',type=Path)
    ap.add_argument('--geometry',action='store_true',help='Also compare oriented facets, requires NumPy and SciPy')
    ap.add_argument('--extract',type=Path)
    args=ap.parse_args()
    print(json.dumps(audit(args.zip,args.geometry,args.extract),indent=2))
