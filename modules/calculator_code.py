# -*- coding: utf-8 -*-
"""계산기별 코드 등록 정보(AP-9.3 R1). docs/calculator_code.yaml 한 곳에서 읽는다.

전에는 계산기를 하나 추가할 때 review_center, formula_engine, app_generator, example_builder의
목록에 같은 이름을 따로 적었다. 이제 각 모듈의 목록은 이 파일에서 만든다."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parent.parent / "docs" / "calculator_code.yaml"
TYPES = {"no_formula": bool, "why": str, "evidence": dict, "smoke_inputs": dict, "notice": str, "footer": str,
         "writer_examples": dict}
_cache: dict | None = None


class _Loader(yaml.SafeLoader):
    """같은 이름을 두 번 적으면 앞의 내용이 조용히 사라지므로 멈춘다."""

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=True) for k, _ in node.value]
        twice = sorted({str(k) for k in keys if keys.count(k) > 1})
        if twice:
            raise ValueError(f"같은 이름을 두 번 적음: {', '.join(twice)}")
        return super().construct_mapping(node, deep)


def _has_date(v) -> bool:
    """따옴표 없이 적은 날짜. 계산 코드에 넘길 수 없다."""
    if isinstance(v, dict):
        return any(map(_has_date, v.values()))
    return any(map(_has_date, v)) if isinstance(v, list) else isinstance(v, date)


def load(path=None) -> dict:
    """{slug: 등록 정보}. 파일이 없거나 형식이 틀리면 멈춘다 — 빈 목록으로 조용히 넘어가지 않는다."""
    global _cache
    if path is None and _cache is not None:
        return _cache
    p = Path(path) if path else PATH
    with open(p, encoding="utf-8") as f:
        data = yaml.load(f, _Loader)  # noqa: S506 — SafeLoader를 이어받음
    if not isinstance(data, dict) or not data:
        raise ValueError(f"{p.name}: 계산기 등록 정보가 비었음")
    for slug, entry in data.items():
        if not isinstance(entry, dict):
            raise ValueError(f"{p.name}: {slug}의 등록 정보가 없음")
        unknown = set(entry) - set(TYPES)
        if unknown:
            raise ValueError(f"{p.name}: {slug}에 모르는 항목 {sorted(unknown)}")
        for k, v in entry.items():
            if not isinstance(v, TYPES[k]) or v in ("", {}):
                raise ValueError(f"{p.name}: {slug}의 {k} 형식이 틀리거나 비었음")
        if _has_date(entry):
            raise ValueError(f"{p.name}: {slug}의 날짜는 따옴표로 감싸야 함 (예: '2027-01-01')")
        ev = entry.get("evidence")
        if ev is not None and not all(isinstance(ev.get(k), str) and ev[k] for k in ("formula_accuracy", "rate_constant")):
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
