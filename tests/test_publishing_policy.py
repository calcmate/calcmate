# -*- coding: utf-8 -*-
"""
tests/test_publishing_policy.py
CALCMATE-AUTO-CONTENT-PUBLISHING-POLICY-IMPLEMENT-01 — Publishing Policy
계약(로드/검증/랜덤 시각 생성) 검증. DB/파일/네트워크에 전혀 접근하지 않는다.
"""
import random
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import modules.publishing_policy as pp


def _policy(**weekday_overrides):
    """DEFAULT_POLICY를 복제하고 일부 요일만 덮어써 반환."""
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    policy["weekdays"].update(weekday_overrides)
    return policy


# ── 7개 weekday 정상 ──────────────────────────────────────────────────

def test_default_policy_is_valid():
    assert pp.validate_policy(pp.DEFAULT_POLICY) == []


def test_all_seven_weekdays_present_and_valid():
    policy = pp.DEFAULT_POLICY
    assert set(policy["weekdays"].keys()) == set(pp.WEEKDAYS)
    assert len(pp.WEEKDAYS) == 7


# ── count=0 / count=N + time_ranges 정확히 N개 ───────────────────────

def test_count_0_with_empty_ranges_passes():
    policy = _policy(wed={"count": 0, "time_ranges": []})
    assert pp.validate_policy(policy) == []


def test_count_1_with_one_range_passes():
    policy = _policy(tue={"count": 1, "time_ranges": [{"start": "13:00", "end": "15:00"}]})
    assert pp.validate_policy(policy) == []


def test_count_2_with_two_ranges_passes():
    policy = _policy(fri={"count": 2, "time_ranges": [
        {"start": "09:00", "end": "11:00"},
        {"start": "17:00", "end": "19:00"},
    ]})
    assert pp.validate_policy(policy) == []


def test_count_3_with_three_ranges_passes():
    policy = _policy(mon={"count": 3, "time_ranges": [
        {"start": "09:00", "end": "10:00"},
        {"start": "13:00", "end": "14:00"},
        {"start": "18:00", "end": "19:00"},
    ]})
    assert pp.validate_policy(policy) == []


# ── count/time_ranges 불일치 FAIL ───────────────────────────────────

def test_count_2_with_one_range_fails():
    policy = _policy(mon={"count": 2, "time_ranges": [{"start": "09:00", "end": "11:00"}]})
    errors = pp.validate_policy(policy)
    assert errors != []
    assert any("일치하지" in e for e in errors)


def test_count_0_with_nonempty_ranges_fails():
    policy = _policy(wed={"count": 0, "time_ranges": [{"start": "09:00", "end": "11:00"}]})
    errors = pp.validate_policy(policy)
    assert errors != []


# ── count 검증 ────────────────────────────────────────────────────────

def test_negative_count_fails():
    policy = _policy(mon={"count": -1, "time_ranges": []})
    assert pp.validate_policy(policy) != []


def test_count_wrong_type_string_fails():
    policy = _policy(mon={"count": "1", "time_ranges": [{"start": "09:00", "end": "10:00"}]})
    assert pp.validate_policy(policy) != []


def test_count_bool_type_rejected():
    """bool은 int의 서브클래스이므로 True(==1)가 count로 통과하면 안 된다."""
    policy = _policy(mon={"count": True, "time_ranges": [{"start": "09:00", "end": "10:00"}]})
    assert pp.validate_policy(policy) != []


# ── weekday key 검증 ──────────────────────────────────────────────────

def test_unknown_weekday_key_fails():
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    policy["weekdays"]["holiday"] = {"count": 0, "time_ranges": []}
    errors = pp.validate_policy(policy)
    assert errors != []
    assert any("알 수 없는 요일" in e for e in errors)


def test_missing_weekday_key_fails():
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    del policy["weekdays"]["sun"]
    errors = pp.validate_policy(policy)
    assert errors != []
    assert any("누락된 요일" in e for e in errors)


# ── HH:MM 형식/범위 검증 ─────────────────────────────────────────────

@pytest.mark.parametrize("bad_start", ["9:00", "09:60", "24:00", "abc", "", None, 900])
def test_invalid_start_format_fails(bad_start):
    policy = _policy(mon={"count": 1, "time_ranges": [{"start": bad_start, "end": "18:00"}]})
    assert pp.validate_policy(policy) != []


def test_start_greater_than_end_fails():
    policy = _policy(mon={"count": 1, "time_ranges": [{"start": "18:00", "end": "09:00"}]})
    assert pp.validate_policy(policy) != []


def test_midnight_crossing_range_fails():
    """23:00~01:00처럼 자정을 넘는 범위는 허용하지 않는다."""
    policy = _policy(mon={"count": 1, "time_ranges": [{"start": "23:00", "end": "01:00"}]})
    assert pp.validate_policy(policy) != []


def test_start_equals_end_passes():
    """09:30~09:30은 허용되며 실제 선택값은 09:30 하나다."""
    policy = _policy(mon={"count": 1, "time_ranges": [{"start": "09:30", "end": "09:30"}]})
    assert pp.validate_policy(policy) == []
    r = random.Random(1)
    result = pp.generate_random_time_in_range({"start": "09:30", "end": "09:30"}, rng=r)
    assert result == "09:30"


def test_time_range_missing_key_fails():
    policy = _policy(mon={"count": 1, "time_ranges": [{"start": "09:00"}]})
    assert pp.validate_policy(policy) != []


def test_time_range_unknown_key_fails():
    policy = _policy(mon={"count": 1, "time_ranges": [
        {"start": "09:00", "end": "18:00", "extra": 1}]})
    assert pp.validate_policy(policy) != []


# ── 최상위 키 검증 ────────────────────────────────────────────────────

def test_unknown_top_level_key_fails():
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    policy["unexpected_key"] = 1
    assert pp.validate_policy(policy) != []


def test_missing_top_level_key_fails():
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    del policy["max_pending_reservations"]
    assert pp.validate_policy(policy) != []


def test_policy_not_a_dict_fails():
    assert pp.validate_policy("not a dict") != []
    assert pp.validate_policy(None) != []


# ── timezone 검증 ────────────────────────────────────────────────────

def test_timezone_other_than_asia_seoul_fails():
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    policy["timezone"] = "UTC"
    errors = pp.validate_policy(policy)
    assert errors != []
    assert any("Asia/Seoul" in e for e in errors)


def test_timezone_missing_fails():
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    del policy["timezone"]
    assert pp.validate_policy(policy) != []


# ── max_pending_reservations 검증 ────────────────────────────────────

@pytest.mark.parametrize("bad_value", [0, -1, "10", 1.5, True, None])
def test_max_pending_reservations_invalid_fails(bad_value):
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    policy["max_pending_reservations"] = bad_value
    assert pp.validate_policy(policy) != []


def test_max_pending_reservations_positive_int_passes():
    import copy
    policy = copy.deepcopy(pp.DEFAULT_POLICY)
    policy["max_pending_reservations"] = 1
    assert pp.validate_policy(policy) == []


# ── load_policy() ─────────────────────────────────────────────────────

def test_load_policy_uses_default_when_key_absent():
    policy = pp.load_policy({})
    assert policy == pp.DEFAULT_POLICY


def test_load_policy_uses_cfg_value_when_present():
    import copy
    custom = copy.deepcopy(pp.DEFAULT_POLICY)
    custom["max_pending_reservations"] = 3
    policy = pp.load_policy({"PUBLISHING_POLICY": custom})
    assert policy["max_pending_reservations"] == 3


def test_load_policy_raises_on_invalid_policy_fail_closed():
    import copy
    bad = copy.deepcopy(pp.DEFAULT_POLICY)
    bad["timezone"] = "UTC"
    with pytest.raises(ValueError):
        pp.load_policy({"PUBLISHING_POLICY": bad})


def test_load_policy_does_not_silently_fix_invalid_config():
    """count/time_ranges 불일치를 임의로 보정하지 않고 반드시 예외를 던진다."""
    import copy
    bad = copy.deepcopy(pp.DEFAULT_POLICY)
    bad["weekdays"]["mon"] = {"count": 5, "time_ranges": [{"start": "09:00", "end": "10:00"}]}
    with pytest.raises(ValueError):
        pp.load_policy({"PUBLISHING_POLICY": bad})


# ── 랜덤 시간 생성 ────────────────────────────────────────────────────

def test_random_time_within_range_many_samples():
    r = random.Random(7)
    time_range = {"start": "09:00", "end": "11:00"}
    for _ in range(200):
        hhmm = pp.generate_random_time_in_range(time_range, rng=r)
        h, m = int(hhmm[:2]), int(hhmm[3:])
        total = h * 60 + m
        assert 9 * 60 <= total <= 11 * 60


def test_random_time_boundary_values_reachable():
    """충분히 많은 샘플에서 시작/끝 경계값도 나올 수 있어야 한다(inclusive)."""
    r = random.Random(123)
    time_range = {"start": "09:00", "end": "09:02"}  # 3개 값(09:00,09:01,09:02)만 가능
    seen = set()
    for _ in range(500):
        seen.add(pp.generate_random_time_in_range(time_range, rng=r))
    assert seen == {"09:00", "09:01", "09:02"}


def test_random_time_deterministic_with_same_seed():
    time_range = {"start": "09:00", "end": "18:00"}
    r1 = random.Random(999)
    r2 = random.Random(999)
    results1 = [pp.generate_random_time_in_range(time_range, rng=r1) for _ in range(10)]
    results2 = [pp.generate_random_time_in_range(time_range, rng=r2) for _ in range(10)]
    assert results1 == results2


def test_random_time_no_seconds_granularity():
    """반환 형식은 항상 "HH:MM"(초 단위 없음)."""
    r = random.Random(1)
    hhmm = pp.generate_random_time_in_range({"start": "09:00", "end": "18:00"}, rng=r)
    assert len(hhmm) == 5 and hhmm[2] == ":"


def test_generate_random_time_invalid_range_raises():
    with pytest.raises(ValueError):
        pp.generate_random_time_in_range({"start": "18:00", "end": "09:00"})


# ── weekday_key_for_date / candidate_times_for_date ──────────────────

def test_weekday_key_for_date_monday():
    assert pp.weekday_key_for_date(date(2026, 9, 21)) == "mon"  # 2026-09-21은 월요일


def test_weekday_key_for_date_sunday():
    assert pp.weekday_key_for_date(date(2026, 9, 27)) == "sun"


def test_candidate_times_for_date_matches_count():
    """각 range에서 정확히 1개씩 생성되어 리스트 길이가 count와 같아야 한다."""
    policy = _policy(mon={"count": 3, "time_ranges": [
        {"start": "09:00", "end": "10:00"},
        {"start": "13:00", "end": "14:00"},
        {"start": "18:00", "end": "19:00"},
    ]})
    r = random.Random(5)
    times = pp.candidate_times_for_date(policy, date(2026, 9, 21), rng=r)  # 월요일
    assert len(times) == 3


def test_candidate_times_for_date_zero_count_returns_empty():
    policy = _policy(wed={"count": 0, "time_ranges": []})
    times = pp.candidate_times_for_date(policy, date(2026, 9, 23), rng=random.Random(1))  # 수요일
    assert times == []
