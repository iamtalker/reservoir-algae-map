"""실측일 전후 하루 안의 위성 화소를 저수지 모양 안쪽에서 뽑는다."""
import json,csv,io,datetime as D,collections,sys,pickle,time,random
import numpy as np,rasterio
from concurrent.futures import ThreadPoolExecutor
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds,transform as wt
from rasterio.warp import transform_geom
from shapely.geometry import shape,Polygon,mapping,Point
from shapely.ops import unary_union,linemerge,polygonize
M=json.load(open('match.json',encoding='utf-8'))
E={e['type'][0]+str(e['id']):e for e in json.load(open('geom.json',encoding='utf-8'))['elements']}
def poly(e):
    if e['type']=='way': return Polygon([(p['lon'],p['lat']) for p in e['geometry']]).buffer(0)
    f=lambda role:unary_union(list(polygonize(linemerge([[(p['lon'],p['lat']) for p in m['geometry']] for m in e['members'] if m['type']=='way' and (m['role'] or 'outer')==role and m.get('geometry')])))) if any(m['type']=='way' and (m['role'] or 'outer')==role for m in e['members']) else Polygon()
    return f('outer').difference(f('inner'))
G={}
for c,m in M.items():
    try: G[c]=poly(E[m['id']])
    except Exception as x: print('모양 실패',m['name'],x)
I=[(shape(i['geometry']),D.date.fromisoformat(i['properties']['datetime'][:10]),i) for i in json.load(open('items25.json'))]
R=[r for r in csv.DictReader(io.StringIO(open('krc.csv','rb').read().decode('cp949'))) if r['시설코드'] in G and '2025-05'<=r['조사일자'][:7]<='2025-10' and r['클로로필에이'].strip()]
byday=collections.defaultdict(list)
for s,d,i in I: byday[d].append((s,i))
J=[]
for r in R:
    g=G[r['시설코드']];d=D.date.fromisoformat(r['조사일자']);best=[]
    for k in (0,1,-1):
        for s,i in byday[d+D.timedelta(k)]:
            if s.contains(g): best.append((abs(k),i['properties']['eo:cloud_cover'],i['id'],k,i))
    if best: b=min(best,key=lambda b:b[:3]);J.append((r,g,b[4],b[3]))
print('표본',len(R),'위성 짝',len(J),'초과',sum(float(j[0]['클로로필에이'])>35 for j in J),flush=True)
ENV=dict(AWS_NO_SIGN_REQUEST='YES',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_MAX_RETRY='4',GDAL_HTTP_TIMEOUT='30',CPL_VSIL_CURL_CACHE_SIZE='64000000')
Q=20;JJ=[]
for r,g,i,k in J:
    p=i['properties'];ep=p.get('proj:epsg') or int(p['proj:code'].split(':')[1]);u=shape(transform_geom('EPSG:4326',f'EPSG:{ep}',mapping(g)));b=u.bounds
    b=(np.floor(b[0]/Q)*Q-Q,np.floor(b[1]/Q)*Q-Q,np.ceil(b[2]/Q)*Q+Q,np.ceil(b[3]/Q)*Q+Q);sh=(int((b[3]-b[1])/Q),int((b[2]-b[0])/Q));t=rasterio.transform.from_origin(b[0],b[3],Q,Q)
    o=dict(code=r['시설코드'],name=M[r['시설코드']]['name'],date=r['조사일자'],dt=k,chl=float(r['클로로필에이']),ss=r['부유물질량'],id=i['id'],off=0 if p.get('earthsearch:boa_offset_applied') else 1000,ha=u.area/1e4,b=b,sh=sh,base=i['assets']['red']['href'].rsplit('/',1)[0])
    for bf in(0,-20,-40):
        z=u.buffer(bf);o[f'in{-bf}']=(~geometry_mask([mapping(z)],sh,t)) if not z.is_empty else np.zeros(sh,bool)
    JJ.append(o)
def scene(a):
    n,f,L=a;err=0
    try:
        with rasterio.Env(**ENV),rasterio.open(f"{L[0]['base']}/{f}.tif") as s:
            for o in L: o[n]=s.read(1,window=from_bounds(*o['b'],s.transform),out_shape=o['sh'],resampling=Resampling.nearest if n=='scl' else Resampling.average)
    except Exception as x: return f'{type(x).__name__} {f}'
def run(L,bands):
    g=collections.defaultdict(list)
    for o in L: g[o['id']].append(o)
    t=time.time();todo=[(n,f,v) for v in g.values() for n,f in bands.items()]
    with ThreadPoolExecutor(24) as ex: e=[x for x in ex.map(scene,todo) if x]
    print('영상',len(g),'열기',len(todo),'실패',len(e),e[:2],round(time.time()-t),'초',flush=True)
run(JJ,dict(scl='SCL'))
def clear(o):
    m=o['in20'];return 'scl' in o and m.sum()>=5 and np.isin(o['scl'][m],[4,5,6,7,2]).mean()>=.9
K=[o for o in JJ if clear(o)];print('5화소 이상',sum(o['in20'].sum()>=5 for o in JJ),'맑음',len(K),'초과',sum(o['chl']>35 for o in K),flush=True)
pickle.dump(K,open('clear.pkl','wb'))
run(K,dict(green='B03',red='B04',re1='B05',re2='B06',nir='B8A',swir='B11'))
P=[o for o in K if all(b in o for b in('green','red','re1','re2','nir','swir'))];pickle.dump(P,open('pairs.pkl','wb'));print('완성',len(P))
