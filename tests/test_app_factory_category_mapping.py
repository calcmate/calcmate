# -*- coding: utf-8 -*-
"""tests/test_app_factory_category_mapping.py — App Factory category → _af.yaml 매핑 검증

배경(IRP-30/31): modules/app_factory.py의 _category_to_af_yaml()은 정식
_CATEGORY_AF_YAML_MAP에 없는 category 문자열이 들어오면 아무 경고 없이
"labor_af"로 조용히 폴백해, 실제로 자동차_취등록세_계산기(category="세금")·
annual-leave-remaining(category="노동/고용법")·bmi-calculator(category="건강/피트니스")
3건이 labor_af.yaml에 조용히 잘못 배치됐다.

IRP-32: 폴백 동작 자체는 그대로 두고(하위 호환), 폴백이 발동할 때 원본
category 값을 포함한 warning 로그만 추가했다. 이 테스트는 그 동작을 검증한다.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.app_factory import _category_to_af_yaml, _CATEGORY_AF_YAML_MAP


# ── A. 정식 category — 매핑 그대로, warning 없음 ────────────────────
def test_a_all_official_categories_map_correctly_without_warning(caplog):
    expected = {
        "세금/정부혜택": "tax_af",
        "노무/급여": "labor_af",
        "고용/보험": "employment_af",
        "노무/급여/보험": "insurance_af",
        "부동산/임대": "realty_af",
        "병역/공무": "defense_af",
    }
    assert expected == _CATEGORY_AF_YAML_MAP, "정식 category 매핑표 자체가 변경됨(이 테스트의 전제가 깨짐)"

    for category, yaml_name in expected.items():
        caplog.clear()
        with caplog.at_level("WARNING", logger="pipeline"):
            result = _category_to_af_yaml(category)
        assert result == yaml_name, f"{category!r} → {result!r}(기대값: {yaml_name!r})"
        assert not caplog.records, (
            f"정식 category {category!r}인데 warning이 발생함: "
            f"{[r.getMessage() for r in caplog.records]}"
        )


# ── B. 비정식 category — labor_af 폴백 + warning(원본 category 포함) ──
def test_b_unofficial_categories_fallback_to_labor_af_with_warning(caplog):
    # 실제로 재발한 3건(IRP-30/31에서 확인)
    unofficial = ["세금", "노동/고용법", "건강/피트니스"]

    for category in unofficial:
        caplog.clear()
        with caplog.at_level("WARNING", logger="pipeline"):
            result = _category_to_af_yaml(category)
        assert result == "labor_af", f"{category!r}의 폴백 결과가 바뀜: {result!r}"
        messages = [r.getMessage() for r in caplog.records]
        assert any(category in m for m in messages), (
            f"{category!r} 폴백 시 원본 category가 warning에 포함되지 않음: {messages}"
        )
        assert any("labor_af" in m for m in messages), (
            f"{category!r} 폴백 warning에 labor_af 언급이 없음: {messages}"
        )
