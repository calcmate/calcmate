# -*- coding: utf-8 -*-
"""AP-9.3: 부가세 계산기. 정답은 제작하지 않은 에이전트가 명세만 보고 계산한 77건이다(계산하지 않는 입력 8건 포함)."""
import copy
import json
import re
from pathlib import Path

import pytest

from modules import app_generator as AG
from modules import registry_loader as RL
from modules.engine_parity import _run_node_cases

ROOT = Path(__file__).resolve().parent.parent
SLUG = "vat-calculator"
CASES = json.loads((ROOT / "docs/calculator_factory/AP-9.3_부가세_정답.json").read_text(encoding="utf-8"))["cases"]
NAMES = {"vat": "vat", "supply": "supply", "total": "total",
         "vat_other": "_vat_other", "supply_other": "_supply_other", "total_other": "_total_other"}


def run(pairs):
    js = AG.generate_js(RL.load_registry()[SLUG], {})
    rows = _run_node_cases(js, [{"price_type": t, "amount": a} for t, a in pairs], keep_private=True)
    return [r.get("out") if r.get("ok") and not r.get("returned_null") else None for r in rows]


def test_independent_answers():
    assert (len(CASES), sum(c["valid"] for c in CASES)) == (77, 69)
    wrong = []
    for c, o in zip(CASES, run([(c["price_type"], c["amount"]) for c in CASES])):
        got = {k: o[v] for k, v in NAMES.items()} if o else None
        if got != c["expected"]:
            wrong.append((c, got))
    assert not wrong


def test_every_amount_matches_integer_arithmetic():
    """1원부터 3,000원까지와 한도 근처를 정수 계산과 모두 비교한다."""
    amounts = list(range(1, 3001)) + list(range(10 ** 12 - 300, 10 ** 12 + 1))
    got = run([(t, a) for t in (1, 2) for a in amounts])
    n = len(amounts)                     # 포함은 공급가액 = 합계 × 100 ÷ 110, 별도는 부가세 = 공급가액 × 10 ÷ 100
    assert [o["supply"] for o in got[:n]] == [(20 * a + 11) // 22 for a in amounts]
    assert [o["vat"] for o in got[n:]] == [(a + 5) // 10 for a in amounts]
    assert all(o["vat"] + o["supply"] == o["total"] for o in got)
    assert all(abs(o["_vat_other"] - o["vat"]) == (0 if o["_exact"] else 1) for o in got)


def test_again_notice_is_true():
    for a, o in zip(range(100000, 100110), run([(1, a) for a in range(100000, 100110)])):
        again = o["supply"] + (o["supply"] + 5) // 10
        assert (o["_again_total"], o["_again_case"]) == (again, int(again != a))


@pytest.mark.parametrize("pair", [(0, 1000), (3, 1000), (1, 0), (1, -1), (1, 1000.5), (2, 10 ** 12 + 1)])
def test_invalid_input_is_not_calculated(pair):
    assert run([pair]) == [None]


def test_rate_is_shared_with_brokerage():
    raw = RL._read_yaml(ROOT / "docs/registry_auto.yaml")[SLUG]
    assert "vat_rate" not in raw
    reg = RL.load_registry()
    assert reg[SLUG]["vat_rate"] == reg["real-estate-brokerage-fee"]["brokerage_rules"]["vat_rate"] == 0.1


@pytest.mark.parametrize("bad", [None, 0, 1, 10, "0.1", True, 0.105])
def test_missing_or_wrong_rate_stops(bad):
    entry = {**copy.deepcopy(RL.load_registry()[SLUG]), "vat_rate": bad}
    with pytest.raises(ValueError):
        AG._vat_js(entry)


def test_numbers_written_in_the_page():
    """예시 검사가 보지 않는 본문 표의 금액을 계산 결과와 비교한다."""
    page = (ROOT / "data/workspace/_site" / SLUG / "index.html").read_text(encoding="utf-8")
    a, b, c, d = run([(1, 110000), (1, 100000), (1, 100006), (2, 500000)])

    def row(name, supply, vat):
        return re.search(rf"<td>{re.escape(name)}</td>\s*<td>{supply:,}원</td>\s*<td>{vat:,}원</td>", page)

    assert row("110으로 나누고 10을 곱함 (맞음)", a["supply"], a["vat"])
    assert row("부가세를 반올림 (이 계산기)", b["supply"], b["vat"])
    assert row("부가세의 1원 미만을 버림", 100000 - 100000 // 11, 100000 // 11)
    assert row("공급가액의 1원 미만을 버림", 1000000 // 11, 100000 - 1000000 // 11)
    assert f"공급가액은 {c['supply']:,}원인데" in page and f"다시 더하면 {c['_again_total']:,}원이 됩니다" in page
    assert d["total"] == 550000 and "50만 원 견적이라면 실제로는 55만 원" in page
