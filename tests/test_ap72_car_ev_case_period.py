# -*- coding: utf-8 -*-
"""AP-7.2: 전기차 검증 사례의 적용 기간과 취득세 화면 안내문."""
from datetime import date

import pytest
import yaml

import modules.engine_parity as EP

CAR = "자동차_취등록세_계산기"


def _ev_cases(as_of):
    data = yaml.safe_load((EP.CONTRACT_DIR / f"{CAR}.yaml").read_text(encoding="utf-8"))
    return [c for _, c in EP.cases_effective_on(data["test_cases"], as_of) if c["input"]["eco_type"] == 1 and c["input"]["car_type"] != 5]   # 이륜차는 감면 대상이 아니다


def test_2026_ev_case_applies_only_through_2026():
    assert [c["expected"]["exemption_amount"] for c in _ev_cases(date(2026, 12, 31))] == [1_400_000]
    # 2027년 전기차 한도 90만원(법률 제22178호). 경형 전기 화물차는 85% 감면이 더 크다
    caps = {c["expected"]["exemption_amount"] for c in _ev_cases(date(2027, 1, 1))
            if c["input"]["car_type"] in (1, 3, 4) and not c["input"]["children"] and c["expected"]["acquisition_tax"]}
    assert caps == {900_000}


@pytest.mark.parametrize("as_of, year", [("2027-01-01", "2027년"), ("2028-01-01", "2028년")])
def test_notice_states_basis_year_and_yearly_caps(monkeypatch, as_of, year):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
    from modules.app_generator import _compute_js
    js = _compute_js({"slug": CAR})
    assert f'var YEAR = "{year[:4]}"' in js
    assert "취득일이 2027년이면 90만원, 2028~2029년이면 70만원입니다(지방세특례제한법 제66조제4항" in js
    assert "공포되지 않" not in js
