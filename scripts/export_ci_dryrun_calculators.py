#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""운영 DB의 계산기 정의에서 CI 드라이런용 시드 fixture를 추출한다.

드라이런(script.js 비교·GT parity)에 쓰이는 필드만 추출한다.
Usage: python scripts/export_ci_dryrun_calculators.py
"""
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIELDS = (
    "slug", "name", "formula", "input_schema", "output_schema",
    "labels", "status",
)
OUT = ROOT / "config" / "ci_dryrun_calculators.json"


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
    cfg = load_config()
    db_path = Path(cfg.get("_root", ".")) / cfg.get("SQLITE_PATH", "data/blog_auto.db")
    rows = export_rows(db_path)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[export] {len(rows)} calculators -> {OUT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
