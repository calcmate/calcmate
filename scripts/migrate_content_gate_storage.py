# -*- coding: utf-8 -*-
"""W5 마이그레이션: 콘텐츠 게이트 저장 스키마 (SQLite).

대상 테이블 (append-only, Sheets 제외):
  - content_gate_runs
  - content_reviews
  - skip_policies

근거: docs/calculator_factory/CALCMATE-W5-CONTENT-GATE-STORAGE-SCHEMA-PROPOSAL-READONLY-01.md
      docs/calculator_factory/CQ24-D3_판정_지문_계약.md

- GATE_VERSION / numscan_version은 변경하지 않는다 (스키마는 판정 로직이 아님).
- idempotent: CREATE TABLE IF NOT EXISTS / CREATE INDEX IF NOT EXISTS.
- 기존 테이블·데이터는 수정하지 않는다. 신규 테이블 추가만 수행한다.
- 실행: python scripts/migrate_content_gate_storage.py [--db-path PATH]
  기본 DB 경로: data/blog_auto.db (프로젝트 루트 기준).
"""
import argparse
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))


CONTENT_GATE_RUNS_DDL = """
CREATE TABLE IF NOT EXISTS content_gate_runs (
    run_id               TEXT PRIMARY KEY NOT NULL,
    slug                 TEXT NOT NULL,
    calc_id              TEXT,
    mode                 TEXT NOT NULL,
    scope                TEXT NOT NULL,
    observed_at          TEXT NOT NULL,
    gate_version         TEXT NOT NULL,
    numscan_version      TEXT NOT NULL,
    policy_fingerprint   TEXT NOT NULL,
    input_fp_hash        TEXT,
    target_slug          TEXT NOT NULL,
    content_hash         TEXT NOT NULL,
    ssot_status          TEXT NOT NULL,
    ssot_version         TEXT,
    ssot_items_hash      TEXT,
    examples_hash        TEXT,
    engine_basis         TEXT,
    engine_hash          TEXT,
    gates_json           TEXT NOT NULL,
    numscan_json         TEXT NOT NULL,
    review_items_hash    TEXT NOT NULL,
    verdict              TEXT NOT NULL,
    verdict_reasons_json TEXT NOT NULL,
    review_required      INTEGER NOT NULL,
    ssot_evidence_json   TEXT,
    error                TEXT,
    created_at           TEXT NOT NULL
);
"""

CONTENT_REVIEWS_DDL = """
CREATE TABLE IF NOT EXISTS content_reviews (
    review_id               TEXT PRIMARY KEY NOT NULL,
    run_id                  TEXT REFERENCES content_gate_runs(run_id),
    slug                    TEXT NOT NULL,
    bound_input_fp_hash     TEXT NOT NULL,
    bound_review_items_hash TEXT NOT NULL,
    bound_gate_results      TEXT,
    decision                TEXT NOT NULL,
    reviewer                TEXT NOT NULL,
    reviewed_at             TEXT NOT NULL,
    evidence_ref            TEXT,
    evidence_sha256         TEXT,
    created_at              TEXT NOT NULL
);
"""

SKIP_POLICIES_DDL = """
CREATE TABLE IF NOT EXISTS skip_policies (
    policy_ref           TEXT PRIMARY KEY NOT NULL,
    gate_id              TEXT NOT NULL,
    scope_json           TEXT NOT NULL,
    reason               TEXT NOT NULL,
    approved_by          TEXT NOT NULL,
    approved_at          TEXT NOT NULL,
    valid_until          TEXT,
    review_condition     TEXT,
    revoked              INTEGER NOT NULL,
    counts_as_satisfied  INTEGER NOT NULL,
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL
);
"""

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_cgr_slug_observed ON content_gate_runs(slug, observed_at);",
    "CREATE INDEX IF NOT EXISTS idx_cgr_slug_inputfp ON content_gate_runs(slug, input_fp_hash);",
    "CREATE INDEX IF NOT EXISTS idx_cgr_verdict ON content_gate_runs(verdict);",
    "CREATE INDEX IF NOT EXISTS idx_cr_slug_boundfp ON content_reviews(slug, bound_input_fp_hash);",
    "CREATE INDEX IF NOT EXISTS idx_cr_reviewer ON content_reviews(reviewer);",
    "CREATE INDEX IF NOT EXISTS idx_sp_gateid ON skip_policies(gate_id);",
    "CREATE INDEX IF NOT EXISTS idx_sp_revoked ON skip_policies(revoked);",
]


def apply_migration(conn: sqlite3.Connection) -> None:
    """주어진 연결에 마이그레이션을 적용한다 (트랜잭션 커밋 포함)."""
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(
        CONTENT_GATE_RUNS_DDL
        + CONTENT_REVIEWS_DDL
        + SKIP_POLICIES_DDL
        + "\n".join(INDEXES)
    )
    conn.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description="W5 content gate storage schema migration")
    parser.add_argument(
        "--db-path",
        default=str(BASE / "data" / "blog_auto.db"),
        help="SQLite DB 경로 (기본: data/blog_auto.db)",
    )
    args = parser.parse_args()

    db_path = Path(args.db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    try:
        apply_migration(conn)
    finally:
        conn.close()

    print(f"[W5 migration] applied to {db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
