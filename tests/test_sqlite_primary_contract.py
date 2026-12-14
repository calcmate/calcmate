# -*- coding: utf-8 -*-
"""tests/test_sqlite_primary_contract.py — CALCMATE-DB-SQLITE-PRIMARY-NEXT-STEP-42

SQLite = Primary / Google Sheets = 백업 계약을 검증한다.
  - SQLitePrimaryAdapter(DB_ADAPTER=dual) 읽기·쓰기·백업 실패·재시도
  - dashboard_cache 원본·폴백, scripts/_rebuild_site.py 원본
  - calculator_3way_sync(article_content·faq), calculator_site_sync(콘텐츠 정합성)

격리 원칙:
  - SQLite는 전부 tmp_path DB만 쓴다(운영 data/blog_auto.db 미접촉).
  - SheetsAdapter는 FakeSheets로 교체한다(실제 Google Sheets·네트워크 미접촉).
  - pending_sync 큐는 tmp_path로, Telegram 알림은 스파이로 교체한다.
  - 마지막 테스트에서 실제 pending_sync.json·dashboard_cache.db SHA256 불변을 확인한다.
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import adapters.db.dual_adapter as dual_adapter_module
import adapters.db.sheets_adapter as sheets_adapter_module
import adapters.db.sqlite_first_adapter as sfa
import adapters.db.sqlite_primary_adapter as spa
from adapters.db.dual_adapter import DualAdapter, _load_queue, retry_pending_sync
from adapters.db.factory import get_db_adapter
from adapters.db.sqlite_adapter import SQLiteAdapter
from adapters.db.sqlite_primary_adapter import SQLitePrimaryAdapter
from modules import calculator_3way_sync as three_way
from modules import calculator_site_sync as site_sync
from modules import dashboard_cache

_ROOT = Path(__file__).resolve().parent.parent
_REAL_FILES = [_ROOT / "data" / "sync" / "pending_sync.json",
               _ROOT / "data" / "cache" / "dashboard_cache.db"]


def _sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


_REAL_HASHES_BEFORE = {str(p): _sha(p) for p in _REAL_FILES}

_ID = {"calculators": "id", "articles": "ID", "app_templates": "template_id",
       "sites": "site_id", "logs": "로그ID"}


class FakeSheets:
    """SheetsAdapter 대역. read_boom=True면 읽기 호출 자체를 실패로 기록한다."""

    def __init__(self, fail=False, read_boom=False):
        self.fail = fail
        self.read_boom = read_boom
        self.tables = {}
        self.calls = []

    def seed(self, table, rows):
        for r in rows:
            self.tables.setdefault(table, {})[str(r.get(_ID.get(table, "id"), ""))] = dict(r)

    def _rows(self, table):
        return [dict(r) for r in self.tables.get(table, {}).values()]

    def get_all(self, table, **kwargs):
        self.calls.append(("get_all", table))
        if self.read_boom:
            raise AssertionError("Sheets get_all must not be called")
        return self._rows(table)

    def get_where(self, table, filters):
        self.calls.append(("get_where", table))
        if self.read_boom:
            raise AssertionError("Sheets get_where must not be called")
        rows = self._rows(table)
        for col, val in filters.items():
            rows = [r for r in rows if str(r.get(col, "")) == str(val)]
        return rows

    def insert(self, table, row):
        self.calls.append(("insert", table))
        if self.fail:
            raise RuntimeError("simulated sheets insert failure")
        key = str(row.get(_ID.get(table, "id"), ""))
        self.tables.setdefault(table, {})[key] = dict(row)
        return key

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

    def writes(self):
        return [c for c in self.calls if c[0] in ("insert", "update", "delete")]


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(dual_adapter_module, "_SYNC_QUEUE_PATH", tmp_path / "pending_sync.json")
    notes = []
    monkeypatch.setattr(spa, "_notify_sheet_failure", lambda *a, **k: notes.append(a))
    monkeypatch.setattr(sfa, "_notify_sheet_failure", lambda *a, **k: notes.append(a))
    return notes


@pytest.fixture
def sheets(monkeypatch):
    """모든 adapter가 새로 만드는 SheetsAdapter를 하나의 FakeSheets로 바꾼다."""
    fake = FakeSheets()
    factory = lambda cfg: fake
    monkeypatch.setattr(spa, "SheetsAdapter", factory)
    monkeypatch.setattr(sfa, "SheetsAdapter", factory)
    monkeypatch.setattr(sheets_adapter_module, "SheetsAdapter", factory)
    return fake


def _cfg(tmp_path, db="data/test_step42.db"):
    return {"DB_ADAPTER": "dual", "SQLITE_PATH": db, "_root": str(tmp_path),
            "SITE_URL": "https://example.test"}


def _create(cfg, table, cols):
    path = Path(cfg["_root"]) / cfg["SQLITE_PATH"]
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        col_sql = ", ".join(f'"{c}" TEXT' for c in cols)
        conn.execute(f'CREATE TABLE IF NOT EXISTS "{table}" ({col_sql})')
        conn.commit()
    finally:
        conn.close()


def _insert_raw(cfg, table, row):
    path = Path(cfg["_root"]) / cfg["SQLITE_PATH"]
    conn = sqlite3.connect(str(path))
    try:
        cols = ", ".join(f'"{k}"' for k in row)
        conn.execute(f'INSERT INTO "{table}" ({cols}) VALUES ({", ".join("?" for _ in row)})',
                     list(row.values()))
        conn.commit()
    finally:
        conn.close()


_ART_COLS = ["ID", "정책명", "상태값", "sync_status", "updated_at"]
_CALC_COLS = ["id", "slug", "name", "status", "article_content", "faq", "input_schema",
              "output_schema", "published_url", "sync_status", "updated_at"]


# ── 0. factory ──────────────────────────────────────────────────────

def test_00_factory_dual_is_sqlite_primary_and_legacy_is_explicit(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    assert type(get_db_adapter(cfg)) is SQLitePrimaryAdapter
    # P2-A(2026-11-23): factory의 dual_legacy 선택 경로 제거 — DualAdapter를 만들지 않고 거부한다.
    with pytest.raises(ValueError):
        get_db_adapter({**cfg, "DB_ADAPTER": "dual_legacy"})
    assert type(get_db_adapter({**cfg, "DB_ADAPTER": "sqlite"})) is SQLiteAdapter


# ── 1. 읽기 ─────────────────────────────────────────────────────────

def test_01_sqlite_value_wins_over_different_sheets_value(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    _insert_raw(cfg, "articles", {"ID": "a1", "정책명": "SQLite 최신", "상태값": "발행완료"})
    sheets.seed("articles", [{"ID": "a1", "정책명": "Sheets 옛값", "상태값": "대기"}])
    sheets.read_boom = True
    db = get_db_adapter(cfg)
    assert [r["정책명"] for r in db.get_all("articles")] == ["SQLite 최신"]
    assert db.get_where("articles", {"ID": "a1"})[0]["상태값"] == "발행완료"
    assert sheets.calls == []


def test_02_valid_empty_sqlite_result_is_not_filled_from_sheets(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    sheets.seed("articles", [{"ID": "a1", "정책명": "Sheets에만 있음"}])
    db = get_db_adapter(cfg)
    assert db.get_all("articles") == []
    assert db.get_where("articles", {"ID": "a1"}) == []
    assert sheets.calls == []


@pytest.mark.parametrize("make_db", [False, True], ids=["db_file_missing", "table_missing"])
def test_03_sqlite_read_failure_raises_and_never_returns_sheets(tmp_path, sheets, make_db):
    cfg = _cfg(tmp_path)
    if make_db:
        _create(cfg, "other_table", ["x"])
    sheets.seed("articles", [{"ID": "a1", "정책명": "오래된 Sheets 값"}])
    db = get_db_adapter(cfg)
    with pytest.raises(sqlite3.OperationalError):
        db.get_all("articles")
    with pytest.raises(sqlite3.OperationalError):
        db.get_where("articles", {"ID": "a1"})
    assert sheets.calls == []


# ── 2. 쓰기·백업 ────────────────────────────────────────────────────

def test_04_backup_failure_keeps_sqlite_and_queues_exactly_once(tmp_path, sheets, _isolate):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    sheets.fail = True
    db = get_db_adapter(cfg)
    db.insert("articles", {"ID": "a1", "정책명": "새 글", "상태값": "대기"})   # 예외 없음 = 운영 성공
    row = SQLiteAdapter(cfg).get_where_strict("articles", {"ID": "a1"})[0]
    assert row["정책명"] == "새 글"
    assert row["sync_status"] == "sync_pending"
    q = _load_queue()
    assert len(q) == 1
    assert (q[0]["op"], q[0]["table"], q[0]["row_id"]) == ("insert", "articles", "a1")
    assert (q[0]["direction"], q[0]["source_adapter"]) == ("sqlite_to_sheets", "SQLitePrimaryAdapter")
    assert q[0]["status"] == "pending"
    assert _isolate, "운영자 알림(스파이)이 호출돼야 한다"


def test_05_update_backup_failure_does_not_roll_back_sqlite(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    _insert_raw(cfg, "articles", {"ID": "a1", "정책명": "v1", "상태값": "대기", "sync_status": "synced"})
    sheets.fail = True
    get_db_adapter(cfg).update("articles", "a1", {"정책명": "v2"})
    row = SQLiteAdapter(cfg).get_where_strict("articles", {"ID": "a1"})[0]
    assert row["정책명"] == "v2" and row["상태값"] == "대기"
    assert row["sync_status"] == "sync_pending"
    assert [(i["op"], i["row_id"]) for i in _load_queue()] == [("update", "a1")]


def test_06_backup_success_marks_synced_without_queue(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    get_db_adapter(cfg).insert("articles", {"ID": "a1", "정책명": "글"})
    assert SQLiteAdapter(cfg).get_where_strict("articles", {"ID": "a1"})[0]["sync_status"] == "synced"
    assert sheets.tables["articles"]["a1"]["정책명"] == "글"
    assert _load_queue() == []


def test_07_sqlite_write_failure_never_writes_sheets(tmp_path, sheets, monkeypatch):
    cfg = _cfg(tmp_path)
    db = get_db_adapter(cfg)

    def _boom(*a, **k):
        raise sqlite3.OperationalError("disk I/O error (simulated)")
    monkeypatch.setattr(db._sqlite, "insert", _boom)
    monkeypatch.setattr(db._sqlite, "update", _boom)
    with pytest.raises(sqlite3.OperationalError):
        db.insert("articles", {"ID": "a1"})
    with pytest.raises(sqlite3.OperationalError):
        db.update("articles", "a1", {"정책명": "x"})
    assert sheets.writes() == []
    assert _load_queue() == []


def test_08_calculators_writes_use_calculator_sqlite_first_path(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "calculators", _CALC_COLS)
    sheets.fail = True
    get_db_adapter(cfg).insert("calculators", {"id": "c1", "slug": "s", "name": "n"})
    assert SQLiteAdapter(cfg).get_where_strict("calculators", {"id": "c1"})[0]["name"] == "n"
    q = _load_queue()
    assert len(q) == 1 and q[0]["source_adapter"] == "CalculatorSQLiteFirstAdapter"


def test_09_sqlite_only_table_is_not_backed_up(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    get_db_adapter(cfg).insert("sync_runs", {"run_id": "r1", "target": "x"})
    assert SQLiteAdapter(cfg).get_where_strict("sync_runs", {"run_id": "r1"})
    assert sheets.calls == [] and _load_queue() == []


# ── 3. 재시도 ───────────────────────────────────────────────────────

def _queue_failed_update(cfg, sheets):
    _create(cfg, "articles", _ART_COLS)
    _insert_raw(cfg, "articles", {"ID": "a1", "정책명": "v1", "상태값": "대기", "sync_status": "synced"})
    sheets.seed("articles", [{"ID": "a1", "정책명": "v0", "상태값": "대기", "발행URL": "keep-me"}])
    sheets.fail = True
    get_db_adapter(cfg).update("articles", "a1", {"정책명": "v2"})
    sheets.fail = False
    return _load_queue()[0]["id"]


def test_10_retry_uses_latest_sqlite_row_and_keeps_other_sheet_fields(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    qid = _queue_failed_update(cfg, sheets)
    # 큐 적재 후 SQLite가 더 바뀌었다 — 재시도는 큐 payload(v2)가 아니라 최신값(v3)을 쓴다.
    SQLiteAdapter(cfg).update("articles", "a1", {"정책명": "v3"})
    res = retry_pending_sync(qid, cfg)
    assert res["result"] == "success", res
    sheet_row = sheets.tables["articles"]["a1"]
    assert sheet_row["정책명"] == "v3"
    assert sheet_row["발행URL"] == "keep-me"            # Sheets의 다른 필드 보존
    assert "sync_status" not in sheet_row               # Sheets 헤더 확장 없음
    assert len(sheets.tables["articles"]) == 1
    assert _load_queue() == []
    assert SQLiteAdapter(cfg).get_where_strict("articles", {"ID": "a1"})[0]["sync_status"] == "synced"


def test_11_retry_insert_twice_creates_no_duplicate(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    sheets.fail = True
    db = get_db_adapter(cfg)
    db.insert("articles", {"ID": "a1", "정책명": "글"})
    sheets.fail = False
    qid = _load_queue()[0]["id"]
    assert retry_pending_sync(qid, cfg)["result"] == "success"
    # 같은 실패가 다시 큐에 들어온 상황(수동 재적재)을 재현해도 Sheets 행은 1개다.
    dual_adapter_module.enqueue_sync("insert", "articles", {"ID": "a1"}, "a1", "again",
                                     direction="sqlite_to_sheets", source_adapter="SQLitePrimaryAdapter")
    qid2 = _load_queue()[0]["id"]
    assert retry_pending_sync(qid2, cfg)["result"] == "success"
    assert list(sheets.tables["articles"].keys()) == ["a1"]


def test_12_retry_logs_append_only_dedupes_by_log_id(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "logs", ["로그ID", "실행일시", "결과"])
    sheets.fail = True
    get_db_adapter(cfg).insert("logs", {"로그ID": "L1", "실행일시": "t", "결과": "ok"})
    sheets.fail = False
    qid = _load_queue()[0]["id"]
    sheets.seed("logs", [{"로그ID": "L1", "실행일시": "t", "결과": "ok"}])   # 실제로는 써졌던 경우
    before = len(sheets.writes())
    assert retry_pending_sync(qid, cfg)["result"] == "success"
    assert len(sheets.writes()) == before                                  # 다시 쓰지 않음
    assert len(sheets.tables["logs"]) == 1


def test_13_retry_without_sqlite_row_fails_without_sheets_write(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    dual_adapter_module.enqueue_sync("update", "articles", {"정책명": "stale"}, "ghost", "e",
                                     direction="sqlite_to_sheets", source_adapter="SQLitePrimaryAdapter")
    qid = _load_queue()[0]["id"]
    res = retry_pending_sync(qid, cfg)
    assert res["result"] == "failed" and "행 없음" in res["detail"]
    assert sheets.writes() == []
    assert _load_queue()[0]["retry_count"] == 1


def test_14_legacy_dual_adapter_queue_items_are_blocked(tmp_path, sheets):
    """STEP-47(P1): 기존 DualAdapter(sheets_to_sqlite) 항목은 SQLite에 쓰지 않고 차단된다
    (STEP-42에서는 기존 경로 유지를 확인했으나, STEP-45/46에서 덮어쓰기 위험이 확인돼 반전)."""
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    dual_adapter_module.enqueue_sync("insert", "articles", {"ID": "a9", "정책명": "x"}, "a9", "e",
                                     direction="sheets_to_sqlite", source_adapter="DualAdapter")
    before = _load_queue()
    assert retry_pending_sync(before[0]["id"], cfg)["result"] == "unsupported"
    assert SQLiteAdapter(cfg).get_where_strict("articles", {"ID": "a9"}) == []
    assert sheets.writes() == []
    assert _load_queue() == before


@pytest.mark.parametrize("direction,source,op,targets", [
    ("sqlite_to_sheets", "DualAdapter", "update", None),            # 방향 표식과 무관하게 DualAdapter는 SQLite에 씀
    ("sheets_to_sqlite", "SQLitePrimaryAdapter", "update", None),  # 출처와 무관하게 Sheets→SQLite 방향은 차단
    (None, None, "delete", {"sqlite": True, "sheets": False}),
])
def test_14b_any_sqlite_mutating_retry_is_blocked(tmp_path, sheets, direction, source, op, targets):
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    _insert_raw(cfg, "articles", {"ID": "a1", "정책명": "최신"})
    dual_adapter_module.enqueue_sync(op, "articles", {"정책명": "옛값"}, "a1", "e",
                                     direction=direction, source_adapter=source, delete_targets=targets)
    before = _load_queue()
    assert retry_pending_sync(before[0]["id"], cfg)["result"] == "unsupported"
    rows = SQLiteAdapter(cfg).get_where_strict("articles", {"ID": "a1"})
    assert [r["정책명"] for r in rows] == ["최신"]
    assert sheets.calls == []
    assert _load_queue() == before


def test_14c_unknown_source_backup_item_never_touches_sqlite(tmp_path, sheets):
    """예상하지 못한 source_adapter(SQLite→Sheets 표식)는 기존대로 재시도 실패로 처리되며
    SQLite·Sheets를 건드리지 않는다."""
    cfg = _cfg(tmp_path)
    _create(cfg, "articles", _ART_COLS)
    _insert_raw(cfg, "articles", {"ID": "a1", "정책명": "최신"})
    dual_adapter_module.enqueue_sync("update", "articles", {"정책명": "옛값"}, "a1", "e",
                                     direction="sqlite_to_sheets", source_adapter="UnknownAdapter")
    res = retry_pending_sync(_load_queue()[0]["id"], cfg)
    assert res["result"] == "failed" and "unknown source_adapter" in res["detail"]
    assert SQLiteAdapter(cfg).get_where_strict("articles", {"ID": "a1"})[0]["정책명"] == "최신"
    assert sheets.calls == []
    assert _load_queue()[0]["retry_count"] == 1 and _load_queue()[0]["status"] == "pending"


def test_14d_empty_queue_retry_is_not_found(tmp_path, sheets):
    assert _load_queue() == []
    assert retry_pending_sync("missing", _cfg(tmp_path))["result"] == "not_found"
    assert _load_queue() == []


# ── 4. dashboard_cache ─────────────────────────────────────────────

def test_15_cache_ttl_refresh_reads_sqlite_not_sheets(tmp_path, sheets):
    cfg = _cfg(tmp_path)
    _create(cfg, "calculators", _CALC_COLS)
    _insert_raw(cfg, "calculators", {"id": "c1", "slug": "bmi", "name": "SQLite v1"})
    sheets.seed("calculators", [{"id": "c1", "slug": "bmi", "name": "Sheets 옛값"}])
    sheets.read_boom = True
    assert [r["name"] for r in dashboard_cache.read(cfg, "calculators", ttl=120)] == ["SQLite v1"]
    SQLiteAdapter(cfg).update("calculators", "c1", {"name": "SQLite v2"})
    # TTL 이내 = 미러, TTL 만료(ttl=0) = SQLite 재조회
    assert dashboard_cache.read(cfg, "calculators", ttl=120)[0]["name"] == "SQLite v1"
    assert dashboard_cache.read(cfg, "calculators", ttl=0)[0]["name"] == "SQLite v2"
    assert dashboard_cache.refresh(cfg, ["calculators"]) == {"calculators": 1}
    assert sheets.calls == []


def test_16_cache_sqlite_failure_does_not_serve_old_sheets_mirror(tmp_path, sheets):
    cfg = _cfg(tmp_path, db="data/missing.db")   # DB 파일 없음 = SQLite 접근 실패
    with dashboard_cache._conn(cfg) as c:      # 이전(Sheets 원본) 미러 행이 남아 있는 상태 재현
        c.execute("INSERT OR REPLACE INTO _cache VALUES (?,?,?)",
                  ("calculators", json.dumps([{"id": "c1", "name": "Sheets 옛값"}]), 0.0))
        c.commit()
    assert dashboard_cache.read(cfg, "calculators", ttl=0) == []
    with dashboard_cache._conn(cfg) as c:      # 옛 미러는 지우지 않는다
        assert c.execute("SELECT COUNT(*) FROM _cache WHERE table_name='calculators'").fetchone()[0] == 1
    assert sheets.calls == []


def test_17_cache_sqlite_failure_falls_back_to_last_sqlite_mirror(tmp_path, sheets, monkeypatch):
    cfg = _cfg(tmp_path)
    _create(cfg, "calculators", _CALC_COLS)
    _insert_raw(cfg, "calculators", {"id": "c1", "name": "SQLite v1"})
    assert dashboard_cache.read(cfg, "calculators", ttl=0)[0]["name"] == "SQLite v1"

    def _boom(self, table):
        raise sqlite3.OperationalError("database disk image is malformed (simulated)")
    monkeypatch.setattr(SQLiteAdapter, "get_all_strict", _boom)
    assert dashboard_cache.read(cfg, "calculators", ttl=0)[0]["name"] == "SQLite v1"
    assert sheets.calls == []


# ── 5. Build(_rebuild_site) ────────────────────────────────────────

class _FakeAG:
    def __init__(self):
        self.seen = []

    def generate_calculator(self, calc, cfg):
        self.seen.append({k: calc.get(k) for k in ("slug", "name", "article_content", "faq",
                                                   "input_schema", "output_schema")})
        return {"index.html": "<html></html>", "style.css": "", "script.js": ""}


class _FakeSG:
    def generate_all(self, cfg):
        return {}


def _rebuild(monkeypatch, cfg, site_dir, ag):
    import scripts._rebuild_site as RS
    monkeypatch.setattr("modules.config_loader.load_config", lambda *a, **k: cfg)
    monkeypatch.setattr("modules.registry_loader.load_registry_v3", lambda *a, **k: {})
    return RS.main(cfg=cfg, repo=None, site_dir=site_dir, ag=ag, sg=_FakeSG())


def test_18_build_repository_path_reads_sqlite_fields(tmp_path, sheets, monkeypatch):
    cfg = _cfg(tmp_path)
    _create(cfg, "calculators", _CALC_COLS)
    row = {"id": "c1", "slug": "bmi-test", "name": "SQLite 이름", "status": "active",
           "article_content": "<p>SQLite 본문</p>", "faq": '[{"question": "q", "answer": "a"}]',
           "input_schema": '{"h": "number"}', "output_schema": '{"bmi": "number"}',
           "published_url": "https://example.test/bmi-test/"}
    _insert_raw(cfg, "calculators", row)
    sheets.seed("calculators", [{**row, "name": "Sheets 이름", "article_content": "<p>옛 본문</p>"}])
    sheets.read_boom = True
    ag = _FakeAG()
    result = _rebuild(monkeypatch, cfg, tmp_path / "_site", ag)
    assert result["errors"] == []
    assert ag.seen == [{k: row[k] for k in ("slug", "name", "article_content", "faq",
                                            "input_schema", "output_schema")}]
    assert sheets.calls == []


def test_19_build_stops_on_sqlite_failure_instead_of_empty_site(tmp_path, sheets, monkeypatch):
    cfg = _cfg(tmp_path, db="data/missing.db")
    sheets.seed("calculators", [{"id": "c1", "slug": "bmi-test", "name": "Sheets"}])
    ag = _FakeAG()
    site_dir = tmp_path / "_site"
    result = _rebuild(monkeypatch, cfg, site_dir, ag)
    assert result.get("storage_error") is True
    assert ag.seen == [] and not site_dir.exists()
    assert sheets.calls == []


# ── 6. 동기화 비교 ─────────────────────────────────────────────────

class _Repo:
    def __init__(self, rows):
        self._rows = rows

    def get_all(self):
        return [dict(r) for r in self._rows]


_BASE = {"id": "c1", "slug": "bmi-calculator", "name": "n", "status": "active", "category": "health",
         "review_score": "", "review_status": "", "review_attempts": "", "reviewed_at": ""}


def test_20_three_way_detects_article_and_faq_mismatch_without_writing(tmp_path):
    sqlite_rows = [{**_BASE, "article_content": "<p>새 본문</p>", "faq": '[{"question": "Q1"}]'}]
    sheets_rows = [{**_BASE, "article_content": "<p>옛 본문</p>", "faq": '[{"question": "Q0"}]'}]
    res = three_way.compare_calculators_sqlite_vs_sheets({}, _Repo(sqlite_rows), _Repo(sheets_rows))
    entry = res["results"][0]
    assert entry["severity"] == "FAIL"
    assert set(entry["reasons"]) == {"article_content_changed", "faq_changed"}
    for c in entry["changed_fields"]:
        assert c["sqlite_value"].startswith("len=") and "새 본문" not in c["sqlite_value"]
    # 비교만 하고 어느 쪽도 바꾸지 않는다(충돌 시 자동 덮어쓰기 없음)
    assert sqlite_rows[0]["article_content"] == "<p>새 본문</p>"
    assert sheets_rows[0]["article_content"] == "<p>옛 본문</p>"


def test_21_three_way_ignores_faq_json_formatting_only_difference():
    faq = [{"question": "Q", "answer": "A"}]
    sqlite_rows = [{**_BASE, "article_content": "<p>x</p>\r\n", "faq": json.dumps(faq, ensure_ascii=False)}]
    sheets_rows = [{**_BASE, "article_content": "<p>x</p>", "faq": json.dumps(faq, ensure_ascii=False, indent=2)}]
    res = three_way.compare_calculators_sqlite_vs_sheets({}, _Repo(sqlite_rows), _Repo(sheets_rows))
    assert res["results"][0]["severity"] == "INFO"
    assert res["results"][0]["reasons"] == ["no_change"]


def _page(article_html: str, faq_html: str = "") -> str:
    sm = {"name": "n", "slug": "bmi-calculator", "inputs": [{"name": "h", "type": "number"}],
          "outputs": [{"key": "bmi"}]}
    return (f"<html><script>window.SM_CONFIG = {json.dumps(sm, ensure_ascii=False)};</script>"
            f'<section class="sm-article">{article_html}</section>{faq_html}</html>')


def _site_calc(article, faq):
    return {**_BASE, "article_content": article, "faq": json.dumps(faq, ensure_ascii=False),
            "input_schema": '{"h": "number"}', "output_schema": '{"bmi": "number"}'}


def _site_compare(tmp_path, calc, page):
    site = tmp_path / "_site"
    (site / "bmi-calculator").mkdir(parents=True)
    (site / "bmi-calculator" / "index.html").write_text(page, encoding="utf-8")
    return site_sync.compare_calculators_sqlite_vs_site({}, _Repo([calc]), site)["results"][0]


def test_22_site_sync_detects_article_and_faq_drift(tmp_path):
    calc = _site_calc("<h2>판정 기준</h2><p>18.5 이상 23 미만 정상, 23 이상 25 미만 비만 전단계</p>",
                      [{"question": "BMI의 판정 기준은?", "answer": "BMI 26은 1단계 비만입니다."}])
    page = _page("<h2>판정 기준</h2><p>18.5 ~ 24.9: 정상체중, 25 ~ 29.9: 과체중</p>",
                 "<dl><dt>BMI의 판정 기준은?</dt><dd>BMI가 26이라면 과체중입니다.</dd></dl>")
    entry = _site_compare(tmp_path, calc, page)
    assert entry["severity"] == "FAIL"
    assert set(entry["reasons"]) == {"article_content_mismatch", "faq_mismatch"}


def test_23_site_sync_matching_content_with_markup_changes_is_info(tmp_path):
    calc = _site_calc("<p>체질량 지수는 <strong>참고용 지표</strong>이므로\n진단에 그대로 쓰지 않습니다.</p>"
                      "<p>{amount} 원이 지급됩니다.</p>",
                      [{"question": "Q & A?", "answer": "답변입니다."}])
    page = _page("<p>체질량 지수는 <b>참고용 지표</b>이므로 진단에 그대로 쓰지 않습니다.</p>"
                 "<p><span data-ph='amount'>1,000</span> 원이 지급됩니다.</p>",
                 "<dl><dt>Q &amp; A?</dt><dd>답변입니다.</dd></dl>")
    entry = _site_compare(tmp_path, calc, page)
    assert entry["severity"] == "INFO", entry
    assert entry["reasons"] == ["no_change"]


def test_24_site_sync_unparseable_faq_is_reported(tmp_path):
    calc = {**_site_calc("", []), "faq": "{not json"}
    entry = _site_compare(tmp_path, calc, _page(""))
    assert entry["severity"] == "FAIL" and entry["reasons"] == ["faq_unparseable"]


# ── 7. 실제 파일 불변 ──────────────────────────────────────────────

def test_zz_real_queue_and_cache_files_untouched():
    assert {str(p): _sha(p) for p in _REAL_FILES} == _REAL_HASHES_BEFORE
