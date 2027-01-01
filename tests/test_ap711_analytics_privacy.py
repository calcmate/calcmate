# -*- coding: utf-8 -*-
"""AP-7.11 이용 측정에 입력값·계산 결과·그것을 알 수 있는 정보를 보내지 않는지 배포본을 실행해 확인한다."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_ap74_common_ui import VALID

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
ASSETS = ROOT / "templates" / "calculators" / "assets"
JSDOM = ROOT / "frontend" / "node_modules" / "jsdom"
NEW_PAGE = {p.stem for p in (ROOT / "docs" / "page_display").glob("*.yaml")}    # 새 화면 구조(AP-8.7)

COMMON = {"calc_name", "calc_slug"}
# 보내도 되는 이벤트와 항목. 늘릴 때는 결과나 입력을 알 수 있는지 먼저 확인한다.
ALLOWED = {
    "calculator_view": {"page_path"}, "ab_impression": {"variant"},
    "calculator_submit": set(), "retry_calculation": set(), "result_view": set(),
    "cta_click": {"variant"}, "related_calculator_click": {"href", "label"},
    "share_click": {"method"}, "copy_result": set(), "faq_open": {"q"},
}
# 결과의 종류가 갈리는 입력 (받을 수 있음 / 없음, 환급 / 추가 납부)
OPPOSITE = {
    "unemployment-benefit": {"avg_daily_wage": "150000", "age": "35", "employment_months": "3"},
    "weekly-holiday-allowance": {"weekly_hours": "10", "hourly_wage": "12000"},
    "severance-pay": {"wages_3m": "9000000", "start_date": "2025-06-01", "end_date": "2026-01-01"},
    "연말정산_환급액_계산기": {"total_salary": "40000000", "family_count": "1", "paid_tax": "9000000"},
    "육아휴직_급여_계산기": {"monthly_wage": "3000000", "insured_days": "30", "leave_month": "1",
                       "child_age_months": "12"},
}

RESULT = {"unemployment-benefit": "total_benefit", "severance-pay": "severance_pay",
          "weekly-holiday-allowance": "weekly_holiday_pay", "연말정산_환급액_계산기": "estimated_refund"}      # 새 화면 계산기의 대표 결과

_RUNNER = r"""
const fs = require("fs");
const p = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const { JSDOM, VirtualConsole } = require(p.jsdom);
process.stdout.write(JSON.stringify(p.cases.map(c => {
  const dom = new JSDOM(c.html, { runScripts: "dangerously", pretendToBeVisual: true,
    url: "https://example.invalid/x/", virtualConsole: new VirtualConsole() });
  const w = dom.window, d = w.document, sent = [], net = [];
  w.Math.random = () => 0;
  w.gtag = function () { sent.push(Array.from(arguments)); };
  w.fetch = u => { net.push(String(u)); return new Promise(() => {}); };
  w.navigator.sendBeacon = u => { net.push(String(u)); return true; };
  w.XMLHttpRequest.prototype.open = function (m, u) { net.push(String(u)); };
  w.requestAnimationFrame = () => 0; w.scrollTo = w.alert = () => {};
  w.addEventListener("click", e => { if (e.target.closest("a")) e.preventDefault(); });
  w.eval(c.script);
  d.dispatchEvent(new w.Event("DOMContentLoaded"));
  sent.length = 0;
  const cta = [], dyn = [];
  for (const k of Object.keys(c.inputs)) {
    const el = d.getElementById("in_" + k); el.value = c.inputs[k]; el.dispatchEvent(new w.Event("input"));
  }
  w.calculate();
  const out = w.computeResult(Object.fromEntries(Object.entries(c.inputs).map(([k, v]) =>
    [k, /^\d+(\.\d+)?$/.test(v) ? Number(v) : v])));
  const click = el => el && el.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true }));
  d.querySelectorAll(".sm-result-cta-link").forEach(a => { cta.push(a.textContent); click(a); });
  d.querySelectorAll(".sm-faq-dynamic .sm-faq-q").forEach(b => { dyn.push(b.textContent); click(b); });
  const upto = sent.length;
  click(d.querySelector(".sm-faq-item:not(.sm-faq-dynamic) .sm-faq-q"));
  click(d.querySelector(".sm-related-item"));
  click(d.querySelector('.sm-action-btn[data-action="share"]'));
  click(d.querySelector('.sm-action-btn[data-action="result_save"]'));
  w.smTrack("unknown_event", { inputs: c.inputs }); w.smTrack("result_view", { primary_value: 1 });
  const r = { related: !!d.querySelector(".sm-related-item"), sent, upto, net, cta, dyn, out, url: w.location.href, shown: d.getElementById("result-card").classList.contains("show") };
  return r;
}))); process.exit(0);
"""


def _run(tmp_path, cases):
    if not shutil.which("node") or not JSDOM.is_dir():
        pytest.fail("BLOCKED: node 또는 frontend/node_modules/jsdom 없음 — 전송 검증 불가")
    js, data = tmp_path / "run.js", tmp_path / "data.json"
    js.write_text(_RUNNER, encoding="utf-8")
    data.write_text(json.dumps({"jsdom": str(JSDOM), "cases": [{
        "html": re.sub(r'<script[^>]*src="[^"]*"[^>]*></script>', "", (SITE / s / "index.html").read_text(encoding="utf-8")),
        "script": (SITE / s / "script.js").read_text(encoding="utf-8"), "inputs": i} for s, i in cases]}), encoding="utf-8")
    out = tmp_path / "out.json"
    with out.open("wb") as f:
        r = subprocess.run(["node", str(js), str(data)], stdout=f, stderr=subprocess.PIPE, timeout=180)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-2000:]
    return json.loads(out.read_text(encoding="utf-8"))


def test_payload_has_no_input_or_result(tmp_path):
    cases = list(VALID.items()) + list(OPPOSITE.items())
    for (slug, inputs), r in zip(cases, _run(tmp_path, cases)):
        names = [e[1] for e in r["sent"]]
        assert r["shown"] and names[0] == "calculator_submit" and "result_view" in names, (slug, names)
        assert "faq_open" in names and ("related_calculator_click" in names) == r["related"], (slug, names)
        assert not r["net"] and r["url"] == "https://example.invalid/x/", (slug, r["net"], r["url"])
        values = {str(v) for v in inputs.values() if len(str(v)) >= 4}
        values |= {str(v) for v in (r["out"] or {}).values() if isinstance(v, (int, float)) and abs(v) >= 1000}
        for kind, name, params in r["sent"]:
            assert kind == "event" and name in ALLOWED, (slug, name)
            assert set(params) <= COMMON | ALLOWED[name], (slug, name, params)
            assert all(isinstance(v, str) for v in params.values()), (slug, name, params)
            text = " ".join(params.values()).replace(",", "")
            assert not [v for v in values if v in text], (slug, name, params)


def test_events_do_not_reveal_which_result(tmp_path):
    """수급 여부처럼 결과가 갈려도 보내는 내용의 종류가 같아야 한다."""
    slugs = list(OPPOSITE)
    a = _run(tmp_path, [(s, VALID[s]) for s in slugs])
    b = _run(tmp_path, [(s, OPPOSITE[s]) for s in slugs])
    kinds = lambda r: {json.dumps(e, sort_keys=True, ensure_ascii=False) for e in r["sent"][:r["upto"]] if e[1] != "faq_open"}
    for slug, x, y in zip(slugs, a, b):
        # 새 화면에는 결과별 링크·질문이 없으므로 계산 결과로 확인한다
        # (받을 수 있음 / 없음, 추가 납부 / 환급)
        apart = (x["out"][RESULT[slug]] > 0) != (y["out"][RESULT[slug]] > 0) if slug in NEW_PAGE else \
            x["cta"] != y["cta"] or x["dyn"] != y["dyn"]
        assert apart, (slug, "입력이 결과를 가르지 않음")
        assert kinds(x) == kinds(y), slug
        for r in (x, y):
            sent = json.dumps(r["sent"][:r["upto"]], ensure_ascii=False)
            assert not [q for q in r["dyn"] if q.strip("+−") in sent], slug


def test_site_uses_current_common_assets():
    """배포본 14개가 지금의 공통 스크립트를 쓰고, 측정 함수 밖에서 직접 보내지 않는다."""
    parts = {f: (ASSETS / f).read_text(encoding="utf-8").strip() for f in ("analytics.js", "components.js", "faq.js")}
    for slug in VALID:
        js = (SITE / slug / "script.js").read_text(encoding="utf-8")
        for name, body in parts.items():
            assert body in js, (slug, name)
        if slug in NEW_PAGE:    # 새 화면의 횟수 측정은 calc_name과 calc_slug만 보낸다(test_ap87_page_structure)
            assert (ASSETS / "page_v3.js").read_text(encoding="utf-8").strip() in js, slug
        assert js.count("gtag(") == (2 if slug in NEW_PAGE else 1), slug
    other = (SITE / "military-discharge-date" / "script.js").read_text(encoding="utf-8")
    assert "gtag(" not in other and "smTrack" not in other
