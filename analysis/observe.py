"""여름 위성 영상에서 저수지마다 값을 뽑는다. 사용: python analysis/observe.py work <시도 이름> [<시도 이름> ...]
work에는 prepare 단계에서 만든 water.json(저수지 목록)이 있어야 한다."""
import collections, json, os, pickle, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom
from shapely.geometry import LineString, Polygon, mapping, shape
from shapely.ops import linemerge, polygonize, unary_union
from common import *

START, END, PER_TILE = '2026-07-01', '2026-09-30', 5
ENV = dict(AWS_NO_SIGN_REQUEST='YES', GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_MAX_RETRY='4', GDAL_HTTP_TIMEOUT='60', CPL_VSIL_CURL_CHUNK_SIZE='1048576')
work, regions = sys.argv[1], sys.argv[2:]


def post(url, data, **head):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, data, {'User-Agent': 'reservoir-research/0.1', 'Accept': '*/*', **head}), timeout=150))


def outline(e):
    if e['type'] == 'way':
        return Polygon([(p['lon'], p['lat']) for p in e['geometry']]).buffer(0)
    def ring(role):
        lines = [LineString([(p['lon'], p['lat']) for p in m['geometry']]) for m in e['members'] if m['type'] == 'way' and (m['role'] or 'outer') == role and m.get('geometry')]
        return unary_union(list(polygonize(linemerge(lines) if len(lines) > 1 else lines))) if lines else Polygon()
    return ring('outer').difference(ring('inner'))


water = {w['id']: w for w in json.load(open(work + '/water.json', encoding='utf-8')) if w['adm'].split()[0] in regions and w['box'] >= 2}
shapes = work + '/shapes_' + '_'.join(regions) + '.json'
if not os.path.exists(shapes):
    ids = lambda t: ','.join(i[1:] for i in water if i[0] == t)
    q = f"[out:json][timeout:140];(way(id:{ids('w')});relation(id:{ids('r') or 0}););out geom;"
    d = post('https://overpass-api.de/api/interpreter', urllib.parse.urlencode({'data': q}).encode())
    json.dump(d['elements'], open(shapes, 'w'))
G = {}
for e in json.load(open(shapes)):
    try:
        g = outline(e)
        if not g.is_empty:
            G[e['type'][0] + str(e['id'])] = g
    except Exception as x:
        print('모양을 만들지 못함', e['id'], type(x).__name__)
box = unary_union([g.envelope for g in G.values()]).bounds
body = {'collections': ['sentinel-2-l2a'], 'bbox': list(box), 'datetime': f'{START}T00:00:00Z/{END}T23:59:59Z', 'limit': 200, 'query': {'eo:cloud_cover': {'lt': 60}}}
items = []
while body:
    r = post('https://earth-search.aws.element84.com/v1/search', json.dumps(body).encode(), **{'Content-Type': 'application/json'})
    items += r['features']
    body = next((l['body'] for l in r['links'] if l['rel'] == 'next'), None)
tiles = collections.defaultdict(list)
for i in items:
    tiles[i['id'].split('_')[1]].append(i)
print('저수지 모양', len(G), '영상', len(items), {t: len(v) for t, v in tiles.items()}, flush=True)

# 타일마다 구름이 적은 영상을 고르고, 저수지는 온전히 담긴 타일 하나에서만 본다
left, jobs = set(G), []
for t, v in sorted(tiles.items(), key=lambda kv: -len(kv[1])):
    foot = unary_union([shape(i['geometry']) for i in v])
    mine = [k for k in left if foot.contains(G[k])]
    if mine:
        left -= set(mine)
        seen, chosen = set(), []
        for i in sorted(v, key=lambda i: i['properties']['eo:cloud_cover'] + i['properties'].get('s2:nodata_pixel_percentage', 0) / 2):
            day = i['properties']['datetime'][:10]
            if day not in seen and len(chosen) < PER_TILE:
                seen.add(day)
                chosen.append(i)
        jobs += [(i, mine) for i in chosen]
print('영상', len(jobs), '장, 담기지 않은 저수지', len(left), flush=True)


def grid(url):
    with rasterio.Env(**ENV), rasterio.open(url) as s:
        return s.transform, s.crs.to_epsg()


BLOCK = 512
blocks = ThreadPoolExecutor(16)


def band(url, wins, kind=Resampling.average):
    """저수지가 있는 구역만 20 m 격자로 읽는다. 나머지는 0(자료 없음)으로 둔다."""
    out = np.zeros((5490, 5490), 'uint16')
    need = sorted({(r, c) for w in wins for r in range(w[0].start // BLOCK, (w[0].stop - 1) // BLOCK + 1) for c in range(w[1].start // BLOCK, (w[1].stop - 1) // BLOCK + 1)})
    def part(cells):
        with rasterio.Env(**ENV), rasterio.open(url) as s:
            f = s.width // 5490
            for r, c in cells:
                h, w = min(BLOCK, 5490 - r * BLOCK), min(BLOCK, 5490 - c * BLOCK)
                out[r * BLOCK:r * BLOCK + h, c * BLOCK:c * BLOCK + w] = s.read(1, window=rasterio.windows.Window(c * BLOCK * f, r * BLOCK * f, w * f, h * f), out_shape=(h, w), resampling=kind)
    n = min(6, len(need))
    list(blocks.map(part, [need[k::n] for k in range(n)])) if n else None
    return out


def scene(job):
    i, mine = job
    path = f"{work}/obs_{i['id']}.pkl"
    if os.path.exists(path):
        old = pickle.load(open(path, 'rb'))
        if set(old['ids']) == set(mine):
            return old['rows']
    t0, base = time.time(), i['assets']['red']['href'].rsplit('/', 1)[0]
    offset = 0 if i['properties'].get('earthsearch:boa_offset_applied') else 1000
    T, epsg = grid(base + '/SCL.tif')
    spots, todo = [], []
    for k in mine:
        u = shape(transform_geom('EPSG:4326', f'EPSG:{epsg}', mapping(G[k])))
        x0, y0, x1, y1 = u.bounds
        c0, c1, r0, r1 = int((x0 - T.c) // 20), int((x1 - T.c) // 20) + 1, int((T.f - y1) // 20), int((T.f - y0) // 20) + 1
        if c0 < 0 or r0 < 0 or c1 > 5490 or r1 > 5490:
            continue
        spots.append((k, u, r0, r1, c0, c1))
    scl = band(base + '/SCL.tif', [np.s_[r0:r1, c0:c1] for _, _, r0, r1, c0, c1 in spots], Resampling.nearest)
    for k, u, r0, r1, c0, c1 in spots:
        win = np.s_[r0:r1, c0:c1]
        tr = rasterio.transform.from_origin(T.c + c0 * 20, T.f - r0 * 20, 20, 20)
        inside = lambda d: np.zeros((r1 - r0, c1 - c0), bool) if u.buffer(d).is_empty else ~geometry_mask([mapping(u.buffer(d))], (r1 - r0, c1 - c0), tr)
        in20 = inside(-20)
        if in20.sum() >= MIN_PIXELS and usable(scl[win], in20):
            todo.append((k, win, pick(scl[win], in20, inside(-40)), int(in20.sum())))
    rows = []
    if todo:
        red, re1 = (refl(band(f'{base}/{b}.tif', [x[1] for x in todo]), offset) for b in ('B04', 'B05'))
        first = [(k, w, m, n, med(nd(re1[w], red[w]), m), med(red[w], m)) for k, w, m, n in todo]
        nir, swir = (refl(band(f'{base}/{b}.tif', [x[1] for x in todo]), offset) for b in ('B8A', 'B11'))
        for k, w, m, n, c, r in first:
            v, s = med(nd(nir[w], red[w]), m), med(swir[w], m)
            rows.append(dict(id=k, date=i['properties']['datetime'][:10], pixels=n, ndci=round(c, 3), red=round(r, 4), ndvi=round(v, 3), swir=round(s, 4), kind=kind(c, r, v, s)))
    pickle.dump({'ids': mine, 'rows': rows}, open(path, 'wb'))
    print(i['id'], '맑은 저수지', len(rows), round(time.time() - t0), '초', flush=True)
    return rows


t0 = time.time()
with ThreadPoolExecutor(3) as ex:
    rows = sum(ex.map(scene, jobs), [])
json.dump(rows, open(work + '/obs_' + '_'.join(regions) + '.json', 'w'))
print('관측', len(rows), '저수지', len({r['id'] for r in rows}), round(time.time() - t0), '초')
