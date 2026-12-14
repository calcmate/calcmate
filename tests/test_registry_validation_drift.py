# -*- coding: utf-8 -*-
"""tests/test_registry_validation_drift.py — STEP 28-131

v2(docs/registry_auto.yaml)와 v3(docs/registry/*_af.yaml) 사이에서 공통 필드
(compute_rules/name/category/field_labels)가 서로 달라졌는지("drift") 순수하게
탐지만 하는 governance 테스트.

이 파일은 drift를 고치지 않는다. 어느 쪽이 "맞는지" 판단하지도 않는다.
오직 "두 registry가 서로 다르다"는 사실을 구조적으로(문자열 비교가 아니라
파싱된 Python object 비교로) 탐지해 명확한 정보와 함께 실패시키는 것까지가
이 파일의 역할이다.

비교 대상은 아래 4개 공통 필드로 한정한다(v2 전용/v3 전용/DB SoT 필드는
의도적으로 제외 — STEP 28-128/130에서 이미 그 이유가 확정됨):
  compute_rules, name, category, field_labels

정규화 정책(문자열 비교나 str(dict) 비교를 쓰지 않고, 파싱된 값 자체를 비교):
  - 필드 key가 없으면 None으로 취급
  - 명시적 None도 None으로 취급(즉 key 없음과 값=None은 서로 drift가 아님)
  - {} 는 {} 그대로 유지(= None과는 다른 값 — None vs {}는 drift로 탐지됨)
  - dict/list는 파싱된 구조 그대로 == 비교(YAML key 순서 차이는 drift 아님)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

# 비교 대상 공통 필드 — v2 전용(law/article/authority/...), v3 전용(status/tier/
# review_checklist/...), DB SoT(formula/input_schema/output_schema)는 제외.
_DRIFT_FIELDS = ("compute_rules", "name", "category", "field_labels")


def detect_registry_drift(v2_data: dict, v3_data: dict, slugs=None) -> list[dict]:
    """v2/v3 registry(이미 파싱된 dict)에서 공통 필드의 drift를 탐지한다.

    v2_data / v3_data: {slug: entry_dict, ...} 형태(yaml.safe_load 결과와 동일 형태).
    slugs: 비교할 slug 목록. None이면 양쪽 키의 합집합.
    반환: [{"slug":..., "field":..., "v2":..., "v3":...}, ...] — drift 없으면 [].

    이 함수는 자동 보정을 하지 않는다 — 반환값을 읽어 사람이 판단한다.
    """
    if slugs is None:
        slugs = sorted(set(v2_data) | set(v3_data))
    drifts = []
    for slug in slugs:
        v2_entry = v2_data.get(slug) or {}
        v3_entry = v3_data.get(slug) or {}
        for field in _DRIFT_FIELDS:
            v2_val = v2_entry.get(field)  # 없으면 None — dict.get()이 정책과 정확히 일치
            v3_val = v3_entry.get(field)
            if v2_val != v3_val:
                drifts.append({"slug": slug, "field": field, "v2": v2_val, "v3": v3_val})
    return drifts


def _format_drift_report(drifts: list[dict]) -> str:
    """사람이 바로 원인을 알 수 있는 형태로 drift 목록을 포맷."""
    lines = ["Registry drift detected:"]
    for d in drifts:
        lines.append(
            f"  slug={d['slug']} field={d['field']} v2={d['v2']!r} v3={d['v3']!r}"
        )
    return "\n".join(lines)


def _assert_no_drift(v2_data: dict, v3_data: dict, slugs=None):
    drifts = detect_registry_drift(v2_data, v3_data, slugs=slugs)
    assert not drifts, _format_drift_report(drifts)


# ═══════════════════════════════════════════════════════════════════════════
# Test 1 — 정상 동일 상태: 동일 slug의 compute_rules가 v2/v3에서 완전히 같으면 PASS
# ═══════════════════════════════════════════════════════════════════════════

def test_identical_compute_rules_passes():
    v2 = {"car-tax": {"name": "자동차세", "category": "세금",
                       "field_labels": {"x": "엑스"},
                       "compute_rules": {"non_negative_inputs": ["car_price"]}}}
    v3 = {"car-tax": {"name": "자동차세", "category": "세금",
                       "field_labels": {"x": "엑스"},
                       "compute_rules": {"non_negative_inputs": ["car_price"]}}}
    _assert_no_drift(v2, v3)


def test_identical_yaml_key_order_is_not_drift():
    """YAML 파싱 후 dict 키 순서가 달라도 값이 같으면 drift 아님."""
    v2 = {"car-tax": {"compute_rules": {"a": 1, "b": 2}}}
    v3 = {"car-tax": {"compute_rules": {"b": 2, "a": 1}}}
    _assert_no_drift(v2, v3)


# ═══════════════════════════════════════════════════════════════════════════
# Test 2 — v2만 규칙 존재(v3는 빈 dict 또는 key 자체 없음) → drift 탐지
# ═══════════════════════════════════════════════════════════════════════════

def test_v2_only_rule_vs_v3_empty_dict_is_drift():
    v2 = {"car-tax": {"compute_rules": {"non_negative_inputs": ["car_price"]}}}
    v3 = {"car-tax": {"compute_rules": {}}}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    d = drifts[0]
    assert d["slug"] == "car-tax" and d["field"] == "compute_rules"
    assert d["v2"] == {"non_negative_inputs": ["car_price"]}
    assert d["v3"] == {}


def test_v2_only_rule_vs_v3_missing_key_is_drift():
    """실제 bmi-calculator/자동차_취등록세_계산기와 동일한 패턴(v3에 키 자체가 없음)."""
    v2 = {"bmi-calculator": {"compute_rules": {"min_value": {"height_cm": 50}}}}
    v3 = {"bmi-calculator": {}}  # compute_rules 키 없음, 다른 필드도 없음(단일 변수 격리)
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["field"] == "compute_rules"
    assert drifts[0]["v2"] == {"min_value": {"height_cm": 50}}
    assert drifts[0]["v3"] is None


# ═══════════════════════════════════════════════════════════════════════════
# Test 3 — v3만 규칙 존재 → drift 탐지(반대 방향도 동일하게 탐지되어야 함)
# ═══════════════════════════════════════════════════════════════════════════

def test_v3_only_rule_is_drift():
    v2 = {"car-tax": {}}  # compute_rules 키 없음
    v3 = {"car-tax": {"compute_rules": {"positive_inputs": ["rate"]}}}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["field"] == "compute_rules"
    assert drifts[0]["v2"] is None
    assert drifts[0]["v3"] == {"positive_inputs": ["rate"]}


# ═══════════════════════════════════════════════════════════════════════════
# Test 4 — 규칙 내용 불일치(둘 다 규칙은 있으나 세부 값이 다름) → drift 탐지
# ═══════════════════════════════════════════════════════════════════════════

def test_content_mismatch_is_drift():
    v2 = {"car-tax": {"compute_rules": {"non_negative_inputs": ["car_price"]}}}
    v3 = {"car-tax": {"compute_rules": {"non_negative_inputs": ["car_price", "tax"]}}}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["v2"] == {"non_negative_inputs": ["car_price"]}
    assert drifts[0]["v3"] == {"non_negative_inputs": ["car_price", "tax"]}


# ═══════════════════════════════════════════════════════════════════════════
# Test 5 — 규칙 종류 자체가 다름(기능적으로 유사해 보여도 동일 object가 아니면 drift)
# ═══════════════════════════════════════════════════════════════════════════

def test_different_rule_type_is_drift_even_if_functionally_similar():
    """min_value:{height_cm:50}과 non_negative_inputs:[height_cm]은 기능적으로
    비슷해 보일 수 있지만(둘 다 0/음수를 어느 정도 배제) 서로 다른 rule 종류이므로
    이 detector는 자동으로 "의미가 같다"고 판단하지 않고 그대로 drift로 취급한다."""
    v2 = {"bmi-calculator": {"compute_rules": {"min_value": {"height_cm": 50}}}}
    v3 = {"bmi-calculator": {"compute_rules": {"non_negative_inputs": ["height_cm"]}}}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["v2"] != drifts[0]["v3"]


# ═══════════════════════════════════════════════════════════════════════════
# Test 6 — None / {} / key 없음 정책
# ═══════════════════════════════════════════════════════════════════════════

def test_key_missing_equals_explicit_none_not_drift():
    """key 없음과 명시적 None은 서로 drift가 아니다(둘 다 '규칙 없음'으로 정규화됨)."""
    v2 = {"x": {}}                              # compute_rules 키 없음
    v3 = {"x": {"compute_rules": None}}         # compute_rules: null
    _assert_no_drift(v2, v3)


def test_none_vs_empty_dict_is_drift():
    """None과 {}는 서로 다른 값으로 간주해 drift로 탐지해야 한다(임의로 동일 취급 금지)."""
    v2 = {"x": {}}                        # → None
    v3 = {"x": {"compute_rules": {}}}     # → {}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["v2"] is None
    assert drifts[0]["v3"] == {}


def test_both_missing_is_not_drift():
    """양쪽 다 compute_rules가 없으면(annual-leave-remaining 등 실제 사례와 동일 패턴)
    둘 다 None으로 정규화되어 drift가 아니다."""
    v2 = {"annual-leave-remaining": {"name": "연차 잔여일 계산기"}}
    v3 = {"annual-leave-remaining": {"name": "연차 잔여일 계산기"}}
    _assert_no_drift(v2, v3)


# ═══════════════════════════════════════════════════════════════════════════
# Test 7 — 다른 공통 필드(name/category/field_labels) drift
# ═══════════════════════════════════════════════════════════════════════════

def test_name_drift_detected():
    v2 = {"x": {"name": "원래이름"}}
    v3 = {"x": {"name": "바뀐이름"}}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["field"] == "name"
    assert drifts[0]["v2"] == "원래이름" and drifts[0]["v3"] == "바뀐이름"


def test_category_drift_detected():
    v2 = {"x": {"category": "세금"}}
    v3 = {"x": {"category": "노무/급여"}}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["field"] == "category"


def test_field_labels_drift_detected():
    v2 = {"x": {"field_labels": {"a": "에이"}}}
    v3 = {"x": {"field_labels": {"a": "에이", "b": "비"}}}
    drifts = detect_registry_drift(v2, v3)
    assert len(drifts) == 1
    assert drifts[0]["field"] == "field_labels"
    assert drifts[0]["v2"] == {"a": "에이"}
    assert drifts[0]["v3"] == {"a": "에이", "b": "비"}


def test_multiple_drifts_reported_together():
    """여러 drift가 동시에 존재하면 한 번에 모두 반환되어야 한다."""
    v2 = {"x": {"name": "A", "category": "세금",
                "compute_rules": {"positive_inputs": ["r"]}}}
    v3 = {"x": {"name": "B", "category": "노무",
                "compute_rules": {}}}
    drifts = detect_registry_drift(v2, v3)
    fields = {d["field"] for d in drifts}
    assert fields == {"name", "category", "compute_rules"}
    assert len(drifts) == 3


# ═══════════════════════════════════════════════════════════════════════════
# 실제 registry 무변경 확인(이번 STEP은 테스트 코드만 추가) — 위 테스트들은 전부
# 순수 in-memory dict만 사용하므로 파일 I/O 자체가 없지만, 이중 확인 차원에서
# git status로 실제 registry 파일이 이번 STEP 동안 변경되지 않았음을 재확인한다.
# ═══════════════════════════════════════════════════════════════════════════

# ── D4-a(CALCMATE-CQ05-D4A-REGISTRY-TEST-INTEGRITY-IMPLEMENT-01): Registry 실행 전후 비교 ─────
# git 작업 트리 청결 대신, 검사 동작 직전·직후의 Registry 경로 집합과 실제 바이트 SHA-256을 비교한다.
# 기존 사용자 변경(미커밋)은 실행 전 상태를 기준으로 삼으므로 실패 원인이 되지 않는다.
# 열거·해시를 끝까지 하지 못하면 예외가 나며, 그 경우 "변경 없음"으로 판정하지 않는다.
_REGISTRY_TARGETS = ("docs/registry_auto.yaml", "docs/registry")   # 파일과 디렉터리를 각각 명시


def _registry_snapshot(root: Path) -> dict:
    """{정규화 상대 경로: (유형, 값)}. 일반 파일=실제 바이트 SHA-256, 심볼릭 링크·junction=링크 대상,
    디렉터리=None, 그 밖의 유형=None, 대상 자체가 없으면 ("missing", None)."""
    import hashlib
    import os

    snap = {}

    def _add(p: Path) -> None:
        rel = p.relative_to(root).as_posix()
        if p.is_symlink() or os.path.isjunction(p):
            snap[rel] = ("link", os.readlink(p))
        elif p.is_file():
            snap[rel] = ("file", hashlib.sha256(p.read_bytes()).hexdigest())
        elif p.is_dir():
            snap[rel] = ("dir", None)
        else:
            snap[rel] = ("other", None)

    def _raise(err):            # os.walk 열거 오류를 삼키지 않는다
        raise err

    for target in _REGISTRY_TARGETS:
        p = root / target
        if not p.exists() and not p.is_symlink():
            snap[target] = ("missing", None)
            continue
        _add(p)
        if p.is_dir() and not p.is_symlink() and not os.path.isjunction(p):
            for dirpath, dirnames, filenames in os.walk(p, onerror=_raise, followlinks=False):
                for name in sorted(dirnames + filenames):
                    _add(Path(dirpath) / name)
    return snap


def _registry_snapshot_diff(before: dict, after: dict) -> list[str]:
    diffs = []
    for rel in sorted(set(before) | set(after)):
        if rel not in after:
            diffs.append(f"삭제: {rel}")
        elif rel not in before:
            diffs.append(f"추가: {rel} {after[rel]}")
        elif before[rel] != after[rel]:
            diffs.append(f"변경: {rel} {before[rel]} -> {after[rel]}")
    return diffs


def _assert_registry_unchanged_by(action, root: Path) -> dict:
    """action() 전후 Registry 스냅샷이 같아야 한다. 외부 무결성 모드(운영 파일 대신 deferred 표식)에서는
    실제 해시 비교를 확정할 수 없으므로 성공으로 처리하지 않는다."""
    import pytest
    import conftest as C

    if C.INTEGRITY_MODE == "external":
        pytest.fail("외부 무결성 모드: Registry 실행 전후 실제 해시 비교를 확정할 수 없음(성공으로 처리하지 않음)")
    before = _registry_snapshot(root)
    action()
    after = _registry_snapshot(root)
    diffs = _registry_snapshot_diff(before, after)
    assert not diffs, "검사 동작이 Registry를 변경함:\n  " + "\n  ".join(diffs)
    assert before, "Registry 스냅샷이 비어 있음 — 비교가 완료되지 않았다"
    return before


def _make_tmp_registry(tmp_path: Path) -> Path:
    (tmp_path / "docs" / "registry").mkdir(parents=True)
    (tmp_path / "docs" / "registry_auto.yaml").write_bytes(b"a: 1\n")
    (tmp_path / "docs" / "registry" / "x_af.yaml").write_bytes(b"x: 1\n")
    (tmp_path / "docs" / "registry" / "y.yaml").write_bytes(b"y: 1\n")
    return tmp_path


def _detection_case(tmp_path: Path, case: str):
    """임시 Registry 사본에서만 변경을 일으켜 탐지 여부를 확인한다(운영 Registry 무접근)."""
    import pytest

    root = _make_tmp_registry(tmp_path)
    actions = {
        "none": lambda: None,
        "modify": lambda: (root / "docs" / "registry" / "x_af.yaml").write_bytes(b"x: 2\n"),
        "modify_auto": lambda: (root / "docs" / "registry_auto.yaml").write_bytes(b"a: 2\n"),
        "add": lambda: (root / "docs" / "registry" / "z.yaml").write_bytes(b"z: 1\n"),
        "delete": lambda: (root / "docs" / "registry" / "y.yaml").unlink(),
        "delete_auto": lambda: (root / "docs" / "registry_auto.yaml").unlink(),
    }
    if case == "none":
        assert _assert_registry_unchanged_by(actions[case], root)
    else:
        with pytest.raises(AssertionError) as ei:
            _assert_registry_unchanged_by(actions[case], root)
        assert "검사 동작이 Registry를 변경함" in str(ei.value)


def _unreadable_case(tmp_path: Path, monkeypatch):
    """대상 파일을 읽을 수 없으면 스냅샷이 예외로 끝나고 '변경 없음'으로 판정되지 않는다."""
    import pytest

    root = _make_tmp_registry(tmp_path)
    target = root / "docs" / "registry" / "x_af.yaml"
    real_read_bytes = Path.read_bytes

    def _read_bytes(self):
        if self == target:
            raise PermissionError(13, "unreadable (test)")
        return real_read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", _read_bytes)
    with pytest.raises(PermissionError):
        _assert_registry_unchanged_by(lambda: None, root)
    monkeypatch.setattr(Path, "read_bytes", real_read_bytes)


def _walk_error_case(tmp_path: Path, monkeypatch):
    """디렉터리 열거 오류도 삼키지 않는다."""
    import os
    import pytest

    root = _make_tmp_registry(tmp_path)
    real_walk = os.walk

    def _walk(top, onerror=None, followlinks=False):
        if onerror:
            onerror(PermissionError(13, "cannot list (test)"))
        return real_walk(top, onerror=onerror, followlinks=followlinks)

    monkeypatch.setattr(os, "walk", _walk)
    with pytest.raises(PermissionError):
        _registry_snapshot(root)
    monkeypatch.setattr(os, "walk", real_walk)


def test_real_registry_files_untouched():
    """이 파일의 drift 탐지 동작(실제 Registry 읽기·비교)이 Registry를 바꾸지 않는지 실행 전후
    경로 집합·바이트 SHA-256 비교로 확인한다(D4-a). 이전에는 git status 청결을 요구해 사용자의
    기존 미커밋 변경(labor_af.yaml 등)과 테스트가 만든 변경을 구분하지 못했다."""
    root = Path(__file__).resolve().parent.parent

    def _action():
        detect_registry_drift(_load_real_v2(), _load_real_v3())

    _assert_registry_unchanged_by(_action, root)


def test_registry_snapshot_detects_change_add_delete(tmp_path):
    """D4-a 비교 로직 자체 검증 — 임시 사본에서만: 변경 없음 통과 / 바이트 변경·추가·삭제 실패."""
    for case in ("none", "modify", "modify_auto", "add", "delete", "delete_auto"):
        _detection_case(tmp_path / case, case)


def test_registry_snapshot_fails_closed_when_unreadable(tmp_path, monkeypatch):
    """대상 파일을 읽거나 디렉터리를 열거할 수 없으면 '변경 없음'으로 판정하지 않는다."""
    _unreadable_case(tmp_path / "unreadable", monkeypatch)
    _walk_error_case(tmp_path / "walk", monkeypatch)


# ═══════════════════════════════════════════════════════════════════════════
# STEP 28-134 — v2 field_labels drift 정합화(annual-leave-remaining,
# real-estate-brokerage-fee) 회귀 테스트. 실제 docs/registry_auto.yaml /
# docs/registry/*.yaml을 읽기 전용으로 읽어 검증한다(이 파일들을 쓰지 않음).
# ═══════════════════════════════════════════════════════════════════════════

def _load_real_v2():
    import yaml
    root = Path(__file__).resolve().parent.parent
    with open(root / "docs" / "registry_auto.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _load_real_v3():
    import yaml
    import glob
    root = Path(__file__).resolve().parent.parent
    v3 = {}
    for path in glob.glob(str(root / "docs" / "registry" / "*.yaml")):
        with open(path, encoding="utf-8") as f:
            d = yaml.safe_load(f) or {}
        for slug, entry in d.items():
            if isinstance(entry, dict):
                v3[slug] = entry
    return v3


def test_annual_leave_remaining_field_labels_matches_v3():
    """v2의 field_labels가 months_of_service 기준으로 v3와 완전히 일치해야 한다
    (STEP 28-133에서 확정된 SSOT: DB/v3/실제 HTML·JS 전부 months_of_service)."""
    v2 = _load_real_v2()
    v3 = _load_real_v3()
    fl2 = v2["annual-leave-remaining"]["field_labels"]
    fl3 = v3["annual-leave-remaining"]["field_labels"]
    assert "months_of_service" in fl2
    assert "years_of_service" not in fl2
    assert fl2 == fl3


def test_real_estate_brokerage_fee_field_labels_matches_v3():
    """v2의 field_labels에서 applied_rate_pct가 제거되어 v3와 완전히 일치해야 한다
    (STEP 28-133에서 확정: DB/v3/실제 HTML·JS 어디에도 applied_rate_pct 없음)."""
    v2 = _load_real_v2()
    v3 = _load_real_v3()
    fl2 = v2["real-estate-brokerage-fee"]["field_labels"]
    fl3 = v3["real-estate-brokerage-fee"]["field_labels"]
    assert "applied_rate_pct" not in fl2
    assert fl2 == fl3


def test_other_v2_fields_preserved_for_fixed_slugs():
    """field_labels 외 다른 필드(compute_rules 포함)는 이번 정합화로 변경되지 않아야 한다."""
    v2 = _load_real_v2()
    alr = v2["annual-leave-remaining"]
    reb = v2["real-estate-brokerage-fee"]

    # annual-leave-remaining은 애초에 compute_rules가 없던 계산기 — 여전히 없어야 함
    assert not alr.get("compute_rules")
    assert alr["name"] == "연차 잔여일 계산기"
    assert alr["category"] == "노동/고용법"
    assert alr["needs_human_legal"] is True

    # real-estate-brokerage-fee도 compute_rules 없음 그대로 유지
    assert not reb.get("compute_rules")
    assert reb["name"] == "부동산 중개수수료 계산기"
    assert reb["category"] == "부동산/임대"


def test_drift_detector_reports_zero_drift_after_full_sync():
    """STEP 28-134(field_labels) + STEP 28-135(compute_rules, update_compute_rules()
    사용) 정합화 이후, 실제 registry v2 slug 전체에서 공통 필드 drift가 0건이어야 한다."""
    v2 = _load_real_v2()
    v3 = _load_real_v3()
    drifts = detect_registry_drift(v2, v3, slugs=sorted(v2.keys()))

    assert len(drifts) == 0, _format_drift_report(drifts)
