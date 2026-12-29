"""짝지은 저수지의 모양과 2025년 5~10월 위성 영상 목록을 받는다. work 폴더 안에서 실행한다."""
import json,urllib.request,datetime as D,sys
from concurrent.futures import ThreadPoolExecutor
def q(a):
    d0,d1=a;out=[];body={"collections":["sentinel-2-l2a"],"bbox":[125.9,33.9,129.7,38.5],"datetime":f"{d0}T00:00:00Z/{d1}T23:59:59Z","limit":200,"query":{"eo:cloud_cover":{"lt":85}},"fields":{"include":["id","geometry","properties.datetime","properties.proj:epsg","properties.proj:code","properties.eo:cloud_cover","properties.s2:processing_baseline","properties.earthsearch:boa_offset_applied","assets.red.href"]}}
    while True:
        r=json.load(urllib.request.urlopen(urllib.request.Request('https://earth-search.aws.element84.com/v1/search',json.dumps(body).encode(),{'Content-Type':'application/json'}),timeout=60))
        out+=r['features'];n=[l for l in r['links'] if l['rel']=='next']
        if not n: return out
        body=n[0]['body']
d=D.date(2025,5,1);P=[]
while d<=D.date(2025,10,31): P.append((d,min(d+D.timedelta(6),D.date(2025,10,31))));d+=D.timedelta(7)
with ThreadPoolExecutor(6) as ex: I=sum(ex.map(q,P),[])
json.dump(I,open('items25.json','w'));print(len(I),len({i['id'].split('_')[1] for i in I}),I[0]['properties'])

import json,urllib.request,urllib.parse
M=json.load(open('match.json',encoding='utf-8'));w=[m['id'][1:] for m in M.values() if m['id'][0]=='w'];r=[m['id'][1:] for m in M.values() if m['id'][0]=='r']
q=f"[out:json][timeout:90];(way(id:{','.join(w)});relation(id:{','.join(r)}););out geom;"
b=urllib.request.urlopen(urllib.request.Request('https://overpass-api.de/api/interpreter',urllib.parse.urlencode({'data':q}).encode(),{'User-Agent':'reservoir-research/0.1','Accept':'*/*'}),timeout=100).read()
open('geom.json','wb').write(b);print('모양',len(json.loads(b)['elements']))
