# -*- coding: utf-8 -*-
"""Tier2-B DB 템플릿과 원천 파일이 다른지 쓰기 없이 검사한다.

읽기 전용:
- SQLite를 mode=ro URI로 연다.
- DB 파일이나 디렉터리를 만들지 않는다.
- DB 템플릿을 갱신하지 않는다.

종료 코드:
- 0: 모든 템플릿이 원천 파일과 일치
- 1: 드리프트 발견
- 2: 검사 오류(DB/템플릿 없음, SQLite 오류 등)

CLI: python scripts/_check_tier2b_template_drift.py [--slug military-discharge-date]
"""
import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, ".")

from modules.app_factory import (  # noqa: E402
    MILITARY_DISCHARGE_SLUG as SLUG,
    get_tier2b_spec,
)


def _db_path(cfg: dict, sqlite_path: str = None) -> Path:
    if sqlite_path:
        return Path(sqlite_path)
    return Path(cfg.get("_root", ".")) / cfg.get("SQLITE_PATH", "data/blog_auto.db")


def _connect_ro(path: Path) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _result(status: str, slug: str, template_id, message: str) -> dict:
    return {"ok": status == "IN_SYNC", "status": status, "slug": slug,
            "template_id": template_id, "message": message}


def check(cfg: dict = None, slug: str = SLUG, template_id: str = None,
          sqlite_path: str = None) -> dict:
    """DB 템플릿과 스펙의 build_html()을 비교한다. 아무것도 쓰지 않는다."""
    spec = get_tier2b_spec(slug)
    if not spec:
        return _result("ERROR", slug, template_id, f"등록된 Tier2-B 스펙이 없음: {slug}")
    if cfg is None:
        from modules.config_loader import load_config
        cfg = load_config()
    path = _db_path(cfg, sqlite_path)
    if not path.is_file():
        return _result("ERROR", slug, template_id, f"SQLite DB 파일이 없음: {path}")
    try:
        conn = _connect_ro(path)
        try:
            if template_id is None:
                row = conn.execute(
                    "SELECT template_id FROM calculators WHERE slug = ?", (slug,)
                ).fetchone()
                if not row or not row["template_id"]:
                    return _result("ERROR", slug, None,
                                   f"{slug} 계산기 또는 template_id를 찾지 못함")
                template_id = row["template_id"]
            row = conn.execute(
                "SELECT html_template FROM app_templates WHERE template_id = ?",
                (template_id,),
            ).fetchone()
            if not row:
                return _result("ERROR", slug, template_id,
                               f"app_templates에 template_id가 없음: {template_id}")
            db_html = row["html_template"] or ""
        finally:
            conn.close()
    except sqlite3.Error as e:
        return _result("ERROR", slug, template_id, f"SQLite 읽기 실패: {e}")
    expected = spec["build_html"]()
    if db_html == expected:
        return _result("IN_SYNC", slug, template_id, "DB 템플릿이 원천 파일과 일치")
    return _result("DRIFT", slug, template_id, "DB 템플릿이 원천 파일과 다름")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Tier2-B DB 템플릿과 원천 파일의 차이를 쓰기 없이 검사한다."
    )
    parser.add_argument("--slug", default=SLUG, help="Tier2-B 계산기 slug")
    parser.add_argument("--template-id", default=None, help="app_templates template_id")
    parser.add_argument("--sqlite-path", default=None, help="SQLite DB 파일 경로")
    args = parser.parse_args(argv)
    result = check(slug=args.slug, template_id=args.template_id,
                   sqlite_path=args.sqlite_path)
    print(f"[{result['status']}] {result['slug']} ({result['template_id'] or '-'}) — {result['message']}")
    return {"IN_SYNC": 0, "DRIFT": 1}.get(result["status"], 2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
