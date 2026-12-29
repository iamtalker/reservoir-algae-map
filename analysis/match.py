"""농어촌공사 실측 저수지를 오픈스트리트맵의 저수지와 이름, 읍면동으로 짝짓는다.
사용: work 폴더 안에서 python ../analysis/match.py adm.geojson
입력: osm.json(Overpass 결과), krc.csv(공공데이터포털 15037764), adm.geojson(admdongkor)"""
import json,csv,io,re,collections,sys
from shapely.geometry import shape,Point
from shapely.strtree import STRtree
adm=json.load(open(sys.argv[1],encoding='utf-8'))['features'];G=[shape(f['geometry']) for f in adm];T=STRtree(G)
def place(lon,lat):
    p=Point(lon,lat)
    for i in T.query(p):
        if G[i].contains(p): return adm[i]['properties']
def norm(n): return re.sub(r'(저수지|소류지|방죽|지|제|못|호)$','',re.sub(r'\(.*?\)|\s|\d+$','',n)) or n
E=[x for x in json.load(open('osm.json',encoding='utf-8'))['elements'] if x['tags'].get('water') not in('river','stream','canal','wastewater','basin','moat','fountain')]
O=collections.defaultdict(list);W=[]
import math
for x in E:
    b=x['bounds'];lon,lat=(b['minlon']+b['maxlon'])/2,(b['minlat']+b['maxlat'])/2
    a=place(lon,lat)
    if not a: continue
    w=(b['maxlon']-b['minlon'])*111320*math.cos(math.radians(lat));h=(b['maxlat']-b['minlat'])*110950
    o=dict(id=x['type'][0]+str(x['id']),name=x['tags'].get('name',''),lon=lon,lat=lat,box=round(w*h/1e4,2),adm=a['adm_nm'],kind=x['tags'].get('water','-'));W.append(o)
    if o['name']: O[norm(o['name'])].append(o)
print('물',len(W),'상자 1ha+',sum(o['box']>=1 for o in W),'3ha+',sum(o['box']>=3 for o in W))
R=list(csv.DictReader(io.StringIO(open('krc.csv','rb').read().decode('cp949'))))
F={}
for r in R: F.setdefault(r['시설코드'],r)
M={};st=collections.Counter()
SG={'전라북도':'전북특별자치도','강원도':'강원특별자치도'}
for c,r in F.items():
    t=r['주소'].split();em=[k for k in t if re.search('[읍면동]$',k)];sg=[k for k in t if re.search('[시군구]$',k)]
    cand=[o for o in O.get(norm(r['시설명']),[]) if any(s in o['adm'].split() or s in o['adm'] for s in sg[-1:])]
    ex=[o for o in cand if em and em[0] in o['adm']]
    use=ex or (cand if len(cand)==1 else [])
    if len({o['id'] for o in use})>1:
        use=sorted(use,key=lambda o:-o['box']); use=use[:1] if use[0]['box']>5*use[1]['box'] else []
        st['여럿']+=not use
    if use: M[c]=dict(use[0],krc=r['시설명'],addr=r['주소'],exact=bool(ex));st['읍면일치' if ex else '시군만']+=1
    else: st['없음']+=1
print(st,'짝 상자 넓이 3ha+',sum(m['box']>=3 for m in M.values()))
json.dump(M,open('match.json','w',encoding='utf-8'),ensure_ascii=False);json.dump(W,open('water.json','w',encoding='utf-8'),ensure_ascii=False)
v=[float(r['클로로필에이'] or 0) for r in R if r['시설코드'] in M and '2025-05'<=r['조사일자'][:7]<='2025-10'];print('짝지은 5~10월 표본',len(v),'35 초과',sum(x>35 for x in v),'70 이상',sum(x>=70 for x in v))
print([(m['krc'],m['name'],m['adm'],m['addr']) for m in list(M.values())[::120]])
