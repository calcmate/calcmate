# -*- coding: utf-8 -*-
"""AP-8.7 새 페이지 구조. 표시 정의 검사와, 만든 페이지를 jsdom으로 실행한 화면 동작을 확인한다."""
import copy
import json
import re
import shutil
import subprocess

import pytest

from modules import app_generator as AG, page_display as PD
from modules.page_quality import STEP as PAGE_QUALITY_STEP
from tests._ap87_pages import CFG, FIXTURES, ROOT, SLUGS, build, calculators, sample

JSDOM = ROOT / "frontend" / "node_modules" / "jsdom"
FI, UB, JW, YT = "four-insurances", "unemployment-benefit", "jeonse-vs-monthly", "연말정산_환급액_계산기"

_RUNNER = r"""
const fs = require("fs");
const p = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const { JSDOM, VirtualConsole } = require(p.jsdom);
(async () => {
  const out = [];
  for (const c of p.cases) {
    const errors = [], vc = new VirtualConsole(); vc.on("jsdomError", e => errors.push(String(e)));
    const dom = new JSDOM(c.html, { runScripts: "dangerously", pretendToBeVisual: true,
                                    url: "https://example.invalid/x/?salary=9", virtualConsole: vc });
    const w = dom.window, d = w.document, sent = [], clips = [], scrolls = [];
    w.gtag = function () { sent.push(Array.from(arguments)); };
    w.scrollTo = o => scrolls.push(o); w.requestAnimationFrame = () => 0;
    w.navigator.clipboard = { writeText: t => { clips.push(t); return Promise.resolve(); } };
    let canvas = null;
    w.html2canvas = (el, o) => { canvas = { text: el.textContent, opts: o, buttons: el.querySelectorAll("a,button").length };
                                 return Promise.resolve({ toDataURL: () => "data:," }); };
    w.HTMLAnchorElement.prototype.click = function () {};
    w.eval(c.script);
    await new Promise(r => setTimeout(r, 5));
    const $ = id => d.getElementById(id), text = id => ($(id) ? $(id).textContent : null);
    const snap = () => ({
      card: $("result-card").classList.contains("show"), actions: $("result-actions").classList.contains("show"),
      ok: !$("pg-ok").hidden, blocked: $("pg-blocked").hidden ? "" : text("pg-blocked-text"),
      label: text("pg-label"), main: text("pg-main"), note: text("pg-note"),
      status: Array.from($("pg-status").children).map(e => e.textContent),
      rows: Array.from(d.querySelectorAll(".pg-rows [data-out]")).map(e => [e.dataset.out, e.textContent]),
      steps: Array.from($("pg-steps-list").children).map(e => e.textContent), stepsOpen: $("pg-steps").open,
      premises: Array.from($("pg-premises-list").children).map(e => e.textContent),
      live: text("result-live"), stale: !$("result-stale").hidden, after: !$("result-after").hidden,
      notices: Array.from($("page-notices-list").children).map(e => e.textContent),
      compare: $("compare-card") && !$("compare-card").hidden
        ? Array.from($("compare-rows").children).map(r => Array.from(r.children).map(x => x.textContent)) : [],
      error: text("calc-error"), fields: Array.from(d.querySelectorAll('[id^="err_"]')).map(e => [e.id.slice(4), e.textContent]),
      focus: d.activeElement.id, more: text("more-now"), moreOpen: $("more-fields") ? $("more-fields").open : null,
      cta: text("mobile-cta-btn"), scrolls: scrolls.length,
      values: Object.fromEntries(Array.from(d.querySelectorAll('[id^="in_"]')).map(e => [e.id.slice(3), e.type === "checkbox" ? e.checked : e.value])),
      described: Object.fromEntries(Array.from(d.querySelectorAll('[id^="in_"]')).map(e => [e.id.slice(3), e.getAttribute("aria-describedby")])),
    });
    const steps = [];
    for (const s of c.steps) {
      if (s.set) for (const k of Object.keys(s.set)) {
        const el = $("in_" + k);
        if (el.type === "checkbox") el.checked = s.set[k]; else el.value = s.set[k];
        el.dispatchEvent(new w.Event("input", { bubbles: true }));
      }
      if (s.call) await w[s.call]();
      steps.push(snap());
    }
    out.push({ steps, sent, clips, canvas, errors, left: d.querySelectorAll(".pg-save").length });
    w.close();
  }
  process.stdout.write(JSON.stringify(out), () => process.exit(0));   // 다 쓴 뒤에 끝낸다(리눅스에서 잘림)
})();
"""


@pytest.fixture
def pages(monkeypatch, tmp_path):
    def run(slug, steps, edit=None):
        if not shutil.which("node") or not JSDOM.is_dir():
            pytest.fail("BLOCKED: node 또는 frontend/node_modules/jsdom 없음 — 화면 검증 불가")
        if edit:
            d = PD.load_display(slug, FIXTURES)
            edit(d)
            monkeypatch.setattr(PD, "load_display", lambda s, display_dir=None: copy.deepcopy(d) if s == slug else None)
        f = build(slug, monkeypatch)[2]
        js, data = tmp_path / "run.js", tmp_path / "data.json"
        js.write_text(_RUNNER, encoding="utf-8")
        data.write_text(json.dumps({"jsdom": str(JSDOM), "cases": [{
            "html": re.sub(r'<script[^>]*src="[^"]*"[^>]*></script>', "", f["index.html"]),
            "script": f["script.js"], "steps": steps}]}), encoding="utf-8")
        r = subprocess.run(["node", str(js), str(data)], capture_output=True, text=True, encoding="utf-8", timeout=120)
        assert r.returncode == 0, r.stderr[-2000:]
        out = json.loads(r.stdout)[0]
        assert out["errors"] == []
        return out
    return run


EXAMPLE = [{"call": "smLoadExample"}, {"call": "calculate"}]


# ── 정의가 없는 계산기는 지금 화면 그대로 ─────────────────────────
def test_calculators_without_a_definition_keep_the_current_page(monkeypatch, tmp_path):
    monkeypatch.setattr(PD, "DISPLAY_DIR", tmp_path)
    css = (AG._ASSETS / "design_system.css").read_text(encoding="utf-8")
    for slug, c in calculators().items():
        f = AG.generate_calculator(c, CFG)
        if not f["style.css"]:       # 군인 전역일은 별도 화면
            continue
        assert f["style.css"] == css, slug
        assert "SM_PAGE" not in f["script.js"] and "pg-" not in f["index.html"], slug
        assert 'id="result-formula"' in f["index.html"], slug


def test_engine_code_is_the_same_in_both_structures(monkeypatch, tmp_path):
    from modules.content_gate.fingerprint import extract_engine_block, normalize_engine_source
    for slug in SLUGS:
        c = sample(slug)
        monkeypatch.setattr(PD, "DISPLAY_DIR", tmp_path)
        old = extract_engine_block(AG.generate_js(c, CFG))
        monkeypatch.setattr(PD, "DISPLAY_DIR", FIXTURES)
        new = AG.generate_js(c, CFG)
        assert extract_engine_block(new) == old == normalize_engine_source(AG._compute_js(c)), slug
        assert "window.SM_PAGE = " in new


# ── 만든 페이지 ──────────────────────────────────────────────────
@pytest.mark.parametrize("slug", SLUGS)
def test_page_passes_build_qa_and_engine_check(slug, monkeypatch):
    from modules.review_center import pre_build_qa
    c, d, f = build(slug, monkeypatch)
    assert PD.engine_problems(d, AG._input_schema(c), f["script.js"]) == []
    allowed = {"no_prior_snapshot", "no_forbidden_phrases_registered"}
    assert [r for r in pre_build_qa(c, CFG, prev_files={}, files=f)
            if not r["passed"] and r.get("skip_reason") not in allowed
            and r["step"] != PAGE_QUALITY_STEP] == []     # 시험용 정의와 본문이라 품질은 test_ap83에서 본다
    html = f["index.html"]
    assert "{{" not in html and html.count("<h1") == 1
    order = [html.index(x) for x in ('id="input-card"', 'id="result-card"', "<h2>누가 쓸 수 있나요", 'id="criteria-card"',
                                     "<h2>자주 하는 실수", 'id="faq-card"')]
    assert order == sorted(order)
    assert html.count('"@type": "Question"') == html.count('class="sm-faq-q"') == 1
    ids = re.findall(r'\sid="([^"]+)"', html)
    assert len(ids) == len(set(ids))


def test_missing_output_place_is_caught_by_build_qa(monkeypatch):
    from modules.review_center import pre_build_qa
    c, _, f = build(FI, monkeypatch)
    f["index.html"] = f["index.html"].replace('data-out="health_insurance"', "")
    assert next(r for r in pre_build_qa(c, CFG, prev_files={}, files=f) if r["step"] == 3)["passed"] is False


def test_empty_sections_are_left_out(monkeypatch):
    monkeypatch.setattr(PD, "DISPLAY_DIR", FIXTURES)
    c = sample(JW)
    c["faq"], c["article_content"] = "[]", ""
    html = AG.generate_html(c, CFG)
    for x in ("faq-card", "next-card", "compare-card", "related-card", "sm-article", "FAQPage"):
        assert x not in html
    assert 'id="criteria-card"' in html and 'inputmode="decimal"' in html


# ── 화면 동작 ────────────────────────────────────────────────────
def test_sum_card(pages):
    first, s = pages(FI, EXAMPLE)["steps"]
    assert first["card"] is False and first["values"] == {
        "monthly_salary": "3,000,000", "nontaxable": "0", "age": "", "hired_after_65": False}
    assert (s["label"], s["main"], s["note"]) == ("월급에서 빠지는 4대보험 합계 (1개월)", "302,840원", "소득세 제외")
    assert dict(s["rows"]) == {"national_pension": "150,000원", "health_insurance": "107,850원",
                               "long_term_care": "14,990원", "employment_insurance": "30,000원"}
    assert s["premises"][0] == "세전 월급 3,000,000원" and s["premises"][-1] == "적용 기준: 2027년 1월 1일 ~ 2027년 6월 30일"
    assert s["steps"][0] == "국민연금월급 3,000,000원에 국민연금 요율을 곱함 = 150,000원" and not s["stepsOpen"]
    assert s["live"] == "월급에서 빠지는 4대보험 합계 (1개월) 302,840원" and s["cta"] == "다시 계산"
    assert [r[:1] for r in s["compare"]] == [["지금 조건"], ["월급이 50만 원 많을 때"], ["월급이 700만 원일 때"]]
    assert s["compare"][1][1] == "353,300원지금보다 50,460원 많음"
    # 공통 코드가 모든 결과에 덧붙이던 "법정 절사 미적용" 문구는 새 구조에 나오지 않는다(AP-8.2 F-5)
    assert len(s["notices"]) == 2 and not any("절사 미적용" in n for n in s["notices"])


def test_eligibility_card_and_unsupported_case(pages):
    out = pages(UB, EXAMPLE + [{"set": {"employment_months": "3"}}, {"call": "calculate"}, {"call": "smCopyResult"},
                               {"set": {"employment_months": "24", "avg_daily_wage": "115000"}, "call": "calculate"}])
    _, s, stale, blocked, _, low = out["steps"]
    assert s["note"] == "요건을 모두 충족할 때의 예상 금액입니다" and s["status"] == ["1일 상한액 적용"]
    assert s["steps"] == ["총액70,568.64원 × 150일 = 10,585,296원"]
    assert s["more"] == "장애인 여부: 아니요 · 계약상 하루 근무시간: 8시간 이상 · 그만둔 이유: 잘 모름 · 이직일: 최신 기준"
    assert stale["stale"] and stale["card"] and stale["main"] == "10,585,296원"
    assert blocked["card"] and not blocked["ok"] and not blocked["actions"] and not blocked["stale"]
    assert blocked["blocked"].startswith("고용보험 가입 기간이 3개월이면")
    assert blocked["live"].startswith("계산할 수 없습니다") and blocked["compare"] == [] and out["clips"] == []
    assert low["ok"] and low["status"] == [] and low["main"] == "10,350,000원"


def test_direction_card(pages):
    _, more, less = pages(YT, EXAMPLE + [{"set": {"paid_tax": "2000000"}, "call": "calculate"}])["steps"]
    assert (more["label"], more["main"]) == ("더 낼 세금", "560,456원")
    assert (less["label"], less["main"]) == ("돌려받을 세금", "439,544원")
    assert len(more["steps"]) == 14 and more["compare"][1][1].startswith("더 낼 세금 ")


def test_compare_card(pages):
    _, wolse, jeonse = pages(JW, EXAMPLE + [{"set": {"wolse_amount": "900000"}, "call": "calculate"}])["steps"]
    assert wolse["main"] == "월세가 한 달에 62,500원 더 듭니다"
    assert jeonse["main"] == "전세가 한 달에 37,500원 더 듭니다"


def test_error_hides_the_old_result_and_points_to_the_field(pages):
    s = pages(UB, EXAMPLE + [{"set": {"age": ""}, "call": "calculate"}])["steps"][-1]
    assert not (s["card"] or s["actions"] or s["after"] or s["stale"]) and s["live"] == "" and s["compare"] == []
    assert s["fields"] == [["age", "값을 입력해 주세요."]] and s["focus"] == "in_age"
    assert s["described"]["age"] == "err_age help_age" and s["described"]["avg_daily_wage"] == "help_avg_daily_wage"


def test_error_in_a_folded_field_opens_it_and_blank_default_is_restored(pages):
    def edit(d):
        d["inputs"]["employment_months"].update({"default": 24, "advanced": True})
    steps = pages(UB, EXAMPLE + [{"set": {"employment_months": ""}, "call": "calculate"},
                                 {"set": {"employment_months": "-5"}, "call": "calculate"}], edit)["steps"]
    assert steps[2]["values"]["employment_months"] == "24" and steps[2]["ok"] and steps[2]["card"]
    assert steps[3]["moreOpen"] is True and steps[3]["focus"] == "in_employment_months"


def test_reset_returns_to_the_start(pages):
    s = pages(UB, EXAMPLE + [{"set": {"is_disabled": True, "age": ""}, "call": "calculate"}, {"call": "smResetForm"}])["steps"][-1]
    assert s["values"] == {"avg_daily_wage": "", "age": "", "employment_months": "", "is_disabled": False,
                           "daily_work_hours": "8", "separation_reason": "3", "separation_date": ""}
    assert not (s["card"] or s["after"] or s["stale"]) and s["error"] == "" and s["fields"] == []
    assert s["cta"] == "지금 계산하기" and s["described"]["age"] == "help_age"


def test_fixed_button_recalculates_only_when_input_changed(pages):
    out = pages(FI, EXAMPLE + [{"call": "smPrimaryAction"}, {"set": {"monthly_salary": "4000000"}, "call": "smPrimaryAction"}])
    assert out["steps"][2]["main"] == "302,840원" and out["steps"][3]["main"] != "302,840원" and not out["steps"][3]["stale"]


def test_copy_and_saved_image_carry_conditions_but_not_the_query(pages):
    out = pages(FI, EXAMPLE + [{"call": "smCopyResult"}, {"call": "saveResultPng"}])
    for text in (out["clips"][0], out["canvas"]["text"]):
        for need in ("4대보험 계산기", "302,840원", "국민연금", "150,000원", "세전 월급 3,000,000원", "적용 기준: 2027년",
                     "실제 고지액과 다를 수 있습니다", "https://example.invalid/x/"):
            assert need in text
        assert "salary=9" not in text
    assert out["canvas"]["opts"]["backgroundColor"] == "#ffffff" and out["canvas"]["buttons"] == 0 and out["left"] == 0


def test_only_counts_are_sent(pages):
    out = pages(UB, EXAMPLE + [{"call": "smCopyResult"}, {"set": {"age": ""}, "call": "calculate"}])
    sent = {e[1]: e[2] for e in out["sent"] if e[0] == "event"}
    for name in ("example_load", "result_copy", "calculation_error"):
        assert set(sent[name]) == {"calc_name", "calc_slug"}
    allowed = {"calc_name", "calc_slug", "page_path", "variant"}
    assert all(set(p) <= allowed for p in sent.values()), sent


def test_report_link_has_no_values(monkeypatch):
    html = build(FI, monkeypatch)[2]["index.html"]
    assert '<a href="https://calcmate.kr/contact/">계산이 이상한가요?' in html


# ── 표시 정의 검사 ───────────────────────────────────────────────
def _validate(slug, edit, article=""):
    d = PD.load_display(slug, FIXTURES)
    edit(d)
    c = sample(slug)
    return PD.validate_display(slug, d, AG._input_schema(c), json.loads(c["output_schema"])
                               if isinstance(c["output_schema"], str) else c["output_schema"], article)


@pytest.mark.parametrize("slug", SLUGS)
def test_sample_definitions_are_valid(slug):
    _validate(slug, lambda d: None)


@pytest.mark.parametrize("edit, message", [
    (lambda d: d.pop("result"), "'result'이(가) 없음"),
    (lambda d: d.pop("basis"), "'basis'이(가) 없음"),
    (lambda d: d.update(version=2), "지원하는 틀 버전"),
    (lambda d: d.update(extra=1), "모르는 항목 'extra'"),
    (lambda d: d["inputs"].pop("monthly_salary"), "입력칸 'monthly_salary'의 설명이 없음"),
    (lambda d: d["inputs"]["monthly_salary"].pop("help"), "'help'이(가) 없음"),
    (lambda d: d["inputs"]["monthly_salary"].update(advanced=True), "접어 두는 칸"),
    (lambda d: d["result"]["headline"].update(value="nothing"), "없는 값 'nothing'"),
    (lambda d: d["result"]["headline"].update(kind="money"), "kind는"),
    (lambda d: d["result"]["headline"].pop("period"), "period"),
    (lambda d: d["result"]["breakdown"]["items"].pop(), "'employment_insurance'이(가) 결론에도 내역에도 없음"),
    (lambda d: d["result"]["breakdown"].pop("sum"), "true나 false"),
    (lambda d: d["result"]["steps"][0].update(text="{monthly_salary} × 4.75%"), "요율을 직접 적음"),
    (lambda d: d["result"]["premises"].append("상한 6,590,000원"), "요율을 직접 적음"),
    (lambda d: d["result"]["premises"].append("{monthly_salary"), "짝이 맞지 않음"),
    (lambda d: d["result"]["premises"].append("{salary}"), "없는 값 'salary'"),
    (lambda d: d["result"].update(status=[{"text": "늘 보임"}]), "'when'이(가) 없음"),
    (lambda d: d["result"].update(status=[{"when": {"field": "total", "over": 1}, "text": "x"}]), "모르는 항목 'over'"),
    (lambda d: d["result"].update(decimals={"total": 9}), "0~6"),
    (lambda d: d["compare"]["cases"].append({"label": "없는 칸", "set": {"bonus": 1}}), "없는 입력칸 'bonus'"),
    (lambda d: d["compare"]["cases"].append({"label": "조건 없음"}), "바꿀 조건"),
    (lambda d: d.update(next=[{"text": "가기", "url": "javascript:alert(1)", "link": "x"}]), "주소가 잘못됨"),
    (lambda d: d["criteria"].pop("links"), "'links'이(가) 없음"),
    (lambda d: d["criteria"]["links"].append({"label": "x", "url": "http://a.b"}), "주소가 잘못됨"),
    (lambda d: d["criteria"]["items"].append({"label": "요율", "text": "5%"}), "registry로"),
])
def test_bad_definitions_stop_the_build(edit, message):
    with pytest.raises(PD.PageDisplayError) as e:
        _validate(FI, edit)
    assert message in str(e.value)


def test_article_with_its_own_faq_stops_the_build():
    with pytest.raises(PD.PageDisplayError, match="FAQ는 한 곳"):
        _validate(FI, lambda d: None, "<h2>자주 묻는 질문</h2>")


def test_bad_definition_blocks_that_page_only(monkeypatch, tmp_path):
    (tmp_path / f"{FI}.yaml").write_text("version: 3\n", encoding="utf-8")
    monkeypatch.setattr(PD, "DISPLAY_DIR", tmp_path)
    with pytest.raises(PD.PageDisplayError):
        AG.generate_calculator(calculators()[FI], CFG)
    AG.generate_calculator(calculators()["bmi-calculator"], CFG)


def test_registry_values_and_unknown_paths():
    entry = {"r": {"a": 0.03595, "b": 6590000}, "l": [{"x": 1}]}
    assert PD.registry_text(entry, {"registry": "r.a", "format": "percent"}) == "3.595%"
    assert PD.registry_text(entry, {"registry": "r.b", "format": "won"}) == "6,590,000원"
    assert PD.registry_text(entry, {"registry": "l.0.x"}) == "1"
    # 프리랜서 세율표처럼 숫자를 이름으로 쓴 표
    by_type = {"periods": [{"from": "2026-01-01", "rates": {1: 0.03, 2: 0.05}}]}
    assert PD.registry_text(by_type, {"registry": "periods.0.rates.2", "format": "percent"}) == "5%"
    for bad in ("r.c", "l.5.x", "r"):
        with pytest.raises(PD.PageDisplayError):
            PD.registry_text(entry, {"registry": bad})


@pytest.mark.parametrize("edit, message", [
    (lambda d: d["result"]["breakdown"]["items"].pop(), "내역의 합"),
    (lambda d: d["result"]["premises"].append("{_none}"), "'_none' 값을 주지 않음"),
    (lambda d: d["inputs"]["monthly_salary"].update(example=0), "결과가 나오지 않음"),
    (lambda d: d["compare"].update(cases=[{"label": "같음", "set": {"monthly_salary": 3000000}}]), "달라지지 않음"),
])
def test_engine_check_finds_wrong_definitions(edit, message, monkeypatch):
    c, d, f = build(FI, monkeypatch)
    edit(d)
    assert any(message in p for p in PD.engine_problems(d, AG._input_schema(c), f["script.js"]))


def test_engine_check_finds_sums_that_look_wrong_after_rounding(monkeypatch):
    monkeypatch.setattr("modules.engine_parity._run_node_cases",
                        lambda js, cases, keep_private=False: [{"ok": True, "out": {"a": 0.5, "b": 0.5, "t": 1.0}}])
    d = {"inputs": {"x": {"example": 1}}, "result": {
        "headline": {"value": "t"}, "premises": [],
        "breakdown": {"sum": True, "items": [{"value": "a"}, {"value": "b"}]}}}
    assert PD.engine_problems(d, {"x": "number"}, "") == ["화면에 보이는 내역의 합이 결론과 다름 — decimals를 정한다"]


def test_slug_cannot_leave_the_folder(tmp_path):
    for slug in ("../x", "a/b", "a\\b", "", "C:x"):
        assert PD.load_display(slug, tmp_path) is None


def test_ui_only_check_protects_the_new_number_functions(monkeypatch):
    from modules.ui_rebuild_check import compare
    from modules.ui_rebuild_check import PAGE_V3_FUNCTIONS
    f = build(FI, monkeypatch)[2]
    assert compare(f, f)["ok"]
    for name in PAGE_V3_FUNCTIONS:
        head = re.search(rf"function {name}\([^)]*\) \{{", f["script.js"]).group(0)
        assert compare(f, {**f, "script.js": f["script.js"].replace(head, head + " void 0;")})["blocked"] \
            == ["숫자를 다루는 공통 함수"], name
    for old, new in (("v * 100, 4", "v * 10, 4"), ('(diff > 0 ? " 많음"', '(diff < 0 ? " 많음"'),
                     ("Number(inputs[k]) + one.add[k]", "Number(inputs[k])"), ("국민연금", "국민 연금")):
        assert old in f["script.js"], old
        assert not compare(f, {**f, "script.js": f["script.js"].replace(old, new)})["ok"], old
