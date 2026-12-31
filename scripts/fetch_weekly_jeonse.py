#!/usr/bin/env python3
"""주간 아파트 전세가격 변동률(구별) 수집 스크립트 — data/weekly-jeonse.json 생성

원천: 집값 전망 연구소 https://www.houseprice-outlook.app/data/jeonse
      (한국부동산원 주간 아파트 전세가격지수 시계열 · 서울 25구 + 경기 12개 시군구, 2024-01-01~)
      페이지의 Next.js flight 데이터(self.__next_f)에 들어 있는 지수 레벨(series)을 읽어
      전주 대비 변동률(%)로 환산한다. 없는 구·주차는 만들지 않는다(null 표기 금지 → 키 자체를 넣지 않음).

산출: weekly-apt.json 과 같은 스키마
      {source, note, baseDate, seoul, seoulNote, capital, capitalNote, seoulIndex, jeonseRatio, values, weeks, annual}
      - capital(수도권 전체)은 원천에 없으므로 null (capitalNote에 서울 전세가격지수 요약만 적는다)
      - weeks[] 각 항목: {baseDate, seoul, capital, values, seoulIndex, seoulNote}
      - annual 은 최신 주차(1년 전 대비 = 52주 전 지수 대비)만 넣는다.

사용:
  python3 work/auction/scripts/fetch_weekly_jeonse.py
      → work/auction/data/weekly-jeonse.json 저장 후, 형제 저장소가 있으면
        work/graph/data/weekly-jeonse.json, work/assist/data/weekly-jeonse.json 에도 복사한다.
  python3 ... --out path.json     (지정한 파일에만 저장)
  python3 ... --check             (파일을 쓰지 않고 검증 결과만 출력)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

SRC_URL = "https://www.houseprice-outlook.app/data/jeonse"
UA = "weekly-jeonse-fetch/1.0 (data sync script)"

# 원천 표기 → weekly-apt.json / WEEKLY_GEO 의 지역 키
NAME_MAP = {
    "용인 수지구": "용인시수지구",
    "하남시": "하남시",
    "의왕시": "의왕시",
    "과천시": "과천시",
    "광명시": "광명시",
    "안양 동안구": "안양시동안구",
    "성남 분당구": "성남시분당구",
    "성남 중원구": "성남시중원구",
    "성남 수정구": "성남시수정구",
    "수원 영통구": "수원시영통구",
    "수원 팔달구": "수원시팔달구",
    "수원 장안구": "수원시장안구",
}
# 서울 25구는 원천 이름 그대로가 키

# 사용자 메시지·원천 페이지에 표시된 2026-12-28(12월 4주) 값 — 대조용 (틀리면 경고)
CHECK_LATEST = {
    "seoul": 0.00,
    "송파구": -0.29,
    "강동구": -0.25,
    "용산구": -0.09,
    "영등포구": -0.09,
    "강남구": 0.22,
    "과천시": 0.24,
}


def fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def extract_flight(html: str) -> str:
    """self.__next_f.push([1,"..."]) 청크를 이어 붙여 flight 텍스트로 복원한다."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, flags=re.S)
    if not chunks:
        raise ValueError("flight 데이터(self.__next_f)를 찾지 못했습니다")
    return "".join(json.loads('"' + c + '"') for c in chunks)


def bracket_slice(s: str, start: int) -> str:
    """start 위치의 '[' 부터 짝이 맞는 ']' 까지 (문자열 리터럴 무시)."""
    depth = 0
    j = start
    while j < len(s):
        ch = s[j]
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return s[start:j + 1]
        elif ch == '"':
            j += 1
            while s[j] != '"':
                if s[j] == "\\":
                    j += 1
                j += 1
        j += 1
    raise ValueError("괄호 짝을 찾지 못했습니다")


def extract_series(flight: str):
    """서울 전체 지수 시계열과 지역별(37개) 지수 시계열을 꺼낸다."""
    m = re.search(r'"series":\{"periods":\[', flight)
    if not m:
        raise ValueError("서울 전체 지수 시계열을 찾지 못했습니다")
    start = m.start() + len('"series":')
    obj_txt = flight[start:]
    # {"periods":[...],"values":[...]} 객체 끝 찾기
    depth = 0
    k = 0
    in_str = False
    while k < len(obj_txt):
        ch = obj_txt[k]
        if in_str:
            if ch == "\\":
                k += 1
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    break
        k += 1
    summary = json.loads(obj_txt[:k + 1])

    key = '18:["$","$L1a",null,{"series":'
    i = flight.find(key)
    if i < 0:
        raise ValueError("지역별 지수 시계열을 찾지 못했습니다")
    arr_start = flight.index("[", i + len(key) - 1)
    regions = json.loads(bracket_slice(flight, arr_start))
    return summary, regions


def parse_ratio(flight: str):
    """전세가율(서울 전체, 월간) — '전세가율' 섹션의 서울 전체 값."""
    i = flight.find('"children":"전세가율"')
    if i < 0:
        return None
    seg = flight[i:i + 2500]
    m = re.search(r'"children":\["서울 전체"," ",.*?"children":\["([\d.]+)","%"\]', seg, flags=re.S)
    if not m:
        return None
    bm = re.search(r'"children":\["(\d{4})","년 ",(\d+),"월', seg)
    out = {"seoul": float(m.group(1))}
    if bm:
        out["baseMonth"] = f"{bm.group(1)}-{int(bm.group(2)):02d}"
    return out


def r2(x: float) -> float:
    v = round(x + (1e-12 if x >= 0 else -1e-12), 2)
    if abs(v) == 0:
        return 0.0
    return v


def pct(a: float, b: float):
    """b → a 의 변동률(%)."""
    if b in (None, 0) or a is None:
        return None
    return (a / b - 1.0) * 100.0


def streak_notes(seoul_pct):
    """주별 서울 전체 변동률로 연속 상승/하락/보합 문구를 계산한다 (계산값만, 추정 없음)."""
    notes = []
    up = down = 0
    prev_up = prev_down = 0
    for v in seoul_pct:
        if v is None:
            notes.append("")
            continue
        if v > 0:
            up, down = up + 1, 0
            notes.append(f"{up}주 연속 상승중")
        elif v < 0:
            down, up = down + 1, 0
            notes.append(f"{down}주 연속 하락중")
        else:
            if prev_up > 0:
                notes.append(f"{prev_up}주 상승 마감 후 보합 전환")
            elif prev_down > 0:
                notes.append(f"{prev_down}주 하락 마감 후 보합 전환")
            else:
                notes.append("보합")
            up = down = 0
        prev_up, prev_down = up, down
    return notes


def build(html: str):
    flight = extract_flight(html)
    summary, regions = extract_series(flight)
    ratio = parse_ratio(flight)

    periods = summary["periods"]
    values = summary["values"]
    if len(periods) != len(values):
        raise ValueError("서울 전체 periods/values 길이가 다릅니다")
    n = len(periods)

    series = {}
    for reg in regions:
        if reg["periods"] != periods:
            raise ValueError(f"{reg['key']} 의 periods 가 서울 전체와 다릅니다")
        if len(reg["values"]) != n:
            raise ValueError(f"{reg['key']} 의 values 길이가 다릅니다")
        key = NAME_MAP.get(reg["key"], reg["key"])
        series[key] = reg["values"]

    # 주간 변동률 (%) — 첫 주(2024-01-01)는 직전 주가 없으므로 제외(추정 금지)
    seoul_pct = [None] + [pct(values[i], values[i - 1]) for i in range(1, n)]
    notes = streak_notes(seoul_pct)

    weeks = []
    for i in range(1, n):
        vals = {}
        for key, arr in series.items():
            p = pct(arr[i], arr[i - 1])
            if p is not None:
                vals[key] = r2(p)
        weeks.append({
            "baseDate": periods[i],
            "seoul": r2(seoul_pct[i]),
            "capital": None,
            "seoulIndex": round(values[i], 2),
            "values": vals,
            "seoulNote": notes[i],
        })

    latest = weeks[-1]
    li = n - 1
    # 최신 주차 1년 전 대비 (52주 전 지수) — annual
    annual = None
    if li >= 52:
        av = {}
        for key, arr in series.items():
            p = pct(arr[li], arr[li - 52])
            if p is not None:
                av[key] = r2(p)
        annual = {
            "seoul": r2(pct(values[li], values[li - 52])),
            "capital": None,
            "values": av,
            "note": "1년 전 대비",
        }
    latest["annual"] = annual
    latest["capitalNote"] = (
        f"전세가격지수 {latest['seoulIndex']:.2f} · 4주 전 대비 {pct(values[li], values[li - 4]):+.1f}%"
        f" · 1년 전 대비 {pct(values[li], values[li - 52]):+.1f}%"
    )

    doc = {
        "source": "한국부동산원 주간 아파트 전세가격 동향",
        "note": (
            "집값 전망 연구소(houseprice-outlook.app/data/jeonse) 공개 주간 전세가격지수 시계열"
            "(2024-01-01~)에서 주간 변동률(%)을 산출. 원천 한국부동산원 주간 아파트 전세가격 동향. "
            "수도권 전체 실측 시계열은 원천에 없어 null. 지도 도형이 없는 의왕시·수원시팔달구·수원시장안구는 values 에만 있음."
        ),
        "baseDate": latest["baseDate"],
        "seoul": latest["seoul"],
        "seoulNote": latest["seoulNote"],
        "capital": None,
        "capitalNote": latest["capitalNote"],
        "seoulIndex": latest["seoulIndex"],
        "jeonseRatio": ratio,
        "values": latest["values"],
        "weeks": weeks,
        "annual": annual,
    }
    return doc


def verify(doc) -> list[str]:
    problems = []
    if doc["baseDate"] != "2026-12-28":
        problems.append(f"baseDate 가 2026-12-28 이 아닙니다: {doc['baseDate']}")
    if abs(doc["seoul"] - CHECK_LATEST["seoul"]) > 1e-9:
        problems.append(f"서울 전체 {doc['seoul']} != {CHECK_LATEST['seoul']}")
    for k, want in CHECK_LATEST.items():
        if k == "seoul":
            continue
        got = doc["values"].get(k)
        if got is None or abs(got - want) > 1e-9:
            problems.append(f"{k} {got} != {want}")
    if len(doc["weeks"]) < 100:
        problems.append(f"weeks 수가 너무 적습니다: {len(doc['weeks'])}")
    if doc["weeks"][-1]["baseDate"] != doc["baseDate"]:
        problems.append("마지막 주차와 baseDate 불일치")
    # 광역시·개인 메모 혼입 점검
    blob = json.dumps(doc, ensure_ascii=False)
    for bad in ("목동", "6단지", "최종철", "유영희", "010-"):
        if bad in blob:
            problems.append(f"공개 데이터에 사설 문자열 발견: {bad}")
    return problems


def targets(auction_repo: Path):
    out = [auction_repo / "data" / "weekly-jeonse.json"]
    base = auction_repo.parent  # work/
    for sib in ("graph", "assist"):
        p = base / sib / "data"
        if p.is_dir():
            out.append(p / "weekly-jeonse.json")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=SRC_URL)
    ap.add_argument("--html", help="미리 받아 둔 HTML 파일로 오프라인 실행")
    ap.add_argument("--out", help="이 파일 한 곳에만 저장")
    ap.add_argument("--check", action="store_true", help="저장하지 않고 검증만")
    args = ap.parse_args()

    html = Path(args.html).read_text(encoding="utf-8") if args.html else fetch_html(args.url)
    doc = build(html)
    problems = verify(doc)

    print(f"baseDate={doc['baseDate']} · weeks={len(doc['weeks'])} · regions={len(doc['values'])}")
    print(f"서울 {doc['seoul']:+.2f}% · {doc['seoulNote']} · 지수 {doc['seoulIndex']}")
    print(f"capital={doc['capital']} · {doc['capitalNote']}")
    print("검증값:", {k: doc['values'].get(k) for k in ('송파구', '강동구', '용산구', '영등포구', '강남구', '과천시')})
    print("annual:", doc['annual'] and {k: doc['annual'][k] for k in ('seoul', 'note')})
    print("jeonseRatio:", doc.get('jeonseRatio'))
    if problems:
        for p in problems:
            print("  ✗", p)
        print("검증 실패 — 저장하지 않았습니다.")
        return 1
    print("검증 통과 (2026-12-28 실측값 일치)")

    if args.check:
        return 0
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    if args.out:
        outs = [Path(args.out)]
    else:
        repo = Path(__file__).resolve().parent.parent
        outs = targets(repo)
    for p in outs:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"  ✓ {p} ({p.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
