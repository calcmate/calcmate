# -*- coding: utf-8 -*-
"""tests/test_content_splitter.py — IRP-23

adapters/db/content_splitter.py의 분할/재조립/무결성검증 순수 함수를 검증한다.
DB/Sheets 접근 없음(순수 함수 테스트).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from adapters.db.content_splitter import (
    split_content, reassemble, verify_integrity, IntegrityError, MAX_CHARS,
)


def _roundtrip_ok(content: str) -> bool:
    parts = split_content(content)
    assert verify_integrity(parts) is True
    return reassemble(parts) == content


# ── 경계값 케이스 ───────────────────────────────────────────────
def test_a1_49999_chars_single_part():
    content = "가" * 49999
    parts = split_content(content)
    assert len(parts) == 1
    assert parts[0]["total_parts"] == 1
    assert _roundtrip_ok(content)


def test_a2_50000_chars_exact_boundary_single_part():
    content = "x" * 50000
    parts = split_content(content)
    assert len(parts) == 1
    assert len(parts[0]["content"]) == 50000
    assert _roundtrip_ok(content)


def test_a3_50001_chars_two_parts():
    content = "x" * 50001
    parts = split_content(content)
    assert len(parts) == 2
    assert len(parts[0]["content"]) == 50000
    assert len(parts[1]["content"]) == 1
    assert _roundtrip_ok(content)


def test_a4_100000_chars_two_parts():
    content = "y" * 100000
    parts = split_content(content)
    assert len(parts) == 2
    assert all(len(p["content"]) == 50000 for p in parts)
    assert _roundtrip_ok(content)


def test_a5_100001_chars_three_parts():
    content = "z" * 100001
    parts = split_content(content)
    assert len(parts) == 3
    assert len(parts[2]["content"]) == 1
    assert _roundtrip_ok(content)


def test_a6_empty_string_single_empty_part():
    parts = split_content("")
    assert len(parts) == 1
    assert parts[0]["content"] == ""
    assert parts[0]["total_parts"] == 1
    assert _roundtrip_ok("")


def test_a7_korean_unicode_80000_chars():
    content = "가나다라마바사아자차" * 8000   # 80,000자
    assert len(content) == 80000
    parts = split_content(content)
    assert len(parts) == 2
    assert _roundtrip_ok(content)


def test_a8_html_css_js_with_newlines_104000_chars():
    block = "<div>\n  <style>.a{color:red}</style>\n  <script>function f(){return 1;}</script>\n</div>\n"
    content = block * (104000 // len(block) + 1)
    content = content[:104000]
    assert len(content) == 104000
    parts = split_content(content)
    assert len(parts) == 3
    assert _roundtrip_ok(content)


def test_a9_max_chars_is_50000_by_default():
    assert MAX_CHARS == 50000


# ── part_no 정렬 비의존 재조립 ───────────────────────────────────
def test_b1_reassemble_independent_of_input_order():
    content = "a" * 50000 + "b" * 50000 + "c" * 10
    parts = split_content(content)
    assert len(parts) == 3
    shuffled = [parts[2], parts[0], parts[1]]
    assert reassemble(shuffled) == content


# ── 무결성 검증 실패 케이스 ───────────────────────────────────────
def test_c1_duplicate_part_no_fails():
    parts = split_content("x" * 100001)
    parts[1]["part_no"] = parts[0]["part_no"]   # 중복 생성
    with pytest.raises(IntegrityError):
        verify_integrity(parts)


def test_c2_missing_part_no_fails():
    parts = split_content("x" * 100001)   # 3 parts, 0/1/2
    parts.pop(1)   # part_no=1 제거 → 0,2만 남음(연속 아님)
    with pytest.raises(IntegrityError):
        verify_integrity(parts)


def test_c3_wrong_total_parts_fails():
    parts = split_content("x" * 100001)
    parts[0]["total_parts"] = 999
    with pytest.raises(IntegrityError):
        verify_integrity(parts)


def test_c4_wrong_part_hash_fails():
    parts = split_content("x" * 100001)
    parts[0]["content_hash"] = "0" * 64
    with pytest.raises(IntegrityError):
        verify_integrity(parts)


def test_c5_wrong_full_hash_fails():
    parts = split_content("x" * 100001)
    for p in parts:
        p["full_content_hash"] = "0" * 64
    with pytest.raises(IntegrityError):
        verify_integrity(parts)


def test_c6_empty_parts_list_fails():
    with pytest.raises(IntegrityError):
        verify_integrity([])
