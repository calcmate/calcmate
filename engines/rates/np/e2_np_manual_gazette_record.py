"""국민연금 사업장가입자 기여금(2026) 수동 관보 검증 기록 — 단일 번들 값 객체.

Scope of this unit (``E2-NP-MANUAL-GAZETTE-ENGINE-IMPLEMENTATION-01``): hold the
manual gazette verification result and the rate metadata of the record file
``CALCMATE-E2-NP-2026-GAZETTE-TEXTLAYER-VS-API-270511-RECORD-01.md`` as one
immutable value bundle, and check its invariants when it is constructed.

Approved for this unit only:

* rate as integer numerator 475 / denominator 10000, decimal rendering kept as
  the string ``"0.0475"``; no floating point anywhere;
* applicable period as a half-open interval of two dates
  ``[2026-01-01, 2027-01-01)``; the original wording ``"2026년은"`` is kept
  separately from that interpretation;
* operational status kept as the literal ``"E2 PASS 아님 / 판정 미실시"``;
* the record file is referenced by path and full SHA-256;
* 2027~2032 records (items 2..7, approved 2026-12-13) are built from their own
  record file and share the 2026 record's versions and verification context.

Deliberately not done here:

* no link to E2 verdicts: nothing from ``src.e2`` is imported, no
  ``ValidationReport`` is produced or consumed, and the operational status is
  not mapped to PASS / FAIL / INDETERMINATE / NOT_RUN / HOLD;
* no file I/O, no loader, no persistent storage, no serialization contract;
* no routing through the E2 entry points (``audit_run_bindings`` /
  ``validate_request``);
* no field, type, schema, storage or identifier rule is adopted beyond this
  unit; those stay OPEN as the record file says;
* no S1 collection, gazette automation, E3/E4 or v12 linkage.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Optional, Tuple

RECORD_ID = "CALCMATE-E2-NP-2026-GAZETTE-TEXTLAYER-VS-API-270511-RECORD-01"

OPERATIONAL_STATUS = "E2 PASS 아님 / 판정 미실시"

RECORD_FILE_PATH = (
    "engines/rates/np/records/"
    "CALCMATE-E2-NP-2026-GAZETTE-TEXTLAYER-VS-API-270511-RECORD-01.md"
)
RECORD_FILE_SHA256 = (
    "2d1bc57d3ce3d18c76cefbdcc8932ed1478f80794cda43fb9625a3bbd253eb2c"
)

EVIDENCE_CLASS_DIRECTLY_STATED = "DIRECTLY_STATED"
COMPARISON_MATCH = "MATCH"
NORMALIZATION_R1 = "R1-정규화(모든 공백 제거)"
G11_NO_MATCH_IN_INSPECTED_SCOPE = "NO_MATCH_IN_INSPECTED_SCOPE"
COMPLETENESS_UNVERIFIED = "UNVERIFIED"

ROLE_BASE = "기준 판본"
ROLE_GAZETTE_COMPARISON = "관보 대조 판본"
ROLE_CURRENT_REFERENCE = "현행 참고 판본"
_VERSION_ROLES = (ROLE_BASE, ROLE_GAZETTE_COMPARISON, ROLE_CURRENT_REFERENCE)

_SHA256_FULL = re.compile(r"[0-9a-f]{64}")
_SHA256_PREFIX16 = re.compile(r"[0-9a-f]{16}")


class RecordInvariantError(ValueError):
    """Raised when a value would break an invariant of this record."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RecordInvariantError(message)


def _require_text(value: object, name: str) -> None:
    _require(isinstance(value, str) and value.strip() != "",
             f"{name} must be a non-empty str")


def _require_int(value: object, name: str) -> None:
    # bool is a subclass of int and float is rejected outright.
    _require(type(value) is int, f"{name} must be int (no bool, no float)")


def _require_date(value: object, name: str) -> None:
    _require(type(value) is date and not isinstance(value, datetime),
             f"{name} must be datetime.date")


def _require_text_tuple(value: object, name: str, *, allow_empty: bool = False) -> None:
    _require(isinstance(value, tuple), f"{name} must be a tuple")
    _require(allow_empty or len(value) > 0, f"{name} must not be empty")
    for i, item in enumerate(value):
        _require_text(item, f"{name}[{i}]")


@dataclass(frozen=True)
class LegalBasis:
    """주된 근거와 보조 근거. 보조 근거는 요율 산출 근거가 아니다."""

    primary_citation: str
    primary_text: str
    supporting_citation: str
    supporting_role: str
    excluded_provision: str

    def __post_init__(self) -> None:
        for name in ("primary_citation", "primary_text", "supporting_citation",
                     "supporting_role", "excluded_provision"):
            _require_text(getattr(self, name), f"LegalBasis.{name}")


@dataclass(frozen=True)
class RateValue:
    """원문 비율 문구, 정확한 정수 비율, 십진 문자열 표현."""

    original_text: str
    numerator: int
    denominator: int
    decimal_text: str
    evidence_class: str

    def __post_init__(self) -> None:
        _require_text(self.original_text, "RateValue.original_text")
        _require_int(self.numerator, "RateValue.numerator")
        _require_int(self.denominator, "RateValue.denominator")
        _require(self.denominator > 0, "RateValue.denominator must be > 0")
        _require(0 <= self.numerator <= self.denominator,
                 "RateValue must be within [0, 1]")
        _require_text(self.decimal_text, "RateValue.decimal_text")
        try:
            decimal_value = Decimal(self.decimal_text)
        except InvalidOperation:
            raise RecordInvariantError("RateValue.decimal_text must be a decimal string")
        _require(decimal_value.is_finite(), "RateValue.decimal_text must be finite")
        # Exact comparison: Fraction(Decimal) and Fraction(int, int) involve no float.
        _require(Fraction(decimal_value) == Fraction(self.numerator, self.denominator),
                 "RateValue.decimal_text must equal numerator/denominator exactly")
        _require(self.evidence_class == EVIDENCE_CLASS_DIRECTLY_STATED,
                 "RateValue.evidence_class must be DIRECTLY_STATED")

    def as_fraction(self) -> Fraction:
        return Fraction(self.numerator, self.denominator)


@dataclass(frozen=True)
class ApplicablePeriod:
    """반개구간 [start, end_exclusive). 원문 문구와 해석을 분리해 둔다."""

    original_text: str
    start: date
    end_exclusive: date
    interpretation_basis: str

    def __post_init__(self) -> None:
        _require_text(self.original_text, "ApplicablePeriod.original_text")
        _require_date(self.start, "ApplicablePeriod.start")
        _require_date(self.end_exclusive, "ApplicablePeriod.end_exclusive")
        _require(self.start < self.end_exclusive,
                 "ApplicablePeriod.start must be before end_exclusive")
        _require_text(self.interpretation_basis, "ApplicablePeriod.interpretation_basis")

    def contains(self, day: date) -> bool:
        _require_date(day, "day")
        return self.start <= day < self.end_exclusive


@dataclass(frozen=True)
class LawVersion:
    role: str
    law_id: str
    mst: str
    law_number: str
    promulgation_date: date
    effective_date: date
    usage: str

    def __post_init__(self) -> None:
        _require(self.role in _VERSION_ROLES, f"LawVersion.role unknown: {self.role!r}")
        for name in ("law_id", "mst", "law_number", "usage"):
            _require_text(getattr(self, name), f"LawVersion.{name}")
        _require(self.mst.isdigit(), "LawVersion.mst must be digits")
        _require_date(self.promulgation_date, "LawVersion.promulgation_date")
        _require_date(self.effective_date, "LawVersion.effective_date")


@dataclass(frozen=True)
class ComparisonResult:
    """판본 간 또는 관보 대 API 비교 결과. 해시는 전체 또는 16자리 접두."""

    name: str
    left: str
    right: str
    normalization: str
    method: str
    result: str
    char_count: Optional[int]
    sha256: str
    sha256_is_prefix: bool
    limitations: Tuple[str, ...]

    def __post_init__(self) -> None:
        for name in ("name", "left", "right", "method"):
            _require_text(getattr(self, name), f"ComparisonResult.{name}")
        _require(self.normalization == NORMALIZATION_R1,
                 "ComparisonResult.normalization must be R1-정규화")
        _require(self.result == COMPARISON_MATCH, "ComparisonResult.result must be MATCH")
        _require(self.char_count is None or (type(self.char_count) is int and self.char_count > 0),
                 "ComparisonResult.char_count must be a positive int or None")
        _require(type(self.sha256_is_prefix) is bool,
                 "ComparisonResult.sha256_is_prefix must be bool")
        pattern = _SHA256_PREFIX16 if self.sha256_is_prefix else _SHA256_FULL
        _require(isinstance(self.sha256, str) and pattern.fullmatch(self.sha256) is not None,
                 "ComparisonResult.sha256 must be lowercase hex of the declared length")
        _require_text_tuple(self.limitations, "ComparisonResult.limitations", allow_empty=True)


@dataclass(frozen=True)
class GazetteIdentification:
    gazette_issue: str
    gazette_date: date
    link_law_number: str
    link_promulgation_date: date
    reconfirmed: bool

    def __post_init__(self) -> None:
        _require_text(self.gazette_issue, "GazetteIdentification.gazette_issue")
        _require_text(self.link_law_number, "GazetteIdentification.link_law_number")
        _require_date(self.gazette_date, "GazetteIdentification.gazette_date")
        _require_date(self.link_promulgation_date,
                      "GazetteIdentification.link_promulgation_date")
        _require(type(self.reconfirmed) is bool, "GazetteIdentification.reconfirmed must be bool")


@dataclass(frozen=True)
class DerivedVersionSearch:
    """G11 결과. 조사 범위 안에서만 의미가 있다."""

    result: str
    inspected_law_numbers: Tuple[str, ...]
    remaining_limits: Tuple[str, ...]
    candidate_set_completeness: str

    def __post_init__(self) -> None:
        _require(self.result == G11_NO_MATCH_IN_INSPECTED_SCOPE,
                 "DerivedVersionSearch.result must be NO_MATCH_IN_INSPECTED_SCOPE")
        _require_text_tuple(self.inspected_law_numbers,
                            "DerivedVersionSearch.inspected_law_numbers")
        _require_text_tuple(self.remaining_limits, "DerivedVersionSearch.remaining_limits")
        _require(self.candidate_set_completeness == COMPLETENESS_UNVERIFIED,
                 "DerivedVersionSearch.candidate_set_completeness must be UNVERIFIED")


@dataclass(frozen=True)
class RateMetadata:
    """요율 메타데이터 영역."""

    subject: str
    excluded_subjects: Tuple[str, ...]
    legal_basis: LegalBasis
    rate: RateValue
    period: ApplicablePeriod
    versions: Tuple[LawVersion, ...]

    def __post_init__(self) -> None:
        _require_text(self.subject, "RateMetadata.subject")
        _require_text_tuple(self.excluded_subjects, "RateMetadata.excluded_subjects")
        _require(isinstance(self.legal_basis, LegalBasis), "RateMetadata.legal_basis type")
        _require(isinstance(self.rate, RateValue), "RateMetadata.rate type")
        _require(isinstance(self.period, ApplicablePeriod), "RateMetadata.period type")
        _require(isinstance(self.versions, tuple)
                 and all(isinstance(v, LawVersion) for v in self.versions),
                 "RateMetadata.versions must be a tuple of LawVersion")
        roles = [v.role for v in self.versions]
        _require(sorted(roles) == sorted(_VERSION_ROLES),
                 "RateMetadata.versions must hold each role exactly once")
        _require(len({v.law_id for v in self.versions}) == 1,
                 "RateMetadata.versions must share one law_id")

    def version(self, role: str) -> LawVersion:
        for v in self.versions:
            if v.role == role:
                return v
        raise RecordInvariantError(f"no version with role {role!r}")


@dataclass(frozen=True)
class VerificationResult:
    """수동 관보 검증 결과 영역."""

    base_version_directly_compared_with_gazette: bool
    inter_version_comparisons: Tuple[ComparisonResult, ...]
    gazette_identification: GazetteIdentification
    gazette_comparisons: Tuple[ComparisonResult, ...]
    derived_version_search: DerivedVersionSearch

    def __post_init__(self) -> None:
        _require(type(self.base_version_directly_compared_with_gazette) is bool,
                 "base_version_directly_compared_with_gazette must be bool")
        for name in ("inter_version_comparisons", "gazette_comparisons"):
            value = getattr(self, name)
            _require(isinstance(value, tuple) and len(value) > 0
                     and all(isinstance(c, ComparisonResult) for c in value),
                     f"VerificationResult.{name} must be a non-empty tuple of ComparisonResult")
        _require(isinstance(self.gazette_identification, GazetteIdentification),
                 "VerificationResult.gazette_identification type")
        _require(isinstance(self.derived_version_search, DerivedVersionSearch),
                 "VerificationResult.derived_version_search type")


@dataclass(frozen=True)
class ManualGazetteRecord:
    """단일 번들: 요율 메타데이터 영역과 검증 결과 영역을 분리해 담는다."""

    record_id: str
    record_date: date
    rate_metadata: RateMetadata
    verification: VerificationResult
    operational_status: str
    unverified: Tuple[str, ...]
    open_items: Tuple[str, ...]
    record_file_path: str
    record_file_sha256: str

    def __post_init__(self) -> None:
        _require_text(self.record_id, "ManualGazetteRecord.record_id")
        _require_date(self.record_date, "ManualGazetteRecord.record_date")
        _require(isinstance(self.rate_metadata, RateMetadata),
                 "ManualGazetteRecord.rate_metadata type")
        _require(isinstance(self.verification, VerificationResult),
                 "ManualGazetteRecord.verification type")
        # Operational status is kept verbatim and never replaced by an E2
        # verdict (PASS / FAIL / INDETERMINATE / NOT_RUN) or HOLD.
        _require(self.operational_status == OPERATIONAL_STATUS,
                 "ManualGazetteRecord.operational_status must be "
                 "'E2 PASS 아님 / 판정 미실시'")
        _require_text_tuple(self.unverified, "ManualGazetteRecord.unverified")
        _require_text_tuple(self.open_items, "ManualGazetteRecord.open_items")
        _require(isinstance(self.record_file_path, str)
                 and self.record_file_path.startswith("engines/rates/np/records/")
                 and self.record_file_path.endswith(".md"),
                 "ManualGazetteRecord.record_file_path must be an engines/rates/np/records/*.md path")
        _require(isinstance(self.record_file_sha256, str)
                 and _SHA256_FULL.fullmatch(self.record_file_sha256) is not None,
                 "ManualGazetteRecord.record_file_sha256 must be 64 lowercase hex")

        # Cross-section invariants.
        base = self.rate_metadata.version(ROLE_BASE)
        gazette = self.rate_metadata.version(ROLE_GAZETTE_COMPARISON)
        _require(base.mst != gazette.mst,
                 "gazette comparison version must differ from base version")
        _require(self.verification.base_version_directly_compared_with_gazette is False,
                 "base version was not compared with the gazette directly")
        ident = self.verification.gazette_identification
        _require(ident.link_law_number == gazette.law_number
                 and ident.link_promulgation_date == gazette.promulgation_date,
                 "gazette link key must match the gazette comparison version")
        _require(all(c.right == f"MST {gazette.mst}"
                     for c in self.verification.gazette_comparisons),
                 "gazette comparisons must target the gazette comparison version")
        _require(base.effective_date <= self.rate_metadata.period.start,
                 "base version must be in effect by the period start")


_LAW_ID = "001781"
_R1_FULL_ARTICLE4_SHA256 = (
    "1567485265861626e08ba184aad82b9227ec53db7eb83f1b1cff625db943d295"
)


NP_2026_EMPLOYEE_CONTRIBUTION_RECORD = ManualGazetteRecord(
    record_id=RECORD_ID,
    record_date=date(2026, 12, 8),
    rate_metadata=RateMetadata(
        subject="국민연금 사업장가입자 기여금(가입자 본인 부담분)",
        excluded_subjects=("사용자 부담금", "사업장 합계"),
        legal_basis=LegalBasis(
            primary_citation="국민연금법 부칙 <법률 제20903호> 제4조 제1항 제1호",
            primary_text="2026년은 1만분의 475",
            supporting_citation="국민연금법 제88조 제3항",
            supporting_role=(
                "부담 주체 구분(기여금은 가입자 본인)만을 위한 보조 근거. "
                "요율 산출 근거가 아니며 2026~2032년 동안 부칙 제4조 제1항에 따라 적용 배제"
            ),
            excluded_provision="부칙 제4조 제2항 \"1천분의 95\"(지역가입자 등)는 대상 아님",
        ),
        rate=RateValue(
            original_text="1만분의 475",
            numerator=475,
            denominator=10000,
            decimal_text="0.0475",
            evidence_class=EVIDENCE_CLASS_DIRECTLY_STATED,
        ),
        period=ApplicablePeriod(
            original_text="2026년은",
            start=date(2026, 1, 1),
            end_exclusive=date(2027, 1, 1),
            interpretation_basis="승인된 해석(최초 슬라이스 결정 D3). 원문 문구가 아님",
        ),
        versions=(
            LawVersion(ROLE_BASE, _LAW_ID, "280269", "제21203호",
                       date(2025, 12, 16), date(2026, 1, 1), "적용 법령의 기준"),
            LawVersion(ROLE_GAZETTE_COMPARISON, _LAW_ID, "270511", "제20903호",
                       date(2025, 4, 2), date(2026, 1, 1), "관보와 대조한 API 원문"),
            LawVersion(ROLE_CURRENT_REFERENCE, _LAW_ID, "291347", "제22096호",
                       date(2026, 10, 20), date(2026, 10, 20), "참고 관찰일 뿐 기준 아님"),
        ),
    ),
    verification=VerificationResult(
        base_version_directly_compared_with_gazette=False,
        inter_version_comparisons=(
            ComparisonResult(
                name="부칙 <20903> 제4조 전체 — 판본 간",
                left="MST 280269",
                right="MST 270511, MST 291347",
                normalization=NORMALIZATION_R1,
                method="조문 전체 텍스트 비교",
                result=COMPARISON_MATCH,
                char_count=412,
                sha256=_R1_FULL_ARTICLE4_SHA256,
                sha256_is_prefix=False,
                limitations=(
                    "280269 쪽 텍스트는 이전 API 응답의 분석 출력(대화 기록)에서 가져옴",
                    "280269 원본 XML 미보존; 응답 전체 SHA-256 "
                    "03479483BA51F0045DF299C4655B38834E11D0D64EDF37999908157792645E7E "
                    "(409,445바이트)만 남아 있음",
                    "내용 일치는 확인했으나 원본 바이트 재현 불가",
                ),
            ),
        ),
        gazette_identification=GazetteIdentification(
            gazette_issue="관보 제20965호 별권1권",
            gazette_date=date(2025, 4, 2),
            link_law_number="제20903호",
            link_promulgation_date=date(2025, 4, 2),
            reconfirmed=False,
        ),
        gazette_comparisons=(
            ComparisonResult(
                name="제4조 전체 — 관보 텍스트 레이어 대 API",
                left="전자관보 PDF 텍스트 레이어",
                right="MST 270511",
                normalization=NORMALIZATION_R1,
                method="조문 전체 텍스트 비교",
                result=COMPARISON_MATCH,
                char_count=412,
                sha256=_R1_FULL_ARTICLE4_SHA256,
                sha256_is_prefix=False,
                limitations=("진본확인 미실시(V0)", "PDF 텍스트 레이어 기반"),
            ),
            ComparisonResult(
                name="제4조 제1항 전체 — 관보 텍스트 레이어 대 API",
                left="전자관보 PDF 텍스트 레이어",
                right="MST 270511",
                normalization=NORMALIZATION_R1,
                method="텍스트 경계 추출 방식(구조적 항·호 노드 비교 아님)",
                result=COMPARISON_MATCH,
                char_count=202,
                sha256="b02daf0d92ea0333",
                sha256_is_prefix=True,
                limitations=("진본확인 미실시(V0)", "PDF 텍스트 레이어 기반",
                             "전체 해시 미확보(16자리 접두만 있음)"),
            ),
            ComparisonResult(
                name="제4조 제1항 제1호 — 관보 텍스트 레이어 대 API",
                left="전자관보 PDF 텍스트 레이어",
                right="MST 270511",
                normalization=NORMALIZATION_R1,
                method="텍스트 경계 추출 방식(구조적 항·호 노드 비교 아님)",
                result=COMPARISON_MATCH,
                char_count=None,
                sha256="8f57c694e3a6d9a7",
                sha256_is_prefix=True,
                limitations=(
                    "진본확인 미실시(V0)", "PDF 텍스트 레이어 기반",
                    "전체 해시 미확보(16자리 접두만 있음)",
                    "API XML 부칙 본문이 단일 텍스트라 항목 기호와 다음 호 패턴으로 경계 결정",
                    "관보 텍스트 레이어의 글자 붙음으로 경계 결정이 다음 항목 형식에 의존",
                ),
            ),
        ),
        derived_version_search=DerivedVersionSearch(
            result=G11_NO_MATCH_IN_INSPECTED_SCOPE,
            inspected_law_numbers=("제21100호", "제21146호", "제21203호",
                                   "제21689호", "제21931호", "제22096호"),
            remaining_limits=("타법개정 검색", "텍스트 레이어 정확도", "진본확인",
                              "2026-12-08 이후 공포분"),
            candidate_set_completeness=COMPLETENESS_UNVERIFIED,
        ),
    ),
    operational_status=OPERATIONAL_STATUS,
    unverified=(
        "280269 원본 XML 미보존",
        "제4조 제1항과 제1호의 전체 해시 미확보(16자리 접두만 있음)",
        "관보 PDF 진본확인 미실시(V0)",
        "텍스트 레이어 정확도와 시각적 대조 미검증",
        "관보 발췌 범위 밖 내용 미검증",
        "관보 식별 정보 재확인 안 함",
        "G11 조사 범위 밖의 변경 여부",
        "후보 집합 완전성 UNVERIFIED",
    ),
    open_items=(
        "전체 해시 재계산",
        "280269 원본 재확보",
        "진본확인과 시각적 대조",
        "관보 식별 정보 재확인",
        "수행자와 수행 시점의 기록 형식",
        "E2 PASS 판정 기준과 운영 상태의 연결",
        "필드·타입·스키마·저장 방식·식별자·참조 규칙",
        "v12 법적 근거 주석 수정(SCOPE-DECISION-01 D6-4 보류)",
    ),
    record_file_path=RECORD_FILE_PATH,
    record_file_sha256=RECORD_FILE_SHA256,
)


# ---------------------------------------------------------------------------
# 2027~2032 (E2-NP 2027-2032 확장, 2026-12-13 승인)
#
# Source record: CALCMATE-E2-NP-2027-2032-ARTICLE4-ITEM-EXTRACTION-RECORD-01.
# Items 2..7 of 부칙 <20903> 제4조 제1항 were extracted from the article text
# whose R1 hash matched the gazette text layer. Items were not compared with
# the gazette one by one; that limitation is carried in every record below.
# The 2026 record and its document are left unchanged.
# ---------------------------------------------------------------------------

RECORD_ID_2027_2032 = "CALCMATE-E2-NP-2027-2032-ARTICLE4-ITEM-EXTRACTION-RECORD-01"
RECORD_FILE_PATH_2027_2032 = (
    "engines/rates/np/records/"
    "CALCMATE-E2-NP-2027-2032-ARTICLE4-ITEM-EXTRACTION-RECORD-01.md"
)
RECORD_FILE_SHA256_2027_2032 = (
    "37099fdf2ce1cc4c1a8e37386da52b6b9c5b02d41c88c9e1bdabe65a60029aa2"
)

# (호, 연도, 분자, 십진 문자열, 호 텍스트 R1 SHA-256 접두)
_ITEMS_2027_2032 = (
    (2, 2027, 500, "0.05", "5e8ddff446165961"),
    (3, 2028, 525, "0.0525", "350597ba233e21f2"),
    (4, 2029, 550, "0.055", "5ce7f5336685cee0"),
    (5, 2030, 575, "0.0575", "da14434ac00bbfc2"),
    (6, 2031, 600, "0.06", "29c456eedccff504"),
    (7, 2032, 625, "0.0625", "bb6fec6d513cad24"),
)

_ITEM_LIMITATIONS = (
    "진본확인 미실시(V0)",
    "PDF 텍스트 레이어 기반",
    "호 단위 관보 직접 대조 미실시(제4조 전체 R1 일치로부터 도출)",
    "전체 해시 미확보(16자리 접두만 있음)",
    "API XML 부칙 본문이 단일 텍스트라 다음 호 번호와 연도 패턴으로 경계 결정",
)


def _np_yearly_record(item: int, year: int, numerator: int, decimal_text: str,
                      item_sha16: str) -> ManualGazetteRecord:
    base = NP_2026_EMPLOYEE_CONTRIBUTION_RECORD
    md = base.rate_metadata
    vr = base.verification
    original = f"1만분의 {numerator}"
    return ManualGazetteRecord(
        record_id=f"{RECORD_ID_2027_2032}/{year}",
        record_date=date(2026, 12, 13),
        rate_metadata=RateMetadata(
            subject=md.subject,
            excluded_subjects=md.excluded_subjects + ("2033년 이후 비율",),
            legal_basis=LegalBasis(
                primary_citation=f"국민연금법 부칙 <법률 제20903호> 제4조 제1항 제{item}호",
                primary_text=f"{year}년은 {original}",
                supporting_citation=md.legal_basis.supporting_citation,
                supporting_role=md.legal_basis.supporting_role,
                excluded_provision=md.legal_basis.excluded_provision,
            ),
            rate=RateValue(
                original_text=original,
                numerator=numerator,
                denominator=10000,
                decimal_text=decimal_text,
                evidence_class=EVIDENCE_CLASS_DIRECTLY_STATED,
            ),
            period=ApplicablePeriod(
                original_text=f"{year}년은",
                start=date(year, 1, 1),
                end_exclusive=date(year + 1, 1, 1),
                interpretation_basis=(
                    "승인된 해석(2026-12-13 확장 승인, 최초 슬라이스 결정 D3과 같은 방식). "
                    "원문 문구가 아님"
                ),
            ),
            versions=md.versions,
        ),
        verification=VerificationResult(
            base_version_directly_compared_with_gazette=False,
            inter_version_comparisons=vr.inter_version_comparisons,
            gazette_identification=vr.gazette_identification,
            gazette_comparisons=(
                vr.gazette_comparisons[0],
                ComparisonResult(
                    name=f"제4조 제1항 제{item}호 — 관보 제4조 전체 일치로부터 도출",
                    left="전자관보 PDF 텍스트 레이어(제4조 전체 MATCH 경유)",
                    right="MST 270511",
                    normalization=NORMALIZATION_R1,
                    method="텍스트 경계 추출 방식(구조적 항·호 노드 비교 아님, 호 단위 직접 대조 아님)",
                    result=COMPARISON_MATCH,
                    char_count=None,
                    sha256=item_sha16,
                    sha256_is_prefix=True,
                    limitations=_ITEM_LIMITATIONS,
                ),
            ),
            derived_version_search=vr.derived_version_search,
        ),
        operational_status=OPERATIONAL_STATUS,
        unverified=base.unverified + (
            "호 단위 관보 직접 대조 미실시(제4조 전체 일치로부터 도출)",
            "280269 이번 재확인 안 함",
            "G11 조사 시점(2026-12-08) 이후 공포분 미검토",
        ),
        open_items=base.open_items + ("2027년 이후 적용 기준 판본 결정",),
        record_file_path=RECORD_FILE_PATH_2027_2032,
        record_file_sha256=RECORD_FILE_SHA256_2027_2032,
    )


NP_2027_2032_EMPLOYEE_CONTRIBUTION_RECORDS = tuple(
    _np_yearly_record(*row) for row in _ITEMS_2027_2032
)
