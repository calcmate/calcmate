#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CI 드라이런용 최소 SQLite 스키마 초기화.

신규 CI 러너 DB에는 테이블이 없어서 시드 단계가 calculators를
strict 조회할 때 'no such table'로 실패한다. 시드 전에 빈 테이블을
만들어 둔다. CI 워크플로 전용이며 운영 DB에는 쓰지 않는다.
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 시드 단계가 읽고 쓰는 테이블의 최소 컬럼. 실제 컬럼은 insert 시
# SQLiteAdapter._ensure_table이 추가한다.
TABLES = {
    "calculators": 'CREATE TABLE IF NOT EXISTS "calculators" ("id" TEXT)',
    "app_templates": 'CREATE TABLE IF NOT EXISTS "app_templates" ("template_id" TEXT)',
}


def db_path_for(cfg: dict) -> Path:
    return Path(cfg.get("_root", ".")) / cfg.get("SQLITE_PATH", "data/blog_auto.db")


def init_ci_schema(cfg: dict) -> Path:
    path = db_path_for(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        for ddl in TABLES.values():
            conn.execute(ddl)
        conn.commit()
    finally:
        conn.close()
    return path


def main():
    from modules.config_loader import load_config
    path = init_ci_schema(load_config())
    print(f"[init_ci_db] schema ready: {path}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
