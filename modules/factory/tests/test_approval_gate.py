# -*- coding: utf-8 -*-
"""
modules.factory.tests.test_approval_gate — ApprovalGate 단독 테스트

ApprovalGate의 Evidence 검증 상태별 판정 로직을 검증한다.
"""
import pytest
from datetime import date, datetime, timedelta
from unittest.mock import Mock, MagicMock

from modules.factory.gates.approval_gate import ApprovalGate
from modules.factory.gates import QualityGateContext, GateStatus, GateSeverity
from modules.factory.evidence import EvidenceRecord, VerificationStatus, SourceType, EvidenceRegistry
from modules.factory.schemas import CalculatorSpec, CalculatorTier, RiskLevel, ComplexityLevel, InputField, OutputField


@pytest.fixture
def sample_spec():
    """테스트용 CalculatorSpec 생성 (Tier C, Risk MEDIUM)."""
    return CalculatorSpec(
        id="test-calc-001",
        slug="test-calculator",
        title="테스트 계산기",
        category="테스트",
        description="테스트용 계산기",
        tier=CalculatorTier.C,
        risk_level=RiskLevel.MEDIUM,
        risk_financial=True,
        complexity_level=ComplexityLevel.MEDIUM,
        inputs=[
            InputField(name="principal", label="원금", type="number", unit="원", required=True, min=0),
            InputField(name="rate", label="금리", type="number", unit="%", required=True, min=0, max=100),
            InputField(name="months", label="기간", type="integer", unit="개월", required=True, min=1),
        ],
        outputs=[
            OutputField(name="monthly_payment", label="월납입금", type="number", unit="원", precision=0),
            OutputField(name="total_interest", label="총이자", type="number", unit="원", precision=0),
        ],
    )


@pytest.fixture
def sample_spec_tier_r_high():
    """테스트용 CalculatorSpec 생성 (Tier R, Risk HIGH)."""
    return CalculatorSpec(
        id="test-calc-002",
        slug="test-calculator-high",
        title="고위험 계산기",
        category="테스트",
        description="고위험 테스트용 계산기",
        tier=CalculatorTier.R,
        risk_level=RiskLevel.HIGH,
        risk_financial=True,
        complexity_level=ComplexityLevel.HIGH,
        inputs=[
            InputField(name="principal", label="원금", type="number", unit="원", required=True, min=0),
            InputField(name="rate", label="금리", type="number", unit="%", required=True, min=0, max=100),
        ],
        outputs=[
            OutputField(name="monthly_payment", label="월납입금", type="number", unit="원", precision=0),
        ],
    )


@pytest.fixture
def sample_spec_tier_s_low():
    """테스트용 CalculatorSpec 생성 (Tier S, Risk LOW)."""
    return CalculatorSpec(
        id="test-calc-003",
        slug="test-calculator-low",
        title="저위험 계산기",
        category="테스트",
        description="저위험 테스트용 계산기",
        tier=CalculatorTier.S,
        risk_level=RiskLevel.LOW,
        complexity_level=ComplexityLevel.LOW,
        inputs=[
            InputField(name="value", label="값", type="number", unit="개", required=True, min=0),
        ],
        outputs=[
            OutputField(name="result", label="결과", type="number", unit="개", precision=0),
        ],
    )


@pytest.fixture
def evidence_registry():
    """테스트용 EvidenceRegistry 생성."""
    return EvidenceRegistry()


@pytest.fixture
def sample_evidence_verified():
    """테스트용 VERIFIED EvidenceRecord 생성."""
    return EvidenceRecord(
        evidence_id="ev-001",
        source_type=SourceType.REGULATION,
        source_url="https://example.com/regulation",
        source_title="대출 금리 고시",
        publisher="금융위원회",
        retrieved_at=datetime.utcnow(),
        effective_from=date(2024, 1, 1),
        effective_to=None,
        version="1.0.0",
        content_hash="a" * 64,
        claim="대출 금리 계산 시 연이율을 월이율로 변환",
        parameter_refs=["param-rate"],
        calculator_refs=["test-calc-001"],
        verification_status=VerificationStatus.VERIFIED,
    )


@pytest.fixture
def sample_evidence_unverified():
    """테스트용 UNVERIFIED EvidenceRecord 생성."""
    return EvidenceRecord(
        evidence_id="ev-002",
        source_type=SourceType.REGULATION,
        source_url="https://example.com/regulation2",
        source_title="대출 금리 고시 2",
        publisher="금융위원회",
        retrieved_at=datetime.utcnow(),
        effective_from=date(2024, 1, 1),
        effective_to=None,
        version="1.0.0",
        content_hash="b" * 64,
        claim="대출 금리 계산 시 연이율을 월이율로 변환 2",
        parameter_refs=["param-rate"],
        calculator_refs=["test-calc-001"],
        verification_status=VerificationStatus.UNVERIFIED,
    )


@pytest.fixture
def sample_evidence_stale():
    """테스트용 STALE EvidenceRecord 생성."""
    return EvidenceRecord(
        evidence_id="ev-003",
        source_type=SourceType.REGULATION,
        source_url="https://example.com/regulation3",
        source_title="대출 금리 고시 3",
        publisher="금융위원회",
        retrieved_at=datetime.utcnow(),
        effective_from=date(2024, 1, 1),
        effective_to=None,
        version="1.0.0",
        content_hash="c" * 64,
        claim="대출 금리 계산 시 연이율을 월이율로 변환 3",
        parameter_refs=["param-rate"],
        calculator_refs=["test-calc-001"],
        verification_status=VerificationStatus.STALE,
    )


@pytest.fixture
def sample_evidence_conflict():
    """테스트용 CONFLICT EvidenceRecord 생성."""
    return EvidenceRecord(
        evidence_id="ev-004",
        source_type=SourceType.REGULATION,
        source_url="https://example.com/regulation4",
        source_title="대출 금리 고시 4",
        publisher="금융위원회",
        retrieved_at=datetime.utcnow(),
        effective_from=date(2024, 1, 1),
        effective_to=None,
        version="1.0.0",
        content_hash="d" * 64,
        claim="대출 금리 계산 시 연이율을 월이율로 변환 4",
        parameter_refs=["param-rate"],
        calculator_refs=["test-calc-001"],
        verification_status=VerificationStatus.CONFLICT,
    )


@pytest.fixture
def sample_evidence_expired():
    """테스트용 EXPIRED EvidenceRecord 생성 (만료됨)."""
    return EvidenceRecord(
        evidence_id="ev-005",
        source_type=SourceType.REGULATION,
        source_url="https://example.com/regulation5",
        source_title="대출 금리 고시 5",
        publisher="금융위원회",
        retrieved_at=datetime.utcnow(),
        effective_from=date(2023, 1, 1),
        effective_to=date(2023, 12, 31),  # 만료됨
        version="1.0.0",
        content_hash="e" * 64,
        claim="대출 금리 계산 시 연이율을 월이율로 변환 5",
        parameter_refs=["param-rate"],
        calculator_refs=["test-calc-001"],
        verification_status=VerificationStatus.VERIFIED,
    )


@pytest.fixture
def sample_evidence_not_yet_effective():
    """테스트용 미발효 EvidenceRecord 생성 (아직 유효하지 않음)."""
    future_date = date.today() + timedelta(days=30)  # 30일 후
    return EvidenceRecord(
        evidence_id="ev-006",
        source_type=SourceType.REGULATION,
        source_url="https://example.com/regulation6",
        source_title="대출 금리 고시 6",
        publisher="금융위원회",
        retrieved_at=datetime.utcnow(),
        effective_from=date.today() + timedelta(days=30),  # 미래 날짜
        effective_to=None,
        version="1.0.0",
        content_hash="f" * 64,
        claim="대출 금리 계산 시 연이율을 월이율로 변환 6",
        parameter_refs=["param-rate"],
        calculator_refs=["test-calc-001"],
        verification_status=VerificationStatus.VERIFIED,
    )


class TestApprovalGate:
    """ApprovalGate 단독 테스트."""

    def test_fails_when_required_evidence_missing(self, sample_spec):
        """AT-01: 필수 Evidence 누락 시 FAIL."""
        # Given: requires_evidence=True인 Tier C, Evidence 빈 리스트
        spec = sample_spec
        spec.evidence = []  # 빈 리스트
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=EvidenceRegistry(),
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence required but spec.evidence is empty" in d for d in result.diagnostics)

    def test_fails_when_evidence_unverified(self, sample_spec, evidence_registry, sample_evidence_unverified):
        """AT-03: UNVERIFIED 상태 Evidence 시 FAIL."""
        # Given: UNVERIFIED 상태의 Evidence
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-002'})()]
        evidence_registry.add(sample_evidence_unverified)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence not VERIFIED" in d and "ev-002" in d for d in result.diagnostics)

    def test_passes_when_evidence_verified_and_valid(self, sample_spec, evidence_registry, sample_evidence_verified):
        """AT-04: VERIFIED이고 유효기간 내인 Evidence면 PASS."""
        # Given: VERIFIED이고 유효기간 내인 Evidence
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-001'})()]
        evidence_registry.add(sample_evidence_verified)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.PASS
        assert result.diagnostics == []

    def test_fails_when_evidence_stale(self, sample_spec, evidence_registry, sample_evidence_stale):
        """AT-05: STALE 상태 Evidence 시 FAIL."""
        # Given: STALE 상태 Evidence
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-003'})()]
        evidence_registry.add(sample_evidence_stale)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence not VERIFIED" in d and "ev-003" in d for d in result.diagnostics)

    def test_fails_when_evidence_conflict(self, sample_spec, evidence_registry, sample_evidence_conflict):
        """AT-06: CONFLICT 상태 Evidence 시 FAIL."""
        # Given: CONFLICT 상태 Evidence
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-004'})()]
        evidence_registry.add(sample_evidence_conflict)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence not VERIFIED" in d and "ev-004" in d for d in result.diagnostics)

    def test_fails_when_evidence_expired(self, sample_spec, evidence_registry, sample_evidence_expired):
        """AT-07: EXPIRED 상태 Evidence 시 FAIL."""
        # Given: 만료된 Evidence
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-005'})()]
        evidence_registry.add(sample_evidence_expired)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence expired or not yet effective" in d and "ev-005" in d for d in result.diagnostics)

    def test_fails_when_evidence_not_found(self, sample_spec, evidence_registry):
        """AT-08: Registry에 없는 Evidence ID 시 FAIL."""
        # Given: Registry에 없는 Evidence ID
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-999'})()]
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence not found: ev-999" in d for d in result.diagnostics)

    def test_fails_when_registry_missing(self, sample_spec):
        """AT-09: Evidence Registry 컨텍스트 누락 시 FAIL."""
        # Given: Evidence Registry 없음
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-001'})()]
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=None,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Registry/Spec 미제공" in d for d in result.diagnostics)

    def test_fails_when_spec_missing(self, evidence_registry):
        """AT-10: Calculator Spec 컨텍스트 누락 시 FAIL."""
        # Given: Calculator Spec 없음
        context = QualityGateContext(
            calculator_spec=None,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Registry/Spec 미제공" in d for d in result.diagnostics)

    def test_fails_when_evidence_not_yet_effective(self, sample_spec, evidence_registry, sample_evidence_not_yet_effective):
        """AT-11: 미발효 Evidence (effective_from > today) 시 FAIL."""
        # Given: 아직 유효하지 않은 Evidence (미래 날짜)
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-006'})()]
        evidence_registry.add(sample_evidence_not_yet_effective)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence expired or not yet effective" in d and "ev-006" in d for d in result.diagnostics)

    def test_fails_when_verified_but_expired(self, sample_spec, evidence_registry, sample_evidence_expired):
        """AT-12: VERIFIED이지만 만료된 Evidence 시 FAIL."""
        # Given: VERIFIED이지만 만료된 Evidence
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-005'})()]
        evidence_registry.add(sample_evidence_expired)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then
        assert result.status == GateStatus.FAIL
        assert any("Evidence expired or not yet effective" in d and "ev-005" in d for d in result.diagnostics)

    def test_evidence_gate_unverified_pass_vs_approval_gate_fail(self, sample_spec, evidence_registry, sample_evidence_unverified):
        """EvidenceGate는 UNVERIFIED를 통과시키나 ApprovalGate는 FAIL시킨다 (책임 분리 확인)."""
        # Given: UNVERIFIED Evidence
        spec = sample_spec
        spec.evidence = [type('EvidenceRef', (), {'evidence_id': 'ev-002'})()]
        evidence_registry.add(sample_evidence_unverified)
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        
        # EvidenceGate 실행
        from modules.factory.gates import EvidenceGate
        evidence_gate = EvidenceGate()
        evidence_result = evidence_gate.execute(QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        ))
        
        # ApprovalGate 실행
        approval_gate = ApprovalGate()
        approval_result = approval_gate.execute(QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        ))
        
        # EvidenceGate는 PASS (UNVERIFIED 통과)
        assert evidence_result.status == GateStatus.PASS
        # ApprovalGate는 FAIL (VERIFIED만 통과)
        assert approval_result.status == GateStatus.FAIL

    def test_non_required_evidence_empty_passes_when_tier_s_risk_low(self, sample_spec_tier_s_low, evidence_registry):
        """AT-02: 비필수 Evidence 누락 시 PASS (DR-02 정책: requires_evidence=False인 Tier/Risk에서 빈 Evidence 허용)."""
        # Given: Tier S, Risk LOW (requires_evidence=False), 빈 Evidence 리스트
        spec = sample_spec_tier_s_low
        spec.evidence = []
        
        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry,
        )
        gate = ApprovalGate()
        
        # When
        result = gate.execute(context)
        
        # Then: DR-02 정책에 따라 requires_evidence=False인 경우 빈 Evidence 허용
        assert result.status == GateStatus.PASS


if __name__ == "__main__":
    pytest.main([__file__, "-v"])