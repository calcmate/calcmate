# -*- coding: utf-8 -*-
"""CALCMATE-FACTORY-M4C-STEP07-08-10-D5-IMPLEMENTATION-01 — Step 7·8·10 상태 계약(CQ05 D5 정합).

- Step 7: Node 미설치 → (False, True, node_unavailable). 표준 경로 script.js 없음/공백 → FAIL(False, False).
          Tier2-B → (False, True, tier2b_no_script)(비차단 아님). 실행 오류·JSON 파싱 실패·timeout → FAIL.
          그 밖의 OSError(임시 파일 생성 실패 등)는 기존대로 예외 전파.
- Step 8: 빈 snapshot → (False, True, no_prior_snapshot). 불완전 snapshot(누락·빈 파일) → FAIL.
          상수 변경 → FAIL. 양쪽 상수 없음 → PASS 유지 + detail 명시. UTF-8 오류 → Build 예외(성공 아님).
- Step 10: 미등록 → (False, True, no_forbidden_phrases_registered). 데이터 형식 오류 → FAIL.
- 자동 경로(_qa_strict_pass·run_calc_webapp_once)는 최초 생성을 계속 거부, 수동 Build 는 CQ05 예외만.

pre_build_qa 는 실제 코드를 실행한다. 대역은 생성기(files=G1 전달)·node 하위 프로세스·레지스트리 로더·
스냅샷 쓰기 대상(tmp_path)에 한정. 운영 DB·_site·네트워크·git 미접근.
"""
import copy
import shutil
import subprocess

import pytest

import modules.app_generator as AG
import modules.registry_loader as RL
import modules.review_center as RC
from modules.calc_webapp_pipeline import _qa_strict_pass

SLUG = "step07-08-10-d5-test"
# P0-2: Step 8은 computeResult 정의부터만 상수를 추출한다(앞쪽은 공통 컴포넌트 영역).
# 실제 생성물과 같이 요율 상수를 computeResult 안에 둔다.
JS = ('window.computeResult = function (inputs) {\nvar RATE_A = 0.5;\n'
      ' var out = {}; out["result"] = inputs["a"] * 2; return out; };\n')
G1 = {
    "index.html": '<html><input id="in_a"><div id="out_result"></div></html>',
    "style.css": "body{}",
    "script.js": JS,
    "_formula_valid": True, "_formula_msg": "OK",
}
PREV_OK = {"index.html": "<html>prev</html>", "style.css": "body{}", "script.js": JS}


def _calc(**extra):
    c = {"id": "calc_d5", "slug": SLUG, "name": "D5",
         "input_schema": {"a": {"type": "number", "label": "A", "default": 3}},
         "output_schema": {"result": {"label": "결과"}},
         "formula": {"result": "a * 2"}}
    c.update(extra)
    return c


@pytest.fixture(autouse=True)
def no_generate(monkeypatch):
    def _boom(calc, cfg=None):
        raise AssertionError("files 가 주어졌는데 generate_calculator 가 호출됨")
    monkeypatch.setattr(AG, "generate_calculator", _boom)


@pytest.fixture
def smoke_ok(monkeypatch):
    monkeypatch.setattr(RC, "_js_smoke_test", lambda js, ins, df: (True, "ok"))


@pytest.fixture
def phrases(monkeypatch):
    """금칙 문구 1개 등록(구 registry) — Step 10 을 실제 검사 경로로."""
    def _set(value=("금지문구",), slug=SLUG):
        monkeypatch.setattr(RL, "load_registry", lambda force=False: {slug: {"forbidden_phrases": list(value)}})
        monkeypatch.setattr(RL, "load_registry_v3", lambda force=False: {})
        monkeypatch.setattr(RL, "load_legal_master", lambda force=False: {})
    _set()
    return _set


def _qa(files=None, prev=None, calc=None):
    return {r["step"]: r for r in RC.pre_build_qa(calc or _calc(), {}, prev_files=prev,
                                                  files=copy.deepcopy(G1) if files is None else files)}


def _state(r):
    return (r["passed"], r["skipped"], r.get("skip_reason"))


# ── Step 7 ──────────────────────────────────────────────────────────────────

class _Proc:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


@pytest.mark.parametrize("behavior,expected,detail_part", [
    (lambda *a, **k: _Proc(0, '{"result": 6}'), (True, False, None), "정상 실행"),
    (lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("node")), (False, True, "node_unavailable"), "Node.js 미설치"),
    (lambda *a, **k: _Proc(1, "", "ReferenceError: x"), (False, False, None), "JS 실행 오류"),
    (lambda *a, **k: _Proc(0, "not-json"), (False, False, None), "파싱 실패"),
    (lambda *a, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired("node", 10)), (False, False, None), "타임아웃"),
])
def test_step7_states(monkeypatch, phrases, behavior, expected, detail_part):
    monkeypatch.setattr(subprocess, "run", behavior)
    s7 = _qa(prev=PREV_OK)[7]
    assert _state(s7) == expected and type(s7["passed"]) is bool
    assert detail_part in s7["detail"]


@pytest.mark.parametrize("js", ["", "   \n\t", None])
def test_step7_standard_missing_or_blank_js_fails(phrases, js):
    files = copy.deepcopy(G1)
    if js is None:
        files.pop("script.js")
    else:
        files["script.js"] = js
    s7 = _qa(files=files)[7]
    assert _state(s7) == (False, False, None)
    assert "산출물 결함" in s7["detail"]


def test_step7_tier2b_has_reason_and_is_still_skipped(monkeypatch):
    real = RL.load_registry_v3
    monkeypatch.setattr(RL, "load_registry_v3",
                        lambda force=False: {**real(force=force), SLUG: {"tier_subtype": "B"}})
    files = {"index.html": "<html>t2b</html>", "style.css": "", "script.js": "", "_formula_valid": True}
    s7 = _qa(files=files)[7]
    # D42-b(2026-12-14): Tier2-B도 인라인 스크립트를 실행한다. 기준값 케이스가 없으면
    # 여전히 SKIP이며 비차단 예외가 아니다(사유 코드만 tier2b_cases_missing으로 바뀜).
    assert _state(s7) == (False, True, "tier2b_cases_missing")


def test_step7_mkstemp_oserror_propagates(monkeypatch, phrases):
    import tempfile

    def _fail(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(tempfile, "mkstemp", _fail)
    with pytest.raises(OSError):
        _qa()


def test_step7_subprocess_permission_error_propagates(monkeypatch, phrases):
    def _perm(*a, **k):
        raise PermissionError("denied")
    monkeypatch.setattr(subprocess, "run", _perm)
    with pytest.raises(PermissionError):
        _qa()


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js 미설치 환경 — 실제 실행 케이스 생략")
def test_step7_real_node_success(phrases):
    assert _state(_qa()[7]) == (True, False, None)


# ── Step 8 ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("prev", [None, {}])
def test_step8_no_snapshot_is_registered_skip(smoke_ok, phrases, prev):
    assert _state(_qa(prev=prev)[8]) == (False, True, "no_prior_snapshot")


def test_step8_complete_snapshot_same_constants_passes(smoke_ok, phrases):
    s8 = _qa(prev=PREV_OK)[8]
    assert _state(s8) == (True, False, None) and s8["detail"] == "이전 스냅샷과 요율/기준값 동일"


@pytest.mark.parametrize("prev,missing", [
    ({"index.html": "<html>p</html>", "style.css": "body{}"}, "script.js"),             # 일부 누락
    ({"script.js": JS}, "index.html"),                                                   # 일부 누락
    ({**PREV_OK, "style.css": ""}, "style.css"),                                         # 빈 파일
    ({**PREV_OK, "index.html": "  \n"}, "index.html"),                                   # 공백 파일
])
def test_step8_incomplete_snapshot_fails_not_first_build(smoke_ok, phrases, prev, missing):
    s8 = _qa(prev=prev)[8]
    assert _state(s8) == (False, False, None)
    assert "불완전" in s8["detail"] and missing in s8["detail"]


def test_step8_constant_change_still_fails(smoke_ok, phrases):
    prev = {**PREV_OK, "script.js": JS.replace("0.5", "0.6")}
    s8 = _qa(prev=prev)[8]
    assert _state(s8) == (False, False, None) and "RATE_A" in s8["detail"]


def test_step8_both_sides_without_constants_pass_with_explicit_detail(smoke_ok, phrases):
    files = {**copy.deepcopy(G1), "script.js": JS.replace("var RATE_A = 0.5;\n", "")}
    prev = {**PREV_OK, "script.js": files["script.js"]}
    s8 = _qa(files=files, prev=prev)[8]
    assert _state(s8) == (True, False, None)
    assert "비교할 요율/기준값 상수 없음" in s8["detail"]


def test_step8_tier2b_incomplete_and_complete(monkeypatch, phrases):
    real = RL.load_registry_v3
    monkeypatch.setattr(RL, "load_registry_v3",
                        lambda force=False: {**real(force=force), SLUG: {"tier_subtype": "B"}})
    files = {"index.html": "<html>t2b</html>", "style.css": "", "script.js": "", "_formula_valid": True}
    assert _state(_qa(files=files, prev={"index.html": ""})[8]) == (False, False, None)
    assert _state(_qa(files=files, prev={"style.css": "x"})[8]) == (False, False, None)
    s8 = _qa(files=files, prev={"index.html": "<html>t2b</html>"})[8]
    assert _state(s8) == (True, False, None) and "비교할 요율/기준값 상수 없음" in s8["detail"]
    assert _state(_qa(files=files, prev={})[8]) == (False, True, "no_prior_snapshot")


# ── Step 10 ─────────────────────────────────────────────────────────────────

def test_step10_registered_and_found_fails(smoke_ok, phrases):
    files = {**copy.deepcopy(G1), "index.html": G1["index.html"].replace("</html>", "금지문구</html>")}
    s10 = _qa(files=files)[10]
    assert _state(s10) == (False, False, None) and "금지문구" in s10["detail"]


def test_step10_registered_and_absent_passes(smoke_ok, phrases):
    assert _state(_qa()[10]) == (True, False, None)


def test_step10_unregistered_is_skip_with_reason(smoke_ok, phrases):
    phrases(value=())
    s10 = _qa()[10]
    assert _state(s10) == (False, True, "no_forbidden_phrases_registered")
    assert "PASS 아님" in s10["detail"]


@pytest.mark.parametrize("old,v3,lm", [
    ({SLUG: {"forbidden_phrases": "금지문구"}}, {}, {}),                       # 문자열(글자 단위로 펼쳐지던 형태)
    ({SLUG: {"forbidden_phrases": ["ok", 3]}}, {}, {}),                       # 비문자열 원소
    ({SLUG: "not-a-dict"}, {}, {}),                                           # entry 형식
    ({}, {SLUG: {"legal_refs": "ref_a"}}, {}),                                # legal_refs 형식
    ({}, {SLUG: "not-a-dict"}, {}),                                           # v3 entry 형식
    ({}, {SLUG: {"legal_refs": ["ref_a"]}}, {"ref_a": {"forbidden_phrases": {"x": 1}}}),
    ({}, {SLUG: {"legal_refs": ["ref_a"]}}, {"ref_a": ["x"]}),
])
def test_step10_data_structure_error_fails_closed(monkeypatch, smoke_ok, old, v3, lm):
    # Step 10 결과 생성 helper 직접 호출: entry 자체가 dict 가 아닌 경우는 Step 1 이전(Tier2-B 판정 등,
    # 이번 범위 밖 기존 코드)에서 먼저 예외가 나므로 helper 계약으로 고정한다.
    monkeypatch.setattr(RL, "load_registry", lambda force=False: old)
    monkeypatch.setattr(RL, "load_registry_v3", lambda force=False: v3)
    monkeypatch.setattr(RL, "load_legal_master", lambda force=False: lm)
    (passed, skipped), detail = RC._faq_forbidden_phrase_check(_calc(), G1["index.html"])
    assert (passed, skipped) == (False, False)
    assert "데이터 형식 오류" in detail


def test_step10_string_phrases_fail_closed_through_pre_build_qa(monkeypatch, smoke_ok):
    monkeypatch.setattr(RL, "load_registry", lambda force=False: {SLUG: {"forbidden_phrases": "금지문구"}})
    monkeypatch.setattr(RL, "load_registry_v3", lambda force=False: {})
    monkeypatch.setattr(RL, "load_legal_master", lambda force=False: {})
    s10 = _qa()[10]
    assert _state(s10) == (False, False, None) and "데이터 형식 오류" in s10["detail"]


def test_step10_tier2b_unregistered_has_reason(monkeypatch):
    monkeypatch.setattr(RL, "load_registry", lambda force=False: {})
    monkeypatch.setattr(RL, "load_registry_v3", lambda force=False: {SLUG: {"tier_subtype": "B"}})
    monkeypatch.setattr(RL, "load_legal_master", lambda force=False: {})
    files = {"index.html": "<html>t2b</html>", "style.css": "", "script.js": "", "_formula_valid": True}
    assert _state(_qa(files=files)[10]) == (False, True, "no_forbidden_phrases_registered")


# ── 경로 통합: 자동 경로는 최초 생성 거부, 수동 Build 는 CQ05 예외만 ─────────────────────

def test_auto_strict_rejects_first_build_even_when_others_pass(smoke_ok, phrases):
    results = RC.pre_build_qa(_calc(), {}, prev_files={}, files=copy.deepcopy(G1))
    others = [r for r in results if r["step"] != 8]
    assert _qa_strict_pass(others) is True                      # 나머지는 모두 실제 PASS
    assert _qa_strict_pass(results) is False                    # Step 8 no_prior_snapshot 때문에 자동 최초 생성 거부


def test_auto_strict_accepts_complete_update(smoke_ok, phrases):
    assert _qa_strict_pass(RC.pre_build_qa(_calc(), {}, prev_files=dict(PREV_OK), files=copy.deepcopy(G1))) is True


def test_run_calc_webapp_once_first_build_not_written(monkeypatch, tmp_path, smoke_ok, phrases):
    from unittest.mock import MagicMock
    import modules.deploy_freeze as DF
    import modules.site_snapshot as SS
    from modules import calc_webapp_pipeline as pipeline
    monkeypatch.setattr(DF, "DEFAULT_MARKER", tmp_path / "no-freeze")
    monkeypatch.delenv(DF.MARKER_ENV, raising=False)
    fake_repo = MagicMock()
    fake_repo.get_by_id.return_value = _calc()
    monkeypatch.setattr("repositories.calculator_repository.CalculatorRepository", lambda adapter: fake_repo)
    monkeypatch.setattr("adapters.db.factory.get_calculator_storage_adapter", lambda cfg: MagicMock())
    monkeypatch.setattr("modules.calculator_3way_sync.run_three_way_anomaly_check_safely",
                        lambda cfg, run_id=None: {"status": "ok"})
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg=None: copy.deepcopy(G1))
    writes = []
    monkeypatch.setattr(SS, "write_site_snapshot", lambda *a: writes.append(a))
    pipeline._cursor["i"] = 0
    cfg = {"_root": str(tmp_path), "CALC_WEBAPP_SCHEDULE": {"mode": "qa_only", "targets": ["calc_d5"]}}
    assert pipeline.run_calc_webapp_once(cfg) == {"produced": 0, "reason": "qa_not_passed"}
    assert writes == []


@pytest.fixture
def manual(monkeypatch, tmp_path):
    """실제 build_calculator + 실제 pre_build_qa + 실제 read_site_snapshot(tmp _root). 생성기·HTML 검사만 대역."""
    import api.services.calculator_service as svc
    import modules.deploy_freeze as DF
    import modules.site_snapshot as SS
    monkeypatch.setattr(DF, "DEFAULT_MARKER", tmp_path / "no-freeze")
    monkeypatch.delenv(DF.MARKER_ENV, raising=False)
    cfg = {"_root": str(tmp_path)}
    monkeypatch.setattr(svc, "_get_calc_or_raise", lambda slug: (_calc(), {}, cfg))
    monkeypatch.setattr(svc, "read_site_snapshot", SS.read_site_snapshot)
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg_=None: copy.deepcopy(G1))
    monkeypatch.setattr(RC, "validate_html_js_completeness", lambda html: (True, "ok", []))
    monkeypatch.setattr("modules.engine_parity.run_engine_parity_advisory",
                        lambda slug, js: {"mode": "ADVISORY", "blocking": False})
    site = tmp_path / "data" / "workspace" / "_site" / SLUG
    return {"svc": svc, "site": site}


def test_manual_first_build_allowed_only_by_cq05_exception(manual, smoke_ok, phrases):
    r = manual["svc"].build_calculator(SLUG)
    assert r["ok"] is True and [s["step"] for s in r["non_blocking_skips"]] == [8]
    assert (manual["site"] / "script.js").is_file()


@pytest.mark.parametrize("layout", [
    {},                                                                  # 디렉터리만 있음(전체 파일 누락)
    {"index.html": "<html>p</html>", "style.css": "body{}"},              # 일부 누락
    {**PREV_OK, "style.css": ""},                                         # 빈 파일
])
def test_manual_incomplete_snapshot_blocked(manual, smoke_ok, phrases, layout):
    manual["site"].mkdir(parents=True)
    for fn, content in layout.items():
        (manual["site"] / fn).write_text(content, encoding="utf-8")
    before = {p.name: p.read_bytes() for p in manual["site"].iterdir()}
    r = manual["svc"].build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["non_blocking_skips"] == []
    assert {p.name: p.read_bytes() for p in manual["site"].iterdir()} == before


def test_manual_utf8_corrupt_snapshot_blocked(manual, smoke_ok, phrases):
    manual["site"].mkdir(parents=True)
    for fn, content in PREV_OK.items():
        (manual["site"] / fn).write_text(content, encoding="utf-8")
    (manual["site"] / "script.js").write_bytes(b"\xff\xfe\x00bad")
    before = {p.name: p.read_bytes() for p in manual["site"].iterdir()}
    with pytest.raises(UnicodeDecodeError):
        manual["svc"].build_calculator(SLUG)
    assert {p.name: p.read_bytes() for p in manual["site"].iterdir()} == before


@pytest.mark.parametrize("case", ["node_unavailable", "unregistered", "standard_js_blank"])
def test_manual_build_blocks_d5_skips(monkeypatch, manual, phrases, case):
    if case == "node_unavailable":
        monkeypatch.setattr(RC, "_js_smoke_test", lambda js, ins, df: (None, "Node.js 미설치"))
    else:
        monkeypatch.setattr(RC, "_js_smoke_test", lambda js, ins, df: (True, "ok"))
    if case == "unregistered":
        phrases(value=())
    if case == "standard_js_blank":
        monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg_=None: {**copy.deepcopy(G1), "script.js": " "})
    r = manual["svc"].build_calculator(SLUG)
    assert r["ok"] is False and r["qa_ok"] is False and r["snapshot_dir"] is None
    assert not manual["site"].exists()
