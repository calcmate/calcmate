# -*- coding: utf-8 -*-
"""계산기 등록 점검 (AP-9.3). 읽기만 한다. 빠진 등록이 있으면 종료 코드 1.

사용: python scripts/check_calculator_registration.py [slug ...] [--quiet]
  --quiet   '확인' 항목은 숨기고 빠진 것만 보여 준다
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main(argv=None) -> int:
    from modules.calculator_registration import MISSING, report
    sys.stdout.reconfigure(encoding="utf-8")         # Windows에서 파일로 넘겨도 멈추지 않게 한다
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    bad = 0
    for slug, rows in report(args.slugs).items():
        missing = [r for r in rows if r[0] == MISSING]
        bad += len(missing)
        print(f"{slug}: {'빠진 등록 ' + str(len(missing)) + '곳' if missing else '빠진 등록 없음'}")
        for level, where, what in rows:
            if level == MISSING or not args.quiet:
                print(f"  [{'빠짐' if level == MISSING else '확인'}] {where} — {what}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
