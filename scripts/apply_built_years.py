#!/usr/bin/env python3
"""급매탐색 TOP 20(data/bargain_top20.json)의 각 항목에 준공년도 `built`(YYYY)를
`data/built_years.json` 매핑 사전에서 자동으로 채운다 (2026-12-22 사용자 요청 #54380).

- 순위가 바뀌어 다른 대장 단지가 올라와도 사전에 이름이 있으면 자동으로 붙는다.
- 사전에 없는 신규 단지는 아래처럼 사용승인연도를 확인해(건축물대장·K-apt·네이버 부동산)
  `--set` 으로 추가한 뒤 다시 실행한다.
      python3 scripts/apply_built_years.py --set "새단지이름=2021"
- 사용법:
      python3 scripts/apply_built_years.py                # 사전 적용 후 저장
      python3 scripts/apply_built_years.py --check        # 저장 없이 누락만 점검
      python3 scripts/apply_built_years.py --copy-to ../assist/data/bargain_top20.json
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DICT = ROOT / 'data' / 'built_years.json'
DEFAULT_BARGAIN = ROOT / 'data' / 'bargain_top20.json'


def load_dict(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    years = data.get('years')
    if not isinstance(years, dict):  # 평면 사전(name -> YYYY)도 허용
        years = {k: v for k, v in data.items() if isinstance(v, int) and not k.startswith('_')}
        data = {'years': years}
    return data, years


def with_built(item, built):
    """`built` 키를 `hh` 바로 뒤에 놓이도록 재구성한다."""
    out = {}
    for k, v in item.items():
        if k == 'built':
            continue
        out[k] = v
        if k == 'hh':
            out['built'] = built
    if 'built' not in out:
        out['built'] = built
    return out


def main():
    ap = argparse.ArgumentParser(description='급매탐색 bargain_top20.json에 준공년도(built) 자동 매핑')
    ap.add_argument('--dict', dest='dict_path', default=str(DEFAULT_DICT))
    ap.add_argument('--bargain', dest='bargain_path', default=str(DEFAULT_BARGAIN))
    ap.add_argument('--check', action='store_true', help='파일을 쓰지 않고 누락만 점검')
    ap.add_argument('--set', action='append', default=[], metavar='이름=YYYY',
                    help='built_years.json 사전에 신규 단지의 사용승인연도를 추가')
    ap.add_argument('--copy-to', default=None, help='적용한 bargain_top20.json을 이 경로로도 복사')
    args = ap.parse_args()

    dict_path = Path(args.dict_path)
    bargain_path = Path(args.bargain_path)
    data, years = load_dict(dict_path)

    for pair in args.set:
        m = re.match(r'^(.+?)=(\d{4})$', pair.strip())
        if not m:
            sys.exit(f'--set 형식이 잘못됐어요: {pair!r}  (예: "새단지이름=2021")')
        years[m.group(1).strip()] = int(m.group(2))
        print(f'  + 사전에 추가: {m.group(1).strip()} → {m.group(2)}')

    if args.set and not args.check:
        data['updatedAt'] = date.today().isoformat()
        data['years'] = years
        dict_path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    bargain = json.loads(bargain_path.read_text(encoding='utf-8'))
    assigned = 0
    missing = []
    for area_key, area in (bargain.get('areas') or {}).items():
        items = area.get('items') or []
        new_items = []
        for it in items:
            name = it.get('name', '')
            yr = years.get(name)
            if yr is None:
                missing.append((area_key, name))
                new_items.append(it)
                continue
            new_items.append(with_built(it, int(yr)))
            assigned += 1
        area['items'] = new_items

    print(f'준공년도 매핑: {assigned}개 항목 적용 · 누락 {len(missing)}개')
    if missing:
        print('사전(built_years.json)에 없는 단지 — 사용승인연도를 확인해 --set 으로 추가하세요:')
        for area_key, name in missing:
            print(f'  - [{area_key}㎡] {name}   →  python3 scripts/apply_built_years.py --set "{name}=YYYY"')
        if args.check:
            sys.exit(1)

    if args.check:
        return 0 if not missing else 1

    text = json.dumps(bargain, ensure_ascii=False, indent=1) + '\n'
    bargain_path.write_text(text, encoding='utf-8')
    print(f'written {bargain_path}')
    if args.copy_to:
        copy_path = Path(args.copy_to)
        copy_path.write_text(text, encoding='utf-8')
        print(f'copied  {copy_path}')
    return 0 if not missing else 1


if __name__ == '__main__':
    sys.exit(main())
