"""Export only a checked, whole S17 outfit. No project file ever goes to a printer."""
from studio.common import *
from wardrobe import passport
from pathlib import PurePosixPath
import zipfile, tempfile, re, html, xml.etree.ElementTree as ET
from shop_map import diagram

def archive(path,mapping):
    """Read back EVERY file against its source before installing any archive."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.'+uuid.uuid4().hex[:12]+'.tmp')
    sums={}
    reserved='SHA256SUMS.txt'
    if not __debug__:raise RuntimeError('Verification needs Python assertions')
    try:
        with zipfile.ZipFile(temp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            for key,v in sorted(mapping.items()):
                p=PurePosixPath(key)
                assert p.as_posix()==key and not p.is_absolute() and '..' not in p.parts and not re.search(r'[\\:\x00-\x1f]',key)
                assert key!=reserved and key.lower() not in {k.lower() for k in sums} and not key.startswith('.')
                if isinstance(v,bytes):
                    sums[key]=hashlib.sha256(v).hexdigest()
                    z.writestr(key,v)
                else:
                    assert Path(v).is_file()
                    sums[key]=digest(v)
                    z.write(v,key)
            z.writestr(reserved,''.join(v+'  '+k+'\n' for k,v in sums.items()).encode('utf-8'))
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None and len(z.namelist())==len(sums)+1
            assert z.read(reserved).decode().splitlines()==[v+'  '+k for k,v in sums.items()]
            for k,v in sums.items():
                with z.open(k) as file:assert hashlib.file_digest(file,'sha256').hexdigest()==v
        temp.replace(path)
        return dict(file=path.name,files=len(sums),bytes=path.stat().st_size,sha256=digest(path),reopened=True)
    finally:temp.unlink(missing_ok=True)

def verify_plate(path,record,printer):
    assert path.name==record['project'] and digest(path)==record['sha256'] and len(record['plates'])==1
    plate=record['plates'][0]
    assert plate['orientation_verified'] and plate['layers']>0 and plate['min_bed_edge_mm']>=printer['bed_margin_mm']-.05
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert not any('gcode' in p.lower() or p.startswith('/') or '..' in PurePosixPath(p).parts for p in z.namelist())
        for key in z.namelist():
            if key.endswith('.rels'):
                for rel in ET.fromstring(z.read(key)):
                    assert rel.get('TargetMode','Internal')!='External'
                    assert not re.match('^[a-zA-Z]+:',rel.attrib['Target'])
        cfg3=json.loads(z.read('Metadata/project_settings.config'))
        assert cfg3['sparse_infill_density']==str(printer['infill_pct'])+'%' and int(cfg3['wall_loops'])==printer['perimeters']
        assert float(cfg3['layer_height'])==printer['layer_mm'] and float(cfg3['nozzle_diameter'][0])==printer['nozzle_mm']
        assert cfg3['printer_settings_id']==printer['machine'] and cfg3['filament_settings_id'][0]==printer['filament']
        assert cfg3['curr_bed_type']==printer['bed_type'] and cfg3['enable_support']==str(int(printer['supports']))
        model={k:hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if k.endswith('.model')}
        assert len(model)>1 and '3D/3dmodel.model' in model
    return dict(archive_sha256=record['sha256'],xml=model,layers=plate['layers'],objects=[a['name'] for a in plate['objects']])

def examine(out):
    f=Path(out);eight=f/'study/infill-8'
    m=read(eight/'manifest.json');base=read(f/'manifest.json');s=read(eight/'slice.json')
    assert m['sha256']==base['sha256'] and m['printer']==s['printer'] and s['printer']['infill_pct']==8
    assert m['geometry_validated'] and m['projection_validated'] and m['mesh_audit'] and s['slice_ok']
    assert m['complete_set_only'] and not m['physical_verified'] and not m['automatic_printing']
    assert m['min_wall_sample_mm']>=m['printer']['minimum_skin_mm'] and not m['identity']['registered']
    report=read(f/'report.json')
    assert report['geometry_ok'] and report['motion']['pass_clearance'] and not report['errors']
    assert report['front']['continuous'] and not report['front']['through_slot']
    assert len(report['front']['pockets'])==m['identity']['layout']['count']
    assert read(f/'audit.json')['passed'] and read(f/'fidelity.json')['passed'] and read(f/'sight.json')['ok']
    assert read(f/'sight.json')['rays']['blocked']==0
    files=read(eight/'parts.json')
    assert files==read(f/'parts.json') and set(m['sha256'])==set(files) and len(files)==8
    for k,p in files.items():
        assert p['file']=='stl/'+k+'.stl'
        assert p['watertight'] and p['oriented']
        assert digest(f/p['file'])==digest(eight/p['file'])==m['sha256'][k]==p['sha256']
    for k,p in read(f/'stress.json').items():
        assert p['min_mm']>=m['printer']['minimum_skin_mm'] and p['sha256']==m['sha256'][k]
    obj=[];plates={}
    for rec in s['projects']:
        plate=verify_plate(eight/'plates'/rec['project'],rec,s['printer'])
        plates[rec['project']]=plate
        for part in rec['plates'][0]['objects']:
            k=Path(part['name']).stem;obj.append(k)
            assert part['triangle_count']==files[k]['triangles']
    assert sorted(obj)==sorted(files) and s['plates']==len(plates)
    return dict(parts=m['sha256'],plates=plates,infill=8,layer_count=sum(p['layers'] for p in plates.values()),
         grams=s['total_grams'],seconds=s['total_seconds'],virtual_check_only=True)

def card(f,profile):
    study=f/'study/infill-8';s=read(study/'slice.json');load=read(study/'load.json')
    data=read(f/'report.json');design=read(study/'manifest.json')
    p=s['printer'];pins=data['joins']['body']['fasteners'];ids=data['front']['pockets']
    title=html.escape(str(profile['role']['title']))
    table=''.join('<tr><td>'+rec['project']+'</td><td>'+str(len(rec['plates'][0]['objects']))+'</td><td>'+str(rec['plates'][0]['layers'])+'</td><td>'+str(rec['grams'])+'</td><td>'+str(round(rec['seconds']/60,1))+'</td></tr>' for rec in s['projects'])
    points=''.join('<li>I%d 孔口坐标（%.2f，%.2f，%.2f）</li>'%(pt['index'],*pt['reference_face']) for pt in ids)
    n=sum(len(data['joins'][key]['fasteners']['latch_centers']) for key in ('head','body'))
    return f'''<!doctype html><html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · 每套制造记录</title><link rel="stylesheet" href="book.css"><main><h1>{title}</h1>
<p>S17 · 整套试制　{profile['id']}　仅完成数字验证，未打印、未测实机、未登记磁场。单位为毫米。原装置的头部与衣身分别套装，穿戴时取下外置滑块，保留内核磁铁。</p>
<h2>按工程打印</h2><p>在 Bambu Studio 按项目打开 plates 下的 3MF，按实际机器和材料确认后重新切片。试切使用 {p['machine']}、{p['filament']}、{p['layer_mm']:.2f} 层高、{p['perimeters']} 道墙、{p['infill_pct']}% 填充、自动支撑。预览涂装单独呈现，成形件为单色。</p>
<div class="wrap"><table><thead><tr><th>工程</th><th>件数</th><th>层数</th><th>耗材 g</th><th>分钟</th></tr></thead><tbody>{table}</tbody></table></div>
<p>合计 {s['total_grams']:.2f} g，约 {round(s['total_seconds']/60)} 分钟。可选小样另计，先试对应标记为两点的孔。小样说明见 calibration/instructions.json。勿整体缩放。</p>
<h2>按内侧视角配对</h2><a href="images/map.svg"><img src="images/map.svg" alt="磁铁和定位销孔位图"></a>
<p>Ø4 × 2 闭合磁铁 {2*n} 枚。相同编号相吸，Ø2.6 和 Ø3.0 定位销各两枚，长度 {pins['pin_length']}。左、右片视图分别看前、后片内侧，销位镜像。衣身前片从内侧沿 +Y 压入 {len(ids)} 枚 Ø3 × 1 识别磁铁并固持，记下极性。以竖轴和桌面交点为原点，+Y 朝屏幕前方，+Z 朝上。</p>
<ul>{points}</ul>
<aside>小磁铁及定位销应逐一清点和可靠固定，远离儿童。发现松脱或遗失时停用，疑似误吞时立即就医。<a href="https://www.cpsc.gov/Safety-Education/Safety-Education-Centers/Magnets">磁铁风险提示</a></aside>
<h2>试装与验收</h2><p>断电拔线，先拆支撑并清孔，空合，检查屏幕、双麦和接口。粘接前逐对核对极性，胶固化后再上机。先衣身后头套，后片就位再沿销轴合上前片，拆下时倒序。整套收藏。内核名义余量 {p['fit_mm']}，接合缝 {p['joint_gap_mm']}，采样最小壁厚 {design['min_wall_sample_mm']}，头身竖向间距 {data['motion']['shell_to_shell_vertical_mm']}。</p>
<p>头部新增估算 {load['head']['g']:.2f} g，偏心 {load['head']['eccentricity_mm']:.2f}。未含胶和涂装。实测重量、核实电机允许负载与行程后再低速试转，检查擦碰、温升、线束、声学效果与各接口。装上后用三个独立复装样本确认身份。底座读数不能独立验证头套或保证唯一。请确认整套再恢复档案。</p></main></html>'''.encode()

def pack(f,outfile,extra_guide=False):
    f=Path(f);eight=f/'study/infill-8'
    check=examine(f)
    profile=passport(f,read(f.parents[1]/'role.json'))
    gauge=ROOT/'build/gauge'
    mapping={}
    if not (gauge/'slice.json').exists():
        run([sys.executable,ROOT/'gauge.py'],log=gauge/'build.log',timeout=900)
    g=read(gauge/'slice.json')
    assert g['slice_ok'] and len(g['projects'])==1
    gp=gauge/'plates/00-calibration.3mf'
    check['optional_gauge']=verify_plate(gp,g['projects'][0],g['printer'])
    mapping['calibration/'+gp.name]=gp
    mapping['calibration/instructions.json']=gauge/'instructions.json'
    for k in check['parts']:mapping['stl/'+k+'.stl']=eight/'stl'/(k+'.stl')
    for k in check['plates']:mapping['plates/'+k]=eight/'plates'/k
    for p in ('manifest.json','parts.json','slice.json','load.json'):mapping[p]=eight/p
    for p in ('stress','report','audit','sight','fidelity'):
        mapping['evidence/'+p+'.json']=f/(p+'.json')
    for p in ('surface-match','scene_check','swatches','coat-check'):
        if (f/(p+'.json')).is_file():mapping['evidence/'+p+'.json']=f/(p+'.json')
    if (f/'scene_check.json').is_file():
        sc=read(f/'scene_check.json')
        assert sc['alignment_ok'] and sc['no_external_slider'] and sc['assembly_sha256']==digest(f/'assembly.blend')
        assert all(v['identical_oriented_faces'] and v['max_vertex_error_mm']<.0001 for v in read(f/'surface-match.json').values())
    for p in ('clay','hero','explode','brow','interior','clay-back','rear','inside'):
        if (f/(p+'.png')).is_file():mapping['images/'+p+'.png']=f/(p+'.png')
    def tojson(obj):return json.dumps(obj,ensure_ascii=False,indent=2,default=encode,allow_nan=False).encode()
    mapping['profile.json']=tojson(profile)
    mapping['evidence/verification.json']=tojson(check)
    mapping['book.css']=ROOT/'release/book.css'
    mapping['index.html']=card(f,profile)
    if (f/'selection.json').is_file():
        decision=read(f/'selection.json')
        note=html.escape(decision['reason'])
        if decision.get('plain_rechecked'):
            note+=' 浮雕件未试切，最薄采样 %.3f mm。当前交付整套基础件，重验最薄采样 %.3f mm。'%(decision['rejected_wall_mm'],decision['plain_wall_mm'])
        mapping['index.html']=mapping['index.html'].replace('<h2>按工程打印</h2>'.encode(),('<p class="notice">'+note+'</p><h2>按工程打印</h2>').encode())
        mapping['evidence/selection.json']=f/'selection.json'
    if (f/'hero.png').exists() and (f/'clay.png').exists():
        previews='<div class="pair"><figure><img src="images/clay.png" alt="单色试装"><figcaption>真实打印形体与原屏幕。</figcaption></figure><figure><img src="images/hero.png" alt="涂装模拟"><figcaption>多视图自动配色。当前 3MF 为单色。</figcaption></figure></div>'
        if (f/'scene.json').is_file() and read(f/'scene.json').get('display_atlas'):
            previews=previews.replace('多视图自动配色。当前 3MF 为单色。','同一打印网格的参数化涂装和屏幕预演。3MF 为单色，表情仅在原屏显示。')
        mapping['index.html']=mapping['index.html'].replace('<h2>按工程打印</h2>'.encode(),(previews+'<h2>按工程打印</h2>').encode())
    if extra_guide:
        assert profile==read(ROOT/'release/dawn.json') and f==ROOT/'runs/dawn-06/four/shell'
        mapping['dawn.json']=ROOT/'release/dawn.json'
        mapping['guide.html']=ROOT/'release/guide.html'
        mapping['index.html']=mapping['index.html'].replace(b'<main>','<main><nav><a href="guide.html">打开曦绒专用装配图解与实测单 ↗</a></nav>'.encode())
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as t:
        from inspection import build as review,DIRECTIONS
        from input_review import feedback
        import side_check
        review_dir=Path(t)/'review'
        source=f.parents[1]
        (review_dir/'views').mkdir(parents=True)
        for k in DIRECTIONS:
            target=review_dir/'views'/(k+'.png')
            shutil.copyfile(source/'views'/(k+'.png'),target)
            mapping['review/views/'+k+'.png']=target
        rec=read(source/'preflight.json')
        dump(review_dir/'preflight.json',rec)
        side=side_check.estimate(review_dir)
        atomic(review_dir/'revision-brief.txt',feedback(rec,side))
        review(review_dir,profile['role'],rec,side,f)
        for name in ('revision-brief.txt','preflight.json','side-observation.json','index.html'):
            mapping['review/'+name]=review_dir/name
        mapping['index.html']=mapping['index.html'].replace(b'<main>','<main><nav><a href="review/index.html">四视图和实际装配轮廓对照 ↗</a></nav>'.encode())
        mapping['images/map.svg']=diagram(f,Path(t)/'map.svg')
        if extra_guide:assert digest(mapping['images/map.svg'])==digest(ROOT/'release/images/map.svg')
        return archive(outfile,mapping)

if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser()
    a.add_argument('job')
    code=safe_id(a.parse_args().job)
    d=ROOT/'jobs'/code;rec=read(d/'result.json')
    f=(ROOT/rec['folder']).resolve()
    assert rec['job']==code and f.is_relative_to(ROOT/'runs') and rec['parts']==read(f/'manifest.json')['sha256']
    assert rec['artwork']==digest(d/'sheet.png') and digest(f.parents[1]/'role.json')==digest(d/'role.json')
    package=pack(f,d/(code+'-A1mini.zip'))
    dump(d/'package.json',package)
    rec['package']=package
    dump(d/'result.json',rec)
    print(package)
