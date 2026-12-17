# -*- coding: utf-8 -*-
"""modules/content_gate/storage.py — W5 콘텐츠 게이트 저장 쓰기·STALE 조회 경로.

SQLite 전용, append-only. 이 모듈은 파일·DB·네트워크를 직접 다루지만 판정 로직은
`modules.content_gate.verdict`·`fingerprint`를 그대로 사용한다. 관찰 모드(writer)는
이 모듈을 호출하지 않으며, 저장은 별도 승인 후에만 연결한다.

사용:
    import sqlite3
    from modules.content_gate import storage as CGS
    conn = sqlite3.connect("data/blog_auto.db")
    CGS.write_run(conn, run_dict)          # 쓰기
    rows = CGS.lookup_stale(conn, slug, current_fp_hash)  # STALE 조회
"""
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import fingerprint as FP
from . import verdict as V

TABLE = "content_gate_runs"
CONTENT_REVIEWS_TABLE = "content_reviews"
SKIP_POLICIES_TABLE = "skip_policies"

# content_gate_runs 컬럼 (마이그레이션 스키마와 동일 순서)
RUN_COLUMNS = (
    "run_id", "slug", "calc_id", "mode", "scope", "observed_at", "gate_version",
    "numscan_version", "policy_fingerprint", "input_fp_hash", "target_slug",
    "content_hash", "ssot_status", "ssot_version", "ssot_items_hash", "examples_hash",
    "engine_basis", "engine_hash", "gates_json", "numscan_json", "review_items_hash",
    "verdict", "verdict_reasons_json", "review_required", "ssot_evidence_json",
    "error", "created_at",
)

REQUIRED_RUN_FIELDS = ("run_id", "slug", "mode", "scope", "observed_at", "gate_version",
                       "numscan_version", "policy_fingerprint", "target_slug",
                       "content_hash", "ssot_status", "gates_json", "numscan_json",
                       "review_items_hash", "verdict", "verdict_reasons_json",
                       "review_required", "created_at")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_connection(target: Any) -> sqlite3.Connection:
    """Path/str/db_path → connection. 이미 connection이면 그대로 반환(소유권은 호출자)."""
    if isinstance(target, sqlite3.Connection):
        return target
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(str(path))


def _owns_connection(target: Any) -> bool:
    return not isinstance(target, sqlite3.Connection)


def _normalize_run(run: dict) -> dict:
    if not isinstance(run, dict):
        raise ValueError("run은 dict여야 합니다")
    row = {col: run.get(col) for col in RUN_COLUMNS}
    # run_id 자동 생성
    if not row["run_id"]:
        row["run_id"] = "cgr_" + uuid.uuid4().hex
    if not row["slug"]:
        raise ValueError("run에 slug가 필요합니다")
    if not row["mode"]:
        row["mode"] = "observe"
    if not row["scope"]:
        row["scope"] = "legacy"
    if not row["observed_at"]:
        row["observed_at"] = _now_iso()
    if not row["created_at"]:
        row["created_at"] = row["observed_at"]
    # JSON 직렬화 보조: dict/list는 json.dumps
    for key in ("gates_json", "numscan_json", "verdict_reasons_json", "ssot_evidence_json"):
        v = row.get(key)
        if isinstance(v, (dict, list)):
            row[key] = json.dumps(v, ensure_ascii=False)
    # review_required → int
    if row.get("review_required") is not None:
        row["review_required"] = 1 if row["review_required"] else 0
    # 필수 필드 검증
    missing = [f for f in REQUIRED_RUN_FIELDS if row.get(f) in (None, "")]
    if missing:
        raise ValueError(f"run에 필수 필드 누락: {sorted(missing)}")
    # gates_json 등이 비어 있으면 빈 배열 문자열
    for key in ("gates_json", "numscan_json", "verdict_reasons_json"):
        if not row.get(key):
            row[key] = "[]" if key != "numscan_json" else "{}"
    if row.get("numscan_json") in (None, ""):
        row["numscan_json"] = "{}"
    return row


def write_run(target: Any, run: dict) -> str:
    """content_gate_runs 1건 append. target은 connection 또는 db 경로. run_id 반환."""
    conn = _ensure_connection(target)
    own = _owns_connection(target)
    try:
        row = _normalize_run(run)
        cols = ", ".join(f'"{c}"' for c in RUN_COLUMNS)
        placeholders = ", ".join("?" for _ in RUN_COLUMNS)
        conn.execute(
            f'INSERT INTO "{TABLE}" ({cols}) VALUES ({placeholders})',
            [row[c] for c in RUN_COLUMNS],
        )
        conn.commit()
        return str(row["run_id"])
    finally:
        if own:
            conn.close()


def get_skip_policy(target: Any, slug: str, gate_id: str = "G-LEGAL-CURRENT",
                    now_iso: str | None = None) -> dict | None:
    """W6: slug·gate에 적용 가능한 활성 skip_policy를 반환한다. 없거나 오류면 None."""
    if target is None:
        return None
    conn = None
    own = False
    try:
        if isinstance(target, sqlite3.Connection):
            conn = target
            own = False
        else:
            p = Path(target)
            if not p.exists():
                return None
            conn = sqlite3.connect("file:" + p.resolve().as_posix() + "?mode=ro", uri=True)
            own = True
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            f'SELECT * FROM "{SKIP_POLICIES_TABLE}" WHERE gate_id = ? AND revoked = 0',
            [str(gate_id)],
        ).fetchall()
    except Exception:
        if conn is not None and own:
            try:
                conn.close()
            except Exception:
                pass
        return None
    try:
        from . import verdict as V
        now = now_iso
        if now is None:
            now = _now_iso()
        for r in rows:
            policy = {k: r[k] for k in r.keys()}
            # scope_json → scope (list)
            try:
                policy["scope"] = json.loads(policy.get("scope_json") or "[]")
            except Exception:
                policy["scope"] = []
            if not V.skip_policy_valid(policy, gate_id=gate_id, slug=slug, now_iso=now):
                continue
            return policy
        return None
    finally:
        if own and conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def content_gate_ready_ok(slug: str, current_fp_hash: str | None = None) -> bool:
    """W7: slug의 최신 content_gate_run이 READY 승격을 허용하는지 확인한다.
    실행 이력이 없으면 True(하위 호환). verdict != ACCEPTED이면 False.
    current_fp_hash가 주어지면 입력 지문 불일치(STALE)도 False로 처리한다."""
    if not slug:
        return True
    try:
        from pathlib import Path
        import sqlite3
        cfg = None
        try:
            from modules.config_loader import load_config
            cfg = load_config()
        except Exception:
            cfg = None
        db_path = (cfg or {}).get("db_path") if isinstance(cfg, dict) else None
        if not db_path:
            db_path = "data/blog_auto.db"
        p = Path(db_path)
        if not p.exists():
            return True
        conn = sqlite3.connect("file:" + p.resolve().as_posix() + "?mode=ro", uri=True)
        try:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                f'SELECT verdict, input_fp_hash FROM "{TABLE}" WHERE slug = ? ORDER BY observed_at DESC LIMIT 1',
                [str(slug)],
            ).fetchall()
        finally:
            conn.close()
        if not rows:
            return True
        row = rows[0]
        verdict = row["verdict"]
        if str(verdict).upper() != "ACCEPTED":
            return False
        if current_fp_hash is not None:
            try:
                from . import verdict as V
                eff = V.effective_status(str(verdict), row["input_fp_hash"], current_fp_hash)
                if eff == V.STALE:
                    return False
            except Exception:
                pass
        return True
    except Exception:
        return True



def content_gate_transition_allowed(slug, from_stage=None, to_stage=None,
                                 current_fp_hash: str | None = None) -> bool:
    """W9: 단계 전환(from_stage → to_stage)이 content gate 기준으로 허용되는지 확인한다.
    READY/BUILD로의 전환은 content_gate_ready_ok(ACCEPTED + STALE 검사)를 따른다.
    그 외 단계 전환은 허용한다(하위 호환)."""
    target = str(to_stage or "").upper()
    if target in ("READY", "BUILD"):
        return bool(content_gate_ready_ok(slug, current_fp_hash=current_fp_hash))
    return True


def content_gate_needs_reevaluation(slug: str, current_fp_hash: str | None = None) -> bool:
    """W9: slug의 content gate 판정을 재평가해야 하는지 반환한다.
    실행 이력이 없거나 verdict가 ACCEPTED가 아니거나 current_fp_hash 불일치(STALE)면 True."""
    if not slug:
        return False
    try:
        from pathlib import Path
        import sqlite3
        cfg = None
        try:
            from modules.config_loader import load_config
            cfg = load_config()
        except Exception:
            cfg = None
        db_path = (cfg or {}).get("db_path") if isinstance(cfg, dict) else None
        if not db_path:
            db_path = "data/blog_auto.db"
        p = Path(db_path)
        if not p.exists():
            return True
        conn = sqlite3.connect("file:" + p.resolve().as_posix() + "?mode=ro", uri=True)
        try:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                f'SELECT verdict, input_fp_hash FROM "{TABLE}" WHERE slug = ? '
                f'ORDER BY observed_at DESC LIMIT 1',
                [str(slug)],
            ).fetchall()
        finally:
            conn.close()
        if not rows:
            return True
        row = rows[0]
        verdict = row["verdict"]
        if str(verdict).upper() != "ACCEPTED":
            return True
        if current_fp_hash is not None:
            try:
                eff = V.effective_status(str(verdict), row["input_fp_hash"], current_fp_hash)
                if eff == V.STALE:
                    return True
            except Exception:
                pass
        return False
    except Exception:
        return True


# W9 aliases
content_gate_reevaluation_needed = content_gate_needs_reevaluation
needs_reevaluation = content_gate_needs_reevaluation
should_reevaluate = content_gate_needs_reevaluation
reevaluation_needed = content_gate_needs_reevaluation
stage_transition_allowed = content_gate_transition_allowed
transition_allowed = content_gate_transition_allowed

# aliases
insert_run = write_run
save_run = write_run
write_content_gate_run = write_run
save_content_gate_run = write_run
insert_content_gate_run = write_run


def _row_to_dict(row: sqlite3.Row) -> dict:
    if isinstance(row, sqlite3.Row):
        return {k: row[k] for k in row.keys()}
    # tuple fallback: zip with RUN_COLUMNS
    return dict(zip(RUN_COLUMNS, row))


def get_run(target: Any, run_id: str) -> dict | None:
    conn = _ensure_connection(target)
    own = _owns_connection(target)
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(f'SELECT * FROM "{TABLE}" WHERE run_id = ?', [str(run_id)])
        r = cur.fetchone()
        return _row_to_dict(r) if r is not None else None
    finally:
        if own:
            conn.close()


def get_runs(target: Any, slug: str | None = None) -> list[dict]:
    conn = _ensure_connection(target)
    own = _owns_connection(target)
    try:
        conn.row_factory = sqlite3.Row
        if slug is None:
            cur = conn.execute(f'SELECT * FROM "{TABLE}"')
        else:
            cur = conn.execute(f'SELECT * FROM "{TABLE}" WHERE slug = ?', [str(slug)])
        return [_row_to_dict(r) for r in cur.fetchall()]
    finally:
        if own:
            conn.close()


def list_runs(target: Any) -> list[dict]:
    return get_runs(target)


def effective_status_for_run(run: dict, current_fp_hash: str) -> str:
    """조회 시점 effective status (D9): 입력 지문이 다르면 STALE."""
    record_status = (run or {}).get("verdict") or ""
    record_fp = (run or {}).get("input_fp_hash")
    try:
        return V.effective_status(str(record_status), record_fp, current_fp_hash)
    except Exception:
        return V.STALE


def lookup_stale(target: Any, slug: str, current_fp_hash: str) -> list[dict]:
    """slug의 실행 이력을 조회하고 각 행에 effective_status를 부착해 반환한다.

    레코드 자체는 수정하지 않는다 (append-only). STALE 여부는 입력 지문 비교로만 판정.
    """
    rows = get_runs(target, slug)
    out = []
    for r in rows:
        r2 = dict(r)
        r2["effective_status"] = effective_status_for_run(r2, current_fp_hash)
        out.append(r2)
    return out


# aliases
get_stale_runs = lookup_stale
stale_lookup = lookup_stale
lookup_runs = lookup_stale
get_runs_with_effective_status = lookup_stale


def run_from_observation(obs: dict, *, slug: str | None = None, created_at: str | None = None) -> dict:
    """build_content_observation() 결과 → content_gate_runs 행 dict (저장 전 변환). 관찰 모드는 이 변환을 호출하지 않는다(읽기 전용 유지)."""
    if not isinstance(obs, dict):
        raise ValueError("obs는 dict여야 합니다")
    slug = slug or obs.get("slug")
    now = created_at or obs.get("observed_at") or _now_iso()
    verdict = obs.get("verdict") or {}
    verdict_str = verdict.get("verdict") if isinstance(verdict, dict) else str(verdict) if verdict is not None else None
    reasons = verdict.get("reasons") if isinstance(verdict, dict) else []
    review_required = verdict.get("review_required") if isinstance(verdict, dict) else False
    engine = obs.get("engine") if isinstance(obs.get("engine"), dict) else {}
    input_fp = obs.get("input_fingerprint")
    # input_fp_hash: input_fingerprint가 dict이면 해시 계산, 아니면 obs의 input_fp_hash 사용
    input_fp_hash = obs.get("input_fp_hash")
    if input_fp_hash is None and isinstance(input_fp, dict):
        try:
            input_fp_hash = FP.input_fp_hash(input_fp)
        except Exception:
            input_fp_hash = None
    return {
        "run_id": obs.get("run_id"),
        "slug": slug,
        "calc_id": obs.get("calc_id"),
        "mode": obs.get("mode", "observe"),
        "scope": obs.get("scope", "legacy"),
        "observed_at": obs.get("observed_at", now),
        "gate_version": obs.get("gate_version"),
        "numscan_version": obs.get("numscan_version"),
        "policy_fingerprint": obs.get("policy_fingerprint"),
        "input_fp_hash": input_fp_hash,
        "target_slug": obs.get("target_slug", slug),
        "content_hash": obs.get("content_hash"),
        "ssot_status": obs.get("ssot_status"),
        "ssot_version": (obs.get("ssot_version") if obs.get("ssot_version") is not None
                        else (obs.get("input_fingerprint") or {}).get("ssot_version")),
        "ssot_items_hash": obs.get("ssot_items_hash"),
        "examples_hash": obs.get("examples_hash"),
        "engine_basis": engine.get("basis"),
        "engine_hash": engine.get("hash"),
        "gates_json": obs.get("gates", []),
        "numscan_json": obs.get("numscan", {}),
        "review_items_hash": obs.get("review_items_hash"),
        "verdict": verdict_str,
        "verdict_reasons_json": reasons if isinstance(reasons, list) else [],
        "review_required": 1 if review_required else 0,
        "ssot_evidence_json": obs.get("ssot_evidence"),
        "error": obs.get("error"),
        "created_at": now,
    }
# 증거 무결성 대조 (W5 이후 범위) — evidence 모듈 재노출
from .evidence import *  # noqa: F401,F403
from .evidence import EvidenceIntegrityResult  # noqa: F401
