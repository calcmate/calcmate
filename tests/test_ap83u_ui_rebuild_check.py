# -*- coding: utf-8 -*-
"""AP-8.3-U: 화면만 다시 만들었는지 확인하는 검사.

배포된 실제 페이지에 오류를 일부러 넣어 막는지, 화면만 바꾼 경우와 정상 페이지를 막지 않는지 본다.
운영 DB와 운영 _site에는 쓰지 않는다.
"""
import importlib.util
import re
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import deployed_in
from modules.ui_rebuild_check import FILES, PROTECTED_FUNCTIONS, compare, signature

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
SLUGS = sorted(d.name for d in SITE.iterdir() if (d / "script.js").is_file())
FOUR = "four-insurances"
NP_RATE = "* 47500 /" if deployed_in(2026) else "* 50000 /"   # 배포본의 국민연금 요율


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def page(slug=FOUR):
    return {n: (SITE / slug / n).read_bytes().decode("utf-8").replace("\r\n", "\n")
            for n in FILES if (SITE / slug / n).is_file()}


def edit(files, name, old, new):
    assert old in files[name], f"시험할 내용이 페이지에 없음: {old}"
    return {**files, name: files[name].replace(old, new, 1)}


def edit_engine(files, old, new):
    js = files["script.js"]
    at = js.index("window.computeResult = function")
    assert old in js[at:], f"시험할 계산 코드가 없음: {old}"
    return {**files, "script.js": js[:at] + js[at:].replace(old, new, 1)}


def swap(files, a, b):
    html = files["index.html"]
    assert a in html and b in html and a != b
    return {**files, "index.html": html.replace(a, "\0", 1).replace(b, a, 1).replace("\0", b, 1)}


# ── 정상 페이지와 화면만 바꾼 경우는 통과 ─────────────────────────────

@pytest.mark.parametrize("slug", SLUGS)
def test_same_page_passes(slug):
    assert compare(page(slug), page(slug)) == {"ok": True, "blocked": [], "review": [], "error": None}


@pytest.mark.parametrize("slug", SLUGS)
def test_ui_only_changes_pass(slug):
    old = page(slug)
    new = {**old, "style.css": (old.get("style.css") or "") + "\n.sm-card{padding:20px}"}
    new["index.html"] = new["index.html"].replace("<body", '<body data-ui="2"', 1)
    new["index.html"] = re.sub(r"<section class=\"", '<section class="new-look ', new["index.html"])
    r = compare(old, new)
    assert r["ok"] and not r["review"], r


def test_wrapper_and_section_order_pass():
    old = page()
    html = old["index.html"]
    blocks = re.findall(r"<section.*?</section>", html, re.S)
    a, b = blocks[-1], blocks[-2]
    new = swap(old, a, b)
    new["index.html"] = new["index.html"].replace(a, f'<div class="grid">{a}</div>', 1)
    assert compare(old, new)["ok"]


def test_css_alignment_change_passes():
    old = page()
    new = edit(old, "style.css", "justify-content:space-between", "justify-content:flex-start")
    assert compare(old, new) == {"ok": True, "blocked": [], "review": [], "error": None}


def test_line_endings_do_not_matter():
    old = page()
    assert compare(old, {k: v.replace("\n", "\r\n") for k, v in old.items()})["ok"]


def test_shared_behavior_change_passes_with_review():
    old = page()
    r = compare(old, edit(old, "script.js", "function revealResult(", "function revealResult(/* x */"))
    assert r["ok"] and r["review"] == ["revealResult"]


# ── 일부러 넣은 오류는 차단 ───────────────────────────────────────────

ENGINE_ERRORS = {
    "식 안의 요율": (NP_RATE, "* 45000 /"),
    "이름 있는 상한": ("NP_MAX = 6590000", "NP_MAX = 6370000"),
    "내림을 올림으로": ("Math.floor", "Math.ceil"),
}


@pytest.mark.parametrize("name", ENGINE_ERRORS)
def test_engine_change_blocked(name):
    old = page()
    assert compare(old, edit_engine(old, *ENGINE_ERRORS[name]))["blocked"] == ["계산 코드"]


@pytest.mark.parametrize("slug", SLUGS)
def test_every_number_in_every_engine_is_protected(slug):
    """계산 코드의 숫자를 하나씩 바꾸면 모두 막힌다."""
    old = page(slug)
    js = old["script.js"]
    at = js.index("window.computeResult = function")
    base, _ = signature(old)
    numbers = list(re.finditer(r"\d+", js[at:]))
    assert numbers
    missed = []
    for m in numbers:
        s, e = at + m.start(), at + m.end()
        changed = js[:s] + str(int(m.group()) + 1) + js[e:]
        if changed[changed.index("window.computeResult = function"):] == base["계산 코드"]:
            missed.append(m.group())
    assert not missed
    # 비교 함수 전체로도 처음·가운데·끝을 확인한다.
    for m in (numbers[0], numbers[len(numbers) // 2], numbers[-1]):
        s, e = at + m.start(), at + m.end()
        new = {**old, "script.js": js[:s] + str(int(m.group()) + 1) + js[e:]}
        assert compare(old, new)["blocked"] == ["계산 코드"]


@pytest.mark.parametrize("fn", PROTECTED_FUNCTIONS)
def test_number_handling_functions_blocked(fn):
    old = page()
    r = compare(old, edit(old, "script.js", f"function {fn}(", f"function {fn}(/* x */"))
    assert r["blocked"] == ["숫자를 다루는 공통 함수"]


def test_rounding_and_nested_function_blocked():
    old = page()
    r = compare(old, edit(old, "script.js", "var rounded = Math.round(shifted)", "var rounded = Math.floor(shifted)"))
    assert r["blocked"] == ["숫자를 다루는 공통 함수"]
    r = compare(old, edit(old, "script.js", "function step(", "function step(/* x */"))
    assert r["blocked"] == ["숫자를 다루는 공통 함수"], "countUp 안쪽 함수도 보호한다"


def test_text_number_changes_blocked():
    """구역 안 글의 숫자를 하나씩 바꾸면 모두 막힌다."""
    old = page()
    html = old["index.html"]
    articles = list(re.finditer(r"<article.*?</article>|<section[^>]*article.*?</section>", html, re.S))
    assert articles
    spots = [(a.start() + m.start(), a.start() + m.end()) for a in articles
             for m in re.finditer(r"\d[\d,.]*\d|\d", a.group())
             if a.group().rfind("<", 0, m.start()) <= a.group().rfind(">", 0, m.start())]
    assert len(spots) > 20
    for s, e in spots:
        r = compare(old, {**old, "index.html": html[:s] + "999999" + html[e:]})
        assert r["blocked"] == ["글"], html[s:e]


def test_swapped_numbers_blocked():
    """두 항목의 숫자를 맞바꾸면 글자 모음은 같지만 막는다."""
    old = page()
    cells = [c for c in re.findall(r"<td[^>]*>[^<]*\d[^<]*</td>", old["index.html"])]
    a, b = cells[0], next(c for c in cells if c != cells[0])
    assert compare(old, swap(old, a, b))["blocked"] == ["글"]


def test_page_parts_blocked():
    old = page()
    html = old["index.html"]
    field = re.search(r"<input[^>]*>", html).group()
    ld = re.search(r'<script type="application/ld\+json">', html).group()
    cases = {
        "입력칸": edit(old, "index.html", field, ""),
        "페이지 설정": edit(old, "index.html", '"show_notice": true', '"show_notice": false'),
        "링크": edit(old, "index.html", 'href="../unemployment-benefit/"', 'href="../bmi-calculator/"'),
        "검색 정보": edit(old, "index.html", ld, ld + " "),
        "페이지 안 스크립트": edit(old, "index.html", "</body>", "<script>window.x=1</script></body>"),
        "CSS로 넣은 글자": {**old, "style.css": old["style.css"] + '.x:after{content:"3%"}'},
    }
    # 공백만 다른 구조화 데이터는 같은 것으로 본다.
    assert compare(old, cases.pop("검색 정보"))["ok"]
    cases["검색 정보"] = edit(old, "index.html", '"@type": "FAQPage"', '"@type": "WebPage"')
    for name, new in cases.items():
        assert name in compare(old, new)["blocked"], name


def test_unreadable_page_blocked():
    old = page()
    for new in ({}, {**old, "index.html": ""}, {**old, "script.js": "// 계산 없음"},
                {**old, "index.html": old["index.html"].replace("</section>", "")},
                edit(old, "index.html", "window.SM_CONFIG = {", "window.SM_CONFIG = {,")):
        r = compare(old, new)
        assert not r["ok"] and r["error"].startswith("새 페이지")
    assert compare({}, old)["error"].startswith("이전 페이지")


# ── 재빌드 연결 ───────────────────────────────────────────────────────

class _Repo:
    updates = []

    def get_all(self):
        return [{"id": "1", "slug": FOUR}]

    def update(self, *a):
        self.updates.append(a)


class _NoSitePages:
    @staticmethod
    def generate_all(cfg):
        raise AssertionError("화면만 재빌드는 공통 페이지를 만들지 않는다")


def _rebuild(tmp_path, new, prev=True, **kw):
    if prev:
        (tmp_path / FOUR).mkdir()
        for n, text in page().items():
            (tmp_path / FOUR / n).write_text(text, encoding="utf-8", newline="\n")

    class AG:
        @staticmethod
        def generate_calculator(c, cfg):
            return new
    _Repo.updates = []
    return _load("_rebuild_site").main(cfg={}, repo=_Repo(), site_dir=tmp_path, ag=AG, sg=_NoSitePages, ui_only=True, **kw)


def test_rebuild_writes_ui_change_without_db_update(tmp_path):
    css = page()["style.css"] + "\n.x{}"
    new = {**page(), "style.css": css}
    r = _rebuild(tmp_path, new)
    assert not r["gate_blocked"] and not r["errors"] and not _Repo.updates
    assert (tmp_path / FOUR / "style.css").read_text(encoding="utf-8") == css


def test_rebuild_keeps_previous_page_when_calculation_changes(tmp_path):
    r = _rebuild(tmp_path, edit_engine(page(), NP_RATE, "* 45000 /"))
    assert r["gate_blocked"][0]["reason"] == "계산 코드"
    assert NP_RATE in (tmp_path / FOUR / "script.js").read_text(encoding="utf-8")


def test_rebuild_blocks_without_previous_page(tmp_path):
    assert _rebuild(tmp_path, page(), prev=False)["gate_blocked"]
    assert not (tmp_path / FOUR).exists()


def test_rebuild_still_runs_existing_gate(tmp_path):
    r = _rebuild(tmp_path, page(), gate=lambda *a: (False, [8]))
    assert r["gate_blocked"] == [{"slug": FOUR, "steps": [8]}]


# ── 커밋 비교 명령 ────────────────────────────────────────────────────

def test_compare_command(tmp_path, capsys):
    cmd = _load("ui_rebuild_check")
    d = tmp_path / cmd.SITE / FOUR
    d.mkdir(parents=True)
    for n, text in page().items():
        (d / n).write_text(text, encoding="utf-8", newline="\n")

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a],
                       cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "base")
    assert cmd.main(["--base", "HEAD"], root=tmp_path) == 0
    assert "변경 없음" in capsys.readouterr().out
    (d / "style.css").write_text(page()["style.css"] + "\n.x{}", encoding="utf-8")
    assert cmd.main(["--base", "HEAD"], root=tmp_path) == 0
    assert "화면만 바뀜" in capsys.readouterr().out
    (d / "script.js").write_text(edit_engine(page(), NP_RATE, "* 45000 /")["script.js"], encoding="utf-8")
    assert cmd.main(["--base", "HEAD"], root=tmp_path) == 1
    assert "계산 코드" in capsys.readouterr().out
    assert cmd.main(["--base", "no-such-ref"], root=tmp_path) == 2
