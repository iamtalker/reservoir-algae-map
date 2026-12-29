"""농어촌공사 실측 엽록소a와 위성 값을 비교해 data/validation.csv와 data/validation.json을 만든다.
사용: python analysis/validate.py work   (work/pairs.pkl은 match.py와 pairs.py가 만든다)
      python analysis/validate.py        (공개된 validation.csv만으로 다시 계산)"""
import csv, json, os, pickle, sys, zlib
from scipy.stats import rankdata, spearmanr
from common import *

data = os.path.dirname(os.path.abspath(__file__)) + '/../data/'
COLS = ['시설코드', '저수지', '실측일', '위성날짜차이_일', '엽록소a_mg_m3', 'NDCI', '적색', 'NDVI', '단파적외', '화소수', '구분', '영상']


def table(pairs):
    rows = []
    for o in pairs:
        if o['in20'].sum() < MIN_PIXELS or not usable(o['scl'], o['in20']):
            continue
        m = pick(o['scl'], o['in20'], o['in40'])
        b = {k: refl(o[k], o['off']) for k in ('red', 're1', 'nir', 'swir')}
        v = [med(nd(b['re1'], b['red']), m), med(b['red'], m), med(nd(b['nir'], b['red']), m), med(b['swir'], m)]
        rows.append([o['code'], o['name'], o['date'], o['dt'], o['chl'], *(round(x, 4) for x in v), int(o['in20'].sum()), KINDS[kind(*v)], o['id']])
    return rows


def auc(over, score):
    r, n = rankdata(score), over.sum()
    return round(float((r[over].sum() - n * (n + 1) / 2) / (n * (len(over) - n))), 3)


def summary(rows):
    chl, ndci, k = np.array([float(r[4]) for r in rows]), np.array([float(r[5]) for r in rows]), np.array([r[10] for r in rows])
    use = np.isin(k, [KINDS[1], KINDS[2], KINDS[3]])
    half = np.array([zlib.crc32(r[0].encode()) % 2 for r in rows])
    over = chl > 35
    out = {'표본': len(rows), '저수지': len({r[0] for r in rows}), '판정 대상': int(use.sum()), '판정 대상 중 초과': int((use & over).sum()),
           'AUC': auc(over[use], ndci[use]), '순위상관': round(float(spearmanr(ndci[use], chl[use])[0]), 3),
           '저수지를 반으로 나눈 AUC': [auc(over[use & (half == h)], ndci[use & (half == h)]) for h in (0, 1)], '구분': {}}
    for n in KINDS.values():
        q = k == n
        if q.any():
            out['구분'][n] = {'표본': int(q.sum()), '기준 초과': int((q & over).sum()), '초과 비율_%': round(float(over[q].mean()) * 100, 1), '엽록소a 중앙값': round(float(np.median(chl[q])), 1)}
    return out


# 시설코드 앞 두 자리(시도)
REGIONS = {'경기·인천·충남': ('28', '41', '44'), '강원·충북': ('42', '43'), '전북·전남·광주': ('29', '45', '46'), '경상도': ('26', '27', '31', '47', '48')}


def report(rows):
    """전체 결과에, 지도에 쓰는 계절(7~9월)과 지역을 따로 잰 결과를 붙인다."""
    high = {g: [float(r[4]) > 35 for r in rows if r[10] == '높음' and str(r[0])[:2] in codes] for g, codes in REGIONS.items()}
    return {**summary(rows), '7~9월만': summary([r for r in rows if '07' <= r[2][5:7] <= '09']),
            "지역별 '높음' [기준 초과, 표본]": {g: [sum(v), len(v)] for g, v in high.items()}}


if __name__ == '__main__':
    if len(sys.argv) > 1:
        rows = table(pickle.load(open(sys.argv[1] + '/pairs.pkl', 'rb')))
        with open(data + 'validation.csv', 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.writer(f); w.writerow(COLS); w.writerows(rows)
    with open(data + 'validation.csv', encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))[1:]
    out = report(rows)
    json.dump(out, open(data + 'validation.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
