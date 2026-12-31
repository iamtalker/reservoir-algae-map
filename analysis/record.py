"""저수지마다 해마다의 총유기탄소(TOC) 평균을 이어 data/record.json을 만든다.

    python analysis/record.py --fetch 폴더    # 농어촌공사 수질 파일 15개(2015~2025년)를 받는다. 가입이 필요 없다
    python analysis/record.py 폴더            # data/record.json을 만든다

내장 기능만 쓴다.
"""
import collections, concurrent.futures as cf, csv, io, json, re, statistics as st, sys, urllib.parse, urllib.request
from pathlib import Path

OUT = Path(__file__).parent.parent / 'data' / 'record.json'
YEARS = range(2015, 2026)
LIMIT = 6  # 농업용수 목표인 호소 Ⅳ등급의 TOC 상한, mg/L
# 국정감사 보도(2026-10-15 데일리환경)에 실린 농어촌공사의 '초과시설' 수. 2026년은 9월까지
AUDIT = {2021: 61, 2022: 76, 2023: 86, 2024: 53, 2025: 71, 2026: 82}
# 국정감사(2026-10-14)에서 준공 뒤 나빠졌다고 한 여섯 곳
SIX = ['4683010119', '2871010019', '4421010036', '2871010025', '4420010042', '4773010254']
SIDO = {'전라북도': '전북특별자치도', '전라남도': '전남광주통합특별시', '광주광역시': '전남광주통합특별시', '강원도': '강원특별자치도'}


def fetch(folder):
    s = 'https://www.data.go.kr'
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0', 'Referer': s + '/'}), timeout=60).read()

    def one(item):
        path, v = item
        j = json.loads(get(f'{s}/tcs/dss/selectFileDataDownload.do?' + urllib.parse.urlencode({'publicDataPk': '15037764', 'publicDataDetailPk': path.split('/')[-1]})))
        q = {'atchFileId': j['atchFileId'], 'fileDetailSn': j['fileDetailSn'], 'dataNm': j['dataSetFileDetailInfo']['dataNm']}
        (folder / (re.sub(r'\W', '_', v['get']['summary']) + '.raw')).write_bytes(get(f'{s}/cmm/cmm/fileDownload.do?' + urllib.parse.urlencode(q)))
    folder.mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(4) as ex:
        list(ex.map(one, json.loads(get('https://infuser.odcloud.kr/oas/docs?namespace=15037764/v1'))['paths'].items()))


def read(folder):
    """{(저수지 코드, 해): [(달, TOC)]}와 {코드: (이름, 시군)}. 같은 날 같은 값이 두 파일에 있으면 한 번만 센다."""
    by, info, seen = collections.defaultdict(list), {}, set()
    for f in sorted(folder.glob('*.raw'), key=lambda f: re.findall(r'20\d\d', f.name)[-1]):
        b = f.read_bytes()
        for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig' if b[:3] == b'\xef\xbb\xbf' else 'cp949', 'replace'))):
            day = tuple(map(int, re.findall(r'\d+', r['조사일자'] or '')))
            v = next((r[k] for k in ('TOC', '총유기탄소량', '총유기탄소') if r.get(k)), None)
            code = r.get('표준코드') or r.get('시설코드')
            if len(day) != 3 or not v or (code, day, v) in seen:
                continue
            seen.add((code, day, v))
            by[code, day[0]].append((day[1], float(v)))
            a = r['주소'].split()
            info[code] = r['시설명'], '대구광역시 군위군' if a[1] == '군위군' else f'{SIDO.get(a[0], a[0])} {a[1]}'
    return by, info


def summary(mean, sept, codes):
    """mean, sept: {코드: 해마다의 평균 목록}. 페이지에 적는 수를 모두 여기서 센다."""
    y = {k: i for i, k in enumerate(YEARS)}
    count = lambda m, k: sum(m[c][y[k]] > LIMIT for c in codes)
    others = [c for c in codes if c not in SIX and 5 < mean[c][y[2024]] <= LIMIT]
    rise = lambda c: mean[c][y[2025]] - mean[c][y[2024]]
    ago, late = lambda c: st.mean(mean[c][y[2020]:y[2022] + 1]) > LIMIT, lambda c: st.mean(mean[c][y[2023]:]) > LIMIT
    return {
        '저수지': len(codes),
        '해마다 초과': {k: count(mean, k) for k in YEARS},
        '9월까지만 세면': {k: count(sept, k) for k in YEARS},
        '전국 평균': {k: round(st.mean(mean[c][y[k]] for c in codes), 2) for k in YEARS},
        '3년 평균으로 센 초과': {k: sum(st.mean(mean[c][y[k] - 2:y[k] + 1]) > LIMIT for c in codes) for k in list(YEARS)[2:]},
        '5~6이던 다른 곳': {'곳': len(others), '이듬해 초과': sum(mean[c][y[2025]] > LIMIT for c in others), '변화의 가운데값': round(st.median(map(rise, others)), 2)},
        '여섯 곳': [{'코드': c, '2024': round(mean[c][y[2024]], 1), '2025': round(mean[c][y[2025]], 1), '더 오른 다른 곳': sum(rise(o) > rise(c) for o in others)} for c in SIX],
        '앞 3년 초과': {'곳': sum(map(ago, codes)), '뒤 3년도 초과': sum(ago(c) and late(c) for c in codes)},
        '11년 내내 초과': sum(min(mean[c]) > LIMIT for c in codes), '한 번도 없음': sum(max(mean[c]) <= LIMIT for c in codes),
    }


def main(folder):
    by, info = read(folder)
    codes = sorted(c for c in info if all((c, k) in by for k in YEARS))
    mean = {c: [st.mean(v for _, v in by[c, k]) for k in YEARS] for c in codes}
    sept = {c: [st.mean([v for m, v in by[c, k] if m <= 9] or [0]) for k in YEARS] for c in codes}
    rows = [[c, *info[c], *(round(v, 2) for v in mean[c])] for c in codes]
    OUT.write_text(json.dumps({'summary': summary(mean, sept, codes), 'audit': AUDIT, 'rows': rows}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    print(json.dumps(summary(mean, sept, codes), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    fetch(Path(sys.argv[2])) if sys.argv[1] == '--fetch' else main(Path(sys.argv[1]))
