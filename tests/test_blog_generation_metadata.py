# -*- coding: utf-8 -*-
"""tests/test_blog_generation_metadata.py — CALCMATE-BLOG-GEN-METADATA-03

content/blog/writer.py::auto_generate_blog_all()의 반환 dict에 additive하게
추가된 "generation_metadata"(provider/model/generation_mode/prompt_hash/
input_hash/generation_started_at/generation_completed_at/config_source/
driver_id)를 검증한다.

실제 OpenAI API/WP/DB는 전혀 호출하지 않는다(build_provider_for_role을
monkeypatch로 대체한 fake provider만 사용). run_integrity_gates()는 항상
통과로 monkeypatch해 이 테스트 파일의 관심사(metadata)와 분리한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import content.blog.writer as W
import content.calculator.writer as CW
import modules.content_integrity as CI

POST = {
    "slug": "severance-pay", "name": "퇴직금 계산기", "category": "노무/급여",
    "formula": "avg_monthly_wage * (total_days / 365)",
    "input_schema": '{"avg_monthly_wage":"number"}',
    "output_schema": '{"severance_pay":"number"}',
    "faq": [], "example_context": {"a": 1},
}


def _patch_gates_pass(monkeypatch):
    monkeypatch.setattr(CI, "run_integrity_gates", lambda **kw: (["G-H2"], []))


class _FakeProvider:
    def chat(self, system, user, model, max_tokens=4000, **kw):
        return "<p>가짜 응답</p>", 10


def _patch_llm(monkeypatch, model_name="fake-model-x"):
    monkeypatch.setattr(CW, "build_provider_for_role",
                        lambda role, cfg: (_FakeProvider(), model_name))
    monkeypatch.setattr(CW, "retry_call", lambda fn, n: fn())

    class _FakeBudget:
        def __init__(self, cfg):
            pass

        def record(self, *a, **k):
            pass
    monkeypatch.setattr(CW, "BudgetTracker", _FakeBudget)


class TestMockMetadata:
    def test_mock_metadata_fields(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual"}  # OPENAI_API_KEY 없음 -> mock 경로
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        gm = result["generation_metadata"]
        assert gm["generation_mode"] == "mock"
        assert gm["provider"] is None
        assert gm["model"] is None
        assert gm["prompt_hash"] is None
        assert isinstance(gm["input_hash"], str) and gm["input_hash"]
        assert gm["generation_started_at"]
        assert gm["generation_completed_at"]
        assert gm["config_source"] == "unknown"
        assert gm["driver_id"] == "unknown"


class TestLlmMetadata:
    def test_llm_metadata_fields(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        _patch_llm(monkeypatch)
        cfg = {"OPENAI_API_KEY": "sk-fake", "DB_ADAPTER": "dual",
               "_config_source": "load_config"}
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        gm = result["generation_metadata"]
        assert gm["generation_mode"] == "llm"
        assert gm["provider"] == "_FakeProvider"
        assert gm["model"] == "fake-model-x"
        assert isinstance(gm["prompt_hash"], str) and gm["prompt_hash"]
        assert isinstance(gm["input_hash"], str) and gm["input_hash"]
        assert gm["config_source"] == "load_config"


class TestPromptHashDeterminism:
    def test_same_input_same_prompt_hash(self, monkeypatch):
        """동일 입력으로 두 번 호출 시 실제 LLM에 전달된 (system, user)의 hash가
        완전히 동일해야 한다 — prompt를 외부에서 재조립하지 않고 generate_article()
        내부에서 캡처한 값만 사용하므로 재현성이 보장된다."""
        _patch_gates_pass(monkeypatch)
        _patch_llm(monkeypatch)
        cfg = {"OPENAI_API_KEY": "sk-fake", "DB_ADAPTER": "dual"}
        r1 = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        r2 = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        h1 = r1["generation_metadata"]["prompt_hash"]
        h2 = r2["generation_metadata"]["prompt_hash"]
        assert h1 == h2
        assert h1 is not None

    def test_different_model_changes_prompt_hash_via_model_but_not_content(self, monkeypatch):
        """model 이름만 다르면 provider/model 기록은 달라지되, (system,user) 자체가
        같다면 prompt_hash는 model을 반영하지 않는 순수 프롬프트 텍스트 해시이므로
        동일해야 한다(설계상 prompt_hash는 system+user만의 함수)."""
        _patch_gates_pass(monkeypatch)
        _patch_llm(monkeypatch, model_name="fake-model-x")
        cfg = {"OPENAI_API_KEY": "sk-fake", "DB_ADAPTER": "dual"}
        r1 = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")

        _patch_llm(monkeypatch, model_name="fake-model-y")
        r2 = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")

        assert r1["generation_metadata"]["model"] == "fake-model-x"
        assert r2["generation_metadata"]["model"] == "fake-model-y"
        assert r1["generation_metadata"]["prompt_hash"] == r2["generation_metadata"]["prompt_hash"]


class TestInputHashDeterminism:
    def test_same_input_same_hash(self):
        h1 = W._compute_input_hash(POST, "eligibility")
        h2 = W._compute_input_hash(dict(POST), "eligibility")
        assert h1 == h2

    def test_whitelist_field_change_changes_hash(self):
        h1 = W._compute_input_hash(POST, "eligibility")
        changed = dict(POST)
        changed["formula"] = "different_formula"
        h2 = W._compute_input_hash(changed, "eligibility")
        assert h1 != h2

    def test_key_order_does_not_affect_hash(self):
        """dict 삽입 순서를 바꿔도(같은 값이면) 동일 해시 — sort_keys=True 검증."""
        reordered = {
            "example_context": POST["example_context"],
            "output_schema": POST["output_schema"],
            "input_schema": POST["input_schema"],
            "formula": POST["formula"],
            "category": POST["category"],
            "name": POST["name"],
            "slug": POST["slug"],
        }
        h1 = W._compute_input_hash(POST, "eligibility")
        h2 = W._compute_input_hash(reordered, "eligibility")
        assert h1 == h2


class TestTimestamp:
    def test_completed_not_before_started(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual"}
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        gm = result["generation_metadata"]
        assert gm["generation_completed_at"] >= gm["generation_started_at"]


class TestConfigSource:
    def test_manual_cfg_is_unknown(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual"}  # load_config()를 거치지 않은 수동 cfg
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        assert result["generation_metadata"]["config_source"] == "unknown"

    def test_load_config_marker_is_recognized(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual", "_config_source": "load_config"}
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        assert result["generation_metadata"]["config_source"] == "load_config"


class TestDriverId:
    def test_explicit_driver_id_recorded(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual"}
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility",
                                          driver_id="test-driver")
        assert result["generation_metadata"]["driver_id"] == "test-driver"

    def test_omitted_driver_id_defaults_to_unknown(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual"}
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        assert result["generation_metadata"]["driver_id"] == "unknown"


class TestExistingReturnContractPreserved:
    """기존 반환 dict의 key/semantic이 metadata 추가로 변경되지 않았는지 확인."""

    def test_existing_keys_unchanged(self, monkeypatch):
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual"}
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="eligibility")
        for key in ("slug", "name", "intent", "article_content", "raw_article_content",
                   "len", "blocked", "integrity_passed", "integrity_failed",
                   "legal_current_fails", "faq_duplicate_qa"):
            assert key in result
        assert result["faq_duplicate_qa"]["severity"] == "minor"
        assert result["faq_duplicate_qa"]["blocking"] is False
        assert result["slug"] == "severance-pay"
        assert result["blocked"] is False

    def test_positional_call_without_driver_id_still_works(self, monkeypatch):
        """기존 호출부(driver_id 미지정)가 그대로 작동하는지 확인."""
        _patch_gates_pass(monkeypatch)
        cfg = {"DB_ADAPTER": "dual"}
        result = W.auto_generate_blog_all(cfg, POST, save=False, intent="calculator")
        assert result["intent"] == "calculator"
        assert "generation_metadata" in result
