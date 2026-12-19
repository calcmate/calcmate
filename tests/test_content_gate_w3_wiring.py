# -*- coding: utf-8 -*-
"""tests/test_content_gate_w3_wiring.py — CQ24-D3 W3 관찰 모드 연결 테스트.

LLM·DB·네트워크 호출 없음(생성 함수·저장소는 가짜로 대체). 검증 범위:
- full·body·AI 리뷰어 재작성 경로에 example_context·slug가 전달된다.
- build_example_context 예외는 생성 실패로 처리된다(예외를 삼켜 진행하지 않음).
- 관찰 결과(content_verdict)는 반환에만 붙고, 저장 판단·DB payload는 바뀌지 않는다.
- 기존 호출 형태(auto_review_and_fix(cfg, gen), example_context 없는 auto_generate_all)는 그대로 동작한다.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CALC = {"id": "calc_w3", "slug": "w3-slug", "name": "W3 계산기", "status": "active"}
OTHER = {"id": "calc_o", "slug": "other-w3", "name": "다른 W3", "status": "active"}
SEO = {"seo_title": "W3 계산기 안내", "seo_description": "W3 계산기를 계산하는 방법"}
FAQ = [{"question": "W3 계산기는 어떻게 쓰나요?", "answer": "값을 입력하면 됩니다"}]
ARTICLE = "<h1>W3 계산기</h1>" + "<p>W3 계산기 사용법을 설명합니다.</p>" * 30
CTX = {"verified_examples": [{"inputs": {"principal": 12_000_000, "annual_rate": 0, "term_years": 1},
                              "result": {"monthly_payment": 1_000_000}}], "facts": []}


class _Repo:
    def __init__(self):
        self.calls = []

    def get_by_slug(self, slug):
        return dict(CALC) if slug == CALC["slug"] else (dict(OTHER) if slug == OTHER["slug"] else None)

    def get_all(self):
        return [dict(CALC), dict(OTHER)]

    def update_generated(self, cid, data):
        self.calls.append((cid, dict(data)))


@pytest.fixture
def svc(monkeypatch):
    import api.services.calculator_service as s
    repo = _Repo()
    monkeypatch.setattr(s, "_repo_and_cfg", lambda: (repo, {}))
    monkeypatch.setattr(s, "_registry", lambda: {CALC["slug"]: {}, OTHER["slug"]: {}})
    monkeypatch.setattr("content.blog.is_golden10", lambda slug: False)
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.law_ssot.get_ssot_prompt_block", lambda slug: "")
    monkeypatch.setattr("modules.content_integrity.build_content_tracking_fields",
                        lambda article, slug, source: {"content_source": source})
    s._w3_repo = repo
    return s


def _gen(status="AUTO_APPROVED", verdict=None):
    g = {"seo_title": SEO["seo_title"], "seo_description": SEO["seo_description"],
         "seo_desc": SEO["seo_description"], "faq": json.dumps(FAQ, ensure_ascii=False),
         "article_content": ARTICLE, "image_prompt_thumbnail": "W3 계산기 아이콘", "image_prompt_body": "W3 장면",
         "review_status": status, "review_score": 90, "review_reason": "ok", "review_attempts": 0,
         "reviewed_at": "2026-01-01T00:00:00", "_saved": False}
    if verdict is not None:
        g["_content_verdict"] = verdict
    return g


# ── 전체 생성(full) ──

def test_full_passes_example_context_and_attaches_verdict(svc, monkeypatch):
    seen = {}
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)

    def _fake(cfg, calc, save, auto_review, example_context=None):
        seen["ctx"] = example_context
        return _gen(verdict={"mode": "observe", "verdict": {"verdict": "INCOMPLETE"}})
    monkeypatch.setattr("content.calculator.writer.auto_generate_all", _fake)
    r = svc.generate_calculator_content_full(CALC["slug"])
    assert seen["ctx"] is CTX
    assert r["saved"] is True and len(svc._w3_repo.calls) == 1
    assert r["content_verdict"]["verdict"]["verdict"] == "INCOMPLETE"
    assert "_content_verdict" not in svc._w3_repo.calls[0][1]


def test_full_without_provider_keeps_legacy_call_shape(svc, monkeypatch):
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: None)
    monkeypatch.setattr("content.calculator.writer.auto_generate_all",
                        lambda cfg, calc, save, auto_review: _gen())   # 기존 4-인자 형태
    r = svc.generate_calculator_content_full(CALC["slug"])
    assert r["saved"] is True and r["content_verdict"] is None


@pytest.mark.parametrize("status, saved", [("AUTO_APPROVED", True), ("NEEDS_REVIEW", False)])
def test_full_save_decision_unchanged_by_verdict(svc, monkeypatch, status, saved):
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    bad = {"mode": "observe", "verdict": {"verdict": "REJECTED"}}
    monkeypatch.setattr("content.calculator.writer.auto_generate_all",
                        lambda cfg, calc, save, auto_review, example_context=None: _gen(status, verdict=bad))
    r = svc.generate_calculator_content_full(CALC["slug"])
    assert r["saved"] is saved
    assert r["content_verdict"] == bad


def test_full_example_context_exception_fails_generation(svc, monkeypatch):
    def _boom(calc):
        raise ValueError("unemployment-benefit benefit_amounts.daily_max이(가) 누락되었습니다")
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", _boom)
    called = []
    monkeypatch.setattr("content.calculator.writer.auto_generate_all", lambda *a, **k: called.append(1))
    r = svc.generate_calculator_content_full(CALC["slug"])
    assert r["ok"] is False and r["saved"] is False and "예시 데이터 생성 실패" in r["blocked_reason"]
    assert called == [] and svc._w3_repo.calls == []


# ── 본문 전용(body) ──

def test_body_passes_example_context_and_attaches_verdict(svc, monkeypatch):
    seen = {}
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)

    def _fake_article(cfg, calc, **kw):
        seen.update(kw)
        return ARTICLE
    monkeypatch.setattr("content.calculator.writer.generate_article", _fake_article)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    r = svc.generate_calculator_content_body(CALC["slug"])
    assert seen["example_context"] is CTX
    assert r["saved"] is True
    cv = r["content_verdict"]
    assert cv["mode"] == "observe" and cv["ssot_status"] == "NOT_REGISTERED"
    assert cv["verdict"]["verdict"] == "INCOMPLETE"


def test_body_legal_failure_still_blocks_save_as_before(svc, monkeypatch):
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: None)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current",
                        lambda article, slug: [{"gate": "G-LEGAL-CURRENT", "grade": "critical", "detail": "x"}])
    r = svc.generate_calculator_content_body(CALC["slug"])
    assert r["saved"] is False and svc._w3_repo.calls == []
    assert "content_verdict" in r


def test_body_example_context_exception_fails_generation(svc, monkeypatch):
    def _boom(calc):
        raise ValueError("min_wage_hourly 누락")
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", _boom)
    called = []
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: called.append(1))
    r = svc.generate_calculator_content_body(CALC["slug"])
    assert r["ok"] is False and "예시 데이터 생성 실패" in r["blocked_reason"] and called == []


# ── writer.auto_generate_all + 리뷰어 ──

@pytest.fixture
def writer_fakes(monkeypatch):
    import content.calculator.writer as W
    seen = {}
    monkeypatch.setattr(W, "_seo_pair", lambda cfg, calc: dict(SEO))
    monkeypatch.setattr(W, "generate_faq", lambda cfg, calc, example_context=None: list(FAQ))
    monkeypatch.setattr(W, "generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr(W, "_image_pair", lambda cfg, calc: {"thumbnail": "t", "body": "b"})
    monkeypatch.setattr("modules.law_ssot.get_ssot_prompt_block", lambda slug: "")
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    monkeypatch.setattr("modules.content_integrity.build_content_tracking_fields",
                        lambda article, slug, source: {"content_hash": "h"})
    monkeypatch.setattr("content.blog.is_golden10", lambda slug: False)
    # CQ-11 저장 차단 게이트는 이 파일의 검증 대상이 아니므로 통과 처리한다.
    monkeypatch.setattr("modules.review_center._content_example_engine_parity_check",
                        lambda calc, html="": (True, "skipped: test"))

    def _review(cfg, gen, max_rewrites=2, example_context=None):
        seen["ctx"] = example_context
        seen["slug"] = gen.get("slug")
        gen.update({"review_status": "AUTO_APPROVED", "review_score": 90, "review_reason": "ok",
                    "review_attempts": 0, "reviewed_at": "t"})
        return gen
    monkeypatch.setattr("modules.calculator_reviewer.auto_review_and_fix", _review)
    return W, seen


def test_writer_passes_context_and_slug_to_reviewer_and_attaches_verdict(writer_fakes):
    W, seen = writer_fakes
    r = W.auto_generate_all({}, dict(CALC), save=False, example_context=CTX)
    assert seen["ctx"] is CTX and seen["slug"] == CALC["slug"]
    assert r["_content_verdict"]["mode"] == "observe"
    assert r["_content_verdict"]["gates"][1]["gate_id"] == "G-CALC"


def test_writer_verdict_not_in_db_payload(writer_fakes, monkeypatch):
    W, _ = writer_fakes
    saved = []

    class _FakeRepo:
        def __init__(self, adapter):
            pass

        def update_generated(self, cid, data):
            saved.append(dict(data))
    monkeypatch.setattr("adapters.db.factory.get_db_adapter", lambda cfg: object())
    monkeypatch.setattr("repositories.calculator_repository.CalculatorRepository", _FakeRepo)
    r = W.auto_generate_all({}, dict(CALC), save=True, example_context=CTX)
    assert r["_saved"] is True and len(saved) == 1
    assert "_content_verdict" not in saved[0] and "_content_verdict" in r


def test_reviewer_rewrite_passes_context_and_slug(monkeypatch):
    import modules.calculator_reviewer as R
    seen = {}
    monkeypatch.setattr("modules.calculator_seo_generator._seo_pair", lambda cfg, calc: dict(SEO))

    def _faq(cfg, calc, example_context=None):
        seen["faq_ctx"] = example_context
        seen["faq_slug"] = calc.get("slug")
        return list(FAQ)

    def _article(cfg, calc, seo=None, faq=None, **kw):
        seen["art_ctx"] = kw.get("example_context")
        seen["art_slug"] = calc.get("slug")
        return ARTICLE
    monkeypatch.setattr("modules.calculator_faq_generator.generate_faq", _faq)
    monkeypatch.setattr("modules.calculator_content_generator.generate_article", _article)
    gen = R._rewrite({}, {"name": "W3", "slug": CALC["slug"], "id": CALC["id"]}, example_context=CTX)
    assert seen == {"faq_ctx": CTX, "faq_slug": CALC["slug"], "art_ctx": CTX, "art_slug": CALC["slug"]}
    assert gen["article_content"] == ARTICLE


def test_reviewer_legacy_two_arg_call_still_works(monkeypatch):
    import modules.calculator_reviewer as R
    monkeypatch.setattr(R, "review_calculator",
                        lambda cfg, gen: {"review_status": "PASS", "review_score": 95, "review_reason": "ok"})
    out = R.auto_review_and_fix({}, {"name": "W3"})
    assert out["review_status"] == "AUTO_APPROVED"


# ── 관찰 함수 자체 ──

LOAN_BODY = ("<h2>계산 예시</h2><p>대출원금이 1,000만원, 연이율이 5%, 대출기간이 3년인 경우 "
             "월 상환액은 약 29만원, 총상환액은 1,040만원, 총이자는 40만원이 됩니다.</p>")


def test_observation_loan_like_is_not_accepted(monkeypatch):
    import content.calculator.writer as W
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    obs = W.build_content_observation({"slug": "loan-repayment-calculator"}, LOAN_BODY, [], CTX)
    assert obs["ssot_status"] == "NOT_REGISTERED"
    assert [g["status"] for g in obs["gates"]] == ["NOT_CHECKED", "NOT_CHECKED"]
    assert obs["numscan"]["status"] == "HAS_UNVERIFIED"
    assert obs["verdict"]["verdict"] == "INCOMPLETE"


def test_observation_ssot_load_error(monkeypatch):
    import content.calculator.writer as W

    def _raise(slug):
        raise OSError("yaml")
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", _raise)
    obs = W.build_content_observation({"slug": "x"}, "<p>1회</p>", [], None)
    assert obs["ssot_status"] == "LOAD_ERROR" and obs["gates"][0]["status"] == "ERROR"
    assert obs["verdict"]["verdict"] == "REJECTED"


def test_observation_internal_error_does_not_raise(monkeypatch):
    import content.calculator.writer as W
    import modules.content_gate.numscan as NS
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})

    def _boom(*a, **k):
        raise RuntimeError("scan")
    monkeypatch.setattr(NS, "scan", _boom)
    obs = W.build_content_observation({"slug": "x"}, "<p>1</p>", [], None)
    assert obs["verdict"] is None and "RuntimeError" in obs["error"]


# ── 패키지 F: 패키지 A 이후 W3 회귀 보강 (테스트 전용, 소스 변경 없음) ──

ARTICLE_REWRITTEN = "<h1>W3 계산기</h1>" + "<p>W3 계산기 재작성 본문입니다. 수수료는 10,000원입니다.</p>" * 30
FAQ_REWRITTEN = [{"question": "재작성된 질문인가요?", "answer": "네, 최대 5회까지 다시 계산합니다"}]

# 저장 판단과 무관해야 하는 관찰 결과 형태: 없음 / ACCEPTED / REJECTED / 관찰 내부 오류
_OBS_VARIANTS = {
    "none": None,
    "accepted": {"mode": "observe", "verdict": {"verdict": "ACCEPTED"}},
    "rejected": {"mode": "observe", "verdict": {"verdict": "REJECTED"}},
    "error": {"mode": "observe", "slug": CALC["slug"], "error": "RuntimeError: scan", "verdict": None},
}
_VERDICT_KEYS = {"content_verdict", "_content_verdict"}


@pytest.fixture
def fake_db(monkeypatch):
    """writer.auto_generate_all(save=True)의 저장소를 메모리 가짜로 대체(운영 DB 접근 없음)."""
    saved = []

    class _FakeRepo:
        def __init__(self, adapter):
            pass

        def update_generated(self, cid, data):
            saved.append(dict(data))
    monkeypatch.setattr("adapters.db.factory.get_db_adapter", lambda cfg: object())
    monkeypatch.setattr("repositories.calculator_repository.CalculatorRepository", _FakeRepo)
    return saved


def test_f01_w3_modules_load_and_policy_wiring_after_package_a():
    """F-01: GATE_VERSION·current_policy_fingerprint 추가 후에도 W3 경로 모듈이 로드되고 연결이 유지된다."""
    import importlib
    from modules.content_gate import fingerprint as FP, numscan as NS, verdict as V
    mods = {n: importlib.import_module(n) for n in
            ("content.calculator.writer", "api.services.calculator_service", "modules.calculator_reviewer")}
    assert callable(mods["content.calculator.writer"].build_content_observation)
    assert callable(mods["content.calculator.writer"].auto_generate_all)
    assert callable(mods["api.services.calculator_service"].generate_calculator_content_full)
    assert callable(mods["api.services.calculator_service"].generate_calculator_content_body)
    assert callable(mods["modules.calculator_reviewer"].auto_review_and_fix)
    assert V.GATE_VERSION == "content-gate@3"   # 패키지 B(P-1)로 @1 → @2, IC-1로 @2 → @3
    pf = V.current_policy_fingerprint(numscan_version=NS.NUMSCAN_VERSION, tolerance_policy_ref=None,
                                      skip_policy_refs=[], required_gates_set=[V.G_LEGAL, V.G_CALC])
    assert FP.is_sha256(pf)


@pytest.mark.parametrize("obs", list(_OBS_VARIANTS))
@pytest.mark.parametrize("qa_ok", [True, False])
@pytest.mark.parametrize("status", ["AUTO_APPROVED", "AUTO_REWRITTEN", "NEEDS_REVIEW"])
def test_f02_full_save_decision_matrix_independent_of_observation(svc, monkeypatch, status, qa_ok, obs):
    """F-02: full 경로 저장 여부는 QA·review_status만으로 정해지고 관찰 결과(형태·판정·오류)와 무관하다."""
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.auto_generate_all",
                        lambda cfg, calc, save, auto_review, example_context=None:
                        _gen(status, verdict=_OBS_VARIANTS[obs]))
    if not qa_ok:
        monkeypatch.setattr("modules.content_qa.run_generation_qa",
                            lambda calc, **kw: (False, [{"gate": "QA", "detail": "강제 실패"}]))
    r = svc.generate_calculator_content_full(CALC["slug"])
    expected = qa_ok and status in ("AUTO_APPROVED", "AUTO_REWRITTEN")
    assert r["saved"] is expected
    assert len(svc._w3_repo.calls) == (1 if expected else 0)
    assert r["content_verdict"] == _OBS_VARIANTS[obs]
    if expected:
        assert not (_VERDICT_KEYS & set(svc._w3_repo.calls[0][1]))   # F-04


@pytest.mark.parametrize("obs", list(_OBS_VARIANTS))
@pytest.mark.parametrize("legal_fail", [False, True])
def test_f02_body_save_decision_independent_of_observation(svc, monkeypatch, legal_fail, obs):
    """F-02: body 경로 저장 여부는 QA+G-LEGAL 결과만으로 정해지고 관찰 결과와 무관하다."""
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr("content.calculator.writer.build_content_observation", lambda *a, **kw: _OBS_VARIANTS[obs])
    fails = [{"gate": "G-LEGAL-CURRENT", "grade": "critical", "detail": "x"}] if legal_fail else []
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: fails)
    r = svc.generate_calculator_content_body(CALC["slug"])
    assert r["saved"] is (not legal_fail)
    assert len(svc._w3_repo.calls) == (0 if legal_fail else 1)
    assert r["content_verdict"] == _OBS_VARIANTS[obs]


@pytest.mark.parametrize("target", ["modules.content_gate.numscan.scan",
                                    "modules.content_gate.verdict.final_verdict",
                                    "modules.content_gate.fingerprint.content_hash"])
def test_f03_body_observation_internal_exception_isolated(svc, monkeypatch, target):
    """F-03: 실제 관찰 함수 내부 예외는 error로만 남고 body 저장은 그대로 진행된다."""
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])

    def _boom(*a, **k):
        raise RuntimeError("observe-boom")
    monkeypatch.setattr(target, _boom)
    r = svc.generate_calculator_content_body(CALC["slug"])
    assert r["saved"] is True and len(svc._w3_repo.calls) == 1
    cv = r["content_verdict"]
    assert cv["verdict"] is None and "RuntimeError" in cv["error"]


def test_f03_writer_observation_exception_leaves_saved_payload_identical(writer_fakes, fake_db, monkeypatch):
    """F-03·F-04: writer 저장 payload는 관찰 성공/실패와 관계없이 동일하고 판정 키를 담지 않는다."""
    W, _ = writer_fakes
    normal = W.auto_generate_all({}, dict(CALC), save=True, example_context=CTX)
    assert normal["_content_verdict"]["mode"] == "observe" and normal["_content_verdict"]["verdict"] is not None

    def _boom(*a, **k):
        raise RuntimeError("scan")
    monkeypatch.setattr("modules.content_gate.numscan.scan", _boom)
    broken = W.auto_generate_all({}, dict(CALC), save=True, example_context=CTX)
    assert broken["_content_verdict"]["verdict"] is None and "RuntimeError" in broken["_content_verdict"]["error"]
    assert normal["_saved"] is True and broken["_saved"] is True and len(fake_db) == 2
    assert fake_db[0] == fake_db[1]
    assert not (_VERDICT_KEYS & set(fake_db[0]))


def test_f04_body_saved_payload_has_no_verdict_keys(svc, monkeypatch):
    """F-04: body 저장 payload에는 관찰 결과가 들어가지 않는다(반환에만 첨부)."""
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    r = svc.generate_calculator_content_body(CALC["slug"])
    assert r["saved"] is True and r["content_verdict"]["mode"] == "observe"
    payload = svc._w3_repo.calls[0][1]
    assert not (_VERDICT_KEYS & set(payload))
    assert payload["article_content"] == ARTICLE


def test_f05_observation_hashes_final_rewritten_content(monkeypatch, fake_db):
    """F-05: 리뷰어가 재작성하면 관찰의 content_hash·FAQ 스캔은 재작성 전이 아니라 최종본 기준이다."""
    import content.calculator.writer as W
    import modules.calculator_reviewer as R
    from modules.content_gate import fingerprint as FP
    monkeypatch.setattr(W, "_seo_pair", lambda cfg, calc: dict(SEO))
    monkeypatch.setattr(W, "generate_faq", lambda cfg, calc, example_context=None: list(FAQ))
    monkeypatch.setattr(W, "generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr(W, "_image_pair", lambda cfg, calc: {"thumbnail": "t", "body": "b"})
    monkeypatch.setattr("modules.law_ssot.get_ssot_prompt_block", lambda slug: "")
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    monkeypatch.setattr("modules.content_integrity.build_content_tracking_fields",
                        lambda article, slug, source: {"content_hash": "h"})
    monkeypatch.setattr("content.blog.is_golden10", lambda slug: False)
    # 실제 auto_review_and_fix/_rewrite를 쓰고, 채점·재작성 생성기만 가짜로 둔다: 1차 REWRITE → 재작성 → PASS
    monkeypatch.setattr("modules.review_center._content_example_engine_parity_check",
                        lambda calc, html="": (True, "skipped: test"))
    verdicts = iter(["REWRITE", "PASS"])
    monkeypatch.setattr(R, "review_calculator",
                        lambda cfg, gen: {"review_status": next(verdicts), "review_score": 85, "review_reason": "r"})
    monkeypatch.setattr("modules.calculator_seo_generator._seo_pair", lambda cfg, calc: dict(SEO))
    monkeypatch.setattr("modules.calculator_faq_generator.generate_faq",
                        lambda cfg, calc, example_context=None: list(FAQ_REWRITTEN))
    monkeypatch.setattr("modules.calculator_content_generator.generate_article",
                        lambda *a, **kw: ARTICLE_REWRITTEN)
    r = W.auto_generate_all({}, dict(CALC), save=True, example_context=CTX)
    assert r["review_status"] == "AUTO_REWRITTEN" and r["article_content"] == ARTICLE_REWRITTEN
    obs = r["_content_verdict"]
    assert obs["content_hash"] == FP.content_hash(ARTICLE_REWRITTEN)
    assert obs["content_hash"] != FP.content_hash(ARTICLE)
    # numscan의 raw는 수식어까지 포함한 일치 원문이다("최대 5회") — 재작성된 FAQ 답변이 스캔됐는지 확인
    assert ("faq[0].a", "최대 5회") in {(u["location"], u["raw"]) for u in obs["numscan"]["unverified"]}
    assert len(fake_db) == 1 and fake_db[0]["article_content"] == ARTICLE_REWRITTEN
    assert json.loads(fake_db[0]["faq"]) == FAQ_REWRITTEN


@pytest.mark.parametrize("db_faq, expect_error", [
    ("{not json", True),
    (json.dumps(FAQ, ensure_ascii=False), False),   # 대조군: 정상 JSON
])
def test_f06_body_db_faq_json_current_behavior(svc, monkeypatch, db_faq, expect_error):
    """F-06: body 경로에서 DB FAQ JSON이 깨지면 현행 관찰 결과는 G-NUMSCAN ERROR → REJECTED.
    관찰 판정일 뿐 저장 판단은 바뀌지 않는다(정책 변경 없이 현재 동작 고정)."""
    calc = dict(CALC, faq=db_faq)
    monkeypatch.setattr(svc._w3_repo, "get_by_slug", lambda slug: dict(calc) if slug == CALC["slug"] else None)
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda c: CTX)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    r = svc.generate_calculator_content_body(CALC["slug"])
    cv = r["content_verdict"]
    if expect_error:
        assert cv["numscan"]["status"] == "ERROR"
        assert cv["verdict"]["verdict"] == "REJECTED"
        assert "G-NUMSCAN:ERROR" in cv["verdict"]["reasons"]
    else:
        assert cv["numscan"]["status"] != "ERROR"
        assert cv["verdict"]["verdict"] != "REJECTED"
    assert r["saved"] is True and len(svc._w3_repo.calls) == 1
    assert "faq" not in svc._w3_repo.calls[0][1]   # body 경로는 FAQ를 저장하지 않는다


# ── 패키지 B: SSOT 단위별 숫자 근거 (writer._ssot_number_pool + build_content_observation) ──

def _pool(items):
    import content.calculator.writer as W
    return W._ssot_number_pool(items)


def _reasons(pool):
    return {(x["value"] if isinstance(x["value"], str) else repr(x["value"])): x["reason"] for x in pool["excluded"]}


def _observe(monkeypatch, items, body, faq=None, ctx=None):
    """SSOT items만 가짜로 주입해 실제 관찰 함수를 실행한다(G-LEGAL 검사기는 빈 결과로 고정)."""
    import content.calculator.writer as W
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {"content_ssot": {"items": items}})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    obs = W.build_content_observation({"slug": "b-slug"}, body, faq or [], ctx)
    assert "error" not in obs, obs.get("error")
    return obs


def _unverified(obs):
    return {(u["location"], u["raw"]) for u in obs["numscan"]["unverified"]}


def test_b01_money_and_percent_exact_match(monkeypatch):
    items = [{"item": "최저임금", "value": "10,320원"}, {"item": "건보", "value": "3.595%"}]
    obs = _observe(monkeypatch, items, "<p>시급은 10,320원이고 요율은 3.595%입니다.</p>")
    assert obs["numscan"]["status"] == "CLEAN" and _unverified(obs) == set()
    assert _pool(items)["values"] == {"money": [10320], "percent": [3.595]}


def test_b02_equivalent_notation_comma_and_trailing_zero(monkeypatch):
    items = [{"item": "최저임금", "value": "10,320원"}, {"item": "연금", "value": "4.75%"}]
    obs = _observe(monkeypatch, items, "<p>10320원, 4.750%</p>")
    assert _unverified(obs) == set()
    assert _pool([{"value": " 10,320원 "}])["values"]["money"] == [10320]   # 앞뒤 공백 제거만 허용


def test_b03_unit_mismatch_not_verified(monkeypatch):
    items = [{"item": "최저임금", "value": "10,320원"}, {"item": "건보", "value": "3.595%"}]
    obs = _observe(monkeypatch, items, "<p>10,320%와 3.595원</p>")
    assert {("body", "10,320%"), ("body", "3.595원")} <= _unverified(obs)


def test_b04_unitless_numbers_excluded(monkeypatch):
    pool = _pool([{"item": "a", "value": 10320}, {"item": "b", "value": 4.75}])
    assert pool["values"] == {"money": [], "percent": []}
    assert [x["reason"] for x in pool["excluded"]] == ["UNITLESS", "UNITLESS"]
    obs = _observe(monkeypatch, [{"item": "최저임금", "value": "10,320원"}], "<p>기준값 10320</p>")
    assert ("body", "10320") in _unverified(obs)   # 단위 없는 본문 숫자는 금액 근거로 검증되지 않음


def test_b05_example_numbers_do_not_verify_other_units(monkeypatch):
    """B-02 회귀: 예시 rate=5·term=3이 단위 없는 any 풀로 "5년"·"3%"·"5회"를 검증하던 경로 차단."""
    ctx = {"verified_examples": [{"inputs": {"rate": 5, "term": 3}, "result": {"monthly": 5}}], "facts": []}
    obs = _observe(monkeypatch, [{"item": "최저임금", "value": "10,320원"}],
                   "<p>5년 동안 3% 금리로 5회 납부</p>", ctx=ctx)
    assert {("body", "5년"), ("body", "3%"), ("body", "5회")} <= _unverified(obs)


def test_b06_contextual_values_excluded(monkeypatch):
    items = [{"item": "장기요양", "value": "건보료의 13.14%"},
             {"item": "취득신고", "value": "취득일로부터 14일 이내"},
             {"item": "조문", "value": "근로기준법 제36조"}]
    pool = _pool(items)
    assert pool["values"] == {"money": [], "percent": []}
    assert set(_reasons(pool).values()) == {"CONTEXTUAL"}
    obs = _observe(monkeypatch, items, "<p>13.14%를 곱하고 14일 안에 신고</p>")
    assert {("body", "13.14%"), ("body", "14일")} <= _unverified(obs)


@pytest.mark.parametrize("bad", ["1..2%", "10,32원", "1,0000원", "-5%", "3~5%", "10 320원", "1만원", "3.%"])
def test_b07_malformed_values_excluded(bad):
    pool = _pool([{"item": "x", "value": bad}])
    assert pool["values"] == {"money": [], "percent": []}
    assert _reasons(pool) == {bad: "UNSUPPORTED_FORMAT"}


def test_b08_forbidden_conflict_excludes_only_that_item(monkeypatch):
    items = [{"item": "자기충돌", "value": "10,320원", "forbidden_in_content": ["10,320원"]},
             {"item": "연금", "value": "4.75%"},
             {"item": "표기충돌", "value": "4.5%"},
             {"item": "금지목록", "value": "부가가치세", "forbidden_in_content": ["부가가치세", "4.50%"]}]
    pool = _pool(items)
    reasons = _reasons(pool)
    assert reasons == {"10,320원": "FORBIDDEN_CONFLICT", "4.5%": "FORBIDDEN_CONFLICT",
                       "부가가치세": "FORBIDDEN_CONFLICT"}
    assert pool["values"] == {"money": [], "percent": [4.75]}   # 충돌 항목만 제외, 나머지는 유지
    obs = _observe(monkeypatch, items, "<p>10,320원, 4.75%, 4.5%</p>")
    assert obs["verdict"] is not None                                   # 관찰 전체를 ERROR로 바꾸지 않음
    assert {("body", "10,320원"), ("body", "4.5%")} <= _unverified(obs)
    assert ("body", "4.75%") not in _unverified(obs)
    assert {x["reason"] for x in obs["ssot_evidence"]["excluded"]} == {"FORBIDDEN_CONFLICT"}


def test_b09_forbid_amounts_slug_has_no_money_evidence(monkeypatch):
    items = [{"item": "상한", "value": "68,100원"}, {"item": "요율", "value": "3.595%"},
             {"item": "금액 금지", "value": "금액 미언급", "forbid_amounts": True}]
    pool = _pool(items)
    assert pool["values"] == {"money": [], "percent": [3.595]}
    assert _reasons(pool)["68,100원"] == "AMOUNT_BAN"
    obs = _observe(monkeypatch, items, "<p>68,100원, 3.595%</p>")
    assert ("body", "68,100원") in _unverified(obs) and ("body", "3.595%") not in _unverified(obs)


def test_b10_unsupported_inputs_do_not_break_observation(monkeypatch):
    items = [None, "문자열 항목", {"item": "n", "value": None}, {"item": "d", "value": {"a": 1}},
             {"item": "l", "value": [1]}, {"item": "b", "value": True}, {"item": "ok", "value": "10,320원"}]
    pool = _pool(items)
    assert pool["values"]["money"] == [10320]
    assert [x["reason"] for x in pool["excluded"]] == ["NOT_MAPPING", "NOT_MAPPING", "NOT_STRING",
                                                       "NOT_STRING", "NOT_STRING", "NOT_STRING"]
    assert _pool(None)["values"] == _pool({"items": 1})["values"] == {"money": [], "percent": []}
    obs = _observe(monkeypatch, items, "<p>10,320원</p>")
    assert obs["verdict"] is not None and obs["numscan"]["status"] == "CLEAN"


def test_b11_bounds_do_not_cross_match_and_period_is_recorded(monkeypatch):
    period = "2026년 7월~2027년 6월"
    items = [{"item": "하한", "value": "410,000원", "effective_period": period},
             {"item": "상한", "value": "6,590,000원", "effective_period": period}]
    obs = _observe(monkeypatch, items, "<p>하한 410,000원, 상한 6,590,000원, 6,590,001원, 41만원</p>")
    unv = _unverified(obs)
    assert ("body", "6,590,001원") in unv
    assert not {("body", "410,000원"), ("body", "6,590,000원"), ("body", "41만원")} & unv
    ev = obs["ssot_evidence"]["evidence"]
    assert [(e["parsed"], e["effective_period"]) for e in ev] == [(410000, period), (6590000, period)]   # P-2 기록만


def test_b12_body_and_faq_each_checked_against_ssot_only(monkeypatch):
    items = [{"item": "최저임금", "value": "10,320원"}]
    faq = [{"question": "얼마인가요?", "answer": "수수료 7,000원과 시급 10,320원입니다"}]
    obs = _observe(monkeypatch, items, "<p>시급 10,320원, 수수료 7,000원</p>", faq=faq)
    unv = _unverified(obs)
    assert {("body", "7,000원"), ("faq[0].a", "7,000원")} <= unv   # 본문·FAQ 숫자는 서로의 근거가 아님
    assert not {("body", "10,320원"), ("faq[0].a", "10,320원")} & unv


def test_b13_real_master_yaml_pool_read_only():
    import hashlib
    from modules import law_ssot
    master = ROOT / "docs" / "legal_basis.master.yaml"
    before = hashlib.sha256(master.read_bytes()).hexdigest()

    def pool(slug):
        return _pool(law_ssot.get_slug_entry(slug)["content_ssot"]["items"])

    assert pool("weekly-holiday-allowance")["values"] == {"money": [10320], "percent": []}
    sev = pool("severance-pay")
    assert sev["values"] == {"money": [], "percent": []}
    assert _reasons(sev) == {"퇴직사유 무관 — 계속근로 1년 이상이면 지급": "CONTEXTUAL",
                             "무주택 세대주": "NON_NUMERIC", "주택 구입": "NON_NUMERIC", "전세보증금": "NON_NUMERIC",
                             "근로기준법 제36조": "FORBIDDEN_CONFLICT",
                             "근로자퇴직급여 보장법 제8조": "FORBIDDEN_CONFLICT"}
    ub = pool("unemployment-benefit")
    assert ub["values"] == {"money": [68100, 66048], "percent": []} and ub["excluded"] == []
    fi = pool("four-insurances")
    assert fi["values"] == {"money": [410000, 6590000], "percent": [3.595, 4.75]}
    assert _reasons(fi) == {"건보료의 13.14%": "CONTEXTUAL", "취득일로부터 14일 이내": "CONTEXTUAL",
                            "부가가치세": "FORBIDDEN_CONFLICT"}
    assert {e["effective_period"] for e in fi["evidence"] if e["kind"] == "money"} == {"2026년 7월~2027년 6월"}
    assert pool("연말정산_환급액_계산기")["values"] == {"money": [410000, 6590000], "percent": []}
    pl = pool("육아휴직_급여_계산기")
    assert pl["values"] == {"money": [], "percent": []}
    # 2025년 개편 기준 문구(지급률·개월 수 포함)로 갱신되어 숫자 문맥 항목으로 분류된다.
    assert list(_reasons(pl).values()) == ["CONTEXTUAL"]
    assert hashlib.sha256(master.read_bytes()).hexdigest() == before   # master YAML 불변


def test_b14_review_items_hash_deterministic_and_version_contract(monkeypatch):
    from modules.content_gate import fingerprint as FP, numscan as NS, verdict as V
    items = [{"item": "최저임금", "value": "10,320원"}]
    body = "<p>시급 10,320원, 수수료 7,000원</p>"
    a = _observe(monkeypatch, items, body)
    b = _observe(monkeypatch, items, body)
    assert a["review_items_hash"] == b["review_items_hash"] and FP.is_sha256(a["review_items_hash"])
    c = _observe(monkeypatch, [], body)   # 근거 풀이 달라 미검증 항목이 바뀌면 검토 항목 지문도 바뀐다
    assert ("body", "10,320원") in _unverified(c) and c["review_items_hash"] != a["review_items_hash"]
    assert a["numscan_version"] == NS.NUMSCAN_VERSION
    rest = dict(tolerance_policy_ref=None, skip_policy_refs=[], required_gates_set=[V.G_LEGAL, V.G_CALC])
    cur = V.current_policy_fingerprint(numscan_version=NS.NUMSCAN_VERSION, **rest)
    assert V.GATE_VERSION == "content-gate@3"
    assert cur != FP.policy_fingerprint(gate_version="content-gate@1", numscan_version=NS.NUMSCAN_VERSION, **rest)


# ── 패키지 E: 관찰 증거 메타데이터 ──

_FIXED_NOW = "2026-10-26T12:34:56Z"
_E_ITEMS = [{"item": "최저임금", "value": "10,320원"}]


def _observe_e(monkeypatch, entry, calc=None, body="<p>시급 10,320원</p>", faq=None, now=_FIXED_NOW):
    """get_slug_entry 결과와 시계를 고정하고 실제 관찰 함수를 실행한다."""
    import content.calculator.writer as W
    if isinstance(entry, Exception):
        def _raise(slug):
            raise entry
        monkeypatch.setattr("modules.law_ssot.get_slug_entry", _raise)
    else:
        monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: entry)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    monkeypatch.setattr(W, "_utcnow", lambda: now)
    return W.build_content_observation(calc if calc is not None else {"id": "calc_e", "slug": "e-slug"},
                                       body, faq or [], None)


def _expected_policy_fp():
    from modules.content_gate import numscan as NS, verdict as V
    return V.current_policy_fingerprint(numscan_version=NS.NUMSCAN_VERSION, tolerance_policy_ref=None,
                                        skip_policy_refs=[], required_gates_set=[V.G_LEGAL, V.G_CALC, V.G_NUMSCAN])


def test_e01_metadata_fields_present_and_typed(monkeypatch):
    from modules.content_gate import fingerprint as FP, numscan as NS, verdict as V
    obs = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS}})
    assert "error" not in obs
    assert obs["gate_version"] == V.GATE_VERSION == "content-gate@3"
    assert obs["numscan_version"] == NS.NUMSCAN_VERSION
    assert FP.is_sha256(obs["policy_fingerprint"]) and FP.is_sha256(obs["ssot_items_hash"])
    assert obs["calc_id"] == "calc_e" and obs["observed_at"] == _FIXED_NOW
    assert obs["input_fingerprint"] is None and obs["input_fingerprint_reason"] == "EXAMPLES_MISSING"
    assert isinstance(obs["engine"], dict)


def test_e02_policy_fingerprint_uses_approved_gate_set(monkeypatch):
    from modules.content_gate import numscan as NS, verdict as V
    obs = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS}})
    assert obs["policy_fingerprint"] == _expected_policy_fp()
    two_gate = V.current_policy_fingerprint(numscan_version=NS.NUMSCAN_VERSION, tolerance_policy_ref=None,
                                            skip_policy_refs=[], required_gates_set=[V.G_LEGAL, V.G_CALC])
    assert obs["policy_fingerprint"] != two_gate   # G-NUMSCAN 포함 여부가 지문에 반영된다
    # 정책 지문은 콘텐츠·대상과 무관하게 같은 정책이면 같다
    other = _observe_e(monkeypatch, {}, calc={"id": "x", "slug": "other"}, body="<p>다른 본문 5%</p>")
    assert other["policy_fingerprint"] == obs["policy_fingerprint"]


@pytest.mark.parametrize("entry, status, expected", [
    ({"content_ssot": {"items": _E_ITEMS}}, "REGISTERED_WITH_ITEMS", "items"),
    ({"content_ssot": {"items": []}}, "REGISTERED_EMPTY", "empty"),
    ({}, "NOT_REGISTERED", None),
    (OSError("yaml"), "LOAD_ERROR", None),
])
def test_e03_ssot_items_hash_by_status(monkeypatch, entry, status, expected):
    from modules.content_gate import fingerprint as FP
    obs = _observe_e(monkeypatch, entry)
    assert obs["ssot_status"] == status
    if expected == "items":
        assert obs["ssot_items_hash"] == FP.ssot_items_hash("REGISTERED_WITH_ITEMS", _E_ITEMS)
    elif expected == "empty":
        assert obs["ssot_items_hash"] == FP._sha256("[]")
    else:
        assert obs["ssot_items_hash"] is None   # 미등록·로드 오류를 "[]" 해시로 위장하지 않는다


@pytest.mark.parametrize("calc, expected", [
    ({"id": "calc_e", "slug": "e-slug"}, "calc_e"),
    ({"slug": "e-slug"}, None),
    ({"id": "", "slug": "e-slug"}, None),
    ({"id": None, "slug": "e-slug"}, None),
])
def test_e04_calc_id_reflected_or_null(monkeypatch, calc, expected):
    obs = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS}}, calc=calc)
    assert obs["calc_id"] == expected


def test_e05_observed_at_utc_z_format(monkeypatch):
    import re as _re
    import content.calculator.writer as W
    obs = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS}})
    assert obs["observed_at"] == _FIXED_NOW
    monkeypatch.undo()
    real = W._utcnow()   # 실제 시계: UTC "Z" 형식
    assert _re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", real)


def test_e06_observed_at_does_not_affect_fingerprints(monkeypatch):
    entry = {"content_ssot": {"items": _E_ITEMS}}
    body = "<p>시급 10,320원, 수수료 7,000원</p>"
    a = _observe_e(monkeypatch, entry, body=body, now="2026-10-26T00:00:00Z")
    b = _observe_e(monkeypatch, entry, body=body, now="2027-01-01T09:30:00Z")
    assert a["observed_at"] != b["observed_at"]
    for k in ("policy_fingerprint", "review_items_hash", "content_hash", "ssot_items_hash"):
        assert a[k] == b[k], k


def test_e07_engine_and_input_fingerprint_not_fabricated(monkeypatch):
    obs = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS}})
    assert obs["engine"] == {"basis": None, "hash": None, "reason": "EXAMPLES_MISSING"}
    assert obs["input_fingerprint"] is None and obs["input_fingerprint_reason"] == "EXAMPLES_MISSING"


def test_e08_error_path_keeps_metadata(monkeypatch):
    from modules.content_gate import numscan as NS, verdict as V

    def _boom(*a, **k):
        raise RuntimeError("scan")
    monkeypatch.setattr(NS, "scan", _boom)
    obs = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS}})
    assert obs["verdict"] is None and "RuntimeError" in obs["error"]
    assert obs["gate_version"] == V.GATE_VERSION and obs["numscan_version"] == NS.NUMSCAN_VERSION
    assert obs["calc_id"] == "calc_e" and obs["observed_at"] == _FIXED_NOW
    assert "policy_fingerprint" not in obs   # 계산되지 않은 증거를 지어내지 않는다


def test_e08_clock_failure_does_not_break_observation(monkeypatch):
    import content.calculator.writer as W
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {"content_ssot": {"items": _E_ITEMS}})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])

    def _clock_boom():
        raise OSError("clock")
    monkeypatch.setattr(W, "_utcnow", _clock_boom)
    obs = W.build_content_observation({"id": "calc_e", "slug": "e-slug"}, "<p>시급 10,320원</p>", [], None)
    assert "error" not in obs and obs["verdict"] is not None
    assert obs["observed_at"] is None and obs["calc_id"] == "calc_e"


def test_e09_observation_json_serializable(monkeypatch):
    from modules.content_gate import numscan as NS
    faq = [{"question": "얼마인가요?", "answer": "제 405조에 따라 7,000원"}]
    obs = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS + [{"item": "율", "value": "3.595%"}]}},
                     body="<p>시급 10,320원, 3.595%</p>", faq=faq)
    assert json.loads(json.dumps(obs, ensure_ascii=False, allow_nan=False))["policy_fingerprint"] == \
        obs["policy_fingerprint"]

    def _boom(*a, **k):
        raise RuntimeError("scan")
    monkeypatch.setattr(NS, "scan", _boom)
    err = _observe_e(monkeypatch, {"content_ssot": {"items": _E_ITEMS}})
    assert json.loads(json.dumps(err, ensure_ascii=False, allow_nan=False))["verdict"] is None


# ── 서비스·API 응답의 content_verdict 전달 회귀 (현행 동작 고정, 새 공개 계약 아님) ──

_E_KEYS = (
    "mode", "scope", "slug", "gate_version", "numscan_version", "calc_id", "observed_at",
    "policy_fingerprint", "ssot_status", "ssot_items_hash", "content_hash", "examples_hash",
    "input_fingerprint", "input_fingerprint_reason", "engine", "gates", "numscan",
    "review_items_hash", "ssot_evidence", "verdict",
)
_API_ADMIN_TOKEN = "w3-api-test-admin-token"
_API_VIEWER_TOKEN = "w3-api-test-viewer-token"


def _fixed_clock(monkeypatch):
    import content.calculator.writer as W
    monkeypatch.setattr(W, "_utcnow", lambda: _FIXED_NOW)
    return W


def _real_observation(monkeypatch, article=ARTICLE, faq=None, ctx=CTX):
    """고정 시계·빈 법령 검사 결과로 실제 관찰 함수를 실행한다(서비스 fixture의 SSOT 패치와 함께 사용)."""
    W = _fixed_clock(monkeypatch)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda a, s: [])
    return W.build_content_observation(dict(CALC), article, faq, ctx)


def _api_post(monkeypatch, path):
    from fastapi.testclient import TestClient
    from api.main import app
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_ADMIN", _API_ADMIN_TOKEN)
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_VIEWER", _API_VIEWER_TOKEN)
    return TestClient(app).post(f"/api/calculators/{CALC['slug']}/content/{path}",
                                headers={"Authorization": f"Bearer {_API_ADMIN_TOKEN}"})


def test_api_a1_full_service_passes_real_observation_unchanged(svc, monkeypatch):
    """A-1: full 서비스는 writer가 만든 실제 관찰 결과를 손실·변형 없이 content_verdict로 전달한다."""
    obs = _real_observation(monkeypatch)
    assert set(_E_KEYS) <= set(obs)   # 대조군: 입력이 실제 관찰 결과임
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.auto_generate_all",
                        lambda cfg, calc, save, auto_review, example_context=None: _gen(verdict=obs))
    r = svc.generate_calculator_content_full(CALC["slug"])
    assert r["saved"] is True
    assert r["content_verdict"] == obs
    assert set(_E_KEYS) <= set(r["content_verdict"])
    assert not ({"content_verdict", "_content_verdict"} & set(svc._w3_repo.calls[0][1]))   # 저장 payload 분리 유지


def test_api_b1_body_service_exposes_metadata_fields(svc, monkeypatch):
    """B-1: body 서비스의 content_verdict에 E 메타데이터 필드와 현재 fixture의 대표값이 실린다."""
    from modules.content_gate import numscan as NS, verdict as V
    W = _fixed_clock(monkeypatch)
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    r = svc.generate_calculator_content_body(CALC["slug"])
    assert r["saved"] is True
    cv = r["content_verdict"]
    assert set(_E_KEYS) <= set(cv)
    assert cv["mode"] == "observe" and cv["scope"] == "legacy" and cv["slug"] == CALC["slug"]
    assert cv["gate_version"] == V.GATE_VERSION and cv["numscan_version"] == NS.NUMSCAN_VERSION
    assert cv["calc_id"] == CALC["id"] and cv["observed_at"] == _FIXED_NOW
    assert cv["ssot_status"] == "NOT_REGISTERED" and cv["ssot_items_hash"] is None
    assert cv["input_fingerprint"] is None and cv["input_fingerprint_reason"] == "PROVENANCE_MISSING"
    assert cv["engine"]["basis"] is None and cv["engine"]["hash"] is None
    assert cv["engine"]["reason"] == "PROVENANCE_MISSING"
    assert cv == W.build_content_observation(dict(CALC), ARTICLE, None, CTX)   # 서비스가 관찰 결과를 가공하지 않음


def test_api_c1_body_endpoint_returns_content_verdict(svc, monkeypatch):
    """C-1: body API(관리자) 성공 경로 응답의 data.content_verdict가 서비스 관찰 결과와 같다."""
    W = _fixed_clock(monkeypatch)
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: ARTICLE)
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    resp = _api_post(monkeypatch, "body")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True and body["data"]["saved"] is True
    cv = body["data"]["content_verdict"]
    assert set(_E_KEYS) <= set(cv)
    expected = W.build_content_observation(dict(CALC), ARTICLE, None, CTX)
    assert cv == json.loads(json.dumps(expected))
    assert cv["gate_version"] and cv["calc_id"] == CALC["id"] and cv["observed_at"] == _FIXED_NOW


def test_api_c2_generate_endpoint_returns_content_verdict(svc, monkeypatch):
    """C-2: generate API(관리자) 성공 경로 응답의 data.content_verdict가 writer 관찰 결과와 같다."""
    obs = _real_observation(monkeypatch)
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: CTX)
    monkeypatch.setattr("content.calculator.writer.auto_generate_all",
                        lambda cfg, calc, save, auto_review, example_context=None: _gen(verdict=obs))
    resp = _api_post(monkeypatch, "generate")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True and body["data"]["saved"] is True
    cv = body["data"]["content_verdict"]
    assert set(_E_KEYS) <= set(cv)
    assert cv == json.loads(json.dumps(obs))
    assert "_content_verdict" not in body["data"]


# ── U-4 규칙 고정(rule lock): writer SSOT 근거 규칙이 바뀌면 GATE_VERSION 갱신을 강제하는 장치 ──
# 고정된 probe 입력을 writer._ssot_number_pool에 넣은 출력(동작)의 해시를 버전별로 기록한다. 소스 텍스트가 아니라
# 동작에 결합하므로 주석·이름 변경·동작 보존 리팩터링에는 반응하지 않는다.
# 규칙 변경 절차: ① verdict.GATE_VERSION 상향(별도 승인) ② 아래 이력 표에 **새 버전 키와 새 해시를 추가**한다.
# 기존 버전 키의 해시는 덮어쓰지 않는다. (한계: 개발자가 같은 키를 덮어쓰면 이 테스트는 통과한다 — 의식적 갱신을 요구할 뿐 보증은 아니다.)

_RULE_PROBE_PLAIN = [
    {"item": "금액1", "value": "10,320원", "effective_period": "2026년 7월~2027년 6월"},
    {"item": "금액2(중복값)", "value": "10320원"},
    {"item": "금액3(공백)", "value": " 7,000원 "},
    {"item": "비율1", "value": "3.595%"},
    {"item": "비율2", "value": "4.750%"},
    {"item": "단위없음1", "value": 10320},
    {"item": "단위없음2", "value": 4.75},
    {"item": "문자열아님1", "value": None},
    {"item": "문자열아님2", "value": True},
    {"item": "문자열아님3", "value": {"a": 1}},
    {"item": "문자열아님4", "value": [1]},
    None,
    "문자열 항목",
    {"item": "금지충돌(파싱값)", "value": "4.5%", "forbidden_in_content": ["4.50%", "7일 이내"]},
    {"item": "금지충돌(원문)", "value": "부가가치세", "forbidden_in_content": ["부가가치세"]},
    {"item": "형식오류1", "value": "1..2%"},
    {"item": "형식오류2", "value": "10,32원"},
    {"item": "형식오류3", "value": "1,0000원"},
    {"item": "형식오류4", "value": "-5%"},
    {"item": "형식오류5", "value": "3~5%"},
    {"item": "형식오류6", "value": "10 320원"},
    {"item": "형식오류7", "value": "1만원"},
    {"item": "문맥1", "value": "건보료의 13.14%"},
    {"item": "문맥2", "value": "취득일로부터 14일 이내"},
    {"item": "서술", "value": "무주택 세대주"},
]
_RULE_PROBE_AMOUNT_BAN = [
    {"item": "금액", "value": "68,100원"},
    {"item": "비율", "value": "3.595%"},
    {"item": "금액 금지", "value": "금액 미언급", "forbid_amounts": True},
    {"item": "문맥 금액", "value": "1,000원 이내"},
]
_RULE_EXPECTED_REASONS = {"FORBIDDEN_CONFLICT", "AMOUNT_BAN", "UNITLESS", "NOT_STRING", "NOT_MAPPING",
                          "UNSUPPORTED_FORMAT", "CONTEXTUAL", "NON_NUMERIC"}

# 이력 표: GATE_VERSION → 그 버전의 writer 근거 규칙 동작 해시. 새 버전은 키를 추가한다(기존 키 덮어쓰기 금지).
_RULE_LOCK_LEDGER = {
    "content-gate@2": "2a9498fa6f224a817e47978d22488d8825966869ea2852665fc740255272a983",
    # @3(IC-1): is_sha256 변경이며 writer 근거 규칙은 불변이므로 동작 해시는 @2와 같다(실제 규칙으로 재계산해 확인).
    "content-gate@3": "2a9498fa6f224a817e47978d22488d8825966869ea2852665fc740255272a983",
}


def _rule_probe_output():
    return {"plain": _pool(_RULE_PROBE_PLAIN), "amount_ban": _pool(_RULE_PROBE_AMOUNT_BAN)}


def _rule_probe_digest():
    import hashlib
    payload = json.dumps(_rule_probe_output(), sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_u4_rule_lock_digest_matches_ledger_for_current_gate_version():
    """writer 근거 규칙의 동작 해시가 현재 GATE_VERSION의 기록과 같다. 다르면 규칙이 바뀐 것이다."""
    from modules.content_gate import verdict as V
    pinned = _RULE_LOCK_LEDGER.get(V.GATE_VERSION)
    assert pinned is not None, f"이력 표에 {V.GATE_VERSION} 항목이 없습니다 — 새 버전 키와 해시를 추가하세요"
    assert _rule_probe_digest() == pinned, (
        "writer SSOT 근거 규칙의 동작이 바뀌었습니다. 규칙 변경이 의도라면 GATE_VERSION을 올리고(별도 승인) "
        f"이력 표에 새 버전 키와 해시({_rule_probe_digest()})를 추가하세요. 기존 키는 덮어쓰지 마세요.")


def test_u4_rule_lock_ledger_is_coupled_to_gate_version():
    """이력 표의 최신 버전이 현재 GATE_VERSION이고, 모든 기록이 유효한 SHA-256 형식이다."""
    from modules.content_gate import fingerprint as FP, verdict as V
    assert _RULE_LOCK_LEDGER, "이력 표가 비어 있습니다"
    assert all(k.startswith("content-gate@") and k.rsplit("@", 1)[1].isdigit() for k in _RULE_LOCK_LEDGER)
    assert all(FP.is_sha256(h) for h in _RULE_LOCK_LEDGER.values())
    latest = max(_RULE_LOCK_LEDGER, key=lambda k: int(k.rsplit("@", 1)[1]))
    assert latest == V.GATE_VERSION, (
        f"이력 표 최신 버전({latest})과 GATE_VERSION({V.GATE_VERSION})이 다릅니다 — 규칙 변경 시 둘을 함께 올려야 합니다")


def test_u4_rule_lock_probe_covers_all_branches():
    """probe가 모든 제외 사유와 두 단위를 실제로 통과시키는지(기준 해시가 유명무실해지는 것을 방지)."""
    out = _rule_probe_output()
    reasons = {x["reason"] for pool in out.values() for x in pool["excluded"]}
    assert reasons == _RULE_EXPECTED_REASONS
    plain = out["plain"]
    assert plain["values"]["money"] and plain["values"]["percent"]
    assert plain["values"]["money"].count(10320) == 1                      # 중복 값은 한 번만
    assert any("effective_period" in e for e in plain["evidence"])         # 적용 기간 기록
    assert out["amount_ban"]["values"]["money"] == [] and out["amount_ban"]["values"]["percent"] == [3.595]


# ── U-4 1차 변이 시험 (선택지 a: probe·기준 해시·GATE_VERSION 고정, 변이 시험만 추가) ──
# 규칙 고정 테스트가 실제 규칙 변경을 감지하는지 확인한다. MUT-01은 monkeypatch 문맥 안에서 전역 정규식을,
# MUT-03·04는 실제 함수 소스를 사본 namespace에서 변이해 실행한다(원본 writer 파일·모듈 상태는 바꾸지 않음).
# 미해결(이 시험의 범위 밖): MUT-02(공백 포함 금액 형식), MUT-05(분기 우선순위), MUT-06(같은 버전 키 해시 덮어쓰기).

def _probe_output_with(pool_fn):
    return {"plain": pool_fn(_RULE_PROBE_PLAIN), "amount_ban": pool_fn(_RULE_PROBE_AMOUNT_BAN)}


def _digest_of(output):
    import hashlib
    payload = json.dumps(output, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _writer_sha256():
    import hashlib
    return hashlib.sha256((ROOT / "content" / "calculator" / "writer.py").read_bytes()).hexdigest()


def _exec_pool_copy(mut_id, src):
    """함수 소스를 writer 모듈 전역의 사본(dict)에서 실행해 격리된 _ssot_number_pool을 얻는다."""
    import content.calculator.writer as W
    ns = dict(vars(W))
    exec(compile(src, f"<{mut_id}>", "exec"), ns)
    fn = ns["_ssot_number_pool"]
    assert fn is not W._ssot_number_pool, f"{mut_id}: 격리 사본이 원본 함수와 같은 객체입니다"
    return fn


def _mutated_pool(mut_id, old, new):
    import inspect
    import content.calculator.writer as W
    src = inspect.getsource(W._ssot_number_pool)
    count = src.count(old)
    if count != 1:
        pytest.fail(f"{mut_id}: 치환 대상 {old!r}이 정확히 1회가 아닙니다(count={count}) — 변이를 적용할 수 없음")
    control = _exec_pool_copy(f"{mut_id}-control", src)          # 대조군: 변이 없는 사본은 원본과 같은 결과
    assert _digest_of(_probe_output_with(control)) == _rule_probe_digest(), f"{mut_id}: 무변이 사본 결과가 원본과 다릅니다"
    return _exec_pool_copy(mut_id, src.replace(old, new, 1))


def _reason_of(pool, item_name):
    return [x["reason"] for x in pool["excluded"] if x["item"] == item_name]


def test_mut01_money_regex_mutation_detected_by_rule_lock(monkeypatch):
    """MUT-01: 금액 정규식을 완화하면 probe 출력과 digest가 바뀌어 규칙 고정 테스트가 실패해야 한다."""
    import re as _re
    import content.calculator.writer as W
    from modules.content_gate import verdict as V
    writer_before = _writer_sha256()
    original_re = W._SSOT_MONEY_RE
    normal = _probe_output_with(W._ssot_number_pool)
    assert _digest_of(normal) == _RULE_LOCK_LEDGER[V.GATE_VERSION], "MUT-01: 변이 전 기준 해시 불일치"
    assert _reason_of(normal["plain"], "형식오류2") == ["UNSUPPORTED_FORMAT"]   # "10,32원"
    assert _reason_of(normal["plain"], "형식오류3") == ["UNSUPPORTED_FORMAT"]   # "1,0000원"
    with monkeypatch.context() as mp:
        mp.setattr(W, "_SSOT_MONEY_RE", _re.compile(r"^[\d,]+원$"))
        assert W._SSOT_MONEY_RE is not original_re, "MUT-01: 변이가 적용되지 않았습니다"
        mutated = _probe_output_with(W._ssot_number_pool)
    assert W._SSOT_MONEY_RE is original_re, "MUT-01: 문맥 종료 후 원본 정규식이 복구되지 않았습니다"
    assert _reason_of(mutated["plain"], "형식오류2") == [] and _reason_of(mutated["plain"], "형식오류3") == []
    assert {1032, 10000} <= set(mutated["plain"]["values"]["money"])
    assert not ({1032, 10000} & set(normal["plain"]["values"]["money"]))
    assert _digest_of(mutated) != _RULE_LOCK_LEDGER[V.GATE_VERSION], "MUT-01: 변이가 digest에 반영되지 않았습니다"
    assert _digest_of(_probe_output_with(W._ssot_number_pool)) == _RULE_LOCK_LEDGER[V.GATE_VERSION]
    assert _writer_sha256() == writer_before, "MUT-01: writer 파일이 변경됐습니다"


def test_mut03_dedup_mutation_detected_by_rule_lock():
    """MUT-03: 중복 제거를 없애면 금액 근거에 중복 값이 생기고 digest가 바뀌어야 한다."""
    import content.calculator.writer as W
    from modules.content_gate import verdict as V
    writer_before = _writer_sha256()
    original_fn = W._ssot_number_pool
    mutated_fn = _mutated_pool("MUT-03", "if value not in values[kind]:", "if True:")
    normal = _probe_output_with(W._ssot_number_pool)
    mutated = _probe_output_with(mutated_fn)
    assert normal["plain"]["values"]["money"] == [10320, 7000]
    assert mutated["plain"]["values"]["money"] == [10320, 10320, 7000], "MUT-03: 변이 출력이 예상과 다릅니다"
    assert set(mutated) == set(normal) and set(mutated["plain"]) == set(normal["plain"])   # 입출력 계약(키 구조) 동일
    assert _digest_of(mutated) != _RULE_LOCK_LEDGER[V.GATE_VERSION], "MUT-03: 변이가 digest에 반영되지 않았습니다"
    assert W._ssot_number_pool is original_fn, "MUT-03: 원본 함수 객체가 바뀌었습니다"
    assert _digest_of(_probe_output_with(W._ssot_number_pool)) == _RULE_LOCK_LEDGER[V.GATE_VERSION]
    assert _writer_sha256() == writer_before, "MUT-03: writer 파일이 변경됐습니다"


def test_mut04_non_numeric_branch_mutation_detected_by_rule_lock():
    """MUT-04: 숫자 없는 서술의 NON_NUMERIC 분기를 막으면 CONTEXTUAL로 바뀌고 digest가 바뀌어야 한다."""
    import content.calculator.writer as W
    from modules.content_gate import verdict as V
    writer_before = _writer_sha256()
    original_fn = W._ssot_number_pool
    mutated_fn = _mutated_pool("MUT-04", r'if not re.search(r"\d", s):', "if False:")
    normal = _probe_output_with(W._ssot_number_pool)
    mutated = _probe_output_with(mutated_fn)
    assert _reason_of(normal["plain"], "서술") == ["NON_NUMERIC"]          # "무주택 세대주"
    assert _reason_of(mutated["plain"], "서술") == ["CONTEXTUAL"], "MUT-04: 변이 출력이 예상과 다릅니다"
    mutated_reasons = {x["reason"] for p in mutated.values() for x in p["excluded"]}
    assert "NON_NUMERIC" not in mutated_reasons
    assert _digest_of(mutated) != _RULE_LOCK_LEDGER[V.GATE_VERSION], "MUT-04: 변이가 digest에 반영되지 않았습니다"
    assert W._ssot_number_pool is original_fn, "MUT-04: 원본 함수 객체가 바뀌었습니다"
    assert _digest_of(_probe_output_with(W._ssot_number_pool)) == _RULE_LOCK_LEDGER[V.GATE_VERSION]
    assert _writer_sha256() == writer_before, "MUT-04: writer 파일이 변경됐습니다"


def _ledger_problems(ledger, gate_version):
    """이력 표 구조 검증(별도 helper). 같은 버전 키의 해시 덮어쓰기는 검증하지 않는다(MUT-06, 미해결)."""
    from modules.content_gate import fingerprint as FP
    problems = set()
    if gate_version not in ledger:
        problems.add("CURRENT_VERSION_MISSING")
    if any(not FP.is_sha256(h) for h in ledger.values()):
        problems.add("INVALID_HASH_FORMAT")
    keys = [k for k in ledger if k.startswith("content-gate@") and k.rsplit("@", 1)[1].isdigit()]
    if len(keys) != len(ledger):
        problems.add("INVALID_VERSION_KEY")
    if keys and max(keys, key=lambda k: int(k.rsplit("@", 1)[1])) != gate_version:
        problems.add("LATEST_VERSION_MISMATCH")
    return problems


_H_OK = "2a9498fa6f224a817e47978d22488d8825966869ea2852665fc740255272a983"


@pytest.mark.parametrize("ledger, expected", [
    (None, set()),                                                                   # LEDGER-1 실제 이력 표
    ({"content-gate@1": _H_OK}, {"CURRENT_VERSION_MISSING", "LATEST_VERSION_MISMATCH"}),  # LEDGER-2
    ({"content-gate@3": _H_OK, "content-gate@4": "0" * 64}, {"LATEST_VERSION_MISMATCH"}),  # LEDGER-3
    ({"content-gate@3": "XYZ"}, {"INVALID_HASH_FORMAT"}),                             # LEDGER-4
], ids=["LEDGER-1-normal", "LEDGER-2-current-missing", "LEDGER-3-latest-mismatch", "LEDGER-4-bad-hash"])
def test_u4m_ledger_validation_helper(ledger, expected):
    """이력 표 검증 helper: 정상 표는 통과, 잘못된 표는 구체적 사유로 거부. 실제 이력 표는 바꾸지 않는다."""
    from modules.content_gate import verdict as V
    snapshot = dict(_RULE_LOCK_LEDGER)
    target = dict(_RULE_LOCK_LEDGER) if ledger is None else ledger
    assert _ledger_problems(target, V.GATE_VERSION) == expected
    assert _RULE_LOCK_LEDGER == snapshot


# ── U-4 잔여 보강 A·B·C (probe·기준 해시·GATE_VERSION 불변, 별도 단위 테스트) ──
# A MUT-02: SSOT 금액/비율 문법은 단위 앞 공백을 허용하지 않는다(본문 numscan의 공백 허용과 별개).
# B MUT-05: 분기 우선순위(금지값 충돌 → 금액 금지 → 문법)와 `원` 접미 조건을 excluded[].reason까지 고정.
# C MUT-06: _RULE_LOCK_LEDGER 리터럴의 중복 키만 감지한다. 기존 키의 값을 제자리에서 바꾸는 변경은 감지하지 못한다
#           (외부 기준 필요 — 미해결, 이 테스트의 범위 밖).

def _excluded_pairs(pool):
    return [(x["item"], x["reason"]) for x in pool["excluded"]]


@pytest.mark.parametrize("value", ["10,320 원", "10,320\u00a0원", "3.595 %"],
                         ids=["MUT02-space-won", "MUT02-nbsp-won", "MUT02-space-percent"])
def test_mut02_ssot_space_before_unit_is_unsupported_format(value):
    """MUT-02: SSOT 값에서 숫자와 단위 사이 공백은 근거로 인정하지 않고 UNSUPPORTED_FORMAT으로 제외한다."""
    pool = _pool([{"item": "공백값", "value": value}])
    assert pool["values"] == {"money": [], "percent": []}, f"MUT-02: {value!r}가 근거로 들어갔습니다"
    assert _excluded_pairs(pool) == [("공백값", "UNSUPPORTED_FORMAT")]


def test_mut02_control_outer_whitespace_only_is_stripped():
    """MUT-02 대조군: 앞뒤 공백은 제거되어 정상 금액으로 인정된다(내부 공백만 거부)."""
    pool = _pool([{"item": "앞뒤공백", "value": " 10,320원 "}, {"item": "비율", "value": "\t3.595%\n"}])
    assert pool["values"] == {"money": [10320], "percent": [3.595]}
    assert pool["excluded"] == []


def test_mut02_body_side_space_before_unit_is_still_verified(monkeypatch):
    """MUT-02: 본문(numscan)은 단위 앞 공백을 허용하므로 SSOT '10,320원'과 일치한다(SSOT 문법과 혼동 금지)."""
    items = [{"item": "최저임금", "value": "10,320원"}]
    obs = _observe(monkeypatch, items, "<p>10,320 원</p><p>10,320&nbsp;원</p>")
    assert ("body", "10,320 원") not in _unverified(obs)
    assert not [u for u in obs["numscan"]["unverified"] if u["value"] == 10320]
    assert obs["numscan"]["status"] == "CLEAN"


def test_mut05_forbidden_conflict_precedes_amount_ban():
    """MUT-05: 금지값 충돌과 금액 금지가 동시에 성립하면 FORBIDDEN_CONFLICT가 우선한다(§10 적용 순서 ①→②)."""
    items = [{"item": "겹침", "value": "68,100원", "forbidden_in_content": ["68,100원"]},
             {"item": "금지", "value": "금액 미언급", "forbid_amounts": True}]
    pool = _pool(items)
    assert pool["values"] == {"money": [], "percent": []}
    assert _excluded_pairs(pool) == [("겹침", "FORBIDDEN_CONFLICT"), ("금지", "NON_NUMERIC")], \
        "MUT-05: 분기 우선순위가 계약(금지값 충돌 → 금액 금지)과 다릅니다"


@pytest.mark.parametrize("value, ban, expected", [
    ("10,32원", True, "AMOUNT_BAN"),            # 파싱 불가 + `원` 접미 → 금액 금지
    ("금액 1,000원", True, "AMOUNT_BAN"),       # 문맥 결합이지만 `원`으로 끝남
    ("10,32원", False, "UNSUPPORTED_FORMAT"),   # 대조군: 금액 금지가 없으면 형식 오류
    ("1,000원 이내", True, "CONTEXTUAL"),       # 대조군: `원`으로 끝나지 않으면 금액 금지가 아님
    ("68,100원", True, "AMOUNT_BAN"),           # 파싱된 금액도 금액 금지
], ids=["MUT05-unparsed-won", "MUT05-context-won", "MUT05-no-ban-control", "MUT05-not-suffix-control",
        "MUT05-parsed-money"])
def test_mut05_amount_ban_won_suffix_reason(value, ban, expected):
    """MUT-05: `원` 접미 조건과 금액 금지의 reason(excluded[].reason)을 고정한다."""
    items = [{"item": "대상", "value": value}]
    if ban:
        items.append({"item": "금지", "value": "금액 미언급", "forbid_amounts": True})
    pool = _pool(items)
    assert pool["values"]["money"] == []
    assert ("대상", expected) in _excluded_pairs(pool), f"MUT-05: {value!r} 사유가 {expected}가 아닙니다"


def _ledger_literal_keys(source):
    """소스에서 `_RULE_LOCK_LEDGER = {...}` 리터럴의 키를 순서대로(중복 포함) 반환한다. 찾지 못하면 ValueError."""
    import ast
    tree = ast.parse(source)
    found = [n.value for n in ast.walk(tree)
             if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict)
             and any(isinstance(t, ast.Name) and t.id == "_RULE_LOCK_LEDGER" for t in n.targets)]
    if len(found) != 1:
        raise ValueError(f"_RULE_LOCK_LEDGER dict 리터럴 대입이 정확히 1개가 아닙니다(발견 {len(found)}개)")
    keys = []
    for k in found[0].keys:
        if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
            raise ValueError("_RULE_LOCK_LEDGER 키가 문자열 상수가 아닙니다")
        keys.append(k.value)
    return keys


def _duplicate_keys(keys):
    return sorted({k for k in keys if keys.count(k) > 1})


def test_mut06_ledger_literal_has_no_duplicate_keys():
    """MUT-06: 이 파일의 _RULE_LOCK_LEDGER 리터럴에 중복 키가 없다. (제자리 값 수정은 감지하지 못함 — 미해결)"""
    source = Path(__file__).read_text(encoding="utf-8")
    keys = _ledger_literal_keys(source)
    assert keys, "MUT-06: 이력 표 키를 찾지 못했습니다"
    assert _duplicate_keys(keys) == [], f"MUT-06: 이력 표에 중복 키가 있습니다: {_duplicate_keys(keys)}"
    assert set(keys) == set(_RULE_LOCK_LEDGER)   # 리터럴 키와 실행 시점 dict 키가 같다


@pytest.mark.parametrize("source, expected_dups", [
    ('_RULE_LOCK_LEDGER = {"content-gate@2": "a", "content-gate@2": "b"}', ["content-gate@2"]),
    ('_RULE_LOCK_LEDGER = {"content-gate@2": "a", "content-gate@3": "b", "content-gate@2": "c"}', ["content-gate@2"]),
    ('_RULE_LOCK_LEDGER = {"content-gate@2": "a", "content-gate@3": "b"}', []),
], ids=["MUT06-dup-adjacent", "MUT06-dup-separated", "MUT06-clean-control"])
def test_mut06_duplicate_key_detector_catches_duplicates(source, expected_dups):
    """MUT-06 통제: 검사기가 합성 소스의 중복 키를 실제로 찾아낸다(검사기 자체가 무력하지 않음)."""
    assert _duplicate_keys(_ledger_literal_keys(source)) == expected_dups


@pytest.mark.parametrize("source", [
    "x = 1",                                                       # 대입 없음
    '_RULE_LOCK_LEDGER = dict(a="b")',                             # dict 리터럴 아님
    '_RULE_LOCK_LEDGER = {1: "a"}',                                # 비문자열 키
    '_RULE_LOCK_LEDGER = {"a": "b"}\n_RULE_LOCK_LEDGER = {"a": "c"}',  # 대입 2개
], ids=["MUT06-missing", "MUT06-not-literal", "MUT06-nonstring-key", "MUT06-two-assignments"])
def test_mut06_detector_rejects_unparseable_ledger_forms(source):
    """MUT-06 통제: 이력 표 형태가 달라지면 조용히 통과하지 않고 ValueError로 실패한다."""
    with pytest.raises(ValueError):
        _ledger_literal_keys(source)


# ── O6-A2: writer 운영 경로의 FAQ 자료형 오류 → G-NUMSCAN ERROR → REJECTED ──────────────────────────
# 현행 동작 고정, 정책 결정 아님: None·"null"·빈 값·빈 목록 문자열 같은 정책 경계 사례는 포함하지 않는다(FAQ 정책·N12 미결정).
# numscan 오류 문구는 관찰 결과에 담기지 않으므로 단언하지 않는다(상태와 판정 연결만 고정).

@pytest.mark.parametrize("faq", [
    '{"question":"Q","answer":"A"}',        # C03: JSON dict(최상위 자료형 오류, DB 문자열 경로)
    '5',                                    # C04: JSON 숫자(최상위 자료형 오류, DB 문자열 경로)
    ["x"],                                  # C05: list 항목이 dict 가 아님(전체 생성 경로 형태)
    [{"question": "Q", "answer": 1}],       # C06: answer 가 문자열이 아님(전체 생성 경로 형태)
], ids=["C03-json-dict", "C04-json-number", "C05-item-not-dict", "C06-answer-not-string"])
def test_o6_writer_path_faq_type_errors_are_rejected(monkeypatch, faq):
    """현행 동작 고정, 정책 결정 아님: 운영 관찰 함수에서 FAQ 자료형 오류는 G-NUMSCAN ERROR → REJECTED 로 연결된다."""
    import content.calculator.writer as W
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    obs = W.build_content_observation({"slug": "x"}, "<p>본문</p>", faq, None)
    assert "error" not in obs, obs.get("error")           # 관찰 자체는 실패하지 않는다
    assert obs["numscan"]["status"] == "ERROR"
    assert obs["verdict"]["verdict"] == "REJECTED"
    assert "G-NUMSCAN:ERROR" in obs["verdict"]["reasons"]
