"""Render the actual assembly animation. Run with Blender in background. Never write the .blend."""
import bpy,sys,os,json,hashlib,time
from pathlib import Path
args=sys.argv[sys.argv.index('--')+1:]
dest=Path(args[0]).resolve();dest.mkdir(exist_ok=True,parents=True)
stage=args[1] if len(args)>1 else 'check'
f=Path(bpy.data.filepath)
s=bpy.context.scene
assert f.name=='assembly.blend' and s.frame_start==1 and s.frame_end==230
movie=s.render.image_settings
if stage=='check':
    print('engine',s.render.engine,'camera',s.camera.name,'fps',s.render.fps)
    for p in ('media_type','file_format'):
        prop=movie.bl_rna.properties.get(p)
        if prop:print(p,[a.identifier for a in prop.enum_items])
    print('FFMPEG',hasattr(s.render,'ffmpeg'),'PID',os.getpid())
    sys.exit(0)
rec=json.loads(f.with_name('scene_check.json').read_text(encoding='utf8'))
with f.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
assert rec['alignment_ok'] and sha==rec['assembly_sha256']
s.render.resolution_percentage=100
s.render.resolution_x=s.render.resolution_y=int(args[2]) if len(args)>2 else 832
s.render.fps=24;s.render.fps_base=1.0
s.render.image_settings.color_mode='RGB'
s.render.use_persistent_data=True
s.render.use_file_extension=True
s.render.use_overwrite=True
s.render.use_stamp=False
s.render.use_motion_blur=False
s.render.engine='CYCLES'
s.cycles.device='CPU'
s.cycles.samples=int(args[3]) if len(args)>3 else 8
s.cycles.use_adaptive_sampling=False
s.cycles.use_animated_seed=False
s.cycles.use_denoising=True
s.cycles.denoiser='OPENIMAGEDENOISE'
if hasattr(s.cycles,'denoising_use_gpu'):s.cycles.denoising_use_gpu=False
s.cycles.max_bounces=3
s.cycles.glossy_bounces=1
s.cycles.diffuse_bounces=2
s.cycles.transparent_max_bounces=3
s.cycles.caustics_reflective=False
s.cycles.caustics_refractive=False
if '--gpu' in args:
    p=bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type='OPTIX';p.get_devices()
    if any(d.type=='OPTIX' for d in p.devices):
        for d in p.devices:d.use=d.type=='OPTIX'
        s.cycles.device='GPU'
movie.file_format='PNG';movie.compression=18
s.render.filepath=str(dest/'shot-')
meta={'scene_sha256':sha,'software':bpy.app.version_string,'device':s.cycles.device,'samples':s.cycles.samples,
      'resolution':s.render.resolution_x,'start':1,'end':230,'fps':24}
print('Start',meta,flush=True)
if stage=='test':
    for fr in [1,30,153,230]:
        s.frame_set(fr)
        s.render.filepath=str(dest/f'test-{fr:04d}.png')
        bpy.ops.render.render(write_still=True)
elif stage=='frames':
    m=dest/'motion-parameters.json'
    if m.exists():assert json.loads(m.read_text(encoding='utf8'))==meta
    m.write_text(json.dumps(meta,indent=2),encoding='utf8')
    # Skip complete frames of an interrupted run.
    def complete(path):
        if not path.is_file() or path.stat().st_size<256:return False
        with path.open('rb') as stream:
            stream.seek(-8,2);return stream.read()==b'IEND\xaeB\x60\x82'
    frames=[fr for fr in range(1,231) if not complete(dest/f'shot-{fr:04d}.png')]
    if frames:
        s.render.use_overwrite=True;s.frame_start=frames[0];s.frame_end=frames[-1]
        bpy.ops.render.render(animation=True)
else:raise ValueError(stage)
