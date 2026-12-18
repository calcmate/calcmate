"""
adapters/db/calculator_result_writer.py — calculators 전용 결과 반환 SQLite writer

Phase A-1 opt-in 구현. SQLiteAdapter.insert/update와 같은 직렬화(`str(v or "")`)와
같은 SQL을 사용하지만, 결과를 WriteResult로 돌려준다. 기존 어댑터는 수정하지 않으며
Sheets·Pending Sync·sync_status는 다루지 않는다.

연결 소유권
- 자체 생성 연결: writer가 commit/rollback/close를 모두 수행한다.
- 주입 연결(conn=...): writer는 commit/rollback/close를 호출하지 않고 DDL도 실행하지 않는다.

persistence 의미
- `persistence`는 writer가 수행하려 한 **행 데이터 DML(INSERT/UPDATE)** 의 영속 상태만 나타낸다.
- 스키마 DDL(CREATE/ALTER) 결과는 persistence에 포함하지 않고 경고로만 표현한다:
  `columns_added:<이름들>`(존재 확인됨), `columns_add_unconfirmed:<이름들>`(DDL을 실행했으나 존재 미확인),
  `ddl_columns_unattempted:<이름들>`(DDL을 시작하지 못함),
  `ddl_requires_idle_connection`, `ddl_in_transaction`.
- `in_transaction_unavailable`은 발생 위치에 따라 의미가 다르다: 자체 연결의 DDL 직전/직후 조회 실패는
  `retry_safe=False`, 주입 연결(성공 후/오류 (c))은 `retry_safe=None`이다.
- "DML 실행"은 행 DML 문의 `conn.execute` 호출 시점부터다. 사전 `SELECT COUNT(*)`와 DDL은 포함하지 않는다.

컬럼명 표기(Z1)
- `columns_added:a,b`는 컬럼 `a`와 `b`를 뜻한다. 쉼표가 들어간 단일 컬럼명은 이 표기에서 구별되지 않는다.
  현재 내부 코드가 만드는 컬럼명에 쉼표가 없다는 점은 INFERENCE이며, `_check_columns`는 쉼표를 거부하지 않는다.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .write_result import CommitUnknownError, RowNotFoundError, WriteResult

_TABLE = "calculators"
_ID_COL = "id"


def _serialize(data: dict) -> list:
    # SQLiteAdapter와 동일한 직렬화 (0/None/빈 값 -> "")
    return [str(v or "") for v in data.values()]


def _check_columns(data: dict) -> None:
    for k in data:
        if not isinstance(k, str) or not k or '"' in k or "\x00" in k:
            raise ValueError(f"invalid column name: {k!r}")


def _err_text(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def _update_token(payload: dict) -> str:
    # 이번 쓰기에 넣은 updated_at 문자열. 영속화 증거가 아니라 호출자가 별도 연결로
    # 행을 읽어 대조하기 위한 값이다 (불일치·조회 실패는 미커밋의 증거가 아니다).
    return "update:updated_at=" + str(payload.get("updated_at") or "")


def _insert_token(count_before: int) -> str:
    # N+1 확인은 동시 INSERT·DELETE가 없을 때만 긍정 근거로 쓸 수 있다.
    return f"insert:id_count_before={count_before}"


_MSG_PRE_OPEN = "ddl_requires_idle_connection: 열린 트랜잭션이 있어 DDL·DML을 실행하지 않음"
_MSG_PRE_UNAVAILABLE = "ddl_requires_idle_connection: in_transaction 조회 실패로 DDL·DML을 실행하지 않음"
_MSG_POST_OPEN = "ddl_in_transaction: DDL 직후 트랜잭션이 열려 있어 남은 DDL·DML을 중단함"
_MSG_POST_UNAVAILABLE = "in_transaction_unavailable: DDL 직후 상태 조회 실패로 남은 DDL·DML을 중단함"


def _retry_safe(owned: bool, committed, persistence: str, rollback_status: str,
                ddl_in_transaction: bool = False, ddl_state_unavailable: bool = False):
    """True/False/None. 경고 문자열이 아니라 연결 소유권과 발생 단계 플래그로 판단한다."""
    if not owned:
        return None
    if committed is True:
        return None                   # 정상 성공
    if committed is None:
        return False                  # commit 결과 불확실
    if ddl_in_transaction or ddl_state_unavailable:
        return False
    if persistence in ("not_persisted", "no_change") and rollback_status in ("succeeded", "not_needed"):
        return True
    return False


class _DdlAbort(Exception):
    """DDL 단계에서 DML 실행 전에 작업을 중단해야 할 때 (사전 가드 위반 또는 ALTER 직후 이상)."""

    def __init__(self, kind: str, message: str, cause: BaseException | None = None):
        super().__init__(message)
        self.kind = kind            # pre_guard | ddl_in_transaction | ddl_state_unavailable
        self.message = message      # 사용자에게 노출되는 예외 메시지 (내부 클래스명 미포함)
        self.cause = cause          # in_transaction 조회 중 실제로 발생한 예외 (있을 때만)


class _Ctx:
    """한 번의 쓰기 호출 동안의 상태."""

    def __init__(self):
        self.warnings: list = []
        self.dml_started = False
        self.to_verify: list = []       # CREATE/ALTER 실행을 시작한 컬럼 (새 연결로 검증)
        self.unattempted: list = []     # DDL을 시작하지 못한 컬럼 (검증 대상 아님, ddl_columns_unattempted)
        self.ddl_in_transaction = False        # DDL 직후 in_transaction=True 관측
        self.ddl_state_unavailable = False     # DDL 직전/직후 in_transaction 조회 실패


class ResultSQLiteWriter:
    def __init__(self, cfg: dict | None = None, *, db_path=None,
                 timeout: float = 5.0, connect_factory=None):
        if db_path is not None:
            self._path = Path(db_path)
        elif cfg is not None:
            self._path = Path(cfg.get("_root", ".")) / cfg.get("SQLITE_PATH", "data/blog_auto.db")
        else:
            raise ValueError("cfg 또는 db_path가 필요합니다")
        self._timeout = timeout
        self._connect_factory = connect_factory

    # ------------------------------------------------------------------ 공개 API
    def insert(self, row: dict, *, conn=None, raise_on_error: bool = True) -> WriteResult:
        payload = dict(row or {})
        _check_columns(payload)
        if not payload:
            raise ValueError("row가 비어 있습니다")
        row_id = str(payload.get(_ID_COL, ""))
        cols = ", ".join(f'"{k}"' for k in payload)
        marks = ", ".join("?" for _ in payload)
        sql = f'INSERT INTO "{_TABLE}" ({cols}) VALUES ({marks})'
        return self._write("insert", row_id, payload, sql, _serialize(payload),
                           conn, False, raise_on_error)

    def update(self, row_id, data: dict, *, conn=None, strict: bool = False,
               raise_on_error: bool = True) -> WriteResult:
        row_id = "" if row_id is None else str(row_id)      # 빈 id는 거부하지 않고 0행으로 처리
        payload = dict(data or {})      # 호출자 dict는 변경하지 않는다
        _check_columns(payload)
        if "updated_at" not in payload:
            payload["updated_at"] = datetime.now().isoformat()
        set_clause = ", ".join(f'"{k}" = ?' for k in payload)
        sql = f'UPDATE "{_TABLE}" SET {set_clause} WHERE "{_ID_COL}" = ?'
        params = [*_serialize(payload), row_id]
        return self._write("update", row_id, payload, sql, params,
                           conn, strict, raise_on_error)

    # ------------------------------------------------------------------ 연결
    def _open(self):
        if self._connect_factory is not None:
            return self._connect_factory(str(self._path), self._timeout)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(str(self._path), timeout=self._timeout, isolation_level="")

    @staticmethod
    def _probe_in_transaction(conn):
        """(상태, 조회 예외): 상태는 True / False / None(조회 실패)"""
        try:
            return bool(conn.in_transaction), None
        except Exception as exc:
            return None, exc

    @classmethod
    def _in_transaction(cls, conn):
        """True / False / None(조회 실패)"""
        return cls._probe_in_transaction(conn)[0]

    @staticmethod
    def _try_rollback(conn, warnings: list) -> str:
        try:
            conn.rollback()
            return "succeeded"
        except Exception as exc:
            warnings.append(f"rollback_failed:{type(exc).__name__}")
            return "failed"

    @staticmethod
    def _safe_close(conn, warnings: list) -> bool:
        try:
            conn.close()
            return True
        except Exception as exc:
            warnings.append(f"close_failed:{type(exc).__name__}")
            return False

    # ------------------------------------------------------------------ DDL (자체 연결 전용)
    def _ensure_columns(self, conn, payload: dict, ctx: _Ctx) -> None:
        existing = {r[1] for r in conn.execute(f'PRAGMA table_info("{_TABLE}")')}
        missing = [k for k in payload if k not in existing]
        if existing and not missing:
            return
        # 아직 DDL을 시작하지 않은 대상 컬럼. 아래에서 실행을 시작할 때마다 줄어든다.
        ctx.unattempted = list(payload.keys()) if not existing else list(missing)

        # DDL 직전 가드: in_transaction이 False가 아니면 DDL·DML을 실행하지 않는다.
        state, err = self._probe_in_transaction(conn)
        if state is None:
            ctx.ddl_state_unavailable = True
            ctx.warnings += ["ddl_requires_idle_connection", "in_transaction_unavailable"]
            raise _DdlAbort("pre_guard", _MSG_PRE_UNAVAILABLE, err)
        if state:
            ctx.warnings.append("ddl_requires_idle_connection")
            raise _DdlAbort("pre_guard", _MSG_PRE_OPEN)

        if not existing:
            cols = ", ".join(f'"{k}" TEXT' for k in payload)
            ctx.to_verify = list(payload.keys())     # CREATE: 전체 payload 컬럼을 새 연결로 검증
            ctx.unattempted = []                     # CREATE는 한 문장으로 전체를 처리
            conn.execute(f'CREATE TABLE IF NOT EXISTS "{_TABLE}" ({cols})')
            self._check_after_ddl(conn, ctx)
            return

        for i, col in enumerate(missing):
            ctx.to_verify.append(col)
            ctx.unattempted = missing[i + 1:]        # ALTER가 SQL 오류여도 이후 컬럼은 미시도
            conn.execute(f'ALTER TABLE "{_TABLE}" ADD COLUMN "{col}" TEXT')
            self._check_after_ddl(conn, ctx)

    def _check_after_ddl(self, conn, ctx: _Ctx) -> None:
        """CREATE/ALTER 직후 확인. False면 진행, True 또는 조회 실패면 남은 DDL과 DML을 중단한다.
        시작하지 못한 후속 컬럼은 `_ensure_columns`가 ctx.unattempted로 이미 관리하며 검증 대상이 아니다."""
        state, err = self._probe_in_transaction(conn)
        if state is False:
            return
        if state is True:
            ctx.ddl_in_transaction = True
            ctx.warnings.append("ddl_in_transaction")
            raise _DdlAbort("ddl_in_transaction", _MSG_POST_OPEN)
        ctx.ddl_state_unavailable = True
        ctx.warnings.append("in_transaction_unavailable")
        raise _DdlAbort("ddl_state_unavailable", _MSG_POST_UNAVAILABLE, err)

    def _column_warnings(self, ctx: _Ctx) -> list:
        """연결 종료 후 `_open()`으로 연 별도 연결의 PRAGMA로 컬럼 존재를 확인한다.
        검증 연결은 writer가 소유·종료한다. 실행한 컬럼 중 확인된 것만 columns_added, 확인 안 된 것은
        columns_add_unconfirmed에 기록하고, DDL을 시작하지 못한 컬럼은 ddl_columns_unattempted로 분리한다."""
        if not ctx.to_verify and not ctx.unattempted:
            return []
        extra: list = []
        confirmed: set = set()
        if ctx.to_verify:
            vconn = None
            try:
                vconn = self._open()
                present = {r[1] for r in vconn.execute(f'PRAGMA table_info("{_TABLE}")')}
                confirmed = {c for c in ctx.to_verify if c in present}
            except Exception:
                confirmed = set()
            finally:
                if vconn is not None:
                    self._safe_close(vconn, extra)
        added = [c for c in ctx.to_verify if c in confirmed]
        unconfirmed = [c for c in ctx.to_verify if c not in confirmed]
        if added:
            extra.append("columns_added:" + ",".join(added))
        if unconfirmed:
            extra.append("columns_add_unconfirmed:" + ",".join(unconfirmed))
        if ctx.unattempted:
            extra.append("ddl_columns_unattempted:" + ",".join(ctx.unattempted))
        return extra

    # ------------------------------------------------------------------ 결과 생성
    def _build(self, op, row_id, ctx: _Ctx, **kw) -> WriteResult:
        kw["warnings"] = tuple(ctx.warnings + self._column_warnings(ctx))
        return WriteResult(operation=op, table=_TABLE, row_id=row_id, **kw)

    @staticmethod
    def _deliver(exc: BaseException, result: WriteResult, raise_on_error: bool):
        if not raise_on_error:
            return result
        try:
            setattr(exc, "write_result", result)       # best-effort 접근 경로
            exc.add_note(f"WriteResult(db_status={result.db_status}, persistence={result.persistence})")
        except Exception:
            pass
        raise exc

    # ------------------------------------------------------------------ 쓰기
    def _write(self, op, row_id, payload, sql, params, conn, strict, raise_on_error):
        owned = conn is None
        ctx = _Ctx()
        token = _update_token(payload) if op == "update" else None   # insert는 사전 조회 후 설정

        # ---- 연결 획득 (자체 연결만)
        if owned:
            try:
                conn = self._open()
            except Exception as exc:
                res = self._build(op, row_id, ctx, db_status="failed", rows_affected=None,
                                  committed=False, persistence="not_persisted",
                                  retry_safe=_retry_safe(True, False, "not_persisted", "not_needed"),
                                  rollback_status="not_needed", error=_err_text(exc),
                                  needs_attention=True,
                                  recovery_hint="DB 연결 실패: 아무 것도 변경되지 않음")
                return self._deliver(exc, res, raise_on_error)

        # ---- DDL(자체 연결만) + INSERT 사전 개수 + 행 DML 실행
        abort = None
        try:
            if owned:
                self._ensure_columns(conn, payload, ctx)
                if op == "insert":
                    count = conn.execute(
                        f'SELECT COUNT(*) FROM "{_TABLE}" WHERE "{_ID_COL}" = ?', [row_id]
                    ).fetchone()[0]
                    token = _insert_token(int(count))
            ctx.dml_started = True
            rowcount = conn.execute(sql, params).rowcount
        except _DdlAbort as ab:
            abort = ab
        except Exception as exc:
            return self._on_execute_error(op, row_id, conn, owned, ctx, exc, raise_on_error)
        if abort is not None:
            # except 블록 밖에서 처리해 내부 _DdlAbort가 암묵적 __context__로 연결되지 않게 한다
            return self._on_ddl_abort(op, row_id, conn, ctx, abort, raise_on_error)

        if rowcount is None or rowcount < 0:
            ctx.warnings.append("rowcount_unavailable")
            rows = None
        else:
            rows = rowcount
            if rows > 1:
                ctx.warnings.append("multiple_rows_updated")
        rowcount_attention = ("rowcount_unavailable" in ctx.warnings
                              or "multiple_rows_updated" in ctx.warnings)

        # ---- 0행
        if rows == 0:
            if owned:
                rb = self._try_rollback(conn, ctx.warnings)
                self._safe_close(conn, ctx.warnings)
            else:
                rb = "caller_owned"
                ctx.warnings.insert(0, "caller_owns_commit")
            res = self._build(op, row_id, ctx, db_status="no_row", rows_affected=0,
                              committed=False, persistence="no_change",
                              retry_safe=_retry_safe(owned, False, "no_change", rb),
                              rollback_status=rb, needs_attention=True,
                              recovery_hint="대상 행이 없음: 변경 없음. 컬럼은 추가됐을 수 있음(경고 참조)")
            if strict and raise_on_error:
                raise RowNotFoundError(f"{_TABLE} row not found: {row_id}", res)
            return res

        # ---- 주입 연결: commit 하지 않고 반환 (DML 직후 in_transaction 관측)
        if not owned:
            ctx.warnings.insert(0, "caller_owns_commit")
            state = self._in_transaction(conn)
            attention = rowcount_attention
            if state is True:
                persistence = "caller_pending"
                hint = "commit/rollback/close는 호출자 책임"
            elif state is False:
                persistence = "persisted"          # INFERENCE: 자동 커밋 연결로 보임
                ctx.warnings.append("injected_autocommit")
                hint = "자동 커밋 연결이면 이미 영속화됨: commit/rollback/close는 호출자 책임"
            else:
                persistence = "unknown"
                attention = True
                ctx.warnings.append("in_transaction_unavailable")
                hint = "연결 상태를 읽지 못함: 호출자가 연결과 행 상태 확인"
            return self._build(op, row_id, ctx, db_status="applied", rows_affected=rows,
                               committed=False, persistence=persistence, retry_safe=None,
                               rollback_status="caller_owned",
                               needs_attention=attention, recovery_hint=hint)

        # ---- 자체 연결: commit
        try:
            conn.commit()
        except Exception as exc:
            rb = self._try_rollback(conn, ctx.warnings)
            self._safe_close(conn, ctx.warnings)
            res = self._build(op, row_id, ctx, db_status="commit_unknown", rows_affected=rows,
                              committed=None, persistence="unknown",
                              retry_safe=_retry_safe(True, None, "unknown", rb),
                              rollback_status=rb, verify_token=token, error=_err_text(exc),
                              needs_attention=True,
                              recovery_hint="commit 중 예외: 영속화 여부 불명, 자동 재시도 금지. "
                                            "호출자가 별도 연결에서 행을 읽어 verify_token으로 긍정 확인만 가능 "
                                            "(불일치·조회 실패는 미커밋을 뜻하지 않음. INSERT 토큰은 동시 쓰기·삭제가 없을 때만 유효)")
            if not raise_on_error:
                return res
            raise CommitUnknownError(_err_text(exc), res) from exc

        close_ok = self._safe_close(conn, ctx.warnings)
        return self._build(op, row_id, ctx, db_status="committed", rows_affected=rows,
                           committed=True, persistence="persisted", retry_safe=None,
                           rollback_status="not_needed", needs_attention=rowcount_attention,
                           recovery_hint=None if close_ok
                           else "commit 성공 후 close 실패: 데이터는 저장됨")

    # ------------------------------------------------------------------ 오류 처리
    def _on_ddl_abort(self, op, row_id, conn, ctx: _Ctx, ab: _DdlAbort, raise_on_error):
        """DDL 단계 중단(자체 연결). 행 DML은 실행되지 않았으므로 persistence는 not_persisted다.
        DDL 영속 불확실성은 ddl_* 경고와 columns_*·ddl_columns_unattempted 경고가 표현한다."""
        rb = self._try_rollback(conn, ctx.warnings)
        self._safe_close(conn, ctx.warnings)
        if ab.kind == "ddl_in_transaction":
            hint = ("DDL 직후 트랜잭션 상태 이상: 행 DML은 실행되지 않음. 컬럼 추가 여부는 "
                    "columns_*·ddl_columns_unattempted 경고 참조, 재시도 전에 컬럼 상태 확인")
        elif ab.kind == "ddl_state_unavailable":
            hint = ("DDL 직후 트랜잭션 상태를 읽지 못함: 행 DML은 실행되지 않음. 컬럼 추가 여부는 "
                    "columns_*·ddl_columns_unattempted 경고 참조, 재시도 전에 컬럼 상태 확인")
        else:
            hint = ("DDL 실행 전 중단: 이 호출에서 DDL·DML은 실행되지 않음. 호출자 소유 트랜잭션이나 "
                    "같은 연결의 다른 작업의 안전을 뜻하지 않음")
        # 원래 sqlite3 예외가 없으므로 DB 상태 오류(OperationalError)로 전달한다.
        # WriteResult.error는 실제 예외의 str()과 같고, 원인(__cause__)은 조회 예외가 있을 때만 보존한다.
        exc = sqlite3.OperationalError(ab.message)
        exc.__cause__ = ab.cause          # None이면 암묵적 __context__도 표시되지 않음
        res = self._build(op, row_id, ctx, db_status="failed", rows_affected=None,
                          committed=False, persistence="not_persisted",
                          retry_safe=_retry_safe(True, False, "not_persisted", rb,
                                                 ctx.ddl_in_transaction, ctx.ddl_state_unavailable),
                          rollback_status=rb, error=str(exc), needs_attention=True,
                          recovery_hint=hint)
        return self._deliver(exc, res, raise_on_error)

    def _on_execute_error(self, op, row_id, conn, owned, ctx: _Ctx, exc, raise_on_error):
        if owned:
            rb = self._try_rollback(conn, ctx.warnings)
            self._safe_close(conn, ctx.warnings)
            # DML 미실행이면 rollback 실패여도 not_persisted, DML 시도 후 rollback 실패만 unknown
            persistence = "not_persisted" if (not ctx.dml_started or rb == "succeeded") else "unknown"
            if rb == "succeeded":
                hint = "영속화 없음(롤백 확인): 원인 해결 후 재시도 가능"
            elif not ctx.dml_started:
                hint = "행 DML은 실행되지 않았으나 rollback 실패: 연결 정리 불확실, 재시도 전에 확인"
            else:
                hint = "롤백 결과 불확실: 재시도 전에 행 상태 확인"
            res = self._build(op, row_id, ctx, db_status="failed", rows_affected=None,
                              committed=False, persistence=persistence,
                              retry_safe=_retry_safe(True, False, persistence, rb,
                                                     ctx.ddl_in_transaction, ctx.ddl_state_unavailable),
                              rollback_status=rb, error=_err_text(exc), needs_attention=True,
                              recovery_hint=hint)
            return self._deliver(exc, res, raise_on_error)

        # 주입 연결: commit/rollback/close 호출 없이 관측만 한다 (REV-05). caller_owns_commit은 붙이지 않는다.
        state = self._in_transaction(conn)
        if state is True:
            persistence = "caller_pending"
            ctx.warnings.append("caller_transaction_open")
            hint = ("트랜잭션이 열려 있음: 호출자가 rollback 또는 계속 여부 결정. 실패한 문장은 "
                    "적용되지 않았을 가능성이 높으나(INFERENCE) writer는 단정하지 않음")
        elif state is False:
            persistence = "unknown"
            ctx.warnings.append("caller_must_verify_transaction")
            hint = ("열린 트랜잭션이 없음: 오류 시점의 영속화 여부를 writer가 확정하지 못함. "
                    "트랜잭션이 SQLite에 의해 취소됐거나 자동 커밋 연결일 수 있으니 호출자가 행 상태 확인")
        else:
            persistence = "unknown"
            ctx.warnings.append("in_transaction_unavailable")
            hint = "연결 상태를 읽지 못함(연결이 닫혔거나 사용 불가일 수 있음): 호출자가 연결과 행 상태 확인"
        res = self._build(op, row_id, ctx, db_status="failed", rows_affected=None,
                          committed=False, persistence=persistence, retry_safe=None,
                          rollback_status="caller_owned", error=_err_text(exc),
                          needs_attention=True, recovery_hint=hint)
        return self._deliver(exc, res, raise_on_error)
