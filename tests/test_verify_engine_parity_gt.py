# -*- coding: utf-8 -*-
"""tests/test_verify_engine_parity_gt.py — scripts/verify_engine_parity_gt.py 단위 테스트.

독립 검증 스크립트의 헬퍼·각 계산기 검증 함수·main() 반환 코드를 검증한다.
Contract 파일은 수정하지 않고, 변조는 _load를 monkeypatch하여 수행한다.
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import verify_engine_parity_gt as vep  # noqa: E402

import pytest

CONTRACT_DIR = ROOT / "docs" / "contract_schema" / "instances"




# ── 헬퍼 ──────────────────────────────────────────────────────────────────────
def test_floor10():
    from decimal import Decimal
    assert vep._floor10(Decimal("1234.5")) == Decimal("1230")
    assert vep._floor10(Decimal("10")) == Decimal("10")
    assert vep._floor10(Decimal("9")) == Decimal("0")


def test_clamp():
    assert vep._clamp(5, 1, 10) == 5
    assert vep._clamp(0, 1, 10) == 1
    assert vep._clamp(100, 1, 10) == 10


def test_r_round_half_up():
    from decimal import Decimal
    assert vep._r(Decimal("2.5"), "1") == Decimal("3")
    assert vep._r(Decimal("2.4"), "1") == Decimal("2")


# ── 각 계산기: 5건 전부 일치 ───────────────────────────────────────────────────
@pytest.mark.parametrize("slug,fn", vep.VERIFIERS)
def test_each_verifier_all_pass(slug, fn):
    results = fn()
    assert len(results) == len(vep._load(slug)), f"{slug}: {len(results)} cases"
    assert all(r[3] for r in results), f"{slug}: {[r for r in results if not r[3]]}"


# ── main() 반환 코드 ──────────────────────────────────────────────────────────
def test_verifiers_match_contracts_with_cases():
    """VERIFIERS 목록은 test_cases가 비어있지 않은 모든 계약 파일과 일치해야 한다."""
    contract_slugs = set()
    for p in CONTRACT_DIR.glob("*.yaml"):
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("test_cases"):
            contract_slugs.add(data.get("slug") or p.stem)
    verifier_slugs = {s for s, _ in vep.VERIFIERS}
    assert verifier_slugs == contract_slugs, (
        f"missing: {contract_slugs - verifier_slugs}, extra: {verifier_slugs - contract_slugs}"
    )


def test_main_returns_zero():
    assert vep.main() == 0


def _tamper_bmi(real_load):
    def tampered(slug):
        cases = real_load(slug)
        if slug == "bmi-calculator":
            cases = [dict(c) for c in cases]
            cases[0] = dict(cases[0])
            cases[0]["expected"] = dict(cases[0]["expected"])
            cases[0]["expected"]["bmi"] = 99.99
        return cases
    return tampered


def test_main_returns_one_on_mismatch(monkeypatch):
    monkeypatch.setattr(vep, "_load", _tamper_bmi(vep._load))
    assert vep.main() == 1


# ── 불일치 감지: _load를 변조해 expected를 바꾸면 ok=False ────────────────────
def test_mismatch_detected(monkeypatch):
    monkeypatch.setattr(vep, "_load", _tamper_bmi(vep._load))
    results = vep.verify_bmi()
    assert any(not r[3] for r in results)


# ── 헬퍼 단위: four-insurances 독립 값 ────────────────────────────────────────
def test_four_insurances_first_case_values():
    results = vep.verify_four_insurances()
    tc, got, exp, ok = results[0]
    assert ok
    assert got["national_pension"] == 142500
    assert got["health_insurance"] == 107850
    assert got["long_term_care"] == 14170
    assert got["employment_insurance"] == 27000
    assert got["total"] == 291520




# ── AP-3.5: 계약 ↔ 검증 함수 ↔ 패리티 대상 3자 일치 ──────────────────────────
def test_contract_verifier_parity_target_three_way():
    import modules.engine_parity as EP
    contract_slugs = set()
    for p in CONTRACT_DIR.glob("*.yaml"):
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            continue
        if not data.get("test_cases"):
            continue
        if "tolerance" not in data:
            continue
        if "gt_independence" not in data:
            continue
        contract_slugs.add(data.get("slug") or p.stem)
    parity_slugs = set(EP._PARITY_TARGETS)
    verifier_slugs = {s for s, _ in vep.VERIFIERS}
    assert parity_slugs == contract_slugs, (
        f"parity vs contract mismatch: {parity_slugs ^ contract_slugs}"
    )
    assert parity_slugs.issubset(verifier_slugs), (
        f"parity targets without verifier: {parity_slugs - verifier_slugs}"
    )


# ── AP-7.2: 법령 기간표 ───────────────────────────────────────────────────────
def test_law_table_requires_single_period_covering_case():
    table = [("2026-01-01", "2026-12-31", "a"), ("2027-01-01", None, "b")]
    assert vep._law_on(table, "2026-12-31", "2026-12-31") == "a"
    assert vep._law_on(table, "2027-01-01") == "b"
    for start, end in [("2025-12-31", "2025-12-31"), ("2026-06-01", "2027-01-01"), ("2026-06-01", None)]:
        with pytest.raises(ValueError):
            vep._law_on(table, start, end)
    with pytest.raises(ValueError):
        vep._case_law(table, {"input": {"gross_income": 1}})      # 기준일을 알 수 없는 케이스


def test_four_insurances_2027_pension_rate_is_five_percent():
    by = {(tc["input"]["monthly_salary"], tc["effective_from"]): got
          for tc, got, _, ok in vep.verify_four_insurances() if ok and "age" not in tc["input"]}      # 나이·비과세를 넣은 사례(AP-8.2) 제외
    assert by[(3000000, "2026-07-01")]["national_pension"] == 142500
    assert by[(3000000, "2027-01-01")]["national_pension"] == 150000
