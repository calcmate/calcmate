# -*- coding: utf-8 -*-
"""api/services/review_queue.py — CQ-16: 사람 검토·승인 큐 서비스.

HOLD 계산기, CQ-15 회귀 후보, 회귀 불일치 항목을 한 큐로 모아 사람이
승인/거부 결정을 기록하게 한다.

- 결정은 in-memory 저장소에만 기록한다(프로세스 재시작 시 유실, 기존
  review_approval_store와 같은 성격). DB/Registry/승인 버전은 변경하지 않는다.
- 승인은 "후보 검토 승인" 기록일 뿐이며, 승인 버전 덮어쓰기·배포를 일으키지
  않는다(overwrite_approved 는 항상 False).
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Optional

REGRESSION_RESULTS_ENV = "CALCMATE_REVIEW_QUEUE_REGRESSION_PATH"
DEFAULT_REGRESSION_RESULTS_PATH = "data/workspace/review_queue/regression_results.json"
VALID_DECISIONS = ("approve", "reject")


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def regression_results_path() -> str:
    return os.environ.get(REGRESSION_RESULTS_ENV) or DEFAULT_REGRESSION_RESULTS_PATH


def load_regression_results(path: Optional[str] = None) -> list[dict]:
    """CQ-15 persist_regression_results()가 저장한 JSON 목록을 읽는다. 없으면 빈 목록."""
    p = path or regression_results_path()
    if not os.path.exists(p):
        return []
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def build_hold_items(registry: Optional[dict]) -> list[dict]:
    """v3 Registry에서 status=HOLD 계산기를 검토 항목으로 만든다."""
    items = []
    for slug, entry in sorted((registry or {}).items()):
        if not isinstance(entry, dict):
            continue
        if entry.get("status") != "HOLD":
            continue
        detail = entry.get("legal_requirement") or ""
        items.append({
            "id": f"hold:{slug}",
            "kind": "hold",
            "slug": slug,
            "title": f"{slug} — HOLD (법적 검증 대기)",
            "detail": str(detail),
            "status": "pending",
            "overwrite_approved": False,
        })
    return items


def build_regression_items(results: Optional[list]) -> list[dict]:
    """CQ-15 회귀 결과 → 통과 항목은 후보(candidate), 실패 항목은 불일치(mismatch)."""
    items = []
    for r in results or []:
        if not isinstance(r, dict) or not r.get("slug"):
            continue
        slug = str(r["slug"])
        passed = bool(r.get("passed"))
        kind = "candidate" if passed else "mismatch"
        candidate = r.get("candidate_version") or ""
        approved = r.get("approved_version") or ""
        if passed:
            title = f"{slug} — 새 버전 후보 {candidate or '(미정)'}"
        else:
            title = f"{slug} — 회귀 불일치"
        items.append({
            "id": f"regression:{slug}:{candidate}",
            "kind": kind,
            "slug": slug,
            "title": title,
            "detail": str(r.get("detail") or ""),
            "approved_version": approved,
            "candidate_version": candidate,
            "status": "pending",
            "overwrite_approved": False,
        })
    return items


class ReviewQueueItemNotFound(Exception):
    pass


class ReviewQueueInvalidDecision(Exception):
    pass


class ReviewQueueStore:
    """item_id → 최신 결정 1건. in-memory, 프로세스 재시작 시 유실(의도적)."""

    def __init__(self):
        self._decisions: dict[str, dict] = {}
        self._lock = threading.Lock()

    def decide(self, item_id: str, decision: str, actor_id: str, note: str = "") -> dict:
        if decision not in VALID_DECISIONS:
            raise ReviewQueueInvalidDecision(decision)
        record = {
            "item_id": item_id,
            "decision": decision,
            "actor_id": actor_id,
            "note": note or "",
            "decided_at": _now_iso(),
        }
        with self._lock:
            self._decisions[item_id] = record
        return dict(record)

    def get(self, item_id: str) -> Optional[dict]:
        with self._lock:
            d = self._decisions.get(item_id)
            return dict(d) if d else None

    def all(self) -> dict[str, dict]:
        with self._lock:
            return {k: dict(v) for k, v in self._decisions.items()}

    def clear(self) -> None:
        with self._lock:
            self._decisions.clear()


_store: Optional[ReviewQueueStore] = None


def get_review_queue_store() -> ReviewQueueStore:
    global _store
    if _store is None:
        _store = ReviewQueueStore()
    return _store


def _collect_items(registry=None, regression_results=None) -> list[dict]:
    if registry is None:
        from modules.registry_loader import load_registry_v3
        registry = load_registry_v3()
    if regression_results is None:
        regression_results = load_regression_results()
    return build_hold_items(registry) + build_regression_items(regression_results)


def list_review_queue(registry=None, regression_results=None) -> dict:
    """현재 큐 항목 + 저장된 결정을 합쳐 반환한다."""
    items = _collect_items(registry, regression_results)
    decisions = get_review_queue_store().all()
    merged = []
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    for item in items:
        out = dict(item)
        d = decisions.get(item["id"])
        if d:
            out["status"] = "approved" if d["decision"] == "approve" else "rejected"
            out["decision"] = d
        counts[out["status"]] = counts.get(out["status"], 0) + 1
        merged.append(out)
    return {"items": merged, "counts": counts}


def decide_review_item(item_id: str, decision: str,
                       actor_id: str, note: str = "",
                       registry=None, regression_results=None) -> dict:
    """큐 항목에 사람 결정을 기록한다. Registry·승인 버전은 바꾸지 않는다."""
    if decision not in VALID_DECISIONS:
        raise ReviewQueueInvalidDecision(decision)
    items = _collect_items(registry, regression_results)
    target = next((it for it in items if it["id"] == item_id), None)
    if target is None:
        raise ReviewQueueItemNotFound(item_id)
    record = get_review_queue_store().decide(item_id, decision, actor_id, note)
    updated = dict(target)
    updated["status"] = "approved" if decision == "approve" else "rejected"
    updated["decision"] = record
    return {
        "ok": True,
        "item": updated,
        "overwrite_approved": False,
        "approved_version_unchanged": True,
    }
