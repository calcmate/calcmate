# -*- coding: utf-8 -*-
"""Regression tests for the GT independence gate.

Covers:
- contract schema lint rejects blank gt_source and gt_independence != VERIFIED
- engine parity returns UNDETERMINED for both cases
"""
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import lint_contract_schema as LCS  # noqa: E402
import modules.engine_parity as EP  # noqa: E402

BMI = "bmi-calculator"


def _contract_data():
    return yaml.safe_load((EP.CONTRACT_DIR / f"{BMI}.yaml").read_text(encoding="utf-8"))


def _write_contract(tmp_path, data):
    (tmp_path / f"{BMI}.yaml").write_text(
        yaml.safe_dump(data, allow_unicode=True), encoding="utf-8"
    )


def _no_node(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("GT gate should stop before Node runs")
    monkeypatch.setattr(EP, "_run_node_cases", _boom)


# ── lint rejection ────────────────────────────────────────────────────────────
@pytest.mark.parametrize("blank", ["", "   ", "\n\t", None])
def test_lint_rejects_blank_gt_source(blank):
    data = _contract_data()
    data["gt_source"] = blank
    assert data["gt_source"] is None or not str(data["gt_source"]).strip()
    assert "gt_source" in LCS.contract_problems(data)


def test_lint_rejects_missing_gt_source():
    data = _contract_data()
    del data["gt_source"]
    assert "gt_source" in LCS.contract_problems(data)


def test_lint_rejects_unverified_gt_independence():
    data = _contract_data()
    data["gt_independence"] = "UNVERIFIED"
    assert "gt_independence=UNVERIFIED" in LCS.contract_problems(data)


def test_lint_accepts_verified_contract():
    data = _contract_data()
    assert LCS.contract_problems(data) == []


def test_lint_contracts_flags_bad_contract_file(tmp_path):
    data = _contract_data()
    data["gt_source"] = "  "
    data["gt_independence"] = "UNVERIFIED"
    _write_contract(tmp_path, data)
    errors, checked = LCS.lint_contracts(tmp_path)
    assert checked == 1
    problems = errors[f"{BMI}.yaml"]
    assert "gt_source" in problems
    assert "gt_independence=UNVERIFIED" in problems


# ── engine parity UNDETERMINED ────────────────────────────────────────────────
@pytest.mark.parametrize("blank", ["", "   ", None])
def test_engine_parity_blank_gt_source_is_undetermined(monkeypatch, blank):
    _no_node(monkeypatch)
    targets = {BMI: {**EP._PARITY_TARGETS[BMI], "gt_source": blank}}
    r = EP.evaluate_engine_parity(BMI, "window.computeResult=function(){};", targets=targets)
    assert r["status"] == EP.UNDETERMINED
    assert r["reason"] == "GT_SOURCE_MISSING"
    assert r["blocking"] is False
    assert r["counts"]["match"] == 0


def test_engine_parity_missing_gt_source_is_undetermined(monkeypatch):
    _no_node(monkeypatch)
    target = dict(EP._PARITY_TARGETS[BMI])
    target.pop("gt_source", None)
    r = EP.evaluate_engine_parity(BMI, "x", targets={BMI: target})
    assert r["status"] == EP.UNDETERMINED
    assert r["reason"] == "GT_SOURCE_MISSING"


def test_engine_parity_unverified_gt_independence_is_undetermined(monkeypatch):
    _no_node(monkeypatch)
    targets = {BMI: {**EP._PARITY_TARGETS[BMI], "gt_independence": "UNVERIFIED"}}
    r = EP.evaluate_engine_parity(BMI, "window.computeResult=function(){};", targets=targets)
    assert r["status"] == EP.UNDETERMINED
    assert r["reason"] == "GT_INDEPENDENCE_UNVERIFIED"
    assert r["gt"]["independence"] == "UNVERIFIED"
    assert r["blocking"] is False
    assert r["counts"]["match"] == 0


def test_engine_parity_blank_gt_source_takes_priority_over_unverified(monkeypatch):
    _no_node(monkeypatch)
    targets = {BMI: {**EP._PARITY_TARGETS[BMI], "gt_source": " ", "gt_independence": "UNVERIFIED"}}
    r = EP.evaluate_engine_parity(BMI, "x", targets=targets)
    assert r["status"] == EP.UNDETERMINED
    assert r["reason"] == "GT_SOURCE_MISSING"
