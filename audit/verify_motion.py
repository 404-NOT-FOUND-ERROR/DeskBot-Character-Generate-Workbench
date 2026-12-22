"""Validate exact frame count, frame order, dimensions, colour and alignment before publishing."""
from pathlib import Path
import sys,json,os,hashlib
here=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(here))
from studio.common import ROOT,read,digest,dump,atomic
import numpy as np
import cv2
cv2.setNumThreads(1)

def check(proof=False):
    src=ROOT/'.cache/motion';dest=ROOT/'release/Dawn-motion.mp4'
    f=ROOT/'runs/dawn-06/four/shell'
    target=ROOT/'audit/motion.json'
    if '--rain' in sys.argv:
        src=ROOT/'.cache/rain-motion';dest=ROOT/'release/Rain-motion.mp4'
        f=ROOT/'runs/rain-01-fit/four/shell'
        target=ROOT/'audit/rain-motion.json'
    p=read(src/'motion-parameters.json')
    sc=read(f/'scene_check.json')
    assert sc['alignment_ok'] and sc['assembly_sha256']==p['scene_sha256']==digest(f/'assembly.blend')
    assert p['start']==1 and p['end']==230 and p['fps']==24
    movie=src/('proof.mp4' if proof else dest.name)
    size=880 if proof else p['resolution']
    frames=[1,30,153,230] if proof else list(range(1,231))
    cap=cv2.VideoCapture(str(movie))
    assert cap.isOpened()
    rate=cap.get(cv2.CAP_PROP_FPS)
    assert rate==p['fps'] and cap.get(cv2.CAP_PROP_FRAME_COUNT)==len(frames)
    codec=int(cap.get(cv2.CAP_PROP_FOURCC)).to_bytes(4,'little').decode('ascii')
    assert codec.lower() in ('avc1','h264')
    ma=[];token=hashlib.sha256()
    errors={}
    step=[]
    previous=None
    for i in frames:
        ok,bgr=cap.read()
        assert ok and bgr.shape==(size,size,3)
        img=src/(('test' if proof else 'shot')+f'-{i:04d}.png')
        orig=cv2.imread(str(img),cv2.IMREAD_COLOR)
        assert orig.shape==bgr.shape
        token.update(bytes.fromhex(digest(img)))
        score=float(cv2.absdiff(orig,bgr).mean())
        ma.append(score)
        assert score<5.0,(i,score)
        if i==1:first=bgr
        if previous is not None:step.append(float(cv2.absdiff(previous,bgr).mean()))
        if i in [1,30,60,100,118,143,153,175,195,220,230]:
            errors[i]=round(score,5)
        previous=bgr
    assert not cap.read()[0]
    cap.release()
    distance=float(cv2.absdiff(first,bgr).mean())
    assert distance>4
    result=dict(**p,format='mp4',fourcc=codec,mp4_sha256=digest(movie),duration_seconds=len(frames)/rate,
        frames_read=len(frames),frame_sequence_sha256=token.hexdigest(),
        mean_abs_error_to_corresponding_png_0_255=round(float(np.mean(ma)),5),worst_abs_frame_mean=round(max(ma),5),
        sample_frames=errors,first_last_distance=round(distance,4),max_mean_between_neighbors=round(max(step),4),
        test='Blender 直接渲染装配帧，依次回读编码后的 MP4。逐帧验证尺寸并比较对应 PNG，误差单位为 8 位通道值。这是几何演示，不是对实际运动范围的测量。')
    print('decoded',codec,len(frames),rate,'Hz',size,'px','mean',round(float(np.mean(ma)),3),'max',round(max(ma),3),movie.stat().st_size,flush=True)
    if not proof:
        assert max(step)<12 and (np.array(step)>.1).sum()>120
        atomic(dest,movie.read_bytes())
        assert result['mp4_sha256']==digest(dest)
        dump(target,result)
if __name__=='__main__':check('--proof' in sys.argv)
