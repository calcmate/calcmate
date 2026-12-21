#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""운영 DB의 계산기 정의에서 CI 드라이런용 시드 fixture를 추출한다.

생성기 입력에 필요한 필드만 추출한다(article_content 제외).
Usage: python scripts/export_ci_dryrun_calculators.py [--out PATH] [--db PATH]
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIELDS = (
    "slug", "name", "category", "calculator_type",
    "seo_title", "seo_desc", "formula", "input_schema", "output_schema",
    "labels", "template_id", "faq", "status",
)
DEFAULT_OUT = ROOT / "config" / "ci_dryrun_calculators.json"


def export_rows(db_path: Path) -> list[dict]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute("SELECT * FROM calculators")]
    finally:
        conn.close()
    out = [{f: str(r.get(f) or "") for f in FIELDS} for r in rows]
    out.sort(key=lambda x: x["slug"])
    return out


def main():
    from modules.config_loader import load_config
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--db", default=None)
    args = ap.parse_args()
    if args.db:
        db_path = Path(args.db)
    else:
        cfg = load_config()
        db_path = Path(cfg.get("_root", ".")) / cfg.get("SQLITE_PATH", "data/blog_auto.db")
    rows = export_rows(db_path)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[export] {len(rows)} calculators -> {out_path}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
