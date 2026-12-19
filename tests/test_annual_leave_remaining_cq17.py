# -*- coding: utf-8 -*-
"""CQ-17-03: annual-leave-remaining 공식 기준 대조·안내 회귀 테스트.

- 운영 JS(data/workspace/_site/annual-leave-remaining/script.js)를 Node로 실행해
  근로기준법 제60조 제1항·제2항·제4항 기준의 독립 기대값과 대조한다.
- 1개월 미만 내림, 조항 인용, 본문·Registry 정합성을 고정한다.
"""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"

NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")
    from modules.registry_loader import invalidate
    invalidate()


def _run(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("annual-leave-remaining", cases)
    assert meta.get("ok") is True, meta
    return results


# ── 공식 기준 비교 표 ────────────────────────────────────────────────────────
# 제60조제1항: 1년간 80% 이상 출근 시 15일
# 제60조제2항: 1년 미만·80% 미만 출근 시 1개월 개근마다 1일 (최대 11일, 1개월 미만은 미발생)
# 제60조제4항: 3년 이상 계속근로 시 최초 1년 초과 연수 매 2년마다 1일 가산, 총 25일 한도
OFFICIAL_CASES = [
    # (근속개월수, 기대 총 연차일수, 판정)
    (0, 0, "일치 (입사 직후)"),
    (1, 1, "일치 (1년 미만 1개월)"),
    (6, 6, "일치 (1년 미만 6개월)"),
    (11, 11, "일치 (1년 미만 최대 11일)"),
    (12, 15, "일치 (1년 경계, 제1항 15일)"),
    (23, 15, "일치 (1년 11개월)"),
    (24, 15, "일치 (2년, 가산 없음)"),
    (35, 15, "일치 (2년 11개월, 3년 전)"),
    (36, 16, "일치 (3년, 1일 가산)"),
    (60, 17, "일치 (5년, 2일 가산)"),
    (252, 25, "일치 (21년, 25일 상한)"),
    (300, 25, "일치 (25년, 상한 유지)"),
    (6.5, 6, "수정 (1개월 미만 내림 + 안내)"),
    (11.9, 11, "수정 (1개월 미만 내림 + 안내)"),
    (12.5, 15, "수정 (1개월 미만 내림 + 안내)"),
]


def test_official_table_matches_operating_js():
    results = _run([{"months_of_service": m, "used_days": 0} for m, _, _ in OFFICIAL_CASES])
    for (months, expected, judgment), out in zip(OFFICIAL_CASES, results):
        assert out is not None, months
        assert out["total_days"] == expected, (months, judgment, out)
        assert float(out["total_days"]).is_integer(), (months, out)
        assert out["remaining_days"] == expected
        fold_notice = any("내림" in n and "1개월 미만" in n for n in out["notices"])
        assert fold_notice == (months != int(months)), (months, out["notices"])


def test_remaining_days_subtract_used_days():
    results = _run([
        {"months_of_service": 24, "used_days": 5},
        {"months_of_service": 12, "used_days": 2.5},
        {"months_of_service": 6, "used_days": 6},
    ])
    assert results[0]["remaining_days"] == 10
    assert results[1]["remaining_days"] == 12.5
    assert results[2]["remaining_days"] == 0


def test_overuse_keeps_negative_with_notice():
    out = _run([{"months_of_service": 12, "used_days": 20}])[0]
    assert out["total_days"] == 15
    assert out["remaining_days"] == -5
    notice = [n for n in out["notices"] if "초과" in n]
    assert len(notice) == 1
    assert "취업규칙" in notice[0]


def test_input_validation_returns_none():
    results = _run([
        {"months_of_service": -1, "used_days": 0},
        {"months_of_service": 12, "used_days": -1},
    ])
    assert results == [None, None]


def test_assumption_notice_present():
    out = _run([{"months_of_service": 12, "used_days": 0}])[0]
    assert any(
        "매월 개근" in n and "80% 이상 출근" in n and "제60조 제1항·제2항" in n
        for n in out["notices"]
    )


def test_formula_citations_match_applicable_paragraphs():
    under_12 = _run([{"months_of_service": 6, "used_days": 0}])[0]
    assert "제60조 제2항" in under_12["_formula"]
    assert "제1항" not in under_12["_formula"]
    one_to_two_years = _run([{"months_of_service": 24, "used_days": 0}])[0]
    assert "제60조 제1항" in one_to_two_years["_formula"]
    assert "제4항" not in one_to_two_years["_formula"]
    three_years = _run([{"months_of_service": 36, "used_days": 0}])[0]
    assert "제60조 제1항·제4항" in three_years["_formula"]


def test_page_copy_mentions_floor_and_assumptions():
    html = (SITE / "annual-leave-remaining" / "index.html").read_text(encoding="utf-8")
    assert "1개월 미만 근속 기간은 발생 일수에서 제외" in html
    assert "1년간 80% 이상 출근을 전제로 계산" in html


def test_registry_documents_new_rule():
    import yaml
    registry = yaml.safe_load(
        (ROOT / "docs" / "registry" / "labor_af.yaml").read_text(encoding="utf-8"))
    entry = registry["annual-leave-remaining"]
    emphasize = " ".join(entry["writer_context"]["emphasize"])
    assert "25일 상한" in emphasize
    assert "1개월 미만 근속은 발생 일수에서 제외" in emphasize
    checklist = {c["id"]: c for c in entry["review_checklist"]}
    assert "full_months=floor(months_of_service)" in checklist["formula_accuracy"]["display_value"]
