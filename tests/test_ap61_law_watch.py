# -*- coding: utf-8 -*-
"""AP-6.1 법령 개정 공포 감시. 네트워크와 텔레그램을 쓰지 않는다(가짜 fetch·notify)."""
import threading
from datetime import datetime, timedelta

import pytest

from modules import law_watch as LW
from modules import telegram_notifier as TN
from modules import telegram_ops

# conftest가 테스트마다 전송 함수를 기록용으로 바꾸므로, 원래 함수는 여기서 잡아 둔다.
_REAL_SEND = TN._send_telegram

T1 = {"id": "1", "kind": "법령", "name": "시험법 시행령", "calculators": ["four-insurances"], "check": "제4조"}
T2 = {"id": "2", "kind": "고시", "name": "시험 고시", "calculators": ["severance-pay"], "check": "상한"}
WL = {"confirmed_through": "2026-12-22", "confirmed_numbers": ["법률 제100호"], "targets": [T1, T2]}
OLD1 = ("2026. 1. 1.", "대통령령 제10호 2025. 12. 30.", "일부개정")
OLD2 = ("2026. 1. 1.", "복지부고시 제2025-1호, 2025. 12. 24.", "일부개정")
NEW1 = ("2027. 1. 1.", "대통령령 제11호 2026. 12. 29.", "일부개정")


def page(name, *rows):
    # 공식 페이지는 법령이 "[시행2026.", 고시가 "[시행 2026." 로 띄어쓰기가 다르다
    sp = "" if "법" in name else " "
    return "<ul>" + "".join(
        f"<li><b>{name}</b><br/>\n <div>\n [시행{sp}{e}] [{n}, {t}]\n </div></li>" for e, n, t in rows) + "</ul>"


class Env:
    def __init__(self, root):
        self.cfg = {"_root": str(root)}
        self.pages = {"1": page(T1["name"], OLD1), "2": page(T2["name"], OLD2)}
        self.sent, self.ok, self.rechecked = [], True, []

    def fetch(self, t):
        p = self.pages[t["id"]]
        if isinstance(p, Exception):
            raise p
        return p

    def notify(self, cfg, level, title, detail="", event=""):
        self.sent.append((level, detail))
        return self.ok

    def run(self):
        return LW.run_once(self.cfg, fetch=self.fetch, notify=self.notify, watchlist=WL, recheck=self.recheck)

    def recheck(self, cfg, items, now):
        """재검증은 test_ap62_impact_recheck.py에서 확인한다."""
        self.rechecked.append(items)
        return []


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(LW, "_calculator_names", lambda wl: {"four-insurances": "4대보험 계산기"})
    return Env(tmp_path)


def test_parse_both_official_formats():
    a = LW.parse_history(page(T1["name"], NEW1, OLD1), T1["name"])
    assert a[0] == {"key": "대통령령 제11호|2026-12-29|2027-01-01", "number": "대통령령 제11호",
                    "promulgated": "2026-12-29", "effective": "2027-01-01", "type": "일부개정"}
    assert LW.parse_history(page(T2["name"], OLD2), T2["name"])[0]["number"] == "복지부고시 제2025-1호"


@pytest.mark.parametrize("html", [
    "", "<html>점검 중입니다</html>", page("다른 법", OLD1),
    page(T1["name"], OLD1) + "[시행 형식이 바뀐 줄]"])
def test_unreadable_page_is_an_error(html):
    with pytest.raises(LW.LawWatchError):
        LW.parse_history(html, T1["name"])


def test_first_run_is_quiet_about_old_law(env):
    assert env.run()["new"] == [] and env.sent == []
    assert env.run()["new"] == [] and env.sent == []


def test_first_run_reports_unconfirmed_but_not_confirmed(env):
    env.pages["1"] = page(T1["name"], ("2027. 1. 1.", "대통령령 제12호 2026. 12. 22.", "일부개정"),
                          ("2027. 1. 1.", "법률 제100호 2026. 12. 22.", "일부개정"), OLD1)
    assert [g["number"] for g in env.run()["new"]] == ["대통령령 제12호"]


def test_new_promulgation_not_yet_in_force_is_sent_once(env):
    env.run()
    env.pages["1"] = page(T1["name"], ("2028. 1. 1.", *NEW1[1:]), NEW1, OLD1)
    rep = env.run()
    assert len(rep["new"]) == 1 and rep["new"][0]["effective"] == ["2027-01-01", "2028-01-01"]
    (level, text), = env.sent
    assert level == "WARNING"
    for word in ("시험법 시행령", "대통령령 제11호", "2026-12-29", "2027-01-01", "제4조", "4대보험 계산기"):
        assert word in text
    env.run()
    assert len(env.sent) == 1


def test_unsent_alert_is_retried(env):
    env.run()
    env.pages["1"] = page(T1["name"], NEW1, OLD1)
    env.ok = False
    assert env.run()["unsent"] == 1
    env.ok = True
    assert env.run()["unsent"] == 0
    assert len(env.sent) == 2
    env.run()
    assert len(env.sent) == 2


def test_failure_is_not_unchanged_and_alerts_once_on_third(env):
    env.run()
    env.pages["1"] = ConnectionError("down")
    for n in range(1, 5):
        rep = env.run()
        assert len(rep["errors"]) == 1 and rep["checked"] == 1
        assert len(env.sent) == (1 if n >= 3 else 0)
    assert env.sent[0][0] == "ERROR"
    # 되살아나면 그 사이의 공포를 놓치지 않는다
    env.pages["1"] = page(T1["name"], NEW1, OLD1)
    assert [g["number"] for g in env.run()["new"]] == ["대통령령 제11호"]
    assert LW.load_state(env.cfg)["1"]["fails"] == 0


def test_shrunken_history_is_an_error(env):
    rows = [(f"20{y}. 1. 1.", f"대통령령 제{y}호 20{y - 1}. 12. 1.", "일부개정") for y in range(12, 22)]
    env.pages["1"] = page(T1["name"], *rows)
    env.run()
    env.pages["1"] = page(T1["name"], *rows[:3])
    assert "사라짐" in env.run()["errors"][0]["error"]


def test_many_alerts_fit_the_message_limit(env):
    env.run()
    env.pages["1"] = page(T1["name"], *[("2027. 1. 1.", f"대통령령 제{n}호 2026. 12. 29.", "일부개정")
                                        for n in range(50, 60)], OLD1)
    env.run()
    assert all(len(t) <= 400 for _, t in env.sent)
    assert sum(t.count("■") for _, t in env.sent) == 10


def test_runs_only_when_due(env, monkeypatch):
    now = datetime(2026, 12, 30, 9, tzinfo=LW.KST)
    assert LW.is_due({}, now, 12)
    st = {"_meta": {"last_run": now.isoformat()}}
    assert not LW.is_due(st, now + timedelta(hours=11), 12)
    assert LW.is_due(st, now + timedelta(hours=12), 12)
    env.run()
    monkeypatch.setattr(LW, "run_once", lambda *a, **k: pytest.fail("아직 실행할 때가 아니다"))
    assert LW.run_if_due(env.cfg) == {}


def test_stop_request_skips_remaining(env):
    stop = threading.Event()
    stop.set()
    rep = LW.check(WL, {}, fetch=lambda t: pytest.fail("읽으면 안 된다"), stop=stop)
    assert rep == {"new": [], "errors": [], "entries": {}}


def test_watchlist_covers_every_calculator_and_registered_law():
    from modules.registry_loader import load_legal_master, load_registry
    wl = LW.load_watchlist()
    watched = {s for t in wl["targets"] for s in t["calculators"]}
    assert watched | set(wl["not_watched"]) == set(load_registry(force=True))
    assert not watched & set(wl["not_watched"])
    assert len({t["id"] for t in wl["targets"]}) == len(wl["targets"])
    assert all(t["kind"] in LW._ENDPOINT for t in wl["targets"])
    names = {t["name"].replace(" ", "") for t in wl["targets"]}
    for eid, e in load_legal_master(force=True).items():
        url = e.get("source_url") or ""
        if "law.go.kr/법령/" in url:
            assert url.rsplit("/", 1)[-1] in names, eid


def test_telegram_reports_delivery(monkeypatch):
    class R:
        status_code, text = 200, ""

        def __init__(self, ok):
            self.ok = ok
    cfg = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "c"}
    monkeypatch.setattr(TN.requests, "post", lambda *a, **k: R(True))  # 실제 전송 없음
    monkeypatch.setattr(TN, "_send_telegram", _REAL_SEND)
    assert telegram_ops.notify_level(cfg, "INFO", "x") is True
    assert telegram_ops.notify_level({}, "INFO", "x") is False
    assert telegram_ops.notify_level({**cfg, "TELEGRAM_EVENTS": {"legal_revision": False}}, "INFO", "x",
                                     event="legal_revision") is False
    monkeypatch.setattr(TN.requests, "post", lambda *a, **k: R(False))
    assert telegram_ops.notify_level(cfg, "INFO", "x") is False


def test_worker_is_off_by_default(monkeypatch):
    from api.services import worker_manager as WM
    section = {}
    monkeypatch.setattr(WM.ConfigService, "get_section", lambda self, name: section)
    monkeypatch.setenv(WM._FASTAPI_WORKER_MODE_ENV, "1")
    assert WM._worker_enabled("law_watch") is False
    assert WM.WorkerManager().start_worker("law_watch") is False
    section["enabled"] = True
    assert WM._worker_enabled("law_watch") is True
    monkeypatch.delenv(WM._FASTAPI_WORKER_MODE_ENV)
    assert WM._worker_enabled("law_watch") is False


def test_worker_runs_and_stops(monkeypatch):
    from api.services import worker_manager as WM
    import modules.config_loader as CL
    ran, stop = [], threading.Event()
    monkeypatch.setattr(WM, "_worker_enabled", lambda name: True)
    monkeypatch.setattr(CL, "load_config", lambda *a, **k: {})
    monkeypatch.setattr(LW, "run_if_due", lambda cfg, stop=None: (ran.append(cfg["_root"]), stop.set()))
    WM.WorkerManager()._run_law_watch(stop)
    assert len(ran) == 1
