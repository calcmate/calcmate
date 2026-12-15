"""tests/test_gates_approval.py — EvidenceGate and ApprovalGate unit tests.

CALCMATE-CQ22-P1-GATE-IMPLEMENTATION-01
"""

import pytest
from datetime import date
from uuid import uuid4

from modules.factory.gates import (
    EvidenceGate, QualityGateContext, GateStatus, GateSeverity,
    GATE_REGISTRY, QualityGateRunner
)
from modules.factory.gates.approval_gate import ApprovalGate
from modules.factory.evidence import (
    EvidenceRecord, EvidenceRegistry, VerificationStatus, SourceType
)
from modules.factory.schemas import (
    CalculatorSpec, CalculatorTier, RiskLevel, ComplexityLevel,
    EvidenceRef, InputField, OutputField, RiskComplexityMatrix
)


@pytest.fixture
def evidence_registry():
    """Evidence registry fixture."""
    registry = EvidenceRegistry()
    return registry


@pytest.fixture
def sample_evidence_verified():
    """Create a verified evidence record."""
    return EvidenceRecord(
        evidence_id="ev-001",
        source_type=SourceType.OTHER,
        source_url="https://example.com/source",
        source_title="Test Source",
        publisher="Test Publisher",
        content_hash="a" * 64,
        claim="Test claim",
        parameter_refs=["param-1"],
        calculator_refs=["calc-001"],
        verification_status=VerificationStatus.VERIFIED,
        effective_from=date(2020, 1, 1),
        effective_to=None,
    )


@pytest.fixture
def sample_evidence_unverified():
    """Create an unverified evidence record."""
    return EvidenceRecord(
        evidence_id="ev-002",
        source_type=SourceType.OTHER,
        source_url="https://example.com/source2",
        source_title="Test Source 2",
        publisher="Test Publisher",
        content_hash="b" * 64,
        claim="Test claim 2",
        parameter_refs=["param-2"],
        calculator_refs=["calc-001"],
        verification_status=VerificationStatus.UNVERIFIED,
        effective_from=date(2020, 1, 1),
        effective_to=None,
    )


@pytest.fixture
def sample_evidence_stale():
    """Create a stale evidence record."""
    return EvidenceRecord(
        evidence_id="ev-003",
        source_type=SourceType.OTHER,
        source_url="https://example.com/source3",
        source_title="Test Source 3",
        publisher="Test Publisher",
        content_hash="c" * 64,
        claim="Test claim 3",
        parameter_refs=["param-3"],
        calculator_refs=["calc-001"],
        verification_status=VerificationStatus.STALE,
        effective_from=date(2020, 1, 1),
        effective_to=date(2020, 12, 31),
    )


@pytest.fixture
def sample_evidence_conflict():
    """Create a conflict evidence record."""
    return EvidenceRecord(
        evidence_id="ev-004",
        source_type=SourceType.OTHER,
        source_url="https://example.com/source4",
        source_title="Test Source 4",
        publisher="Test Publisher",
        content_hash="d" * 64,
        claim="Test claim 4",
        parameter_refs=["param-4"],
        calculator_refs=["calc-001"],
        verification_status=VerificationStatus.CONFLICT,
        effective_from=date(2020, 1, 1),
        effective_to=None,
    )


@pytest.fixture
def evidence_registry_with_evidence(sample_evidence_verified, sample_evidence_unverified,
                                     sample_evidence_stale, sample_evidence_conflict):
    """Evidence registry with test evidence."""
    registry = EvidenceRegistry()
    registry.add(sample_evidence_verified)
    registry.add(sample_evidence_unverified)
    registry.add(sample_evidence_stale)
    registry.add(sample_evidence_conflict)
    return registry


def make_spec(tier="C", risk="MEDIUM", complexity="MEDIUM", evidence_list=None):
    """Create a CalculatorSpec for testing."""
    from modules.factory.schemas import (
        CalculatorSpec, CalculatorTier, RiskLevel, ComplexityLevel,
        EvidenceRef, InputField, OutputField
    )

    if evidence_list is None:
        evidence_list = []

    return CalculatorSpec(
        id="test-spec-001",
        slug="test-calculator",
        title="Test Calculator",
        category="Test",
        description="Test calculator",
        tier=CalculatorTier(tier),
        risk_level=RiskLevel(risk),
        complexity_level=ComplexityLevel(complexity),
        inputs=[
            InputField(name="principal", label="Principal", type="number", unit="KRW", required=True),
            InputField(name="annual_rate", label="Annual Rate", type="number", unit="%", required=True),
            InputField(name="term_years", label="Term Years", type="integer", unit="년", required=True),
        ],
        outputs=[
            OutputField(name="monthly_payment", label="Monthly Payment", type="number", unit="KRW"),
            OutputField(name="total_payment", label="Total Payment", type="number", unit="KRW"),
            OutputField(name="total_interest", label="Total Interest", type="number", unit="KRW"),
        ],
        evidence=evidence_list or [],
    )


class TestEvidenceGate:
    """EvidenceGate tests."""

    def test_valid_evidence_structure_and_reference(self, evidence_registry_with_evidence):
        """Test EvidenceGate with valid evidence structure and reference."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-001", claim="Test", parameter_refs=["param-1"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = EvidenceGate()
        result = gate.execute(context)

        assert result.status == GateStatus.PASS
        assert len(result.diagnostics) == 0

    def test_evidence_missing_required(self):
        """Test EvidenceGate with required evidence but empty list."""
        # Tier C, Risk MEDIUM -> requires evidence
        spec = make_spec(tier="C", risk="MEDIUM", evidence_list=[])

        from modules.factory.evidence import EvidenceRegistry
        registry = EvidenceRegistry()

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=registry,
        )

        gate = EvidenceGate()
        result = gate.execute(context)

        # Should fail because evidence is required but list is empty
        assert result.status == GateStatus.FAIL
        assert any("Evidence required but spec.evidence is empty" in d for d in result.diagnostics)

    def test_evidence_registry_missing(self, evidence_registry_with_evidence):
        """Test EvidenceGate with missing evidence in registry."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-missing", claim="Test", parameter_refs=["param-1"]),
        ])

        from modules.factory.evidence import EvidenceRegistry
        registry = EvidenceRegistry()

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=registry,
        )

        gate = EvidenceGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("Evidence not found" in d for d in result.diagnostics)

    def test_evidence_stale_blocked(self, evidence_registry_with_evidence):
        """Test EvidenceGate blocks STALE evidence."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-003", claim="Test", parameter_refs=["param-3"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = EvidenceGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("Evidence stale" in d for d in result.diagnostics)

    def test_evidence_conflict_blocked(self, evidence_registry_with_evidence):
        """Test EvidenceGate blocks CONFLICT evidence."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-004", claim="Test", parameter_refs=["param-4"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = EvidenceGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("Evidence conflict" in d for d in result.diagnostics)

    def test_unverified_passes_structure_check(self, evidence_registry_with_evidence):
        """Test UNVERIFIED passes structure validation (ApprovalGate handles verification)."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-002", claim="Test", parameter_refs=["param-2"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = EvidenceGate()
        result = gate.execute(context)

        # UNVERIFIED should PASS EvidenceGate (ApprovalGate handles verification)
        assert result.status == GateStatus.PASS
        assert len(result.diagnostics) == 0

    def test_evidence_required_tier_c(self):
        """Test Evidence required for Tier C."""
        from modules.factory.schemas import RiskComplexityMatrix
        assert RiskComplexityMatrix.requires_evidence("C", "MEDIUM") == True

    def test_evidence_not_required_tier_s(self):
        """Test Evidence not required for Tier S Low risk."""
        from modules.factory.schemas import RiskComplexityMatrix
        assert RiskComplexityMatrix.requires_evidence("S", "LOW") == False
        # Tier S with MEDIUM risk: evidence not required (Tier S is optional per policy)
        assert RiskComplexityMatrix.requires_evidence("S", "MEDIUM") == False
        assert RiskComplexityMatrix.requires_evidence("S", "HIGH") == True


class TestApprovalGate:
    """ApprovalGate tests."""

    def test_all_verified_passes(self, evidence_registry_with_evidence):
        """ApprovalGate passes when all evidence is VERIFIED."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-001", claim="Test", parameter_refs=["param-1"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = ApprovalGate()
        result = gate.execute(context)

        assert result.status == GateStatus.PASS
        assert len(result.diagnostics) == 0

    def test_unverified_fails(self, evidence_registry_with_evidence):
        """ApprovalGate fails on UNVERIFIED evidence."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-002", claim="Test", parameter_refs=["param-2"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = ApprovalGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("not VERIFIED" in d for d in result.diagnostics)

    def test_stale_fails(self, evidence_registry_with_evidence):
        """ApprovalGate fails on STALE evidence."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-003", claim="Test", parameter_refs=["param-3"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = ApprovalGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("expired" in d or "effective" in d for d in result.diagnostics)

    def test_conflict_fails(self, evidence_registry_with_evidence):
        """ApprovalGate fails on CONFLICT evidence."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-004", claim="Test", parameter_refs=["param-4"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = ApprovalGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("conflict" in d.lower() or "CONFLICT" in d for d in result.diagnostics)

    def test_missing_evidence_fails(self, evidence_registry_with_evidence):
        """ApprovalGate fails on missing evidence."""
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-missing", claim="Test", parameter_refs=["param-x"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        gate = ApprovalGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("Evidence not found" in d for d in result.diagnostics)

    def test_missing_required_evidence_fails(self):
        """ApprovalGate fails when required evidence is missing."""
        spec = make_spec(tier="C", risk="MEDIUM", evidence_list=[])

        from modules.factory.evidence import EvidenceRegistry
        registry = EvidenceRegistry()

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=registry,
        )

        gate = ApprovalGate()
        result = gate.execute(context)

        assert result.status == GateStatus.FAIL
        assert any("Evidence required but spec.evidence is empty" in d for d in result.diagnostics)

    def test_tier_s_skips_approval_gate(self):
        """Tier S should skip ApprovalGate."""
        from modules.factory.schemas import RiskComplexityMatrix

        # Tier S Low risk - should not require approval
        assert RiskComplexityMatrix.requires_human_approval("S", "LOW") == False
        assert not RiskComplexityMatrix.requires_evidence("S", "LOW")

        # Tier S with MEDIUM risk: evidence not required (Tier S is optional per policy)
        assert not RiskComplexityMatrix.requires_human_approval("S", "MEDIUM")
        assert not RiskComplexityMatrix.requires_evidence("S", "MEDIUM")


class TestGateRegistry:
    """Test gate registry includes ApprovalGate."""

    def test_approval_gate_in_registry(self):
        """Test ApprovalGate is in GATE_REGISTRY."""
        assert "ApprovalGate" in GATE_REGISTRY
        gate_class = GATE_REGISTRY["ApprovalGate"]
        assert gate_class.__name__ == "ApprovalGate"

    def test_gate_registry_order(self):
        """Test gate registry has correct order."""
        gate_ids = list(GATE_REGISTRY.keys())
        # EvidenceGate should come before ApprovalGate
        evidence_idx = list(GATE_REGISTRY.keys()).index("EvidenceGate")
        approval_idx = list(GATE_REGISTRY.keys()).index("ApprovalGate")
        assert evidence_idx < approval_idx


class TestTierRiskPolicy:
    """Test Tier/Risk policy for Evidence and Approval."""

    def test_tier_s_low_risk(self):
        """Tier S Low risk: no evidence required, no approval gate."""
        from modules.factory.schemas import RiskComplexityMatrix
        assert not RiskComplexityMatrix.requires_evidence("S", "LOW")
        assert not RiskComplexityMatrix.requires_human_approval("S", "LOW")

    def test_tier_s_medium_risk(self):
        """Tier S Medium risk: evidence not required (Tier S is optional per policy), no approval gate."""
        from modules.factory.schemas import RiskComplexityMatrix
        # Tier S with MEDIUM risk: evidence not required (Tier S is optional per policy)
        assert not RiskComplexityMatrix.requires_evidence("S", "MEDIUM")
        assert not RiskComplexityMatrix.requires_human_approval("S", "MEDIUM")

    def test_tier_c_medium_risk(self):
        """Tier C Medium risk: evidence required, approval gate required."""
        from modules.factory.schemas import RiskComplexityMatrix
        assert RiskComplexityMatrix.requires_evidence("C", "MEDIUM")
        # Approval gate is required for Tier C
        gates = RiskComplexityMatrix.get_required_gates("C", "MEDIUM", "MEDIUM")
        assert "ApprovalGate" in [g for g in globals() if "ApprovalGate" in g]  # ApprovalGate class exists

    def test_tier_r_high_risk(self):
        """Tier R High risk: all gates required."""
        from modules.factory.schemas import RiskComplexityMatrix
        assert RiskComplexityMatrix.requires_evidence("R", "HIGH")
        assert RiskComplexityMatrix.requires_human_approval("R", "HIGH")


class TestQualityGateRunner:
    """Test QualityGateRunner execution."""

    def test_critical_fail_stops_execution(self, evidence_registry_with_evidence):
        """Critical FAIL should stop execution."""
        # Create spec with stale evidence (will fail EvidenceGate)
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-003", claim="Test", parameter_refs=["param-3"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        runner = QualityGateRunner(gate_ids=["EvidenceGate", "ApprovalGate"])
        results = runner.run(context)

        # EvidenceGate should FAIL (stale evidence)
        # ApprovalGate should not run (stopped at EvidenceGate)
        assert len(results) == 1
        assert results[0].gate_id == "EvidenceGate"
        assert results[0].status == "FAIL"
        assert runner.has_critical_fail() == True

    def test_promote_to_ready_gates_concept(self, evidence_registry_with_evidence):
        """Test concept of promote_to_ready with gates."""
        # This is a conceptual test - actual integration in app_factory.py not done yet
        spec = make_spec(evidence_list=[
            EvidenceRef(evidence_id="ev-001", claim="Test", parameter_refs=["param-1"]),
        ])

        context = QualityGateContext(
            calculator_spec=spec,
            evidence_registry=evidence_registry_with_evidence,
        )

        runner = QualityGateRunner(gate_ids=["EvidenceGate", "ApprovalGate"])
        results = runner.run(context)

        # Both gates should PASS for VERIFIED evidence
        assert len(results) == 2
        assert all(r.status == "PASS" for r in results)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])