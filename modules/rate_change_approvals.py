# -*- coding: utf-8 -*-
"""modules/rate_change_approvals.py — 사람이 승인한 요율 변경 목록(AP-7.3).

품질 검사 8단계는 직전 페이지와 요율 상수가 다르면 저장을 막는다. docs/approved_rate_changes.yaml에 적힌 변경과
정확히 같을 때만 통과시킨다. 파일이 없거나 형식이 잘못되면 아무것도 승인하지 않는다(막는 쪽이 기본).
"""
from datetime import date
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "docs" / "approved_rate_changes.yaml"
FIELDS = ("slug", "constant", "old", "new", "effective_from", "basis")


def load_approvals(path=None) -> list:
    """승인 목록. 형식이 하나라도 잘못되면 ValueError."""
    import yaml
    data = yaml.safe_load(Path(path or PATH).read_text(encoding="utf-8"))
    rows = data.get("changes") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ValueError("changes 목록이 없음")
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(FIELDS):
            raise ValueError(f"항목이 {', '.join(FIELDS)}와 다름: {row}")
        if not all(isinstance(row[k], str) and row[k].strip() for k in FIELDS):
            raise ValueError(f"빈 값이거나 따옴표로 감싸지 않은 값: {row}")
        date.fromisoformat(row["effective_from"])
    return rows


def approved_basis(slug: str, changed: dict, path=None, as_of=None):
    """changed({상수: (이전, 새)})가 모두 승인된 변경이면 근거 문구, 아니면 None."""
    from .registry_loader import rate_as_of
    try:
        today = rate_as_of(as_of)
        approved = {(r["constant"], r["old"], r["new"]): r["basis"] for r in load_approvals(path)
                    if r["slug"] == slug and date.fromisoformat(r["effective_from"]) <= today}
    except Exception:
        return None
    keys = [(k, old, new) for k, (old, new) in sorted((changed or {}).items())]
    if not keys or any(k not in approved for k in keys):
        return None
    return "; ".join(approved[k] for k in keys)
