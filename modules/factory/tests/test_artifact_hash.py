# -*- coding: utf-8 -*-
"""
CALCMATE-FACTORY-M4A-CALCMATE-ARTIFACT-V1-HASH-IMPLEMENTATION-01 — calcmate-artifact-v1 독립 단위 테스트

modules.artifact_hash 만 검증한다. Factory 게이트·ReleaseManifest·Build·Deploy 와 무관하다.
기대 해시는 테스트 안에서 계약 문구 그대로 직렬화한 바이트로 독립 계산해 대조한다
(구현 함수를 기대값 계산에 쓰지 않는다). 파일·네트워크·DB 에 접근하지 않는다.
"""

import copy
import hashlib

import pytest

from modules.artifact_hash import (
    CONTRACT_ID,
    ArtifactHashError,
    compute_artifact_hash,
    serialize_artifact,
)

_HEX64 = set("0123456789abcdef")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _expected(files: dict) -> str:
    """계약 문구를 그대로 옮긴 독립 기준 구현 (정렬 순서 하드코딩: index.html, script.js, style.css)."""
    out = b"calcmate-artifact-v1\n"
    for name in ("index.html", "script.js", "style.css"):
        if name in files:
            data = files[name].encode("utf-8")
            out += f"{name}\n1\n{len(data)}\n{_sha(data)}\n".encode("utf-8")
        else:
            out += f"{name}\n0\n0\n{_sha(b'')}\n".encode("utf-8")
    return _sha(out)


def _ok(h: str) -> bool:
    return isinstance(h, str) and len(h) == 64 and set(h) <= _HEX64


FULL = {"index.html": "<html>ok</html>", "style.css": "body{}", "script.js": "var A=1;"}


# ---------------------------------------------------------------------------
# 정상 입력
# ---------------------------------------------------------------------------

def test_contract_id():
    assert CONTRACT_ID == "calcmate-artifact-v1"


def test_index_only():
    files = {"index.html": "<html></html>"}
    h = compute_artifact_hash(files)
    assert _ok(h) and h == _expected(files)


def test_all_three_files():
    assert compute_artifact_hash(FULL) == _expected(FULL)


def test_optional_keys_absent_serialization_exact():
    files = {"index.html": "X"}
    empty = _sha(b"")
    expected_bytes = (
        b"calcmate-artifact-v1\n"
        + f"index.html\n1\n1\n{_sha(b'X')}\n".encode()
        + f"script.js\n0\n0\n{empty}\n".encode()
        + f"style.css\n0\n0\n{empty}\n".encode()
    )
    assert serialize_artifact(files) == expected_bytes
    assert compute_artifact_hash(files) == _sha(expected_bytes)


def test_optional_keys_present_empty_string():
    files = {"index.html": "X", "style.css": "", "script.js": ""}
    s = serialize_artifact(files)
    assert f"style.css\n1\n0\n{_sha(b'')}\n".encode() in s
    assert f"script.js\n1\n0\n{_sha(b'')}\n".encode() in s
    assert compute_artifact_hash(files) == _expected(files)


def test_bom_is_hashed_as_is():
    with_bom = {"index.html": "﻿<html></html>"}
    without = {"index.html": "<html></html>"}
    assert compute_artifact_hash(with_bom) == _expected(with_bom)
    assert compute_artifact_hash(with_bom) != compute_artifact_hash(without)
    assert b"index.html\n1\n16\n" in serialize_artifact(with_bom)       # BOM 3바이트 + 13바이트


def test_crlf_is_hashed_as_is():
    crlf = {"index.html": "a\r\nb"}
    lf = {"index.html": "a\nb"}
    assert compute_artifact_hash(crlf) == _expected(crlf)
    assert compute_artifact_hash(crlf) != compute_artifact_hash(lf)


def test_unicode_content_utf8_bytes_and_no_nfc():
    nfc = {"index.html": "계산기 é"}          # é (NFC)
    nfd = {"index.html": "계산기 é"}         # e + combining acute (NFD)
    assert compute_artifact_hash(nfc) == _expected(nfc)
    assert compute_artifact_hash(nfc) != compute_artifact_hash(nfd)   # 정규화하지 않음
    data = "계산기 é".encode("utf-8")
    assert f"index.html\n1\n{len(data)}\n".encode() in serialize_artifact(nfc)


def test_repeatable():
    assert len({compute_artifact_hash(FULL) for _ in range(20)}) == 1


def test_insertion_order_independent():
    a = {"index.html": "i", "style.css": "s", "script.js": "j"}
    b = {"script.js": "j", "style.css": "s", "index.html": "i"}
    assert list(a) != list(b)
    assert compute_artifact_hash(a) == compute_artifact_hash(b)


def test_input_not_mutated():
    files = {"index.html": "i", "style.css": "s", "_formula_valid": True, "_formula_msg": "OK"}
    before = copy.deepcopy(files)
    order = list(files)
    compute_artifact_hash(files)
    serialize_artifact(files)
    assert files == before and list(files) == order


def test_metadata_keys_excluded_from_hash():
    base = {"index.html": "i", "style.css": "s", "script.js": "j"}
    with_meta = dict(base, _formula_valid=True, _formula_msg="OK")
    other_meta = dict(base, _formula_valid=False, _formula_msg="다른 메시지")
    assert compute_artifact_hash(base) == compute_artifact_hash(with_meta) == compute_artifact_hash(other_meta)
    assert b"_formula" not in serialize_artifact(with_meta)


def test_real_generator_shapes_accepted():
    # app_generator.generate_calculator / _generate_tier2b 반환 형식 (값은 임의)
    standard = {"index.html": "<h>", "style.css": "c", "script.js": "j",
                "_formula_valid": True, "_formula_msg": "OK"}
    tier2b = {"index.html": "<h>", "style.css": "", "script.js": "",
              "_formula_valid": True, "_formula_msg": "Tier2-B — DB 템플릿 직접 사용(재생성 아님)"}
    assert _ok(compute_artifact_hash(standard)) and _ok(compute_artifact_hash(tier2b))


# ---------------------------------------------------------------------------
# 구분 및 경계
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["style.css", "script.js"])
def test_missing_vs_empty_differ(name):
    missing = {"index.html": "i"}
    empty = {"index.html": "i", name: ""}
    assert compute_artifact_hash(missing) != compute_artifact_hash(empty)


def test_file_boundary_collision_resolved():
    # 운영 _snapshot_hash(구분자 없는 연결)에서는 같아지는 경계 이동 사례
    a = {"index.html": "ab", "style.css": "c", "script.js": ""}
    b = {"index.html": "a", "style.css": "bc", "script.js": ""}
    assert (a["index.html"] + a["style.css"] + a["script.js"]) == (b["index.html"] + b["style.css"] + b["script.js"])
    assert compute_artifact_hash(a) != compute_artifact_hash(b)


def test_name_bound_to_content():
    a = {"index.html": "i", "style.css": "X", "script.js": "Y"}
    b = {"index.html": "i", "style.css": "Y", "script.js": "X"}      # 내용 맞바꿈
    assert compute_artifact_hash(a) != compute_artifact_hash(b)


@pytest.mark.parametrize("name", ["index.html", "style.css", "script.js"])
def test_each_content_change_changes_hash(name):
    changed = dict(FULL)
    changed[name] = FULL[name] + " "
    assert compute_artifact_hash(changed) != compute_artifact_hash(FULL)


@pytest.mark.parametrize("name", ["style.css", "script.js"])
def test_presence_change_changes_hash(name):
    without = {k: v for k, v in FULL.items() if k != name}
    assert compute_artifact_hash(without) != compute_artifact_hash(FULL)


def test_record_order_is_byte_sorted_and_all_three_present():
    s = serialize_artifact({"index.html": "i"})
    assert s.startswith(b"calcmate-artifact-v1\n")
    positions = [s.index(n.encode() + b"\n") for n in ("index.html", "script.js", "style.css")]
    assert positions == sorted(positions)
    assert s.count(b"\n") == 1 + 3 * 4


# ---------------------------------------------------------------------------
# 오류 (일관된 예외 타입 ArtifactHashError, 구체적 메시지)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [None, "index.html", ["index.html"], (("index.html", "x"),), 1])
def test_non_dict_input(bad):
    with pytest.raises(ArtifactHashError, match="must be a dict"):
        compute_artifact_hash(bad)


def test_index_missing():
    with pytest.raises(ArtifactHashError, match="required file 'index.html' is missing"):
        compute_artifact_hash({"style.css": "s"})


@pytest.mark.parametrize("key", ["main.js", "index.htm", "INDEX.HTML", "assets/logo.png", "style.css ", ""])
def test_unknown_file_key(key):
    with pytest.raises(ArtifactHashError, match="unknown key"):
        compute_artifact_hash({"index.html": "i", key: "x"})


@pytest.mark.parametrize("key", ["_extra", "_formula_hash", "_", "__formula_valid"])
def test_unregistered_underscore_key(key):
    with pytest.raises(ArtifactHashError, match="unknown key"):
        compute_artifact_hash({"index.html": "i", key: "x"})


@pytest.mark.parametrize("name,value", [
    ("index.html", None), ("index.html", b"<html>"), ("style.css", 1), ("script.js", ["x"]),
])
def test_non_str_content(name, value):
    files = {"index.html": "i"}
    files[name] = value
    with pytest.raises(ArtifactHashError, match="must be str"):
        compute_artifact_hash(files)


@pytest.mark.parametrize("key", [1, None, b"index.html", ("index.html",)])
def test_non_str_key(key):
    with pytest.raises(ArtifactHashError, match="key must be str"):
        compute_artifact_hash({"index.html": "i", key: "x"})


def test_utf8_unencodable_content():
    with pytest.raises(ArtifactHashError, match="not UTF-8 encodable"):
        compute_artifact_hash({"index.html": "bad \ud800 surrogate"})


@pytest.mark.parametrize("key,value", [
    ("_formula_valid", "True"), ("_formula_valid", 1), ("_formula_valid", None),
    ("_formula_msg", None), ("_formula_msg", 0), ("_formula_msg", b"OK"),
])
def test_metadata_value_type_invalid(key, value):
    with pytest.raises(ArtifactHashError, match=f"metadata '{key}' must be"):
        compute_artifact_hash({"index.html": "i", key: value})


def test_errors_are_value_error_subclass_and_not_swallowed():
    assert issubclass(ArtifactHashError, ValueError)
    with pytest.raises(ArtifactHashError):
        serialize_artifact({"index.html": "i", "other.txt": "x"})
