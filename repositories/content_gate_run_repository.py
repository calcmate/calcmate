"""repositories/content_gate_run_repository.py — ContentGateRunRepository

content_gate_runs 전용 Repository. SQLite·Postgres 어댑터(AbstractDBAdapter)를 받아
쓰기·조회·STALE 판정을 수행한다. 관찰 모드는 이 Repository를 호출하지 않는다
(저장은 별도 승인 후 연결).

STALE 조회: effective_status(record_status, record_fp_hash, current_fp_hash)로
각 레코드에 effective_status를 부착해 반환한다(레코드 자체는 수정하지 않음).
"""
from adapters.db.base import AbstractDBAdapter

from modules.content_gate import storage as _storage


class ContentGateRunRepository:
    TABLE = "content_gate_runs"

    def __init__(self, db: AbstractDBAdapter):
        self._db = db

    def insert_run(self, run: dict) -> str:
        """content_gate_runs 1건 삽입. 정규화는 storage._normalize_run에 위임한다."""
        if not isinstance(run, dict):
            raise ValueError("insert_run()에 dict가 필요합니다")
        row = _storage._normalize_run(run)
        # 어댑터는 값을 str(v or "")로 직렬화하므로 0이 빈 문자열이 되지 않도록 문자열화
        if row.get("review_required") is not None:
            row["review_required"] = str(row["review_required"])
        return self._db.insert(self.TABLE, row)

    def get_run(self, run_id: str) -> dict | None:
        rows = self._db.get_where(self.TABLE, {"run_id": run_id})
        return rows[0] if rows else None

    def get_runs_by_slug(self, slug: str) -> list[dict]:
        return self._db.get_where(self.TABLE, {"slug": slug})

    def list_runs(self) -> list[dict]:
        return self._db.get_all(self.TABLE)

    def lookup_stale(self, slug: str, current_fp_hash: str) -> list[dict]:
        """slug 실행 이력을 조회하고 effective_status를 부착해 반환한다(레코드 수정 없음)."""
        rows = self.get_runs_by_slug(slug)
        out = []
        for r in rows:
            r2 = dict(r)
            r2["effective_status"] = _storage.effective_status_for_run(r2, current_fp_hash)
            out.append(r2)
        return out

    # 증거 무결성 대조 (W5 이후 범위)
    def verify_evidence(self, *args, **kwargs):
        kwargs = dict(kwargs)
        kwargs.setdefault("target", self._db)
        kwargs.setdefault("db", self._db)
        return _storage.verify_evidence(*args, **kwargs)

    verify_evidence_integrity = verify_evidence
    check_evidence = verify_evidence
    check_evidence_integrity = verify_evidence

    # aliases
    get_stale_runs = lookup_stale
    stale_lookup = lookup_stale
    insert = insert_run
    write_run = insert_run
    save_run = insert_run
    write_content_gate_run = insert_run
    save_content_gate_run = insert_run
    insert_content_gate_run = insert_run
    get_runs = get_runs_by_slug
    get_all = list_runs

