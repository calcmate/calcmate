# -*- coding: utf-8 -*-
"""영향 계산기의 기존 검증을 지금 다시 돌려 화면에 보여 준다. 저장하거나 알리지 않는다 (AP-6.2).

    python scripts/impact_recheck.py --law 국민연금법 --as-of 2027-01-01
    python scripts/impact_recheck.py --all --as-of 2027-01-01
종료 코드: 0 모두 통과 / 1 확인할 것 있음 / 2 검증을 끝내지 못함
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modules import impact_recheck as IR  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--law", help="docs/law_watch.yaml에 있는 법령 이름")
    g.add_argument("--all", action="store_true", help="감시 목록의 모든 계산기")
    g.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--as-of", type=lambda s: date.fromisoformat(s).isoformat(), action="append", default=[])
    args = ap.parse_args(argv)
    if args.worker:
        out = IR.check_here(json.loads(sys.stdin.read()))
        print("__RECHECK__" + json.dumps(out, ensure_ascii=False) + "__RECHECK__")
        return 0

    from modules.law_watch import load_watchlist
    from modules.registry_loader import rate_as_of
    targets = [t for t in load_watchlist()["targets"]
               if args.all or t["name"].replace(" ", "") == args.law.replace(" ", "")]
    if not targets:
        print(f"감시 목록에 없는 법령: {args.law}")
        return 2
    items = [{"effective": args.as_of, "calculators": IR.affected(t)} for t in targets]
    today = rate_as_of()
    try:
        rows = IR.recheck(items, today)
    except IR.RecheckError as e:
        print(f"[실패] {e}")
        return 2
    print("\n\n".join(IR.summary_lines(rows, today)))
    print("\n" + IR.NOTE)
    return 1 if any(r["problem"] for r in rows) else 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stdin):
        s.reconfigure(encoding="utf-8")
    sys.exit(main())
