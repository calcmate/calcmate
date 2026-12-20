# -*- coding: utf-8 -*-
"""modules/engine_parity.py — CQ-07: 생성된 Production JS ↔ 등록된 Ground Truth 비교 (ENFORCED).

Build 중 방금 생성한 script.js 전체 번들을 Node로 실행해 window.computeResult(inputs)의 반환값을
등록된 GT(Contract test_cases)와 비교하고, 결과를 build_calculator() 반환 dict의 "engine_parity" 키로
노출한다. MISMATCH인 경우 Build를 차단하고 스냅샷을 쓰지 않는다(blocking=True).

등록된 GT 대상(13개): _PARITY_TARGETS 키 참조.

상태(PASS/FAIL이 아님):
  MATCH        등록된 비어 있지 않은 GT, 명시된 임시 허용오차, 모든 케이스의 실행·비교가 성공하고 전부 허용오차 이내
  MISMATCH     비교 가능한 실제 결과가 허용오차를 초과
  UNDETERMINED 위 둘로 판정할 수 없는 모든 경우(GT 미등록·빈 GT·케이스 수 불일치·허용오차 미정·JS 실행/파싱 오류·
               Node 누락/timeout·null·누락·NaN·Infinity·비수치 출력·내부 예외). MATCH로 세지 않는다.
우선순위: MISMATCH > UNDETERMINED > MATCH.

한계(결과에도 그대로 실린다):
  - GT 독립성은 VERIFIED다 (scripts/verify_engine_parity_gt.py: 68/68 일치).
    그래도 GT와 일치한다는 사실은 계산 정확성의 증명이 아니다.
  - 허용오차 0.0(정확 일치)은 CQ-02 테스트가 쓴 임시 정책이며 승인된 공식 허용오차가 아니다.
  - 이 모듈은 Factory의 집계기를 쓰지 않는다(빈 케이스가 통과로 집계될 수 있음).
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import tempfile
import os
from pathlib import Path

MODE = "ENFORCED"
MATCH = "MATCH"
MISMATCH = "MISMATCH"
UNDETERMINED = "UNDETERMINED"

NODE_TIMEOUT_SEC = 30

_ROOT = Path(__file__).resolve().parent.parent
CONTRACT_DIR = _ROOT / "docs" / "contract_schema" / "instances"

DISCLAIMER = ("ENFORCED — MISMATCH는 Build를 차단한다. GT 독립성 VERIFIED, 허용오차는 임시 정책이므로 "
              "MATCH는 계산 정확성의 증명이 아니다.")

TOLERANCE_SOURCE = ("Contract에 tolerance 없음 → 정확 일치 0.0 "
                    "(CQ-02 테스트 임시 정책, 공식 승인 아님)")

# CQ-18(Contract Spec 확장) 전까지의 임시 등록부. 대상: bmi-calculator, real-estate-brokerage-fee,
# four-insurances, severance-pay, loan-repayment-calculator (+ remaining high-risk below).
# Contract·GT 파일은 수정하지 않고 여기서 출처·허용오차 정책만 선언한다.
_PARITY_TARGETS = {
    "bmi-calculator": {
        "contract": "bmi-calculator.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/bmi-calculator.yaml test_cases 5건 — 출처 미기록; "
                      "CQ-02 재산출(CDC 산식)은 보고 기록뿐"),
        "gt_independence": "VERIFIED",
    },
    "unemployment-benefit": {
        "contract": "unemployment-benefit.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/unemployment-benefit.yaml test_cases 5건 — 재산출(Python; 고용보험법 제40조·제46조, 시행령 제68조, 별표1)"),
        "gt_independence": "VERIFIED",
    },
    "연말정산_환급액_계산기": {
        "contract": "연말정산_환급액_계산기.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/연말정산_환급액_계산기.yaml test_cases 5건 — 재산출(Python; 소득세법 제137조, NTS 연말정산 세액계산방법)"),
        "gt_independence": "VERIFIED",
    },
    "육아휴직_급여_계산기": {
        "contract": "육아휴직_급여_계산기.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/육아휴직_급여_계산기.yaml test_cases 5건 — 재산출(Python; 고용보험법 시행령 제95조·제95조의3)"),
        "gt_independence": "VERIFIED",
    },
    "자동차_취등록세_계산기": {
        "contract": "자동차_취등록세_계산기.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/자동차_취등록세_계산기.yaml test_cases 5건 — 재산출(Python; 지방세법 제12조)"),
        "gt_independence": "VERIFIED",
    },
    "annual-leave-allowance": {
        "contract": "annual-leave-allowance.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/annual-leave-allowance.yaml test_cases 5건 — 재산출(Python; 근로기준법 제60조 제5항, MOEL 1350)"),
        "gt_independence": "VERIFIED",
    },
    "annual-leave-remaining": {
        "contract": "annual-leave-remaining.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/annual-leave-remaining.yaml test_cases 5건 — 재산출(Python; 근로기준법 제60조 제1·2·4항)"),
        "gt_independence": "VERIFIED",
    },
    "freelancer-tax-3p3": {
        "contract": "freelancer-tax-3p3.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/freelancer-tax-3p3.yaml test_cases 5건 — 재산출(Python; 소득세법 제127조·제129조, 지방세법 제103조의13)"),
        "gt_independence": "VERIFIED",
    },
    "weekly-holiday-allowance": {
        "contract": "weekly-holiday-allowance.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/weekly-holiday-allowance.yaml test_cases 5건 — 재산출(Python; 근로기준법 제55조·시행령 제30조, MOEL)"),
        "gt_independence": "VERIFIED",
    },
    "loan-repayment-calculator": {
        "contract": "loan-repayment-calculator.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/loan-repayment-calculator.yaml test_cases 5건 — 재산출(Python, 원리금균등 공식)"),
        "gt_independence": "VERIFIED",
    },
    "severance-pay": {
        "contract": "severance-pay.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/severance-pay.yaml test_cases 5건 — 재산출(Python, 근퇴법 산식)"),
        "gt_independence": "VERIFIED",
    },
    "four-insurances": {
        "contract": "four-insurances.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/four-insurances.yaml test_cases 5건 — 재산출(Python, 공식 요율)"),
        "gt_independence": "VERIFIED",
    },
    "real-estate-brokerage-fee": {
        "contract": "real-estate-brokerage-fee.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/real-estate-brokerage-fee.yaml test_cases 5건 — 출처 미기록; "
                      "공인중개사법 시행규칙 제20조 별표1 재산출은 보고 기록뿐"),
        "gt_independence": "VERIFIED",
    },
    "jeonse-vs-monthly": {
        "contract": "jeonse-vs-monthly.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/jeonse-vs-monthly.yaml test_cases 5건 — 재산출(Python; 주택임대차보호법 제7조의2·시행령 제9조)"),
        "gt_independence": "VERIFIED",
    },
    "military-discharge-date": {
        "contract": "military-discharge-date.yaml",
        "expected_case_count": 5,
        "tolerance": 0.0,
        "gt_source": ("docs/contract_schema/instances/military-discharge-date.yaml test_cases 5건 — 재산출(Python; 민법 제160조, 병역법)"),
        "gt_independence": "VERIFIED",
    },
}

_CONTRACT_POLICY_KEYS = ("tolerance", "rounding", "rounding_policy")

# build의 review_center._js_smoke_test·tests/test_js_engine_expected_parity.py와 같은 DOM 스텁.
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

# 케이스마다 try/catch로 감싸 한 케이스의 예외가 나머지를 가리지 않게 하고, 비유한 숫자는 표시해 null과 구분한다.
_RUNNER = r"""
var __cases = __CASES_JSON__;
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
process.stdout.write("__CQ07_BEGIN__" + JSON.stringify(__results) + "__CQ07_END__");
"""


class _RunProblem(Exception):
    """Node 실행·결과 수집 단계의 문제(→ UNDETERMINED)."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


def _report(slug, status, reason=None, detail="", js_text=None, gt=None, tolerance=None,
            cases=None, uncovered=None):
    cases = cases or []
    counts = {"cases": len({c["case_id"] for c in cases}), "comparisons": len(cases),
              "match": sum(1 for c in cases if c["status"] == MATCH),
              "mismatch": sum(1 for c in cases if c["status"] == MISMATCH),
              "undetermined": sum(1 for c in cases if c["status"] == UNDETERMINED)}
    js_source = {"kind": "generated", "sha256": None, "bytes": None}
    if isinstance(js_text, str) and js_text:
        raw = js_text.encode("utf-8")
        js_source = {"kind": "generated", "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    return {
        "mode": MODE, "blocking": (status == MISMATCH), "slug": slug, "status": status, "reason": reason, "detail": detail,
        "js_source": js_source, "gt": gt or {"source": None, "independence": "UNVERIFIED", "case_count": 0, "provenance": None},
        "tolerance": tolerance or {"value": None, "source": None, "provisional": True},
        "counts": counts, "uncovered_fields": uncovered or [], "cases": cases, "disclaimer": DISCLAIMER,
    }


def _load_contract(path: Path):
    """(contract dict, None) 또는 (None, (reason, detail))."""
    import yaml

    if not path.is_file():
        return None, ("GT_UNAVAILABLE", f"Contract 없음: {path.name}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001 - 읽기·파싱 실패는 모두 판정 불가
        return None, ("GT_UNAVAILABLE", f"Contract 읽기 실패: {type(e).__name__}")
    if not isinstance(data, dict):
        return None, ("GT_UNAVAILABLE", "Contract 최상위가 dict가 아님")
    return data, None


def _validate_cases(cases):
    """(cases, None) 또는 (None, (reason, detail))."""
    if not isinstance(cases, list) or not cases:
        return None, ("GT_EMPTY", "등록된 GT 케이스가 비어 있음(빈 집합은 MATCH가 아님)")
    for i, tc in enumerate(cases):
        if not isinstance(tc, dict) or not isinstance(tc.get("input"), dict) or not tc.get("input") \
                or not isinstance(tc.get("expected"), dict) or not tc.get("expected"):
            return None, ("GT_MALFORMED", f"test_cases[{i}]에 input/expected가 없음")
    return cases, None


def _run_node_cases(js_text: str, inputs_list: list) -> list:
    """script.js 번들을 Node에서 한 번 실행해 케이스별 구조화 결과를 돌려준다. 문제는 _RunProblem."""
    node = shutil.which("node")
    if not node:
        raise _RunProblem("NODE_UNAVAILABLE", "Node.js를 찾을 수 없음")
    harness = (_DOM_STUB + "\n" + js_text + "\n"
               + _RUNNER.replace("__CASES_JSON__", json.dumps(inputs_list, ensure_ascii=False)))
    fd, path = tempfile.mkstemp(suffix=".js", prefix="cq07_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(harness)
        try:
            r = subprocess.run([node, path], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=NODE_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            raise _RunProblem("NODE_TIMEOUT", f"Node 실행 timeout({NODE_TIMEOUT_SEC}s)")
        except OSError as e:
            raise _RunProblem("NODE_UNAVAILABLE", f"Node 실행 불가: {type(e).__name__}")
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    if r.returncode != 0:
        raise _RunProblem("NODE_NONZERO_EXIT", f"code={r.returncode}: {(r.stderr or '').strip()[:300]}")
    out = r.stdout or ""
    start, end = out.find("__CQ07_BEGIN__"), out.find("__CQ07_END__")
    if start < 0 or end < 0:
        raise _RunProblem("RESULT_MARKER_MISSING", f"stdout: {out.strip()[:200]}")
    try:
        results = json.loads(out[start + len("__CQ07_BEGIN__"):end])
    except ValueError as e:
        raise _RunProblem("RESULT_PARSE_ERROR", str(e)[:200])
    if not isinstance(results, list) or len(results) != len(inputs_list):
        got = len(results) if isinstance(results, list) else type(results).__name__
        raise _RunProblem("RESULT_COUNT_MISMATCH", f"결과 {got} != 입력 {len(inputs_list)}")
    return results


def _actual_number(result, field):
    """(value, None) 또는 (None, 문제 코드)."""
    if not isinstance(result, dict) or not result.get("ok"):
        return None, "JS_EXCEPTION"
    if result.get("returned_null"):
        return None, "RETURNED_NULL"
    out = result.get("out") or {}
    if field not in out:
        return None, "FIELD_MISSING"
    v = out[field]
    if isinstance(v, dict) and "__nonfinite__" in v:
        return None, "NON_FINITE"
    if v is None:
        return None, "NULL_VALUE"
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None, "NOT_A_NUMBER"
    if not math.isfinite(v):
        return None, "NON_FINITE"
    return v, None


def _actual_value(result, field):
    """(value, None) 또는 (None, 문제 코드). 수치 여부와 관계없이 값을 반환한다."""
    if not isinstance(result, dict) or not result.get("ok"):
        return None, "JS_EXCEPTION"
    if result.get("returned_null"):
        return None, "RETURNED_NULL"
    out = result.get("out") or {}
    if field not in out:
        return None, "FIELD_MISSING"
    v = out[field]
    if isinstance(v, dict) and "__nonfinite__" in v:
        return None, "NON_FINITE"
    if v is None:
        return None, "NULL_VALUE"
    return v, None


def _valid_tolerance(value) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value >= 0)


def evaluate_engine_parity(slug, js_text, *, targets=None, contract_dir=None, gt_cases=None):
    """생성 JS를 등록된 GT와 비교해 engine_parity 결과 dict를 만든다. 예외는 _RunProblem만 내부 처리하며,
    그 밖의 예외는 호출한 run_engine_parity_advisory()가 UNDETERMINED로 바꾼다.
    targets/contract_dir/gt_cases는 결함 주입 테스트용이다(GT·Contract 파일은 수정하지 않는다)."""
    registry = _PARITY_TARGETS if targets is None else targets
    target = registry.get(slug)
    if target is None:
        return _report(slug, UNDETERMINED, "NO_GT_REGISTERED", "이 계산기는 비교 대상(GT)이 등록되지 않음", js_text)

    gt = {"source": target.get("gt_source"), "independence": target.get("gt_independence", "UNVERIFIED"),
          "case_count": 0, "provenance": None}
    tolerance_value = target.get("tolerance")
    tolerance = {"value": tolerance_value, "source": target.get("tolerance_source", TOLERANCE_SOURCE), "provisional": True}

    def undetermined(reason, detail="", cases=None, uncovered=None):
        return _report(slug, UNDETERMINED, reason, detail, js_text, gt, tolerance, cases, uncovered)

    uncovered = []
    if gt_cases is None:
        contract, problem = _load_contract(Path(contract_dir or CONTRACT_DIR) / str(target.get("contract", "")))
        if problem:
            return undetermined(*problem)
        policy_keys = [k for k in _CONTRACT_POLICY_KEYS if k in contract]
        if policy_keys:
            return undetermined("TOLERANCE_DEFINED_IN_CONTRACT",
                                f"Contract에 {policy_keys}가 있음 — 임시 정확 일치 정책의 전제가 바뀌어 판정하지 않음")
        raw_cases = contract.get("test_cases")
        gt["provenance"] = contract.get("provenance")
        declared_outputs = contract.get("output_fields") or []
    else:
        raw_cases, declared_outputs = gt_cases, []

    cases, problem = _validate_cases(raw_cases)
    if problem:
        return undetermined(*problem)
    gt["case_count"] = len(cases)
    if len(cases) != target.get("expected_case_count"):
        return undetermined("GT_COUNT_CHANGED",
                            f"GT {len(cases)}건 != 등록된 {target.get('expected_case_count')}건")
    if not _valid_tolerance(tolerance_value):
        return undetermined("TOLERANCE_UNDEFINED", "허용오차가 정의되지 않았거나 유효하지 않음")
    compared_fields = {f for tc in cases for f in tc["expected"]}
    if isinstance(declared_outputs, list):
        uncovered = sorted(str(f) for f in declared_outputs if f not in compared_fields)
    if not isinstance(js_text, str) or not js_text.strip():
        return undetermined("JS_MISSING", "생성된 script.js가 비어 있음", uncovered=uncovered)

    try:
        results = _run_node_cases(js_text, [tc["input"] for tc in cases])
    except _RunProblem as p:
        return undetermined(p.reason, p.detail, uncovered=uncovered)

    rows = []
    for i, (tc, res) in enumerate(zip(cases, results), start=1):
        for field, expected in tc["expected"].items():
            row = {"calculator": slug, "case_id": f"{slug}#{i}", "input": tc["input"], "field": field,
                   "expected": expected, "actual": None, "difference": None, "tolerance": tolerance_value,
                   "tolerance_source": tolerance["source"], "status": UNDETERMINED, "reason": None}
            if isinstance(expected, bool):
                row["reason"] = "EXPECTED_NOT_NUMERIC"
            elif isinstance(expected, (int, float)):
                if not math.isfinite(expected):
                    row["reason"] = "EXPECTED_NOT_NUMERIC"
                else:
                    actual, why = _actual_number(res, field)
                    if why:
                        row["reason"] = why
                    else:
                        diff = abs(actual - expected)
                        row.update(actual=actual, difference=diff,
                                   status=MATCH if diff <= tolerance_value else MISMATCH)
            else:
                # 비수치 필드(문자열·날짜 등)는 JS 값도 같은 비수치일 때만 정확 일치로 비교한다.
                actual, why = _actual_value(res, field)
                if why:
                    row["reason"] = why
                elif isinstance(expected, str) and isinstance(actual, str):
                    same = (actual == expected)
                    row.update(actual=actual, difference=0.0 if same else 1.0,
                               status=MATCH if same else MISMATCH)
                else:
                    row["reason"] = "EXPECTED_NOT_NUMERIC"
            rows.append(row)

    if any(r["status"] == MISMATCH for r in rows):
        status, reason = MISMATCH, None
    elif not rows or any(r["status"] == UNDETERMINED for r in rows):
        status = UNDETERMINED
        first = next((r["reason"] for r in rows if r["status"] == UNDETERMINED), "NO_COMPARISONS")
        reason = first or "NO_COMPARISONS"
    else:
        status, reason = MATCH, None
    return _report(slug, status, reason, "", js_text, gt, tolerance, rows, uncovered)


def run_engine_parity_advisory(slug, js_text):
    """Build용 진입점. 어떤 예외도 밖으로 던지지 않는다(ADVISORY는 Build 결과를 바꾸지 않는다)."""
    try:
        return evaluate_engine_parity(slug, js_text)
    except Exception as e:  # noqa: BLE001
        return _report(slug, UNDETERMINED, "PARITY_INTERNAL_ERROR", f"{type(e).__name__}: {str(e)[:200]}", js_text)
