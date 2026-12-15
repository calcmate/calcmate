# -*- coding: utf-8 -*-
"""tests/test_calculator_schema_validation_gate.py

STEP42: modules.app_factory._save_app_locked()에 추가한 스키마 값 검증
Hard Gate의 통합 테스트. 실제 AI API 호출 없음(_chat monkeypatch), 실제
DB/Registry에는 쓰지 않음 — tests/test_step_4h4_app_factory_concurrency.py의
격리 fixture(_setup)와 tests/test_ca1b4_p1b_scope_exclusions_prompt.py의
GPT mock(_capture_chat)을 그대로 재사용한다(새 mock infra를 만들지 않음).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import modules.app_factory as af
from modules.app_factory import save_app, _save_app_locked, generate_app
from tests.test_step_4h4_app_factory_concurrency import _setup
from tests.test_ca1b4_p1b_scope_exclusions_prompt import _capture_chat

CFG = {"DB_ADAPTER": "memory"}

_CONTAMINATED_SPEC = (
    '{"calculator_type":"general","input_schema":{"height_cm":0,"weight_kg":0},'
    '"output_schema":{"bmi":0.0},"formula":"height_cm","labels":{}}'
)


def _minimal_app(input_schema, output_schema):
    return {
        "name": "테스트 계산기", "category": "테스트", "calculator_type": "general",
        "html": "<html></html>", "css": "", "js": "",
        "seo_title": "T", "seo_desc": "D", "faq": [],
        "formula": "a", "labels": {},
        "input_schema": input_schema, "output_schema": output_schema,
        "tier": 2,
        # CQ-05 Mode A Hard-Gate 통과용 — 이 파일은 그 뒤의 스키마 값 검증 게이트만 검증한다.
        "formula_status": "operator_confirmed",
    }


# ── generate_app() -> save_app() 전체 파이프라인(GPT mock 재사용) ────────

def test_valid_spec_from_gpt_saves_successfully(monkeypatch, tmp_path):
    reg_dir, shared_rows, fake_db = _setup(monkeypatch, tmp_path, chat_mock=False)
    monkeypatch.setattr(af, "_chat", _capture_chat([]))  # 기본(_DEFAULT_SPEC, 유효) 사용

    app = generate_app(CFG, "테스트 계산기A", category="테스트", desc="", tier=2)
    app["formula_status"] = "operator_confirmed"  # CQ-05 Mode A Hard-Gate 통과용
    ok, msg = save_app(CFG, app, slug="test-calc-a")

    assert ok, msg
    assert len(shared_rows) == 1


def test_contaminated_spec_from_gpt_is_blocked_by_gate(monkeypatch, tmp_path):
    """STEP41 재현 — GPT가 bmi-calculator와 동일한 literal 0 스펙을 반환하면
    이번 STEP42 게이트가 저장을 차단해야 한다(과거엔 그대로 저장됐음)."""
    reg_dir, shared_rows, fake_db = _setup(monkeypatch, tmp_path, chat_mock=False)
    monkeypatch.setattr(af, "_chat", _capture_chat([], spec_text=_CONTAMINATED_SPEC))

    app = generate_app(CFG, "테스트 계산기B", category="테스트", desc="", tier=2)
    app["formula_status"] = "operator_confirmed"  # CQ-05 Mode A Hard-Gate 통과용
    ok, msg = save_app(CFG, app, slug="test-calc-b")

    assert not ok
    assert "스키마 검증 실패" in msg
    assert len(shared_rows) == 0  # 템플릿/계산기 어느 쪽도 저장되지 않음(원자적 차단)


# ── _save_app_locked() 직접 호출(GPT 경유 없이 게이트 자체만 확인) ───────

def test_save_app_locked_rejects_zero_literal_schema(monkeypatch, tmp_path):
    reg_dir, shared_rows, fake_db = _setup(monkeypatch, tmp_path, chat_mock=False)
    app = _minimal_app({"height_cm": 0, "weight_kg": 0}, {"bmi": 0.0})

    ok, msg = _save_app_locked(CFG, app, slug="direct-bad")

    assert not ok
    assert "스키마 검증 실패" in msg
    assert len(shared_rows) == 0


def test_save_app_locked_accepts_valid_schema(monkeypatch, tmp_path):
    reg_dir, shared_rows, fake_db = _setup(monkeypatch, tmp_path, chat_mock=False)
    app = _minimal_app({"avg_monthly_wage": "number", "start_date": "date"},
                        {"severance_pay": "number"})

    ok, msg = _save_app_locked(CFG, app, slug="direct-good")

    assert ok, msg
    assert len(shared_rows) == 1


def test_save_app_locked_accepts_tier2b_style_dict_schema(monkeypatch, tmp_path):
    """military-discharge-date류 dict 형태는 계속 통과해야 한다(회귀 방지)."""
    reg_dir, shared_rows, fake_db = _setup(monkeypatch, tmp_path, chat_mock=False)
    app = _minimal_app(
        {"enlistment_date": {"type": "date", "label": "입영일"},
         "branch": {"type": "select", "label": "군별", "options": ["army", "navy"]}},
        {"discharge_date": {"label": "예상 전역일"}},
    )

    ok, msg = _save_app_locked(CFG, app, slug="direct-tier2b")

    assert ok, msg
    assert len(shared_rows) == 1
