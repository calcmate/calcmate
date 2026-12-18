# -*- coding: utf-8 -*-
"""tests/test_cq17_priority.py — CQ-17 기존 계산기 개선 우선순위 테스트."""
import copy

import modules.improvement_priority as ip


def _entry(name, category, legal_refs=None, related=None, status=None):
    e = {
        "name": name,
        "category": category,
        "legal_refs": legal_refs or [],
        "related_slugs": related or [],
    }
    if status:
        e["status"] = status
    return e


def test_assess_risk_levels():
    high = ip.assess_risk("tax-calc", {"category": "세금", "legal_refs": ["tax_1"]})
    assert high["level"] == "HIGH" and high["score"] == 3
    assert "legal_refs=1" in high["reasons"]

    med = ip.assess_risk("realty", {"category": "부동산/임대"})
    assert med["level"] == "MEDIUM"

    low = ip.assess_risk("bmi", {"category": "건강/피트니스"})
    assert low["level"] == "LOW"

    unknown = ip.assess_risk("x", {})
    assert unknown["level"] == "MEDIUM"  # 분류 미상은 보수적으로 MEDIUM


def test_expected_source_evidence_detection(tmp_path):
    contract_dir = tmp_path / "instances"
    contract_dir.mkdir()
    (contract_dir / "with-cases.yaml").write_text(
        "slug: with-cases\ntest_cases:\n- input: {a: 1}\n  expected: {b: 2}\n"
        "test_cases_status: operator_confirmed\nformula_status: operator_confirmed\n",
        encoding="utf-8",
    )
    (contract_dir / "no-cases.yaml").write_text(
        "slug: no-cases\ntest_cases: []\ntest_cases_status: not_generated\n",
        encoding="utf-8",
    )
    gt_dir = tmp_path / "gt"
    (gt_dir / "with-gt").mkdir(parents=True)
    (gt_dir / "with-gt" / "v2.json").write_text(
        '{"status": "DRAFT", "cases": [{"id": 1}, {"id": 2}, {"id": 3}]}',
        encoding="utf-8",
    )

    contracts = ip.load_contract_instances(contract_dir)
    gts = ip.load_ground_truth_suites(gt_dir)

    a = ip.expected_source_evidence("with-cases", contracts, gts)
    assert a["label"] == "contract" and a["missing"] is False
    assert a["contract"]["test_cases_count"] == 1

    b = ip.expected_source_evidence("no-cases", contracts, gts)
    assert b["missing"] is True and b["contract"]["test_cases_count"] == 0

    c = ip.expected_source_evidence("with-gt", contracts, gts)
    assert c["label"] == "ground_truth" and c["missing"] is False
    assert c["ground_truth"]["case_count"] == 3 and c["ground_truth"]["latest"] == "v2.json"

    d = ip.expected_source_evidence("nothing", contracts, gts)
    assert d["label"] == "none" and d["missing"] is True


def test_dependency_counts():
    registry = {
        "a": _entry("A", "세금", legal_refs=["l1", "l2"]),
        "b": _entry("B", "세금", related=["a"]),
        "c": _entry("C", "세금", related=["a", "b"]),
    }
    deps = ip.dependency_counts(registry)
    assert deps["a"] == {"legal_refs": 2, "related_inbound": 2, "score": 4}
    assert deps["b"] == {"legal_refs": 0, "related_inbound": 1, "score": 1}
    assert deps["c"]["score"] == 0


def test_priority_ordering_and_usage_tie_break(tmp_path):
    contract_dir = tmp_path / "instances"
    contract_dir.mkdir()
    (contract_dir / "has-source.yaml").write_text(
        "slug: has-source\ntest_cases:\n- input: {a: 1}\n  expected: {b: 2}\n",
        encoding="utf-8",
    )
    registry = {
        "high-missing": _entry("High Missing", "세금"),
        "high-source": _entry("High Source", "세금"),
        "medium-missing": _entry("Medium Missing", "부동산/임대"),
        "low-source": _entry("Low Source", "건강/피트니스"),
        "tie-a": _entry("Tie A", "건강/피트니스"),
        "tie-b": _entry("Tie B", "건강/피트니스"),
    }
    registry_v3 = {
        "has-source": _entry("Has Source", "세금", status="READY"),
    }
    # has-source은 contract 테스트가 있으므로 기대값 출처 있음
    registry["has-source"] = _entry("Has Source", "세금", status="READY")

    result = ip.collect_priority_list(
        registry=registry,
        registry_v3={**registry_v3},
        contract_dir=contract_dir,
        ground_truth_dir=tmp_path / "gt",
        site_dir=tmp_path / "site",
        usage={"tie-b": 100, "tie-a": 1},
    )
    order = [it["slug"] for it in result["items"]]
    assert order.index("high-missing") < order.index("high-source")
    assert order.index("high-source") < order.index("medium-missing")
    assert order.index("medium-missing") < order.index("low-source")
    assert order.index("tie-b") < order.index("tie-a")  # 사용량 높은 쪽이 먼저
    assert [it["rank"] for it in result["items"]] == list(range(1, len(order) + 1))
    assert result["usage_measured"] is True
    assert result["items"][0]["slug"] == "high-missing"


def test_usage_unmeasured_is_zero_and_not_used(tmp_path):
    registry = {
        "x": _entry("X", "세금"),
        "y": _entry("Y", "세금"),
    }
    result = ip.collect_priority_list(
        registry=registry, registry_v3={},
        contract_dir=tmp_path / "none", ground_truth_dir=tmp_path / "nogt",
        site_dir=tmp_path / "site",
    )
    assert result["usage_measured"] is False
    assert all(it["usage"]["measured"] is False for it in result["items"])
    assert all(it["usage"]["count"] == 0 for it in result["items"])


def test_change_frequency_parse_ignores_generated_workspace():
    out = "\n".join([
        "aaaaaaa",
        "data/workspace/_site/foo/index.html",
        "ground_truth/foo/v1.json",
        "bbbbbbb",
        "docs/contract_schema/instances/bar.yaml",
        "data/workspace/_site/foo/index.html",
        "ccccccc",
        "data/workspace/_site/foo/index.html",
        "README.md",
    ])
    counts = ip.parse_git_log_changes(out, ["foo", "bar", "missing"])
    assert counts == {"foo": 1, "bar": 1, "missing": 0}


def test_sub_todos_and_real_repo_priority_list():
    from modules import registry_loader
    v2 = copy.deepcopy(registry_loader.load_registry(force=True))
    v3 = copy.deepcopy(registry_loader.load_registry_v3(force=True))
    result = ip.collect_priority_list(registry=v2, registry_v3=v3)

    slugs = [it["slug"] for it in result["items"]]
    assert len(slugs) == 15
    assert len(set(slugs)) == 15
    assert [it["rank"] for it in result["items"]] == list(range(1, 16))
    sub_ids = [it["sub_todo"]["id"] for it in result["items"]]
    assert len(set(sub_ids)) == 15
    assert all(it["sub_todo"]["approval_required"] is True for it in result["items"])
    assert all(it["sub_todo"]["first_action"] for it in result["items"])

    # 계산은 읽기 전용이어야 한다.
    assert v2 == registry_loader.load_registry(force=True)
    assert v3 == registry_loader.load_registry_v3(force=True)


def test_render_priority_report_contains_table_and_sub_todos(tmp_path):
    registry = {"only": _entry("Only", "세금", legal_refs=["l1"])}
    result = ip.collect_priority_list(
        registry=registry, registry_v3={},
        contract_dir=tmp_path / "none", ground_truth_dir=tmp_path / "nogt",
        site_dir=tmp_path / "site",
    )
    md = ip.render_priority_report(result, title="CQ-17 test", note="note")
    assert "| 1 | `only` | Only | HIGH |" in md
    assert "### CQ-17-01 — Only (only) 개선" in md
    assert "미측정" in md
