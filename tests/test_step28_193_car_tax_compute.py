# -*- coding: utf-8 -*-
"""tests/test_step28_193_car_tax_compute.py — STEP 28-193

자동차_취등록세_계산기 1차 구현(표준세율 5종 + 경형자동차/전기·수소차 감면)의
계산 로직을 검증한다. Google Sheets DB에는 전혀 접근하지 않는다 — 이 테스트는
순수 dict(fake calc)를 modules.app_generator.generate_js()에 직접 전달하고,
실제 생성된 JS 번들(components.js 포함, pyRound() 등 공유 헬퍼 사용 가능)을
Node.js로 실행해 계산 결과만 확인한다. repo.get_by_slug()나 repo.update() 등
DB read/write 함수는 이 파일 어디에서도 호출하지 않는다.
"""
import json
import subprocess
import sys
import tempfile
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    """이 파일의 기대값은 2026년 기준이다. 전역으로 고정하면 함께 도는 다른 검사의 날짜까지 바뀐다."""
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")


CALC = {
    "slug": "자동차_취등록세_계산기",
    "name": "자동차 취득세 계산기",
    "input_schema": {"car_price": "number", "car_type": "select:1=비영업 승용차,2=경차(승용),3=영업용(화물·특수 제외),4=승합차,5=이륜차,6=화물·특수차(비영업),7=화물·특수차(영업용),8=경형 승합·화물차",
                      "eco_type": "select:0=일반,1=전기,2=수소"},
    "output_schema": {"acquisition_tax": "number", "standard_acquisition_tax": "number", "exemption_amount": "number"},
    "formula": {},
}


def _node_available() -> bool:
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")

_DOM_STUB = (
    "globalThis.window = globalThis;\n"
    "globalThis.document = {\n"
    "  getElementById: function () { return null; },\n"
    "  querySelector: function () { return null; },\n"
    "  querySelectorAll: function () { return []; },\n"
    "  createElement: function () { return { classList: { add: function () {}, remove: function () {} }, style: {} }; },\n"
    "  addEventListener: function () {},\n"
    "  readyState: 'complete',\n"
    "};\n"
    "globalThis.addEventListener = function () {};\n"
    "globalThis.requestAnimationFrame = function () {};\n"
    "globalThis.localStorage = { getItem: function () { return null; }, setItem: function () {}, removeItem: function () {} };\n"
    "globalThis.navigator = { userAgent: 'node-test' };\n"
    "globalThis.location = { pathname: '/test', href: 'http://localhost/test' };\n"
)


def _exec(js_src: str, inputs_json: str):
    harness = (
        _DOM_STUB + "\n" + js_src + "\n"
        + f"var out = window.computeResult({inputs_json});\n"
        + "process.stdout.write(JSON.stringify(out));\n"
    )
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(harness)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=10)
        assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
        out = r.stdout.strip()
        return json.loads(out) if out not in ("null", "") else None
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass


def _run(car_price, car_type, eco_type):
    from modules.app_generator import generate_js

    js = generate_js(CALC, {})
    payload = json.dumps({"car_price": car_price, "car_type": car_type, "eco_type": eco_type})
    return _exec(js, payload)


# ── A. 차종 5종 × 정상 가격 ──────────────────────────────────────
@pytest.mark.parametrize("car_type,car_price,expect_final", [
    (1, 30_000_000, 2_100_000),   # 비영업승용 7%
    (2, 10_000_000, 0),           # 경차 4% → 40만원 산출, 75만원 이하 면제
    (3, 20_000_000, 800_000),     # 영업용 4%
    (4, 15_000_000, 750_000),     # 승합·화물·특수 5%
    (5, 3_000_000, 60_000),       # 이륜차 2%
])
def test_a_5_car_types_normal_price(car_type, car_price, expect_final):
    out = _run(car_price, car_type, 0)
    assert out is not None
    assert out["acquisition_tax"] == expect_final


# ── B. 경차 75만원 경계 ──────────────────────────────────────────
def test_b1_light_car_exactly_750000_zero():
    out = _run(18_750_000, 2, 0)  # 1875만 * 4% = 75만원 정확히 경계
    assert out["standard_acquisition_tax"] == 750_000
    assert out["acquisition_tax"] == 0


def test_b2_light_car_over_750000_taxed_on_excess_only():
    out = _run(19_000_000, 2, 0)  # 19,000,000*0.04 = 760,000
    assert out["standard_acquisition_tax"] == 760_000
    assert out["acquisition_tax"] == 10_000


def test_b3_light_car_under_750000_zero():
    out = _run(18_000_000, 2, 0)  # 18,000,000*0.04 = 720,000
    assert out["acquisition_tax"] == 0


# ── C. 전기/수소차 140만원 경계 ──────────────────────────────────
def test_c1_electric_exactly_1400000_zero():
    out = _run(20_000_000, 1, 1)  # 비영업승용 7%: 2000만*7% = 140만 정확히 경계
    assert out["standard_acquisition_tax"] == 1_400_000
    assert out["acquisition_tax"] == 0


def test_c2_electric_over_1400000_taxed_on_excess_only():
    out = _run(21_000_000, 1, 1)  # 21,000,000*0.07 = 1,470,000
    assert out["acquisition_tax"] == 70_000


def test_c3_hydrogen_exactly_1400000_zero():
    out = _run(20_000_000, 1, 2)
    assert out["acquisition_tax"] == 0


def test_c4_hydrogen_over_1400000_taxed_on_excess_only():
    out = _run(21_000_000, 1, 2)
    assert out["acquisition_tax"] == 70_000


# ── D. 일반차 감면 없음 ──────────────────────────────────────────
def test_d1_normal_car_no_exemption():
    out = _run(30_000_000, 1, 0)
    assert out["exemption_amount"] == 0
    assert out["acquisition_tax"] == 2_100_000


def test_d2_business_car_no_exemption():
    out = _run(20_000_000, 3, 0)
    assert out["exemption_amount"] == 0


# ── E. 하이브리드는 eco_type에 옵션 자체가 없음(감면 없음 확인) ──
def test_e_hybrid_has_no_eco_option_falls_back_no_exemption():
    # eco_type에 하이브리드용 코드가 없으므로 0(일반)으로 신청 시 감면이 전혀 적용되지 않음을 확인
    out = _run(20_000_000, 1, 0)
    assert out["exemption_amount"] == 0
    assert out["acquisition_tax"] == 1_400_000


# ── F~H. 오류 입력 ───────────────────────────────────────────────
@pytest.mark.parametrize("car_price", [0, -1000000])
def test_f_car_price_zero_or_negative_blocked(car_price):
    out = _run(car_price, 1, 0)
    assert out is None


def test_g_car_price_non_numeric_blocked():
    from modules.app_generator import generate_js
    js = generate_js(CALC, {})
    out = _exec(js, '{"car_price": "abc", "car_type": 1, "eco_type": 0}')
    assert out is None


def test_h1_car_price_nan_blocked():
    from modules.app_generator import generate_js
    js = generate_js(CALC, {})
    out = _exec(js, '{"car_price": NaN, "car_type": 1, "eco_type": 0}')
    assert out is None


@pytest.mark.parametrize("literal", ["Infinity", "-Infinity"])
def test_h2_car_price_infinite_blocked(literal):
    from modules.app_generator import generate_js
    js = generate_js(CALC, {})
    out = _exec(js, '{"car_price": %s, "car_type": 1, "eco_type": 0}' % literal)
    assert out is None


# ── I. car_type 잘못된 값 ────────────────────────────────────────
@pytest.mark.parametrize("bad_car_type", [0, 9, 99, -1])
def test_i_invalid_car_type_blocked(bad_car_type):
    out = _run(20_000_000, bad_car_type, 0)
    assert out is None


# ── J. eco_type 잘못된 값 ────────────────────────────────────────
@pytest.mark.parametrize("bad_eco_type", [3, -1, 99])
def test_j_invalid_eco_type_blocked(bad_eco_type):
    out = _run(20_000_000, 1, bad_eco_type)
    assert out is None


# ── K. 경차 + 전기/수소 동시 조건 — 큰 감면 하나만 적용 ────────────
def test_k1_light_car_plus_electric_uses_larger_exemption():
    # 표준 200만원, 경차 75만원 vs 전기 140만원 → 큰 전기 감면 140만원 적용
    out = _run(50_000_000, 2, 1)
    assert out is not None
    assert out["standard_acquisition_tax"] == 2_000_000
    assert out["exemption_amount"] == 1_400_000
    assert out["acquisition_tax"] == 600_000
    assert any("제180조" in n for n in out["notices"])
    assert any("전기자동차" in n for n in out["notices"])


def test_k2_light_car_plus_hydrogen_uses_larger_exemption():
    out = _run(50_000_000, 2, 2)
    assert out is not None
    assert out["exemption_amount"] == 1_400_000
    assert out["acquisition_tax"] == 600_000
    assert any("제180조" in n for n in out["notices"])
    assert any("수소자동차" in n for n in out["notices"])


# ── M. CQ-17 P0: 50만원 이하 미부과 경계 ───────────────────────────
def test_m1_price_500000_no_tax():
    out = _run(500_000, 1, 0)
    assert out is not None
    assert out["standard_acquisition_tax"] == 0
    assert out["exemption_amount"] == 0
    assert out["acquisition_tax"] == 0
    assert any("50만원 이하" in n for n in out["notices"])


def test_m2_price_500001_taxed():
    out = _run(500_001, 1, 0)
    assert out["standard_acquisition_tax"] == 35_000
    assert out["acquisition_tax"] == 35_000


# ── N. CQ-17 P0: 감면 일몰 ───────────────────────────────────────
def _run_asof(asof, car_price, car_type, eco_type):
    old = os.environ.get("CALCMATE_RATE_AS_OF")
    os.environ["CALCMATE_RATE_AS_OF"] = asof
    try:
        return _run(car_price, car_type, eco_type)
    finally:
        if old is None:
            os.environ.pop("CALCMATE_RATE_AS_OF", None)
        else:
            os.environ["CALCMATE_RATE_AS_OF"] = old


def test_n1_electric_cap_by_year():
    assert _run_asof("2026-12-31", 20_000_000, 1, 1)["acquisition_tax"] == 0
    # 지방세특례제한법 제66조제4항(법률 제22178호): 2027년 90만원, 2028~2029년 70만원. 정답은 별도 에이전트가 조문으로 계산
    for asof, tax in (("2027-01-01", 500_000), ("2027-12-31", 500_000),
                      ("2028-01-01", 700_000), ("2029-12-31", 700_000),
                      ("2030-01-01", 1_400_000)):
        out = _run_asof(asof, 20_000_000, 1, 1)
        assert out["acquisition_tax"] == tax, asof
        assert sum("제66조제4항" in n for n in out["notices"]) == (asof < "2030"), asof
        assert any("2029-12-31에 종료" in n for n in out["notices"]) is (asof > "2030"), asof


def test_n2_hydrogen_sunset_2027():
    assert _run_asof("2027-12-31", 20_000_000, 1, 2)["acquisition_tax"] == 0
    out = _run_asof("2028-01-01", 20_000_000, 1, 2)
    assert out["acquisition_tax"] == 1_400_000
    assert any("2027-12-31" in n for n in out["notices"])


def test_n3_light_car_sunset_2027():
    assert _run_asof("2027-12-31", 20_000_000, 2, 0)["acquisition_tax"] == 50_000
    out = _run_asof("2028-01-01", 20_000_000, 2, 0)
    assert out["acquisition_tax"] == 800_000
    assert any("2027-12-31" in n for n in out["notices"])


# ── L. 극단적으로 큰 차량가격 ─────────────────────────────────────
def test_l1_extremely_large_price_normal_car():
    out = _run(10_000_000_000, 1, 0)  # 100억원
    assert out["acquisition_tax"] == 700_000_000


def test_l2_extremely_large_price_electric():
    out = _run(10_000_000_000, 1, 1)
    assert out["acquisition_tax"] == 700_000_000 - 1_400_000


# ── 회귀: 다른 계산기 compute_rules/공통 검증 로직 미변경 확인 ────
def test_other_calculators_unaffected_by_car_tax_branch():
    """자동차_취등록세_계산기 slug 분기가 다른 계산기의 _compute_js()에 전혀
    영향을 주지 않는지 최소 확인(회귀 방지)."""
    from modules.app_generator import _compute_js
    other = {
        "slug": "freelancer-tax-3p3",
        "input_schema": {"gross_amount": "number"},
        "output_schema": {"withholding_tax": "number"},
        "formula": {"withholding_tax": "gross_amount * 0.033"},
    }
    js = _compute_js(other)
    assert "자동차" not in js
    assert "RATE_MAP" not in js
