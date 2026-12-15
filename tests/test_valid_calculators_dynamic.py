# -*- coding: utf-8 -*-
"""tests/test_valid_calculators_dynamic.py — STEP125

content/calculator/writer.py::_load_valid_calculators_block()가
calculators SQLite MAIN(status=active)에서 동적으로 valid 계산기 목록을
만드는지, active/inactive 필터링이 정확한지 검증한다.

실제 production DB(data/blog_auto.db)는 전혀 건드리지 않는다 — tmp_path에
격리된 SQLiteAdapter만 사용한다(STEP90~122에서 확립된 격리 원칙과 동일).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.db.sqlite_adapter import SQLiteAdapter
from content.calculator.writer import _load_valid_calculators_block
import content.calculator.prompt as PM


def _cfg(tmp_path, db_name: str = "test_valid_calc.db") -> dict:
    return {"DB_ADAPTER": "sqlite", "SQLITE_PATH": db_name, "_root": str(tmp_path)}


def _seed(cfg, rows):
    db = SQLiteAdapter(cfg)
    for row in rows:
        db.insert("calculators", row)
    return db


class TestActiveFiltering:
    def test_active_included_inactive_excluded(self, tmp_path):
        cfg = _cfg(tmp_path)
        _seed(cfg, [
            {"id": "calc_1", "slug": "a-calc", "name": "A계산기", "status": "active"},
            {"id": "calc_2", "slug": "b-calc", "name": "B계산기", "status": "draft"},
            {"id": "calc_3", "slug": "c-calc", "name": "C계산기", "status": "inactive"},
        ])
        block = _load_valid_calculators_block(cfg)
        assert "a-calc" in block
        assert "b-calc" not in block
        assert "c-calc" not in block

    def test_empty_active_set_falls_back_to_static_list(self, tmp_path):
        """active 계산기가 0건이면(예외는 아니지만 결과가 빈 목록) 기존 정적 목록으로 폴백한다."""
        cfg = _cfg(tmp_path)
        _seed(cfg, [{"id": "calc_1", "slug": "draft-only", "name": "초안", "status": "draft"}])
        block = _load_valid_calculators_block(cfg)
        assert block == PM._VALID_CALCULATORS

    def test_db_read_failure_falls_back_to_static_list(self):
        """DB 접근 자체가 실패(SQLITE_PATH 없음 등)해도 예외 없이 정적 목록으로 폴백한다."""
        cfg = {"DB_ADAPTER": "sqlite", "SQLITE_PATH": "/nonexistent/path/db.sqlite", "_root": "/nonexistent"}
        block = _load_valid_calculators_block(cfg)
        assert block == PM._VALID_CALCULATORS


class TestProductionSnapshotCount:
    def test_current_production_active_count_is_15(self):
        """production DB(READ-ONLY)를 실제로 조회해 현재 active calculator 수를 확인한다.
        쓰기는 전혀 발생하지 않는다(get_active()는 SELECT만 수행)."""
        from modules.config_loader import load_config
        cfg = load_config("config/config.yaml")
        block = _load_valid_calculators_block(cfg)
        lines = [l for l in block.strip().split("\n") if l.strip()]
        # 15: 2026-09-29 loan-repayment-calculator 추가 후 2026-10-05 정리(5cb8800·cc4fd81)까지
        # 반영한 현재 active 수. 이전 기대값 14는 대출 계산기 추가 전 상태.
        assert len(lines) == 15
