# -*- coding: utf-8 -*-
"""CQ-17-03 / AP-9.1: 연차 잔여일 페이지와 Registry의 법령 안내 회귀 시험. 계산은 test_annual_leave_remaining_compute.py가 본다."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "data" / "workspace" / "_site" / "annual-leave-remaining"


def test_page_explains_the_rules():
    html = (PAGE / "index.html").read_text(encoding="utf-8")
    for text in ("2021다227100", "1개월을 개근하면 1일, 모두 11일까지", "출근율이 80% 이상일 때", "2년마다 1일씩 더해 25일까지"):
        assert text in html, text
    for wrong in ("근속 3년째부터", "1년 미만의 경우 법정 연차가 부여되지 않으나", "근속개월수"):
        assert wrong not in html, wrong


def test_registry_documents_new_rule():
    entry = yaml.safe_load((ROOT / "docs/registry/labor_af.yaml").read_text(encoding="utf-8"))["annual-leave-remaining"]
    emphasize = " ".join(entry["writer_context"]["emphasize"])
    assert "25일 상한" in emphasize and "다음 날에도 일하고 있어야" in emphasize
    checklist = {c["id"]: c for c in entry["review_checklist"]}
    assert "_leave_remaining_js" in checklist["formula_accuracy"]["display_value"]
