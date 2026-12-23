# -*- coding: utf-8 -*-
"""AP-3.9-B: 프로그램에서 master로 직접 올리는 길이 막혀 있는지 확인한다.
실제 git push와 네트워크 호출은 하지 않는다."""
import subprocess

import pytest

import modules.github_deployer as GH

CFG = {"GITHUB_TOKEN": "x", "_root": ".", "SITE_URL": "https://calcmate.kr"}


@pytest.fixture(autouse=True)
def _unfrozen(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.deploy_freeze.DEFAULT_MARKER", tmp_path / "no-freeze")


@pytest.fixture
def no_process(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: calls.append(a) or pytest.fail("프로세스 실행 금지"))
    return calls


def test_default_is_blocked():
    assert GH.DIRECT_PUSH_ALLOWED is False


def test_deploy_app_blocked_without_git(no_process):
    ok, msg = GH.deploy_app(CFG, {"index.html": "x"}, subdir="bmi-calculator")
    assert ok is False and msg == GH.DIRECT_PUSH_BLOCKED_MESSAGE and no_process == []


def test_deploy_site_pages_blocked_without_git(no_process):
    ok, res = GH.deploy_site_pages(CFG, {})
    assert ok is False and res["message"] == GH.DIRECT_PUSH_BLOCKED_MESSAGE
    assert res["committed"] is False and res["pushed"] is False and no_process == []


def test_config_and_env_cannot_unlock(monkeypatch, no_process):
    monkeypatch.setenv("DIRECT_PUSH_ALLOWED", "1")
    ok, _ = GH.deploy_app(dict(CFG, DIRECT_PUSH_ALLOWED=True), {"index.html": "x"}, subdir="bmi-calculator")
    assert ok is False


def test_git_wrapper_refuses_push(no_process):
    r = GH._git(".", ["push", "origin", "master"])
    assert r.returncode != 0 and r.stderr == GH.DIRECT_PUSH_BLOCKED_MESSAGE


def test_contents_api_write_refused(monkeypatch):
    monkeypatch.setattr(GH.requests, "put", lambda *a, **k: pytest.fail("네트워크 금지"))
    monkeypatch.setattr(GH.requests, "get", lambda *a, **k: pytest.fail("네트워크 금지"))
    with pytest.raises(RuntimeError):
        GH._put_file(CFG, "o/r", "index.html", "x")


def test_calculator_service_stops_before_build(monkeypatch):
    from api.services import calculator_service as CS
    monkeypatch.setattr(CS, "_get_calc_or_raise", lambda slug: ({"id": 1, "slug": slug}, {}, {}))
    monkeypatch.setattr(CS, "build_calculator", lambda *a, **k: pytest.fail("빌드 금지"))
    r = CS.deploy_calculator("bmi-calculator")
    assert r["ok"] is False and r["stage"] == "policy" and r["published_url"] is None


def test_site_pages_service_stops_before_writing(monkeypatch):
    from api.services import site_pages_service as SP
    monkeypatch.setattr(SP, "_cfg", lambda: dict(CFG))
    monkeypatch.setattr(SP, "build_site_pages", lambda cfg: pytest.fail("생성 금지"))
    monkeypatch.setattr(SP, "_write_pages", lambda *a: pytest.fail("쓰기 금지"))
    r = SP.deploy_site_pages()
    assert r["ok"] is False and r["deployed"] is False and r["stage"] == "policy"


def test_manual_steps_use_pull_request():
    from api.services import site_rebuild_service as RB
    steps = " ".join(RB._manual_deploy_steps({}, "x"))
    assert "git push origin master" not in steps and "PR" in steps
