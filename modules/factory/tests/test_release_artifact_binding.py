# -*- coding: utf-8 -*-
"""
CALCMATE-FACTORY-M3-APPROVAL-RELEASE-ARTIFACT-HASH-BINDING-IMPLEMENTATION-01 — 회귀 테스트

확정 결정:
  - ReleaseManifest.artifact_hash 1개 필드 추가 (approved_artifact_hash 없음). M3 는 해시를 계산하지 않는다.
  - QualityGateContext.release_artifact_hash 로 실제 대상 해시를 외부에서 받는다. 없으면 FAIL -> HOLD.
  - 해시 형식: ^[0-9a-f]{64}$ (정확 일치 비교, 정규화 없음).
  - ReleaseGate: Manifest calculator_id / slug 를 현재 Spec 과 대조.
  - LegalGate: 승인 정보는 ReleaseManifest 만 기준 (spec.release 는 판정에서 무시).
  - HumanReviewGate: 승인 증명 방식이 정해질 때까지 적용 대상은 FAIL (APPROVAL_PROOF_UNAVAILABLE).
  - Tier S 해시 결속 제외, 필수 게이트 목록·RiskComplexityMatrix 불변.

ReleaseGate / LegalGate / HumanReviewGate / ApprovalGate / QualityGateRunner 는 실제 코드를 쓴다.
러너 시나리오에서는 그 밖의 필수 게이트만 PASS 대역으로 둔다. 가짜 승인 증명 기능은 만들지 않는다.
운영 DB / Registry / _site / 네트워크 / 운영 승인 저장소에 접근하지 않는다.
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
    HumanReviewGate,
    LegalGate,
    QualityGate,
    QualityGateContext,
    QualityGateRunner,
    ReleaseGate,
    get_required_gates_for_spec,
)
from modules.factory.release import ReleaseManifest, VersionBundle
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
from modules.factory.schemas.calculator_spec import ReleaseConfig

H1 = "a" * 64
H2 = "b" * 64
EV_ID = "ev-m3-001"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _spec(tier=CalculatorTier.C, risk=RiskLevel.MEDIUM, complexity=ComplexityLevel.MEDIUM,
          calc_id="m3-calc", slug="m3-calculator", with_evidence=True):
    evidence = [EvidenceRef(evidence_id=EV_ID, claim="c", parameter_refs=["p"])] if with_evidence else []
    return CalculatorSpec(
        id=calc_id, slug=slug, title="M3 테스트", category="테스트", description="M3",
        tier=tier, risk_level=risk, complexity_level=complexity,
        inputs=[InputField(name="a", label="A", type="number", required=True, min=0)],
        outputs=[OutputField(name="r", label="R", type="number", precision=0)],
        evidence=evidence,
    )


def _manifest(calc_id="m3-calc", slug="m3-calculator", artifact_hash=H1,
              approved_by="kim-reviewer", approval_role="legal_reviewer"):
    return ReleaseManifest(
        calculator_id=calc_id, slug=slug, release_version="1.0.0",
        versions=VersionBundle(), approved_by=approved_by, approval_role=approval_role,
        artifact_hash=artifact_hash,
    )


def _ctx(spec=None, manifest=None, target=H1, registry=None):
    return QualityGateContext(calculator_spec=spec, release_manifest=manifest,
                              release_artifact_hash=target, evidence_registry=registry)


def _verified_registry(status=VerificationStatus.VERIFIED):
    reg = EvidenceRegistry()
    reg.add(EvidenceRecord(
        evidence_id=EV_ID, source_type=SourceType.LAW, source_url="https://example.invalid/m3",
        source_title="t", publisher="p", effective_from=date.today() - timedelta(days=30),
        content_hash="c" * 64, claim="c", parameter_refs=["p"], verification_status=status))
    return reg


def _diag(result):
    return " | ".join(result.diagnostics)


REAL = {"ReleaseGate", "LegalGate", "HumanReviewGate", "ApprovalGate"}


def _pass_stub(gate_id, severity):
    class _PassGate(QualityGate):
        def __init__(self):
            super().__init__(gate_id, f"pass-stub:{gate_id}", severity)

        def execute(self, context):
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.PASS)

    return _PassGate


@pytest.fixture
def stub_others(monkeypatch):
    """ReleaseGate·LegalGate·HumanReviewGate·ApprovalGate 를 제외한 게이트만 PASS 대역으로 교체."""
    for gid in list(GATE_REGISTRY):
        if gid in REAL:
            continue
        monkeypatch.setitem(GATE_REGISTRY, gid, _pass_stub(gid, GATE_REGISTRY[gid]().severity))
    assert GATE_REGISTRY["ReleaseGate"] is ReleaseGate
    assert GATE_REGISTRY["HumanReviewGate"] is HumanReviewGate


def _run(context, gate_ids=None):
    runner = QualityGateRunner(gate_ids or get_required_gates_for_spec(context.calculator_spec))
    results = runner.run(context)
    return runner, {r.gate_id: r for r in results}


def _assert_hold(runner):
    assert runner.to_dict()["hold_required"] is True
    assert runner.to_summary_json()["status"] != "PASS"


# ---------------------------------------------------------------------------
# 1-3. Manifest artifact_hash 직렬화 / 역직렬화 / 하위 호환
# ---------------------------------------------------------------------------

def test_artifact_hash_serialized_in_to_dict():
    d = _manifest(artifact_hash=H1).to_dict()
    assert d["artifact_hash"] == H1
    assert "approved_artifact_hash" not in d


def test_artifact_hash_roundtrip_from_dict():
    m = ReleaseManifest.from_dict(_manifest(artifact_hash=H2).to_dict())
    assert m.artifact_hash == H2


def test_legacy_manifest_without_artifact_hash_defaults_to_empty():
    legacy = _manifest().to_dict()
    del legacy["artifact_hash"]
    m = ReleaseManifest.from_dict(legacy)
    assert m.artifact_hash == ""
    assert m.approved_by == "kim-reviewer"                     # 기존 필드 보존
    assert not hasattr(m, "approved_artifact_hash")
    r = ReleaseGate().execute(_ctx(_spec(), m, target=H1))
    assert r.status == GateStatus.FAIL
    assert "Manifest hash missing" in _diag(r)


# ---------------------------------------------------------------------------
# 4-9. 해시 누락 / 형식 / 일치 / 불일치
# ---------------------------------------------------------------------------

def test_manifest_hash_missing_fails():
    r = ReleaseGate().execute(_ctx(_spec(), _manifest(artifact_hash=""), target=H1))
    assert r.status == GateStatus.FAIL and "Manifest hash missing" in _diag(r)


@pytest.mark.parametrize("bad", [
    "A" * 64,                 # 대문자
    "a" * 63, "a" * 65,       # 길이
    "g" * 64,                 # hex 아님
    "sha256:" + "a" * 57,     # 접두사
    " " + "a" * 63,           # 공백
    "a" * 64 + "\n",          # 줄바꿈 (^...$ 의 개행 허용 함정)
])
def test_manifest_hash_format_invalid_fails(bad):
    r = ReleaseGate().execute(_ctx(_spec(), _manifest(artifact_hash=bad), target=H1))
    assert r.status == GateStatus.FAIL and "Hash format invalid" in _diag(r)


@pytest.mark.parametrize("target", [None, ""])
def test_actual_artifact_hash_missing_fails(target):
    r = ReleaseGate().execute(_ctx(_spec(), _manifest(), target=target))
    assert r.status == GateStatus.FAIL and "Actual artifact hash missing" in _diag(r)


@pytest.mark.parametrize("bad", ["A" * 64, "a" * 63, "a" * 64 + "\n", 12345])
def test_actual_artifact_hash_format_invalid_fails(bad):
    r = ReleaseGate().execute(_ctx(_spec(), _manifest(), target=bad))
    assert r.status == GateStatus.FAIL and "Hash format invalid" in _diag(r)


def test_hash_match_passes():
    r = ReleaseGate().execute(_ctx(_spec(), _manifest(artifact_hash=H1), target=H1))
    assert r.status == GateStatus.PASS, r.diagnostics


def test_hash_mismatch_fails():
    r = ReleaseGate().execute(_ctx(_spec(), _manifest(artifact_hash=H1), target=H2))
    assert r.status == GateStatus.FAIL and "Artifact hash mismatch" in _diag(r)


def test_hash_match_is_not_reported_as_approval_proof():
    r = ReleaseGate().execute(_ctx(_spec(), _manifest(), target=H1))
    assert r.status == GateStatus.PASS
    assert r.metadata.get("approval_proof") == "NOT_VERIFIED"   # 해시 PASS != 승인 증명
    assert r.metadata.get("artifact_hash_match") is True


# ---------------------------------------------------------------------------
# 10-14. 대상 식별 (calculator_id / slug)
# ---------------------------------------------------------------------------

def test_identity_match_passes():
    r = ReleaseGate().execute(_ctx(_spec(calc_id="x1", slug="s1"), _manifest(calc_id="x1", slug="s1")))
    assert r.status == GateStatus.PASS, r.diagnostics


def test_calculator_id_mismatch_fails():
    r = ReleaseGate().execute(_ctx(_spec(calc_id="x1"), _manifest(calc_id="other")))
    assert r.status == GateStatus.FAIL and "Calculator ID mismatch" in _diag(r)


def test_slug_mismatch_fails():
    r = ReleaseGate().execute(_ctx(_spec(slug="s1"), _manifest(slug="other-slug")))
    assert r.status == GateStatus.FAIL and "Slug mismatch" in _diag(r)


@pytest.mark.parametrize("field", ["calculator_id", "slug"])
def test_identity_missing_in_manifest_fails(field):
    m = _manifest()
    setattr(m, field, "")
    r = ReleaseGate().execute(_ctx(_spec(), m))
    assert r.status == GateStatus.FAIL


def test_spec_missing_fails_identity_check():
    r = ReleaseGate().execute(_ctx(None, _manifest()))
    assert r.status == GateStatus.FAIL
    assert "CalculatorSpec not provided" in _diag(r)


def test_manifest_missing_fails_release_gate():
    r = ReleaseGate().execute(_ctx(_spec(), None))
    assert r.status == GateStatus.FAIL and "ReleaseManifest not provided" in _diag(r)


# ---------------------------------------------------------------------------
# 15-17. LegalGate — ReleaseManifest 단일 기준
# ---------------------------------------------------------------------------

def _tier_r_spec():
    return _spec(tier=CalculatorTier.R, risk=RiskLevel.HIGH, complexity=ComplexityLevel.HIGH)


def test_legal_gate_ignores_spec_release_when_manifest_lacks_approver():
    spec = _tier_r_spec()
    spec.release = ReleaseConfig(calculator_id=spec.id, approved_by="spec-only-approver")
    r = LegalGate().execute(_ctx(spec, _manifest(approved_by="")))
    assert r.status == GateStatus.FAIL
    assert "ReleaseManifest missing approved_by" in _diag(r)


def test_legal_gate_uses_manifest_even_without_spec_release():
    spec = _tier_r_spec()
    assert spec.release is None and spec.legal.approval_required is True
    r = LegalGate().execute(_ctx(spec, _manifest(approved_by="kim-reviewer")))
    assert r.status == GateStatus.PASS, r.diagnostics


def test_legal_gate_not_applicable_condition_unchanged():
    r = LegalGate().execute(_ctx(_spec(), None))               # Tier C / MEDIUM
    assert r.status == GateStatus.NOT_APPLICABLE


def test_legal_gate_manifest_missing_fails():
    r = LegalGate().execute(_ctx(_tier_r_spec(), None))
    assert r.status == GateStatus.FAIL and "ReleaseManifest not provided" in _diag(r)


# ---------------------------------------------------------------------------
# 18-20. HumanReviewGate — 승인 증명 미확인 HOLD
# ---------------------------------------------------------------------------

def test_human_review_fails_with_only_approver_string():
    r = HumanReviewGate().execute(_ctx(_tier_r_spec(), _manifest(approved_by="kim-reviewer",
                                                                approval_role="legal_reviewer")))
    assert r.status == GateStatus.FAIL
    assert "APPROVAL_PROOF_UNAVAILABLE" in _diag(r)


@pytest.mark.parametrize("role", ["legal_reviewer", "product_owner", "admin"])
def test_human_review_fails_with_only_role_string(role):
    r = HumanReviewGate().execute(_ctx(_tier_r_spec(), _manifest(approval_role=role)))
    assert r.status == GateStatus.FAIL
    assert "APPROVAL_PROOF_UNAVAILABLE" in _diag(r)


def test_human_review_diagnostics_and_metadata_mark_proof_unavailable():
    r = HumanReviewGate().execute(_ctx(_tier_r_spec(), _manifest()))
    assert r.metadata.get("approval_proof") == "UNAVAILABLE"
    # 메타데이터 검사는 남아 있되 승인 증명으로 표현되지 않는다
    bad = HumanReviewGate().execute(_ctx(_tier_r_spec(), _manifest(approved_by="bot")))
    assert "appears to be automated" in _diag(bad) and "APPROVAL_PROOF_UNAVAILABLE" in _diag(bad)


def test_human_review_applicability_unchanged():
    assert HumanReviewGate().is_applicable(_ctx(_tier_r_spec())) is True
    assert HumanReviewGate().is_applicable(_ctx(_spec())) is False       # Tier C / MEDIUM


# ---------------------------------------------------------------------------
# 5절 표: 승인 증명 확인 불가 x 해시 상태 -> HOLD (HumanReviewGate 필수 대상)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("manifest_hash,target", [
    (H1, H1),          # 일치
    (H1, H2),          # 불일치
    (H1, None),        # 누락
    (H1, "A" * 64),    # 형식 오류
])
def test_tier_r_holds_regardless_of_hash_state(stub_others, manifest_hash, target):
    spec = _tier_r_spec()
    ctx = _ctx(spec, _manifest(artifact_hash=manifest_hash), target=target, registry=_verified_registry())
    runner, by_id = _run(ctx)
    _assert_hold(runner)
    if target == H1:
        assert by_id["ReleaseGate"].status == GateStatus.PASS          # 해시는 일치
        assert by_id["HumanReviewGate"].status == GateStatus.FAIL     # 그래도 승인 증명 없음
        assert "APPROVAL_PROOF_UNAVAILABLE" in _diag(by_id["HumanReviewGate"])
    else:
        assert by_id["ReleaseGate"].status == GateStatus.FAIL


# ---------------------------------------------------------------------------
# 21-24. 정책 회귀
# ---------------------------------------------------------------------------

def test_tier_s_hash_binding_excluded(stub_others):
    spec = _spec(tier=CalculatorTier.S, risk=RiskLevel.LOW, complexity=ComplexityLevel.LOW,
                 with_evidence=False)
    required = get_required_gates_for_spec(spec)
    assert "ReleaseGate" not in required and "HumanReviewGate" not in required
    runner, by_id = _run(_ctx(spec, None, target=None, registry=EvidenceRegistry()))
    assert "ReleaseGate" not in by_id
    assert runner.to_dict()["hold_required"] is False
    assert runner.to_summary_json()["status"] == "PASS"


_BASE = ["SpecGate", "EvidenceGate", "SemanticsGate", "GroundTruthGate", "ReferenceParityGate",
         "NumericGate", "InputValidationGate", "UIGate", "ContentConsistencyGate"]


@pytest.mark.parametrize("tier,risk,complexity,expected", [
    ("S", "LOW", "LOW", _BASE),
    ("C", "MEDIUM", "MEDIUM", _BASE[:2] + ["ApprovalGate"] + _BASE[2:] + ["ReleaseGate"]),
    ("R", "HIGH", "HIGH", _BASE[:2] + ["ApprovalGate"] + _BASE[2:]
     + ["LegalGate", "RegressionGate", "ReleaseGate", "HumanReviewGate"]),
])
def test_required_gate_lists_unchanged(tier, risk, complexity, expected):
    spec = _spec(tier=CalculatorTier(tier), risk=RiskLevel(risk), complexity=ComplexityLevel(complexity))
    assert get_required_gates_for_spec(spec) == expected
    assert RiskComplexityMatrix.get_required_gates(
        spec.tier, spec.risk_level, spec.complexity_level) == [g for g in expected if g != "ApprovalGate"]


def test_m1_missing_release_gate_holds(stub_others):
    spec = _spec()
    gate_ids = [g for g in get_required_gates_for_spec(spec) if g != "ReleaseGate"]
    runner, _ = _run(_ctx(spec, _manifest(), registry=_verified_registry()), gate_ids)
    assert "ReleaseGate" in runner.get_missing_required_gates()
    _assert_hold(runner)


def test_m1_release_gate_exception_is_error_hold(stub_others, monkeypatch):
    def boom(self, context):
        raise RuntimeError("release check failed")
    monkeypatch.setattr(ReleaseGate, "execute", boom)
    runner, by_id = _run(_ctx(_spec(), _manifest(), registry=_verified_registry()))
    assert by_id["ReleaseGate"].status == GateStatus.ERROR
    _assert_hold(runner)


def test_m2_unverified_evidence_still_holds_even_with_hash_match(stub_others):
    spec = _spec()
    ctx = _ctx(spec, _manifest(), target=H1, registry=_verified_registry(VerificationStatus.UNVERIFIED))
    runner, by_id = _run(ctx)
    assert by_id["ApprovalGate"].status == GateStatus.FAIL
    _assert_hold(runner)


def test_tier_c_verified_evidence_and_hash_match_passes(stub_others):
    spec = _spec()
    runner, by_id = _run(_ctx(spec, _manifest(), target=H1, registry=_verified_registry()))
    assert by_id["ApprovalGate"].status == GateStatus.PASS
    assert by_id["ReleaseGate"].status == GateStatus.PASS
    assert runner.to_dict()["hold_required"] is False
    assert runner.to_summary_json()["status"] == "PASS"
