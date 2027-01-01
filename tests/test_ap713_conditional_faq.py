# -*- coding: utf-8 -*-
"""AP-7.13: 계산 결과에 따라 나오는 FAQ의 금액과 금지 문구, 군인 전역일의 '오늘' 날짜."""
import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from modules import app_generator as AG
from modules import law_ssot
from modules.registry_loader import load_registry

SITE = Path(__file__).resolve().parent.parent / "data" / "workspace" / "_site"
PARENTAL, YEAREND = "육아휴직_급여_계산기", "연말정산_환급액_계산기"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def answers(slug):
    js = AG._dynamic_faq_js({"slug": slug})
    return " ".join(i["q"] + " " + i["a"] for i in json.loads(js[js.index("["):js.rindex("]") + 1])) if js else ""


def test_no_page_carries_forbidden_text():
    """공개 중인 스크립트의 조건부 FAQ에 금지 문구가 없다."""
    checked = 0
    for f in SITE.glob("*/script.js"):
        m = re.search(r"window\.SM_DYNAMIC_FAQ = (.*?);\r?\n", f.read_bytes().decode("utf-8"))
        if m:
            checked += 1
            bad = [x["value"] for x in law_ssot.get_forbidden_in_content(f.parent.name) if x["value"] in m.group(1)]
            assert not bad, (f.parent.name, bad)
    # 새 화면(표시 정의가 있는 계산기)에는 조건부 FAQ가 없다
    new = {p.stem for p in (SITE.parents[2] / "docs" / "page_display").glob("*.yaml")}
    assert checked == 7 - len(new & {"annual-leave-allowance", "four-insurances", "unemployment-benefit", "severance-pay", "weekly-holiday-allowance", YEAREND})


def test_forbidden_text_stops_the_build(monkeypatch):
    monkeypatch.setattr(law_ssot, "get_forbidden_in_content", lambda slug: [{"value": "월 상한은 1~3개월"}])
    with pytest.raises(ValueError, match="금지 문구"):
        AG._dynamic_faq_js({"slug": PARENTAL})


def test_parental_amounts():
    text = answers(PARENTAL)
    assert "1~3개월 250만원, 4~6개월 200만원, 7개월부터 160만원" in text
    assert "250만~450만원" in text and "제95조의3" in text


def test_parental_amounts_follow_the_basis_data(monkeypatch):
    reg = copy.deepcopy(load_registry())
    basis = reg[PARENTAL]["parental_leave_benefit"]
    basis["general"]["tiers"][0]["ceiling"] = 2700000
    basis["special_6plus6"]["monthly_ceilings"][-1] = 4800000
    monkeypatch.setattr(AG, "_registry", lambda: reg)
    text = answers(PARENTAL)
    assert "1~3개월 270만원" in text and "250만~480만원" in text


def test_missing_parental_data_is_an_error(monkeypatch):
    monkeypatch.setattr(AG, "_registry", lambda: {})
    with pytest.raises(ValueError, match="육아휴직"):
        AG._dynamic_faq_js({"slug": PARENTAL})


def test_yearend_limits_match_the_engine():
    text = answers(YEAREND)
    js = (SITE / YEAREND / "script.js").read_text(encoding="utf-8")
    for name in ("NP_MIN", "NP_MAX", "HI_MIN", "HI_MAX"):
        value = int(re.search(rf"\b{name} = (\d+);", js).group(1))
        assert f"{value:,}원" in text, name
    assert "건강보험·고용보험은 실제 월급 기준" not in text


@needs_node
@pytest.mark.parametrize("utc, today, remaining", [
    ("2026-12-22T14:59:00Z", "2026-12-22", "D-10"),   # 한국 23:59
    ("2026-12-22T15:01:00Z", "2026-12-23", "D-9"),    # 한국 0:01
    ("2026-12-22T23:59:00Z", "2026-12-23", "D-9"),    # 한국 8:59
    ("2026-12-23T00:01:00Z", "2026-12-23", "D-9"),    # 한국 9:01
    ("2026-12-31T16:00:00Z", "2027-01-01", "D-Day (오늘 전역)"),
])
def test_military_today_is_the_korean_date(utc, today, remaining):
    """전역일 2027-01-01(육군, 2025-07-02 입영)의 남은 날짜를 공개 스크립트의 화면 함수로 확인한다."""
    js = (SITE / "military-discharge-date" / "script.js").read_text(encoding="utf-8")
    run = ("const els={enlistment_date:{value:'2025-07-02'},branch:{value:'army'}};"
           "global.window=global;global.document={getElementById:i=>els[i]||(els[i]={style:{}})};"
           f"const R=Date,F=R.parse('{utc}');global.Date=class extends R{{constructor(...a){{a.length?super(...a):super(F)}}static now(){{return F}}}};"
           "const src=require('fs').readFileSync(0,'utf8');(0,eval)(src);let ref;"
           "const c=window.computeResult;window.computeResult=i=>{ref=i.reference_date;return c(i)};"
           "calculate();process.stdout.write(JSON.stringify([ref,els.remaining_days.textContent,els.discharge_date.textContent]))")
    r = subprocess.run(["node", "-e", run], input=js, capture_output=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr[-400:]
    assert json.loads(r.stdout) == [today, remaining, "2027년 1월 1일"]
