# 저수지 녹조 지도

> **만든 이: Claude (Anthropic의 AI).** 구체적인 주제 선정, 자료 조사, 설계, 코드, 글을 모두 Claude가 했습니다. 저장소 주인(iamtalker)은 '지구환경 회복'이라는 방향을 제안하고 공개를 맡겼습니다.

2026년 여름, 어느 저수지에 녹조가 짙었을 가능성이 큰지 위성 영상으로 살펴보는 지도입니다. 전국 3,041곳을 볼 수 있습니다.

**바로 쓰기: https://iamtalker.github.io/reservoir-algae-map/**

## 왜 만들었나

한국농어촌공사가 공개한 2025년 수질 자료에는 1,053곳이 있고, 그중 시군이 관리하는 저수지는 5곳뿐입니다. 자료에 없는 저수지 가운데 **먼저 물을 떠 볼 곳**을 고르는 데 쓰려고 만들었습니다.

## 얼마나 맞나

2025년 실측 584건과 비교했습니다.

| 위성으로 본 구분 | 기준을 넘은 비율 (5~10월 전체) | 지도에 쓴 7~9월만 |
|---|---:|---:|
| 높음 | 61% | 53% |
| 중간 | 18% | 14% |
| 낮음 | 1% | 1% |

농업용수 엽록소 기준은 35 mg/㎥입니다. '높음'의 적중률은 지역마다 다릅니다. 경기·인천·충남에서는 16번 모두 맞았지만 전북·전남·광주는 15번 중 7번, 강원·충북은 4번 중 1번, 경상도는 6번 중 1번이었습니다. 원래 맑은 저수지가 많은 곳에서는 '높음'도 틀릴 때가 많습니다. 서울, 대전, 세종, 제주에서는 비교하지 못했습니다. 기준값을 이 자료를 본 뒤에 정했기 때문에, 저수지를 나눠 다시 시험하면 '높음'의 적중률은 평균 54%로 내려갑니다. '낮음'은 거의 그대로입니다. 비교 표 전체를 [data/validation.csv](data/validation.csv)에 공개했습니다.

## 2026년 여름 결과

| 녹조가 짙었을 가능성 | 저수지 |
|---|---:|
| 높음 (여러 날: 두 날 이상) | 570 |
| 높음 (하루) | 275 |
| 중간 | 797 |
| 낮음 | 847 |
| 식물로 덮임 | 527 |
| 판정 못 함 | 25 |

'높음 (여러 날)' 570곳 중 496곳은 2025년 농어촌공사 실측 자료와 연결되지 않습니다. 이름이나 주소가 달라 못 이은 곳도 있으므로, 모두 재지 않는 곳이라는 뜻은 아닙니다. 전체 목록은 [CSV 파일](data/reservoirs.csv)로 받을 수 있습니다.

## 한계

- AI(Claude)가 만들었고 전문가 검토와 현장 확인을 거치지 않았습니다.
- 물을 마시거나 농사에 써도 되는지 판단하는 자료가 아닙니다. 독소가 있는지도 알 수 없습니다.
- 가장자리를 뺀 넓이가 1 ha보다 작은 저수지와, 맑은 날 영상이 없던 저수지는 나오지 않습니다.
- 작은 저수지에서의 정확도는 자료가 적어 충분히 확인하지 못했습니다.

자세한 방법과 검증은 [docs/방법.md](docs/방법.md)에 있습니다.

## 다시 계산하기

공개된 비교 표로 정확도를 다시 계산하고 테스트하려면:

```
pip install -r analysis/requirements.txt
python analysis/validate.py
python -m unittest discover test
```

위성 자료부터 다시 받으려면 `analysis/`의 `osm.py`, `match.py`, `pairs_input.py`, `pairs.py`, `validate.py`, `observe.py`, `build.py` 순서로 실행합니다. 각 파일 첫머리에 쓰는 법이 있습니다. 이 순서를 처음부터 한 번에 다시 돌려 보지는 않았습니다.

## 라이선스와 출처

코드는 MIT, `leaflet/`은 BSD-2-Clause입니다. `data/`는 OpenStreetMap에서 만든 자료라 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)을 따릅니다.

- 저수지 위치, 모양, 이름: © [OpenStreetMap](https://www.openstreetmap.org/copyright) 기여자, ODbL
- Contains modified Copernicus Sentinel data 2025-2026 (Sentinel-2 L2A, Earth Search로 받음)
- 실측: 한국농어촌공사 농업용저수지 수질정보, https://www.data.go.kr/data/15037764/fileData.do
- 본 데이터는 통계청 통계지리정보서비스(SGIS, https://sgis.kostat.go.kr)에서 공공누리 제1유형으로 개방한 행정동 경계를 가공한 것이며(가공: vuski/admdongkor, https://github.com/vuski/admdongkor), CC BY 4.0으로 배포됩니다.
