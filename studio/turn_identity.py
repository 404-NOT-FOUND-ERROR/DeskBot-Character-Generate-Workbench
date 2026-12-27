"""Lab-space palette coverage and optional one-sided landmark contracts.
The tests deliberately do not pretend to recognize objects or judge artistic quality.
"""
from studio.turnaround import *
from functools import lru_cache

def atlas(a):
    h,s,v=cv2.cvtColor(a,cv2.COLOR_RGB2HSV).transpose(2,0,1)
    return h,s,v

def ink(a):
    h,s,v=atlas(a)
    return (v>90)&((s>25)|(v<208))&(a.min(axis=2)<225)

def score_palette(a,bs,upper):
    # Measure colour coverage between the oblique intent and the two visible sides.
    # Compare saturation and hue without demanding identical self-shading.
    def points(rgb,cut):
        m=ink(rgb); y=round(len(rgb)*cut)
        if upper:m[y:]=False
        else:m[:y]=False
        c=cv2.cvtColor(rgb,cv2.COLOR_RGB2LAB)[m]
        if len(c)<150:raise Reject('角色色块不足，无法比较斜侧意向和四视图。')
        return c[::max(len(c)//2800,1)].astype('f4')*[.12,1,1]
    from scipy.spatial import cKDTree
    p=points(a,.616)
    q=np.concatenate([points(b,.6486) for b in bs],axis=0)
    return [rnd(np.mean(cKDTree(d).query(c)[0]<10)*100) for c,d in [(p,q),(q,p)]]

def markers(img,rule):
    """Record geometry of dominant connected saturated accents in normalized cells."""
    h,s,v=atlas(img)
    lo,hi=rule['hsv']
    m=(lo[0]<=h)&(h<=hi[0])&(lo[1]<=s)&(s<=hi[1])&(lo[2]<=v)&(v<=hi[2])
    band=rule['height_band']
    y=np.arange(len(img))/len(img)
    m&=((y>band[0])&(y<band[1]))[:,None]
    _,l,st,c=cv2.connectedComponentsWithStats(np.uint8(m))
    return [dict(x=rnd(c[i,0]/len(img)),y=rnd(c[i,1]/len(img)),pct=rnd(100*st[i,4]/m.size),
                 box=(st[i,:4]/len(img)).round(5).tolist())
        for i in 1+np.argsort(-st[1:,4]) if st[i,4]>=.01*m.size*rule['pct_min']]

def check_identity(oblique,sheet,contract):
    hero=np.array(Image.open(oblique).convert('RGB'))
    views=boxes(sheet)
    errors=[];points=[];coverage={}
    for key,upper in [('head',True),('body',False)]:
        coverage[key]=score_palette(hero,[views['front'],views['left']],upper)
        fail(min(coverage[key])>=80,errors,('头部' if upper else '衣身')+'与右前意向的主要配色不匹配。')
    for rule in contract:
        row={'name':rule['name'],'hits':{}}
        for key,region in rule['observe'].items():
            marks=markers(hero if key=='intent' else views[key],rule)
            row['hits'][key]=marks
            tag='右前意向' if key=='intent' else LABEL[key]
            ok=not marks if not region else bool(marks and region[0]<=marks[0]['x']<=region[1])
            fail(ok,errors,tag+'的「'+rule['name']+'」标记缺失、重复到另一侧或方向不符。')
        points.append(row)
    auto=None
    if not contract:
        from studio.turn_marks import locate
        auto=locate(hero,views)
        errors.extend(auto['errors'])
    return dict(passed=not errors,errors=errors,coverage_pct=coverage,points=points,automatic=auto,
      references=[digest(oblique),digest(sheet)],contract_sha256=signature(contract),type='color_region_not_semantic')

def gate(src,oblique,dst,rules=None,*,hero=None):
    """Accept only the hash-linked derivative of an approved, current 45-degree source."""
    dst=Path(dst);dst.mkdir(parents=True,exist_ok=True)
    result=dict(passed=False,route='intent',errors=[],version=policy,physical_verified=False,external_dispatch=False)
    out=dst/'gate.json'
    dump(out,result)
    try:
        item=intent_window.check(oblique)
        result['intent']=item
        if not item['passed'] or item['joint']['review'] or item['sha256']==item['reference_sha256']:
            raise Reject('先解决 45° 意向的窗沿、转缝或底图问题。')
        if hero is not None:
            # The pre-generated derivative also has to match a fresh deterministic material pass.
            proj=dst/'intent-proof.png'
            intent_window.compose([dict(raw=oblique,report=item,dst=proj)])
            if digest(proj)!=digest(hero):raise Reject('选定的意向与原稿不一致。')
        else:
            hero=dst/'intent-proof.png'
            intent_window.compose([dict(raw=oblique,report=item,dst=hero)])
        result['hero_sha256']=digest(hero)
        result['route']='redraw'
        r=review(src,dst);result['turn']=r
        if r['errors']:result['errors']+=r['errors'];return result
        if not r['passed']:raise Reject('四面原稿复核未完成。')
        plate=dst/r['output']
        ident=check_identity(hero,plate,rules or [])
        result['identity']=ident
        if not ident['passed']:result['errors']+=ident['errors'];return result
        # Original engine measurement is a second independent check at the registered pose.
        from paper07 import measure_views
        import view_order
        aux=dst/'measure'
        report=view_order.guard(aux,measure_views(plate,aux,True))
        result['secondary']={'passed':report['passed'],'issues':report['errors'],'match':report['opposed_iou']}
        if not report['passed']:result['errors']+=report['errors'];return result
        if digest(src)!=r['sha256'] or digest(plate)!=r['render']['sha256']:raise Reject('输入变化，请重新检查。')
        result.update(passed=True,source=digest(src),ready=digest(plate),route='model',output=plate.name)
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        result['errors'].append(str(exc))
    finally:
        dump(out,result)
        if result['passed']:
            atomic(dst/'next.txt','二维检查通过。以同一版本的四格和右前意向为准，禁止用混合版本。')
        else:
            atomic(dst/'next.txt','\n'.join(result['errors']))
    return result
