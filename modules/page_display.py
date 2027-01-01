# -*- coding: utf-8 -*-
"""modules/page_display.py — AP-8.7: 계산기별 표시 정의(docs/page_display/<slug>.yaml)를 읽고 검사한다.

정의가 있는 계산기만 새 페이지 구조(calculator_v3.html)로 만든다. 없으면 None을 돌려주고 생성기는
지금 화면을 그대로 만든다. 정의에는 무엇을 어떤 순서로 보여 줄지만 적는다. 계산식은 적지 않으며
화면의 금액과 요율은 엔진 결과나 Registry에서 가져온다. 형식이 틀리면 PageDisplayError로 빌드를 막는다.
쓰는 법: docs/page_display/README.md
"""
import math
import re
from datetime import date
from pathlib import Path

import yaml

DISPLAY_DIR = Path(__file__).resolve().parent.parent / "docs" / "page_display"
VERSION = 3
KINDS = ("amount", "limit", "plain", "direction", "compare")
FORMATS = ("won", "percent", "number", "abs")
OPS = ("eq", "ne", "lt", "lte", "gt", "gte")
CRITERIA_MARK = "<!-- page:criteria -->"

_TOKEN = re.compile(r"\{([^{}]*)\}")
_NAME = re.compile(r"^(\w+)(?:\|(\w+))?$")
_LITERAL = re.compile(r"\d[\d,.]*\s*(?:%|퍼센트|원|[천만억]\s*원)")
_FAQ_HEADING = re.compile(r"<h[1-6][^>]*>[^<]*(?:FAQ|자주\s*묻는)", re.I)


class PageDisplayError(ValueError):
    """표시 정의가 잘못됨. 이 계산기는 만들지 않는다."""


def load_display(slug, display_dir=None):
    """정의가 있으면 dict, 없으면 None. slug는 파일 이름으로만 쓴다."""
    slug = str(slug or "")
    if not slug or re.search(r"[\\/:]|\.\.", slug):
        return None
    path = Path(display_dir or DISPLAY_DIR) / f"{slug}.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise PageDisplayError(f"{slug}: 표시 정의를 읽지 못함: {e}") from e
    if not isinstance(data, dict):
        raise PageDisplayError(f"{slug}: 표시 정의가 비었거나 형식이 다름")
    return data


class _Check:
    def __init__(self, inputs, outputs):
        self.inputs, self.outputs, self.errors = set(inputs), set(outputs), []

    def err(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def keys(self, obj, where, allowed, required=()):
        if not isinstance(obj, dict):
            self.err(where, "항목: 값 형식이어야 함")
            return {}
        for k in obj:
            if k not in allowed:
                self.err(where, f"모르는 항목 '{k}'")
        for k in required:
            if obj.get(k) in (None, "", [], {}):
                self.err(where, f"'{k}'이(가) 없음")
        return obj

    def items(self, value, where):
        if value is None:
            return []
        if not isinstance(value, list):
            self.err(where, "목록이어야 함")
            return []
        return value

    def field(self, name, where, outputs_only=False):
        """밑줄로 시작하는 이름은 엔진이 화면용으로 주는 값이라 schema에 없다. engine_problems가 확인한다."""
        known = self.outputs if outputs_only else self.outputs | self.inputs
        if not isinstance(name, str) or not (name in known or name.startswith("_")):
            self.err(where, f"없는 값 '{name}'")

    def text(self, value, where, literal=False):
        if not isinstance(value, str) or not value.strip():
            self.err(where, "문구가 비었음")
            return
        for token in _TOKEN.findall(value):
            m = _NAME.match(token)
            if not m:
                self.err(where, f"'{{{token}}}' 형식이 틀림")
                continue
            self.field(m.group(1), where)
            if m.group(2) and m.group(2) not in FORMATS:
                self.err(where, f"모르는 표시 형식 '{m.group(2)}'")
        rest = _TOKEN.sub("", value)
        if "{" in rest or "}" in rest:
            self.err(where, "중괄호의 짝이 맞지 않음")
        if not literal and _LITERAL.search(rest):
            self.err(where, f"금액이나 요율을 직접 적음 '{_LITERAL.search(rest).group(0)}' — 엔진 값을 쓴다")

    def when(self, value, where):
        rules = value if isinstance(value, list) else [value]
        if not rules:
            self.err(where, "조건이 비었음")
        for r in rules:
            r = self.keys(r, where, ("field",) + OPS, ("field",))
            if not r:
                continue
            self.field(r.get("field"), where)
            if sum(op in r for op in OPS) != 1:
                self.err(where, f"비교는 {'/'.join(OPS)} 중 하나만 적는다")


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _check_inputs(c, d, input_schema):
    spec = d.get("inputs")
    if not isinstance(spec, dict):
        c.err("inputs", "입력칸 설명이 없음")
        return
    for k in c.inputs - set(spec):
        c.err("inputs", f"입력칸 '{k}'의 설명이 없음")
    for k, v in spec.items():
        w = f"inputs.{k}"
        if k not in c.inputs:
            c.err(w, "없는 입력칸")
            continue
        v = c.keys(v, w, ("help", "example", "default", "empty_text", "advanced", "decimal"), ("help",))
        kind = str(input_schema[k]).lower()
        if v.get("example") is None and v.get("default") is None and v.get("empty_text") is None:
            c.err(w, "example, default, empty_text 중 하나는 필요함")
        if v.get("advanced") and v.get("default") is None and v.get("empty_text") is None:
            c.err(w, "접어 두는 칸은 default나 empty_text가 필요함")
        for name in ("example", "default"):
            x = v.get(name)
            if x is None:
                continue
            if kind.startswith("select:"):
                options = [p.split("=", 1)[0].strip() for p in str(input_schema[k]).split(":", 1)[1].split(",")]
                if str(x) not in options:
                    c.err(w, f"{name} '{x}'은(는) 선택지에 없음")
            elif "date" in kind:
                try:
                    date.fromisoformat(str(x))
                except ValueError:
                    c.err(w, f"{name}은(는) YYYY-MM-DD여야 함")
            elif "boolean" in kind:
                if x not in (0, 1, True, False):
                    c.err(w, f"{name}은(는) 0이나 1이어야 함")
            elif not _is_number(x):
                c.err(w, f"{name}은(는) 숫자여야 함")


def _check_result(c, d):
    r = c.keys(d.get("result"), "result",
               ("headline", "status", "breakdown", "steps", "premises", "unavailable", "caution", "decimals"),
               ("headline", "premises", "caution"))
    if not r:
        return
    h = c.keys(r.get("headline"), "result.headline",
               ("value", "kind", "label", "period", "note", "conditional", "positive", "negative", "zero"),
               ("value", "kind"))
    shown = {h.get("value")}
    if h:
        c.field(h.get("value"), "result.headline", outputs_only=True)
        kind = h.get("kind")
        if kind not in KINDS:
            c.err("result.headline", f"kind는 {', '.join(KINDS)} 중 하나여야 함")
        for k in (("positive", "negative", "zero") if kind in ("direction", "compare") else ("label",)):
            c.text(h.get(k), f"result.headline.{k}")
        if kind == "compare":
            c.text(h.get("label"), "result.headline.label")
        if kind in ("amount", "limit") and not h.get("period"):
            c.err("result.headline", "period(1회, 1일, 1개월, 총액 등)가 없음")
        if h.get("note") is not None:
            c.text(h["note"], "result.headline.note")
    b = r.get("breakdown")
    if b is not None:
        b = c.keys(b, "result.breakdown", ("sum", "items"), ("items",))
        if not isinstance(b.get("sum"), bool):
            c.err("result.breakdown", "sum(더하면 결론이 되는지)을 true나 false로 적는다")
        for i, it in enumerate(c.items(b.get("items"), "result.breakdown.items")):
            w = f"result.breakdown.items[{i}]"
            it = c.keys(it, w, ("value", "label", "format"), ("value", "label"))
            c.field(it.get("value"), w, outputs_only=True)
            if it.get("format") and it["format"] not in FORMATS:
                c.err(w, f"모르는 표시 형식 '{it['format']}'")
            if it.get("value") in shown:
                c.err(w, f"'{it.get('value')}'이(가) 두 번 나옴")
            shown.add(it.get("value"))
    for k in sorted(c.outputs - shown):
        c.err("result", f"계산 결과 '{k}'이(가) 결론에도 내역에도 없음")
    decimals = r.get("decimals") or {}
    if not isinstance(decimals, dict):
        c.err("result.decimals", "값 이름: 자릿수 형식이어야 함")
        decimals = {}
    for k, n in decimals.items():
        c.field(k, "result.decimals")
        if type(n) is not int or not 0 <= n <= 6:
            c.err("result.decimals", f"'{k}'의 자릿수는 0~6이어야 함")
    for name, need_when in (("status", True), ("steps", False), ("unavailable", True)):
        if name == "steps" and r.get(name) == "engine":   # 엔진의 _detail을 그대로 쓴다
            continue
        for i, it in enumerate(c.items(r.get(name), f"result.{name}")):
            w = f"result.{name}[{i}]"
            it = c.keys(it, w, ("when", "text") + (("label",) if name == "steps" else ()),
                        ("text",) + (("when",) if need_when else ("label",)))
            if it.get("when") is not None:
                c.when(it["when"], w)
            c.text(it.get("text"), w)
    for i, t in enumerate(c.items(r.get("premises"), "result.premises")):
        c.text(t, f"result.premises[{i}]")
    if r.get("caution") is not None:
        c.text(r["caution"], "result.caution")


def _check_link(c, url, where, official=False):
    ok = isinstance(url, str) and re.match(r"https://[^\s\"'<>]+$" if official else r"(https://|/)[^\s\"'<>]*$", url)
    if not ok:
        c.err(where, f"주소가 잘못됨 '{url}'")


def _check_rest(c, d):
    if d.get("compare") is not None:
        cmp_ = c.keys(d["compare"], "compare", ("title", "note", "cases"), ("title", "cases"))
        for i, it in enumerate(c.items(cmp_.get("cases"), "compare.cases")):
            w = f"compare.cases[{i}]"
            it = c.keys(it, w, ("label", "set", "add"), ("label",))
            if not (it.get("set") or it.get("add")):
                c.err(w, "바꿀 조건(set이나 add)이 없음")
            for op in ("set", "add"):
                for k, v in (it.get(op) or {}).items():
                    if k not in c.inputs:
                        c.err(w, f"없는 입력칸 '{k}'")
                    if op == "add" and not _is_number(v):
                        c.err(w, f"add.{k}은(는) 숫자여야 함")
    for i, it in enumerate(c.items(d.get("next"), "next")):
        it = c.keys(it, f"next[{i}]", ("text", "url", "link"), ("text",))
        if it.get("url"):
            _check_link(c, it["url"], f"next[{i}]")
            if not it.get("link"):
                c.err(f"next[{i}]", "링크 이름(link)이 없음")
    basis = c.keys(d.get("basis"), "basis", ("text", "from", "until"))
    if not basis.get("text") and not basis.get("from"):
        c.err("basis", "적용 기준일(from)이나 문구(text)가 없음")
    for k in ("from", "until"):
        if basis.get(k) is not None and not isinstance(basis[k], date):
            c.err("basis", f"{k}은(는) YYYY-MM-DD여야 함")
    if isinstance(basis.get("from"), date) and isinstance(basis.get("until"), date) and basis["until"] < basis["from"]:
        c.err("basis", "until이 from보다 앞섬")
    crit = c.keys(d.get("criteria"), "criteria", ("items", "links", "changes"), ("links",))
    for i, it in enumerate(c.items(crit.get("items"), "criteria.items")):
        w = f"criteria.items[{i}]"
        it = c.keys(it, w, ("label", "registry", "format", "text"), ("label",))
        if bool(it.get("registry")) == bool(it.get("text")):
            c.err(w, "registry와 text 중 하나만 적는다")
        if it.get("text") and _LITERAL.search(str(it["text"])):
            c.err(w, "금액이나 요율을 직접 적음 — registry로 가져온다")
        if it.get("format") and it["format"] not in ("won", "percent", "number"):
            c.err(w, f"모르는 표시 형식 '{it['format']}'")
    for i, it in enumerate(c.items(crit.get("links"), "criteria.links")):
        it = c.keys(it, f"criteria.links[{i}]", ("label", "url"), ("label", "url"))
        _check_link(c, it.get("url"), f"criteria.links[{i}]", official=True)
    for i, t in enumerate(c.items(crit.get("changes"), "criteria.changes")):
        c.text(t, f"criteria.changes[{i}]", literal=True)
    for i, it in enumerate(c.items(d.get("related"), "related")):
        c.keys(it, f"related[{i}]", ("slug", "reason"), ("slug", "reason"))


def validate_display(slug, d, input_schema, output_schema, article=""):
    """형식과 이름을 검사한다. 문제가 있으면 모두 모아 PageDisplayError."""
    c = _Check(input_schema, output_schema)
    c.keys(d, "정의", ("version", "intro", "basis", "inputs", "result", "compare", "next", "criteria", "related"),
           ("version", "intro", "basis", "inputs", "result", "criteria"))
    if d.get("version") != VERSION:
        c.err("version", f"지원하는 틀 버전은 {VERSION}")
    if d.get("intro") is not None:
        c.text(d["intro"], "intro")
    _check_inputs(c, d, input_schema)
    _check_result(c, d)
    _check_rest(c, d)
    if _FAQ_HEADING.search(article or ""):
        c.err("본문", "본문에 FAQ가 있음 — FAQ는 한 곳에만 둔다")
    if (article or "").count(CRITERIA_MARK) > 1:
        c.err("본문", "계산 기준 자리 표시가 두 번 나옴")
    if c.errors:
        raise PageDisplayError(f"{slug}: 표시 정의 오류 {len(c.errors)}건 — " + " / ".join(c.errors))
    return d


def basis_text(basis):
    def ko(v):
        return f"{v.year}년 {v.month}월 {v.day}일"
    parts = []
    if basis.get("from"):
        parts.append(ko(basis["from"]) + (f" ~ {ko(basis['until'])}" if basis.get("until") else "부터"))
    if basis.get("text"):
        parts.append(str(basis["text"]))
    return " · ".join(parts)


def registry_text(entry, item):
    """criteria.items의 registry 경로(점으로 구분, 목록은 번호)를 값으로 바꾼다. 없으면 PageDisplayError."""
    value = entry
    for part in str(item["registry"]).split("."):
        try:
            # 소득 유형처럼 숫자를 이름으로 쓴 표는 정수로 찾는다
            by_index = isinstance(value, list) or (part.isdigit() and part not in value)
            value = value[int(part)] if by_index else value[part]
        except (KeyError, IndexError, TypeError, ValueError):
            raise PageDisplayError(f"criteria: Registry에 '{item['registry']}'이(가) 없음") from None
    fmt = item.get("format")
    if not fmt:
        if isinstance(value, (dict, list)) or value is None:
            raise PageDisplayError(f"criteria: '{item['registry']}'은(는) 한 개의 값이 아님")
        return str(value)
    if not _is_number(value):
        raise PageDisplayError(f"criteria: '{item['registry']}'이(가) 숫자가 아님")
    if fmt == "percent":
        return f"{round(value * 100, 6):g}%"
    return f"{value:,}" + ("원" if fmt == "won" else "")


def client_config(d, basis):
    """script.js로 보내는 부분만 고른다."""
    return {
        "version": VERSION, "basis": basis,
        "inputs": {k: {n: (str(v[n]) if isinstance(v[n], date) else v[n])
                       for n in ("example", "default", "empty_text", "advanced") if v.get(n) is not None}
                   for k, v in d["inputs"].items()},
        "result": d["result"], "compare": d.get("compare"),
    }


# ── 엔진을 실행해 확인 ───────────────────────────────────────────
def _holds(when, values):
    def one(r):
        op = next(o for o in OPS if o in r)
        a, b = values.get(r["field"]), r[op]
        if op in ("eq", "ne"):
            return (a == b) == (op == "eq")
        return _is_number(a) and {"lt": a < b, "lte": a <= b, "gt": a > b, "gte": a >= b}[op]
    return all(one(r) for r in (when if isinstance(when, list) else [when]))


def _shown(value, digits):
    """화면과 같은 반올림(.5는 올림)."""
    return math.floor(value * 10 ** digits + 0.5) / 10 ** digits


def example_inputs(d, input_schema):
    out = {}
    for k, kind in input_schema.items():
        v = d["inputs"][k]
        x = v.get("example") if v.get("example") is not None else v.get("default")
        is_date = "date" in str(kind).lower() and not str(kind).lower().startswith("select:")
        out[k] = ("" if x is None else str(x)) if is_date else float(x or 0)
    return out


def engine_problems(d, input_schema, js_text):
    """예시 입력으로 엔진을 실행해 확인한다. 문제 목록(없으면 빈 목록).
    예시가 정상 결과를 내는지, 내역의 합이 결론과 같은지, 문구에 쓴 값이 있는지, 비교 결과가 서로 다른지."""
    from modules.engine_parity import _run_node_cases
    base = example_inputs(d, input_schema)
    cases = [base]
    for case in ((d.get("compare") or {}).get("cases") or []):
        x = dict(base)
        x.update({k: float(v) if _is_number(v) else v for k, v in (case.get("set") or {}).items()})
        for k, v in (case.get("add") or {}).items():
            x[k] += v
        cases.append(x)
    results = _run_node_cases(js_text, cases, keep_private=True)
    first = results[0].get("out") if results[0].get("ok") else None
    if not isinstance(first, dict) or first.get("_error"):
        return ["예시 입력으로 결과가 나오지 않음"]
    problems, r, values = [], d["result"], {**base, **first}
    head = r["headline"]["value"]
    for rule in r.get("unavailable") or []:
        if _holds(rule["when"], values):
            problems.append("예시 입력이 '계산할 수 없음'으로 나옴")
    items = (r.get("breakdown") or {}).get("items") or []
    texts = list(r["premises"]) + [s["text"] for s in r.get("status") or [] if _holds(s["when"], values)]
    if isinstance(r.get("steps"), list):
        texts += [s["text"] for s in r["steps"] if not s.get("when") or _holds(s["when"], values)]
    used = [i["value"] for i in items] + [_NAME.match(t).group(1) for x in texts for t in _TOKEN.findall(x)]
    for name in sorted({n for n in used if values.get(n) is None}):
        problems.append(f"엔진이 '{name}' 값을 주지 않음")
    if (r.get("breakdown") or {}).get("sum") and not problems:
        total = sum(first[i["value"]] for i in items)
        if abs(total - first[head]) > 1e-6:
            problems.append(f"내역의 합 {total:g}이(가) 결론 {first[head]:g}과 다름")
        n = r.get("decimals") or {}      # 화면에 보이는 숫자끼리 더해도 맞아야 한다
        if abs(sum(_shown(first[i["value"]], n.get(i["value"], 0)) for i in items)
               - _shown(first[head], n.get(head, 0))) > 1e-6:
            problems.append("화면에 보이는 내역의 합이 결론과 다름 — decimals를 정한다")
    if len(cases) > 1:
        got = [x["out"].get(head) for x in results[1:] if x.get("ok") and isinstance(x.get("out"), dict)]
        if not any(v is not None and v != first.get(head) for v in got):
            problems.append("비교 조건을 바꿔도 결과가 달라지지 않음")
    return problems
