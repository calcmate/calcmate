# -*- coding: utf-8 -*-
"""육아휴직급여 계산 엔진 테스트.

CQ-17 P0: 2025-01-01 개편(일반 1~3개월 100%·250만, 4~6개월 100%·200만,
7개월~ 80%·160만, 하한 70만, 부모함께육아휴직 1~6개월 월별 상한) 기준
Python 미러. 운영 JS 자체 검증은 tests/test_cq17_operating_js_regression.py.
"""
import pytest

MIN_INSURED_DAYS = 180
CHILD_AGE_LIMIT = 96
SPECIAL_AGE_LIMIT = 18
GEN_FLOOR = 700_000
GEN_TIERS = [
    {"max_month": 3, "rate": 1.00, "ceiling": 2_500_000},
    {"max_month": 6, "rate": 1.00, "ceiling": 2_000_000},
    {"max_month": None, "rate": 0.80, "ceiling": 1_600_000},
]
SP_RATE = 1.00
SP_MAX_MONTHS = 6
SP_CEILINGS = [2_500_000, 2_500_000, 3_000_000, 3_500_000, 4_000_000, 4_500_000]

MODE_GENERAL = "GENERAL"
MODE_6PLUS6 = "SPECIAL_6_PLUS_6"


def determine_leave_mode(use_6plus6: int, leave_month: int) -> str:
    if use_6plus6 >= 1 and 1 <= leave_month <= SP_MAX_MONTHS:
        return MODE_6PLUS6
    return MODE_GENERAL


def _tier(month: int) -> dict:
    for t in GEN_TIERS:
        if t["max_month"] is None or month <= t["max_month"]:
            return t
    return GEN_TIERS[-1]


def calculate_general(wage: float, leave_month: int) -> dict:
    tier = _tier(leave_month)
    raw = wage * tier["rate"]
    applied = min(max(raw, GEN_FLOOR), tier["ceiling"])
    return {"raw": raw, "applied": applied, "ceiling": tier["ceiling"],
            "floor": GEN_FLOOR, "rate_pct": f"{tier['rate'] * 100:g}%"}


def calculate_6plus6(wage: float, leave_month: int) -> dict:
    raw = wage * SP_RATE
    ceiling = SP_CEILINGS[leave_month - 1]
    applied = min(max(raw, GEN_FLOOR), ceiling)
    return {"raw": raw, "applied": applied, "ceiling": ceiling,
            "floor": GEN_FLOOR, "rate_pct": "100%"}


def compute_pl(monthly_wage: float, insured_days: int,
               use_6plus6: int, leave_month: int,
               child_age_months: int = 0, both_parents_used: int = 0) -> dict | None:
    if monthly_wage <= 0 or insured_days <= 0 or leave_month <= 0:
        return None
    out: dict = {"notices": []}
    if insured_days < MIN_INSURED_DAYS:
        out["monthly_allowance"] = 0
        out["notices"].append(
            f"피보험단위기간이 {insured_days}일로 180일 미만이면 육아휴직급여를 받을 수 없습니다"
            "(고용보험법 제70조 제1항)."
        )
        out["_formula"] = f"피보험단위기간 {insured_days}일 — 180일 미만으로 수급 불가"
        return out

    mode = determine_leave_mode(use_6plus6, leave_month)
    if use_6plus6 >= 1 and leave_month > SP_MAX_MONTHS:
        out["notices"].append(
            f"6+6 특례는 1～{SP_MAX_MONTHS}개월에만 적용됩니다. "
            f"{leave_month}개월째는 일반 육아휴직급여(통상임금 80%)가 적용됩니다"
            "(고용보험법 시행령 제95조의3)."
        )
    if child_age_months > CHILD_AGE_LIMIT:
        out["notices"].append(
            f"자녀 생후 개월 수({child_age_months}개월)가 만 8세({CHILD_AGE_LIMIT}개월)를 초과하여 "
            "육아휴직 급여 대상이 아닐 수 있습니다. 계산 결과는 참고용입니다(고용보험법 제70조)."
        )
    if mode == MODE_6PLUS6:
        if child_age_months > SPECIAL_AGE_LIMIT:
            out["notices"].append(
                f"자녀 생후 개월 수({child_age_months}개월)가 {SPECIAL_AGE_LIMIT}개월을 초과하여 "
                "6+6 특례의 자녀 연령 요건에 해당하지 않습니다. 실제로는 일반 육아휴직급여가 "
                "적용될 수 있습니다(고용보험법 시행령 제95조의3)."
            )
        if both_parents_used < 1:
            out["notices"].append(
                f"6+6 특례는 자녀 생후 {SPECIAL_AGE_LIMIT}개월 이내이고 부모 모두 육아휴직을 사용한 경우에만 "
                "적용됩니다. 부모 모두 사용 요건이 확인되지 않아 실제로는 일반 육아휴직급여가 "
                "적용될 수 있습니다(고용보험법 시행령 제95조의3)."
            )

    cr = (calculate_6plus6(monthly_wage, leave_month) if mode == MODE_6PLUS6
          else calculate_general(monthly_wage, leave_month))
    out["monthly_allowance"] = cr["applied"]

    law_article = "고용보험법 시행령 제95조의3" if mode == MODE_6PLUS6 else "고용보험법 시행령 제95조"
    if cr["raw"] > cr["ceiling"]:
        out["notices"].append(
            f"통상임금 기준 급여({round(cr['raw']):,}원)가 상한액({cr['ceiling']:,}원)을 "
            f"초과하여 상한액이 적용됩니다({law_article})."
        )
    elif cr["raw"] < cr["floor"]:
        out["notices"].append(
            f"통상임금 기준 급여({round(cr['raw']):,}원)가 하한액({cr['floor']:,}원)보다 "
            f"낮아 하한액이 적용됩니다({law_article})."
        )

    mode_label = f"6+6 특례 {leave_month}개월차" if mode == MODE_6PLUS6 else f"일반 {leave_month}개월차"
    fs = (f"{mode_label} — 통상임금 {round(monthly_wage):,}원"
          f" × {cr['rate_pct']} = {round(cr['raw']):,}원")
    if cr["raw"] > cr["ceiling"]:
        fs += f" → 상한 적용({cr['ceiling']:,}원) → {round(cr['applied']):,}원"
    elif cr["raw"] < cr["floor"]:
        fs += f" → 하한 적용({cr['floor']:,}원) → {round(cr['applied']):,}원"
    out["_formula"] = fs
    return out


def test_mode_boundaries():
    assert determine_leave_mode(0, 1) == MODE_GENERAL
    for mo in range(1, 7):
        assert determine_leave_mode(1, mo) == MODE_6PLUS6
    assert determine_leave_mode(1, 7) == MODE_GENERAL


@pytest.mark.parametrize("wage,ins,use_sp,month,expected", [
    (3_000_000, 365, 0, 1, 2_500_000),
    (1_000_000, 365, 0, 1, 1_000_000),
    (3_000_000, 365, 0, 3, 2_500_000),
    (3_000_000, 365, 0, 4, 2_000_000),
    (3_000_000, 365, 0, 6, 2_000_000),
    (3_000_000, 365, 0, 7, 1_600_000),
    (1_875_000, 365, 0, 4, 1_875_000),
    (1_800_000, 365, 0, 7, 1_440_000),
    (875_000, 365, 0, 7, 700_000),
    (800_000, 365, 0, 1, 800_000),
    (600_000, 365, 0, 1, 700_000),
    (3_000_000, 365, 1, 1, 2_500_000),
    (3_000_000, 365, 1, 2, 2_500_000),
    (3_000_000, 365, 1, 3, 3_000_000),
    (3_000_000, 365, 1, 4, 3_000_000),
    (4_000_000, 365, 1, 4, 3_500_000),
    (5_000_000, 365, 1, 5, 4_000_000),
    (5_000_000, 365, 1, 6, 4_500_000),
    (3_000_000, 365, 1, 7, 1_600_000),
    (3_000_000, 179, 0, 1, 0),
    (3_000_000, 180, 0, 1, 2_500_000),
    (3_000_000, 181, 0, 1, 2_500_000),
])
def test_p0_cases(wage, ins, use_sp, month, expected):
    r = compute_pl(wage, ins, use_sp, month)
    assert r is not None
    assert r["monthly_allowance"] == pytest.approx(expected)


def test_null_inputs():
    assert compute_pl(0, 180, 0, 1) is None
    assert compute_pl(-1, 180, 0, 1) is None
    assert compute_pl(3_000_000, 0, 0, 1) is None
    assert compute_pl(3_000_000, 180, 0, 0) is None


def test_transition_6_to_7():
    r6 = compute_pl(3_000_000, 180, 1, 6)
    r7 = compute_pl(3_000_000, 180, 1, 7)
    assert "100%" in r6["_formula"]
    assert "80%" in r7["_formula"]
    assert r6["monthly_allowance"] == 3_000_000
    assert r7["monthly_allowance"] == 1_600_000
    assert any("7개월" in n for n in r7["notices"])


def test_6plus6_notice_mentions_parent_conditions():
    r = compute_pl(3_000_000, 180, 1, 1)
    assert any("18개월" in n and "부모" in n for n in r["notices"])
    assert any("제95조의3" in n for n in r["notices"])


def test_parental_requirement_inputs_warn_without_blocking():
    # 6+6 선택 + 자녀 19개월: 차단하지 않고 6+6 금액을 유지하며 notice만 추가
    r_age = compute_pl(3_000_000, 200, 1, 1, child_age_months=19, both_parents_used=1)
    assert r_age is not None
    assert r_age["monthly_allowance"] == 2_500_000
    assert any("18개월" in n and "초과" in n for n in r_age["notices"])

    # 6+6 선택 + 부모 모두 사용 아님: 금액 동일, 부모 요건 notice
    r_parents = compute_pl(3_000_000, 200, 1, 1, child_age_months=12, both_parents_used=0)
    assert r_parents is not None
    assert r_parents["monthly_allowance"] == 2_500_000
    assert any("부모 모두" in n and "확인되지 않아" in n for n in r_parents["notices"])

    # 일반 + 자녀 97개월: 차단하지 않고 일반 금액 유지, 만 8세 초과 notice
    r_old = compute_pl(3_000_000, 200, 0, 1, child_age_months=97)
    assert r_old is not None
    assert r_old["monthly_allowance"] == 2_500_000
    assert any("만 8세" in n and "96개월" in n for n in r_old["notices"])

    # 요건 충족(18개월 이내 + 부모 모두 사용)이면 요건 미충족 notice 없음
    r_ok = compute_pl(3_000_000, 200, 1, 1, child_age_months=12, both_parents_used=1)
    assert r_ok is not None
    assert not any("해당하지 않습니다" in n or "확인되지 않아" in n for n in r_ok["notices"])
