# 🏢 수도권 아파트 경매 통계 자동화 (`jongringer/auction`)

로그인 없이 조회 가능한 **AUCT(`auct.kr`)**에서 매일 서울·경기·인천 아파트 진행 경매 건수를 수집하고, 2006년 1월부터 현재까지의 월별 평균 및 금리 데이터를 관리하는 저장소입니다.

## 📂 파일 구성
- `data/auction_data.json`: 최신 서울·경기·인천 건수, 일별 샘플(`dailySamples`), 2006.01~현재 월별 평균(`monthlyHistory`) 및 기준/대출금리 JSON (피클비서실 `🏢 아파트 경매` 코너 연동)
- `data/market_summary.json`: 페이지 맨 아래 **「매물 · 호가 · 실거래가 동향」** 섹션 데이터 (아실 매물 증감 · 네이버 부동산 대장 단지 호가 · 국토부 실거래 신고가/하락 거래 · 한국부동산원 주간 매매가격지수)
- `data/bargain_top20.json`: 하단 **「🔥 급매탐색 · 호가 하락순 TOP 20」** 섹션 데이터 (전용 59㎡ / 84㎡ 탭 · 고점 대비 낙폭 순위 · 단위 만원 · 각 항목 `built` = 사용승인연도 YYYY)
- `data/asking_floor_150.json`: **강남3구·마용성(강남·서초·송파·마포·용산·성동) 자치구별 대단지 25곳 = 150곳 최저 매매호가** (2027-01-01 기준 · 2026-12-12 대비 변동액 · 저층 포함 · 전용면적 제한 없음 · 실거래가 아님 · 인스타그램 `@asset_1page` 사용자 전달 이미지 6장 판독). 급매탐색처럼 대장 77곳 고점 대비 낙폭을 쓰는 데이터가 아니라 **12/12 대비 호가 변동액**이며, `bargain_top20.json`·`apartments.json`의 실거래·보존 값(12.30 급매 11곳 · 은마 34평 35.5억)과는 섞지 않습니다. 비서실은 `assist/data/asking_floor_150.json`(같은 내용)을 읽어 `관심 아파트 → 단지 시세`의 「🏢 대단지 150곳 최저 매매호가」 카드로 그립니다.
- `data/built_years.json`: 급매탐색 단지명 → 준공년도(`built`, 사용승인연도 YYYY) 매핑 사전 (대장 77곳 전체 · 2026-12-22 건축물대장·K-apt 확인)
- `data/seoul_listings_daily.json`: **「📊 서울 일별 매물 건수 (매매 · 전세 · 월세)」** 표·핵심 지표용 데이터 — 아실 일별 온라인집계 매물건수(서울) 23일 `2026-12-01`~`2026-12-23`(12/01~12/06 백필) · `days[]`는 날짜 오름차순 `{date, sale, jeonse, wolse, total}` (`total = sale + jeonse + wolse`)
- `data/seoul_listings_history.json`: 같은 섹션 **추이 그래프 전용** 장기 실측 추이 — `2023-01-01`~`2026-12-23` 실측 1,391일 (아실 원천에 값이 없는 62일은 `missingDates`로만 기록). `days[]` 형식은 daily와 동일
- `scripts/update_seoul_listings.py`: 아실 일별 매물 엔드포인트(`data_offer_sum.jsp?area=11&deal=123&mode=2`)에서 매매·전세·월세를 받아 `seoul_listings_daily.json`(+ 기본으로 `seoul_listings_history.json`)에 날짜별로 합치는 스크립트 (합계 검산 후 저장, `--dry-run` · `--no-history` · `--history-only` 지원)
- `scripts/apply_built_years.py`: `bargain_top20.json` 각 항목에 `built_years.json`의 준공년도를 자동으로 붙이는 스크립트
- `data/auction_monthly.csv`: 최신순(2026-12 → 2006-01) 엑셀용 CSV
- `scripts/update_auction.py`: AUCT 크롤링 및 JSON/CSV 자동 갱신 실행 스크립트
- `run_auction_update.bat` / `run_auction_update.sh`: Windows / Mac·Linux용 바로 실행 파일
- `.github/workflows/update-auction.yml`: 매일 새벽 05:30(KST) 자동 실행 GitHub Actions 워크플로우

## ▶️ 실행 방법
```bash
pip install -r requirements.txt
playwright install chromium
python scripts/update_auction.py
```
또는 수치를 직접 반영할 때:
```bash
python scripts/update_auction.py --seoul 387 --gyeonggi 850 --incheon 321
```

## 🏘️ 매물 · 호가 · 실거래가 동향 (`data/market_summary.json`) — 매일 아침 갱신 지침

`index.html` 맨 아래 섹션은 `data/market_summary.json`을 읽어 그립니다(파일이 없거나 실패하면 안내 문구만 표시).
아침 데이터 갱신 작업(비서실·경매 아침 데이터 갱신)에서 `auction_data.json`을 갱신할 때 **이 파일도 함께 갱신**해 주세요.
값은 아래 원문 페이지를 실제로 열어 확인한 수치만 적고, `updatedAt`·`label` 및 각 블록의 `asOf`·`asOfText`도 함께 오늘 날짜로 바꿉니다. (개인 정보·개인 일정은 넣지 않습니다.)

| 블록 | 원문 페이지 | 필드 |
|---|---|---|
| `listings` 아실 매물 증감 | https://www.houseprice-outlook.app/data/listings | `totalText`(서울 매매 매물 건수), `wow`(전주 대비 %), `w4`(4주 전 대비 %), `yoy`(1년 전 대비 %), `up`/`down`(지역명·% 상위) |
| `asking` 대장 단지 호가 | https://www.houseprice-outlook.app/data/asking (홈 https://www.houseprice-outlook.app/ 에 단지별 1주 호가·매물 증감 정리) | `overallPct`(토허제 지역 전체 고점 대비 %), `up`/`down`(단지명·구·동·전용면적 `area`·호가 `price`·1주 변동 `pct`·매물 증감 `listings`) |
| `trades` 실거래가 | https://www.houseprice-outlook.app/data/newhigh | `totalDeals`(11월 서울·경기 토허제 거래 건수), `newHigh`/`downDeals`(건수·비율 %), `newHighTop`/`downTop`(지역·비율 %) |
| `weeklyIndex` 주간 매매가격지수 | https://realestateticker.kr/kr (한국부동산원 R-ONE 주간) | `weekText`(기준 주), `items`(지역·변동률 %, `dec`: 소수 자릿수) |

- `pct`는 상승 `+`, 하락 `-` 숫자 그대로 적으면 화면에서 한국식 색(상승 빨강 ▲ / 하락 파랑 ▼)으로 표시됩니다.
- `notes`에는 "실거래가는 계약 후 30일 신고 시차가 있어 직전 달 누적·주간 지수 기준" 안내를 유지합니다.
- 갱신 후 `python3 -m json.tool data/market_summary.json`로 JSON 구문을 확인하고 `index.html`과 함께 커밋·푸시합니다.

## 🏗️ 급매탐색 준공년도(`built`) — 자동 매핑 지침

순위표 각 행의 메타 줄(구·동 · 면적 · 세대수) 옆에 **`· YYYY년`**을 작게 표시합니다. 만 10년 이내(`new Date().getFullYear() - built <= 10`, 2026년 기준 2016년~) 단지는 약한 크림색 실크 배지(`.bg-yr-new`)로 강조합니다.

- `data/asking` 원천에는 준공년도 필드가 없으므로, `bargain_top20.json`을 새로 만든 뒤 아래 스크립트로 `data/built_years.json` 사전을 적용합니다.
  ```bash
  python3 scripts/apply_built_years.py            # 사전 적용 후 저장 (누락 0개면 exit 0)
  python3 scripts/apply_built_years.py --check    # 저장 없이 누락만 점검
  ```
- 사전은 대장 77곳 전체를 담고 있어 **순위가 바뀌어 다른 단지가 올라와도 자동으로 매핑**됩니다.
- 사전에 없는 신규 단지가 들어오면 스크립트가 누락 목록을 알려 줍니다. 건축물대장·K-apt·네이버 부동산에서 **사용승인연도를 확인**해(추측 금지) 아래처럼 추가한 뒤 다시 실행하세요.
  ```bash
  python3 scripts/apply_built_years.py --set "새단지이름=2021"
  ```
- `bargain_top20.json`은 피클비서실(`assist/data/bargain_top20.json`)과 **SHA-256이 같아야** 합니다. 적용 후 `--copy-to ../assist/data/bargain_top20.json`으로 함께 복사할 수 있습니다.

## 📊 서울 일별 매물 건수 (`data/seoul_listings_daily.json`) — 매일 누적 지침

- 섹션 `#seoulListings`(.sl-section)는 **매물 · 호가 · 실거래가 동향(ms-section)과 같은 크림 카드 스타일**입니다(2026-12-23 사용자 요청 #55405) — h2 19px + ms-card 안에 핵심 지표 4개(ms-kpi · 모바일 2×2 / PC 4열) · 일별 표(최근 10일 + 전체 기간 펼치기) · 추이 그래프. 두꺼운 외곽 박스·파스텔 띠 헤더는 없습니다. 표·핵심 지표는 `data/seoul_listings_daily.json`(2026-12-01~)을 그대로 쓰고, **추이 그래프만** `data/seoul_listings_history.json`(2023-01-01~ 실측 전수)을 씁니다. 폭은 모바일 520px · PC(≥760px) 960px(ms-section과 같음).
- 그래프 버튼 2줄: **집계 단위** `일별`·`주별`(ISO 주차별 주 평균·반올림)·`월별`(월 평균·반올림) / **기간** `12월~`·`6개월`·`1년`·`전체(23년~)`(기본: **주별 + 전체(23년~)**). 보기 전환 `총매물 (매매·전세·월세)` ↔ `매매 추이 (라인)`. 일별 ≤45일(12월~)은 스택 막대, 장기 일별·주별·월별은 부드러운 스택 영역(매매·전세·월세 + 총매물 외곽선) + 호버/탭 툴팁(해당 날/주/월의 4수치 + 전일/전주/전월 대비).
- 원천은 **아실(asil.kr) 「APT 매물 추이」 일별 온라인집계**: `https://asil.kr/app/offer_sum_chart.jsp?area=11`가 호출하는
  `https://asil.kr/app/data/data_offer_sum.jsp?apt=&area=11&deal=123&mode=2&sY=&sM=&eY=&eM=` (서울=`area=11`, 매매+전세+월세=`deal=123`, 일별=`mode=2`, 응답의 `VM`=매매 · `VJ`=전세 · `VW`=월세).
  `houseprice-outlook.app/data/listings`의 서울 매매 매물(`listings.total`)과 값이 100% 같습니다(단, 그쪽은 매매만 제공).
- 매일 누적: `python3 scripts/update_seoul_listings.py --days 30` → daily는 최근 30일 범위를 원천에서 받아 같은 날짜는 원천값으로 갱신·새 날짜는 추가하고 날짜 오름차순으로 저장합니다. `total = sale + jeonse + wolse` 검산에서 하나라도 어긋나면 저장하지 않고 종료(1). daily 누적 시작일은 **`2026-12-01` 고정**(`--since`로 변경)이라 `--days 30`처럼 넓게 잡아도 11월 날짜는 받지 않고 `days[]`에도 넣지 않습니다.
- 같은 실행으로 `data/seoul_listings_history.json`도 **`2023-01-01`~오늘** 전수 갱신됩니다(2년 단위로 나눠 요청 — 아실 엔드포인트는 한 번에 최대 1,500행까지만 돌려줘 통짜 요청은 뒤가 잘림). daily와 겹치는 23일이 100% 일치하는지 검산해 출력하며, 아실 원천에 값이 없는 날은 지어내지 않고 `missingDates`로만 남깁니다. `--no-history`면 daily만, `--history-only`면 history만 갱신.
- 페이지 배치는 **매물 · 호가 · 실거래가 동향 바로 아래**(끝의 `2006~현재 서울 · 수도권 · 대출금리` 그래프 아래, 급매탐색 TOP20 위)입니다 — 비서실 `관심 아파트 → 주간 변동률` 순서(주간 변동률 지도 → 매물 동향 → 일별 매물)와 같은 흐름(2026-12-23 사용자 요청 #55405 · #55417).
- 값이 없는 날짜를 지어내지 않습니다. 이미 저장된 과거 날짜는 그대로 두며, 원천에 새 날짜가 생기면 그 날만 추가됩니다.
- 갱신 후 `python3 -m json.tool data/seoul_listings_daily.json`·`data/seoul_listings_history.json` 확인 → `jongringer/auction` 먼저 커밋·푸시 → `assist/data/seoul_listings_daily.json`·`assist/data/seoul_listings_history.json`으로 복사(SHA-256 일치)해 비서실 `관심 아파트 → 주간 변동률`·`아파트 경매` 두 곳에도 반영합니다.
- **공개 저장소**이므로 개인 일정·거주 단지 정보는 넣지 않습니다. `days[]`는 `{date, sale, jeonse, wolse, total}`만 둡니다.

## 📊 주간 · 연간 아파트 매매가격 변동률 (`data/weekly-apt.json`) — 2026-12-23 (#55120)

- **매물 · 호가 · 실거래가 동향** 카드 안 `#weeklyMap`(.wk-block) 영역은 `js/weekly-map.js`의 `window.mountWeeklyBlock`이 그리고, `data/weekly-apt.json`(한국부동산원 주간 아파트가격 동향, 2006.01~현재 835시점 · 비서실 `assist/data/weekly-apt.json`과 같은 파일)을 읽습니다. 같은 파일로 바로 아래 `2006~현재 서울 · 수도권 · 대출금리` 그래프(`js/weekly-chart.js`)도 그립니다.
- 구성은 **연도 선택 드롭다운**(2026년 … 2006년) + **`주간변동률 | 연간변동률` 토글** + **칩 줄** + KPI(서울 전체 · 수도권 전체) + 지도(41개 시군구 · 등방 투영 SVG) + 범례입니다. 로직은 비서실 `#weeklyMap`과 같습니다.
  - `주간변동률`: 칩 줄 = 그 해의 주 날짜(`11/23 · 11/30 · 12/7 · 12/14 …`, 2006~2012.04 월간 구간은 `1월 … 12월`). 상단 연도 드롭다운을 바꾸면 그 해의 주 날짜 칩 줄로 교체됩니다.
  - `연간변동률`: 칩 줄 = **연도 칩(`2006년 … 2026년`)**, 연도 드롭다운과 양방향 동기화(칩을 누르면 드롭다운 값도 바뀌고 선택 칩이 자동으로 보이게 스크롤). 값은 그 해 보유 주차(2006.01~2012.04는 월간) 변화율의 복리 누적이고, 올해(2026)는 최신 주(2026.12.14)까지 50주 누적입니다. 지도 색 기준(±%)은 연간 최대값에 맞춰 자동(`Math.ceil(max*2)/2`), 주간은 ±0.3% 고정입니다.
  - 일산 = 고양시 일산동구·일산서구 평균(세대수 있으면 가중), 부천상동 = 원미구, 송도·청라·검단 = 인천 연수구·서해구·검단구 키를 그대로 씁니다.
- 첫 화면은 `data/market_summary.json`의 `weeklyMap`(최신 주 값)+`weeklyIndex`(서울·수도권)으로 바로 그리고, 835시점 이력이 도착하면 다시 그립니다(그 사이 `연간변동률` 버튼은 잠시 비활성).
- `data/weekly-apt.json`은 비서실 쪽 갱신분을 그대로 맞춰 둡니다(최신 주 `baseDate`가 다르면 복사). 개인 정보는 넣지 않습니다.
