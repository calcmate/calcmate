# -*- coding: utf-8 -*-
"""tests/test_factory_dual_legacy_removed.py — P2-A(2026-11-23) 회귀 테스트.

factory의 dual_legacy 선택 경로가 제거됐는지를 정책 검사(validate_db_adapter)와 분리해
검증한다. factory 모듈의 validate_db_adapter를 입력값을 그대로 돌려주는 함수로 바꿔
정책 검사를 우회한 상태에서도, 5개 factory 모두 DualAdapter를 만들지 않고 factory 자체의
ValueError(정책 오류 DBAdapterPolicyError가 아님)로 거부해야 한다.
운영 DB·Sheets·네트워크는 사용하지 않는다(모든 경로 tmp_path).
"""
import pytest

from adapters.db import dual_adapter as DA
from adapters.db import factory as F
from adapters.db.policy import DBAdapterPolicyError
from adapters.db.sqlite_adapter import SQLiteAdapter

_FACTORIES = [
    F.get_db_adapter,
    F.get_template_storage_adapter,
    F.get_calculator_storage_adapter,
    F.get_topic_pool_storage_adapter,
    F.get_blog_article_storage_adapter,
]


@pytest.fixture
def bypass_policy(monkeypatch):
    """factory 모듈의 정책 검사를 우회한다 — cfg["DB_ADAPTER"]를 검사 없이 그대로 반환."""
    seen = []

    def _passthrough(cfg):
        seen.append(cfg.get("DB_ADAPTER"))
        return cfg["DB_ADAPTER"]

    monkeypatch.setattr(F, "validate_db_adapter", _passthrough)
    return seen


@pytest.fixture
def forbid_dual_adapter(monkeypatch):
    """DualAdapter가 생성되면 기록하고 즉시 실패시킨다."""
    built = []

    def _spy(self, *args, **kwargs):
        built.append(args)
        raise AssertionError("factory가 DualAdapter를 생성함")

    monkeypatch.setattr(DA.DualAdapter, "__init__", _spy)
    return built


def _cfg(tmp_path, value):
    return {"DB_ADAPTER": value, "SQLITE_PATH": "p2a.db", "_root": str(tmp_path)}


@pytest.mark.parametrize("fn", _FACTORIES, ids=lambda f: f.__name__)
def test_factory_rejects_dual_legacy_even_when_policy_bypassed(fn, bypass_policy, forbid_dual_adapter, tmp_path):
    with pytest.raises(ValueError) as ei:
        fn(_cfg(tmp_path, "dual_legacy"))
    assert not isinstance(ei.value, DBAdapterPolicyError)      # 정책이 아니라 factory 자체가 거부
    assert "알 수 없는 DB_ADAPTER" in str(ei.value)
    assert bypass_policy and set(bypass_policy) == {"dual_legacy"}   # 우회된 검사가 실제로 호출됨
    assert forbid_dual_adapter == []


@pytest.mark.parametrize("fn", _FACTORIES, ids=lambda f: f.__name__)
def test_bypass_control_valid_value_still_builds(fn, bypass_policy, forbid_dual_adapter, tmp_path):
    """대조군: 같은 우회 상태에서 허용 값(sqlite)은 정상 생성된다 — 우회 장치 자체가 factory를 깨지 않음."""
    adapter = fn(_cfg(tmp_path, "sqlite"))
    assert type(adapter) is SQLiteAdapter
    assert set(bypass_policy) == {"sqlite"}
    assert forbid_dual_adapter == []
