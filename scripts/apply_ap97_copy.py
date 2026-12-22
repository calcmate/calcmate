# -*- coding: utf-8 -*-
"""AP-9.7: 확정한 설명 교체안 가운데 '2027년 전환과 별도'인 BMI와 육아휴직 급여 5곳을 운영 DB에 적용한다.

문구는 교체안 JSON에서 읽는다. 절차(미리보기 기본, 원본 대조, 백업, 한 번에 적용)는 AP-7.6 스크립트와 같다.

  python scripts/apply_ap97_copy.py --db data/blog_auto.db [--apply]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.fix_bmi_severance_content import run  # noqa: E402

BMI, PARENTAL = "bmi-calculator", "육아휴직_급여_계산기"
PLAN = ROOT / "docs" / "calculator_factory" / "AP-9.7_계산기_설명_최종교체안.json"
EDITS = {s: v["replacements"] for s, v in json.loads(PLAN.read_text(encoding="utf-8"))["calculators"].items()
         if s in (BMI, PARENTAL)}

# slug -> 검토한 (article_content, faq)의 sha256 앞 12자리: 변경 전, 변경 후
REVIEWED = {
    BMI: (("7ec2a5bba797", "50755e01e74a"), ("2c74407ac03a", "50755e01e74a")),
    PARENTAL: (("699951e055f5", "5fca8f1dc804"), ("cd2175c9b594", "22d098aed252")),
}


def convert(slug: str, article: str, faq: str) -> tuple:
    text = {"article_content": article, "faq": faq}
    for r in EDITS[slug]:
        n = text[r["column"]].count(r["before"])
        if n != 1:
            raise ValueError(f"{slug} {r['id']}: 바꿀 문구가 {n}번 나옴")
        text[r["column"]] = text[r["column"]].replace(r["before"], r["after"])
    return text["article_content"], text["faq"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    sys.exit(run(a.db, a.apply, REVIEWED, convert, "ap97"))
