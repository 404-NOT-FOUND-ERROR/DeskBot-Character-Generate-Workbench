"""Bridge from an explicitly chosen self-contained GLB. No web requests, external scene execution or synthetic comparison."""
from studio.common import *
import gc, struct
def check_file(src):
    src=Path(src)
    if src.suffix.lower()!='.glb' or not src.is_file():raise ValueError('选择下载的单个 GLB 文件')
    size=src.stat().st_size
    if size<28 or size>320*1024**2:raise ValueError('GLB 大小异常')
    with src.open('rb') as f:
        tag,v,total,n,kind=struct.unpack('<4sIII4s',f.read(20))
        if (tag,v,total,kind)!=(b'glTF',2,size,b'JSON') or not 1<n<min(12_000_000,size-20):
            raise ValueError('需要完整的 glTF 2.0 二进制模型')
        doc=json.loads(f.read(n))
    if len(doc.get('buffers',[]))!=1 or any('uri' in a for k in ('buffers','images') for a in doc.get(k,[])):
        raise ValueError('请导出自包含 GLB，不接收外部依赖')
    if doc.get('animations') or doc.get('skins'):raise ValueError('仅接受静态网格')
    if any(k in ('EXT_meshopt_compression','KHR_draco_mesh_compression') for k in doc.get('extensionsRequired',[])):
        raise ValueError('需要未压缩网格，请在 Blender 中以无压缩 GLB 导出')
    primitives=[p for m in doc['meshes'] for p in m['primitives']]
    if not primitives or not all('POSITION' in p.get('attributes',{}) and p.get('mode',4)==4 for p in primitives):
        raise ValueError('需要三角形网格')
    if any(not 0<int(a['count'])<=7500000 for a in doc['accessors']):raise ValueError('网格规模超限')
    count=sum(doc['accessors'][p.get('indices',p['attributes']['POSITION'])]['count']//3 for p in primitives)
    if not 800<count<=2500000:raise ValueError('请选用约 2M 面的高模')
    return dict(sha256=digest(src),bytes=size,triangles=count,source='external_glb',provider_not_attested=True,embedded_materials_ignored=True)

def engineer(base,src,origin):
    import run as frozen, alignment, pipeline_v3, qualify
    if not __debug__:raise ValueError('未启用断言')
    if base.resolve().parent!=(ROOT/'runs').resolve():raise ValueError('选择有效的工坊目录')
    protocol=pipeline_v3.protocol()
    if protocol!=read(pipeline_v3.LOCK3)['protocol']:raise ValueError('工程基线不匹配')
    out=base/'four';out.mkdir(exist_ok=True)
    target=out/'raw.glb'
    if not target.exists():atomic(target,src.read_bytes())
    if digest(target)!=origin['sha256']:raise ValueError('外部模型版本变化')
    frozen.stage(base,'01 四视图再校验',lambda:frozen.prepare(base))
    dump(out/'import.json',{**origin,'artwork':digest(base/'sheet.png'),'views':{k:digest(base/'views'/(k+'.png')) for k in alignment.VIEWS},
        'paired_by':'operator_selection','provider_inference_in_pipeline':False,'one_view_inference':False,'time':frozen.timestamp()})
    result=frozen.stage(base,'02 GLB 投影对齐',lambda:alignment.align(base,'four'))
    gc.collect()
    if not result['passed']:raise ValueError('外部模型与四视图不符。确认视图、朝向和比例后再试')
    optical=pipeline_v3.infer_offset(out)
    if abs(optical['tilt_fit_deg']-20)>14:raise ValueError('原模面朝向或倾角异常，请检查 GLB 姿态')
    frozen.stage(base,'03 壳体与接口',lambda:pipeline_v3.adapt(base,'four'))
    gc.collect()
    frozen.stage(base,'04 几何、装配与外形检查',lambda:qualify.check(base,'four'))
    gc.collect()
    frozen.verify()
    if digest(target)!=origin['sha256'] or result['source_sha256']!=origin['sha256']:raise ValueError('来源不匹配')
    dump(base/'external.json',dict(protocol=protocol,artwork=digest(base/'sheet.png'),source=origin,profile='plain',physical=False,printed=False))
