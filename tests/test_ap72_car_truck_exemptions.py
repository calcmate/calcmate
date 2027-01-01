# -*- coding: utf-8 -*-
"""AP-7.2: 경형 승합·화물차 면제(제67조제2항·제177조의2)와 수소 화물·특수차 50% 경감(제66조제6항)."""
import json

import pytest

import test_step28_193_car_tax_compute as T

pytestmark = T.pytestmark


def _tax(monkeypatch, as_of, price, car_type, eco_type):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
    out = T._run(price, car_type, eco_type)
    return (out["standard_acquisition_tax"], out["exemption_amount"], out["acquisition_tax"]), " ".join(out["notices"])


@pytest.mark.parametrize("as_of,price,car_type,eco_type,expect", [
    # 경형 승합·화물차 4%: 산출세액 200만원까지 전액, 넘으면 85%
    ("2027-01-01", 15_000_000, 8, 0, (600_000, 600_000, 0)),
    ("2027-01-01", 50_000_000, 8, 0, (2_000_000, 2_000_000, 0)),
    ("2027-01-01", 60_000_000, 8, 0, (2_400_000, 2_040_000, 360_000)),
    ("2028-01-01", 15_000_000, 8, 0, (600_000, 0, 600_000)),
    # 전기차와 겹쳐도 큰 감면 하나만
    ("2026-12-31", 60_000_000, 8, 1, (2_400_000, 2_040_000, 360_000)),
    # 수소 화물·특수차 50%: 비영업 5%, 영업용 4%, 한도 없음
    ("2027-01-01", 500_000_000, 6, 2, (25_000_000, 12_500_000, 12_500_000)),
    ("2027-01-01", 500_000_000, 7, 2, (20_000_000, 10_000_000, 10_000_000)),
    ("2028-12-31", 500_000_000, 7, 2, (20_000_000, 10_000_000, 10_000_000)),
    ("2029-01-01", 500_000_000, 7, 2, (20_000_000, 0, 20_000_000)),
    # 수소 승합차는 제66조제5항 140만원 그대로
    ("2027-01-01", 500_000_000, 4, 2, (25_000_000, 1_400_000, 23_600_000)),
    # 일반 화물차는 감면 없음
    ("2027-01-01", 50_000_000, 6, 0, (2_500_000, 0, 2_500_000)),
    ("2027-01-01", 50_000_000, 7, 0, (2_000_000, 0, 2_000_000)),
])
def test_amounts(monkeypatch, as_of, price, car_type, eco_type, expect):
    assert _tax(monkeypatch, as_of, price, car_type, eco_type)[0] == expect


def test_applied_rule_is_shown(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2027-01-01")
    assert T._run(50_000_000, 8, 0)["_part_limit"] == 0
    assert T._run(60_000_000, 8, 0)["_part_limit"] == 1
    assert T._run(50_000_000, 6, 2)["_exempt_text"] == "수소 화물·특수차"


def test_every_option_in_schema_is_supported(monkeypatch):
    path = T.os.path.join(T.os.path.dirname(T.__file__), "..", "docs", "calculator_factory", "AP-9.1_본문_FAQ_교체안", "자동차_취등록세_계산기.json")
    with open(path, encoding="utf-8") as f:
        options = json.loads(json.load(f)["input_schema"])["car_type"].removeprefix("select:").split(",")
    assert sorted(int(o.split("=")[0]) for o in options) == list(range(1, 11))
    for o in options:
        assert _tax(monkeypatch, "2027-01-01", 10_000_000, int(o.split("=")[0]), 0)[0][0] > 0
