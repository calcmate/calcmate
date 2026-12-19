# -*- coding: utf-8 -*-
"""CQ-17-09 severance-pay 생성기·GT·문서 정합 테스트."""
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site" / "severance-pay"
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")
    from modules.registry_loader import invalidate
    invalidate()
    yield
    invalidate()


def test_operating_js_matches_generated():
    from modules.registry_loader import load_registry
    from modules.app_generator import generate_js
    generated = generate_js(load_registry()["severance-pay"], {})
    operating = (SITE / "script.js").read_text(encoding="utf-8")
    assert generated == operating


def test_operating_js_matches_all_gt_cases():
    from modules import review_center as RC
    suite = json.loads((ROOT / "ground_truth" / "severance-pay" / "v1.json").read_text(encoding="utf-8"))
    js = (SITE / "script.js").read_text(encoding="utf-8")
    for case in suite["cases"]:
        status, out = RC._node_compute(js, case["inputs"])
        assert status == "ok", (case["case_id"], out)
        want = case["expected_outputs"]["severance_pay"]
        got = out["severance_pay"]
        tol = case["tolerance"]
        assert abs(got - want) <= tol, (case["case_id"], got, want)
        if want == 0:
            assert any("1년 미만" in n for n in out["notices"]), case["case_id"]
        else:
            assert not any("1년 미만" in n for n in out["notices"]), case["case_id"]
            assert len(out["notices"]) == 3


def test_index_html_official_citations_and_conditions():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "근로기준법 제36조" not in html
    assert "산업재해보상보험법" not in html  # 다른 계산기 오인용 혼입 방지
    assert "근로자퇴직급여 보장법 제9조제1항" in html
    assert "근로자퇴직급여보장법 제4조·제8조" in html
    assert "근로자퇴직급여 보장법 제4조·제8조" in html
    assert "4주간을 평균하여 1주간의 소정근로시간이 15시간 이상" in html
    assert "근로기준법 제2조" in html and "통상임금" in html
    assert "근로기준법 제37조" in html and "연 20%" in html
    assert "1일 평균임금 × 30일 × (재직일수 ÷ 365)" in html
    assert "IRP" in html
    assert "30일분 평균임금" in html
    assert "2월 29일" in html
    assert "취업규칙" in html


def test_registry_and_legal_master_updated():
    from modules.registry_loader import load_registry
    calc = load_registry(as_of="2026-12-19")["severance-pay"]
    related = " ".join(calc.get("related_articles") or [])
    assert "제4조" in related and "제9조" in related
    assert "근로기준법 제2조" in related
    assert "근로기준법 제37조" in related
    assert "민법 제160조" in related
    assert str(calc.get("last_verified")) == "2026-12-19"
    note = calc.get("writer_note") or ""
    assert "15시간" in note and "제9조" in note and "연 20%" in note
    master = (ROOT / "docs" / "legal_master" / "labor.yaml").read_text(encoding="utf-8")
    assert "worker_retirement_benefit_act_8:" in master
    assert "last_verified: 2026-12-19" in master
    assert "30일분" in master and "제9조" in master and "15시간" in master
    assert "avg_monthly_wage × (총근속일수 ÷ 365)" in master
    reg = (ROOT / "docs" / "registry" / "labor.yaml").read_text(encoding="utf-8")
    assert "지급기한 14일 이내" in reg and "지연이자 연 20%" in reg
    assert "4주 평균 1주 15시간 미만 제외" in reg
