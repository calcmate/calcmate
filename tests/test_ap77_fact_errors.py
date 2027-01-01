# -*- coding: utf-8 -*-
"""AP-7.7: 사실 점검 A 등급 오류가 배포 페이지에 남지 않고, 본문 예시가 운영 JS 결과와 같다."""
import html
import re
import sqlite3
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import deployed_in, use_build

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
        if slug == "unemployment-benefit" and "하루 근무시간" in page:
            continue    # AP-8.2에서 문장을 다시 썼다. 고친 사실은 아래 test_rewritten_page_keeps_corrected_facts가 확인한다
        if slug == "weekly-holiday-allowance" and "유급으로 쉬는 시간" in page:
            continue    # AP-9.1에서 본문을 다시 썼다
        if slug == "annual-leave-allowance" and "26일까지 남을 수 있습니다" in page:
            continue    # AP-9.1에서 다시 썼다. 209시간·촉진·시효 안내는 test_annual_leave_allowance_cq17이 확인한다
        if slug == F.LEAVE and "몇 달까지 더 받나요" in page or slug == "자동차_취등록세_계산기" and "어떤 감면을 받을 수 있나요" in page:
            continue    # AP-9.1에서 다시 썼다. 고친 사실은 아래 test_rewritten_batch4_pages_keep_corrected_facts가 확인한다
        if slug == "freelancer-tax-3p3" and "어떤 돈에 적용하나요" in page:
            continue    # AP-9.1에서 다시 썼다. 고친 사실은 아래 test_rewritten_freelancer_page_keeps_corrected_facts가 확인한다
        if "68,100원 × 240일" in new and not deployed_in(2026):
            continue    # 2027년에는 AP-7.2 교체안의 예시(68,480원)로 바뀐다
        if not deployed_in(2026):    # FAQ가 본문에서 FAQ 칸으로 옮겨져 <dd> 태그가 없다(AP-7.5)
            new = new.removeprefix("<dd>").removesuffix("</dd>")
        assert new in page, new[:50]


def test_rewritten_weekly_holiday_page_keeps_corrected_facts():
    page = _page("weekly-holiday-allowance")
    if "유급으로 쉬는 시간" not in page:
        pytest.skip("AP-9.1 이전 본문")
    for need in ("4주를 평균한 1주 소정근로시간이 15시간 이상", "근로기준법 제18조제3항", "제55조·제110조",
                 "3년이 지나면 시효로 사라집니다(근로기준법 제49조)"):
        assert need in page, need


def test_rewritten_batch4_pages_keep_corrected_facts():
    page = _page(F.LEAVE)
    for need in ("자녀가 생후 18개월이 되기 전에 부모가 모두 휴직하면 첫 6개월의 상한이 올라갑니다", "같은 때에 쉬지 않아도 됩니다"):
        assert need in page, need
    page = _page("자동차_취등록세_계산기")
    for need in ("이륜차(125cc 이하 또는 12kW 이하)", "배기량이 125cc를 넘고 출력도 12kW를 넘으면 화물차와 같은 세율입니다"):
        assert need in page, need


def test_rewritten_freelancer_page_keeps_corrected_facts():
    page = _page("freelancer-tax-3p3")
    for need in ("프리랜서의 사업소득에는 맞지 않습니다. 12만 5천 원은 필요경비 60%를 인정하는 기타소득의 기준입니다",
                 "기타소득금액이 건별 5만 원 이하이면 과세하지 않습니다(소득세법 제84조)",
                 "세금이 1,000원이 안 되어도 뗍니다(소득세법 제86조제1호)"):
        assert need in page, need


def test_rewritten_page_keeps_corrected_facts():
    """AP-7.7에서 바로잡은 이전 직장 합산·부정수급 내용이 새로 쓴 본문에도 있다."""
    page = _page("unemployment-benefit")
    if "하루 근무시간" not in page:
        pytest.skip("AP-8.2 이전 본문")
    for need in ("18개월 안에서 세며, 그 안이면 이전 직장에서 임금을 받은 날도 더합니다",
                 "이미 실업급여를 받았다면 그 이전 기간은 빠집니다(제40조·제41조)",
                 "3년 안에 다시 가입했다면 더하고, 실업급여를 받은 이전 직장의 기간은 뺍니다(제50조제4항)",
                 "2배 이하의 금액을 더 낼 수 있습니다. 사업주와 짜고 받았다면 5배 이하입니다(제62조)"):
        assert need in page, need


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
def test_examples_match_operating_js(monkeypatch, tmp_path):
    from modules.js_node_runner import run_calculator
    use_build(monkeypatch, tmp_path, "2026-12-22")

    def run(slug, inputs):
        results, meta = run_calculator(slug, [inputs])
        assert meta["ok"], meta
        return results[0]

    benefit = run("unemployment-benefit", {"avg_daily_wage": 150_000, "age": 52, "employment_months": 84})
    assert (benefit["benefit_days"], benefit["total_benefit"]) == (240, 16_344_000)
    # AP-9.1: 1일 금액을 먼저 반올림하지 않는다. 예시 세 개는 예시 파일(docs/content_examples)이 확인한다
    out = run("annual-leave-allowance", {"monthly_ordinary": 3_000_000, "unused_days": 12})
    assert (out["daily_ordinary"], out["annual_leave_allowance"]) == (114_832.54, 1_377_990)
    assert "× 12일 = <strong>1,377,990원" in _page("annual-leave-allowance")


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
