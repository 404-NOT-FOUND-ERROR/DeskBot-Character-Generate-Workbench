"""Hardware map from the actual final nominal seam and panel projections, in millimetres."""
from studio.solid import *
def outlines(section,xfactor,ox,oz):
    out=[]
    for p in section.simplify(.055).to_polygons():
        r=np.array(p)
        if len(r)<3 or np.max(np.ptp(r,axis=0))<.25:continue
        pts=np.c_[r[:,0]*xfactor+ox,r[:,1]*abs(xfactor)+oz]
        out.append('M'+' '.join('%.2f,%.2f'%tuple(a) for a in pts)+'Z')
    return ''.join(out)
def diagram(F=None,target=None):
    if F is None:F=ROOT/'runs/dawn-06/four/shell'
    F=Path(F)
    data=read(F/'report.json')
    low,high=read(F/'manifest.json')['bounds']
    scale=min(5.,270/max(-low[0],high[0]),680/high[2])
    r=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1180 928" font-family="Microsoft YaHei, PingFang SC, sans-serif"><rect width="1180" height="928" rx="20" fill="#f3f3eb"/>']
    def txt(x,y,value,size=15,color='#103a38',weight=500,anchor='middle'):
        r.append(f'<text text-anchor="{anchor}" x="{x:.2f}" y="{y:.2f}" fill="{color}" font-size="{size}" font-weight="{weight}">{value}</text>')
    def dot(x,y,radius,color,edge='#fff',width=1.4):
        r.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius}" stroke="{edge}" stroke-width="{width}" fill="{color}"/>')
    for y in [69,605,867]:
        r.append(f'<path d="M32 {y}H1148" stroke="#c0d1c8"/>')
    r.append('<path d="M590 18V849" stroke="#c0d1c8"/>')
    for j,(side,s,ox) in enumerate([('front',1,295),('back',-1,885)]):
        txt(ox,42,'前片内侧    ·    从后往前看' if s==1 else '后片内侧    ·    从前往后看',22,weight=700)
        for g,oz,idx in [('head',770-42*(5-scale),1),('body',841,5)]:
            t='头套' if g=='head' else '衣身'
            fast=data['joins'][g]['fasteners']
            m=manifold(open_np(F/f'{g}_{side}.npz')).rotate([90,0,0])
            silhouette=outlines(m.project(),scale*s,ox,oz)
            ring=outlines(m.slice(.17*s),scale*s,ox,oz)
            r.append(f'<path fill="#fffefa" stroke="#8daba7" d="{silhouette}" fill-rule="evenodd" stroke-linejoin="round" stroke-width="1.35"/>')
            r.append(f'<path fill="#cddfd9" stroke="#72918b" d="{ring}" fill-rule="evenodd" stroke-linejoin="round" stroke-width="1.3"/>')
            for i,(x,_,z) in enumerate(fast['latch_centers']):
                X=ox+scale*x*s;Y=oz-scale*z
                dot(X,Y,10.4,'#1a615f')
                txt(X,Y+4.7,str(idx+i),13,'#fff',700)
            for (x,_,z),diameter in zip(fast['pin_centers'],fast['pin_diameters']):
                X=ox+scale*x*s;Y=oz-scale*z
                v=1 if x*s>0 else -1
                dot(X,Y,diameter*2.5,'#e99f36')
                r.append(f'<path d="M{X+v*6:.2f} {Y:.2f}h{v*49}" stroke="#8d621b" stroke-width="1.5"/>')
                txt(X+v*59,Y+5.5,f'Ø{diameter:.1f}',16,'#704709',700,'start' if v>0 else 'end')
            if g=='body' and s==1:
                for marker in data['front']['pockets']:
                    x,_,z=marker['reference_face']
                    X=ox+scale*x;Y=oz-scale*z
                    dot(X,Y,8,'#dc6838');txt(X+18,Y+5,'I'+str(marker['index']),15,'#a7451c',700,'start')
            txt(ox-257,102 if g=='head' else 635,t+' · '+('前' if s==1 else '后')+'片',16,'#446763',650,'start')
    for x,col,label in [(85,'#1a615f','1–8  同编号成对，异极相向'),(478,'#e99f36','销仅固定在后片，前片可拔开'),(792,'#dc6838','I1 / I2  内嵌识别磁铁')]:
        dot(x,899,9,col);txt(x+17,905,label,17,'#20423f',600,'start')
    r.append('</svg>')
    return atomic(target or ROOT/'release/images/map.svg',''.join(r))
if __name__=='__main__':diagram()
