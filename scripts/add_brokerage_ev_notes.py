# -*- coding: utf-8 -*-
"""AP-7.9: 중개수수료 본문에 월세 환산 방법을, 자동차 본문·FAQ에 전기·수소차 감면 기한을 더한다.

계산식은 바꾸지 않는다. 절차(미리보기 기본, 원본 대조, 백업, 한 번에 적용)는 AP-7.6 스크립트와 같다.

  python scripts/add_brokerage_ev_notes.py --db data/blog_auto.db [--apply]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.fix_bmi_severance_content import run  # noqa: E402

BROKERAGE, CAR = "real-estate-brokerage-fee", "자동차_취등록세_계산기"

# slug -> 검토한 (article_content, faq)의 sha256 앞 12자리: 변경 전, 변경 후
REVIEWED = {
    BROKERAGE: (("72e439456753", "c4aec6b89ad1"), ("c55abc43a3c0", "c4aec6b89ad1")),
    CAR: (("343707bf1fd5", "fd3987ebd572"), ("3b33d35d8175", "07abbddaf32d")),
}

RENT = """
<h2>월세의 거래 금액 구하기</h2>
<p>전세는 보증금을 거래 금액에 넣습니다. 월세는 월세액을 환산해 보증금에 더한 금액을 넣습니다(공인중개사법 시행규칙 제20조제5항제1호).</p>
<ul>
<li><strong>기본</strong>: 보증금 + 월세 × 100</li>
<li><strong>기본 방법으로 구한 금액이 5천만원 미만일 때</strong>: 보증금 + 월세 × 70</li>
</ul>
<h3>예시 1 — 보증금 2,000만원, 월세 50만원</h3>
<p>2,000만원 + 50만원 × 100 = 7,000만원입니다. 거래 금액에 70,000,000원을 넣으면 상한은 <strong>280,000원</strong>입니다.</p>
<h3>예시 2 — 보증금 500만원, 월세 40만원</h3>
<p>500만원 + 40만원 × 100 = 4,500만원으로 5천만원보다 적습니다. 그래서 500만원 + 40만원 × 70 = 3,300만원으로 다시 구합니다. 거래 금액에 33,000,000원을 넣으면 상한은 <strong>165,000원</strong>입니다.</p>"""

LIMIT = ("현행 법률의 감면 기한은 전기자동차가 2026년 12월 31일(제66조제4항), 수소전기자동차가 2027년 12월 31일(같은 조 제5항) 취득분까지입니다. "
         "기한 뒤에 취득한다면 감면이 이어지는지 위택스나 관할 지방자치단체에서 먼저 확인하세요.")

# slug -> (본문 수정, FAQ 수정). 각 문구는 정확히 한 번만 나와야 한다.
EDITS = {
    BROKERAGE: ([("법정 중개보수 상한액을 제공합니다.</p>", "법정 중개보수 상한액을 제공합니다.</p>" + RENT)], []),
    CAR: ([("140만원을 초과하는 부분만 과세됩니다(지방세특례제한법 제66조제4항).",
            "140만원을 초과하는 부분만 과세됩니다(지방세특례제한법 제66조제4항·제5항). " + LIMIT)],
          [("이 감면 대상에 해당하지 않습니다(지방세특례제한법 제66조제4항).",
            "이 감면 대상에 해당하지 않습니다(지방세특례제한법 제66조제4항·제5항). " + LIMIT)]),
}


def convert(slug: str, article: str, faq: str) -> tuple:
    out = []
    for text, pairs in zip((article, faq), EDITS[slug]):
        for old, new in pairs:
            if text.count(old) != 1:
                raise ValueError(f"{slug}: 바꿀 문구가 {text.count(old)}번 나옴: {old[:40]}")
            text = text.replace(old, new)
        out.append(text)
    return tuple(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    sys.exit(run(a.db, a.apply, REVIEWED, convert, "ap79"))
