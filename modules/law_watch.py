# -*- coding: utf-8 -*-
"""modules/law_watch.py — 법령 개정 공포 감시 (AP-6.1)

국가법령정보센터의 연혁 목록을 읽어 새로 공포된 개정을 찾고 텔레그램으로 알린다.
새 공포가 있으면 영향 계산기의 기존 검증을 다시 돌려 결과도 알린다(AP-6.2, impact_recheck).
감지, 재검증, 알림만 한다. 요율, Registry, 본문, 배포본은 건드리지 않는다.

연혁 목록을 쓰는 이유: 법령 페이지는 읽을 때마다 내용이 조금씩 달라 전체 비교(revision_detector)를
하면 매번 "변경"으로 나오고, 공포됐지만 아직 시행 전인 개정은 보여 주지 않는다.

알림을 보내지 못한 개정은 "본 것"으로 적지 않으므로 다음 실행에서 다시 알린다.
읽기 실패와 형식 변화는 "변경 없음"으로 처리하지 않는다.
"""
import html
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

from . import telegram_ops
from .logger import get_logger

LOG = get_logger()
KST = timezone(timedelta(hours=9))

_BASE = "https://www.law.go.kr/LSW/"
_ENDPOINT = {"법령": ("lsHstListR.do", "lsId"), "고시": ("admRulHstListR.do", "admRulSeq")}
_ENTRY = re.compile(
    r"\[시행\s*(\d{4})\. ?(\d{1,2})\. ?(\d{1,2})\.\] "
    r"\[(\S+) ?(제[\d-]+호),? (\d{4})\. ?(\d{1,2})\. ?(\d{1,2})\., ([^\]]+)\]")

DEFAULT_INTERVAL_HOURS = 12
_PARALLEL = 4             # 공식 사이트에 부담을 주지 않을 만큼만 동시에 읽는다
FAIL_ALERT_AFTER = 3      # 같은 법령을 연속으로 이만큼 못 읽으면 한 번 알린다
_CHUNK = 380              # telegram_ops.notify_level 이 본문을 400자에서 자른다


class LawWatchError(Exception):
    """연혁 목록을 믿고 쓸 수 없는 경우."""


def load_watchlist(path=None) -> dict:
    p = Path(path) if path else Path(__file__).resolve().parent.parent / "docs" / "law_watch.yaml"
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def parse_history(page: str, name: str) -> list:
    """연혁 목록 HTML → [{key, number, promulgated, effective, type}]. 하나라도 못 읽으면 예외."""
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page or "")))
    found = _ENTRY.findall(text)
    if not found:
        raise LawWatchError("연혁이 없음 (페이지 형식이 바뀌었거나 번호가 틀림)")
    if len(found) != text.count("[시행"):
        raise LawWatchError(f"연혁 {text.count('[시행')}개 중 {len(found)}개만 읽음")
    if name.replace(" ", "") not in text.replace(" ", ""):
        raise LawWatchError("법령 이름이 목록과 다름")
    out = []
    for ey, em, ed, kind, no, py, pm, pd, typ in found:
        effective = f"{ey}-{int(em):02d}-{int(ed):02d}"
        promulgated = f"{py}-{int(pm):02d}-{int(pd):02d}"
        out.append({"key": f"{kind} {no}|{promulgated}|{effective}", "number": f"{kind} {no}",
                    "promulgated": promulgated, "effective": effective, "type": typ.strip()})
    return out


def fetch_history(target: dict, timeout: int = 20) -> str:
    page, param = _ENDPOINT[target["kind"]]
    r = requests.get(_BASE + page, params={param: target["id"]}, timeout=timeout)
    r.raise_for_status()
    return r.text


def check(watchlist: dict, state: dict, fetch=fetch_history, stop=None) -> dict:
    """전체 목록을 확인한다. state 는 읽기만 한다. 반환: {new, errors, entries}"""
    since = str(watchlist["confirmed_through"])
    rep = {"new": [], "errors": [], "entries": {}}
    confirmed = set(watchlist.get("confirmed_numbers") or [])

    def _read(t):
        if stop is not None and stop.is_set():
            return None
        try:
            return parse_history(fetch(t), t["name"])
        except Exception as e:
            return e

    with ThreadPoolExecutor(_PARALLEL) as ex:
        results = list(ex.map(_read, watchlist["targets"]))
    for t, entries in zip(watchlist["targets"], results):
        if entries is None:      # 중지 요청으로 읽지 않음
            continue
        seen = (state.get(t["id"]) or {}).get("seen")
        try:
            if isinstance(entries, Exception):
                raise entries
            if seen and len(set(seen) & {e["key"] for e in entries}) * 2 < len(seen):
                raise LawWatchError("전에 본 연혁이 절반 넘게 사라짐")
        except Exception as e:
            rep["errors"].append({"target": t, "error": f"{type(e).__name__}: {str(e)[:120]}"})
            continue
        rep["entries"][t["id"]] = entries
        groups = {}
        for e in entries:
            if seen is not None:
                is_new = e["key"] not in seen
            else:
                is_new = e["promulgated"] >= since and e["number"] not in confirmed
            if is_new:
                g = groups.setdefault((e["number"], e["promulgated"]), {
                    "target": t, "number": e["number"], "promulgated": e["promulgated"],
                    "type": e["type"], "effective": [], "keys": []})
                g["effective"].append(e["effective"])
                g["keys"].append(e["key"])
        rep["new"] += [{**g, "effective": sorted(set(g["effective"]))} for g in groups.values()]
    return rep


def format_item(g: dict, names: dict = None) -> str:
    t = g["target"]
    calcs = ", ".join((names or {}).get(s, s) for s in t["calculators"])
    return (f"■ {t['name']} ({g['type']})\n{g['number']}, 공포 {g['promulgated']}, "
            f"시행 {', '.join(g['effective'])}\n확인할 곳: {t['check']}\n관련: {calcs}")


def _calculator_names(watchlist: dict) -> dict:
    from .registry_loader import calculator_name
    return {s: calculator_name(s) for t in watchlist["targets"] for s in t["calculators"]}


def _chunks(items: list) -> list:
    """[(문구, 자료)] 를 알림 길이 제한에 맞게 묶는다. 문구 하나가 길면 그것만 따로 보낸다."""
    out = []
    for text, data in items:
        if out and len(out[-1][0]) + len(text) + 2 <= _CHUNK:
            out[-1] = (out[-1][0] + "\n\n" + text, out[-1][1] + [data])
        else:
            out.append((text, [data]))
    return out


def _state_path(cfg: dict) -> Path:
    return Path(cfg.get("_root", ".")) / "data" / "legal" / "law_watch_state.json"


def load_state(cfg: dict) -> dict:
    p = _state_path(cfg)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_state(cfg: dict, state: dict) -> None:
    p = _state_path(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _recheck_pending(cfg: dict, state: dict, now: datetime, notify, recheck) -> None:
    """알린 개정의 영향 계산기를 재검증해 결과를 알린다(AP-6.2). 끝내지 못하면 남겨 두고 다음 실행에서 다시 한다."""
    box = state["_recheck"]
    try:
        lines = recheck(cfg, box["items"], now)
    except Exception as e:  # noqa: BLE001 - 재검증 실패가 감시를 멈추지 않게 한다
        box["fails"] = box.get("fails", 0) + 1
        LOG.error("[law_watch] 영향 재검증 실패 %d회: %s", box["fails"], e)
        if box["fails"] >= FAIL_ALERT_AFTER and not box.get("alerted"):
            box["alerted"] = bool(notify(cfg, "ERROR", "영향 계산기 재검증 실패가 이어짐 (직접 확인 필요)",
                                         f"{type(e).__name__}: {str(e)[:200]}", event="legal_revision"))
        return
    # 일부만 보내졌으면 전부 다시 보낸다. 빠지는 것보다 겹치는 편이 낫다.
    if all([notify(cfg, "WARNING", "영향 계산기 재검증 결과 (값은 바꾸지 않음)", text, event="legal_revision")
            for text, _ in _chunks([(x, None) for x in lines])]):
        del state["_recheck"]


def run_once(cfg: dict, fetch=fetch_history, notify=None, watchlist: dict = None,
             now: datetime = None, stop=None, recheck=None) -> dict:
    """한 번 확인하고 알린 뒤 상태를 저장한다. 새 공포가 있으면 영향 계산기를 재검증한다."""
    notify = notify or telegram_ops.notify_level
    watchlist = watchlist or load_watchlist()
    now = now or datetime.now(KST)
    stamp = now.isoformat(timespec="seconds")
    state = load_state(cfg)
    rep = check(watchlist, state, fetch=fetch, stop=stop)

    names = _calculator_names(watchlist) if rep["new"] else {}
    unsent = set()
    for text, groups in _chunks([(format_item(g, names), g) for g in rep["new"]]):
        if not notify(cfg, "WARNING", "법령 개정 공포 (값은 바꾸지 않음)", text, event="legal_revision"):
            unsent |= {(g["target"]["id"], k) for g in groups for k in g["keys"]}

    for tid, entries in rep["entries"].items():
        seen = {e["key"] for e in entries if (tid, e["key"]) not in unsent}
        state[tid] = {"seen": sorted(seen | set((state.get(tid) or {}).get("seen") or [])),
                      "last_ok": stamp, "fails": 0}

    failing = []
    for err in rep["errors"]:
        st = state.setdefault(err["target"]["id"], {})
        st["fails"] = st.get("fails", 0) + 1
        st["last_error"] = err["error"]
        if st["fails"] >= FAIL_ALERT_AFTER and not st.get("fail_alerted"):
            failing.append((f"■ {err['target']['name']}: {err['error']}", st))
    for text, sts in _chunks(failing):
        if notify(cfg, "ERROR", "법령 확인 실패가 이어짐 (직접 확인 필요)", text, event="legal_revision"):
            for st in sts:
                st["fail_alerted"] = True

    from . import impact_recheck
    sent = [g for g in rep["new"] if not unsent & {(g["target"]["id"], k) for k in g["keys"]}]
    if sent:
        state.setdefault("_recheck", {"items": []})["items"] += [
            {"name": g["target"]["name"], "number": g["number"], "effective": g["effective"],
             "check": g["target"]["check"], "calculators": impact_recheck.affected(g["target"])} for g in sent]

    state["_meta"] = {"last_run": stamp}
    save_state(cfg, state)       # 재검증 중에 꺼져도 알림을 되풀이하지 않고 재검증은 남도록 먼저 저장한다
    if state.get("_recheck") and not (stop is not None and stop.is_set()):
        _recheck_pending(cfg, state, now, notify, recheck or impact_recheck.run)
        save_state(cfg, state)
    LOG.info("[law_watch] 확인 %d / 새 공포 %d / 미전송 %d / 실패 %d",
             len(rep["entries"]), len(rep["new"]), len(unsent), len(rep["errors"]))
    return {"checked": len(rep["entries"]), "new": rep["new"], "unsent": len(unsent), "errors": rep["errors"]}


def is_due(state: dict, now: datetime, interval_hours: float) -> bool:
    last = (state.get("_meta") or {}).get("last_run")
    return not last or now - datetime.fromisoformat(last) >= timedelta(hours=interval_hours)


def run_if_due(cfg: dict, stop=None, **kw) -> dict:
    """예약 실행용. 마지막 실행에서 정해진 시간이 지났을 때만 확인한다(PC가 꺼져 있었어도 켜지면 실행)."""
    now = datetime.now(KST)
    hours = float((cfg.get("LAW_WATCH") or {}).get("interval_hours", DEFAULT_INTERVAL_HOURS))
    if not is_due(load_state(cfg), now, max(hours, 1)):
        return {}
    return run_once(cfg, now=now, stop=stop, **kw)
