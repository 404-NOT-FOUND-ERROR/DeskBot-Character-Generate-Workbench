"""Read installed vendor profiles only. No slicer job, file import or printer calls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from studio.common import exe,cfg,read,dump
db=Path(exe('bambu')).parent/'resources/profiles/BBL'
if not db.is_dir():db=Path(cfg('local')['machine_fallback_profiles'])
files={f.stem:f for f in db.rglob('*.json')}
def profile(name):
    v=read(files[name]);p=v.get('inherits')
    a=profile(p) if p else {}
    for include in v.get('include',[]):a.update(profile(include))
    a.update(v)
    return a
def getsets():
    out=[]
    for nozzle,layer in (('0.4','0.12'),('0.4','0.08'),('0.2','0.08'),('0.2','0.06')):
        tag=' @BBL A1M'+(' 0.2 nozzle' if nozzle=='0.2' else '')
        proc=profile(layer+'mm High Quality'+tag)
        machine=profile('Bambu Lab A1 mini '+nozzle+' nozzle')
        filament=profile('Bambu PLA Matte'+tag)
        r={k:proc.get(k) for k in ('name','layer_height','line_width','outer_wall_line_width','wall_loops','wall_generator','outer_wall_speed','compatible_printers')}
        r.update(machine=machine['name'],filament=filament['name'],filament_id=filament.get('filament_id'),diameter=machine['nozzle_diameter'],max_height=machine['max_layer_height'],min_height=machine['min_layer_height'])
        out.append(r)
    return out
if __name__=='__main__':
    rows=getsets()
    for r in rows:
        assert r['machine'] in r['compatible_printers']
        assert float(r['min_height'][0])<=float(r['layer_height'])<=float(r['max_height'][0])
    dump(Path(__file__).with_name('profiles.json'),dict(local=True,installed_nozzle_confirmed=False,
        live_printer=False,sliced=False,filament='Bambu PLA Matte',profiles=rows))
    for r in rows:print(r['name'],r['outer_wall_line_width'],r['filament'])
