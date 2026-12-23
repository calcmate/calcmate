# -*- coding: utf-8 -*-
"""modules/impact_recheck.py — 법령 개정의 영향 계산기를 찾아 기존 검증을 다시 돌린다 (AP-6.2)

읽기 전용이다. 요율, Registry, 정답, 본문, 배포본을 바꾸지 않고 결과만 보고한다.
기준일마다 별도 프로세스에서 돌린다. 요율 기준일은 환경 변수라서 서비스 프로세스에서 바꾸면 다른 작업에 번진다.

통과는 "지금 등록된 정답과 맞다"는 뜻이다. 그 정답이 새 조문을 반영했는지는 사람이 확인한다.
"""
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_SEC = 300
# 계산식이 운영 DB에만 있어 저장소의 코드로는 만들 수 없는 계산기. 공개 페이지로 판정한다.
DB_FORMULA = frozenset({"jeonse-vs-monthly", "military-discharge-date"})

NOTE = "통과는 등록된 정답과 맞다는 뜻입니다. 새 조문을 반영했는지는 직접 확인하세요."


class RecheckError(Exception):
    """재검증을 끝까지 하지 못한 경우. 통과로 보지 않는다."""


def affected(target: dict) -> list:
    """감시 목록에 적은 계산기와, Registry에서 같은 법령에 연결된 계산기를 합친다."""
    from .registry_loader import find_impacted, load_legal_master
    name = target["name"].replace(" ", "")
    slugs = set(target["calculators"])
    for eid, e in load_legal_master().items():
        if str((e or {}).get("law") or "").replace(" ", "") == name:
            slugs.update(find_impacted(eid))
    return sorted(slugs)


def _brief(rep: dict) -> dict:
    bad = [f"{c['case_id']} {c['field']}: 정답 {c['expected']}, 결과 {c['actual']}"
           for c in rep["cases"] if c["status"] == "MISMATCH"]
    return {"status": rep["status"], "reason": rep["reason"],
            "cases": rep["counts"]["cases"], "mismatches": bad}


def check_here(slugs: list) -> dict:
    """이 프로세스의 요율 기준일로 검증한다. 하위 프로세스에서만 부른다."""
    from modules.app_generator import generate_js
    from modules.engine_parity import run_engine_parity_advisory
    from modules.registry_loader import load_registry
    from scripts.verify_engine_parity_gt import VERIFIERS

    registry, verifiers, out = load_registry(), dict(VERIFIERS), {}
    for slug in slugs:
        row = out[slug] = {}
        try:
            if slug in DB_FORMULA:
                row["code"] = {"status": "SKIPPED", "reason": "DB_FORMULA", "cases": 0, "mismatches": []}
            else:
                row["code"] = _brief(run_engine_parity_advisory(slug, generate_js(registry[slug], {})))
        except Exception as e:  # noqa: BLE001 - 계산기 하나의 문제로 나머지를 멈추지 않는다
            row["code"] = {"status": "UNDETERMINED", "reason": f"{type(e).__name__}: {str(e)[:120]}",
                           "cases": 0, "mismatches": []}
        js = ROOT / "data" / "workspace" / "_site" / slug / "script.js"
        row["deployed"] = _brief(run_engine_parity_advisory(
            slug, js.read_text(encoding="utf-8") if js.is_file() else ""))
        try:
            results = verifiers[slug]()
            row["answers"] = {"total": len(results), "matched": sum(1 for r in results if r[3])}
        except Exception as e:  # noqa: BLE001
            row["answers"] = {"total": 0, "matched": 0, "reason": f"{type(e).__name__}: {str(e)[:120]}"}
    return out


def check_on(slugs: list, as_of: str) -> dict:
    """as_of 기준일로 검증한다."""
    env = {**os.environ, "CALCMATE_RATE_AS_OF": as_of, "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(ROOT)}
    try:
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "impact_recheck.py"), "--worker"],
                           input=json.dumps(slugs), capture_output=True, encoding="utf-8", errors="replace",
                           cwd=ROOT, env=env, timeout=TIMEOUT_SEC,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RecheckError(f"{as_of} 기준 검증을 끝내지 못함: {type(e).__name__}") from e
    try:
        out = json.loads(r.stdout.split("__RECHECK__")[1]) if r.returncode == 0 else None
    except (IndexError, ValueError):
        out = None
    if not isinstance(out, dict) or set(out) != set(slugs):
        raise RecheckError(f"{as_of} 기준 검증 실패(종료 코드 {r.returncode}): {(r.stderr or '').strip()[-200:]}")
    return out


def judge(row: dict, future: bool) -> tuple:
    """검증 결과 → (문제 여부, 설명)."""
    code, live, ans = row["code"], row["deployed"], row["answers"]
    if not ans["total"] or ans["matched"] != ans["total"]:
        return True, f"정답 다시 계산 {ans['matched']}/{ans['total']}건 일치. 정답 확인 필요"
    if "GT_NO_CASE_FOR_AS_OF" in (code["reason"], live["reason"]):
        return True, "이 날짜의 정답이 없음. 새 값 확인 필요"
    if code["status"] == "MISMATCH":
        return True, f"계산 코드가 정답과 다름 ({len(code['mismatches'])}곳)"
    if code["status"] not in ("MATCH", "SKIPPED"):
        return True, f"계산 코드 판정 불가 ({code['reason']})"
    if live["status"] == "MISMATCH":
        return True, "새 값은 준비됨. 공개 페이지를 다시 만들어야 함" if future and code["status"] == "MATCH" else "공개 페이지가 정답과 다름"
    if live["status"] != "MATCH":
        return True, f"공개 페이지 판정 불가 ({live['reason']})"
    return False, f"정답 {live['cases']}건 통과"


def recheck(items: list, today: date, run=check_on) -> list:
    """items: [{name, number, effective:[..], calculators:[..]}] → [{slug, as_of, problem, text, detail}]"""
    now, by_date = today.isoformat(), {}
    for it in items:
        for d in {now, *(e for e in it["effective"] if e > now)}:
            by_date.setdefault(d, set()).update(it["calculators"])
    rows = []
    for d in sorted(by_date):
        for slug, row in sorted(run(sorted(by_date[d]), d).items()):
            problem, text = judge(row, d > now)
            rows.append({"slug": slug, "as_of": d, "problem": problem, "text": text, "detail": row})
    return rows


def summary_lines(rows: list, today: date) -> list:
    """텔레그램용. 계산기마다 한 덩어리."""
    from .registry_loader import calculator_name
    out = {}
    for r in rows:
        when = "오늘" if r["as_of"] == today.isoformat() else r["as_of"]
        out.setdefault(r["slug"], []).append(f"{'⚠️' if r['problem'] else '✅'} {when}: {r['text']}")
    return [f"■ {calculator_name(s)}\n" + "\n".join(lines) for s, lines in out.items()]


def report_markdown(items: list, rows: list, stamp: str) -> str:
    out = ["# 영향 계산기 재검증", "", f"- 실행: {stamp}", f"- {NOTE}", "- 값과 코드는 바꾸지 않았다.", "", "## 새 공포", ""]
    out += [f"- {i['name']} {i['number']}, 시행 {', '.join(i['effective'])}. 확인할 곳: {i['check']}" for i in items]
    out += ["", "## 결과", "", "| 계산기 | 기준일 | 결과 | 계산 코드 | 공개 페이지 | 정답 재계산 |", "|---|---|---|---|---|---|"]
    for r in rows:
        d = r["detail"]
        out.append(f"| {r['slug']} | {r['as_of']} | {'확인 필요: ' if r['problem'] else ''}{r['text']} | {d['code']['status']} | "
                   f"{d['deployed']['status']} | {d['answers']['matched']}/{d['answers']['total']} |")
    bad = [(r, k, m) for r in rows for k, n in (("code", "계산 코드"), ("deployed", "공개 페이지"))
           for m in [(n, x) for x in r["detail"][k]["mismatches"]]]
    if bad:
        out += ["", "## 다른 값", ""] + [f"- {r['as_of']} {m[0]}: {m[1]}" for r, _, m in bad]
    return "\n".join(out) + "\n"


def run(cfg: dict, items: list, now) -> list:
    """재검증하고 보고서를 저장한 뒤 알림 문구를 돌려준다."""
    rows = recheck(items, now.date())
    d = Path(cfg.get("_root", ".")) / "data" / "legal" / "impact_reports"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{now:%Y%m%d_%H%M%S}.md"
    path.write_text(report_markdown(items, rows, now.isoformat(timespec="seconds")), encoding="utf-8")
    return summary_lines(rows, now.date()) + [f"{NOTE}\n보고서: data/legal/impact_reports/{path.name}"]
