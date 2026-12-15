# -*- coding: utf-8 -*-
"""tests/test_calculator_repository_review_score.py

STEP24: CalculatorRepository.update_generated()가 review_score=0을 빈 문자열로
소실시키지 않고 "0"으로 보존하는지 검증.

배경(STEP22/23): SQLiteAdapter/SheetsAdapter의 str(v or "") 직렬화가 정수 0을
빈 문자열로 만드는 공통 결함이 있고, calculator_reviewer.py의 review_calculator()
예외 폴백 및 GPT 실채점 결과 양쪽에서 review_score=0이 approve()/reject()를 거쳐
update_generated()까지 실제로 전달될 수 있음을 코드 흐름으로 확인했다. 이 STEP은
그 저장 경로 하나만 최소 수정한 것을 검증한다(SQLiteAdapter/SheetsAdapter는 무수정).

SQLiteAdapter를 tmp_path에 물려 사용 — 실제 프로젝트 DB(data/blog_auto.db)는
전혀 건드리지 않는다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.db.sqlite_adapter import SQLiteAdapter
from repositories.calculator_repository import CalculatorRepository


def _repo(tmp_path) -> CalculatorRepository:
    cfg = {"SQLITE_PATH": "test_calc_review_score.db", "_root": str(tmp_path)}
    return CalculatorRepository(SQLiteAdapter(cfg))


def test_review_score_zero_is_preserved_as_string(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "리뷰 테스트", "slug": "review-zero"})

    repo.update_generated(calc_id, {"review_score": 0, "review_status": "REWRITE"})

    row = repo.get_by_id(calc_id)
    assert row["review_score"] == "0"        # 핵심 회귀 지점: ""가 아니라 "0"
    assert row["review_status"] == "REWRITE"  # 원래도 문제 없던 문자열 필드(대조군)


def test_review_score_positive_int_still_stringified(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "리뷰 테스트2", "slug": "review-80"})

    repo.update_generated(calc_id, {"review_score": 80, "review_status": "AUTO_APPROVED"})

    row = repo.get_by_id(calc_id)
    assert row["review_score"] == "80"


def test_review_score_string_input_unchanged(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "리뷰 테스트3", "slug": "review-str-80"})

    repo.update_generated(calc_id, {"review_score": "80", "review_status": "AUTO_APPROVED"})

    row = repo.get_by_id(calc_id)
    assert row["review_score"] == "80"


def test_review_score_none_keeps_existing_empty_behavior(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "리뷰 테스트4", "slug": "review-none"})

    repo.update_generated(calc_id, {"review_score": None, "review_reason": "아직 리뷰 안 됨"})

    row = repo.get_by_id(calc_id)
    # None은 이번 STEP에서 손대지 않음 -> 기존 어댑터 동작(빈 문자열로 저장) 그대로 유지
    assert row["review_score"] in (None, "")
    assert row["review_reason"] == "아직 리뷰 안 됨"


def test_review_score_absent_key_is_untouched(tmp_path):
    """review_score 키 자체가 없는 update_generated() 호출은 영향받지 않아야 한다."""
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "리뷰 테스트5", "slug": "review-absent"})

    repo.update_generated(calc_id, {"seo_title": "제목만 갱신"})

    row = repo.get_by_id(calc_id)
    assert row["seo_title"] == "제목만 갱신"
    assert row.get("review_score") in (None, "")


# ── STEP27: review_attempts=0 소실 방지 회귀 테스트 ────────────────────
# 배경(STEP26): auto_review_and_fix()가 attempts=0(재작성 없이 첫 검수 통과)을
# 정수로 반환하고, severance-pay/severance-pay-documents 운영 데이터에서
# review_status=AUTO_APPROVED인데 review_attempts만 빈 문자열로 소실된 것을 실증했다.

def test_review_attempts_zero_is_preserved_as_string(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "재작성 카운트 테스트", "slug": "attempts-zero"})

    repo.update_generated(calc_id, {"review_attempts": 0, "review_status": "AUTO_APPROVED"})

    row = repo.get_by_id(calc_id)
    assert row["review_attempts"] == "0"       # 핵심 회귀 지점: ""가 아니라 "0"
    assert row["review_status"] == "AUTO_APPROVED"


def test_review_attempts_one_and_two_stringified(tmp_path):
    repo = _repo(tmp_path)
    calc_id1 = repo.save({"name": "재작성 1회", "slug": "attempts-one"})
    repo.update_generated(calc_id1, {"review_attempts": 1, "review_status": "AUTO_REWRITTEN"})
    row1 = repo.get_by_id(calc_id1)
    assert row1["review_attempts"] == "1"

    calc_id2 = repo.save({"name": "재작성 2회", "slug": "attempts-two"})
    repo.update_generated(calc_id2, {"review_attempts": 2, "review_status": "NEEDS_REVIEW"})
    row2 = repo.get_by_id(calc_id2)
    assert row2["review_attempts"] == "2"


def test_review_attempts_string_input_unchanged(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "재작성 문자열 입력", "slug": "attempts-str-0"})

    repo.update_generated(calc_id, {"review_attempts": "0"})

    row = repo.get_by_id(calc_id)
    assert row["review_attempts"] == "0"


def test_review_attempts_none_keeps_existing_empty_behavior(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "재작성 미실행", "slug": "attempts-none"})

    repo.update_generated(calc_id, {"review_attempts": None})

    row = repo.get_by_id(calc_id)
    # None은 이번 STEP에서도 손대지 않음 -> 기존 어댑터 동작(빈 문자열로 저장) 그대로 유지
    assert row["review_attempts"] in (None, "")


def test_review_attempts_absent_key_is_untouched(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "재작성 키 없음", "slug": "attempts-absent"})

    repo.update_generated(calc_id, {"seo_title": "제목만 갱신2"})

    row = repo.get_by_id(calc_id)
    assert row["seo_title"] == "제목만 갱신2"
    assert row.get("review_attempts") in (None, "")


def test_review_score_and_review_attempts_together_real_payload(tmp_path):
    """auto_review_and_fix()가 실제로 만드는 것과 동일한 형태의 payload(둘 다 0)."""
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "동시 저장 테스트", "slug": "score-and-attempts-zero"})

    repo.update_generated(calc_id, {
        "review_status": "AUTO_APPROVED",
        "review_score": 0,
        "review_reason": "임의의 사유",
        "review_attempts": 0,
    })

    row = repo.get_by_id(calc_id)
    assert row["review_score"] == "0"
    assert row["review_attempts"] == "0"
    assert row["review_status"] == "AUTO_APPROVED"
