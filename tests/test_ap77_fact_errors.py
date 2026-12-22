# -*- coding: utf-8 -*-
"""AP-7.7: 사실 점검 A 등급 오류가 배포 페이지에 남지 않고, 본문 예시가 운영 JS 결과와 같다."""
import html
import re
import sqlite3
import subprocess
from pathlib import Path

import pytest

from scripts import fix_fact_errors_content as F

SITE = Path(__file__).resolve().parent.parent / "data" / "workspace" / "_site"
NODE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0


def _page(slug):
    return html.unescape((SITE / slug / "index.html").read_text(encoding="utf-8"))


@pytest.mark.parametrize("slug", list(F.EDITS))
def test_page_has_new_text_and_no_old_text(slug):
    page = _page(slug)
    for old, new in F.EDITS[slug][0] + F.EDITS[slug][1]:
        if old not in new:
            assert old not in page, old[:50]
        assert new in page, new[:50]


@pytest.mark.parametrize("slug,wrong", [
    ("unemployment-benefit", "210일|14,301,000|최대 5배|3년 이내 기간까지"),
    ("freelancer-tax-3p3", "125만"),
    (F.LEAVE, "순서대로|두 번째 사용 부모|부모 합산"),
    ("annual-leave-allowance", "136,364|190,476|월 소정근로일수|촉진 대상에서 제외"),
    ("weekly-holiday-allowance", "20% 이상 낮"),
    ("military-discharge-date", "1일을 뺍니다"),
])
def test_wrong_statement_is_gone(slug, wrong):
    assert not re.search(wrong, _page(slug))
    assert not re.search(wrong, (SITE / slug / "script.js").read_text(encoding="utf-8"))


@pytest.mark.skipif(not NODE, reason="Node.js not installed")
def test_examples_match_operating_js(monkeypatch):
    from modules.js_node_runner import run_calculator
    from modules.registry_loader import invalidate
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-22")
    invalidate()

    def run(slug, inputs):
        results, meta = run_calculator(slug, [inputs])
        assert meta["ok"], meta
        return results[0]

    benefit = run("unemployment-benefit", {"avg_daily_wage": 150_000, "age": 52, "employment_months": 84})
    assert (benefit["benefit_days"], benefit["total_benefit"]) == (240, 16_344_000)
    for wage, days, daily, total in ((3_000_000, 12, "114,833", "1,377,996"), (4_000_000, 25, "153,110", "3,827,750")):
        assert f"{int(wage / 209 * 8 + 0.5):,}" == daily
        out = run("annual-leave-allowance", {"daily_wage": int(daily.replace(",", "")), "unused_days": days})
        assert f"{out['annual_leave_allowance']:,}" == total
        assert f"{daily}원 × {days}일 = <strong>{total}원" in _page("annual-leave-allowance")


def test_discharge_page_text_comes_from_generator():
    from modules.app_factory import build_military_discharge_html
    assert F.DISCHARGE[1] in build_military_discharge_html()
    assert F.DISCHARGE[1] in _page("military-discharge-date")


def test_discharge_template_fix_previews_then_applies_once(tmp_path):
    db = tmp_path / "t.db"

    def read():
        con = sqlite3.connect(db)
        try:
            return [r[0] for r in con.execute("SELECT html_template FROM app_templates ORDER BY rowid")]
        finally:
            con.close()

    con = sqlite3.connect(db)
    con.execute("CREATE TABLE app_templates (html_template TEXT)")
    con.executemany("INSERT INTO app_templates VALUES (?)", [("앞 " + F.DISCHARGE[0],), ("다른 틀",)])
    con.commit()
    con.close()
    before = read()
    assert F.fix_template(db, False) == 0 and read() == before
    assert F.fix_template(db, True) == 0 and read() == ["앞 " + F.DISCHARGE[1], "다른 틀"]
    assert F.fix_template(db, True) == 0 and len(list((tmp_path / "backups").glob("*.db"))) == 1
