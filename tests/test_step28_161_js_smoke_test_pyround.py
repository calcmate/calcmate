# -*- coding: utf-8 -*-
"""tests/test_step28_161_js_smoke_test_pyround.py — STEP 28-160/161

modules/review_center.py::_js_smoke_test()가 window.computeResult()만 중괄호
매칭으로 잘라내 독립 실행하던 방식(_extract_compute_result_fn)을 실제 생성
번들 전체(components.js 포함) + DOM/window 스텁 실행 방식으로 바꾼 결과를
검증한다.

배경: STEP 28-140에서 BMI의 computeResult가 components.js 공유 helper
pyRound()를 호출하게 되면서, computeResult 블록만 잘라내는 기존 추출
방식은 pyRound 정의(및 export)를 통째로 제거해
"ReferenceError: pyRound is not defined"를 유발했다(STEP 28-159/160에서
발견·진단). 이 테스트는 pyRound를 별도로 재구현/mock하지 않고 실제
components.js가 실행되어 진짜 구현이 동작함을 실제 생성 JS로 확인한다.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

import pytest  # noqa: E402


def _node_available() -> bool:
    import subprocess
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")


def _get_calc(slug: str) -> dict:
    from modules.config_loader import load_config
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository

    cfg = load_config()
    cfg["DB_ADAPTER"] = "sqlite"
    repo = CalculatorRepository(get_db_adapter(cfg))
    return repo.get_by_slug(slug), cfg


def test_extract_compute_result_fn_removed():
    """구식 격리 추출 함수는 완전히 제거되어야 한다(더 이상 사용되지 않음)."""
    from modules import review_center as RC
    assert not hasattr(RC, "_extract_compute_result_fn")


def test_bmi_js_smoke_test_passes_with_real_pyround():
    """실제 generate_js() 산출물 + 실제 _js_smoke_test()로 pyRound
    ReferenceError가 더 이상 발생하지 않음을 확인한다."""
    from modules.app_generator import generate_js
    from modules.review_center import _js_smoke_test
    import json

    calc, cfg = _get_calc("bmi-calculator")
    js = generate_js(calc, cfg)
    ins = calc.get("input_schema")
    if isinstance(ins, str):
        ins = json.loads(ins)
    passed, detail = _js_smoke_test(js, ins or {}, calc.get("date_fields") or [])
    assert passed is True, f"BMI 스모크 테스트 실패: {detail}"
    assert "pyRound" not in detail or "ReferenceError" not in detail


def test_bmi_generated_bundle_has_pyround_definition_and_export():
    from modules.app_generator import generate_js

    calc, cfg = _get_calc("bmi-calculator")
    js = generate_js(calc, cfg)
    assert "function pyRound(" in js
    assert "w.pyRound = pyRound" in js
    assert "pyRound(weight_kg" in js


@pytest.mark.parametrize("slug", [
    "severance-pay", "annual-leave-allowance", "unemployment-benefit",
    "four-insurances", "weekly-holiday-allowance", "연말정산_환급액_계산기",
    "육아휴직_급여_계산기", "freelancer-tax-3p3", "jeonse-vs-monthly",
    "annual-leave-remaining", "military-discharge-date",
    "real-estate-brokerage-fee",
])
def test_non_bmi_calculators_smoke_test_still_passes(slug):
    """BMI 외 계산기는 자기완결적이라 전체 번들 실행으로 바뀌어도 여전히
    PASS해야 한다(회귀 없음). severance-pay-documents는 total_days 미정의라는
    이번 STEP과 무관한 기존 결함이 있어(수정 전 방식으로도 동일하게 실패함이
    확인됨) 이 목록에서 제외한다."""
    import json
    from modules.app_generator import generate_js
    from modules.review_center import _js_smoke_test

    calc, cfg = _get_calc(slug)
    js = generate_js(calc, cfg)
    ins = calc.get("input_schema")
    if isinstance(ins, str):
        ins = json.loads(ins)
    passed, detail = _js_smoke_test(js, ins or {}, calc.get("date_fields") or [])
    assert passed is True, f"{slug} 스모크 테스트 실패(회귀 의심): {detail}"
