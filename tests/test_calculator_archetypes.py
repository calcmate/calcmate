# -*- coding: utf-8 -*-
"""AP-3.3 계산 유형(archetype) 라이브러리 회귀 테스트.

- 파라미터 스키마 검증과 미지원 유형 거부
- 기존 계산기 3개 생성 JS와 바이트 동일
- 생성 JS의 Engine Parity MATCH (Node가 있을 때만)
"""
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import modules.app_generator as AG  # noqa: E402
import modules.calculator_archetypes as CA  # noqa: E402
import modules.engine_parity as EP  # noqa: E402

SLUGS = (
    "loan-repayment-calculator",
    "four-insurances",
    "weekly-holiday-allowance",
)
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not available")


def test_expected_archetypes_available():
    assert set(CA.available_archetypes()) == {
        CA.ARCHETYPE_LOAN,
        CA.ARCHETYPE_CONTRIB,
        CA.ARCHETYPE_PRORATED,
    }


def test_unknown_archetype_is_rejected():
    with pytest.raises(CA.ArchetypeError):
        CA.generate_js("no_such_archetype", {})


def test_unknown_slug_is_rejected():
    with pytest.raises(CA.ArchetypeError):
        CA.params_for_slug("bmi-calculator")


def test_missing_param_is_rejected():
    archetype, params = CA.params_for_slug("loan-repayment-calculator")
    bad = {k: v for k, v in params.items() if k != "annual_rate_field"}
    with pytest.raises(CA.ArchetypeError):
        CA.generate_js(archetype, bad)


def test_extra_param_is_rejected():
    archetype, params = CA.params_for_slug("loan-repayment-calculator")
    bad = dict(params, extra_field="x")
    with pytest.raises(CA.ArchetypeError):
        CA.generate_js(archetype, bad)


def test_wrong_param_type_is_rejected():
    archetype, params = CA.params_for_slug("loan-repayment-calculator")
    bad = dict(params, legal_max_rate_pct="20")
    with pytest.raises(CA.ArchetypeError):
        CA.generate_js(archetype, bad)


def test_params_must_be_dict():
    with pytest.raises(CA.ArchetypeError):
        CA.generate_js(CA.ARCHETYPE_LOAN, [])


def test_odd_health_premium_bound_is_rejected():
    archetype, params = CA.params_for_slug("four-insurances")
    bad = dict(params, hi_min_total=20161)
    with pytest.raises(CA.ArchetypeError):
        CA.generate_js(archetype, bad)


def test_weekly_missing_min_wage_is_rejected():
    archetype, params = CA.params_for_slug("weekly-holiday-allowance")
    bad = dict(params, min_wage=None)
    with pytest.raises(CA.ArchetypeError):
        CA.generate_js(archetype, bad)


@pytest.mark.parametrize("slug", SLUGS)
def test_generated_js_is_byte_identical_to_current_generator(slug):
    expected = AG._compute_js({"slug": slug})
    actual = CA.generate_for_slug(slug)
    assert actual == expected
    assert len(actual.encode("utf-8")) == len(expected.encode("utf-8"))


@pytest.mark.parametrize("slug", SLUGS)
def test_generation_is_deterministic(slug):
    assert CA.generate_for_slug(slug) == CA.generate_for_slug(slug)


@needs_node
@pytest.mark.parametrize("slug", SLUGS)
def test_generated_js_engine_parity_is_match(slug):
    js = CA.generate_for_slug(slug)
    result = EP.evaluate_engine_parity(slug, js)
    assert result["status"] == EP.MATCH, result
    assert result["blocking"] is False
