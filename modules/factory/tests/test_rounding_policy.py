# -*- coding: utf-8 -*-
"""CALCMATE-RD08-ROUNDING-POLICY-IMPLEMENTATION-01 — Factory RoundingPolicy.round_value 단위 테스트.

승인된 결함 수정만 검증한다.
- HALF_UP(0 이상): 0.49999999999999994→0, 1.005(소수 2자리)→1.01 등 float 경계·자릿수 결함 수정.
- CEILING/FLOOR: 음수 처리 수정(CEILING(-1.4)=-1, FLOOR(-1.4)=-2) — +∞/−∞ 방향 의미.
- HALF_DOWN(0 이상): 1e15+0.5→1e15 등 큰 값 결함 수정.
- 결과 0은 +0.0(-0.0 아님), 반환형 float.

음수 HALF_UP·HALF_DOWN·UP·DOWN과 HALF_EVEN은 정책 결정 전 현행 동작을 그대로 고정한다
(음수 반올림 계약은 미결정 — 아래 '현행 고정' 테스트는 승인된 정책이 아니라 현재 동작의 기록이다).
RD-08 표시 정책(HALF_UP 사사오입)의 공식 근거는 NOT_CONFIRMED다.
"""
import math

import pytest

from modules.factory.semantics import RoundingMode, RoundingPolicy


def rv(mode, value, precision=0):
    return RoundingPolicy(mode=mode, precision=precision).round_value(value)


def same(a, b):
    """값과 0의 부호까지 같은지(math.copysign으로 -0.0 구분)."""
    return a == b and math.copysign(1.0, a) == math.copysign(1.0, b)


# ── HALF_UP (0 이상) ────────────────────────────────────────────────────────

@pytest.mark.parametrize("value,precision,expected", [
    (0.49999999999999994, 0, 0.0),   # 이전: floor(x + 0.5) = 1
    (0.5, 0, 1.0),
    (1.5, 0, 2.0),
    (2.5, 0, 3.0),
    (0.4, 0, 0.0),
    (536821.623, 0, 536822.0),
    (250000.5, 0, 250001.0),
    (1234.5, 0, 1235.0),
    (1.005, 2, 1.01),                # 이전: 1.0 (float 곱셈 오차)
    (2.675, 2, 2.68),
    (0.125, 2, 0.13),
    (0.0, 0, 0.0),
])
def test_half_up_non_negative(value, precision, expected):
    r = rv(RoundingMode.HALF_UP, value, precision)
    assert type(r) is float and same(r, expected), r


# ── CEILING / FLOOR ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("value,precision,ceiling,floor", [
    (-1.4, 0, -1.0, -2.0),
    (-2.5, 0, -2.0, -3.0),
    (-0.4, 0, 0.0, -1.0),            # CEILING 결과 0은 +0.0
    (1.4, 0, 2.0, 1.0),
    (2.5, 0, 3.0, 2.0),
    (3.0, 0, 3.0, 3.0),              # 정수
    (-3.0, 0, -3.0, -3.0),
    (2.9999999999999996, 0, 3.0, 2.0),   # 정수에 가까운 값
    (-2.9999999999999996, 0, -2.0, -3.0),
    (1.1, 2, 1.1, 1.1),              # 이전 CEILING: 1.11 (float 곱셈 오차)
    (-1.005, 2, -1.0, -1.01),
])
def test_ceiling_and_floor_directions(value, precision, ceiling, floor):
    c = rv(RoundingMode.CEILING, value, precision)
    f = rv(RoundingMode.FLOOR, value, precision)
    assert type(c) is float and type(f) is float
    assert same(c, ceiling), c
    assert same(f, floor), f


# ── HALF_DOWN (0 이상) ──────────────────────────────────────────────────────

@pytest.mark.parametrize("value,precision,expected", [
    (1e15 + 0.5, 0, 1e15),           # 이전: 1e15 + 1 (매직 상수 0.499999999999 오차)
    (250000.5, 0, 250000.0),         # 동률 → 아래쪽
    (2.5, 0, 2.0),
    (0.5, 0, 0.0),
    (2.6, 0, 3.0),                   # 동률 아님
    (2.4, 0, 2.0),
    (1.005, 2, 1.0),
])
def test_half_down_non_negative(value, precision, expected):
    r = rv(RoundingMode.HALF_DOWN, value, precision)
    assert type(r) is float and same(r, expected), r


# ── 음수 0 정규화 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("mode", list(RoundingMode))
@pytest.mark.parametrize("value", [-0.0, -0.4, -0.125])
def test_zero_results_are_positive_zero(mode, value):
    r = rv(mode, value, 0)
    if r == 0:
        assert math.copysign(1.0, r) == 1.0, (mode, value, r)


# ── 현행 고정: 음수 HALF_UP·HALF_DOWN·UP·DOWN, HALF_EVEN (정책 결정 전) ──────────────

@pytest.mark.parametrize("mode,value,expected", [
    (RoundingMode.HALF_UP, -0.5, 0.0),       # 현행(+∞ 방향, JS Math.round와 같음) — 0에서 먼 쪽 아님
    (RoundingMode.HALF_UP, -2.5, -2.0),
    (RoundingMode.HALF_UP, -1.4, -1.0),
    (RoundingMode.HALF_UP, -1.6, -2.0),
    (RoundingMode.HALF_DOWN, -2.5, -3.0),
    (RoundingMode.HALF_DOWN, -0.5, -1.0),
    (RoundingMode.UP, -1.4, -1.0),           # 현행 ceil
    (RoundingMode.UP, 1.4, 2.0),
    (RoundingMode.DOWN, -1.4, -2.0),         # 현행 floor
    (RoundingMode.DOWN, 1.4, 1.0),
    (RoundingMode.HALF_EVEN, 2.5, 2.0),
    (RoundingMode.HALF_EVEN, -2.5, -2.0),
    (RoundingMode.HALF_EVEN, 3.5, 4.0),
])
def test_current_behavior_pinned_until_negative_contract_decided(mode, value, expected):
    r = rv(mode, value, 0)
    assert type(r) is float and same(r, expected), r


# ── 기존 계약 보존 ─────────────────────────────────────────────────────────

def test_precision_below_zero_is_noop():
    assert RoundingPolicy(mode=RoundingMode.HALF_UP, precision=-1).round_value(2.5) == 2.5


def test_apply_to_excludes_other_fields():
    pol = RoundingPolicy(mode=RoundingMode.HALF_UP, precision=0, apply_to=["monthly_payment"])
    assert pol.round_value(2.5, "total_payment") == 2.5
    assert pol.round_value(2.5, "monthly_payment") == 3.0


def test_default_mode_is_half_up():
    assert RoundingPolicy().mode is RoundingMode.HALF_UP


def test_large_values_do_not_fail():
    assert rv(RoundingMode.HALF_UP, 1e300, 2) == 1e300
    assert rv(RoundingMode.FLOOR, -1e300, 0) == -1e300


@pytest.mark.parametrize("mode", list(RoundingMode))
def test_non_finite_inputs_keep_previous_behavior(mode):
    """NaN·Infinity는 기존 식을 그대로 탄다 — 결과가 값이면 비유한 값, 아니면 기존과 같은 예외 종류."""
    for v in (float("nan"), float("inf"), float("-inf")):
        try:
            r = rv(mode, v, 0)
        except (ValueError, OverflowError):
            continue
        assert not math.isfinite(r)


# ═══════════════════════════════════════════════════════════════════════════
# CALCMATE-RD08-UP-DOWN-POSITIVE-IMPLEMENTATION-01 — UP/DOWN 양수 소수 자릿수(float 곱셈 오차) 수정
# 0 이상에서 UP = 0에서 먼 쪽 올림, DOWN = 0 쪽 내림. 음수 UP/DOWN은 위 '현행 고정' 테스트 그대로.
# ═══════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("value,precision,expected", [
    (1.1, 2, 1.1),          # 이전: 1.11 (1.1 × 100 = 110.00000000000001 → ceil)
    (0.07, 2, 0.07),        # 이전: 0.08
    (0.14, 2, 0.14),
    (4.03, 3, 4.03),        # 이전: 4.031
    (1.11, 2, 1.11),
    (1.111, 2, 1.12),       # 비경계: 실제 올림
    (0.001, 2, 0.01),
    (2.5, 1, 2.5),
    (2.51, 1, 2.6),
    (1.4, 0, 2.0),
    (3.0, 0, 3.0),          # 양의 정수
    (3.0, 2, 3.0),
    (0.0, 2, 0.0),
])
def test_up_non_negative_decimal_places(value, precision, expected):
    r = rv(RoundingMode.UP, value, precision)
    assert type(r) is float and same(r, expected), r


@pytest.mark.parametrize("value,precision,expected", [
    (0.29, 2, 0.29),        # 이전: 0.28 (0.29 × 100 = 28.999999999999996 → floor)
    (1.13, 2, 1.13),        # 이전: 1.12
    (0.57, 2, 0.57),
    (2.01, 3, 2.01),        # 이전: 2.009
    (1.005, 2, 1.0),        # 정상 사례(수정 전후 동일): 1.005의 둘째 자리 아래 버림 = 1.00
    (1.119, 2, 1.11),       # 비경계: 실제 내림
    (2.59, 1, 2.5),
    (2.5, 1, 2.5),
    (1.6, 0, 1.0),
    (3.0, 0, 3.0),
    (0.009, 2, 0.0),        # 결과 0 → +0.0
])
def test_down_non_negative_decimal_places(value, precision, expected):
    r = rv(RoundingMode.DOWN, value, precision)
    assert type(r) is float and same(r, expected), r


@pytest.mark.parametrize("precision", [0, 1, 2, 3])
def test_up_down_values_already_at_precision_are_unchanged(precision):
    """이미 precision 자리 이하인 값은 UP·DOWN 모두 그대로여야 한다(float 곱셈 오차로 1단위 움직이지 않음)."""
    step = 10 ** -precision
    for k in range(1, 3001):
        x = float(repr(round(k * step, precision)))
        assert rv(RoundingMode.UP, x, precision) == x, (x, precision)
        assert rv(RoundingMode.DOWN, x, precision) == x, (x, precision)


def test_up_never_below_and_down_never_above_input_for_large_values():
    """float↔Decimal 변환이 단조라 UP ≥ 입력, DOWN ≤ 입력. 이전 구현은 UP(1e15+0.5, 1자리)를 1e15+0.4로 돌려줬다."""
    assert rv(RoundingMode.UP, 1e15 + 0.5, 1) == 1e15 + 0.5
    assert rv(RoundingMode.DOWN, 1e15 + 0.5, 1) == 1e15 + 0.5
    for x in (1e15 + 0.2, 123456789.987654, 2.0 ** 53, 1e17, 9.87654321e14):
        for p in (0, 1, 2, 3, 6):
            assert rv(RoundingMode.UP, x, p) >= x and rv(RoundingMode.DOWN, x, p) <= x, (x, p)


def test_float_representation_limit_is_not_exceeded():
    """1e15+0.2는 float로 1000000000000000.25다 — 2자리 UP/DOWN 결과는 같은 float로 돌아온다.
    float로 표현할 수 없는 10진 정밀도는 보장하지 않는다(결과는 가장 가까운 float)."""
    x = 1e15 + 0.2
    assert rv(RoundingMode.UP, x, 2) == x and rv(RoundingMode.DOWN, x, 2) == x
    assert rv(RoundingMode.UP, x, 0) == 1e15 + 1 and rv(RoundingMode.DOWN, x, 0) == 1e15


# ═══════════════════════════════════════════════════════════════════════════
# CALCMATE-RD08-HALF-EVEN-POLICY-IMPLEMENTATION-01 — HALF_EVEN 10진 표현 기준(정책 B)
# float의 가장 짧은 10진 표현(repr)으로 동률을 판정해 짝수 쪽으로 보낸다(부호 대칭).
# 이전 Python round()는 실제 2진 값으로 판정해 0.05(1자리)→0.1, 2.675(2자리)→2.67이었다.
# ═══════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("value,precision,expected", [
    (0.05, 1, 0.0),         # 이전: 0.1
    (0.15, 1, 0.2),         # 이전: 0.1
    (0.45, 1, 0.4),         # 이전: 0.5
    (0.25, 1, 0.2),         # 2진으로도 정확한 동률(수정 전후 동일)
    (0.35, 1, 0.4),         # 이전: 0.3
    (2.675, 2, 2.68),       # 이전: 2.67
    (0.025, 2, 0.02),       # 이전: 0.03
    (0.125, 2, 0.12),
    (0.0005, 3, 0.0),       # 이전: 0.001 (결과 0 → +0.0)
    (-0.15, 1, -0.2),       # 음수 대칭
    (-2.675, 2, -2.68),
    (-0.025, 2, -0.02),
])
def test_half_even_decimal_ties(value, precision, expected):
    r = rv(RoundingMode.HALF_EVEN, value, precision)
    assert type(r) is float and same(r, expected), r


@pytest.mark.parametrize("value,precision,expected", [
    (0.16, 1, 0.2),         # 동률 아님
    (0.14, 1, 0.1),
    (2.6751, 2, 2.68),
    (2.6749, 2, 2.67),
    (1.005, 2, 1.0),        # 10진 동률 → 짝수(0) 쪽
    (1.015, 2, 1.02),       # 10진 동률 → 짝수(2) 쪽
    (536821.625, 2, 536821.62),
    (2.5, 0, 2.0),          # 기존 고정 사례(정수 자리)
    (-2.5, 0, -2.0),
    (3.5, 0, 4.0),
    (0.5, 0, 0.0),
    (1.5, 0, 2.0),
    (1.6, 0, 2.0),
    (-1.6, 0, -2.0),
])
def test_half_even_non_ties_and_integer_places(value, precision, expected):
    r = rv(RoundingMode.HALF_EVEN, value, precision)
    assert type(r) is float and same(r, expected), r


@pytest.mark.parametrize("value", [0.0, -0.0, -0.04, -0.0004])
def test_half_even_zero_results_are_positive_zero(value):
    r = rv(RoundingMode.HALF_EVEN, value, 1)
    assert r == 0 and math.copysign(1.0, r) == 1.0, r


def test_half_even_large_values_keep_previous_results():
    """큰 값은 이전 Python round()와 같은 결과(동률 판정이 달라지지 않는 범위)."""
    for x, p in ((1e15 + 0.5, 0), (1e15 + 0.2, 1), (2.0 ** 53, 2), (1e300, 2), (-1e15 - 0.5, 0)):
        assert rv(RoundingMode.HALF_EVEN, x, p) == round(x, p), (x, p)


def test_half_even_non_finite_inputs_keep_previous_path():
    """NaN·±Infinity는 기존 경로(Python round)를 그대로 탄다 — 값이 그대로 돌아온다."""
    assert math.isnan(rv(RoundingMode.HALF_EVEN, float("nan"), 2))
    assert rv(RoundingMode.HALF_EVEN, float("inf"), 2) == float("inf")
    assert rv(RoundingMode.HALF_EVEN, float("-inf"), 0) == float("-inf")
