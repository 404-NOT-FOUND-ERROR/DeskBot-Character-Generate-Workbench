"""Encode sequential native Blender renderings with Blender's built-in FFmpeg."""
from pathlib import Path
import bpy,json,sys
src,dest=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:2]]
preview='--proof' in sys.argv
if preview:
    shots=[src/f'test-{f:04}.png' for f in [1,30,153,230]]
    params={'resolution':880,'fps':24}
else:
    params=json.loads((src/'motion-parameters.json').read_text(encoding='utf-8'))
    shots=[src/f'shot-{i:04}.png' for i in range(params['start'],params['end']+1)]
for frame in shots:
    with frame.open('rb') as image:
        b=image.read(24)
        assert b[:8]==b'\x89PNG\r\n\x1a\n' and int.from_bytes(b[16:20],'big')==params['resolution']==int.from_bytes(b[20:24],'big')
        image.seek(-8,2);assert image.read()==b'IEND\xaeB\x60\x82'
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.resolution_x=s.render.resolution_y=params['resolution']
s.render.resolution_percentage=100
s.render.fps=params['fps']
s.render.fps_base=1.
s.render.film_transparent=False
s.render.use_sequencer=True
s.render.use_compositing=False
s.view_settings.view_transform='Standard'
s.view_settings.look='None'
s.view_settings.exposure=0.
s.view_settings.gamma=1.
s.sequencer_colorspace_settings.name='sRGB'
seq=s.sequence_editor_create()
strip=seq.strips.new_image(name='S17 · 装配预演',filepath=str(shots[0]),channel=1,frame_start=1)
for frame in shots[1:]:strip.elements.append(frame.name)
strip.frame_final_duration=len(shots)
s.frame_start=1;s.frame_end=len(shots)
s.render.image_settings.media_type='VIDEO'
s.render.image_settings.file_format='FFMPEG'
s.render.ffmpeg.format='MPEG4'
s.render.ffmpeg.codec='H264'
s.render.ffmpeg.constant_rate_factor='PERC_LOSSLESS'
s.render.ffmpeg.ffmpeg_preset='GOOD'
s.render.ffmpeg.gopsize=12
s.render.ffmpeg.audio_codec='NONE'
s.render.use_file_extension=False
s.render.filepath=str(dest)
s.frame_set(1)
bpy.ops.render.render(animation=True)
assert dest.is_file()
print('ENCODED',len(shots),dest.name,dest.stat().st_size,flush=True)
