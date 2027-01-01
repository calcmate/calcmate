"""CQ-11: content generation blocks save on content↔engine mismatch."""
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import pytest

import content.calculator.writer as W
from deployed_snapshot import use_build


class FakeRepo:
    def __init__(self, db=None):
        self.calls = []

    def update_generated(self, cid, data):
        self.calls.append((cid, dict(data)))


def _run_writer(article_html):
    fake_provider = MagicMock()
    fake_provider.chat.return_value = (article_html, 100)
    repo = FakeRepo()
    with patch.object(W, "build_provider_for_role", return_value=(fake_provider, "fake-model")), \
         patch.object(W, "generate_faq", return_value=[]), \
         patch.object(W, "_seo_pair", return_value={"seo_title": "t", "seo_description": "d"}), \
         patch.object(W, "_image_pair", return_value={"thumbnail": "", "body": ""}), \
         patch("adapters.db.factory.get_db_adapter", return_value=MagicMock()), \
         patch("repositories.calculator_repository.CalculatorRepository", return_value=repo):
        calc = {"slug": "unemployment-benefit", "name": "실업급여 계산기", "id": "test-id"}
        res = W.auto_generate_all({"OPENAI_API_KEY": "fake"}, calc, save=True, auto_review=False)
    return res, repo


@pytest.fixture(autouse=True)
def _no_example_file(monkeypatch):
    """CQ-11 숫자 비교는 예시 파일이 없는 계산기에 쓴다(있으면 test_ap83의 문장 비교)."""
    monkeypatch.setattr("modules.content_examples.load_spec", lambda slug, spec_dir=None: None)


def test_cq11_mismatch_blocks_save():
    res, repo = _run_writer("<p>실업급여 99999원</p>")
    assert res["_content_parity_passed"] is False
    assert res.get("_saved") is False
    assert res.get("_save_blocked") == "content_parity_mismatch"
    assert len(repo.calls) == 0


def test_cq11_consistent_saves(monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-31")
    res, repo = _run_writer("<p>일일 구직급여 66048원</p>")
    assert res["_content_parity_passed"] is True
    assert res["_saved"] is True
    assert len(repo.calls) == 1


# ── 2027년 이직자 상한은 70,568.64원(고용보험법 시행령 제68조제1항, 대통령령 제37052호), 2026년 이직자 상한은 68,100원이다 ──
@pytest.mark.parametrize("as_of,article,passed", [
    ("2027-01-01", "<p>구직급여 상한액은 68,100원입니다.</p>", False),                     # 2026년 이직자 상한
    ("2027-01-01", "<p>상한액 <strong>70,568.64원</strong>, 하한액 68,480원</p>", True),
    ("2027-01-01", "<p>하한액은 68,100원입니다.</p>", False),                          # 이름이 틀림
    ("2027-01-01", "<p>하루 68,100원을 받습니다.</p>", False),                         # 계산 결과로 적음
    ("2027-01-01", "<p>상한액은 68,100원이고 하루 68,100원을 받습니다. 계산하면 하루 구직급여가 68,100원</p>", False),
    ("2027-01-01", "<p>상한액은 68,100원입니다. 예시 결과는 99,999원입니다.</p>", False),   # 틀린 예시는 계속 막는다
    ("2027-01-01", "<p>상한액은 66,000원입니다.</p>", False),
    ("2027-01-01", "<p>상한액은 70,568.64원입니다.</p>", True),
    ("2026-12-31", "<p>상한액은 68,100원입니다.</p>", True),
    ("2026-12-31", "<p>상한액은 68,480원입니다.</p>", False),
])
def test_current_limits_are_not_treated_as_wrong_results(monkeypatch, tmp_path, as_of, article, passed):
    use_build(monkeypatch, tmp_path, as_of)
    res, repo = _run_writer(article)
    assert res["_content_parity_passed"] is passed, res["_content_parity_detail"]
    assert len(repo.calls) == (1 if passed else 0)
