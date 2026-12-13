# -*- coding: utf-8 -*-
"""tests/test_content_gate_numscan.py — CQ24-D3 W2 G-NUMSCAN(DC-A) 순수 함수 테스트."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.content_gate import numscan as ns

# 대출 페이지에서 확인된 문장(CQ24-D2/D3 조사) — 고정 샘플
LOAN_BODY = (
    "<h2>계산 예시</h2>\n<p>예를 들어, 대출원금이 1,000만원, 연이율이 5%, 대출기간이 3년인 경우를 가정해 보겠습니다. "
    "이러한 값으로 계산 시, 월 상환액은 약 29만원, 총상환액은 1,040만원, 총이자는 40만원이 됩니다.</p>"
)
LOAN_FAQ = [{"question": "대출 상환의 법적 근거는 무엇인가요?",
             "answer": "대출 상환에 대한 법적 근거는 민법 제 405조와 제 406조에 명시되어 있습니다."}]


def _by_raw(result, raw):
    return [n for n in result["numbers"] if n["raw"] == raw]


def test_kinds_and_values():
    r = ns.scan(LOAN_BODY, [], {})
    assert _by_raw(r, "1,000만원")[0]["value"] == 10_000_000 and _by_raw(r, "1,000만원")[0]["kind"] == "money"
    assert _by_raw(r, "5%")[0]["kind"] == "percent"
    assert _by_raw(r, "3년")[0]["kind"] == "duration"
    assert _by_raw(r, "1,040만원")[0]["value"] == 10_400_000


def test_qualifier_recorded_not_changing_value():
    r = ns.scan("<p>약 29만원, 최대 100회, 5년 이상</p>", [], {})
    assert _by_raw(r, "약 29만원")[0]["qualifier"] == ["약"] and _by_raw(r, "약 29만원")[0]["value"] == 290_000
    assert _by_raw(r, "최대 100회")[0]["kind"] == "count"
    assert _by_raw(r, "5년 이상")[0]["qualifier"] == ["이상"]


def test_loan_sample_unverified_and_legal_claims_from_faq():
    verified = {"any": [10_000_000, 5, 3]}  # 예시 입력만 근거로 주어진 경우
    r = ns.scan(LOAN_BODY, LOAN_FAQ, verified)
    unverified = {n["raw"] for n in r["unverified"]}
    assert {"약 29만원", "1,040만원", "40만원"} <= unverified
    assert not {"1,000만원", "5%", "3년"} & unverified
    assert r["status"] == "HAS_UNVERIFIED"
    claims = [c["raw"] for c in r["legal_claims"]]
    assert "제 405조" in claims and "제 406조" in claims
    assert all(c["location"] == "faq[0].a" for c in r["legal_claims"])
    # 조문 번호는 숫자 검증 대상에 섞이지 않는다
    assert not any(n["raw"].startswith("405") or n["raw"].startswith("406") for n in r["numbers"])


def test_rounded_display_is_not_verified_without_tolerance_policy():
    r = ns.scan("<p>총상환액은 1,079만원</p>", [], {"money": [10_789_523]})
    assert r["status"] == "HAS_UNVERIFIED"


def test_exact_match_verified_and_kind_scoping():
    r = ns.scan("<p>총 12,000,000원, 3%</p>", [], {"money": [12_000_000], "percent": [5]})
    assert _by_raw(r, "12,000,000원")[0]["verified"] is True
    assert _by_raw(r, "3%")[0]["verified"] is False


def test_script_style_jsonld_excluded():
    body = ('<p>3년</p><script type="application/ld+json">{"a": "1,040만원"}</script>'
            '<style>.x{width:500px}</style><script>var n = 77;</script>')
    r = ns.scan(body, [], {})
    raws = {n["raw"] for n in r["numbers"]}
    assert raws == {"3년"}


def test_year_and_list_marker_excluded():
    r = ns.scan("<p>2026년 기준</p>\n1. 첫째 항목 5회\n2) 둘째", [], {})
    assert {n["raw"] for n in r["numbers"]} == {"5회"}
    reasons = {x["reason"] for x in r["excluded"]}
    assert reasons == {"YEAR", "LIST_MARKER"}


def test_faq_locations_and_q_a_keys():
    r = ns.scan("", [{"q": "3회?", "a": "5%"}, {"question": "x", "answer": "10일"}], {})
    locs = {(n["raw"], n["location"]) for n in r["numbers"]}
    assert locs == {("3회", "faq[0].q"), ("5%", "faq[0].a"), ("10일", "faq[1].a")}


def test_clean_when_all_verified():
    r = ns.scan("<p>5%</p>", [], {"any": [5]})
    assert r["status"] == "CLEAN" and r["unverified"] == []


def test_input_errors_return_error_status():
    assert ns.scan(None, [], {})["status"] == "ERROR"
    assert ns.scan("", "not-a-list", {})["status"] == "ERROR"
    assert ns.scan("", ["x"], {})["status"] == "ERROR"
    assert ns.scan("", [{"question": 1, "answer": "a"}], {})["status"] == "ERROR"


def test_html_entities_unescaped():
    r = ns.scan("<p>5&nbsp;%</p>", [], {})
    assert _by_raw(r, "5\xa0%") or _by_raw(r, "5 %")


def test_review_items_hash_tracks_unverified_and_claims_and_version():
    a = ns.scan(LOAN_BODY, LOAN_FAQ, {})
    b = ns.scan(LOAN_BODY, [], {})
    assert ns.review_items_hash(a) != ns.review_items_hash(b)  # 법적 주장 차이
    c = dict(a, numscan_version=ns.NUMSCAN_VERSION + "-other")   # 현재 버전과 다른 값(버전 상향 후에도 유효)
    assert ns.review_items_hash(a) != ns.review_items_hash(c)
    assert ns.review_items_hash(a) == ns.review_items_hash(ns.scan(LOAN_BODY, LOAN_FAQ, {}))


# ── numscan 규칙 고정(rules lock): numscan 규칙 동작이 바뀌면 NUMSCAN_VERSION 갱신을 요구하는 장치 ──
# 고정된 probe 입력의 ns.scan 결과(동작)를 정규 JSON으로 만든 SHA-256을 버전별 이력 표에 기록한다.
# 규칙 변경 절차: ① NUMSCAN_VERSION 상향(별도 승인) ② 아래 이력 표에 **새 버전 키와 해시를 추가**. 기존 키는 덮어쓰지 않는다.
# 한계: 같은 키의 값을 직접 고치는 변경과 probe 밖 입력의 규칙 변경은 감지하지 못한다. 이 테스트는 의식적 갱신을 요구할 뿐이다.
# "any"(단위 무관 근거 목록) API의 현행 동작도 probe에 포함해 고정한다.

_NS_PROBES = [
    {"id": "money-units", "faq": [], "verified": {},
     "body": "<p>1,000원, 29만원, 29만 원, 5천원, 1억원, 2억, 1억 5,000만원</p>"},
    {"id": "other-units", "faq": [], "verified": {},
     "body": "<p>5%, 5퍼센트, 5 %, 3개월, 3년, 10일, 8시간, 3회, 2건, 5명, 2배, 65세, 7</p>"},
    {"id": "qualifiers", "faq": [], "verified": {},
     "body": "<p>약 29만원, 최대 100회, 최소 3일, 5년 이상, 10% 이하, 3회 미만, 100만원 초과</p>"},
    {"id": "excluded", "faq": [], "verified": {},
     "body": "<p>2026년 기준, 1999년 개정</p>\n1. 첫째 항목 5회\n2) 둘째 항목 3명"},
    {"id": "legal-claims", "verified": {},
     "body": "<p>근로기준법 제36조, 제 405조, 제2항, 제3호, 제1장</p>",
     "faq": [{"question": "근거는?", "answer": "제8조에 따라 5%입니다"}]},
    {"id": "html-handling", "faq": [], "verified": {},
     "body": '<script>var x=999;</script><style>.a{width:100px}</style>'
             '<script type="application/ld+json">{"price": 123456}</script><p>5&nbsp;%와 10,000원</p>'},
    {"id": "faq-keys", "body": "", "verified": {},
     "faq": [{"question": "3회?", "answer": "5%"}, {"q": "몇 일?", "a": "10일"}]},
    {"id": "verified-by-kind", "faq": [], "verified": {"money": [12000000], "percent": [5]},
     "body": "<p>12,000,000원, 3%, 5%, 5년</p>"},
    {"id": "verified-any", "faq": [], "verified": {"any": [5]}, "body": "<p>5%, 5년, 7회</p>"},
    {"id": "error-body-none", "body": None, "faq": [], "verified": {}},
    {"id": "error-faq-not-list", "body": "", "faq": "not-a-list", "verified": {}},
    {"id": "error-faq-item", "body": "", "faq": ["x"], "verified": {}},
]

_NS_RULE_LEDGER = {
    "numscan@1": "4efe704d8f63612c0b4435b87cec39446b4d3173d81abf749c735f5a281d7926",
    # @2(IC-2): 금액 곱셈만 Decimal로 정확히 계산. probe 입력은 모두 정수 금액이라 출력은 @1과 같고 버전 문자열만 다르다
    # (수정 전 probe 출력의 numscan_version 12곳을 @2로 바꿔 해시한 값과 일치함을 확인해 산출).
    "numscan@2": "b15ea32913307cb4e38509dbffeca3b3a5c6f71996a195d8e9ad5ea557e30bf4",
}


def _ns_probe_output():
    return {p["id"]: ns.scan(p["body"], p["faq"], p["verified"]) for p in _NS_PROBES}


def _ns_probe_digest():
    import hashlib
    import json
    payload = json.dumps(_ns_probe_output(), sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_numscan_rule_lock_digest_matches_ledger_for_current_version():
    """numscan 규칙 동작 해시가 현재 NUMSCAN_VERSION의 기록과 같다. 다르면 규칙이 바뀐 것이다."""
    pinned = _NS_RULE_LEDGER.get(ns.NUMSCAN_VERSION)
    assert pinned is not None, f"이력 표에 {ns.NUMSCAN_VERSION} 항목이 없습니다 — 새 버전 키와 해시를 추가하세요"
    assert _ns_probe_digest() == pinned, (
        "numscan 규칙 동작이 바뀌었습니다. 의도한 변경이면 NUMSCAN_VERSION을 올리고(별도 승인) "
        f"이력 표에 새 버전 키와 해시({_ns_probe_digest()})를 추가하세요. 기존 키는 덮어쓰지 마세요.")


def test_numscan_rule_lock_ledger_is_coupled_to_numscan_version():
    """이력 표의 최신 버전이 NUMSCAN_VERSION이고, 모든 기록이 유효한 SHA-256 형식이다."""
    from modules.content_gate import fingerprint as FP
    assert _NS_RULE_LEDGER, "이력 표가 비어 있습니다"
    assert all(k.startswith("numscan@") and k.rsplit("@", 1)[1].isdigit() for k in _NS_RULE_LEDGER)
    assert all(FP.is_sha256(h) for h in _NS_RULE_LEDGER.values())
    latest = max(_NS_RULE_LEDGER, key=lambda k: int(k.rsplit("@", 1)[1]))
    assert latest == ns.NUMSCAN_VERSION, (
        f"이력 표 최신 버전({latest})과 NUMSCAN_VERSION({ns.NUMSCAN_VERSION})이 다릅니다 — 규칙 변경 시 둘을 함께 올려야 합니다")


def test_numscan_rule_lock_probe_covers_declared_scope():
    """probe가 선언한 범위(모든 kind, 수식어, 연도·목록 번호 제외, 조문, HTML 처리, FAQ 키, any, 오류)를 실제로 통과시킨다."""
    out = _ns_probe_output()
    numbers = [n for r in out.values() for n in r["numbers"]]
    assert {n["kind"] for n in numbers} == {"money", "percent", "duration", "count", "other"}
    assert {"약", "최대", "최소", "이상", "이하", "미만", "초과"} <= {q for n in numbers for q in n["qualifier"]}
    assert {"YEAR", "LIST_MARKER"} <= {x["reason"] for r in out.values() for x in r["excluded"]}
    claims = out["legal-claims"]["legal_claims"]
    assert any(c["location"] == "body" for c in claims) and any(c["location"].startswith("faq[") for c in claims)
    html = out["html-handling"]
    assert {n["value"] for n in html["numbers"]} == {5.0, 10000.0}                    # script·style·JSON-LD 제외
    # question/answer 키(faq[0].q·a)와 q/a 키(faq[1].a)를 모두 스캔한다(faq[1].q "몇 일?"에는 숫자가 없음)
    assert {n["location"] for n in out["faq-keys"]["numbers"]} == {"faq[0].q", "faq[0].a", "faq[1].a"}
    by_kind = {n["raw"]: n["verified"] for n in out["verified-by-kind"]["numbers"]}
    assert by_kind == {"12,000,000원": True, "3%": False, "5%": True, "5년": False}
    any_pool = {n["raw"]: n["verified"] for n in out["verified-any"]["numbers"]}
    assert any_pool == {"5%": True, "5년": True, "7회": False}                          # "any"는 단위를 가리지 않음(현행 동작)
    assert [out[i]["status"] for i in ("error-body-none", "error-faq-not-list", "error-faq-item")] == ["ERROR"] * 3
    assert {r["status"] for r in out.values()} == {"HAS_UNVERIFIED", "ERROR"}


# ── IC-2: 소수 금액의 부동소수 오차 제거(금액 곱셈만 Decimal, 결과 value는 float 유지) ──
# 수정 전에는 float 곱셈 때문에 정확히 같은 금액이 미검증으로 분류됐다(예: 1.1억원 → 110000000.00000001).
# 근거 풀은 정수 원이며 비교는 정확한 `==`뿐이다(허용오차·반올림 없음).

def test_ic2_decimal_money_matches_exact_integer_pool():
    failures = []
    for text, pool in (("1.1억원", 110_000_000), ("2.3억", 230_000_000), ("0.07만원", 700),
                       ("1.5천원", 1_500), ("1.1억 원", 110_000_000)):
        r = ns.scan(f"<p>{text}</p>", [], {"money": [pool]})
        n = r["numbers"][0]
        if not (r["status"] == "CLEAN" and r["unverified"] == [] and n["value"] == float(pool)
                and type(n["value"]) is float):
            failures.append((text, r["status"], n["value"]))
    assert failures == [], f"정확히 같은 금액이 일치하지 않습니다: {failures}"


def test_ic2_integer_money_values_are_unchanged():
    expected = {"29만원": 290_000.0, "1,234,567원": 1_234_567.0, "1,000만원": 10_000_000.0,
                "5천원": 5_000.0, "1억원": 100_000_000.0, "2억": 200_000_000.0}
    for text, value in expected.items():
        n = ns.scan(f"<p>{text}</p>", [], {})["numbers"][0]
        assert n["value"] == value and type(n["value"]) is float and n["kind"] == "money", text


def test_ic2_non_integer_money_has_no_integer_basis():
    # 정수 원 근거와 같을 수 없는 금액은 정확히 계산돼도 미검증으로 남는다(허용오차·반올림 없음).
    r = ns.scan("<p>1.123456789억원</p>", [], {"money": [112_345_678, 112_345_679]})
    assert r["status"] == "HAS_UNVERIFIED"
    assert r["numbers"][0]["value"] == 112_345_678.9


def test_ic2_non_money_paths_are_unchanged():
    r = ns.scan("<p>3.595%, 5.5, 3회, 2026년</p>", [], {"percent": [3.595]})
    got = {n["raw"]: (n["kind"], n["value"], n["verified"]) for n in r["numbers"]}
    assert got == {"3.595%": ("percent", 3.595, True), "5.5": ("other", 5.5, False), "3회": ("count", 3.0, False)}


def test_ic2_money_mult_constants_are_int():
    # Decimal * float 은 TypeError 이므로 금액 배수 상수는 모두 정확한 int 여야 한다.
    assert set(ns._MONEY_MULT) == {"원", "천원", "만원", "억원", "억"}
    assert all(type(v) is int for v in ns._MONEY_MULT.values())


def test_ic2_results_are_json_serializable_floats():
    import json
    r = ns.scan("<p>1.1억원, 2.3억, 0.07만원, 1.5천원, 29만원</p>", [], {})
    back = json.loads(json.dumps(r, allow_nan=False, sort_keys=True))
    assert [n["value"] for n in back["numbers"]] == [110_000_000.0, 230_000_000.0, 700.0, 1_500.0, 290_000.0]
    assert all(type(n["value"]) is float for n in r["numbers"])


# ── IC-3 R1·R2: 정책 중립 FAQ 오류 입력의 현행 동작 고정(정책 결정 아님) ──────────────────────────
# 현행 동작 고정, 정책 결정 아님: 빈 값·null·별칭 충돌 등 정책 경계 사례는 포함하지 않는다(Q1~Q5, N12 미결정).

def test_ic3_r1_faq_top_level_dict_is_error():
    # 현행 동작 고정, 정책 결정 아님: FAQ 최상위가 dict 이면 list 가 아니므로 ERROR 이다.
    r = ns.scan("", {}, {})
    assert r["status"] == "ERROR"
    assert r["error"] == "FAQ는 list여야 합니다: dict"


def test_ic3_r2_faq_answer_non_string_is_error():
    # 현행 동작 고정, 정책 결정 아님: answer 가 문자열이 아니면(정수) 질문·답변 형식 오류로 ERROR 이다.
    r = ns.scan("", [{"question": "Q", "answer": 1}], {})
    assert r["status"] == "ERROR"
    assert r["error"] == "FAQ[0]의 질문·답변은 문자열이어야 합니다"
