# -*- coding: utf-8 -*-
"""modules/content_gate/numscan.py — CQ24-D3 W2: G-NUMSCAN 본문·FAQ 숫자 추출(순수 함수).

계약: docs/calculator_factory/CQ24-D3_판정_지문_계약.md, 사용자 결정 DC-A.

- 대상: 리뷰어 이후 최종 본문(HTML)과 FAQ([{question, answer}] 또는 [{q, a}]).
- 본문은 script·style(JSON-LD 포함) 블록을 제외하고 태그를 제거한 텍스트를 검사한다.
- 숫자 유형: money(원·만원·천원·억) / percent / duration(년·개월·일·시간) / count(회·건·명·배) / other.
- 조문 번호(제N조·장·절·항·호)는 숫자 검증에 섞지 않고 legal_claims로 따로 보낸다.
- 연도(19xx·20xx년)와 목록 번호(줄 앞 "1." "2)")는 검사에서 제외한다.
- 수식어(약·최대·최소 / 이상·이하·미만·초과)는 qualifier로 기록만 한다.
- 근거 값과 **정확히 같은 값**만 verified로 본다. 반올림·허용오차 대응은 CQ-12/13 결정 전이라 하지 않는다
  (예: "1,079만원"은 10,789,523원과 대응되지 않아 UNVERIFIED — 사람 검토로 간다).

추출 정확도는 보장하지 않는다(검증 사례 부족). "1억 5,000만원" 같은 복합 표기는 두 숫자로 나뉜다.
"""
import html
import re
from decimal import Decimal

from .fingerprint import _sha256, canonical_json

NUMSCAN_VERSION = "numscan@2"

_SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_BLOCK_TAG_RE = re.compile(r"<\s*(br\s*/?|/p|/li|/h[1-6]|/dt|/dd|/div|/tr|p|li|h[1-6]|dt|dd|div|tr)\b[^>]*>", re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_LEGAL_RE = re.compile(r"제\s*(\d+)\s*(조|장|절|항|호)")
_LIST_MARKER_RE = re.compile(r"(?m)^[ \t]*(\d{1,2})[.)](?=\s)")
_NUM_RE = re.compile(
    r"(?:(?P<pre>약|최대|최소)\s*)?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*(?P<unit>억\s*원|억|만\s*원|천\s*원|원|%|퍼센트|개월|년|일|시간|회|건|명|배|세)?"
    r"(?:\s*(?P<post>이상|이하|미만|초과))?"
)
_UNIT_KIND = {
    "원": "money", "만원": "money", "천원": "money", "억원": "money", "억": "money",
    "%": "percent", "퍼센트": "percent",
    "년": "duration", "개월": "duration", "일": "duration", "시간": "duration",
    "회": "count", "건": "count", "명": "count", "배": "count",
    "세": "other",
}
_MONEY_MULT = {"원": 1, "천원": 1_000, "만원": 10_000, "억원": 100_000_000, "억": 100_000_000}
KINDS = ("money", "percent", "duration", "count", "other")


class NumscanInputError(ValueError):
    pass


def html_to_scan_text(article_html: str) -> str:
    """script·style 블록 제거 → 블록 태그를 줄바꿈으로 → 나머지 태그 제거 → HTML 엔티티 해제."""
    if not isinstance(article_html, str):
        raise NumscanInputError(f"본문은 문자열이어야 합니다: {type(article_html).__name__}")
    t = _SCRIPT_STYLE_RE.sub(" ", article_html)
    t = _BLOCK_TAG_RE.sub("\n", t)
    t = _TAG_RE.sub(" ", t)
    return html.unescape(t)


def _faq_items(faq) -> list[tuple[str, str]]:
    """FAQ를 (location, text) 목록으로. question/answer 또는 q/a 키를 허용한다."""
    if faq is None:
        return []
    if not isinstance(faq, list):
        raise NumscanInputError(f"FAQ는 list여야 합니다: {type(faq).__name__}")
    out = []
    for i, item in enumerate(faq):
        if not isinstance(item, dict):
            raise NumscanInputError(f"FAQ[{i}]는 dict여야 합니다")
        q = item.get("question", item.get("q", ""))
        a = item.get("answer", item.get("a", ""))
        if not isinstance(q, str) or not isinstance(a, str):
            raise NumscanInputError(f"FAQ[{i}]의 질문·답변은 문자열이어야 합니다")
        out.append((f"faq[{i}].q", q))
        out.append((f"faq[{i}].a", a))
    return out


def _scan_text(text: str, location: str) -> tuple[list[dict], list[dict], list[dict]]:
    """(numbers, legal_claims, excluded) — 조문 번호를 먼저 떼어 낸 뒤 숫자를 찾는다."""
    legal, excluded, numbers = [], [], []
    masked = list(text)

    def _mask(a, b):
        for k in range(a, b):
            masked[k] = " "

    for m in _LEGAL_RE.finditer(text):
        legal.append({"raw": m.group(0), "context": text[max(0, m.start() - 20):m.end()].strip(),
                      "location": location})
        _mask(m.start(), m.end())
    for m in _LIST_MARKER_RE.finditer(text):
        excluded.append({"raw": m.group(0).strip(), "reason": "LIST_MARKER", "location": location})
        _mask(m.start(), m.end())
    scan = "".join(masked)
    for m in _NUM_RE.finditer(scan):
        raw_num = m.group("num")
        unit = re.sub(r"\s+", "", m.group("unit") or "")
        if unit == "년" and re.fullmatch(r"(19|20)\d{2}", raw_num):
            excluded.append({"raw": m.group(0).strip(), "reason": "YEAR", "location": location})
            continue
        value = float(raw_num.replace(",", ""))
        kind = _UNIT_KIND.get(unit, "other")
        if kind == "money":
            value = float(Decimal(raw_num.replace(",", "")) * Decimal(_MONEY_MULT[unit]))   # IC-2: 금액 환산만 정확한 십진 곱
        qualifier = [q for q in (m.group("pre"), m.group("post")) if q]
        numbers.append({"raw": m.group(0).strip(), "value": value, "unit": unit or None, "kind": kind,
                        "qualifier": qualifier, "location": location})
    return numbers, legal, excluded


def _is_verified(n: dict, verified_values: dict) -> bool:
    pool = set(verified_values.get(n["kind"], ())) | set(verified_values.get("any", ()))
    return any(float(v) == n["value"] for v in pool)


def scan(article_html: str, faq, verified_values: dict | None = None) -> dict:
    """본문+FAQ 숫자 스캔 결과. verified_values: {"money"|"percent"|...|"any": [값, ...]} (money는 원 단위).

    반환: {numscan_version, status(CLEAN/HAS_UNVERIFIED/ERROR), numbers, unverified, legal_claims, excluded}.
    입력 형식 오류는 예외 대신 status=ERROR로 돌려준다(판정에서 ERROR로 집계)."""
    verified_values = verified_values or {}
    try:
        segments = [("body", html_to_scan_text(article_html))] + _faq_items(faq)
    except NumscanInputError as e:
        return {"numscan_version": NUMSCAN_VERSION, "status": "ERROR", "error": str(e),
                "numbers": [], "unverified": [], "legal_claims": [], "excluded": []}
    numbers, legal, excluded = [], [], []
    for loc, text in segments:
        n, l, x = _scan_text(text, loc)
        numbers += n
        legal += l
        excluded += x
    for n in numbers:
        n["verified"] = _is_verified(n, verified_values)
    unverified = [n for n in numbers if not n["verified"]]
    return {
        "numscan_version": NUMSCAN_VERSION,
        "status": "HAS_UNVERIFIED" if unverified else "CLEAN",
        "numbers": numbers, "unverified": unverified, "legal_claims": legal, "excluded": excluded,
    }


def review_items_hash(result: dict) -> str:
    """사람 승인 결속용 지문: 규칙 버전 + 미검증 숫자 + 법적 주장(위치·원문·유형)."""
    payload = {
        "numscan_version": result.get("numscan_version"),
        "unverified": sorted([n["location"], n["raw"], n["kind"]] for n in result.get("unverified", [])),
        "legal_claims": sorted([c["location"], c["raw"]] for c in result.get("legal_claims", [])),
    }
    return _sha256(canonical_json(payload))
