# -*- coding: utf-8 -*-
"""AP-7.6: BMI 설명의 판정 기준이 계산기 코드와 같고, 별표 표기가 화면에 그대로 나오지 않는다."""
import html
import re
import sqlite3
from pathlib import Path

import pytest

from scripts import fix_bmi_severance_content as F

SITE = Path(__file__).resolve().parent.parent / "data" / "workspace" / "_site"


def _read(slug, name="index.html"):
    return (SITE / slug / name).read_text(encoding="utf-8")


def _engine_grades():
    """배포된 script.js의 판정 코드 → [(상한, 이름)], 마지막 상한은 None."""
    body = re.search(r'if \(bmi < 18\.5\) return "저체중";.*?\n  }', _read("bmi-calculator", "script.js"), re.S).group(0)
    grades = [(float(n), g) for n, g in re.findall(r'bmi < ([\d.]+)\) return "([^"]+)"', body)]
    return grades + [(None, re.search(r'\n\s*return "([^"]+)"', body).group(1))]


def test_bmi_article_and_faq_match_engine():
    page, low, want = _read("bmi-calculator"), None, []
    for high, name in _engine_grades():
        span = f"{high:g} 미만" if low is None else f"{low:g} 이상" + (f" {high:g} 미만" if high else "")
        want.append((span, name))
        low = high
    assert len(want) == 6
    section = page[page.index("<h2>판정 기준</h2>"):page.index("<h2>해석 방법</h2>")]
    assert re.findall(r"<li>(.+?): (.+?)</li>", section) == want
    faq = html.unescape(re.search(r'BMI의 판정 기준은 무엇인가요\?<.*?class="sm-faq-a">(.*?)</div>', page, re.S).group(1))
    assert re.findall(r"([\d.]+ (?:이상|미만)(?: [\d.]+ 미만)?)은 (저체중|정상체중|비만전단계|\d단계 비만)", faq) == want
    assert "BMI가 26인 경우 <strong>1단계 비만</strong>" in section and "BMI가 26이라면 '1단계 비만'" in faq


@pytest.mark.parametrize("page", sorted(SITE.glob("*/index.html")), ids=lambda p: p.parent.name)
def test_no_raw_markdown_on_page(page):
    text = re.sub(r"(?s)<(script|style).*?</\1>", "", page.read_text(encoding="utf-8"))
    assert not re.search(r"\*\*[^*<\n]+\*\*", text)


def test_severance_notes_are_a_list():
    page = _read("severance-pay")
    notes = page[page.index("<h2>자주 하는 실수</h2>"):]         # AP-9.1에서 본문을 새로 썼다
    notes = notes[:notes.index("</ul>")]
    assert notes.count("<li>") == len(re.findall(r"<li><strong>[^<]+</strong> ", notes)) == 5


def _db(path, article, faq):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE calculators (slug TEXT, article_content TEXT, faq TEXT, updated_at TEXT)")
    con.execute("INSERT INTO calculators VALUES ('severance-pay', ?, ?, 'old')", (article, faq))
    con.commit()
    con.close()
    return path


def _row(path):
    con = sqlite3.connect(path)
    try:
        return con.execute("SELECT article_content, faq, updated_at FROM calculators").fetchone()
    finally:
        con.close()


def test_script_previews_applies_once_and_refuses_unknown_content(tmp_path, monkeypatch):
    article = "<h2>주의사항</h2>\n" + "\n".join(f"{i}. **제목{i}**: 내용{i}" for i in range(1, 6)) + "\n"
    new = F.convert("severance-pay", article, "[]")
    reviewed = {"severance-pay": ((F._h(article), F._h("[]")), tuple(map(F._h, new)))}
    monkeypatch.setattr(F, "REVIEWED", reviewed)
    db = _db(tmp_path / "t.db", article, "[]")
    assert F.run(db, False) == 0 and _row(db) == (article, "[]", "old")
    assert F.run(db, True) == 0 and _row(db)[:2] == new and "**" not in new[0]
    backups = list((tmp_path / "backups").glob("*.db"))
    assert len(backups) == 1 and _row(backups[0]) == (article, "[]", "old")
    done = _row(db)
    assert F.run(db, True) == 0 and _row(db) == done
    other = _db(tmp_path / "other.db", article + "다른 내용", "[]")
    assert F.run(other, True) == 1 and _row(other)[2] == "old"
