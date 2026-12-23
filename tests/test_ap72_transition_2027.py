# -*- coding: utf-8 -*-
"""AP-7.2: 2027년 1월 1일 기준 빌드의 계산값·안내와, 버전이 붙은 스크립트 주소.

배포본이 2026년 것인 동안에는 새로 생성한 JS를, 전환 재빌드(AP-7.3) 뒤에는 배포본을 검사한다.
기대값은 아래 기준으로 손으로 계산했다.
- 국민연금 5.0%, 건강보험 3.595%, 장기요양 13.14%(인상안 공포 전), 고용보험 0.9%, 각 10원 미만 버림
- 최저임금 10,700원 → 구직급여 하한 10,700×8×80% = 68,480원, 상한 68,100원(개정안 공포 전)
- 일반 인적용역 2% + 지방소득세 10%, 전기차 감면은 2026-12-31 취득분까지
"""
import html as _html
import json
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import TRANSITION_SLUGS, deployed_in, use_build

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
CAR = "자동차_취등록세_계산기"
CAP = "상한액 연동 시행령 개정안"
needs_node = pytest.mark.skipif(
    subprocess.run(["node", "--version"], capture_output=True).returncode != 0, reason="Node.js not installed")


def _run(monkeypatch, tmp_path, slug, inputs, as_of="2027-01-01"):
    from modules.js_node_runner import run_calculator
    use_build(monkeypatch, tmp_path, as_of)
    results, meta = run_calculator(slug, [inputs])
    assert meta["ok"], meta
    return results[0]


@needs_node
@pytest.mark.parametrize("slug,inputs,expected", [
    ("four-insurances", {"monthly_salary": 3_000_000},
     {"national_pension": 150_000, "health_insurance": 107_850, "long_term_care": 14_170,
      "employment_insurance": 27_000, "total": 299_020}),
    ("four-insurances", {"monthly_salary": 2_000_000},
     {"national_pension": 100_000, "health_insurance": 71_900, "long_term_care": 9_440,
      "employment_insurance": 18_000, "total": 199_340}),
    ("weekly-holiday-allowance", {"hourly_wage": 10_700, "weekly_hours": 40}, {"weekly_holiday_pay": 85_600}),
    ("weekly-holiday-allowance", {"hourly_wage": 10_700, "weekly_hours": 25}, {"weekly_holiday_pay": 53_500}),
    ("freelancer-tax-3p3", {"gross_income": 1_000_000}, {"withholding_tax": 22_000, "net_income": 978_000}),
    ("freelancer-tax-3p3", {"gross_income": 1_000_000, "payment_date": "2026-12-31"},
     {"withholding_tax": 33_000, "net_income": 967_000}),
    ("unemployment-benefit", {"avg_daily_wage": 150_000, "age": 40, "employment_months": 24},
     {"daily_benefit": 68_480, "benefit_days": 150, "total_benefit": 10_272_000}),
    ("unemployment-benefit", {"avg_daily_wage": 150_000, "age": 40, "employment_months": 24,
                              "separation_date": "2026-12-31"},
     {"daily_benefit": 68_100, "benefit_days": 150, "total_benefit": 10_215_000}),
    (CAR, {"car_price": 20_000_000, "car_type": 1, "eco_type": 1}, {"exemption_amount": 0, "acquisition_tax": 1_400_000}),
    (CAR, {"car_price": 20_000_000, "car_type": 1, "eco_type": 2}, {"exemption_amount": 1_400_000, "acquisition_tax": 0}),
])
def test_2027_amounts(monkeypatch, tmp_path, slug, inputs, expected):
    out = _run(monkeypatch, tmp_path, slug, inputs)
    assert {k: out[k] for k in expected} == expected


@needs_node
@pytest.mark.parametrize("as_of,separation_date,shown", [
    ("2026-12-31", "", 0), ("2026-12-31", "2026-12-31", 0), ("2026-12-31", "2027-01-01", 1),
    ("2027-01-01", "", 1), ("2027-01-01", "2026-12-31", 0), ("2027-01-01", "2027-01-01", 1)])
def test_unemployment_cap_bill_notice_survives_transition(monkeypatch, tmp_path, as_of, separation_date, shown):
    """2027년 이직자에게는 빌드 연도와 관계없이 한 번, 2026년 이직자에게는 나오지 않는다."""
    out = _run(monkeypatch, tmp_path, "unemployment-benefit",
               {"avg_daily_wage": 100_000, "age": 40, "employment_months": 24, "separation_date": separation_date}, as_of)
    assert sum(CAP in n for n in out["notices"]) == shown


def test_unemployment_cap_bill_notice_disappears_when_cap_is_updated(monkeypatch):
    from modules import app_generator as AG
    from modules.registry_loader import load_registry
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2027-01-01")
    real = AG._ub_periods

    def updated(reg):
        active, pending = real(reg)
        return [{**p, "max": 70_568} if p["from"] == "2027-01-01" else p for p in active], pending

    calc = load_registry()["unemployment-benefit"]
    guard = "if (period.min > period.max"
    assert guard in AG._compute_js(calc)
    monkeypatch.setattr(AG, "_ub_periods", updated)
    assert guard not in AG._compute_js(calc)


@needs_node
@pytest.mark.parametrize("car_type,eco_type,shown", [(1, 0, 0), (1, 1, 1), (1, 2, 0), (2, 1, 1), (2, 2, 0)])
def test_ev_notice_once_and_only_for_electric(monkeypatch, tmp_path, car_type, eco_type, shown):
    out = _run(monkeypatch, tmp_path, CAR, {"car_price": 30_000_000, "car_type": car_type, "eco_type": eco_type})
    ev = [n for n in out["notices"] if "전기자동차" in n]
    assert len(ev) == shown
    if shown:      # 취득일 입력이 없으므로 2026년 취득분의 감면 가능성을 알려야 한다
        assert "2026년에 취득했다면 140만원까지" in ev[0] and "제66조제4항" in ev[0]


@pytest.mark.parametrize("ref,ok", [
    ('src="script.js"', True), ("src='script.js'", True), ('src="script.js?v=8b0d056e68"', True),
    ('src="other.js"', False), ('src="script.js?v="', False), ('src="script.js?next=1"', False), ("", False)])
def test_versioned_script_reference(ref, ok):
    from modules.app_generator import references_script, render_inline_calculator
    assert references_script(f"<body><script {ref}></script></body>") is ok
    js = r"var re = /\d\1/;"           # 역참조처럼 보이는 문자가 바뀌지 않아야 한다
    inline = render_inline_calculator({"index.html": f"<body><script {ref}></script></body>", "script.js": js})
    assert (f"<script>{js}</script>" in inline) is ok


def _leftover(page, rows):
    """실제로 적용한 경우(예: 13.14% 유지)를 페이지에서 찾아, 바뀌었어야 하는데 남아 있는 옛 문구의 위치를 돌려준다.
    교체안의 "변경 없음"은 원문을 그대로 두라는 뜻이라 남아 있어도 된다."""
    def after(row, case):
        return row["이후"][case] if isinstance(row["이후"], dict) else row["이후"]
    cases = {c for r in rows if isinstance(r["이후"], dict) for c in r["이후"]} or {None}
    body = [r for r in rows if "article_content" in r["열"]]
    applied = [c for c in cases if all(after(r, c) == "변경 없음" or _html.unescape(after(r, c)) in page for r in body)]
    assert len(applied) == 1, f"적용한 경우를 하나로 정할 수 없음: {applied}"
    return [r["위치"] for r in rows if after(r, applied[0]) != "변경 없음" and r["이전"] not in after(r, applied[0])
            and _html.unescape(r["이전"]) in page]


def test_leftover_check():
    rows = [{"위치": "요율", "열": ["article_content"], "이전": "4.75%", "이후": "5.0%"},
            {"위치": "예시", "열": ["article_content"], "이전": "14,170원", "이후": {"유지": "변경 없음", "인상": "14,990원"}},
            {"위치": "안내", "열": ["article_content"], "이전": "인상 예정", "이후": {"유지": "공포 전", "인상": "올랐음"}}]
    assert _leftover("5.0% 14,170원 공포 전", rows) == []
    assert _leftover("5.0% 14,990원 올랐음", rows) == []
    assert _leftover("5.0% 4.75% 14,170원 공포 전", rows) == ["요율"]
    assert _leftover("5.0% 14,990원 14,170원 올랐음", rows) == ["예시"]
    with pytest.raises(AssertionError):
        _leftover("5.0% 14,170원 인상 예정", rows)          # 일부만 적용함


@pytest.mark.skipif(deployed_in(2026), reason="AP-7.3 전환 재빌드 뒤에 검사한다")
@pytest.mark.parametrize("slug", sorted(TRANSITION_SLUGS))
def test_old_text_is_gone_after_transition(slug):
    page = _html.unescape((SITE / slug / "index.html").read_text(encoding="utf-8"))
    rows = json.loads((ROOT / "docs" / "calculator_factory" / "AP-7.2_2027_본문_교체안.json")
                      .read_text(encoding="utf-8"))["계산기"][slug]
    assert _leftover(page, rows) == []
