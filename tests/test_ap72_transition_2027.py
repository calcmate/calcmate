# -*- coding: utf-8 -*-
"""AP-7.2: 2027년 1월 1일 기준 빌드의 계산값·안내와, 버전이 붙은 스크립트 주소.

배포본이 2026년 것인 동안에는 새로 생성한 JS를, 전환 재빌드(AP-7.3) 뒤에는 배포본을 검사한다.
기대값은 아래 기준으로 손으로 계산했다.
- 국민연금 5.0%, 건강보험 3.595%, 장기요양 13.90%, 고용보험 1.0%, 각 10원 미만 버림(별도 에이전트가 조문으로 계산)
- 최저임금 10,700원 → 구직급여 하한 10,700×8×80% = 68,480원, 2027년 이직자 상한 70,568.64원(대통령령 제37052호)
- 일반 인적용역 2% + 지방소득세 10%, 전기차 감면 한도는 2027년 취득분 90만원(법률 제22178호)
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
     {"national_pension": 150_000, "health_insurance": 107_850, "long_term_care": 14_990,
      "employment_insurance": 30_000, "total": 302_840}),
    ("four-insurances", {"monthly_salary": 2_000_000},
     {"national_pension": 100_000, "health_insurance": 71_900, "long_term_care": 9_990,
      "employment_insurance": 20_000, "total": 201_890}),
    ("weekly-holiday-allowance", {"hourly_wage": 10_700, "weekly_hours": 40}, {"weekly_holiday_pay": 85_600}),
    ("weekly-holiday-allowance", {"hourly_wage": 10_700, "weekly_hours": 25}, {"weekly_holiday_pay": 53_500}),
    ("freelancer-tax-3p3", {"gross_income": 1_000_000}, {"withholding_tax": 22_000, "net_income": 978_000}),
    ("freelancer-tax-3p3", {"gross_income": 1_000_000, "payment_date": "2026-12-31"},
     {"withholding_tax": 33_000, "net_income": 967_000}),
    ("unemployment-benefit", {"avg_daily_wage": 150_000, "age": 40, "employment_months": 24},
     {"daily_benefit": 70568.64, "benefit_days": 150, "total_benefit": 10_585_296}),
    ("unemployment-benefit", {"avg_daily_wage": 150_000, "age": 40, "employment_months": 24,
                              "separation_date": "2026-12-31"},
     {"daily_benefit": 68_100, "benefit_days": 150, "total_benefit": 10_215_000}),
    (CAR, {"car_price": 20_000_000, "car_type": 1, "eco_type": 1, "vat_type": 2}, {"exemption_amount": 900_000, "acquisition_tax": 500_000}),
    (CAR, {"car_price": 20_000_000, "car_type": 1, "eco_type": 2, "vat_type": 2}, {"exemption_amount": 1_400_000, "acquisition_tax": 0}),
])
def test_2027_amounts(monkeypatch, tmp_path, slug, inputs, expected):
    out = _run(monkeypatch, tmp_path, slug, inputs)
    assert {k: out[k] for k in expected} == expected


@needs_node
@pytest.mark.parametrize("as_of", ["2026-12-31", "2027-01-01"])
@pytest.mark.parametrize("separation_date", ["", "2026-12-31", "2027-01-01"])
def test_unemployment_cap_bill_notice_is_gone(monkeypatch, tmp_path, as_of, separation_date):
    """시행령이 공포됐으므로 '개정안(공포 전)' 안내는 어디에도 나오지 않는다."""
    out = _run(monkeypatch, tmp_path, "unemployment-benefit",
               {"avg_daily_wage": 100_000, "age": 40, "employment_months": 24, "separation_date": separation_date}, as_of)
    assert not any(CAP in n for n in out["notices"])


@needs_node
@pytest.mark.parametrize("car_type,eco_type,shown", [(1, 0, 0), (1, 1, 1), (1, 2, 0), (2, 1, 1), (2, 2, 0)])
def test_ev_notice_once_and_only_for_electric(monkeypatch, tmp_path, car_type, eco_type, shown):
    out = _run(monkeypatch, tmp_path, CAR, {"car_price": 30_000_000, "car_type": car_type, "eco_type": eco_type})
    ev = [n for n in out["notices"] if "제66조제4항" in n]
    assert len(ev) == shown
    if shown:      # 취득일 입력이 없으므로 어느 해 기준인지와 다른 해의 한도를 알려야 한다
        assert "2027년이면 90만원" in ev[0] and "2028~2029년이면 70만원" in ev[0] and "2027년 취득 기준" in ev[0]


@pytest.mark.parametrize("ref,ok", [
    ('src="script.js"', True), ("src='script.js'", True), ('src="script.js?v=8b0d056e68"', True),
    ('src="other.js"', False), ('src="script.js?v="', False), ('src="script.js?next=1"', False), ("", False)])
def test_versioned_script_reference(ref, ok):
    from modules.app_generator import references_script, render_inline_calculator
    assert references_script(f"<body><script {ref}></script></body>") is ok
    js = r"var re = /\d\1/;"           # 역참조처럼 보이는 문자가 바뀌지 않아야 한다
    inline = render_inline_calculator({"index.html": f"<body><script {ref}></script></body>", "script.js": js})
    assert (f"<script>{js}</script>" in inline) is ok


def _leftover(page, rows, moved=()):
    """실제로 적용한 경우(예: 13.14% 유지)를 페이지에서 찾아, 바뀌었어야 하는데 남아 있는 옛 문구의 위치를 돌려준다.
    교체안의 "변경 없음"은 원문을 그대로 두라는 뜻이라 남아 있어도 된다. moved: 하단 FAQ가 대신해 본문에는 없는 문구."""
    def after(row, case):
        return row["이후"][case] if isinstance(row["이후"], dict) else row["이후"]
    cases = {c for r in rows if isinstance(r["이후"], dict) for c in r["이후"]} or {None}
    body = [r for r in rows if "article_content" in r["열"] and r["위치"] not in moved]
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
    merged = json.loads((ROOT / "docs" / "calculator_factory" / "AP-7.5_FAQ_통합_초안_6개.json")
                        .read_text(encoding="utf-8"))["calculators"].get(slug) or {}
    moved = {x["출처"] for x in merged.get("대체되는_교체문구") or []}
    if list((ROOT / "docs" / "calculator_factory").glob(f"AP-*_본문_FAQ_교체안/{slug}.json")):
        # AP-8.2와 AP-9.1에서 본문을 새로 썼다. 새 문구가 그대로 있는지는 볼 수 없고, 옛 문구가 남지 않았는지는 계속 본다.
        for r in rows:
            after = r["이후"].values() if isinstance(r["이후"], dict) else [r["이후"]]
            if "변경 없음" not in after and not any(r["이전"] in a for a in after):
                assert _html.unescape(r["이전"]) not in page, r["위치"]
        return
    assert _leftover(page, rows, moved) == []
