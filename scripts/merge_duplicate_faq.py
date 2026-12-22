# -*- coding: utf-8 -*-
"""AP-7.5: 본문 FAQ와 하단 "자주 묻는 질문"이 같은 4개 계산기에서 본문 FAQ를 지운다.

기본은 미리보기이고, --apply를 줄 때만 DB를 바꾼다. 바꾸기 전에 DB를 백업하고,
본문·FAQ가 검토한 내용과 다르면 아무것도 바꾸지 않는다. 이미 적용된 DB에서는 할 일이 없다.

  python scripts/merge_duplicate_faq.py --db data/blog_auto.db [--apply]
"""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# slug -> 검토한 (article_content, faq)의 sha256 앞 12자리
REVIEWED = {
    "bmi-calculator": ("fc7539940fb9", "34aa877cafd6"),
    "freelancer-tax-3p3": ("fff99c798a09", "8841f16e0b69"),
    "severance-pay": ("bc0aa6bf82c1", "5f32faba177d"),
    "육아휴직_급여_계산기": ("dbe9ebe1f531", "9267d2311c09"),
}
FAQ_BLOCK = re.compile(r"\s*<h2>FAQ</h2>\s*<dl>.*?</dl>\s*\Z", re.S)

# 본문에만 있던 질문. 원문의 "무주택 세대주"는 법령에 없는 조건이라 바로잡았다.
# 근거: 근로자퇴직급여 보장법 시행령 제3조 제1항 (대통령령 제36220호, 2026-03-24 시행, law.go.kr 2026-12-22 확인)
SEVERANCE_FAQ = {
    "question": "퇴직금 중간정산은 어떻게 가능한가요?",
    "answer": "법에서 정한 사유가 있어야 합니다. 무주택자인 근로자가 본인 명의로 주택을 구입하는 경우, "
              "주거 목적의 전세금·보증금을 부담하는 경우(한 사업에서 1회), 본인·배우자·부양가족의 6개월 이상 "
              "요양 의료비가 본인 연간 임금총액의 12.5%를 넘는 경우, 신청일 전 5년 이내에 파산선고나 "
              "개인회생절차개시 결정을 받은 경우 등입니다(근로자퇴직급여보장법 시행령 제3조).",
}
SEVERANCE_OLD = "무주택 세대주로서 주택 구입 또는 전세보증금 목적으로 퇴직금을 미리 받을 수 있습니다."
SEVERANCE_NEW = ("무주택자가 본인 명의로 주택을 구입하거나 주거 목적의 전세보증금을 부담하는 경우 등 "
                 "법에서 정한 사유가 있으면 퇴직금을 미리 받을 수 있습니다(근로자퇴직급여 보장법 시행령 제3조).")


def _h(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:12]


def convert(slug: str, article: str, faq: str) -> tuple:
    """(새 본문, 새 FAQ). 본문 FAQ의 질문이 하단에 모두 있는지 확인한 뒤에만 지운다."""
    found = FAQ_BLOCK.search(article)
    if not found:
        raise ValueError(f"{slug}: 본문 끝에 FAQ가 없음")
    items = json.loads(faq)
    if slug == "severance-pay":
        if article.count(SEVERANCE_OLD) != 1:
            raise ValueError(f"{slug}: 중간정산 문구가 검토한 내용과 다름")
        items.append(SEVERANCE_FAQ)
        article = article.replace(SEVERANCE_OLD, SEVERANCE_NEW)
        faq = json.dumps(items, ensure_ascii=False)
    have = {i["question"] for i in items}
    lost = [q for q in re.findall(r"<dt>(.*?)</dt>", found.group(0), re.S) if q.strip() not in have]
    if lost:
        raise ValueError(f"{slug}: 하단에 없는 질문 {lost}")
    return FAQ_BLOCK.sub("\n", article), faq


def run(db: Path, apply: bool) -> int:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode={'rw' if apply else 'ro'}", uri=True)
    try:
        todo = []
        for slug, want in REVIEWED.items():
            row = con.execute("SELECT article_content, faq FROM calculators WHERE slug=?", (slug,)).fetchone()
            if row is None:
                print(f"[중단] {slug}: DB에 없음")
                return 1
            if "<h2>FAQ</h2>" not in row[0]:
                print(f"[완료됨] {slug}")
                continue
            if (_h(row[0]), _h(row[1])) != want:
                print(f"[중단] {slug}: 검토한 내용과 다름 — 아무것도 바꾸지 않음")
                return 1
            new = convert(slug, *row)
            todo.append((slug, row, new))
            print(f"[변경] {slug}: 본문 {len(row[0])}자 → {len(new[0])}자, "
                  f"FAQ {len(json.loads(row[1]))}개 → {len(json.loads(new[1]))}개")
        if not todo or not apply:
            print("변경 없음" if not todo else "미리보기만 했습니다 (--apply로 적용)")
            return 0
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = db.parent / "backups" / f"{db.stem}_ap75_{stamp}.db"
        backup.parent.mkdir(exist_ok=True)
        with sqlite3.connect(backup) as dst:
            con.backup(dst)
        dst.close()
        print(f"백업: {backup}")
        with con:
            for slug, old, new in todo:
                cur = con.execute(
                    "UPDATE calculators SET article_content=?, faq=?, updated_at=? "
                    "WHERE slug=? AND article_content=? AND faq=?",
                    (*new, datetime.now().isoformat(), slug, *old))
                if cur.rowcount != 1:
                    raise RuntimeError(f"{slug}: {cur.rowcount}행이 바뀜 — 되돌림")
        print(f"적용: {len(todo)}개")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    sys.exit(run(a.db, a.apply))
