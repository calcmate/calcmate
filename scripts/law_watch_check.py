# -*- coding: utf-8 -*-
"""법령 개정 공포를 지금 확인해 화면에 보여 준다. 상태를 저장하거나 알림을 보내지 않는다 (AP-6.1).

사용: python scripts/law_watch_check.py [--since YYYY-MM-DD]
  --since: 이 날짜부터 공포된 개정을 모두 보여 준다. 기본은 docs/law_watch.yaml 의 confirmed_through.
종료 코드: 0 새 공포 없음 / 1 새 공포 있음 / 2 못 읽은 법령 있음
"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modules import law_watch as LW  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", type=lambda s: date.fromisoformat(s).isoformat())
    args = ap.parse_args(argv)
    wl = LW.load_watchlist()
    if args.since:
        wl.update(confirmed_through=args.since, confirmed_numbers=[])
    rep = LW.check(wl, {})
    print(f"확인 {len(rep['entries'])}/{len(wl['targets'])}개, {wl['confirmed_through']}부터 새 공포 {len(rep['new'])}건")
    for g in rep["new"]:
        print("\n" + LW.format_item(g))
    for e in rep["errors"]:
        print(f"\n[못 읽음] {e['target']['name']}: {e['error']}")
    return 2 if rep["errors"] else (1 if rep["new"] else 0)


if __name__ == "__main__":
    sys.exit(main())
