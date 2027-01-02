# -*- coding: utf-8 -*-
"""페이지 품질 게이트 (AP-8.3). AP-8.1 기준의 Q1~Q6, C1, C3 필수 항목을 새 구조 페이지에서 확인한다.

표시 정의(docs/page_display/<slug>.yaml)가 있는 페이지가 대상이다. 만들어진 HTML과 script.js를 읽고,
등록된 정답 사례의 입력으로 계산기를 실행해 화면 문구를 만들어 본다. 글자 수나 개수는 보지 않는다.

- 항목마다 PASS, BLOCK, NOT_APPLICABLE 중 하나다. 확인하지 못한 항목은 BLOCK이다.
- 자동으로 알 수 없는 것(받지 않는 조건, 제외 범위, 절차)은 docs/page_quality/<slug>.yaml에 적고,
  적은 말이 화면에 실제로 있는지 본다. 파일이 없으면 BLOCK이다.
- 법령 해석이 맞는지는 보지 않는다. 사람과 독립 검토가 맡는다.
쓰는 법: docs/page_quality/README.md
"""
from __future__ import annotations

import json
import re
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import yaml

PASS, BLOCK, NOT_APPLICABLE = "PASS", "BLOCK", "NOT_APPLICABLE"
QUALITY_DIR = Path(__file__).resolve().parent.parent / "docs" / "page_quality"
STEP, LABEL = 16, "페이지 품질 (AP-8.1 기준)"

ITEMS = {
    "EQ": "정답 비교와 사례", "Q1-1": "입력 단위", "Q1-2": "입력 설명", "Q1-4": "결과를 바꾸는 조건",
    "Q2-1": "계산 과정", "Q2-2": "과정과 결론의 연결", "Q2-3": "상한·예외 표시",
    "Q3-1": "결과 이름", "Q3-2": "포함·제외 범위", "Q3-3": "계산할 수 없는 이유", "Q3-4": "예상 금액 표시",
    "Q4-1": "조건 비교", "Q4-2": "다음에 할 일", "Q4-4": "판단 대행 금지",
    "Q5-1": "공식 근거 링크", "Q5-2": "적용 기준일", "Q5-4": "미확정 기준 표시", "Q5-5": "지난 예정 문구",
    "Q5-7": "요율의 근거", "Q5-8": "검토일",
    "Q6-1": "페이지 안 반복", "Q6-2": "페이지 사이 반복", "Q6-3": "같은 계산의 중복 페이지",
    "C1-1": "입력 이름표", "C1-2": "결과·오류 알림", "C1-3": "키보드 조작", "C2-1": "용어", "C3-1": "공통 틀 버전", "예시": "본문 예시",
}
# "해당 없음"을 쓸 수 있는 항목과 사유 (AP-8.1 2절, 3절). 그 밖의 항목에는 쓸 수 없다.
NA_RULES = {"Q2-3": "no_limits", "Q3-3": "always_calculable", "Q4-1": "no_changeable_condition",
            "Q4-2": "no_procedure"}

OFFICIAL_HOSTS = re.compile(r"^https://(?:[\w-]+\.)*(?:go\.kr|nhis\.or\.kr|nps\.or\.kr|comwel\.or\.kr|bok\.or\.kr|who\.int|jomes\.org)(?:/|$)")
# 엔진이 "일반적인 경우와 다르게 계산했다"고 알리는 값의 이름
_FLAG = re.compile(r"^_\w*(?:_case|limit|excluded|ignored)$")
_EMPTY_HELP = re.compile(r"(?:값|숫자|금액|나이|날짜|기간)?[을를]?\s*(?:정확(?:히|하게)\s*)?(?:입력|선택)(?:해\s*주세요|하세요|합니다)\.?$")
_ESTIMATE = re.compile(r"예상|추정|참고|다를 수 있")
_CERTAIN = re.compile(r"보장(?:합니다|됩니다|해 드)|무조건 받|반드시 받을 수|확실히 받|100\s*%\s*정확|수급 대상입니다")
_ADVICE = re.compile(r"(?:투자|매수|매도|가입|소송)하(?:세요|시기 바랍니다)|추천 (?:종목|상품)|승소할 수")
_PLANNED = re.compile(r"예정|예고|앞두고")
_UNCERTAIN = re.compile(r"공포 전|입법예고|개정안|추진 중")
_DATE = re.compile(r"(20\d\d)년(?:\s*(\d{1,2})월)?(?:\s*(\d{1,2})일)?")
_PERCENT = re.compile(r"\d+(?:\.\d+)?%")
# 입력한 값으로 나눗셈해 얻은 비율. 정해진 요율이 아니므로 '계산 기준'에 없어도 된다
# 연도를 숫자로 내보내면 화면에서 "2,027년"이 된다. 엔진은 연도를 글자로 줘야 한다
_COMMA_YEAR = re.compile(r"(?<![\d,])[12],\d{3}\s*(?:학)?년")
_COMPUTED = re.compile(r"(?<=원)\s*→\s*\d+(?:\.\d+)?%$")
_BLOCKS = {"p", "li", "div", "br", "td", "th", "tr", "h1", "h2", "h3", "h4", "section", "button", "summary", "dd",
           "dt", "ol", "ul", "table", "header", "footer", "label", "a", "details"}


# ── 페이지 읽기 ──────────────────────────────────────────────

class _Page(HTMLParser):
    """화면 글자, 입력칸, 이름표, 알림 속성을 모은다."""

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.parts, self.by_id, self.labels, self.inputs, self.links = [], {}, {}, [], []
        self.mouse_only = []               # 마우스로만 누를 수 있는 것
        self.units, self._open, self._skip, self._label = {}, [], 0, None
        self._unit, self._config = None, []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style"):
            self._skip += 1
        if tag in _BLOCKS:
            self.parts.append("\n")
        if a.get("id"):
            self.by_id[a["id"]] = {"tag": tag, **a, "text": ""}
        if tag not in ("input", "br", "meta", "link", "img", "hr"):
            self._open.append((tag, a.get("id")))
        if tag == "label":
            self._label = a.get("for") or ""
            self.labels.setdefault(self._label, "")
        if tag in ("input", "select", "textarea"):
            self.inputs.append(a)
        if tag == "span" and "sm-unit" in (a.get("class") or "").split():
            self._unit = self.inputs[-1].get("id") if self.inputs else None
        if (a.get("onclick") and tag not in ("button", "a", "input", "summary", "select")) or \
                (tag in ("button", "a", "input", "select") and a.get("tabindex") == "-1"):
            self.mouse_only.append(f"{tag}#{a.get('id') or a.get('class') or ''}")
        if tag == "a":
            self.links.append(a.get("href") or "")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = max(0, self._skip - 1)
        if tag in _BLOCKS:
            self.parts.append("\n")
        if tag == "label":
            self._label = None
        if tag == "span":
            self._unit = None
        for i in range(len(self._open) - 1, -1, -1):
            if self._open[i][0] == tag:
                del self._open[i:]
                break

    def handle_data(self, data):
        if self._skip:
            self._config.append(data)
            return
        self.parts.append(data)
        if self._label is not None:
            self.labels[self._label] += data
        if self._unit:
            self.units[self._unit] = self.units.get(self._unit, "") + data
        for _, i in self._open:
            if i:
                self.by_id[i]["text"] += data

    @property
    def text(self):
        return _norm("".join(self.parts))

    def config(self):
        m = re.search(r"window\.SM_CONFIG\s*=\s*", "".join(self._config))
        return json.JSONDecoder().raw_decode("".join(self._config)[m.end():])[0] if m else None


def _norm(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _sentences(page, name=""):
    """20자 이상인 문장. 계산기 이름은 같은 글자로 바꿔 이름만 다른 문장을 찾는다."""
    out = []
    for line in "".join(page.parts).split("\n"):
        for s in re.split(r"(?<=[.!?])\s+", _norm(line)):
            if name:
                s = s.replace(name, "○○")
            if len(s) >= 20:
                out.append(s)
    return out


# ── 자료 읽기 ────────────────────────────────────────────────

def _yaml(name, folder=None):
    path = Path(folder or QUALITY_DIR) / f"{name}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None


def existing_pages(folder=None) -> dict:
    """공통 자료: 아직 옛 화면인 계산기(legacy), 새 화면의 틀 버전(versions), 공통 문구(phrases), 용어(terms)."""
    data = _yaml("_common", folder)
    if not isinstance(data, dict):
        raise ValueError("docs/page_quality/_common.yaml을 읽지 못함")
    return data


def publish_problem(slug, folder=None, display_dir=None) -> str | None:
    """공개할 수 있는 화면 구조인지. 새 계산기는 새 구조여야 한다. 문제가 없으면 None."""
    from modules.page_display import PageDisplayError, load_display
    try:
        if load_display(slug, display_dir) is not None:
            return None
        if slug in (existing_pages(folder).get("legacy") or []):
            return None
    except (PageDisplayError, ValueError, OSError, yaml.YAMLError) as e:
        return f"화면 구조를 확인하지 못함: {e}"
    return "새 계산기는 표시 정의(docs/page_display)가 있어야 공개할 수 있습니다."


# ── 화면 문구 만들기 ─────────────────────────────────────────

def _digits(v, most):
    from modules.page_display import _shown
    body = f"{_shown(v, most):,.{most}f}"
    return body.rstrip("0").rstrip(".") if "." in body else body


def _fill(text, values, fields, decimals):
    """page_v3.js의 fill()과 같은 방식으로 {이름}을 채운다. tests/test_ap83_page_quality.py가 실제 화면과 비교한다.
    fields: {이름: {"input": bool, "type", "unit"}}. 밑줄로 시작하는 엔진 값은 fields에 없다."""
    def one(m):
        name, fmt = m.group(1), m.group(2)
        v, f = values.get(name), fields.get(name) or {}
        kind = str(f.get("type") or "")
        if kind.startswith("select:"):
            names = dict(x.split("=", 1) for x in kind[7:].split(",") if "=" in x)
            return names.get(f"{float(v):g}", str(v)).strip()
        if kind == "boolean":
            return "예" if v else "아니요"
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            if v in (None, ""):
                return "-"
            d = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", str(v))
            return "{}년 {}월 {}일".format(*map(int, d.groups())) if d else str(v)
        if fmt == "percent":
            return _digits(v * 100, 4) + "%"
        if fmt == "abs":
            v = abs(v)
        most = decimals.get(name, 4 if f.get("input") or not f else 0)
        unit = "원" if fmt == "won" else "" if fmt == "number" else f.get("unit") or ""
        return _digits(v, most) + unit
    return re.sub(r"\{(\w+)(?:\|(\w+))?\}", one, text)


_NUM = r"(-?[\d,]+(?:\.\d+)?)\s*(%|[가-힣]{0,2})"
_EQUATION = re.compile(_NUM + r"((?:\s*[×−+÷]\s*(?:[가-힣A-Za-z ]*?)" + _NUM + r")+)\s*(=|→)\s*" + _NUM)
_TERM = re.compile(r"([×−+÷])\s*(?:[가-힣A-Za-z ]*?)" + _NUM)


def wrong_equations(text) -> list:
    """화면 문구의 식(3,000원 × 5% = 150원)을 다시 계산한다. '='는 1 미만, '→'는 끝수(10 미만)까지만 허용."""
    bad = []
    plain = re.sub(r"(?<=[\s−+×÷])[가-힣 ]+(?=[\d-])", " ", text)        # "월급 3,000원 − 비과세 200원"의 이름
    for m in _EQUATION.finditer(plain):
        num = lambda s, u: float(s.replace(",", "")) / (100 if u == "%" else 1)  # noqa: E731
        try:
            value = num(m.group(1), m.group(2))
            for op, s, u in _TERM.findall(m.group(3)):
                x = num(s, u)
                value = {"×": value * x, "−": value - x, "+": value + x, "÷": value / x if x else float("nan")}[op]
            want = num(*m.groups()[-2:])
        except ValueError:
            continue
        # 결과가 비율이면 소수 둘째 자리까지 맞아야 한다
        if not abs(value - want) < (0.0001 if m.groups()[-1] == "%" else 1 if m.groups()[-3] == "=" else 10):
            bad.append(m.group(0))
    return bad


def _rules(when):
    return when if isinstance(when, list) else [when]


# ── 검사 ─────────────────────────────────────────────────────

class _Run:
    def __init__(self, slug, files, calc, as_of, folder, others, display_dir, contract_dir, example_dir):
        from modules.app_generator import _input_schema      # Registry의 추가 입력칸까지 합친 것
        from modules.page_display import load_display
        self.slug, self.calc, self.as_of = slug, calc, as_of
        self.folder, self.others = folder, others
        self.contract_dir, self.example_dir = contract_dir, example_dir
        self.html, self.js = files.get("index.html", ""), files.get("script.js", "")
        self.d = load_display(slug, display_dir)
        self.page = _Page(self.html)
        self.cfg = self.page.config() or {}
        # 화면에 늘 보이는 글 + 조건에 맞을 때 보이는 결과 문구
        self.visible = self.page.text + " " + _norm(" ".join(_strings(self.d["result"])))
        self.common = existing_pages(folder)
        self.q = _yaml(slug, folder)
        self.found = {k: [] for k in ITEMS}
        self.na = {}
        self.ins, self.outs = _input_schema(calc), _schema(calc.get("output_schema"))
        self.fields = {x["name"]: {"input": True, "type": str(self.ins.get(x["name"], "")), "unit": x.get("unit")}
                       for x in self.cfg.get("inputs") or []}
        self.fields.update({x["key"]: {"input": False, "unit": x.get("unit")} for x in self.cfg.get("outputs") or []})
        self.rows = []                     # [(입력, 엔진 결과 + 입력)]

    def bad(self, item, msg):
        self.found[item].append(msg)

    def need(self, item, text, what, where=None):
        """적어 둔 말이 화면에 있어야 한다."""
        if not isinstance(text, str) or len(_norm(text)) < 2:
            self.bad(item, f"{what}: 화면의 말을 적지 않음")
        elif _norm(text) not in (self.visible if where is None else where):
            self.bad(item, f"{what}: 화면에 '{_norm(text)}'이(가) 없음")

    # 자료와 실행
    def load(self):
        q = self.q
        if not isinstance(q, dict):
            for k in ("Q1-4", "Q3-2", "Q4-2"):
                self.bad(k, f"docs/page_quality/{self.slug}.yaml이 없음")
            self.q = q = {}
        for k in q:
            if k not in ("slug", "conditions", "excludes", "procedure", "not_applicable", "reviewed"):
                self.bad("Q1-4", f"품질 파일에 모르는 항목 '{k}'")
        for it in q.get("not_applicable") or []:
            it = it if isinstance(it, dict) else {}
            rule, item = it.get("rule"), it.get("item")
            if NA_RULES.get(item) != rule or not rule or not it.get("basis") or not isinstance(it.get("date"), date):
                self.bad(item if item in ITEMS else "Q1-4",
                         "'해당 없음'은 정해진 항목에만, 사유(rule)·근거(basis)·판단일(date)을 모두 적어야 함")
            else:
                self.na[item] = it["basis"]

    def engine(self):
        from modules.engine_parity import CONTRACT_DIR, _run_node_cases, run_engine_parity_advisory
        from modules.page_display import engine_problems, example_inputs
        report = run_engine_parity_advisory(self.slug, self.js)
        if report.get("status") != "MATCH":
            self.bad("EQ", f"정답 비교 {report.get('status')} ({report.get('reason') or ''})")
        path = Path(self.contract_dir or CONTRACT_DIR) / f"{self.slug}.yaml"
        contract = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else {}
        for k in sorted(set(self.outs) - set(contract.get("output_fields") or [])):
            self.bad("EQ", f"결과 '{k}'을(를) 정답과 비교하지 않음")
        for p in engine_problems(self.d, self.ins, self.js):
            self.bad("Q4-1" if "비교" in p else "Q2-1" if "값을 주지" in p else "Q2-2", p)
        base = example_inputs(self.d, self.ins)
        cases = [base]
        for c in contract.get("test_cases") or []:
            x = {**{k: v for k, v in _blank(self.d, self.ins).items()}, **c["input"]}
            cases.append(x)
        for x, r in zip(cases, _run_node_cases(self.js, cases, keep_private=True)):
            out = r.get("out") if r.get("ok") else None
            if isinstance(out, dict) and not out.get("_error"):
                self.rows.append((x, {**x, **out}))
        if not self.rows:
            self.bad("EQ", "계산기를 실행해 얻은 결과가 없음")

    def blocked(self, values):
        from modules.page_display import _holds
        return any(_holds(u["when"], values) for u in self.d["result"].get("unavailable") or [])

    def texts(self, values, kind):
        from modules.page_display import _holds
        rows = self.d["result"].get(kind)
        dec = self.d["result"].get("decimals") or {}
        return [_fill(s["text"], values, self.fields, dec) for s in (rows if isinstance(rows, list) else [])
                if not s.get("when") or _holds(s["when"], values)]

    # Q1
    def inputs(self):
        terms = self.common.get("terms") or []
        helps = {}
        for k, kind in self.ins.items():
            kind, help_ = str(kind).lower(), _norm((self.d["inputs"].get(k) or {}).get("help"))
            label = _norm(self.page.labels.get(f"in_{k}"))
            if not any(i.get("id") == f"in_{k}" for i in self.page.inputs):
                self.bad("C1-1", f"입력칸 '{k}'이(가) 화면에 없음")
            if not label or label == k:
                self.bad("C1-1", f"입력칸 '{k}'에 연결된 이름표가 없음")
            if not kind.startswith("select:") and "date" not in kind and "boolean" not in kind \
                    and not _norm(self.page.units.get(f"in_{k}")):
                self.bad("Q1-1", f"'{label or k}'의 단위가 보이지 않음")
            if help_ and help_ not in self.page.text:
                self.bad("Q1-2", f"'{label or k}'의 설명이 화면에 없음")
            bare = _norm(help_.replace(label, "")) if label else help_
            if len(bare) < 8 or _EMPTY_HELP.fullmatch(bare):
                self.bad("Q1-2", f"'{label or k}'의 설명이 무엇을 넣는지 알려 주지 않음: '{help_}'")
            helps.setdefault(help_, []).append(label or k)
            for t in terms:
                if re.search(t["when"], f"{label} {k}"):
                    if t.get("label") and not re.search(t["label"], label):
                        self.bad("C2-1", f"'{label}'은(는) '{t['name']}'(으)로 쓴다")
                    for words in t.get("explain") or []:
                        if not re.search(words, help_):
                            self.bad("Q1-2", f"'{label}'의 설명에 '{words}'이(가) 없음 ({t['name']})")
        for h, names in helps.items():
            if h and len(names) > 1:
                self.bad("Q1-2", f"같은 설명을 여러 칸에 씀: {', '.join(names)}")
        for t in terms:
            for word in t.get("avoid") or []:
                if re.search(word, self.page.text):
                    self.bad("C2-1", f"'{word}' 대신 '{t['name']}'을(를) 쓴다")
        conditions = self.q.get("conditions") or []
        if self.q and not conditions:
            self.bad("Q1-4", "결과를 바꾸는 조건 목록이 비었음")
        listed = set()
        for c in conditions:
            c = c if isinstance(c, dict) else {}
            if not c.get("name") or bool(c.get("input")) == bool(c.get("not_included")):
                self.bad("Q1-4", f"조건 {c}: name과, input이나 not_included 중 하나를 적는다")
            elif c.get("input"):
                listed.add(c["input"])
                if c["input"] not in self.ins:
                    self.bad("Q1-4", f"조건 '{c['name']}'의 입력칸 '{c['input']}'이(가) 없음")
            else:
                self.need("Q1-4", c["not_included"], f"계산하지 않는 조건 '{c['name']}'")
        for k in sorted(set(self.ins) - listed) if conditions else []:
            self.bad("Q1-4", f"입력칸 '{k}'이(가) 조건 목록에 없음")

    # Q2
    def steps(self):
        r = self.d["result"]
        steps = r.get("steps")
        if steps == "engine":
            steps = []
            if not any(isinstance(v.get("_detail"), list) and v["_detail"] for _, v in self.rows):
                self.bad("Q2-1", "엔진이 계산 과정을 주지 않음")
            return
        if not steps:
            self.bad("Q2-1", "계산 과정(steps)이 없음")
            return
        head = r["headline"]["value"]
        used = {t for s in steps for t in re.findall(r"\{(\w+)", s["text"])}
        items = [i["value"] for i in (r.get("breakdown") or {}).get("items") or []]
        for k in items + ([] if (r.get("breakdown") or {}).get("sum") else [head]):
            if k not in used:
                self.bad("Q2-2", f"계산 과정에 결과 '{k}'이(가) 나오지 않음")
        for k in self.ins:
            kind = str(self.ins[k]).lower()
            if kind == "number" and k not in used and not any(
                    f.get("field") == k for s in steps for f in _rules(s.get("when") or [])):
                if not any(k in str(s) for s in r.get("status") or []) and \
                        not any(k in str(s) for s in r.get("premises") or []):
                    self.bad("Q2-1", f"입력 '{k}'이(가) 어떻게 쓰였는지 과정과 전제에 없음")
        seen = set()
        for _, v in self.rows:
            if self.blocked(v):
                continue
            lines = self.texts(v, "steps")
            if not any(re.search(r"\d", x) for x in lines):
                self.bad("Q2-1", "계산 과정에 숫자가 없음")
                break
            for x in lines + self.texts(v, "status"):
                if re.search(r"\{|undefined|NaN|(?<=[=→] )-$", x):
                    seen.add(("Q2-1", f"채우지 못한 값: '{x}'"))
                for e in wrong_equations(x):
                    seen.add(("Q2-2", f"화면의 식이 맞지 않음: '{e}'"))
        for item, msg in sorted(seen):
            self.bad(item, msg)
        self.limits(steps)

    def years(self):
        """조건에 따라 가끔 보이는 문구와 엔진이 만든 글까지 본다."""
        dec = self.d["result"].get("decimals") or {}
        templates = [t for t in _strings(self.d) if re.search(r"\}\s*(?:학)?년", t)]
        shown = [self.page.text] + [_fill(t, v, self.fields, dec) for _, v in self.rows for t in templates]
        shown += [x for _, v in self.rows for x in _strings({k: w for k, w in v.items() if k not in self.ins})]
        for m in sorted({m.group(0) for x in shown for m in _COMMA_YEAR.finditer(x)}):
            self.bad("Q2-1", f"연도에 쉼표가 들어감: '{m}'")

    def limits(self, steps):
        """엔진이 상한·제외 등을 적용했다고 알리면 그때만 보이는 표시가 있어야 한다."""
        from modules.page_display import _holds
        r = self.d["result"]
        rules = [(s["when"], f) for s in (r.get("status") or []) + (r.get("unavailable") or []) + steps
                 if s.get("when") for f in _rules(s["when"])]
        flags = {(k, v) for _, row in self.rows for k, v in row.items() if _FLAG.match(k) and v}
        if not flags and not r.get("status"):
            if "Q2-3" not in self.na:
                self.bad("Q2-3", "상한·하한·제외를 적용한 사례도 표시도 없음 (없다면 '해당 없음'의 근거를 적는다)")
            return
        for k, v in sorted(flags, key=str):
            rows = [row for _, row in self.rows if row.get(k) == v and not self.blocked(row)]
            for row in rows:
                if not any(f["field"] == k and _holds(w, row) and not _holds(w, {**row, k: 0}) for w, f in rules):
                    self.bad("Q2-3", f"엔진이 {k}={v}(으)로 계산했지만 화면에 표시가 없음")
                    break

    # Q3, Q4
    def result(self):
        r, h = self.d["result"], self.d["result"]["headline"]
        names = [i["label"] for i in (r.get("breakdown") or {}).get("items") or []]
        for n in names + ([h["label"]] if h.get("label") else []):
            if n in self.outs or not re.search(r"[가-힣]", n):
                self.bad("Q3-1", f"결과 이름이 뜻을 알려 주지 않음: '{n}'")
        for n in {n for n in names if names.count(n) > 1}:
            self.bad("Q3-1", f"결과 이름이 겹침: '{n}'")
        if not h.get("note"):
            self.bad("Q3-1", "결론이 무엇인지 설명하는 말(headline.note)이 없음")
        shown = _norm(" ".join([h.get("note") or ""] + list(r["premises"]) + [r["caution"]]))
        excludes = self.q.get("excludes") or []
        if self.q and not excludes:
            self.bad("Q3-2", "결과에 넣지 않은 것(excludes) 목록이 비었음")
        for t in excludes:
            self.need("Q3-2", t, "결과에 넣지 않은 것", shown)
        if not _ESTIMATE.search(r["caution"]):
            self.bad("Q3-4", "주의 문구가 예상 금액임을 알리지 않음")
        for m in _CERTAIN.finditer(self.page.text + " " + json.dumps(r, ensure_ascii=False, default=str)):
            self.bad("Q3-4", f"확정처럼 읽히는 표현: '{m.group(0)}'")
        for m in _ADVICE.finditer(self.page.text + " " + json.dumps(self.d, ensure_ascii=False, default=str)):
            self.bad("Q4-4", f"판단을 대신하는 표현: '{m.group(0)}'")
        head = h["value"]
        empty = [x for x, v in self.rows if not v.get(head) and not self.blocked(v)]
        if empty and h["kind"] in ("amount", "limit"):
            zero = [x for x, v in self.rows if not v.get(head) and not self.blocked(v) and not self.texts(v, "status")]
            if zero:
                self.bad("Q3-3", f"결과가 0원인데 이유를 알려 주지 않음: {zero[0]}")
        if not r.get("unavailable") and "Q3-3" not in self.na:
            self.bad("Q3-3", "계산할 수 없는 경우(unavailable)가 없음 (없다면 '해당 없음'의 근거를 적는다)")
        if not self.d.get("compare") and "Q4-1" not in self.na:
            self.bad("Q4-1", "조건을 바꿔 비교하는 내용이 없음")
        p = self.q.get("procedure")
        if "Q4-2" not in self.na and self.q:
            nexts = _norm(" ".join(f"{n.get('text', '')} {n.get('link', '')}" for n in self.d.get("next") or []))
            p = p if isinstance(p, dict) else {}
            self.need("Q4-2", p.get("where"), "신청처", nexts)
            self.need("Q4-2", p.get("deadline"), "기한", nexts)

    # Q5
    def basis(self):
        from modules.page_display import basis_text
        crit, b = self.d["criteria"], self.d["basis"]
        links = crit.get("links") or []
        for x in links:
            if not OFFICIAL_HOSTS.match(x["url"]):
                self.bad("Q5-1", f"공식 기관의 주소가 아님: {x['url']}")
            if x["url"] not in self.page.links:
                self.bad("Q5-1", f"근거 링크가 화면에 없음: {x['label']}")
        linked = {_law(x["label"]) for x in links}
        cited = {_law(m) for m in re.findall(r"[가-힣·]+법(?= (?:시행령 |시행규칙 )?제\d+조)", self.page.text)}
        for law in sorted(cited - linked):
            if not any(law.endswith(x) or x.endswith(law) for x in linked):
                self.bad("Q5-1", f"본문이 인용한 '{law}'의 공식 링크가 계산 기준에 없음")
        if _norm(basis_text(b)) not in self.page.text:
            self.bad("Q5-2", "적용 기준일이 화면에 없음")
        if not isinstance(b.get("from"), date):
            self.bad("Q5-2", "적용 시작일(basis.from)이 없음")
        elif self.as_of < b["from"]:
            self.bad("Q5-2", f"적용 기준이 아직 시작되지 않음 ({b['from']})")
        if isinstance(b.get("until"), date) and self.as_of > b["until"]:
            self.bad("Q5-2", f"적용 기간이 끝남 ({b['until']})")
        raw = re.split(r"(?<=[.!?])\s+|\n", "\n".join(["".join(self.page.parts), *_strings(self.d)]))
        for s in dict.fromkeys(_norm(x) for x in raw):
            if _PLANNED.search(s):
                for y, m, d in _DATE.findall(s):
                    if date(int(y), int(m or 12), int(d or 28)) <= self.as_of:
                        self.bad("Q5-5", f"이미 시행일이 지났는데 예정으로 적음: '{s[:80]}'")
                        break
            if _UNCERTAIN.search(s) and not re.search(r"미확정|확정되지|바뀔 수 있", s):
                self.bad("Q5-4", f"확정되지 않았다는 말이 없음: '{s[:80]}'")
        box = re.search(r'<section class="sm-card" id="criteria-card">.*?</section>', self.html, re.S)
        near = _norm(re.sub(r"<[^>]+>", " ", box.group(0))) if box else ""
        if not (crit.get("items") or []):
            self.bad("Q5-7", "계산에 쓴 값을 보여 주는 표(criteria.items)가 없음")
        rates = {p for _, v in self.rows if not self.blocked(v)
                 for x in self.texts(v, "steps") + self.texts(v, "status")
                 for p in _PERCENT.findall(_COMPUTED.sub("", x))}
        for p in sorted(rates - set(_PERCENT.findall(near))):
            self.bad("Q5-7", f"계산 과정의 {p}를 '계산 기준'에서 확인할 수 없음")
        if re.search(r"(?:검토|확인)일\s*[:：]?\s*20\d\d", self.page.text):
            when = self.q.get("reviewed")
            if not isinstance(when, date) or f"{when.year}년 {when.month}월 {when.day}일" not in self.page.text:
                self.bad("Q5-8", "검토일을 보여 주지만 원문 대조 기록(reviewed)과 다름")

    # Q6, C
    def unique(self):
        name = self.calc.get("name") or self.cfg.get("name") or ""
        mine = _sentences(self.page, name)
        for s in dict.fromkeys(x for x in mine if mine.count(x) > 1 and " = " not in x):
            self.bad("Q6-1", f"같은 문장이 두 번 나옴: '{s[:80]}'")
        questions = [_norm(re.sub(r"\+$", "", q)) for q in
                     re.findall(r'<button class="sm-faq-q"[^>]*>(.*?)<span', self.html, re.S)]
        for q in dict.fromkeys(x for x in questions if questions.count(x) > 1):
            self.bad("Q6-1", f"같은 질문이 두 번 나옴: '{q}'")
        phrases = self.common.get("phrases") or []
        for p in phrases:
            if not p.get("text") or not p.get("kind") or (p["kind"] in ("law", "rule") and not p.get("source")):
                self.bad("Q6-2", f"공통 문구 등록이 불완전함: {p}")
        known = {_norm(p.get("text")) for p in phrases}
        me = _shape(self.cfg)
        for slug, html in self.others.items():
            if slug == self.slug:
                continue
            page = _Page(html)
            cfg = page.config() or {}
            theirs = set(_sentences(page, cfg.get("name") or ""))
            for s in dict.fromkeys(mine):
                if s in theirs and s not in known:
                    self.bad("Q6-2", f"'{slug}'에도 같은 문장이 있음: '{s[:80]}'")
            if me[0] and me == _shape(cfg):
                self.bad("Q6-3", f"'{slug}'과(와) 입력·결과가 같은 계산기")

    def frame(self):
        err, live = self.page.by_id.get("calc-error") or {}, self.page.by_id.get("result-live") or {}
        if err.get("role") != "alert":
            self.bad("C1-2", "오류 문구가 화면 읽기 프로그램에 전달되지 않음")
        if live.get("role") != "status" and not live.get("aria-live"):
            self.bad("C1-2", "계산 결과가 화면 읽기 프로그램에 전달되지 않음")
        for x in self.page.mouse_only:
            self.bad("C1-3", f"키보드로 누를 수 없음: {x}")
        made = 3 if "pg-main" in self.page.by_id else 2
        listed = (self.common.get("versions") or {}).get(self.slug)
        if listed != self.d["version"] or made != listed:
            self.bad("C3-1", f"틀 버전 목록({listed})과 표시 정의({self.d['version']})가 다름")

    def examples(self):
        from modules.content_examples import NOT_APPLICABLE as NO_MONEY, PASS as OK, check_calculator, format_report
        rep = check_calculator(self.slug, self.html, self.js, self.as_of, self.example_dir)
        if rep["status"] not in (OK, NO_MONEY):
            self.bad("예시", " / ".join(x.strip() for x in format_report(rep)[:5]))


def _strings(x):
    if isinstance(x, str):
        return [x]
    return [s for v in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else []) for s in _strings(v)]


def _schema(v):
    return json.loads(v) if isinstance(v, str) and v.strip() else dict(v or {})


def _blank(d, schema):
    """정답 사례에 없는 입력은 화면에서 비워 뒀을 때와 같게 둔다."""
    out = {}
    for k, kind in schema.items():
        v = (d["inputs"].get(k) or {}).get("default")
        out[k] = v if v is not None else ("" if "date" in str(kind).lower() else 0)
    return out


def _law(name):
    return re.sub(r"\s*시행(?:령|규칙)$", "", _norm(name)).replace("·", "").replace(" ", "")


def _shape(cfg):
    return (tuple(sorted(x.get("name", "") for x in cfg.get("inputs") or [])),
            tuple(sorted(x.get("key", "") for x in cfg.get("outputs") or [])))


def site_pages(site_dir) -> dict:
    """{slug: index.html}. script.js가 있는 폴더만 계산기다."""
    return {d.name: (d / "index.html").read_text(encoding="utf-8") for d in sorted(Path(site_dir).iterdir())
            if (d / "script.js").is_file() and (d / "index.html").is_file()}


def check_page(slug, files, calc, *, as_of=None, folder=None, others=None, display_dir=None,
               contract_dir=None, example_dir=None) -> dict:
    """새 구조 페이지 하나를 검사한다. 표시 정의가 없으면 None."""
    from modules.page_display import load_display
    from modules.registry_loader import rate_as_of
    if load_display(slug, display_dir) is None:
        return None
    run = _Run(slug, files, calc, rate_as_of(as_of), folder, others or {}, display_dir, contract_dir, example_dir)
    for part in (run.load, run.engine, run.inputs, run.steps, run.years, run.result, run.basis, run.unique, run.frame,
                 run.examples):
        try:
            part()
        except Exception as e:  # noqa: BLE001 — 확인하지 못한 것은 통과가 아니다
            run.bad({"load": "Q1-4", "engine": "EQ", "inputs": "Q1-1", "steps": "Q2-1", "years": "Q2-1", "result": "Q3-1",
                     "basis": "Q5-1", "unique": "Q6-1", "frame": "C1-2", "examples": "예시"}[part.__name__],
                    f"검사하지 못함: {type(e).__name__}: {e}")
    items = {k: (BLOCK if v else NOT_APPLICABLE if k in run.na else PASS) for k, v in run.found.items()}
    return {"slug": slug, "status": BLOCK if BLOCK in items.values() else PASS, "items": items,
            "problems": [{"item": k, "message": m} for k, v in run.found.items() for m in dict.fromkeys(v)]}


def qa_step(slug, files, calc, site_dir=None) -> dict | None:
    """pre_build_qa에 더할 단계. 새 구조가 아닌 페이지는 None(단계를 만들지 않는다)."""
    try:
        from modules.page_display import load_display
        if load_display(slug) is None:
            return None
        others = site_pages(site_dir) if site_dir and Path(site_dir).is_dir() else {}
        rep = check_page(slug, files, calc, others=others)
        ok = rep["status"] == PASS
        detail = "✅ 필수 항목 통과" if ok else "❌ " + " | ".join(
            f"{p['item']} {ITEMS[p['item']]}: {p['message']}" for p in rep["problems"])
    except Exception as e:  # noqa: BLE001
        ok, detail = False, f"❌ 페이지 품질을 검사하지 못함: {type(e).__name__}: {e}"
    return {"step": STEP, "label": LABEL, "passed": ok, "skipped": False, "detail": detail}
