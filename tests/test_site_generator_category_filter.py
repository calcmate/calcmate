# -*- coding: utf-8 -*-
"""tests/test_site_generator_category_filter.py

modules/site_generator.py의 통합 category 필터/검색 metadata 검증(STEP196).
계산기 registry / WP category / Golden10 원본 값은 이 테스트에서도 절대
수정하지 않으며, 실제 프로젝트 DB(data/blog_auto.db)는 건드리지 않는다 —
get_db_adapter/get_blog_article_storage_adapter를 tmp_path 위의 임시
SQLite로 monkeypatch해 완전히 격리한다(test_site_generator_blog_merge.py와
동일한 격리 패턴).
"""
import copy
import os
import sqlite3
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.db.sqlite_adapter import SQLiteAdapter
import modules.site_generator as sg
import modules.registry_loader as rl
from modules.app_generator import _registry
from modules.registry_loader import load_registry_v3
from content.blog import GOLDEN_10


# ── normalize_category() 단위 테스트 ────────────────────────────────

def test_normalize_category_known_mappings():
    cases = {
        "노무/급여": "labor_pay",
        "노동/고용법": "labor_pay",
        "고용/보험": "employment_insurance",
        "노무/급여/보험": "employment_insurance",
        "세금/정부혜택": "tax_benefit",
        "세금": "tax_benefit",
        "부동산/임대": "real_estate",
        "병역/공무": "military_service",
        "건강/피트니스": "health",
        "건강": "health",
    }
    for raw, expected_key in cases.items():
        key, label = sg.normalize_category(raw)
        assert key == expected_key, f"{raw!r} -> {key!r} (expected {expected_key!r})"
        assert label == sg._CATEGORY_LABELS[expected_key]


def test_normalize_category_unknown_falls_back_to_other():
    key, label = sg.normalize_category("존재하지않는카테고리")
    assert key == "other"
    assert label == "기타"


def test_normalize_category_empty_or_none_falls_back_to_other():
    assert sg.normalize_category("")[0] == "other"
    assert sg.normalize_category(None)[0] == "other"


# ── registry 14개 계산기 category 커버리지 ───────────────────────────

def test_all_14_calculators_have_resolvable_category_key():
    reg = _registry()
    v3 = load_registry_v3()
    assert len(v3) == 15  # loan-repayment-calculator 추가(bef2461, 2026-09-29) — 14 → 15
    for slug, entry in v3.items():
        calc = reg.get(slug)
        assert calc, f"registry에 {slug} 없음"
        raw_cat = entry.get("category", calc.get("category", ""))
        key, label = sg.normalize_category(raw_cat)
        assert key in sg._CATEGORY_FILTER_ORDER, f"{slug}: {raw_cat!r} -> {key!r} (알 수 없는 key)"


# ── 격리된 DB로 Golden10 + BMI 가이드 연결 검증 ───────────────────────

def _seed_calculators_and_articles(tmp_path):
    """calculators 테이블(가이드 연결용 8건 + 카드 fixture 6건) + blog_articles 테이블(Golden10 10건
    + BMI 1건)을 실제 프로덕션 스키마와 동일한 최소 필드로 임시 DB에 재현한다(운영 DB와 무관)."""
    db_path = str(tmp_path / "test_category_filter.db")
    adapter = SQLiteAdapter({"SQLITE_PATH": "test_category_filter.db", "_root": str(tmp_path)})

    adapter.insert("calculators", {
        "id": "calc_bmi_0001", "slug": "bmi-calculator", "name": "BMI(체질량지수) 계산기",
        "category": "건강/피트니스", "calculator_type": "standard", "status": "active",
        "version": "1", "site_id": "calcmate",
    })

    golden_calc_ids = {
        "severance-pay": "calc_20260805121653_0065",
        "weekly-holiday-allowance": "calc_20260806100007_18a9",
        "unemployment-benefit": "calc_20260805121656_f443",
        "four-insurances": "calc_20260805121657_98d3",
        "annual-leave-allowance": "calc_20260805121654_01c3",
        "육아휴직_급여_계산기": "calc_20260806223828_6152",
        "연말정산_환급액_계산기": "calc_20260806223827_a5d9",
    }
    golden_categories = {
        "calc_20260805121653_0065": "노무/급여",
        "calc_20260806100007_18a9": "노무/급여",
        "calc_20260805121656_f443": "고용/보험",
        "calc_20260805121657_98d3": "고용/보험",
        "calc_20260805121654_01c3": "노무/급여",
        "calc_20260806223828_6152": "노무/급여/보험",
        "calc_20260806223827_a5d9": "세금/정부혜택",
    }
    for calc_id, category in golden_categories.items():
        adapter.insert("calculators", {
            "id": calc_id, "slug": f"slug-for-{calc_id}", "name": f"계산기-{calc_id}",
            "category": category, "calculator_type": "standard", "status": "active",
            "version": "1", "site_id": "calcmate",
        })

    # 카드 fixture 보강 — 노출 3행 + 제외 확인 3행(글 slug/calculator_id와 겹치지 않음)
    for calc_id, slug, category, status in (
        ("calc_fixture_realty",       "fixture-realty-calc",    "부동산/임대", "active"),
        ("calc_fixture_military",     "fixture-military-calc",  "병역/공무",   "active"),
        ("calc_fixture_loan",         "fixture-loan-calc",      "금융/대출",   "active"),
        ("calc_fixture_hold",         _FIXTURE_HOLD,            "노무/급여",   "active"),
        ("calc_fixture_inactive",     _FIXTURE_INACTIVE,        "노무/급여",   "inactive"),
        ("calc_fixture_unregistered", _FIXTURE_UNREGISTERED,    "노무/급여",   "active"),
    ):
        adapter.insert("calculators", {
            "id": calc_id, "slug": slug, "name": f"계산기-{slug}", "category": category,
            "calculator_type": "standard", "status": status, "version": "1", "site_id": "calcmate",
        })

    article_rows = [
        ("severance-pay", golden_calc_ids["severance-pay"]),
        ("weekly-holiday-allowance", golden_calc_ids["weekly-holiday-allowance"]),
        ("unemployment-benefit", golden_calc_ids["unemployment-benefit"]),
        ("four-insurances", golden_calc_ids["four-insurances"]),
        ("annual-leave-allowance", golden_calc_ids["annual-leave-allowance"]),
        ("severance-pay-documents", golden_calc_ids["severance-pay"]),
        ("육아휴직_급여_계산기", golden_calc_ids["육아휴직_급여_계산기"]),
        ("연말정산_환급액_계산기", golden_calc_ids["연말정산_환급액_계산기"]),
        ("unemployment-benefit-howto", golden_calc_ids["unemployment-benefit"]),
        ("four-insurances-documents", golden_calc_ids["four-insurances"]),
        ("bmi-calculator", None),  # calculator_id 없음 — slug 매칭으로만 연결돼야 함
    ]
    for i, (slug, calc_id) in enumerate(article_rows):
        adapter.insert("blog_articles", {
            "article_id": f"blog_test_{i}", "slug": slug, "title": f"제목-{slug}",
            "content": "<p>본문</p>", "calculator_id": calc_id, "intent": "howto",
            "content_source": "golden10" if calc_id else "wordpress_auto",
            "status": "publish", "wp_post_id": str(500 + i), "wp_status": "publish",
            "wp_permalink": f"https://blog.genon.app/{slug}/",
            "canonical_url": f"https://calcmate.kr/blog/{slug}/",
            "seo_title": None, "meta_description": f"설명-{slug}",
            "published_at": "2026-09-12T00:00:00", "created_at": "2026-09-12T00:00:00",
            "updated_at": "2026-09-12T00:00:00", "last_synced_at": "2026-09-12T00:00:00",
            "sync_status": "synced", "sync_error": None,
        })
    return db_path


def _patched_adapters(tmp_path):
    def fake_get_db_adapter(_cfg):
        return SQLiteAdapter({"SQLITE_PATH": "test_category_filter.db", "_root": str(tmp_path)})
    def fake_get_blog_article_storage_adapter(_cfg):
        return SQLiteAdapter({"SQLITE_PATH": "test_category_filter.db", "_root": str(tmp_path)})
    return (
        mock.patch("adapters.db.factory.get_db_adapter", side_effect=fake_get_db_adapter),
        mock.patch("adapters.db.factory.get_blog_article_storage_adapter",
                   side_effect=fake_get_blog_article_storage_adapter),
    )


# ── 격리 registry fixture(대안 B) — 운영 docs/registry*·운영 DB와 무관한 테스트 전용 입력 ──
# 카드 노출 조건(generate_index): reg에 있음 ∧ v3에 있음 ∧ v3.status≠HOLD ∧ DB status=="active"
_FIXTURE_VISIBLE = [   # (slug, category, display_order) — 4조건 모두 충족 → 계산기 카드 11개
    ("bmi-calculator",                    "건강/피트니스",  1),
    ("slug-for-calc_20260805121653_0065", "노무/급여",      2),
    ("slug-for-calc_20260806100007_18a9", "노무/급여",      3),
    ("slug-for-calc_20260805121656_f443", "고용/보험",      4),
    ("slug-for-calc_20260805121657_98d3", "고용/보험",      5),
    ("slug-for-calc_20260805121654_01c3", "노무/급여",      6),
    ("slug-for-calc_20260806223828_6152", "노무/급여/보험", 7),
    ("slug-for-calc_20260806223827_a5d9", "세금/정부혜택",  8),
    ("fixture-realty-calc",               "부동산/임대",    9),
    ("fixture-military-calc",             "병역/공무",     10),
    ("fixture-loan-calc",                 "금융/대출",     11),   # 매핑 없음 → other
]
_FIXTURE_HOLD = "fixture-hold-calc"                  # v3.status=HOLD만 위반
_FIXTURE_INACTIVE = "fixture-inactive-calc"          # DB status=inactive만 위반
_FIXTURE_UNREGISTERED = "fixture-unregistered-calc"  # legacy registry 누락만 위반
_FIXTURE_EXCLUDED = (_FIXTURE_HOLD, _FIXTURE_INACTIVE, _FIXTURE_UNREGISTERED)

FIXTURE_REG = {s: {"name": f"계산기-{s}", "category": c} for s, c, _ in _FIXTURE_VISIBLE}
FIXTURE_REG.update({s: {"name": f"계산기-{s}", "category": "노무/급여"}
                    for s in (_FIXTURE_HOLD, _FIXTURE_INACTIVE)})
FIXTURE_V3 = {s: {"category": c, "display_order": o, "card_desc": f"desc-{s}", "status": "READY"}
              for s, c, o in _FIXTURE_VISIBLE}
FIXTURE_V3.update({
    _FIXTURE_HOLD:         {"category": "노무/급여", "display_order": 12, "card_desc": "x", "status": "HOLD"},
    _FIXTURE_INACTIVE:     {"category": "노무/급여", "display_order": 13, "card_desc": "x", "status": "READY"},
    _FIXTURE_UNREGISTERED: {"category": "노무/급여", "display_order": 14, "card_desc": "x", "status": "READY"},
})


def _patched_registry():
    """registry 로더 2개를 테스트별 deepcopy fixture로 대체. 운영 registry YAML 읽기(_read_yaml)는 즉시 실패."""
    return (
        mock.patch("modules.registry_loader.load_registry", return_value=copy.deepcopy(FIXTURE_REG)),
        mock.patch("modules.registry_loader.load_registry_v3", return_value=copy.deepcopy(FIXTURE_V3)),
        mock.patch("modules.registry_loader._read_yaml",
                   side_effect=AssertionError("격리 테스트에서 운영 registry YAML 읽기 금지")),
    )


_REPO_DATA_DIR = (Path(__file__).resolve().parent.parent / "data").resolve()   # conftest._DATA_DIR과 같은 기준


def _sqlite_target(args, kwargs) -> str:
    """sqlite3.connect(database, ..., uri=...)의 대상 경로 — positional/keyword, bytes/PathLike, 'file:…?…' URI."""
    database = args[0] if args else kwargs.get("database")
    target = os.fsdecode(database) if database is not None else ""
    uri = kwargs.get("uri", args[7] if len(args) > 7 else False)
    if uri and target.startswith("file:"):
        target = target[len("file:"):].split("?", 1)[0]
    return target


@pytest.fixture(autouse=True)
def _sqlite_isolation_guard(_block_production_access, monkeypatch, tmp_path):
    """이 파일의 모든 테스트: conftest 운영 차단(_guarded_sqlite_connect)이 설치된 뒤 그 위를 감싼다.
    tmp_path 밖·운영 data/ 경로 SQLite 연결은 연결 전에 거부·기록하고 teardown에서 0건을 강제한다
    (conftest는 운영 DB 읽기 전용 연결을 허용하므로 이 감시가 없으면 운영 데이터 의존이 조용히 통과한다)."""
    real = sqlite3.connect
    tmp_root = Path(tmp_path).resolve()
    state = {"seen": [], "violations": []}

    def _connect(*args, **kwargs):
        target = _sqlite_target(args, kwargs)
        state["seen"].append(target)
        if target not in ("", ":memory:"):
            resolved = Path(target).resolve()
            if (resolved == _REPO_DATA_DIR or _REPO_DATA_DIR in resolved.parents
                    or not resolved.is_relative_to(tmp_root)):
                state["violations"].append(str(resolved))
                raise AssertionError(f"격리 테스트에서 tmp_path 밖 SQLite 연결 차단: {resolved}")
        return real(*args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", _connect)
    yield state
    assert state["violations"] == [], state["violations"]


def test_guide_calculator_links_resolves_golden10_via_calculator_id(tmp_path):
    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    with p1, p2:
        links = sg._guide_calculator_links({})

    for gc in GOLDEN_10:
        assert gc.slug in links, f"Golden10 {gc.slug}가 calculator_id로 연결되지 않음"


def test_guide_calculator_links_resolves_bmi_via_slug_match(tmp_path):
    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    with p1, p2:
        links = sg._guide_calculator_links({})

    assert links["bmi-calculator"]["calculator_slug"] == "bmi-calculator"
    key, _label = sg.normalize_category(links["bmi-calculator"]["category"])
    assert key == "health"


# 글 slug → (calculator_slug, category). seed(_seed_calculators_and_articles)에서 손으로 대조한 11건.
_EXPECTED_GUIDE_LINKS = {
    "severance-pay": ("slug-for-calc_20260805121653_0065", "노무/급여"),
    "weekly-holiday-allowance": ("slug-for-calc_20260806100007_18a9", "노무/급여"),
    "unemployment-benefit": ("slug-for-calc_20260805121656_f443", "고용/보험"),
    "four-insurances": ("slug-for-calc_20260805121657_98d3", "고용/보험"),
    "annual-leave-allowance": ("slug-for-calc_20260805121654_01c3", "노무/급여"),
    "severance-pay-documents": ("slug-for-calc_20260805121653_0065", "노무/급여"),
    "육아휴직_급여_계산기": ("slug-for-calc_20260806223828_6152", "노무/급여/보험"),
    "연말정산_환급액_계산기": ("slug-for-calc_20260806223827_a5d9", "세금/정부혜택"),
    "unemployment-benefit-howto": ("slug-for-calc_20260805121656_f443", "고용/보험"),
    "four-insurances-documents": ("slug-for-calc_20260805121657_98d3", "고용/보험"),
    "bmi-calculator": ("bmi-calculator", "건강/피트니스"),
}


def test_guide_links_full_mapping_unchanged(tmp_path):
    """가이드 연결은 calculators의 id/slug/category만 쓴다(status 무관) — 11건 전체 매핑 고정."""
    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    with p1, p2:
        links = sg._guide_calculator_links({})
    assert {k: (v["calculator_slug"], v["category"]) for k, v in links.items()} == _EXPECTED_GUIDE_LINKS


def test_generate_index_all_11_guides_have_category_key(tmp_path, _sqlite_isolation_guard):
    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    r1, r2, r3 = _patched_registry()
    cache_before, reg_cache_before = rl._cache, rl._reg_cache
    n_seed = len(_sqlite_isolation_guard["seen"])
    with p1, p2, r1, r2, r3:
        assert rl.load_registry() == FIXTURE_REG and rl.load_registry_v3() == FIXTURE_V3
        assert _registry() == FIXTURE_REG          # app_generator._registry 경로도 fixture를 받는다
        html = sg.generate_index({"SITE_URL": "https://calcmate.kr", "DB_ADAPTER": "sqlite"})
    assert rl._cache is cache_before and rl._reg_cache is reg_cache_before   # 운영 registry 캐시 객체 불변
    assert _sqlite_isolation_guard["violations"] == []
    assert len(_sqlite_isolation_guard["seen"]) > n_seed, "generate_index가 tmp SQLite를 한 번도 열지 않음"

    assert html.count('data-content-type="calculator"') == 11  # fixture _FIXTURE_VISIBLE 11개(운영 계산기 수와 무관)
    assert html.count('data-content-type="guide"') == 11
    assert html.count('data-category-key="') == 22  # fixture 계산기 11 + 가이드 11


def test_generate_index_category_key_distribution_matches_expected(tmp_path):
    import re
    from collections import Counter

    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    r1, r2, r3 = _patched_registry()
    with p1, p2, r1, r2, r3:
        html = sg.generate_index({"SITE_URL": "https://calcmate.kr", "DB_ADAPTER": "sqlite"})

    keys = re.findall(r'data-category-key="([^"]*)"', html)
    dist = Counter(keys)
    # fixture 손계산: 계산기(labor 3·emp 3·tax 1·health 1·realty 1·military 1·other 1) + 가이드(labor 4·emp 5·tax 1·health 1)
    assert dist == Counter({
        "labor_pay": 7,
        "employment_insurance": 8,
        "tax_benefit": 2,
        "real_estate": 1,
        "health": 2,
        "military_service": 1,
        "other": 1,  # fixture-loan-calc('금융/대출', 매핑 없음 → 기타 버킷)
    })
    assert sum(dist.values()) == 22


def test_generate_index_search_and_filter_metadata_present(tmp_path):
    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    r1, r2, r3 = _patched_registry()
    with p1, p2, r1, r2, r3:
        html = sg.generate_index({"SITE_URL": "https://calcmate.kr", "DB_ADAPTER": "sqlite"})

    assert 'id="cm-search-input"' in html
    assert 'id="cm-filter-empty"' in html
    assert 'data-filter-category="all"' in html
    for key in sg._CATEGORY_FILTER_ORDER:
        assert f'data-filter-category="{key}"' in html
    assert 'data-search-text="' in html
    assert 'data-category-raw="' in html


def test_generate_index_preserves_step192_hero_and_meta(tmp_path):
    """STEP192에서 확정한 H1/title/description/모바일 GNB가 STEP196 구현으로
    깨지지 않았는지 재확인한다."""
    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    r1, r2, r3 = _patched_registry()
    with p1, p2, r1, r2, r3:
        html = sg.generate_index({"SITE_URL": "https://calcmate.kr", "DB_ADAPTER": "sqlite"})

    assert '<h1 class="cm-hero-logo">CalcMate — 실생활 계산기 모음</h1>' in html
    assert html.count("<h1") == 1
    assert "<title>CalcMate — 실생활 계산기 모음</title>" in html
    assert '.cm-nav-links a:not(:first-child){display:none}' in sg._SITE_CSS


def test_generate_index_excludes_hold_inactive_unregistered(tmp_path):
    """각 제외 fixture는 조건 하나만 어긋난다 — 노출 11개는 모두 있고 제외 3개는 하나도 없다."""
    _seed_calculators_and_articles(tmp_path)
    p1, p2 = _patched_adapters(tmp_path)
    r1, r2, r3 = _patched_registry()
    with p1, p2, r1, r2, r3:
        html = sg.generate_index({"SITE_URL": "https://calcmate.kr", "DB_ADAPTER": "sqlite"})
    for slug, _cat, _order in _FIXTURE_VISIBLE:
        assert f'href="https://calcmate.kr/{slug}/"' in html, slug   # 실제 형식: site_generator.py:435
    for slug in _FIXTURE_EXCLUDED:
        assert f'href="https://calcmate.kr/{slug}/"' not in html, slug


def test_guide_calculator_links_returns_empty_on_db_error():
    """DB 접근 실패 시 메인 페이지 생성이 죽지 않고 빈 dict로 안전하게 degrade."""
    def failing_get_db_adapter(_cfg):
        raise RuntimeError("db unavailable")

    with mock.patch("adapters.db.factory.get_db_adapter", side_effect=failing_get_db_adapter):
        links = sg._guide_calculator_links({})
    assert links == {}
