# -*- coding: utf-8 -*-
"""tests/test_calculator_repository_save_dedup.py

CalculatorRepository.save()가 기존 id를 무조건 INSERT하던 결함 수정 검증.
SQLiteAdapter를 tmp_path에 직접 물려서 사용 — 실제 프로젝트 DB
(data/blog_auto.db)나 Google Sheets는 전혀 건드리지 않는다(네트워크/자격증명 불필요).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from adapters.db.sqlite_adapter import SQLiteAdapter
from repositories.calculator_repository import (
    CalculatorRepository,
    DuplicateCalculatorIdError,
)


def _repo(tmp_path) -> CalculatorRepository:
    cfg = {"SQLITE_PATH": "test_calc_repo.db", "_root": str(tmp_path)}
    return CalculatorRepository(SQLiteAdapter(cfg))


# ── TEST A: 신규 저장 → INSERT 1회, row 1건 ──────────────────────────
def test_a_new_calculator_inserts_once(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "새 계산기", "slug": "new-calc"})

    rows = repo._db.get_where("calculators", {"id": calc_id})
    assert len(rows) == 1
    assert rows[0]["slug"] == "new-calc"
    assert len(repo.get_all()) == 1


# ── TEST B: 기존 단일 row 저장 → UPDATE만, INSERT 없음, row 수 불변 ──────
def test_b_existing_single_row_updates_not_inserts(tmp_path):
    repo = _repo(tmp_path)
    calc_id = repo.save({"name": "원본", "slug": "existing-calc"})
    assert len(repo.get_all()) == 1

    fetched = repo.get_by_id(calc_id)
    fetched["article_content"] = "새로 생성된 본문"
    returned_id = repo.save(fetched)

    assert returned_id == calc_id
    all_rows = repo.get_all()
    assert len(all_rows) == 1                       # row 수 증가 없음(핵심 회귀 지점)
    assert all_rows[0]["article_content"] == "새로 생성된 본문"
    assert all_rows[0]["id"] == calc_id


# ── TEST C: 동일 id 2건 중복 상태에서 save() → 방어적 실패, 데이터 불변 ──
def test_c_duplicate_id_state_save_raises_and_does_not_mutate(tmp_path):
    repo = _repo(tmp_path)
    dup_id = "calc_dup_test"
    # save()를 거치지 않고 어댑터로 직접 중복 상태를 재현(현재 실제 DB의 3건과 동일한 형태)
    repo._db.insert("calculators", {"id": dup_id, "slug": "dup-slug", "name": "A본"})
    repo._db.insert("calculators", {"id": dup_id, "slug": "dup-slug", "name": "B본"})
    assert len(repo._db.get_where("calculators", {"id": dup_id})) == 2

    before = repo.get_all()
    with pytest.raises(DuplicateCalculatorIdError):
        repo.save({"id": dup_id, "slug": "dup-slug", "name": "덮어쓰기 시도"})

    after = repo.get_all()
    assert len(after) == len(before) == 2           # INSERT도 UPDATE도 발생하지 않음
    names = sorted(r["name"] for r in after)
    assert names == ["A본", "B본"]                   # 기존 두 행 내용 그대로(임의 선택/삭제 없음)


# ── TEST D: upsert_by_slug 기존 동작 회귀 없음 ───────────────────────
def test_d_upsert_by_slug_still_creates_and_fills_only_empty_fields(tmp_path):
    repo = _repo(tmp_path)

    # 신규 slug → create() 경로(그대로 유지되는지)
    new_id = repo.upsert_by_slug({"name": "업서트 계산기", "slug": "upsert-calc",
                                   "seo_title": "초기 타이틀"})
    assert len(repo.get_all()) == 1
    row = repo.get_by_slug("upsert-calc")
    assert row["id"] == new_id
    assert row["seo_title"] == "초기 타이틀"

    # 기존 slug + 일부 필드만 채움 → 빈 필드만 채우고 기존 값은 보존, row 수 불변
    returned_id = repo.upsert_by_slug({
        "name": "업서트 계산기",
        "slug": "upsert-calc",
        "seo_title": "덮어쓰면 안 되는 새 타이틀",   # 이미 값 있음 → 무시돼야 함
        "seo_desc": "새로 채워지는 설명",            # 기존엔 비어있었음 → 채워져야 함
    })
    assert returned_id == new_id
    all_rows = repo.get_all()
    assert len(all_rows) == 1                        # row 수 불변
    updated = repo.get_by_slug("upsert-calc")
    assert updated["seo_title"] == "초기 타이틀"      # 보존됨(덮어쓰지 않음)
    assert updated["seo_desc"] == "새로 채워지는 설명"  # 새로 채워짐
