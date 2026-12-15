# -*- coding: utf-8 -*-
"""tests/test_article_repository_quality_score.py

STEP32: ArticleRepository.save()/update_status()가 quality_score=0을 빈 문자열로
소실시키지 않고 "0"으로 보존하는지 검증.

배경(STEP31): SQLiteAdapter/SheetsAdapter의 str(v or "") 직렬화가 정수 0을
빈 문자열로 만드는 공통 결함이 있고, publish_quality.py의 _score_with_gpt()가
GPT 응답 파싱 실패 시 6개 채점 항목 전부 0으로 처리되어 quality_score=0이
실제로 계산될 수 있는 코드 경로가 살아있음을 확인했다(calculator_pipeline.py의
save() 경로, rewrite_pipeline.py의 update_status() 경로 양쪽). 이 STEP은 그
두 저장 경로만 최소 수정한 것을 검증한다(SQLiteAdapter/SheetsAdapter는 무수정).

SQLiteAdapter를 tmp_path에 물려 사용 — 실제 프로젝트 DB(data/blog_auto.db)는
전혀 건드리지 않는다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.db.sqlite_adapter import SQLiteAdapter
from repositories.article_repository import ArticleRepository


def _repo(tmp_path) -> ArticleRepository:
    cfg = {"SQLITE_PATH": "test_article_quality_score.db", "_root": str(tmp_path)}
    return ArticleRepository(SQLiteAdapter(cfg))


# ── save() 경로(calculator_pipeline.py의 품질보류 저장과 동일 형태) ────────

def test_save_quality_score_zero_is_preserved_as_string(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "테스트", "상태값": "품질보류", "quality_score": 0})

    row = repo.get_by_id(article_id)
    assert row["quality_score"] == "0"          # 핵심 회귀 지점: ""가 아니라 "0"
    assert row["상태값"] == "품질보류"


def test_save_quality_score_positive_int_still_stringified(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "테스트2", "quality_score": 80})

    row = repo.get_by_id(article_id)
    assert row["quality_score"] == "80"


def test_save_quality_score_string_input_unchanged(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "테스트3", "quality_score": "80"})

    row = repo.get_by_id(article_id)
    assert row["quality_score"] == "80"


def test_save_quality_score_none_keeps_existing_empty_behavior(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "테스트4", "quality_score": None})

    row = repo.get_by_id(article_id)
    # None은 이번 STEP에서도 손대지 않음 -> 기존 어댑터 동작(빈 문자열로 저장) 그대로 유지
    assert row["quality_score"] in (None, "")


def test_save_quality_score_absent_key_is_untouched(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "테스트5"})

    row = repo.get_by_id(article_id)
    assert row.get("quality_score") in (None, "")


# ── update_status() 경로(rewrite_pipeline.py의 발행완료 갱신과 동일 형태) ──

def test_update_status_quality_score_zero_is_preserved_as_string(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "리라이트 테스트"})

    repo.update_status(article_id, "발행완료", {"quality_score": 0})

    row = repo.get_by_id(article_id)
    assert row["quality_score"] == "0"
    assert row["상태값"] == "발행완료"


def test_update_status_quality_score_positive_int_still_stringified(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "리라이트 테스트2"})

    repo.update_status(article_id, "발행완료", {"quality_score": 82})

    row = repo.get_by_id(article_id)
    assert row["quality_score"] == "82"


def test_update_status_quality_score_none_keeps_existing_empty_behavior(tmp_path):
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "리라이트 테스트3"})

    repo.update_status(article_id, "발행완료", {"quality_score": None})

    row = repo.get_by_id(article_id)
    assert row["quality_score"] in (None, "")


def test_update_status_without_extra_is_untouched(tmp_path):
    """extra=None(quality_score 자체 언급 없음) 호출은 영향받지 않아야 한다."""
    repo = _repo(tmp_path)
    article_id = repo.save({"정책명": "리라이트 테스트4"})

    repo.update_status(article_id, "발행완료")

    row = repo.get_by_id(article_id)
    assert row["상태값"] == "발행완료"
    assert row.get("quality_score") in (None, "")
