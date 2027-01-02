# -*- coding: utf-8 -*-
"""CALCMATE-CQ07-ENGINE-PARITY-ADVISORY-IMPLEMENTATION-01 — 생성 JS ↔ 등록 GT 비교(ADVISORY) 검증.

대상은 BMI·부동산 중개보수뿐이다. 기대값은 Contract test_cases(독립성 UNVERIFIED), 허용오차 0.0은 임시 정책이다.
여기서 MATCH가 나와도 계산 정확성의 증명이 아니다.

- Node가 없으면 Node를 쓰는 테스트는 SKIPPED로 남는다(SKIPPED는 PASS가 아니다).
- positive control은 배포 스냅샷 data/workspace/_site/<slug>/script.js를 읽기 전용으로 사용한다(쓰기 없음).
  생성기를 실행한 JS와의 동일성은 이 테스트의 범위 밖이다.
- 결함 주입은 GT 인자·JS 문자열 변형으로만 한다. Contract·GT·_site 파일은 수정하지 않는다.
- 통합 테스트는 build_calculator()의 외부 의존을 대역으로 바꾸고 tmp_path 아래에만 쓴다.
"""
import copy
import hashlib
import inspect
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

import api.services.calculator_service as svc
import modules.app_generator as AG
import modules.engine_parity as EP
import modules.review_center as RC
import modules.site_snapshot as SS
from deployed_snapshot import DEPLOYED_RATE_DATE, deployed_in

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
BMI = "bmi-calculator"
RE = "real-estate-brokerage-fee"
FI = "four-insurances"
SEV = "severance-pay"
LOAN = "loan-repayment-calculator"
ALA = "annual-leave-allowance"
ALR = "annual-leave-remaining"
FT = "freelancer-tax-3p3"
UB = "unemployment-benefit"
WHA = "weekly-holiday-allowance"
YR = "연말정산_환급액_계산기"
CH = "육아휴직_급여_계산기"
CAR = "자동차_취등록세_계산기"


@pytest.fixture(autouse=True)
def _deployed_as_of(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", DEPLOYED_RATE_DATE)


needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js 없음 — SKIPPED(PASS 아님)")


def _site_js(slug):
    p = SITE / slug / "script.js"
    if not p.is_file():
        pytest.fail(f"INCOMPLETE: 배포 스냅샷 없음 — {p}")
    return p.read_text(encoding="utf-8")


def _contract_cases(slug):
    data = yaml.safe_load((EP.CONTRACT_DIR / f"{slug}.yaml").read_text(encoding="utf-8"))
    return copy.deepcopy(data["test_cases"])


def _fn(body):
    return "window.computeResult = function(inputs){ " + body + " };"


def _mutate(js, old, new):
    assert js.count(old) >= 1, f"변형 대상 문자열 없음: {old}"
    out = js.replace(old, new, 1)
    assert out != js
    return out


BMI_LINE = "var bmi = Math.round(g * 10000000 / area) / 100;"
BMI_ONE_DIGIT = "var bmi = Math.round(g * 1000000 / area) / 10;"
BMI_FIELDS = sum(type(v) in (int, float) for c in _contract_cases(BMI) for v in c["expected"].values())


# ── 1. positive control ────────────────────────────────────────────────────────────────────────
@needs_node
@pytest.mark.parametrize("slug,n_fields", [(BMI, 238), (RE, 146), ("jeonse-vs-monthly", 96), (FI, 110), (SEV, 130), (ALA, 82), (ALR, 286), (UB, 105), (WHA, 100), (YR, 300), (FT, 100), (CH, 160),
    # 자동차: 2026년에만 적용하는 사례 1건을 뺀 60건×4칸이 적용 대상이다.
    (CAR, 240)])
def test_positive_control_registered_gt_matches_deployed_js(slug, n_fields):
    js = _site_js(slug)
    r = EP.evaluate_engine_parity(slug, js)
    assert r["status"] == EP.MATCH, r
    assert r["mode"] == "ENFORCED" and r["blocking"] is False
    assert r["counts"]["match"] == n_fields and r["counts"]["mismatch"] == 0 and r["counts"]["undetermined"] == 0
    assert all(c["difference"] == 0.0 and c["status"] == EP.MATCH for c in r["cases"])
    # 독립성 플래그는 독립 검증(verify_engine_parity_gt.py) 완료 기준으로 VERIFIED로 고정한다.
    assert r["gt"]["independence"] == "VERIFIED"
    assert r["tolerance"]["value"] == 0.0 and r["tolerance"]["provisional"] is True
    assert r["js_source"]["sha256"] == hashlib.sha256(js.encode("utf-8")).hexdigest()
    assert "증명이 아니다" in r["disclaimer"]


@needs_node
def test_loan_answers_match_within_a_hundredth_of_a_won():
    """AP-9.1: 대출은 반올림 전 소수를 내보낸다. 계산 순서에 따른 차이만 허용하고, 그보다 크면 불일치다."""
    js = _site_js(LOAN)
    r = EP.evaluate_engine_parity(LOAN, js)
    assert r["status"] == EP.MATCH and r["counts"]["match"] == 135, r
    assert r["tolerance"]["value"] == 0.01 and max(c["difference"] for c in r["cases"]) < 0.0001
    worse = _mutate(js, 'out["total_interest"] = now.interest;', 'out["total_interest"] = now.interest + 0.02;')
    assert EP.evaluate_engine_parity(LOAN, worse)["status"] == EP.MISMATCH


# ── AP-7.2: 케이스별 적용 기간 ─────────────────────────────────────────────────────────────────
def _generated_js(slug, monkeypatch, as_of):
    from modules.registry_loader import invalidate, load_registry
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
    invalidate()
    return AG.generate_js(load_registry()[slug], {})


@needs_node
@pytest.mark.parametrize("slug,as_of,applicable", [
    # AP-8.2: 새 입력 정답 추가 — 4대보험 17건(2027년 상반기), 실업급여 26건(이직일로 구간을 고르므로 기한 없음)
    (FI, "2026-12-31", 5), (FI, "2027-01-01", 22), (FI, "2027-06-30", 22),
    (UB, "2026-12-31", 35), (UB, "2027-01-01", 35),
    (FT, "2026-12-31", 24), (FT, "2027-01-01", 25)])
def test_generated_js_matches_cases_effective_on_build_date(slug, as_of, applicable, monkeypatch):
    r = EP.evaluate_engine_parity(slug, _generated_js(slug, monkeypatch, as_of))
    assert r["status"] == EP.MATCH, r
    assert r["gt"]["as_of"] == as_of and r["gt"]["applicable_case_count"] == applicable


@needs_node
@pytest.mark.parametrize("slug", [FI, UB, FT])
def test_2026_js_on_2027_build_date_is_mismatch(slug, monkeypatch):
    """연도 전환이 빠진 산출물(2026년 요율)은 2027년 기준일에 반드시 불일치로 잡혀야 한다."""
    js = _generated_js(slug, monkeypatch, "2026-12-31")
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2027-01-01")
    assert EP.evaluate_engine_parity(slug, js)["status"] == EP.MISMATCH


def test_no_case_for_build_date_is_undetermined_not_match(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2027-07-01")     # 국민연금 상·하한이 바뀌는 날
    r = EP.evaluate_engine_parity(FI, "window.computeResult=function(){};")
    assert (r["status"], r["reason"]) == (EP.UNDETERMINED, "GT_NO_CASE_FOR_AS_OF")


@pytest.mark.parametrize("period", [
    {"effective_from": "2027/01/01"}, {"effective_from": "2027-01-02", "effective_to": "2027-01-01"}])
def test_bad_effective_period_is_undetermined(period):
    cases = _contract_cases(BMI)
    cases[0].update(period)
    r = EP.evaluate_engine_parity(BMI, "x", gt_cases=cases)
    assert (r["status"], r["reason"]) == (EP.UNDETERMINED, "GT_MALFORMED")


def test_cases_effective_on_bounds_are_inclusive_and_keep_case_numbers():
    from datetime import date
    cases = [{"effective_to": "2026-12-31"}, {"effective_from": "2027-01-01"}, {}]
    assert [i for i, _ in EP.cases_effective_on(cases, date(2026, 12, 31))] == [1, 3]
    assert [i for i, _ in EP.cases_effective_on(cases, date(2027, 1, 1))] == [2, 3]


@needs_node
def test_real_estate_answers_are_all_compared():
    r = EP.evaluate_engine_parity(RE, _site_js(RE))
    assert r["status"] == EP.MATCH
    assert r["uncovered_fields"] == []       # AP-9.1: 정답에 있는 값을 모두 비교한다


# ── 2. GT 결함 주입 ────────────────────────────────────────────────────────────────────────────
@needs_node
def test_gt_defect_injection_bmi_22_49_to_22_50_is_mismatch():
    cases = _contract_cases(BMI)
    assert cases[0]["expected"]["bmi"] == 22.49
    cases[0]["expected"]["bmi"] = 22.50
    r = EP.evaluate_engine_parity(BMI, _site_js(BMI), gt_cases=cases)
    assert r["status"] == EP.MISMATCH, r
    assert r["counts"]["mismatch"] == 1 and r["counts"]["match"] == BMI_FIELDS - 1
    bad = next(c for c in r["cases"] if c["status"] == EP.MISMATCH)
    assert bad["case_id"] == f"{BMI}#1" and bad["expected"] == 22.50 and bad["actual"] == 22.49
    assert bad["difference"] == pytest.approx(0.01, abs=1e-9)


# ── 3. 실제 JS 산식 결함 ───────────────────────────────────────────────────────────────────────
@needs_node
@pytest.mark.parametrize("slug,old,new,bad_case", [
    (BMI, BMI_LINE, BMI_ONE_DIGIT, None),       # 반올림 자릿수 결함 (여러 케이스 영향)
    (BMI, BMI_LINE, BMI_LINE.replace("/ area", "/ h"), None),                 # 산식 결함 (전 케이스 영향)
    (RE, "[50000000, 6, 250000]", "[50000000, 7, 250000]", (1, 16, 40)),    # 매매 5천만 미만 요율 결함(한도액 미만인 정답 전부)
    (RE, "[600000000, 3, null]", "[600000000, 4, null]", (5, 23, 24, 38, 55, 56, 64)),       # 임대차 1억~6억 요율 결함(그 구간의 정답 전부)
])
def test_js_formula_defect_is_mismatch(slug, old, new, bad_case):
    js = _mutate(_site_js(slug), old, new)
    r = EP.evaluate_engine_parity(slug, js)
    assert r["status"] == EP.MISMATCH, r
    mism = [c for c in r["cases"] if c["status"] == EP.MISMATCH]
    assert mism and r["counts"]["undetermined"] == 0
    if bad_case is not None:
        assert list(dict.fromkeys(c["case_id"] for c in mism)) == [f"{slug}#{n}" for n in bad_case]   # 한 사례에서 여러 값이 틀릴 수 있다


# ── 4. UNDETERMINED — 절대 MATCH가 되지 않는다 ────────────────────────────────────────────────
@needs_node
@pytest.mark.parametrize("body,reason", [
    ("return null;", "RETURNED_NULL"),
    ("return {notices: []};", "FIELD_MISSING"),
    ('throw new Error("boom");', "JS_EXCEPTION"),
    ("return {bmi: NaN};", "NON_FINITE"),
    ("return {bmi: Infinity};", "NON_FINITE"),
    ("return {bmi: -Infinity};", "NON_FINITE"),
    ('return {bmi: "22.49"};', "NOT_A_NUMBER"),
    ("return {bmi: null};", "NULL_VALUE"),
    ("return {bmi: true};", "NOT_A_NUMBER"),
])
def test_bad_js_output_is_undetermined_never_match(body, reason):
    r = EP.evaluate_engine_parity(BMI, _fn(body))
    assert r["status"] == EP.UNDETERMINED, r
    assert r["reason"] == reason
    assert r["counts"]["match"] == 0 and r["counts"]["undetermined"] == BMI_FIELDS == 238


@needs_node
def test_mismatch_takes_priority_over_undetermined_and_match():
    body = ("if (inputs.height_cm === 170) { return {bmi: 99}; }"
            " if (inputs.height_cm === 160) { return null; }"
            " return {bmi: {180: 30.86, 150: 13.33, 200: 37.5}[inputs.height_cm]};")
    # 세 가지 판정이 모두 나오는 처음 5건만 쓴다.
    targets = {BMI: {**EP._PARITY_TARGETS[BMI], "expected_case_count": 5}}
    r = EP.evaluate_engine_parity(BMI, _fn(body), targets=targets, gt_cases=_contract_cases(BMI)[:5])
    assert r["status"] == EP.MISMATCH
    assert (r["counts"]["match"], r["counts"]["mismatch"], r["counts"]["undetermined"]) == (3, 1, 1)


@needs_node
def test_js_syntax_error_is_undetermined_node_nonzero_exit():
    r = EP.evaluate_engine_parity(BMI, "window.computeResult = function( {")
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "NODE_NONZERO_EXIT"


@needs_node
def test_missing_computeresult_is_undetermined():
    r = EP.evaluate_engine_parity(BMI, "var x = 1;")
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "JS_EXCEPTION"


@needs_node
def test_non_numeric_expected_is_undetermined():
    cases = _contract_cases(BMI)
    cases[0]["expected"]["bmi"] = "22.49"
    r = EP.evaluate_engine_parity(BMI, _site_js(BMI), gt_cases=cases)
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "EXPECTED_NOT_NUMERIC"
    assert r["counts"]["match"] == BMI_FIELDS - 1


# ── 5. GT·허용오차 문제 (Node 불필요) ──────────────────────────────────────────────────────────
def _no_node(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("GT가 판정 불가인데 Node가 실행되었다")
    monkeypatch.setattr(EP, "_run_node_cases", _boom)


def test_unregistered_slug_is_undetermined_and_does_not_run_node(monkeypatch):
    _no_node(monkeypatch)
    r = EP.evaluate_engine_parity("not-registered-slug", "window.computeResult=function(){};")
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "NO_GT_REGISTERED" and r["cases"] == []


def test_empty_gt_is_undetermined_not_match(monkeypatch):
    _no_node(monkeypatch)
    r = EP.evaluate_engine_parity(BMI, "x", gt_cases=[])
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "GT_EMPTY" and r["counts"]["match"] == 0


def test_gt_case_count_change_is_undetermined(monkeypatch):
    _no_node(monkeypatch)
    r = EP.evaluate_engine_parity(BMI, "x", gt_cases=_contract_cases(BMI)[:4])
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "GT_COUNT_CHANGED"


def test_malformed_gt_case_is_undetermined(monkeypatch):
    _no_node(monkeypatch)
    cases = _contract_cases(BMI)
    cases[2] = {"input": {"height_cm": 180}}
    r = EP.evaluate_engine_parity(BMI, "x", gt_cases=cases)
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "GT_MALFORMED"


@pytest.mark.parametrize("tol", [None, -0.1, float("nan"), float("inf"), "0", True])
def test_undefined_or_invalid_tolerance_is_undetermined(monkeypatch, tol):
    _no_node(monkeypatch)
    targets = {BMI: {**EP._PARITY_TARGETS[BMI], "tolerance": tol}}
    r = EP.evaluate_engine_parity(BMI, "x", targets=targets, gt_cases=_contract_cases(BMI))
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "TOLERANCE_UNDEFINED"


def test_contract_that_defines_tolerance_is_not_judged(monkeypatch, tmp_path):
    _no_node(monkeypatch)
    data = yaml.safe_load((EP.CONTRACT_DIR / f"{BMI}.yaml").read_text(encoding="utf-8"))
    data["rounding"] = "half_up"
    (tmp_path / f"{BMI}.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    r = EP.evaluate_engine_parity(BMI, "x", contract_dir=tmp_path)
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "TOLERANCE_DEFINED_IN_CONTRACT"


def test_missing_or_empty_contract_is_undetermined(monkeypatch, tmp_path):
    _no_node(monkeypatch)
    r = EP.evaluate_engine_parity(BMI, "x", contract_dir=tmp_path)
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "GT_UNAVAILABLE"
    (tmp_path / f"{BMI}.yaml").write_text("slug: bmi-calculator\ntest_cases: []\n", encoding="utf-8")
    r = EP.evaluate_engine_parity(BMI, "x", contract_dir=tmp_path)
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "GT_EMPTY"


@pytest.mark.parametrize("js", ["", "   \n", None])
def test_empty_js_is_undetermined(monkeypatch, js):
    _no_node(monkeypatch)
    r = EP.evaluate_engine_parity(BMI, js)
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "JS_MISSING"


# ── 6. Node 실행 환경 문제 (Node 불필요: 대역) ──────────────────────────────────────────────────
def test_node_missing_is_undetermined(monkeypatch):
    monkeypatch.setattr(EP.shutil, "which", lambda name: None)
    r = EP.evaluate_engine_parity(BMI, "window.computeResult=function(){};")
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "NODE_UNAVAILABLE"


@pytest.mark.parametrize("fake,reason", [
    ("timeout", "NODE_TIMEOUT"),
    (subprocess.CompletedProcess([], 0, stdout="", stderr=""), "RESULT_MARKER_MISSING"),
    (subprocess.CompletedProcess([], 0, stdout="__CQ07_BEGIN__{not json__CQ07_END__", stderr=""), "RESULT_PARSE_ERROR"),
    (subprocess.CompletedProcess([], 0, stdout="__CQ07_BEGIN__[]__CQ07_END__", stderr=""), "RESULT_COUNT_MISMATCH"),
    (subprocess.CompletedProcess([], 3, stdout="", stderr="boom"), "NODE_NONZERO_EXIT"),
])
def test_node_result_problems_are_undetermined(monkeypatch, fake, reason):
    monkeypatch.setattr(EP.shutil, "which", lambda name: "node")

    def _run(*a, **k):
        if fake == "timeout":
            raise subprocess.TimeoutExpired(cmd="node", timeout=1)
        return fake
    monkeypatch.setattr(EP.subprocess, "run", _run)
    r = EP.evaluate_engine_parity(BMI, "window.computeResult=function(){};")
    assert r["status"] == EP.UNDETERMINED and r["reason"] == reason and r["counts"]["match"] == 0


def test_advisory_entry_point_never_raises(monkeypatch):
    def _boom(*a, **k):
        raise RuntimeError("내부 오류")
    monkeypatch.setattr(EP, "evaluate_engine_parity", _boom)
    r = EP.run_engine_parity_advisory(BMI, "x")
    assert r["status"] == EP.UNDETERMINED and r["reason"] == "PARITY_INTERNAL_ERROR" and r["blocking"] is False


def test_module_does_not_use_factory_aggregator():
    src = inspect.getsource(EP)
    assert "modules.factory" not in src and "overall_status" not in src and "ParityReport" not in src


# ── 7. 통합: Advisory는 Build 판정·스냅샷 쓰기를 바꾸지 않는다 ───────────────────────────────────
def _step(n, passed=True):
    return {"step": n, "label": f"step{n}", "passed": passed, "skipped": False, "detail": "d"}


def _run_build(monkeypatch, root, slug, js, *, advisory=None, formula_ok=True, html_ok=True, qa_ok=True,
               generate_raises=False):
    cfg = {"_root": str(root)}
    calc = {"slug": slug, "id": "calc_cq07"}
    files = {"index.html": "<html>ok</html>", "style.css": "body{}", "script.js": js,
             "_formula_valid": formula_ok, "_formula_msg": "OK"}
    steps = [_step(n, True) for n in range(1, 11)]
    if not qa_ok:
        steps[2] = _step(3, False)
    monkeypatch.setattr(svc, "_get_calc_or_raise", lambda s: (calc, {}, cfg))

    def _gen(c, g):
        if generate_raises:
            raise RuntimeError("생성 실패")
        return dict(files)
    monkeypatch.setattr(AG, "generate_calculator", _gen)
    monkeypatch.setattr(RC, "validate_html_js_completeness",
                        lambda html: (html_ok, "ok" if html_ok else "HTML 불완전", []))
    monkeypatch.setattr(RC, "pre_build_qa", lambda c, g, prev_files=None, files=None: copy.deepcopy(steps))
    if advisory is not None:
        monkeypatch.setattr(EP, "run_engine_parity_advisory", advisory)
    result = svc.build_calculator(slug)
    site = Path(root) / "data" / "workspace" / "_site" / slug
    written = {p.name: p.read_text(encoding="utf-8") for p in site.iterdir()} if site.exists() else {}
    return result, written


def _raising(*a, **k):
    raise RuntimeError("advisory 내부 오류")


_DECISION_KEYS = ("ok", "qa_ok", "stage", "message", "formula_valid", "formula_message", "html_completeness",
                  "qa_steps", "non_blocking_skips")


@needs_node
@pytest.mark.parametrize("variant", ["match", "unregistered", "formula_blocked", "html_blocked",
                                      "qa_blocked"])
def test_advisory_never_changes_build_decision_or_snapshot(monkeypatch, tmp_path, variant):
    good = _site_js(BMI)
    js, slug, kw = good, BMI, {}
    if variant == "mismatch":
        js = _mutate(good, BMI_LINE, BMI_ONE_DIGIT)
    elif variant == "unregistered":
        slug = "not-registered-slug"
    elif variant == "formula_blocked":
        kw = {"formula_ok": False}
    elif variant == "html_blocked":
        kw = {"html_ok": False}
    elif variant == "qa_blocked":
        kw = {"qa_ok": False}

    with_adv, files_a = _run_build(monkeypatch, tmp_path / "a", slug, js, **kw)
    without, files_b = _run_build(monkeypatch, tmp_path / "b", slug, js, advisory=_raising, **kw)

    for key in _DECISION_KEYS:
        assert with_adv[key] == without[key], key
    assert files_a == files_b                                  # 스냅샷 쓰기 여부와 내용 동일
    expected_ok = variant in ("match", "unregistered")
    assert with_adv["ok"] is expected_ok
    assert (files_a != {}) is expected_ok
    # advisory 자체의 결과
    ep = with_adv["engine_parity"]
    assert ep["blocking"] is (variant not in ("match", "unregistered", "formula_blocked", "html_blocked", "qa_blocked"))
    assert ep["status"] == {"match": "MATCH", "unregistered": "UNDETERMINED",
                            "formula_blocked": "MATCH", "html_blocked": "MATCH", "qa_blocked": "MATCH"}[variant]
    if variant == "unregistered":
        assert ep["reason"] == "NO_GT_REGISTERED"
    # advisory 내부 예외는 UNDETERMINED로 격리되고 Build 결과(위 비교)에는 영향이 없다
    assert without["engine_parity"]["status"] == "UNDETERMINED"
    assert without["engine_parity"]["reason"] == "PARITY_INTERNAL_ERROR"


@needs_node
def test_mismatch_enforced_blocks_build_and_script_is_not_written(monkeypatch, tmp_path):
    js = _mutate(_site_js(BMI), BMI_LINE, BMI_ONE_DIGIT)
    r, files = _run_build(monkeypatch, tmp_path, BMI, js)
    assert r["engine_parity"]["status"] == "MISMATCH"
    assert r["engine_parity"]["blocking"] is True
    assert r["ok"] is False and r["qa_ok"] is True and r["snapshot_dir"] is None
    assert files == {}


def test_match_advisory_does_not_unblock_a_blocked_build(monkeypatch, tmp_path):
    fake = {"mode": "ADVISORY", "blocking": False, "status": "MATCH", "reason": None}
    r, files = _run_build(monkeypatch, tmp_path, BMI, "var x;", advisory=lambda s, j: fake, formula_ok=False)
    assert r["engine_parity"] is fake and r["ok"] is False and files == {} and r["snapshot_dir"] is None


def test_advisory_exception_does_not_change_build(monkeypatch, tmp_path):
    ok_r, ok_files = _run_build(monkeypatch, tmp_path / "ok", BMI, "var x;", advisory=lambda s, j: {"status": "MATCH"})
    err_r, err_files = _run_build(monkeypatch, tmp_path / "err", BMI, "var x;", advisory=_raising)
    assert err_r["ok"] is True and err_r["qa_ok"] is True and err_files == ok_files
    assert err_r["engine_parity"]["status"] == "UNDETERMINED"
    assert err_r["engine_parity"]["reason"] == "PARITY_INTERNAL_ERROR"
    assert err_r["engine_parity"]["blocking"] is False


def test_import_failure_does_not_change_build(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "modules.engine_parity", None)       # import 실패를 흉내낸다
    r, files = _run_build(monkeypatch, tmp_path, BMI, "var x;")
    assert r["ok"] is True and r["qa_ok"] is True and "script.js" in files
    assert r["engine_parity"]["status"] == "UNDETERMINED"
    assert r["engine_parity"]["reason"] == "PARITY_INTERNAL_ERROR" and r["engine_parity"]["blocking"] is False


def test_generation_failure_keeps_engine_parity_none(monkeypatch, tmp_path):
    r, files = _run_build(monkeypatch, tmp_path, BMI, "var x;", generate_raises=True)
    assert r["ok"] is False and r["stage"] == "generate" and r["engine_parity"] is None and files == {}


def test_freeze_blocks_snapshot_write_identically_with_and_without_advisory(monkeypatch, tmp_path):
    marker = tmp_path / "FREEZE_MARKER"
    marker.write_text("frozen", encoding="utf-8")
    monkeypatch.setenv("CALCMATE_DEPLOY_FREEZE_MARKER", str(marker))
    monkeypatch.setattr(SS, "PRODUCTION_SITE_DIR", (tmp_path / "root" / "data" / "workspace" / "_site").resolve())
    for name, adv in (("with", lambda s, j: {"status": "MATCH", "blocking": False}), ("without", _raising)):
        with pytest.raises(SS.SiteWriteFrozenError):
            _run_build(monkeypatch, tmp_path / "root", BMI, "var x;", advisory=adv)
        assert not (tmp_path / "root" / "data" / "workspace" / "_site" / BMI).exists()


# ── AP-3.5: 패리티 대상 발견은 읽기 전용 ─────────────────────────────
def test_discovery_does_not_register_unknown_slug(monkeypatch, tmp_path):
    """Registry에 없는 slug를 발견해도 Registry에 등록하지 않는다."""
    from modules import engine_parity, registry_loader

    calls = []
    monkeypatch.setattr(registry_loader, "add_auto_entry", lambda *a, **k: calls.append(a))
    (tmp_path / "unknown.yaml").write_text(
        "slug: unknown-slug-for-test\ntolerance: 0.0\ngt_independence: VERIFIED\n"
        "test_cases:\n- input: {a: 1}\n  expected: {b: 1}\n", encoding="utf-8")
    assert list(engine_parity.discover_parity_targets(tmp_path)) == ["unknown-slug-for-test"]
    assert calls == []


def test_import_with_empty_v3_registry_keeps_registry_auto_byte_identical(tmp_path):
    """v3 Registry가 비어 보여도 import가 registry_auto.yaml을 덮어쓰지 않는다(복사본으로 검사).

    회귀: 모든 slug를 미등록으로 보고 기존 항목을 slug·name만 남은 항목으로 바꿨다.
    """
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    original = (root / "docs" / "registry_auto.yaml").read_bytes()
    copy = tmp_path / "registry_auto.yaml"
    copy.write_bytes(original)
    empty_v3 = tmp_path / "registry"
    empty_v3.mkdir()
    code = ("import sys; from pathlib import Path; from modules import registry_loader as r; "
            "r._AUTO_PATH = Path(sys.argv[1]); r._REG_DIR = Path(sys.argv[2]); import modules.engine_parity")
    subprocess.run([sys.executable, "-c", code, str(copy), str(empty_v3)], cwd=root, check=True, timeout=60)
    assert copy.read_bytes() == original
