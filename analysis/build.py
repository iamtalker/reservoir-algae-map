"""관측을 저수지별로 모아 웹 지도 자료를 만든다. 사용: python analysis/build.py work
observe.py를 지역별로 나눠 돌린 결과(obs_*.json)를 모두 합친다."""
import collections, csv, glob, io, json, os, re, sys
from shapely import STRtree
from shapely.geometry import LineString, MultiPoint
from common import KINDS

LABELS = {'A': '높음 (여러 날)', 'B': '높음 (하루)', 'C': '중간', 'D': '낮음', 'P': '식물로 덮임', 'N': '판정 못 함'}


def status(kinds):
    """여러 날의 구분을 하나로 모은다. 두 날 이상 '높음'이면 반복으로 본다."""
    seen = [k for k in kinds if k != 9]
    high, plant = seen.count(1), seen.count(4)
    if not seen:
        return 'N'
    if high >= 2:
        return 'A'
    if plant * 2 >= len(seen):
        return 'P'
    return 'B' if high else 'C' if 2 in seen else 'D'


def is_reservoir(name, tags):
    """염전, 양식장, 정체를 알 수 없는 물은 뺀다. 저수지로 분류됐거나 이름으로 알 수 있는 곳만 남긴다."""
    if tags.get('landuse') in ('aquaculture', 'salt_pond') or tags.get('water') in ('salt_pool', 'salt_pond', 'fishpond') or tags.get('tidal') == 'yes':
        return False
    return tags.get('water') == 'reservoir' or tags.get('landuse') == 'reservoir' or bool(re.search(r'(지|제|못|호|호수|방죽|방축|댐)$', re.sub(r'\(.*?\)|\s', '', name)))


if __name__ == '__main__':
    work = sys.argv[1]
    groups = sorted(os.path.basename(f)[4:-5] for f in glob.glob(work + '/obs_*.json'))
    regions = sorted(x for g in groups for x in g.split('_'))
    read = lambda kind: [x for g in groups for x in json.load(open(f'{work}/{kind}_{g}.json', encoding='utf-8'))]
    data = os.path.dirname(os.path.abspath(__file__)) + '/../data/'
    water = {w['id']: w for w in json.load(open(work + '/water.json', encoding='utf-8'))}
    tags = {e['type'][0] + str(e['id']): e['tags'] for e in json.load(open(work + '/osm.json', encoding='utf-8'))['elements']}
    ways = [LineString(p) for p in json.load(open(work + '/salt.json')) if len(p) > 1]
    tree = STRtree(ways)
    shapes = {e['type'][0] + str(e['id']): e for e in read('shapes')}
    def by_saltern(k):
        """염전이나 양식장에서 약 200 m 안에 있는가"""
        e = shapes[k]
        g = MultiPoint([(p['lon'], p['lat']) for m in [e, *e.get('members', [])] for p in m.get('geometry', [])])
        return len(tree.query(g, predicate='dwithin', distance=0.002)) > 0
    obs, ok = collections.defaultdict(list), {}
    for r in read('obs'):
        k, name = r['id'], water[r['id']]['name']
        if k not in ok:
            ok[k] = is_reservoir(name, tags[k]) and (bool(name) or not by_saltern(k))
        if ok[k]:
            obs[r['id']].append(r)
    print('본 물', len(ok), '저수지로 남긴 곳', sum(ok.values()))
    match = {m['id']: c for c, m in json.load(open(work + '/match.json', encoding='utf-8')).items()}
    lab = collections.defaultdict(list)
    for r in csv.DictReader(io.StringIO(open(work + '/krc.csv', 'rb').read().decode('cp949'))):
        if r['클로로필에이'].strip():
            lab[r['시설코드']].append((float(r['클로로필에이']), r['조사일자']))
    rows = []
    for k, v in obs.items():
        w = water[k]
        v.sort(key=lambda r: r['date'])
        best = max(lab.get(match.get(k), []), default=None)
        rows.append({'id': k, 'name': w['name'] or '이름 없음', 'adm': w['adm'], 'lat': round(w['lat'], 5), 'lon': round(w['lon'], 5), 'ha': round(max(r['pixels'] for r in v) * 0.04, 1),
                     's': status([r['kind'] for r in v]), 'obs': [[r['date'][5:], r['ndci'], r['kind']] for r in v], 'lab': best})
    rows.sort(key=lambda r: ('ABCPDN'.index(r['s']), r['name'] == '이름 없음', -sum(o[2] == 1 for o in r['obs']), -r['ha']))
    count = collections.Counter(r['s'] for r in rows)
    # 다른 해끼리의 비교: 2026년 위성 구분별로 2025년 실측 최고값이 기준(35)을 넘은 저수지 수
    check = {s: [sum(r['s'] == s and r['lab'][0] > 35 for r in rows if r['lab']), sum(r['s'] == s for r in rows if r['lab'])] for s in LABELS}
    out = {'check2025': check, 'regions': regions, 'period': [min(r['date'] for v in obs.values() for r in v), max(r['date'] for v in obs.values() for r in v)], 'labels': LABELS,
           'count': {k: count[k] for k in LABELS}, 'linked': sum(r['lab'] is not None for r in rows), 'high_unlinked': sum(r['s'] in 'AB' and r['lab'] is None for r in rows), 'rows': rows}
    json.dump(out, open(data + 'map.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    with open(data + 'reservoirs.csv', 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['OSM번호', '이름', '행정구역', '위도', '경도', '안쪽넓이_ha', '2026여름_녹조가능성', '맑은날수', '높음날수', '날짜별_NDCI', '2025실측_최고엽록소a_mg_m3', '그날짜'])
        for r in rows:
            w.writerow([r['id'], r['name'], r['adm'], r['lat'], r['lon'], r['ha'], LABELS[r['s']], len(r['obs']), sum(o[2] == 1 for o in r['obs']),
                        ' '.join(f'{d}:{n}({KINDS[k]})' for d, n, k in r['obs']), *(r['lab'] or ['', ''])])
    print({LABELS[k]: n for k, n in out['count'].items()}, '전체', len(rows), '실측 연결', out['linked'], '높은데 연결 안 됨', out['high_unlinked'], out['period'], check)
