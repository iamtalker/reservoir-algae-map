"""한국의 물 이름과 위치를 오픈스트리트맵에서 받는다. work 폴더 안에서 실행한다."""
import urllib.request,urllib.parse,json,collections
q='''[out:json][timeout:100];area["ISO3166-1"="KR"][admin_level=2]->.a;(way["natural"="water"](area.a);relation["natural"="water"](area.a);way["landuse"="reservoir"](area.a););out tags center bb;'''
r=urllib.request.Request('https://overpass-api.de/api/interpreter',urllib.parse.urlencode({'data':q}).encode(),{'User-Agent':'reservoir-research/0.1','Accept':'*/*'})
b=urllib.request.urlopen(r,timeout=110).read();open('osm.json','wb').write(b)
e=json.loads(b)['elements'];print(len(e),collections.Counter(x['tags'].get('water','-') for x in e).most_common(8),'이름',sum('name' in x['tags'] for x in e))

# 염전과 양식장: 옆에 붙은 이름 없는 물은 농업용 저수지가 아닐 가능성이 크다
q='[out:json][timeout:100];area["ISO3166-1"="KR"][admin_level=2]->.a;nwr["landuse"~"^(salt_pond|aquaculture)$"](area.a);out geom;'
r=urllib.request.Request('https://overpass-api.de/api/interpreter',urllib.parse.urlencode({'data':q}).encode(),{'User-Agent':'reservoir-research/0.1','Accept':'*/*'})
e=json.loads(urllib.request.urlopen(r,timeout=110).read())['elements'];P=[]
for x in e:
    for g in [x.get('geometry')]+[m.get('geometry') for m in x.get('members',[])]:
        if g: P.append([[p['lon'],p['lat']] for p in g])
json.dump(P,open('salt.json','w'));print('염전·양식장',len(P))
