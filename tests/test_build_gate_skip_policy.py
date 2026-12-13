# -*- coding: utf-8 -*-
"""CALCMATE-CQ05-BUILD-GATE-SKIPPED-POLICY-01 — Build gate의 조건부 비차단 skip.

정책: SKIPPED는 PASS가 아니다. Build를 막지 않는 skip은 Step 8(직전 스냅샷 대비 요율 변경 감지)의
"no_prior_snapshot" 하나뿐이고, Build 시작 시점에 스냅샷 디렉터리가 없을 때(진짜 최초 Build)만이다.
그 외 FAILED·SKIPPED·사유 불명은 차단한다. formula/HTML 게이트는 그대로다.

build_calculator()의 외부 의존(계산기 조회·생성기·HTML 검사·QA 단계 목록)만 대역으로 바꾸고,
판정 로직과 스냅샷 쓰기(tmp_path 아래 _site)는 실제 코드를 그대로 실행한다. 운영 _site·DB·Registry 무접근.
"""
import copy

import pytest

import api.services.calculator_service as svc
import modules.app_generator as AG
import modules.review_center as RC

SLUG = "build-gate-skip-test"
FILES = {"index.html": "<html>ok</html>", "style.css": "body{}", "script.js": "var A=1;", "_formula_valid": True,
         "_formula_msg": "OK"}


def _step(n, passed=True, skipped=False, **extra):
    return {"step": n, "label": f"step{n}", "passed": passed, "skipped": skipped, "detail": "d", **extra}


def _first_build_step8():
    return _step(8, passed=False, skipped=True, skip_reason="no_prior_snapshot")


def _steps(step8=None, **overrides):
    steps = [_step(n) for n in range(1, 11) if n != 8]
    steps.insert(7, step8 if step8 is not None else _first_build_step8())
    for n, s in overrides.items():
        steps[int(n[1:]) - 1] = s
    return steps


@pytest.fixture
def env(tmp_path, monkeypatch):
    cfg = {"_root": str(tmp_path)}
    calc = {"slug": SLUG, "id": "calc_gate"}
    state = {"steps": _steps(), "files": dict(FILES), "html_ok": True}
    monkeypatch.setattr(svc, "_get_calc_or_raise", lambda slug: (calc, {}, cfg))
    monkeypatch.setattr(AG, "generate_calculator", lambda calc_, cfg_: dict(state["files"]))
    monkeypatch.setattr(RC, "validate_html_js_completeness",
                        lambda html: (state["html_ok"], "ok" if state["html_ok"] else "HTML 불완전", []))
    monkeypatch.setattr(RC, "pre_build_qa", lambda calc_, cfg_, prev_files=None, files=None: copy.deepcopy(state["steps"]))
    site = tmp_path / "data" / "workspace" / "_site" / SLUG
    return {"state": state, "site": site}


# 1 · 6 — 진짜 최초 Build: Step 8만 비차단, Step 8은 여전히 passed=False, 감사 정보 기록
def test_true_first_build_allows_only_step8_no_prior_snapshot(env):
    assert not env["site"].exists()
    r = svc.build_calculator(SLUG)
    assert r["ok"] is True and r["qa_ok"] is True, r
    step8 = next(s for s in r["qa_steps"] if s["step"] == 8)
    assert step8["passed"] is False and step8["skipped"] is True        # SKIPPED는 PASS로 바뀌지 않는다
    assert r["non_blocking_skips"] == [step8]
    assert (env["site"] / "index.html").is_file()


# 2 — 디렉터리가 이미 있으면(파일 없음 / 빈 파일) 최초 Build가 아니므로 차단
@pytest.mark.parametrize("layout", ["empty_dir", "empty_index"])
def test_existing_snapshot_dir_without_files_is_not_first_build(env, layout):
    env["site"].mkdir(parents=True)
    if layout == "empty_index":
        (env["site"] / "index.html").write_text("", encoding="utf-8")
    before = sorted(p.name for p in env["site"].iterdir())
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["snapshot_dir"] is None
    assert r["non_blocking_skips"] == []
    assert sorted(p.name for p in env["site"].iterdir()) == before       # 스냅샷을 쓰지 않음


# 3 — Step 8의 다른 skip 사유 / 사유 누락은 차단
@pytest.mark.parametrize("step8", [
    _step(8, passed=False, skipped=True, skip_reason="other_reason"),
    _step(8, passed=False, skipped=True),
])
def test_step8_skip_with_other_or_missing_reason_blocks(env, step8):
    env["state"]["steps"] = _steps(step8=step8)
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["non_blocking_skips"] == []
    assert not env["site"].exists()


# 4 — Step 8 FAILED(요율 변경 감지)는 차단
def test_step8_failed_blocks(env):
    env["state"]["steps"] = _steps(step8=_step(8, passed=False, skipped=False))
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["non_blocking_skips"] == []


# 5 — 다른 단계의 SKIPPED는 (같은 사유 코드를 달아도) 차단
@pytest.mark.parametrize("override", [
    {"s7": _step(7, passed=False, skipped=True)},
    {"s3": _step(3, passed=False, skipped=True, skip_reason="no_prior_snapshot")},
])
def test_other_step_skips_still_block(env, override):
    env["state"]["steps"] = _steps(**override)
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False
    assert [s["step"] for s in r["non_blocking_skips"]] == [8]          # Step 8만 비차단 후보로 기록
    assert not env["site"].exists()


# 7 — formula / HTML 게이트는 그대로 Build를 차단
def test_formula_gate_still_blocks_first_build(env):
    env["state"]["files"] = {**FILES, "_formula_valid": False, "_formula_msg": "변수 불일치"}
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is True and r["formula_valid"] is False
    assert not env["site"].exists()


def test_html_gate_still_blocks_first_build(env):
    env["state"]["html_ok"] = False
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is True and r["html_completeness"]["ok"] is False
    assert not env["site"].exists()


def test_review_center_step8_skips_carry_reason_code():
    """pre_build_qa()의 Step 8 skip 두 분기(일반·Tier2-B)가 사유 코드를 싣고 있는지(소스 기준)."""
    import inspect
    src = inspect.getsource(RC.pre_build_qa)
    assert src.count('"skip_reason": "no_prior_snapshot"') == 2


# ── M4C D5 정합(CALCMATE-FACTORY-M4C-STEP07-08-10-D5-IMPLEMENTATION-01) ──────────────────────
# 통과: passed is True & skipped is False, 또는 등록된 비차단 SKIPPED((8, no_prior_snapshot) + 디렉터리 부재)뿐.

@pytest.mark.parametrize("override", [
    {"s7": _step(7, passed=True, skipped=True)},                                         # 과거 Node 미설치 T/T
    {"s10": _step(10, passed=True, skipped=True)},                                       # 과거 금칙 문구 미등록 T/T
    {"s7": _step(7, passed=False, skipped=True, skip_reason="node_unavailable")},
    {"s7": _step(7, passed=False, skipped=True, skip_reason="tier2b_no_script")},
    {"s10": _step(10, passed=False, skipped=True, skip_reason="no_forbidden_phrases_registered")},
    {"s5": _step(5, passed=False, skipped=True)},                                        # 미분류 SKIPPED
    {"s3": _step(3, passed=False, skipped=False)},                                       # F/F
    {"s2": _step(2, passed=1)},                                                          # 자료형 오류(int)
    {"s6": _step(6, passed={"result": 2.0})},                                            # 자료형 오류(dict)
    {"s4": _step(4, passed="True")},                                                     # 자료형 오류(str)
    {"s9": _step(9, skipped=0)},                                                         # skipped 자료형 오류
    {"s1": {"step": 1, "label": "s", "passed": True, "detail": "d"}},                    # skipped 키 누락
    {"s1": {"step": 1, "label": "s", "skipped": False, "detail": "d"}},                  # passed 키 누락
])
def test_d5_manual_build_blocks_non_strict_steps(env, override):
    env["state"]["steps"] = _steps(**override)
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["snapshot_dir"] is None
    assert not env["site"].exists()


@pytest.mark.parametrize("steps", [[], None, "PASS", {"step": 1, "passed": True, "skipped": False},
                                   [_step(1), "not-a-dict"], [_step(1), None]])
def test_d5_manual_build_blocks_missing_or_malformed_results(env, steps):
    env["state"]["steps"] = steps
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["snapshot_dir"] is None
    assert not env["site"].exists()


def test_d5_manual_build_strict_pass_all_steps(env):
    env["state"]["steps"] = _steps(step8=_step(8))                                       # 전 단계 T/F
    r = svc.build_calculator(SLUG)
    assert r["ok"] is True and r["qa_ok"] is True and r["non_blocking_skips"] == []


@pytest.mark.parametrize("step8", [
    _step(8, passed=True, skipped=True, skip_reason="no_prior_snapshot"),                # T/T 는 비차단 아님
    _step(8, passed=False, skipped=False, skip_reason="no_prior_snapshot"),              # F/F
    _step(8, passed=False, skipped=True, skip_reason="first_build"),                     # 미등록 사유
])
def test_d5_step8_exception_requires_exact_registered_shape(env, step8):
    env["state"]["steps"] = _steps(step8=step8)
    r = svc.build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["non_blocking_skips"] == []


def test_d5_no_new_non_blocking_reasons_registered():
    assert svc._NON_BLOCKING_SKIP_REASONS == frozenset({(8, "no_prior_snapshot")})
