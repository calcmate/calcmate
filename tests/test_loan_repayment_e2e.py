# -*- coding: utf-8 -*-
"""CALCMATE-CQ24-FIRST-CALCULATOR-END-TO-END-01 — loan-repayment-calculator 실제 사용 경로 검증.

대상은 Python 재구현이 아니라 운영 엔진(배포 스냅샷 script.js의 window.computeResult)이다.

- 기대값: Decimal(50자리)로 다시 계산한 원리금균등상환 산술값. 운영 JS와 작성·정밀도 경로가
  다르지만 같은 표준 공식이므로 "산술 검산"이지 독립 Ground Truth가 아니다.
- 비교 한계 1e-9(상대)는 정책 허용오차가 아니라 float64 연산 오차 한계다.
- Loan GT v1.0.0은 공식 판정에 쓰지 않는다(CQ-02 승인 결정 ②·③). GT6 BLOCKED,
  GT7·GT8 QUARANTINED 표시가 유지되는지만 확인하고, 값은 관찰 기록만 한다.
- 이미 확인된 결함은 xfail(strict=True)로 고정한다 — 고쳐지면 XPASS로 실패해 갱신을 강제한다.
- 운영 파일은 읽기만 한다(DB는 mode=ro).
"""
import json
import re
import shutil
import sqlite3
import subprocess
from decimal import Decimal, getcontext
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SLUG = "loan-repayment-calculator"
SITE = ROOT / "data" / "workspace" / "_site" / SLUG
GT_FILE = ROOT / "ground_truth" / SLUG / "v1.0.0.json"
JSDOM = ROOT / "frontend" / "node_modules" / "jsdom"
DB = ROOT / "data" / "blog_auto.db"
REL_BOUND = 1e-9

getcontext().prec = 50


def _node() -> str:
    exe = shutil.which("node")
    if not exe:
        pytest.fail("BLOCKED: node 실행 파일 없음 — 운영 JS를 실행할 수 없음")
    return exe


def _compute_block(src: str) -> str:
    i = src.find("window.computeResult = function")
    assert i >= 0, "computeResult 정의 없음"
    return src[i:src.index("\n};", i) + 3].strip()       # 새 화면은 뒤에 화면 설정이 이어진다


def _run_node(script: str, tmp_path: Path, payload) -> object:
    js = tmp_path / "run.cjs"
    js.write_text(script, encoding="utf-8")
    data = tmp_path / "payload.json"
    data.write_text(json.dumps(payload), encoding="utf-8")
    r = subprocess.run([_node(), str(js), str(data)], capture_output=True, text=True,
                       encoding="utf-8", timeout=120)
    assert r.returncode == 0, f"node 실패: {r.stderr[-2000:]}"
    return json.loads(r.stdout)


_ENGINE_RUNNER = r"""
const fs = require("fs"), vm = require("vm");
const p = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const ctx = { window: {}, Number, Math }; vm.createContext(ctx);
vm.runInContext(p.code, ctx);
const out = p.cases.map(c => {
  try { const o = ctx.window.computeResult(c);
        if (o && o._error) return { error: o._error };
        if (o === null) return null;
        return { m: o.monthly_payment, t: o.total_payment, i: o.total_interest,
                 keys: Object.keys(o), notices: o.notices, formula: o._formula }; }
  catch (e) { return { error: String(e) }; }
});
process.stdout.write(JSON.stringify(out));
"""


def _engine(tmp_path, cases):
    code = _compute_block((SITE / "script.js").read_text(encoding="utf-8"))
    # JSON은 NaN/Infinity를 못 담으므로 문자열 토큰으로 넘겨 JS에서 복원하지 않는다 —
    # 비유한 입력은 아래 _INVALID에서 문자열 그대로 넘겨 JS의 Number.isFinite 경로를 탄다.
    return _run_node(_ENGINE_RUNNER, tmp_path, {"code": code, "cases": cases})


def _ref(principal, rate, years):
    """Decimal 원리금균등상환 산술값 (산술 검산용, GT 아님)."""
    P, n = Decimal(str(principal)), Decimal(str(years)) * 12
    r = Decimal(str(rate)) / Decimal(1200)
    if r == 0:
        m = P / n
        return float(m), float(P), 0.0
    f = (1 + r) ** n
    m = P * r * f / (f - 1)
    t = m * n
    return float(m), float(t), float(t - P)


def _close(a, b):
    return abs(a - b) <= REL_BOUND * max(1.0, abs(b))


# ── A. Build 재현성 / Spec ↔ 엔진 입력 계약 ───────────────────────────────────

_D1_STRICT_READ = '  var annual_rate = inputs["annual_rate"];\n'
# BD-05: 정수 회차 검사 — 2026-12-14 재빌드(2ee916c)부터 배포본에도 반영됨
_BD05_INTEGER_TERM = 'if (!Number.isInteger(n)) { return {_error: "non_integer_term"}; }'


def test_generator_compute_matches_deployed_snapshot():
    """2026-12-14 재빌드(2ee916c) 이후 배포본은 CQ24-D1(연이율 엄격 읽기)·BD-05(정수 회차 검사)가
    반영된 현재 생성기 출력과 computeResult가 정확히 같아야 한다."""
    from modules import app_generator as AG
    generated = AG._compute_js({"slug": SLUG})
    deployed = _compute_block((SITE / "script.js").read_text(encoding="utf-8"))
    assert _D1_STRICT_READ in generated
    assert generated.count(_BD05_INTEGER_TERM) == 1
    assert deployed == generated.strip(), "현재 생성기 출력과 배포본의 computeResult가 다름"


def _sm_config() -> dict:
    html = (SITE / "index.html").read_text(encoding="utf-8")
    m = re.search(r"SM_CONFIG\s*=\s*(\{.*?\});?\s*</script>", html, re.S)
    assert m, "SM_CONFIG 없음"
    return json.loads(m.group(1))


def _db_row() -> dict:
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        row = con.execute("select * from calculators where slug=?", (SLUG,)).fetchone()
    finally:
        con.close()
    assert row is not None, "DB에 loan-repayment-calculator 없음"
    return dict(row)


INPUTS = ["principal", "annual_rate", "term_years", "term_months", "repay_type", "grace_months"]      # AP-9.1
OUTPUTS = ["monthly_payment", "last_payment", "total_interest", "total_payment"]


def test_spec_inputs_outputs_match_engine_contract():
    row = _db_row()
    in_keys = list(json.loads(row["input_schema"]).keys())
    out_keys = list(json.loads(row["output_schema"]).keys())
    cfg = _sm_config()
    assert [f["name"] for f in cfg["inputs"]] == in_keys == INPUTS
    assert [o["key"] for o in cfg["outputs"]] == out_keys == OUTPUTS
    assert cfg["primaryOutput"] == "monthly_payment"
    block = _compute_block((SITE / "script.js").read_text(encoding="utf-8"))
    for k in in_keys:
        assert f'inputs["{k}"]' in block
    for k in out_keys:
        assert f'out["{k}"]' in block


# ── B. Reference 산술 검산 / CalculationResult ────────────────────────────────

NORMAL = [
    (100000000, 5, 30), (10000000, 6, 1), (50000000, 15, 5), (12000000, 0, 1),
    (300000000, 4.5, 40), (10000000, 5, 3), (1, 0.01, 1), (1000, 99, 1), (100000000, 3.5, 0.5),
]


def test_engine_normal_cases_match_decimal_arithmetic(tmp_path):
    res = _engine(tmp_path, [{"principal": p, "annual_rate": a, "term_years": y} for p, a, y in NORMAL])
    for (p, a, y), o in zip(NORMAL, res):
        assert o is not None and "error" not in o, (p, a, y, o)
        m, t, i = _ref(p, a, y)
        assert _close(o["m"], m) and _close(o["t"], t) and _close(o["i"], i), ((p, a, y), o, (m, t, i))
        assert {k for k in o["keys"] if not k.startswith("_")} == {"notices", *OUTPUTS}
        assert bool(o["notices"]) == (a > 20)      # 법정 최고이자율을 넘을 때만 경고한다
        # 계약: total = monthly × 개월수, interest = total − principal (반올림 없는 float)
        assert _close(o["t"], o["m"] * y * 12) or a == 0
        assert _close(o["i"], o["t"] - p)


_INVALID = [
    {"principal": 0, "annual_rate": 5, "term_years": 30},
    {"principal": -1, "annual_rate": 5, "term_years": 30},
    {"principal": 1e8, "annual_rate": -1, "term_years": 30},
    {"principal": 1e8, "annual_rate": 5, "term_years": 0},
    {"principal": 1e8, "annual_rate": 5, "term_years": -1},
    {"principal": "abc", "annual_rate": 5, "term_years": 30},
    {"principal": 1e8, "annual_rate": 5, "term_years": "x"},
    {"annual_rate": 5, "term_years": 30},
    {"principal": 1e308, "annual_rate": 5, "term_years": 30},
]


def test_engine_invalid_inputs_return_error(tmp_path):
    """잘못된 입력은 null이 아니라 _error 객체를 반환한다(2ee916c 재빌드 이후 배포본 계약):
    8건 invalid_input, 1e308 원금은 overflow."""
    res = _engine(tmp_path, _INVALID)
    assert res[:-1] == [{"error": "invalid_input"}] * (len(_INVALID) - 1), res
    assert res[-1] == {"error": "overflow"}, res


def test_no_llm_path_in_compute():
    block = _compute_block((SITE / "script.js").read_text(encoding="utf-8"))
    for bad in ("fetch(", "XMLHttpRequest", "openai", "anthropic", "gemini", "/api/"):
        assert bad not in block


# ── C. Ground Truth (판정 없음 — 상태 유지 확인 + 관찰 기록) ─────────────────

def test_ground_truth_status_preserved_and_engine_matches_arithmetic(tmp_path):
    suite = json.loads(GT_FILE.read_text(encoding="utf-8"))
    cases = suite["cases"]
    assert len(cases) == 8 and suite["status"] == "DRAFT"
    # v1.0.0 (root)은 모든 notes가 비어 있다 — quarantined/blocked 표시는 v1.2.0·docs에 기록된다.
    assert all(not c["notes"] for c in cases), "v1.0.0.json notes가 변경됨 (불변 대상)"
    res = _engine(tmp_path, [c["inputs"] for c in cases])
    observed = []
    for idx, (c, o) in enumerate(zip(cases, res), start=1):
        m, t, i = _ref(**{"principal": c["inputs"]["principal"], "rate": c["inputs"]["annual_rate"],
                          "years": c["inputs"]["term_years"]})
        assert _close(o["m"], m) and _close(o["t"], t) and _close(o["i"], i), (idx, o, (m, t, i))
        e = c["expected_outputs"]
        observed.append({"gt": f"GT{idx}", "d_monthly": round(o["m"] - e["monthly_payment"], 4),
                         "d_total": round(o["t"] - e["total_payment"], 4),
                         "d_interest": round(o["i"] - e["total_interest"], 4)})
    print("\nLOAN_GT_OBSERVED (공식 판정 아님):", json.dumps(observed, ensure_ascii=False))


# ── D. UI (배포 페이지 + API 미리보기) ───────────────────────────────────────

_UI_RUNNER = r"""
const fs = require("fs");
const p = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const { JSDOM } = require(p.jsdom);
const out = p.cases.map(vals => {
  const dom = new JSDOM(p.html, { runScripts: "dangerously", pretendToBeVisual: true,
                                  url: "https://example.invalid/" + p.slug + "/" });
  const w = dom.window; w.gtag = function () {}; w.console.log = function () {};
  if (p.script) w.eval(p.script);
  const d = w.document;
  for (const k of Object.keys(vals)) { d.getElementById("in_" + k).value = vals[k]; }
  w.calculate();
  const g = id => { const e = d.getElementById(id); return e ? e.textContent.trim() : null; };
  const won = k => { const e = d.querySelector(`.pg-rows [data-out="${k}"]`); return e ? e.textContent.trim().replace(/원$/, "") : null; };
  return { m: g("pg-main").replace(/원$/, ""), t: won("total_payment"), i: won("total_interest"),
           formula: g("pg-premises-list"), error: g("calc-error") };
});
process.stdout.write(JSON.stringify(out));
"""


def _ui(tmp_path, cases, html=None, script=None):
    if not JSDOM.is_dir():
        pytest.fail("BLOCKED: frontend/node_modules/jsdom 없음 — UI 검증 불가")
    if html is None:
        html = (SITE / "index.html").read_text(encoding="utf-8")
        script = (SITE / "script.js").read_text(encoding="utf-8")
    return _run_node(_UI_RUNNER, tmp_path, {"jsdom": str(JSDOM), "html": html, "script": script,
                                            "slug": SLUG, "cases": cases})


def _won(x):
    return f"{round(x):,}"


UI_OK = [("100000000", "5", "30"), ("300000000", "4.5", "40"), ("12000000", "0", "1")]
UI_BAD = [("", "", ""), ("0", "5", "30"), ("abc", "5", "30"), ("100000000", "5", "0")]


def _as_inputs(rows):
    return [{"principal": p, "annual_rate": a, "term_years": y} for p, a, y in rows]


def test_ui_renders_engine_values_and_errors(tmp_path):
    res = _ui(tmp_path, _as_inputs(UI_OK + UI_BAD))
    for (p, a, y), o in zip(UI_OK, res[:len(UI_OK)]):
        m, t, i = _ref(float(p), float(a), float(y))
        assert (o["m"], o["t"], o["i"]) == (_won(m), _won(t), _won(i)), o
        assert o["error"] in (None, "") and "원리금균등상환" in o["formula"]
    for o in res[len(UI_OK):]:
        assert o["error"] == "입력값을 확인해주세요." and o["m"] == "-", o


# CQ24-D1: 2026-12-14 재빌드(2ee916c) 배포 후 연이율 빈칸은 거절된다(이전 xfail 해제).
def test_ui_blank_rate_is_rejected(tmp_path):
    (o,) = _ui(tmp_path, _as_inputs([("100000000", "", "30")]))
    assert o["error"] == "입력값을 확인해주세요."


# ── D1 수정 검증: 현재 생성기 출력(메모리에서만 생성, 파일 쓰기 없음) ───────────

@pytest.fixture(scope="module")
def generated_files():
    from modules import app_generator as AG
    files = AG.generate_calculator(_db_row(), {})
    assert files.get("_formula_valid") is True
    return files


def test_generated_spec_marks_loan_inputs_required(generated_files):
    m = re.search(r"SM_CONFIG\s*=\s*(\{.*?\});?\s*</script>", generated_files["index.html"], re.S)
    cfg = json.loads(m.group(1))
    assert [(f["name"], f.get("required")) for f in cfg["inputs"]] == [(k, True) for k in INPUTS]


def test_generated_engine_distinguishes_missing_null_blank_and_zero(tmp_path, generated_files):
    code = _compute_block(generated_files["script.js"])
    res = _run_node(_ENGINE_RUNNER, tmp_path, {"code": code, "cases": [
        {"principal": 1e8, "term_years": 30},                       # 누락
        {"principal": 1e8, "annual_rate": None, "term_years": 30},   # null (required 빈칸)
        {"principal": 1e8, "annual_rate": "", "term_years": 30},     # 빈 문자열
        {"principal": 12000000, "annual_rate": 0, "term_years": 1},  # 명시적 0%
        {"principal": 1e8, "annual_rate": 5, "term_years": 30},      # 정상
    ]})
    assert res[:3] == [{"error": "invalid_input"}, {"error": "invalid_input"}, {"error": "invalid_input"}], res
    assert (res[3]["m"], res[3]["t"], res[3]["i"]) == (1000000, 12000000, 0)
    m, t, i = _ref(1e8, 5, 30)
    assert _close(res[4]["m"], m) and _close(res[4]["t"], t) and _close(res[4]["i"], i)


def test_generated_ui_blank_and_garbage_rate_rejected_zero_accepted(tmp_path, generated_files):
    res = _ui(tmp_path, _as_inputs([
        ("100000000", "", "30"), ("100000000", "   ", "30"), ("100000000", "abc", "30"),
        ("12000000", "0", "1"), ("100000000", "5", "30"), ("", "5", "30"),
    ]), html=generated_files["index.html"], script=generated_files["script.js"])
    for o in res[:3] + [res[5]]:
        assert o["error"] == "입력값을 확인해주세요." and o["m"] == "-", o
    assert (res[3]["m"], res[3]["t"], res[3]["i"]) == ("1,000,000", "12,000,000", "0")
    assert res[3]["error"] in (None, "")
    m, t, i = _ref(1e8, 5, 30)
    assert (res[4]["m"], res[4]["t"], res[4]["i"]) == (_won(m), _won(t), _won(i))


def test_required_flag_only_on_loan(generated_files):
    """components.js의 required 분기는 플래그가 있는 필드에만 적용된다 — 다른 계산기 SM_CONFIG에는 없음."""
    from modules import app_generator as AG
    other = AG._sm_config({"slug": "bmi-calculator", "input_schema": {"height": {"type": "number"},
                                                                     "weight": {"type": "number"}},
                           "output_schema": {"bmi": {"type": "number"}}}, {})
    assert all("required" not in f for f in other["inputs"])


# ── Build 게이트: 현재 정책상 Step 6(SKIPPED=미통과)이 대출계산기 Build를 차단함을 고정 ──

# ── BD-05 정수 상환 횟수: 생성기 검증(메모리 생성, 파일 쓰기 없음) / 배포본 미반영 고정 ─────────

_BD05_NON_INTEGER = [1.1, 0.0001]            # n = 13.2 / 0.0012 → 거절
_BD05_INTEGER = [1 / 12, 0.5, 2.5]           # n = 1 / 6 / 30 → 정상 계산


# BD-05: 2026-12-14 재빌드(2ee916c) 배포 후 배포본도 비정수 상환 횟수를 거절한다(이전 xfail 해제).
def test_deployed_engine_rejects_non_integer_term(tmp_path):
    res = _engine(tmp_path, [{"principal": 1e8, "annual_rate": 5, "term_years": y} for y in _BD05_NON_INTEGER])
    assert res == [{"error": "non_integer_term"}] * len(_BD05_NON_INTEGER), res


def test_generated_engine_rejects_non_integer_term_keeps_integer_terms(tmp_path, generated_files):
    code = _compute_block(generated_files["script.js"])
    cases = ([{"principal": 1e8, "annual_rate": 5, "term_years": y} for y in _BD05_NON_INTEGER]
             + [{"principal": 1e8, "annual_rate": 5, "term_years": y} for y in _BD05_INTEGER]
             + [{"principal": 12000000, "annual_rate": 0, "term_years": 1}]          # 0% 회귀
             + [{"principal": p, "annual_rate": a, "term_years": y} for p, a, y in NORMAL]
             + _INVALID)
    res = _run_node(_ENGINE_RUNNER, tmp_path, {"code": code, "cases": cases})
    k = len(_BD05_NON_INTEGER)
    assert res[:k] == [{"error": "non_integer_term"}] * k, res[:k]
    for y, o in zip(_BD05_INTEGER, res[k:k + len(_BD05_INTEGER)]):
        m, t, i = _ref(1e8, 5, y)
        assert o is not None and _close(o["m"], m) and _close(o["t"], t) and _close(o["i"], i), (y, o)
    j = k + len(_BD05_INTEGER)
    assert (res[j]["m"], res[j]["t"], res[j]["i"]) == (1000000, 12000000, 0)
    for (p, a, y), o in zip(NORMAL, res[j + 1:j + 1 + len(NORMAL)]):
        m, t, i = _ref(p, a, y)
        assert _close(o["m"], m) and _close(o["t"], t) and _close(o["i"], i), (p, a, y, o)
    # _INVALID: 8 invalid_input + 1 overflow (1e308 principal)
    invalid_res = res[j + 1 + len(NORMAL):]
    assert len(invalid_res) == len(_INVALID)
    assert invalid_res[:-1] == [{"error": "invalid_input"}] * (len(_INVALID) - 1)
    assert invalid_res[-1] == {"error": "overflow"}


def test_build_gate_blocks_loan_on_skipped_step6(generated_files):
    """review_center.pre_build_qa의 CODE_BASED Step 6은 formula 재현 대신 실제 script.js를
    Node로 실행해 판정한다(D35, 2026-12-13). D36 이후 대출(비법정)은 Step 10도 PASS이므로
    전 단계 PASS가 정상이다 — Step 6이 skip 우회가 아니라 실제 JS 계산으로 통과했는지 고정한다."""
    from modules.review_center import pre_build_qa
    prev = {fn: (SITE / fn).read_text(encoding="utf-8") for fn in ("index.html", "style.css", "script.js")}
    steps = {s["step"]: s for s in pre_build_qa(_db_row(), {}, prev_files=prev)}
    assert steps[6]["skipped"] is False and "실제 JS 계산" in steps[6]["detail"]
    assert steps[6]["passed"] is True, steps[6]


# ── E. API 계약 (조회 전용, DB는 mode=ro) ────────────────────────────────────

@pytest.fixture
def api_client(monkeypatch):
    from fastapi.testclient import TestClient
    from api.main import app
    from api.services import calculator_service as cs

    row = _db_row()

    def _fake(slug):
        if slug != SLUG:
            raise cs.CalculatorNotFound(slug)
        return dict(row), {SLUG: {}}, {"_root": str(ROOT)}

    monkeypatch.setattr(cs, "_get_calc_or_raise", _fake)
    return TestClient(app)


def test_api_formula_and_not_found_contract(api_client):
    r = api_client.get(f"/api/calculators/{SLUG}/formula")
    body = r.json()
    assert r.status_code == 200 and body["success"] is True
    assert list(body["data"]["input_schema"].keys()) == INPUTS
    r = api_client.get("/api/calculators/no-such-calculator-cq24/formula")
    assert r.status_code == 200 and r.json()["success"] is False
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_api_preview_serves_deployed_engine_and_renders(api_client, tmp_path):
    body = api_client.get(f"/api/calculators/{SLUG}/preview").json()
    assert body["success"] is True and body["data"]["previewable"] is True
    html = body["data"]["html"]
    deployed = _compute_block((SITE / "script.js").read_text(encoding="utf-8"))
    assert deployed.split("\n", 1)[1][:400] in html, "미리보기 HTML의 computeResult가 배포본과 다름"
    (o,) = _ui(tmp_path, _as_inputs([("100000000", "5", "30")]), html=html, script=None)
    m, t, i = _ref(1e8, 5, 30)
    assert (o["m"], o["t"], o["i"]) == (_won(m), _won(t), _won(i)), o


# ── F. Content ↔ 엔진 ───────────────────────────────────────────────────────

def _plan(principal, rate, n, method, wait=0):
    """달마다 남은 원금을 줄여 가며 구한 (거치 뒤 첫 달, 마지막 달, 총이자). 계산기의 공식과 다른 방법이다."""
    left, r, total, paid = Decimal(principal), Decimal(rate) / 1200, Decimal(0), []
    k = n - wait
    level = left * r * (1 + r) ** k / ((1 + r) ** k - 1)
    for month in range(1, n + 1):
        interest = left * r
        part = Decimal(0) if month <= wait else Decimal(principal) / k if method == "원금균등" else level - interest
        left -= part
        total += interest
        paid.append(part + interest)
    return paid[wait], paid[-1], total


def test_content_worked_examples_match_schedule():
    """본문의 계산 예시 3개가 달마다 계산한 상환표와 같다."""
    text = re.sub(r"<[^>]+>", " ", (SITE / "index.html").read_text(encoding="utf-8"))
    text = text[text.index("예시 1 — "):]
    parts = re.split(r"예시 \d — ", text)[1:4]
    for part, (method, wait) in zip(parts, (("원리금균등", 0), ("원금균등", 0), ("원리금균등", 12))):
        assert part.startswith(f"{method}, 300,000,000원, 연 4%, 30년")
        first, last, interest = _plan(300_000_000, 4, 360, method, wait)
        assert _won(first) + "원" in part and _won(interest) + "원" in part, (method, wait)
        if method == "원금균등":
            assert _won(last) + "원" in part
        if wait:
            assert f"거치 {wait}개월" in part and "1,000,000원" in part
