# -*- coding: utf-8 -*-
"""AP-9.3 계산기 등록: 목록은 한 곳에서 읽고, 빠진 등록은 점검 명령이 모두 찾는다."""
import copy

import pytest

from content.calculator import example_builder as EB
from modules import calculator_code, calculator_registration as CR, page_quality as PQ, publish_quality as PUB
from modules.registry_loader import load_registry_v3

SLUG = "hourly-monthly-wage"


@pytest.fixture(scope="module")
def data():
    return CR.collect()


def _missing(slug, data, run=False):
    return [(w, t) for level, w, t in CR.check(slug, data, run) if level == CR.MISSING]


def test_published_calculators_are_fully_registered(data):
    """계산 코드까지 실제로 실행한다. 새 계산기를 일부만 등록한 PR은 여기서 막힌다."""
    assert {s: m for s in CR.all_slugs(data) if (m := _missing(s, data, run=True))} == {}


def _drop(*path):
    def f(d):
        *p, k = path
        for x in p:
            d = d[x]
        d.remove(k) if isinstance(d, (set, list)) else d.pop(k)
    return f


def _text(key, old):
    def f(d):
        assert old in d[key]
        d[key] = d[key].replace(old, "")
    return f


def _unwatch(d):
    for t in d["watch"]:
        t["calculators"] = [s for s in t["calculators"] if s != SLUG]


CASES = {
    "v2": (_drop("v2", SLUG), "docs/registry_auto.yaml"),
    "v3": (_drop("v3", SLUG), "docs/registry/*.yaml"),
    "ci": (_drop("rows", SLUG), "config/ci_dryrun_calculators.json"),
    "index": (_drop("index", SLUG), "docs/calculator_index.json"),
    "name": (lambda d: d["index"][SLUG].update(name="옛 이름"), "docs/calculator_index.json"),
    "display": (_drop("files", "page_display", SLUG), f"docs/page_display/{SLUG}.yaml"),
    "quality": (_drop("files", "page_quality", SLUG), f"docs/page_quality/{SLUG}.yaml"),
    "examples": (_drop("files", "content_examples", SLUG), f"docs/content_examples/{SLUG}.yaml"),
    "answers": (_drop("files", "contract_schema/instances", SLUG), f"docs/contract_schema/instances/{SLUG}.yaml"),
    "version": (_drop("versions", SLUG), "docs/page_quality/_common.yaml"),
    "verifier": (_text("verifier", f'("{SLUG}",'), "scripts/verify_engine_parity_gt.py"),
    "input_label": (_drop("v3", SLUG, "input_labels", "amount"), "docs/registry/*.yaml"),
    "field_label": (_drop("v3", SLUG, "field_labels", "gap_hourly"), "docs/registry/*.yaml"),
    "input_example": (_drop("examples", "amount"), "modules/app_generator.py _PLACEHOLDERS"),
    "notice": (_drop("code", SLUG, "notice"), "docs/calculator_code.yaml"),
    "footer": (_drop("code", SLUG, "footer"), "docs/calculator_code.yaml"),
    "evidence": (_drop("code", SLUG, "evidence"), "docs/calculator_code.yaml"),
    "no_formula": (_drop("code", SLUG, "no_formula"), "docs/calculator_code.yaml"),
    "no_answers": (lambda d: d["files"]["contract_schema/instances"][SLUG].update(test_cases=[]),
                   f"docs/contract_schema/instances/{SLUG}.yaml"),
    "empty_display": (lambda d: d["files"]["page_display"].update({SLUG: {}}), f"docs/page_display/{SLUG}.yaml"),
    "empty_inputs": (lambda d: d["rows"][SLUG].update(input_schema="null"), "config/ci_dryrun_calculators.json"),
    "baseline": (_drop("baseline", f"{SLUG}/index.html"), ".github/deploy_freeze_baseline.json"),
    "writer": (_drop("providers", SLUG), "docs/calculator_code.yaml"),
    "page": (_drop("pages", SLUG), f"data/workspace/_site/{SLUG}/"),
    "home": (_text("home", f"{SLUG}/"), "data/workspace/_site/index.html"),
    "sitemap": (_text("sitemap", f"/{SLUG}/"), "data/workspace/_site/sitemap.xml"),
    "related": (_drop("v3", "severance-pay"), "related_slugs"),
    "legal": (_drop("legal", "minimum_wage_act_5"), "docs/legal_master/*.yaml"),
    "watch": (_unwatch, "docs/law_watch.yaml"),
}


@pytest.mark.parametrize("name", CASES)
def test_each_missing_registration_is_reported(name, data):
    change, where = CASES[name]
    broken = copy.deepcopy(data)
    change(broken)
    assert SLUG in CR.all_slugs(broken)
    assert where in {w for w, _ in _missing(SLUG, broken)}


@pytest.mark.parametrize("slug", ["unemployment-benefit", "annual-leave-allowance", "freelancer-tax-3p3"])
def test_unused_old_formula_still_needs_evidence(slug, data):
    """DB에 옛 식이 남아 있으면 식이 있는 계산기처럼 보인다."""
    broken = copy.deepcopy(data)
    broken["code"][slug].pop("evidence")
    assert any("evidence" in t for _, t in _missing(slug, broken))


def test_missing_compute_code_and_trial_inputs_are_reported(data, monkeypatch):
    from modules import app_generator as AG, review_center as RC
    monkeypatch.setattr(AG, "_wage_convert_js", lambda entry: (_ for _ in ()).throw(ValueError("없음")))
    assert "modules/app_generator.py _compute_js" in {w for w, _ in _missing(SLUG, data, run=True)}
    monkeypatch.undo()
    monkeypatch.setattr(RC, "CODE_BASED_SMOKE_INPUTS", {})
    assert any("smoke_inputs" in t for _, t in _missing(SLUG, data, run=True))


def test_report_lists_laws_that_are_not_watched(data):
    rows = [t for level, w, t in CR.check("real-estate-brokerage-fee", data, False)
            if level == CR.CHECK and w == "docs/law_watch.yaml"]
    assert rows and "공인중개사법 시행령" in rows[0]


# ── 등록 파일 ───────────────────────────────────────────────

@pytest.mark.parametrize("text", [
    "", "a: null", "a: {notise: x}", "a: {no_formula: true}", "a: {evidence: {formula_accuracy: x}}",
    "a: {writer_examples: {inputs: [{x: 1}]}}", "a: {writer_examples: [1]}", "a: {smoke_inputs: 3}", "a: {notice: 3}",
    "a: {evidence: {formula_accuracy: '', rate_constant: ''}}", "a: {smoke_inputs: {d: 2026-07-06}}",
    "a: {notice: x}\na: {footer: y}"])
def test_wrong_registration_file_stops(tmp_path, text):
    p = tmp_path / "code.yaml"
    p.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        calculator_code.load(p)


def test_declared_example_does_not_replace_a_written_function():
    written = {s for s, f in EB.PROVIDERS.items() if f is not EB._provide_declared}
    assert written.isdisjoint(calculator_code.values("writer_examples"))
    assert set(EB.PROVIDERS) == written | set(calculator_code.values("writer_examples"))


def test_links_to_published_calculators_are_not_called_made_up():
    page = "".join(f'<a href="/calculator/{s}">x</a>' for s in load_registry_v3())
    assert PUB._count_hallucinated_calc_links(page) == []
    assert PUB._count_hallucinated_calc_links('<a href="/calculator/no-such-page">x</a>') == ["no-such-page"]


# ── 연도 표기 ───────────────────────────────────────────────

def test_year_shown_as_a_number_is_blocked():
    from tests.test_ap83_page_quality import _check, _site
    files = _site(SLUG)
    bad = {**files, "script.js": files["script.js"].replace("out._year = String(YEAR);", "out._year = YEAR;")}
    assert bad != files
    found = [p["message"] for p in _check(SLUG, bad)["problems"]]
    assert any("2,027년" in m for m in found), found
    assert not any("쉼표" in p["message"] for p in _check(SLUG)["problems"])


@pytest.mark.parametrize("text,bad", [("2,027년 최저임금", True), ("12,027년", False), ("2027년", False), ("2,027 년", True),
                                      ("2,027학년도", True),
                                      ("2,027원", False), ("30년", False)])
def test_comma_year_pattern(text, bad):
    assert bool(PQ._COMMA_YEAR.search(text)) is bad
