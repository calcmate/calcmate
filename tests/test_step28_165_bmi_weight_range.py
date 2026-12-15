# -*- coding: utf-8 -*-
"""tests/test_step28_165_bmi_weight_range.py — STEP 28-165

BMI 계산 결과 화면에 한국 기준 정상체중(18.5≤BMI<23, 화면 표시 상한 22.9)에
따른 적정 체중 범위를 표시하는 _renderBmiWeightRange()를 검증한다.

height_cm만으로 파생되며(weight_kg/out.bmi와 무관), registry/Contract/DB
output_schema를 전혀 건드리지 않는 순수 client-side 표시임을 실제
generate_js() 산출물(components.js + 실제 BMI computeResult) 실행으로
확인한다. 반올림/포맷은 기존 pyRound()/comma()를 그대로 재사용하며 새
로직을 만들지 않았다.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPONENTS_JS = ROOT / "templates" / "calculators" / "assets" / "components.js"
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

import json  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import os  # noqa: E402
import pytest  # noqa: E402


def _node_available() -> bool:
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")


def _generate_bmi_js() -> str:
    from modules.config_loader import load_config
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    from modules.app_generator import generate_js

    cfg = load_config()
    repo = CalculatorRepository(get_db_adapter(cfg))
    calc = repo.get_by_slug("bmi-calculator")
    return generate_js(calc, cfg)


_DOM_STUB = (
    "function makeEl(id) {\n"
    "  return {\n"
    "    id: id, value: '', textContent: '',\n"
    "    classList: { add(){}, remove(){}, contains(){return false;} },\n"
    "    style: {}, offsetWidth: 0,\n"
    "    parentNode: { insertBefore(newEl, ref) { if (newEl && newEl.id) els[newEl.id] = newEl; } },\n"
    "  };\n"
    "}\n"
    "var els = {};\n"
    "global.window = global;\n"
    "global.document = {\n"
    "  getElementById(id) { if (!els[id]) els[id] = makeEl(id); return els[id]; },\n"
    "  querySelector(sel) { return makeEl('btn'); },\n"
    "  querySelectorAll(sel) { return []; },\n"
    "  createElement(tag) { var e = makeEl('__new__'); e.id = null; return e; },\n"
    "  addEventListener(){}, readyState: 'complete',\n"
    "};\n"
    "global.addEventListener = function(){};\n"
    "global.requestAnimationFrame = function(){};\n"
    "global.localStorage = { getItem(){return null;}, setItem(){}, removeItem(){} };\n"
    "global.navigator = { userAgent: 'node-test' };\n"
    "global.location = { pathname: '/test', href: 'http://localhost/test' };\n"
)


def _run_bmi_calculate(height, weight):
    """실제 generate_js() 전체 번들(components.js + 실제 BMI computeResult)을
    Node에서 그대로 실행 — computeResult를 재구현하거나 mock하지 않는다."""
    full_js = _generate_bmi_js()
    src = (
        _DOM_STUB
        + f"global.SM_CONFIG = {{ primaryOutput: 'bmi', slug: 'bmi-calculator', "
        + "inputs: [{name:'height_cm',type:'number'},{name:'weight_kg',type:'number'}], "
        + "outputs: [{key:'bmi', label:'체질량지수', unit:'', decimals:2}] };\n"
        + f"els['in_height_cm'] = makeEl('in_height_cm'); els['in_height_cm'].value = {json.dumps(str(height))};\n"
        + f"els['in_weight_kg'] = makeEl('in_weight_kg'); els['in_weight_kg'].value = {json.dumps(str(weight))};\n"
        + full_js + "\n"
        + "window.calculate();\n"
        + "process.stdout.write(JSON.stringify({\n"
        + "  weightRange: els['bmi-weight-range'] ? els['bmi-weight-range'].textContent : null,\n"
        + "  grade: els['bmi-grade'] ? els['bmi-grade'].textContent : null,\n"
        + "  blocked: !!(els['calc-error'] && els['calc-error'].textContent && els['calc-error'].textContent.length > 0),\n"
        + "}));\n"
    )
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(src)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=10)
        assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
        return json.loads(r.stdout.strip())
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass


def test_175_70_matches_spec_example():
    out = _run_bmi_calculate("175", "70")
    assert out["weightRange"] == "적정 체중: 56.7kg ~ 70.1kg"
    assert out["blocked"] is False


def test_170_65_matches_formula():
    hm = 170 / 100
    min_w = round(18.5 * hm * hm, 1)
    max_w = round(22.9 * hm * hm, 1)
    out = _run_bmi_calculate("170", "65")
    assert out["weightRange"] == f"적정 체중: {min_w}kg ~ {max_w}kg"


@pytest.mark.parametrize("height,weight", [
    ("0", "65"), ("49", "65"), ("", "65"), ("abc", "65"),
])
def test_invalid_height_suppresses_weight_range(height, weight):
    out = _run_bmi_calculate(height, weight)
    assert out["weightRange"] is None


def test_height_50_boundary_still_shows_range():
    out = _run_bmi_calculate("50", "65")
    assert out["weightRange"] is not None
    assert out["blocked"] is False


def test_grade_and_weight_range_coexist():
    out = _run_bmi_calculate("170", "65")
    assert out["grade"] == "판정: 정상체중"
    assert out["weightRange"] is not None


def test_non_bmi_slug_isolation_guard():
    """_renderBmiGrade()/_renderBmiWeightRange()의 CFG.slug 조건부 자체를
    직접 확인한다 — 만약 다른 계산기의 출력이 우연히 'bmi' 필드를 갖더라도
    slug가 다르면 절대 렌더되지 않아야 한다(최악의 교차오염 시나리오)."""
    src = (
        _DOM_STUB
        + "global.SM_CONFIG = { primaryOutput: 'bmi', slug: 'weekly-holiday-allowance', "
        + "inputs: [{name:'height_cm',type:'number'},{name:'weight_kg',type:'number'}], "
        + "outputs: [{key:'bmi', label:'체질량지수', unit:'', decimals:2}] };\n"
        + "els['in_height_cm'] = makeEl('in_height_cm'); els['in_height_cm'].value = '175';\n"
        + "els['in_weight_kg'] = makeEl('in_weight_kg'); els['in_weight_kg'].value = '70';\n"
        + COMPONENTS_JS.read_text(encoding="utf-8") + "\n"
        + "window.computeResult = function(inputs){ return { bmi: 22.86, notices: [] }; };\n"
        + "window.calculate();\n"
        + "process.stdout.write(JSON.stringify({\n"
        + "  weightRange: els['bmi-weight-range'] ? els['bmi-weight-range'].textContent : null,\n"
        + "  grade: els['bmi-grade'] ? els['bmi-grade'].textContent : null,\n"
        + "}));\n"
    )
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(src)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=10)
        assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
        out = json.loads(r.stdout.strip())
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass
    assert out["weightRange"] is None
    assert out["grade"] is None
