"""국민연금 사업장가입자 기여금 — 날짜 기준 비율 조회 (fail-closed).

Scope of this unit (``E2-NP-RATE-LOOKUP-IMPLEMENTATION-01``, records for
2027~2032 added by the 2026-12-13 expansion): look up the
employee contribution rate for a date from the manual gazette record bundle,
and expose the verification result through a separate call.

* ``lookup_np_employee_contribution(on)`` returns only rate data plus the
  record reference and the operational status, carried verbatim;
* ``get_np_verification(record_id)`` returns only the verification section;
* a date outside every recorded period raises; there is no fallback to an
  earlier value or a default (D6-1 / D6-2 policy);
* the record tuple is checked at import: periods of the same subject must not
  overlap and record ids must be unique.

Deliberately not done here:

* nothing from ``src.e2`` is imported and no E2 verdict is produced or mapped;
  a returned rate is not an E2 PASS;
* no file I/O, no storage, no E2 entry-point routing;
* the record module is reused as is and not modified.
"""

from dataclasses import dataclass
from datetime import date, datetime
from fractions import Fraction
from typing import Iterable, Tuple

from .e2_np_manual_gazette_record import (
    NP_2026_EMPLOYEE_CONTRIBUTION_RECORD,
    NP_2027_2032_EMPLOYEE_CONTRIBUTION_RECORDS,
    ROLE_BASE,
    ManualGazetteRecord,
    VerificationResult,
)

SUBJECT_NP_EMPLOYEE_CONTRIBUTION = "국민연금 사업장가입자 기여금(가입자 본인 부담분)"


class RateLookupError(LookupError):
    """Base error of this lookup unit."""


class RateNotFoundError(RateLookupError):
    """No recorded period covers the requested date."""


class UnknownRecordError(RateLookupError):
    """No record has the requested record id."""


class RecordRegistryError(ValueError):
    """The record tuple breaks a registry invariant."""


@dataclass(frozen=True)
class NpRateLookupResult:
    """비율 조회 결과. 검증 결과는 담지 않는다."""

    record_id: str
    subject: str
    numerator: int
    denominator: int
    decimal_text: str
    period_start: date
    period_end_exclusive: date
    primary_citation: str
    base_version_mst: str
    record_file_sha256: str
    operational_status: str

    def as_fraction(self) -> Fraction:
        return Fraction(self.numerator, self.denominator)


def check_registry(records: Iterable[ManualGazetteRecord]) -> Tuple[ManualGazetteRecord, ...]:
    """Validate a record tuple and return it; raise RecordRegistryError otherwise."""
    records = tuple(records)
    if not records:
        raise RecordRegistryError("registry must not be empty")
    for r in records:
        if not isinstance(r, ManualGazetteRecord):
            raise RecordRegistryError("registry entries must be ManualGazetteRecord")
    by_subject = {}
    for r in records:
        by_subject.setdefault(r.rate_metadata.subject, []).append(r.rate_metadata.period)
    for subject, periods in by_subject.items():
        periods = sorted(periods, key=lambda p: p.start)
        for prev, nxt in zip(periods, periods[1:]):
            if nxt.start < prev.end_exclusive:
                raise RecordRegistryError(f"overlapping periods for subject {subject!r}")
    ids = [r.record_id for r in records]
    if len(set(ids)) != len(ids):
        raise RecordRegistryError("duplicate record_id in registry")
    return records


_RECORDS: Tuple[ManualGazetteRecord, ...] = check_registry(
    (NP_2026_EMPLOYEE_CONTRIBUTION_RECORD,) + NP_2027_2032_EMPLOYEE_CONTRIBUTION_RECORDS
)


def lookup_np_employee_contribution(on: date) -> NpRateLookupResult:
    """Return the employee contribution rate in effect on ``on``.

    Raises TypeError for a non-``date`` input (``datetime`` included) and
    RateNotFoundError when no recorded period covers the date.
    """
    if type(on) is not date or isinstance(on, datetime):
        raise TypeError("on must be datetime.date")
    for r in _RECORDS:
        md = r.rate_metadata
        if md.subject == SUBJECT_NP_EMPLOYEE_CONTRIBUTION and md.period.contains(on):
            return NpRateLookupResult(
                record_id=r.record_id,
                subject=md.subject,
                numerator=md.rate.numerator,
                denominator=md.rate.denominator,
                decimal_text=md.rate.decimal_text,
                period_start=md.period.start,
                period_end_exclusive=md.period.end_exclusive,
                primary_citation=md.legal_basis.primary_citation,
                base_version_mst=md.version(ROLE_BASE).mst,
                record_file_sha256=r.record_file_sha256,
                operational_status=r.operational_status,
            )
    raise RateNotFoundError(f"no recorded rate covers {on.isoformat()}")


def get_np_verification(record_id: str) -> VerificationResult:
    """Return the verification section of the record with ``record_id``."""
    if not isinstance(record_id, str):
        raise TypeError("record_id must be str")
    for r in _RECORDS:
        if r.record_id == record_id:
            return r.verification
    raise UnknownRecordError(f"unknown record_id {record_id!r}")
