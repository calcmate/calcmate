# -*- coding: utf-8 -*-
"""tests/test_cq16_review_queue.py — CQ-16 사람 검토·승인 큐 테스트.

HOLD 계산기·CQ-15 회귀 후보·회귀 불일치 항목을 큐로 모으고, 사람이 승인/거부
결정을 기록하는 API·서비스 흐름을 검증한다. 승인 결정은 승인 버전·Registry를
변경하지 않는다. 실제 DB/Registry/파일시스템/GitHub 호출 없음.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import pytest
from fastapi.testclient import TestClient

ADMIN_TOKEN = "cq16-review-queue-admin-token"
VIEWER_TOKEN = "cq16-review-queue-viewer-token"


@pytest.fixture(autouse=True)
def _fresh_store():
    import api.services.review_queue as rq
    rq._store = None
    yield
    rq._store = None


@pytest.fixture(autouse=True)
def _isolated_tokens(monkeypatch):
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_VIEWER", VIEWER_TOKEN)
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_ADMIN", ADMIN_TOKEN)
    monkeypatch.delenv("CALCMATE_DASHBOARD_LOCAL_MODE", raising=False)
    yield


FAKE_REGISTRY = {
    "hold-calc": {"status": "HOLD", "source": "app_factory", "legal_requirement": "REVIEW"},
    "ready-calc": {"status": "READY", "source": "app_factory"},
}

FAKE_RESULTS = [
    {
        "slug": "calc-ok", "passed": True, "detail": "MATCH",
        "approved_version": "1.0.0", "candidate_version": "1.0.0-candidate",
        "overwrite_approved": False,
    },
    {
        "slug": "calc-bad", "passed": False, "detail": "MISMATCH",
        "approved_version": "2.0.0", "candidate_version": "2.0.0-candidate",
        "overwrite_approved": False,
    },
]


@pytest.fixture
def patched_sources(monkeypatch):
    import api.services.review_queue as rq
    monkeypatch.setattr(rq, "load_regression_results", lambda path=None: [dict(r) for r in FAKE_RESULTS])
    import modules.registry_loader as rl
    monkeypatch.setattr(rl, "load_registry_v3", lambda force=False: {k: dict(v) for k, v in FAKE_REGISTRY.items()})
    return rq


def _client():
    from api.main import app
    return TestClient(app)


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_queue_collects_hold_candidate_and_mismatch(patched_sources):
    data = patched_sources.list_review_queue()
    kinds = sorted(it["kind"] for it in data["items"])
    assert kinds == ["candidate", "hold", "mismatch"]
    by_kind = {it["kind"]: it for it in data["items"]}
    assert by_kind["hold"]["slug"] == "hold-calc"
    assert by_kind["candidate"]["slug"] == "calc-ok"
    assert by_kind["candidate"]["candidate_version"] == "1.0.0-candidate"
    assert by_kind["mismatch"]["slug"] == "calc-bad"
    assert all(it["status"] == "pending" for it in data["items"])
    assert all(it["overwrite_approved"] is False for it in data["items"])
    assert data["counts"] == {"pending": 3, "approved": 0, "rejected": 0}


def test_decide_approve_records_without_overwriting_versions(patched_sources):
    before = [dict(r) for r in FAKE_RESULTS]
    result = patched_sources.decide_review_item(
        "regression:calc-ok:1.0.0-candidate", "approve", "admin-1", note="확인함",
    )
    assert result["ok"] is True
    assert result["item"]["status"] == "approved"
    assert result["item"]["decision"]["actor_id"] == "admin-1"
    assert result["item"]["decision"]["note"] == "확인함"
    assert result["overwrite_approved"] is False
    assert result["approved_version_unchanged"] is True
    assert FAKE_RESULTS == before

    listed = patched_sources.list_review_queue()
    item = next(it for it in listed["items"] if it["id"] == "regression:calc-ok:1.0.0-candidate")
    assert item["status"] == "approved"
    assert listed["counts"]["approved"] == 1


def test_decide_reject_and_unknown_item(patched_sources):
    res = patched_sources.decide_review_item("hold:hold-calc", "reject", "admin-1")
    assert res["item"]["status"] == "rejected"
    with pytest.raises(patched_sources.ReviewQueueItemNotFound):
        patched_sources.decide_review_item("hold:no-such", "approve", "admin-1")
    with pytest.raises(patched_sources.ReviewQueueInvalidDecision):
        patched_sources.decide_review_item("hold:hold-calc", "maybe", "admin-1")


def test_approve_hold_does_not_change_registry(patched_sources):
    import modules.registry_loader as rl
    before = {k: dict(v) for k, v in rl.load_registry_v3().items()}
    patched_sources.decide_review_item("hold:hold-calc", "approve", "admin-1")
    after = {k: dict(v) for k, v in rl.load_registry_v3().items()}
    assert after == before
    assert after["hold-calc"]["status"] == "HOLD"


# ── API 흐름 ────────────────────────────────────────────────────────────────

def test_api_get_requires_admin(patched_sources):
    c = _client()
    assert c.get("/api/review-queue").status_code == 401
    assert c.get("/api/review-queue", headers=_auth(VIEWER_TOKEN)).status_code == 403
    r = c.get("/api/review-queue", headers=_auth(ADMIN_TOKEN))
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert len(body["data"]["items"]) == 3


def test_api_decision_flow_and_audit(patched_sources, monkeypatch):
    import api.routers.review_queue as router_mod
    events = []
    monkeypatch.setattr(router_mod, "record_audit_event", lambda ev: events.append(ev))

    c = _client()
    item_id = "regression:calc-bad:2.0.0-candidate"
    r = c.post(
        f"/api/review-queue/{item_id}/decision",
        json={"decision": "reject", "note": "불일치 확인"},
        headers=_auth(ADMIN_TOKEN),
    )
    assert r.status_code == 200
    body = r.json()["data"]
    assert body["ok"] is True
    assert body["item"]["status"] == "rejected"
    assert body["overwrite_approved"] is False
    assert len(events) == 1
    assert events[0].action == "review_queue_decision"
    assert events[0].resource_id == item_id

    listed = c.get("/api/review-queue", headers=_auth(ADMIN_TOKEN)).json()["data"]
    item = next(it for it in listed["items"] if it["id"] == item_id)
    assert item["status"] == "rejected"


def test_api_decision_auth_and_validation(patched_sources):
    c = _client()
    item_id = "hold:hold-calc"
    r = c.post(f"/api/review-queue/{item_id}/decision", json={"decision": "approve"})
    assert r.status_code == 401
    r = c.post(
        f"/api/review-queue/{item_id}/decision",
        json={"decision": "approve"},
        headers=_auth(VIEWER_TOKEN),
    )
    assert r.status_code == 403
    r = c.post(
        f"/api/review-queue/{item_id}/decision",
        json={"decision": "maybe"},
        headers=_auth(ADMIN_TOKEN),
    )
    assert r.status_code == 422
    r = c.post(
        "/api/review-queue/hold:no-such/decision",
        json={"decision": "approve"},
        headers=_auth(ADMIN_TOKEN),
    )
    assert r.status_code == 200
    assert r.json()["success"] is False
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_load_regression_results_missing_file_is_empty(tmp_path):
    import api.services.review_queue as rq
    assert rq.load_regression_results(str(tmp_path / "missing.json")) == []
