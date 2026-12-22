# -*- coding: utf-8 -*-
"""AP-7.7: 사실 점검(AP-8.5)의 A 등급 오류를 본문과 FAQ에서 고친다. 계산식은 바꾸지 않는다.

A8의 결과 안내문은 코드에 있어 이 스크립트의 대상이 아니다. A10(군인 전역일)은 app_templates의 화면 틀을 고친다.
절차(미리보기 기본, 원본 대조, 백업, 한 번에 적용)는 AP-7.6 스크립트와 같다.

  python scripts/fix_fact_errors_content.py --db data/blog_auto.db [--apply]
"""
import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.fix_bmi_severance_content import run  # noqa: E402

LEAVE, CAR = "육아휴직_급여_계산기", "자동차_취등록세_계산기"

# slug -> 검토한 (article_content, faq)의 sha256 앞 12자리: 변경 전, 변경 후
REVIEWED = {
    "unemployment-benefit": (("af8f61474a3d", "389b48014c34"), ("1422f767792c", "389b48014c34")),
    "freelancer-tax-3p3": (("2ef91fd5a9a3", "8841f16e0b69"), ("2ef91fd5a9a3", "9b713c420389")),
    LEAVE: (("f80dccb2f64c", "9267d2311c09"), ("699951e055f5", "5fca8f1dc804")),
    "annual-leave-allowance": (("866eab685c50", "9d2264efd478"), ("45492fedac4e", "a2fc0a628412")),
    "weekly-holiday-allowance": (("e5cec97cf2e5", "6df5817fbd7d"), ("e744c1dbd1e6", "6df5817fbd7d")),
    CAR: (("134332c117e6", "9c0f37d52082"), ("343707bf1fd5", "fd3987ebd572")),
}

PRIOR_JOB = ("이전 직장의 피보험기간을 합산할 수 있으며, 이전 직장에서 실업급여를 받지 않았다면 최대 3년 이내 기간까지 합산 인정됩니다.",
             "이전 직장에서 보수를 받은 날도 이직 전 18개월 안에 있으면 합산하지만, 그 직장을 그만두고 이미 실업급여를 받았다면 "
             "그 이전 기간은 빠집니다(고용보험법 제40조·제41조).")
BOTH = ("같은 자녀에 대해 자녀가 생후 18개월이 될 때까지 부모가 모두 육아휴직을 사용하면, 부모 각각의 첫 6개월에 ")
CAR_NOTE = "이륜차 2%는 총 배기량 125cc 이하이거나 최고정격출력 12kW 이하인 경우입니다. 이보다 큰 비영업용 이륜차는 5%이며 이 계산기에는 반영되어 있지 않습니다"

# slug -> (본문 수정, FAQ 수정). 각 문구는 정확히 한 번만 나와야 한다.
EDITS = {
    "unemployment-benefit": ([
        ("수급일수: 50세 이상·5년 이상·10년 미만 = 210일<br>\n총 수급액 = 68,100원 × 210일 = <strong>14,301,000원</strong>",
         "수급일수: 50세 이상·5년 이상·10년 미만 = 240일<br>\n총 수급액 = 68,100원 × 240일 = <strong>16,344,000원</strong>"),
        ("인정되지 않습니다. " + PRIOR_JOB[0], "인정되지 않습니다. " + PRIOR_JOB[1]),
        ("미신고 시 부정수급으로 처리돼 받은 금액 전액 반환과 최대 5배 이하 제재가 부과됩니다.",
         "신고하지 않아 부정수급으로 처리되면 받은 금액의 전부 또는 일부를 돌려줘야 하고, 부정하게 받은 금액의 2배 이하(사업주와 공모한 경우 5배 이하)를 "
         "추가로 낼 수 있습니다(고용보험법 제62조)."),
        ("<dd>네, 이전 직장의 피보험기간을 합산할 수 있습니다. 이전 직장에서 실업급여를 받지 않았다면 최대 3년 이내 기간까지 합산 인정됩니다.</dd>",
         "<dd>네. 다만 두 가지를 나누어 봐야 합니다. 수급 요건인 180일은 이직 전 18개월 안에서 보수를 받은 날을 합산합니다(고용보험법 제40조·제41조). "
         "지급일수를 정하는 피보험기간은 이전 직장의 자격을 잃은 날부터 3년 이내에 다시 취업해 가입했다면 합산합니다. "
         "이전 직장을 그만두고 실업급여를 받았다면 그 직장의 기간은 제외합니다(제50조제4항).</dd>"),
    ], []),
    "freelancer-tax-3p3": ([], [
        ("125만원 미만 용역비는 원천징수가 면제된다는데 사실인가요?", "12만 5천원 이하 용역비는 원천징수가 면제된다는데 사실인가요?"),
        ("125만원 면제 기준은 일부 기타소득에 적용되며 프리랜서 사업소득과는 다릅니다.",
         "12만 5천원은 필요경비 60%를 인정하는 기타소득의 기준입니다. 필요경비를 뺀 기타소득금액이 건별 5만원 이하이면 과세하지 않지만"
         "(소득세법 제84조), 프리랜서 사업소득에는 적용되지 않습니다."),
    ]),
    LEAVE: ([
        ("같은 자녀에 대해 부모가 순서대로 육아휴직을 사용하고 자녀가 생후 18개월 이내이며 부모 모두 육아휴직을 사용한 경우, 두 번째로 사용하는 부모의 첫 6개월에 6+6 특례가 적용됩니다.",
         BOTH + "6+6 특례가 적용됩니다."),
        ("<strong>동일 자녀 육아휴직 12개월 초과</strong> — 한 자녀에 대해 부모 합산 12개월을 초과하면 추가 사용이 제한됩니다(일부 특례 제외).",
         "<strong>사용할 수 있는 기간 초과</strong> — 육아휴직은 부모 각각 1년 이내입니다. 같은 자녀에 대해 부모가 각각 3개월 이상 사용한 경우, 한부모, "
         "장애아동의 부모는 6개월 이내에서 더 사용할 수 있습니다(남녀고용평등과 일·가정 양립 지원에 관한 법률 제19조제2항)."),
        ("같은 자녀에 대해 부모가 순서대로 사용하고 자녀가 생후 18개월 이내이며 부모 모두 육아휴직을 사용한 경우, 두 번째 사용 부모의 첫 6개월은 통상임금의 100%가 지급됩니다.",
         BOTH + "통상임금의 100%가 지급됩니다."),
        ("6+6 특례는 같은 자녀에 대해 부모가 순서대로 사용하고 자녀가 생후 18개월 이내이며 부모 모두 육아휴직을 사용한 경우, 두 번째 사용 부모의 첫 6개월에 적용됩니다.",
         BOTH + "6+6 특례가 적용됩니다."),
        ("<strong>6+6 특례를 양쪽 모두에게 적용되는 것으로 오해합니다.</strong> 특례는 같은 자녀에 대해 부모가 순서대로 사용하고 자녀가 생후 18개월 이내이며 부모 모두 육아휴직을 사용한 경우, 두 번째로 사용하는 부모의 첫 6개월에만 적용됩니다.",
         "<strong>6+6 특례를 두 번째로 사용하는 부모만 받는 것으로 오해합니다.</strong> 요건을 갖추면 부모 각각에게 적용됩니다. "
         "부모의 휴직 기간이 겹쳐도 되고 겹치지 않아도 됩니다(고용보험법 시행령 제95조의3제1항)."),
    ], [
        ("같은 자녀에 대해 부모가 순서대로 육아휴직을 사용하고 자녀가 생후 18개월 이내이며 부모 모두 사용한 경우, 두 번째 사용 부모의 첫 6개월에 통상임금의 100%를 지급합니다.",
         BOTH + "통상임금의 100%를 지급합니다. 휴직 기간이 겹쳐도 되고 겹치지 않아도 됩니다."),
    ]),
    "annual-leave-allowance": ([
        ("월급제는 월 통상임금 ÷ 해당 월 소정근로일수로 1일 금액을 구합니다.",
         "월급제는 월 통상임금을 월 통상임금 산정 기준시간(주 40시간, 주휴 8시간이면 약 209시간)으로 나눈 시급에 1일 소정근로시간을 곱해 "
         "1일 금액을 구합니다(근로기준법 시행령 제6조)."),
        ("<p>월 소정근로일수 22일 기준<br>\n1일 통상임금 = 3,000,000 ÷ 22 = 136,364원<br>\n연차수당 = 136,364원 × 12일 = <strong>1,636,368원</strong><br>",
         "<p>주 40시간(월 209시간), 1일 8시간 기준<br>\n1일 통상임금 = 3,000,000 ÷ 209 × 8 = 114,833원<br>\n연차수당 = 114,833원 × 12일 = <strong>1,377,996원</strong><br>"),
        ("<p>월 소정근로일수 21일 기준<br>\n1일 통상임금 = 4,000,000 ÷ 21 = 190,476원<br>\n연차수당 = 190,476원 × 25일 = <strong>4,761,900원</strong></p>",
         "<p>주 40시간(월 209시간), 1일 8시간 기준<br>\n1일 통상임금 = 4,000,000 ÷ 209 × 8 = 153,110원<br>\n연차수당 = 153,110원 × 25일 = <strong>3,827,750원</strong></p>"),
        ("<strong>월 소정근로일수를 30일로 잘못 입력합니다.</strong> 월 소정근로일수는 달력 일수(30~31일)가 아니라 실제 출근 일수(주 5일제 기준 통상 21~22일)입니다.",
         "<strong>월급을 출근 일수나 30일로 나눕니다.</strong> 1일 통상임금은 월급을 출근 일수(21~22일)나 달력 일수(30일)로 나눈 금액이 아닙니다. "
         "월 통상임금 산정 기준시간으로 나눈 시급에 1일 소정근로시간을 곱해야 합니다."),
    ], [
        ("1일 통상임금은 월 통상임금을 해당 월 소정근로일수로 나눈 금액입니다.",
         "월급제의 1일 통상임금은 월 통상임금을 월 통상임금 산정 기준시간(주 40시간, 주휴 8시간이면 약 209시간)으로 나눈 시급에 1일 소정근로시간을 곱한 금액입니다"
         "(근로기준법 시행령 제6조)."),
        ("다만 1년 미만 근로자의 월별 연차(근로기준법 제60조제2항)는 사용 촉진 대상에서 제외됩니다.",
         "1년 미만 근로자의 월별 연차(근로기준법 제60조제2항)에는 시기와 방법이 다른 별도의 촉진 절차가 적용됩니다(제61조제2항)."),
    ]),
    "weekly-holiday-allowance": ([
        ("미포함이라면 실질 월급은 표시된 금액보다 20% 이상 낮습니다.",
         "주 40시간 근무인데 주휴수당이 빠졌다면 48시간분 중 40시간분만 받는 셈이어서, 받아야 할 월급보다 약 16.7% 적습니다."),
    ], []),
    CAR: ([
        ("이륜차 2%입니다(지방세법 제12조, 지방세법 시행령 제23조).", "이륜차 2%입니다(지방세법 제12조, 지방세법 시행령 제23조). " + CAR_NOTE + "."),
    ], [
        ("이륜차 2%로 차종별 표준세율이 다르게 적용됩니다(지방세법 제12조, 지방세법 시행령 제23조).",
         "이륜차 2%로 차종별 표준세율이 다르게 적용됩니다(지방세법 제12조, 지방세법 시행령 제23조). " + CAR_NOTE + "."),
    ]),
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


# A10: 같은 문장을 만드는 modules/app_factory.py도 함께 고쳤다.
DISCHARGE = ("해당 월의 말일을 기준으로 처리한 뒤 1일을 뺍니다.",
             "그 달의 말일이 예상 전역일이 됩니다. 이때는 1일을 빼지 않습니다(민법 제160조 제3항).")


def fix_template(db: Path, apply: bool) -> int:
    con = sqlite3.connect(f"file:{db.as_posix()}?mode={'rw' if apply else 'ro'}", uri=True)
    try:
        rows = con.execute("SELECT rowid, html_template FROM app_templates WHERE instr(html_template, ?)",
                           (DISCHARGE[0],)).fetchall()
        if not rows:
            print("[완료됨] 군인 전역일 화면 틀")
            return 0
        if len(rows) != 1 or rows[0][1].count(DISCHARGE[0]) != 1:
            print(f"[중단] 군인 전역일 화면 틀: 문구가 한 번만 나오지 않음 ({len(rows)}행)")
            return 1
        print("[변경] 군인 전역일 화면 틀" + ("" if apply else " (미리보기)"))
        if apply:
            backup = db.parent / "backups" / f"{db.stem}_ap77_template_{datetime.now():%Y%m%d_%H%M%S}.db"
            backup.parent.mkdir(exist_ok=True)
            dst = sqlite3.connect(backup)
            con.backup(dst)
            dst.close()
            print(f"백업: {backup}")
            with con:
                con.execute("UPDATE app_templates SET html_template=? WHERE rowid=?",
                            (rows[0][1].replace(*DISCHARGE), rows[0][0]))
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, type=Path)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    sys.exit(run(a.db, a.apply, REVIEWED, convert, "ap77") or fix_template(a.db, a.apply))
