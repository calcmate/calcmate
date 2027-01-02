# -*- coding: utf-8 -*-
"""계산기별 코드 등록 정보(AP-9.3 R1). docs/calculator_code.yaml 한 곳에서 읽는다.

전에는 계산기를 하나 추가할 때 review_center, formula_engine, app_generator, example_builder의
목록에 같은 이름을 따로 적었다. 이제 각 모듈의 목록은 이 파일에서 만든다."""
from __future__ import annotations

from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parent.parent / "docs" / "calculator_code.yaml"
KEYS = {"no_formula", "why", "evidence", "smoke_inputs", "notice", "footer", "writer_examples"}
_cache: dict | None = None


def load(path=None) -> dict:
    """{slug: 등록 정보}. 파일이 없거나 형식이 틀리면 멈춘다 — 빈 목록으로 조용히 넘어가지 않는다."""
    global _cache
    if path is None and _cache is not None:
        return _cache
    p = Path(path) if path else PATH
    with open(p, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or not data:
        raise ValueError(f"{p.name}: 계산기 등록 정보가 비었음")
    for slug, entry in data.items():
        if not isinstance(entry, dict):
            raise ValueError(f"{p.name}: {slug}의 등록 정보가 없음")
        unknown = set(entry) - KEYS
        if unknown:
            raise ValueError(f"{p.name}: {slug}에 모르는 항목 {sorted(unknown)}")
        ev = entry.get("evidence")
        if ev is not None and not {"formula_accuracy", "rate_constant"} <= set(ev):
            raise ValueError(f"{p.name}: {slug}의 evidence에는 formula_accuracy와 rate_constant가 모두 필요함")
        if entry.get("no_formula") and ev is None:
            raise ValueError(f"{p.name}: {slug}은(는) 식이 없으므로 evidence가 필요함")
        ex = entry.get("writer_examples")
        if ex is not None and not (ex.get("inputs") and ex.get("outputs")):
            raise ValueError(f"{p.name}: {slug}의 writer_examples에는 inputs와 outputs가 모두 필요함")
    if path is None:
        _cache = data
    return data


def slugs(key: str) -> frozenset:
    """그 항목을 적은 계산기."""
    return frozenset(s for s, e in load().items() if e.get(key))


def values(key: str) -> dict:
    """{slug: 값}. 적은 계산기만."""
    return {s: e[key] for s, e in load().items() if e.get(key) is not None}
