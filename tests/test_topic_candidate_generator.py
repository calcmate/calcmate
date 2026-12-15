# -*- coding: utf-8 -*-
"""
tests/test_topic_candidate_generator.py
CALCMATE-AUTO-CONTENT-TOPIC-CANDIDATE-GENERATOR-IMPLEMENT-01 —
modules/topic_candidate_generator.py::generate_topic_candidate() 검증.

전부 tmp_path 격리 SQLite를 사용한다 — 실제 production DB/WP/AI는 이 파일에서
전혀 참조하지 않는다.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import modules.topic_pool as tp
import modules.topic_candidate_generator as tcg


def _cfg(tmp_path):
    return {"_root": str(tmp_path), "SQLITE_PATH": "test_topic_candidate_generator.db",
            "DB_ADAPTER": "sqlite"}


def _seed_calculator(cfg, calculator_id="calc_freelancer_001",
                      slug="freelancer-tax-3p3", category="세금/정부혜택",
                      seo_desc="프리랜서 원천징수 설명"):
    from adapters.db.factory import get_calculator_storage_adapter
    get_calculator_storage_adapter(cfg).insert("calculators", {
        "id": calculator_id, "slug": slug, "name": "테스트 계산기",
        "category": category, "seo_desc": seo_desc, "faq": "[]",
    })
    return calculator_id


def _seed_blog_article(cfg, calculator_id, slug="existing-slug"):
    from adapters.db.factory import get_blog_article_storage_adapter
    get_blog_article_storage_adapter(cfg).insert("blog_articles", {
        "article_id": f"art_{slug}", "slug": slug, "title": "기존 글",
        "content": "<p>기존</p>", "calculator_id": calculator_id, "intent": "howto",
    })


# ── Test A: 정상 생성 ────────────────────────────────────────────────

def test_a_normal_generation_creates_candidate(tmp_path):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg)

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is True
    assert result["reason"] == ""
    assert result["topic"]["status"] == "candidate"
    assert result["topic"]["calculator_id"] == calculator_id
    assert result["topic"]["slug"] == "freelancer-tax-3p3"


# ── Test B: calculator 없음 ──────────────────────────────────────────

def test_b_nonexistent_calculator_id_not_created(tmp_path):
    cfg = _cfg(tmp_path)

    result = tcg.generate_topic_candidate(cfg, "calc_does_not_exist")

    assert result["created"] is False
    assert result["reason"] == "calculator_not_found"
    assert result["topic"] is None


# ── Test C: 기존 blog article 존재 ───────────────────────────────────

def test_c_existing_blog_article_blocks_creation(tmp_path):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg)
    _seed_blog_article(cfg, calculator_id, slug="freelancer-tax-3p3")

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is False
    assert result["reason"] == "blog_article_exists"
    assert result["topic"] is None
    assert tp.list_topics(cfg) == []


# ── Test D: 동일 calculator에 이미 활성 Topic 존재 ───────────────────

def test_d_active_topic_for_same_calculator_blocks_creation(tmp_path):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg)
    tp.create_topic(cfg, slug="freelancer-tax-3p3", topic="기존 topic",
                     title="기존 제목", intent="howto", calculator_id=calculator_id)

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is False
    assert result["reason"] == "active_topic_exists"
    assert result["topic"] is None
    assert len(tp.list_topics(cfg)) == 1  # 새로 생성되지 않음


def test_d2_dead_end_status_for_same_calculator_does_not_block(tmp_path):
    """hold/duplicate/rejected/publish_failed처럼 이미 종료된 topic은 동일
    calculator_id의 재생성을 막지 않아야 한다(설계 감사 STEP7 — dead-end
    상태는 활성 상태가 아님)."""
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg)
    existing = tp.create_topic(cfg, slug="old-rejected-slug", topic="기존 topic",
                                title="기존 제목", intent="howto",
                                calculator_id=calculator_id)
    tp.transition_status(cfg, existing["topic_id"], "rejected", actor="t", reason="r")

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is True
    assert result["reason"] == ""


# ── Test E: slug 전역 중복(다른 calculator) ──────────────────────────

def test_e_slug_conflict_with_other_calculator_topic_blocks_creation(tmp_path):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg)
    other_calculator_id = "calc_other_999"
    tp.create_topic(cfg, slug="freelancer-tax-3p3", topic="다른 calculator의 topic",
                     title="다른 제목", intent="howto",
                     calculator_id=other_calculator_id)

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is False
    assert result["reason"] == "slug_conflict"
    assert result["topic"] is None
    assert len(tp.list_topics(cfg)) == 1  # 기존 1건만 유지


# ── Test F: 동일 topic 문자열만으로는 별도로 차단하지 않음 ───────────

def test_f_no_standalone_topic_text_comparison_logic(tmp_path):
    """generate_topic_candidate()의 소스에 topic 문자열 유사도/일치 비교
    로직이 존재하지 않음을 확인한다(설계 감사 STEP7 — topic 문자열이 같다는
    이유만으로 차단하는 별도 로직을 만들지 않았다는 것을 검증)."""
    src = Path(ROOT / "modules" / "topic_candidate_generator.py").read_text(encoding="utf-8")
    assert 't.get("topic")' not in src
    assert "similar" not in src.lower()


# ── Test G: category 보존 ────────────────────────────────────────────

def test_g_calculator_category_preserved_as_is_no_mapping(tmp_path):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg, category="부동산/임대")

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["topic"]["category"] == "부동산/임대"  # mapping 없이 그대로


# ── Test H: 6개 후보의 deterministic intent ──────────────────────────

@pytest.mark.parametrize("slug,expected_intent,expected_category", [
    ("freelancer-tax-3p3", "calculator", "세금/정부혜택"),
    ("jeonse-vs-monthly", "calculator", "부동산/임대"),
    ("annual-leave-remaining", "howto", "노동/고용법"),
    ("military-discharge-date", "howto", "병역/공무"),
    ("real-estate-brokerage-fee", "calculator", "부동산/임대"),
    ("자동차_취등록세_계산기", "calculator", "세금"),
])
def test_h_six_candidates_deterministic_intent_and_category(
    tmp_path, slug, expected_intent, expected_category
):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg, calculator_id=f"calc_{slug}",
                                      slug=slug, category=expected_category)

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is True
    assert result["topic"]["intent"] == expected_intent
    assert result["topic"]["category"] == expected_category


# ── Test I: deterministic(동일 입력 -> 동일 결과) ────────────────────

def test_i_deterministic_topic_title_for_same_calculator(tmp_path):
    cfg1 = {"_root": str(tmp_path), "SQLITE_PATH": "test_tcg_det_a.db", "DB_ADAPTER": "sqlite"}
    cfg2 = {"_root": str(tmp_path), "SQLITE_PATH": "test_tcg_det_b.db", "DB_ADAPTER": "sqlite"}
    calculator_id = _seed_calculator(cfg1)
    _seed_calculator(cfg2, calculator_id=calculator_id)

    r1 = tcg.generate_topic_candidate(cfg1, calculator_id)
    r2 = tcg.generate_topic_candidate(cfg2, calculator_id)

    assert r1["topic"]["topic"] == r2["topic"]["topic"]
    assert r1["topic"]["title"] == r2["topic"]["title"]
    assert r1["topic"]["intent"] == r2["topic"]["intent"]


# ── Test J: 공식 create_topic() 경유(직접 INSERT 없음) ───────────────

def test_j_uses_official_create_topic_api(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg)

    original_create_topic = tp.create_topic
    call_count = {"n": 0}

    def _spy_create_topic(*args, **kwargs):
        call_count["n"] += 1
        return original_create_topic(*args, **kwargs)

    monkeypatch.setattr(tcg.topic_pool, "create_topic", _spy_create_topic)

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is True
    assert call_count["n"] == 1
    # 공식 API를 거쳤으므로 status_history가 정상적으로 기록되어 있어야 한다
    assert len(result["topic"]["status_history"]) >= 1


# ── no_seed_mapping: seed 데이터가 없는 calculator ───────────────────

def test_no_seed_mapping_for_unknown_slug(tmp_path):
    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg, slug="unknown-slug-not-in-seed-table")

    result = tcg.generate_topic_candidate(cfg, calculator_id)

    assert result["created"] is False
    assert result["reason"] == "no_seed_mapping"


# ── invalid_input ─────────────────────────────────────────────────────

def test_invalid_input_empty_calculator_id(tmp_path):
    cfg = _cfg(tmp_path)

    result = tcg.generate_topic_candidate(cfg, "")

    assert result["created"] is False
    assert result["reason"] == "invalid_input"


# ── Golden10 보호 ─────────────────────────────────────────────────────

def test_golden10_unchanged_after_generator_use(tmp_path):
    import hashlib
    from content.blog import GOLDEN_10
    before = hashlib.sha256(repr(GOLDEN_10).encode()).hexdigest()

    cfg = _cfg(tmp_path)
    calculator_id = _seed_calculator(cfg)
    tcg.generate_topic_candidate(cfg, calculator_id)

    from content.blog import GOLDEN_10 as GOLDEN_10_AFTER
    after = hashlib.sha256(repr(GOLDEN_10_AFTER).encode()).hexdigest()
    assert before == after
    assert GOLDEN_10 is GOLDEN_10_AFTER
