# -*- coding: utf-8 -*-
"""계산기 등록 점검(AP-9.3 R3). 새 계산기가 공개 전에 들어가 있어야 하는 곳을 한 번에 보여 준다. 읽기만 한다.

실행: python scripts/check_calculator_registration.py [slug ...]
빠짐(MISSING)은 반드시 채워야 하고, 확인(CHECK)은 기계가 정할 수 없어 사람이 판단한다."""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
MISSING, CHECK = "MISSING", "CHECK"
_FILES = {"page_display": "화면 표시 정의", "page_quality": "품질 검사 자료", "content_examples": "본문 예시 자료",
          "contract_schema/instances": "확정한 정답"}
_LAW = re.compile(r"[가-힣](?:[가-힣ㆍ ]*[가-힣])?(?:법 시행규칙|법 시행령|법률 시행령|법률|법)(?=\s*제\d|\s*[;·(]|\s*$)")


# 계산 코드가 옛 식을 쓰지 않지만 근거 문구 없이 두기로 한 계산기. 새 계산기는 여기 넣지 않는다.
# 퇴직금은 날짜형이라 빌드 전 점검이 이미 실제 코드를 실행한다.
_OLD_FORMULA = {"severance-pay", "weekly-holiday-allowance"}


def _yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def collect(root=ROOT) -> dict:
    """등록된 곳을 모두 읽는다. 같은 자료를 여러 계산기에 쓴다."""
    from content.calculator.example_builder import PROVIDERS
    from modules import calculator_code
    from modules.app_generator import _PLACEHOLDER_SSOT_PATH, _PLACEHOLDERS
    from modules.registry_loader import load_legal_master, load_registry, load_registry_v3
    from modules.rms import IMPACT_MAP
    docs, site = root / "docs", root / "data" / "workspace" / "_site"
    return {
        "v2": load_registry(), "v3": load_registry_v3(), "legal": load_legal_master(),
        "rows": {r["slug"]: r for r in
                 json.loads((root / "config" / "ci_dryrun_calculators.json").read_text(encoding="utf-8"))},
        "index": json.loads((docs / "calculator_index.json").read_text(encoding="utf-8")),
        "code": calculator_code.load(), "providers": set(PROVIDERS),
        "versions": _yaml(docs / "page_quality" / "_common.yaml").get("versions") or {},
        "files": {name: {p.stem: _yaml(p) for p in (docs / name).glob("*.yaml")} for name in _FILES},
        "examples": dict(_PLACEHOLDERS), "example_paths": set(_PLACEHOLDER_SSOT_PATH),
        "impact": {s for v in IMPACT_MAP.values() for s in v},
        "watch": _yaml(docs / "law_watch.yaml").get("targets") or [],
        "verifier": (root / "scripts" / "verify_engine_parity_gt.py").read_text(encoding="utf-8"),
        "pages": {d.name for d in site.iterdir() if (d / "index.html").is_file() and (d / "script.js").is_file()},
        "home": (site / "index.html").read_text(encoding="utf-8"),
        "sitemap": (site / "sitemap.xml").read_text(encoding="utf-8"),
        "baseline": json.loads((root / ".github" / "deploy_freeze_baseline.json").read_text(encoding="utf-8"))
        ["calculator_blobs"],
    }


def all_slugs(data) -> list:
    """어느 한 곳에라도 있는 계산기. 한쪽에만 남은 등록도 찾으려고 모두 합친다."""
    out = set(data["v2"]) | set(data["v3"]) | set(data["rows"]) | set(data["pages"]) | set(data["versions"])
    for name in ("page_display", "page_quality", "content_examples"):
        out |= set(data["files"][name])
    return sorted(s for s in out if not s.startswith("_") and s != "README")


def check(slug, data, run=True) -> list:
    """[(수준, 어디, 무엇)]. run=False면 계산 코드를 실행하지 않는다."""
    out = []

    def miss(where, what):
        out.append((MISSING, where, what))

    def ask(where, what):
        out.append((CHECK, where, what))

    v2, v3, row = data["v2"].get(slug), data["v3"].get(slug), data["rows"].get(slug)
    if not v2:
        miss("docs/registry_auto.yaml", "계산 기준과 법적 근거가 없음")
    if not v3:
        miss("docs/registry/*.yaml", "이름, 분류, 입력과 결과 이름이 없음")
    if not row:
        miss("config/ci_dryrun_calculators.json", "GitHub 검사용 계산기 정보가 없음")
    v2, v3, row = v2 or {}, v3 or {}, row or {}
    indexed = (data["index"].get(slug) or {}).get("name")
    if indexed is None:
        miss("docs/calculator_index.json", "이름 목록에 없음")
    for where, name in (("docs/calculator_index.json", indexed), ("docs/registry_auto.yaml", v2.get("name")),
                        ("config/ci_dryrun_calculators.json", row.get("name"))):
        if v3.get("name") and name and name != v3["name"]:
            miss(where, f"이름이 다름: '{name}' (docs/registry는 '{v3['name']}')")

    for name, title in _FILES.items():
        if slug not in data["files"][name]:
            miss(f"docs/{name}/{slug}.yaml", f"파일이 없음: {title}")
        elif not data["files"][name][slug]:
            miss(f"docs/{name}/{slug}.yaml", f"내용이 비었음: {title}")
    answers = data["files"]["contract_schema/instances"].get(slug)
    if answers and not answers.get("test_cases"):
        miss(f"docs/contract_schema/instances/{slug}.yaml", "정답(test_cases)이 0건임")
    if v3.get("status") == "HOLD":
        ask("docs/registry/*.yaml", "status가 HOLD라 첫 화면에 나오지 않고 공개된 계산기로 보지 않음")
    if slug not in data["versions"]:
        miss("docs/page_quality/_common.yaml", "versions에 화면 틀 버전이 없음")
    if f'("{slug}",' not in data["verifier"]:
        miss("scripts/verify_engine_parity_gt.py", "정답을 다른 방법으로 다시 계산하는 함수가 없음")

    ins, outs = _schemas(row)               # Registry의 extra_inputs는 이름을 스스로 갖고 있어 뺀다
    for key, got in (("input_schema", ins), ("output_schema", outs)):
        if row and not got:
            miss("config/ci_dryrun_calculators.json", f"{key}가 비었음")
    for where, names, want in (("input_labels", v3.get("input_labels"), ins),
                               ("output_labels", v3.get("output_labels"), outs)):
        lost = sorted(set(want) - set(names or []))
        if v3 and lost:
            miss("docs/registry/*.yaml", f"{where}에 없는 항목: {', '.join(lost)}")
    lost = sorted((set(ins) | set(outs)) - set(v3.get("field_labels") or {}))
    if v3 and lost:
        miss("docs/registry/*.yaml", f"field_labels에 이름이 없는 항목: {', '.join(lost)}")

    # 예시가 없는 숫자칸은 잘못 입력해도 그 칸에 안내가 나오지 않는다. 비워 둬도 되는 칸은 괜찮다
    shown = (data["files"]["page_display"].get(slug) or {}).get("inputs") or {}
    for k, kind in ins.items():
        optional = any((shown.get(k) or {}).get(x) is not None for x in ("default", "empty_text"))
        if str(kind) == "number" and not optional \
                and not data["examples"].get(k) and (slug, k) not in data["example_paths"]:
            miss("modules/app_generator.py _PLACEHOLDERS", f"숫자칸 '{k}'의 입력 예시가 없음")

    code = data["code"].get(slug) or {}
    for key, title in (("notice", "결과 안내 문구"), ("footer", "페이지 아래 문구")):
        if not code.get(key):
            miss("docs/calculator_code.yaml", f"{title}({key})가 없어 공용 노무 문구가 나옴")
    if row and not code.get("evidence") and slug not in _OLD_FORMULA and _ignores_formula(row):
        miss("docs/calculator_code.yaml", "식을 쓰지 않는 계산기인데 계산 코드의 근거 문구(evidence)가 없음")
    if row and not row.get("formula") and not code.get("no_formula"):
        miss("docs/calculator_code.yaml", "식이 비어 있는데 no_formula가 없음")
    if slug not in data["providers"]:
        miss("docs/calculator_code.yaml", "글쓰기 도구에 줄 계산 예시(writer_examples)가 없음")
    if run and row:
        _engine(slug, row, ins, outs, code, miss)

    if slug not in data["pages"]:
        miss(f"data/workspace/_site/{slug}/", "만든 페이지가 없음")
    if f"{slug}/index.html" not in data["baseline"]:
        miss(".github/deploy_freeze_baseline.json", "배포 기준선에 없음. 페이지를 커밋한 뒤 deploy_freeze_guard.py update")
    from urllib.parse import quote
    for where, text in (("index.html", data["home"]), ("sitemap.xml", data["sitemap"])):
        if f"/{slug}/" not in text and f"/{quote(slug)}/" not in text and f'"{slug}/' not in text:
            miss(f"data/workspace/_site/{where}", "이 계산기로 가는 주소가 없음")

    for s in sorted(set(v3.get("related_slugs") or []) | set(v2.get("related_slugs") or [])):
        if s not in data["v3"]:
            miss("related_slugs", f"없는 계산기를 가리킴: {s}")
    for e in v3.get("legal_refs") or []:
        if e not in data["legal"]:
            miss("docs/legal_master/*.yaml", f"legal_refs의 '{e}'이(가) 없음")

    law = str(v2.get("law") or "")
    if law:
        watched = {re.sub(r"\s", "", str(t.get("name"))) for t in data["watch"] if slug in (t.get("calculators") or [])}
        names = {m.group(0).strip() for m in _LAW.finditer(law)}
        lost = sorted(n for n in names if re.sub(r"\s", "", n) not in watched)
        if not watched:
            miss("docs/law_watch.yaml", "법령을 쓰는 계산기인데 개정 감시 대상이 하나도 없음")
        elif lost:
            ask("docs/law_watch.yaml", f"이 계산기의 감시 목록에 없는 법령: {', '.join(lost)}")
        if slug not in data["impact"]:
            ask("modules/rms.py IMPACT_MAP", "해마다 바뀌는 요율을 쓰면 그 요율에 연결해야 함")
    elif v2:
        ask("docs/registry_auto.yaml", "law가 비어 있음. 법령을 쓰지 않는 계산기가 맞는지 확인")
    return out


def _schemas(row):
    def parse(v):
        return (json.loads(v) if isinstance(v, str) and v.strip() else v) or {}
    return parse(row.get("input_schema")), parse(row.get("output_schema"))


def _ignores_formula(row) -> bool:
    """식을 바꿔도 계산 코드가 그대로면 식을 쓰지 않는 것이다. 이때 식만 다시 계산하는 점검은 뜻이 없다."""
    from modules.app_generator import _compute_js
    try:
        return not row.get("formula") or _compute_js(row) == _compute_js({**row, "formula": "1+1"})
    except Exception:  # noqa: BLE001 — 만들지 못하는 이유는 _engine이 알린다
        return False


def _engine(slug, row, ins, outs, code, miss):
    """빌드 전 점검과 같은 입력으로 계산 코드를 실제로 실행한다."""
    from modules.app_generator import _compute_js
    from modules.review_center import _check_js_outputs, _node_compute, _smoke_inputs
    where = "modules/app_generator.py _compute_js"
    try:
        js = _compute_js(row)
    except Exception as e:  # noqa: BLE001 — 만들지 못한 이유를 그대로 보여 준다
        miss(where, f"계산 코드를 만들지 못함: {type(e).__name__}: {e}")
        return
    inputs, unresolved = _smoke_inputs(slug, ins)
    if unresolved and code.get("evidence"):
        miss("docs/calculator_code.yaml", f"시험 계산에 쓸 입력(smoke_inputs)이 없음: {', '.join(unresolved)}")
        return
    status, result = _node_compute(js, inputs)
    ok, why = _check_js_outputs(result, outs) if status == "ok" else (False, result)
    if not ok:
        miss(where, f"계산 결과가 나오지 않음: {why}")


def report(slugs=None, data=None, run=True) -> dict:
    data = data or collect()
    return {s: check(s, data, run) for s in (slugs or all_slugs(data))}
