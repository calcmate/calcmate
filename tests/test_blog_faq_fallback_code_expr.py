# -*- coding: utf-8 -*-
"""tests/test_blog_faq_fallback_code_expr.py — CALCMATE-BLOG-FAQ-FALLBACK-INTEGRITY-FIX-01

run_integrity_gates()는 AI 원문(article)만 검사하고, build_blog_html()은 그 뒤에
DB FAQ fallback(<dl class="faq-list">)을 덧붙인다. 이 우회 경로로 내부 계산식이
노출되지 않도록 auto_generate_blog_all()이 최종 HTML에 G-CODE-EXPR만 재검사하는지
검증한다. 실제 AI/DB/WP 호출 없음(generate_blog_article은 monkeypatch, DB는 tmp_path).
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import content.blog.writer as W
import modules.content_integrity as CI
import modules.topic_pool as tp
import modules.topic_publish_adapter as tpa

# R31: 빈 CFG({})는 DB_ADAPTER 기본값("sheets")·SQLITE_PATH 기본값(data/blog_auto.db)·
# _root 기본값(".")으로 풀려, 향후 이 경로에 DB 조회가 추가되면 실행 디렉터리 기준
# 운영 DB를 가리킬 수 있다. 시스템 임시 디렉터리 아래의 존재하지 않는 경로를 명시해
# 그런 회귀가 생겨도 운영 DB 대신 빈 테스트 경로를 보게 한다(import 시 디렉터리 생성 없음).
# OPENAI_API_KEY는 넣지 않는다 — auto_generate_blog_all()의 mock 모드 판정을 유지하기 위함.
CFG = {
    "DB_ADAPTER": "sqlite",
    "_root": str(Path(tempfile.gettempdir()) / "calcmate_test_blog_faq_isolated_noexist"),
    "SQLITE_PATH": "test_blog_faq_isolated.db",
}

# 실제 run_integrity_gates()(intent=howto)를 통과하는 깨끗한 본문 — FAQ H2는 있고 <dl>은 없다.
CLEAN_NO_DL = (
    "<p>연차수당을 계산하는 방법을 안내합니다.</p>"
    "<h2>이용 절차</h2><p>단계별로 확인합니다.</p>"
    "<h2>계산 예시</h2><p>실제 데이터를 기반으로 계산합니다.</p>"
    "<h2>주의사항</h2><p>오류에 주의하세요.</p>"
    "<h2>FAQ</h2><p>월급에 따라 보험료가 달라집니다.</p>"
)

CLEAN_FAQ = [{"question": "국민연금은 어떻게 계산하나요?",
              "answer": "국민연금은 기준소득월액을 기준으로 계산합니다."}]
BMI_SIMPLE_FAQ = [{"question": "BMI 공식은?", "answer": "BMI = weight_kg / height_cm"}]
BMI_POW_FAQ = [{"question": "BMI는 어떻게 계산하나요?",
                "answer": "BMI = weight_kg / ((height_cm / 100) ** 2)"}]
CLAMP_FAQ = [{"question": "국민연금 상하한은?",
              "answer": "국민연금 = clamp(monthly_salary, 410000, 6590000)"}]


def _patch_generate(monkeypatch, html):
    monkeypatch.setattr(W, "generate_blog_article", lambda cfg, post, intent=None: html)


def _run(monkeypatch, html, faq, slug="annual-leave-allowance", intent="howto"):
    _patch_generate(monkeypatch, html)
    post = {"slug": slug, "name": "연차수당 계산기", "faq": faq}
    return W.auto_generate_blog_all(CFG, post, save=False, intent=intent)


def _code_fails(result):
    return [f for f in result["integrity_failed"] if f["gate"] == "G-CODE-EXPR"]


# ── TEST A: 깨끗한 fallback FAQ → 통과 ─────────────────────────────────────

def test_a_clean_fallback_faq_passes(monkeypatch):
    result = _run(monkeypatch, CLEAN_NO_DL, CLEAN_FAQ)
    assert result["blocked"] is False
    assert result["article_content"] != ""
    assert '<dl class="faq-list">' in result["article_content"]  # fallback 실제 발동
    assert _code_fails(result) == []
    assert "G-CODE-EXPR" in result["integrity_passed"]


# ── TEST B/C/D: 오염된 fallback FAQ → 최종 HTML에서 차단 ───────────────────

def _assert_final_blocked(result, *tokens):
    assert result["blocked"] is True
    assert result["article_content"] == ""
    assert result["len"] == 0
    fails = _code_fails(result)
    assert len(fails) == 1 and fails[0]["grade"] == "major"
    assert fails[0]["detail"].startswith("[final_html] ")
    for t in tokens:
        assert t in fails[0]["detail"]
    assert "G-CODE-EXPR" not in result["integrity_passed"]
    # 원문은 그대로 보존
    assert result["raw_article_content"] == CLEAN_NO_DL


def test_b_weight_kg_fallback_blocked(monkeypatch):
    _assert_final_blocked(_run(monkeypatch, CLEAN_NO_DL, BMI_SIMPLE_FAQ), "weight_kg", "height_cm")


def test_c_pow_fallback_blocked(monkeypatch):
    _assert_final_blocked(_run(monkeypatch, CLEAN_NO_DL, BMI_POW_FAQ), "weight_kg", "**")


def test_d_clamp_fallback_blocked(monkeypatch):
    _assert_final_blocked(_run(monkeypatch, CLEAN_NO_DL, CLAMP_FAQ), "clamp(", "monthly_salary")


def test_faq_json_string_form_also_blocked(monkeypatch):
    import json
    _assert_final_blocked(_run(monkeypatch, CLEAN_NO_DL, json.dumps(BMI_POW_FAQ, ensure_ascii=False)),
                          "weight_kg")


# ── 기존 gate 결과 보존: 원 gate의 passed/failed는 G-CODE-EXPR 추가 외 변화 없음 ──

def test_existing_gate_results_preserved_when_final_blocked(monkeypatch):
    raw_passed, raw_failed = CI.run_integrity_gates(
        body_html=CLEAN_NO_DL, slug=W._resolve_calculator_slug("annual-leave-allowance"),
        example_context=None, intent="howto", calculator_faq=BMI_POW_FAQ)
    result = _run(monkeypatch, CLEAN_NO_DL, BMI_POW_FAQ)
    assert result["integrity_failed"][:len(raw_failed)] == raw_failed
    assert result["integrity_failed"][len(raw_failed):] == _code_fails(result)
    assert result["integrity_passed"] == [g for g in raw_passed if g != "G-CODE-EXPR"]


def test_gate_order_unchanged_and_full_gates_not_rerun(monkeypatch):
    calls = []
    real = CI.run_integrity_gates

    def _spy(**kw):
        calls.append(kw["body_html"])
        return real(**kw)

    monkeypatch.setattr(CI, "run_integrity_gates", _spy)
    _run(monkeypatch, CLEAN_NO_DL, BMI_POW_FAQ)
    assert calls == [CLEAN_NO_DL]  # 원문에 정확히 1회만, 최종 HTML에는 전체 gate 미실행


def test_raw_article_block_skips_build_and_final_check(monkeypatch):
    """원문 단계에서 이미 차단되면 build_blog_html/최종 재검사 모두 실행되지 않는다."""
    built = []
    monkeypatch.setattr(W, "build_blog_html", lambda *a, **k: built.append(1) or "x")
    polluted = CLEAN_NO_DL.replace("단계별로 확인합니다.", "weight_kg 로 확인합니다.")
    result = _run(monkeypatch, polluted, CLEAN_FAQ)
    assert result["blocked"] is True and result["article_content"] == ""
    assert built == []
    fails = _code_fails(result)
    assert len(fails) == 1 and not fails[0]["detail"].startswith("[final_html]")


# ── TEST E: 본문에 <dl>이 이미 있으면 fallback 미발동 → 기존 HTML 유지 ──────

def _with_dl(dl_open):
    return CLEAN_NO_DL.replace(
        "<h2>FAQ</h2><p>월급에 따라 보험료가 달라집니다.</p>",
        f"<h2>FAQ</h2>{dl_open}<dt>질문1</dt><dd>월급에 따라 보험료가 달라집니다.</dd></dl>")


def test_e_body_dl_present_fallback_not_triggered(monkeypatch):
    for dl_open in ("<dl>", '<dl class="faq-list">'):
        body = _with_dl(dl_open)
        result = _run(monkeypatch, body, BMI_POW_FAQ)
        assert result["blocked"] is False, dl_open
        expected = W.build_blog_html(body, faq=BMI_POW_FAQ, calc_slug="annual-leave-allowance",
                                     calc_name="연차수당 계산기")
        assert result["article_content"] == expected
        assert "weight_kg" not in result["article_content"]
        assert _code_fails(result) == []


def test_e_no_faq_output_identical_to_build_blog_html(monkeypatch):
    result = _run(monkeypatch, CLEAN_NO_DL, [])
    assert result["blocked"] is False
    assert result["article_content"] == W.build_blog_html(
        CLEAN_NO_DL, faq=[], calc_slug="annual-leave-allowance", calc_name="연차수당 계산기")


# ── TEST F: FAQ H2 누락 → 기존 G-H2 동작 그대로 ─────────────────────────────

def test_f_missing_faq_h2_g_h2_unchanged(monkeypatch):
    body = CLEAN_NO_DL.replace("<h2>FAQ</h2><p>월급에 따라 보험료가 달라집니다.</p>", "")
    for faq in (CLEAN_FAQ, BMI_POW_FAQ):
        _, raw_failed = CI.run_integrity_gates(
            body_html=body, slug=W._resolve_calculator_slug("annual-leave-allowance"),
            example_context=None, intent="howto", calculator_faq=faq)
        result = _run(monkeypatch, body, faq)
        raw_h2 = [f for f in raw_failed if f["gate"] == "G-H2"]
        assert raw_h2, "FAQ H2 누락은 기존대로 G-H2 실패여야 한다"
        assert [f for f in result["integrity_failed"] if f["gate"] == "G-H2"] == raw_h2
        assert result["blocked"] is True
        # 원문 단계에서 차단 → 최종 재검사로 인한 추가 실패 없음
        assert all(not f["detail"].startswith("[final_html]") for f in result["integrity_failed"])


# ── mock generation path: 오염 fallback → publisher 호출 없음 ─────────────

def _cfg(tmp_path):
    return {"_root": str(tmp_path), "SQLITE_PATH": "test_fallback_fix.db", "DB_ADAPTER": "sqlite"}


def _scheduled_topic(cfg):
    from adapters.db.factory import get_calculator_storage_adapter
    get_calculator_storage_adapter(cfg).insert("calculators", {
        "id": "calc_bmi_seed", "slug": "bmi", "name": "BMI 계산기",
        "category": "테스트", "faq": "[]",
    })
    t = tp.create_topic(cfg, slug="bmi-fallback-fix", topic="BMI", title="BMI 제목",
                        intent="howto", calculator_id="calc_bmi_seed")
    tp.transition_status(cfg, t["topic_id"], "approved", actor="t", reason="r")
    return tp.transition_status(cfg, t["topic_id"], "scheduled", actor="t", reason="r")


def test_mock_generation_path_polluted_fallback_never_reaches_publisher(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    t = _scheduled_topic(cfg)
    _patch_generate(monkeypatch, CLEAN_NO_DL)
    gen_results, published = [], []

    def _generate_fn(cfg_, post, save=False, intent=None):
        post = dict(post, faq=BMI_POW_FAQ)  # 오염된 DB FAQ 주입
        r = W.auto_generate_blog_all(CFG, post, save=False, intent="howto")
        gen_results.append(r)
        return r

    result = tpa.run_topic_once_wp(
        cfg, t["topic_id"], generate_fn=_generate_fn,
        dup_check_fn=lambda c, s: {"exists": False, "confirmed": True, "wp_post_id": None,
                                   "slug": None, "error": None},
        publish_fn=lambda *a, **k: published.append(1) or {"status": "draft", "wp_post_id": 1})

    assert gen_results and gen_results[0]["blocked"] is True
    assert gen_results[0]["article_content"] == ""
    assert _code_fails(gen_results[0])[0]["grade"] == "major"
    assert published == []
    assert result["reason"] == "integrity_gate_blocked"
    assert tp.get_topic(cfg, t["topic_id"])["status"] == "publish_failed"
