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
