"""data/record.json과 record.html에 적은 수를 확인한다. 실행: python -m unittest discover test"""
import json, re, statistics as st, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / 'analysis'))
import record

D = json.loads((ROOT / 'data/record.json').read_text(encoding='utf-8'))
S, HTML = D['summary'], re.sub(r'<[^>]+>', '', (ROOT / 'record.html').read_text(encoding='utf-8').split('<script>')[0])


class Record(unittest.TestCase):
    def test_counts_match_rows(self):
        self.assertEqual(len(D['rows']), S['저수지'])
        self.assertTrue(all(len(r) == 14 for r in D['rows']))
        for i, y in enumerate(record.YEARS):  # 둘째 자리까지 반올림한 값이라 6에 아주 가까운 곳만 다를 수 있다
            near = sum(abs(r[3 + i] - 6) < .006 for r in D['rows'])
            self.assertLessEqual(abs(sum(r[3 + i] > 6 for r in D['rows']) - S['해마다 초과'][str(y)]), near)

    def test_page_numbers(self):
        c, a, k, t = S['해마다 초과'], S['전국 평균'], S['5~6이던 다른 곳'], S['3년 평균으로 센 초과']
        p, u = S['앞 3년 초과'], D['audit']
        more = sum(S['9월까지만 세면'][y] > c[y] for y in c)
        self.assertEqual(more, 8)
        for s in (f'저수지 {S["저수지"]}곳', f'{min(c.values())}~{max(c.values())}곳', f"2021년 {u['2021']}곳에서 2026년 {u['2026']}곳으로 {u['2026'] / u['2021'] - 1:.0%}", f"2023년({u['2023']}곳)", f"2024년({u['2024']}곳)",
                  f"2023년 {a['2023']:.2f}, 2024년 {a['2024']:.2f}, 2025년 {a['2025']:.2f}", f"저수지 {k['곳']}곳도 {k['이듬해 초과']}곳", f"{p['곳']}곳 가운데 {p['뒤 3년도 초과']}곳",
                  f"내내 넘은 곳이 {S['11년 내내 초과']}곳, 한 해도 넘지 않은 곳이 {S['한 번도 없음']}곳", f"2017년 {t['2017']}곳에서 2025년 {t['2025']}곳"):
            self.assertIn(s, HTML)

    def test_same_ups_and_downs(self):
        c, u = [S['해마다 초과'][str(y)] for y in range(2021, 2026)], [D['audit'][str(y)] for y in range(2021, 2026)]
        self.assertEqual([b > a for a, b in zip(c, c[1:])], [b > a for a, b in zip(u, u[1:])])

    def test_six(self):
        six = S['여섯 곳']
        self.assertTrue(all(q['2024'] <= 6 < q['2025'] for q in six))  # 국정감사에서 말한 등급 변화가 그대로 나온다
        self.assertEqual(sum(q['2025'] > 8 for q in six), 1)            # Ⅵ등급은 성산 한 곳
        self.assertEqual([q['더 오른 다른 곳'] for q in six], sorted(q['더 오른 다른 곳'] for q in six))

    def test_past_years_and_satellite(self):
        import years
        Y = json.loads((ROOT / 'data/years.json').read_text(encoding='utf-8'))
        (n, a, d), (m, b, e) = Y['모두']['넘던 곳'], Y['모두']['아니던 곳']
        self.assertEqual(years.ratio(Y['모두']), Y['비와 95% 범위'])
        for k in ('넘던 곳', '아니던 곳'):  # 네 지역의 합이 전체와 같고, 방향이 모두 같다
            self.assertEqual([sum(v[k][i] for v in Y['지역'].values()) for i in range(3)], Y['모두'][k])
        self.assertTrue(all(v['넘던 곳'][1] / v['넘던 곳'][0] > v['아니던 곳'][1] / v['아니던 곳'][0] for v in Y['지역'].values()))
        self.assertEqual(years.count([(40, 'A'), (40, 'P'), (35, 'D'), (1, 'B')]), {'넘던 곳': [1, 1, 0], '아니던 곳': [2, 0, 1]})
        page = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertIn(f"넘던 {n}곳 가운데 {a}곳({a / n:.0%})이 2026년 여름에도 여러 날 '높음'이었고, '낮음'은 {d}곳뿐", page)
        self.assertIn(f"기준 안이던 {m}곳에서는 {b / m:.0%}가 여러 날 '높음', {e / m:.0%}가 '낮음'", page)
        self.assertIn(f'({a + b}곳 중 {a}곳)', page)
        method = (ROOT / 'docs/방법.md').read_text(encoding='utf-8')
        self.assertIn(f'| {n} | {a} ({a / n:.0%}) | {d} ({d / n:.0%}) |', method)
        self.assertIn(f'| {m} | {b} ({b / m:.0%}) | {e} ({e / m:.0%}) |', method)

    def test_read_formats(self):
        with tempfile.TemporaryDirectory() as d:
            head = '시설코드,시설명,주소,조사일자,{}\n'
            (Path(d) / 'a_20241231.raw').write_bytes(b'\xef\xbb\xbf' + (head.format('총유기탄소량') + '1,가,전라남도 영암군 도포면,2024-3-9,5\n').encode())
            (Path(d) / 'b_20251231.raw').write_bytes((head.format('총유기탄소') + '1,가,전라남도 영암군 도포면,2025-03-09,7\n' * 2).encode('cp949'))
            by, info = record.read(Path(d))
        self.assertEqual(dict(by), {('1', 2024): [(3, 5.0)], ('1', 2025): [(3, 7.0)]})
        self.assertEqual(info['1'], ('가', '전남광주통합특별시 영암군'))


if __name__ == '__main__':
    unittest.main()
