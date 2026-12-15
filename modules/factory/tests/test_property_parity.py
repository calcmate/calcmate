# -*- coding: utf-8 -*-
"""
modules.factory.tests.test_property_parity -- Property-based tests for Factory contracts

PT-01: compare_values() symmetry
PT-02: Explicit tolerance=0 comparison
PT-03: NaN/Infinity handling
PT-04: Valid loan inputs yield positive monthly payment
PT-05: Zero interest rate repayment relationship
"""
import math
from hypothesis import given, settings, strategies as st
import pytest

from modules.factory.parity import compare_values
from loan_ground_truth_parity import calculate_existing_loan


# ===== PT-01: compare_values() symmetry =====
@settings(derandomize=True, max_examples=100, deadline=None)
@given(
    a=st.floats(allow_nan=False, allow_infinity=False, width=64),
    b=st.floats(allow_nan=False, allow_infinity=False, width=64),
    tol=st.floats(min_value=0.0, max_value=1e6, allow_nan=False, allow_infinity=False),
)
def test_compare_values_symmetry(a, b, tol):
    """compare_values(a, b, tol) == compare_values(b, a, tol) for numeric inputs.
    
    Note: relative_diff is NOT symmetric (it's relative to reference value),
    so we only check passed, difference, and tolerance symmetry.
    """
    result_ab = compare_values(a, b, tol, "test")
    result_ba = compare_values(b, a, tol, "test")

    assert result_ab.passed == result_ba.passed
    assert result_ab.difference == result_ba.difference
    assert result_ab.tolerance == result_ba.tolerance


@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    a=st.text(min_size=0, max_size=50),
    b=st.text(min_size=0, max_size=50),
    tol=st.floats(min_value=0.0, max_value=1e6, allow_nan=False, allow_infinity=False),
)
def test_compare_values_symmetry_strings(a, b, tol):
    """compare_values symmetry for string inputs."""
    result_ab = compare_values(a, b, tol, "test")
    result_ba = compare_values(b, a, tol, "test")

    assert result_ab.passed == result_ba.passed


# ===== PT-02: Explicit tolerance=0 comparison =====
@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    a=st.floats(allow_nan=False, allow_infinity=False, width=32),
    b=st.floats(allow_nan=False, allow_infinity=False, width=32),
)
def test_compare_values_tolerance_zero_exact_match(a, b):
    """tolerance=0 requires exact match for numeric values."""
    result = compare_values(a, b, 0.0, "test")

    if a == b:
        assert result.passed is True
        assert result.difference == 0.0
    else:
        assert result.passed is False
        assert result.difference == abs(a - b)


@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    a=st.text(min_size=0, max_size=20),
    b=st.text(min_size=0, max_size=20),
)
def test_compare_values_tolerance_zero_strings(a, b):
    """tolerance=0 for strings still requires exact match."""
    result = compare_values(a, b, 0.0, "test")

    if a == b:
        assert result.passed is True
    else:
        assert result.passed is False


# ===== PT-03: NaN/Infinity handling =====
def test_compare_values_nan_reference():
    """NaN in reference value -> FAIL (not passed)."""
    result = compare_values(float('nan'), 100.0, 1e-9, "test")
    assert result.passed is False
    assert result.difference is not None and math.isnan(result.difference)


def test_compare_values_nan_production():
    """NaN in production value -> FAIL."""
    result = compare_values(100.0, float('nan'), 1e-9, "test")
    assert result.passed is False
    assert result.difference is not None and math.isnan(result.difference)


def test_compare_values_both_nan():
    """Both NaN -> FAIL (NaN comparison always fails)."""
    result = compare_values(float('nan'), float('nan'), 1e-9, "test")
    assert result.passed is False


def test_compare_values_infinity():
    """Infinity comparison: inf vs inf produces NaN diff -> FAIL per current implementation."""
    result = compare_values(float('inf'), float('inf'), 1e-9, "test")
    # inf - inf = NaN in Python, so comparison fails
    assert result.passed is False
    assert result.difference is not None and math.isnan(result.difference)

    result = compare_values(float('inf'), 100.0, 1e-9, "test")
    assert result.passed is False
    assert result.difference == float('inf')


# ===== PT-04: Valid loan inputs yield positive monthly payment =====
@settings(derandomize=True, max_examples=200, deadline=None)
@given(
    principal=st.integers(min_value=1, max_value=10_000_000_000),
    annual_rate=st.floats(min_value=1e-4, max_value=50.0, allow_nan=False, allow_infinity=False),
    term_years=st.integers(min_value=1, max_value=50),
)
def test_loan_positive_monthly_payment(principal, annual_rate, term_years):
    """Valid loan inputs yield positive monthly payment.
    
    Note: rate >= 1e-4 to avoid numerical issues with factor - 1 when rate is very small.
    """
    result = calculate_existing_loan(principal, annual_rate, term_years)

    assert result is not None, f"Valid inputs returned None: p={principal}, r={annual_rate}, t={term_years}"
    assert isinstance(result, dict)
    assert "monthly_payment" in result
    assert "total_payment" in result
    assert "total_interest" in result

    assert result["monthly_payment"] > 0, f"Monthly payment not positive: {result['monthly_payment']}"
    assert result["total_payment"] > 0
    # Allow small negative due to floating point precision
    assert result["total_interest"] >= -1e-6, f"Total interest negative: {result['total_interest']}"

    assert all(math.isfinite(v) for v in result.values()), f"Non-finite result: {result}"


@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    principal=st.integers(min_value=1, max_value=10_000_000_000),
    term_years=st.integers(min_value=1, max_value=50),
)
def test_loan_zero_rate(principal, term_years):
    """Zero interest rate yields principal / months monthly payment."""
    result = calculate_existing_loan(principal, 0.0, term_years)

    assert result is not None
    expected_monthly = principal / (term_years * 12)

    assert abs(result["monthly_payment"] - expected_monthly) < 1e-9
    assert result["total_payment"] == principal
    assert result["total_interest"] == 0


# ===== PT-05: Zero interest rate repayment relationship =====
@settings(derandomize=True, max_examples=100, deadline=None)
@given(
    principal=st.integers(min_value=1, max_value=10_000_000_000),
    term_years=st.integers(min_value=1, max_value=50),
)
def test_zero_rate_repayment_relationship(principal, term_years):
    """Zero rate: total_payment == principal, total_interest == 0."""
    result = calculate_existing_loan(principal, 0.0, term_years)

    assert result is not None
    assert result["total_payment"] == principal
    assert result["total_interest"] == 0
    assert result["monthly_payment"] == principal / (term_years * 12)


# ===== Invalid input handling =====
@pytest.mark.parametrize("principal,annual_rate,term_years", [
    (0, 5.0, 30),
    (-1000, 5.0, 30),
    (100000, -1.0, 30),
    (100000, 5.0, 0),
    (100000, 5.0, -5),
])
def test_invalid_inputs_return_none(principal, annual_rate, term_years):
    """Invalid inputs return None."""
    result = calculate_existing_loan(principal, annual_rate, term_years)
    assert result is None


# ===== Finite check =====
@settings(derandomize=True, max_examples=50, deadline=None)
@given(
    principal=st.integers(min_value=1, max_value=10_000_000_000),
    annual_rate=st.floats(min_value=1e-4, max_value=1000.0, allow_nan=False, allow_infinity=False),
    term_years=st.integers(min_value=1, max_value=100),
)
def test_all_outputs_finite(principal, annual_rate, term_years):
    """All outputs must be finite numbers."""
    result = calculate_existing_loan(principal, annual_rate, term_years)

    if result is not None:
        assert all(math.isfinite(v) for v in result.values())


# ===== TU: _get_field_tolerance tests =====
from modules.factory.parity import _get_field_tolerance, _validate_tolerance
from modules.factory.ground_truth import GroundTruthCase


class TestGetFieldTolerance:
    """Tests for _get_field_tolerance helper function."""

    def test_tu01_field_mapping_accuracy(self):
        """TU-01: Three output fields map to correct GroundTruthCase fields."""
        case = GroundTruthCase(
            tolerance=1.0,
            tolerance_interest=0.5,
            tolerance_total_payment=0.1,
        )

        assert _get_field_tolerance(case, "monthly_payment", 1e-9) == 1.0
        assert _get_field_tolerance(case, "total_interest", 1e-9) == 0.5
        assert _get_field_tolerance(case, "total_payment", 1e-9) == 0.1

    def test_tu02_zero_tolerance_preserved(self):
        """TU-02: Zero tolerance is preserved for exact match."""
        case = GroundTruthCase(
            tolerance=0.0,
            tolerance_interest=0.0,
            tolerance_total_payment=0.0,
        )

        assert _get_field_tolerance(case, "monthly_payment", 1e-9) == 0.0
        assert _get_field_tolerance(case, "total_interest", 1e-9) == 0.0
        assert _get_field_tolerance(case, "total_payment", 1e-9) == 0.0

    def test_tu03_negative_tolerance_raises(self):
        """TU-03: Negative tolerance raises ValueError."""
        case = GroundTruthCase(tolerance=-1.0)
        with pytest.raises(ValueError, match="Negative tolerance"):
            _get_field_tolerance(case, "monthly_payment", 1e-9)

        case = GroundTruthCase(tolerance=1.0, tolerance_interest=-0.5)
        with pytest.raises(ValueError, match="Negative tolerance"):
            _get_field_tolerance(case, "total_interest", 1e-9)

    def test_tu04_nan_inf_tolerance_raises(self):
        """TU-04: NaN and Infinity tolerance raises ValueError."""
        import math
        for bad_val in [float('nan'), float('inf'), float('-inf')]:
            case = GroundTruthCase(tolerance=bad_val)
            with pytest.raises(ValueError, match="Non-finite tolerance"):
                _get_field_tolerance(case, "monthly_payment", 1e-9)

            case = GroundTruthCase(tolerance=1.0, tolerance_interest=bad_val)
            with pytest.raises(ValueError, match="Non-finite tolerance"):
                _get_field_tolerance(case, "total_interest", 1e-9)

    def test_tu05_field_none_fallback_priority(self):
        """TU-05: Field-specific None falls back to base tolerance; explicit value takes priority."""
        # Field-specific is None -> fallback to base
        case = GroundTruthCase(tolerance=2.0, tolerance_interest=None, tolerance_total_payment=0.3)
        assert _get_field_tolerance(case, "total_interest", 1e-9) == 2.0  # fallback
        assert _get_field_tolerance(case, "total_payment", 1e-9) == 0.3   # explicit

        # Base tolerance has default 1e-9 in model, so it's never None
        case = GroundTruthCase(tolerance=1e-9, tolerance_interest=None)
        assert _get_field_tolerance(case, "monthly_payment", 1e-9) == 1e-9

    def test_tu06_invalid_base_tolerance_rejected(self):
        """TU-06: Invalid base tolerance is rejected."""
        for bad_val in [-1.0, float('nan'), float('inf')]:
            case = GroundTruthCase(tolerance=bad_val)
            with pytest.raises(ValueError):
                _get_field_tolerance(case, "unknown_field", 1e-9)

    def test_tu07_unknown_field_fallback_contract(self):
        """TU-07: Unknown field falls back to base tolerance with validation."""
        case = GroundTruthCase(tolerance=1.5)
        assert _get_field_tolerance(case, "some_unknown_field", 1e-9) == 1.5

        # Unknown field with invalid base -> raises
        case = GroundTruthCase(tolerance=-1.0)
        with pytest.raises(ValueError, match="Negative tolerance"):
            _get_field_tolerance(case, "some_unknown_field", 1e-9)


class TestValidateTolerance:
    """Tests for _validate_tolerance helper function."""

    def test_validate_tolerance_valid_values(self):
        """Valid tolerance values pass validation."""
        _validate_tolerance(0.0, "test")
        _validate_tolerance(1e-9, "test")
        _validate_tolerance(100.0, "test")

    def test_validate_tolerance_negative_raises(self):
        """Negative tolerance raises ValueError."""
        with pytest.raises(ValueError, match="Negative tolerance"):
            _validate_tolerance(-1.0, "test")

    def test_validate_tolerance_nan_raises(self):
        """NaN tolerance raises ValueError."""
        import math
        with pytest.raises(ValueError, match="Non-finite tolerance"):
            _validate_tolerance(float('nan'), "test")

    def test_validate_tolerance_inf_raises(self):
        """Infinity tolerance raises ValueError."""
        import math
        with pytest.raises(ValueError, match="Non-finite tolerance"):
            _validate_tolerance(float('inf'), "test")
        with pytest.raises(ValueError, match="Non-finite tolerance"):
            _validate_tolerance(float('-inf'), "test")

    def test_validate_tolerance_invalid_type_raises(self):
        """Non-numeric tolerance raises ValueError."""
        with pytest.raises(ValueError, match="Invalid tolerance type"):
            _validate_tolerance("invalid", "test")
        with pytest.raises(ValueError, match="Invalid tolerance type"):
            _validate_tolerance(None, "test")