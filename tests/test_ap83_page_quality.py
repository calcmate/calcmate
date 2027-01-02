# -*- coding: utf-8 -*-
"""AP-8.3 페이지 품질 게이트. 공개된 새 구조 페이지가 통과하고, 일부러 만든 불량은 그 항목이 잡는지 본다."""
import copy
import json
import re
import shutil
import subprocess
from datetime import date

import pytest

from modules import app_generator as AG, content_examples as CE, page_display as PD, page_quality as PQ
from modules.registry_loader import rate_as_of
from tests._ap87_pages import CFG, ROOT, calculators
from tests.test_ap87_page_structure import JSDOM, _RUNNER

SITE = ROOT / "data" / "workspace" / "_site"
FI, UB = "four-insurances", "unemployment-benefit"
NEW = sorted(p.stem for p in PD.DISPLAY_DIR.glob("*.yaml"))
ORIGINAL = PD.load_display


@pytest.fixture(autouse=True)
def _date(monkeypatch):
    """적용 기간이 끝난 페이지는 재빌드에서 막힌다. 관계없는 PR까지 막지 않도록 여기서는 끝나는 날로 본다."""
    ends = [d["basis"]["until"] for d in map(ORIGINAL, NEW) if d["basis"].get("until")]
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", min([rate_as_of(), *ends]).isoformat())


def _site(slug):
    return {n: (SITE / slug / n).read_text(encoding="utf-8") for n in ("index.html", "script.js")}


def _texts(slug):
    path = next((ROOT / "docs" / "calculator_factory").glob(f"AP-*_본문_FAQ_교체안/{slug}.json"))
    return json.loads(path.read_text(encoding="utf-8"))


def _check(slug, files=None, calc=None, **kw):
    kw.setdefault("others", {})
    return PQ.check_page(slug, files or _site(slug), calc or calculators()[slug], **kw)


# ── 배포할 _site (CI의 최종 관문) ────────────────────────────

@pytest.mark.parametrize("slug", NEW)
def test_published_page_passes(slug):
    rep = _check(slug, others=PQ.site_pages(SITE))
    assert rep["status"] == PQ.PASS, rep["problems"]


def test_every_published_calculator_has_an_allowed_structure():
    assert [s for s in PQ.site_pages(SITE) if PQ.publish_problem(s)] == []


def test_legacy_list_only_shrinks():
    """새 계산기를 옛 화면으로 내보내려고 목록을 늘리지 않는다. 새 구조로 옮긴 계산기는 목록에서 지운다."""
    legacy = PQ.existing_pages()["legacy"]
    assert set(legacy) <= {
        "annual-leave-allowance", "annual-leave-remaining", "bmi-calculator", "freelancer-tax-3p3",
        "jeonse-vs-monthly", "loan-repayment-calculator", "military-discharge-date", "real-estate-brokerage-fee",
        "severance-pay", "weekly-holiday-allowance", "연말정산_환급액_계산기", "육아휴직_급여_계산기",
        "자동차_취등록세_계산기"}
    assert not set(legacy) & set(NEW)


# ── 일부러 만든 불량 ────────────────────────────────────────

def _set(*path, value=None):
    def f(d):
        *p, k = path
        for x in p:
            d = d[x]
        if value is None:
            del d[k]
        else:
            d[k] = value
    return f


def _add(html):
    return lambda c: c.update(article_content=c["article_content"] + html)


def _replace(a, b):
    def f(files):
        assert a in files["index.html"], a
        files["index.html"] = files["index.html"].replace(a, b)
    return f


def _double_faq(c):
    q = json.loads(c["faq"])
    c["faq"] = json.dumps(q + q[:1], ensure_ascii=False)


def _drop(kind, word):
    return lambda d: d["result"].update({kind: [s for s in d["result"][kind] if word not in str(s)]})


BAD = [
    ("Q1-1", FI, "files", _replace('<span class="sm-unit">원</span>', "")),
    ("Q1-2", FI, "display", _set("inputs", "nontaxable", "help", value="값을 입력하세요.")),
    ("Q1-2", FI, "display", _set("inputs", "monthly_salary", "help", value="월급을 정확하게 입력해 주세요.")),
    ("Q1-2", UB, "display", lambda d: d["inputs"]["age"].update(help=d["inputs"]["employment_months"]["help"])),
    ("Q1-4", FI, "display", _set("inputs", "age", "help", value="60세부터 국민연금이 빠집니다.")),
    ("Q2-1", FI, "display", _set("result", "steps")),
    ("Q2-1", FI, "display", lambda d: d["result"]["steps"].append({"label": "빈 값", "text": "{_no_such}"})),
    ("Q2-2", FI, "display", _set("result", "steps", value=[{"label": "기준", "text": "월급 {monthly_salary}"}])),
    ("Q2-2", FI, "display", lambda d: d["result"]["steps"][3].update(
        text="{_taxable|won} × {_hi_rate|percent} → {national_pension}")),
    ("Q2-2", FI, "display", lambda d: (d["result"]["headline"].update(value="national_pension"),
                                       d["result"]["breakdown"]["items"][0].update(value="total"))),
    ("Q2-3", FI, "display", _drop("status", "_np_case")),
    ("Q2-3", UB, "display", _drop("status", "_limit")),
    ("Q3-1", FI, "display", lambda d: d["result"]["breakdown"]["items"][0].update(label="national_pension")),
    ("Q3-2", FI, "display", _set("result", "premises", value=["세전 월급 {monthly_salary}, 비과세 {nontaxable}"])),
    ("Q3-3", UB, "display", _set("result", "unavailable")),
    ("Q3-4", FI, "display", _set("result", "caution", value="이 금액이 공제됩니다.")),
    ("Q3-4", UB, "article", _add("<p>요건을 채우면 무조건 받습니다.</p>")),
    ("Q4-1", FI, "display", _set("compare")),
    ("Q4-1", FI, "display", _set("compare", "cases", value=[{"label": "같음", "set": {"monthly_salary": 3000000}}])),
    ("Q4-2", UB, "display", _set("next")),
    ("Q4-2", UB, "display", _set("next", value=[{"text": "전문가와 상담하세요."}])),
    ("Q4-4", FI, "display", _set("intro", value="4대보험을 아껴 투자하세요.")),
    ("Q5-1", FI, "display", _set("criteria", "links", value=[{"label": "블로그", "url": "https://go.kr.example.com/"}])),
    ("Q5-1", FI, "display", lambda d: d["criteria"]["links"].pop(0)),
    ("Q5-2", FI, "display", _set("basis", value={"from": date(2026, 1, 1), "until": date(2026, 12, 31)})),
    ("Q5-2", FI, "display", _set("basis", value={"from": date(2099, 1, 1)})),
    ("Q5-4", FI, "display", _set("criteria", "changes", value=["개정안에 따라 국민연금이 오릅니다."])),
    ("Q5-5", FI, "display", _set("criteria", "changes", value=["2027년 1월 1일부터 요율이 오를 예정입니다."])),
    ("Q5-7", FI, "display", _set("criteria", "items")),
    ("Q5-7", FI, "display", lambda d: d["criteria"].update(items=d["criteria"]["items"][1:], changes=[])),
    ("Q5-8", FI, "article", _add("<p>검토일: 2027년 1월 1일</p>")),
    ("Q6-1", FI, "article", _double_faq),
    ("C1-1", FI, "files", _replace('for="in_age"', "")),
    ("C1-2", FI, "files", _replace(' role="alert"', "")),
    ("C1-3", FI, "files", _replace('<div class="sm-hero-badge"', '<div onclick="calculate()" class="sm-hero-badge"')),
    ("C2-1", UB, "article", _add("<p>고용 개월수를 확인하세요.</p>")),
    ("예시", FI, "article", lambda c: c.update(article_content=c["article_content"].replace("302,840원", "302,850원"))),
    ("예시", FI, "article", lambda c: c.update(article_content="<h2>누가 쓸 수 있나요</h2><p>누구나 씁니다.</p>")),
]


def _build(slug, monkeypatch, kind=None, edit=None):
    c, d = {**calculators()[slug], **_texts(slug)}, ORIGINAL(slug)
    if kind == "display":
        edit(d)
    if kind == "article":
        edit(c)
    monkeypatch.setattr(PD, "load_display", lambda s, display_dir=None: copy.deepcopy(d) if s == slug else ORIGINAL(s))
    files = AG.generate_calculator(c, CFG)
    if kind == "files":
        edit(files)
    return c, files


@pytest.mark.parametrize("slug", [FI, UB])
def test_unchanged_page_passes(slug, monkeypatch):
    c, files = _build(slug, monkeypatch)
    assert _check(slug, files, c)["problems"] == []


@pytest.mark.parametrize("item,slug,kind,edit", BAD, ids=[f"{i}-{b[0]}" for i, b in enumerate(BAD)])
def test_each_defect_is_caught_by_its_own_item(item, slug, kind, edit, monkeypatch):
    c, files = _build(slug, monkeypatch, kind, edit)
    rep = _check(slug, files, c)
    assert rep["status"] == PQ.BLOCK and rep["items"][item] == PQ.BLOCK, rep["problems"]


def test_sentences_and_calculators_copied_from_another_page(monkeypatch):
    html = _site(FI)["index.html"]
    mine = PQ._sentences(PQ._Page(html), "4대보험 계산기")
    other = ("<p>다른 계산기입니다.</p><p>" + max(mine, key=len) + "</p><script>window.SM_CONFIG = "
             + json.dumps({"name": "다른 계산기", "inputs": [], "outputs": []}) + ";</script>")
    assert _check(FI, others={"copy": other})["items"]["Q6-2"] == PQ.BLOCK
    assert _check(FI, others={"copy": html})["items"]["Q6-3"] == PQ.BLOCK


def test_wrong_answer_and_missing_cases(tmp_path):
    files = _site(FI)
    files["script.js"] = files["script.js"].replace("window.SM_PAGE", "var _cr=window.computeResult;window.computeResult="
                                                    "function(x){var r=_cr(x);r.total+=10;return r;};window.SM_PAGE", 1)
    assert _check(FI, files)["items"]["EQ"] == PQ.BLOCK
    assert _check(FI, contract_dir=tmp_path)["items"]["EQ"] == PQ.BLOCK     # 사례가 없으면 비교하지 않은 결과가 남는다


@pytest.mark.parametrize("edit,item", [
    (None, "Q1-4"), (None, "Q3-2"), (None, "Q4-2"),
    (lambda q: q.pop("excludes"), "Q3-2"),
    (lambda q: q["conditions"].pop(0), "Q1-4"),
    (lambda q: q.pop("not_applicable"), "Q4-2"),
    (lambda q: q["not_applicable"][0].pop("basis"), "Q4-2"),
    (lambda q: q["not_applicable"][0].update(rule="hard_to_write"), "Q4-2"),
    (lambda q: q["not_applicable"].append({"item": "Q3-2", "rule": "no_procedure", "basis": "근거", "date": date(2027, 1, 1)}), "Q3-2"),
])
def test_quality_record_must_be_complete(edit, item, tmp_path):
    import yaml
    shutil.copy(PQ.QUALITY_DIR / "_common.yaml", tmp_path)
    if edit:
        q = yaml.safe_load((PQ.QUALITY_DIR / f"{FI}.yaml").read_text(encoding="utf-8"))
        edit(q)
        (tmp_path / f"{FI}.yaml").write_text(yaml.safe_dump(q, allow_unicode=True), encoding="utf-8")
    assert _check(FI, folder=tmp_path)["items"][item] == PQ.BLOCK


def test_failure_to_check_is_not_a_pass(monkeypatch, tmp_path):
    from modules import engine_parity as EP

    def broken(*a, **k):
        raise RuntimeError("시험")
    monkeypatch.setattr(EP, "_run_node_cases", broken)
    assert _check(FI)["items"]["EQ"] == PQ.BLOCK
    step = PQ.qa_step(FI, {"index.html": "", "script.js": ""}, calculators()[FI])
    assert step["passed"] is False and step["skipped"] is False


# ── 연결: 빌드, 승격, 저장 ──────────────────────────────────

def test_build_check_has_the_step_only_for_the_new_structure(monkeypatch):
    from modules.review_center import pre_build_qa
    c, files = _build(FI, monkeypatch)
    step = [r for r in pre_build_qa(c, CFG, files=files) if r["step"] == PQ.STEP]
    assert [s["passed"] for s in step] == [True], step
    old = calculators()["bmi-calculator"]       # 표시 정의가 없는 옛 구조로 만든다
    monkeypatch.setattr(PD, "load_display", lambda s, display_dir=None: None)
    assert not [r for r in pre_build_qa(old, CFG, files=AG.generate_calculator(old, CFG)) if r["step"] == PQ.STEP]


def test_rebuild_gate_blocks_a_bad_page(monkeypatch, tmp_path):
    from scripts._rebuild_site import _default_gate
    c, files = _build(FI, monkeypatch, "article", BAD[-2][3])
    ok, bad = _default_gate(c, CFG, files, SITE / FI)
    assert not ok and PQ.STEP in bad


def test_new_calculator_needs_the_new_structure(tmp_path):
    assert PQ.publish_problem(FI) is None and PQ.publish_problem("bmi-calculator") is None
    assert "표시 정의" in PQ.publish_problem("brand-new-calculator")
    assert "확인하지 못함" in PQ.publish_problem("brand-new-calculator", folder=tmp_path)


def test_save_check_uses_the_example_file(monkeypatch):
    c = {**calculators()[FI], **_texts(FI)}
    assert CE.check_article(c, c["article_content"], c["faq"], CFG)[0]
    ok, why = CE.check_article(c, c["article_content"].replace("302,840원", "302,850원"), c["faq"], CFG)
    assert not ok and "302,840원" in why
    assert CE.check_article({"slug": FI}, "<p>본문</p>", [], CFG)[0] is False


@pytest.mark.parametrize("wrong", [False, True])
@pytest.mark.parametrize("path", ["full", "body", "faq"])
def test_dashboard_does_not_save_a_wrong_example(path, wrong, monkeypatch):
    """대시보드의 생성 경로 세 곳은 각자 저장한다. 모두 같은 확인을 거쳐야 한다."""
    import api.services.calculator_service as S
    c, saved = {**calculators()[FI], **_texts(FI), "id": "x"}, []
    good = c["article_content"]
    article = good.replace("302,840원", "302,850원") if wrong else good
    if path == "faq":
        c["article_content"] = article
    repo = type("R", (), {"update_generated": lambda self, cid, data: saved.append(data)})()
    monkeypatch.setattr(S, "_get_calc_or_raise", lambda slug: (dict(c), {}, CFG))
    monkeypatch.setattr(S, "_repo_and_cfg", lambda: (repo, CFG))
    monkeypatch.setattr(S, "_content_generation_blocked_reason", lambda slug: None)
    monkeypatch.setattr(S, "_other_calculator_names", lambda slug: [])
    monkeypatch.setattr(S, "_persist_content_gate_run", lambda *a: None)
    monkeypatch.setattr("modules.content_qa.run_generation_qa", lambda *a, **k: (True, []))
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda *a: [])
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: None)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **k: article)
    monkeypatch.setattr("content.calculator.writer.build_content_observation", lambda *a, **k: None)
    monkeypatch.setattr("content.calculator.writer.auto_generate_all", lambda *a, **k: {
        "article_content": article, "faq": c["faq"], "review_status": "AUTO_APPROVED"})
    monkeypatch.setattr("modules.calculator_faq_generator.generate_faq", lambda *a, **k: json.loads(c["faq"]))
    run = {"full": S.generate_calculator_content_full, "body": S.generate_calculator_content_body,
           "faq": S.generate_calculator_content_faq}[path]
    res = run(FI)
    assert res["saved"] is (not wrong) and bool(saved) is (not wrong), res["blocked_reason"]
    if wrong:
        assert "302,840원" in str(res["qa"]["failed"])


def test_calculator_without_example_file_is_not_checked_on_save():
    assert CE.save_problem({"slug": "brand-new-calculator"}, "<p>아무 글</p>", [], CFG) is None


@pytest.mark.parametrize("slug", [FI, UB])
def test_filled_sentences_are_the_published_ones(slug):
    page = CE._norm(" ".join(r["title"] + r["body"] for r in CE.read_regions(_site(slug)["index.html"])))
    filled = CE.fill_examples(slug, _site(slug)["script.js"])
    assert filled and all(CE._norm(line) in page for ex in filled for line in ex["lines"])


# ── 식 검산 ─────────────────────────────────────────────────

@pytest.mark.parametrize("text,ok", [
    ("월급 3,000,000원 − 비과세 200,000원 = 2,800,000원", True),
    ("2,800,000원 × 5% → 140,000원", True), ("건강보험료 100,660원 × 13.9% → 13,990원", True),
    ("70,568.64원 × 150일 = 10,585,296원", True), ("3,000,000원 × 5% → 150,010원", False),
    ("70,568.64원 × 150일 = 10,585,298원", False), ("3,000,000원 − 200,000원 = 2,900,000원", False),
    ("월 보험료 상한 또는 하한 → 4,715,790원", True),
])
def test_equations(text, ok):
    assert (PQ.wrong_equations(text) == []) is ok


# ── 실제 화면(jsdom)과 비교 ─────────────────────────────────

def _run(tmp_path, slug, steps):
    if not shutil.which("node") or not JSDOM.is_dir():
        pytest.fail("BLOCKED: node 또는 frontend/node_modules/jsdom 없음 — 화면 검증 불가")
    f = _site(slug)
    js, data = tmp_path / "run.js", tmp_path / "data.json"
    js.write_text(_RUNNER, encoding="utf-8")
    data.write_text(json.dumps({"jsdom": str(JSDOM), "cases": [{
        "html": re.sub(r'<script[^>]*src="[^"]*"[^>]*></script>', "", f["index.html"]), "script": f["script.js"],
        "steps": steps}]}), encoding="utf-8")
    r = subprocess.run(["node", str(js), str(data)], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout)[0]
    assert out["errors"] == []
    return out["steps"]


def _selectable(x, schema):
    """화면의 선택지로 넣을 수 있는 값만 있는 사례인지."""
    return all(f"{float(x[k]):g}" in [o.split("=")[0].strip() for o in str(t)[7:].split(",")]
               for k, t in schema.items() if str(t).startswith("select:"))


def _typed(x, schema):
    return {k: bool(v) if "boolean" in str(schema[k]).lower() else "" if v in ("", None) else
            str(v) if isinstance(v, str) else str(v) if float(v) != int(v) else str(int(v)) for k, v in x.items()}


@pytest.mark.parametrize("slug", NEW)
def test_checker_reads_the_same_words_as_the_screen(slug, tmp_path):
    """검사기가 만든 문구가 사용자가 보는 문구와 같아야 검사를 믿을 수 있다."""
    c = calculators()[slug]
    run = PQ._Run(slug, _site(slug), c, rate_as_of(), None, {}, None, None, None)
    run.engine()
    rows = [(x, v) for x, v in run.rows if _selectable(x, run.ins)]
    shots = _run(tmp_path, slug, [{"set": _typed(x, run.ins), "call": "calculate"} for x, _ in rows])
    compared = 0
    for (x, v), s in zip(rows, shots):
        if s["error"]:
            continue
        assert bool(s["blocked"]) is run.blocked(v), x
        if s["blocked"]:
            assert s["blocked"] in run.texts(v, "unavailable")
            continue
        labels = [i["label"] for i in run.d["result"]["steps"]]
        assert [re.sub("^(?:%s)" % "|".join(map(re.escape, sorted(labels, key=len, reverse=True))), "", t)
                for t in s["steps"]] == run.texts(v, "steps"), x
        assert s["status"] == run.texts(v, "status"), x
        compared += 1
    assert compared >= 10


@pytest.mark.parametrize("slug", NEW)
def test_blank_and_negative_values_are_explained(slug, tmp_path):
    """Q1-3: 꼭 필요한 칸을 비우거나 음수를 넣으면 그 칸 옆에 이유가 나오고 결과는 나오지 않는다."""
    d, ins = ORIGINAL(slug), AG._input_schema(calculators()[slug])
    numbers = [k for k, t in ins.items() if str(t).lower() == "number"]
    need = [k for k in numbers if d["inputs"][k].get("default") is None and not d["inputs"][k].get("empty_text")]
    steps, want = [], []
    for k, v in [(k, "") for k in need] + [(k, "-1") for k in numbers]:
        steps += [{"call": "smLoadExample"}, {"set": {k: v}, "call": "calculate"}]
        want.append(k)
    assert want
    for k, s in zip(want, _run(tmp_path, slug, steps)[1::2]):
        assert not s["card"] and s["error"], k
        assert dict(s["fields"]).get(k), (k, s["fields"])
