"""Read numbers only. No embedded or imported Blender files."""
import sys,numpy as np
import openvdb as vdb
from pathlib import Path
f=Path(sys.argv[-1])
with np.load(f) as inp:
    verts=np.ascontiguousarray(inp['v'],dtype=np.float32)
    faces=np.ascontiguousarray(inp['f'],dtype=np.uint32)
    pitch=inp['pitch'].item()
    shape=tuple(inp['shape'].tolist())
if np.prod(shape)>68000000 or faces.max()>=len(verts) or not np.isfinite(verts).all():
    raise ValueError('参数越界')
xf=vdb.createLinearTransform(voxelSize=pitch)
grid=vdb.FloatGrid.createLevelSetFromPolygons(points=verts,triangles=faces,transform=xf,halfWidth=10.)
buf=np.full(shape,pitch*10,dtype='f4')
grid.copyToArray(buf)
print('Level set',buf.shape,buf.min(),buf.max())
np.save(f.with_suffix('.npy'),buf)

