# -*- coding: utf-8 -*-
"""tests/test_valid_calculators_db_change.py

_load_valid_calculators_block()의 DB 변경 반영 및 정렬 동작을 회귀 검증한다.

기존 test_valid_calculators_dynamic.py와 중복되지 않는 영역만 테스트:
- TEST A: DB 변경 후 재조회 시 최신 목록 반영
- TEST B: 반환 문자열이 sorted(lines) 순서를 따르는지
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.db.sqlite_adapter import SQLiteAdapter
from content.calculator.writer import _load_valid_calculators_block


def _cfg(tmp_path, db_name: str = "test_valid_calc.db") -> dict:
    return {"DB_ADAPTER": "sqlite", "SQLITE_PATH": db_name, "_root": str(tmp_path)}


def _seed(cfg, rows):
    db = SQLiteAdapter(cfg)
    for row in rows:
        db.insert("calculators", row)
    return db


class TestDbChangeReflection:
    """TEST A — DB 변경 후 재조회 시 최신 목록 반영."""

    def test_new_active_calculator_appears_on_second_call(self, tmp_path):
        """최초 조회 후 새 active 계산기를 추가하면 두 번째 호출에 반영된다."""
        cfg = _cfg(tmp_path)
        _seed(cfg, [
            {"id": "calc_1", "slug": "first-calc", "name": "첫번째계산기", "status": "active"},
        ])

        # 첫 번째 호출
        block1 = _load_valid_calculators_block(cfg)
        assert "first-calc" in block1
        assert "첫번째계산기" in block1

        # DB에 새로운 active 계산기 추가
        _seed(cfg, [
            {"id": "calc_2", "slug": "second-calc", "name": "두번째계산기", "status": "active"},
        ])

        # 두 번째 호출 (캐시 없으므로 즉시 반영되어야 함)
        block2 = _load_valid_calculators_block(cfg)
        assert "first-calc" in block2
        assert "첫번째계산기" in block2
        assert "second-calc" in block2
        assert "두번째계산기" in block2

    def test_inactive_to_active_transition(self, tmp_path):
        """inactive에서 active로 상태 변경 시 다음 호출에 반영된다."""
        cfg = _cfg(tmp_path)
        _seed(cfg, [
            {"id": "calc_1", "slug": "toggle-calc", "name": "토글계산기", "status": "inactive"},
        ])

        block1 = _load_valid_calculators_block(cfg)
        assert "toggle-calc" not in block1  # inactive라서 미포함

        # 상태를 active로 변경 (id 기준 update)
        db = SQLiteAdapter(cfg)
        db.update("calculators", "calc_1", {"status": "active"})

        block2 = _load_valid_calculators_block(cfg)
        assert "toggle-calc" in block2
        assert "토글계산기" in block2


class TestSortingBehavior:
    """TEST B — 정렬 규칙 검증 (현재 구현: sorted(lines))."""

    def test_alphabetical_sort_by_formatted_string(self, tmp_path):
        """sorted(lines) 순서대로 정렬되어 반환된다.
        lines 형식: '- 이름 (slug)' → 전체 문자열 기준 사전순 정렬.
        """
        cfg = _cfg(tmp_path)
        # 이름과 slug가 서로 다른 순서가 되도록 삽입
        _seed(cfg, [
            {"id": "calc_1", "slug": "zebra-calc", "name": "제브라계산기", "status": "active"},
            {"id": "calc_2", "slug": "alpha-calc", "name": "알파계산기", "status": "active"},
            {"id": "calc_3", "slug": "beta-calc", "name": "베타계산기", "status": "active"},
        ])

        block = _load_valid_calculators_block(cfg)
        lines = [l.strip() for l in block.strip().split("\n") if l.strip()]

        # sorted(lines) 결과와 정확히 일치해야 함
        expected = sorted([
            "- 알파계산기 (alpha-calc)",
            "- 베타계산기 (beta-calc)",
            "- 제브라계산기 (zebra-calc)",
        ])
        assert lines == expected

    def test_sort_by_name_then_slug(self, tmp_path):
        """이름이 같을 때 slug로 2차 정렬되는지 확인."""
        cfg = _cfg(tmp_path)
        _seed(cfg, [
            {"id": "calc_1", "slug": "b-slug", "name": "동일이름", "status": "active"},
            {"id": "calc_2", "slug": "a-slug", "name": "동일이름", "status": "active"},
        ])

        block = _load_valid_calculators_block(cfg)
        lines = [l.strip() for l in block.strip().split("\n") if l.strip()]

        expected = sorted([
            "- 동일이름 (a-slug)",
            "- 동일이름 (b-slug)",
        ])
        assert lines == expected