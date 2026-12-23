# -*- coding: utf-8 -*-
"""tests/test_min_wage_hardening.py — 최저임금 폴백 제거 및 검증 경로 정합성 회귀 테스트.

CALCMATE-MIN-WAGE-FALLBACK-HARDENING-IMPLEMENTATION-01 에서 추가.
운영 데이터/생성 산출물을 변경하지 않고, modules.app_generator 함수 단위로 격리 테스트한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import modules.app_generator as ag
from deployed_snapshot import use_build
from modules.registry_loader import load_registry

SLUG = "unemployment-benefit"


def _registry(ba: dict) -> dict:
    return {SLUG: {"benefit_amounts": ba}}


# ── _require_positive_int ──────────────────────────────────────────────

def test_require_positive_int_valid_int():
    assert ag._require_positive_int(10320, "최저임금") == 10320


def test_require_positive_int_valid_numeric_str():
    assert ag._require_positive_int("10320", "최저임금") == 10320


@pytest.mark.parametrize("value", [None, ""])
def test_require_positive_int_missing(value):
    with pytest.raises(ValueError, match="누락되었"):
        ag._require_positive_int(value, "최저임금")


@pytest.mark.parametrize("value", ["abc", "10,320"])
def test_require_positive_int_invalid(value):
    with pytest.raises(ValueError, match="유효하지"):
        ag._require_positive_int(value, "최저임금")


@pytest.mark.parametrize("value", [0, -1, -100])
def test_require_positive_int_non_positive(value):
    with pytest.raises(ValueError, match="양수여야"):
        ag._require_positive_int(value, "최저임금")


# ── D1-P2 (H1): bool·정수 아닌 실수는 int()로 조용히 변환하지 않는다 ────

@pytest.mark.parametrize("value", [True, False, 10320.5, 0.9, float("nan"), float("inf")])
def test_require_positive_int_rejects_bool_and_non_integer_float(value):
    with pytest.raises(ValueError, match="유효하지"):
        ag._require_positive_int(value, "최저임금")


def test_require_positive_int_integral_float_keeps_existing_behavior():
    assert ag._require_positive_int(10320.0, "최저임금") == 10320


# ── 수정 A: unemployment-benefit min_wge_hourly 폴백 제거 ──────────────

def test_compute_js_normal_min_wge_passed(monkeypatch):
    monkeypatch.setattr(ag, "_registry", lambda: _registry({"min_wage_hourly": 10320, "daily_max": 68100}))
    js = ag._compute_js({"slug": SLUG})
    assert "var DAILY_MIN = 66048;" in js
    assert "var DAILY_MAX = 68100;" in js


@pytest.mark.parametrize("ba", [
    {},                                 # benefit_amounts 누락
    {"min_wage_hourly": None},           # None
    {"min_wage_hourly": ""},             # 빈 문자열
    {"min_wage_hourly": "abc"},          # 잘못된 자료형
    {"min_wage_hourly": 0},              # 0
    {"min_wage_hourly": -100},           # 음수
])
def test_compute_js_min_wge_invalid_raises(monkeypatch, ba):
    monkeypatch.setattr(ag, "_registry", lambda: _registry(ba))
    with pytest.raises(ValueError):
        ag._compute_js({"slug": SLUG})


def test_compute_js_benefit_amounts_not_dict_raises(monkeypatch):
    monkeypatch.setattr(ag, "_registry", lambda: {SLUG: {"min_wage_hourly": 5}})
    with pytest.raises(ValueError, match="레지스트리에"):
        ag._compute_js({"slug": SLUG})


# ── D1-P2: unemployment-benefit daily_max 66000 폴백 제거 ──────────────

@pytest.mark.parametrize("daily_max", [68100, "68100"])
def test_compute_js_daily_max_valid(monkeypatch, daily_max):
    monkeypatch.setattr(ag, "_registry", lambda: _registry({"min_wage_hourly": 10320, "daily_max": daily_max}))
    assert "var DAILY_MAX = 68100;" in ag._compute_js({"slug": SLUG})


@pytest.mark.parametrize("ba", [
    {"min_wage_hourly": 10320},                        # daily_max 키 누락
    {"min_wage_hourly": 10320, "daily_max": None},     # None
    {"min_wage_hourly": 10320, "daily_max": ""},       # 빈 문자열
    {"min_wage_hourly": 10320, "daily_max": 0},        # 0
    {"min_wage_hourly": 10320, "daily_max": -68100},   # 음수
    {"min_wage_hourly": 10320, "daily_max": "abc"},    # 잘못된 자료형
    {"min_wage_hourly": 10320, "daily_max": "68,100"},
    {"min_wage_hourly": 10320, "daily_max": [68100]},
    {"min_wage_hourly": 10320, "daily_max": True},     # bool
    {"min_wage_hourly": 10320, "daily_max": 68100.9},  # 정수 아닌 실수(잘라내지 않음)
])
def test_compute_js_daily_max_invalid_raises(monkeypatch, ba):
    monkeypatch.setattr(ag, "_registry", lambda: _registry(ba))
    with pytest.raises(ValueError, match="daily_max"):
        ag._compute_js({"slug": SLUG})


def test_generate_calculator_daily_max_missing_produces_no_js(monkeypatch):
    """실패 시 잘못된 script.js가 만들어지지 않는다(예외가 호출자까지 전달됨)."""
    monkeypatch.setattr(ag, "_registry", lambda: _registry({"min_wage_hourly": 10320}))
    with pytest.raises(ValueError, match="daily_max"):
        ag.generate_js({"slug": SLUG})


# ── D1-P2: 예시 빌더 daily_max 66000 / min_wage_hourly 10030 폴백 제거 ──

def _eb_registry(monkeypatch, ba):
    from content.calculator import example_builder as EB
    reg = {SLUG: {"benefit_amounts": ba, "benefit_days_table": {
        "under_50": [{"months_lo": 0, "months_hi": None, "days": 120}],
        "age_50_plus": [{"months_lo": 0, "months_hi": None, "days": 120}]}}}
    monkeypatch.setattr(EB, "load_registry", lambda *a, **k: reg)
    return EB


def test_example_builder_valid_uses_registry_values(monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-31")
    EB = _eb_registry(monkeypatch, {"daily_max": 68100, "min_wage_hourly": 10320})
    ctx = EB.build_example_context({"slug": SLUG})
    dailies = [e["result"]["daily_benefit"] for e in ctx["verified_examples"]]
    assert max(dailies) == 68100
    assert 66048 in dailies


@pytest.mark.parametrize("ba, field", [
    ({"min_wage_hourly": 10320}, "daily_max"),
    ({"min_wage_hourly": 10320, "daily_max": None}, "daily_max"),
    ({"min_wage_hourly": 10320, "daily_max": ""}, "daily_max"),
    ({"min_wage_hourly": 10320, "daily_max": 0}, "daily_max"),
    ({"min_wage_hourly": 10320, "daily_max": -1}, "daily_max"),
    ({"min_wage_hourly": 10320, "daily_max": "abc"}, "daily_max"),
    ({"min_wage_hourly": 10320, "daily_max": True}, "daily_max"),
    ({"min_wage_hourly": 10320, "daily_max": 68100.9}, "daily_max"),
    ({"daily_max": 68100}, "min_wage_hourly"),
    ({"daily_max": 68100, "min_wage_hourly": None}, "min_wage_hourly"),
    ({"daily_max": 68100, "min_wage_hourly": ""}, "min_wage_hourly"),
    ({"daily_max": 68100, "min_wage_hourly": 0}, "min_wage_hourly"),
    ({"daily_max": 68100, "min_wage_hourly": -10320}, "min_wage_hourly"),
    ({"daily_max": 68100, "min_wage_hourly": "abc"}, "min_wage_hourly"),
    ({"daily_max": 68100, "min_wage_hourly": False}, "min_wage_hourly"),
    ({"daily_max": 68100, "min_wage_hourly": 10320.5}, "min_wage_hourly"),
    ({}, "benefit_amounts"),
])
def test_example_builder_invalid_raises_no_examples(monkeypatch, ba, field):
    EB = _eb_registry(monkeypatch, ba)
    with pytest.raises(ValueError, match=field):
        EB.build_example_context({"slug": SLUG})


def test_example_builder_benefit_amounts_not_dict_raises(monkeypatch):
    EB = _eb_registry(monkeypatch, "68100")
    with pytest.raises(ValueError, match="benefit_amounts"):
        EB.build_example_context({"slug": SLUG})


# ── 수정 B: 주휴수당 최저임금 기준값 누락 처리 ─────────────────────────

def test_validation_js_normal_generates():
    rules = {"min_wage": 10320, "min_wage_year": "2026", "min_wage_field": "hourly_wage"}
    js = ag._compute_validation_js(rules, {"hourly_wage": "result"})
    assert "hourly_wage < 10320" in js
    assert "2026년 최저임금(10,320원)" in js


@pytest.mark.parametrize("rules", [
    {"min_wage_field": "hourly_wage"},                    # min_wge 누락
    {"min_wage": None, "min_wage_field": "hourly_wage"},
    {"min_wage": "", "min_wage_field": "hourly_wage"},
    {"min_wage": "abc", "min_wage_field": "hourly_wage"},
    {"min_wage": 0, "min_wage_field": "hourly_wage"},
    {"min_wage": -100, "min_wage_field": "hourly_wage"},
])
def test_validation_js_missing_min_wge_raises(rules):
    with pytest.raises(ValueError):
        ag._compute_validation_js(rules, {})


def test_validation_js_no_field_skips_not_applicable():
    """min_wge_field가 없으면 해당 계산기에 검증 미적용(대상 아님)."""
    rules = {"min_wage": 10320}
    assert ag._compute_validation_js(rules, {}) == ""


# ── 수정 C: verify_ub8.py 기대값이 현재 기준 데이터와 일치 ─────────────

def test_registry_min_wge_hourly_is_current():
    ba = (load_registry(force=True).get(SLUG) or {}).get("benefit_amounts") or {}
    assert ba.get("min_wage_hourly") == 10320


def test_verify_ub8_asserts_current_min_wge_hourly():
    text = Path("scripts/verify_ub8.py").read_text(encoding="utf-8")
    found = False
    for line in text.splitlines():
        if "min_wage_hourly" in line and "==" in line:
            found = True
            assert "10320" in line, line
            assert "10030" not in line, line
    assert found, "verify_ub8.py에 min_wge_hourly assert 줄이 없음"
