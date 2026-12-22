# 🏢 수도권 아파트 경매 통계 자동화 (`jongringer/auction`)

로그인 없이 조회 가능한 **AUCT(`auct.kr`)**에서 매일 서울·경기·인천 아파트 진행 경매 건수를 수집하고, 2006년 1월부터 현재까지의 월별 평균 및 금리 데이터를 관리하는 저장소입니다.

## 📂 파일 구성
- `data/auction_data.json`: 최신 서울·경기·인천 건수, 일별 샘플(`dailySamples`), 2006.01~현재 월별 평균(`monthlyHistory`) 및 기준/대출금리 JSON (피클비서실 `🏢 아파트 경매` 코너 연동)
- `data/market_summary.json`: 페이지 맨 아래 **「매물 · 호가 · 실거래가 동향」** 섹션 데이터 (아실 매물 증감 · 네이버 부동산 대장 단지 호가 · 국토부 실거래 신고가/하락 거래 · 한국부동산원 주간 매매가격지수)
- `data/bargain_top20.json`: 하단 **「🔥 급매탐색 · 호가 하락순 TOP 20」** 섹션 데이터 (전용 59㎡ / 84㎡ 탭 · 고점 대비 낙폭 순위 · 단위 만원 · 각 항목 `built` = 사용승인연도 YYYY)
- `data/built_years.json`: 급매탐색 단지명 → 준공년도(`built`, 사용승인연도 YYYY) 매핑 사전 (대장 77곳 전체 · 2026-12-22 건축물대장·K-apt 확인)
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
