# -*- coding: utf-8 -*-
"""tests/test_blog_generation_integrity_integration.py

실제 블로그 생성 파이프라인을 통해 G-AI-LINK / G-HTML-CLEAN이
실제로 작동하는지 검증한다.

auto_generate_blog_all → run_integrity_gates → G-AI-LINK / G-HTML-CLEAN → build_blog_html

실제 OpenAI/LLM API, WordPress API, DB, Scheduler 호출 금지.
monkeypatch/mock으로 외부 의존성 차단.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
import content.blog.writer as W
import content.calculator.writer as CW
import modules.content_integrity as CI
import modules.ai_provider as AI
import modules.logger as LOG


class TestBlogGenerationIntegrityIntegration:
    """실제 생성 파이프라인에서 G-AI-LINK / G-HTML-CLEAN 동작 검증."""

    @pytest.fixture(autouse=True)
    def _setup(self, monkeypatch):
        """외부 의존성 차단."""
        # LLM 호출 차단 (content.calculator.writer가 사용하는 모듈들 패치)
        monkeypatch.setattr(CW, "build_provider_for_role", lambda *a, **k: (_FakeProvider(), "fake-model"))
        monkeypatch.setattr(AI, "retry_call", lambda fn, n: fn())

        class _FakeBudget:
            def __init__(self, cfg):
                pass
            def record(self, *a, **k):
                pass
        monkeypatch.setattr(LOG, "BudgetTracker", _FakeBudget)

        # WP publisher 완전 차단
        monkeypatch.setattr("modules.publisher.is_wordpress_ready", lambda cfg: False)
        monkeypatch.setenv("REMOTE_WP_POST_BLOCKED", "True")

    def _patch_generate(self, monkeypatch, html):
        """generate_blog_article을 mock하여 주어진 HTML 반환."""
        monkeypatch.setattr(W, "generate_blog_article",
                            lambda cfg, post, intent=None: html)

    def test_normal_html_passes_through_pipeline(self, monkeypatch):
        """정상 HTML: 파이프라인 통과, blocked=False, 최종 HTML 생성."""
        html = (
            "<p>연차수당을 계산하는 방법을 안내합니다.</p>"
            "<h2>이용 절차</h2><p>단계별로 확인합니다.</p>"
            "<h2>계산 예시</h2><p>실제 데이터를 기반으로 계산합니다.</p>"
            "<h2>주의사항</h2><p>오류에 주의하세요.</p>"
            "<h2>FAQ</h2><dl><dt>질문1</dt><dd>답변1</dd></dl>"
        )
        self._patch_generate(monkeypatch, html)

        post = {"slug": "annual-leave-allowance", "name": "연차수당 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="howto")

        assert result["blocked"] is False
        assert result["integrity_failed"] == []
        assert result["raw_article_content"] == html
        assert result["article_content"] != ""
        assert "calcmate.kr/annual-leave-allowance/" in result["article_content"]

    def test_g_ai_link_html_a_tag_blocks_generation(self, monkeypatch):
        """G-AI-LINK: HTML <a> 태그 위반 시 blocked=True, article_content 비어있음."""
        # G-AI-LINK 단위 테스트에서 검증된 위반 패턴: HTML <a> 태그
        html = '<p>자세히 보려면 <a href="https://example.com">여기</a>를 클릭하세요.</p>'
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        # G-AI-LINK 위반은 major → blocked=True
        assert result["blocked"] is True
        assert result["article_content"] == ""
        assert result["len"] == 0

        # G-AI-LINK가 integrity_failed에 포함
        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-AI-LINK" in failed_gates
        g_ai_link_fail = next(f for f in result["integrity_failed"] if f["gate"] == "G-AI-LINK")
        assert g_ai_link_fail["grade"] == "major"

    def test_g_ai_link_markdown_link_blocks_generation(self, monkeypatch):
        """G-AI-LINK: Markdown 링크 위반 시 blocked=True."""
        # G-AI-LINK 단위 테스트에서 검증된 위반 패턴: Markdown 링크
        html = "<p>자세한 내용은 [공식 사이트](https://example.com)에서 확인하세요.</p>"
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-AI-LINK" in failed_gates
        g_ai_link_fail = next(f for f in result["integrity_failed"] if f["gate"] == "G-AI-LINK")
        assert g_ai_link_fail["grade"] == "major"

    def test_g_ai_link_calculator_url_link_blocks_generation(self, monkeypatch):
        """G-AI-LINK: 계산기 URL 링크 위반 시 blocked=True."""
        # G-AI-LINK 단위 테스트에서 검증된 위반 패턴: 계산기 URL 링크
        html = '<p><a href="https://calcmate.kr/severance-pay/">퇴직금 계산기</a>를 이용하세요.</p>'
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-AI-LINK" in failed_gates

    def test_g_html_clean_placeholder_double_brace_blocks(self, monkeypatch):
        """G-HTML-CLEAN: {{placeholder}} 위반 시 blocked=True."""
        # G-HTML-CLEAN 단위 테스트에서 검증된 위반 패턴: placeholder double brace
        html = "<p>안내: {{calculator_name}} 계산기를 이용하세요.</p>"
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-HTML-CLEAN" in failed_gates
        g_html_clean_fail = next(f for f in result["integrity_failed"] if f["gate"] == "G-HTML-CLEAN")
        assert g_html_clean_fail["grade"] == "major"

    def test_g_html_clean_data_ph_attribute_blocks(self, monkeypatch):
        """G-HTML-CLEAN: data-ph attribute 위반 시 blocked=True."""
        html = '<p data-ph="calc_result">결과: </p>'
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-HTML-CLEAN" in failed_gates
        g_html_clean_fail = next(f for f in result["integrity_failed"] if f["gate"] == "G-HTML-CLEAN")
        assert g_html_clean_fail["grade"] == "major"

    def test_g_html_clean_prompt_artifact_heading_blocks(self, monkeypatch):
        """G-HTML-CLEAN: 프롬프트 지시어 헤딩(CTA) 위반 시 blocked=True."""
        html = "<h2>CTA</h2><p>계산기를 사용해보세요.</p>"
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-HTML-CLEAN" in failed_gates

    def test_g_html_clean_numbered_heading_prefix_blocks(self, monkeypatch):
        """G-HTML-CLEAN: 번호 prefix 헤딩 위반 시 blocked=True."""
        html = "<h2>3. 계산 원리</h2><p>내용</p>"
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-HTML-CLEAN" in failed_gates

    def test_g_html_clean_markdown_heading_residue_blocks(self, monkeypatch):
        """G-HTML-CLEAN: Markdown heading 잔여 위반 시 blocked=True."""
        html = "## 계산 원리\n<p>본문</p>"
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-HTML-CLEAN" in failed_gates

    def test_g_html_clean_code_fence_residue_blocks(self, monkeypatch):
        """G-HTML-CLEAN: 코드 펜스 잔여 위반 시 blocked=True."""
        html = "<p>다음과 같이 계산합니다.</p>```BMI = weight / height ** 2```"
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-HTML-CLEAN" in failed_gates

    def test_g_html_clean_doc_wrapper_tag_residue_blocks(self, monkeypatch):
        """G-HTML-CLEAN: 문서 wrapper 태그 위반 시 blocked=True."""
        html = "<html><body><h2>계산 원리</h2></body></html>"
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-HTML-CLEAN" in failed_gates

    def test_both_gates_violation_both_caught(self, monkeypatch):
        """G-AI-LINK와 G-HTML-CLEAN 위반이 동시에 있는 경우 둘 다 잡힘."""
        html = (
            '<p>자세히 보려면 <a href="https://example.com">여기</a>를 클릭하세요.</p>'
            "<h2>CTA</h2><p>계산기를 사용해보세요.</p>"
        )
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-AI-LINK" in failed_gates
        assert "G-HTML-CLEAN" in failed_gates

    def test_ai_link_bare_url_is_warn_not_block(self, monkeypatch):
        """G-AI-LINK: bare URL은 minor(WARN)만, blocked되지 않음."""
        # "howto" intent에 필요한 H2 포함 (G-H2 major 방지)
        html = (
            "<p>자세한 내용은 https://example.com 에서 확인할 수 있습니다.</p>"
            "<h2>이용 절차</h2><p>단계별 안내</p>"
            "<h2>계산 예시</h2><p>예시 내용</p>"
            "<h2>주의사항</h2><p>주의 내용</p>"
            "<h2>FAQ</h2><dl><dt>q</dt><dd>a</dd></dl>"
        )
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="howto")

        # bare URL은 minor만 → blocked=False
        assert result["blocked"] is False
        assert result["article_content"] != ""

        failed_gates = [f["gate"] for f in result["integrity_failed"]]
        assert "G-AI-LINK" in failed_gates
        g_ai_link_fail = next(f for f in result["integrity_failed"] if f["gate"] == "G-AI-LINK")
        assert g_ai_link_fail["grade"] == "minor"

    def test_build_blog_html_not_called_when_blocked(self, monkeypatch):
        """blocked=True일 때 build_blog_html이 실행되지 않음 (기관 링크/CTA 없음)."""
        html = '<p>자세히 보려면 <a href="https://example.com">여기</a>를 클릭하세요.</p>'
        self._patch_generate(monkeypatch, html)

        post = {"slug": "severance-pay", "name": "퇴직금 계산기", "faq": []}
        result = W.auto_generate_blog_all({}, post, save=False, intent="eligibility")

        assert result["blocked"] is True
        assert result["article_content"] == ""
        # 기관 링크/CTA가 없어야 함 (build_blog_html 미실행)
        assert "moel.go.kr" not in result["article_content"]
        assert "calcmate.kr" not in result["article_content"]


class _FakeProvider:
    def chat(self, system, user, model, max_tokens=4000, **kw):
        return "<p>정상 생성된 본문</p>", 10


if __name__ == "__main__":
    pytest.main([__file__, "-v"])