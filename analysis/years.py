"""지난 3년의 실측 엽록소와 2026년 위성 구분을 견주어 data/years.json에 적는다.

    python analysis/years.py 수질파일폴더 match.json

수질 파일은 record.py --fetch로, match.json(저수지 코드와 지도의 번호를 이은 표)은 match.py로 만든다.
"""
import collections, csv, io, json, math, re, statistics as st, sys
from pathlib import Path

DATA = Path(__file__).parent.parent / 'data'
LIMIT = 35  # 농업용수 엽록소 기준, mg/㎥
AREA = {'경상': ('경상', '대구', '부산', '울산'), '전라': ('전북', '전남'), '경기·충남': ('경기', '인천', '대전', '세종', '충청남'), '강원·충북': ('강원', '충청북')}


def chlorophyll(folder):
    """{저수지 코드: 2023~2025년 평균}. 해마다 평균한 뒤 세 해를 평균한다."""
    v = collections.defaultdict(lambda: collections.defaultdict(dict))
    for f in folder.glob('*.raw'):
        if re.findall(r'20\d\d', f.name)[-1] in ('2023', '2024', '2025'):
            b = f.read_bytes()
            for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig' if b[:3] == b'\xef\xbb\xbf' else 'cp949', 'replace'))):
                day = tuple(map(int, re.findall(r'\d+', r['조사일자'])))
                if r['클로로필에이']:
                    v[r['시설코드']][day[0]][day] = float(r['클로로필에이'])
    return {c: st.mean(st.mean(d.values()) for d in y.values()) for c, y in v.items() if len(y) == 3}


def count(pairs):
    """pairs: [(3년 평균, 위성 구분)] -> {'넘던 곳': [모두, 여러 날 높음, 낮음], '아니던 곳': [...]}"""
    out = {}
    for k, f in (('넘던 곳', lambda c: c > LIMIT), ('아니던 곳', lambda c: c <= LIMIT)):
        s = [s for c, s in pairs if f(c) and s in 'ABCD']  # 식물로 덮인 곳과 판정 못 한 곳은 뺀다
        out[k] = [len(s), s.count('A'), s.count('D')]
    return out


def ratio(c):
    (n, x, _), (k, y, _) = c['넘던 곳'], c['아니던 곳']
    r, e = x / n / (y / k), 1.96 * math.sqrt(1 / x - 1 / n + 1 / y - 1 / k)
    return [round(v, 1) for v in (r, r * math.exp(-e), r * math.exp(e))]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    chl = chlorophyll(Path(sys.argv[1]))
    link = {m['id']: c for c, m in json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')).items()}
    rows = [(chl[link[r['id']]], r['s'], r['adm']) for r in json.loads((DATA / 'map.json').read_text(encoding='utf-8'))['rows'] if link.get(r['id']) in chl]
    allc = count([r[:2] for r in rows])
    out = {'모두': allc, '비와 95% 범위': ratio(allc), '지역': {a: count([r[:2] for r in rows if r[2].startswith(p)]) for a, p in AREA.items()}}
    (DATA / 'years.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    print(json.dumps(out, ensure_ascii=False))
