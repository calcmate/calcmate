# -*- coding: utf-8 -*-
"""
modules.factory.engine.adapters.mortgagemath_adapter — MortgageMath Adapter
 
CalcMate Engine Contract → mortgagemath 변환 계층.
"""

from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import mortgagemath as mm

from modules.factory.engine import (
    CalculationEngine,
    CalculationContext,
    CalculationResult,
    CalculationStatus,
    FailureCode,
    CalculationError,
)
from modules.factory.semantics import CalculationSemantics


class _TermInputError(ValueError):
    """대출 기간 입력이 유효한 상환 개월 수가 아님 (INVALID_INPUT)."""

    def __init__(self, field_name: str, user_message: str, diagnostic: str):
        super().__init__(diagnostic)
        self.field_name = field_name
        self.user_message = user_message
        self.diagnostic = diagnostic


def _term_months(inputs: dict[str, Any]) -> int:
    """기간 입력 → 상환 개월 수. term_months가 있으면 그것을, 없으면 term_years × 12를 쓴다.

    판단 기준은 연수의 정수 여부가 아니라 월 환산 결과가 유한한 양의 정수인지다(BD-05: 1/12년·0.5년·
    1.5년은 1·6·18개월로 유효, 1.1년(13.2개월)은 거부). int() 절삭으로 다른 기간으로 바꾸지 않는다.
    곱셈은 운영 생성기 JS(n = term_years * 12, Number.isInteger)와 같은 float 산술을 쓴다.
    기간 상한은 두지 않는다(미결정). 호출자가 term_months/term_years 존재를 먼저 확인한다."""
    field, factor = ("term_months", 1) if "term_months" in inputs else ("term_years", 12)
    unit_floor = "1개월" if field == "term_months" else "1년"
    try:
        months = float(inputs.get(field)) * factor
    except (TypeError, ValueError, OverflowError):
        raise _TermInputError(field, "대출 기간은 정수여야 합니다", f"{field} must be an integer") from None
    if months != months or months in (float("inf"), float("-inf")):        # NaN·Infinity
        raise _TermInputError(field, "대출 기간은 정수여야 합니다", f"{field} must be an integer")
    if months <= 0:
        raise _TermInputError(field, f"대출 기간은 {unit_floor} 이상이어야 합니다", f"{field} must be positive")
    if not months.is_integer():
        raise _TermInputError(field, "대출 기간은 정수 개월 수가 되어야 합니다(예: 1.1년 = 13.2개월은 불가)",
                              f"{field} must convert to a whole number of months (got {months!r} months)")
    return int(months)


def _normalize_annual_rate(raw: Any, unit: Any = None) -> Decimal:
    """annual_rate 입력을 percentage(%)로 정규화한다 (CQ-12 ADAPT item 2).

    mortgagemath는 annual_rate를 percentage(5 for 5%)로 받는다.
    CalcMate 입력은 percentage(5) 또는 decimal(0.05) 두 형태를 허용하며,
    decimal 입력은 percentage로 변환한다.

    - unit이 명시되면 그에 따른다:
      'decimal'/'fraction'/'decimal_fraction' → raw * 100
      'percent'/'percentage'/'%' (또는 None + 자동 감지) → 그대로
    - unit 미지정 시 percentage로 본다 (자동 변환 없음).
      작은 percentage(예: 0.5%)가 decimal로 오인되어 변환되는 것을 방지한다.
      decimal 입력은 annual_rate_unit='decimal'로 명시해야 한다.
    """
    d = Decimal(str(raw))
    u = None if unit is None else str(unit).strip().lower()
    if u in ("decimal", "fraction", "decimal_fraction", "rate_decimal", "decimal_percent"):
        return d * Decimal(100)
    if u in ("percent", "percentage", "%", "pct"):
        return d
    # 단위 미지정 시 percentage로 본다 (자동 변환 없음).
    # 작은 percentage(예: 0.5%)가 decimal로 오인되어 변환되는 것을 방지한다.
    # decimal 입력은 annual_rate_unit='decimal'로 명시해야 한다.
    return d


class MortgageMathAdapter(CalculationEngine):
    """mortgagemath를 CalcMate Engine Contract에 맞게 래핑."""

    @property
    def engine_name(self) -> str:
        return "mortgagemath"

    @property
    def engine_version(self) -> str:
        return mm.__version__

    def get_supported_features(self) -> list[str]:
        return [
            "amortization",
            "variable_rate",
            "interest_only",
            "recast",
            "payment_frequency",
            "compounding",
            "rounding_modes",
            "cent_precision",
        ]

    def validate_inputs(
        self,
        semantics: CalculationSemantics,
        inputs: dict[str, Any],
    ) -> tuple[bool, list[CalculationError]]:
        """입력값 사전 검증."""
        errors = []

        # 필수 입력 확인 (CalcMate 표준 형식 지원)
        # term_months 또는 term_years 중 하나는 있어야 함
        has_term_months = "term_months" in inputs
        has_term_years = "term_years" in inputs
        
        required = ["principal", "annual_rate"]
        for field in required:
            if field not in inputs:
                errors.append(CalculationError(
                    code=FailureCode.MISSING_PARAMETER,
                    user_message=f"필수 입력값 누락: {field}",
                    diagnostic=f"Missing required input: {field}",
                    field_name=field,
                ))
        
        if not has_term_months and not has_term_years:
            errors.append(CalculationError(
                code=FailureCode.MISSING_PARAMETER,
                user_message="대출 기간 필수 (term_months 또는 term_years)",
                diagnostic="Missing term_months or term_years",
                field_name="term_months",
            ))

        # 값 타입/범위 검증
        try:
            principal = Decimal(str(inputs.get("principal", 0)))
            if principal <= 0:
                errors.append(CalculationError(
                    code=FailureCode.INVALID_INPUT,
                    user_message="원금은 0보다 커야 합니다",
                    diagnostic="principal must be positive",
                    field_name="principal",
                ))
        except Exception:
            errors.append(CalculationError(
                code=FailureCode.INVALID_INPUT,
                user_message="원금은 숫자여야 합니다",
                diagnostic="principal must be a valid number",
                field_name="principal",
            ))

        try:
            _rate_unit = inputs.get("annual_rate_unit", inputs.get("rate_unit"))
            rate = _normalize_annual_rate(inputs.get("annual_rate", 0), _rate_unit)
            # annual_rate는 내부적으로 percentage(5 for 5%)로 정규화한다 (CalcMate 표준).
            # decimal(0.05) 입력도 percentage로 변환하여 허용한다 (CQ-12 ADAPT item 2).
            if rate < 0 or rate > 100:
                errors.append(CalculationError(
                    code=FailureCode.INVALID_INPUT,
                    user_message="연이율은 0~100 사이여야 합니다 (예: 5.0 = 5%, 0.05 = 5%)",
                    diagnostic="annual_rate must be between 0 and 100 (after normalization)",
                    field_name="annual_rate",
                ))
        except Exception:
            errors.append(CalculationError(
                code=FailureCode.INVALID_INPUT,
                user_message="연이율은 숫자여야 합니다",
                diagnostic="annual_rate must be a valid number",
                field_name="annual_rate",
            ))

        # term_months 또는 term_years 검증 — 월 환산 결과가 양의 정수인지(int() 절삭 없음, _term_months 참고)
        if has_term_months or has_term_years:
            try:
                _term_months(inputs)
            except _TermInputError as e:
                errors.append(CalculationError(
                    code=FailureCode.INVALID_INPUT,
                    user_message=e.user_message,
                    diagnostic=e.diagnostic,
                    field_name=e.field_name,
                ))

        return len(errors) == 0, errors

    def calculate(
        self,
        semantics: CalculationSemantics,
        inputs: dict[str, Any],
        context: CalculationContext,
        parameters: dict[str, Any],
        evidence: dict[str, Any],
    ) -> CalculationResult:
        """mortgagemath로 대출 상환 계산 실행."""
        import time
        start_time = time.perf_counter()

        try:
            # 입력 파싱 (CalcMate 표준 형식 지원)
            principal = Decimal(str(inputs["principal"]))
            _rate_unit = inputs.get("annual_rate_unit", inputs.get("rate_unit"))
            annual_rate_percent = _normalize_annual_rate(inputs["annual_rate"], _rate_unit)

            # term_months 또는 term_years 처리
            if "term_months" not in inputs and "term_years" not in inputs:
                raise ValueError("term_months 또는 term_years 필요")
            term_months = _term_months(inputs)   # 비정수 개월은 _TermInputError → INVALID_INPUT(아래)

            # annual_rate를 percentage(5 for 5%)로 정규화 - mortgagemath도 percentage 사용
            # decimal(0.05) 입력은 percentage(5)로 변환된다 (CQ-12 ADAPT item 2).
            annual_rate_decimal = annual_rate_percent

            # 선택적 입력 (기본값 사용)
            payment_frequency_str = inputs.get("payment_frequency", "monthly").lower()
            compounding_str = inputs.get("compounding", "monthly").lower()
            currency_unit_str = inputs.get("currency_unit", "0.01")
            day_count_str = inputs.get("day_count", "30/360")
            # ADAPT (CQ-12): semantics.rounding이 있으면 이를 우선 적용한다.
            # 없으면 입력값(payment_rounding/interest_rounding)을 사용한다(기존 계약).
            _sem_rounding = getattr(semantics, "rounding", None)
            _sem_mode = getattr(_sem_rounding, "mode", None) if _sem_rounding is not None else None
            if _sem_mode is not None:
                _mm_mode = self._map_semantics_rounding_mode(_sem_mode)
                payment_rounding_str = _mm_mode.name if _mm_mode is not None else inputs.get("payment_rounding", "ROUND_HALF_UP")
                interest_rounding_str = _mm_mode.name if _mm_mode is not None else inputs.get("interest_rounding", "ROUND_HALF_UP")
            else:
                payment_rounding_str = inputs.get("payment_rounding", "ROUND_HALF_UP")
                interest_rounding_str = inputs.get("interest_rounding", "ROUND_HALF_UP")
            balance_tracking_str = inputs.get("balance_tracking", "ROUND_EACH")
            interest_only_months = int(inputs.get("interest_only_months", 0))
            fee_per_period = Decimal(str(inputs.get("fee_per_period", "0")))

            # Enum 매핑
            payment_frequency = self._map_payment_frequency(payment_frequency_str)
            compounding = self._map_compounding(compounding_str)
            currency_unit = Decimal(currency_unit_str)
            day_count = self._map_day_count(day_count_str)
            payment_rounding = self._map_payment_rounding(payment_rounding_str)
            interest_rounding = self._map_payment_rounding(interest_rounding_str)
            balance_tracking = self._map_balance_tracking(balance_tracking_str)

            # LoanParams 생성
            loan_params = mm.LoanParams(
                principal=principal,
                annual_rate=annual_rate_decimal,
                term_months=term_months,
                compounding=compounding,
                payment_frequency=payment_frequency,
                currency_unit=currency_unit,
                day_count=day_count,
                payment_rounding=payment_rounding,
                interest_rounding=interest_rounding,
                balance_tracking=balance_tracking,
                interest_only_months=interest_only_months,
                fee_per_period=fee_per_period,
            )

            # 월납입금 계산
            payment = mm.periodic_payment(loan_params)

            # 상환 스케줄 생성
            schedule_raw = mm.amortization_schedule(loan_params)

            # 스케줄 변환 (첫 번째 행은 0번 초기값이므로 제외)
            schedule = []
            for inst in schedule_raw[1:]:  # row 0은 초기값
                schedule.append({
                    "period": inst.number,
                    "payment": float(inst.payment),
                    "principal": float(inst.principal),
                    "interest": float(inst.interest),
                    "balance": float(inst.balance),
                    "fee": float(inst.fee),
                    "total_interest": float(inst.total_interest),
                })

            # 총 납입액 = 월납입금 * 상환횟수 (원금+이자 모두 포함)
            total_payment = float(payment * term_months)

            # 총 이자 = 총 납입액 − 원금 (CQ-12 TP-B: 유도값, 별도 반올림 없음)
            total_interest = total_payment - float(principal)

            execution_time_ms = (time.perf_counter() - start_time) * 1000

            return CalculationResult(
                status=CalculationStatus.SUCCESS,
                outputs={
                    "monthly_payment": float(payment),
                    "total_interest": total_interest,
                    "total_payment": total_payment,
                },
                schedule=schedule,
                diagnostics=[
                    f"mortgagemath {mm.__version__} calculation completed",
                    f"currency_unit: {currency_unit}",
                    f"compounding: {compounding_str}",
                    f"payment_frequency: {payment_frequency_str}",
                ],
                parameters_used={
                    "principal": str(principal),
                    "annual_rate": str(annual_rate_percent),
                    "term_months": str(term_months),
                },
                evidence_used=list(evidence.keys()) if evidence else [],
                engine_version=self.engine_version,
                semantics_version=semantics.version,
                execution_time_ms=execution_time_ms,
                errors=[],
            )

        except _TermInputError as e:
            execution_time_ms = (time.perf_counter() - start_time) * 1000
            return CalculationResult(
                status=CalculationStatus.FAILURE,
                outputs={},
                schedule=[],
                diagnostics=[f"invalid term: {e.diagnostic}"],
                parameters_used={},
                evidence_used=[],
                engine_version=self.engine_version,
                semantics_version=semantics.version,
                execution_time_ms=execution_time_ms,
                errors=[CalculationError(
                    code=FailureCode.INVALID_INPUT,
                    user_message=e.user_message,
                    diagnostic=e.diagnostic,
                    field_name=e.field_name,
                )],
            )

        except Exception as e:
            execution_time_ms = (time.perf_counter() - start_time) * 1000
            return CalculationResult(
                status=CalculationStatus.FAILURE,
                outputs={},
                schedule=[],
                diagnostics=[f"mortgagemath error: {e}"],
                parameters_used={},
                evidence_used=[],
                engine_version=self.engine_version,
                semantics_version=semantics.version,
                execution_time_ms=execution_time_ms,
                errors=[CalculationError(
                    code=FailureCode.CALCULATION_ERROR,
                    user_message="대출 계산 중 오류가 발생했습니다",
                    diagnostic=str(e),
                )],
            )

    # Enum 매핑 헬퍼 메서드들
    def _map_payment_frequency(self, value: str) -> mm.PaymentFrequency:
        mapping = {
            "monthly": mm.PaymentFrequency.MONTHLY,
            "semi_monthly": mm.PaymentFrequency.SEMI_MONTHLY,
            "biweekly": mm.PaymentFrequency.BIWEEKLY,
            "weekly": mm.PaymentFrequency.WEEKLY,
            "quarterly": mm.PaymentFrequency.QUARTERLY,
            "annual": mm.PaymentFrequency.ANNUAL,
        }
        return mapping.get(value, mm.PaymentFrequency.MONTHLY)

    def _map_compounding(self, value: str) -> mm.Compounding:
        mapping = {
            "monthly": mm.Compounding.MONTHLY,
            "semi_annual": mm.Compounding.SEMI_ANNUAL,
            "annual": mm.Compounding.ANNUAL,
        }
        return mapping.get(value, mm.Compounding.MONTHLY)

    def _map_day_count(self, value: str) -> mm.DayCount:
        mapping = {
            "30/360": mm.DayCount.THIRTY_360,
            "actual/360": mm.DayCount.ACTUAL_360,
        }
        return mapping.get(value, mm.DayCount.THIRTY_360)

    def _map_payment_rounding(self, value: str) -> mm.PaymentRounding:
        # 키를 mortgagemath enum 이름(대문자)과 같게 두고 입력을 대문자로 맞춘다(대소문자 무관).
        # 이전에는 소문자 키를 대문자 입력으로 찾아 지정한 모드가 항상 무시됐다.
        # 알 수 없는 값은 기존 계약대로 ROUND_HALF_UP(기본값)으로 처리한다.
        mapping = {
            "ROUND_UP": mm.PaymentRounding.ROUND_UP,
            "ROUND_DOWN": mm.PaymentRounding.ROUND_DOWN,
            "ROUND_HALF_UP": mm.PaymentRounding.ROUND_HALF_UP,
            "ROUND_HALF_EVEN": mm.PaymentRounding.ROUND_HALF_EVEN,
        }
        return mapping.get(value.upper(), mm.PaymentRounding.ROUND_HALF_UP)

    def _map_semantics_rounding_mode(self, mode) -> "mm.PaymentRounding | None":
        """CalculationSemantics.RoundingMode → mortgagemath.PaymentRounding 매핑 (CQ-12 ADAPT).

        mortgagemath가 지원하지 않는 모드(HALF_DOWN)는 가장 가까운 HALF_UP으로 처리한다.
        알 수 없는 값은 None을 반환하여 호출자가 입력값 기반으로 폴백한다.
        """
        try:
            value = mode.value if hasattr(mode, "value") else str(mode)
        except Exception:
            return None
        table = {
            "HALF_UP": mm.PaymentRounding.ROUND_HALF_UP,
            "HALF_EVEN": mm.PaymentRounding.ROUND_HALF_EVEN,
            "HALF_DOWN": mm.PaymentRounding.ROUND_HALF_UP,
            "UP": mm.PaymentRounding.ROUND_UP,
            "DOWN": mm.PaymentRounding.ROUND_DOWN,
            "CEILING": mm.PaymentRounding.ROUND_UP,
            "FLOOR": mm.PaymentRounding.ROUND_DOWN,
        }
        return table.get(str(value).upper())

    def _map_balance_tracking(self, value: str) -> mm.BalanceTracking:
        mapping = {
            "round_each": mm.BalanceTracking.ROUND_EACH,
            "carry_precision": mm.BalanceTracking.CARRY_PRECISION,
        }
        return mapping.get(value.lower(), mm.BalanceTracking.ROUND_EACH)


# EngineFactory 등록용
def register_mortgagemath_adapter():
    from modules.factory.engine import EngineFactory
    EngineFactory.register_adapter("mortgagemath", MortgageMathAdapter)


if __name__ == "__main__":
    # 간단 테스트
    adapter = MortgageMathAdapter()
    print(f"Engine: {adapter.engine_name} v{adapter.engine_version}")
    print(f"Features: {adapter.get_supported_features()}")

    from modules.factory.semantics import CalculationSemantics
    sem = CalculationSemantics(calculator_id="test", version="1.0.0")
    ctx = CalculationContext()

    # 테스트 입력
    inputs = {
        "principal": "300000000",
        "annual_rate": "0.05",
        "term_months": "360",
    }

    valid, errors = adapter.validate_inputs(sem, inputs)
    print(f"Validation: {valid}, errors: {errors}")

    result = adapter.calculate(sem, inputs, ctx, {}, {})
    print(f"Status: {result.status}")
    print(f"Outputs: {result.outputs}")
    print(f"Schedule rows: {len(result.schedule)}")
    if result.schedule:
        print(f"First: {result.schedule[0]}")
        print(f"Last: {result.schedule[-1]}")