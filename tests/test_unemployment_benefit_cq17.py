# -*- coding: utf-8 -*-
"""CQ-17-07: unemployment-benefit 공식 기준 대조·안내 회귀 테스트.

- 운영 JS(data/workspace/_site/unemployment-benefit/script.js)를 Node로 실행해
  고용보험법 제40·41·42·45·46·50조·별표1, 시행령 제68조제1항, 2026 최저임금 기준의
  독립 기대값과 대조한다.
- 별표1 '50세 이상 및 장애인' 열, 상한·하한 notice 조항 인용, 수급 요건 근사치 안내,
  본문·Registry 정합성을 고정한다.
"""
import json
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import DEPLOYED_RATE_DATE, deployed_in, use_build

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"

NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")

DAILY_MAX_2026 = 68100
MIN_WAGE_2026 = 10320
DAILY_MIN_2026 = 66048  # 10,320 × 8 × 80%
DAILY_MIN_2027 = 68480  # 10,700 × 8 × 80%


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-18")   # 이 파일의 기대값은 2026년 기준


def _run(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("unemployment-benefit", cases)
    assert meta.get("ok") is True, meta
    return results


# ── 공식 소정급여일수 표 (고용보험법 제50조·별표1) ─────────────────────────────
# 피보험기간: 1년 미만 120 / 1~3년 150·180 / 3~5년 180·210 / 5~10년 210·240 / 10년+ 240·270
# 왼쪽 = 50세 미만, 오른쪽 = 50세 이상 및 장애인(장애인은 나이와 관계없이 오른쪽 열)
OFFICIAL_DAYS = [
    # (개월, 50세 미만 기대, 50세 이상 기대, 판정)
    (6, 120, 120, "일치 (6개월 경계, 1년 미만)"),
    (11, 120, 120, "일치 (1년 직전)"),
    (12, 150, 180, "일치 (1년 경계)"),
    (35, 150, 180, "일치 (3년 직전)"),
    (36, 180, 210, "일치 (3년 경계)"),
    (59, 180, 210, "일치 (5년 직전)"),
    (60, 210, 240, "일치 (5년 경계)"),
    (119, 210, 240, "일치 (10년 직전)"),
    (120, 240, 270, "일치 (10년 경계, 최대)"),
    (240, 240, 270, "일치 (20년, 최대 유지)"),
]


def test_official_benefit_days_table_matches_operating_js():
    cases = []
    for months, _, _, _ in OFFICIAL_DAYS:
        cases.append({"avg_daily_wage": 100000, "age": 49, "employment_months": months})
        cases.append({"avg_daily_wage": 100000, "age": 50, "employment_months": months})
    results = _run(cases)
    for idx, (months, under50, age50p, judgment) in enumerate(OFFICIAL_DAYS):
        u = results[idx * 2]
        a = results[idx * 2 + 1]
        assert u["benefit_days"] == under50, (months, judgment, u)
        assert a["benefit_days"] == age50p, (months, judgment, a)


def test_age_boundary_49_vs_50():
    r = _run([
        {"avg_daily_wage": 100000, "age": 49, "employment_months": 24},
        {"avg_daily_wage": 100000, "age": 49.9, "employment_months": 24},
        {"avg_daily_wage": 100000, "age": 50, "employment_months": 24},
    ])
    assert r[0]["benefit_days"] == 150 and r[1]["benefit_days"] == 150
    assert r[2]["benefit_days"] == 180


def test_disability_uses_age50_plus_column_regardless_of_age():
    r = _run([
        {"avg_daily_wage": 100000, "age": 30, "employment_months": 24},
        {"avg_daily_wage": 100000, "age": 30, "employment_months": 24, "is_disabled": 1},
        {"avg_daily_wage": 100000, "age": 30, "employment_months": 24, "is_disabled": 0},
        {"avg_daily_wage": 100000, "age": 30, "employment_months": 24, "is_disabled": True},
        {"avg_daily_wage": 100000, "age": 30, "employment_months": 24, "is_disabled": False},
        {"avg_daily_wage": 100000, "age": 30, "employment_months": 12, "is_disabled": 1},
        {"avg_daily_wage": 100000, "age": 30, "employment_months": 120, "is_disabled": 1},
    ])
    assert r[0]["benefit_days"] == 150
    assert r[1]["benefit_days"] == 180
    assert r[2]["benefit_days"] == 150
    assert r[3]["benefit_days"] == 180
    assert r[4]["benefit_days"] == 150
    assert r[5]["benefit_days"] == 180 and r[6]["benefit_days"] == 270


def test_ineligible_under_six_months_with_notice():
    r = _run([
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 5},
        {"avg_daily_wage": 200000, "age": 40, "employment_months": 5.9},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": -1},
        {"avg_daily_wage": 0, "age": 40, "employment_months": 24},
    ])
    for out in r[:2]:
        assert out["daily_benefit"] == 0 and out["benefit_days"] == 0 and out["total_benefit"] == 0
        notice = out["notices"][0]
        assert "18개월" in notice and "180일" in notice and "제40조" in notice
        assert "근사치" in notice and "고용센터" in notice
        assert not any("상한액" in n or "하한액" in n for n in out["notices"])
    assert r[2] is None and r[3] is None


def test_daily_amount_2026_with_official_citations():
    r = _run([
        {"avg_daily_wage": 80000, "age": 40, "employment_months": 24},    # 60%=48,000 < 하한
        {"avg_daily_wage": 110080, "age": 40, "employment_months": 24},   # 60%=66,048 = 하한 경계
        {"avg_daily_wage": 112000, "age": 40, "employment_months": 24},   # 60%=67,200
        {"avg_daily_wage": 113500, "age": 40, "employment_months": 24},   # 60%=68,100 = 상한 경계
        {"avg_daily_wage": 150000, "age": 40, "employment_months": 24},   # 60%=90,000 > 상한
    ])
    assert r[0]["daily_benefit"] == DAILY_MIN_2026
    assert any("제45조제4항" in n and "제46조 제2항" in n and "하한액이 적용" in n for n in r[0]["notices"])
    assert r[1]["daily_benefit"] == DAILY_MIN_2026
    assert not any("하한액이 적용" in n or "상한액이 적용" in n for n in r[1]["notices"])
    assert r[2]["daily_benefit"] == 67200
    assert r[3]["daily_benefit"] == DAILY_MAX_2026
    assert not any("하한액이 적용" in n or "상한액이 적용" in n for n in r[3]["notices"])
    assert r[4]["daily_benefit"] == DAILY_MAX_2026
    assert any("제68조제1항" in n and "상한액이 적용" in n for n in r[4]["notices"])
    assert not any("고용노동부 고시" in n for n in r[4]["notices"])


def test_2027_separation_date_uses_new_cap_and_floor():
    r = _run([
        {"avg_daily_wage": 150000, "age": 40, "employment_months": 48, "separation_date": "2026-12-31"},
        {"avg_daily_wage": 150000, "age": 40, "employment_months": 48, "separation_date": "2027-01-01"},
        {"avg_daily_wage": 80000, "age": 40, "employment_months": 48, "separation_date": "2027-03-15"},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 48, "separation_date": "2025-12-31"},
        {"avg_daily_wage": 100000, "age": 40, "employment_months": 48, "separation_date": "2026/12/01"},
    ])
    assert r[0]["daily_benefit"] == DAILY_MAX_2026
    assert r[0]["total_benefit"] == DAILY_MAX_2026 * 180
    assert r[1]["daily_benefit"] == 70568.64          # 고용보험법 시행령 제68조제1항, 대통령령 제37052호
    assert any("제68조제1항" in n and "상한액이 적용" in n for n in r[1]["notices"])
    assert r[2]["daily_benefit"] == DAILY_MIN_2027
    assert any("제46조 제2항" in n and "하한액이 적용" in n for n in r[2]["notices"])
    assert not any("상한액 연동" in n for out in r[1:3] for n in out["notices"])
    assert r[3]["total_benefit"] == 0
    assert any("2026-01-01 이후 이직자 기준" in n for n in r[3]["notices"])
    assert r[4] is None


def test_eligible_notice_states_review_and_disability_rule():
    out = _run([{"avg_daily_wage": 112000, "age": 40, "employment_months": 24}])[0]
    assert any("고용센터" in n and "제40조·제58조" in n for n in out["notices"])
    assert any("근사치" in n for n in out["notices"])
    assert any("별표1" in n and "장애인" in n and "50세 이상" in n for n in out["notices"])
    assert any("8시간" in n and "단시간" in n for n in out["notices"])


def test_ground_truth_draft_cases_match_operating_js():
    gt = json.loads((ROOT / "ground_truth" / "unemployment-benefit" / "v1.json").read_text(encoding="utf-8"))
    assert gt["status"] == "DRAFT"
    cases = [c["inputs"] for c in gt["cases"]]
    results = _run(cases)
    for case, out in zip(gt["cases"], results):
        assert out is not None, case["case_id"]
        for key, want in case["expected_outputs"].items():
            assert abs(out[key] - want) <= case["tolerance"], (case["case_id"], key, out[key], want)


def test_registry_and_legal_docs_alignment():
    from modules.registry_loader import load_registry, load_registry_v3
    ub = load_registry()["unemployment-benefit"]
    periods = {p["separation_from"]: p for p in ub["benefit_periods"]}
    assert (periods["2026-01-01"]["min_wage_hourly"], periods["2026-01-01"]["daily_max"]) == (10320, 68100)
    assert (periods["2027-01-01"]["min_wage_hourly"], periods["2027-01-01"]["wage_cap_permille"]) == (10700, 1374)
    assert "daily_max" not in periods["2027-01-01"]
    assert ub["extra_inputs"]["is_disabled"]["type"] == "boolean"
    assert list(ub["extra_inputs"])[-1] == "separation_date"
    bdt = ub["benefit_days_table"]
    assert bdt["under_50"][-1]["days"] == 240
    assert bdt["age_50_plus"][-1]["days"] == 270
    v3 = load_registry_v3()["unemployment-benefit"]
    assert "is_disabled" in v3["field_labels"] and "is_disabled" in v3["input_labels"]


def test_operating_script_matches_generator(monkeypatch):
    from modules.registry_loader import invalidate, load_registry
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", DEPLOYED_RATE_DATE)
    invalidate()
    from modules.app_generator import generate_js
    calc = load_registry()["unemployment-benefit"]
    assert (SITE / "unemployment-benefit" / "script.js").read_text(encoding="utf-8") == generate_js(calc, {})


def test_index_html_article_faq_and_inputs_aligned():
    html = (SITE / "unemployment-benefit" / "index.html").read_text(encoding="utf-8")
    assert 'id="in_is_disabled"' in html and "장애인 여부" in html
    # AP-2.6(90e103f)부터 "해당 시 체크"는 이름에서 떨어져 단위로 표시된다.
    assert '"name": "is_disabled", "label": "장애인 여부", "type": "boolean", "unit": "해당 시 체크"' in html
    assert "제41조" in html and "제42조" in html and "제50조·별표1" in html
    assert "제45조제4항·제46조제2항" in html
    assert "시행령 제68조제1항" in html
    assert "장애인은 나이와 관계없이" in html
    assert "3개월 일평균임금의 60%를 기초일액으로" not in html
    # 제48조는 수급기간(12개월) 근거로만 쓴다. 소정급여일수의 근거는 제50조·별표1이다.
    before = html.split("제48조")[:-1]
    assert all("수급기간" in part[-150:] or "12개월 안에" in part[-150:] for part in before)
    assert "ei.go.kr" not in html
    assert "68,480원" in html
    if deployed_in(2026):
        assert "2027년 이직일" in html
