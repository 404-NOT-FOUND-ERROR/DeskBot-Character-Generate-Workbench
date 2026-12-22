"""Independent measurement of a *visible* dark screen edge. It does not override a failed test."""
from measure import *
from scipy.stats import theilslopes
def estimate(folder):
    folder=Path(folder);record=read(folder/'preflight.json')
    results={}
    for k in ('left','right'):
        a=record['views'][k]
        raw=np.asarray(Image.open(folder/'views'/f'{k}.png').convert('RGB'))
        img=project_warp(raw,np.array(a['px_to_camera']))
        g=cv2.cvtColor(img,cv2.COLOR_RGB2GRAY)
        # Locate the side of the actual near-black glass, rather than the silhouette of the hood.
        y=(np.arange(SIZE)+.5-X0)*AXIS[k][1]/PPM
        z=(Z0-np.arange(SIZE)-.5)/PPM
        valid=((g<78)&(y[None,:]>1)&(y[None,:]<42)&(z[:,None]>51)&(z[:,None]<95)&(g>0))
        # One statistic per row, insensitive to variable edge width.
        rows=np.flatnonzero(valid.any(1))
        ys=np.array([np.median(y[valid[i]])for i in rows])
        if len(ys)<28:
            results[k]=dict(detected=False)
            continue
        vec=theilslopes(ys,z[rows])
        residual=ys-(vec.slope*z[rows]+vec.intercept)
        inliers=abs(residual)<1.5
        if inliers.sum()<28:
            results[k]=dict(detected=False)
            continue
        pred=CENTER[1]-(z[rows]-CENTER[2])*sn/cs
        gap=ys[inliers]-pred[inliers]
        results[k]=dict(detected=True,angle_deg=round(float(-np.degrees(np.arctan(vec.slope))),2),offset_y_mm=round(float(np.median(gap)),3),
                 spread_mm=round(float(np.percentile(abs(gap-np.median(gap)),90)),3),rows=int(inliers.sum()))
    v=[r['offset_y_mm']for r in results.values() if r['detected']]
    res=dict(view=results,estimate_y_mm=np.mean(v) if v else None,advisory_only=True,
        basis='以衣身投影中轴和桌面为基准，量取侧图露出的深色玻璃条。测不到时返回未知。偏差包括投影误差，不能当作打印公差。')
    dump(folder/'side-observation.json',res)
    print(folder.name,res['view'])
    return res
if __name__=='__main__':
    for folder in sys.argv[1:]:estimate(folder)
