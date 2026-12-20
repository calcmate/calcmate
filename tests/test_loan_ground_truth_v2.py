# -*- coding: utf-8 -*-
"""tests/test_loan_ground_truth_v2.py — CQ-12 대출 Ground Truth v2.0.0 검증

승인된 계약(CQ-12): RD-09=U-1(내부 무반올림, 표시 시 원 단위 1회), RD-08=H-UP(0 이상 사사오입),
D-2/TP-B=TP-B(총액 = 반올림 전 월 상환액 × 회차), RD-05=I-1(총이자 = 반올림 전 총액 − 원금).

V-1: v2 기대값을 운영 코드 없이 Decimal 50자리 독립 산술로 재계산해 정확히 일치(허용오차 0)하는지,
     v2 구조(suite_id·6건·GT7/GT8 미포함·currency_unit 문자열)가 승인 범위와 같은지 확인한다.
V-2: 실제 생성 JS(modules/app_generator.py::_compute_js)를 실제 표시 함수(components.js comma)로
     표시한 값이 v2 기대값과 원 단위로 같은지 확인한다(Node 미설치 시 skip).
V-3: v1.0.0.json이 HEAD 그대로 보존되는지 확인한다.
DB·설정은 사용하지 않는다.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GT_DIR = ROOT / "ground_truth" / "loan-repayment-calculator"
V1_PATH = GT_DIR / "v1.0.0.json"
V2_PATH = GT_DIR / "v2.0.0.json"
COMPONENTS_JS = ROOT / "templates" / "calculators" / "assets" / "components.js"

sys.path.insert(0, str(ROOT))

V2_SUITE_ID = "gt-loan-repayment-v2"
V2_CASE_IDS = [
    "GT1_1억_5%_30년",
    "GT2_1천만_6%_1년",
    "GT3_5천만_15%_5년",
    "GT4_1200만_0%_1년",
    "GT5_3억_4.5%_40년",
    "GT6_1조_5%_30년",
]
QUARANTINED_CASE_IDS = ("GT7_1억_1000%_30년", "GT8_1억_5%_100년")
OUTPUT_FIELDS = ("monthly_payment", "total_payment", "total_interest")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _contract_values(principal, annual_rate, term_years) -> dict:
    """CQ-12 계약값: U-1 내부 무반올림 → TP-B·I-1 → H-UP 원 단위 1회 반올림."""
    with localcontext() as ctx:
        ctx.prec = 50
        p = Decimal(str(principal))
        r = Decimal(str(annual_rate)) / 12 / 100
        n = int(term_years) * 12
        if r == 0:
            m = p / n
        else:
            f = (1 + r) ** n
            m = p * r * f / (f - 1)
        t = m * n
        i = t - p
        q = lambda x: int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        return {"monthly_payment": q(m), "total_payment": q(t), "total_interest": q(i)}


# ── V-1: 구조 ───────────────────────────────────────────────────
def test_v2_suite_structure():
    data = _load(V2_PATH)
    assert data["suite_id"] == V2_SUITE_ID
    assert data["suite_id"] != _load(V1_PATH)["suite_id"]
    assert data["version"] == "2.0.0"
    assert data["calculator_id"] == "loan-repayment-calculator"
    assert data["status"] == "DRAFT"

    cases = data["cases"]
    case_ids = [c["case_id"] for c in cases]
    assert case_ids == V2_CASE_IDS
    assert len(set(case_ids)) == len(case_ids) == 6
    assert not set(QUARANTINED_CASE_IDS) & set(case_ids)

    ids = [c["id"] for c in cases]
    assert len(set(ids)) == 6
    v1_ids = {c["id"] for c in _load(V1_PATH)["cases"]}
    assert not set(ids) & v1_ids, "v2 사례는 v1과 다른 신규 UUID를 써야 한다"

    for c in cases:
        assert c["source"] == "MATHEMATICAL_KNOWN_VALUE"
        assert c["calculator_id"] == "loan-repayment-calculator"
        cu = c["inputs"]["currency_unit"]
        assert isinstance(cu, str) and cu == "0.000001", c["case_id"]
        for f in OUTPUT_FIELDS:
            assert isinstance(c["expected_outputs"][f], int), (c["case_id"], f)


def test_v2_tolerances_recalculated():
    """v2 허용오차는 재산정(2026-12-17)으로 1원 이하. v1.0.0은 DEC-CQ13-10에 따라 수정하지 않는다."""
    for c in _load(V2_PATH)["cases"]:
        for key in ("tolerance", "tolerance_interest", "tolerance_total_payment"):
            if c["case_id"] == "GT4_1200만_0%_1년":
                assert c[key] == 0.0, (c["case_id"], key)
            else:
                assert c[key] == 1.0, (c["case_id"], key)


def test_v2_loads_through_ground_truth_loader():
    from modules.factory.ground_truth.loader import load_suite
    suite = load_suite("loan-repayment-calculator", "v2.0.0")
    assert suite.suite_id == V2_SUITE_ID
    assert [c.case_id for c in suite.cases] == V2_CASE_IDS


# ── V-1: Decimal 독립 산술 ───────────────────────────────────────
@pytest.mark.parametrize("case", _load(V2_PATH)["cases"], ids=lambda c: c["case_id"])
def test_v2_expected_equals_independent_decimal_arithmetic(case):
    inp = case["inputs"]
    got = _contract_values(inp["principal"], inp["annual_rate"], inp["term_years"])
    assert got == {f: case["expected_outputs"][f] for f in OUTPUT_FIELDS}


# ── V-2: 생성 JS 표시값 ──────────────────────────────────────────
def _node_available() -> bool:
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        return True
    except FileNotFoundError:
        return False


def _comma_source() -> str:
    src = COMPONENTS_JS.read_text(encoding="utf-8")
    m = re.search(r"function comma\(n, decimals\) \{.*?\n  \}\n", src, re.S)
    assert m, "components.js에서 comma()를 찾지 못함"
    return m.group(0)


@pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")
def test_v2_expected_equals_generated_js_display():
    from modules.app_generator import _compute_js

    cases = [
        {"case_id": c["case_id"],
         "inputs": {k: c["inputs"][k] for k in ("principal", "annual_rate", "term_years")},
         "expected": c["expected_outputs"]}
        for c in _load(V2_PATH)["cases"]
    ]
    source = (
        "global.window = global;\n"
        + _compute_js({"slug": "loan-repayment-calculator"}) + "\n"
        + _comma_source()
        + f"var cases = {json.dumps(cases, ensure_ascii=False)};\n"
        + "var fields = ['monthly_payment', 'total_payment', 'total_interest'];\n"
        + "var res = cases.map(function (c) {\n"
        + "  var out = window.computeResult(c.inputs);\n"
        + "  var r = {case_id: c.case_id, mismatch: []};\n"
        + "  fields.forEach(function (f) {\n"
        + "    var shown = comma(out[f]);\n"
        + "    var want = (c.expected[f] + 0).toLocaleString();\n"
        + "    if (shown !== want) r.mismatch.push([f, shown, want]);\n"
        + "  });\n"
        + "  return r;\n"
        + "});\n"
        + "process.stdout.write(JSON.stringify(res));\n"
    )
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(source)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=10)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
    results = json.loads(r.stdout.strip())
    assert [x["case_id"] for x in results] == V2_CASE_IDS
    assert all(not x["mismatch"] for x in results), results


# ── V-3: v1.0.0 보존 ─────────────────────────────────────────────
def test_v1_suite_preserved():
    data = _load(V1_PATH)
    assert data["suite_id"] == "gt-loan-repayment-v1"
    case_ids = [c["case_id"] for c in data["cases"]]
    assert len(case_ids) == 8
    assert set(QUARANTINED_CASE_IDS) <= set(case_ids)

    rel = "ground_truth/loan-repayment-calculator/v1.0.0.json"
    try:
        head = subprocess.run(["git", "rev-parse", f"HEAD:{rel}"], cwd=ROOT,
                              capture_output=True, text=True, timeout=10)
        work = subprocess.run(["git", "hash-object", rel], cwd=ROOT,
                              capture_output=True, text=True, timeout=10)
    except FileNotFoundError:
        pytest.skip("git 미설치 환경 — blob 비교 스킵")
    if head.returncode != 0:
        pytest.skip("git 저장소 정보 없음 — blob 비교 스킵")
    assert work.returncode == 0
    assert work.stdout.strip() == head.stdout.strip(), "v1.0.0.json이 HEAD와 달라짐"


def test_v1_immutable_hash():
    """v1.0.0.json 불변 해시 가드 — 내용 변경 시 실패."""
    expected = "2fec0a48774b60927e282dcaa0af6670d38665e3ebd848a3fa8dad572647e952"
    h = hashlib.sha256(V1_PATH.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    assert h == expected, f"v1.0.0.json 해시 변경: {h} != {expected}"


# ── v2.1.0 (GT7/GT8 정정본) ─────────────────────────────────────
V21_PATH = GT_DIR / "v2.1.0.json"
V21_SUITE_ID = "gt-loan-repayment-v2-1"
V21_CASE_IDS = [
    "GT1_1억_5%_30년",
    "GT2_1천만_6%_1년",
    "GT3_5천만_15%_5년",
    "GT4_1200만_0%_1년",
    "GT5_3억_4.5%_40년",
    "GT6_1조_5%_30년",
    "GT7_1억_1000%_30년",
    "GT8_1억_5%_100년",
]


def test_v21_suite_structure():
    data = _load(V21_PATH)
    assert data["suite_id"] == V21_SUITE_ID
    assert data["version"] == "2.1.0"
    assert data["calculator_id"] == "loan-repayment-calculator"
    assert data["status"] == "RELEASED"

    cases = data["cases"]
    case_ids = [c["case_id"] for c in cases]
    assert case_ids == V21_CASE_IDS
    assert len(set(case_ids)) == len(case_ids) == 8

    for c in cases:
        assert c["source"] == "MATHEMATICAL_KNOWN_VALUE"
        assert c["calculator_id"] == "loan-repayment-calculator"
        cu = c["inputs"]["currency_unit"]
        assert isinstance(cu, str) and cu == "0.000001", c["case_id"]
        for f in OUTPUT_FIELDS:
            assert isinstance(c["expected_outputs"][f], int), (c["case_id"], f)


def test_v21_tolerances_one_won():
    for c in _load(V21_PATH)["cases"]:
        for key in ("tolerance", "tolerance_interest", "tolerance_total_payment"):
            if c["case_id"] == "GT4_1200만_0%_1년":
                assert c[key] == 0.0, (c["case_id"], key)
            else:
                assert c[key] == 1.0, (c["case_id"], key)


def test_v21_loads_through_ground_truth_loader():
    from modules.factory.ground_truth.loader import load_suite
    suite = load_suite("loan-repayment-calculator", "2.1.0")
    assert suite.suite_id == V21_SUITE_ID
    assert [c.case_id for c in suite.cases] == V21_CASE_IDS


@pytest.mark.parametrize("case", _load(V21_PATH)["cases"], ids=lambda c: c["case_id"])
def test_v21_expected_equals_independent_decimal_arithmetic(case):
    inp = case["inputs"]
    got = _contract_values(inp["principal"], inp["annual_rate"], inp["term_years"])
    assert got == {f: case["expected_outputs"][f] for f in OUTPUT_FIELDS}


@pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")
def test_v21_expected_equals_generated_js_display():
    from modules.app_generator import _compute_js

    cases = [
        {"case_id": c["case_id"],
         "inputs": {k: c["inputs"][k] for k in ("principal", "annual_rate", "term_years")},
         "expected": c["expected_outputs"]}
        for c in _load(V21_PATH)["cases"]
    ]
    source = (
        "global.window = global;\n"
        + _compute_js({"slug": "loan-repayment-calculator"}) + "\n"
        + _comma_source()
        + f"var cases = {json.dumps(cases, ensure_ascii=False)};\n"
        + "var fields = ['monthly_payment', 'total_payment', 'total_interest'];\n"
        + "var res = cases.map(function (c) {\n"
        + "  var out = window.computeResult(c.inputs);\n"
        + "  var r = {case_id: c.case_id, mismatch: []};\n"
        + "  fields.forEach(function (f) {\n"
        + "    var shown = comma(out[f]);\n"
        + "    var want = (c.expected[f] + 0).toLocaleString();\n"
        + "    if (shown !== want) r.mismatch.push([f, shown, want]);\n"
        + "  });\n"
        + "  return r;\n"
        + "});\n"
        + "process.stdout.write(JSON.stringify(res));\n"
    )
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(source)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=10)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
    results = json.loads(r.stdout.strip())
    assert [x["case_id"] for x in results] == V21_CASE_IDS
    assert all(not x["mismatch"] for x in results), results


def test_v21_ground_truth_gate_passes():
    from modules.factory.gates import GroundTruthGate, QualityGateContext, GateStatus
    from modules.factory.ground_truth.loader import load_suite
    suite = load_suite("loan-repayment-calculator", "2.1.0")
    gate = GroundTruthGate()
    result = gate.execute(QualityGateContext(ground_truth_suite=suite))
    assert result.status == GateStatus.PASS, result.diagnostics

# ── V-4: 모든 RELEASED GT 버전 불변 해시 가드 ─────────────────────
PROTECTED_GT_HASHES = {
    "ground_truth/loan-repayment-calculator/v1.0.0.json": "2fec0a48774b60927e282dcaa0af6670d38665e3ebd848a3fa8dad572647e952",
    "ground_truth/loan-repayment-calculator/v2.1.0.json": "cd9be56ea04f28a7db43026f9bf5c8075b6f73e89fae10ceb1c7be213065c44a",
}


def _all_released_gt_files():
    out = []
    root = ROOT / "ground_truth"
    for p in sorted(root.rglob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and data.get("status") == "RELEASED":
            out.append(p)
    return out


def test_protected_gt_hashes_match():
    for rel, expected in PROTECTED_GT_HASHES.items():
        p = ROOT / rel
        assert p.is_file(), f"보호 대상 GT 파일 없음: {rel}"
        h = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        assert h == expected, f"{rel} 해시 변경: {h} != {expected}"


def test_released_gt_versions_have_hash_guard():
    released = _all_released_gt_files()
    assert released, "RELEASED GT 파일이 하나도 없습니다"
    for p in released:
        rel = p.relative_to(ROOT).as_posix()
        assert rel in PROTECTED_GT_HASHES, (
            f"RELEASED GT 파일에 해시 가드가 없습니다: {rel} — "
            "PROTECTED_GT_HASHES에 해시를 추가하세요"
        )
