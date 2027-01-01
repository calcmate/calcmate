# -*- coding: utf-8 -*-
"""본문 예시 검증 결과를 보여 준다 (AP-8.8). 읽기만 하고, 불일치가 있어도 종료 코드는 0이다.

사용: python scripts/check_content_examples.py [slug ...] [--as-of 2026-12-14] [--site-dir 경로] [--fill]
  --fill    검사 대신, 문장 틀에 계산기 결과를 채운 문장을 보여 준다(새 원고용)
  --as-of   페이지를 만든 요율 기준일. 생략하면 오늘(한국 시간)
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    from modules.content_examples import check_calculator, format_report
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--as-of")
    ap.add_argument("--site-dir", type=Path, default=ROOT / "data" / "workspace" / "_site")
    ap.add_argument("--fill", action="store_true")
    args = ap.parse_args(argv)
    slugs = args.slugs or sorted(p.parent.name for p in args.site_dir.glob("*/script.js"))
    for slug in slugs:
        page = args.site_dir / slug
        if not (page / "script.js").is_file():
            print(f"[본문 예시] {slug}: 페이지 없음")
            continue
        if args.fill:
            from modules.content_examples import fill_examples, load_spec
            for ex in fill_examples(slug, (page / "script.js").read_text(encoding="utf-8"), args.as_of) \
                    if load_spec(slug) is not None else []:
                print(f"[{slug}] {ex['where']}", *ex["lines"], sep="\n    ")
            continue
        report = check_calculator(slug, (page / "index.html").read_text(encoding="utf-8"),
                                  (page / "script.js").read_text(encoding="utf-8"), args.as_of)
        print("\n".join(format_report(report)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
