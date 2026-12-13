# -*- coding: utf-8 -*-
"""
adapters/db/sqlite_primary_adapter.py — SQLite(Primary) + Google Sheets(Secondary/백업) Adapter

CALCMATE-DB-SQLITE-PRIMARY-NEXT-STEP-42: config `DB_ADAPTER: dual`이 이 adapter를 쓴다.
기존 DualAdapter(Sheets-primary)는 레거시 재시도 큐 항목 처리와 명시적 `dual_legacy`
설정을 위해 dual_adapter.py에 그대로 남아 있다(이 파일은 그 클래스를 바꾸지 않는다).

정책:
  READ  : SQLite만 읽는다(strict). SQLite 조회 실패(DB 파일 없음·손상·테이블 없음)는
          예외로 그대로 전파한다 — Sheets 값을 정상 데이터처럼 대신 반환하지 않는다.
          빈 결과([])는 "실제로 행이 없음"이며 Sheets로 채우지 않는다.
  WRITE : SQLite를 먼저 쓴다. SQLite 실패 = 즉시 실패(Sheets에 쓰지 않음).
          SQLite 성공 후 Sheets 백업을 시도하고, 백업 실패는 SQLite 결과를 롤백하거나
          실패로 바꾸지 않는다 — pending_sync 큐(direction=sqlite_to_sheets,
          source_adapter="SQLitePrimaryAdapter")에 기록하고 행을 sync_pending으로 표시한다.
          재시도는 dual_adapter.retry_pending_sync()가 큐의 오래된 payload가 아니라
          재시도 시점의 SQLite 최신 행을 다시 읽어 Sheets에 반영한다.
  위임  : calculators는 CalculatorSQLiteFirstAdapter, app_templates·blog_articles·topic_pool은
          SQLiteFirstAdapter의 기존 쓰기·백업 경로(50K 분할 등)를 그대로 재사용한다.
          읽기는 위임하지 않고 이 adapter의 strict SQLite 읽기로 통일한다.
  Sheets 탭이 없는 테이블(sync_runs 등)은 백업 대상이 아니다(SQLite 전용).
  Sheets → SQLite 가져오기(복구)는 이 adapter에 없다 — 별도 승인 대상.
"""
import logging

from .base import AbstractDBAdapter
from .sqlite_adapter import SQLiteAdapter, _ID_COL as _SQLITE_ID_COL
from .sheets_adapter import SheetsAdapter, _TAB as _SHEETS_TAB, _notify_sheet_failure
from .dual_adapter import enqueue_sync

LOG = logging.getLogger("sqlite_primary_adapter")

SOURCE = "SQLitePrimaryAdapter"

# 기존 SQLite-원본 전용 adapter가 쓰기·백업을 담당하는 테이블
_CALCULATOR_TABLE = "calculators"
_SQLITE_FIRST_TABLES = ("app_templates", "blog_articles", "topic_pool")

# 백업 큐 식별자. logs는 SQLite/Sheets 공통 _ID_COL에 없지만 행마다 "로그ID"가 있다.
ID_COL = {**_SQLITE_ID_COL, "logs": "로그ID"}


class SQLitePrimaryAdapter(AbstractDBAdapter):
    """Primary: SQLiteAdapter / Secondary(백업): SheetsAdapter."""

    def __init__(self, cfg: dict):
        self._cfg = cfg
        self._sqlite = SQLiteAdapter(cfg)
        self._sheets = SheetsAdapter(cfg)
        self._delegates = {}

    def _delegate(self, table: str):
        if table == _CALCULATOR_TABLE:
            key = "calculators"
        elif table in _SQLITE_FIRST_TABLES:
            key = "sqlite_first"
        else:
            return None
        if key not in self._delegates:
            from .sqlite_first_adapter import CalculatorSQLiteFirstAdapter, SQLiteFirstAdapter
            cls = CalculatorSQLiteFirstAdapter if key == "calculators" else SQLiteFirstAdapter
            adapter = cls(self._cfg)
            # 같은 SQLite/Sheets 핸들을 공유한다(테스트 대역 주입과 Sheets 캐시 일관성).
            adapter._sqlite = self._sqlite
            adapter._sheets = self._sheets
            self._delegates[key] = adapter
        return self._delegates[key]

    # ── READ: SQLite strict. Sheets 대체 없음 ───────────────────────────
    def get_all(self, table: str, **kwargs) -> list[dict]:
        return self._sqlite.get_all_strict(table)

    def get_where(self, table: str, filters: dict) -> list[dict]:
        return self._sqlite.get_where_strict(table, filters)

    def get_all_strict(self, table: str) -> list[dict]:
        return self._sqlite.get_all_strict(table)

    def get_where_strict(self, table: str, filters: dict) -> list[dict]:
        return self._sqlite.get_where_strict(table, filters)

    # ── WRITE: SQLite 먼저, 성공 후 Sheets 백업 ─────────────────────────
    def insert(self, table: str, row: dict) -> str:
        delegate = self._delegate(table)
        if delegate is not None:
            return delegate.insert(table, row)
        row_id = self._sqlite.insert(table, row)   # 실패 시 즉시 예외 전파(Sheets 쓰기 없음)
        self._backup(lambda: self._sheets.insert(table, row), "insert", table,
                     str(row.get(ID_COL.get(table, "id")) or ""), row)
        return row_id

    def update(self, table: str, row_id: str, data: dict):
        delegate = self._delegate(table)
        if delegate is not None:
            return delegate.update(table, row_id, data)
        self._sqlite.update(table, row_id, data)   # 실패 시 즉시 예외 전파(Sheets 쓰기 없음)
        self._backup(lambda: self._sheets.update(table, row_id, data), "update", table,
                     str(row_id or ""), data)

    def delete(self, table: str, row_id: str):
        delegate = self._delegate(table)
        if delegate is not None:
            return delegate.delete(table, row_id)
        self._sqlite.delete(table, row_id)         # 실패 시 즉시 예외 전파
        if table not in _SHEETS_TAB:
            return
        try:
            self._sheets.delete(table, row_id)
        except Exception as e:
            LOG.warning("[sqlite_primary] Sheets delete 백업 실패(운영은 SQLite 기준 성공): %s", e)
            if row_id:
                enqueue_sync("delete", table, {}, str(row_id), str(e),
                             direction="sqlite_to_sheets", source_adapter=SOURCE,
                             delete_targets={"sqlite": False, "sheets": True})

    def _backup(self, fn, op: str, table: str, row_id: str, payload: dict):
        if table not in _SHEETS_TAB:
            return   # Sheets 탭이 없는 SQLite 전용 테이블
        if not row_id:
            # 식별자 없는 행은 큐·sync_status로 추적할 수 없다 — 잘못된 큐 항목을 만들지 않는다.
            try:
                fn()
            except Exception as e:
                LOG.error("[sqlite_primary] id 없는 %s 행 Sheets 백업 실패(큐 등록 불가, SQLite는 성공): %s",
                          table, e)
                _notify_sheet_failure(self._cfg, f"{table} Sheets 백업 실패({op}): id 없음 — {e}")
            return
        try:
            fn()
        except Exception as e:
            LOG.error("[sqlite_primary] Sheets 백업 실패(운영 데이터는 SQLite 기준 SUCCESS 유지): %s", e)
            enqueue_sync(op, table, payload, row_id, str(e),
                         direction="sqlite_to_sheets", source_adapter=SOURCE)
            _notify_sheet_failure(self._cfg, f"{table} Sheets 백업 실패({op}, id={row_id}): {e}")
            self._set_sync_status(table, row_id, "sync_pending")
            return
        self._set_sync_status(table, row_id, "synced")

    def _set_sync_status(self, table: str, row_id: str, status: str):
        # 상태 표시 실패는 SQLite에 이미 커밋된 운영 결과를 실패로 바꾸지 않는다.
        # update_sync_status()는 sync_status 컬럼·대상 행이 없으면 아무것도 바꾸지 않는다.
        try:
            self._sqlite.update_sync_status(table, row_id, status)
        except Exception as e:
            LOG.warning("[sqlite_primary] sync_status=%s 기록 실패(%s id=%s): %s", status, table, row_id, e)

    def read_test(self) -> bool:
        return self._sqlite.read_test()

    def invalidate_cache(self, table: str = None):
        if hasattr(self._sheets, "invalidate_cache"):
            self._sheets.invalidate_cache(table)
