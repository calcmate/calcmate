# -*- coding: utf-8 -*-
"""AP-7.6: BMI 판정 기준을 계산기와 맞추고, 퇴직금 주의사항의 별표 표기를 목록으로 바꾼다.

기본은 미리보기이고 --apply를 줄 때만 DB를 바꾼다. 검토한 내용과 다르면 아무것도 바꾸지 않는다.

  python scripts/fix_bmi_severance_content.py --db data/blog_auto.db [--apply]
"""
import argparse
import hashlib
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

# slug -> 검토한 (article_content, faq)의 sha256 앞 12자리: 변경 전, 변경 후
REVIEWED = {
    "bmi-calculator": (("8d79aac06b0a", "34aa877cafd6"), ("7ec2a5bba797", "50755e01e74a")),
    "severance-pay": (("773fb046a847", "b23ae9d33d39"), ("7f383ca8790c", "b23ae9d33d39")),
}

BMI_ARTICLE = ("""<p>BMI 결과는 여러 범주로 나뉘어 각자의 체중 상태를 평가합니다. 아래는 수치에 따른 판정 기준입니다:</p>
<ul>
<li>18.5 미만: 저체중</li>
<li>18.5 ~ 24.9: 정상체중</li>
<li>25 ~ 29.9: 과체중</li>
<li>30 이상: 비만</li>
</ul>
<p>따라서, BMI가 26인 경우 <strong>과체중</strong>으로 분류됩니다.</p>""",
               """<p>이 계산기는 대한비만학회의 성인 기준으로 판정합니다:</p>
<ul>
<li>18.5 미만: 저체중</li>
<li>18.5 이상 23 미만: 정상체중</li>
<li>23 이상 25 미만: 비만전단계</li>
<li>25 이상 30 미만: 1단계 비만</li>
<li>30 이상 35 미만: 2단계 비만</li>
<li>35 이상: 3단계 비만</li>
</ul>
<p>따라서 BMI가 26인 경우 <strong>1단계 비만</strong>으로 분류됩니다. 세계보건기구(WHO)는 25 이상을 과체중, 30 이상을 비만으로 구분하므로 다른 자료에서는 판정 이름이 다를 수 있습니다.</p>""")
BMI_FAQ = ("BMI 수치에 따른 판정 기준은 다음과 같습니다: 18.5 미만은 저체중, 18.5~24.9는 정상체중, "
           "25~29.9는 과체중, 30 이상은 비만입니다. 따라서 BMI가 26이라면 '과체중'으로 판정됩니다.",
           "이 계산기는 대한비만학회의 성인 기준을 씁니다. 18.5 미만은 저체중, 18.5 이상 23 미만은 정상체중, "
           "23 이상 25 미만은 비만전단계, 25 이상 30 미만은 1단계 비만, 30 이상 35 미만은 2단계 비만, "
           "35 이상은 3단계 비만입니다. 따라서 BMI가 26이라면 '1단계 비만'으로 판정됩니다.")
MD_ITEM = re.compile(r"^\d+\. \*\*(.+?)\*\*: (.+)$", re.M)


def _h(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:12]


def _swap(text: str, pair: tuple) -> str:
    if text.count(pair[0]) != 1:
        raise ValueError("바꿀 문구가 한 번만 나오지 않음")
    return text.replace(*pair)


def convert(slug: str, article: str, faq: str) -> tuple:
    if slug == "bmi-calculator":
        return _swap(article, BMI_ARTICLE), _swap(faq, BMI_FAQ)
    items = list(MD_ITEM.finditer(article))
    if len(items) != 5:
        raise ValueError(f"{slug}: 별표 항목이 5개가 아님 ({len(items)}개)")
    block = article[items[0].start():items[-1].end()]
    rows = "\n".join(f"<li><strong>{m[1]}</strong>: {m[2]}</li>" for m in items)
    if MD_ITEM.sub("", block).strip():
        raise ValueError(f"{slug}: 별표 항목 사이에 다른 내용이 있음")
    return article.replace(block, f"<ol>\n{rows}\n</ol>"), faq


def run(db: Path, apply: bool, reviewed: dict = None, convert_fn=None, tag: str = "ap76") -> int:
    """reviewed와 convert_fn을 주면 다른 본문 수정 작업(AP-7.7)에서도 같은 절차를 쓴다."""
    reviewed, convert_fn = reviewed or REVIEWED, convert_fn or convert
    con = sqlite3.connect(f"file:{db.as_posix()}?mode={'rw' if apply else 'ro'}", uri=True)
    try:
        todo = []
        for slug, (before, after) in reviewed.items():
            row = con.execute("SELECT article_content, faq FROM calculators WHERE slug=?", (slug,)).fetchone()
            now = tuple(map(_h, row)) if row else None
            if now == after:
                print(f"[완료됨] {slug}")
                continue
            if now != before:
                print(f"[중단] {slug}: 검토한 내용과 다름 {now} — 아무것도 바꾸지 않음")
                return 1
            new = convert_fn(slug, *row)
            if tuple(map(_h, new)) != after:
                print(f"[중단] {slug}: 변환 결과가 검토한 내용과 다름 {tuple(map(_h, new))}")
                return 1
            todo.append((slug, row, new))
            print(f"[변경] {slug}: {before} → {after}")
        if not todo or not apply:
            print("변경 없음" if not todo else "미리보기만 했습니다 (--apply로 적용)")
            return 0
        backup = db.parent / "backups" / f"{db.stem}_{tag}_{datetime.now():%Y%m%d_%H%M%S}.db"
        backup.parent.mkdir(exist_ok=True)
        dst = sqlite3.connect(backup)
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
