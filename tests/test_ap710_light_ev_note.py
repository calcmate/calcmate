# -*- coding: utf-8 -*-
"""AP-7.10: 경차 겸 전기·수소차 안내가 운영 JS의 동작과 같다."""
import html
import json
import re
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import deployed_in

from scripts import fix_light_ev_note as F

PAGE = Path(__file__).resolve().parent.parent / "data" / "workspace" / "_site" / F.CAR
NODE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0


def test_page_explains_single_larger_exemption():
    page = html.unescape((PAGE / "index.html").read_text(encoding="utf-8"))
    assert "제180조" in page
    if deployed_in(2026):    # 2027년 문구는 AP-7.2 교체안을 따른다
        assert F.NEW in page
    assert "결과를 제공하지 않습니다" not in page


@pytest.mark.skipif(not NODE, reason="Node.js not installed")
def test_operating_js_applies_only_the_larger_exemption():
    from modules.js_node_runner import run_calculator
    script = (PAGE / "script.js").read_text(encoding="utf-8")
    rules = json.loads(re.search(r'var RULES = (\{"free_price".*\});', script).group(1))
    assert rules["hydrogen"]["cap"] == 1_400_000 > rules["electric"]["cap"] == 900_000 > rules["light"]["cap"]   # 2027년 배포본
    results, meta = run_calculator(F.CAR, [{"car_price": 40_000_000, "car_type": 2, "eco_type": e, "vat_type": 2} for e in (1, 2)])
    assert meta["ok"], meta
    for key, out in zip(("electric", "hydrogen"), results):
        caps = [rules[k]["cap"] for k in ("light", key) if rules[k]["active"]]
        assert out["standard_acquisition_tax"] == 1_600_000
        assert out["exemption_amount"] == max(caps)
