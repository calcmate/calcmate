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
    # 경차 겸 전기차는 경형 감면 75만원, 경형 전기 화물차는 85% 감면만 남는다
    assert sorted(c["expected"]["exemption_amount"] for c in _ev_cases(date(2027, 1, 1))) == [0, 0, 0, 750_000, 2_040_000]


# 기한이 지나면 "까지입니다"가 아니라 "까지여서 이 결과에는 반영하지 않았습니다"로 안내한다(AP-7.2 예행연습 수정).
@pytest.mark.parametrize("as_of, notice", [
    ("2026-12-31", "2026년 12월 31일 취득분까지입니다(지방세특례제한법 제66조제4항)"),
    ("2027-01-01", "2026년 12월 31일 취득분까지여서 이 결과에는 반영하지 않았습니다(지방세특례제한법 제66조제4항)"),
])
def test_notice_states_current_law_without_unconfirmed_amount(monkeypatch, as_of, notice):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
    from modules.app_generator import _compute_js
    js = _compute_js({"slug": CAR})
    assert notice in js
    for unconfirmed in ("70만원", "90만원", "2029년"):
        assert unconfirmed not in js
