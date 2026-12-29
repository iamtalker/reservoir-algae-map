"""판정 규칙과 공개 자료를 확인한다. 실행: python -m unittest discover test"""
import csv, json, os, sys, unittest
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '/analysis')
import build, common, validate


def load(f):
    with open(f'{ROOT}/data/{f}', encoding='utf-8-sig') as h:
        return list(csv.reader(h)) if f.endswith('csv') else json.load(h)


class Rules(unittest.TestCase):
    def test_kind(self):
        self.assertEqual([common.kind(n, .03, -.2, .01) for n in (.3, .2, .1, .05, .0)], [1, 1, 2, 2, 3])
        self.assertEqual(common.kind(.5, .03, .7, .14), 4)       # 물을 덮은 식물
        self.assertEqual(common.kind(.5, .03, .5, .02), 1)       # 수면에 뜬 녹조는 단파적외선이 어둡다
        self.assertEqual(common.kind(.5, .004, -.9, .01), 9)     # 너무 어두워 비율을 믿을 수 없다
        self.assertEqual(common.kind(float('nan'), .03, 0, 0), 9)

    def test_status(self):
        s = build.status
        self.assertEqual([s([1, 1, 3]), s([1, 3, 3]), s([2, 3]), s([3, 3]), s([9]), s([4, 4, 1]), s([4, 1, 1])], ['A', 'B', 'C', 'D', 'N', 'P', 'A'])

    def test_only_reservoirs(self):
        f = build.is_reservoir
        self.assertTrue(f('', {'water': 'reservoir'}) and f('은파호수', {'water': 'lake'}) and f('화정저수지(양화저수지)', {}))
        self.assertFalse(f('', {'water': 'lake'}) or f('폐염전', {}) or f('갑제', {'landuse': 'aquaculture'}) or f('', {'water': 'fishpond'}))

    def test_clouds_are_rejected(self):
        inner = np.ones((10, 10), bool)
        scl = np.full((10, 10), 6)
        self.assertTrue(common.usable(scl, inner))
        scl[:2] = 9
        self.assertFalse(common.usable(scl, inner))


class Published(unittest.TestCase):
    def test_validation_can_be_recomputed(self):
        rows = load('validation.csv')[1:]
        self.assertEqual(validate.report(rows), load('validation.json'))
        for r in rows:
            self.assertEqual(common.KINDS[common.kind(*map(float, r[5:9]))], r[10])

    def test_still_separates(self):
        v = load('validation.json')
        self.assertGreater(min(v['저수지를 반으로 나눈 AUC']), .85)
        area = v["지역별 '높음' [기준 초과, 표본]"].values()  # 모든 표본이 어느 한 지역에 들어간다
        self.assertEqual([sum(x) for x in zip(*area)], [v['구분']['높음']['기준 초과'], v['구분']['높음']['표본']])

    def test_map(self):
        m, c = load('map.json'), load('reservoirs.csv')[1:]
        self.assertEqual(len(m['rows']), len(c))
        self.assertEqual(sum(m['count'].values()), len(c))
        self.assertEqual(len({r['id'] for r in m['rows']}), len(c))
        for r, x in zip(m['rows'], c):
            self.assertEqual(build.status([o[2] for o in r['obs']]), r['s'])
            self.assertEqual(r['id'], x[0])
            self.assertIn(r['adm'].split()[0], m['regions'])


if __name__ == '__main__':
    unittest.main()
