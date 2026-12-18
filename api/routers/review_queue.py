"""api/routers/review_queue.py — CQ-16: 사람 검토·승인 큐 라우터.

GET  /api/review-queue                        — 큐 항목 조회(require_admin)
POST /api/review-queue/{item_id}/decision     — 승인/거부 결정 기록(require_admin)

결정은 검토 기록만 남긴다. Registry·승인 버전·배포 상태를 변경하지 않는다.
"""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from api.auth.dependencies import require_admin
from api.auth.models import AuditEvent, CurrentUser
from api.auth.service import record_audit_event
from api.dependencies import fail, ok
from api.services import review_queue as queue_service

router = APIRouter(prefix="/api/review-queue", tags=["review-queue"])


class ReviewQueueDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=1000)


@router.get("")
def get_review_queue(user: CurrentUser = Depends(require_admin)):
    try:
        result = queue_service.list_review_queue()
    except Exception as e:  # noqa: BLE001 — 저장소 오류는 구조화 실패로 돌려준다
        return fail("QUEUE_UNAVAILABLE", f"review queue unavailable: {type(e).__name__}")
    return ok(result)


@router.post("/{item_id}/decision")
def post_review_queue_decision(
    item_id: str,
    body: ReviewQueueDecisionRequest,
    user: CurrentUser = Depends(require_admin),
):
    try:
        result = queue_service.decide_review_item(
            item_id, body.decision, user.id, note=body.note,
        )
    except queue_service.ReviewQueueItemNotFound:
        return fail("NOT_FOUND", f"review queue item not found: {item_id}")

    record_audit_event(AuditEvent(
        actor_id=user.id, actor_role=user.role.value,
        action="review_queue_decision", resource="review_queue",
        resource_id=item_id, result="success",
    ))
    return ok(result)
