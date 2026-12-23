# -*- coding: utf-8 -*-
"""AP-6.2 영향 계산기 재검증. 네트워크와 텔레그램을 쓰지 않는다."""
import copy
import json
import shutil
from datetime import date, datetime, timedelta

import pytest

from modules import impact_recheck as IR
from modules import law_watch as LW

NOW = datetime(2026, 12, 30, 9, 0, tzinfo=LW.KST)
TODAY = NOW.date()
ITEM = {"name": "시험법", "number": "법률 제1호", "effective": ["2027-01-01"], "check": "제1조",
        "calculators": ["four-insurances"]}
OK = {"code": {"status": "MATCH", "reason": None, "cases": 5, "mismatches": []},
      "deployed": {"status": "MATCH", "reason": None, "cases": 5, "mismatches": []},
      "answers": {"total": 5, "matched": 5}}


def row(**kw):
    r = copy.deepcopy(OK)
    for k, v in kw.items():
        r[k].update(v)
    return r


# ── 영향 계산기 찾기 ─────────────────────────────────────────────────

def test_watchlist_covers_every_registry_link():
    """Registry가 법령에 연결한 계산기가 감시 목록에서 빠지지 않는다."""
    for t in LW.load_watchlist()["targets"]:
        assert set(IR.affected(t)) == set(t["calculators"]), t["name"]


def test_registry_link_is_added(monkeypatch):
    from modules import registry_loader as RL
    monkeypatch.setattr(RL, "load_legal_master", lambda: {"x": {"law": "시험 법"}, "y": {"law": "다른 법"}})
    monkeypatch.setattr(RL, "find_impacted", lambda e: {"x": ["severance-pay"], "y": ["bmi-calculator"]}[e])
    assert IR.affected({"name": "시험법", "calculators": ["four-insurances"]}) == ["four-insurances", "severance-pay"]


# ── 판정 ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("r, future, problem, word", [
    (row(), True, False, "5건 통과"),
    (row(deployed={"status": "MISMATCH"}), True, True, "다시 만들어야"),
    (row(deployed={"status": "MISMATCH"}), False, True, "공개 페이지가 정답과 다름"),
    (row(code={"status": "MISMATCH"}), True, True, "계산 코드가 정답과 다름"),
    (row(code={"status": "UNDETERMINED", "reason": "NODE_TIMEOUT"}), False, True, "판정 불가"),
    (row(deployed={"status": "UNDETERMINED", "reason": "JS_MISSING"}), False, True, "판정 불가"),
    (row(code={"status": "UNDETERMINED", "reason": "GT_NO_CASE_FOR_AS_OF"}), True, True, "정답이 없음"),
    (row(answers={"matched": 4}), False, True, "정답 확인 필요"),
    (row(answers={"total": 0, "matched": 0}), False, True, "정답 확인 필요"),
    (row(code={"status": "SKIPPED"}), False, False, "통과"),
    (row(code={"status": "SKIPPED"}, deployed={"status": "MISMATCH"}), True, True, "공개 페이지가 정답과 다름"),
])
def test_judge(r, future, problem, word):
    got, text = IR.judge(r, future)
    assert got is problem and word in text


def test_dates_today_and_future_only():
    calls = {}
    items = [dict(ITEM, effective=["2020-01-01", "2027-01-01", "2027-07-01"]),
             dict(ITEM, effective=["2027-01-01"], calculators=["severance-pay"])]

    def run(slugs, d):
        calls[d] = slugs
        return {s: row() for s in slugs}
    IR.recheck(items, TODAY, run=run)
    assert calls == {"2026-12-30": ["four-insurances", "severance-pay"],
                     "2027-01-01": ["four-insurances", "severance-pay"], "2027-07-01": ["four-insurances"]}


# ── 실제 검증 (별도 프로세스) ─────────────────────────────────────────

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


@needs_node
def test_real_recheck_reads_values_for_each_date():
    """요율 기준일이 하위 프로세스에 전달되어 연도별 정답으로 비교된다."""
    slugs = ["four-insurances", "military-discharge-date", "severance-pay"]
    for d in ("2026-12-14", "2027-01-01"):
        out = IR.check_on(slugs, d)
        for s in slugs:
            assert out[s]["answers"]["matched"] == out[s]["answers"]["total"] > 0, s
            assert out[s]["code"]["status"] == ("SKIPPED" if s in IR.DB_FORMULA else "MATCH"), (d, s)
        assert out["military-discharge-date"]["deployed"]["status"] == "MATCH"
        from deployed_snapshot import deployed_in
        expected = "MATCH" if deployed_in(int(d[:4])) else "MISMATCH"
        assert out["four-insurances"]["deployed"]["status"] == expected, d


def test_every_watched_calculator_can_be_checked():
    from modules.engine_parity import discover_parity_targets
    from modules.registry_loader import load_registry
    from scripts.verify_engine_parity_gt import VERIFIERS
    slugs = {s for t in LW.load_watchlist()["targets"] for s in t["calculators"]}
    assert IR.DB_FORMULA <= slugs
    assert slugs <= set(discover_parity_targets()) & set(load_registry()) & set(dict(VERIFIERS))


@pytest.mark.parametrize("code, out", [(1, ""), (0, "표시 없음"), (0, "__RECHECK__{}__RECHECK__"),
                                       (0, "__RECHECK__깨짐__RECHECK__")])
def test_incomplete_check_is_an_error(monkeypatch, code, out):
    monkeypatch.setattr(IR.subprocess, "run", lambda *a, **k: type("R", (), {
        "returncode": code, "stdout": out, "stderr": "오류"})())
    with pytest.raises(IR.RecheckError):
        IR.check_on(["four-insurances"], "2027-01-01")


def test_timeout_is_an_error(monkeypatch):
    def slow(*a, **k):
        raise IR.subprocess.TimeoutExpired("x", 1)
    monkeypatch.setattr(IR.subprocess, "run", slow)
    with pytest.raises(IR.RecheckError):
        IR.check_on(["four-insurances"], "2027-01-01")


def test_run_writes_report_only_under_legal_folder(tmp_path, monkeypatch):
    bad = row(deployed={"status": "MISMATCH", "mismatches": ["four-insurances#1 np: 정답 1, 결과 2"]})
    monkeypatch.setattr(IR, "recheck", lambda items, today: [
        {"slug": "four-insurances", "as_of": "2027-01-01", "problem": True, "text": "다시", "detail": bad}])
    lines = IR.run({"_root": str(tmp_path)}, [ITEM], NOW)
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert [p.parent.relative_to(tmp_path).as_posix() for p in files] == ["data/legal/impact_reports"]
    text = files[0].read_text(encoding="utf-8")
    assert "정답 1, 결과 2" in text and "제1조" in text and IR.NOTE in text
    assert "⚠️ 2027-01-01" in lines[0] and files[0].name in lines[-1]


# ── 감시와 연결 ──────────────────────────────────────────────────────

class Watch:
    """새 공포가 하나 있는 감시."""
    T = {"id": "1", "kind": "법령", "name": "시험법", "calculators": ["four-insurances"], "check": "제1조"}

    def __init__(self, root):
        self.cfg, self.sent, self.runs = {"_root": str(root)}, [], []
        self.fail = self.mute = False
        self.now = NOW

    def notify(self, cfg, level, title, detail="", event=""):
        self.sent.append(title)
        return not (self.mute and "재검증" in title)

    def recheck(self, cfg, items, now):
        self.runs.append(items)
        if self.fail:
            raise IR.RecheckError("끝내지 못함")
        return ["■ 4대보험 계산기\n✅ 통과"]

    def run(self, stop=None):
        self.now += timedelta(hours=12)
        page = "시험법 [시행 2027. 1. 1.] [법률 제2호 2026. 12. 29., 일부개정]"
        return LW.run_once(self.cfg, fetch=lambda t: page, notify=self.notify, now=self.now, stop=stop, recheck=self.recheck,
                           watchlist={"confirmed_through": "2026-12-22", "targets": [self.T]})

    @property
    def pending(self):
        return LW.load_state(self.cfg).get("_recheck")


@pytest.fixture
def w(tmp_path):
    return Watch(tmp_path)


def test_new_law_triggers_one_recheck(w):
    w.run()
    assert len(w.runs) == 1 and w.runs[0][0]["effective"] == ["2027-01-01"]
    assert w.runs[0][0]["calculators"] == ["four-insurances"]
    assert [t.split(" (")[0] for t in w.sent] == ["법령 개정 공포", "영향 계산기 재검증 결과"]
    assert w.pending is None
    w.run()
    assert len(w.runs) == 1 and len(w.sent) == 2


def test_failed_recheck_is_retried_and_reported_once(w):
    w.fail = True
    for _ in range(5):
        w.run()
    assert len(w.runs) == 5 and w.pending["items"]
    assert sum("실패가 이어짐" in t for t in w.sent) == 1
    assert sum("개정 공포" in t for t in w.sent) == 1, "법령 알림은 되풀이하지 않는다"
    w.fail = False
    w.run()
    assert w.pending is None and "재검증 결과" in w.sent[-1]


def test_unsent_result_is_retried(w):
    w.mute = True
    w.run()
    assert w.pending
    w.mute = False
    w.run()
    assert w.pending is None and len(w.runs) == 2


def test_stop_request_leaves_recheck_for_next_run(w):
    class Stop:                       # 법령을 읽은 뒤에 중지 요청이 온 상황
        calls = 0

        def is_set(self):
            self.calls += 1
            return self.calls > 1
    w.run(stop=Stop())
    assert not w.runs and w.pending
    json.dumps(w.pending)
    w.run()
    assert len(w.runs) == 1 and w.pending is None


def test_recheck_module_has_no_write_path_to_calculators():
    """재검증은 보고서 말고는 아무것도 쓰지 않는다."""
    src = (IR.ROOT / "modules" / "impact_recheck.py").read_text(encoding="utf-8")
    assert src.count("write_text(") == 1 and "open(" not in src and "build_calculator" not in src
    cli = (IR.ROOT / "scripts" / "impact_recheck.py").read_text(encoding="utf-8")
    assert "write" not in cli and "notify" not in cli
