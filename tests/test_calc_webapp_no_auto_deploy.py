# -*- coding: utf-8 -*-
"""CALCMATE-FACTORY-M4C-AUTO-SCHEDULER-APPROVAL-BYPASS-IMPLEMENTATION-01 — 회귀 테스트.

A. run_calc_webapp_once 는 mode=qa_deploy 를 함수 안에서 fail-closed 로 거부한다(deploy_app 미도달).
B. 스냅샷은 pre_build_qa 의 모든 단계가 명시적 PASS 일 때만 기록한다(실패 시 기존 스냅샷 보존).
C. SKIPPED·결과 누락·형식 불명확은 PASS 가 아니다.
D. github_deployer.deploy_app 은 진입 시 배포 동결을 직접 확인한다(판정 실패 시 fail-closed).

운영 _site·DB·Registry·git·네트워크에 접근하지 않는다. 동결 표식은 tmp_path 에만 만든다.
"""
import inspect
from unittest.mock import MagicMock, patch

import pytest

import modules.app_generator as AG
import modules.deploy_freeze as DF
import modules.github_deployer as GH
import modules.review_center as RC
import modules.site_snapshot as SS
from modules import calc_webapp_pipeline as pipeline

PASS = {"step": 1, "label": "s1", "passed": True, "skipped": False, "detail": "ok"}
FILES = {"index.html": "<html>new</html>", "style.css": "body{}", "script.js": "var A=1;",
         "_formula_valid": True, "_formula_msg": "OK"}
CALC = {"id": "calc_1", "slug": "calc-1", "name": "테스트"}


@pytest.fixture
def unfrozen(tmp_path, monkeypatch):
    monkeypatch.setattr(DF, "DEFAULT_MARKER", tmp_path / "no-freeze")


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    marker = tmp_path / "DEPLOY_FREEZE"
    marker.write_text("frozen (test)", encoding="utf-8")
    monkeypatch.setenv(DF.MARKER_ENV, str(marker))
    return marker


@pytest.fixture
def deploy_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(GH, "deploy_app", lambda *a, **k: calls.append((a, k)) or (True, "url"))
    return calls


@pytest.fixture
def env(unfrozen, deploy_calls, monkeypatch, tmp_path):
    """생성·QA·저장소만 대역. write/read_site_snapshot 은 실제 함수(tmp_path 루트)."""
    state = {"qa": [PASS], "generate_calls": 0}

    def _gen(calc, cfg):
        state["generate_calls"] += 1
        return dict(FILES)

    fake_repo = MagicMock()
    fake_repo.get_by_id.return_value = dict(CALC)
    monkeypatch.setattr(AG, "generate_calculator", _gen)
    monkeypatch.setattr(RC, "pre_build_qa", lambda calc, cfg, prev_files=None, files=None: state["qa"])
    monkeypatch.setattr("repositories.calculator_repository.CalculatorRepository",
                        lambda adapter: fake_repo)
    monkeypatch.setattr("adapters.db.factory.get_calculator_storage_adapter", lambda cfg: MagicMock())
    monkeypatch.setattr("modules.calculator_3way_sync.run_three_way_anomaly_check_safely",
                        lambda cfg, run_id=None: {"status": "ok"})
    pipeline._cursor["i"] = 0
    cfg = {"_root": str(tmp_path), "CALC_WEBAPP_SCHEDULE": {"mode": "qa_only", "targets": ["calc_1"]}}
    state["cfg"] = cfg
    state["slug_dir"] = tmp_path / "data" / "workspace" / "_site" / "calc-1"
    return state


def _seed_existing_snapshot(state):
    d = state["slug_dir"]
    d.mkdir(parents=True)
    (d / "index.html").write_text("<html>OLD-SUCCESS</html>", encoding="utf-8")
    (d / "style.css").write_text("old{}", encoding="utf-8")
    return {p.name: p.read_bytes() for p in d.iterdir()}


# ---------------------------------------------------------------------------
# A. qa_deploy fail-closed
# ---------------------------------------------------------------------------

def test_qa_deploy_direct_call_is_blocked(env, deploy_calls):
    env["cfg"]["CALC_WEBAPP_SCHEDULE"]["mode"] = "qa_deploy"
    result = pipeline.run_calc_webapp_once(env["cfg"])
    assert result == {"produced": 0, "reason": "qa_deploy_blocked"}
    assert deploy_calls == []
    assert env["generate_calls"] == 0                   # 생성·스냅샷도 하지 않음
    assert not env["slug_dir"].exists()


@pytest.mark.parametrize("mode", ["qa_deploy", " QA_DEPLOY ", "Qa_Deploy"])
def test_qa_deploy_blocked_even_when_qa_passes(env, deploy_calls, mode):
    env["qa"] = [PASS, dict(PASS, step=2)]
    env["cfg"]["CALC_WEBAPP_SCHEDULE"]["mode"] = mode
    assert pipeline.run_calc_webapp_once(env["cfg"])["reason"] == "qa_deploy_blocked"
    assert deploy_calls == []


def test_pipeline_no_longer_references_deploy_app():
    src = inspect.getsource(pipeline.run_calc_webapp_once)
    assert "deploy_app" not in src and "github_deployer" not in src


def test_frozen_still_takes_precedence_over_qa_deploy(frozen, deploy_calls):
    cfg = {"CALC_WEBAPP_SCHEDULE": {"mode": "qa_deploy", "targets": ["calc_1"]}}
    assert pipeline.run_calc_webapp_once(cfg) == {"produced": 0, "reason": "deploy_freeze"}
    assert deploy_calls == []


def test_e2_manual_run_once_still_forces_qa_only(monkeypatch):
    from api.services import calculator_webapp_scheduler_service as svc
    seen = {}
    monkeypatch.setattr(svc, "load_config",
                        lambda: {"CALC_WEBAPP_SCHEDULE": {"mode": "qa_deploy", "targets": ["x"]}})
    monkeypatch.setattr(svc, "_acquire_lock", lambda cfg: True)
    monkeypatch.setattr(svc, "_release_lock", lambda cfg: None)
    monkeypatch.setattr(svc, "run_calc_webapp_once",
                        lambda cfg, max_count=1: seen.update(mode=cfg["CALC_WEBAPP_SCHEDULE"]["mode"]) or {"produced": 0})
    svc.run_once()
    assert seen["mode"] == "qa_only"


def test_e1_worker_override_still_present():
    from api.services import worker_manager as WM
    src = inspect.getsource(WM)
    assert 'sched_cfg["mode"] = "qa_only"' in src


# ---------------------------------------------------------------------------
# B / C. QA 이후 스냅샷, SKIPPED reject
# ---------------------------------------------------------------------------

def test_qa_pass_writes_snapshot_after_qa(env, deploy_calls):
    order = []
    real_write = SS.write_site_snapshot
    with patch.object(RC, "pre_build_qa", lambda calc, cfg, prev_files=None, files=None: order.append("qa") or [PASS]), \
         patch.object(SS, "write_site_snapshot", lambda *a: order.append("write") or real_write(*a)):
        result = pipeline.run_calc_webapp_once(env["cfg"])
    assert order == ["qa", "write"]
    assert result["produced"] == 1
    assert (env["slug_dir"] / "index.html").read_text(encoding="utf-8") == FILES["index.html"]
    assert deploy_calls == []


@pytest.mark.parametrize("qa", [
    [dict(PASS, passed=False)],                                    # FAIL
    [PASS, dict(PASS, step=2, passed=False, skipped=False, detail="generate_calculator() 실패")],  # ERROR 성격
    [PASS, dict(PASS, step=8, passed=False, skipped=True)],        # SKIPPED
    [dict(PASS, passed=True, skipped=True)],                       # 판정 불명확
    [],                                                            # 결과 누락
    None,
    [{"step": 1}],                                                 # 키 누락
    ["PASS"],                                                      # 형식 불명확
    [dict(PASS, passed="True")],                                   # 문자열
    [dict(PASS, skipped=None)],
])
def test_qa_not_strict_pass_does_not_write(env, deploy_calls, qa):
    env["qa"] = qa
    result = pipeline.run_calc_webapp_once(env["cfg"])
    assert result == {"produced": 0, "reason": "qa_not_passed"}
    assert not env["slug_dir"].exists()
    assert deploy_calls == []


def test_qa_failure_preserves_existing_success_snapshot(env):
    before = _seed_existing_snapshot(env)
    env["qa"] = [PASS, dict(PASS, step=8, passed=False, skipped=True)]
    assert pipeline.run_calc_webapp_once(env["cfg"])["produced"] == 0
    after = {p.name: p.read_bytes() for p in env["slug_dir"].iterdir()}
    assert after == before


def test_snapshot_write_failure_is_not_success(env, monkeypatch):
    def _fail(*a):
        raise OSError("disk full")
    monkeypatch.setattr(SS, "write_site_snapshot", _fail)
    result = pipeline.run_calc_webapp_once(env["cfg"])
    assert result["produced"] == 0
    assert result["reason"] == "snapshot_write_failed:OSError"


def test_site_frozen_error_during_write_is_not_success(env, monkeypatch):
    def _frozen(*a):
        raise SS.SiteWriteFrozenError("frozen")
    monkeypatch.setattr(SS, "write_site_snapshot", _frozen)
    assert pipeline.run_calc_webapp_once(env["cfg"])["reason"] == "snapshot_write_failed:SiteWriteFrozenError"


def test_unknown_mode_still_falls_back_to_qa_only(env, deploy_calls):
    env["cfg"]["CALC_WEBAPP_SCHEDULE"]["mode"] = "something"
    assert pipeline.run_calc_webapp_once(env["cfg"])["produced"] == 1
    assert deploy_calls == []


@pytest.mark.parametrize("qa,expected", [
    ([PASS], True), ([PASS, dict(PASS, step=2)], True),
    ([], False), (None, False), ({"passed": True}, False),
    ([dict(PASS, skipped=True)], False), ([dict(PASS, passed=1)], False),
])
def test_qa_strict_pass_helper(qa, expected):
    assert pipeline._qa_strict_pass(qa) is expected


# ---------------------------------------------------------------------------
# D. deploy_app 직접 동결 확인
# ---------------------------------------------------------------------------

CFG = {"GITHUB_TOKEN": "x", "_root": ".", "SITE_URL": "https://calcmate.kr"}


@pytest.fixture
def git_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(GH, "_origin_full_name", lambda root: "calcmate/calcmate")
    monkeypatch.setattr(GH, "_deploy_slug_local", lambda root, slug, files: calls.append(slug) or (True, "sha"))
    return calls


def test_deploy_app_direct_call_blocked_when_frozen(frozen, git_calls):
    ok, msg = GH.deploy_app(CFG, {"index.html": "x"}, subdir="bmi-calculator")
    assert ok is False and msg == DF.FROZEN_MESSAGE
    assert git_calls == []


def test_deploy_app_fail_closed_when_freeze_check_raises(monkeypatch, git_calls):
    def _boom():
        raise RuntimeError("marker check failed")
    monkeypatch.setattr(DF, "is_frozen", _boom)
    ok, msg = GH.deploy_app(CFG, {"index.html": "x"}, subdir="bmi-calculator")
    assert ok is False and "동결 상태 확인 실패" in msg
    assert git_calls == []


def test_deploy_app_not_frozen_reaches_git_path(unfrozen, git_calls, direct_push_allowed):
    ok, url = GH.deploy_app(CFG, {"index.html": "x"}, subdir="bmi-calculator")
    assert ok is True and url == "https://calcmate.kr/bmi-calculator/"
    assert git_calls == ["bmi-calculator"]


def test_is_frozen_fail_closed_on_marker_check_error(monkeypatch):
    monkeypatch.setattr(DF, "marker_path", lambda: (_ for _ in ()).throw(OSError("io")))
    assert DF.is_frozen() is True


def test_is_frozen_broken_symlink_counts_as_frozen(tmp_path, monkeypatch):
    link = tmp_path / "DEPLOY_FREEZE"
    try:
        link.symlink_to(tmp_path / "missing-target")
    except (OSError, NotImplementedError):
        pytest.skip("symlink 생성 권한 없음")
    monkeypatch.setenv(DF.MARKER_ENV, str(link))
    assert not link.exists() and link.is_symlink()
    assert DF.is_frozen() is True
