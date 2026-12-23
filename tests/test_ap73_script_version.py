# -*- coding: utf-8 -*-
"""AP-7.3: 스크립트가 바뀐 페이지는 script.js 주소에 버전을 붙여, 옛 스크립트를 저장한 브라우저도 새 계산을 받게 한다."""
import re

import pytest

from modules.site_snapshot import PRODUCTION_SITE_DIR, script_version, with_script_version
from modules.ui_rebuild_check import compare

HTML = '<body><script src="script.js"></script></body>'


def files(js, html=HTML):
    return {"index.html": html, "style.css": "", "script.js": js, "_formula_valid": True}


def src(f):
    return re.search(r'src="(script\.js[^"]*)"', f["index.html"]).group(1)


def test_changed_script_gets_version():
    out = with_script_version(files("new"), files("old"))
    assert src(out) == "script.js?v=" + script_version("new")
    assert out["script.js"] == "new" and out["_formula_valid"] is True


def test_unchanged_or_new_page_is_left_alone():
    assert with_script_version(files("a\nb"), files("a\r\nb")) == files("a\nb")   # 줄바꿈만 다르면 같은 스크립트
    assert with_script_version(files("a"), {}) == files("a")                       # 처음 만드는 페이지


def test_versioned_page_stays_versioned():
    first = with_script_version(files("new"), files("old"))
    assert with_script_version(files("new"), first) == first                        # 다시 만들어도 같은 결과
    assert src(with_script_version(files("newer"), first)) == "script.js?v=" + script_version("newer")


def test_input_is_not_modified_and_odd_input_passes_through():
    given = files("new")
    with_script_version(given, files("old"))
    assert given == files("new")
    for odd in ({}, {"index.html": "<p>script 없음</p>", "script.js": "x"}, None):
        assert with_script_version(odd, files("old")) == odd


def test_deployed_versions_match_their_scripts():
    """공개 페이지에 버전이 있으면 실제 스크립트 내용과 맞아야 한다."""
    pages = sorted(PRODUCTION_SITE_DIR.glob("*/script.js"))
    assert len(pages) >= 15
    for js in pages:
        m = re.search(r'src="script\.js\?v=(\w+)"', (js.parent / "index.html").read_text(encoding="utf-8"))
        if m:
            assert m.group(1) == script_version(js.read_text(encoding="utf-8")), js.parent.name


def test_ui_check_ignores_version_only():
    d = PRODUCTION_SITE_DIR / "four-insurances"
    old = {n: (d / n).read_text(encoding="utf-8") for n in ("index.html", "style.css", "script.js")}
    def ver(v):
        return {**old, "index.html": re.sub(r'src="script\.js[^"]*"', f'src="script.js{v}"', old["index.html"])}
    assert compare(ver("?v=aaaa"), ver("?v=bbbb"))["ok"]
    assert compare(ver(""), ver("?v=bbbb"))["ok"]
    assert not compare(ver(""), {**old, "index.html": old["index.html"].replace('src="script.js', 'src="other.js')})["ok"]


@pytest.mark.parametrize("path", ["scripts/_rebuild_site.py", "modules/calc_webapp_pipeline.py",
                                  "api/services/calculator_service.py"])
def test_every_page_writer_applies_version(path):
    """페이지를 저장하는 세 경로가 모두, 품질 검사 전에 버전을 붙인다."""
    text = (PRODUCTION_SITE_DIR.parents[2] / path).read_text(encoding="utf-8")
    made = [m.start() for m in re.finditer(r"(?:AG|ag)\.generate_calculator\([^)]", text) if text[text.rfind("\n", 0, m.start()):m.start()].strip().startswith("files")]
    assert len(made) == 1
    applied = text.index("files = with_script_version(", made[0] - 60)
    checked = min(text.index(k, made[0]) for k in ("pre_build_qa(", "_gate_ok(c, files") if k in text[made[0]:])
    assert applied < checked
