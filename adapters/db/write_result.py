"""
adapters/db/write_result.py — opt-in 저장 결과 계약 (Phase A-1, calculators 전용)

기존 어댑터의 update()/insert()는 반환값 없이 성공을 가정한다. 이 모듈은
ResultSQLiteWriter가 돌려주는 결과 객체와 예외를 정의한다. 기존 저장 경로는
이 모듈을 사용하지 않는다.

필드 의미
- db_status : committed | no_row | applied | failed | commit_unknown
- committed : True  = writer가 commit()을 호출했고 정상 반환
              False = writer가 commit()을 호출하지 않았음 (영속화 보증이 아님)
              None  = commit() 호출 중 예외 발생
- persistence: persisted | not_persisted | no_change | unknown | caller_pending
- retry_safe : True/False, 판단 불가이면 None
- rollback_status: not_needed | succeeded | failed | caller_owned
- verify_token: 호출자가 재조회 값과 대조하는 참고용 해시. 영속화를 증명하지 않는다.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass(frozen=True)
class WriteResult:
    operation: str
    table: str
    row_id: str
    db_status: str
    rows_affected: Optional[int]
    committed: Optional[bool]
    persistence: str
    retry_safe: Optional[bool]
    rollback_status: str
    verify_token: Optional[str] = None
    warnings: tuple = field(default_factory=tuple)
    error: Optional[str] = None
    needs_attention: bool = False
    recovery_hint: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["warnings"] = list(self.warnings)
        return d


class _ResultError(Exception):
    """WriteResult를 함께 운반하는 예외 기반 클래스."""

    def __init__(self, message: str, result: WriteResult):
        super().__init__(message)
        self.result = result


class RowNotFoundError(_ResultError):
    """strict=True에서 대상 행이 없을 때 (rows_affected == 0)."""


class CommitUnknownError(_ResultError):
    """commit() 중 예외가 발생해 영속화 여부를 확정할 수 없을 때."""
