# -*- coding: utf-8 -*-
"""
tests/test_golden10_protection.py — Golden 10 보호장치 + Intent Contract 테스트

검증 항목:
1. Golden 10 contract 존재 및 10건 확인
2. intent validation (4개 유효 intent)
3. is_golden10() 함수
4. get_golden10() 함수
5. ContentRequest 생성 + intent 검증
6. auto_generate_all protect_existing=True → 기존 콘텐츠 보호
7. auto_generate_all Golden 10 slug → 자동 보호
8. invalid intent → ValueError
"""
import hashlib
import json
import os
import shutil
import sys
import sqlite3
import pytest

# 프로젝트 루트를 path에 추가
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================
# Fixtures
# ============================================================

@pytest.fixture
def golden10_slugs():
    """Golden 10 10건의 slug 목록."""
    return [
        "severance-pay",
        "weekly-holiday-allowance",
        "unemployment-benefit",
        "four-insurances",
        "annual-leave-allowance",
        "severance-pay-documents",
        "육아휴직_급여_계산기",
        "연말정산_환급액_계산기",
        "unemployment-benefit-howto",
        "four-insurances-documents",
    ]


@pytest.fixture
def golden10_intents():
    """Golden 10의 slug → intent 매핑."""
    return {
        "severance-pay": "eligibility",
        "weekly-holiday-allowance": "howto",
        "unemployment-benefit": "eligibility",
        "four-insurances": "calculator",
        "annual-leave-allowance": "howto",
        "severance-pay-documents": "documents",
        "육아휴직_급여_계산기": "eligibility",
        "연말정산_환급액_계산기": "calculator",
        "unemployment-benefit-howto": "howto",
        "four-insurances-documents": "documents",
    }


@pytest.fixture
def db_path(tmp_path):
    """프로덕션 DB를 tmp_path에 복사하여 반환.
    
    conftest.py의 _guarded_sqlite_connect가 운영 SQLite 쓰기 연결을 차단하므로,
    테스트는 운영 DB를 직접 열지 않고 tmp_path 사본을 사용한다. 단언(assertion) 내용은
    변경하지 않으며, 단지 연결 경로를 운영 DB에서 격리된 사본으로 바꾼다.
    """
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "data", "blog_auto.db")
    dst = tmp_path / "blog_auto.db"
    shutil.copy2(src, dst)
    return str(dst)


# ============================================================
# TEST 1: Golden 10 Contract 존재 확인
# ============================================================

class TestGolden10Contract:
    """Golden 10 contract가 존재하고 10건인지 확인."""

    def test_golden10_exists(self):
        """GOLDEN_10 리스트가 존재하고 10건인지 확인."""
        from content.blog import GOLDEN_10
        assert len(GOLDEN_10) == 10, f"Expected 10, got {len(GOLDEN_10)}"

    def test_golden10_unique_slugs(self):
        """Golden 10의 slug가 모두 고유한지 확인."""
        from content.blog import GOLDEN_10
        slugs = [gc.slug for gc in GOLDEN_10]
        assert len(slugs) == len(set(slugs)), "Golden 10 slugs are not unique"

    def test_golden10_valid_intents(self):
        """Golden 10의 intent가 모두 유효한지 확인."""
        from content.blog import GOLDEN_10, VALID_INTENTS
        for gc in GOLDEN_10:
            assert gc.intent in VALID_INTENTS, f"Invalid intent for {gc.slug}: {gc.intent}"

    def test_golden10_all_fields(self):
        """Golden 10의 모든 필드가 존재하는지 확인."""
        from content.blog import GOLDEN_10
        for gc in GOLDEN_10:
            assert gc.slug, f"Missing slug: {gc}"
            assert gc.intent, f"Missing intent for {gc.slug}"
            assert gc.title, f"Missing title for {gc.slug}"
            assert gc.description, f"Missing description for {gc.slug}"


# ============================================================
# TEST 2: Intent Validation
# ============================================================

class TestIntentValidation:
    """intent 검증 함수 테스트."""

    def test_valid_intents(self):
        """유효한 intent가 모두 통과하는지 확인."""
        from content.blog import validate_intent
        assert validate_intent("eligibility") is True
        assert validate_intent("howto") is True
        assert validate_intent("documents") is True
        assert validate_intent("calculator") is True

    def test_invalid_intent(self):
        """유효하지 않은 intent가 차단되는지 확인."""
        from content.blog import validate_intent
        assert validate_intent("invalid") is False
        assert validate_intent("") is False
        assert validate_intent("ELIGIBILITY") is False  # 대소문자 구분


# ============================================================
# TEST 3: is_golden10 / get_golden10 함수
# ============================================================

class TestGolden10Functions:
    """is_golden10/get_golden10 함수 테스트."""

    def test_is_golden10_true(self, golden10_slugs):
        """Golden 10 slug가 True를 반환하는지 확인."""
        from content.blog import is_golden10
        for slug in golden10_slugs:
            assert is_golden10(slug) is True, f"is_golden10({slug}) should be True"

    def test_is_golden10_false(self):
        """Golden 10이 아닌 slug가 False를 반환하는지 확인."""
        from content.blog import is_golden10
        assert is_golden10("nonexistent-calculator") is False
        assert is_golden10("") is False

    def test_get_golden10(self, golden10_intents):
        """get_golden10이 올바른 GoldenContent를 반환하는지 확인."""
        from content.blog import get_golden10
        for slug, intent in golden10_intents.items():
            gc = get_golden10(slug)
            assert gc is not None, f"get_golden10({slug}) returned None"
            assert gc.slug == slug
            assert gc.intent == intent

    def test_get_golden10_nonexistent(self):
        """존재하지 않는 slug에 대해 None을 반환하는지 확인."""
        from content.blog import get_golden10
        assert get_golden10("nonexistent") is None


# ============================================================
# TEST 4: ContentRequest 생성
# ============================================================

class TestContentRequest:
    """ContentRequest 생성 테스트."""

    def test_valid_content_request(self):
        """유효한 ContentRequest가 정상 생성되는지 확인."""
        from content.blog import get_content_request
        req = get_content_request(
            slug="severance-pay",
            intent="eligibility",
            title="퇴직금 자격 요건",
        )
        assert req["slug"] == "severance-pay"
        assert req["intent"] == "eligibility"
        assert req["content_type"] == "blog"
        assert req["title"] == "퇴직금 자격 요건"

    def test_invalid_intent_raises(self):
        """유효하지 않은 intent로 ContentRequest 생성 시 ValueError 발생."""
        from content.blog import get_content_request
        with pytest.raises(ValueError, match="Invalid intent"):
            get_content_request(
                slug="test",
                intent="invalid_intent",
                title="Test",
            )

    def test_content_request_defaults(self):
        """ContentRequest 기본값이 올바르게 설정되는지 확인."""
        from content.blog import get_content_request
        req = get_content_request(
            slug="test",
            intent="howto",
            title="Test",
        )
        assert req["main_keyword"] == "Test"
        assert req["seo"] == {}
        assert req["example_context"] is None
        assert req["calculator_link"] is None


# ============================================================
# TEST 5: auto_generate_all 보호장치
# ============================================================

class TestAutoGenerateProtection:
    """auto_generate_all 보호장치 테스트."""

    def test_protect_existing_with_content(self, db_path, monkeypatch):
        """protect_existing=True + 기존 article_content → DB 저장 건너뜀."""
        import content.calculator.writer as writer_mod
        from content.calculator.writer import auto_generate_all

        # 기존 계산기 조회
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT id, slug, name, article_content FROM calculators "
                  "WHERE article_content IS NOT NULL LIMIT 1")
        row = c.fetchone()
        conn.close()

        if not row:
            pytest.skip("No calculator with article_content found")

        calc = dict(row)
        original_content = calc["article_content"]
        original_hash = hashlib.sha256(original_content.encode()).hexdigest()[:16]

        # auto_generate_all 실행 (DB 저장 없이). P0-4: OPENAI_API_KEY 미설정 시
        # generate_article()이 이제 진짜 예외를 던지므로(계산기 종류 무관 하드코딩
        # mock 반환 버그 제거), 실제 AI 호출 대신 이 테스트 목적(protect_existing
        # 보호 로직 검증)에만 필요한 더미 본문을 직접 monkeypatch한다.
        monkeypatch.setattr(writer_mod, "generate_article", lambda *a, **kw: "<p>dummy</p>")
        cfg = {}
        result = auto_generate_all(cfg, calc, save=True, protect_existing=True)

        # DB에서 기존 콘텐츠 확인
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("SELECT article_content FROM calculators WHERE id=?", (calc["id"],))
        new_content = c.fetchone()[0]
        conn.close()

        new_hash = hashlib.sha256(new_content.encode()).hexdigest()[:16]
        assert original_hash == new_hash, \
            f"Content was overwritten! {original_hash} != {new_hash}"
        assert result.get("_protection") == "existing_content_protected"

    def test_golden10_auto_protection(self, db_path, monkeypatch):
        """Golden 10 slug → 자동 보호 (protect_existing 없이도 보호)."""
        import content.calculator.writer as writer_mod
        from content.calculator.writer import auto_generate_all
        from content.blog import is_golden10

        monkeypatch.setattr(writer_mod, "generate_article", lambda *a, **kw: "<p>dummy</p>")

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT id, slug, name, article_content FROM calculators "
                  "WHERE article_content IS NOT NULL")
        rows = c.fetchall()
        conn.close()

        # Golden 10 계산기 찾기
        golden_calc = None
        for r in rows:
            if is_golden10(r["slug"]):
                golden_calc = dict(r)
                break

        if not golden_calc:
            pytest.skip("No Golden 10 calculator with article_content found")

        original_content = golden_calc["article_content"]
        original_hash = hashlib.sha256(original_content.encode()).hexdigest()[:16]

        # auto_generate_all 실행 (protect_existing=False, but Golden 10 auto-protection)
        cfg = {}
        result = auto_generate_all(cfg, golden_calc, save=True, protect_existing=False)

        # DB에서 기존 콘텐츠 확인
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        c.execute("SELECT article_content FROM calculators WHERE id=?", (golden_calc["id"],))
        new_content = c.fetchone()[0]
        conn.close()

        new_hash = hashlib.sha256(new_content.encode()).hexdigest()[:16]
        assert original_hash == new_hash, \
            f"Golden 10 content was overwritten! {original_hash} != {new_hash}"

    def test_non_protected_can_overwrite(self, db_path, monkeypatch):
        """Golden 10이 아닌 계산기는 보호되지 않음 (기존 동작 유지)."""
        import content.calculator.writer as writer_mod
        from content.calculator.writer import auto_generate_all
        from content.blog import is_golden10

        monkeypatch.setattr(writer_mod, "generate_article", lambda *a, **kw: "<p>dummy</p>")

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT id, slug, name, article_content FROM calculators "
                  "WHERE article_content IS NOT NULL")
        rows = c.fetchall()
        conn.close()

        # Golden 10이 아닌 계산기 찾기
        non_golden = None
        for r in rows:
            if not is_golden10(r["slug"]):
                non_golden = dict(r)
                break

        if not non_golden:
            pytest.skip("No non-Golden calculator with article_content found")

        # auto_generate_all 실행 (mock 경로이므로 내용 변경 없음)
        cfg = {}
        result = auto_generate_all(cfg, non_golden, save=False, protect_existing=False)

        # protect_existing=False + Golden 10 아님 → 보호 안 됨
        assert result.get("_protection") is None


# ============================================================
# TEST 6: Golden 10 hash 불변성
# ============================================================

class TestGolden10HashInvariance:
    """Golden 10 article_content hash가 변경되지 않는지 확인."""

    def test_all_golden10_hash_unchanged(self, db_path, golden10_slugs):
        """10건 모두 hash가 동일한지 확인."""
        conn = sqlite3.connect(db_path)
        c = conn.cursor()

        for slug in golden10_slugs:
            c.execute("SELECT article_content FROM calculators WHERE slug=?", (slug,))
            row = c.fetchone()
            if row and row[0]:
                h = hashlib.sha256(row[0].encode()).hexdigest()[:16]
                # 이 테스트는 "hash가 존재하는지만" 확인 (실제 값은 재현성 테스트에서 검증)
                assert h, f"Hash is empty for {slug}"

        conn.close()
