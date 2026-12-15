# -*- coding: utf-8 -*-
"""
CALCMATE-FACTORY-M2-EVIDENCE-VERIFICATION-ENFORCEMENT-IMPLEMENTATION-01 — 회귀 테스트

승인 범위 (방식 B):
  - get_required_gates_for_spec(spec) 이 RiskComplexityMatrix.requires_evidence(tier, risk) 가
    True 인 Spec 에만 "ApprovalGate" 를 EvidenceGate 바로 뒤에 (한 번만) 추가한다.
  - RiskComplexityMatrix / ApprovalGate / EvidenceGate / Evidence 모델은 바꾸지 않는다.
  - Tier S · LOW/MEDIUM 의 Evidence 생략 정책은 그대로다.

실제 EvidenceRegistry · EvidenceRecord · ApprovalGate · QualityGateRunner 를 사용한다.
ApprovalGate 를 제외한 나머지 필수 게이트만 PASS 대역으로 GATE_REGISTRY 에 등록한다.
판정(ApprovalGate.execute, Runner 의 HOLD 판정·요약)은 실제 코드를 그대로 통과한다.
운영 DB / Registry / _site / 네트워크에 접근하지 않는다.
"""

from datetime import date, timedelta

import pytest

from modules.factory.evidence import (
    EvidenceRecord,
    EvidenceRegistry,
    SourceType,
    VerificationStatus,
)
from modules.factory.gates import (
    GATE_REGISTRY,
    GateResult,
    GateStatus,
    QualityGate,
    QualityGateContext,
    QualityGateRunner,
    get_required_gates_for_spec,
)
from modules.factory.gates.approval_gate import ApprovalGate
from modules.factory.schemas import (
    CalculatorSpec,
    CalculatorTier,
    ComplexityLevel,
    EvidenceRef,
    InputField,
    OutputField,
    RiskComplexityMatrix,
    RiskLevel,
)

EV_ID = "ev-m2-001"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _make_record(status=VerificationStatus.VERIFIED, effective_from=None, effective_to=None):
    return EvidenceRecord(
        evidence_id=EV_ID,
        source_type=SourceType.LAW,
        source_url="https://example.invalid/law/m2",
        source_title="M2 테스트 근거",
        publisher="테스트 발행처",
        effective_from=effective_from or (date.today() - timedelta(days=365)),
        effective_to=effective_to,
        content_hash="a" * 64,
        claim="테스트 수치",
        parameter_refs=["param-m2"],
        verification_status=status,
    )


def _registry(record=None):
    reg = EvidenceRegistry()          # 실제 레지스트리 (인메모리, 전역 레지스트리 미사용)
    if record is not None:
        reg.add(record)
    return reg


def _spec(tier=CalculatorTier.C, risk=RiskLevel.MEDIUM, complexity=ComplexityLevel.MEDIUM,
          with_evidence=True):
    evidence = [EvidenceRef(evidence_id=EV_ID, claim="테스트 수치",
                            parameter_refs=["param-m2"])] if with_evidence else []
    return CalculatorSpec(
        id="m2-test-calc",
        slug="m2-test-calculator",
        title="M2 테스트 계산기",
        category="테스트",
        description="Evidence 검증 상태 강제 회귀 테스트용",
        tier=tier,
        risk_level=risk,
        complexity_level=complexity,
        inputs=[InputField(name="a", label="A", type="number", required=True, min=0)],
        outputs=[OutputField(name="r", label="R", type="number", precision=0)],
        evidence=evidence,
    )


def _pass_stub(gate_id, severity):
    class _PassGate(QualityGate):
        def __init__(self):
            super().__init__(gate_id, f"pass-stub:{gate_id}", severity)

        def execute(self, context):
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.PASS)

    return _PassGate


@pytest.fixture
def stub_non_approval_gates(monkeypatch):
    """ApprovalGate 를 제외한 모든 등록 게이트를 같은 severity 의 PASS 대역으로 교체."""
    for gid in list(GATE_REGISTRY):
        if gid == "ApprovalGate":
            continue
        severity = GATE_REGISTRY[gid]().severity
        monkeypatch.setitem(GATE_REGISTRY, gid, _pass_stub(gid, severity))
    assert GATE_REGISTRY["ApprovalGate"] is ApprovalGate   # 실제 ApprovalGate 유지


def _run(spec, registry, gate_ids=None):
    runner = QualityGateRunner(gate_ids if gate_ids is not None else get_required_gates_for_spec(spec))
    results = runner.run(QualityGateContext(calculator_spec=spec, evidence_registry=registry))
    return runner, results


def _approval_result(results):
    found = [r for r in results if r.gate_id == "ApprovalGate"]
    assert len(found) == 1, "ApprovalGate 가 실제로 실행돼야 한다"
    return found[0]


def _assert_hold(runner):
    assert runner.to_dict()["hold_required"] is True
    assert runner.is_hold_required() is True
    assert runner.to_summary_json()["status"] != "PASS"


# ---------------------------------------------------------------------------
# 1. Tier C + UNVERIFIED -> ApprovalGate FAIL + HOLD
# ---------------------------------------------------------------------------

def test_tier_c_unverified_evidence_fails_approval_and_holds(stub_non_approval_gates):
    spec = _spec()
    runner, results = _run(spec, _registry(_make_record(VerificationStatus.UNVERIFIED)))
    approval = _approval_result(results)
    assert approval.status == GateStatus.FAIL
    assert any("not VERIFIED" in d for d in approval.diagnostics)
    _assert_hold(runner)


def test_real_evidence_gate_passes_unverified_but_required_approval_blocks():
    """결함 재현: 실제 EvidenceGate 는 UNVERIFIED 를 통과시킨다(설계상 ApprovalGate 담당).
    필수 목록에 ApprovalGate 가 연결돼야 READY 경로가 막힌다."""
    spec = _spec()
    registry = _registry(_make_record(VerificationStatus.UNVERIFIED))
    runner, results = _run(spec, registry, gate_ids=["EvidenceGate", "ApprovalGate"])
    by_id = {r.gate_id: r for r in results}
    assert by_id["EvidenceGate"].status == GateStatus.PASS          # 기존 EvidenceGate 판정 그대로
    assert by_id["ApprovalGate"].status == GateStatus.FAIL
    assert "ApprovalGate" in get_required_gates_for_spec(spec)
    _assert_hold(runner)


# ---------------------------------------------------------------------------
# 2. Tier C + VERIFIED + 나머지 PASS -> 정상 통과
# ---------------------------------------------------------------------------

def test_tier_c_verified_evidence_passes(stub_non_approval_gates):
    spec = _spec()
    runner, results = _run(spec, _registry(_make_record(VerificationStatus.VERIFIED)))
    assert _approval_result(results).status == GateStatus.PASS
    assert all(r.status == GateStatus.PASS for r in results)
    assert runner.to_dict()["hold_required"] is False
    assert runner.to_summary_json()["status"] == "PASS"


# ---------------------------------------------------------------------------
# 3 / 4. Tier C + STALE / CONFLICT -> HOLD
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("status", [VerificationStatus.STALE, VerificationStatus.CONFLICT])
def test_tier_c_stale_or_conflict_evidence_holds(stub_non_approval_gates, status):
    spec = _spec()
    runner, results = _run(spec, _registry(_make_record(status)))
    assert _approval_result(results).status == GateStatus.FAIL
    _assert_hold(runner)


# ---------------------------------------------------------------------------
# 5. 필수 목록에서 ApprovalGate 를 빼고 실행 -> M1 누락 HOLD
# ---------------------------------------------------------------------------

def test_omitting_approval_gate_holds_via_m1(stub_non_approval_gates):
    spec = _spec()
    required = get_required_gates_for_spec(spec)
    subset = [g for g in required if g != "ApprovalGate"]
    runner, results = _run(spec, _registry(_make_record(VerificationStatus.UNVERIFIED)),
                           gate_ids=subset)
    assert all(r.status == GateStatus.PASS for r in results)        # 실행된 것은 전부 PASS
    assert "ApprovalGate" in runner.get_missing_required_gates()
    _assert_hold(runner)


# ---------------------------------------------------------------------------
# 6. Tier R + HIGH + UNVERIFIED -> HOLD
# ---------------------------------------------------------------------------

def test_tier_r_high_unverified_evidence_holds(stub_non_approval_gates):
    spec = _spec(tier=CalculatorTier.R, risk=RiskLevel.HIGH, complexity=ComplexityLevel.HIGH)
    assert "ApprovalGate" in get_required_gates_for_spec(spec)
    runner, results = _run(spec, _registry(_make_record(VerificationStatus.UNVERIFIED)))
    assert _approval_result(results).status == GateStatus.FAIL
    _assert_hold(runner)


# ---------------------------------------------------------------------------
# 7 / 8 / 9. Tier S · LOW/MEDIUM 정책 보존
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("risk", [RiskLevel.LOW, RiskLevel.MEDIUM])
def test_tier_s_low_medium_required_list_unchanged(risk):
    spec = _spec(tier=CalculatorTier.S, risk=risk, complexity=ComplexityLevel.LOW,
                 with_evidence=False)
    assert spec.tier == CalculatorTier.S                            # 승격되지 않음
    assert RiskComplexityMatrix.requires_evidence(spec.tier, spec.risk_level) is False
    required = get_required_gates_for_spec(spec)
    assert "ApprovalGate" not in required
    assert required == RiskComplexityMatrix.get_required_gates(
        spec.tier, spec.risk_level, spec.complexity_level)


@pytest.mark.parametrize("risk", [RiskLevel.LOW, RiskLevel.MEDIUM])
def test_tier_s_low_medium_empty_evidence_still_passes(stub_non_approval_gates, risk):
    spec = _spec(tier=CalculatorTier.S, risk=risk, complexity=ComplexityLevel.LOW,
                 with_evidence=False)
    runner, results = _run(spec, _registry())
    assert "ApprovalGate" not in [r.gate_id for r in results]
    assert runner.to_dict()["hold_required"] is False
    assert runner.to_summary_json()["status"] == "PASS"


# ---------------------------------------------------------------------------
# 10 / 11. 한 번만, EvidenceGate 바로 뒤
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tier,risk,complexity", [
    (CalculatorTier.C, RiskLevel.MEDIUM, ComplexityLevel.MEDIUM),
    (CalculatorTier.C, RiskLevel.LOW, ComplexityLevel.LOW),
    (CalculatorTier.R, RiskLevel.HIGH, ComplexityLevel.HIGH),
    (CalculatorTier.R, RiskLevel.CRITICAL, ComplexityLevel.HIGH),
])
def test_approval_gate_once_and_right_after_evidence_gate(tier, risk, complexity):
    spec = _spec(tier=tier, risk=risk, complexity=complexity)
    required = get_required_gates_for_spec(spec)
    assert required.count("ApprovalGate") == 1
    assert required.index("ApprovalGate") == required.index("EvidenceGate") + 1
    # 나머지 순서·구성은 매트릭스 결과 그대로
    assert [g for g in required if g != "ApprovalGate"] == RiskComplexityMatrix.get_required_gates(
        spec.tier, spec.risk_level, spec.complexity_level)


def test_required_list_is_a_fresh_list_each_call():
    spec = _spec()
    first = get_required_gates_for_spec(spec)
    first.append("Tampered")
    assert "Tampered" not in get_required_gates_for_spec(spec)
    assert get_required_gates_for_spec(spec).count("ApprovalGate") == 1


# ---------------------------------------------------------------------------
# 12. RiskComplexityMatrix.get_required_gates() 반환값 불변
# ---------------------------------------------------------------------------

_BASE = ["SpecGate", "EvidenceGate", "SemanticsGate", "GroundTruthGate", "ReferenceParityGate",
         "NumericGate", "InputValidationGate", "UIGate", "ContentConsistencyGate"]


@pytest.mark.parametrize("tier,risk,complexity,expected", [
    ("S", "LOW", "LOW", _BASE),
    ("S", "MEDIUM", "LOW", _BASE),
    ("C", "MEDIUM", "MEDIUM", _BASE + ["ReleaseGate"]),
    ("R", "HIGH", "HIGH", _BASE + ["LegalGate", "RegressionGate", "ReleaseGate", "HumanReviewGate"]),
])
def test_risk_complexity_matrix_output_unchanged(tier, risk, complexity, expected):
    got = RiskComplexityMatrix.get_required_gates(
        CalculatorTier(tier), RiskLevel(risk), ComplexityLevel(complexity))
    assert got == expected
    assert "ApprovalGate" not in got


# ---------------------------------------------------------------------------
# 13. Tier C + Evidence 누락 -> HOLD
# ---------------------------------------------------------------------------

def test_tier_c_empty_evidence_holds(stub_non_approval_gates):
    spec = _spec(with_evidence=False)
    runner, results = _run(spec, _registry())
    approval = _approval_result(results)
    assert approval.status == GateStatus.FAIL
    assert any("spec.evidence is empty" in d for d in approval.diagnostics)
    _assert_hold(runner)


def test_tier_c_referenced_evidence_missing_from_registry_holds(stub_non_approval_gates):
    spec = _spec()
    runner, results = _run(spec, _registry())                       # 참조한 Evidence 미등록
    approval = _approval_result(results)
    assert approval.status == GateStatus.FAIL
    assert any("Evidence not found" in d for d in approval.diagnostics)
    _assert_hold(runner)


# ---------------------------------------------------------------------------
# 14. 효력 기간이 지난 VERIFIED Evidence -> HOLD
# ---------------------------------------------------------------------------

def test_tier_c_expired_verified_evidence_holds(stub_non_approval_gates):
    spec = _spec()
    record = _make_record(VerificationStatus.VERIFIED,
                          effective_from=date.today() - timedelta(days=400),
                          effective_to=date.today() - timedelta(days=1))
    runner, results = _run(spec, _registry(record))
    approval = _approval_result(results)
    assert approval.status == GateStatus.FAIL
    assert any("expired or not yet effective" in d for d in approval.diagnostics)
    _assert_hold(runner)
