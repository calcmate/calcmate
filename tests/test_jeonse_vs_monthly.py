# -*- coding: utf-8 -*-
"""전세 vs 월세 비교: 받지 않는 입력과 Registry 상태. 계산값은 test_ap91_batch5.py와 test_cq19_jeonse_monthly_answers.py가 본다."""
import pytest

from modules.app_generator import generate_js
from modules.engine_parity import _run_node_cases
from modules.registry_loader import load_registry, load_registry_v3

SLUG = "jeonse-vs-monthly"
GOOD = {"jeonse_deposit": 300_000_000, "wolse_deposit": 50_000_000, "wolse_amount": 800_000,
        "own_money": None, "loan_rate": None, "savings_rate": 3}


def _run(changes):
    return _run_node_cases(generate_js(load_registry(force=True)[SLUG], {}), [{**GOOD, **c} for c in changes])


@pytest.mark.parametrize("change", [
    {"jeonse_deposit": 0}, {"jeonse_deposit": -1}, {"wolse_deposit": -1}, {"wolse_amount": 0}, {"wolse_amount": -1},
    {"savings_rate": None}, {"savings_rate": -1}, {"own_money": -1},
    {"own_money": 0, "loan_rate": None},          # 대출이 필요한데 금리가 없음
    {"own_money": 0, "loan_rate": -1},
])
def test_invalid_input_gives_no_result(change):
    (r,) = _run([change])
    assert r.get("returned_null"), (change, r)


def test_zero_rates_and_equal_deposits_are_valid():
    zero, same = _run([{"savings_rate": 0}, {"jeonse_deposit": 200_000_000, "wolse_deposit": 200_000_000}])
    assert (zero["out"]["jeonse_monthly"], zero["out"]["wolse_monthly"]) == (0, 800_000)
    assert same["out"]["monthly_gap"] == 800_000


def test_v3_registry_status_ready():
    entry = load_registry_v3(force=True)[SLUG]
    assert (entry["status"], entry["source"], entry["tier"]) == ("READY", "app_factory", 2)
    assert entry["compute_rules"] == {"positive_inputs": ["jeonse_deposit", "wolse_amount"]}
