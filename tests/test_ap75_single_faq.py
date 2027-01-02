# -*- coding: utf-8 -*-
"""AP-7.5: FAQ는 하단 "자주 묻는 질문" 한 곳에만 둔다. 배포된 _site와 DB 변환 스크립트를 확인한다."""
import html
import json
import re
import sqlite3
from pathlib import Path

import pytest

from scripts import merge_duplicate_faq as M

SITE = Path(__file__).resolve().parent.parent / "data" / "workspace" / "_site"
ARTICLE_FAQ = re.compile(r"<h2[^>]*>\s*FAQ\s*</h2>")
# 내용을 다시 쓸 때 합친다(AP-8.2·AP-9.1). 고친 페이지는 이 목록에서 지운다 — 늘리지 않는다.
PENDING = set()


def _page(slug):
    return (SITE / slug / "index.html").read_text(encoding="utf-8")


def test_only_pending_pages_have_article_faq():
    found = {p.parent.name for p in SITE.glob("*/index.html")
             if ARTICLE_FAQ.search(p.read_text(encoding="utf-8"))}
    assert found == PENDING


@pytest.mark.parametrize("slug,count", [("bmi-calculator", 4), ("military-discharge-date", 5), ("freelancer-tax-3p3", 4),
                                        ("연말정산_환급액_계산기", 4),
                                        ("severance-pay", 5), ("annual-leave-allowance", 5),
                                        ("annual-leave-remaining", 5), ("육아휴직_급여_계산기", 5), ("자동차_취등록세_계산기", 5),
                                        ("real-estate-brokerage-fee", 5), ("jeonse-vs-monthly", 4),
                                        ("loan-repayment-calculator", 4)])
def test_visible_faq_matches_structured_data(slug, count):
    page = _page(slug)
    assert page.count("자주 묻는 질문</h2>") == 1
    visible = [html.unescape(q).strip() for q in
               re.findall(r'<button class="sm-faq-q"[^>]*>(.*?)<span', page, re.S)]
    structured = re.findall(r'"@type": "Question",\s*"name": ("(?:[^"\\]|\\.)*")', page)
    assert len(visible) == count and visible == [json.loads(s) for s in structured]


def test_severance_interim_settlement_follows_decree():
    page = _page("severance-pay")
    assert "세대주" not in page and "퇴직금 중간정산은 어떻게 가능한가요?" in page


def _db(tmp_path, article, faq):
    db = tmp_path / "t.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE calculators (slug TEXT, article_content TEXT, faq TEXT, updated_at TEXT)")
    con.execute("INSERT INTO calculators VALUES ('x', ?, ?, 'old')", (article, faq))
    con.commit()
    con.close()
    return db


def _row(db):
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT article_content, faq, updated_at FROM calculators").fetchone()
    finally:
        con.close()


def test_script_previews_backs_up_applies_once_and_refuses_unknown_content(tmp_path, monkeypatch):
    article = "<p>본문</p>\n\n<h2>FAQ</h2>\n<dl>\n<dt>질문?</dt>\n<dd>답</dd>\n</dl>\n"
    faq = json.dumps([{"question": "질문?", "answer": "답"}], ensure_ascii=False)
    db = _db(tmp_path, article, faq)
    monkeypatch.setattr(M, "REVIEWED", {"x": (M._h(article), M._h(faq))})
    assert M.run(db, False) == 0 and _row(db) == (article, faq, "old")
    assert M.run(db, True) == 0 and _row(db)[:2] == ("<p>본문</p>\n", faq)
    backups = list((tmp_path / "backups").glob("*.db"))
    assert len(backups) == 1 and _row(backups[0]) == (article, faq, "old")
    done = _row(db)
    assert M.run(db, True) == 0 and _row(db) == done
    monkeypatch.setattr(M, "REVIEWED", {"x": ("0" * 12, "0" * 12)})
    con = sqlite3.connect(db)
    con.execute("UPDATE calculators SET article_content=?", (article,))
    con.commit()
    con.close()
    before = _row(db)
    assert M.run(db, True) == 1 and _row(db) == before


def test_script_refuses_to_drop_question_missing_below():
    article = "<p>본문</p><h2>FAQ</h2><dl><dt>사라질 질문?</dt><dd>답</dd></dl>"
    with pytest.raises(ValueError, match="사라질 질문"):
        M.convert("x", article, "[]")
