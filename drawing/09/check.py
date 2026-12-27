"""Read-only comparison of 2-D concept PNGs with the S17 projection. No image writes."""
from pathlib import Path
from hashlib import sha256
import json
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "08"
read = lambda p: json.loads(p.read_text(encoding="utf-8"))
JOB = read(REF/"request.json")
R = JOB["registration"]
SRC = read(REF/"source.json")
BEZEL = np.array(read(REF/R["front_contour"])["points_px"])
CX, CY = R["glass_center_front_px"]
RX, RY = np.array(SRC["glass_diameters_front_px"])/2
SLOPE = np.tan(np.deg2rad(R["tilt_deg"]))
GAP = np.mean(R["seam_y_px"])
MIC = np.array(sorted(R["microphone_centres_px"]))
BASE = REF/JOB["images"][0]
assert sha256(BASE.read_bytes()).hexdigest() == JOB["sha256"]
assert R["front_reference"] == "outer_bezel" and BEZEL.shape == (1152,2)
assert np.allclose(np.ptp(BEZEL, axis=0),R["outer_bezel_span_px"])

def seam(tile):
    n = tile.shape[0]
    mid = tile[:,round(n*.42):round(n*.58)].min(2)
    a, b = round(n*.61), round(n*.69)
    sky = (mid[a:b]>210).mean(1)
    if sky.max() < .92: raise ValueError("No clean central head/base separation")
    hits = np.flatnonzero(sky>=.92) + a
    groups = np.split(hits,np.flatnonzero(np.diff(hits)>1)+1)
    rows = min(groups,key=lambda g:abs(g.mean()-GAP*n/R["cell_px"]))
    if np.ptp(rows)>n*.02: raise ValueError("Ambiguous seam")
    return float(rows.mean()+.5)

def probe(file):
    buf = file.read_bytes()
    rgb = cv2.imdecode(np.frombuffer(buf,np.uint8),cv2.IMREAD_COLOR)
    h,w,_=rgb.shape
    assert w==2*h
    # A square viewport always represents the same physical field as the native 912px tile.
    # Use translations only after normalizing canvas resolution. Never enlarge a shrunken window.
    s = h / R["cell_px"]
    front, side = rgb[:,:h],rgb[:,h:]
    y0,y1 = seam(front),seam(side)
    yy0,yy1 = y0+s*(CY-GAP),y1+s*(CY-GAP)
    neutral = (rgb.max(2)<68)&(np.ptp(rgb,axis=2)<26)
    _,labels,stats,_=cv2.connectedComponentsWithStats(neutral[:,:h].astype(np.uint8))
    k=1+np.argmax(stats[1:,4])
    win=labels==k
    if stats[k,4]<.035*h*h: raise ValueError("No dominant blank glass")
    rows=np.arange(round(yy0-.12*RY*s),round(yy0+.12*RY*s))
    left=np.argmax(win[rows],axis=1)
    right=h-np.argmax(win[rows,::-1],axis=1)
    x0=float(np.median((left+right)/2))
    drift=100*(np.median(right-left)/(s*R["outer_bezel_span_px"][0])-1)
    # Sample the straight part below the fringe. The line is fixed at the real S17 angle.
    rows=np.arange(round(yy1+.02*RY*s),round(yy1+.88*RY*s))
    dark=neutral[rows,h:]
    if file==BASE:
        x1=R["glass_center_profile_px"][0]
    else:
        valid=dark.any(1)
        if valid.mean()<.85: raise ValueError("Missing glass plane")
        edge=w-np.argmax(dark[:,::-1],axis=1)
        x1=float(np.median((edge-SLOPE*(rows+.5-yy1))[valid]))
    px,py=(np.arange(h)+.5-x0)/s,(np.arange(h)+.5-yy0)/s
    # Only the upper half of the real glass can count as forehead overlap.
    # Express it as a share of the entire glass, excluding the bezel.
    oval=(px[None,:]/RX)**2 + (py[:,None]/RY)**2<=1
    upper=oval & (py[:,None]<0)
    miss=upper & ~win
    ratio=100*miss.sum()/oval.sum()
    # Small registration shifts are a sensitivity test only, not a confidence interval.
    tests=[]
    for dx in [-3,0,3]:
        for dy in [-3,0,3]:
            test=((px[None,:]-dx/s)/RX)**2 + ((py[:,None]-dy/s)/RY)**2<=1
            tests.append(100*(test & (py[:,None]<dy/s) & ~win).sum()/test.sum())
    # 1mm discs are only landmark probes, NOT the aperture diameters or acoustic clearance.
    samples=[]
    for mx,my in MIC:
        # px and py are expressed in native reference pixels, not millimetres.
        disk=(px[None,:]-(mx-CX))**2 + (py[:,None]-(my-CY))**2<=R['px_per_mm']**2
        samples.append(round(float(win[disk].mean()),3))
    # Largest forward distance of the side silhouette in a band near the nominal upper rim.
    # Only screen-normalized comparisons in an orthographic sketch, no physical depth claim.
    yc=yy1-RY*s
    band=np.arange(round(yc-60*s),round(yc+60*s))
    sil=side[band].min(2)<215
    xs=w-np.argmax(sil[:,::-1],axis=1)
    ahead=xs-(x1+SLOPE*(band+.5-yy1))
    if not sil.any(): raise ValueError("No forehead silhouette")
    ahead[~sil.any(axis=1)]=-np.inf
    i=np.argmax(ahead)
    fwd=100*ahead[i]/(s*R["outer_bezel_span_px"][0])
    return dict(size=[w,h],sha256=sha256(buf).hexdigest(),seam=[round(y0,2),round(y1,2)],
                origin=[[round(x0,2),round(yy0,2)],[round(x1,2),round(yy1,2)]],
                upper_overlap_pct=round(float(ratio),2),window_width_offset_pct=round(float(drift),1),
                overlap_sensitivity_3px=[round(float(x),2) for x in (min(tests),max(tests))],
                mic_probe_radius_mm=1.0,mic_dark_fraction_left_right=samples,front_extension_pct_of_window_width=round(float(fwd),1),
                side_tip=[int(xs[i]),int(band[i])])

if __name__=="__main__":
    records={"s17":probe(BASE)}
    native=records["s17"]
    assert native["upper_overlap_pct"]==0 and abs(native["window_width_offset_pct"])<.5
    # The 1 mm neighborhood extends past the narrow rim. Cross-check the true aperture separately.
    assert native["mic_dark_fraction_left_right"]==[.973,.991] and np.max(abs(np.array(native["origin"][0])-[CX,CY]))<.5
    for key, item in read(HERE/"concepts.json").items():
        assert all((HERE/p).exists() for p in item["refs"])
        assert "../08/feed/S17-front-profile.png" in item["refs"]
        m=records[key]=probe(HERE/"raw"/(key+".png"))
        print(key, m["upper_overlap_pct"],m["window_width_offset_pct"],m["mic_dark_fraction_left_right"],m["front_extension_pct_of_window_width"])
    (HERE/"review.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
