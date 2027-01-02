"""tests/test_js_engine_expected_parity.py — CQ-02: 실제 Production JS 결과 ↔ 기대값 비교.

CALCMATE-CALCULATOR-QUALITY-CQ02-JS-PARITY-TEST-01 (docs/calculator_factory/계산기_품질강화_TODO.md CQ-02/CQ-04).

대상은 data/workspace/_site/<slug>/script.js — 현재 빌드·배포 대상인 추적된 스냅샷 그대로다.
DB 조회나 generate_js() 재생성을 하지 않는다(재생성 결과는 "다음 빌드"이지 현재 Production이 아님).

실행 방식은 tests/test_nan_infinity_guard.py::_run_compute_result()와 같은 패턴이다:
DOM 스텁 + script.js 전체 번들(components.js 공통 코드 포함)을 Node로 실행하고
window.computeResult(inputs)의 반환값을 JSON으로 받는다. 단, 여러 케이스를 한 번의 Node
실행으로 돌리고, JSON.stringify가 NaN/Infinity를 null로 바꾸기 전에 비유한 숫자를
"__nonfinite__" 표시로 바꿔 유효한 숫자처럼 보이지 않게 한다.

검증 범위의 한계:
- DOM 스텁이라 화면 표시(toLocaleString, comma(), 렌더링)는 검증하지 않는다. computeResult 반환값만 본다.
- Contract에 정의된 tolerance(현재 0.0)를 그대로 비교 기준으로 쓴다.
- Loan GT의 기대값 출처는 운영 공식의 Python 재현(tests/test_loan_calculator.py)이라 독립성이 약하다.
  여기서 일치하더라도 독립 정답이 확립된 것은 아니다.
- Loan은 단일 tolerance / 필드별 tolerance 두 방식을 관찰 결과로만 기록하고, 공식 판정에 쓰지 않는다.
- Loan GT6·GT7·GT8은 기대값 산술 불일치 의심으로 결과만 기록하고 집계에서 제외한다.
- IRP v2는 _site 스냅샷이 없어 제외한다(미해결).

보고서는 "CQ02_REPORT <섹션> <JSON>" 줄로 stdout에 출력된다(pytest -s로 확인).
"""
import json
import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
CONTRACTS = ROOT / "docs" / "contract_schema" / "instances"
LOAN_GT = ROOT / "ground_truth" / "loan-repayment-calculator" / "v1.0.0.json"

NODE_TIMEOUT_SEC = 30

# GT1~GT8 라벨은 modules/factory/ground_truth/migrate_loan.py의 케이스 순서와 같다.
# 라벨이 바뀌지 않았는지 입력값으로 다시 확인한다(파일 순서만 믿지 않음).
LOAN_LABEL_BY_INPUT = {
    (100000000, 5.0, 30): "GT1",
    (10000000, 6.0, 1): "GT2",
    (50000000, 15.0, 5): "GT3",
    (12000000, 0.0, 1): "GT4",
    (300000000, 4.5, 40): "GT5",
    (1000000000000, 5.0, 30): "GT6",
    (100000000, 1000.0, 30): "GT7",
    (100000000, 5.0, 100): "GT8",
}
# GT7·GT8: 기존 QUARANTINED. GT6: CQ-03 산술 검산에서 월 상환액 약 140원 불일치 발견.
LOAN_EXCLUDED = {"GT6", "GT7", "GT8"}
LOAN_FIELD_TOLERANCE_KEY = {
    "monthly_payment": "tolerance",
    "total_payment": "tolerance_total_payment",
    "total_interest": "tolerance_interest",
}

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

# 케이스마다 try/catch로 감싸 한 케이스의 예외가 나머지를 가리지 않게 한다.
# 비유한 숫자는 JSON.stringify 전에 표시해 null(=값 없음)과 구분한다.
_RUNNER = r"""
var __cases = %s;
function __enc(v) {
  if (typeof v === "number" && !isFinite(v)) { return {"__nonfinite__": String(v)}; }
  return v;
}
var __results = [];
for (var __i = 0; __i < __cases.length; __i++) {
  try {
    if (typeof window.computeResult !== "function") { throw new Error("window.computeResult is not a function"); }
    var __out = window.computeResult(__cases[__i]);
    if (__out === null || __out === undefined) {
      __results.push({"ok": true, "returned_null": true, "out": null});
    } else {
      var __clean = {};
      for (var __k in __out) {
        if (!Object.prototype.hasOwnProperty.call(__out, __k)) continue;
        if (__k.charAt(0) === "_") continue;
        __clean[__k] = __enc(__out[__k]);
      }
      __results.push({"ok": true, "returned_null": false, "out": __clean});
    }
  } catch (e) {
    __results.push({"ok": false, "error": String(e && e.stack ? e.stack : e).slice(0, 400)});
  }
}
process.stdout.write("__CQ02_BEGIN__" + JSON.stringify(__results) + "__CQ02_END__");
"""


def _report(section: str, payload) -> None:
    # ensure_ascii=True: Windows 콘솔(cp949)에서도 출력 인코딩 오류 없이 기록되게 한다.
    print(f"CQ02_REPORT {section} " + json.dumps(payload, ensure_ascii=True, sort_keys=True))


def _snapshot_js(slug: str) -> str:
    path = SITE / slug / "script.js"
    if not path.is_file():
        pytest.fail(f"INCOMPLETE: Production 스냅샷 없음 — {path.relative_to(ROOT)}")
    return path.read_text(encoding="utf-8")


def _run_cases(slug: str, inputs_list: list) -> list:
    """스냅샷 script.js를 Node에서 한 번 실행해 케이스별 구조화 결과를 돌려준다.
    Node 부재·timeout·비정상 종료·출력 파싱 실패·결과 개수 불일치는 모두 테스트 실패로 처리한다."""
    node = shutil.which("node")
    if not node:
        pytest.fail("INCOMPLETE: Node.js를 찾을 수 없어 Production JS를 실행할 수 없습니다.")
    harness = _DOM_STUB + "\n" + _snapshot_js(slug) + "\n" + (_RUNNER % json.dumps(inputs_list))
    fd, path = tempfile.mkstemp(suffix=".js", prefix="cq02_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(harness)
        try:
            r = subprocess.run([node, path], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=NODE_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            pytest.fail(f"INCOMPLETE: {slug} Node 실행 timeout({NODE_TIMEOUT_SEC}s)")
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    if r.returncode != 0:
        pytest.fail(f"INCOMPLETE: {slug} Node 비정상 종료(code={r.returncode}): {r.stderr.strip()[:400]}")
    out = r.stdout
    start, end = out.find("__CQ02_BEGIN__"), out.find("__CQ02_END__")
    if start < 0 or end < 0:
        pytest.fail(f"INCOMPLETE: {slug} 결과 마커 없음 — stdout: {out.strip()[:300]}")
    try:
        results = json.loads(out[start + len("__CQ02_BEGIN__"):end])
    except ValueError as e:
        pytest.fail(f"INCOMPLETE: {slug} 결과 JSON 파싱 실패: {e}")
    if len(results) != len(inputs_list):
        pytest.fail(f"INCOMPLETE: {slug} 결과 {len(results)}건 != 입력 {len(inputs_list)}건")
    return results


def _actual_number(result: dict, field: str):
    """케이스 실행 결과에서 숫자 출력 하나를 꺼낸다. (value, problem) — problem이 있으면 value는 None."""
    if not result.get("ok"):
        return None, f"JS_EXCEPTION: {result.get('error')}"
    if result.get("returned_null"):
        return None, "RETURNED_NULL"
    out = result.get("out") or {}
    if field not in out:
        return None, "FIELD_MISSING"
    v = out[field]
    if isinstance(v, dict) and "__nonfinite__" in v:
        return None, f"NON_FINITE({v['__nonfinite__']})"
    if v is None:
        return None, "NULL_VALUE"
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None, f"NOT_A_NUMBER({type(v).__name__})"
    return v, None


def _compare(expected, actual, tolerance: float, field: str) -> dict:
    """modules.factory.parity.compare_values(CQ-03 REUSE)로 숫자 하나를 비교한다.
    bool·문자열·None 기대값은 compare_values의 느슨한 규칙을 타지 않도록 미리 막는다."""
    from modules.factory.parity import compare_values

    if isinstance(expected, bool) or not isinstance(expected, (int, float)):
        return {"field": field, "expected": expected, "actual": actual, "tolerance": tolerance,
                "status": "EXPECTED_NOT_NUMERIC"}
    c = compare_values(expected, actual, float(tolerance), field)
    return {"field": field, "expected": expected, "actual": actual, "tolerance": tolerance,
            "difference": c.difference, "status": "MATCH" if c.passed else "MISMATCH"}


def _contract_cases(slug: str) -> tuple[list, float]:
    path = CONTRACTS / f"{slug}.yaml"
    if not path.is_file():
        pytest.fail(f"INCOMPLETE: Contract 없음 — {path.relative_to(ROOT)}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for key in ("rounding", "rounding_policy"):
        assert key not in data, (
            f"{slug} Contract에 '{key}'가 생겼습니다 — 정확 일치 전제가 바뀌었으므로 이 테스트를 재검토하세요.")
    cases = data.get("test_cases") or []
    if not cases:
        pytest.fail(f"INCOMPLETE: {slug} Contract test_cases가 비어 있습니다(빈 집합은 PASS가 아님).")
    for i, tc in enumerate(cases):
        if not tc.get("input") or not tc.get("expected"):
            pytest.fail(f"INCOMPLETE: {slug} test_cases[{i}]에 input/expected가 없습니다.")
    tolerance = float(data.get("tolerance", 0.0))
    return cases, tolerance


def _run_contract_parity(slug: str, expected_count: int) -> None:
    cases, tolerance = _contract_cases(slug)
    assert len(cases) == expected_count, f"{slug} test_cases {len(cases)}건 != 승인 범위 {expected_count}건"
    results = _run_cases(slug, [tc["input"] for tc in cases])

    rows, failures = [], []
    for i, (tc, res) in enumerate(zip(cases, results)):
        for field, expected in tc["expected"].items():
            if isinstance(expected, str):       # AP-9.1: 판정 단계처럼 글자인 정답은 똑같아야 한다
                actual = (res.get("out") or {}).get(field) if res.get("ok") else None
                rows.append({"case": i + 1, "input": tc["input"], "field": field, "expected": expected, "actual": actual,
                             "status": "MATCH" if type(actual) is str and actual == expected else "MISMATCH"})
                if rows[-1]["status"] != "MATCH":
                    failures.append(rows[-1])
                continue
            actual, problem = _actual_number(res, field)
            if problem:
                row = {"case": i + 1, "input": tc["input"], "field": field, "expected": expected,
                       "actual": None, "status": problem}
            else:
                row = {"case": i + 1, "input": tc["input"], **_compare(expected, actual, tolerance, field)}
            rows.append(row)
            if row["status"] != "MATCH":
                failures.append(row)

    _report(slug, {
        "source": f"data/workspace/_site/{slug}/script.js",
        "expected_source": f"docs/contract_schema/instances/{slug}.yaml test_cases (출처 미기록)",
        "tolerance_policy": f"Contract tolerance={tolerance}",
        "cases": len(cases), "comparisons": len(rows),
        "matched": len(rows) - len(failures), "not_matched": len(failures),
        "rows": rows,
    })
    assert not failures, f"{slug}: 기대값과 다른 비교 {len(failures)}건 — {failures}"


def test_bmi_contract_cases_match_production_js():
    _run_contract_parity("bmi-calculator", expected_count=81)


def test_real_estate_brokerage_fee_contract_cases_match_production_js():
    _run_contract_parity("real-estate-brokerage-fee", expected_count=74)


def _loan_cases() -> list:
    if not LOAN_GT.is_file():
        pytest.fail(f"INCOMPLETE: Loan GT 없음 — {LOAN_GT.relative_to(ROOT)}")
    suite = json.loads(LOAN_GT.read_text(encoding="utf-8"))
    cases = suite.get("cases") or []
    assert len(cases) == 8, f"Loan GT v1.0.0 케이스 {len(cases)}건 != 8건"
    labeled = []
    for c in cases:
        i = c.get("inputs") or {}
        key = (i.get("principal"), float(i.get("annual_rate")), i.get("term_years"))
        label = LOAN_LABEL_BY_INPUT.get(key)
        assert label, f"Loan GT 케이스 입력이 알려진 GT1~GT8과 다릅니다: {i} — GT 파일 변경 여부를 확인하세요."
        labeled.append((label, c))
    assert sorted(l for l, _ in labeled) == sorted(LOAN_LABEL_BY_INPUT.values()), "Loan GT 라벨 중복/누락"
    return labeled


def test_loan_gt_cases_observed_against_production_js():
    """관찰 전용: 실행·출력 무결성만 단언하고, 값 비교는 두 tolerance 방식으로 기록만 한다."""
    labeled = _loan_cases()
    results = _run_cases("loan-repayment-calculator", [c["inputs"] for _, c in labeled])

    rows, execution_problems = [], []
    for (label, case), res in zip(labeled, results):
        expected = case.get("expected_outputs") or {}
        for field in ("monthly_payment", "total_payment", "total_interest"):
            actual, problem = _actual_number(res, field)
            if problem:
                execution_problems.append({"gt": label, "field": field, "status": problem})
                continue
            if field not in expected:
                execution_problems.append({"gt": label, "field": field, "status": "EXPECTED_MISSING"})
                continue
            single_tol = case.get("tolerance")
            field_tol_key = LOAN_FIELD_TOLERANCE_KEY[field]
            field_tol = case.get(field_tol_key)
            single = _compare(expected[field], actual, single_tol, field)
            fieldwise = (_compare(expected[field], actual, field_tol, field) if field_tol is not None
                         else {"status": "FIELD_TOLERANCE_MISSING"})
            rows.append({
                "gt": label, "case_uuid": case.get("id"), "field": field,
                "expected": expected[field], "actual": actual,
                "difference": single.get("difference"),
                "single_tolerance": single_tol, "single_status": single["status"],
                "field_tolerance_key": field_tol_key, "field_tolerance": field_tol,
                "field_status": fieldwise["status"],
                "excluded_from_tally": label in LOAN_EXCLUDED,
            })

    def _tally(key):
        scoped = [r for r in rows if not r["excluded_from_tally"]]
        return {"in_scope_comparisons": len(scoped),
                "match": sum(1 for r in scoped if r[key] == "MATCH"),
                "mismatch": sum(1 for r in scoped if r[key] == "MISMATCH")}

    _report("loan-repayment-calculator", {
        "source": "data/workspace/_site/loan-repayment-calculator/script.js",
        "expected_source": "modules/factory/ground_truth/loan-repayment-calculator/v1.0.0.json "
                           "(VERIFIED_CALCULATOR = 운영 공식의 Python 재현, 독립성 약함)",
        "official_verdict": "NONE — tolerance 정책 미확정, 관찰 결과만 기록",
        "excluded_from_tally": sorted(LOAN_EXCLUDED),
        "observation_single_tolerance": _tally("single_status"),
        "observation_field_tolerance": _tally("field_status"),
        "execution_problems": execution_problems,
        "rows": rows,
    })
    # 값 일치 여부는 단언하지 않는다. 실행·출력 무결성(8건 × 3필드가 유한한 숫자로 나옴)만 단언한다.
    assert not execution_problems, f"Loan JS 실행/출력 문제: {execution_problems}"
    assert len(rows) == 8 * 3


def test_irp_tax_credit_v2_excluded_no_production_snapshot():
    """IRP v2는 _site 스냅샷이 없어 이번 범위에서 제외한다. 스냅샷이 생기면 제외 사유가
    사라지므로 이 테스트가 실패해 범위 재검토를 요구한다."""
    snapshot = SITE / "irp-tax-credit-v2" / "script.js"
    _report("irp-tax-credit-v2", {
        "status": "UNRESOLVED — EXCLUDED",
        "reason": "data/workspace/_site/irp-tax-credit-v2/ 스냅샷 없음. DB 조회·generate_js 재생성은 승인 범위 밖",
        "contract_cases": 3,
        "snapshot_exists": snapshot.is_file(),
    })
    assert not snapshot.is_file(), "IRP v2 스냅샷이 생겼습니다 — CQ-02 범위를 재검토하세요."
