# -*- coding: utf-8 -*-
"""modules/ui_rebuild_check.py — AP-8.3-U: 화면만 다시 만들었는지 확인하는 비교 검사.

이전 페이지와 새 페이지를 비교해 화면 틀 외의 것이 달라지면 막는다. 읽기만 하는 순수 함수이며
파일·DB·네트워크를 쓰지 않는다. 기존 pre_build_qa와 엔진 비교를 대신하지 않고 함께 쓴다.

막는 것(하나라도 다르면 차단): 계산 코드, 입력·표시 숫자를 다루는 공통 함수, 입력칸, 페이지 설정,
구역별 글(순서 포함), 링크, 검색 정보, 페이지 안 스크립트, CSS로 넣은 글자.
통과하는 것: CSS, 구역의 순서, 태그 구조와 class, 숫자와 무관한 공통 동작.
공통 동작이 바뀌면 통과시키되 review에 함수 이름을 남긴다(사람이나 다른 에이전트가 확인한다).

잡지 못하는 것: CSS나 스크립트로 안내문을 숨기는 변경. 화면 확인으로 본다.
"""
import json
import re
from html.parser import HTMLParser

FILES = ("index.html", "style.css", "script.js")

# 입력을 읽거나 결과 숫자를 바꿔 보여 줄 수 있는 공통 함수. 계산 코드와 똑같이 보호한다.
PROTECTED_FUNCTIONS = (
    "num", "comma", "fmt", "pyRound", "collectInputs", "calculate", "countUp",
    "renderResult", "renderNotices", "renderSteps", "_applyPrimaryDisplay", "_displayValue",
    "_rawValue", "_hasNonFiniteNumericOutput", "_negativeFields", "_accepts", "_rejectedFields",
    "_bmiGrade", "_renderBmiGrade", "_renderBmiWeightRange", "_renderBmiGauge",
    "renderDynamicFaq", "updateArticlePlaceholders",
)
# AP-8.7 새 구조(page_v3.js)의 같은 함수. 옛 화면에는 없어 비교에 영향을 주지 않는다.
PAGE_V3_FUNCTIONS = (
    "digits", "dateText", "parts", "show", "fill", "holds", "pick", "headline", "makeView", "mainHtml",
    "draw", "drawCompare", "snapshot", "setField", "summary", "runCalculate", "plainText", "saveCard",
)
_ENGINE = "window.computeResult = function"
_VOID = {"input", "br", "img", "meta", "link", "hr", "source", "wbr"}
_FIELD_TAGS = {"input", "select", "option", "textarea"}
_TEXT_ATTRS = ("alt", "title", "placeholder", "aria-label")
_CONFIG_RE = re.compile(r"window\.SM_CONFIG\s*=\s*(\{.*\})\s*;?\s*$", re.S)
_FUNC_RE = re.compile(r"(?m)^([ \t]*)(?:async\s+)?function\s+(\w+)\s*\(")


class UiCheckError(ValueError):
    """페이지를 읽을 수 없어 판정하지 못함. 호출하는 쪽은 차단으로 다룬다."""


def _norm(s):
    return " ".join(s.split())


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections, self.outside = [], []
        self.fields, self.links, self.meta, self.scripts = [], [], [], []
        self._section = None
        self._depth = 0
        self._raw = None

    def _add_text(self, text):
        text = _norm(text)
        if text:
            (self.outside if self._section is None else self._section).append(text)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag in ("script", "style"):
            if tag == "script" and a.get("src"):   # 내용에 따라 붙는 버전은 비교하지 않는다(내용은 따로 비교)
                a["src"] = re.sub(r"^script\.js\?v=\w+$", "script.js", a["src"])
            self._raw = (tag, tuple(sorted(a.items())), [])
            return
        if tag == "section":
            if self._depth == 0:
                self._section = []
            self._depth += 1
        if tag in _FIELD_TAGS:
            self.fields.append((tag,) + tuple(sorted((k, v) for k, v in a.items() if k not in ("class", "style"))))
        for k in _TEXT_ATTRS:
            if a.get(k) and tag not in _FIELD_TAGS:
                self._add_text(f"[{k}] {a[k]}")
        if tag == "a":
            self.links.append(a.get("href", ""))
        if tag == "meta" and (a.get("name") != "viewport") or tag == "link" and a.get("rel") != "stylesheet":
            self.meta.append((tag,) + tuple(sorted(a.items())))

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._raw:
            self.scripts.append((self._raw[0], self._raw[1], "".join(self._raw[2]).strip()))
            self._raw = None
        elif tag == "section" and self._depth:
            self._depth -= 1
            if self._depth == 0:
                self.sections.append(tuple(self._section))
                self._section = None

    def handle_data(self, data):
        if self._raw is not None:
            self._raw[2].append(data)
        else:
            self._add_text(data)


def _split_functions(js):
    """가장 바깥 function 선언을 {이름: 본문들}으로 자른다. 안쪽 함수는 바깥 함수의 본문에 남긴다.
    본문은 다음 선언 직전까지라서 함수 사이의 코드도 앞 함수와 함께 비교된다."""
    found = list(_FUNC_RE.finditer(js))
    outer = min((len(m.group(1)) for m in found), default=0)
    found = [m for m in found if len(m.group(1)) == outer]
    out = {}
    for i, m in enumerate(found):
        end = found[i + 1].start() if i + 1 < len(found) else len(js)
        out.setdefault(m.group(2), []).append(js[m.start():end].rstrip())
    return out


def signature(files):
    """화면만 바꿨다면 그대로여야 하는 부분. {항목 이름: 값}과 공통 동작을 돌려준다."""
    html = (files.get("index.html") or "").replace("\r\n", "\n")
    js = (files.get("script.js") or "").replace("\r\n", "\n")
    css = files.get("style.css") or ""
    if not html.strip():
        raise UiCheckError("index.html이 비어 있음")
    at = js.find(_ENGINE)
    if at < 0:
        raise UiCheckError("script.js에서 계산 코드를 찾지 못함")
    page = _Page()
    page.feed(html)
    page.close()
    if page._raw is not None or page._depth:
        raise UiCheckError("닫히지 않은 태그가 있어 페이지를 읽지 못함")

    config, inline, structured = None, [], []
    for tag, attrs, body in page.scripts:
        if tag == "style":
            css += "\n" + body
            continue
        m = _CONFIG_RE.search(body)
        if m:
            try:
                config = json.loads(m.group(1))
            except ValueError as e:
                raise UiCheckError("SM_CONFIG를 읽지 못함") from e
        elif dict(attrs).get("type") == "application/ld+json":
            structured.append(body)
        else:
            inline.append((attrs, body))

    before = js[:at]
    functions = _split_functions(before)
    first = _FUNC_RE.search(before)
    protected = PROTECTED_FUNCTIONS + PAGE_V3_FUNCTIONS
    behavior = {k: v for k, v in functions.items() if k not in protected}
    behavior["(함수 밖)"] = before[:first.start()] if first else before
    return {
        "계산 코드": js[at:],
        "숫자를 다루는 공통 함수": {k: functions.get(k) for k in protected},
        "입력칸": page.fields,
        "페이지 설정": config,
        "글": (sorted(page.sections), page.outside),
        "링크": sorted(page.links),
        "검색 정보": (page.meta, structured),
        "페이지 안 스크립트": inline,
        "CSS로 넣은 글자": sorted(v.strip() for v in re.findall(r"(?<![\w-])content\s*:([^;}]*)", css)
                              if re.search(r"[0-9A-Za-z가-힣]", v)),
    }, behavior


def compare(prev_files, new_files):
    """{"ok", "blocked": [항목], "review": [바뀐 공통 동작], "error"}. 판정할 수 없으면 ok=False."""
    try:
        old, old_behavior = signature(prev_files or {})
    except UiCheckError as e:
        return {"ok": False, "blocked": [], "review": [], "error": f"이전 페이지: {e}"}
    try:
        new, new_behavior = signature(new_files or {})
    except UiCheckError as e:
        return {"ok": False, "blocked": [], "review": [], "error": f"새 페이지: {e}"}
    blocked = [k for k in old if old[k] != new[k]]
    names = sorted(set(old_behavior) | set(new_behavior))
    review = [n for n in names if old_behavior.get(n) != new_behavior.get(n)]
    return {"ok": not blocked, "blocked": blocked, "review": review, "error": None}
