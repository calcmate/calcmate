# -*- coding: utf-8 -*-
"""CQ-17-11 loan-repayment-calculator 운영 JS·생성기·문서 정합 테스트.

2026-12-19 기준 공식·계약:
- 원리금균등상환: 월상환액 = P×r×(1+r)^n ÷ ((1+r)^n−1), r = 연이율÷12÷100, n = 기간(년)×12
  (한국주택금융공사·은행권 원리금균등 정의, 0%는 P÷n)
- CQ-12 계약: 내부 무반올림, 표시 원 단위 HALF_UP, TP-B(총액 = 반올림 전 월상환액×n),
  I-1(총이자 = 총액−원금), 정수 원 원금, 정수 상환 횟수
- 법적 근거: 민법 제598조(소비대차)·제600조(이자 계산 시기)·제387조(이행지체),
  이자제한법 제2조제1항·대통령령 제31593호(최고이자율 연 20%, 2021. 7. 7. 시행)
- GT v2.1.0 RELEASED 8건 (변경 없음)
"""
import json
import re
import subprocess
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
SLUG = "loan-repayment-calculator"
GT = ROOT / "ground_truth" / SLUG / "v2.1.0.json"
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")
    from modules.registry_loader import invalidate
    invalidate()
    yield
    invalidate()


def _run_operating(cases):
    from modules.review_center import _node_compute
    js = (SITE / SLUG / "script.js").read_text(encoding="utf-8")
    out = []
    for c in cases:
        st, res = _node_compute(js, c)
        assert st == "ok", res
        out.append(res)
    return out


def _contract(principal, annual_rate, term_years):
    with localcontext() as ctx:
        ctx.prec = 50
        p = Decimal(str(principal))
        r = Decimal(str(annual_rate)) / 12 / 100
        n = int(round(Decimal(str(term_years)) * 12))
        m = p / n if r == 0 else p * r * (1 + r) ** n / ((1 + r) ** n - 1)
        t = m * n
        i = t - p
        q = lambda x: int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        return q(m), q(t), q(i)


def test_operating_js_matches_generated():
    from modules.registry_loader import load_registry
    from modules.app_generator import generate_js
    generated = generate_js(load_registry()[SLUG], {})
    operating = (SITE / SLUG / "script.js").read_text(encoding="utf-8")
    assert generated == operating


def test_ground_truth_v21_8_cases_match_operating_js():
    suite = json.loads(GT.read_text(encoding="utf-8"))
    assert suite["status"] == "RELEASED" and len(suite["cases"]) == 8
    results = _run_operating([c["inputs"] for c in suite["cases"]])
    for case, got in zip(suite["cases"], results):
        want = case["expected_outputs"]
        for field, tol_key in (
            ("monthly_payment", "tolerance"),
            ("total_payment", "tolerance_total_payment"),
            ("total_interest", "tolerance_interest"),
        ):
            assert abs(got[field] - want[field]) <= case[tol_key], (case["case_id"], field, got[field], want[field])
        assert bool(got["notices"]) == (case["inputs"]["annual_rate"] > 20)      # 연 20%를 넘을 때만 경고한다
        # TP-B / I-1: 반올림 전 float 관계 유지
        n = case["inputs"]["term_years"] * 12
        assert got["total_payment"] == got["monthly_payment"] * n
        assert got["total_interest"] == got["total_payment"] - case["inputs"]["principal"]
        assert "원리금균등상환" in got["_formula"] and "월이율" in got["_formula"]
        assert "고정금리" in got["_disclaimer"]


def test_formula_matches_independent_decimal_and_worked_example():
    cases = [
        {"principal": 10000000, "annual_rate": 5, "term_years": 3},
        {"principal": 12000000, "annual_rate": 0, "term_years": 1},
        {"principal": 100000000, "annual_rate": 5, "term_years": 30},
        {"principal": 10000000, "annual_rate": 6, "term_years": 3 / 12},  # 3개월(0.25년)
    ]
    got = _run_operating(cases)
    for c, r in zip(cases, got):
        assert _contract(c["principal"], c["annual_rate"], c["term_years"]) == (
            round(r["monthly_payment"]), round(r["total_payment"]), round(r["total_interest"])
        )
    # 본문 계산 예시(1,000만·5%·3년)
    assert round(got[0]["monthly_payment"]) == 299709
    assert round(got[0]["total_payment"]) == 10789523
    assert round(got[0]["total_interest"]) == 789523
    assert "0.4167%" in got[0]["_formula"] and "36회" in got[0]["_formula"]
    # 0% 분기
    assert got[1]["monthly_payment"] == 1000000
    assert got[1]["total_payment"] == 12000000 and got[1]["total_interest"] == 0
    # 3개월(0.25년)
    assert round(got[3]["monthly_payment"]) == _contract(10000000, 6, 0.25)[0]


def test_invalid_inputs_and_decimal_principal():
    res = _run_operating([
        {"principal": 0, "annual_rate": 5, "term_years": 30},
        {"principal": 10000000, "annual_rate": -1, "term_years": 3},
        {"principal": 10000000, "annual_rate": 5, "term_years": 0},
        {"principal": 10000000, "annual_rate": "", "term_years": 3},
        {"principal": 10000000, "annual_rate": 5, "term_years": 0.1},  # n=1.2 비정수
        {"principal": 10000000, "annual_rate": "abc", "term_years": 3},
        {"principal": 10000000.5, "annual_rate": 5, "term_years": 3},
    ])
    for r in res[:3]:
        assert r.get("_error") == "invalid_input"
    assert res[3].get("_error") == "invalid_input"
    assert res[4].get("_error") == "non_integer_term"
    assert res[5].get("_error") == "invalid_input"
    dec = res[6]
    assert dec["monthly_payment"] == 0 and dec["total_payment"] == 0 and dec["total_interest"] == 0
    assert "대출 원금은 1원 단위의 정수로 입력해 주세요." in dec["notices"]


def test_rate_warning_citation_and_assumptions():
    at20, over20, extreme = _run_operating([
        {"principal": 10000000, "annual_rate": 20, "term_years": 3},
        {"principal": 10000000, "annual_rate": 20.01, "term_years": 3},
        {"principal": 10000000, "annual_rate": 1000, "term_years": 30},
    ])
    assert at20["notices"] == [] and at20["_over_case"] == 0
    (warning,) = over20["notices"]
    for word in ("경고", "법정 최고이자율(연 20%)", "이자제한법 제2조제1항", "대통령령 제31593호", "10만원 미만", "금융회사와 대부업체"):
        assert word in warning, word
    # 20% 초과는 엔진이 막지 않고 알린다. 화면은 연 100%가 넘으면 결과 대신 이유를 보여 준다(AP-9.1)
    assert over20["_rate_excluded"] == 0 and extreme["_rate_excluded"] == 1 and "경고" in extreme["notices"][0]
    d = at20["_disclaimer"]
    for word in ("고정금리", "중도상환수수료", "연체이자", "보증료", "세금", "반올림하기 전 금액", "상환표와 조금 다를 수"):
        assert word in d, word


def test_content_legal_basis_and_faq_fixed():
    html = (SITE / SLUG / "index.html").read_text(encoding="utf-8")
    for good in ("이자제한법 제2조", "금융소비자 보호에 관한 법률 제20조제1항제4호", "https://www.law.go.kr/법령/이자제한법"):
        assert good in html, good
    assert "연이율을 12로 나누어 계산" in (SITE / SLUG / "script.js").read_text(encoding="utf-8")      # 한 달 이자를 구하는 방법
    for bad in ("제405조", "제406조", "누가 대출 상환을 받", "민법 제 3장 제 3절", "금융업 관련 법령"):
        assert bad not in html, bad
    # JSON-LD FAQ와 화면 FAQ 문구 일치
    m = re.search(r'<script type="application/ld\+json">\s*(\{\s*"@context": "https://schema.org",\s*"@type": "FAQPage".*?\})\s*</script>', html, re.S)
    assert m, "FAQPage JSON-LD 없음"
    faq = json.loads(m.group(1))["mainEntity"]
    assert len(faq) == 4
    for item in faq:
        assert item["name"] in html
        assert item["acceptedAnswer"]["text"] in html


def test_registry_checklist_reflects_review():
    doc = yaml.safe_load((ROOT / "docs" / "registry" / "labor_af.yaml").read_text(encoding="utf-8"))
    item = next(i for i in doc[SLUG]["review_checklist"] if i["id"] == "formula_accuracy")
    assert "CQ-17-11" in item["display_value"]
    assert "민법 제598조" in item["display_value"] and "대통령령 제31593호" in item["display_value"]
    assert "미확인(CQ-17·18)" not in item["display_value"]
