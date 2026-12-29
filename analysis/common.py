"""위성 값 계산과 판정 기준. 검증과 지도가 같은 함수를 쓴다."""
import numpy as np

CLEAR = [2, 4, 5, 6, 7]  # 구름과 그림자가 아닌 화면 분류(SCL)
LOW, HIGH = 0.05, 0.20   # NDCI 기준
MIN_PIXELS = 25          # 가장자리 20 m를 뺀 20 m 화소 수(1 ha)
KINDS = {1: '높음', 2: '중간', 3: '낮음', 4: '식물로 덮임', 9: '판정 못 함'}


def refl(a, offset):
    return np.where(a == 0, np.nan, (a.astype(float) - offset) / 1e4)


def usable(scl, inner):
    return inner.sum() >= 5 and np.isin(scl[inner], CLEAR).mean() >= 0.9


def pick(scl, inner20, inner40):
    """물가의 풀과 흙이 섞이지 않게 안쪽 화소를 고른다."""
    return (inner40 if inner40.sum() >= 5 else inner20) & np.isin(scl, CLEAR)


def med(a, m):
    v = a[m]
    v = v[np.isfinite(v)]
    return float(np.median(v)) if v.size else float('nan')


def nd(a, b):
    with np.errstate(all='ignore'):
        return (a - b) / (a + b)


def kind(ndci, red, ndvi, swir):
    """한 번 본 결과를 구분한다. 물을 덮은 식물은 근적외선과 단파적외선이 함께 밝다. 수면의 녹조는 단파적외선이 어둡다."""
    if ndvi > 0.3 and swir > 0.06:
        return 4
    if not np.isfinite(ndci) or red < 0.008:
        return 9
    return 1 if ndci >= HIGH else 2 if ndci >= LOW else 3
