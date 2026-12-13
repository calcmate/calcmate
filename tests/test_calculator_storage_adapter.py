# -*- coding: utf-8 -*-
"""tests/test_calculator_storage_adapter.py

CALCMATE-CALCULATOR-QUALITY-R27: calculators 전용 CalculatorSQLiteFirstAdapter(S1a)와
SQLiteAdapter strict 조회·update_sync_status, dual_adapter의 calculators 재시도 분기 검증.

격리 원칙:
  - SQLite는 전부 tmp_path DB만 사용한다(운영 data/blog_auto.db 미접촉).
  - Sheets는 FakeSheetsAdapter로 대체한다(실제 Google Sheets·네트워크 미접촉).
  - sqlite_first_adapter 모듈의 enqueue_sync/_notify_sheet_failure는 스파이로 교체한다
    (Telegram·실제 큐 파일 미접촉).
  - dual_adapter._SYNC_QUEUE_PATH는 tmp_path로 격리하고, 실제 data/sync/pending_sync.json의
    SHA256이 이 파일 실행 전후로 같은지 마지막 테스트에서 확인한다.
"""
import hashlib
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import adapters.db.dual_adapter as dual_adapter_module
import adapters.db.sheets_adapter as sheets_adapter_module
import adapters.db.sqlite_first_adapter as sfa
from adapters.db.dual_adapter import enqueue_sync, retry_pending_sync, _load_queue
from adapters.db.factory import get_calculator_storage_adapter, get_template_storage_adapter
from adapters.db.policy import StorageUnavailableError
from adapters.db.sqlite_adapter import SQLiteAdapter
from adapters.db.sqlite_first_adapter import CalculatorSQLiteFirstAdapter, SQLiteFirstAdapter


_REAL_QUEUE_PATH = Path(__file__).resolve().parent.parent / "data" / "sync" / "pending_sync.json"


def _sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


_REAL_QUEUE_HASH_BEFORE = _sha(_REAL_QUEUE_PATH)

_ID_COL = {"calculators": "id", "app_templates": "template_id"}


class FakeSheetsAdapter:
    """SheetsAdapter 대역. update()는 실제 SheetsAdapter처럼 대상 행이 없으면 아무것도 하지 않는다."""

    def __init__(self, fail=False):
        self.fail = fail
        self.tables = {}
        self.calls = []

    def _rows(self, table):
        return [dict(r) for r in self.tables.get(table, {}).values()]

    def get_all(self, table, **kwargs):
        self.calls.append(("get_all", table))
        return self._rows(table)

    def get_where(self, table, filters):
        self.calls.append(("get_where", table))
        rows = self._rows(table)
        for col, val in filters.items():
            rows = [r for r in rows if str(r.get(col, "")) == str(val)]
        return rows

    def insert(self, table, row):
        self.calls.append(("insert", table))
        if self.fail:
            raise RuntimeError("simulated sheets insert failure")
        idc = _ID_COL.get(table, "id")
        self.tables.setdefault(table, {})[str(row.get(idc, ""))] = dict(row)
        return str(row.get(idc, ""))

    def update(self, table, row_id, data):
        self.calls.append(("update", table))
        if self.fail:
            raise RuntimeError("simulated sheets update failure")
        store = self.tables.setdefault(table, {})
        if str(row_id) in store:
            store[str(row_id)].update(data)

    def delete(self, table, row_id):
        self.calls.append(("delete", table))
        if self.fail:
            raise RuntimeError("simulated sheets delete failure")
        self.tables.setdefault(table, {}).pop(str(row_id), None)

    def invalidate_cache(self, table=None):
        pass


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    """큐 파일 격리 + sqlite_first_adapter의 큐 등록·알림을 스파이로 교체."""
    monkeypatch.setattr(dual_adapter_module, "_SYNC_QUEUE_PATH", tmp_path / "pending_sync.json")
    calls = {"enqueue": [], "notify": []}
    monkeypatch.setattr(sfa, "enqueue_sync", lambda *a, **k: calls["enqueue"].append((a, k)))
    monkeypatch.setattr(sfa, "_notify_sheet_failure", lambda *a, **k: calls["notify"].append((a, k)))
    return calls


def _cfg(tmp_path, db_name="test_r27_calc.db"):
    return {"DB_ADAPTER": "dual", "SQLITE_PATH": db_name, "_root": str(tmp_path)}


def _seed_calculators_table(cfg):
    """운영 calculators처럼 sync_status·updated_at 컬럼이 이미 있는 테이블을 만든다."""
    path = Path(cfg["_root"]) / cfg["SQLITE_PATH"]
    conn = sqlite3.connect(str(path))
    try:
        conn.execute('CREATE TABLE IF NOT EXISTS "calculators" '
                     '("id" TEXT, "slug" TEXT, "name" TEXT, "faq" TEXT, "template_id" TEXT, '
                     '"sync_status" TEXT, "updated_at" TEXT)')
        conn.commit()
    finally:
        conn.close()
    return path


def _read_row(cfg, row_id):
    rows = SQLiteAdapter(cfg).get_where_strict("calculators", {"id": row_id})
    return rows[0] if rows else None


def _make_calc_adapter(tmp_path, sheets_fail=False, db_name="test_r27_calc.db"):
    adapter = CalculatorSQLiteFirstAdapter(_cfg(tmp_path, db_name))
    adapter._sheets = FakeSheetsAdapter(fail=sheets_fail)
    return adapter


def _row(**kw):
    base = {"id": "calc_1", "slug": "jeonse-test", "name": "테스트", "faq": "[]",
            "template_id": "tpl_X", "updated_at": "2026-01-01T00:00:00"}
    base.update(kw)
    return base


# ── 0. factory 범위 ───────────────────────────────────────────────

def test_00_factory_returns_calculator_subclass_only_for_calculators(tmp_path):
    cfg = _cfg(tmp_path)
    calc_adapter = get_calculator_storage_adapter(cfg)
    tpl_adapter = get_template_storage_adapter(cfg)
    assert isinstance(calc_adapter, CalculatorSQLiteFirstAdapter)
    assert type(tpl_adapter) is SQLiteFirstAdapter   # 다른 테이블은 기존 공용 클래스 그대로


def test_00b_calculator_adapter_rejects_other_tables(tmp_path):
    cfg = _cfg(tmp_path)
    adapter = _make_calc_adapter(tmp_path)
    with pytest.raises(ValueError):
        adapter.get_all("app_templates")
    with pytest.raises(ValueError):
        adapter.insert("app_templates", {"template_id": "tpl_1"})
    db = Path(cfg["_root"]) / cfg["SQLITE_PATH"]
    assert not db.exists()   # 거부된 쓰기는 SQLite에 아무것도 만들지 않는다
    assert adapter._sheets.calls == []


# ── 1. 정상 조회 — Sheets 미호출 ───────────────────────────────────

def test_01_normal_read_uses_sqlite_only(tmp_path):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path)
    adapter.insert("calculators", _row())
    adapter._sheets.calls.clear()

    assert [r["id"] for r in adapter.get_all("calculators")] == ["calc_1"]
    assert [r["id"] for r in adapter.get_where("calculators", {"slug": "jeonse-test"})] == ["calc_1"]
    assert adapter._sheets.calls == []


# ── 2. 조회 실패 — Sheets fallback 미호출 (D3 P0-1: StorageUnavailableError, 원인 보존) ──

def test_02_sqlite_read_exception_does_not_fall_back_to_sheets(tmp_path, monkeypatch):
    adapter = _make_calc_adapter(tmp_path)
    adapter._sheets.tables["calculators"] = {"calc_1": {"id": "calc_1", "faq": "sheets-only"}}

    def _boom(table):
        raise sqlite3.DatabaseError("simulated sqlite corruption")
    # D3 P0-1: calculators 조회는 strict 경로만 쓴다(get_where_strict도 get_all_strict를 거친다).
    monkeypatch.setattr(adapter._sqlite, "get_all_strict", _boom)

    with pytest.raises(StorageUnavailableError) as ei:
        adapter.get_all("calculators")
    assert isinstance(ei.value.__cause__, sqlite3.DatabaseError)
    assert str(ei.value.__cause__) == "simulated sqlite corruption"
    assert ei.value.cause_type == "DatabaseError"

    with pytest.raises(StorageUnavailableError) as ei:
        adapter.get_where("calculators", {"id": "calc_1"})
    assert isinstance(ei.value.__cause__, sqlite3.DatabaseError)
    assert ei.value.cause_type == "DatabaseError"
    assert adapter._sheets.calls == []


# ── 3. 빈 결과(EMPTY)와 조회 실패(STORAGE_ERROR)의 구분 ──────────────

def test_03_strict_distinguishes_empty_from_failure(tmp_path):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path)
    assert adapter.get_all_strict("calculators") == []          # EMPTY: 테이블은 있고 행이 없음
    assert adapter.get_all("calculators") == []                 # EMPTY: get_all도 같은 결과

    missing = _make_calc_adapter(tmp_path, db_name="does_not_exist.db")
    # STORAGE_ERROR: DB 파일 없음. D3 P0-1 — get_all()도 빈 목록으로 숨기지 않는다(S1a 한계 해소).
    for method in ("get_all_strict", "get_all"):
        with pytest.raises(StorageUnavailableError) as ei:
            getattr(missing, method)("calculators")
        assert isinstance(ei.value.__cause__, sqlite3.OperationalError)
    assert not (tmp_path / "does_not_exist.db").exists()
    assert adapter._sheets.calls == [] and missing._sheets.calls == []


def test_03b_strict_raises_when_table_missing(tmp_path):
    cfg = _cfg(tmp_path)
    db = Path(cfg["_root"]) / cfg["SQLITE_PATH"]
    sqlite3.connect(str(db)).close()                             # DB는 있지만 calculators 테이블 없음
    adapter = _make_calc_adapter(tmp_path)
    # STORAGE_ERROR: 테이블 없음. D3 P0-1 — get_where()도 빈 목록으로 숨기지 않는다.
    for method in ("get_where_strict", "get_where"):
        with pytest.raises(StorageUnavailableError) as ei:
            getattr(adapter, method)("calculators", {"id": "x"})
        assert isinstance(ei.value.__cause__, sqlite3.OperationalError)
        assert "no such table" in str(ei.value.__cause__)
    assert adapter._sheets.calls == []


# ── 4. 다른 테이블의 기존 fallback 유지 ─────────────────────────────

def test_04_app_templates_keeps_sheets_fallback(tmp_path, monkeypatch):
    adapter = SQLiteFirstAdapter(_cfg(tmp_path, "test_r27_tpl.db"))
    adapter._sheets = FakeSheetsAdapter()
    adapter.insert("app_templates", {"template_id": "tpl_i", "html_template": "backup-source"})

    def _boom(table):
        raise RuntimeError("simulated sqlite corruption")
    monkeypatch.setattr(adapter._sqlite, "get_all", _boom)

    rows = adapter.get_all("app_templates")
    assert any(r.get("html_template") == "backup-source" for r in rows)   # 기존 복구 동작 그대로


# ── 5. insert 백업 실패 — 큐 키는 id ───────────────────────────────

def test_05_insert_backup_failure_queues_by_id_not_template_id(tmp_path, _isolate):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path, sheets_fail=True)

    assert adapter.insert("calculators", _row()) == "calc_1"     # 운영 성공(예외 없음)

    assert len(_isolate["enqueue"]) == 1
    args, kwargs = _isolate["enqueue"][0]
    assert args[0] == "insert" and args[1] == "calculators"
    assert args[3] == "calc_1" and args[3] != "tpl_X"
    assert kwargs["direction"] == "sqlite_to_sheets"
    assert kwargs["source_adapter"] == "CalculatorSQLiteFirstAdapter"
    assert any("id=calc_1" in a[1] for a, _ in _isolate["notify"])

    row = _read_row(cfg, "calc_1")
    assert row is not None                                       # 백업 실패로 롤백하지 않음
    assert row["sync_status"] == "sync_pending"


# ── 6. id 없는 행 — 큐 등록 거부 ───────────────────────────────────

@pytest.mark.parametrize("sheets_fail", [False, True])
def test_06_row_without_id_creates_no_queue_entry(tmp_path, _isolate, sheets_fail):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path, sheets_fail=sheets_fail)
    row = _row()
    del row["id"]

    adapter.insert("calculators", row)

    assert _isolate["enqueue"] == []
    assert ("insert", "calculators") not in adapter._sheets.calls   # 추적 불가 행은 백업 생략
    assert len(_isolate["notify"]) == 1
    assert SQLiteAdapter(cfg).get_where_strict("calculators", {"slug": "jeonse-test"})   # SQLite 쓰기는 유지


# ── 7. 백업 성공·실패 상태 ─────────────────────────────────────────

def test_07_backup_success_marks_synced(tmp_path, _isolate):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path)
    adapter.insert("calculators", _row())
    assert _read_row(cfg, "calc_1")["sync_status"] == "synced"
    assert "calc_1" in adapter._sheets.tables["calculators"]
    assert _isolate["enqueue"] == []


def test_07b_update_backup_failure_marks_pending_and_keeps_sqlite_value(tmp_path, _isolate):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path)
    adapter.insert("calculators", _row())
    adapter._sheets.fail = True

    adapter.update("calculators", "calc_1", {"faq": "[\"new\"]"})

    row = _read_row(cfg, "calc_1")
    assert row["faq"] == "[\"new\"]"
    assert row["sync_status"] == "sync_pending"
    args, kwargs = _isolate["enqueue"][-1]
    assert args[0] == "update" and args[3] == "calc_1"
    assert kwargs["source_adapter"] == "CalculatorSQLiteFirstAdapter"


def test_07c_status_write_failure_does_not_fail_operation(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path)

    def _boom(*a, **k):
        raise sqlite3.OperationalError("simulated status write failure")
    monkeypatch.setattr(adapter._sqlite, "update_sync_status", _boom)

    assert adapter.insert("calculators", _row()) == "calc_1"
    assert _read_row(cfg, "calc_1") is not None


# ── 8. sync 상태 변경은 updated_at을 바꾸지 않고 스키마도 바꾸지 않음 ──

def test_08_sync_status_does_not_touch_updated_at(tmp_path):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path)
    adapter.insert("calculators", _row(updated_at="2026-01-01T00:00:00"))
    assert _read_row(cfg, "calc_1")["updated_at"] == "2026-01-01T00:00:00"   # synced 표시 후에도 그대로

    assert SQLiteAdapter(cfg).update_sync_status("calculators", "calc_1", "sync_pending") is True
    row = _read_row(cfg, "calc_1")
    assert row["sync_status"] == "sync_pending"
    assert row["updated_at"] == "2026-01-01T00:00:00"


def test_08b_update_sync_status_never_alters_schema(tmp_path):
    cfg = _cfg(tmp_path)
    db = Path(cfg["_root"]) / cfg["SQLITE_PATH"]
    conn = sqlite3.connect(str(db))
    conn.execute('CREATE TABLE "calculators" ("id" TEXT, "updated_at" TEXT)')   # sync_status 컬럼 없음
    conn.execute('INSERT INTO "calculators" VALUES (?, ?)', ["calc_1", "2026-01-01T00:00:00"])
    conn.commit()
    conn.close()

    assert SQLiteAdapter(cfg).update_sync_status("calculators", "calc_1", "synced") is False
    conn = sqlite3.connect(str(db))
    cols = [r[1] for r in conn.execute('PRAGMA table_info("calculators")')]
    conn.close()
    assert cols == ["id", "updated_at"]                          # 자동 ALTER TABLE 없음

    missing_cfg = _cfg(tmp_path, "no_such.db")
    assert SQLiteAdapter(missing_cfg).update_sync_status("calculators", "calc_1", "synced") is False
    assert not (tmp_path / "no_such.db").exists()                # DB 파일을 새로 만들지 않음
    assert SQLiteAdapter(cfg).update_sync_status("calculators", "", "synced") is False


# ── 9. 재시도(calculators 전용 분기) — 최신 SQLite 값, 멱등 ─────────

def _use_fake_sheets(monkeypatch, fake):
    monkeypatch.setattr(sheets_adapter_module, "SheetsAdapter", lambda cfg: fake)


def _seed_row(cfg, **kw):
    _seed_calculators_table(cfg)
    row = _row(**kw)
    SQLiteAdapter(cfg).insert("calculators", row)
    return row


def test_09_retry_uses_latest_sqlite_row_not_stale_payload(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed_row(cfg, faq="latest")
    fake = FakeSheetsAdapter()
    fake.tables["calculators"] = {"calc_1": {"id": "calc_1", "faq": "older"}}
    _use_fake_sheets(monkeypatch, fake)

    qid = enqueue_sync("update", "calculators", {"faq": "stale-payload"}, "calc_1", "boom",
                       direction="sqlite_to_sheets", source_adapter="CalculatorSQLiteFirstAdapter")
    res = retry_pending_sync(qid, cfg)

    assert res["result"] == "success"
    assert fake.tables["calculators"]["calc_1"]["faq"] == "latest"
    assert set(fake.tables["calculators"]["calc_1"]) == {"id", "faq"}   # Sheets 헤더 자동 확장 없음
    assert _load_queue() == []
    assert _read_row(cfg, "calc_1")["sync_status"] == "synced"


def test_09b_retry_insert_is_idempotent(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed_row(cfg)
    fake = FakeSheetsAdapter()
    _use_fake_sheets(monkeypatch, fake)

    for _ in range(2):
        qid = enqueue_sync("insert", "calculators", {"id": "calc_1"}, "calc_1", "boom",
                           direction="sqlite_to_sheets", source_adapter="CalculatorSQLiteFirstAdapter")
        assert retry_pending_sync(qid, cfg)["result"] == "success"

    assert list(fake.tables["calculators"]) == ["calc_1"]
    assert [c for c in fake.calls if c[0] == "insert"] == [("insert", "calculators")]


def test_09c_retry_fails_without_sheets_write_when_sqlite_row_missing(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    fake = FakeSheetsAdapter()
    _use_fake_sheets(monkeypatch, fake)

    qid = enqueue_sync("insert", "calculators", {"id": "ghost"}, "ghost", "boom",
                       direction="sqlite_to_sheets", source_adapter="CalculatorSQLiteFirstAdapter")
    res = retry_pending_sync(qid, cfg)

    assert res["result"] == "failed"
    assert fake.calls == []
    assert _load_queue()[0]["retry_count"] == 1


# ── 10. legacy 큐 항목·기존 호출부 호환 ─────────────────────────────

def test_10_legacy_item_without_direction_still_unsupported(tmp_path):
    dual_adapter_module._save_queue([{
        "id": "legacy_1", "op": "insert", "table": "calculators", "row": {"id": "c1"},
        "row_id": "c1", "retry_count": 0, "status": "pending", "error": "",
        "created_at": "2026-01-01T00:00:00", "last_attempt_at": None,
    }])
    assert retry_pending_sync("legacy_1", _cfg(tmp_path))["result"] == "unsupported"


def test_10b_sqlite_first_adapter_items_keep_existing_route(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    fake = FakeSheetsAdapter()
    _use_fake_sheets(monkeypatch, fake)
    seen = []
    monkeypatch.setattr(SQLiteFirstAdapter, "_backup_insert_to_sheets",
                        lambda self, table, row: seen.append((table, row)))

    qid = enqueue_sync("insert", "calculators", {"id": "c1"}, "c1", "boom",
                       direction="sqlite_to_sheets", source_adapter="SQLiteFirstAdapter")
    assert retry_pending_sync(qid, cfg)["result"] == "success"
    assert seen == [("calculators", {"id": "c1"})]   # 기존 SQLiteFirstAdapter 재시도 경로
    assert fake.calls == []                           # calculators 신규 분기로 새지 않음


def test_10c_delete_backup_failure_targets_sheets_only(tmp_path, _isolate):
    cfg = _cfg(tmp_path)
    _seed_calculators_table(cfg)
    adapter = _make_calc_adapter(tmp_path)
    adapter.insert("calculators", _row())
    adapter._sheets.fail = True

    adapter.delete("calculators", "calc_1")

    assert _read_row(cfg, "calc_1") is None
    args, kwargs = _isolate["enqueue"][-1]
    assert args[0] == "delete" and args[3] == "calc_1"
    assert kwargs["delete_targets"] == {"sqlite": False, "sheets": True}


# ── 마지막: 실제 큐 파일 불변 ──────────────────────────────────────

def test_zz_real_queue_file_untouched():
    assert _sha(_REAL_QUEUE_PATH) == _REAL_QUEUE_HASH_BEFORE
