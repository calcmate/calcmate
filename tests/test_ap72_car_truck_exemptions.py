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


def test_notices_explain_the_applied_rule(monkeypatch):
    assert "제177조의2" not in _tax(monkeypatch, "2027-01-01", 50_000_000, 8, 0)[1]
    assert "제177조의2" in _tax(monkeypatch, "2027-01-01", 60_000_000, 8, 0)[1]
    assert "제66조제6항" in _tax(monkeypatch, "2027-01-01", 50_000_000, 6, 2)[1]


def test_every_option_in_schema_is_supported(monkeypatch):
    options = T.CALC["input_schema"]["car_type"].removeprefix("select:").split(",")
    assert [o.split("=")[0] for o in options] == [str(n) for n in range(1, 9)]
    for o in options:
        assert _tax(monkeypatch, "2027-01-01", 10_000_000, int(o.split("=")[0]), 0)[0][0] > 0


def test_prepared_db_change_matches_tested_options():
    path = T.os.path.join(T.os.path.dirname(T.__file__), "..", "docs", "calculator_factory", "AP-7.2_2027_본문_교체안.json")
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)["계산기"]["자동차_취등록세_계산기"]
    new = [r["이후"] for r in rows if r["열"] == ["input_schema"]]
    assert new == [T.CALC["input_schema"]["car_type"]]
