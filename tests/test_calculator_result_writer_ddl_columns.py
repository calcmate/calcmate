# -*- coding: utf-8 -*-
"""tests/test_calculator_result_writer_ddl_columns.py — Phase A-1 DDL 컬럼 분류(U1~U3) 회귀 테스트

대상: adapters/db/calculator_result_writer.py (ResultSQLiteWriter)

계약(U1~U3)
  - columns_added            : DDL을 실행했고 새 연결 PRAGMA로 존재가 확인된 컬럼
  - columns_add_unconfirmed  : DDL을 실행했으나 존재를 확인하지 못한 컬럼
  - ddl_columns_unattempted  : DDL 실행을 시작하지 못한 컬럼 (columns_add_unconfirmed에 넣지 않는다)
  - 한 컬럼은 세 경고 중 하나에만 나타난다.

격리 원칙
  - SQLite는 전부 tmp_path DB만 쓴다(운영 data/blog_auto.db 미접촉, Sheets·네트워크 미접촉).
  - 상태 조회 실패·SQL 오류·검증 실패는 연결 래퍼(_FakeConn)로 주입한다. 운영 코드는 수정하지 않는다.
"""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.db.calculator_result_writer import ResultSQLiteWriter
from adapters.db.write_result import WriteResult


# ------------------------------------------------------------------ 테스트 도구
class _FakeConn:
    """실제 sqlite3 연결을 감싸 in_transaction 조회·SQL 실행 결과를 조작하는 래퍼."""

    def __init__(self, real, probes=None, fail_sql=(), swallow_sql=(), pragma_fail=False):
        self._real = real
        self._probes = list(probes or [])
        self._fail_sql = tuple(fail_sql)
        self._swallow_sql = tuple(swallow_sql)
        self._pragma_fail = pragma_fail

    @property
    def in_transaction(self):
        if self._probes:
            v = self._probes.pop(0)
            if isinstance(v, BaseException):
                raise v
            return v
        return self._real.in_transaction

    def execute(self, sql, params=None):
        for s in self._fail_sql:
            if s in sql:
                raise sqlite3.OperationalError(f"injected failure: {s}")
        for s in self._swallow_sql:
            if s in sql:
                return self._real.execute("SELECT 1")     # 실행된 것처럼 보이지만 컬럼은 생기지 않음
        if self._pragma_fail and sql.startswith("PRAGMA"):
            raise sqlite3.OperationalError("injected pragma failure")
        return self._real.execute(sql) if params is None else self._real.execute(sql, params)

    def commit(self):
        return self._real.commit()

    def rollback(self):
        return self._real.rollback()

    def close(self):
        return self._real.close()


def _make_db(path, columns=("id", "name"), rows=(("r1", "old"),)):
    c = sqlite3.connect(str(path))
    if columns:
        c.execute("CREATE TABLE calculators (%s)" % ", ".join(f'"{k}" TEXT' for k in columns))
        for r in rows:
            c.execute("INSERT INTO calculators (%s) VALUES (%s)" % (
                ", ".join(f'"{k}"' for k in columns[:len(r)]), ", ".join("?" for _ in r)), r)
    c.commit()
    c.close()


def _columns(path):
    c = sqlite3.connect(str(path))
    try:
        return [r[1] for r in c.execute('PRAGMA table_info("calculators")')]
    finally:
        c.close()


def _count(path, row_id):
    c = sqlite3.connect(str(path))
    try:
        return c.execute('SELECT COUNT(*) FROM calculators WHERE id = ?', (row_id,)).fetchone()[0]
    finally:
        c.close()


def _writer(path, main=None, verify=None):
    """첫 번째 연결은 main 설정의 래퍼, 이후 연결(검증용)은 verify 설정의 래퍼로 연다."""
    state = {"n": 0}

    def factory(p, timeout):
        real = sqlite3.connect(p, timeout=timeout, isolation_level="")
        state["n"] += 1
        cfg = (main if state["n"] == 1 else verify) or {}
        return _FakeConn(real, **cfg)

    w = ResultSQLiteWriter(db_path=path, connect_factory=factory)
    w._opened = state
    return w


def _parse(res: WriteResult) -> dict:
    out = {"added": [], "unconfirmed": [], "unattempted": []}
    keys = {"columns_added:": "added", "columns_add_unconfirmed:": "unconfirmed",
            "ddl_columns_unattempted:": "unattempted"}
    for w in res.warnings:
        for prefix, k in keys.items():
            if w.startswith(prefix):
                assert not out[k], f"같은 경고가 두 번 나옴: {w}"
                out[k] = w[len(prefix):].split(",")
    all_cols = out["added"] + out["unconfirmed"] + out["unattempted"]
    assert len(all_cols) == len(set(all_cols)), f"컬럼이 여러 경고에 중복됨: {out}"
    return out


def _row(*extra):
    d = {"id": "n1"}
    d.update({c: "v" for c in extra})
    return d


# ------------------------------------------------------------------ U2: 사전 가드 중단
@pytest.mark.parametrize("probe,extra_warning", [
    (True, None),
    (RuntimeError("probe boom"), "in_transaction_unavailable"),
])
def test_u2_pre_guard_abort_existing_table_lists_all_missing_as_unattempted(tmp_path, probe, extra_warning):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"probes": [probe]})
    res = w.insert(_row("c1", "c2"), raise_on_error=False)
    p = _parse(res)
    assert p == {"added": [], "unconfirmed": [], "unattempted": ["c1", "c2"]}
    assert "ddl_requires_idle_connection" in res.warnings
    if extra_warning:
        assert extra_warning in res.warnings
    assert res.db_status == "failed" and res.persistence == "not_persisted"
    assert res.needs_attention is True and res.committed is False
    assert _columns(db) == ["id", "name"]
    assert _count(db, "n1") == 0


def test_u2_pre_guard_abort_missing_table_lists_all_payload_columns(tmp_path):
    db = tmp_path / "t.db"
    w = _writer(db, main={"probes": [True]})
    res = w.insert(_row("c1"), raise_on_error=False)
    assert _parse(res) == {"added": [], "unconfirmed": [], "unattempted": ["id", "c1"]}
    assert _columns(db) == []


def test_u2_pre_guard_abort_update_path(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"probes": [True]})
    res = w.update("r1", {"c1": "x"}, raise_on_error=False)
    p = _parse(res)
    assert p["unattempted"] == ["c1", "updated_at"] and not p["added"] and not p["unconfirmed"]


# ------------------------------------------------------------------ U3: ALTER SQL 오류
def test_u3_first_alter_sql_error(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"fail_sql": ['ADD COLUMN "c1"']})
    with pytest.raises(sqlite3.OperationalError) as ei:
        w.insert(_row("c1", "c2", "c3"))
    res = ei.value.write_result
    assert _parse(res) == {"added": [], "unconfirmed": ["c1"], "unattempted": ["c2", "c3"]}
    assert res.persistence == "not_persisted" and res.db_status == "failed"
    assert res.error.startswith("OperationalError: injected failure")
    assert _count(db, "n1") == 0


def test_u3_middle_alter_sql_error(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"fail_sql": ['ADD COLUMN "c2"']})
    res = w.insert(_row("c1", "c2", "c3"), raise_on_error=False)
    assert _parse(res) == {"added": ["c1"], "unconfirmed": ["c2"], "unattempted": ["c3"]}
    assert "c1" in _columns(db) and "c2" not in _columns(db) and "c3" not in _columns(db)


def test_u3_last_alter_sql_error_has_no_unattempted(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"fail_sql": ['ADD COLUMN "c2"']})
    res = w.insert(_row("c1", "c2"), raise_on_error=False)
    assert _parse(res) == {"added": ["c1"], "unconfirmed": ["c2"], "unattempted": []}


# ------------------------------------------------------------------ ALTER 직후 상태 이상
def test_post_alter_in_transaction_true_aborts_remaining(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"probes": [False, True]})        # 가드 False, c1 직후 True
    with pytest.raises(sqlite3.OperationalError) as ei:
        w.insert(_row("c1", "c2", "c3"))
    res = ei.value.write_result
    assert _parse(res) == {"added": ["c1"], "unconfirmed": [], "unattempted": ["c2", "c3"]}
    assert "ddl_in_transaction" in res.warnings
    assert res.persistence == "not_persisted" and res.retry_safe is False
    assert res.error.startswith("ddl_in_transaction:") and "OperationalError" not in res.error
    assert ei.value.__cause__ is None
    assert _count(db, "n1") == 0


def test_post_alter_lookup_failure_aborts_remaining(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    boom = RuntimeError("probe boom")
    w = _writer(db, main={"probes": [False, boom]})
    with pytest.raises(sqlite3.OperationalError) as ei:
        w.insert(_row("c1", "c2"))
    res = ei.value.write_result
    assert _parse(res) == {"added": ["c1"], "unconfirmed": [], "unattempted": ["c2"]}
    assert "in_transaction_unavailable" in res.warnings
    assert res.retry_safe is False and res.persistence == "not_persisted"
    assert ei.value.__cause__ is boom
    assert res.error == str(ei.value)


def test_post_alter_abort_on_last_column_has_no_unattempted(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"probes": [False, False, True]})   # c1 정상, c2 직후 True
    res = w.insert(_row("c1", "c2"), raise_on_error=False)
    assert _parse(res) == {"added": ["c1", "c2"], "unconfirmed": [], "unattempted": []}
    assert "ddl_in_transaction" in res.warnings


# ------------------------------------------------------------------ 검증 단계
def test_pragma_verification_failure_marks_executed_columns_unconfirmed(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, verify={"pragma_fail": True})
    res = w.insert(_row("c1", "c2"), raise_on_error=False)
    assert _parse(res) == {"added": [], "unconfirmed": ["c1", "c2"], "unattempted": []}
    assert res.persistence == "persisted" and res.db_status == "committed"
    assert res.retry_safe is None and res.needs_attention is False


def test_executed_but_absent_column_is_unconfirmed_not_unattempted(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"swallow_sql": ['ADD COLUMN "c1"']})   # c1 ALTER는 실행된 척하지만 컬럼 없음
    res = w.insert({"id": "n1", "c1": "v", "c2": "v"}, raise_on_error=False)
    # 컬럼 c1이 없으므로 INSERT 자체가 실패하지만 DDL 분류는 유지되어야 한다
    p = _parse(res)
    assert p["unconfirmed"] == ["c1"] and p["added"] == ["c2"] and p["unattempted"] == []


def test_all_alters_succeed(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db)
    res = w.insert(_row("c1", "c2"), raise_on_error=False)
    assert _parse(res) == {"added": ["c1", "c2"], "unconfirmed": [], "unattempted": []}
    assert res.db_status == "committed" and res.persistence == "persisted"
    assert res.committed is True and res.retry_safe is None
    assert _columns(db) == ["id", "name", "c1", "c2"]
    assert _count(db, "n1") == 1


# ------------------------------------------------------------------ CREATE 경로
def test_create_success(tmp_path):
    db = tmp_path / "t.db"
    w = _writer(db)
    res = w.insert(_row("c1"), raise_on_error=False)
    assert _parse(res) == {"added": ["id", "c1"], "unconfirmed": [], "unattempted": []}
    assert res.persistence == "persisted"


def test_create_sql_error_has_no_unattempted(tmp_path):
    db = tmp_path / "t.db"
    w = _writer(db, main={"fail_sql": ["CREATE TABLE"]})
    res = w.insert(_row("c1"), raise_on_error=False)
    assert _parse(res) == {"added": [], "unconfirmed": ["id", "c1"], "unattempted": []}
    assert res.persistence == "not_persisted" and res.db_status == "failed"


def test_create_post_ddl_abort_has_no_unattempted(tmp_path):
    db = tmp_path / "t.db"
    w = _writer(db, main={"probes": [False, True]})
    res = w.insert(_row("c1"), raise_on_error=False)
    p = _parse(res)
    assert p["unattempted"] == [] and p["added"] == ["id", "c1"] and p["unconfirmed"] == []
    assert "ddl_in_transaction" in res.warnings and res.retry_safe is False


# ------------------------------------------------------------------ DDL 이후 행 DML 단계
def test_dml_failure_after_successful_ddl_keeps_added_and_no_unattempted(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"fail_sql": ["INSERT INTO"]})
    res = w.insert(_row("c1", "c2"), raise_on_error=False)
    assert _parse(res) == {"added": ["c1", "c2"], "unconfirmed": [], "unattempted": []}
    assert res.db_status == "failed" and res.persistence == "not_persisted"
    assert _count(db, "n1") == 0


def test_no_ddl_needed_has_no_column_warnings(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db, columns=("id", "name", "updated_at"))     # update()는 updated_at을 자동 추가한다
    w = _writer(db)
    res = w.update("r1", {"name": "new"}, raise_on_error=False)
    assert _parse(res) == {"added": [], "unconfirmed": [], "unattempted": []}
    assert res.persistence == "persisted"
    assert w._opened["n"] == 1                       # 검증 연결을 열지 않는다


# ------------------------------------------------------------------ 주입 연결
def test_injected_connection_never_runs_ddl_or_column_warnings(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = ResultSQLiteWriter(db_path=db)
    conn = sqlite3.connect(str(db))
    try:
        res = w.insert(_row("c1"), conn=conn, raise_on_error=False)
    finally:
        conn.close()
    assert _parse(res) == {"added": [], "unconfirmed": [], "unattempted": []}
    assert res.db_status == "failed" and res.rollback_status == "caller_owned"
    assert _columns(db) == ["id", "name"]


# ------------------------------------------------------------------ 경고 순서
def test_warning_order_added_then_unconfirmed_then_unattempted(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"fail_sql": ['ADD COLUMN "c2"']})
    res = w.insert(_row("c1", "c2", "c3"), raise_on_error=False)
    names = [x.split(":")[0] for x in res.warnings]
    idx = [names.index(n) for n in ("columns_added", "columns_add_unconfirmed", "ddl_columns_unattempted")]
    assert idx == sorted(idx)
    assert res.warnings[-1] == "ddl_columns_unattempted:c3"


# ------------------------------------------------------------------ 기존 계약 보존 (R4, raise_on_error)
def test_abort_exception_contract_preserved(tmp_path):
    db = tmp_path / "t.db"
    _make_db(db)
    w = _writer(db, main={"probes": [True]})
    with pytest.raises(sqlite3.OperationalError) as ei:
        w.insert(_row("c1"))
    res = ei.value.write_result
    assert res.error == str(ei.value)
    assert res.error.startswith("ddl_requires_idle_connection:")
    assert ei.value.__cause__ is None
    assert res.retry_safe is True and res.rollback_status == "succeeded"
    assert res.needs_attention is True and res.committed is False


def test_input_validation_unchanged(tmp_path):
    db = tmp_path / "t.db"
    w = ResultSQLiteWriter(db_path=db)
    with pytest.raises(ValueError):
        w.insert({})
    with pytest.raises(ValueError):
        w.insert({'bad"col': "x"})
