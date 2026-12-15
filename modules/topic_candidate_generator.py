# -*- coding: utf-8 -*-
"""
modules/topic_candidate_generator.py — Calculator Registry의 calculator 1건을
읽어 Topic Pool에 "candidate" 상태의 Topic 1건을 등록하는 최소 Generator.
(CALCMATE-AUTO-CONTENT-TOPIC-CANDIDATE-GENERATOR-IMPLEMENT-01)

CALCMATE-AUTO-CONTENT-TOPIC-GENERATOR-DESIGN-AUDIT-01의 확정 설계를 그대로
구현한다. 이 모듈의 책임은 Calculator Registry -> candidate 생성까지이며,
다음은 전부 범위 밖이다(수정하지 않음):
  - 자동 승인(candidate -> approved)
  - AI 유사도 중복검사(modules/duplicate_checker.py) — 실제 OpenAI 임베딩
    호출이 필요해 이 Generator에는 도입하지 않는다.
  - WP 발행/카테고리 매핑 — calculator.category를 그대로 Topic Pool
    category에 저장하고, WP exact-match category resolve는 기존
    publisher.resolve_category_id()의 fail-closed에 그대로 맡긴다.
  - Planner/Scheduler/Dashboard/Golden10/Topic Publish Adapter 수정.

Topic 등록은 반드시 기존 공식 API인 topic_pool.create_topic()을 통해서만
수행한다(직접 DB INSERT 없음).
"""
from adapters.db.factory import get_calculator_storage_adapter, get_blog_article_storage_adapter
from modules import topic_pool

# candidate/approved/scheduled/publishing/published = 아직 "끝나지 않은" 상태.
# duplicate/rejected/hold/publish_failed(및 status 컬럼에 persist되지 않는
# generation_failed/schedule_failed)는 이미 종료되었거나 재활성화 대기 상태이므로
# 이 calculator_id에 대한 신규 candidate 생성을 막지 않는다(설계 감사 STEP7).
_ACTIVE_TOPIC_STATUSES = {"candidate", "approved", "scheduled", "publishing", "published"}

# 설계 감사(DESIGN-AUDIT-01) STEP9에서 확정한 6개 calculator의 deterministic
# seed data. AI로 문구를 생성하지 않으며, 새 calculator가 추가되어도 이 표에
# 없으면 생성하지 않는다(no_seed_mapping) — 일반화된 topic/title 생성 규칙은
# 별도 STEP의 범위다.
_CANDIDATE_SEED = {
    "freelancer-tax-3p3": {
        "topic": "프리랜서 3.3% 원천징수 계산 안내",
        "title": "프리랜서 3.3% 원천징수, 실수령액 계산하는 방법",
        "intent": "calculator",
    },
    "jeonse-vs-monthly": {
        "topic": "전세 vs 월세 비교 안내",
        "title": "전세 vs 월세, 계산하는 방법",
        "intent": "calculator",
    },
    "annual-leave-remaining": {
        "topic": "연차 잔여일 확인 안내",
        "title": "연차 잔여일 계산하는 방법",
        "intent": "howto",
    },
    "military-discharge-date": {
        "topic": "군 전역일 계산 안내",
        "title": "군인 전역일 계산하는 방법",
        "intent": "howto",
    },
    "real-estate-brokerage-fee": {
        "topic": "부동산 중개수수료 계산 안내",
        "title": "부동산 중개수수료 계산하는 방법",
        "intent": "calculator",
    },
    "자동차_취등록세_계산기": {
        "topic": "자동차 취등록세 계산 안내",
        "title": "자동차 취등록세 계산하는 방법",
        "intent": "calculator",
    },
}


def _find_calculator_by_id(cfg: dict, calculator_id: str) -> dict | None:
    adapter = get_calculator_storage_adapter(cfg)
    rows = adapter.get_where("calculators", {"id": calculator_id})
    return rows[0] if rows else None


def _blog_article_exists_for_calculator(cfg: dict, calculator_id: str) -> bool:
    adapter = get_blog_article_storage_adapter(cfg)
    rows = adapter.get_where("blog_articles", {"calculator_id": calculator_id})
    return bool(rows)


def generate_topic_candidate(cfg: dict, calculator_id: str) -> dict:
    """calculator_id 1건에 대해 Topic Pool candidate 1건을 생성한다.

    Returns:
        {"created": bool, "reason": str, "topic": dict | None}

        reason(created=False일 때만 의미 있음):
          - "invalid_input": calculator_id가 비어있음
          - "calculator_not_found": Registry에 해당 calculator 없음
          - "blog_article_exists": 이미 blog_articles에 이 calculator의 글이 있음
          - "active_topic_exists": Topic Pool에 이 calculator_id로 활성 상태 topic이 이미 있음
          - "slug_conflict": 생성하려는 slug가 Topic Pool의 다른 topic과 겹침
          - "no_seed_mapping": 이 calculator에 대한 deterministic seed data가 없음
    """
    if not str(calculator_id or "").strip():
        return {"created": False, "reason": "invalid_input", "topic": None}

    calc = _find_calculator_by_id(cfg, calculator_id)
    if calc is None:
        return {"created": False, "reason": "calculator_not_found", "topic": None}

    if _blog_article_exists_for_calculator(cfg, calculator_id):
        return {"created": False, "reason": "blog_article_exists", "topic": None}

    existing_topics = topic_pool.list_topics(cfg)
    if any(t.get("calculator_id") == calculator_id and t.get("status") in _ACTIVE_TOPIC_STATUSES
           for t in existing_topics):
        return {"created": False, "reason": "active_topic_exists", "topic": None}

    slug = calc.get("slug", "")
    if any(t.get("slug") == slug for t in existing_topics):
        return {"created": False, "reason": "slug_conflict", "topic": None}

    seed = _CANDIDATE_SEED.get(slug)
    if seed is None:
        return {"created": False, "reason": "no_seed_mapping", "topic": None}

    description = calc.get("seo_desc") or calc.get("description") or seed["topic"]

    topic = topic_pool.create_topic(
        cfg,
        slug=slug,
        topic=seed["topic"],
        title=seed["title"],
        intent=seed["intent"],
        description=description,
        category=calc.get("category", ""),
        calculator_id=calculator_id,
        actor="topic_candidate_generator",
    )
    return {"created": True, "reason": "", "topic": topic}
