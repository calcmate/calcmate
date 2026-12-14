# -*- coding: utf-8 -*-
"""D3 P0-2: DB_ADAPTER 공통 정책(adapters/db/policy.py) + 5개 factory + backup_manager 검증.

운영 DB·Sheets·설정 파일을 쓰지 않는다. 모든 경로는 tmp_path 아래다.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from adapters.db import policy
from adapters.db import factory as F
from adapters.db.policy import DBAdapterPolicyError, validate_db_adapter

_REPO = Path(__file__).resolve().parent.parent
_FACTORIES = [
    F.get_db_adapter,
    F.get_template_storage_adapter,
    F.get_calculator_storage_adapter,
    F.get_topic_pool_storage_adapter,
    F.get_blog_article_storage_adapter,
]


def _cfg(tmp_path, value):
    cfg = {"SQLITE_PATH": "p0_policy.db", "_root": str(tmp_path)}
    if value is not ...:
        cfg["DB_ADAPTER"] = value
    return cfg


# ── 정책 매트릭스(mode 인자 — 전역 상태 변경 없음) ─────────────────────────
@pytest.mark.parametrize("value", ["dual", " DUAL ", "Dual"])
def test_production_allows_dual(value):
    assert validate_db_adapter({"DB_ADAPTER": value}, mode="production") == "dual"


@pytest.mark.parametrize("value", ["sheets", "dual_legacy", "sqlite", "postgres", " SQLite "])
def test_production_rejects_non_dual(value):
    with pytest.raises(DBAdapterPolicyError) as ei:
        validate_db_adapter({"DB_ADAPTER": value}, mode="production")
    assert ei.value.code == "NOT_ALLOWED"


@pytest.mark.parametrize("cfg, code", [
    ({}, "MISSING"),
    ({"DB_ADAPTER": None}, "MISSING"),
    ({"DB_ADAPTER": ""}, "MISSING"),
    ({"DB_ADAPTER": "   "}, "MISSING"),
    ({"DB_ADAPTER": 1}, "INVALID_TYPE"),
    ({"DB_ADAPTER": ["dual"]}, "INVALID_TYPE"),
    ({"DB_ADAPTER": "mysql"}, "UNKNOWN"),
    (None, "MISSING"),
])
@pytest.mark.parametrize("mode", ["production", "test"])
def test_missing_invalid_unknown_fail_closed(cfg, code, mode):
    with pytest.raises(DBAdapterPolicyError) as ei:
        validate_db_adapter(cfg, mode=mode)
    assert ei.value.code == code


@pytest.mark.parametrize("value", ["dual", "sqlite"])
def test_test_mode_allows_dual_and_sqlite(value):
    assert validate_db_adapter({"DB_ADAPTER": value}, mode="test") == value


@pytest.mark.parametrize("value", ["sheets", "dual_legacy", "postgres"])
def test_test_mode_still_rejects_legacy(value):
    with pytest.raises(DBAdapterPolicyError) as ei:
        validate_db_adapter({"DB_ADAPTER": value}, mode="test")
    assert ei.value.code == "NOT_ALLOWED"


def test_error_message_does_not_echo_raw_value():
    raw = "zz-raw-config-value-should-not-leak"
    with pytest.raises(DBAdapterPolicyError) as ei:
        validate_db_adapter({"DB_ADAPTER": raw}, mode="production")
    assert raw not in str(ei.value)


def test_unknown_mode_rejected():
    with pytest.raises(ValueError):
        validate_db_adapter({"DB_ADAPTER": "dual"}, mode="staging")


# ── test mode 경계 ───────────────────────────────────────────────────────
def test_pytest_session_is_in_isolated_test_mode():
    assert policy.current_mode() == "test"
    root = policy.isolated_test_root()
    assert root is not None and root.is_dir()
    assert _REPO.resolve() not in root.parents
    assert Path(tempfile.gettempdir()).resolve() in root.parents


def test_new_process_defaults_to_production_even_with_guard_env():
    """환경변수로는 test mode가 켜지지 않는다 — 새 프로세스는 항상 production."""
    code = ("import sys; sys.path.insert(0, sys.argv[1]); "
            "from adapters.db import policy; print(policy.current_mode())")
    for extra in ({}, {policy.ENV_GUARD: "1"}, {policy.ENV_GUARD: "test"}):
        env = {k: v for k, v in os.environ.items() if k != policy.ENV_GUARD}
        env.update(extra)
        out = subprocess.run([sys.executable, "-I", "-c", code, str(_REPO)], env=env,
                             capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        assert out.stdout.strip() == "production"


def test_enable_test_mode_rejects_guard_env(monkeypatch, tmp_path):
    before = policy.isolated_test_root()
    monkeypatch.setenv(policy.ENV_GUARD, "1")
    with pytest.raises(RuntimeError):
        policy.enable_test_mode(isolated_root=tmp_path)
    assert policy.isolated_test_root() == before   # 기존 세션 상태 불변


def test_conftest_guard_rejects_pytest_run_when_env_set(tmp_path):
    """conftest 로드 단계에서 CALCMATE_TEST_DB_POLICY가 있으면 수집 전에 거부한다."""
    env = dict(os.environ)
    env[policy.ENV_GUARD] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    out = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "pytest", "-q", "-p", "no:cacheprovider",
         str(_REPO / "tests" / "test_db_adapter_policy.py"), "-k", "test_unknown_mode_rejected"],
        cwd=str(_REPO), env=env, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=300)
    combined = out.stdout + out.stderr
    assert out.returncode != 0
    assert policy.ENV_GUARD in combined
    assert "passed" not in combined


@pytest.mark.parametrize("bad", ["relative/dir", None])
def test_enable_test_mode_rejects_relative_or_missing_root(bad):
    with pytest.raises(ValueError):
        policy.enable_test_mode(isolated_root=bad)


def test_enable_test_mode_rejects_nonexistent_and_file(tmp_path):
    with pytest.raises(ValueError):
        policy.enable_test_mode(isolated_root=tmp_path / "nope")
    f = tmp_path / "file.txt"
    f.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError):
        policy.enable_test_mode(isolated_root=f)


@pytest.mark.parametrize("target", ["repo", "inside", "parent"])
def test_enable_test_mode_rejects_repo_overlap(target):
    path = {"repo": _REPO, "inside": _REPO / "tests", "parent": _REPO.parent}[target]
    with pytest.raises(ValueError):
        policy.enable_test_mode(isolated_root=path)


def test_enable_test_mode_rejects_outside_temp():
    windir = Path(os.environ.get("SystemRoot", "C:\\Windows"))
    if not windir.is_dir():
        pytest.skip("임시 디렉터리 밖의 기존 디렉터리를 찾지 못함")
    with pytest.raises(ValueError):
        policy.enable_test_mode(isolated_root=windir)


def test_enable_test_mode_rejects_link_into_repo(tmp_path, monkeypatch):
    """symlink/junction은 resolve 후 판정한다. 실제 저장소를 링크 대상으로 쓰지 않도록
    _REPO_ROOT를 임시 가짜 저장소로 바꿔 검증한다(링크 정리 시 실제 저장소 접촉 위험 제거)."""
    fake_repo = tmp_path / "fake_repo"
    fake_repo.mkdir()
    monkeypatch.setattr(policy, "_REPO_ROOT", fake_repo)
    link = tmp_path / "link_to_repo"
    made = None
    try:
        os.symlink(str(fake_repo), str(link), target_is_directory=True)
        made = "symlink"
    except (OSError, NotImplementedError):
        try:
            import _winapi
            _winapi.CreateJunction(str(fake_repo), str(link))
            made = "junction"
        except Exception:  # noqa: BLE001
            pytest.skip("symlink/junction 생성 불가(권한)")
    try:
        with pytest.raises(ValueError):
            policy.enable_test_mode(isolated_root=link)
        with pytest.raises(ValueError):
            policy.enable_test_mode(isolated_root=fake_repo)
    finally:
        if made == "symlink":
            link.unlink()
        elif made == "junction":
            os.rmdir(str(link))   # junction 자체만 제거(대상 디렉터리 내용은 건드리지 않음)
    assert not link.exists() and fake_repo.is_dir()


def test_enable_test_mode_rejects_different_root_while_active(tmp_path):
    assert policy.current_mode() == "test"
    with pytest.raises(RuntimeError):
        policy.enable_test_mode(isolated_root=tmp_path)


def test_enable_test_mode_same_root_is_idempotent():
    root = policy.isolated_test_root()
    assert policy.enable_test_mode(isolated_root=root) == root
    assert policy.current_mode() == "test"


# ── factory 5개: 같은 정책 ─────────────────────────────────────────────────
@pytest.mark.parametrize("fn", _FACTORIES, ids=lambda f: f.__name__)
@pytest.mark.parametrize("value", [..., "", "sheets", "dual_legacy", "postgres", "bogus", 7])
def test_all_factories_reject_policy_violations(fn, value, tmp_path):
    with pytest.raises(DBAdapterPolicyError):
        fn(_cfg(tmp_path, value))


@pytest.mark.parametrize("fn", _FACTORIES, ids=lambda f: f.__name__)
def test_all_factories_reject_sqlite_in_production(fn, tmp_path, monkeypatch):
    monkeypatch.setattr(policy, "_test_root", None)   # 이 테스트 동안만 production 판정
    assert policy.current_mode() == "production"
    with pytest.raises(DBAdapterPolicyError) as ei:
        fn(_cfg(tmp_path, "sqlite"))
    assert ei.value.code == "NOT_ALLOWED"


def test_factories_dual_in_production_return_sqlite_main_adapters(tmp_path, monkeypatch):
    from adapters.db.sqlite_primary_adapter import SQLitePrimaryAdapter
    from adapters.db.sqlite_first_adapter import SQLiteFirstAdapter, CalculatorSQLiteFirstAdapter
    monkeypatch.setattr(policy, "_test_root", None)
    cfg = _cfg(tmp_path, "dual")
    assert type(F.get_db_adapter(cfg)) is SQLitePrimaryAdapter
    assert type(F.get_calculator_storage_adapter(cfg)) is CalculatorSQLiteFirstAdapter
    for fn in (F.get_template_storage_adapter, F.get_topic_pool_storage_adapter,
               F.get_blog_article_storage_adapter):
        assert type(fn(cfg)) is SQLiteFirstAdapter


def test_factories_sqlite_in_test_mode(tmp_path):
    from adapters.db.sqlite_adapter import SQLiteAdapter
    cfg = _cfg(tmp_path, "sqlite")
    for fn in _FACTORIES:
        assert type(fn(cfg)) is SQLiteAdapter


# ── backup_manager: 정책 검증만(백업 동작 확장 없음) ─────────────────────────
@pytest.mark.parametrize("value", [..., "", "sheets", "dual_legacy", "postgres", "bogus"])
def test_backup_manager_rejects_policy_violations(value, tmp_path):
    from modules.backup_manager import BackupManager
    with pytest.raises(DBAdapterPolicyError):
        BackupManager(_cfg(tmp_path, value))
    assert not (tmp_path / "backups").exists()   # 거부 시 백업 디렉터리도 만들지 않음


def test_backup_manager_dual_keeps_existing_skip_behavior(tmp_path, monkeypatch):
    import zipfile
    from modules import backup_manager as BM
    import adapters.db.factory as factory_mod

    def _no_adapter(*a, **k):
        raise AssertionError("dual에서 Sheets/SQLite 백업 분기가 adapter를 만들면 안 됨")
    monkeypatch.setattr(factory_mod, "get_db_adapter", _no_adapter)
    bm = BM.BackupManager(_cfg(tmp_path, "dual"))
    zp = tmp_path / "t.zip"
    with zipfile.ZipFile(str(zp), "w") as zf:
        bm._backup_sheets(zf)
        bm._backup_sqlite(zf)
    with zipfile.ZipFile(str(zp)) as zf:
        assert zf.namelist() == []
