# -*- coding: utf-8 -*-
"""T1-A: Registry v2/v3 읽기 호환 계층(resolve) 검증."""

import copy

import pytest

from modules.registry_loader import (
    _is_empty_value,
    load_registry,
    load_registry_v3,
    resolve,
)


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    """이 파일의 기대값은 2026년 기준이다. 전역으로 고정하면 함께 도는 다른 검사의 날짜까지 바뀐다."""
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-31")


def test_resolve_returns_entry_for_every_v2_slug():
    v2 = load_registry()
    for slug in v2:
        entry = resolve(slug)
        assert isinstance(entry, dict), slug
        assert entry.get("slug") == slug


def test_resolve_returns_none_for_missing_slug():
    assert resolve("") is None
    assert resolve("does-not-exist") is None


def test_resolve_preserves_non_empty_v2_operational_fields():
    v2 = load_registry()
    for slug, base in v2.items():
        merged = resolve(slug)
        for key, value in (base or {}).items():
            if _is_empty_value(value):
                continue
            assert merged.get(key) == value, (slug, key)


def test_resolve_contains_v3_only_fields():
    v2 = load_registry()
    v3 = load_registry_v3()
    for slug in v2:
        merged = resolve(slug)
        for key in (v3.get(slug) or {}):
            if key not in (v2.get(slug) or {}):
                assert key in merged, (slug, key)


def test_resolve_fills_empty_shared_fields_from_v3():
    v2 = load_registry()
    v3 = load_registry_v3()
    for slug in v2:
        merged = resolve(slug)
        for key, v3_value in (v3.get(slug) or {}).items():
            v2_value = (v2.get(slug) or {}).get(key)
            if key in (v2.get(slug) or {}) and _is_empty_value(v2_value) and not _is_empty_value(v3_value):
                assert merged.get(key) == v3_value, (slug, key)


def test_resolve_preserves_rate_schedule():
    v2 = load_registry()
    for slug, base in v2.items():
        if "rate_schedule" in (base or {}):
            assert resolve(slug).get("rate_schedule") == base["rate_schedule"], slug


def test_resolve_carries_legal_requirement_from_v3():
    v3 = load_registry_v3()
    for slug, entry in v3.items():
        if "legal_requirement" in (entry or {}):
            assert resolve(slug).get("legal_requirement") == entry["legal_requirement"], slug


def test_resolve_does_not_mutate_cached_sources():
    v2_before = copy.deepcopy(load_registry())
    v3_before = copy.deepcopy(load_registry_v3())
    for slug in load_registry():
        resolve(slug)
    assert load_registry() == v2_before
    assert load_registry_v3() == v3_before


def test_resolve_force_reload_returns_dict():
    slug = next(iter(load_registry()))
    entry = resolve(slug, force=True)
    assert isinstance(entry, dict)
    assert entry.get("slug") == slug