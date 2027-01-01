# -*- coding: utf-8 -*-
"""AP-9.1 5묶음: 중개수수료, 전세 월세 비교, 대출 상환. 정답은 계산기와 따로 계산한 105건이다."""
import copy
import json
import math
from pathlib import Path

import pytest

from modules import app_generator as AG
from modules.engine_parity import _run_node_cases
from modules.page_display import load_display, _holds
from modules.registry_loader import load_registry

ROOT = Path(__file__).resolve().parent.parent
FEE, RENT, LOAN = "real-estate-brokerage-fee", "jeonse-vs-monthly", "loan-repayment-calculator"
SLUGS = (FEE, RENT, LOAN)
ANSWERS = json.loads((ROOT / "docs/calculator_factory/AP-9.1_5묶음_정답_초안.json").read_text(encoding="utf-8"))["cases"]
BEFORE = json.loads((ROOT / "tests/fixtures/ap91_batch5_previous_answers.json").read_text(encoding="utf-8"))

# 정답의 이름 가운데 화면용 값(밑줄)으로 나가는 것
READ = {
    FEE: {"rate_permille": lambda o: round(o["_rate"] * 1000, 6),
          "fee_cap": lambda o: o["_cap"] if o["_has_cap"] else None},
    RENT: {"break_even_deposit": lambda o: o["_break_even"] if o["_even_case"] else None,
           "jeonse_loan": lambda o: o["_jeonse_loan"], "wolse_loan": lambda o: o["_wolse_loan"],
           "conversion_rate": lambda o: round(o["_conversion_rate"] * 100, 6) if o["_has_gap"] else None,
           "legal_rent_limit": lambda o: o["_legal_rent"] if o["_has_gap"] else None},
    LOAN: {"grace_payment": lambda o: o["_grace_payment"], "payments": lambda o: o["_payments"]},
}


def run(slug, inputs_list):
    """계산 결과 목록. 계산하지 않거나 화면이 '계산할 수 없음'을 보이면 None."""
    js = AG.generate_js(load_registry()[slug], {})
    stop = load_display(slug)["result"].get("unavailable") or []
    out = []
    for r in _run_node_cases(js, inputs_list, keep_private=True):
        o = r.get("out") if r.get("ok") and not r.get("returned_null") else None
        out.append(None if not o or "_error" in o or any(_holds(u["when"], o) for u in stop) else o)
    return out


@pytest.mark.parametrize("slug", SLUGS)
def test_independent_answers(slug):
    cases, wrong = ANSWERS[slug], []
    for c, o in zip(cases, run(slug, [c["inputs"] for c in cases])):
        if c["expected"] is None or o is None:
            if (c["expected"] is None) != (o is None):
                wrong.append((c["id"], c["expected"], o))
            continue
        for k, v in c["expected"].items():
            got = READ[slug][k](o) if k in READ[slug] else o[k]
            if slug == LOAN:
                got = math.floor(got + 0.5)
            if got != v:
                wrong.append((c["id"], k, v, got))
    assert len(cases) == {FEE: 38, RENT: 29, LOAN: 38}[slug]
    assert not wrong


@pytest.mark.parametrize("slug", (FEE, LOAN))
def test_previous_answers_stay_exactly_the_same(slug):
    """예전 입력만 넣어도(새 칸은 없음) 예전 정답과 차이 0으로 같다."""
    cases = BEFORE[slug]
    for c, o in zip(cases, run(slug, [c["input"] for c in cases])):
        assert {k: o[k] for k in c["expected"]} == c["expected"], c["input"]


def test_previous_rent_answers_when_all_money_is_own():
    """모두 내 돈이고 금리가 하나면 예전의 차액과 같다(표시할 때의 반올림 1원까지). 보증금이나 월세가 0원이면 이제 계산하지 않는다."""
    cases, skipped = BEFORE[RENT], 0
    inputs = [{**{k: v for k, v in c["input"].items() if k != "rate"}, "savings_rate": c["input"]["rate"]} for c in cases]
    for c, i, o in zip(cases, inputs, run(RENT, inputs)):
        if not i["jeonse_deposit"] or not i["wolse_amount"]:
            assert o is None
            skipped += 1
        else:
            assert abs(o["monthly_gap"] - c["expected"]["monthly_savings"]) <= 1 + 1e-6, i
    assert (len(cases), skipped) == (39, 3)


def test_blank_own_money_is_not_zero():
    base = {"jeonse_deposit": 300000000, "wolse_deposit": 50000000, "wolse_amount": 900000, "savings_rate": 2.5}
    blank, zero, need, bad = run(RENT, [
        {**base, "own_money": None, "loan_rate": None}, {**base, "own_money": 0, "loan_rate": 4},
        {**base, "own_money": 0, "loan_rate": None}, {**base, "own_money": None, "loan_rate": 25}])
    assert blank["_jeonse_loan"] == 0 and zero["_jeonse_loan"] == 300000000
    assert need is None and bad is None


def test_loan_methods_agree_with_schedule():
    """회차마다 남은 원금을 줄여 구한 총이자와 같고, 원금균등 < 원리금균등 < 만기일시다."""
    for grace in (0, 7):
        rows = run(LOAN, [{"principal": 10000000, "annual_rate": 5, "term_years": 3, "term_months": 4,
                           "repay_type": t, "grace_months": grace} for t in (1, 2, 3)])
        for t, o in zip((1, 2, 3), rows):
            left, total, n, g, r = 1e7, 0.0, 40, 0 if t == 3 else grace, 5 / 1200
            for m in range(1, n + 1):
                due = left * r
                total += due
                if m > g:
                    left -= o["monthly_payment"] - due if t == 1 else 1e7 / (n - g) if t == 2 else 1e7 if m == n else 0
            assert abs(left) < 1e-4 and abs(total - o["total_interest"]) < 1e-4
        assert rows[1]["total_interest"] < rows[0]["total_interest"] < rows[2]["total_interest"]
        assert rows[0]["_interest_principal"] == rows[1]["total_interest"]


@pytest.mark.parametrize("slug,key,path", [
    (FEE, "brokerage_rules", ("house_sale",)), (FEE, "brokerage_rules", ("officetel", "lease")),
    (FEE, "brokerage_rules", ("vat_rate",)), (RENT, "rent_conversion_rules", ("base_rate",)),
    (RENT, "rent_conversion_rules", ("base_rate_from",))])
def test_missing_registry_value_stops_the_build(slug, key, path, monkeypatch):
    registry = copy.deepcopy(load_registry())
    node = registry[slug][key]
    for p in path[:-1]:
        node = node[p]
    del node[path[-1]]
    monkeypatch.setattr(AG, "_registry", lambda: registry)
    with pytest.raises(ValueError, match="Registry"):
        AG.generate_js(registry[slug], {})


def test_registry_change_reaches_the_result(monkeypatch):
    """기준금리를 고치면 월세 상한이 바뀐다. 10%를 넘지는 않는다."""
    case = {"jeonse_deposit": 300000000, "wolse_deposit": 60000000, "wolse_amount": 900000, "savings_rate": 3}
    got = []
    for base in (0.0325, 0.03, 0.09):
        registry = copy.deepcopy(load_registry())
        registry[RENT]["rent_conversion_rules"]["base_rate"] = base
        monkeypatch.setattr(AG, "_registry", lambda: registry)
        js = AG.generate_js(registry[RENT], {})
        got.append(_run_node_cases(js, [case], keep_private=True)[0]["out"]["_legal_rent"])
    assert got == [1050000, 1000000, 2000000]


def test_smoke_inputs_cover_every_field():
    """입력칸이 빠지면 생성 전 점검이 계산을 건너뛴다."""
    from modules.review_center import CODE_BASED_SLUGS, CODE_BASED_SMOKE_INPUTS
    rows = {c["slug"]: c for c in json.loads((ROOT / "config/ci_dryrun_calculators.json").read_text(encoding="utf-8"))}
    for slug in SLUGS:
        assert slug in CODE_BASED_SLUGS
        assert set(CODE_BASED_SMOKE_INPUTS[slug]) == set(json.loads(rows[slug]["input_schema"]))


def test_quality_gate_still_wants_a_source_for_fixed_rates():
    """나눗셈으로 얻은 비율만 빼 준다. 곱하는 데 쓴 요율은 '계산 기준'에 있어야 한다."""
    from modules.page_quality import _COMPUTED, _PERCENT, wrong_equations
    left = lambda t: _PERCENT.findall(_COMPUTED.sub("", t))  # noqa: E731
    assert left("월세 900,000원 × 12 ÷ 보증금 차이 250,000,000원 → 4.32%") == []
    assert left("140,000,000원 × 0.3% → 420,000원") == ["0.3%"]
    assert left("상한은 → 5.25%") == ["5.25%"]
    assert wrong_equations("월세 900,000원 × 12 ÷ 보증금 차이 250,000,000원 → 4.52%")
    assert not wrong_equations("월세 900,000원 × 12 ÷ 보증금 차이 250,000,000원 → 4.32%")
