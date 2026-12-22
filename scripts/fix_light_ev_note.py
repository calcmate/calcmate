# -*- coding: utf-8 -*-
"""AP-7.10: 자동차 본문의 '경차 겸 전기·수소차' 안내를 실제 계산 방식에 맞춘다.

계산식은 바꾸지 않는다. 절차(미리보기 기본, 원본 대조, 백업, 한 번에 적용)는 AP-7.6 스크립트와 같다.

  python scripts/fix_light_ev_note.py --db data/blog_auto.db [--apply]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.fix_bmi_severance_content import run  # noqa: E402

CAR = "자동차_취등록세_계산기"

# slug -> 검토한 (article_content, faq)의 sha256 앞 12자리: 변경 전, 변경 후
REVIEWED = {CAR: (("3b33d35d8175", "07abbddaf32d"), ("badfc683ec87", "07abbddaf32d"))}

OLD = ("경차이면서 동시에 전기차·수소차인 경우 두 감면을 함께 적용하는 방법에 대한 명확한 법령 근거를 확인하지 못해, "
       "이 계산기는 해당 조합에 대한 계산 결과를 제공하지 않습니다.")
NEW = ("경차이면서 동시에 전기차·수소차인 경우에는 두 감면을 더하지 않고 감면되는 세액이 큰 하나만 적용합니다(지방세특례제한법 제180조). "
       "두 감면의 기한이 모두 남아 있으면 한도가 더 큰 전기차·수소차 감면(140만원)을 적용해 계산합니다.")


def convert(slug: str, article: str, faq: str) -> tuple:
    if article.count(OLD) != 1:
        raise ValueError(f"{slug}: 바꿀 문구가 {article.count(OLD)}번 나옴")
    return article.replace(OLD, NEW), faq


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    sys.exit(run(a.db, a.apply, REVIEWED, convert, "ap710"))
