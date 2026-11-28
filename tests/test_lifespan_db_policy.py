# -*- coding: utf-8 -*-
"""D3 P0-2: FastAPI lifespan이 worker 시작 전에 DB_ADAPTER 정책을 검증하는지 확인한다.

load_config는 대역으로 바꾼다(운영 config/secrets를 읽거나 바꾸지 않음). worker 시작은
기록용 대역으로 바꿔 실제 worker 스레드를 만들지 않는다. FastAPI 서버 프로세스는 띄우지 않는다.
"""
import pytest
from fastapi.testclient import TestClient

from adapters.db import policy
from adapters.db.policy import DBAdapterPolicyError


@pytest.fixture
def lifespan_env(monkeypatch):
    import api.main as M
    started = []

    class _WM:
        def start_worker(self, name):
            started.append(name)

        def stop_all_workers(self):
            pass
    monkeypatch.setattr(M, "get_worker_manager", lambda: _WM())
    import api.services.worker_manager as WMmod
    monkeypatch.setattr(WMmod, "_worker_enabled", lambda name: True)
    return M, started


@pytest.mark.parametrize("cfg", [{}, {"DB_ADAPTER": "sheets"}, {"DB_ADAPTER": "dual_legacy"},
                                 {"DB_ADAPTER": ""}, {"DB_ADAPTER": "bogus"}])
def test_lifespan_refuses_bad_adapter_before_workers(lifespan_env, monkeypatch, cfg):
    M, started = lifespan_env
    monkeypatch.setattr(M, "load_config", lambda: dict(cfg))
    with pytest.raises(DBAdapterPolicyError):
        with TestClient(M.app):
            pass
    assert started == []


def test_lifespan_refuses_sqlite_in_production(lifespan_env, monkeypatch):
    M, started = lifespan_env
    monkeypatch.setattr(policy, "_test_root", None)
    monkeypatch.setattr(M, "load_config", lambda: {"DB_ADAPTER": "sqlite"})
    with pytest.raises(DBAdapterPolicyError):
        with TestClient(M.app):
            pass
    assert started == []


def test_lifespan_accepts_dual_in_production(lifespan_env, monkeypatch):
    M, started = lifespan_env
    monkeypatch.setattr(policy, "_test_root", None)
    monkeypatch.setattr(M, "load_config", lambda: {"DB_ADAPTER": "dual"})
    with TestClient(M.app):
        pass
    assert started   # 검증 통과 후에만 worker 시작 단계로 진행
