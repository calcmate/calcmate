# -*- coding: utf-8 -*-
"""CALCMATE-FACTORY-M4C-QA-SAME-ARTIFACT-A-IMPLEMENTATION-01 — pre_build_qa 가 스냅샷에 기록될 G1 을 검사하는지.

- files 가 주어지면 생성기를 재호출하지 않고 그 dict 를 검사한다(같은 객체, 변경 없음).
- files 가 None 이면 기존처럼 생성한다.
- files 가 dict 가 아니면(또는 HTML/JS 가 문자열이 아니면) 3~10단계는 PASS 하지 않는다.
- build_calculator / run_calc_webapp_once 는 QA 와 스냅샷에 같은 G1 객체를 넘긴다.

운영 DB·Registry 쓰기·_site·네트워크·git 에 접근하지 않는다(레지스트리 YAML 읽기만).
"""
import copy

import pytest

import modules.app_generator as AG
import modules.deploy_freeze as DF
import modules.registry_loader as RL
import modules.review_center as RC
import modules.site_snapshot as SS

SLUG = "qa-same-artifact-test"
CALC = {
    "id": "calc_qa_same", "slug": SLUG, "name": "QA 동일성 테스트",
    "input_schema": {"a": {"type": "number", "label": "A", "default": 1}},
    "output_schema": {"result": {"label": "결과"}},
    "formula": {"result": "a * 2"},
}
G1 = {
    "index.html": '<html><input id="in_a"><div id="out_result"></div></html>',
    "style.css": "body{}",
    "script.js": "",            # 비워 두면 Step 7(Node)은 '검사 대상 아님' 분기 — 외부 프로세스 없음
    "_formula_valid": True, "_formula_msg": "OK",
}
STEP_KEYS = {"step", "label", "passed", "skipped", "detail"}


@pytest.fixture
def no_generate(monkeypatch):
    """생성기가 호출되면 실패시키는 대역(재생성 금지 검증)."""
    calls = []

    def _boom(calc, cfg=None):
        calls.append(calc.get("slug"))
        raise AssertionError("files 가 주어졌는데 generate_calculator 가 호출됨")
    monkeypatch.setattr(AG, "generate_calculator", _boom)
    return calls


def _steps(results):
    return {r["step"]: r for r in results}


# ---------------------------------------------------------------------------
# pre_build_qa 계약
# ---------------------------------------------------------------------------

def test_files_given_does_not_regenerate(no_generate):
    results = RC.pre_build_qa(dict(CALC), {}, files=copy.deepcopy(G1))
    assert no_generate == []
    assert len(results) == 10


def test_given_g1_html_defect_is_detected(no_generate):
    broken = copy.deepcopy(G1)
    broken["index.html"] = '<html><input id="in_a"></html>'          # out_result 누락
    s = _steps(RC.pre_build_qa(dict(CALC), {}, files=broken))
    assert s[3]["passed"] is False and s[3]["skipped"] is False
    assert "result" in s[3]["detail"]
    ok = _steps(RC.pre_build_qa(dict(CALC), {}, files=copy.deepcopy(G1)))
    assert ok[3]["passed"] is True                                     # 정상 G1 은 통과 → 실제 G1 을 본 것


def test_files_none_still_generates(monkeypatch):
    calls = []
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg=None: calls.append(1) or copy.deepcopy(G1))
    RC.pre_build_qa(dict(CALC), {})
    RC.pre_build_qa(dict(CALC), {}, None)                              # 위치 인자 호출 호환
    assert calls == [1, 1]


def test_given_g1_is_not_mutated(no_generate):
    g1 = copy.deepcopy(G1)
    before = copy.deepcopy(g1)
    RC.pre_build_qa(dict(CALC), {}, prev_files={"script.js": "var R=1;"}, files=g1)
    assert g1 == before and list(g1) == list(before)


def test_result_shape_and_equivalence_with_regeneration(monkeypatch):
    # 같은 입력(생성기가 G1 과 같은 내용을 돌려주는 조건)에서 files 전달 경로 == 기존 재생성 경로
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg=None: copy.deepcopy(G1))
    via_regen = RC.pre_build_qa(dict(CALC), {})
    via_files = RC.pre_build_qa(dict(CALC), {}, files=copy.deepcopy(G1))
    assert via_files == via_regen
    assert [r["step"] for r in via_files] == list(range(1, 11))
    for r in via_files:
        assert STEP_KEYS <= set(r) and isinstance(r["passed"], bool) and isinstance(r["skipped"], bool)
    assert _steps(via_files)[6]["passed"] is True                      # M4C-L2 A-1: Step 6 성공은 실제 True


@pytest.mark.parametrize("bad", [
    "not-a-dict", ["index.html"], 0, ("a",),
    {"index.html": None, "script.js": ""},
    {"index.html": "<html></html>", "script.js": b"bytes"},
])
def test_non_dict_or_invalid_files_fail_closed(no_generate, bad):
    s = _steps(RC.pre_build_qa(dict(CALC), {}, files=bad))
    assert no_generate == []
    for n in range(3, 11):
        assert s[n]["passed"] is False and s[n]["skipped"] is False, n
        assert "전달된 산출물(files) 형식 오류" in s[n]["detail"]


def test_tier2b_skip_branch_unchanged(monkeypatch):
    real = RL.load_registry_v3

    def _v3(force=False):
        d = dict(real(force=force))
        d[SLUG] = {"tier_subtype": "B"}
        return d
    monkeypatch.setattr(RL, "load_registry_v3", _v3)
    t2b = {"index.html": "<html>tier2b</html>", "style.css": "", "script.js": "",
           "_formula_valid": True, "_formula_msg": "Tier2-B"}
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg=None: copy.deepcopy(t2b))
    via_regen = RC.pre_build_qa(dict(CALC), {})
    calls = []
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg=None: calls.append(1) or copy.deepcopy(t2b))
    via_files = RC.pre_build_qa(dict(CALC), {}, files=copy.deepcopy(t2b))
    assert calls == [] and via_files == via_regen
    s = _steps(via_files)
    # D42-b(2026-12-14): Tier2-B도 Step 3/4/9를 실제 검사한다 — 출력·입력 id가 없는 산출물은 FAIL.
    for n in (3, 4, 9):
        assert s[n]["passed"] is False and s[n]["skipped"] is False, n
    # 기준값 케이스가 없는 Tier2-B는 Step 5~7이 차단성 SKIP이다(PASS 아님).
    for n in (5, 6, 7):
        assert s[n]["skipped"] is True and s[n]["skip_reason"] == "tier2b_cases_missing", n


# ---------------------------------------------------------------------------
# 호출부: QA 와 스냅샷에 같은 G1 객체
# ---------------------------------------------------------------------------

def test_build_calculator_passes_same_object_to_qa_and_snapshot(monkeypatch, tmp_path):
    from api.services import calculator_service as svc
    g1 = copy.deepcopy(G1)
    seen = {}
    cfg = {"_root": str(tmp_path)}
    monkeypatch.setattr(svc, "_get_calc_or_raise", lambda slug: (dict(CALC), {}, cfg))
    monkeypatch.setattr(svc, "read_site_snapshot", lambda cfg_, calc_: {})
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg_=None: g1)
    monkeypatch.setattr(RC, "validate_html_js_completeness", lambda html: (True, "ok", []))

    def _qa(calc, cfg_, prev_files=None, files=None):
        seen["qa"] = files
        return [{"step": 1, "label": "s", "passed": True, "skipped": False, "detail": ""}]
    monkeypatch.setattr(RC, "pre_build_qa", _qa)
    monkeypatch.setattr(SS, "write_site_snapshot", lambda cfg_, calc_, files: seen.setdefault("write", files) and str(tmp_path))
    monkeypatch.setattr("modules.engine_parity.run_engine_parity_advisory",
                        lambda slug, js: {"mode": "ADVISORY", "blocking": False})
    result = svc.build_calculator(SLUG)
    assert result["ok"] is True
    assert seen["qa"] is g1 and seen["write"] is g1


def test_build_calculator_qa_failure_still_blocks_snapshot(monkeypatch, tmp_path):
    from api.services import calculator_service as svc
    writes = []
    cfg = {"_root": str(tmp_path)}
    monkeypatch.setattr(svc, "_get_calc_or_raise", lambda slug: (dict(CALC), {}, cfg))
    monkeypatch.setattr(svc, "read_site_snapshot", lambda cfg_, calc_: {})
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg_=None: copy.deepcopy(G1))
    monkeypatch.setattr(RC, "validate_html_js_completeness", lambda html: (True, "ok", []))
    monkeypatch.setattr(RC, "pre_build_qa", lambda calc, cfg_, prev_files=None, files=None: [
        {"step": 3, "label": "s", "passed": False, "skipped": False, "detail": "x"}])
    monkeypatch.setattr(SS, "write_site_snapshot", lambda *a: writes.append(a))
    monkeypatch.setattr("modules.engine_parity.run_engine_parity_advisory",
                        lambda slug, js: {"mode": "ADVISORY", "blocking": False})
    assert svc.build_calculator(SLUG)["ok"] is False
    assert writes == []


def test_run_calc_webapp_once_passes_same_object(monkeypatch, tmp_path):
    from unittest.mock import MagicMock
    from modules import calc_webapp_pipeline as pipeline
    monkeypatch.setattr(DF, "DEFAULT_MARKER", tmp_path / "no-freeze")
    monkeypatch.delenv(DF.MARKER_ENV, raising=False)
    g1 = copy.deepcopy(G1)
    seen = {}
    fake_repo = MagicMock()
    fake_repo.get_by_id.return_value = dict(CALC)
    monkeypatch.setattr("repositories.calculator_repository.CalculatorRepository", lambda adapter: fake_repo)
    monkeypatch.setattr("adapters.db.factory.get_calculator_storage_adapter", lambda cfg: MagicMock())
    monkeypatch.setattr("modules.calculator_3way_sync.run_three_way_anomaly_check_safely",
                        lambda cfg, run_id=None: {"status": "ok"})
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg=None: g1)

    def _qa(calc, cfg, prev_files=None, files=None):
        seen["qa"] = files
        return [{"step": 1, "label": "s", "passed": True, "skipped": False, "detail": ""}]
    monkeypatch.setattr(RC, "pre_build_qa", _qa)
    monkeypatch.setattr(SS, "write_site_snapshot", lambda cfg, calc, files: seen.setdefault("write", files))
    pipeline._cursor["i"] = 0
    cfg = {"_root": str(tmp_path), "CALC_WEBAPP_SCHEDULE": {"mode": "qa_only", "targets": ["calc_qa_same"]}}
    result = pipeline.run_calc_webapp_once(cfg)
    assert result["produced"] == 1
    assert seen["qa"] is g1 and seen["write"] is g1
