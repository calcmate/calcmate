# -*- coding: utf-8 -*-
"""AP-9.7: BMI와 육아휴직 급여 페이지에 확정한 설명이 들어 있고 옛 설명은 남아 있지 않다."""
import html
import json
import re

import pytest

from scripts import apply_ap97_copy as F

SITE = F.ROOT / "data" / "workspace" / "_site"


def _page(slug: str) -> str:
    return html.unescape((SITE / slug / "index.html").read_text(encoding="utf-8"))


def test_only_the_two_calculators_separate_from_2027():
    assert {s: len(r) for s, r in F.EDITS.items()} == {F.BMI: 1, F.PARENTAL: 4}


@pytest.mark.parametrize("slug,edit", [(s, r) for s, rows in F.EDITS.items() for r in rows],
                         ids=lambda v: v["id"] if isinstance(v, dict) else "")
def test_page_has_new_copy_and_not_old(slug, edit):
    page = _page(slug)
    if slug != F.PARENTAL:      # 육아휴직 본문은 AP-9.1에서 새로 썼다. 옛 설명이 남지 않았는지만 본다
        assert edit["after"] in page
    assert edit["before"] not in page


def test_parental_structured_faq_matches_visible_faq():
    raw = (SITE / F.PARENTAL / "index.html").read_text(encoding="utf-8")
    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)]
    faq = next(b for b in blocks if b.get("@type") == "FAQPage")
    visible = html.unescape(raw[raw.index("sm-faq-item"):])
    assert len(faq["mainEntity"]) == raw.count('class="sm-faq-item"')
    for q in faq["mainEntity"]:
        assert q["name"] in visible and q["acceptedAnswer"]["text"] in visible


def test_convert_stops_when_source_text_differs():
    with pytest.raises(ValueError):
        F.convert(F.BMI, "다른 내용", "[]")
