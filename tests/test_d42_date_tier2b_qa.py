# -*- coding: utf-8 -*-
"""D42(2026-12-14): 날짜형·Tier2-B 계산기의 Step 3~7/9를 건너뛰지 않고 실제 검사한다.

- D42-a: 날짜형(퇴직금 등)도 out_* 구조이므로 Step 3·5는 일반 검사, Step 4는 JS 출력 기록 여부.
- D42-b: Tier2-B(예전 군 전역일 페이지를 견본으로 둔 것)는 인라인 스크립트를 Node로 실제 실행해 Python 기준값과 대조.
운영 DB/_site를 쓰지 않는다(HTML 문자열과 dict만 사용, _site는 읽기만).
"""
import shutil
from pathlib import Path

import pytest

import modules.review_center as RC

ROOT = Path(__file__).resolve().parent.parent
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")

T2B_INS = {"enlistment_date": {"type": "date"}, "branch": {"type": "select"}}
T2B_OUTS = {"discharge_date": {}, "remaining_days": {}, "progress_pct": {}}


_MILITARY_DUTY_MONTHS = {"army": 18, "marine": 18, "navy": 20, "air_force": 21, "social_service": 21}
_MILITARY_BRANCH_NAMES = {"army": "육군", "marine": "해병대", "navy": "해군",
                          "air_force": "공군", "social_service": "사회복무요원"}


def _ref_military_discharge(enlistment_iso: str, branch: str) -> str:
    """관행 계산식: 입영일 + N개월 (민법 제160조 — 해당일 존재 시 전날, 없으면 말일). 'YYYY년 M월 D일' 텍스트로 반환."""
    import calendar
    from datetime import date, timedelta
    y, m, d = (int(x) for x in enlistment_iso.split("-"))
    tm = m - 1 + _MILITARY_DUTY_MONTHS[branch]
    ty, nm = y + tm // 12, tm % 12 + 1
    last = calendar.monthrange(ty, nm)[1]
    if d <= last:
        dc = date(ty, nm, d) - timedelta(days=1)
    else:
        dc = date(ty, nm, last)
    return f"{dc.year}년 {dc.month}월 {dc.day}일"


def _military_qa_cases():
    rx_rem = r"^(D-\d+|D-Day \(오늘 전역\)|전역 완료)$"
    rx_pct = r"^(\d|[1-9]\d|100)%$"
    cases = []
    for en, br in [("2025-01-15", "army"), ("2025-01-15", "navy"), ("2025-01-15", "air_force"),
                   ("2025-01-15", "marine"), ("2025-01-15", "social_service"),
                   ("2025-01-31", "navy"), ("2027-06-01", "army"), ("2024-02-29", "army"),
                   ("2025-05-31", "air_force"),
                   # 날짜 경계값: 연말/연초, 윤년 전역, 31일→30일/2월 말일 클램프
                   ("2024-12-31", "army"), ("2022-08-29", "army"),
                   ("2025-03-31", "navy"), ("2025-08-31", "army"),
                   ("2025-12-31", "air_force"), ("2024-02-29", "navy")]:
        cases.append(({"enlistment_date": en, "branch": br},
                      {"discharge_date": _ref_military_discharge(en, br),
                       "service_period": f"{_MILITARY_BRANCH_NAMES[br]} {_MILITARY_DUTY_MONTHS[br]}개월",
                       "remaining_days": ("re", rx_rem), "progress_pct": ("re", rx_pct)}))
    return cases


@pytest.fixture(autouse=True)
def _sample_spec(monkeypatch):
    spec = {"qa_cases": _military_qa_cases}
    monkeypatch.setattr("modules.app_factory.get_tier2b_spec",
                        lambda slug: spec if slug == "military-discharge-date" else None)


def _t2b_html(months_army=18, drop_id=None):
    html = (ROOT / "tests/fixtures/tier2b_sample/index.html").read_text(encoding="utf-8")
    if drop_id:
        html = html.replace(f'id="{drop_id}"', 'id="zz_removed"')
    return html


def _t2b_js(months_army=18):
    js = (ROOT / "tests/fixtures/tier2b_sample/script.js").read_text(encoding="utf-8")
    if months_army != 18:
        js = js.replace("army:18,", f"army:{months_army},")
    return js


# ── 기준값 함수 ─────────────────────────────────────────────

@pytest.mark.parametrize("en,br,want", [
    ("2025-01-15", "army", "2026년 7월 14일"),
    ("2025-01-31", "navy", "2026년 9월 30일"),
    ("2024-02-29", "army", "2025년 8월 28일"),
    ("2025-05-31", "air_force", "2027년 2월 28일"),
    ("2027-06-01", "army", "2028년 11월 30일"),
])
def test_reference_matches_existing_military_cases(en, br, want):
    assert _ref_military_discharge(en, br) == want


def test_inline_scripts_skip_src_and_jsonld():
    html = ('<script async src="x.js"></script><script type="application/ld+json">{"a":1}</script>'
            '<script>var A=1;</script><script type="text/javascript">var B=2;</script>')
    s = RC._inline_scripts(html)
    assert "var A=1;" in s and "var B=2;" in s and '"a":1' not in s


# ── D42-b: Tier2-B 실제 실행 ────────────────────────────────

@needs_node
def test_tier2b_live_html_all_steps_pass():
    res = {r["step"]: r for r in RC._tier2b_steps("military-discharge-date", _t2b_html(), T2B_INS, T2B_OUTS, js=_t2b_js())}
    assert set(res) == {3, 4, 5, 6, 7, 9}
    for s, r in res.items():
        assert r["passed"] and not r["skipped"], (s, r["detail"])
    expected_cases = len(_military_qa_cases())
    assert f"{expected_cases}개 케이스" in res[6]["detail"]


@needs_node
def test_tier2b_wrong_duty_months_fails_step6():
    res = {r["step"]: r for r in RC._tier2b_steps("military-discharge-date", _t2b_html(months_army=21),
                                                   T2B_INS, T2B_OUTS, js=_t2b_js(months_army=21))}
    assert res[6]["passed"] is False and res[6]["skipped"] is False
    assert "기준값 불일치" in res[6]["detail"]


def test_tier2b_missing_output_id_fails_step3():
    res = {r["step"]: r for r in RC._tier2b_steps("military-discharge-date", _t2b_html(drop_id="progress_pct"),
                                                   T2B_INS, T2B_OUTS, js=_t2b_js())}
    assert res[3]["passed"] is False and "progress_pct" in res[3]["detail"]


@needs_node
def test_tier2b_script_error_fails_step7():
    js = _t2b_js().replace("function calculate(){", "function calculate(){ undefinedFn();")
    res = {r["step"]: r for r in RC._tier2b_steps("military-discharge-date", _t2b_html(), T2B_INS, T2B_OUTS, js=js)}
    assert res[7]["passed"] is False and res[6]["passed"] is False


def test_tier2b_without_cases_is_blocking_skip():
    res = {r["step"]: r for r in RC._tier2b_steps("unknown-tier2b", _t2b_html(), T2B_INS, T2B_OUTS, js=_t2b_js())}
    for s in (5, 6, 7):
        assert res[s]["skipped"] and res[s]["skip_reason"] == "tier2b_cases_missing"
    gate = RC_gate([r for r in res.values()])
    assert gate is False


def test_tier2b_node_unavailable_is_blocking_skip(monkeypatch):
    monkeypatch.setattr(RC, "_node_run_inline", lambda *a, **k: ("no_node", "Node.js 미설치"))
    res = {r["step"]: r for r in RC._tier2b_steps("military-discharge-date", _t2b_html(), T2B_INS, T2B_OUTS, js=_t2b_js())}
    for s in (5, 6, 7):
        assert res[s]["skipped"] and res[s]["skip_reason"] == "node_unavailable"


def RC_gate(steps):
    from api.services.calculator_service import evaluate_build_qa_gate
    out = evaluate_build_qa_gate(steps, snapshot_dir_absent=False)
    return out[0] if isinstance(out, tuple) else bool(out.get("ok", out.get("passed")))


# ── D42-a: 날짜형 Step 3~5 ─────────────────────────────────

def _date_steps(html, js):
    from modules.config_loader import load_config
    calc = {"slug": "test-date", "compute_type": "date_based",
            "input_schema": {"start_date": {"type": "date"}},
            "output_schema": {"end_value": {"label": "결과"}}, "formula": ""}
    res = RC.pre_build_qa(calc, load_config(), files={"index.html": html, "script.js": js, "style.css": ""})
    return {r["step"]: r for r in res}


def test_date_based_steps_345_pass_when_output_wired():
    r = _date_steps('<span id="out_end_value"></span>', 'out["end_value"] = 1;')
    for s in (3, 4, 5):
        assert r[s]["passed"] and not r[s]["skipped"], (s, r[s]["detail"])


def test_date_based_missing_html_output_fails_step3():
    r = _date_steps('<span id="out_other"></span>', 'out["end_value"] = 1;')
    assert r[3]["passed"] is False and r[3]["skipped"] is False


def test_date_based_output_not_written_by_js_fails_step4():
    r = _date_steps('<span id="out_end_value"></span>', 'out["other"] = 1;')
    assert r[4]["passed"] is False and "end_value" in r[4]["detail"]
