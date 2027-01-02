# -*- coding: utf-8 -*-
"""자동 내부 링크는 본문 글자를 바꾸지 않는다. 낱말을 계산기 이름으로 바꿔 문장의 뜻이 달라진 적이 있다."""
import re
from pathlib import Path

import pytest

from modules import app_generator as AG

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r'<a href="([^"]*)" class="sm-internal-link">([^<]*)</a>')


def words(html):
    return re.sub(r"<[^>]+>", "", html)


@pytest.mark.parametrize("slug", ["severance-pay", "annual-leave-allowance", "freelancer-tax-3p3", "weekly-holiday-allowance", "새_계산기"])
def test_text_is_unchanged(slug):
    src = ("<p>육아휴직, 출산휴가로 쉰 기간</p><p>연차수당을 퇴직금 계산에 넣습니다. 근로자라면 4대보험과 연말정산을 봅니다.</p>"
           "<td>기본급과 주휴수당</td><p>실업급여 계산기를 쓰세요</p>")
    out = AG._auto_internal_links(src, slug, "https://calcmate.kr")
    assert words(out) == words(src)
    assert len(LINK.findall(out)) >= 5


def test_links_first_word_once_and_not_itself():
    out = AG._auto_internal_links('<p>퇴직금과 연차수당</p><p>퇴직금</p><p><a href="/x">주휴수당</a></p>', "annual-leave-allowance", "")
    assert LINK.findall(out) == [("../severance-pay/", "퇴직금")]
    assert AG._auto_internal_links("<p>주휴수당 계산기를 쓰세요</p>", "severance-pay", "https://calcmate.kr") == (
        '<p><a href="https://calcmate.kr/weekly-holiday-allowance/" class="sm-internal-link">주휴수당 계산기</a>를 쓰세요</p>')


def test_every_keyword_points_to_a_real_calculator():
    site = ROOT / "data/workspace/_site"
    assert all((site / slug / "index.html").is_file() for _, slug in AG._KW_SLUG)


def test_published_links_use_plain_words():
    """배포 파일의 링크 글자는 낱말 그대로이거나 "낱말 계산기"다."""
    allowed = {w for kw, _ in AG._KW_SLUG for w in (kw, kw + " 계산기")}
    found = [(p.parent.name, t) for p in (ROOT / "data/workspace/_site").glob("*/index.html")
             for _, t in LINK.findall(p.read_text(encoding="utf-8"))]
    assert found and [f for f in found if f[1] not in allowed] == []
