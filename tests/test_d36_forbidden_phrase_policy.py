# -*- coding: utf-8 -*-
"""D36(2026-12-13): Step 10 금칙 문구 정책.

- 비법정 계산기(legal_refs 없음 + 카테고리가 CRITICAL_CATEGORIES 아님) 미등록 = PASS
- 카테고리 없음·법정 카테고리·legal_refs 있음 + 미등록 = 기존대로 SKIP(차단)
- 법정 계산기 4종(주휴수당·4대보험·연말정산·육아휴직)에 금칙 문구가 등록돼 있다
"""
import pytest

import modules.registry_loader as RL
import modules.review_center as RC


@pytest.fixture
def empty_registry(monkeypatch):
    state = {"v3": {}}
    monkeypatch.setattr(RL, "load_registry", lambda *a, **k: {})
    monkeypatch.setattr(RL, "load_registry_v3", lambda *a, **k: state["v3"])
    monkeypatch.setattr(RL, "load_legal_master", lambda *a, **k: {})
    return state


def _check(category=None, slug="d36-x"):
    calc = {"slug": slug}
    if category is not None:
        calc["category"] = category
    return RC._faq_forbidden_phrase_check(calc, "<html>본문</html>")


@pytest.mark.parametrize("category", ["건강/피트니스", "부동산/임대", "금융/대출"])
def test_non_statutory_unregistered_passes(empty_registry, category):
    (passed, skipped), detail = _check(category)
    assert (passed, skipped) == (True, False)
    assert "비법정" in detail


@pytest.mark.parametrize("category", [None, "", "  "])
def test_missing_category_is_fail_closed_skip(empty_registry, category):
    assert _check(category)[0] == (False, True)


@pytest.mark.parametrize("category", sorted(RC.CRITICAL_CATEGORIES))
def test_statutory_category_unregistered_still_skips(empty_registry, category):
    assert _check(category)[0] == (False, True)


def test_legal_refs_without_phrases_still_skips(empty_registry):
    empty_registry["v3"] = {"d36-x": {"legal_refs": ["some_act_1"]}}
    assert _check("부동산/임대")[0] == (False, True)


def test_non_statutory_with_registered_phrase_is_still_checked(monkeypatch):
    monkeypatch.setattr(RL, "load_registry", lambda *a, **k: {"d36-x": {"forbidden_phrases": ["금지문구"]}})
    monkeypatch.setattr(RL, "load_registry_v3", lambda *a, **k: {})
    monkeypatch.setattr(RL, "load_legal_master", lambda *a, **k: {})
    calc = {"slug": "d36-x", "category": "건강/피트니스"}
    assert RC._faq_forbidden_phrase_check(calc, "<p>금지문구</p>")[0] == (False, False)
    assert RC._faq_forbidden_phrase_check(calc, "<p>정상</p>")[0] == (True, False)


@pytest.mark.parametrize("slug", ["weekly-holiday-allowance", "four-insurances",
                                  "연말정산_환급액_계산기", "육아휴직_급여_계산기"])
def test_statutory_calculators_have_registered_phrases(slug):
    RL.load_registry(force=True)
    phrases = (RL.load_registry().get(slug) or {}).get("forbidden_phrases") or []
    assert phrases and all(isinstance(p, str) and p.strip() for p in phrases), slug
