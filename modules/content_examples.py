# -*- coding: utf-8 -*-
"""본문 예시 검증 (AP-8.8, CQ-20 1단계). 본문의 계산 예시를 계산기 결과로 만든 문장과 비교한다.

예시 파일 docs/content_examples/<slug>.yaml 에 입력값과 문장 틀을 적는다. 문장을 계산기 결과로 채워
페이지의 해당 제목 아래에 정확히 한 번 있는지 보고, 틀에 없는 글이나 숫자가 남았는지 본다.
형식과 판정 기준: docs/calculator_factory/CQ-20_본문_예시_검증_설계.md, docs/content_examples/README.md

이 모듈은 판정만 한다. 차단은 부르는 쪽이 한다: 새 구조 페이지의 빌드와 CI(modules/page_quality.py),
예시 파일이 있는 계산기의 본문 저장(content/calculator/writer.py). 그 밖의 옛 페이지는 결과만 알린다.
계산기 자체가 틀렸는지는 보지 않는다(정답 비교가 맡는다).
"""
from __future__ import annotations

import difflib
import math
import os
import re
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

PASS, BLOCK, NOT_APPLICABLE, NO_SPEC = "PASS", "BLOCK", "NOT_APPLICABLE", "NO_SPEC"
SPEC_DIR = Path(__file__).resolve().parent.parent / "docs" / "content_examples"

_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}      # FAQ 질문 버튼(sm-faq-q)도 제목으로 본다
_BREAKS = {"br", "p", "li", "tr", "td", "th", "div", "ul", "ol", "table"}
_NUMBERED = re.compile(r"^예시\s*\d")
_SLOT = re.compile(r"\{([^{}]*)\}")
_COMPARE = re.compile(r"^(.+?)\s*(==|<=|>=|<|>)\s*(.+)$")
_CIRCLED = re.compile(r"^[\u2460-\u2473]\s*")

_EXAMPLE_KEYS = {"id", "where", "given", "inputs", "rates", "detail", "derived", "expect", "lines", "explained",
                 "not_calculated", "valid_until"}


class SpecError(ValueError):
    """예시 파일이 잘못됐다(→ BLOCK)."""


# ── 페이지 읽기 ──────────────────────────────────────────────────────────

class _Page(HTMLParser):
    """제목(FAQ 질문 버튼 포함)마다 그 아래 글을 모은다. section이 바뀌면 끊는다."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.regions = []            # [{"tag", "title", "body"}]
        self._skip = 0
        self._heading = None
        self._open = False
        self._sections = 0           # 제목 아래에서 새로 열린 section 수

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in ("del", "s", "strike"):
            self._add("[취소선]")
        elif tag in _HEADINGS or (tag == "button" and "sm-faq-q" in (dict(attrs).get("class") or "").split()):
            self.regions.append({"tag": tag, "title": "", "body": ""})
            self._heading, self._open, self._sections = tag, True, 0
        elif tag == "section":
            self._sections += 1
        elif tag in _BREAKS:
            self._add("\n")

    def handle_startendtag(self, tag, attrs):
        if tag in _BREAKS:
            self._add("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        elif tag == self._heading:
            self._heading = None
        elif tag == "section" and self._sections:
            self._sections -= 1
        elif tag in ("section", "article"):
            self._open = False
        elif tag in _BREAKS:
            self._add("\n")

    def handle_data(self, data):
        self._add(data)

    def _add(self, text):
        if self._skip or not self._open:
            return
        self.regions[-1]["title" if self._heading else "body"] += text


def read_regions(html: str) -> list:
    page = _Page()
    page.feed(html or "")
    page.close()
    return page.regions


def _norm(text: str) -> str:
    """띄어쓰기와 줄바꿈을 없앤다. 숫자 사이의 빈칸은 남겨 두 숫자가 하나로 붙지 않게 한다."""
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"(?<![\d.,]) | (?![\d.,])", "", text)


def _find(needle: str, hay: str) -> list:
    """needle의 위치. 더 긴 숫자의 일부인 경우(…1142,500원 안의 142,500원)는 세지 않는다."""
    out, at = [], hay.find(needle)
    while needle and at >= 0:
        end = at + len(needle)
        cut_left = needle[0].isdigit() and re.search(r"(\d[.,]?|[-−])$", hay[:at])
        cut_right = needle[-1].isdigit() and re.match(r"[.,]?\d", hay[end:])
        if not cut_left and not cut_right:
            out.append((at, end))
        at = hay.find(needle, at + 1)
    return out


# ── 표시 형식 ────────────────────────────────────────────────────────────

def _exact(value, digits, what):
    rounded = round(value, digits)
    if abs(value - rounded) > 1e-6:
        raise SpecError(f"{value!r}은(는) {what}(으)로 정확히 적을 수 없음")
    return rounded


def _trim(value, digits, least=0):
    text = f"{value:,.{digits}f}"
    whole, _, frac = text.partition(".")
    frac = frac.rstrip("0").ljust(least, "0")
    return whole + ("." + frac if frac else "")


def _rounded_won(value):
    from modules.formula_engine import contract_round
    return f"{contract_round(value):,}"


FORMATS = {
    "n": lambda v: f"{int(_exact(v, 0, '정수')):,}",                                   # 142,500 (정수가 아니면 오류)
    "반올림": _rounded_won,                                                            # 49,999.8 → 50,000
    "소수": lambda v: _trim(_exact(v, 2, "소수 둘째 자리"), 2),                           # 14,171.49
    "만": lambda v: f"{int(_exact(v / 10000, 0, '만 원 단위')):,}",                       # 3000000 → 300
    "약만": lambda v: f"약 {_rounded_won(v / 10000)}만",                               # 2708480 → 약 271만
    "pct": lambda v: _trim(_exact(v * 100, 4, "비율"), 4, 1) + "%",                    # 0.05 → 5.0%
    "날짜": lambda v: "{}년 {}월 {}일".format(*map(int, v.split("-"))),                     # 2026-07-06 → 2026년 7월 6일
    "pct2": lambda v: _trim(_exact(v * 100, 4, "비율"), 4, 2) + "%",                   # 0.139 → 13.90%
}


# ── 예시 파일 ────────────────────────────────────────────────────────────

def load_spec(slug, spec_dir=None):
    """예시 파일을 읽는다. 없으면 None, 읽을 수 없으면 SpecError."""
    import yaml
    path = Path(spec_dir or SPEC_DIR) / f"{slug}.yaml"
    if not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise SpecError(f"예시 파일을 읽을 수 없음: {type(e).__name__}") from None
    if not isinstance(data, dict) or data.get("slug") != slug:
        raise SpecError("예시 파일이 비었거나 slug가 파일 이름과 다름")
    return data


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise SpecError(f"{name}의 값이 숫자가 아님: {value!r}")
    return value


def _calc(expr, names, what):
    from modules.formula_engine import FormulaError, _eval_expr
    try:
        return _number(_eval_expr(expr, names), what)
    except (FormulaError, SyntaxError, TypeError, OverflowError) as e:
        raise SpecError(f"{what} 계산식 오류: {e}") from None


def _rate(entry, path, as_of):
    """Registry 값. '목록@날짜칸.이름'은 그 날짜가 as_of 이전인 마지막 구간에서 읽는다."""
    node = entry
    for part in str(path).split("."):
        key, _, by = part.partition("@")
        if isinstance(node, dict) and key not in node and key.isdigit():
            key = int(key)                          # 소득 유형처럼 숫자를 이름으로 쓴 표
        if isinstance(node, list) and key.isdigit():
            node = node[int(key)] if int(key) < len(node) else None      # 구간표는 몇 번째 줄인지로 찾는다
            continue
        node = node.get(key) if isinstance(node, dict) else None
        if by:
            rows = [r for r in node or [] if date.fromisoformat(str(r[by])) <= as_of]
            node = max(rows, key=lambda r: str(r[by])) if rows else None
    if node is None:
        raise SpecError(f"Registry에 {path} 값이 없음")
    return _number(node, path)


def _detail(output, label):
    """상세 내역(_detail)에서 항목 하나를 읽는다. 순번(①)은 떼고 이름이 정확히 같은 것 하나만 받는다."""
    rows = [d for d in output.get("_detail") or [] if isinstance(d, dict)
            and _CIRCLED.sub("", str(d.get("label", ""))) == label]
    if len(rows) != 1:
        raise SpecError(f"상세 내역에 '{label}' 항목이 {len(rows)}개")
    m = re.fullmatch(r"(-?)([\d,]+)원", str(rows[0].get("value", "")))
    if not m:
        raise SpecError(f"상세 내역 '{label}'의 값이 금액 하나가 아님: {rows[0].get('value')!r}")
    return int(m.group(1) + m.group(2).replace(",", ""))


def _check_shape(spec):
    examples = spec.get("examples")
    if not isinstance(examples, list) or not examples:
        raise SpecError("examples가 비어 있음")
    ids = set()
    for ex in examples:
        if not isinstance(ex, dict) or not ex.get("id") or not str(ex.get("where") or "").strip():
            raise SpecError("예시에 id나 where가 없음")
        if set(ex) - _EXAMPLE_KEYS:
            raise SpecError(f"{ex['id']}: 모르는 항목 {sorted(set(ex) - _EXAMPLE_KEYS)}")
        if ex["id"] in ids:
            raise SpecError(f"id 중복: {ex['id']}")
        ids.add(ex["id"])
        for item in ex.get("explained") or []:
            if not isinstance(item, dict) or not str(item.get("reason") or "").strip():
                raise SpecError(f"{ex['id']}: explained에 이유가 없음")
            if not re.search(r"[^\d\s.,]", str(item.get("text") or "")):
                raise SpecError(f"{ex['id']}: explained에 숫자만 적을 수 없음: {item.get('text')!r}")
        if "valid_until" in ex and type(ex["valid_until"]) is not date:
            raise SpecError(f"{ex['id']}: valid_until이 날짜가 아님: {ex['valid_until']!r}")
        if "not_calculated" in ex:
            if not str(ex["not_calculated"] or "").strip() or ex.get("inputs") or not ex.get("lines"):
                raise SpecError(f"{ex['id']}: not_calculated에는 이유와 lines를 적고 inputs는 두지 않는다")
        elif not ex.get("lines") or not isinstance(ex.get("inputs"), dict) or not ex["inputs"]:
            raise SpecError(f"{ex['id']}: inputs나 lines가 없음")
    return examples


def _inputs(ex):
    given = {k: _number(v, k) for k, v in (ex.get("given") or {}).items()}
    out = {}
    for name, value in ex["inputs"].items():
        out[name] = _calc(value[1:], given, name) if isinstance(value, str) and value.startswith("=") else value
    return given, out


def _names(ex, given, inputs, output, entry, as_of):
    """문장 틀에서 쓸 수 있는 이름과 값. 같은 이름이 두 번 나오면 어느 값인지 알 수 없으므로 오류."""
    names = {}

    def add(items):
        for key, value in items:
            if key in names:
                raise SpecError(f"이름 중복: {key}")
            names[key] = value

    def iso(items):                        # 날짜 계산기의 입력과 결과
        return ((k, v) for k, v in items if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v))

    add(given.items())
    add(iso(inputs.items()))
    add(iso((k, v) for k, v in output.items() if not k.startswith("_")))
    add((k, v) for k, v in inputs.items() if isinstance(v, (int, float)))
    add((k, v) for k, v in output.items() if not k.startswith("_") and isinstance(v, (int, float)))
    add((k, _rate(entry, path, as_of)) for k, path in (ex.get("rates") or {}).items())
    add((k, _detail(output, label)) for k, label in (ex.get("detail") or {}).items())
    for key, expr in (ex.get("derived") or {}).items():
        add([(key, _calc(str(expr), names, key))])
    return names


def _check_expect(ex, names):
    """'상한 적용' 같은 설명이 실제 계산과 맞는지 본다. 맞지 않는 조건을 돌려준다."""
    failed = []
    for text in ex.get("expect") or []:
        m = _COMPARE.match(str(text))
        if not m:
            raise SpecError(f"expect를 읽을 수 없음: {text!r}")
        a, b = (_calc(m.group(i), names, str(text)) for i in (1, 3))
        same = abs(a - b) <= 1e-6
        ok = {"==": same, "<": a < b and not same, ">": a > b and not same,
              "<=": a < b or same, ">=": a > b or same}[m.group(2)]
        if not ok:
            failed.append((str(text), f"{a:,.2f} {m.group(2)} {b:,.2f}"))
    return failed


def _render(template, names, explained):
    """문장 틀을 채운다. 틀에 직접 적은 숫자는 explained에 이유가 있어야 한다."""
    literal, used = _norm(_SLOT.sub("\x00", template)), set()
    for text in sorted(explained, key=len, reverse=True):
        spans = _find(text, literal)
        if spans:
            used.add(text)
            for a, b in reversed(spans):
                literal = literal[:a] + "\x00" + literal[b:]
    if re.search(r"\d", literal):
        raise SpecError(f"문장 틀에 출처 없는 숫자: {template!r}")

    def fill(m):
        name, _, fmt = m.group(1).partition("|")
        if name not in names:
            raise SpecError(f"모르는 이름: {name}")
        if fmt not in FORMATS:
            raise SpecError(f"모르는 표시 형식: {fmt or '(없음)'}")
        if (fmt == "날짜") != isinstance(names[name], str):
            raise SpecError(f"{name}의 값과 표시 형식 '{fmt}'이(가) 맞지 않음")
        return FORMATS[fmt](names[name] if fmt == "날짜" else _number(names[name], name))

    return _SLOT.sub(fill, template), used


# ── 비교 ────────────────────────────────────────────────────────────────

def _closest(sentence, lines):
    want = _norm(sentence)

    def score(line):                       # 같은 말로 시작하는 줄(항목 이름)을 먼저 고른다
        same = len(os.path.commonprefix([_norm(line), want]))
        return same, difflib.SequenceMatcher(None, _norm(line), want).ratio()
    return max(lines, key=score, default="")


def _check_region(ex, region, sentences, used):
    """만든 문장이 제목 아래에 한 번씩 있는지, 틀에 없는 글이나 숫자가 남았는지 본다."""
    problems = []

    def bad(kind, expected="", found=""):
        problems.append({"example": ex["id"], "where": ex["where"], "kind": kind,
                         "expected": expected, "found": found})

    # 줄마다 정리해 이어 붙이고, 글자마다 몇 번째 줄인지 기억한다(문장은 줄이 달라도 찾는다)
    where = _norm(ex["where"])
    lines, text, owner = [], "", []
    for i, line in enumerate([region["title"], *region["body"].split("\n")]):
        part = _norm(line)[len(where):] if i == 0 else _norm(line)
        if not re.search(r"\w", part):
            continue
        if text and re.search(r"[\d.,]$", text) and re.match(r"[\d.,]", part):
            part = " " + part
        text += part
        owner += [len(lines)] * len(part)
        lines.append(line.strip())
    taken = [False] * len(text)
    for sentence in sentences:
        spans = _find(_norm(sentence), text)
        if len(spans) != 1:
            bad("문장이 본문에 없음" if not spans else f"문장이 {len(spans)}번 나옴", sentence, _closest(sentence, lines))
            continue
        a, b = spans[0]
        if any(taken[a:b]):
            bad("다른 문장과 겹침", sentence)
        taken[a:b] = [True] * (b - a)
    for item in ex.get("explained") or []:
        if _norm(str(item["text"])) not in used:
            bad("explained의 글을 쓰는 문장 틀이 없음", str(item["text"]))
    # 줄마다 한 번만 알린다. 어긋난 문장으로 이미 보여 준 줄은 되풀이하지 않는다.
    shown = {p["found"] for p in problems}
    left = {}
    for c, t, o in zip(text, taken, owner):
        if not t and re.match(r"\w", c):
            left[o] = left.get(o, "") + c
    for i, chars in sorted(left.items()):
        if lines[i] not in shown:
            bad("출처 없는 숫자" if re.search(r"\d", chars) else "문장 틀에 없는 글", "", lines[i])
    return problems


def _unclaimed(regions, claimed):
    """예시 파일에 없는 예시. '예시 N' 제목과 '계산 예시' 아래의 모든 소제목이 대상이다."""
    problems, inside = [], False
    for i, r in enumerate(regions):
        title = r["title"].strip()
        if r["tag"] in ("h1", "h2"):
            inside = r["tag"] == "h2" and "계산 예시" in title
            if inside and re.search(r"\d", title + r["body"]):
                problems.append({"example": None, "where": title, "kind": "소제목 밖의 숫자",
                                 "expected": "", "found": (title + r["body"]).strip()[:80]})
        elif i not in claimed and r["tag"] in _HEADINGS and (inside or _NUMBERED.match(title)):
            problems.append({"example": None, "where": title, "kind": "예시 파일에 없는 예시",
                             "expected": "", "found": title})
    return problems


def check_page(slug, html, js_text, spec, entry, as_of) -> dict:
    """페이지 하나를 검사한다. 예외를 던지지 않고, 판정할 수 없으면 BLOCK이다."""
    def report(status, problems=(), examples=0):
        return {"slug": slug, "status": status, "problems": list(problems), "examples": examples}

    if spec is None:
        return report(NO_SPEC)
    try:
        regions = read_regions(html)
        if "not_applicable" in spec:
            if not str(spec["not_applicable"] or "").strip() or spec.get("examples"):
                raise SpecError("not_applicable에는 이유만 적고 examples를 두지 않는다")
            problems = _unclaimed(regions, set())
            return report(BLOCK if problems else NOT_APPLICABLE, problems)
        examples = _check_shape(spec)

        from modules.engine_parity import _run_node_cases, _RunProblem
        ready = {ex["id"]: _inputs(ex) for ex in examples if "not_calculated" not in ex}
        try:
            results = _run_node_cases(js_text, [i for _, i in ready.values()], keep_private=True) if ready else []
        except _RunProblem as p:
            raise SpecError(f"계산기 실행 실패: {p.reason} {p.detail}") from None
        outputs = dict(zip(ready, results))

        problems, claimed = [], set()
        for ex in examples:
            where = _norm(str(ex["where"]))
            hits = [i for i, r in enumerate(regions)
                    if (0, len(where)) in _find(where, _norm(r["title"]))]
            if len(hits) != 1 or hits[0] in claimed:
                problems.append({"example": ex["id"], "where": ex["where"], "expected": ex["where"], "found": "",
                                 "kind": f"제목이 {len(hits)}개" if len(hits) != 1 else "제목을 두 예시가 함께 씀"})
                claimed.update(hits)
                continue
            claimed.add(hits[0])
            if "valid_until" in ex and as_of > ex["valid_until"]:
                problems.append({"example": ex["id"], "where": ex["where"], "expected": "", "found": "",
                                 "kind": f"기한이 지난 문장({ex['valid_until']}까지). 본문과 예시를 함께 고쳐야 함"})
            explained = {_norm(str(i["text"])) for i in ex.get("explained") or []}
            sentences, used, names = [], set(), {}
            try:
                if ex["id"] in ready:
                    res = outputs[ex["id"]]
                    if not res.get("ok") or res.get("returned_null"):
                        raise SpecError(f"계산기가 결과를 내지 않음: {res.get('error') or 'null'}")
                    names = _names(ex, *ready[ex["id"]], res["out"], entry or {}, as_of)
                    for text, values in _check_expect(ex, names):
                        problems.append({"example": ex["id"], "where": ex["where"], "expected": values, "found": "",
                                         "kind": f"설명의 조건이 계산 결과와 다름: {text}"})
                for template in ex["lines"]:
                    sentence, u = _render(str(template), names, explained)
                    sentences.append(sentence)
                    used |= u
            except SpecError as e:
                problems.append({"example": ex["id"], "where": ex["where"], "kind": str(e),
                                 "expected": "", "found": ""})
                continue
            problems += _check_region(ex, regions[hits[0]], sentences, used)
        problems += _unclaimed(regions, claimed)
        return report(BLOCK if problems else PASS, problems, len(examples))
    except Exception as e:  # noqa: BLE001 — 판정하지 못한 것을 통과로 세지 않는다
        kind = str(e) if isinstance(e, SpecError) else f"검사 실패: {type(e).__name__}: {str(e)[:200]}"
        return report(BLOCK, [{"example": None, "where": "", "kind": kind, "expected": "", "found": ""}])


def check_calculator(slug, html, js_text, as_of=None, spec_dir=None) -> dict:
    """예시 파일과 Registry를 읽어 페이지를 검사한다."""
    from modules.registry_loader import load_registry, rate_as_of
    when = rate_as_of(as_of)
    try:
        spec = load_spec(slug, spec_dir)
        entry = load_registry(as_of=when).get(slug) if spec else None
    except Exception as e:  # noqa: BLE001
        return {"slug": slug, "status": BLOCK, "examples": 0,
                "problems": [{"example": None, "where": "", "kind": f"준비 실패: {e}", "expected": "", "found": ""}]}
    return check_page(slug, html, js_text, spec, entry, when)


def check_article(calc, article, faq, cfg=None) -> tuple:
    """저장하기 전의 본문으로 페이지를 만들어 예시를 검사한다 → (통과 여부, 설명). 확인하지 못하면 통과가 아니다."""
    try:
        import json
        from modules.app_generator import generate_calculator
        draft = {**calc, "article_content": article,
                 "faq": faq if isinstance(faq, str) else json.dumps(faq or [], ensure_ascii=False)}
        files = generate_calculator(draft, cfg or {})
        report = check_calculator(calc.get("slug", ""), files["index.html"], files["script.js"])
    except Exception as e:  # noqa: BLE001
        return False, f"❌ 본문 예시를 검사하지 못함: {type(e).__name__}: {e}"
    return report["status"] in (PASS, NOT_APPLICABLE), "\n".join(format_report(report))


def save_problem(calc, article, faq, cfg=None):
    """본문이나 FAQ를 저장하면 안 되는 이유. 예시 파일이 없는 계산기는 대상이 아니므로 None."""
    try:
        if load_spec(calc.get("slug", "")) is None:
            return None
    except Exception as e:  # noqa: BLE001
        return f"예시 파일을 읽지 못함: {type(e).__name__}: {e}"
    ok, detail = check_article(calc, article, faq, cfg)
    return None if ok else detail


def fill_examples(slug, js_text, as_of=None, spec_dir=None) -> list:
    """새 원고용: 문장 틀에 계산기 결과를 채운다 → [{"where", "lines"}]. 원고에 숫자를 직접 쓰지 않기 위한 것이다.
    틀이 잘못됐거나 설명의 조건("상한 적용" 등)이 결과와 다르면 SpecError."""
    from modules.engine_parity import _run_node_cases
    from modules.registry_loader import load_registry, rate_as_of
    when = rate_as_of(as_of)
    spec = load_spec(slug, spec_dir)
    if spec is None:
        raise SpecError(f"{slug}: 예시 파일이 없음")
    if "not_applicable" in spec:
        return []
    entry, out = load_registry(as_of=when).get(slug) or {}, []
    for ex in _check_shape(spec):
        names = {}
        if "not_calculated" not in ex:
            given, inputs = _inputs(ex)
            res = _run_node_cases(js_text, [inputs], keep_private=True)[0]
            if not res.get("ok") or res.get("returned_null"):
                raise SpecError(f"{ex['id']}: 계산기가 결과를 내지 않음")
            names = _names(ex, given, inputs, res["out"], entry, when)
            wrong = _check_expect(ex, names)
            if wrong:
                raise SpecError(f"{ex['id']}: 설명의 조건이 계산 결과와 다름: {wrong[0][0]}")
        explained = {_norm(str(i["text"])) for i in ex.get("explained") or []}
        out.append({"where": ex["where"], "lines": [_render(str(t), names, explained)[0] for t in ex["lines"]]})
    return out


def format_report(report) -> list:
    """사람이 읽을 줄 목록."""
    label = {PASS: "일치", BLOCK: "불일치", NOT_APPLICABLE: "해당 없음", NO_SPEC: "예시 파일 없음"}[report["status"]]
    out = [f"[본문 예시] {report['slug']}: {label}"
           + (f" ({report['examples']}개)" if report["status"] == PASS else "")]
    for p in report["problems"]:
        out.append(f"    - {p['where'] or '전체'}: {p['kind']}")
        if p["expected"]:
            out.append(f"        계산기 결과: {p['expected']}")
        if p["found"]:
            out.append(f"        본문      : {p['found']}")
    return out
