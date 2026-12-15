# -*- coding: utf-8 -*-
"""tests/test_blog_integrity_gate_wiring.py — STEP125

content/blog/writer.py::auto_generate_blog_all()에 새로 연결된
modules.content_integrity.run_integrity_gates()(7-gate) + build_blog_html()
배선을 검증한다.

실제 AI API/DB/Sheets/WordPress/Telegram은 전혀 호출하지 않는다
(generate_blog_article()을 monkeypatch로 대체, run_integrity_gates()는
케이스에 따라 실제 함수 또는 monkeypatch 사용).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import content.blog.writer as W
import modules.content_integrity as CI

CFG = {}


def _patch_generate(monkeypatch, html):
    monkeypatch.setattr(W, "generate_blog_article",
                         lambda cfg, post, intent=None: html)


class TestRunIntegrityGatesWiring:
    """critical/major → 차단, minor → 경고만(계속 진행) 정책 검증."""

    def test_pass_content_not_blocked_and_reaches_build_blog_html(self, monkeypatch):
        """실제 run_integrity_gates()를 사용 — 7개 gate 전부 통과하는 본문은 차단되지 않고
        build_blog_html()이 적용된 최종 HTML을 반환한다."""
        html = (
            "<p>연차수당을 계산하는 방법을 안내합니다.</p>"
            "<h2>이용 절차</h2><p>단계별로 확인합니다.</p>"
            "<h2>계산 예시</h2><p>실제 데이터를 기반으로 계산합니다.</p>"
            "<h2>주의사항</h2><p>오류에 주의하세요.</p>"
            "<h2>FAQ</h2><dl><dt>질문1</dt><dd>답변1</dd></dl>"
        )
        _patch_generate(monkeypatch, html)
        post = {"slug": "annual-leave-allowance", "name": "연차수당 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="howto")
        assert result["blocked"] is False
        assert result["integrity_failed"] == []
        assert result["raw_article_content"] == html
        assert result["article_content"] != ""
        assert "calcmate.kr/annual-leave-allowance/" in result["article_content"]

    def test_minor_only_warns_and_continues(self, monkeypatch):
        monkeypatch.setattr(
            CI, "run_integrity_gates",
            lambda **kw: (["G-H2"], [{"gate": "G-STYLE+", "grade": "minor", "detail": "경고"}]))
        _patch_generate(monkeypatch, "<p>본문</p>")
        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="eligibility")
        assert result["blocked"] is False
        assert result["article_content"] != ""

    def test_major_blocks_generation(self, monkeypatch):
        monkeypatch.setattr(
            CI, "run_integrity_gates",
            lambda **kw: ([], [{"gate": "G-LEGAL-CURRENT", "grade": "major", "detail": "major fail"}]))
        _patch_generate(monkeypatch, "<p>본문</p>")
        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="eligibility")
        assert result["blocked"] is True
        assert result["article_content"] == ""
        assert result["len"] == 0

    def test_critical_blocks_generation(self, monkeypatch):
        monkeypatch.setattr(
            CI, "run_integrity_gates",
            lambda **kw: ([], [{"gate": "G-LEGAL-CURRENT", "grade": "critical", "detail": "critical fail"}]))
        _patch_generate(monkeypatch, "<p>본문</p>")
        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="eligibility")
        assert result["blocked"] is True
        assert result["article_content"] == ""

    def test_gate_execution_error_does_not_crash_and_blocks_nothing_silently(self, monkeypatch):
        """run_integrity_gates() 자체가 예외를 던지면 grade=error로 기록되고(critical/major
        아님) 차단하지 않는다 — 기존 check_g_legal_current() 호출부의 예외 처리 패턴과 동일."""
        def _boom(**kw):
            raise RuntimeError("gate crashed")
        monkeypatch.setattr(CI, "run_integrity_gates", _boom)
        _patch_generate(monkeypatch, "<p>본문</p>")
        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="eligibility")
        assert result["blocked"] is False
        assert result["integrity_failed"][0]["gate"] == "INTEGRITY_GATES"
        assert result["integrity_failed"][0]["grade"] == "error"


class TestBuildBlogHtmlWiring:
    """기관 링크/계산기 CTA/FAQ 중복 방지/이미지 부재를 검증한다.
    gate 판정 자체는 TestRunIntegrityGatesWiring에서 이미 검증했으므로,
    여기서는 항상 통과하도록 monkeypatch해 template 조립 로직만 격리 검증한다."""

    def _patch_always_pass(self, monkeypatch):
        monkeypatch.setattr(CI, "run_integrity_gates", lambda **kw: (["ALL"], []))

    def test_institution_link_and_calculator_cta_present(self, monkeypatch):
        self._patch_always_pass(monkeypatch)
        html = "<p>본문</p><h2>FAQ</h2><dl><dt>q</dt><dd>a</dd></dl>"
        _patch_generate(monkeypatch, html)
        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="eligibility")
        assert "moel.go.kr" in result["article_content"]
        assert "calcmate.kr/severance-pay/" in result["article_content"]

    def test_no_duplicate_faq_block_when_body_already_has_dl(self, monkeypatch):
        self._patch_always_pass(monkeypatch)
        html = "<p>본문</p><h2>FAQ</h2><dl><dt>q</dt><dd>a</dd></dl>"
        _patch_generate(monkeypatch, html)
        post = {"slug": "severance-pay", "name": "퇴직금 계산기",
                "faq": [{"question": "q2", "answer": "a2"}]}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="eligibility")
        assert result["article_content"].count("<dl") == 1

    def test_no_image_tags_in_final_html(self, monkeypatch):
        self._patch_always_pass(monkeypatch)
        html = "<p>본문</p><h2>FAQ</h2><dl><dt>q</dt><dd>a</dd></dl>"
        _patch_generate(monkeypatch, html)
        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="eligibility")
        assert "<img" not in result["article_content"]
        assert "wp:image" not in result["article_content"]

    def test_slug_without_slug_links_is_noop_for_institution_links(self, monkeypatch):
        """SLUG_LINKS에 없는 slug는 기관 링크 없이도 예외 없이 정상 조립된다."""
        self._patch_always_pass(monkeypatch)
        html = "<p>본문</p><h2>FAQ</h2><dl><dt>q</dt><dd>a</dd></dl>"
        _patch_generate(monkeypatch, html)
        post = {"slug": "bmi-calculator", "name": "BMI 계산기", "faq": []}
        result = W.auto_generate_blog_all(CFG, post, save=False, intent="calculator")
        assert result["blocked"] is False
        assert "calcmate.kr/bmi-calculator/" in result["article_content"]
