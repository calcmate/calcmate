# -*- coding: utf-8 -*-
"""modules/content_gate/fingerprint.py — CQ24-D3 W1: 판정 입력 지문 순수 함수.

계약 문서: docs/calculator_factory/CQ24-D3_판정_지문_계약.md

이 모듈은 외부 I/O를 하지 않는다(파일·DB·네트워크·레지스트리 접근 없음). 필요한 값은 모두
인자로 받는다. 판정 레코드 저장·증거 무결성 검증·게이트 판정은 W2/W5 범위다.

입력 지문(input fingerprint)에는 판정 결과에 영향을 주는 값만 넣는다. 실행 메타데이터
(run_id, executed_at, 실행 환경)와 증거 추적 필드(evidence_ref, evidence_sha256)는
해시 입력이 아니며, build_input_fingerprint()에 넘기면 조용히 버리지 않고 ValueError로 거부한다.
"""
import hashlib
import json
import re

# ── 정규화 ──────────────────────────────────────────────────────────────


def normalize_text(s: str) -> str:
    """CRLF·CR을 LF로 바꾼다. 앞뒤 공백은 보존한다(content_hash용)."""
    if not isinstance(s, str):
        raise TypeError(f"문자열이 필요합니다: {type(s).__name__}")
    return s.replace("\r\n", "\n").replace("\r", "\n")


def canonical_json(obj) -> str:
    """정규 JSON: 키 정렬, ASCII 이스케이프, 공백 없는 구분자, NaN/Infinity 거부.
    modules/law_ssot.py::content_ssot_hash()와 같은 직렬화 규칙(+allow_nan=False)."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


# ── 본문·예시·SSOT ──────────────────────────────────────────────────────


def content_hash(article: str) -> str:
    """본문 지문: 줄바꿈만 LF로 정규화한 UTF-8 SHA-256(앞뒤 공백 보존)."""
    return _sha256(normalize_text(article))


def examples_hash(examples) -> str | None:
    """구조화된 예시 세트 지문. 예시가 없으면(None/빈 목록) None — 빈 세트를 해시로 위장하지 않는다."""
    if examples is None:
        return None
    if not isinstance(examples, list):
        raise TypeError(f"examples는 list여야 합니다: {type(examples).__name__}")
    if not examples:
        return None
    return _sha256(canonical_json(examples))


SSOT_STATUSES = ("REGISTERED_WITH_ITEMS", "REGISTERED_EMPTY", "NOT_REGISTERED", "LOAD_ERROR")


def ssot_items_hash(ssot_status: str, items) -> str | None:
    """SSOT items 지문. NOT_REGISTERED·LOAD_ERROR는 None(sha256("[]")로 위장하지 않음).
    REGISTERED_EMPTY는 등록된 빈 목록이므로 실제 "[]" 해시를 쓴다."""
    if ssot_status not in SSOT_STATUSES:
        raise ValueError(f"알 수 없는 ssot_status: {ssot_status!r}")
    if ssot_status in ("NOT_REGISTERED", "LOAD_ERROR"):
        return None
    if not isinstance(items, list):
        raise TypeError(f"items는 list여야 합니다: {type(items).__name__}")
    if ssot_status == "REGISTERED_WITH_ITEMS" and not items:
        raise ValueError("REGISTERED_WITH_ITEMS인데 items가 비어 있습니다")
    if ssot_status == "REGISTERED_EMPTY" and items:
        raise ValueError("REGISTERED_EMPTY인데 items가 비어 있지 않습니다")
    return _sha256(canonical_json(items))


# ── 엔진 블록 ───────────────────────────────────────────────────────────

ENGINE_START = "window.computeResult = function"
# 생성기(app_generator.generate_js)가 computeResult 뒤에 덧붙이는 블록의 줄 시작 표지.
ENGINE_END_MARKERS = ("window.SM_CTA_RULES = ", "window.SM_DYNAMIC_FAQ = ", "window.SM_PAGE = ")
NO_ENGINE_BLOCK = "NO_ENGINE_BLOCK"


def extract_engine_block(script_js: str) -> str | None:
    """script.js에서 computeResult 블록만 잘라낸다(계약 §엔진 블록 경계).

    1) CRLF·CR → LF  2) 첫 ENGINE_START에서 시작  3) 시작 이후 줄 맨 앞의 ENGINE_END_MARKERS
    중 가장 먼저 나오는 표지 직전에서 끝(없으면 파일 끝)  4) 끝 공백만 제거.
    시작 표지가 없으면 None(사유 NO_ENGINE_BLOCK)."""
    text = normalize_text(script_js)
    start = text.find(ENGINE_START)
    if start < 0:
        return None
    end = len(text)
    for marker in ENGINE_END_MARKERS:
        i = text.find("\n" + marker, start)
        if i >= 0 and i + 1 < end:
            end = i + 1
    return text[start:end].rstrip()


def normalize_engine_source(compute_js: str) -> str:
    """생성기 _compute_js() 출력의 정규형(LF + 끝 공백 제거) — extract_engine_block 결과와 비교용."""
    return normalize_text(compute_js).rstrip()


def engine_hash(block: str | None) -> str | None:
    return None if block is None else _sha256(block)


def engine_fingerprints(generated_compute_js: str | None, built_script_js: str | None,
                        deployed_script_js: str | None) -> dict:
    """엔진 지문 3종(D10). 각 값이 None이면 해당 *_reason에 사유를 남긴다.
    generated: _compute_js() 출력 / built: Build 직전 generate_js() 결과 / deployed: _site script.js(진단 전용)."""
    out = {}
    blocks = {
        "generated": None if generated_compute_js is None else normalize_engine_source(generated_compute_js),
        "built": None if built_script_js is None else extract_engine_block(built_script_js),
        "deployed": None if deployed_script_js is None else extract_engine_block(deployed_script_js),
    }
    sources = {"generated": generated_compute_js, "built": built_script_js, "deployed": deployed_script_js}
    for basis, block in blocks.items():
        out[f"engine_{basis}_hash"] = engine_hash(block)
        if block is None:
            out[f"engine_{basis}_reason"] = "NOT_PROVIDED" if sources[basis] is None else NO_ENGINE_BLOCK
    return out


# ── 정책 지문 ───────────────────────────────────────────────────────────

TOLERANCE_UNDECIDED = "UNDECIDED"
# 필수 버전 인자 누락 표지 — 누락을 TypeError가 아니라 계약대로 ValueError로 알리기 위한 것(기본값 대체 아님).
_MISSING = object()
POLICY_VERSION_FIELDS = ("gate_version", "numscan_version")


def _require_version(field: str, value) -> str:
    """버전 문자열 필수 검증(DC-A·D-05): 누락·비문자열·빈 문자열(공백만 포함)은 ValueError."""
    if value is _MISSING:
        raise ValueError(f"{field}가 필요합니다(누락)")
    if not isinstance(value, str):
        raise ValueError(f"{field}는 문자열이어야 합니다: {type(value).__name__}")
    if not value.strip():
        raise ValueError(f"{field}가 비어 있습니다")
    return value


def policy_fingerprint(*, gate_version=_MISSING, numscan_version=_MISSING,
                       tolerance_policy_ref: str | None, skip_policy_refs, required_gates_set) -> str:
    """판정 결과에 영향을 주는 정책 묶음 지문. 목록은 정렬해 순서와 무관하게 만든다.
    gate_version·numscan_version은 필수다(누락·빈 값·비문자열 → ValueError, 기본값 대체 없음).
    버전이 바뀌면 지문이 바뀌고, 이 지문을 담은 입력 지문도 바뀌어 기존 판정은 STALE이 된다.
    허용오차 정책이 미결정(None)이면 "UNDECIDED"로 넣는다 — 결정되면 지문이 바뀐다(STALE)."""
    gate_version = _require_version("gate_version", gate_version)
    numscan_version = _require_version("numscan_version", numscan_version)
    payload = {
        "gate_version": gate_version,
        "numscan_version": numscan_version,
        "tolerance_policy_ref": tolerance_policy_ref if tolerance_policy_ref else TOLERANCE_UNDECIDED,
        "skip_policy_refs": sorted(str(x) for x in (skip_policy_refs or [])),
        "required_gates_set": sorted(str(x) for x in (required_gates_set or [])),
    }
    return _sha256(canonical_json(payload))


# ── 입력 지문 ───────────────────────────────────────────────────────────

INPUT_FIELDS = (
    "target_slug", "calc_id", "content_hash",
    "ssot_status", "ssot_version", "ssot_items_hash",
    "examples_hash", "engine_basis", "engine_hash",
    "gate_version", "policy_fingerprint",
)
# 실행 메타데이터·증거 추적 필드 — 입력 지문에 넣을 수 없다(계약 §필드 분류).
EXCLUDED_FIELDS = (
    "run_id", "executed_at", "executor", "environment",
    "evidence_ref", "evidence_sha256",
)
ENGINE_BASES = ("generated", "built", "deployed")


def build_input_fingerprint(**fields) -> dict:
    """INPUT_FIELDS 전부를 요구하는 입력 지문 dict를 만든다(값 None 허용, 키 누락 불허).
    EXCLUDED_FIELDS나 알 수 없는 키는 ValueError — 조용히 버리지 않는다."""
    excluded = sorted(set(fields) & set(EXCLUDED_FIELDS))
    if excluded:
        raise ValueError(f"입력 지문에 넣을 수 없는 필드: {excluded}")
    unknown = sorted(set(fields) - set(INPUT_FIELDS))
    if unknown:
        raise ValueError(f"알 수 없는 입력 지문 필드: {unknown}")
    missing = sorted(set(INPUT_FIELDS) - set(fields))
    if missing:
        raise ValueError(f"입력 지문 필드 누락: {missing}")
    if fields["ssot_status"] not in SSOT_STATUSES:
        raise ValueError(f"알 수 없는 ssot_status: {fields['ssot_status']!r}")
    if fields["engine_basis"] not in ENGINE_BASES:
        raise ValueError(f"알 수 없는 engine_basis: {fields['engine_basis']!r}")
    return {k: fields[k] for k in INPUT_FIELDS}


def input_fp_hash(fingerprint: dict) -> str:
    """입력 지문 해시. build_input_fingerprint() 결과(INPUT_FIELDS와 정확히 같은 키)만 받는다."""
    if set(fingerprint) != set(INPUT_FIELDS):
        raise ValueError("build_input_fingerprint()로 만든 입력 지문만 해시할 수 있습니다")
    return _sha256(canonical_json(fingerprint))


# ── SHA-256 형식 검증 (W2, 사용자 결정 C) ──────────────────────────────

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
# 입력 지문 필드 중 SHA-256으로 정의된 것. 필수 필드는 None 불가, 선택 필드는 None일 때 사유가 따로 있어야 한다.
SHA256_REQUIRED_FIELDS = ("content_hash", "policy_fingerprint")
SHA256_OPTIONAL_FIELDS = ("ssot_items_hash", "examples_hash", "engine_hash")


def is_sha256(value) -> bool:
    """64자리 소문자 16진수 문자열인지(대문자·공백·길이 오류는 False)."""
    return isinstance(value, str) and bool(_SHA256_RE.fullmatch(value))


def validate_sha256(field: str, value, *, optional: bool = False) -> None:
    """SHA-256 필드 형식 검증. optional이면 None을 허용하고, 값이 있으면 형식을 검사한다."""
    if value is None:
        if optional:
            return
        raise ValueError(f"{field}: 필수 SHA-256 값이 없습니다")
    if not is_sha256(value):
        raise ValueError(f"{field}: 64자리 소문자 16진수가 아닙니다: {value!r}")


def validate_fingerprint_hashes(fingerprint: dict) -> None:
    """build_input_fingerprint() 결과의 SHA-256 필드를 일괄 검증한다(None 사유 확인은 판정 단계 책임)."""
    for f in SHA256_REQUIRED_FIELDS:
        validate_sha256(f, fingerprint.get(f))
    for f in SHA256_OPTIONAL_FIELDS:
        validate_sha256(f, fingerprint.get(f), optional=True)
