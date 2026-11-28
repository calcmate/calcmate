# -*- coding: utf-8 -*-
"""
adapters/db/policy.py — DB_ADAPTER 공통 정책 + 저장소 가용성 오류 (D3 P0-2 / P0-1)

정책(2026-11-18 사용자 승인, D3 P0):
  - 운영(production)이 기본 모드다. 운영에서는 "dual"(SQLite 메인 / Sheets 백업)만 허용한다.
  - "sheets", "dual_legacy", "postgres"는 어떤 모드에서도 일반 factory로 만들 수 없다.
    (dual_legacy 재시도는 dual_adapter.retry_pending_sync()의 명시적 어댑터 경로를 쓰며
    factory를 거치지 않는다 — 결정 B.)
  - "sqlite" 단독은 명시적 in-process test mode에서만 허용한다.
  - DB_ADAPTER 누락·빈 값·비문자열·미등록 값은 fail-closed(DBAdapterPolicyError).
  - test mode는 환경변수로 켤 수 없다. CALCMATE_TEST_DB_POLICY 환경변수는 "존재하면 거부"하는
    보호용 표시로만 쓴다(G-1) — 이 모듈은 그 값을 읽지 않고 존재 여부만 본다.
  - test mode의 격리 root는 저장소 밖, 시스템 임시 디렉터리 아래의 실제 디렉터리여야 한다
    (symlink/junction은 resolve 후 판정한다).

오류 구분:
  - DBAdapterPolicyError     : 설정 오류(기동·factory 단계). 메시지에 설정 원문을 넣지 않는다.
  - StorageUnavailableError  : 실행 중 저장소 조회 실패(FOUND/EMPTY와 구분되는 STORAGE_ERROR).
                               after_write=True면 "쓰기는 이미 실행됐을 수 있고 확인만 실패"다.
"""
import os
import tempfile
import threading
from pathlib import Path

ENV_GUARD = "CALCMATE_TEST_DB_POLICY"

PRODUCTION = "production"
TEST = "test"

KNOWN_ADAPTERS = frozenset({"dual", "sqlite", "sheets", "dual_legacy", "postgres"})
PRODUCTION_ALLOWED = frozenset({"dual"})
TEST_ALLOWED = frozenset({"dual", "sqlite"})

_REPO_ROOT = Path(__file__).resolve().parents[2]


class DBAdapterPolicyError(ValueError):
    """DB_ADAPTER 설정이 정책에 맞지 않음. code: MISSING | INVALID_TYPE | UNKNOWN | NOT_ALLOWED."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class StorageUnavailableError(RuntimeError):
    """저장소(SQLite) 조회 실패. 빈 결과(EMPTY)나 NOT_FOUND로 바꾸지 않고 그대로 올린다.

    after_write=True: 같은 요청에서 쓰기가 이미 실행된 뒤 확인 조회만 실패했다 —
    사용자는 재시도하지 말고 새로고침으로 상태를 확인해야 한다."""

    _MSG_BEFORE_WRITE = "저장소를 읽을 수 없습니다. 변경된 것은 없습니다. 잠시 후 다시 시도하세요."
    _MSG_AFTER_WRITE = ("요청은 처리되었을 수 있지만 결과를 확인하지 못했습니다. "
                        "다시 시도하지 말고 목록을 새로고침해 상태를 확인하세요.")

    def __init__(self, *, table: str = "calculators", op: str = "", cause_type: str = "",
                 after_write: bool = False):
        self.table = table
        self.op = op
        self.cause_type = cause_type
        self.after_write = bool(after_write)
        super().__init__(self.user_message)

    @property
    def user_message(self) -> str:
        return self._MSG_AFTER_WRITE if self.after_write else self._MSG_BEFORE_WRITE

    def as_after_write(self) -> "StorageUnavailableError":
        return StorageUnavailableError(table=self.table, op=self.op, cause_type=self.cause_type,
                                       after_write=True)

    def diagnostics(self) -> dict:
        return {"table": self.table, "op": self.op, "cause_type": self.cause_type,
                "after_write": self.after_write}


_lock = threading.Lock()
_test_root: Path | None = None


def current_mode() -> str:
    return TEST if _test_root is not None else PRODUCTION


def isolated_test_root() -> Path | None:
    return _test_root


def _reject_env_guard() -> None:
    if ENV_GUARD in os.environ:
        raise RuntimeError(f"{ENV_GUARD} 환경변수가 설정되어 있어 test mode를 거부합니다 "
                           "(이 변수는 보호용 표시이며 test mode를 켜지 않습니다).")


def _validate_isolated_root(isolated_root) -> Path:
    if isolated_root is None:
        raise ValueError("isolated_root가 필요합니다.")
    raw = Path(isolated_root)
    if not raw.is_absolute():
        raise ValueError("isolated_root는 절대경로여야 합니다.")
    try:
        resolved = raw.resolve(strict=True)
    except (OSError, RuntimeError) as e:
        raise ValueError(f"isolated_root를 확인할 수 없습니다({type(e).__name__}).") from None
    if not resolved.is_dir():
        raise ValueError("isolated_root는 디렉터리여야 합니다.")
    repo = _REPO_ROOT.resolve()
    if resolved == repo or repo in resolved.parents or resolved in repo.parents:
        raise ValueError("isolated_root가 저장소와 겹칩니다(저장소 안·저장소 자체·상위 경로 금지).")
    tmp = Path(tempfile.gettempdir()).resolve()
    if tmp not in resolved.parents:
        raise ValueError("isolated_root는 시스템 임시 디렉터리 아래여야 합니다.")
    return resolved


def enable_test_mode(*, isolated_root) -> Path:
    """명시적 in-process test mode를 켠다(테스트 경계: conftest·검증 스크립트 전용).

    환경변수로는 켤 수 없으며, ENV_GUARD가 존재하면 항상 거부한다. 같은 root로 다시 호출하면
    그대로 유지하고(xdist·중복 conftest 대비), 다른 root로 다시 켜려 하면 거부한다."""
    global _test_root
    _reject_env_guard()
    resolved = _validate_isolated_root(isolated_root)
    with _lock:
        if _test_root is not None and _test_root != resolved:
            raise RuntimeError("test mode가 이미 다른 격리 root로 활성화되어 있습니다.")
        _test_root = resolved
    return resolved


def disable_test_mode() -> None:
    global _test_root
    with _lock:
        _test_root = None


def validate_db_adapter(cfg, *, mode: str | None = None) -> str:
    """cfg["DB_ADAPTER"]를 정규화(strip+lower)해 정책 검사 후 반환한다.

    mode를 생략하면 현재 프로세스 모드를 쓴다. mode 인자는 전역 상태를 바꾸지 않는
    정책 단위 테스트용이다."""
    mode = mode or current_mode()
    if mode not in (PRODUCTION, TEST):
        raise ValueError(f"알 수 없는 정책 모드: {mode!r}")
    raw = cfg.get("DB_ADAPTER") if isinstance(cfg, dict) else None
    if raw is None:
        raise DBAdapterPolicyError("MISSING", "DB_ADAPTER 설정이 없습니다(fail-closed). 허용: dual")
    if not isinstance(raw, str):
        raise DBAdapterPolicyError("INVALID_TYPE", "DB_ADAPTER 설정이 문자열이 아닙니다(fail-closed).")
    name = raw.strip().lower()
    if not name:
        raise DBAdapterPolicyError("MISSING", "DB_ADAPTER 설정이 비어 있습니다(fail-closed). 허용: dual")
    if name not in KNOWN_ADAPTERS:
        raise DBAdapterPolicyError("UNKNOWN", "DB_ADAPTER 설정이 등록되지 않은 값입니다(fail-closed).")
    allowed = PRODUCTION_ALLOWED if mode == PRODUCTION else TEST_ALLOWED
    if name not in allowed:
        raise DBAdapterPolicyError(
            "NOT_ALLOWED",
            f"DB_ADAPTER 설정이 {mode} 모드에서 허용되지 않습니다. 허용: {', '.join(sorted(allowed))}")
    return name
