"""Read-only import for a textured GLB. Prove every retained triangle still has
the same three positions in the same order after stripping UV discontinuities."""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import trimesh as tm
from alignment import read_glb
from web_model import check_file
from studio.common import atomic,dump,digest,read
from studio.reprojection import mesh_stats
import tempfile

class GeometryReviewNeeded(ValueError):
    """Coincident seam joining alone cannot certify this surface."""

def weld(source,target):
    source=Path(source).resolve(strict=True)
    target=Path(target).resolve()
    if source==target or target.suffix.lower()!='.glb':
        raise ValueError('需要单独的 GLB 路径。')
    info=check_file(source)
    mesh=read_glb(source)
    verts=np.asarray(mesh.vertices)
    tri=np.asarray(mesh.faces)
    before=mesh_stats(mesh)
    # Keep the first occurrence so later registration stays reproducible.
    unique,first,inv=np.unique(verts,axis=0,return_index=True,return_inverse=True)
    order=np.argsort(first)
    pos=unique[order]
    mapping=np.argsort(order)[inv.ravel()]
    if not np.array_equal(pos[mapping],verts):raise ValueError('顶点位置变化。')
    faces=mapping[tri]
    valid=(np.diff(np.sort(faces,axis=1),axis=1)>0).all(axis=1)
    dropped=np.flatnonzero(~valid)
    if len(dropped):
        lines=verts[tri[dropped]]
        if np.any(np.cross(lines[:,1]-lines[:,0],lines[:,2]-lines[:,0])!=0):
            raise ValueError('拒绝删除有面积的三角面。')
    out=tm.Trimesh(pos,faces[valid],process=False)
    after=mesh_stats(out)
    if not (not after['open_edges'] and not after['nonmanifold_edge_count'] and
            out.is_watertight and out.is_winding_consistent and out.is_volume):
        raise GeometryReviewNeeded('同坐标顶点合并后仍有真实几何异常，请回看原模。')
    target.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        tmp=Path(td)/'joined.glb'
        tmp.write_bytes(out.export(file_type='glb'))
        actual=read_glb(tmp)
        target_info=check_file(tmp)
        if len(actual.faces)!=int(valid.sum()):raise ValueError('面数变化。')
        original=np.flatnonzero(valid)
        for idx in np.array_split(np.arange(len(actual.faces)),40):
            lhs=verts[tri[original[idx]]]
            rhs=actual.vertices[actual.faces[idx]]
            if not np.array_equal(lhs,rhs):raise GeometryReviewNeeded('导出后面的位置或绕序改变。')
        if digest(source)!=info['sha256']:raise ValueError('原文件在核验中发生变化。')
        if target.exists() and digest(target)!=target_info['sha256']:
            raise ValueError('目标已有其他原模。')
        if not target.exists():atomic(target,tmp.read_bytes())
    return dict(version=1,source=info['sha256'],result=target_info['sha256'],before=before,after=after,
        merge_count=len(verts)-len(pos),deleted_zero_area=len(dropped),zero_area_faces=dropped.tolist(),
        identical_retained_ordered_triangles=True,coordinate_tolerance=0.0,watertight=True,
        winding_consistent=True,geometry_only=True,unmodified_textured_original=True)

def receive(folder,src):
    """Stage one reviewed input without modifying the supplied GLB.

    Only join coincident seams when it results in a closed mesh with exactly
    the same ordered triangle positions. An actual hole stays visible to
    the ordinary projection/topology check for a localized revision.
    """
    folder=Path(folder)
    src=Path(src).resolve(strict=True)
    evidence=folder/'download.json'
    info=check_file(src)
    if (folder/'raw.inference.json').exists():
        raise ValueError('本任务已有本地原模，请新建编号导入网页模型。')
    if evidence.is_file():
        rec=read(evidence)
        if rec['original']!=info:raise ValueError('这份 GLB 与原先导入的文件不一致。')
        validate(folder,info['sha256'],require_raw=False)
        return folder/'geometry.glb' if rec['weld'] else src
    if (folder/'import.json').exists() or (folder/'raw.glb').exists():
        if digest(folder/'raw.glb')!=info['sha256']:raise ValueError('请保留已导入的原模。')
        return src
    before=mesh_stats(read_glb(src))
    record=None
    note='as_downloaded'
    prepared=src
    if before['open_edges'] or before['nonmanifold_edge_count']:
        folder.mkdir(exist_ok=True,parents=True)
        # A failed weld never writes a partial output to the job.
        try:
            record=weld(src,folder/'geometry.glb')
        except GeometryReviewNeeded:
            note='inspect_original'
        if record:
            note='coincident_vertices_only'
            prepared=folder/'geometry.glb'
            original=folder/'original.glb'
            if not original.exists():atomic(original,src.read_bytes())
            if check_file(original)!=info:raise ValueError('下载原件发生变化。')
    if digest(src)!=info['sha256']:raise ValueError('导入期间原模发生变化。')
    rec=dict(version=1,original=info,geometry=check_file(prepared),weld=record,method=note)
    dump(evidence,rec)
    return prepared

def validate(folder,expected,require_raw=True):
    """Check the operator-selected file and the geometry used by the fit independently."""
    folder=Path(folder)
    record=folder/'download.json'
    if not record.is_file():
        if not (folder/'raw.glb').exists() or digest(folder/'raw.glb')!=expected:
            raise ValueError('请提供同一份外部模型。')
        return
    receipt=read(record)
    original,geo=receipt['original'],receipt['geometry']
    if original['sha256']!=expected or receipt['version']!=1:
        raise ValueError('导入的模型与任务不匹配。')
    if require_raw and check_file(folder/'raw.glb')!=geo:
        raise ValueError('装配使用的原模已变化。')
    trace=receipt['weld']
    if trace:
        if not (trace['source']==expected and trace['result']==geo['sha256'] and
            trace['identical_retained_ordered_triangles'] and trace['coordinate_tolerance']==0 and
            trace['watertight'] and trace['winding_consistent'] and
            check_file(folder/'original.glb')==original and check_file(folder/'geometry.glb')==geo):
            raise ValueError('请核对贴图原件和几何副本。')
    elif original!=geo:
        raise ValueError('原件与装配输入不符。')

if __name__=='__main__':
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument('source',type=Path)
    cmd.add_argument('target',type=Path)
    args=cmd.parse_args()
    record=weld(args.source,args.target)
    dump(args.target.with_suffix('.weld.json'),record)
    print(record)
