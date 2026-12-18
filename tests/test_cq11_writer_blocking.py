"""CQ-11: content generation blocks save on content↔engine mismatch."""
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import content.calculator.writer as W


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


def test_cq11_mismatch_blocks_save():
    res, repo = _run_writer("<p>실업급여 99999원</p>")
    assert res["_content_parity_passed"] is False
    assert res.get("_saved") is False
    assert res.get("_save_blocked") == "content_parity_mismatch"
    assert len(repo.calls) == 0


def test_cq11_consistent_saves():
    res, repo = _run_writer("<p>일일 구직급여 66048원</p>")
    assert res["_content_parity_passed"] is True
    assert res["_saved"] is True
    assert len(repo.calls) == 1