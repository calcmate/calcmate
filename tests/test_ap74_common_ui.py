# -*- coding: utf-8 -*-
"""AP-7.4 공통 화면 결함(C-1~C-9) 회귀 테스트. 배포된 _site의 HTML·JS를 jsdom으로 직접 실행한다."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
JSDOM = ROOT / "frontend" / "node_modules" / "jsdom"
CTA = ROOT / "docs" / "cta_rules.yaml"
DISPLAY = ROOT / "docs" / "page_display"      # 표시 정의가 있으면 새 화면 구조(AP-8.7)

# slug -> 정상 입력
VALID = {
    "annual-leave-allowance": {"monthly_ordinary": "3000000", "unused_days": "5"},
    "annual-leave-remaining": {"start_date": "2024-01-01", "as_of": "2027-01-01", "used_days": "3"},
    "bmi-calculator": {"height_cm": "170", "weight_kg": "65"},
    "four-insurances": {"monthly_salary": "3000000"},
    "freelancer-tax-3p3": {"gross_income": "3000000"},
    "jeonse-vs-monthly": {"jeonse_deposit": "300000000", "wolse_deposit": "50000000",
                          "wolse_amount": "900000", "own_money": "100000000", "loan_rate": "4", "savings_rate": "2.5"},
    "loan-repayment-calculator": {"principal": "200000000", "annual_rate": "4", "term_years": "30"},
    "military-discharge-date": {"enlistment_date": "2026-07-06", "branch": "1", "reference_date": "2027-01-02", "extra_days": "15"},
    "real-estate-brokerage-fee": {"deal_type": "1", "deal_amount": "500000000", "monthly_rent": ""},
    "severance-pay": {"wages_3m": "9000000", "start_date": "2023-01-01", "end_date": "2026-01-01"},
    "unemployment-benefit": {"avg_daily_wage": "150000", "age": "35", "employment_months": "24"},
    "weekly-holiday-allowance": {"weekly_hours": "40", "hourly_wage": "12000"},
    "연말정산_환급액_계산기": {"total_salary": "40000000", "family_count": "1", "paid_tax": "1000000"},
    "육아휴직_급여_계산기": {"monthly_wage": "3000000", "leave_months": "6"},
    "자동차_취등록세_계산기": {"car_price": "30000000"},
}
# (slug, 바꿀 입력, 표시돼야 하는 칸, 문구 일부)
BAD = [
    ("four-insurances", {"monthly_salary": ""}, ["monthly_salary"], "입력해 주세요"),
    ("four-insurances", {"monthly_salary": "0"}, ["monthly_salary"], "0보다 큰"),
    ("four-insurances", {"monthly_salary": "-3000000"}, ["monthly_salary"], "0보다 작은"),
    ("jeonse-vs-monthly", {"jeonse_deposit": "-1"}, ["jeonse_deposit"], "0보다 작은"),
    ("jeonse-vs-monthly", {"savings_rate": ""}, ["savings_rate"], "입력해 주세요"),
    ("jeonse-vs-monthly", {"loan_rate": ""}, ["loan_rate"], "입력해 주세요"),     # 내 돈이 모자라면 대출금리가 필요하다
    ("real-estate-brokerage-fee", {"deal_amount": ""}, ["deal_amount"], "입력해 주세요"),
    # AP-9.1: 월세만 넣고 보증금을 비우면 0원으로 짐작하지 않는다
    ("real-estate-brokerage-fee", {"deal_type": "3", "monthly_rent": "900000", "deal_amount": ""}, ["deal_amount"], "입력해 주세요"),
    ("real-estate-brokerage-fee", {"deal_type": "3", "monthly_rent": ""}, ["monthly_rent"], "입력해 주세요"),
    ("loan-repayment-calculator", {"annual_rate": ""}, ["annual_rate"], "입력해 주세요"),
    ("bmi-calculator", {"height_cm": "17"}, ["height_cm"], "예) 170"),
    ("bmi-calculator", {"height_cm": "", "weight_kg": ""}, ["height_cm", "weight_kg"], "입력해 주세요"),
    ("loan-repayment-calculator", {"principal": ""}, ["principal"], "입력해 주세요"),
    ("severance-pay", {"start_date": ""}, ["start_date"], "날짜를 입력"),
    ("severance-pay", {"start_date": "2025-05-01", "end_date": "2025-01-01"}, ["end_date"], "뒤의 날짜"),
    ("severance-pay", {"start_date": "2018-05-01", "end_date": "2018-01-01"}, ["end_date"], "뒤의 날짜"),
    # AP-9.1: 날짜가 맞으면 다른 칸이 비어도 날짜에는 오류를 표시하지 않는다
    ("severance-pay", {"start_date": "2024-06-01", "end_date": "2027-01-01", "wages_3m": ""}, ["wages_3m"], "입력해 주세요"),
    ("severance-pay", {"start_date": "2010-01-01", "end_date": "2015-01-01", "wages_3m": ""}, ["wages_3m"], "입력해 주세요"),
    ("severance-pay", {"start_date": "2026-03-01", "end_date": ""}, ["end_date"], "날짜를 입력"),
    ("severance-pay", {"start_date": "", "end_date": "2012-03-01"}, ["start_date"], "날짜를 입력"),
    ("unemployment-benefit", {"age": ""}, ["age"], "입력해 주세요"),
    ("annual-leave-remaining", {"start_date": ""}, ["start_date"], "날짜를 입력"),
    ("annual-leave-remaining", {"start_date": "2026-05-01", "as_of": "2026-04-30"}, ["as_of"], "뒤의 날짜"),
    ("annual-leave-remaining", {"used_days": "-1"}, ["used_days"], "0보다 작은"),
    ("annual-leave-allowance", {"unused_days": ""}, ["unused_days"], "입력해 주세요"),
    ("annual-leave-allowance", {"monthly_ordinary": ""}, ["monthly_ordinary"], "입력해 주세요"),
    ("weekly-holiday-allowance", {"hourly_wage": "0"}, ["hourly_wage"], "0보다 큰"),
    ("연말정산_환급액_계산기", {"total_salary": ""}, ["total_salary"], "입력해 주세요"),
    ("연말정산_환급액_계산기", {"family_count": ""}, ["family_count"], "입력해 주세요"),   # 1명으로 짐작하지 않는다
    ("육아휴직_급여_계산기", {"leave_months": ""}, ["leave_months"], "입력해 주세요"),
    ("자동차_취등록세_계산기", {"car_price": "0"}, ["car_price"], "0보다 큰"),
]

_RUNNER = r"""
const fs = require("fs");
const p = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const { JSDOM } = require(p.jsdom);
const out = p.cases.map(c => {
  const dom = new JSDOM(c.html, { runScripts: "dangerously", pretendToBeVisual: true,
                                  url: "https://example.invalid/x/" });
  const w = dom.window, d = w.document; w.gtag = function () {}; w.console.error = function () {};
  w.requestAnimationFrame = function () { return 0; };
  const scrolls = []; w.scrollTo = o => scrolls.push(o);
  d.getElementById("result-card").getBoundingClientRect = () => ({ top: 900, bottom: 1300 });
  w.eval(c.script);
  const shown = id => d.getElementById(id).classList.contains("show");
  const snap = () => ({
    label: d.querySelector(".sm-result-label, #pg-label").textContent.trim(),
    value: (d.getElementById("out_" + w.SM_CONFIG.primaryOutput) || d.getElementById("pg-main")).textContent,
    formula: (d.getElementById("result-formula") || d.getElementById("pg-steps-list")).textContent,
    card: shown("result-card"), actions: shown("result-actions"),
    notices: d.getElementById("notices-container") ? shown("notices-container") : !d.getElementById("result-after").hidden,
    steps: d.getElementById("steps-card") ? d.getElementById("steps-card").style.display
      : d.getElementById("compare-card") && !d.getElementById("compare-card").hidden ? "" : "none",
    faq: (d.getElementById("sm-dynamic-faq") || {}).innerHTML || "",
    error: (d.getElementById("calc-error") || {}).textContent || "",
    fields: Array.from(d.querySelectorAll('[id^="err_"]')).map(e => [e.id.slice(4), e.textContent]),
    links: Array.from(d.querySelectorAll("#sm-result-cta a")).map(a => a.getAttribute("href")),
    scrolls: scrolls.length,
  });
  const res = c.steps.map(vals => {
    for (const k of Object.keys(vals)) {
      const el = d.getElementById("in_" + k); el.value = vals[k];
      el.dispatchEvent(new w.Event("input"));
    }
    w.calculate();
    return snap();
  });
  w.close();
  return res;
});
process.stdout.write(JSON.stringify(out));
"""


def _run(tmp_path, cases):
    """cases: [(slug, [입력 단계, ...])]"""
    if not shutil.which("node") or not JSDOM.is_dir():
        pytest.fail("BLOCKED: node 또는 frontend/node_modules/jsdom 없음 — 화면 검증 불가")
    js, data = tmp_path / "run.js", tmp_path / "data.json"
    js.write_text(_RUNNER, encoding="utf-8")
    data.write_text(json.dumps({"jsdom": str(JSDOM), "cases": [{
        "html": re.sub(r'<script[^>]*src="[^"]*"[^>]*></script>', "",
                       (SITE / s / "index.html").read_text(encoding="utf-8")),
        "script": (SITE / s / "script.js").read_text(encoding="utf-8"), "steps": steps}
        for s, steps in cases]}), encoding="utf-8")
    r = subprocess.run(["node", str(js), str(data)], capture_output=True, text=True, encoding="utf-8", timeout=180)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_valid_input_shows_result_and_scrolls(tmp_path):
    slugs = list(VALID)
    for slug, (s,) in zip(slugs, _run(tmp_path, [(x, [VALID[x]]) for x in slugs])):
        assert s["card"] and s["actions"] and not s["error"] and not s["fields"], (slug, s)
        # 새 화면은 결과를 그린 뒤 같은 카드로 한 번 더 맞춘다
        assert s["scrolls"] == (2 if (DISPLAY / f"{slug}.yaml").is_file() else 1), slug
        assert not re.search(r"\d\.\d{6,}", s["formula"]), (slug, s["formula"])


def test_error_marks_field_and_hides_previous_result(tmp_path):
    res = _run(tmp_path, [(s, [VALID[s], bad, VALID[s]]) for s, bad, _, _ in BAD])
    for (slug, bad, fields, text), (first, err, again) in zip(BAD, res):
        assert first["card"], slug
        assert [f for f, _ in err["fields"]] == fields, (slug, bad, err)
        assert all(text in m for _, m in err["fields"]), (slug, bad, err["fields"])
        assert err["error"], slug
        assert not (err["card"] or err["actions"] or err["notices"] or err["faq"]), (slug, err)
        assert err["steps"] == "none", slug
        assert err["scrolls"] == first["scrolls"], slug
        # 고쳐서 다시 계산하면 처음과 같은 결과가 나오고 오류 표시가 사라진다
        assert (again["value"], again["formula"], again["fields"], again["error"]) == \
               (first["value"], first["formula"], [], ""), slug


def test_yearend_additional_tax_is_not_shown_as_negative_refund(tmp_path):
    s = "연말정산_환급액_계산기"
    pay, refund = _run(tmp_path, [(s, [dict(VALID[s], paid_tax="0"), dict(VALID[s], paid_tax="5000000")])])[0]
    assert pay["label"] == "더 낼 소득세" and not pay["value"].startswith("-") and pay["value"] != "0"
    assert pay["value"].removesuffix("원") + "원" in pay["formula"]
    assert refund["label"] == "돌려받을 소득세" and refund["value"].removesuffix("원") + "원" in refund["formula"]


def test_car_tax_rate_is_rounded(tmp_path):
    s = _run(tmp_path, [("자동차_취등록세_계산기", [VALID["자동차_취등록세_계산기"]])])[0][0]
    assert "× 7% →" in s["formula"], s["formula"]


def test_no_zero_example_in_pages():
    for slug in VALID:
        assert 'placeholder="예) 0"' not in (SITE / slug / "index.html").read_text(encoding="utf-8"), slug


def test_result_links_point_to_existing_pages():
    """결과 링크는 사이트의 계산기이거나, 관련 글 목록에 이미 실린 글이어야 한다."""
    posts = set()
    for p in SITE.glob("*/index.html"):
        posts |= set(re.findall(r'href="(?:\.\.|https://calcmate\.kr)(/blog/[^"]+)"', p.read_text(encoding="utf-8")))
    # AP-9.1: 새 화면에는 블로그 글 링크가 없다. 목록이 비면 글로 가는 링크는 모두 잘못된 것으로 본다
    rules = yaml.safe_load(CTA.read_text(encoding="utf-8"))
    bad = []
    for slug, r in rules.items():
        if (DISPLAY / f"{slug}.yaml").is_file():
            continue    # 새 화면에는 결과 링크가 없다. 관련 계산기 링크는 표시 정의 검사가 확인한다
        deployed = (SITE / slug / "script.js").read_text(encoding="utf-8")
        for block in [r["default"], *r.get("rules", [])]:
            for link in block["links"]:
                h = link["href"]
                ok = (h == "/" or h in posts or
                      (h.startswith("../") and (SITE / h[3:].strip("/") / "index.html").is_file()))
                if not ok or json.dumps(h, ensure_ascii=False) not in deployed:
                    bad.append((slug, h))
    assert not bad, bad


def test_saved_image_disables_animation_and_links():
    js = (ROOT / "templates/calculators/assets/result_save.js").read_text(encoding="utf-8")
    for part in ("onclone", 'animation = "none"', "sm-result-cta", 'backgroundColor: "#ffffff"'):
        assert part in js
