# -*- coding: utf-8 -*-
"""tests/test_step28_208_code_based_checklist.py — STEP 28-208

DB formula가 비어 있고 실제 계산이 modules/app_generator.py의 slug 조건부
코드 분기로 구현된 계산기(현재 자동차_취등록세_계산기)에서도 formula_accuracy/
rate_constant critical checklist가 코드 구현 근거로 생성되는지 검증한다.
DB/Registry에는 접근하지 않고 순수 dict만 사용한다(tests/test_review_center.py와
동일한 패턴).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.review_center import extract_checklist, CODE_BASED_SLUGS


def _make_app(slug="", formula=None, legal_refs=None, category="", compute_rules=None,
              input_schema=None, seo_title=None, faq=None):
    return {
        "slug": slug,
        "formula": formula or "",
        "legal_refs": legal_refs or [],
        "category": category,
        "compute_rules": compute_rules or {},
        "input_schema": input_schema or {},
        "seo_title": seo_title or "",
        "faq": faq or [],
    }


# ── A. 자동차 code-based checklist 생성 ────────────────────────────
def test_a1_formula_accuracy_generated_for_code_based_slug_with_empty_formula():
    app = _make_app(slug="자동차_취등록세_계산기", formula="{}", category="세금")
    items = extract_checklist(app, tier="Tier2-A", category="세금")
    fa = next((i for i in items if i["id"] == "formula_accuracy"), None)
    assert fa is not None, "code-based 계산기의 formula_accuracy가 생성되지 않음"
    assert fa["severity"] == "critical"
    assert fa["auto_source"] == "code_branch_field"


def test_a2_rate_constant_generated_for_code_based_slug_with_empty_formula():
    app = _make_app(slug="자동차_취등록세_계산기", formula="{}", category="세금")
    items = extract_checklist(app, tier="Tier2-A", category="세금")
    rc = next((i for i in items if i["id"] == "rate_constant"), None)
    assert rc is not None, "code-based 계산기의 rate_constant가 생성되지 않음"
    assert rc["severity"] == "critical"
    assert rc["auto_source"] == "code_branch_constants"


# ── B. 근거 내용 확인 ────────────────────────────────────────────
def test_b1_formula_accuracy_display_value_references_code_and_tests():
    app = _make_app(slug="자동차_취등록세_계산기", formula="{}", category="세금")
    items = extract_checklist(app, tier="Tier2-A", category="세금")
    fa = next(i for i in items if i["id"] == "formula_accuracy")
    assert "app_generator.py" in fa["display_value"]
    assert "test_step28_193_car_tax_compute.py" in fa["display_value"]
    assert "test_car_tax_input_validation.py" in fa["display_value"]


def test_b2_rate_constant_display_value_references_rate_map_and_legal_master():
    app = _make_app(slug="자동차_취등록세_계산기", formula="{}", category="세금")
    items = extract_checklist(app, tier="Tier2-A", category="세금")
    rc = next(i for i in items if i["id"] == "rate_constant")
    assert "acquisition_tax_rules" in rc["display_value"]      # AP-9.1: 세율과 한도를 기준 데이터로 옮겼다
    assert "local_tax_act_12" in rc["display_value"]
    assert "local_tax_special_act_67" in rc["display_value"]
    assert "local_tax_special_act_66_4" in rc["display_value"]


# ── C. 기존 formula 보유 calculator 회귀 ─────────────────────────
def test_c1_formula_based_calculator_unaffected_by_code_based_branch():
    """formula가 있는 계산기는 is_code_based 분기와 무관하게 기존 동작 그대로."""
    app = _make_app(slug="not-code-based-calculator", formula="gross_income * 0.033", category="세금")
    items = extract_checklist(app, tier="Tier2-A", category="세금")
    fa = next(i for i in items if i["id"] == "formula_accuracy")
    assert fa["auto_source"] == "formula_field"
    assert fa["display_value"] == "gross_income * 0.033"
    rc = next(i for i in items if i["id"] == "rate_constant")
    assert rc["auto_source"] == "formula_constants"
    assert "0.033" in rc["display_value"]


# ── D. allowlist 보호 — 목록에 없는 계산기는 code-based 취급 안 됨 ──
def test_d1_empty_formula_non_allowlisted_slug_gets_no_formula_accuracy():
    app = _make_app(slug="어떤_다른_계산기", formula="", category="세금")
    items = extract_checklist(app, tier="Tier2-A", category="세금")
    ids = [i["id"] for i in items]
    assert "formula_accuracy" not in ids
    assert "rate_constant" not in ids


def test_d2_empty_formula_dict_non_allowlisted_slug_gets_no_formula_accuracy():
    app = _make_app(slug="다른_슬러그", formula="{}", category="세금")
    items = extract_checklist(app, tier="Tier2-A", category="세금")
    ids = [i["id"] for i in items]
    assert "formula_accuracy" not in ids
    assert "rate_constant" not in ids


def test_d3_allowlist_matches_calculators_without_formula():
    """식(formula)이 비어 있는 계산기는 모두 목록에 있어야 한다. 목록은 docs/calculator_code.yaml에서 읽는다(AP-9.3)."""
    import json
    from pathlib import Path
    rows = json.loads((Path(__file__).resolve().parent.parent / "config" / "ci_dryrun_calculators.json")
                      .read_text(encoding="utf-8"))
    no_formula = {r["slug"] for r in rows if not r["formula"] or r["formula"] == "{}"}
    assert no_formula and no_formula <= CODE_BASED_SLUGS
    # 옛 식이 DB에 남아 있지만 계산에는 쓰지 않는 계산기. 빠지면 빌드 전 점검이 옛 식을 계산하고 통과시킨다
    assert {"annual-leave-allowance", "annual-leave-remaining", "unemployment-benefit", "four-insurances",
            "freelancer-tax-3p3", "연금저축_irp_세액공제_계산기", "irp-tax-credit-v2"} <= CODE_BASED_SLUGS


# ── E. 날짜 기반(is_date_based) 계산기 보호 ──────────────────────
def test_e1_date_based_code_based_slug_still_excluded():
    """Tier2-B(날짜 기반)이면 code-based allowlist에 있어도 formula_accuracy를 생성하지 않는다."""
    app = _make_app(slug="자동차_취등록세_계산기", formula="{}", category="세금")
    items = extract_checklist(app, tier="Tier2-B", category="세금")
    ids = [i["id"] for i in items]
    assert "formula_accuracy" not in ids
    assert "rate_constant" not in ids
