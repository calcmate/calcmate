# -*- coding: utf-8 -*-
"""AP-7.2: 전기차 검증 사례의 적용 기간과 취득세 화면 안내문."""
from datetime import date

import pytest
import yaml

import modules.engine_parity as EP

CAR = "자동차_취등록세_계산기"


def _ev_cases(as_of):
    data = yaml.safe_load((EP.CONTRACT_DIR / f"{CAR}.yaml").read_text(encoding="utf-8"))
    return [c for _, c in EP.cases_effective_on(data["test_cases"], as_of) if c["input"]["eco_type"] == 1]


def test_2026_ev_case_applies_only_through_2026():
    assert [c["expected"]["exemption_amount"] for c in _ev_cases(date(2026, 12, 31))] == [1_400_000]
    # 2027년 전기차 한도 90만원(법률 제22178호). 경형 전기 화물차는 85% 감면이 더 크다
    assert sorted(c["expected"]["exemption_amount"] for c in _ev_cases(date(2027, 1, 1))) == [900_000, 900_000, 900_000, 900_000, 2_040_000]


@pytest.mark.parametrize("as_of, year", [("2026-12-31", "2026년"), ("2027-01-01", "2027년"), ("2028-01-01", "2028년")])
def test_notice_states_basis_year_and_yearly_caps(monkeypatch, as_of, year):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
    from modules.app_generator import _compute_js
    js = _compute_js({"slug": CAR})
    assert f"이 결과는 {year} 취득 기준입니다" in js
    assert "취득일이 2026년이면 140만원, 2027년이면 90만원, 2028~2029년이면 70만원입니다(지방세특례제한법 제66조제4항" in js
    assert "공포되지 않" not in js
