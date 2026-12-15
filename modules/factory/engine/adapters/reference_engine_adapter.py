# -*- coding: utf-8 -*-
"""
modules.factory.engine.adapters.reference_engine_adapter — Reference Engine Contract Adapter

CalculatorSpec → Reference Engine → CalculationResult 계약 연결 어댑터.
기존 MortgageMathAdapter를 감싸고 Spec 검증, RoundingPolicyRef 변환,
ResultContract 검증, Parity 연결을 수행.
"""

from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from typing import Any

from modules.factory.engine import (
    CalculationEngine,
    CalculationContext,
    CalculationResult,
    CalculationStatus,
    FailureCode,
    CalculationError,
)
from modules.factory.schemas.calculator_spec import (
    CalculatorSpec,
    ToleranceConfig,
    RoundingPolicyRef,
    ResultContract,
    validate_spec,
)
from modules.factory.semantics import (
    CalculationSemantics,
    RoundingPolicy,
    RoundingMode,
)
from modules.factory.engine.adapters import MortgageMathAdapter


@dataclass
class ReferenceEngineConfig:
    """Reference Engine 어댑터 설정."""
    adapter_name: str = "mortgagemath"
    strict_spec_validation: bool = True
    strict_output_validation: bool = True
    # GT6~GT8 격리 유지
    respect_quarantine: bool = True


class ReferenceEngineAdapter(CalculationEngine):
    """Reference Engine 계약 어댑터.
    
    책임:
    1. Spec 검증 (validate_spec)
    2. RoundingPolicyRef → RoundingPolicy 변환
    3. 기존 Reference Engine (MortgageMathAdapter) 호출
    4. ResultContract에 따른 출력 검증
    4. CalculationResult 계약 준수
    """

    def __init__(self, config: ReferenceEngineConfig | None = None):
        self.config = config or ReferenceEngineConfig()
        self._engine = MortgageMathAdapter()

    @property
    def engine_name(self) -> str:
        return f"reference({self._engine.engine_name})"

    @property
    def engine_version(self) -> str:
        return self._engine.engine_version

    def get_supported_features(self) -> list[str]:
        return self._engine.get_supported_features()

    def _convert_rounding_policy(self, ref: RoundingPolicyRef) -> RoundingPolicy:
        """RoundingPolicyRef → Semantics.RoundingPolicy 변환."""
        try:
            mode = RoundingMode(ref.mode)
        except ValueError:
            raise ValueError(f"Unsupported rounding mode: {ref.mode}. Supported: {[m.value for m in RoundingMode]}")
        
        return RoundingPolicy(
            mode=mode,
            precision=ref.precision,
            apply_to=list(ref.apply_to) if ref.apply_to else [],
        )

    def _validate_spec_contract(self, spec: CalculatorSpec) -> tuple[bool, list[CalculationError]]:
        """CalculatorSpec 계약 검증."""
        valid, errors = validate_spec(spec)
        if not valid:
            return False, [
                CalculationError(
                    code=FailureCode.INVALID_INPUT,
                    user_message=f"Spec 검증 실패: {e}",
                    diagnostic=f"Spec validation error: {e}",
                ) for e in errors
            ]
        return True, []

    def _validate_result_contract(self, spec: CalculatorSpec, result: CalculationResult) -> tuple[bool, list[CalculationError]]:
        """ResultContract에 따른 출력 검증."""
        errors = []
        contract = spec.result_contract
        
        # 필수 출력 확인
        for required_field in contract.required_outputs:
            if required_field not in result.outputs:
                errors.append(CalculationError(
                    code=FailureCode.MISSING_PARAMETER,
                    user_message=f"필수 출력 필드 누락: {required_field}",
                    diagnostic=f"ResultContract required_output '{required_field}' missing from engine outputs",
                    field_name=required_field,
                ))
        
        # 선택 출력은 누락되어도 정상
        # (contract.optional_outputs는 검증하지 않음)
        
        # 상태 필드 확인
        if contract.include_status and not result.status:
            errors.append(CalculationError(
                code=FailureCode.CALCULATION_ERROR,
                user_message="계산 결과 상태 누락",
                diagnostic="ResultContract.include_status=True but result.status is empty",
            ))
        
        return len(errors) == 0, errors

    def _apply_rounding_to_outputs(self, spec: CalculatorSpec, outputs: dict[str, Any]) -> dict[str, Any]:
        """Spec.rounding 정책을 출력에 적용."""
        if not spec.rounding or spec.rounding.precision < 0:
            return outputs
        
        policy = self._convert_rounding_policy(spec.rounding)
        result = {}
        for key, value in outputs.items():
            if isinstance(value, (int, float)):
                result[key] = policy.round_value(float(value), key)
            else:
                result[key] = value
        return result

    def validate_inputs(
        self,
        semantics: CalculationSemantics,
        inputs: dict[str, Any],
    ) -> tuple[bool, list[CalculationError]]:
        """입력값 사전 검증 (Spec 계약 포함)."""
        # 1. Spec 검증
        if hasattr(semantics, 'spec') and semantics.spec:
            valid, errors = self._validate_spec_contract(semantics.spec)
            if not valid:
                return False, errors
        
        # 2. 기존 엔진 검증
        return self._engine.validate_inputs(semantics, inputs)

    def calculate(
        self,
        semantics: CalculationSemantics,
        inputs: dict[str, Any],
        context: CalculationContext,
        parameters: dict[str, Any],
        evidence: dict[str, Any],
    ) -> CalculationResult:
        """Spec → Engine → ResultContract 경로 실행."""
        
        # 1. Spec 검증
        if hasattr(semantics, 'spec') and semantics.spec:
            spec = semantics.spec
            valid, errors = self._validate_spec_contract(spec)
            if not valid:
                return CalculationResult(
                    status=CalculationStatus.FAILURE,
                    outputs={},
                    schedule=[],
                    diagnostics=[],
                    parameters_used={},
                    evidence_used=[],
                    engine_version=self.engine_version,
                    semantics_version=semantics.version,
                    execution_time_ms=0.0,
                    errors=errors,
                )
        else:
            spec = None
        
        # 2. 기존 Reference Engine 호출
        result = self._engine.calculate(semantics, inputs, context, parameters, evidence)
        
        # 3. 엔진 실패 시 그대로 반환 (오류 위장하지 않음)
        if not result.is_success():
            return result
        
        # 4. RoundingPolicy 적용 (Spec에 정의된 경우)
        if spec and spec.rounding:
            result.outputs = self._apply_rounding_to_outputs(spec, result.outputs)
            result.diagnostics.append(f"Applied rounding: {spec.rounding.mode} precision {spec.rounding.precision}")
        
        # 5. ResultContract 검증
        if spec:
            valid, errors = self._validate_result_contract(spec, result)
            if not valid:
                return CalculationResult(
                    status=CalculationStatus.FAILURE,
                    outputs={},
                    schedule=[],
                    diagnostics=result.diagnostics,
                    parameters_used=result.parameters_used,
                    evidence_used=result.evidence_used,
                    engine_version=result.engine_version,
                    semantics_version=result.semantics_version,
                    execution_time_ms=result.execution_time_ms,
                    errors=errors,
                )
        
        return result


# EngineFactory 등록용
def register_reference_engine_adapter():
    from modules.factory.engine import EngineFactory
    EngineFactory.register_adapter("reference", ReferenceEngineAdapter)


if __name__ == "__main__":
    # 간단 테스트
    from modules.factory.semantics import CalculationSemantics
    from modules.factory.schemas.calculator_spec import CalculatorSpec, InputField, OutputField
    
    adapter = ReferenceEngineAdapter()
    print(f"Engine: {adapter.engine_name} v{adapter.engine_version}")
    print(f"Features: {adapter.get_supported_features()}")
    
    # 테스트 Spec 생성
    spec = CalculatorSpec(
        slug="loan-repayment-test",
        title="Test Loan Calculator",
        category="finance",
        tier="C",
        inputs=[
            InputField(name="principal", label="원금", type="number", unit="KRW", required=True),
            InputField(name="annual_rate", label="연이율", type="number", unit="%", required=True),
            InputField(name="term_months", label="상환개월수", type="integer", required=True),
        ],
        outputs=[
            OutputField(name="monthly_payment", label="월납입금", type="number", unit="KRW"),
            OutputField(name="total_interest", label="총이자", type="number", unit="KRW"),
            OutputField(name="total_payment", label="총납입액", type="number", unit="KRW"),
        ],
        result_contract=ResultContract(
            required_outputs=["monthly_payment", "total_interest", "total_payment"],
        ),
        rounding=RoundingPolicyRef(mode="HALF_UP", precision=0, apply_to=["monthly_payment"]),
    )
    
    sem = CalculationSemantics(calculator_id="loan-repayment-test", version="1.0.0", spec=spec)
    ctx = CalculationContext()
    
    inputs = {
        "principal": "300000000",
        "annual_rate": "0.05",
        "term_months": "360",
    }
    
    # 입력 검증
    valid, errors = adapter.validate_inputs(sem, inputs)
    print(f"Validation: {valid}, errors: {errors}")
    
    # 계산 실행
    result = adapter.calculate(sem, inputs, ctx, {}, {})
    print(f"Status: {result.status}")
    print(f"Outputs: {result.outputs}")
    print(f"Diagnostics: {result.diagnostics}")
    print(f"Errors: {result.errors}")