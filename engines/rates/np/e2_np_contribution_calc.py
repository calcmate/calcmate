"""국민연금 사업장가입자 월 기여금 계산 (fail-closed).

Scope of this unit (approved 2026-12-13): compute the monthly employee
contribution for a billing month (귀속 연월) from the reported monthly income.

1. 기준소득월액 = reported income with amounts under 1,000 won dropped, then
   clamped to the 하한액 / 상한액 notice in force for that billing month
   (시행령 제5조 제1항·제5항);
2. 기여금 = 기준소득월액 x the year's rate (rate lookup), amounts under
   10 won dropped (법 제117조, 국고금 관리법 제47조 제1항).

Source record: CALCMATE-E2-NP-INCOME-LIMITS-AND-ROUNDING-RECORD-01.
Rounding unit confirmed by CALCMATE-E2-NP-ROUNDING-CALCULATOR-CHECK-RECORD-01:
each share is truncated on its own and the premium total is their sum.
Employer share and total added by CALCMATE-E2-NP-EMPLOYER-SHARE-AND-TOTAL-SCOPE-
RECORD-01 (부칙 제4조 제1항 "각각": the employer share uses the same rate).

Deliberately not done here:

* billing months without a recorded notice (before 2026-01, from 2027-07)
  raise; no earlier notice or default is reused;
* no "compute total premium then split" rounding (ruled out by the rounding
  check record);
* no input of an already decided 기준소득월액 (OPEN);
* nothing from ``src.e2`` is imported; the result is not an E2 PASS and carries
  the operational status verbatim;
* no file I/O, storage, E2 entry-point routing or v12 linkage.
"""

from dataclasses import dataclass
from datetime import date
from typing import Tuple

from .e2_np_manual_gazette_record import OPERATIONAL_STATUS
from .e2_np_rate_lookup import RateLookupError, lookup_np_employee_contribution

LIMITS_RECORD_ID = "CALCMATE-E2-NP-INCOME-LIMITS-AND-ROUNDING-RECORD-01"
LIMITS_RECORD_FILE_PATH = (
    "engines/rates/np/records/"
    "CALCMATE-E2-NP-INCOME-LIMITS-AND-ROUNDING-RECORD-01.md"
)
LIMITS_RECORD_FILE_SHA256 = (
    "7af4d97b2cd3a3db8fc4a7a0fe2058ae726e32c9d4e0375a8513ca4641044274"
)

ROUNDING_RULE = (
    "기여금 10원 미만 버림(국민연금법 제117조, 국고금 관리법 제47조 제1항); "
    "기여금·부담금 각각 버림, 보험료 총액은 그 합"
)

ROUNDING_CHECK_RECORD_ID = "CALCMATE-E2-NP-ROUNDING-CALCULATOR-CHECK-RECORD-01"
ROUNDING_CHECK_RECORD_FILE_PATH = (
    "engines/rates/np/records/"
    "CALCMATE-E2-NP-ROUNDING-CALCULATOR-CHECK-RECORD-01.md"
)
ROUNDING_CHECK_RECORD_FILE_SHA256 = (
    "578c803a8e59470d75a8c82c6777baa137ca3201d7c03263bb7f5a114764a9d1"
)

SCOPE_RECORD_ID = "CALCMATE-E2-NP-EMPLOYER-SHARE-AND-TOTAL-SCOPE-RECORD-01"
SCOPE_RECORD_FILE_PATH = (
    "engines/rates/np/records/"
    "CALCMATE-E2-NP-EMPLOYER-SHARE-AND-TOTAL-SCOPE-RECORD-01.md"
)
SCOPE_RECORD_FILE_SHA256 = (
    "7c65d2c102d36e2a8bd0af409cdbd30f0f34a030d7e70290bbb2a344374494c4"
)

OPEN_ITEMS = (
    "이미 결정된 기준소득월액을 직접 입력받는 방식",
    "2027년 7월분 이후 상·하한(고시 후 추가)",
)


class IncomeLimitNotFoundError(RateLookupError):
    """No recorded 하한액/상한액 notice covers the billing month."""


@dataclass(frozen=True)
class IncomeLimitNotice:
    """보건복지부고시 하한액·상한액 1건. 적용기간은 첫 월분~마지막 월분(양끝 포함)."""

    notice_number: str
    issued: date
    lower_won: int
    upper_won: int
    first_month: Tuple[int, int]
    last_month: Tuple[int, int]

    def __post_init__(self) -> None:
        for name in ("lower_won", "upper_won"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0 or value % 1000 != 0:
                raise ValueError(f"{name} must be a positive int multiple of 1,000")
        if self.lower_won >= self.upper_won:
            raise ValueError("lower_won must be below upper_won")
        if self.first_month > self.last_month:
            raise ValueError("first_month must not be after last_month")

    def covers(self, year: int, month: int) -> bool:
        return self.first_month <= (year, month) <= self.last_month


INCOME_LIMIT_NOTICES: Tuple[IncomeLimitNotice, ...] = (
    IncomeLimitNotice("보건복지부고시 제2025-24호", date(2025, 2, 3),
                      400_000, 6_370_000, (2025, 7), (2026, 6)),
    IncomeLimitNotice("보건복지부고시 제2026-31호", date(2026, 2, 2),
                      410_000, 6_590_000, (2026, 7), (2027, 6)),
)


def _check_notices(notices: Tuple[IncomeLimitNotice, ...]) -> None:
    ordered = sorted(notices, key=lambda n: n.first_month)
    for prev, nxt in zip(ordered, ordered[1:]):
        if nxt.first_month <= prev.last_month:
            raise ValueError("income limit notices overlap")


_check_notices(INCOME_LIMIT_NOTICES)


@dataclass(frozen=True)
class NpContributionResult:
    year: int
    month: int
    reported_monthly_income: int
    standard_monthly_income: int
    limit_applied: str  # "none" | "lower" | "upper"
    limit_notice: str
    rate_numerator: int
    rate_denominator: int
    rate_decimal_text: str
    contribution_won: int  # 기여금(가입자 본인 부담분)
    employer_share_won: int  # 사용자 부담금
    total_premium_won: int  # 보험료 총액 = 기여금 + 부담금
    rounding_rule: str
    rate_record_id: str
    limits_record_id: str
    limits_record_file_sha256: str
    rounding_check_record_file_sha256: str
    scope_record_file_sha256: str
    operational_status: str


def _require_int(value: object, name: str) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be int (no bool, no float)")


def find_income_limit_notice(year: int, month: int) -> IncomeLimitNotice:
    _require_int(year, "year")
    _require_int(month, "month")
    if not 1 <= month <= 12:
        raise ValueError("month must be 1..12")
    for notice in INCOME_LIMIT_NOTICES:
        if notice.covers(year, month):
            return notice
    raise IncomeLimitNotFoundError(f"no income limit notice covers {year}-{month:02d}")


def calc_np_employee_contribution(reported_monthly_income: int, year: int,
                                  month: int) -> NpContributionResult:
    """Monthly premium shares for billing month ``year``-``month``.

    Returns the employee contribution (기여금), the employer share (부담금)
    and their sum (보험료 총액).
    """
    _require_int(reported_monthly_income, "reported_monthly_income")
    if reported_monthly_income < 0:
        raise ValueError("reported_monthly_income must not be negative")
    notice = find_income_limit_notice(year, month)
    rate = lookup_np_employee_contribution(date(year, month, 1))

    floored = reported_monthly_income // 1000 * 1000
    if floored < notice.lower_won:
        standard, applied = notice.lower_won, "lower"
    elif floored > notice.upper_won:
        standard, applied = notice.upper_won, "upper"
    else:
        standard, applied = floored, "none"

    # Integer arithmetic only: floor(standard * n / d) then drop under 10 won,
    # for each share on its own (부칙 제4조 제1항 "각각"); total is the sum.
    contribution = standard * rate.numerator // (rate.denominator * 10) * 10
    employer_share = standard * rate.numerator // (rate.denominator * 10) * 10

    return NpContributionResult(
        year=year,
        month=month,
        reported_monthly_income=reported_monthly_income,
        standard_monthly_income=standard,
        limit_applied=applied,
        limit_notice=notice.notice_number,
        rate_numerator=rate.numerator,
        rate_denominator=rate.denominator,
        rate_decimal_text=rate.decimal_text,
        contribution_won=contribution,
        employer_share_won=employer_share,
        total_premium_won=contribution + employer_share,
        rounding_rule=ROUNDING_RULE,
        rate_record_id=rate.record_id,
        limits_record_id=LIMITS_RECORD_ID,
        limits_record_file_sha256=LIMITS_RECORD_FILE_SHA256,
        rounding_check_record_file_sha256=ROUNDING_CHECK_RECORD_FILE_SHA256,
        scope_record_file_sha256=SCOPE_RECORD_FILE_SHA256,
        operational_status=OPERATIONAL_STATUS,
    )
