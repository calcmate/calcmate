# -*- coding: utf-8 -*-
"""tests/test_step28_164_bmi_detail.py — STEP 28-164

BMI 계산 결과의 "계산 상세/계산 과정" 섹션이 항상 비어있던 문제
(STEP 28-153/156/160/162에서 진단)를 slug 조건부 out._detail 추가로
해결한 결과를 검증한다.

기존 _detail 사용 계산기(연말정산_환급액_계산기, severance-pay)의 생성
결과는 이번 STEP에서 전혀 건드리지 않았으며, 이 테스트는 그 회귀 여부도
함께 확인한다.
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


def _get_calc(slug: str):
    from modules.config_loader import load_config
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository

    cfg = load_config()
    repo = CalculatorRepository(get_db_adapter(cfg))
    return repo.get_by_slug(slug), cfg


def _run_compute_result(slug: str, inputs: dict):
    import json
    import subprocess
    import tempfile
    import os
    from modules.app_generator import generate_js

    calc, cfg = _get_calc(slug)
    js = generate_js(calc, cfg)
    dom_stub = (
        "global.window = global;\n"
        "global.document = {\n"
        "  getElementById: function () { return null; },\n"
        "  querySelector: function () { return null; },\n"
        "  querySelectorAll: function () { return []; },\n"
        "  createElement: function () { return { classList: { add: function () {}, remove: function () {} }, style: {} }; },\n"
        "  addEventListener: function () {},\n"
        "  readyState: 'complete',\n"
        "};\n"
        "global.addEventListener = function () {};\n"
        "global.requestAnimationFrame = function () {};\n"
        "global.localStorage = { getItem: function () { return null; }, setItem: function () {}, removeItem: function () {} };\n"
        "global.navigator = { userAgent: 'node-test' };\n"
        "global.location = { pathname: '/test', href: 'http://localhost/test' };\n"
    )
    harness = (
        dom_stub + "\n" + js + "\n"
        + f"process.stdout.write(JSON.stringify(window.computeResult({json.dumps(inputs)})));\n"
    )
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(harness)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=10)
        assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
        import json as _json
        return _json.loads(r.stdout.strip()) if r.stdout.strip() != "null" else None
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass


def test_bmi_detail_170_65():
    out = _run_compute_result("bmi-calculator", {"height_cm": 170, "weight_kg": 65})
    assert out["bmi"] == 22.49
    assert out["_detail"] == [{"label": "계산 과정", "value": "65 ÷ (1.70 × 1.70) = 22.49"}]


def test_bmi_detail_170_60():
    out = _run_compute_result("bmi-calculator", {"height_cm": 170, "weight_kg": 60})
    assert out["bmi"] == 20.76
    assert out["_detail"][0]["value"] == "60 ÷ (1.70 × 1.70) = 20.76"


def test_bmi_detail_170_90():
    out = _run_compute_result("bmi-calculator", {"height_cm": 170, "weight_kg": 90})
    assert out["bmi"] == 31.14
    assert out["_detail"][0]["value"] == "90 ÷ (1.70 × 1.70) = 31.14"


def test_bmi_detail_boundary_height_50_still_computes():
    out = _run_compute_result("bmi-calculator", {"height_cm": 50, "weight_kg": 65})
    assert out["bmi"] == 260
    assert out["_detail"][0]["value"] == "65 ÷ (0.50 × 0.50) = 260"


@pytest.mark.parametrize("inputs", [
    {"height_cm": 0, "weight_kg": 65},
    {"height_cm": 49, "weight_kg": 65},
    {"height_cm": 170, "weight_kg": 0},
    {"height_cm": 170, "weight_kg": -5},
])
def test_bmi_blocked_inputs_produce_no_detail(inputs):
    out = _run_compute_result("bmi-calculator", inputs)
    assert out is None


def test_yearend_and_severance_detail_unchanged():
    """기존 _detail 사용 계산기(_compute_js() 생성 결과)가 이번 STEP으로
    전혀 변경되지 않았는지 확인 — BMI 전용 분기와 완전히 분리되어 있음."""
    from modules.app_generator import _compute_js

    yearend, _ = _get_calc("연말정산_환급액_계산기")
    js = _compute_js(yearend)
    assert "out._detail = [" in js
    assert "①총급여" in js

    severance, _ = _get_calc("severance-pay")
    js2 = _compute_js(severance)
    assert 'out._detail = [{label:"재직일수"' in js2


def test_non_bmi_calculators_no_new_detail_text():
    from modules.config_loader import load_config
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    from modules.app_generator import _compute_js

    cfg = load_config()
    repo = CalculatorRepository(get_db_adapter(cfg))
    calcs = repo.get_all()

    checked = 0
    for c in calcs:
        slug = c.get("slug", "")
        if slug == "bmi-calculator":
            continue
        js = _compute_js(c)
        assert "계산 과정" not in js, f"{slug}에 예상치 못한 '계산 과정' 텍스트 등장"
        checked += 1
    # 하한 14: DB 계산기 15개 − 제외 1개(bmi-calculator). 2026-10-05 정리 커밋
    # 5cb8800(IRP 2개 제거)·cc4fd81(단리 계산기 제거) 이후 기준 — 이전 하한 15는 그 전 상태.
    assert checked >= 14
