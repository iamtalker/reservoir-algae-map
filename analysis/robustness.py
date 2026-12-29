"""공개된 validation.csv로 기준값과 정확도가 얼마나 흔들리는지 본다. 사용: python analysis/robustness.py"""
import csv, os, zlib
import numpy as np
from validate import auc, data

R = list(csv.reader(open(data + 'validation.csv', encoding='utf-8-sig')))[1:]
chl, ndci, red, px = (np.array([float(r[i]) for r in R]) for i in (4, 5, 6, 9))
k, month = np.array([r[10] for r in R]), np.array([int(r[2][5:7]) for r in R])
use, over = np.isin(k, ['높음', '중간', '낮음']), chl > 35


def show(name, q):
    q = q & use
    s = f'{name:14} 표본 {q.sum():3} 초과 {(q & over).sum():2}'
    if (q & over).sum() >= 5:
        s += f' AUC {auc(over[q], ndci[q]):.3f}'
    for g in ('높음', '중간', '낮음'):
        m = q & (k == g)
        s += f' | {g} {(m & over).sum()}/{m.sum()}'
    print(s)


def fit(q):
    """낮음 기준: 그 아래의 초과가 1.5% 이하인 가장 큰 값. 높음 기준: 그 이상의 60% 이상이 초과인 가장 작은 값."""
    t = np.arange(-.1, .4, .01)
    lo = [x for x in t if over[q & (ndci < x)].size and over[q & (ndci < x)].mean() <= .015]
    hi = [x for x in t if over[q & (ndci >= x)].size >= 10 and over[q & (ndci >= x)].mean() >= .6]
    return max(lo), min(hi) if hi else .4


if __name__ == '__main__':
    show('전체', use)
    for a, b in ((5, 6), (7, 9), (10, 10)): show(f'{a}~{b}월', (month >= a) & (month <= b))
    sido = np.array([str(r[0])[:2] for r in R])  # 시설코드 앞 두 자리: 41 경기, 44 충남, 45 전북, 46 전남, 47 경북, 48 경남
    for n, g in (('경기·충남', ('41', '44')), ('전북·전남', ('45', '46')), ('경북·경남', ('47', '48'))): show(n, np.isin(sido, g))
    for n, q in (('안쪽 1~4 ha', px < 100), ('4~20 ha', (px >= 100) & (px < 500)), ('20 ha 이상', px >= 500)): show(n, q)
    c = np.quantile(red[use], [1 / 3, 2 / 3])
    for n, q in (('맑음(적색 하위)', red < c[0]), ('보통', (red >= c[0]) & (red < c[1])), ('탁함(적색 상위)', red >= c[1])): show(n, q)
    # 저수지를 5묶음으로 나눠, 네 묶음으로 기준을 새로 정하고 남은 한 묶음에서 잰다. 묶는 방법을 20번 바꾼다.
    out, th = [], []
    for seed in range(20):
        f = np.array([zlib.crc32(f'{seed}{r[0]}'.encode()) % 5 for r in R]); n = np.zeros(6)
        for i in range(5):
            lo, hi = fit(use & (f != i)); th.append((lo, hi)); q = use & (f == i)
            for j, m in enumerate((ndci >= hi, (ndci >= lo) & (ndci < hi), ndci < lo)): n[2 * j] += (q & m & over).sum(); n[2 * j + 1] += (q & m).sum()
        out.append(n[::2] / n[1::2] * 100)
    out = np.array(out)
    print('교차검증 초과 비율(높음, 중간, 낮음) 평균', out.mean(0).round(1), '최소', out.min(0).round(1), '최대', out.max(0).round(1))
    print('묶음마다 고른 기준 5~95%', np.quantile(th, [.05, .95], axis=0).round(2).tolist())
    p = k == '식물로 덮임'
    print('식물로 덮임', p.sum(), '초과', (p & over).sum(), 'NDCI 중앙', np.median(ndci[p]), '초과한 곳', [(r[1], r[2], r[4], r[5], r[7], r[8]) for r in np.array(R)[p & over]], '구분들', set(k))
