# -*- coding: utf-8 -*-
"""tests/test_step28_166_bmi_gauge.py — STEP 28-166

BMI 결과 화면에 한국 6단계 분류(대한비만학회 2018 기준)를 시각적으로
보여주는 게이지(_renderBmiGauge)를 검증한다.

표시 범위는 BMI 15~40으로 고정하고, marker 위치(%)는 반드시 0~100으로
clamp된다. 공유 CSS 파일(design_system.css)이나 HTML 템플릿은 전혀
건드리지 않았으며 인라인 스타일만 사용했음을 함께 확인한다.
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


# 실제 DOM처럼: createElement로 만든 요소도 id가 부여되면 getElementById로
# 조회 가능해야 한다(게이지 마커처럼 appendChild로만 삽입되는 요소 포함).
_HARNESS_PREFIX = r"""
let registry = {};
function makeEl(idOrNull) {
  const el = {
    id: idOrNull, value: '', textContent: '', children: [],
    classList: { add(){}, remove(){}, contains(){return false;} },
    style: {}, parentNode: null,
  };
  Object.defineProperty(el, 'id', {
    get() { return el._id; },
    set(v) { el._id = v; if (v) registry[v] = el; },
  });
  el.id = idOrNull;
  el.appendChild = function (child) { child.parentNode = el; el.children.push(child); };
  el.insertBefore = function (newEl, ref) { newEl.parentNode = el; el.children.push(newEl); };
  return el;
}
global.window = global;
global.document = {
  getElementById(id) { if (!registry[id]) registry[id] = makeEl(id); return registry[id]; },
  querySelector(sel) { return makeEl(null); },
  querySelectorAll(sel) { return []; },
  createElement(tag) { return makeEl(null); },
  addEventListener(){}, readyState: 'complete',
};
global.addEventListener = function(){};
global.requestAnimationFrame = function(){};
global.localStorage = { getItem(){return null;}, setItem(){}, removeItem(){} };
global.navigator = { userAgent: 'node-test' };
global.location = { pathname: '/test', href: 'http://localhost/test' };
"""


def _run_bmi(height, weight, slug="bmi-calculator"):
    full_js = _generate_bmi_js() if slug == "bmi-calculator" else None
    body = full_js if full_js is not None else ""
    src = (
        _HARNESS_PREFIX
        + f"global.SM_CONFIG = {{ primaryOutput: 'bmi', slug: {json.dumps(slug)}, "
        + "inputs: [{name:'height_cm',type:'number'},{name:'weight_kg',type:'number'}], "
        + "outputs: [{key:'bmi', label:'체질량지수', unit:'', decimals:2}] };\n"
        + f"registry['in_height_cm'] = (function(){{var e=makeEl('in_height_cm'); e.value={json.dumps(str(height))}; return e;}})();\n"
        + f"registry['in_weight_kg'] = (function(){{var e=makeEl('in_weight_kg'); e.value={json.dumps(str(weight))}; return e;}})();\n"
        + body + "\n"
        + "window.calculate();\n"
        + "process.stdout.write(JSON.stringify({\n"
        + "  gaugeExists: !!registry['bmi-gauge'],\n"
        + "  markerLeft: registry['bmi-gauge-marker'] ? registry['bmi-gauge-marker'].style.left : null,\n"
        + "  grade: registry['bmi-grade'] ? registry['bmi-grade'].textContent : null,\n"
        + "  weightRange: registry['bmi-weight-range'] ? registry['bmi-weight-range'].textContent : null,\n"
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


def _pct(bmi):
    p = (bmi - 15) / (40 - 15) * 100
    return max(0, min(100, p))


@pytest.mark.parametrize("height,weight,expected_bmi", [
    (170, 53.465, 18.5),
    (170, 66.47, 23.0),
    (170, 72.25, 25.0),
    (170, 86.7, 30.0),
    (170, 101.15, 35.0),
])
def test_gauge_marker_matches_boundary(height, weight, expected_bmi):
    out = _run_bmi(str(height), str(weight))
    assert out["gaugeExists"] is True
    got_pct = float(out["markerLeft"].rstrip("%"))
    assert abs(got_pct - _pct(expected_bmi)) < 0.1


def test_extreme_low_bmi_clamped_to_zero():
    out = _run_bmi("200", "20")  # bmi = 5
    assert out["markerLeft"] == "0%"


def test_extreme_high_bmi_clamped_to_hundred():
    out = _run_bmi("100", "100")  # bmi = 100
    assert out["markerLeft"] == "100%"


def test_normal_170_65_gauge_and_grade_coexist():
    out = _run_bmi("170", "65")
    assert out["grade"] == "판정: 정상체중"
    assert out["weightRange"] is not None
    got_pct = float(out["markerLeft"].rstrip("%"))
    assert abs(got_pct - _pct(22.49)) < 0.1


@pytest.mark.parametrize("height,weight", [("0", "65"), ("49", "65")])
def test_blocked_inputs_no_gauge(height, weight):
    out = _run_bmi(height, weight)
    assert out["gaugeExists"] is False


def test_non_bmi_slug_never_creates_gauge():
    """최악의 교차오염 시나리오: 다른 slug의 출력이 우연히 'bmi' 필드를
    가져도(synthetic computeResult) CFG.slug 체크로 게이지가 절대 생성되지
    않아야 한다."""
    src = (
        _HARNESS_PREFIX
        + "global.SM_CONFIG = { primaryOutput: 'bmi', slug: 'weekly-holiday-allowance', "
        + "inputs: [{name:'height_cm',type:'number'},{name:'weight_kg',type:'number'}], "
        + "outputs: [{key:'bmi', label:'체질량지수', unit:'', decimals:2}] };\n"
        + "registry['in_height_cm'] = (function(){var e=makeEl('in_height_cm'); e.value='175'; return e;})();\n"
        + "registry['in_weight_kg'] = (function(){var e=makeEl('in_weight_kg'); e.value='70'; return e;})();\n"
        + COMPONENTS_JS.read_text(encoding="utf-8") + "\n"
        + "window.computeResult = function(inputs){ return { bmi: 22.86, notices: [] }; };\n"
        + "window.calculate();\n"
        + "process.stdout.write(JSON.stringify({\n"
        + "  gaugeExists: !!registry['bmi-gauge'],\n"
        + "  grade: registry['bmi-grade'] ? registry['bmi-grade'].textContent : null,\n"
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
    assert out["gaugeExists"] is False
    assert out["grade"] is None


def test_shared_css_and_template_untouched():
    """공유 CSS/HTML 템플릿은 전혀 건드리지 않았는지 git 추적 상태로 확인."""
    result = subprocess.run(
        ["git", "status", "--short", "--",
         "templates/calculators/assets/design_system.css",
         "templates/calculators/calculator_v2.html"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    assert result.stdout.strip() == ""
