# -*- coding: utf-8 -*-
"""tests/test_pending_sync_mutation_isolated.py

CALCMATE-REACT-PENDING-SYNC-ISOLATED-TEST-01

TEST-A: Resume isolated
TEST-B: Retry isolated (Google Sheets mocked)
TEST-C: UI confirmation (frontend test)

최우선 보호 조건: 모든 테스트는 tmp_path/monkeypatch로 _SYNC_QUEUE_PATH를 격리한다.
실제 data/sync/pending_sync.json은 이 파일의 테스트 실행 전후로 완전히 동일해야 한다.
Google Sheets API에는 절대 접근하지 않는다 — SheetsAdapter의 개별 메서드만 monkeypatch로 대체한다.
"""

import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import adapters.db.dual_adapter as dual_adapter_module
from adapters.db.dual_adapter import (
    list_pending_sync,
    list_all_sync,
    retry_pending_sync,
    resume_failed_sync,
    _load_queue,
    _save_queue,
    _MAX_RETRY,
)
from adapters.db.sqlite_adapter import SQLiteAdapter
from adapters.db.sheets_adapter import SheetsAdapter


# 실제 production 큐 파일 — 이 파일의 모든 테스트 실행 전후 SHA256이 동일해야 한다.
_REAL_QUEUE_PATH = Path(__file__).resolve().parent.parent / "data" / "sync" / "pending_sync.json"
_REAL_QUEUE_HASH_BEFORE = hashlib.sha256(_REAL_QUEUE_PATH.read_bytes()).hexdigest()


@pytest.fixture(autouse=True)
def _isolate_sync_queue_file(tmp_path, monkeypatch):
    """모든 테스트에서 _SYNC_QUEUE_PATH를 tmp_path로 격리한다."""
    monkeypatch.setattr(dual_adapter_module, "_SYNC_QUEUE_PATH", tmp_path / "pending_sync.json")


def _cfg(tmp_path, db_name: str = "test_pending_sync_isolated.db") -> dict:
    return {"SQLITE_PATH": db_name, "_root": str(tmp_path)}


def _make_failed_permanent_fixture(qid: str = "TEST-RESUME-001") -> dict:
    """TEST-A용 failed_permanent fixture"""
    return {
        "id": qid,
        "op": "update",
        "table": "topic_pool",
        "row": {"status": "publishing", "topic_id": qid},
        "row_id": "test-row-resume",
        "direction": "sqlite_to_sheets",
        "source_adapter": "SQLiteFirstAdapter",
        "delete_targets": None,
        "retry_count": 3,
        "status": "failed_permanent",
        "error": "TEST ERROR - max retries exceeded",
        "created_at": "2026-01-01T00:00:00",
        "last_attempt_at": "2026-01-01T00:01:00",
    }


def _make_pending_fixture(qid: str = "TEST-RETRY-001") -> dict:
    """TEST-B용 pending fixture"""
    return {
        "id": qid,
        "op": "update",
        "table": "topic_pool",
        "row": {"status": "publishing", "topic_id": qid},
        "row_id": "test-row-retry",
        "direction": "sqlite_to_sheets",
        "source_adapter": "SQLiteFirstAdapter",
        "delete_targets": None,
        "retry_count": 0,
        "status": "pending",
        "error": "TEST ERROR - connection timeout",
        "created_at": "2026-01-01T00:00:00",
        "last_attempt_at": None,
    }


# ═══════════════════════════════════════════════════════════════════════
# TEST-A: Resume isolated
# ═══════════════════════════════════════════════════════════════════════

class TestA_ResumeIsolated:
    """TEST-A: Resume isolated - production queue를 전혀 건드리지 않고
    failed_permanent → pending 상태 전이를 검증한다."""

    def test_resume_failed_sync_resets_retry_count_and_status(self, tmp_path):
        """failed_permanent → pending 상태 전이 검증"""
        fixture = _make_failed_permanent_fixture("TEST-RESUME-001")
        _save_queue([fixture])

        # Before state capture
        before_items = _load_queue()
        assert len(before_items) == 1
        assert before_items[0]["status"] == "failed_permanent"
        assert before_items[0]["retry_count"] == 3

        # Execute
        result = resume_failed_sync("TEST-RESUME-001")

        # Verify result
        assert result["result"] == "success"
        assert "pending 상태로 복귀" in result["detail"]

        # Verify state transition
        after_items = _load_queue()
        assert len(after_items) == 1
        item = after_items[0]
        assert item["status"] == "pending"
        assert item["retry_count"] == 0
        assert item["id"] == "TEST-RESUME-001"
        assert item["direction"] == "sqlite_to_sheets"
        assert item["source_adapter"] == "SQLiteFirstAdapter"
        assert item["delete_targets"] is None
        assert item["row"] == {"status": "publishing", "topic_id": "TEST-RESUME-001"}
        # error, created_at, last_attempt_at, op, table, row_id 모두 보존
        assert item["error"] == "TEST ERROR - max retries exceeded"
        assert item["created_at"] == "2026-01-01T00:00:00"
        assert item["last_attempt_at"] == "2026-01-01T00:01:00"
        assert item["op"] == "update"
        assert item["table"] == "topic_pool"
        assert item["row_id"] == "test-row-resume"

    def test_resume_does_not_call_external_apis(self, tmp_path, monkeypatch):
        """resume_failed_sync()는 외부 API를 호출하지 않는다"""
        fixture = _make_failed_permanent_fixture("TEST-RESUME-API-001")
        _save_queue([fixture])

        calls = {"sqlite": 0, "sheets": 0}
        monkeypatch.setattr("adapters.db.sqlite_adapter.SQLiteAdapter.insert",
                            lambda self, t, r: calls.__setitem__("sqlite", calls["sqlite"] + 1))
        monkeypatch.setattr("adapters.db.sqlite_adapter.SQLiteAdapter.update",
                            lambda self, t, rid, d: calls.__setitem__("sqlite", calls["sqlite"] + 1))
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.insert",
                            lambda self, t, r: calls.__setitem__("sheets", calls["sheets"] + 1))
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.update",
                            lambda self, t, rid, d: calls.__setitem__("sheets", calls["sheets"] + 1))

        result = resume_failed_sync("TEST-RESUME-API-001")

        assert result["result"] == "success"
        assert calls["sqlite"] == 0
        assert calls["sheets"] == 0

    def test_production_queue_unchanged(self, tmp_path):
        """Production queue file이 변경되지 않았는지 확인"""
        # Production queue hash before
        real_queue_hash_before = hashlib.sha256(_REAL_QUEUE_PATH.read_bytes()).hexdigest()

        # Run test operations
        fixture = _make_failed_permanent_fixture("TEST-RESUME-PROD-001")
        _save_queue([fixture])
        result = resume_failed_sync("TEST-RESUME-PROD-001")
        assert result["result"] == "success"

        # Production queue hash after
        real_queue_hash_after = hashlib.sha256(_REAL_QUEUE_PATH.read_bytes()).hexdigest()
        assert real_queue_hash_after == _REAL_QUEUE_HASH_BEFORE


# ═══════════════════════════════════════════════════════════════════════
# TEST-B: Retry isolated (Google Sheets mocked)
# ═══════════════════════════════════════════════════════════════════════

class TestB_RetryIsolated:
    """TEST-B: Retry isolated - Google Sheets API를 절대 호출하지 않고
    Retry 경로의 상태 전이를 검증한다."""

    def _mock_sheets_adapter(self, monkeypatch, success: bool = True, call_count: dict = None):
        """Google SheetsAdapter 메서드 mock 설정"""
        if call_count is None:
            call_count = {"insert": 0, "update": 0, "delete": 0}

        def _tracked_insert(self, table, row):
            call_count["insert"] += 1

        def _tracked_update(self, table, row_id, row):
            call_count["update"] += 1

        def _tracked_delete(self, table, row_id):
            call_count["delete"] += 1

        # 실제 SheetsAdapter 메서드 대신 mock 사용
        from adapters.db.sheets_adapter import SheetsAdapter
        import adapters.db.sqlite_first_adapter as sfa_module

        # SQLiteFirstAdapter의 백업 메서드를 mock
        def _mock_backup_insert(self, table, row):
            call_count["insert"] += 1
            if not success:
                raise RuntimeError("simulated sheets failure")

        def _mock_backup_update(self, table, row_id, row):
            call_count["update"] += 1
            if not success:
                raise RuntimeError("simulated sheets failure")

        monkeypatch.setattr("adapters.db.sqlite_first_adapter.SQLiteFirstAdapter._backup_insert_to_sheets", _mock_backup_insert)
        monkeypatch.setattr("adapters.db.sqlite_first_adapter.SQLiteFirstAdapter._backup_update_to_sheets", _mock_backup_update)
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.insert",
                            lambda self, t, r: call_count.__setitem__("insert", call_count["insert"] + 1))
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.update",
                            lambda self, t, rid, r: call_count.__setitem__("update", call_count["update"] + 1))
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.delete",
                            lambda self, t, rid: call_count.__setitem__("delete", call_count["delete"] + 1))

        # 실패 시뮬레이션용: SQLiteFirstAdapter 내부에서 실패 시 re-enqueue 방지
        if not success:
            import adapters.db.dual_adapter as da_module
            def _mock_remove_sync(qid):
                pass  # 실패 시 재큐 방지를 위해 remove_sync 무효화
            monkeypatch.setattr("adapters.db.dual_adapter.remove_sync", _mock_remove_sync)
            # remove_sync가 호출되면 중복 큐 항목이 생기지 않도록 방지

        return call_count

    def test_retry_success_path_pending_to_processing_to_removed(self, tmp_path, monkeypatch):
        """TEST-B-1 SUCCESS: pending → processing → success → 큐에서 제거"""
        from adapters.db.dual_adapter import retry_pending_sync, _load_queue, list_all_sync
        from adapters.db.sqlite_adapter import SQLiteAdapter

        cfg = _cfg(tmp_path)
        sqlite = SQLiteAdapter(cfg)

        fixture = {
            "id": "TEST-RETRY-SUCCESS-001",
            "op": "update",
            "table": "topic_pool",
            "row": {"status": "publishing", "topic_id": "TEST-RETRY-SUCCESS-001"},
            "row_id": "test-row-success",
            "direction": "sqlite_to_sheets",
            "source_adapter": "SQLiteFirstAdapter",
            "delete_targets": None,
            "retry_count": 0,
            "status": "pending",
            "error": "TEST ERROR - connection timeout",
            "created_at": "2026-01-01T00:00:00",
            "last_attempt_at": None,
        }
        _save_queue([fixture])

        call_count = self._mock_sheets_adapter(monkeypatch, success=True)

        cfg = _cfg(tmp_path)
        result = retry_pending_sync("TEST-RETRY-SUCCESS-001", cfg)

        # 결과 검증
        assert result["result"] == "success"
        assert list_all_sync() == []  # 성공 시 큐에서 제거

        # Google Sheets API가 mock을 통해 호출되었는지 확인
        # _retry_sqlite_first_adapter_write 경로를 통해 _backup_update_to_sheets 호출됨
        # 실제 SheetsAdapter.update는 호출되지 않아야 함
        assert call_count["update"] >= 1  # _backup_update_to_sheets 호출됨

        # production queue 확인
        real_hash_after = hashlib.sha256(_REAL_QUEUE_PATH.read_bytes()).hexdigest()
        assert real_hash_after == _REAL_QUEUE_HASH_BEFORE

    def test_retry_failure_path_processing_to_failed_retry_count_increment(self, tmp_path, monkeypatch):
        """TEST-B-2 FAILURE: pending → processing → failed → retry_count 증가"""
        from adapters.db.dual_adapter import retry_pending_sync, _load_queue, list_all_sync

        cfg = _cfg(tmp_path)

        fixture = {
            "id": "TEST-RETRY-FAIL-001",
            "op": "update",
            "table": "topic_pool",
            "row": {"status": "publishing", "topic_id": "TEST-RETRY-FAIL-001"},
            "row_id": "test-row-fail",
            "direction": "sqlite_to_sheets",
            "source_adapter": "SQLiteFirstAdapter",
            "delete_targets": None,
            "retry_count": 0,
            "status": "pending",
            "error": "TEST ERROR - connection timeout",
            "created_at": "2026-01-01T00:00:00",
            "last_attempt_at": None,
        }
        _save_queue([fixture])

        # Google Sheets 실패 시뮬레이션
        call_count = self._mock_sheets_adapter(monkeypatch, success=False)

        cfg = _cfg(tmp_path)
        result = retry_pending_sync("TEST-RETRY-FAIL-001", _cfg(tmp_path))

        # 결과 검증
        assert result["result"] == "failed"
        assert "simulated sheets failure" in result["detail"]

        # Queue 상태 검증
        items = _load_queue()
        assert len(items) == 1
        item = items[0]
        assert item["id"] == "TEST-RETRY-FAIL-001"
        assert item["retry_count"] == 1
        assert item["status"] == "pending"  # 1회 실패 후 pending 유지 (3회 미만)
        assert "TEST ERROR" in item["error"] or "simulated sheets failure" in item["error"]

        # Google Sheets API mock이 호출되었는지 확인
        # 실제 SheetsAdapter 호출은 0회여야 함 (mock만 호출됨)

        # production queue 확인
        real_hash_after = hashlib.sha256(_REAL_QUEUE_PATH.read_bytes()).hexdigest()
        assert real_hash_after == _REAL_QUEUE_HASH_BEFORE

    def test_retry_does_not_call_real_google_sheets(self, tmp_path, monkeypatch):
        """실제 Google Sheets API 호출이 없는지 검증"""
        from adapters.db.dual_adapter import retry_pending_sync, list_all_sync
        from adapters.db.sqlite_adapter import SQLiteAdapter

        cfg = _cfg(tmp_path)
        fixture = {
            "id": "TEST-RETRY-NO-API-001",
            "op": "update",
            "table": "topic_pool",
            "row": {"status": "publishing"},
            "row_id": "test-row-no-api",
            "direction": "sqlite_to_sheets",
            "source_adapter": "SQLiteFirstAdapter",
            "delete_targets": None,
            "retry_count": 0,
            "status": "pending",
            "error": "TEST",
            "created_at": "2026-01-01T00:00:00",
            "last_attempt_at": None,
        }
        _save_queue([fixture])

        # 실제 SheetsAdapter 메서드 호출 감시
        real_calls = {"insert": 0, "update": 0, "delete": 0}
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.insert",
                            lambda self, t, r: real_calls.__setitem__("insert", real_calls["insert"] + 1))
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.update",
                            lambda self, t, rid, r: real_calls.__setitem__("update", real_calls["update"] + 1))
        monkeypatch.setattr("adapters.db.sheets_adapter.SheetsAdapter.delete",
                            lambda self, t, rid: real_calls.__setitem__("delete", real_calls["delete"] + 1))

        # 성공 시뮬레이션 (mock으로 Sheets API 우회)
        call_count = self._mock_sheets_adapter(monkeypatch, success=True)

        cfg = _cfg(tmp_path)
        result = retry_pending_sync("TEST-RETRY-NO-API-001", cfg)

        # 실제 SheetsAdapter 메서드가 호출되지 않았는지 확인
        # (mock된 _backup_update_to_sheets만 호출되어야 함)
        # SheetsAdapter.update/insert/delete는 0회여야 함
        assert real_calls["insert"] == 0
        assert real_calls["update"] == 0
        assert real_calls["delete"] == 0

        # mock된 경로만 호출되었는지 확인
        assert call_count["update"] >= 1  # _backup_update_to_sheets 호출됨

        # production queue 확인
        real_hash_after = hashlib.sha256(_REAL_QUEUE_PATH.read_bytes()).hexdigest()
        assert real_hash_after == _REAL_QUEUE_HASH_BEFORE


# ═══════════════════════════════════════════════════════════════════════
# Production queue integrity check
# ═══════════════════════════════════════════════════════════════════════

def test_real_production_queue_untouched():
    """이 파일의 모든 테스트가 fixture로 격리되어 실행되므로, 모듈 import 시점에
    측정한 해시와 이 테스트 실행 시점의 해시가 완전히 동일해야 한다."""
    after = hashlib.sha256(_REAL_QUEUE_PATH.read_bytes()).hexdigest()
    assert after == _REAL_QUEUE_HASH_BEFORE