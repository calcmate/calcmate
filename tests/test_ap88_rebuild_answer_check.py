# -*- coding: utf-8 -*-
"""AP-8.8: 전체 재빌드와 예약 실행도 단일 Build처럼 틀린 계산 결과를 막는다(정답 비교).

이전에는 중개보수 요율을 틀리게 넣어도 전체 재빌드의 검사를 통과했다.
"""
import importlib.util
from pathlib import Path

import pytest

import modules.content_examples as CE
import modules.review_center as RC
from modules.app_generator import generate_js
from modules.registry_loader import load_registry

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("_rebuild_site_ap88", ROOT / "scripts" / "_rebuild_site.py")
RS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RS)

SLUG = "real-estate-brokerage-fee"


@pytest.fixture(autouse=True)
def other_checks_pass(monkeypatch):
    monkeypatch.setattr(RC, "pre_build_qa",
                        lambda *a, **k: [{"step": n, "passed": True, "skipped": False} for n in range(1, 11)])


def _gate(js, slug=SLUG, html=""):
    return RS._default_gate({"slug": slug}, {}, {"index.html": html, "script.js": js}, Path("absent"))


def test_right_rates_pass():
    assert _gate(generate_js(load_registry()[SLUG], {})) == (True, [])


def test_wrong_brokerage_rate_is_blocked():
    js = generate_js(load_registry()[SLUG], {})
    wrong = js.replace("[900000000, 4, null]", "[900000000, 5, null]")
    assert wrong != js
    assert _gate(wrong) == (False, ["정답 비교"])


def test_undetermined_is_reported_not_blocked(capsys):
    assert _gate("", slug="no-answers-registered") == (True, [])
    assert "판정 불가" in capsys.readouterr().out


def test_content_example_result_never_changes_gate(monkeypatch, capsys):
    js = generate_js(load_registry()["four-insurances"], {})
    assert _gate(js, "four-insurances", "<h2>계산 예시</h2><h3>예시 1</h3>") == (True, [])
    assert "불일치" in capsys.readouterr().out
    monkeypatch.setattr(CE, "check_calculator", lambda *a, **k: 1 / 0)
    assert _gate(js, "four-insurances") == (True, [])
