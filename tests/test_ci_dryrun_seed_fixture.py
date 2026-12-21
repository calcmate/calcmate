# -*- coding: utf-8 -*-
"""tests/test_ci_dryrun_seed_fixture.py — CI 드라이런 시드 fixture 검증.

fixture가 레지스트리 v3의 모든 계산기(15종)를 덮고, 누락됐던 7종을 포함하며,
생성기 입력 필드를 갖는지 확인한다.
"""
import json
from pathlib import Path

from modules.registry_loader import load_registry_v3

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "config" / "ci_dryrun_calculators.json"

EXTRA_SLUGS = {
    "annual-leave-remaining", "bmi-calculator", "jeonse-vs-monthly",
    "loan-repayment-calculator", "military-discharge-date",
    "real-estate-brokerage-fee", "자동차_취등록세_계산기",
}


def _rows():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_fixture_covers_all_registry_calculators():
    rows = _rows()
    slugs = {r["slug"] for r in rows}
    assert len(rows) == len(slugs) == 15
    assert slugs == set((load_registry_v3() or {}).keys())
    assert EXTRA_SLUGS <= slugs


def test_fixture_rows_have_generator_fields():
    for r in _rows():
        assert r.get("slug"), r
        assert r.get("name"), r
        assert r.get("status") == "active", r.get("slug")
        for key in ("input_schema", "output_schema"):
            assert isinstance(r.get(key), str), (r.get("slug"), key)
