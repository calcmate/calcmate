# -*- coding: utf-8 -*-
"""tests/test_step28_149_display_precision.py — STEP 28-149

STEP 28-148에서 진단된 문제(BMI 내부 계산값은 22.49로 정확하지만, 화면에는
comma()의 무조건 Math.round()로 인해 "22"만 표시됨)를 Option B로 수정한
결과를 검증한다.

수정 내용:
  - templates/calculators/assets/components.js: comma(n, decimals) — decimals
    생략 시 기존과 완전히 동일한 정수 표시. decimals>0이면 기존 pyRound()로
    반올림 후 표시(반올림 로직을 새로 만들지 않음 — STEP 28-140 정책 재사용).
  - countUp(el, target, decimals) — decimals를 comma()까지 전달.
  - renderResult()의 countUp 호출부에서 CFG.outputs[].decimals를 전달.
  - modules/app_generator.py::_sm_config() — slug == "bmi-calculator"인
    경우에만 bmi 출력에 decimals: 2 주입(다른 계산기는 registry 스키마 변경 없음).
  - modules/app_generator.py::_compute_js() 제네릭 폴백의 _formula 생성부 —
    slug == "bmi-calculator"인 경우에만 Math.round() 래핑을 생략.

이 테스트는 실제 components.js/generate_js() 결과물을 Node로 그대로 실행한다.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
COMPONENTS_JS = ROOT / "templates" / "calculators" / "assets" / "components.js"

sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")


def _node_available() -> bool:
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")


def _run_node(js_src: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        import os
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(js_src)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=10)
        assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
        return r.stdout.strip()
    finally:
        try:
            import os
            os.unlink(path)
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════════════════
# A. comma()/countUp() 정밀도 — 실제 components.js를 smRenderResult() 경로로 실행
# ═══════════════════════════════════════════════════════════════════════════

_RENDER_HARNESS = r"""
function makeEl(id) {{
  return {{
    id: id, textContent: '',
    classList: {{ add(){{}}, remove(){{}}, contains(){{return false;}} }},
    style: {{}}, offsetWidth: 0,
    parentNode: {{ insertBefore(){{}} }},
  }};
}}
var els = {{}};
global.window = global;
global.document = {{
  getElementById(id) {{ if (!els[id]) els[id] = makeEl(id); return els[id]; }},
  querySelector(sel) {{ return makeEl('btn'); }},
  querySelectorAll(sel) {{ return []; }},
  createElement(tag) {{ return makeEl('created'); }},
  addEventListener(){{}}, readyState: 'complete',
}};
global.addEventListener = function(){{}};
// countUp()은 requestAnimationFrame 호출 전에 el.textContent = comma(target, decimals)를
// 동기적으로 먼저 설정한다(STEP 28-6 안전장치) — rAF를 no-op으로 두면 그 최초 값이
// 그대로 남아 애니메이션 타이밍 시뮬레이션 없이도 최종값을 안정적으로 검증할 수 있다.
global.requestAnimationFrame = function(){{}};
global.localStorage = {{ getItem(){{return null;}}, setItem(){{}}, removeItem(){{}} }};
global.navigator = {{ userAgent: 'node' }};
global.location = {{ pathname: '/x', href: 'http://localhost/x' }};
global.SM_CONFIG = {json_cfg};

{components_src}

window.smRenderResult({{}}, {json_outputs});
process.stdout.write(JSON.stringify({{
  out: els['out_v'] ? els['out_v'].textContent : null,
}}));
"""


def _run_render(decimals, value):
    cfg = {"primaryOutput": "v", "outputs": [{"key": "v", "label": "v", "unit": ""}]}
    if decimals is not None:
        cfg["outputs"][0]["decimals"] = decimals
    src = _RENDER_HARNESS.format(
        json_cfg=json.dumps(cfg),
        components_src=COMPONENTS_JS.read_text(encoding="utf-8"),
        json_outputs=json.dumps({"v": value, "notices": []}),
    )
    out = json.loads(_run_node(src))
    return out["out"]


def test_comma_no_decimals_unchanged_integer_display():
    """decimals 미지정 — 기존 16개 계산기와 동일한 정수 표시 유지."""
    assert _run_render(None, 82560) == "82,560"
    assert _run_render(None, 22.49) == "22"  # 기존 계산기와 동일한 반올림 동작 보존


def test_comma_decimals_2_shows_22_49():
    assert _run_render(2, 22.49) == "22.49"


def test_comma_decimals_2_1005_boundary_matches_pyround_policy():
    """STEP 28-140에서 채택한 pyRound() 정책(1.005 -> 1.01)과 동일해야 한다."""
    assert _run_render(2, 1.005) == "1.01"


def test_comma_decimals_2_no_forced_trailing_zero():
    """37.5처럼 후행 0을 강제로 붙이지 않음 — 기존 BMI Contract test_cases(37.5)와 일치."""
    assert _run_render(2, 37.5) == "37.5"


def test_comma_decimals_2_whole_number_shows_without_decimal():
    assert _run_render(2, 20.0) == "20"


# ═══════════════════════════════════════════════════════════════════════════
# B. 기존 16개 계산기 회귀 — _compute_js()/_sm_config() 결과 무변경 확인
# ═══════════════════════════════════════════════════════════════════════════

def _all_calcs():
    from modules.config_loader import load_config
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    cfg = load_config()
    repo = CalculatorRepository(get_db_adapter(cfg))
    return repo.get_all(), cfg


def test_non_bmi_calculators_sm_config_has_no_decimals_field():
    from modules.app_generator import _sm_config
    calcs, cfg = _all_calcs()
    checked = 0
    for c in calcs:
        slug = c.get("slug", "")
        if slug == "bmi-calculator":
            continue
        sm = _sm_config(c, cfg)
        for o in sm.get("outputs", []):
            assert "decimals" not in o, f"{slug}의 output {o['key']}에 예상치 못한 decimals 등장"
        checked += 1
    # 하한 14: DB 계산기 15개 − 제외 1개(bmi-calculator). 2026-10-05 정리 커밋
    # 5cb8800(IRP 2개 제거)·cc4fd81(단리 계산기 제거) 이후 기준 — 이전 하한 15는 그 전 상태.
    assert checked >= 14


def test_non_bmi_calculators_compute_js_formula_unchanged_math_round():
    """BMI가 아닌 계산기의 _formula 생성부는 여전히 Math.round()로 감싸야 한다
    (validation 블록이 있는 계산기: annual-leave-remaining, real-estate-brokerage-fee,
    자동차_취등록세_계산기 등)."""
    from modules.app_generator import _compute_js
    calcs, cfg = _all_calcs()
    checked = 0
    for c in calcs:
        slug = c.get("slug", "")
        if slug in ("bmi-calculator",):
            continue
        js = _compute_js(c)
        if "_formula" in js and "Math.round(" in js:
            checked += 1
    assert checked >= 1  # 최소 annual-leave-remaining 등 1건 이상 확인


def test_bmi_sm_config_decimals_2_only_on_bmi_key():
    from modules.app_generator import _sm_config
    calcs, cfg = _all_calcs()
    bmi = next(c for c in calcs if c.get("slug") == "bmi-calculator")
    sm = _sm_config(bmi, cfg)
    outs = {o["key"]: o for o in sm["outputs"]}
    assert outs["bmi"].get("decimals") == 2
