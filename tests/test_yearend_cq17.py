# -*- coding: utf-8 -*-
"""CQ-17-10 연말정산_환급액_계산기 운영 JS·생성기·문서 정합 테스트.

2026-12-19 기준 공식 기준(2026년 귀속, 2027년 2월 정산):
- 소득세법 제137조(연말정산), 제73조제1항제1호(확정신고 면제)
- 제47조 근로소득공제(한도 2,000만원), 제50조 기본공제(1명당 150만원)
- 제51조의3 연금보험료공제, 제52조 보험료공제
- 제55조 세율표, 제59조 근로소득세액공제·한도
- 2026년 4대보험 근로자 요율(국민연금 4.75%, 건강보험 3.595%·월 상·하한
  10,080원/4,591,740원, 장기요양 13.14%, 고용보험 0.9%)
- 2026-12-02 세법 개정은 2027년 소득분부터 적용 → 2026년 귀속은 종전 규정
"""
import json
import subprocess
from datetime import date
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
SLUG = "연말정산_환급액_계산기"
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


def test_operating_js_matches_generated():
    from modules.registry_loader import load_registry
    from modules.app_generator import generate_js
    generated = generate_js(load_registry()[SLUG], {})
    operating = (SITE / SLUG / "script.js").read_text(encoding="utf-8")
    assert generated == operating


def test_ground_truth_8_cases_match_operating_js():
    suite = json.loads((ROOT / "ground_truth" / SLUG / "v1.json").read_text(encoding="utf-8"))
    assert len(suite["cases"]) == 10
    results = _run_operating([c["inputs"] for c in suite["cases"]])
    for case, got in zip(suite["cases"], results):
        for key, want in case["expected_outputs"].items():
            assert abs(got[key] - want) <= case["tolerance"], (case["case_id"], key, got[key], want)
        joined = " ".join(got["notices"])
        assert "2026년 귀속 기준" in joined and "원천징수영수증과 다를 수 있습니다" in joined
        assert "2026년 귀속 기준: 총급여" in got["_formula"]


def test_health_premium_caps():
    """건강보험료 월 상·하한(근로자 10,080원 / 4,591,740원)이 연간 보험료에 반영된다."""
    low, high = _run_operating([
        {"total_salary": 3_000_000, "family_count": 1, "paid_tax": 0},
        {"total_salary": 2_000_000_000, "family_count": 1, "paid_tax": 0},
    ])
    assert low["estimated_refund"] == 0 and high["estimated_refund"] == -786_369_368
    assert low["_ins_ded"] == round(10_080 * 12 * 1.1314 + 3_000_000 * 0.009)
    assert high["_ins_ded"] == round(4_591_740 * 12 * 1.1314 + 2_000_000_000 * 0.009)


def test_pension_limits_change_in_july():
    """국민연금 기준소득월액 상한은 1~6월 637만원, 7~12월 659만원이다."""
    low, mid, high = _run_operating([{"total_salary": s, "family_count": 1, "paid_tax": 0}
                                     for s in (60_000_000, 78_000_000, 100_000_000)])
    assert low["_np_ded"] == round(60_000_000 * 0.0475)
    assert mid["_np_ded"] == round((6_370_000 + 6_500_000) * 6 * 0.0475)
    assert high["_np_ded"] == round((6_370_000 + 6_590_000) * 6 * 0.0475)


def test_standard_credit_is_used_only_when_it_lowers_the_tax():
    """소득세법 제59조의4제9항: 보험료 공제와 의료비 등 세액공제를 포기할 때만 13만원."""
    base = {"family_count": 1, "paid_tax": 0}
    std, item, other = _run_operating([{**base, "total_salary": 20_000_000}, {**base, "total_salary": 40_000_000},
                                       {**base, "total_salary": 20_000_000, "other_credit": 300_000}])
    assert std["_std_case"] == 1 and std["determined_tax"] == 121_100
    assert item["_std_case"] == 0 and other["_std_case"] == 0 and other["determined_tax"] == 0


def test_invalid_inputs_return_null():
    r = _run_operating([
        {"total_salary": 0, "family_count": 1, "paid_tax": 0},
        {"total_salary": -100, "family_count": 1, "paid_tax": 0},
        {"total_salary": 30_000_000, "family_count": 1, "paid_tax": -1},
    ])
    assert r == [None, None, None]


def test_family_count_rounding_and_detail():
    a, b, c = _run_operating([
        {"total_salary": 40_000_000, "family_count": 0, "paid_tax": 0},
        {"total_salary": 40_000_000, "family_count": 1, "paid_tax": 0},
        {"total_salary": 40_000_000, "family_count": 2.5, "paid_tax": 0},
    ])
    assert a is None                                   # AP-9.1: 인원을 1명으로 짐작하지 않는다
    assert b["estimated_refund"] == -1_560_456
    assert "(1명, 본인 포함)" in b["_detail"][2]["value"]
    # 2.5 → JS Math.round → 3명
    assert "(3명, 본인 포함)" in c["_detail"][2]["value"] and "4,500,000원" in c["_detail"][2]["value"]


def test_python_mirror_synced():
    from modules.income_tax_calculator import (
        compute_year_end_settlement,
        compute_insurance_deduction,
    )
    assert compute_year_end_settlement(0, 1, 0) is None
    assert compute_year_end_settlement(-100, 1, 0) is None
    assert compute_year_end_settlement(30_000_000, 1, -1) is None
    low = compute_insurance_deduction(3_000_000)
    assert abs(low["hi_monthly"] - 10_080) < 1e-9
    assert abs(low["ltc_monthly"] - 10_080 * 0.1314) < 1e-6
    high = compute_insurance_deduction(2_000_000_000)
    assert abs(high["hi_monthly"] - 4_591_740) < 1e-9
    assert abs(high["ltc_monthly"] - 4_591_740 * 0.1314) < 1e-6
    # 2.5 → 3명 (JS Math.round와 동일)
    assert compute_year_end_settlement(40_000_000, 2.5, 0)["personal_deduction"] == 4_500_000


def test_index_html_official_basis_and_examples():
    html = (SITE / SLUG / "index.html").read_text(encoding="utf-8")
    # 잘못된 옛 서술·오타 제거
    assert "实际" not in html and "本인" not in html
    assert "975만~1,500만" not in html
    assert "7,500만 원 이상이면 의무적으로" not in html
    # 공식 기준 반영
    assert "소득세법 제137조" in html and "소득세법 제59조의4제9항" in html and "소득세법 제50조" in html
    assert "2016년이나 그 전에 태어난 자녀" in html and "지방소득세까지 더한 금액" in html
    # 계산 예시 = 운영 JS 출력
    for inputs in ({"total_salary": 20_000_000, "family_count": 1, "paid_tax": 300_000},
                   {"total_salary": 40_000_000, "family_count": 3, "paid_tax": 1_200_000, "child_count": 1},
                   {"total_salary": 60_000_000, "family_count": 1, "paid_tax": 3_000_000, "pension_saving": 6_000_000}):
        r = _run_operating([inputs])[0]
        assert f"<strong>{abs(r['estimated_refund']):,}원</strong>" in html
    assert "약 70,000원 환급" not in html and "약 900,000원 환급" not in html


def test_registry_and_legal_master_updated():
    from modules.registry_loader import load_registry, load_registry_v3
    reg = load_registry(as_of="2026-12-19")[SLUG]
    v3 = load_registry_v3()[SLUG]
    assert reg["tax_year"] == 2026
    assert "income_tax_act_137" in v3["legal_refs"]
    assert reg["tax_credit_limits"]["credit_threshold"] == 1_300_000
    emph = " ".join(v3["writer_context"]["emphasize"])
    assert "제137조" in emph and "지방소득세" in emph and "제50조" in emph

    master = yaml.safe_load((ROOT / "docs" / "legal_basis.master.yaml").read_text(encoding="utf-8"))[SLUG]
    assert str(master["last_verified"]) == "2027-01-01"
    related = " ".join(master["related_articles"])
    for art in ("제47조", "제50조", "제51조의3", "제52조", "제55조", "제59조"):
        assert art in related, art
    assert "CQ-17-10" in master["writer_note"]

    legal = yaml.safe_load((ROOT / "docs" / "legal_master" / "tax.yaml").read_text(encoding="utf-8"))
    ent = legal["income_tax_act_137"]
    assert str(ent["last_verified"]) == "2027-01-01"
    assert ent["version"] == "1.2.0"
    assert str(ent["effective_from"]) == "2026-07-01"
    rel = " ".join(ent["related_articles"])
    for art in ("제47조", "제50조", "제51조의3", "제52조", "제55조", "제59조", "제59조의2", "제59조의3", "제59조의4", "제73조"):
        assert art in rel, art
    assert "CQ-17-10" in ent["writer_note"]
    # 콘텐츠 금지 조항 정책은 변경하지 않는다
    assert ent["forbidden_articles"] == ["소득세법 제55조", "소득세법 제63조"]
