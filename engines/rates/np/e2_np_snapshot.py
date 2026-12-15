"""국민연금 사업장가입자 보험료 공급 스냅샷 (v12 4대보험 계산기용).

Scope (2026-12-13 approved supply design): build, for one billing month, the
values a consumer needs to compute the monthly premium exactly as the engine
does, together with the legal basis and the record references.

* ``build_np_snapshot(year, month)`` returns a plain dict (str / int / list /
  dict only; no float) and is deterministic;
* ``snapshot_json(snapshot)`` renders canonical JSON (sorted keys, UTF-8,
  trailing newline);
* ``snapshot_sha256`` covers the canonical JSON of the snapshot without that
  field, so a consumer can check the file was not altered;
* a billing month without a recorded rate or income-limit notice raises; no
  earlier value or default is used (D6-1 / D6-2).

Deliberately not done here: no file I/O (see ``e2_np_snapshot_export``), no
change to v12, no E2 verdict; the snapshot carries the operational status
"E2 PASS 아님 / 판정 미실시" verbatim.
"""

import hashlib
import json
from datetime import date
from typing import Any, Dict

from .e2_np_contribution_calc import (
    LIMITS_RECORD_FILE_PATH,
    LIMITS_RECORD_FILE_SHA256,
    LIMITS_RECORD_ID,
    OPEN_ITEMS,
    ROUNDING_CHECK_RECORD_FILE_PATH,
    ROUNDING_CHECK_RECORD_FILE_SHA256,
    ROUNDING_CHECK_RECORD_ID,
    SCOPE_RECORD_FILE_PATH,
    SCOPE_RECORD_FILE_SHA256,
    SCOPE_RECORD_ID,
    find_income_limit_notice,
)
from .e2_np_manual_gazette_record import (
    NP_2026_EMPLOYEE_CONTRIBUTION_RECORD,
    NP_2027_2032_EMPLOYEE_CONTRIBUTION_RECORDS,
    OPERATIONAL_STATUS,
)
from .e2_np_rate_lookup import lookup_np_employee_contribution

SNAPSHOT_SCHEMA = "calcmate-np-premium-snapshot-1"

_LEGAL_BASIS_LIMITS = "국민연금법 시행령 제5조 제1항·제4항·제5항"
_LEGAL_BASIS_ROUNDING = "국민연금법 제117조, 국고금 관리법 제47조 제1항"


def _rate_record(record_id: str):
    for r in (NP_2026_EMPLOYEE_CONTRIBUTION_RECORD,) + NP_2027_2032_EMPLOYEE_CONTRIBUTION_RECORDS:
        if r.record_id == record_id:
            return r
    raise LookupError(f"unknown rate record {record_id!r}")


def _ym(pair) -> str:
    return f"{pair[0]:04d}-{pair[1]:02d}"


def build_np_snapshot(year: int, month: int) -> Dict[str, Any]:
    """Snapshot for billing month ``year``-``month`` (귀속 연월)."""
    notice = find_income_limit_notice(year, month)  # validates types and month
    rate = lookup_np_employee_contribution(date(year, month, 1))
    rate_rec = _rate_record(rate.record_id)

    body: Dict[str, Any] = {
        "schema": SNAPSHOT_SCHEMA,
        "billing_month": _ym((year, month)),
        "subject": "국민연금 사업장가입자 월 보험료(기여금·사용자 부담금·총액)",
        "rate": {
            "numerator": rate.numerator,
            "denominator": rate.denominator,
            "decimal_text": rate.decimal_text,
            "applies_to": "기여금과 사용자 부담금 각각",
            "period_start": rate.period_start.isoformat(),
            "period_end_exclusive": rate.period_end_exclusive.isoformat(),
            "legal_basis": rate.primary_citation,
        },
        "income_limits": {
            "lower_won": notice.lower_won,
            "upper_won": notice.upper_won,
            "notice": notice.notice_number,
            "first_billing_month": _ym(notice.first_month),
            "last_billing_month": _ym(notice.last_month),
            "legal_basis": _LEGAL_BASIS_LIMITS,
        },
        "steps": [
            "기준소득월액 = 신고 소득월액에서 천원 미만 버림",
            "기준소득월액이 하한액보다 적으면 하한액, 상한액보다 많으면 상한액",
            "기여금 = 기준소득월액 × numerator / denominator, 10원 미만 버림",
            "사용자 부담금 = 기여금과 같은 방식으로 따로 계산, 10원 미만 버림",
            "보험료 총액 = 기여금 + 사용자 부담금",
        ],
        "rounding_legal_basis": _LEGAL_BASIS_ROUNDING,
        "records": [
            {"record_id": rate_rec.record_id, "path": rate_rec.record_file_path,
             "sha256": rate_rec.record_file_sha256},
            {"record_id": LIMITS_RECORD_ID, "path": LIMITS_RECORD_FILE_PATH,
             "sha256": LIMITS_RECORD_FILE_SHA256},
            {"record_id": ROUNDING_CHECK_RECORD_ID, "path": ROUNDING_CHECK_RECORD_FILE_PATH,
             "sha256": ROUNDING_CHECK_RECORD_FILE_SHA256},
            {"record_id": SCOPE_RECORD_ID, "path": SCOPE_RECORD_FILE_PATH,
             "sha256": SCOPE_RECORD_FILE_SHA256},
        ],
        "operational_status": OPERATIONAL_STATUS,
        "open_items": list(OPEN_ITEMS) + list(rate_rec.open_items),
    }
    body["snapshot_sha256"] = hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest()
    return body


def _canonical(obj: Dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def snapshot_json(snapshot: Dict[str, Any]) -> str:
    """Canonical JSON text of a snapshot, with a trailing newline."""
    return _canonical(snapshot) + "\n"


def verify_snapshot(snapshot: Dict[str, Any]) -> bool:
    """True when ``snapshot_sha256`` matches the rest of the snapshot."""
    if not isinstance(snapshot, dict) or "snapshot_sha256" not in snapshot:
        return False
    body = {k: v for k, v in snapshot.items() if k != "snapshot_sha256"}
    return hashlib.sha256(_canonical(body).encode("utf-8")).hexdigest() == snapshot["snapshot_sha256"]
