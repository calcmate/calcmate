# -*- coding: utf-8 -*-
"""AP-8.8 본문 예시 검증 1단계의 합격 시험 (CQ-20 설계 6절).

2026년 본문과 예시 파일을 고정해 둔 사본(tests/fixtures/content_examples)으로 검사기를 시험한다.
운영 페이지로 시험하지 않는 이유: 1단계는 본문 변경을 막지 않는다.
"""
import copy
import re
from datetime import date
from pathlib import Path

import pytest
import yaml

from modules import content_examples as CE
from modules import engine_parity as EP
from modules.app_generator import generate_js
from modules.registry_loader import invalidate, load_registry

FIX = Path(__file__).parent / "fixtures" / "content_examples"
SLUGS = ("four-insurances", "unemployment-benefit")
Y2026, Y2027 = "2026-12-14", "2027-01-01"


def _build(slug, as_of):
    mp = pytest.MonkeyPatch()
    mp.setenv("CALCMATE_RATE_AS_OF", as_of)
    invalidate()
    try:
        entry = copy.deepcopy(load_registry()[slug])
        return generate_js(entry, {}), entry
    finally:
        mp.undo()
        invalidate()


@pytest.fixture(scope="module")
def pages():
    return {s: {"html": (FIX / f"{s}.html").read_text(encoding="utf-8"),
                "spec": yaml.safe_load((FIX / f"{s}.yaml").read_text(encoding="utf-8")),
                Y2026: _build(s, Y2026), Y2027: _build(s, Y2027)} for s in SLUGS}


@pytest.fixture(autouse=True)
def cached_node(monkeypatch):
    """같은 스크립트와 입력은 Node를 한 번만 실행한다(숫자를 하나씩 바꾸는 시험이 오래 걸리지 않게)."""
    monkeypatch.setattr(EP, "_run_node_cases", _cached)


_REAL, _CACHE = EP._run_node_cases, {}


def _cached(js, inputs, keep_private=False):
    key = (hash(js), repr(inputs), keep_private)
    if key not in _CACHE:
        _CACHE[key] = _REAL(js, inputs, keep_private=keep_private)
    return copy.deepcopy(_CACHE[key])


def check(page, slug, html=None, spec=None, js=None, year=Y2026):
    script, entry = page[year]
    return CE.check_page(slug, page["html"] if html is None else html, script if js is None else js,
                         page["spec"] if spec is None else spec, entry, date.fromisoformat(year))


def kinds(report):
    return " / ".join(p["kind"] for p in report["problems"])


def _example_spans(html, spec):
    """예시 파일이 맡은 제목과 그 아래 글의 위치(태그 제외)."""
    spans = []
    for ex in spec["examples"]:
        start = html.index(ex["where"])
        ends = [m.start() for m in re.finditer(r"<h[1-6]|</section>|<div class=\"sm-faq-item\"", html[start:])]
        spans.append((start + len(ex["where"]), start + min(ends)))
    return spans


def _numbers(html, spec):
    for a, b in _example_spans(html, spec):
        for m in re.finditer(r"<[^>]*>|\d[\d,]*(?:\.\d+)?", html[a:b]):
            if not m.group().startswith("<"):
                yield a + m.start(), a + m.end()


# 1. 올바른 본문이 모두 통과한다
@pytest.mark.parametrize("slug", SLUGS)
def test_correct_page_passes(pages, slug):
    report = check(pages[slug], slug)
    assert report["status"] == CE.PASS, report["problems"]
    assert report["examples"] == len(pages[slug]["spec"]["examples"])


# 2. 예시 안의 숫자를 하나씩 바꾸면 전부 막힌다
@pytest.mark.parametrize("slug", SLUGS)
def test_every_changed_number_is_caught(pages, slug):
    page = pages[slug]
    html, tried, missed = page["html"], 0, []
    for a, b in _numbers(html, page["spec"]):
        for pos in (a, b - 1):                                   # 첫 자리와 끝자리
            wrong = html[:pos] + str((int(html[pos]) + 1) % 10) + html[pos + 1:]
            tried += 1
            if check(page, slug, html=wrong)["status"] != CE.BLOCK:
                missed.append(html[max(0, a - 20):b + 10])
        for extra in (html[:a] + "1" + html[a:], html[:b] + "0" + html[b:], html[:a] + "9 " + html[a:]):
            tried += 1
            if check(page, slug, html=extra)["status"] != CE.BLOCK:
                missed.append("덧붙임: " + html[max(0, a - 20):b + 10])
    assert tried > 100
    assert missed == []


# 3. 두 항목의 금액을 서로 바꾸면 막힌다
def test_swapped_amounts_are_caught(pages):
    page = pages["four-insurances"]
    html = page["html"].replace("142,500원", "@", 1).replace("= 107,850원", "= 142,500원", 1).replace("@", "107,850원", 1)
    assert sorted(re.findall(r"\d", html)) == sorted(re.findall(r"\d", page["html"]))
    assert check(page, "four-insurances", html=html)["status"] == CE.BLOCK


# 4. 문장 삭제, 예시 중복, 실행 실패, 빈 파일은 통과하지 않는다
def test_deleted_or_replaced_sentence(pages):
    page = pages["four-insurances"]
    line = "장기요양 = 107,850 × 13.14% = 14,171.49 → 14,170원 (10원 미만 버림)"
    assert line in page["html"]
    assert "본문에 없음" in kinds(check(page, "four-insurances", html=page["html"].replace(line, "")))
    # 전환 예행연습에서 실제로 난 실수
    report = check(page, "four-insurances", html=page["html"].replace(line, "장기요양 = 변경 없음"))
    assert report["status"] == CE.BLOCK
    assert report["problems"][0]["expected"] == line
    assert report["problems"][0]["found"] == "장기요양 = 변경 없음"


@pytest.mark.parametrize("slug", SLUGS)
def test_duplicated_example_or_sentence(pages, slug):
    page = pages[slug]
    html = page["html"]
    block = html[html.index("<h3>예시 1"):html.index("<h3>예시 2")]
    assert "제목이 2개" in kinds(check(page, slug, html=html.replace(block, block + block)))
    assert "예시 파일에 없는 예시" in kinds(check(page, slug, html=html.replace(block, block + "<h3>예시 9 — 월급</h3><p>글</p>")))
    line = html[html.index("<p>", html.index("<h3>예시 1")) + 3:html.index("<br>")]
    assert "2번 나옴" in kinds(check(page, slug, html=html.replace(line, line + "<br>" + line, 1)))


def test_missing_example(pages):
    page = pages["four-insurances"]
    html = page["html"]
    gone = html.replace(html[html.index("<h3>예시 3"):html.index("</section>")], "")
    assert "제목이 0개" in kinds(check(page, "four-insurances", html=gone))
    assert check(page, "four-insurances", html="")["status"] == CE.BLOCK


@pytest.mark.parametrize("js", ["", "throw new Error('x')", "window.computeResult = function () { return null; };",
                                "window.computeResult = function () { throw new Error('x'); };",
                                "window.computeResult = function () { return {total: NaN}; };"])
def test_calculator_failure(pages, js):
    assert check(pages["four-insurances"], "four-insurances", js=js)["status"] == CE.BLOCK


@pytest.mark.parametrize("text", ["", "[]", "slug: other", "slug: four-insurances", "slug: four-insurances\nexamples: []",
                                  "slug: [", "slug: four-insurances\nexamples: [{id: a}]"])
def test_empty_or_broken_spec(pages, tmp_path, text):
    (tmp_path / "four-insurances.yaml").write_text(text, encoding="utf-8")
    page = pages["four-insurances"]
    report = CE.check_calculator("four-insurances", page["html"], page[Y2026][0], Y2026, spec_dir=tmp_path)
    assert report["status"] == CE.BLOCK


def test_missing_spec_is_reported_not_passed(tmp_path):
    assert CE.check_calculator("four-insurances", "", "", Y2026, spec_dir=tmp_path)["status"] == CE.NO_SPEC


# 5. 2026년 본문을 2027년 계산기로 검사하면 요율이 바뀐 예시가 막힌다
def test_last_years_page_with_new_rates(pages):
    report = check(pages["four-insurances"], "four-insurances", year=Y2027)
    assert {p["example"] for p in report["problems"]} == {"ex1", "ex2", "ex3", "faq-max"}
    report = check(pages["unemployment-benefit"], "unemployment-benefit", year=Y2027)
    assert {"ex1", "ex2"} <= {p["example"] for p in report["problems"]}
    # 2027년 상한은 고정 금액이 아니라 최저임금 비율이다(대통령령 제37052호). 옛 고정 금액을 찾는 예시는 막혀야 한다.
    assert "daily_max 값이 없음" in " / ".join(p["kind"] for p in report["problems"] if p["example"] == "ex2")


# 6. 별도 에이전트의 검토에서 나온, 숫자는 맞지만 뜻이 틀린 본문
@pytest.mark.parametrize("slug, old, new", [
    ("unemployment-benefit", "인정되지 않습니다", "인정됩니다"),
    ("unemployment-benefit", "그 이전 기간은 빠집니다", "그 이전 기간은 합산됩니다"),
    ("unemployment-benefit", "제41조).</p>", "제41조). 피보험단위기간 180일 미만이어도 됩니다.</p>"),
    ("four-insurances", "두 배 이상", "열 배 이상"),
    ("four-insurances", "상한이 있어", "하한이 있어"),
    ("four-insurances", "월급이 상한을 초과해도", "월급이 하한을 초과해도"),
    ("four-insurances", "총 공제액 291,520원", "사업주 총 공제액 291,520원"),
    ("four-insurances", "총 공제액 291,520원", "총 공제액 291,520원이 아닙니다"),
    ("four-insurances", "총 공제액 291,520원", "<del>총 공제액 291,520원</del>"),
    ("four-insurances", "총 공제액 291,520원", "총 공제액 291,520원, 약 삼십만 원"),
    ("four-insurances", "<h3>예시 2", "<section><p>총 공제액 999,999원</p></section><h3>예시 2"),
    ("four-insurances", "<h3>예시 2", "<button>총 공제액 999,999원</button><h3>예시 2"),
])
def test_wrong_words_are_caught(pages, slug, old, new):
    html = pages[slug]["html"]
    assert old in html
    assert check(pages[slug], slug, html=html.replace(old, new, 1))["status"] == CE.BLOCK


# 예시 파일 자체의 실수
def _edit(spec, **changes):
    spec = copy.deepcopy(spec)
    spec["examples"][0].update(changes)
    return spec


@pytest.mark.parametrize("change, message", [
    ({"lines": ["총 공제액 291,520원"]}, "문장 틀에 출처 없는 숫자"),
    ({"lines": ["총 공제액 {totl|n}원"]}, "모르는 이름"),
    ({"lines": ["총 공제액 {total|만}만 원"]}, "정확히 적을 수 없음"),
    ({"lines": ["총 공제액 {total}원"]}, "모르는 표시 형식"),
    ({"lines": []}, "inputs나 lines가 없음"),
    ({"explained": [{"text": "291,520", "reason": "합계"}]}, "숫자만 적을 수 없음"),
    ({"explained": [{"text": "4대보험"}]}, "이유가 없음"),
    ({"explained": [{"text": "4대보험", "reason": "이름"}, {"text": "10원 미만 버림", "reason": "끝수"},
                    {"text": "12개월", "reason": "기한"}]}, "쓰는 문장 틀이 없음"),
    ({"expect": ["total > monthly_salary"]}, "설명의 조건이 계산 결과와 다름"),
    ({"expect": ["total"]}, "expect를 읽을 수 없음"),
    ({"derived": {"total": "1 + 1"}}, "이름 중복"),
    ({"derived": {"x": "__import__('os')"}}, "계산식 오류"),
    ({"rates": {"np_rate": "insurance_rates.none"}}, "Registry에"),
    ({"extra": 1}, "모르는 항목"),
    ({"valid_until": "2026-12-31"}, "날짜가 아님"),
    ({"valid_until": date(2026, 12, 13)}, "기한이 지난 문장"),
])
def test_bad_spec_is_blocked(pages, change, message):
    page = pages["four-insurances"]
    report = check(page, "four-insurances", spec=_edit(page["spec"], **change))
    assert report["status"] == CE.BLOCK and message in kinds(report)


def test_valid_until_includes_the_last_day(pages):
    page = pages["four-insurances"]
    assert check(page, "four-insurances", spec=_edit(page["spec"], valid_until=date(2026, 12, 14)))["status"] == CE.PASS


def test_rate_changed_without_the_calculator_is_caught_by_expect(pages):
    """Registry와 본문의 요율만 바뀌고 계산기가 옛값이면, 요율로 다시 계산하는 expect가 있어야 막힌다."""
    page = pages["four-insurances"]
    script, entry = page[Y2026]
    entry = copy.deepcopy(entry)
    entry["insurance_rates"]["hi_rate"] = 0.0365
    html = page["html"].replace("3.595%", "3.65%")
    run = lambda spec: CE.check_page("four-insurances", html, script, spec, entry, date.fromisoformat(Y2026))
    assert run(page["spec"])["status"] == CE.PASS                     # 조건이 없으면 통과해 버린다
    report = run(_edit(page["spec"], expect=["monthly_salary * hi_rate == health_insurance"]))
    assert report["status"] == CE.BLOCK and "설명의 조건" in kinds(report)


def test_operating_specs_tie_every_rate_to_the_calculator():
    """요율을 쓰는 운영 예시는 그 요율로 다시 계산하는 조건(expect)을 가져야 한다."""
    for ex in CE.load_spec("four-insurances")["examples"]:
        derived = ex.get("derived") or {}
        text = " ".join(ex["expect"])
        text += "".join(f" {expr}" for name, expr in derived.items() if name in text)
        for name in ex["rates"]:
            if name.endswith("_rate"):
                assert name in text, (ex["id"], name)


def test_not_applicable_needs_reason_and_no_examples(pages):
    page = pages["four-insurances"]
    na = lambda reason, html: check(page, "four-insurances", html=html, spec={"slug": "x", "not_applicable": reason})
    assert na("금액 예시가 없음", "<h2>안내</h2><p>10일</p>")["status"] == CE.NOT_APPLICABLE
    assert na("", "<h2>안내</h2>")["status"] == CE.BLOCK
    assert na("금액 예시가 없음", page["html"])["status"] == CE.BLOCK


def test_detail_value_is_read_by_exact_label():
    out = {"_detail": [{"label": "⑥과세표준", "value": "31,391,308원"}, {"label": "⑤공제", "value": "-4,858,692원"},
                       {"label": "④인적공제", "value": "-1,500,000원 (1명, 본인 포함)"}]}
    assert CE._detail(out, "과세표준") == 31391308 and CE._detail(out, "공제") == -4858692
    for label in ("과세", "인적공제"):
        with pytest.raises(CE.SpecError):
            CE._detail(out, label)


def test_formats():
    f = CE.FORMATS
    assert [f["pct"](0.05), f["pct"](0.03595), f["pct2"](0.139), f["소수"](14171.49), f["소수"](313025.0)] == \
        ["5.0%", "3.595%", "13.90%", "14,171.49", "313,025"]
    assert [f["반올림"](49999.8), f["만"](3000000), f["약만"](2708480)] == ["50,000", "300", "약 271만"]
    with pytest.raises(CE.SpecError):
        f["n"](1.5)


# 보고만 한다: 불일치가 있어도 스크립트는 0으로 끝난다
def test_cli_reports_without_failing(pages, tmp_path, capsys):
    from scripts.check_content_examples import main
    d = tmp_path / "four-insurances"
    d.mkdir()
    (d / "index.html").write_text("<h2>계산 예시</h2><h3>예시 1</h3>", encoding="utf-8")
    (d / "script.js").write_text(pages["four-insurances"][Y2026][0], encoding="utf-8")
    assert main(["--as-of", Y2026, "--site-dir", str(tmp_path)]) == 0
    assert "불일치" in capsys.readouterr().out
