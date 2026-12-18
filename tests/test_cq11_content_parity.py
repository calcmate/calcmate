"""CQ-11: content example vs engine result mismatch detection tests."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.review_center import content_quality_qa


def test_cq11_mismatch_detected():
    calc = {"slug": "bmi-calculator", "name": "BMI", "category": "health"}
    # content contains a number that does not appear in verified_examples
    res = content_quality_qa(calc, "<p>체중 99999 kg</p>")
    cq5 = [r for r in res if r["step"] == "CQ5"][0]
    assert cq5["passed"] is False
    assert "불일치" in cq5["detail"]


def test_cq11_consistent_passes():
    calc = {"slug": "bmi-calculator", "name": "BMI", "category": "health"}
    # content contains an expected result number (22.49 is in bmi verified_examples result)
    res = content_quality_qa(calc, "<p>BMI 22.49</p>")
    cq5 = [r for r in res if r["step"] == "CQ5"][0]
    assert cq5["passed"] is True


def test_cq11_correct_input_wrong_result_still_fails():
    calc = {"slug": "bmi-calculator", "name": "BMI", "category": "health"}
    # 170/65 are valid inputs but 99999 is a wrong result number -> mismatch caught
    res = content_quality_qa(calc, "<p>키 170cm, 몸무게 65kg, BMI 99999</p>")
    cq5 = [r for r in res if r["step"] == "CQ5"][0]
    assert cq5["passed"] is False
    assert "불일치" in cq5["detail"]


def test_cq11_no_numbers_skipped():
    calc = {"slug": "bmi-calculator", "name": "BMI", "category": "health"}
    res = content_quality_qa(calc, "<html></html>")
    cq5 = [r for r in res if r["step"] == "CQ5"][0]
    assert cq5["passed"] is True
    assert cq5["detail"].startswith("skipped")


def test_cq11_near_miss_fails():
    calc = {"slug": "bmi-calculator", "name": "BMI", "category": "health"}
    # 22.6 is within 10% of 22.49 but outside tolerance -> coincidental near-miss
    res = content_quality_qa(calc, "<p>BMI 22.6</p>")
    cq5 = [r for r in res if r["step"] == "CQ5"][0]
    assert cq5["passed"] is False
    assert "near-miss" in cq5["detail"] or "불일치" in cq5["detail"]


def test_cq11_manwon_unit_passes():
    calc = {"slug": "loan-repayment-calculator", "name": "대출", "category": "기타"}
    # 100만원 -> 1,000,000원, which matches the 0% example's monthly_payment
    res = content_quality_qa(calc, "<p>월 상환액 100만원</p>")
    cq5 = [r for r in res if r["step"] == "CQ5"][0]
    assert cq5["passed"] is True


def test_cq11_input_numbers_excluded():
    calc = {"slug": "bmi-calculator", "name": "BMI", "category": "health"}
    # 170 and 65 are inputs (not results); after exclusion no result numbers remain -> skipped
    res = content_quality_qa(calc, "<p>키 170cm, 몸무게 65kg</p>")
    cq5 = [r for r in res if r["step"] == "CQ5"][0]
    assert cq5["passed"] is True
    assert cq5["detail"].startswith("skipped")