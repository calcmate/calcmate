# -*- coding: utf-8 -*-
"""tests/content_pipeline_test.py — Pipeline 테스트"""
import pytest
import json
from unittest.mock import patch
from content_pipeline.orchestrator import ContentPipelineOrchestrator
from content_pipeline.publish_gate import PublishGate
from content_pipeline.publisher_base import NullPublisher

@pytest.fixture(autouse=True)
def isolated_pipeline_logs(monkeypatch, tmp_path):
    """save_log()가 저장소 logs/content_pipeline/ 대신 테스트 전용 tmp 디렉터리에 쓰게 한다
    (CQ24-TEST-ISOLATION-FIX-01: 전체 실행 시 추적 로그 14개 덮어쓰기 재발 방지)."""
    log_dir = tmp_path / "content_pipeline_logs"
    log_dir.mkdir()
    original = ContentPipelineOrchestrator.save_log
    monkeypatch.setattr(ContentPipelineOrchestrator, "save_log",
                        lambda self, state, _repo_dir: original(self, state, log_dir))
    return log_dir

@pytest.fixture
def orchestrator(monkeypatch):
    # DI: 실제 WordPressPublisher 대신 NullPublisher를 명시적으로 주입한다.
    # P0-4: content_pipeline/engine_adapter.py::run_content_generation()이
    # auto_generate_all({}, ...)을 빈 cfg로 호출한다 — 예전에는 OPENAI_API_KEY 부재 시
    # content/calculator/writer.py::generate_article()이 계산기 종류와 무관한 하드코딩
    # mock 본문을 반환해 이 빈 cfg 호출도 "성공"으로 흘러갔지만, 그 mock 자체가
    # cross-calculator contamination 버그였기에 P0-4에서 제거되었다(진짜 예외를 던짐).
    # 이 테스트 파일들은 실제 AI 호출 여부를 검증하는 게 아니라 orchestrator의 단계별
    # 상태 전이를 검증하는 것이 목적이므로, 실제 AI 호출 대신 더미 본문으로 대체한다.
    monkeypatch.setattr("content.calculator.writer.generate_article", lambda *a, **kw: "<p>dummy</p>")
    return ContentPipelineOrchestrator(gate=PublishGate(publisher=NullPublisher()))

def test_pipeline_success(orchestrator):
    """Test 1: 정상 Pipeline 실행"""
    with patch.object(orchestrator.adapter, 'run_h4a_quality', return_value={"status": "PASS", "data": {}}):
        state = orchestrator.run("calc1", {})
        assert state.data["status"] == "SUCCESS"
        assert len(state.data["results"]) >= 4 # H4B, CONTENT, H3, H4A

def test_pipeline_failure(orchestrator):
    """Test 2: 중간 stage 실패"""
    state = orchestrator.run("calc1", {}, mock_fail_stage="H3_FAQ")
    assert state.data["status"] == "FAILED"
    assert "Stage H3_FAQ failed" in state.data["errors"]
    assert "H3_FAQ" not in state.data["results"]

def test_example_context_builder_uses_verified_examples_schema():
    """S6-1: ExampleContextBuilder가 운영 example_builder와 같은 스키마를 반환한다."""
    from content_pipeline.example_context_builder import ExampleContextBuilder
    from content.calculator.example_builder import build_example_context

    built = ExampleContextBuilder().build("weekly-holiday-allowance")
    assert built == build_example_context({"slug": "weekly-holiday-allowance"})
    assert set(built.keys()) == {"verified_examples", "facts", "engine_provenance"}
    assert built["verified_examples"][0]["result"]["weekly_holiday_pay"] == 10320 * (40 / 40) * 8
    # 기존 레거시 스키마 키는 남지 않는다.
    for legacy_key in ("calculator", "calculation_result", "example_type", "source"):
        assert legacy_key not in built


def test_example_context_builder_wraps_given_inputs_and_result():
    """S6-1: inputs/result를 직접 주면 verified_examples 구조로 감싼다."""
    from content_pipeline.example_context_builder import ExampleContextBuilder

    built = ExampleContextBuilder().build("calc1", {"a": 1}, {"b": 2})
    assert built == {"verified_examples": [{"inputs": {"a": 1}, "result": {"b": 2}}], "facts": []}


def test_example_context_builder_unregistered_calculator_returns_empty():
    """S6-1: provider가 없는 계산기는 빈 dict를 반환한다."""
    from content_pipeline.example_context_builder import ExampleContextBuilder

    assert ExampleContextBuilder().build("no-such-calculator") == {}


def test_engine_adapter_uses_example_builder_not_test_module(monkeypatch):
    """S6-1: EngineAdapter가 테스트 모듈 import와 하드코딩 계산을 쓰지 않고
    운영 example_builder 호출 결과를 example_context로 반환한다."""
    from pathlib import Path
    from content_pipeline.engine_adapter import EngineAdapter

    src = Path("content_pipeline/engine_adapter.py").read_text(encoding="utf-8")
    assert "tests.test_weekly_holiday_compute" not in src
    assert "compute_weekly_allowance" not in src

    ctx = {"verified_examples": [{"inputs": {"x": 1}, "result": {"y": 2}}], "facts": []}
    called = {}

    def _fake_build(calc):
        called["slug"] = calc.get("slug")
        return ctx

    monkeypatch.setattr("content.calculator.example_builder.build_example_context", _fake_build)
    adapter = EngineAdapter()
    res = adapter.run_h4b("weekly-holiday-allowance", {})
    assert res["status"] == "PASS"
    assert called["slug"] == "weekly-holiday-allowance"
    assert res["data"]["example_context"] == ctx


def test_pipeline_log_saved(orchestrator, isolated_pipeline_logs):
    """Test 3: state 저장 확인 (저장 위치는 테스트 전용 tmp 디렉터리)"""
    calc_id = "calc2"
    orchestrator.run(calc_id, {}, mock_fail_stage="CONTENT_GENERATION")

    log_file = isolated_pipeline_logs / f"pipeline_p_{calc_id}.json"
    assert log_file.exists()
    
    with open(log_file, "r", encoding="utf-8") as f:
        log_data = json.load(f)
        assert log_data["status"] == "FAILED"
        assert "CONTENT_GENERATION" in log_data["current_stage"]
