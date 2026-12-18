"""Focused regression test: quality-gate summary must report PASS on v2.1.0 suite."""
import json
from pathlib import Path


def test_quality_gate_summary_reports_pass():
    import generate_quality_gate_summary as gqs

    ok = gqs.main()
    assert ok is True

    summary_path = Path("quality-gate-summary.json")
    assert summary_path.exists()
    data = json.loads(summary_path.read_text(encoding="utf-8"))
    assert data["status"] == "PASS"
    assert data["summary"]["failed"] == 0
    assert data["summary"]["errors"] == 0

    gt_gate = next(
        (gate for gate in data["gates"] if "Ground Truth" in gate["name"]), None
    )
    assert gt_gate is not None
    assert gt_gate["status"] == "PASS"