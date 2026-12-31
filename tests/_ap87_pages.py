# -*- coding: utf-8 -*-
"""AP-8.7 시험용 페이지. 계산기 정보는 CI용 자료, 표시 정의는 tests/fixtures/page_display를 쓴다(DB·_site 사용 안 함)."""
import json
from pathlib import Path

from modules import app_generator as AG, page_display as PD

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "page_display"
SLUGS = sorted(p.stem for p in FIXTURES.glob("*.yaml"))
CFG = {"SITE_URL": "https://calcmate.kr", "GA4_MEASUREMENT_ID": "G-TEST"}


def calculators():
    data = json.loads((ROOT / "config" / "ci_dryrun_calculators.json").read_text(encoding="utf-8"))
    return {c["slug"]: dict(c) for c in data}


def sample(slug):
    """시험용 사본. 실업급여는 엔진이 이미 주는 지급일수를 결과 항목으로 등록한다. FAQ가 든 본문은 뺀다."""
    c = calculators()[slug]
    c["article_content"] = ("<h2>누가 쓸 수 있나요</h2><p>시험용 본문입니다.</p>" + PD.CRITERIA_MARK
                            + "<h2>자주 하는 실수</h2><p>시험용 본문입니다.</p>")
    c["faq"] = json.dumps([{"question": "시험용 질문인가요?", "answer": "네, 시험용입니다."}], ensure_ascii=False)
    if slug == "unemployment-benefit":
        c["output_schema"] = json.dumps({"total_benefit": "number", "daily_benefit": "number", "benefit_days": "number"})
        labels = c.get("labels") or {}
        labels = json.loads(labels) if isinstance(labels, str) else dict(labels)
        c["labels"] = json.dumps({**labels, "benefit_days": "받는 날수(일)"}, ensure_ascii=False)
    return c


def build(slug, monkeypatch=None):
    """(계산기, 표시 정의, 3개 파일). monkeypatch가 없으면 부르는 쪽이 DISPLAY_DIR을 바꿔 둬야 한다."""
    if monkeypatch is not None:
        monkeypatch.setattr(PD, "DISPLAY_DIR", FIXTURES)
    c = sample(slug)
    return c, PD.load_display(slug), AG.generate_calculator(c, CFG)
