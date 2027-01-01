# -*- coding: utf-8 -*-
"""AP-8.8: READY 승격은 정답 비교가 일치(MATCH)한 계산기만 허용한다.

이전에는 정답과 다른 결과(MISMATCH)와 비교 중 오류가 그대로 통과했다. 운영 DB·Registry·_site는 쓰지 않는다.
"""
import pytest
import yaml

import modules.app_factory as AF
from modules.app_generator import generate_js
from modules.registry_loader import load_registry

SLUG = "real-estate-brokerage-fee"
RIGHT = generate_js(load_registry()[SLUG], {})
WRONG = RIGHT.replace("[900000000, 4, null]", "[900000000, 5, null]")      # 주택 매매 2억~9억원 0.4% → 0.5%


class _Repo:
    calc = {"id": "1", "slug": SLUG}

    def __init__(self, db):
        pass

    def get_by_slug(self, slug):
        return self.calc


@pytest.fixture
def promote(tmp_path, monkeypatch):
    """스크립트를 받아 승격을 시도하고 (성공 여부, 안내, Registry 상태)를 돌려준다."""
    entry = {"source": "app_factory", "status": "HOLD", "category": "세금/세법",
             "review_checklist": [{"id": "a", "severity": "critical", "label": "확인", "checked": True}]}
    path = tmp_path / f"{AF._category_to_af_yaml(entry['category'])}.yaml"
    path.write_text(yaml.dump({SLUG: entry}, allow_unicode=True), encoding="utf-8")
    monkeypatch.setattr(AF, "_REG_DIR", tmp_path)
    monkeypatch.setattr(AF, "_has_successful_build", lambda slug: True)
    monkeypatch.setattr("modules.registry_loader.load_registry_v3", lambda force=False: {SLUG: entry})
    monkeypatch.setattr("modules.content_gate.storage.content_gate_transition_allowed", lambda *a, **k: True)
    monkeypatch.setattr("adapters.db.factory.get_calculator_storage_adapter", lambda cfg: None)
    monkeypatch.setattr("repositories.calculator_repository.CalculatorRepository", _Repo)

    def run(script):
        def read(cfg, calc):
            if isinstance(script, Exception):
                raise script
            return {"script.js": script} if script else {}
        monkeypatch.setattr("modules.site_snapshot.read_site_snapshot", read)
        ok, message = AF.promote_to_ready(SLUG)
        return ok, message, yaml.safe_load(path.read_text(encoding="utf-8"))[SLUG]["status"]
    return run


def test_matching_calculator_is_promoted(promote):
    ok, message, status = promote(RIGHT)
    assert ok and status == "READY", message


def test_wrong_rate_is_not_promoted(promote):
    assert WRONG != RIGHT
    ok, message, status = promote(WRONG)
    assert not ok and status == "HOLD"
    assert "정답과 다릅니다" in message


@pytest.mark.parametrize("script", [OSError("읽기 실패"), "", "throw new Error('x')"])
def test_unchecked_calculator_stays_on_hold(promote, script):
    ok, message, status = promote(script)
    assert not ok and status == "HOLD"
    assert "HOLD 유지" in message


def test_calculator_missing_from_db_stays_on_hold(promote, monkeypatch):
    monkeypatch.setattr(_Repo, "calc", None)
    ok, _, status = promote(RIGHT)
    assert not ok and status == "HOLD"


def test_calculator_without_answers_is_not_promoted(promote, monkeypatch):
    monkeypatch.setattr("modules.engine_parity._PARITY_TARGETS", {})
    ok, message, status = promote(RIGHT)
    assert not ok and status == "HOLD" and "NO_GT_REGISTERED" in message
