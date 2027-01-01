# -*- coding: utf-8 -*-
"""CQ-19: 전월세 비교 정답이 산식 숫자와 방향의 오류를 잡는지 확인한다. AP-9.1에서 내 돈과 대출을 나누었다."""
import shutil

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_jeonse

SLUG = "jeonse-vs-monthly"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")


def test_answers_recompute():
    results = verify_jeonse()
    assert len(results) == 24
    assert [r for r in results if not r[3]] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert EP.evaluate_engine_parity(SLUG, JS)["status"] == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("old, new", [
    ("UNIT = 12000000", "UNIT = 12012000"), ("UNIT = 12000000", "UNIT = 11988000"),
    ("savings_rate * 10000)", "savings_rate * 10001)"), ("loan_rate * 10000)", "loan_rate * 10001)"),
    ('out["monthly_gap"] * 24', 'out["monthly_gap"] * 25'),
    ('out["wolse_monthly"] - out["jeonse_monthly"]', 'out["jeonse_monthly"] - out["wolse_monthly"]'),   # 유불리 방향
    ("wolse_amount * UNIT + cost(wolse_deposit)", "wolse_amount * UNIT"),                              # 월세보증금 누락
    ("Math.min(own, deposit) * S", "deposit * S"),                                                     # 대출금에도 예금 이자
    ("Math.max(deposit - own, 0) * L", "deposit * L"),                                                 # 내 돈에도 대출 이자
    ("own = allOwn ? most : own_money", "own = own_money || most"),                                    # 0원을 빈칸으로 읽음
])
def test_wrong_rule_is_caught(old, new):
    assert JS.count(old) == 1
    assert EP.evaluate_engine_parity(SLUG, JS.replace(old, new))["status"] == EP.MISMATCH
