# -*- coding: utf-8 -*-
"""CQ-17-02 / AP-9.1: 연차수당 페이지와 Registry의 법령 안내 회귀 시험. 계산은 test_annual_leave_compute.py가 본다."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "data" / "workspace" / "_site" / "annual-leave-allowance"


def test_page_explains_the_rules():
    html = (PAGE / "index.html").read_text(encoding="utf-8")
    for text in ("취업규칙 등에서 정한 통상임금 또는 평균임금", "209시간", "근로기준법 제61조", "근로기준법 제49조", "26일까지 남을 수 있습니다"):
        assert text in html, text
    for wrong in ("제2조 제2항", "법정 상한(25일)", "2026 연차수당 계산기", "1년 이상 근무한 근로자 중 미사용 연차가 있는 경우"):
        assert wrong not in html, wrong


def test_page_does_not_cite_paragraphs_that_will_be_renumbered():
    """2027-06-10에 제60조의 지급 기준은 제5항에서 제6항으로, 소멸은 제7항에서 제8항으로 바뀐다."""
    for slug in ("annual-leave-allowance", "annual-leave-remaining"):
        for name in ("index.html", "script.js"):
            text = (PAGE.parent / slug / name).read_text(encoding="utf-8").replace(" ", "")
            for no in "5678":
                assert f"제60조제{no}항" not in text, (slug, name, no)


def test_registry_and_legal_master_updated():
    import yaml
    from modules.registry_loader import load_legal_master
    lm = load_legal_master()["labor_standards_act_60"]
    assert lm["version"] == "1.2.0"
    assert str(lm["last_verified"]) == "2026-12-22"
    note = lm["writer_note"]
    assert "통상임금 또는" in note and "평균임금" in note
    assert "제61조제2항" in note
    assert "2027. 6. 10." in note and "제6항" in note
    flow = " ".join(lm["calculation_flow"])
    assert "취업규칙 등에서 정하는 기준" in flow
    registry = yaml.safe_load(
        (ROOT / "docs" / "registry" / "labor.yaml").read_text(encoding="utf-8"))
    emphasize = " ".join(registry["annual-leave-allowance"]["writer_context"]["emphasize"])
    assert "평균임금" in emphasize and "제60조제5항" in emphasize
    assert "별도 촉진 절차(제61조제2항)" in emphasize
