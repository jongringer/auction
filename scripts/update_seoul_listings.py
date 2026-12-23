#!/usr/bin/env python3
"""서울 일별 매물 건수(매매·전세·월세) 누적 갱신 — 일별 표/핵심 지표 + 장기 그래프

산출물 (기본 실행 = 둘 다 갱신)
  1) data/seoul_listings_daily.json   — 표·핵심 지표용 (2026-12-01 ~ , 최근 30일 범위 병합)
  2) data/seoul_listings_history.json — 추이 그래프 전용 실측 추이 (2025-01-01 ~ , 전수 실측)

원천: 아실(asil.kr) 「APT 매물 추이」 일별 온라인집계
  https://asil.kr/app/offer_sum_chart.jsp?area=11
  데이터: https://asil.kr/app/data/data_offer_sum.jsp?apt=&area=11&deal=123&mode=2&sY=&sM=&eY=&eM=
    · area=11  → 서울
    · deal=123 → 매매(VM) + 전세(VJ) + 월세(VW)
    · mode=2   → 일별
  응답은 JS 문자열(chartData[i]={"Date":"26/12/23","VM":...,"VJ":...,"VW":...};...)이라
  정규식으로 뽑아 JSON으로 합친다.

규칙
- 기존 파일의 days를 날짜로 합치고(같은 날짜는 최신 원천값으로 갱신),
  날짜 오름차순으로 정렬해 다시 쓴다.
- total(총매물수) = sale + jeonse + wolse 를 매일 검산한다. 하나라도 어긋나면 저장하지 않고 종료(1).
- 원천에 없는 날짜의 값을 지어내지 않는다. 이미 저장된 과거 날짜는 그대로 둔다.
  · history는 아실 원천에 값이 없는 날(서버 점검 등)을 missingDates로만 기록하고 days[]에는 넣지 않는다.
- daily 누적 시작일은 2026-12-01 고정(--since로 변경). --days 30처럼 넓게 잡아도
  12-01보다 이른 날은 원천에서 받지 않고 days[]에도 넣지 않는다.
- history는 2025-01-01 이상만 저장(--history-start로 변경). 2026-12-01~ 겹치는 날은 daily와 100% 같은지 검산해 출력한다.

사용
  python3 scripts/update_seoul_listings.py                 # daily + history 함께 갱신
  python3 scripts/update_seoul_listings.py --days 45       # daily 범위 넓히기
  python3 scripts/update_seoul_listings.py --no-history    # daily만 (history 건너뜀)
  python3 scripts/update_seoul_listings.py --history-only  # history만
  python3 scripts/update_seoul_listings.py --dry-run       # 파일은 쓰지 않고 결과만 출력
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
HISTORY_TARGET = ROOT / "data" / "seoul_listings_history.json"
# 2026-12-23 사용자 요청: "12/01부터 다 채워주고 앞으로도 차곡차곡" — 누적 시작일 고정
SERIES_START = date(2026, 12, 1)
# 2026-12-23 사용자 요청: "25년부터 보이면 더 좋고" → "23년붜 줘도 좋아요" — 그래프 전용 장기 실측 시작일
HISTORY_START = date(2023, 1, 1)
# 아실 엔드포인트는 한 번에 최대 1,500행(약 4년)까지만 돌려준다(2022-01 요청은 2026-03에서 잘림).
# 그래서 2년 단위로 나눠 받는다.
HISTORY_CHUNK_DAYS = 730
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

HISTORY_META = {
    "schema": "seoul_listings_history.v1",
    "title": "서울 일별 매물 건수 (장기 추이)",
    "subtitle": "일별 온라인집계 매물건수 : 매매+전세+월세 · 2023-01-01~",
    "region": "서울",
    "unit": "건",
    "order": "asc",
    "source": "아실 (asil.kr) · APT 매물 추이 일별 온라인집계",
    "sourceUrl": "https://asil.kr/app/offer_sum_chart.jsp?area=11",
    "sourceEndpoint": "https://asil.kr/app/data/data_offer_sum.jsp?apt=&area=11&deal=123&mode=2",
    "note": ("온라인상 중개사가 같은 매물을 중복 게재하면 1건으로 집계한 수치(아실). "
             "총매물수 = 매매 + 전세 + 월세. 아실 원천에 값이 없는 날은 추정하지 않고 비워 둔다"
             "(그래프는 선으로 이어 표시)."),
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


def fetch_span(start: date, end: date):
    """기간을 HISTORY_CHUNK_DAYS 단위로 나눠 받아 합친다 (1,500행 상한 회피)."""
    out = {}
    cur = start
    while cur <= end:
        nxt = min(end, cur + timedelta(days=HISTORY_CHUNK_DAYS - 1))
        out.update(parse(fetch(cur, nxt)))
        cur = nxt + timedelta(days=1)
    return out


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


def merge_live(old: dict, live: dict, since_s: str):
    """live 값을 검산해 old에 합친다. (merged, added, updated, bad) 반환"""
    merged = dict(old)
    added = updated = 0
    bad = []
    for ds in sorted(live):
        if ds < since_s:
            continue
        s, j, w = live[ds]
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
    return days, added, updated, bad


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


def update_daily(today: date, args):
    since = date.fromisoformat(args.since)
    since_s = since.isoformat()
    doc = {"days": []}
    if TARGET.exists():
        doc = json.loads(TARGET.read_text(encoding="utf-8"))
    old = {d["date"]: d for d in doc.get("days", []) if d.get("date") and d["date"] >= since_s}

    start = max(today - timedelta(days=max(1, args.days) - 1), since)
    text = fetch(start, today)
    live = parse(text)
    if not live:
        print("원천에서 일별 매물 데이터를 받지 못했습니다.", file=sys.stderr)
        return None

    days, added, updated, bad = merge_live(old, live, since_s)
    if bad:
        print("합계 검산 실패:", bad, file=sys.stderr)
        return None
    if not days:
        print("일별 매물 days가 비었습니다.", file=sys.stderr)
        return None

    latest, baseline = days[-1]["date"], days[0]["date"]
    out = dict(META)
    out.update({
        "updatedAt": latest,
        "latestDate": latest,
        "baselineDate": baseline,
        "days": days,
    })
    print(f"[daily] 원천 {len(live)}일 · 신규 {added}일 · 갱신 {updated}일 "
          f"→ 총 {len(days)}일 ({baseline} ~ {latest})")
    d0 = days[-1]
    print(f"[daily] 최신 {d0['date']} 매매 {d0['sale']:,} · 전세 {d0['jeonse']:,} · "
          f"월세 {d0['wolse']:,} · 총매물 {d0['total']:,} (합계 검산 OK)")
    if not args.dry_run:
        TARGET.write_text(dump_doc(out), encoding="utf-8")
        print(f"[daily] 저장: {TARGET.relative_to(ROOT)}")
    return out


def update_history(today: date, args, daily_out):
    start_s = args.history_start
    start_d = date.fromisoformat(start_s)
    doc = {"days": []}
    if HISTORY_TARGET.exists():
        doc = json.loads(HISTORY_TARGET.read_text(encoding="utf-8"))
    old = {d["date"]: d for d in doc.get("days", []) if d.get("date") and d["date"] >= start_s}

    # 원천은 요청 월 범위 전체를 돌려준다(2023-01 ~ 이번 달). 그중 start_s 이상만 저장.
    live = fetch_span(start_d, today)
    if not live:
        print("원천에서 장기 일별 매물 데이터를 받지 못했습니다.", file=sys.stderr)
        return None

    days, added, updated, bad = merge_live(old, live, start_s)
    if bad:
        print("합계 검산 실패(history):", bad, file=sys.stderr)
        return None
    if not days:
        print("history days가 비었습니다.", file=sys.stderr)
        return None

    latest, baseline = days[-1]["date"], days[0]["date"]
    have = {d["date"] for d in days}
    d, missing = start_d, []
    end_d = date.fromisoformat(latest)
    while d <= end_d:
        if d.isoformat() not in have:
            missing.append(d.isoformat())
        d += timedelta(days=1)

    out = dict(HISTORY_META)
    out.update({
        "updatedAt": latest,
        "latestDate": latest,
        "baselineDate": baseline,
        "rangeStart": start_s,
        "missingCount": len(missing),
        "missingDates": missing,
        "days": days,
    })
    print(f"[history] 원천 {len(live)}일 · 신규 {added}일 · 갱신 {updated}일 "
          f"→ 총 {len(days)}일 ({baseline} ~ {latest}) · 원천에 없는 날 {len(missing)}일")
    tot = [d["total"] for d in days]
    lo = days[tot.index(min(tot))]
    hi = days[tot.index(max(tot))]
    print(f"[history] 총매물 최저 {lo['total']:,} ({lo['date']}) · 최고 {hi['total']:,} ({hi['date']}) · "
          f"최신 {days[-1]['date']} {days[-1]['total']:,} (합계 검산 OK)")

    # daily(2026-12-01~)와 겹치는 날 100% 일치 검산
    cmp_daily = daily_out
    if cmp_daily is None and TARGET.exists():
        cmp_daily = json.loads(TARGET.read_text(encoding="utf-8"))
    if cmp_daily:
        hmap = {x["date"]: x for x in days}
        overlap = mism = 0
        for row in cmp_daily.get("days", []):
            ds = row["date"]
            h = hmap.get(ds)
            if not h:
                continue
            overlap += 1
            if (h["sale"], h["jeonse"], h["wolse"], h["total"]) != (
                    row["sale"], row["jeonse"], row["wolse"], row["total"]):
                mism += 1
                print(f"[warn] daily/history 불일치 {ds}: daily={row} history={h}", file=sys.stderr)
        print(f"[history] daily와 겹치는 {overlap}일 · 불일치 {mism}일 "
              f"({'100% 일치' if mism == 0 and overlap else '확인 필요'})")

    if not args.dry_run:
        HISTORY_TARGET.write_text(dump_doc(out), encoding="utf-8")
        print(f"[history] 저장: {HISTORY_TARGET.relative_to(ROOT)}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30, help="오늘부터 거슬러 받을 일수 (기본 30)")
    ap.add_argument("--since", default=SERIES_START.isoformat(),
                    help="daily 누적 시작일 YYYY-MM-DD (기본 2026-12-01 · 이보다 이른 날은 받지도 저장하지도 않음)")
    ap.add_argument("--history-start", default=HISTORY_START.isoformat(),
                    help="history 수집 시작일 YYYY-MM-DD (기본 2023-01-01)")
    ap.add_argument("--no-history", action="store_true", help="history 파일은 갱신하지 않음")
    ap.add_argument("--history-only", action="store_true", help="history만 갱신 (daily 건너뜀)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    today = datetime.now(KST).date()
    daily_out = None
    if not a.history_only:
        daily_out = update_daily(today, a)
        if daily_out is None:
            return 1
    if not a.no_history:
        hist_out = update_history(today, a, daily_out)
        if hist_out is None:
            return 1
    if a.dry_run:
        print("[dry-run] 파일은 쓰지 않았습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
