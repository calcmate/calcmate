# -*- coding: utf-8 -*-
"""tests/test_js_node_runner.py — D1-A 공통 Node 실행기 검증."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.js_node_runner import run_calculator


def test_determinism_same_input_twice():
    r1, m1 = run_calculator("bmi-calculator", [{"height_cm": 170, "weight_kg": 70}])
    r2, m2 = run_calculator("bmi-calculator", [{"height_cm": 170, "weight_kg": 70}])
    assert m1["ok"] and m2["ok"]
    assert r1 == r2


def test_batch_ordering_and_individual_results():
    inputs = [{"height_cm": 170, "weight_kg": 70}, {"height_cm": 160, "weight_kg": 50}]
    res, meta = run_calculator("bmi-calculator", inputs)
    assert meta["ok"] and meta["process_calls"] == 1
    assert len(res) == 2
    assert res[0]["bmi"] == 24.22
    assert res[1]["bmi"] == 19.53


def test_missing_script_returns_error_not_fallback():
    res, meta = run_calculator("no-such-slug-xyz", [{"a": 1}])
    assert meta["ok"] is False
    assert meta["error"] and "script.js not found" in meta["error"]
    assert res == [None]


def test_empty_inputs_rejected():
    res, meta = run_calculator("bmi-calculator", [])
    assert meta["ok"] is False
    assert res == []
