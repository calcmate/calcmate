# -*- coding: utf-8 -*-
"""repositories/content_review_repository.py — ContentReviewRepository

content_reviews 전용 Repository. SQLite·Postgres 어댑터(AbstractDBAdapter)를 받아
쓰기·조회·증거 무결성 대조를 수행한다. 관찰 모드는 이 Repository를 호출하지 않는다.
"""
from adapters.db.base import AbstractDBAdapter

from modules.content_gate import storage as _storage
from modules.content_gate import evidence as _evidence

ContentReview = None


class ContentReviewRepository:
    TABLE = "content_reviews"

    def __init__(self, db: AbstractDBAdapter):
        self._db = db

    def insert_review(self, review: dict) -> str:
        if not isinstance(review, dict):
            raise ValueError("insert_review()에 dict가 필요합니다")
        return self._db.insert(self.TABLE, review)

    def get_review(self, review_id: str) -> dict | None:
        rows = self._db.get_where(self.TABLE, {"review_id": review_id})
        return rows[0] if rows else None

    def get_reviews_by_slug(self, slug: str) -> list[dict]:
        return self._db.get_where(self.TABLE, {"slug": slug})

    def list_reviews(self) -> list[dict]:
        return self._db.get_all(self.TABLE)

    def verify_evidence(self, *args, **kwargs):
        kwargs = dict(kwargs)
        kwargs.setdefault("target", self._db)
        kwargs.setdefault("db", self._db)
        return _storage.verify_evidence(*args, **kwargs)

    # aliases
    insert = insert_review
    get = get_review
    get_by_slug = get_reviews_by_slug
    list_all = list_reviews
    verify_evidence_integrity = verify_evidence
    check_evidence = verify_evidence
    check_evidence_integrity = verify_evidence


# aliases for class names
ContentReviewsRepository = ContentReviewRepository
EvidenceRepository = ContentReviewRepository
EvidenceIntegrityRepository = ContentReviewRepository
ReviewRepository = ContentReviewRepository
ContentReviewRepo = ContentReviewRepository

