# -*- coding: utf-8 -*-
"""CQ-17 P0 운영 JS 실행 회귀 테스트.

data/workspace/_site/<slug>/script.js를 Node로 직접 실행해 계산 결과를 검증한다.
Python 미러가 아니라 실제 배포 대상 JS가 진리값이다.
"""
import os
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import use_build

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"

NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-18")   # 이 파일의 기대값은 2026년 기준


def _run_operating(slug, cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator(slug, cases)
    assert meta.get("ok") is True, meta
    return results


def test_weekly_operating_js_p0():
    cases = [
        {"hourly_wage": 10320, "weekly_hours": 40},
        {"hourly_wage": 10320, "weekly_hours": 48},
        {"hourly_wage": 10320, "weekly_hours": 15},
        {"hourly_wage": 10320, "weekly_hours": 14.99},
        {"hourly_wage": 10320, "weekly_hours": 15.01},
        {"hourly_wage": 12000, "weekly_hours": 30},
        {"hourly_wage": 10000, "weekly_hours": 20},
        {"hourly_wage": 0, "weekly_hours": 40},
        {"hourly_wage": 10320, "weekly_hours": 0, "four_week_hours": 160},
        {"hourly_wage": 10320, "weekly_hours": 0, "four_week_hours": 59.96},
        {"hourly_wage": 10320, "weekly_hours": 0, "four_week_hours": 192},
        {"hourly_wage": 10320, "weekly_hours": 20, "four_week_hours": 160},
    ]
    r = _run_operating("weekly-holiday-allowance", cases)
    assert r[0]["weekly_holiday_pay"] == 82560
    assert r[1]["weekly_holiday_pay"] == 82560
    assert any("상한" in n for n in r[1]["notices"])
    assert r[2]["weekly_holiday_pay"] == 30960
    assert r[3]["weekly_holiday_pay"] == 0
    assert abs(r[4]["weekly_holiday_pay"] - 30980.64) < 0.01
    assert r[5]["weekly_holiday_pay"] == 72000
    assert r[6]["weekly_holiday_pay"] == 40000
    assert r[7] is None
    assert r[8]["weekly_holiday_pay"] == 82560
    assert any("4주 평균" in n and "40" in n for n in r[8]["notices"])
    assert r[9]["weekly_holiday_pay"] == 0
    assert any("15시간" in n for n in r[9]["notices"])
    assert r[10]["weekly_holiday_pay"] == 82560
    assert any("상한" in n for n in r[10]["notices"])
    assert r[11]["weekly_holiday_pay"] == 82560
    assert any("4주 평균" in n for n in r[11]["notices"])


def test_parental_leave_operating_js_p0():
    def c(w, ins=365, sp=0, mo=1):
        return {"monthly_wage": w, "insured_days": ins, "use_6plus6": sp, "leave_month": mo,
                "child_age_months": 12, "both_parents_used": 1}
    cases = [
        c(3000000, mo=1), c(1000000, mo=1), c(3000000, mo=4), c(3000000, mo=7),
        c(3000000, sp=1, mo=1), c(3000000, sp=1, mo=2), c(3000000, sp=1, mo=3),
        c(5000000, sp=1, mo=6), c(3000000, sp=1, mo=7),
        c(3000000, ins=179), c(3000000, ins=180), c(600000, mo=1),
    ]
    r = _run_operating("육아휴직_급여_계산기", cases)
    expected = [2500000, 1000000, 2000000, 1600000, 2500000, 2500000, 3000000, 4500000, 1600000, 0, 2500000, 700000]
    assert [x["monthly_allowance"] for x in r] == expected
    assert not any("해당하지 않습니다" in n or "확인되지 않아" in n for n in r[4]["notices"])
    assert any("제95조의3" in n for n in r[8]["notices"])


def test_parental_leave_requirement_inputs_operating_js():
    def c(w, sp, mo, age, both):
        return {"monthly_wage": w, "insured_days": 365, "use_6plus6": sp,
                "leave_month": mo, "child_age_months": age, "both_parents_used": both}
    cases = [
        c(3000000, 1, 1, 19, 1),  # 6+6 자녀 연령 초과 → 금액 유지 + 안내
        c(3000000, 1, 1, 12, 0),  # 부모 모두 사용 아님 → 금액 유지 + 안내
        c(3000000, 0, 1, 97, 0),  # 만 8세 초과 → 일반 금액 유지 + 안내
        c(3000000, 1, 1, 12, 1),  # 요건 충족 → 미충족 안내 없음
    ]
    r = _run_operating("육아휴직_급여_계산기", cases)
    assert [x["monthly_allowance"] for x in r] == [2500000, 2500000, 2500000, 2500000]
    assert any("18개월" in n and "초과" in n for n in r[0]["notices"])
    assert any("부모 모두" in n and "확인되지 않아" in n for n in r[1]["notices"])
    assert any("만 8세" in n and "96개월" in n for n in r[2]["notices"])
    assert not any("해당하지 않습니다" in n or "확인되지 않아" in n for n in r[3]["notices"])


def test_car_tax_operating_js_p0():
    cases = [
        {"car_price": 500000, "car_type": 1, "eco_type": 0},
        {"car_price": 500001, "car_type": 1, "eco_type": 0},
        {"car_price": 30000000, "car_type": 1, "eco_type": 0},
        {"car_price": 10000000, "car_type": 2, "eco_type": 0},
        {"car_price": 20000000, "car_type": 1, "eco_type": 1},
        {"car_price": 20000000, "car_type": 1, "eco_type": 2},
        {"car_price": 10000000, "car_type": 2, "eco_type": 1},
    ]
    r = _run_operating("자동차_취등록세_계산기", cases)
    assert r[0]["acquisition_tax"] == 0
    assert r[0]["standard_acquisition_tax"] == 0
    assert r[1]["acquisition_tax"] == 35000
    assert r[2]["acquisition_tax"] == 2100000
    assert r[3]["acquisition_tax"] == 0
    assert r[4]["acquisition_tax"] == 0
    assert r[5]["acquisition_tax"] == 0
    assert r[6]["acquisition_tax"] == 0
    assert r[6]["exemption_amount"] == 400_000
    assert any("제180조" in n for n in r[6]["notices"])


def test_car_tax_sunset_by_build_date(monkeypatch):
    from modules import review_center as RC
    from modules.registry_loader import load_registry, invalidate
    from modules.app_generator import generate_js
    cases = [
        ({"car_price": 20000000, "car_type": 1, "eco_type": 1}, "2026-12-31", 0),
        ({"car_price": 20000000, "car_type": 1, "eco_type": 1}, "2027-01-01", 500000),      # 법률 제22178호
        ({"car_price": 20000000, "car_type": 1, "eco_type": 2}, "2027-12-31", 0),
        ({"car_price": 20000000, "car_type": 1, "eco_type": 2}, "2028-01-01", 1400000),
        ({"car_price": 20000000, "car_type": 2, "eco_type": 0}, "2027-12-31", 50000),
        ({"car_price": 20000000, "car_type": 2, "eco_type": 0}, "2028-01-01", 800000),
        # 경차+친환경 중복: 활성 감면 중 큰 하나만 적용
        ({"car_price": 50000000, "car_type": 2, "eco_type": 1}, "2026-12-31", 600000),
        ({"car_price": 50000000, "car_type": 2, "eco_type": 1}, "2027-01-01", 1100000),
        ({"car_price": 50000000, "car_type": 2, "eco_type": 2}, "2028-01-01", 2000000),
    ]
    for inputs, asof, expected in cases:
        monkeypatch.setenv("CALCMATE_RATE_AS_OF", asof)
        invalidate()
        reg = load_registry(as_of=asof)
        js = generate_js(reg["자동차_취등록세_계산기"], {})
        status, out = RC._node_compute(js, inputs)
        assert status == "ok", out
        assert out["acquisition_tax"] == expected, (asof, inputs, out)


def test_annual_leave_allowance_operating_js_p2():
    # CQ-17-02: 제60조제4항 25일 경계, 소수 일수, 제60조제5항·제61조 안내
    cases = [
        {"daily_wage": 100000, "unused_days": 5},
        {"daily_wage": 100000, "unused_days": 25},
        {"daily_wage": 100000, "unused_days": 26},
        {"daily_wage": 80001, "unused_days": 0.5},
        {"daily_wage": 136364, "unused_days": 12.5},
        {"daily_wage": 0, "unused_days": 5},
        {"daily_wage": 100000, "unused_days": -1},
    ]
    r = _run_operating("annual-leave-allowance", cases)
    assert r[0]["annual_leave_allowance"] == 500000
    assert not any("초과" in n for n in r[0]["notices"])
    assert any("통상임금 또는 평균임금" in n and "제60조제5항" in n for n in r[0]["notices"])
    assert any("제61조제2항" in n and "별도의 촉진 절차" in n for n in r[0]["notices"])
    assert r[1]["annual_leave_allowance"] == 2500000
    assert not any("초과" in n for n in r[1]["notices"])
    assert r[2]["annual_leave_allowance"] == 2600000
    assert any("25일" in n and "초과" in n and "제60조제4항" in n for n in r[2]["notices"])
    assert r[3]["annual_leave_allowance"] == 40000.5
    assert r[3]["_formula"] == "통상임금(일급) 80,001원 × 0.5일 = 40,001원"
    assert r[4]["annual_leave_allowance"] == 1704550
    assert r[5] is None and r[6] is None


def test_annual_leave_remaining_operating_js_p3():
    # CQ-17-03: 1개월 미만 내림, 경계값, 초과 사용, 가정 안내, 조항 인용
    cases = [
        {"months_of_service": 0, "used_days": 0},
        {"months_of_service": 6.5, "used_days": 2},
        {"months_of_service": 11.9, "used_days": 0},
        {"months_of_service": 12, "used_days": 0},
        {"months_of_service": 24, "used_days": 5},
        {"months_of_service": 35.9, "used_days": 0},
        {"months_of_service": 36, "used_days": 0},
        {"months_of_service": 60, "used_days": 0},
        {"months_of_service": 252, "used_days": 0},
        {"months_of_service": 300, "used_days": 0},
        {"months_of_service": 12, "used_days": 20},
        {"months_of_service": -1, "used_days": 0},
        {"months_of_service": 12, "used_days": -1},
    ]
    r = _run_operating("annual-leave-remaining", cases)
    assert r[0]["total_days"] == 0 and r[0]["remaining_days"] == 0
    assert r[1]["total_days"] == 6 and r[1]["remaining_days"] == 4
    assert any("내림" in n and "1개월 미만" in n for n in r[1]["notices"])
    assert r[2]["total_days"] == 11
    assert "제60조 제2항" in r[2]["_formula"] and "제1항" not in r[2]["_formula"]
    assert r[3]["total_days"] == 15
    assert "제60조 제1항" in r[3]["_formula"] and "제4항" not in r[3]["_formula"]
    assert r[4]["total_days"] == 15 and r[4]["remaining_days"] == 10
    assert "제60조 제1항" in r[4]["_formula"] and "제4항" not in r[4]["_formula"]
    assert r[5]["total_days"] == 15
    assert r[6]["total_days"] == 16
    assert "제60조 제1항·제4항" in r[6]["_formula"]
    assert r[7]["total_days"] == 17
    assert r[8]["total_days"] == 25 and r[9]["total_days"] == 25
    assert any("매월 개근" in n and "80% 이상 출근" in n for n in r[6]["notices"])
    assert r[10]["remaining_days"] == -5
    assert any("초과" in n and "취업규칙" in n for n in r[10]["notices"])
    assert r[11] is None and r[12] is None


def test_freelancer_operating_js_p1():
    # CQ-17-05: 소득세·지방소득세 각각 10원 미만 절사(국고금 관리법 제47조)
    cases = [
        {"gross_income": 1000000}, {"gross_income": 1050}, {"gross_income": 100500},
        {"gross_income": 1000000.5}, {"gross_income": 0}, {"gross_income": -1},
    ]
    r = _run_operating("freelancer-tax-3p3", cases)
    assert (r[0]["withholding_tax"], r[0]["net_income"]) == (33000, 967000)
    assert (r[1]["withholding_tax"], r[1]["net_income"]) == (30, 1020)
    assert (r[2]["withholding_tax"], r[2]["net_income"]) == (3310, 97190)
    assert (r[3]["withholding_tax"], r[3]["net_income"]) == (33000, 967000.5)
    assert r[4] is None and r[5] is None


def test_unemployment_benefit_operating_js_cq17_p7():
    # CQ-17-07: 별표1 경계·장애인 열·상하한 notice·조항 인용·2026/2027 이직일 경계
    cases = [
        {"avg_daily_wage": 80000, "age": 30, "employment_months": 24},
        {"avg_daily_wage": 150000, "age": 40, "employment_months": 24},
        {"avg_daily_wage": 112000, "age": 35, "employment_months": 72},
        {"avg_daily_wage": 100000, "age": 49, "employment_months": 24},
        {"avg_daily_wage": 100000, "age": 50, "employment_months": 24},
        {"avg_daily_wage": 100000, "age": 35, "employment_months": 24, "is_disabled": 1},
        {"avg_daily_wage": 100000, "age": 35, "employment_months": 24, "is_disabled": 0},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 5},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 6},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 11.9},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 12},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 36},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 60},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 120},
        {"avg_daily_wage": 100000, "age": 55, "employment_months": 120},
        {"avg_daily_wage": 150000, "age": 40, "employment_months": 48, "separation_date": "2026-12-31"},
        {"avg_daily_wage": 150000, "age": 40, "employment_months": 48, "separation_date": "2027-01-01"},
        {"avg_daily_wage": 150000, "age": 40, "employment_months": 48, "separation_date": "2027-03-15"},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 48, "separation_date": "2025-12-31"},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 48, "separation_date": "2026/12/01"},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 0},
    ]
    r = _run_operating("unemployment-benefit", cases)
    assert r[0]["daily_benefit"] == 66048 and r[0]["total_benefit"] == 66048 * 150
    assert any("제45조제4항" in n and "제46조 제2항" in n for n in r[0]["notices"])
    assert r[1]["daily_benefit"] == 68100 and r[1]["benefit_days"] == 150
    assert any("제68조제1항" in n for n in r[1]["notices"])
    assert "고용노동부 고시" not in " ".join(r[1]["notices"])
    assert r[2]["daily_benefit"] == 67200 and r[2]["benefit_days"] == 210
    assert r[3]["benefit_days"] == 150 and r[4]["benefit_days"] == 180
    assert r[5]["benefit_days"] == 180 and r[6]["benefit_days"] == 150
    assert r[7]["total_benefit"] == 0 and r[7]["benefit_days"] == 0
    assert any("18개월" in n and "근사치" in n and "제40조" in n for n in r[7]["notices"])
    assert r[8]["benefit_days"] == 120
    assert r[9]["benefit_days"] == 120 and r[10]["benefit_days"] == 150
    assert r[11]["benefit_days"] == 180 and r[12]["benefit_days"] == 210
    assert r[13]["benefit_days"] == 240 and r[14]["benefit_days"] == 270
    assert r[15]["daily_benefit"] == 68100 and r[16]["daily_benefit"] == 70568.64      # 고용보험법 시행령 제68조제1항, 대통령령 제37052호
    assert not any("상한액 연동" in n for n in r[16]["notices"])
    assert any("상한액이 적용" in n and "제68조제1항" in n for n in r[16]["notices"])
    assert r[17]["daily_benefit"] == 70568.64
    assert r[18]["total_benefit"] == 0 and any("2026-01-01 이후" in n for n in r[18]["notices"])
    assert r[19] is None and r[20] is None
    # 모든 수급 가능 결과에 고용센터 심사·별표1(장애인) 안내
    for out in (r[0], r[1], r[5], r[16]):
        assert any("고용센터" in n and "별표1" in n and "장애인" in n for n in out["notices"])


def test_four_insurances_operating_js_cq17_p8():
    # CQ-17-08: 건강보험 월 상·하한, NP 천원 절사 후 판정, 기준·가정 notice, 산재 인용
    cases = [
        {"monthly_salary": 2000000},
        {"monthly_salary": 200000},
        {"monthly_salary": 280389},
        {"monthly_salary": 280390},
        {"monthly_salary": 409999},
        {"monthly_salary": 6590999},
        {"monthly_salary": 6591000},
        {"monthly_salary": 200000000},
        {"monthly_salary": 0},
    ]
    r = _run_operating("four-insurances", cases)
    assert (r[0]["national_pension"], r[0]["health_insurance"], r[0]["long_term_care"],
            r[0]["employment_insurance"], r[0]["total"]) == (95000, 71900, 9440, 18000, 194340)
    assert len(r[0]["notices"]) == 2
    assert "2026년 기준 요율" in r[0]["notices"][0]
    assert "2026년 7월~2027년 6월" in r[0]["notices"][0]
    assert "9,183,480원" in r[0]["notices"][0] and "20,160원" in r[0]["notices"][0]
    assert "2026년 11월분부터" in r[0]["notices"][0] and "부칙 제3조" in r[0]["notices"][0]
    assert "제13조제5항" in r[0]["notices"][-1]
    assert "산업재해보상보험법 제13조" not in " ".join(r[0]["notices"])
    assert r[1]["national_pension"] == 19470 and r[1]["health_insurance"] == 10080
    assert r[1]["long_term_care"] == 1320 and r[1]["employment_insurance"] == 1800
    assert r[1]["total"] == 32670
    assert len(r[1]["notices"]) == 4
    assert "국민연금은 하한" in r[1]["notices"][0]
    assert "보수월액 기준 건강보험료" in r[1]["notices"][1] and "하한이 적용" in r[1]["notices"][1]
    assert "2026년 기준 요율" in r[1]["notices"][2]
    assert "산재보험" in r[1]["notices"][3]
    assert "하한 적용 10,080원" in r[1]["_formula"]
    assert r[2]["health_insurance"] == 10080
    assert any("보수월액 기준 건강보험료" in n and "10,070원" in n for n in r[2]["notices"])
    assert r[3]["health_insurance"] == 10080
    assert not any("보수월액 기준 건강보험료" in n for n in r[3]["notices"])
    assert r[4]["national_pension"] == 19470
    assert any("국민연금은 하한" in n and "409,000원" in n for n in r[4]["notices"])
    assert r[5]["national_pension"] == 313020
    assert not any("국민연금은 상한" in n for n in r[5]["notices"])
    assert r[6]["national_pension"] == 313020
    assert any("국민연금은 상한" in n and "6,591,000원" in n for n in r[6]["notices"])
    assert r[7]["health_insurance"] == 4591740 and r[7]["long_term_care"] == 603350
    assert r[7]["total"] == 313020 + 4591740 + 603350 + 1800000
    assert any("보수월액 기준 건강보험료" in n and "상한이 적용" in n and "제32조" in n for n in r[7]["notices"])
    assert "상한 적용 4,591,740원" in r[7]["_formula"]
    assert r[8] is None


def test_severance_operating_js_cq17_p9():
    # CQ-17-09: 달력 1년·2/29·역전 날짜·1년 미만 안내·공통 notice·공식 산식
    cases = [
        {"avg_monthly_wage": 3000000, "start_date": "2025-01-01", "end_date": "2025-12-31"},
        {"avg_monthly_wage": 3000000, "start_date": "2025-01-01", "end_date": "2026-01-01"},
        {"avg_monthly_wage": 3000000, "start_date": "2024-01-01", "end_date": "2024-12-31"},
        {"avg_monthly_wage": 3000000, "start_date": "2024-01-01", "end_date": "2025-01-01"},
        {"avg_monthly_wage": 3000000, "start_date": "2024-02-29", "end_date": "2025-02-28"},
        {"avg_monthly_wage": 3000000, "start_date": "2024-02-29", "end_date": "2025-03-01"},
        {"avg_monthly_wage": 3000000, "start_date": "2025-02-01", "end_date": "2025-01-01"},
        {"avg_monthly_wage": 3000000, "start_date": "2025-01-01", "end_date": "2025-01-01"},
        {"avg_monthly_wage": 0, "start_date": "2025-01-01", "end_date": "2026-01-01"},
        {"avg_monthly_wage": 3000000, "start_date": "", "end_date": "2026-01-01"},
    ]
    r = _run_operating("severance-pay", cases)
    assert r[0]["severance_pay"] == 0
    assert len(r[0]["notices"]) == 4
    assert "1년 미만" in r[0]["notices"][0]
    assert "근로자퇴직급여 보장법 제4조·제8조" in r[0]["notices"][0]
    assert "취업규칙" in r[0]["notices"][0]
    assert r[1]["severance_pay"] == 3000000
    assert len(r[1]["notices"]) == 3
    assert "1일 평균임금 × 30일 × (재직일수 ÷ 365)" in r[1]["notices"][0]
    assert "근로기준법 제2조" in r[1]["notices"][0]
    assert "14일 이내" in r[1]["notices"][1] and "제9조" in r[1]["notices"][1]
    assert "15시간 미만" in r[1]["notices"][2] and "제4조" in r[1]["notices"][2]
    assert "(30일분)" in r[1]["_formula"] and "365÷365" in r[1]["_formula"]
    assert "3,000,000원" in r[1]["_formula"]
    assert r[2]["severance_pay"] == 0
    assert "1년 미만" in r[2]["notices"][0]
    assert abs(r[3]["severance_pay"] - 3000000 * 366 / 365) < 0.01
    assert r[4]["severance_pay"] == 0
    assert abs(r[5]["severance_pay"] - 3000000 * 366 / 365) < 0.01
    assert r[6] is None and r[7] is None
    assert r[8] is None and r[9] is None


def test_yearend_operating_js_cq17_p10():
    # CQ-17-10: 건강보험 월 상·하한, 입력 오류 null, 인원 보정, 공통 notice·조문
    cases = [
        {"total_salary": 40000000, "family_count": 3, "paid_tax": 1200000},
        {"total_salary": 80000000, "family_count": 1, "paid_tax": 9000000},
        {"total_salary": 30000000, "family_count": 1, "paid_tax": 500000},
        {"total_salary": 3000000, "family_count": 1, "paid_tax": 0},
        {"total_salary": 2000000000, "family_count": 1, "paid_tax": 0},
        {"total_salary": 0, "family_count": 1, "paid_tax": 0},
        {"total_salary": 30000000, "family_count": 1, "paid_tax": -1},
        {"total_salary": 40000000, "family_count": 0, "paid_tax": 0},
        {"total_salary": 40000000, "family_count": 2.5, "paid_tax": 0},
    ]
    r = _run_operating("연말정산_환급액_계산기", cases)
    assert r[0]["estimated_refund"] == 89543
    assert r[1]["estimated_refund"] == 1575249
    assert r[2]["estimated_refund"] == -1848  # GT YT-01
    assert len(r[0]["notices"]) == 8
    joined = " ".join(r[0]["notices"])
    assert "2026년 귀속 기준 요율로" in joined
    assert "소득세법 제137조" in joined and "제47조" in joined and "제50조" in joined and "제59조" in joined
    assert "지방소득세" in joined and "포함하지 않습니다" in joined
    assert "기납부 세액에는" in joined
    assert "인적공제는 본인을 포함한 인원수" in joined
    assert r[3]["estimated_refund"] == 0 and len(r[3]["notices"]) == 9
    assert "월 하한(10,080원)" in r[3]["notices"][0] and "제2025-222호" in r[3]["notices"][0]
    assert r[4]["estimated_refund"] == -786341154 and len(r[4]["notices"]) == 9
    assert "월 상한(4,591,740원)" in r[4]["notices"][0] and "제2025-222호" in r[4]["notices"][0]
    assert r[5] is None and r[6] is None
    assert r[7]["estimated_refund"] == -1560457
    assert r[8]["estimated_refund"] == -1110457
    assert "(1명, 본인 포함)" in r[7]["_detail"][3]["value"]
    assert "(3명, 본인 포함)" in r[8]["_detail"][3]["value"]
    assert "지방소득세(10%, 환급액 미반영)" in r[0]["_detail"][9]["label"]


def test_loan_operating_js_cq17_p11():
    # CQ-17-11: 원리금균등 공식·0% 분기·표시 반올림(299,709원)·고금리 경고 인용·가정 안내·입력 오류
    cases = [
        {"principal": 10000000, "annual_rate": 5, "term_years": 3},
        {"principal": 12000000, "annual_rate": 0, "term_years": 1},
        {"principal": 100000000, "annual_rate": 20, "term_years": 30},
        {"principal": 100000000, "annual_rate": 20.01, "term_years": 30},
        {"principal": 10000000, "annual_rate": "", "term_years": 3},
        {"principal": 10000000, "annual_rate": 5, "term_years": 0.1},
        {"principal": 10000000.5, "annual_rate": 5, "term_years": 3},
    ]
    r = _run_operating("loan-repayment-calculator", cases)
    assert round(r[0]["monthly_payment"]) == 299709
    assert round(r[0]["total_payment"]) == 10789523
    assert round(r[0]["total_interest"]) == 789523
    assert r[0]["notices"] == []
    assert "명목 연이율" in r[0]["_disclaimer"] and "월복리" in r[0]["_disclaimer"]
    assert r[1]["monthly_payment"] == 1000000 and r[1]["total_interest"] == 0
    assert "경고" not in r[2]["_disclaimer"]
    assert "경고" in r[3]["_disclaimer"] and "대통령령 제31593호" in r[3]["_disclaimer"]
    assert r[4]["_error"] == "invalid_input" and r[5]["_error"] == "non_integer_term"
    assert r[6]["monthly_payment"] == 0
    assert "대출 원금은 1원 단위의 정수로 입력해 주세요." in r[6]["notices"]
