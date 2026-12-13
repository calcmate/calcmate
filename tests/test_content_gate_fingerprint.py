# -*- coding: utf-8 -*-
"""tests/test_content_gate_fingerprint.py — CQ24-D3 W1 판정 입력 지문 계약 테스트.

계약 문서: docs/calculator_factory/CQ24-D3_판정_지문_계약.md
4b/4c만 실제 생성기(메모리 생성, 파일 쓰기 없음)와 _site 스냅샷(읽기만)을 사용한다. DB 접근 없음.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.content_gate import fingerprint as fp

BASE = dict(
    target_slug="loan-repayment-calculator", calc_id="calc_x",
    content_hash="c" * 64, ssot_status="NOT_REGISTERED", ssot_version=None, ssot_items_hash=None,
    examples_hash="e" * 64, engine_basis="generated", engine_hash="g" * 64,
    gate_version="g-calc@1", policy_fingerprint="p" * 64,
)


# ── 1·8: 실행 메타데이터·증거 필드는 입력 지문에 들어갈 수 없고 해시에 영향 없음 ──

@pytest.mark.parametrize("field", fp.EXCLUDED_FIELDS)
def test_excluded_fields_rejected(field):
    with pytest.raises(ValueError, match="넣을 수 없는"):
        fp.build_input_fingerprint(**BASE, **{field: "x"})


def test_run_metadata_does_not_change_hash():
    a = {"run_id": "r1", "executed_at": "2026-10-26T00:00:00Z", "evidence_ref": "a.json", "evidence_sha256": "1" * 64}
    b = {"run_id": "r2", "executed_at": "2026-10-27T00:00:00Z", "evidence_ref": "moved/a.json", "evidence_sha256": "2" * 64}
    rec_a = {"input": fp.build_input_fingerprint(**BASE), **a}
    rec_b = {"input": fp.build_input_fingerprint(**BASE), **b}
    assert fp.input_fp_hash(rec_a["input"]) == fp.input_fp_hash(rec_b["input"])


def test_unknown_and_missing_fields_rejected():
    with pytest.raises(ValueError, match="알 수 없는"):
        fp.build_input_fingerprint(**BASE, extra=1)
    partial = dict(BASE)
    partial.pop("engine_hash")
    with pytest.raises(ValueError, match="누락"):
        fp.build_input_fingerprint(**partial)


def test_input_fp_hash_requires_built_fingerprint():
    with pytest.raises(ValueError):
        fp.input_fp_hash({"target_slug": "x"})


# ── 2·7: 입력 요소를 하나씩 바꾸면 해시가 바뀐다 ──

@pytest.mark.parametrize("field, value", [
    ("target_slug", "other"), ("calc_id", "calc_y"), ("content_hash", "d" * 64),
    ("ssot_status", "REGISTERED_EMPTY"), ("ssot_version", "v2"), ("ssot_items_hash", "s" * 64),
    ("examples_hash", None), ("engine_basis", "built"), ("engine_hash", "h" * 64),
    ("gate_version", "g-calc@2"), ("policy_fingerprint", "q" * 64),
])
def test_each_input_field_changes_hash(field, value):
    base = fp.input_fp_hash(fp.build_input_fingerprint(**BASE))
    changed = fp.input_fp_hash(fp.build_input_fingerprint(**{**BASE, field: value}))
    assert base != changed


def test_invalid_enum_values_rejected():
    with pytest.raises(ValueError):
        fp.build_input_fingerprint(**{**BASE, "ssot_status": "EMPTY"})
    with pytest.raises(ValueError):
        fp.build_input_fingerprint(**{**BASE, "engine_basis": "live"})


POLICY = dict(gate_version="g-calc@1", numscan_version="numscan@1", tolerance_policy_ref=None,
              skip_policy_refs=["skip-a@1"], required_gates_set=["G-CALC", "G-LEGAL-CURRENT"])


@pytest.mark.parametrize("field, value", [
    ("gate_version", "g-calc@2"),
    ("numscan_version", "numscan@2"),
    ("tolerance_policy_ref", "CQ-12/13@1"),
    ("skip_policy_refs", ["skip-a@2"]),
    ("required_gates_set", ["G-CALC"]),
])
def test_policy_components_change_policy_fingerprint(field, value):
    assert fp.policy_fingerprint(**POLICY) != fp.policy_fingerprint(**{**POLICY, field: value})


def test_policy_fingerprint_order_independent_and_undecided_explicit():
    a = fp.policy_fingerprint(**POLICY)
    b = fp.policy_fingerprint(**{**POLICY, "required_gates_set": ["G-LEGAL-CURRENT", "G-CALC"]})
    assert a == b
    assert fp.policy_fingerprint(**POLICY) == fp.policy_fingerprint(**{**POLICY, "tolerance_policy_ref": ""})


def test_policy_fingerprint_requires_gate_version():
    with pytest.raises(ValueError):
        fp.policy_fingerprint(**{**POLICY, "gate_version": ""})


# ── 패키지 A(D-01·D-05): 버전 필수화·결정성·STALE ──

def test_policy_fingerprint_deterministic():
    assert fp.policy_fingerprint(**POLICY) == fp.policy_fingerprint(**dict(POLICY))
    assert fp.is_sha256(fp.policy_fingerprint(**POLICY))


@pytest.mark.parametrize("field", fp.POLICY_VERSION_FIELDS)
def test_policy_version_missing_raises_value_error(field):
    kwargs = {k: x for k, x in POLICY.items() if k != field}
    with pytest.raises(ValueError, match=field):
        fp.policy_fingerprint(**kwargs)


@pytest.mark.parametrize("field", fp.POLICY_VERSION_FIELDS)
@pytest.mark.parametrize("bad", ["", "   "])
def test_policy_version_empty_raises_value_error(field, bad):
    with pytest.raises(ValueError, match=field):
        fp.policy_fingerprint(**{**POLICY, field: bad})


@pytest.mark.parametrize("field", fp.POLICY_VERSION_FIELDS)
@pytest.mark.parametrize("bad", [None, 1, 1.0, b"numscan@1", ["numscan@1"]])
def test_policy_version_non_string_raises_value_error(field, bad):
    with pytest.raises(ValueError, match=field):
        fp.policy_fingerprint(**{**POLICY, field: bad})


@pytest.mark.parametrize("field, value", [("numscan_version", "numscan@2"), ("gate_version", "content-gate@2")])
def test_version_change_makes_previous_verdict_stale(field, value):
    from modules.content_gate import verdict as v
    old_pf = fp.policy_fingerprint(**POLICY)
    new_pf = fp.policy_fingerprint(**{**POLICY, field: value})
    assert old_pf != new_pf
    old_fp = fp.input_fp_hash(fp.build_input_fingerprint(**{**BASE, "policy_fingerprint": old_pf}))
    new_fp = fp.input_fp_hash(fp.build_input_fingerprint(**{**BASE, "policy_fingerprint": new_pf}))
    assert old_fp != new_fp
    assert v.effective_status("PASS", old_fp, new_fp) == v.STALE
    assert v.effective_status("PASS", old_fp, old_fp) == "PASS"   # 같은 버전이면 재사용 가능(대조군)


def test_gate_version_constant_and_current_policy_fingerprint():
    from modules.content_gate import numscan as ns, verdict as v
    assert v.GATE_VERSION == "content-gate@3"   # 패키지 B(P-1)로 @1 → @2, IC-1로 @2 → @3
    rest = {k: x for k, x in POLICY.items() if k not in fp.POLICY_VERSION_FIELDS}
    cur = v.current_policy_fingerprint(numscan_version=ns.NUMSCAN_VERSION, **rest)
    assert cur == fp.policy_fingerprint(gate_version="content-gate@3", numscan_version="numscan@2", **rest)
    # @1 시절 정책 지문과 달라야 한다(@1 기준 판정은 STALE 대상)
    assert cur != fp.policy_fingerprint(gate_version="content-gate@1", numscan_version="numscan@1", **rest)
    with pytest.raises(ValueError, match="numscan_version"):
        v.current_policy_fingerprint(numscan_version="", **rest)


# ── 3: 줄바꿈 정규화, 앞뒤 공백 보존 ──

def test_content_hash_newline_normalization():
    lf = "<p>a</p>\n<p>b</p>\n"
    assert fp.content_hash(lf) == fp.content_hash(lf.replace("\n", "\r\n")) == fp.content_hash(lf.replace("\n", "\r"))


def test_content_hash_preserves_surrounding_whitespace():
    assert fp.content_hash("abc") != fp.content_hash(" abc") != fp.content_hash("abc ")


def test_content_hash_rejects_non_str():
    with pytest.raises(TypeError):
        fp.content_hash(None)


# ── 6: 결정성, NaN 거부, 예시 지문 ──

def test_canonical_json_deterministic_and_rejects_nan():
    assert fp.canonical_json({"b": 1, "a": [1, 2]}) == fp.canonical_json({"a": [1, 2], "b": 1})
    with pytest.raises(ValueError):
        fp.canonical_json({"x": float("nan")})


def test_examples_hash_none_for_missing_or_empty():
    assert fp.examples_hash(None) is None
    assert fp.examples_hash([]) is None
    ex = [{"inputs": {"principal": 1}, "result": {"m": 2}, "required": True}]
    assert fp.examples_hash(ex) == fp.examples_hash([{"required": True, "result": {"m": 2}, "inputs": {"principal": 1}}])
    with pytest.raises(TypeError):
        fp.examples_hash({"inputs": {}})


# ── 5: SSOT items 지문 ──

def test_ssot_items_hash_not_registered_is_none():
    assert fp.ssot_items_hash("NOT_REGISTERED", []) is None
    assert fp.ssot_items_hash("LOAD_ERROR", None) is None


def test_ssot_items_hash_registered_states():
    assert fp.ssot_items_hash("REGISTERED_EMPTY", []) == fp._sha256("[]")
    assert fp.ssot_items_hash("REGISTERED_WITH_ITEMS", [{"item": "a"}]) is not None
    with pytest.raises(ValueError):
        fp.ssot_items_hash("REGISTERED_WITH_ITEMS", [])
    with pytest.raises(ValueError):
        fp.ssot_items_hash("REGISTERED_EMPTY", [{"item": "a"}])
    with pytest.raises(ValueError):
        fp.ssot_items_hash("UNKNOWN", [])


# ── 4: 엔진 블록 경계 ──

COMPUTE = 'window.computeResult = function(inputs){\n  var out = {};\n  return out;\n};\n'
ASSETS = "function num(v){ return v; }\n// w.computeResult 사용\n"


def test_extract_stops_before_cta_and_faq():
    script = ASSETS + "\n\n" + COMPUTE + '\nwindow.SM_CTA_RULES = {"a": 1};\nwindow.SM_DYNAMIC_FAQ = [1];\n'
    assert fp.extract_engine_block(script) == COMPUTE.rstrip()


def test_extract_stops_before_faq_only():
    script = ASSETS + "\n\n" + COMPUTE + 'window.SM_DYNAMIC_FAQ = [1];\n'
    assert fp.extract_engine_block(script) == COMPUTE.rstrip()


def test_extract_to_eof_without_markers_and_crlf():
    script = (ASSETS + "\n\n" + COMPUTE + "\n\n").replace("\n", "\r\n")
    assert fp.extract_engine_block(script) == COMPUTE.rstrip()


def test_extract_marker_not_at_line_start_is_ignored():
    body = 'window.computeResult = function(inputs){\n  var s = "x window.SM_CTA_RULES = y";\n  return {};\n};'
    assert fp.extract_engine_block(body) == body


def test_extract_without_start_returns_none_with_reason():
    assert fp.extract_engine_block(ASSETS) is None
    out = fp.engine_fingerprints(None, ASSETS, None)
    assert out["engine_built_hash"] is None and out["engine_built_reason"] == fp.NO_ENGINE_BLOCK
    assert out["engine_generated_reason"] == "NOT_PROVIDED" and out["engine_deployed_reason"] == "NOT_PROVIDED"


def test_engine_fingerprints_generated_equals_built_for_same_compute():
    script = ASSETS + "\n\n" + COMPUTE + '\nwindow.SM_CTA_RULES = {};\n'
    out = fp.engine_fingerprints(COMPUTE, script, script)
    assert out["engine_generated_hash"] == out["engine_built_hash"] == out["engine_deployed_hash"]


# ── 4b·4c: 실제 생성기 일관성 / 대출 생성본≠배포본 (메모리 생성, _site 읽기만) ──

@pytest.mark.parametrize("slug", ["loan-repayment-calculator", "unemployment-benefit"])
def test_generator_consistency_extract_equals_compute(slug):
    from modules import app_generator as AG
    calc = {"slug": slug}
    script = AG.generate_js(calc)
    assert script.count(fp.ENGINE_START) == 1
    assert fp.extract_engine_block(script) == fp.normalize_engine_source(AG._compute_js(calc))


def test_unemployment_generated_script_has_appended_blocks():
    """경계 규칙이 필요한 이유: 생성기가 computeResult 뒤에 CTA/FAQ를 덧붙이는 계산기가 있다."""
    from modules import app_generator as AG
    script = AG.generate_js({"slug": "unemployment-benefit"})
    assert any(("\n" + m) in script for m in fp.ENGINE_END_MARKERS)


def test_loan_generated_differs_from_deployed_snapshot():
    from modules import app_generator as AG
    deployed = (ROOT / "data" / "workspace" / "_site" / "loan-repayment-calculator" / "script.js").read_text(encoding="utf-8")
    out = fp.engine_fingerprints(AG._compute_js({"slug": "loan-repayment-calculator"}), None, deployed)
    assert out["engine_generated_hash"] and out["engine_deployed_hash"]
    assert out["engine_generated_hash"] != out["engine_deployed_hash"]
