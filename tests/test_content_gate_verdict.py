# -*- coding: utf-8 -*-
"""tests/test_content_gate_verdict.py — CQ24-D3 W2 판정 순수 함수 테스트(I/O 없음)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.content_gate import fingerprint as fp
from modules.content_gate import verdict as v

H1, H2 = "a" * 64, "b" * 64
SLUG = "loan-repayment-calculator"


# ── SHA-256 형식 (사용자 결정 C) ──

@pytest.mark.parametrize("value, ok", [
    ("a" * 64, True), ("A" * 64, False), ("a" * 63, False), ("a" * 65, False), ("g" * 64, False), (None, False), (123, False),
    # IC-1: 개행·공백이 붙은 값은 유효한 SHA-256이 아니다(`$`가 후행 LF를 허용하던 결함). 후행 LF만 수정 전 True였다.
    ("a" * 64 + "\n", False),
    ("\n" + "a" * 64, False), ("a" * 64 + "\r\n", False), ("a" * 64 + "\r", False),
    ("a" * 64 + " ", False), (" " + "a" * 64, False), ("a" * 64 + "\n\n", False),
    ("a" * 32 + "\n" + "a" * 32, False), ("", False),
])
def test_is_sha256(value, ok):
    assert fp.is_sha256(value) is ok


def test_validate_sha256_required_and_optional():
    fp.validate_sha256("content_hash", H1)
    with pytest.raises(ValueError, match="필수"):
        fp.validate_sha256("content_hash", None)
    fp.validate_sha256("examples_hash", None, optional=True)
    with pytest.raises(ValueError, match="16진수"):
        fp.validate_sha256("examples_hash", "A" * 64, optional=True)
    with pytest.raises(ValueError, match="16진수"):          # IC-1: 후행 LF 거부
        fp.validate_sha256("content_hash", H1 + "\n")


def test_validate_fingerprint_hashes():
    good = fp.build_input_fingerprint(
        target_slug=SLUG, calc_id="c", content_hash=H1, ssot_status="NOT_REGISTERED", ssot_version=None,
        ssot_items_hash=None, examples_hash=None, engine_basis="generated", engine_hash=H2,
        gate_version="g@1", policy_fingerprint=H1)
    fp.validate_fingerprint_hashes(good)
    with pytest.raises(ValueError):
        fp.validate_fingerprint_hashes({**good, "content_hash": "x"})
    with pytest.raises(ValueError):
        fp.validate_fingerprint_hashes({**good, "engine_hash": "X" * 64})
    with pytest.raises(ValueError):                           # IC-1: 후행 LF 거부
        fp.validate_fingerprint_hashes({**good, "content_hash": H1 + "\n"})


# ── SSOT 상태 ──

def test_determine_ssot_status():
    master = {"a": {"content_ssot": {"items": [{"item": "x"}]}}, "b": {"content_ssot": {"items": []}},
              "c": {"other": 1}, "d": {"content_ssot": "bad"}}
    assert v.determine_ssot_status(master, "a")[0] == "REGISTERED_WITH_ITEMS"
    assert v.determine_ssot_status(master, "b") == ("REGISTERED_EMPTY", [])
    assert v.determine_ssot_status(master, "c")[0] == "NOT_REGISTERED"
    assert v.determine_ssot_status(master, "zzz")[0] == "NOT_REGISTERED"
    assert v.determine_ssot_status(master, "d")[0] == "LOAD_ERROR"
    assert v.determine_ssot_status(None, "a", load_error=True)[0] == "LOAD_ERROR"
    assert v.determine_ssot_status(["not", "dict"], "a")[0] == "LOAD_ERROR"


# ── G-LEGAL-CURRENT ──

def _checker_ok(body, slug):
    return []


def _checker_fail_on(word):
    def _c(body, slug):
        return [{"gate": "G-LEGAL-CURRENT", "detail": word}] if word in body else []
    return _c


def _checker_raise(body, slug):
    raise RuntimeError("boom")


POLICY = {"policy_ref": "skip-legal@1", "gate_id": v.G_LEGAL, "scope": [SLUG], "reason": "법정수치 없음",
          "approved_by": "user", "approved_at": "2026-10-26T00:00:00Z", "valid_until": "2026-12-31T00:00:00Z",
          "counts_as_satisfied": True}


@pytest.mark.parametrize("status, expected, reason", [
    ("NOT_REGISTERED", v.NOT_CHECKED, "SSOT_NOT_REGISTERED"),
    ("LOAD_ERROR", v.ERROR, "SSOT_LOAD_ERROR"),
    ("REGISTERED_EMPTY", v.NOT_CHECKED, "SSOT_EMPTY_NO_POLICY"),
])
def test_g_legal_non_registered_states_never_pass(status, expected, reason):
    g = v.evaluate_g_legal(ssot_status=status, slug=SLUG, article_html="x", faq=[], scope="new",
                           legal_checker=_checker_ok)
    assert g["status"] == expected and g["reason_code"] == reason


def test_g_legal_registered_empty_with_valid_policy_skipped():
    g = v.evaluate_g_legal(ssot_status="REGISTERED_EMPTY", slug=SLUG, article_html="x", faq=[], scope="new",
                           legal_checker=_checker_ok, skip_policy=POLICY, now_iso="2026-10-26T12:00:00Z")
    assert g["status"] == v.SKIPPED and g["policy_ref"] == "skip-legal@1"


@pytest.mark.parametrize("policy, now", [
    ({**POLICY, "valid_until": "2026-01-01T00:00:00Z"}, "2026-10-26T12:00:00Z"),   # 만료
    ({**POLICY, "revoked": True}, "2026-10-26T12:00:00Z"),                          # 철회
    ({**POLICY, "scope": ["other"]}, "2026-10-26T12:00:00Z"),                       # 대상 아님
    ({**POLICY, "gate_id": "G-CALC"}, "2026-10-26T12:00:00Z"),                      # 다른 게이트
    ({**POLICY, "approved_by": ""}, "2026-10-26T12:00:00Z"),                         # 승인자 없음
    (POLICY, None),                                                                  # 시각 없음
    ({k: x for k, x in POLICY.items() if k != "valid_until"}, "2026-10-26T12:00:00Z"),  # 기한·재검토 조건 없음
    ({"empty_reason": "법정수치 없음"}, "2026-10-26T12:00:00Z"),                       # empty_reason만
])
def test_g_legal_invalid_policy_not_skipped(policy, now):
    g = v.evaluate_g_legal(ssot_status="REGISTERED_EMPTY", slug=SLUG, article_html="x", faq=[], scope="new",
                           legal_checker=_checker_ok, skip_policy=policy, now_iso=now)
    assert g["status"] == v.NOT_CHECKED


def test_g_legal_review_condition_policy_valid_without_dates():
    p = {k: x for k, x in POLICY.items() if k != "valid_until"}
    p["review_condition"] = "법령 개정 시"
    g = v.evaluate_g_legal(ssot_status="REGISTERED_EMPTY", slug=SLUG, article_html="x", faq=[], scope="new",
                           legal_checker=_checker_ok, skip_policy=p)
    assert g["status"] == v.SKIPPED


def test_g_legal_scope_new_checks_faq_legacy_does_not():
    faq = [{"question": "q", "answer": "금지값"}]
    new = v.evaluate_g_legal(ssot_status="REGISTERED_WITH_ITEMS", slug=SLUG, article_html="본문", faq=faq,
                             scope="new", legal_checker=_checker_fail_on("금지값"))
    legacy = v.evaluate_g_legal(ssot_status="REGISTERED_WITH_ITEMS", slug=SLUG, article_html="본문", faq=faq,
                                scope="legacy", legal_checker=_checker_fail_on("금지값"))
    assert new["status"] == v.FAIL and new["details"][0]["where"] == "faq"
    assert legacy["status"] == v.PASS


def test_g_legal_checker_exception_is_error_not_pass():
    g = v.evaluate_g_legal(ssot_status="REGISTERED_WITH_ITEMS", slug=SLUG, article_html="x", faq=[], scope="new",
                           legal_checker=_checker_raise)
    assert g["status"] == v.ERROR and g["reason_code"] == "CHECKER_EXCEPTION"


def test_g_legal_invalid_scope_error():
    g = v.evaluate_g_legal(ssot_status="REGISTERED_WITH_ITEMS", slug=SLUG, article_html="x", faq=[], scope="all",
                           legal_checker=_checker_ok)
    assert g["status"] == v.ERROR


# ── G-CALC ──

EX = [{"id": "e1", "inputs": {"principal": 1}, "result": {"m": 1}}]


def test_g_calc_missing_empty_malformed():
    assert v.evaluate_g_calc(examples=None)["status"] == v.NOT_CHECKED
    assert v.evaluate_g_calc(examples=[])["reason_code"] == "EXAMPLES_EMPTY"
    assert v.evaluate_g_calc(examples={"x": 1})["status"] == v.ERROR
    assert v.evaluate_g_calc(examples=[{"inputs": {}}])["status"] == v.ERROR


def test_g_calc_never_pass_before_tolerance_decision():
    g = v.evaluate_g_calc(examples=EX, engine_checks={"e1": {"status": "ok"}}, body_blocks={"e1": True},
                          evidence_ref="ev.json", evidence_sha256=H1)
    assert g["status"] == v.NOT_CHECKED and g["reason_code"] == "TOLERANCE_UNDECIDED"
    g2 = v.evaluate_g_calc(examples=EX, engine_checks={"e1": {"status": "ok"}}, body_blocks={"e1": True},
                           evidence_ref="ev.json", evidence_sha256=H1, tolerance_policy_ref="CQ-12@1")
    assert g2["status"] == v.NOT_CHECKED


@pytest.mark.parametrize("engine, body, reason", [
    ({"e1": {"status": "input_contract_violation"}}, {"e1": True}, "INPUT_CONTRACT_VIOLATION"),
    ({"e1": {"status": "error"}}, {"e1": True}, "ENGINE_ERROR"),
    ({"e1": {"status": "ok"}}, {"e1": False}, "BODY_BLOCK_MISSING"),
])
def test_g_calc_definite_failures(engine, body, reason):
    g = v.evaluate_g_calc(examples=EX, engine_checks=engine, body_blocks=body)
    assert g["status"] == v.FAIL and any(d["reason"] == reason for d in g["details"])


def test_g_calc_required_false_needs_reason():
    assert v.evaluate_g_calc(examples=[{**EX[0], "required": False}])["status"] == v.ERROR
    g = v.evaluate_g_calc(examples=[{**EX[0], "required": False, "required_reason": "참고용"}])
    assert g["status"] == v.NOT_CHECKED and g["reason_code"] == "NO_REQUIRED_EXAMPLES"


def test_g_calc_evidence_status():
    assert v.evaluate_g_calc(examples=EX)["evidence_status"] == "MISSING"
    assert v.evaluate_g_calc(examples=EX, evidence_ref="r", evidence_sha256="bad")["evidence_status"] == "MISSING"
    assert v.evaluate_g_calc(examples=EX, evidence_ref="r", evidence_sha256=H1)["evidence_status"] == "PRESENT"
    # IC-1: 후행 LF가 붙은 해시는 증거로 인정하지 않는다
    assert v.evaluate_g_calc(examples=EX, evidence_ref="r", evidence_sha256=H1 + "\n")["evidence_status"] == "MISSING"


# ── 엔진 기준 (DC-D) ──

def test_engine_basis():
    assert v.evaluate_engine_basis(basis="generated", engine_hash=H1)["status"] == v.PASS
    assert v.evaluate_engine_basis(basis="generated", engine_hash=None)["status"] == v.ERROR
    assert v.evaluate_engine_basis(basis="built", engine_hash=None, reason="NO_ENGINE_BLOCK")["status"] == v.NOT_CHECKED
    assert v.evaluate_engine_basis(basis="built", engine_hash="X" * 64)["status"] == v.ERROR
    assert v.evaluate_engine_basis(basis="live", engine_hash=H1)["status"] == v.ERROR
    g = v.evaluate_engine_basis(basis="generated", engine_hash=H1 + "\n")      # IC-1: 후행 LF는 형식 오류
    assert g["status"] == v.ERROR and g["reason_code"] == "HASH_FORMAT"
    assert v.engine_basis_allowed("READY", "generated") and not v.engine_basis_allowed("READY", "built")
    assert v.engine_basis_allowed("BUILD", "built") and not v.engine_basis_allowed("BUILD", "generated")
    assert not v.engine_basis_allowed("READY", "deployed") and not v.engine_basis_allowed("BUILD", "deployed")


def test_engine_basis_deployed_returns_diagnostic_only():
    """deployed basis is diagnostic-only: valid hash passes format checks but returns NOT_CHECKED/DIAGNOSTIC_ONLY."""
    g = v.evaluate_engine_basis(basis="deployed", engine_hash=H1)
    assert g["status"] == v.NOT_CHECKED
    assert g["reason_code"] == "DIAGNOSTIC_ONLY"
    assert g.get("basis") == "deployed"
    # deployed is never an allowed stage basis
    assert not v.engine_basis_allowed("READY", "deployed")
    assert not v.engine_basis_allowed("BUILD", "deployed")
    # hash validation still runs: missing/invalid/format errors are still errors
    assert v.evaluate_engine_basis(basis="deployed", engine_hash=None)["status"] == v.ERROR
    assert v.evaluate_engine_basis(basis="deployed", engine_hash="X" * 64)["status"] == v.ERROR
    assert v.evaluate_engine_basis(basis="deployed", engine_hash=H1 + "\n")["reason_code"] == "HASH_FORMAT"


# ── STALE · 사람 승인 ──

def test_effective_status_stale():
    assert v.effective_status(v.PASS, H1, H1) == v.PASS
    assert v.effective_status(v.PASS, H1, H2) == v.STALE
    assert v.effective_status(v.PASS, "bad", "bad") == v.STALE
    assert v.effective_status(v.PASS, H1 + "\n", H1 + "\n") == v.STALE      # IC-1: 같은 값이어도 형식 오류면 STALE


REVIEW = {"decision": "APPROVE", "reviewer": "u", "reviewed_at": "2026-10-26T00:00:00Z",
          "bound_input_fp_hash": H1, "bound_review_items_hash": H2}


@pytest.mark.parametrize("review, fp_now, items_now, ev, ok", [
    (REVIEW, H1, H2, True, True),
    (REVIEW, H2, H2, True, False),                     # 입력 지문 불일치
    (REVIEW, H1, H1, True, False),                     # 검토 항목 지문 불일치
    (REVIEW, H1, H2, False, False),                    # 증거 없음
    ({**REVIEW, "decision": "REJECT"}, H1, H2, True, False),
    ({**REVIEW, "reviewer": ""}, H1, H2, True, False),
    # IC-1: 결속 해시와 현재 해시가 같아도 후행 LF가 붙은 값은 유효한 승인이 아니다
    ({**REVIEW, "bound_input_fp_hash": H1 + "\n"}, H1 + "\n", H2, True, False),
    ({**REVIEW, "bound_review_items_hash": H2 + "\n"}, H1, H2 + "\n", True, False),
])
def test_review_valid(review, fp_now, items_now, ev, ok):
    assert v.review_valid(review, current_fp_hash=fp_now, current_review_items_hash=items_now,
                          evidence_present=ev) is ok


# ── 최종 판정 ──

def _g(gid, status, **kw):
    return {"gate_id": gid, "status": status, **kw}


CLEAN = {"status": "CLEAN", "unverified": [], "legal_claims": []}
UNVER = {"status": "HAS_UNVERIFIED", "unverified": [{"raw": "1"}], "legal_claims": []}
REQ = [v.G_LEGAL, v.G_CALC]


def _calc_ok():
    return _g(v.G_CALC, v.PASS, evidence_status="PRESENT")


def test_final_rejected_beats_everything():
    r = v.final_verdict(gates=[_g(v.G_LEGAL, v.FAIL), _g(v.G_CALC, v.NOT_CHECKED)], required_gate_ids=REQ, numscan=UNVER)
    assert r["verdict"] == v.REJECTED


@pytest.mark.parametrize("legal_status", [v.NOT_CHECKED, v.STALE, v.SKIPPED])
def test_final_incomplete_for_non_pass(legal_status):
    r = v.final_verdict(gates=[_g(v.G_LEGAL, legal_status), _calc_ok()], required_gate_ids=REQ, numscan=CLEAN)
    assert r["verdict"] == v.INCOMPLETE


def test_final_skipped_with_policy_counts():
    gl = _g(v.G_LEGAL, v.SKIPPED, policy_ref="p", counts_as_satisfied=True)
    r = v.final_verdict(gates=[gl, _calc_ok()], required_gate_ids=REQ, numscan=CLEAN)
    assert r["verdict"] == v.ACCEPTED


def test_final_missing_gate_and_evidence_incomplete():
    assert v.final_verdict(gates=[_calc_ok()], required_gate_ids=REQ, numscan=CLEAN)["verdict"] == v.INCOMPLETE
    r = v.final_verdict(gates=[_g(v.G_LEGAL, v.PASS), _g(v.G_CALC, v.PASS, evidence_status="MISSING")],
                        required_gate_ids=REQ, numscan=CLEAN)
    assert r["verdict"] == v.INCOMPLETE and "G-CALC:EVIDENCE_MISSING" in r["reasons"]


def test_final_numscan_error_or_missing():
    gates = [_g(v.G_LEGAL, v.PASS), _calc_ok()]
    assert v.final_verdict(gates=gates, required_gate_ids=REQ, numscan={"status": "ERROR"})["verdict"] == v.REJECTED
    assert v.final_verdict(gates=gates, required_gate_ids=REQ, numscan=None)["verdict"] == v.INCOMPLETE


def test_final_pending_review_until_valid_approval():
    gates = [_g(v.G_LEGAL, v.PASS), _calc_ok()]
    r = v.final_verdict(gates=gates, required_gate_ids=REQ, numscan=UNVER)
    assert r["verdict"] == v.PENDING_REVIEW and r["review_required"]
    r2 = v.final_verdict(gates=gates, required_gate_ids=REQ, numscan=UNVER, review=REVIEW,
                         current_fp_hash=H1, current_review_items_hash=H2, review_evidence_present=True)
    assert r2["verdict"] == v.ACCEPTED
    r3 = v.final_verdict(gates=gates, required_gate_ids=REQ, numscan=UNVER, review=REVIEW,
                         current_fp_hash=H2, current_review_items_hash=H2, review_evidence_present=True)
    assert r3["verdict"] == v.PENDING_REVIEW


def test_final_legal_claims_require_review():
    gates = [_g(v.G_LEGAL, v.PASS), _calc_ok()]
    ns_claims = {"status": "CLEAN", "unverified": [], "legal_claims": [{"raw": "제1조"}]}
    assert v.final_verdict(gates=gates, required_gate_ids=REQ, numscan=ns_claims)["verdict"] == v.PENDING_REVIEW


def test_final_accepted_only_when_all_pass_and_clean():
    gates = [_g(v.G_LEGAL, v.PASS), _calc_ok()]
    assert v.final_verdict(gates=gates, required_gate_ids=REQ, numscan=CLEAN)["verdict"] == v.ACCEPTED


def test_g_calc_output_cannot_lead_to_accepted_now():
    """D4-a 미결: 현재 G-CALC 판정 함수의 결과로는 ACCEPTED가 나올 수 없다."""
    g_calc = v.evaluate_g_calc(examples=EX, engine_checks={"e1": {"status": "ok"}}, body_blocks={"e1": True},
                               evidence_ref="r", evidence_sha256=H1)
    r = v.final_verdict(gates=[_g(v.G_LEGAL, v.PASS), g_calc], required_gate_ids=REQ, numscan=CLEAN)
    assert r["verdict"] == v.INCOMPLETE


def test_verdict_module_has_no_io_imports():
    src = (ROOT / "modules" / "content_gate" / "verdict.py").read_text(encoding="utf-8")
    imports = [ln.strip() for ln in src.splitlines() if ln.strip().startswith(("import ", "from "))]
    for ln in imports:
        assert ln.startswith(("from .fingerprint", "import html")), ln
    for bad in ("open(", "datetime.now", "time.time"):
        assert bad not in src, bad
