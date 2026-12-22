#!/usr/bin/env python3
"""서울 일별 매물 건수(매매·전세·월세) 누적 갱신 — data/seoul_listings_daily.json

원천: 아실(asil.kr) 「APT 매물 추이」 일별 온라인집계
  https://asil.kr/app/offer_sum_chart.jsp?area=11
  데이터: https://asil.kr/app/data/data_offer_sum.jsp?apt=&area=11&deal=123&mode=2&sY=&sM=&eY=&eM=
    · area=11  → 서울
    · deal=123 → 매매(VM) + 전세(VJ) + 월세(VW)
    · mode=2   → 일별
  응답은 JS 문자열(chartData[i]={"Date":"26/12/23","VM":...,"VJ":...,"VW":...};...)이라
  정규식으로 뽑아 JSON으로 합친다.

규칙
- 기존 data/seoul_listings_daily.json의 days를 날짜로 합치고(같은 날짜는 최신 원천값으로 갱신),
  날짜 오름차순으로 정렬해 다시 쓴다.
- total(총매물수) = sale + jeonse + wolse 를 매일 검산한다. 하나라도 어긋나면 저장하지 않고 종료(1).
- 원천에 없는 날짜의 값을 지어내지 않는다. 이미 저장된 과거 날짜는 그대로 둔다.
- 누적 시작일은 2026-12-01 고정(--since로 변경). --days 30처럼 넓게 잡아도
  12-01보다 이른 날은 원천에서 받지 않고 days[]에도 넣지 않는다.

사용
  python3 scripts/update_seoul_listings.py            # 최근 30일 범위(2026-12-01부터)를 원천에서 받아 병합
  python3 scripts/update_seoul_listings.py --days 45  # 범위 넓히기
  python3 scripts/update_seoul_listings.py --dry-run  # 파일은 쓰지 않고 결과만 출력
"""
import argparse
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
TARGET = ROOT / "data" / "seoul_listings_daily.json"
# 2026-12-23 사용자 요청: "12/01부터 다 채워주고 앞으로도 차곡차곡" — 누적 시작일 고정
SERIES_START = date(2026, 12, 1)
ENDPOINT = "https://asil.kr/app/data/data_offer_sum.jsp"
REFERER = "https://asil.kr/app/offer_sum_chart.jsp?area=11"
UA = ("Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")

META = {
    "schema": "seoul_listings_daily.v1",
    "title": "서울 일별 매물 건수",
    "subtitle": "일별 온라인집계 매물건수 : 매매+전세+월세",
    "region": "서울",
    "unit": "건",
    "order": "asc",
    "source": "아실 (asil.kr) · APT 매물 추이 일별 온라인집계",
    "sourceUrl": "https://asil.kr/app/offer_sum_chart.jsp?area=11",
    "sourceEndpoint": "https://asil.kr/app/data/data_offer_sum.jsp?apt=&area=11&deal=123&mode=2",
    "note": ("온라인상 중개사가 같은 매물을 중복 게재하면 1건으로 집계한 수치(아실). "
             "총매물수 = 매매 + 전세 + 월세."),
}


def fetch(start: date, end: date, timeout: int = 25) -> str:
    q = (f"?t={int(datetime.now().timestamp() * 1000)}&apt=&area=11"
         f"&c_apt=&c_area=&c_apt2=&c_area2=&deal=123&mode=2&sSize=&eSize="
         f"&sY={start.year}&sM={start.month}&eY={end.year}&eM={end.month}")
    req = urllib.request.Request(ENDPOINT + q, headers={
        "User-Agent": UA, "Referer": REFERER, "Accept": "text/javascript,*/*",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def parse(text: str):
    """chartData[i]={...} → {date: (sale, jeonse, wolse)}"""
    out = {}
    for m in re.finditer(r'chartData\[\d+\]\s*=\s*(\{[^}]*\})', text):
        try:
            d = json.loads(m.group(1))
            yy, mm, dd = (int(x) for x in str(d["Date"]).split("/"))
            ds = date(2000 + yy, mm, dd).isoformat()
            out[ds] = (int(d["VM"]), int(d["VJ"]), int(d["VW"]))
        except Exception as e:  # 한 줄이 깨져도 나머지는 살린다
            print(f"[warn] skip row: {m.group(1)[:80]} ({e})", file=sys.stderr)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30, help="오늘부터 거슬러 받을 일수 (기본 30)")
    ap.add_argument("--since", default=SERIES_START.isoformat(),
                    help="누적 시작일 YYYY-MM-DD (기본 2026-12-01 · 이보다 이른 날은 받지도 저장하지도 않음)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    since = date.fromisoformat(a.since)
    since_s = since.isoformat()

    doc = {"days": []}
    if TARGET.exists():
        doc = json.loads(TARGET.read_text(encoding="utf-8"))
    old = {d["date"]: d for d in doc.get("days", []) if d.get("date") and d["date"] >= since_s}

    today = datetime.now(KST).date()
    start = max(today - timedelta(days=max(1, a.days) - 1), since)
    text = fetch(start, today)
    live = parse(text)
    if not live:
        print("원천에서 일별 매물 데이터를 받지 못했습니다.", file=sys.stderr)
        return 1

    merged = dict(old)
    added = updated = 0
    for ds, (s, j, w) in live.items():
        if ds < since_s:
            continue
        total = s + j + w
        if s <= 0 or j <= 0 or w <= 0 or total <= 0:
            print(f"[warn] 비정상 값 skip {ds}: {s}+{j}+{w}", file=sys.stderr)
            continue
        row = {"date": ds, "sale": s, "jeonse": j, "wolse": w, "total": total}
        if ds in merged:
            if merged[ds] != row:
                updated += 1
        else:
            added += 1
        merged[ds] = row

    days = [merged[k] for k in sorted(merged)]
    bad = [d for d in days if d["sale"] + d["jeonse"] + d["wolse"] != d["total"]]
    if bad:
        print("합계 검산 실패:", bad, file=sys.stderr)
        return 1

    latest, baseline = days[-1]["date"], days[0]["date"]
    out = dict(META)
    out.update({
        "updatedAt": latest,
        "latestDate": latest,
        "baselineDate": baseline,
        "days": days,
    })
    print(f"아실 서울 일별 매물: 원천 {len(live)}일 · 신규 {added}일 · 갱신 {updated}일 "
          f"→ 총 {len(days)}일 ({baseline} ~ {latest})")
    d0 = days[-1]
    print(f"최신 {d0['date']} 매매 {d0['sale']:,} · 전세 {d0['jeonse']:,} · "
          f"월세 {d0['wolse']:,} · 총매물 {d0['total']:,} (합계 검산 OK)")
    if a.dry_run:
        print("[dry-run] 파일은 쓰지 않았습니다.")
        return 0
    TARGET.write_text(dump_doc(out), encoding="utf-8")
    print(f"저장: {TARGET.relative_to(ROOT)}")
    return 0


def dump_doc(out: dict) -> str:
    """기존 파일과 같은 모양: 머리말은 2칸 들여쓰기, days[]의 각 날은 한 줄에 하나."""
    head = {k: v for k, v in out.items() if k != "days"}
    s = json.dumps(head, ensure_ascii=False, indent=2)
    s = s[: -len("\n}")]
    rows = ",\n".join(
        '    { "date": "%s", "sale": %d, "jeonse": %d, "wolse": %d, "total": %d }'
        % (d["date"], d["sale"], d["jeonse"], d["wolse"], d["total"])
        for d in out["days"]
    )
    return s + ',\n  "days": [\n' + rows + "\n  ]\n}\n"


if __name__ == "__main__":
    sys.exit(main())
