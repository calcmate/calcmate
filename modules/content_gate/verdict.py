# -*- coding: utf-8 -*-
"""modules/content_gate/verdict.py — CQ24-D3 W2: 게이트 판정·최종 판정 순수 함수.

계약: docs/calculator_factory/CQ24-D3_판정_지문_계약.md, 사용자 결정 D1–D10, FP-D1~D4, DC-A~DC-F.

이 모듈은 파일·DB·네트워크·시계에 접근하지 않는다. 필요한 값(SSOT master dict, 기존 법정수치 검사
함수, 현재 시각, 판정 기록 등)은 모두 호출자가 넘긴다. 판정 저장·증거 무결성 검사는 W5 범위다.

게이트 상태: PASS / FAIL / ERROR / NOT_CHECKED / SKIPPED (+ 조회 시 STALE)
최종 판정:   ACCEPTED / REJECTED / PENDING_REVIEW / INCOMPLETE
PASS가 아닌 상태는 어떤 경로로도 PASS·ACCEPTED로 바뀌지 않는다.
"""
from .fingerprint import is_sha256, policy_fingerprint

# 판정 로직 버전(D-05). 게이트 상태·최종 판정이 달라질 수 있는 로직 변경 시 올린다 → 정책 지문 변경 → STALE.
GATE_VERSION = "content-gate@3"   # @3: IC-1 — is_sha256 후행 개행 거부(fullmatch). @2: 패키지 B — G-NUMSCAN 근거를 SSOT 단위별 값으로 한정(예시 숫자 제외)

# ── 증거 무결성 결과 코드 (W5 이후 범위) ──────────────────────────────
# 파일 내용 대조 결과. G-CALC evidence_status(PRESENT/MISSING)와 정합: 증거가 없거나
# 형식이 잘못되면 MISSING, 형식은 맞지만 내용 해시가 다르면 INTEGRITY_FAILED.
EVIDENCE_OK = "OK"
EVIDENCE_PRESENT = "PRESENT"
EVIDENCE_VALID = "VALID"
EVIDENCE_PASS = "PASS"
EVIDENCE_INTEGRITY_FAILED = "EVIDENCE_INTEGRITY_FAILED"
EVIDENCE_MISSING = "EVIDENCE_MISSING"
EVIDENCE_STATUSES = (EVIDENCE_OK, EVIDENCE_PRESENT, EVIDENCE_VALID, EVIDENCE_PASS,
                     EVIDENCE_INTEGRITY_FAILED, EVIDENCE_MISSING)


def current_policy_fingerprint(*, numscan_version: str, tolerance_policy_ref: str | None,
                               skip_policy_refs, required_gates_set) -> str:
    """현재 GATE_VERSION으로 정책 지문을 만든다. numscan_version은 호출자가 numscan.NUMSCAN_VERSION을
    넘긴다(이 모듈은 fingerprint 외 import 없음). 검증·직렬화는 fingerprint.policy_fingerprint와 같다."""
    return policy_fingerprint(gate_version=GATE_VERSION, numscan_version=numscan_version,
                              tolerance_policy_ref=tolerance_policy_ref,
                              skip_policy_refs=skip_policy_refs, required_gates_set=required_gates_set)

PASS, FAIL, ERROR, NOT_CHECKED, SKIPPED, STALE = "PASS", "FAIL", "ERROR", "NOT_CHECKED", "SKIPPED", "STALE"
GATE_STATUSES = (PASS, FAIL, ERROR, NOT_CHECKED, SKIPPED)
ACCEPTED, REJECTED, PENDING_REVIEW, INCOMPLETE = "ACCEPTED", "REJECTED", "PENDING_REVIEW", "INCOMPLETE"

G_LEGAL, G_CALC, G_NUMSCAN = "G-LEGAL-CURRENT", "G-CALC", "G-NUMSCAN"
SCOPES = ("new", "legacy")


def _gate(gate_id: str, status: str, reason_code: str = "", details=None, **extra) -> dict:
    assert status in GATE_STATUSES
    return {"gate_id": gate_id, "status": status, "reason_code": reason_code, "details": details or [], **extra}


# ── SSOT 상태 ───────────────────────────────────────────────────────────


def determine_ssot_status(master, slug: str, *, load_error: bool = False) -> tuple[str, list]:
    """(ssot_status, items). master는 호출자가 읽은 legal_basis.master dict(또는 None).
    slug 없음·content_ssot 없음 → NOT_REGISTERED, items 비어 있음 → REGISTERED_EMPTY,
    로드 실패·형식 오류 → LOAD_ERROR. 해시로 등록 여부를 추론하지 않는다."""
    if load_error or (master is not None and not isinstance(master, dict)):
        return "LOAD_ERROR", []
    entry = (master or {}).get(slug)
    if not isinstance(entry, dict):
        return "NOT_REGISTERED", []
    cs = entry.get("content_ssot")
    if cs is None:
        return "NOT_REGISTERED", []
    if not isinstance(cs, dict) or not isinstance(cs.get("items", []), list):
        return "LOAD_ERROR", []
    items = cs.get("items", [])
    return ("REGISTERED_WITH_ITEMS" if items else "REGISTERED_EMPTY"), items


_SKIP_POLICY_FIELDS = ("policy_ref", "gate_id", "scope", "reason", "approved_by", "approved_at")


def skip_policy_valid(policy, *, gate_id: str, slug: str, now_iso: str | None) -> bool:
    """D2 SKIPPED 정책 유효성: 필수 필드, 게이트·대상 일치, 철회 아님, 유효기간(있으면 now_iso 필수) 또는 재검토 조건."""
    if not isinstance(policy, dict) or any(not policy.get(f) for f in _SKIP_POLICY_FIELDS):
        return False
    if policy["gate_id"] != gate_id or slug not in (policy.get("scope") or []):
        return False
    if policy.get("revoked"):
        return False
    valid_until = policy.get("valid_until")
    if valid_until:
        return bool(now_iso) and str(now_iso) <= str(valid_until)
    return bool(policy.get("review_condition"))


def _faq_as_html(faq) -> str:
    import html as _h
    parts = []
    for item in faq or []:
        if isinstance(item, dict):
            q = item.get("question", item.get("q", ""))
            a = item.get("answer", item.get("a", ""))
            parts.append(f"<p>{_h.escape(str(q))}</p><p>{_h.escape(str(a))}</p>")
    return "".join(parts)


def evaluate_g_legal(*, ssot_status: str, slug: str, article_html: str, faq, scope: str,
                     legal_checker, skip_policy=None, now_iso: str | None = None) -> dict:
    """G-LEGAL-CURRENT 구조화 판정. legal_checker(body_html, slug) -> list[dict]는 기존
    modules.content_integrity.check_g_legal_current를 호출자가 주입한다(이 모듈은 수정·import하지 않음).
    scope="new"이면 본문+FAQ, "legacy"이면 본문만(DC-B)."""
    if scope not in SCOPES:
        return _gate(G_LEGAL, ERROR, "INVALID_SCOPE", [scope])
    if ssot_status == "LOAD_ERROR":
        return _gate(G_LEGAL, ERROR, "SSOT_LOAD_ERROR")
    if ssot_status == "NOT_REGISTERED":
        return _gate(G_LEGAL, NOT_CHECKED, "SSOT_NOT_REGISTERED")
    if ssot_status == "REGISTERED_EMPTY":
        if skip_policy_valid(skip_policy, gate_id=G_LEGAL, slug=slug, now_iso=now_iso):
            return _gate(G_LEGAL, SKIPPED, "SKIP_POLICY", policy_ref=skip_policy["policy_ref"],
                         counts_as_satisfied=bool(skip_policy.get("counts_as_satisfied")))
        return _gate(G_LEGAL, NOT_CHECKED, "SSOT_EMPTY_NO_POLICY")
    if ssot_status != "REGISTERED_WITH_ITEMS":
        return _gate(G_LEGAL, ERROR, "UNKNOWN_SSOT_STATUS", [ssot_status])
    targets = [("body", article_html)]
    if scope == "new":
        targets.append(("faq", _faq_as_html(faq)))
    fails = []
    try:
        for where, text in targets:
            for f in legal_checker(text or "", slug) or []:
                fails.append({**f, "where": where})
    except Exception as e:  # noqa: BLE001 — 기존 검사 예외를 PASS로 바꾸지 않는다
        return _gate(G_LEGAL, ERROR, "CHECKER_EXCEPTION", [type(e).__name__])
    return _gate(G_LEGAL, FAIL if fails else PASS, "LEGAL_MISMATCH" if fails else "", fails, scope=scope)


# ── G-CALC ──────────────────────────────────────────────────────────────


def evaluate_g_calc(*, examples, engine_checks=None, body_blocks=None,
                    evidence_ref=None, evidence_sha256=None, tolerance_policy_ref=None) -> dict:
    """G-CALC 구조화 판정(D3·D4·DC-C).

    examples: 구조화 예시 목록 [{id, inputs, result, required?(기본 True), required_reason?}]
    engine_checks: {예시 id: {"status": "ok"|"error"|"input_contract_violation", ...}} — 엔진 실행 결과(호출자)
    body_blocks: {예시 id: bool} — 본문에 대응 예시 블록이 있는지(호출자)
    금액 비교는 CQ-12/13 결정 전이므로 항상 NOT_CHECKED(TOLERANCE_UNDECIDED) — 이 함수는 PASS를 내지 않는다.
    """
    evidence_status = "PRESENT" if (evidence_ref and is_sha256(evidence_sha256)) else "MISSING"
    if examples is None:
        return _gate(G_CALC, NOT_CHECKED, "EXAMPLES_MISSING", evidence_status=evidence_status)
    if not isinstance(examples, list):
        return _gate(G_CALC, ERROR, "EXAMPLES_MALFORMED", evidence_status=evidence_status)
    if not examples:
        return _gate(G_CALC, NOT_CHECKED, "EXAMPLES_EMPTY", evidence_status=evidence_status)
    engine_checks = engine_checks or {}
    body_blocks = body_blocks or {}
    fails, not_checked = [], []
    for i, ex in enumerate(examples):
        if not isinstance(ex, dict) or not isinstance(ex.get("inputs"), dict) or "result" not in ex:
            return _gate(G_CALC, ERROR, "EXAMPLES_MALFORMED", [f"examples[{i}]"], evidence_status=evidence_status)
        ex_id = str(ex.get("id", i))
        required = ex.get("required", True)
        if required is False:
            if not ex.get("required_reason"):
                return _gate(G_CALC, ERROR, "REQUIRED_FALSE_WITHOUT_REASON", [ex_id], evidence_status=evidence_status)
            continue
        chk = engine_checks.get(ex_id)
        if chk is None:
            not_checked.append({"example": ex_id, "reason": "ENGINE_NOT_RUN"})
        elif chk.get("status") == "input_contract_violation":
            fails.append({"example": ex_id, "reason": "INPUT_CONTRACT_VIOLATION"})
        elif chk.get("status") != "ok":
            fails.append({"example": ex_id, "reason": "ENGINE_ERROR"})
        blk = body_blocks.get(ex_id)
        if blk is False:
            fails.append({"example": ex_id, "reason": "BODY_BLOCK_MISSING"})
        elif blk is None:
            not_checked.append({"example": ex_id, "reason": "BODY_BLOCK_UNKNOWN"})
        not_checked.append({"example": ex_id, "reason": "TOLERANCE_UNDECIDED" if not tolerance_policy_ref
                            else "AMOUNT_COMPARISON_NOT_IMPLEMENTED"})
    if fails:
        return _gate(G_CALC, FAIL, "CALC_FAIL", fails + not_checked, evidence_status=evidence_status)
    return _gate(G_CALC, NOT_CHECKED, not_checked[0]["reason"] if not_checked else "NO_REQUIRED_EXAMPLES",
                 not_checked, evidence_status=evidence_status)


# ── 엔진 기준 ───────────────────────────────────────────────────────────

_STAGE_BASIS = {"READY": "generated", "BUILD": "built"}


def evaluate_engine_basis(*, basis: str, engine_hash, reason: str | None = None) -> dict:
    """basis·hash 정합성(DC-D). 모순 → ERROR, 엔진 블록 없음 → NOT_CHECKED, 정상 → PASS(엔진 일치 확인 가능 상태).

    `deployed`는 진단 전용이므로 PASS를 내지 않는다(S-13 해소, 패키지 C). 해시 형식·누락 검증은 그대로 수행하고,
    검증을 통과해도 NOT_CHECKED/DIAGNOSTIC_ONLY로 반환한다. READY·Build 근거는 engine_basis_allowed() 기준
    (READY=generated, BUILD=built)만 허용된다."""
    if basis not in ("generated", "built", "deployed"):
        return _gate("ENGINE-BASIS", ERROR, "UNKNOWN_BASIS", [basis])
    if engine_hash is None:
        if reason == "NO_ENGINE_BLOCK":
            return _gate("ENGINE-BASIS", NOT_CHECKED, "NO_ENGINE_BLOCK", basis=basis)
        return _gate("ENGINE-BASIS", ERROR, "BASIS_HASH_MISSING", basis=basis)
    if not is_sha256(engine_hash):
        return _gate("ENGINE-BASIS", ERROR, "HASH_FORMAT", basis=basis)
    if basis == "deployed":
        # 진단 전용 — 어떤 단계에서도 근거가 되지 않는다(engine_basis_allowed 참조)
        return _gate("ENGINE-BASIS", NOT_CHECKED, "DIAGNOSTIC_ONLY", basis=basis)
    return _gate("ENGINE-BASIS", PASS, "", basis=basis)


def engine_basis_allowed(stage: str, basis: str) -> bool:
    """READY는 generated, Build는 built만 근거로 쓴다. deployed는 어떤 단계에서도 근거가 아니다."""
    return _STAGE_BASIS.get(stage) == basis


# ── STALE · 사람 승인 ───────────────────────────────────────────────────


def effective_status(record_status: str, record_fp_hash: str, current_fp_hash: str) -> str:
    """조회 시점 상태(D9): 판정 당시 입력 지문이 현재와 다르면 STALE(기록은 바꾸지 않음)."""
    if not (is_sha256(record_fp_hash) and is_sha256(current_fp_hash)) or record_fp_hash != current_fp_hash:
        return STALE
    return record_status


def review_valid(review, *, current_fp_hash: str, current_review_items_hash: str, evidence_present: bool) -> bool:
    """사람 승인 유효성(FP-D3·D4·DC-C): APPROVE + 입력 지문 일치 + 검토 항목 지문 일치 + 증거 존재."""
    if not isinstance(review, dict) or review.get("decision") != "APPROVE":
        return False
    if not review.get("reviewer") or not review.get("reviewed_at"):
        return False
    return (evidence_present
            and is_sha256(review.get("bound_input_fp_hash")) and review["bound_input_fp_hash"] == current_fp_hash
            and is_sha256(review.get("bound_review_items_hash"))
            and review["bound_review_items_hash"] == current_review_items_hash)


# ── 최종 판정 ───────────────────────────────────────────────────────────


def final_verdict(*, gates: list, required_gate_ids, numscan: dict | None, review=None,
                  current_fp_hash: str | None = None, current_review_items_hash: str | None = None,
                  review_evidence_present: bool = False) -> dict:
    """최종 판정(D8): REJECTED > INCOMPLETE > PENDING_REVIEW > ACCEPTED.

    - 필수 게이트 FAIL/ERROR, 또는 G-NUMSCAN ERROR → REJECTED
    - 필수 게이트 누락·NOT_CHECKED·STALE·정책이 인정하지 않는 SKIPPED, 또는 G-CALC 증거 MISSING → INCOMPLETE
    - 미검증 숫자·법적 주장이 있으면 REVIEW_REQUIRED → 유효한 사람 승인 없으면 PENDING_REVIEW
    """
    by_id = {g["gate_id"]: g for g in gates}
    rejected, incomplete = [], []
    for gid in required_gate_ids:
        g = by_id.get(gid)
        if g is None:
            incomplete.append(f"{gid}:MISSING")
            continue
        st = g["status"]
        if st in (FAIL, ERROR):
            rejected.append(f"{gid}:{st}")
        elif st == SKIPPED and g.get("counts_as_satisfied") and g.get("policy_ref"):
            pass
        elif st != PASS:
            incomplete.append(f"{gid}:{st}")
        if gid == G_CALC and g.get("evidence_status") != "PRESENT":
            incomplete.append(f"{gid}:EVIDENCE_MISSING")
    if numscan is None:
        incomplete.append(f"{G_NUMSCAN}:MISSING")
    elif numscan.get("status") == "ERROR":
        rejected.append(f"{G_NUMSCAN}:ERROR")
    review_required = bool(numscan and (numscan.get("unverified") or numscan.get("legal_claims")))
    if rejected:
        verdict = REJECTED
    elif incomplete:
        verdict = INCOMPLETE
    elif review_required and not review_valid(review, current_fp_hash=current_fp_hash,
                                              current_review_items_hash=current_review_items_hash,
                                              evidence_present=review_evidence_present):
        verdict = PENDING_REVIEW
    else:
        verdict = ACCEPTED
    return {"verdict": verdict, "reasons": rejected + incomplete, "review_required": review_required}
