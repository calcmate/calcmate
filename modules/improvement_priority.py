# -*- coding: utf-8 -*-
"""modules/improvement_priority.py — CQ-17: 기존 계산기 개선 우선순위.

위험도·기대값 출처 유무·사용량·의존성·변경 빈도로 기존 계산기의 개선 순서를
계산하고, 계산기별 하위 Todo 초안을 만든다. 읽기 전용 계산만 하며 Registry,
승인 버전, Ground Truth, 배포 상태를 변경하지 않는다.

정렬 규칙(로드맵 6절의 우선순위를 그대로 적용):
1. 위험도 (금전·법률 영향: HIGH > MEDIUM > LOW)
2. 기대값 출처 없음 (Ground Truth도 Contract test_cases도 없는 계산기)
3. 사용량 (측정값이 있으면 높은 쪽 먼저, 없으면 0으로 동률 처리)
4. 의존성 (참조 법령 수 + 다른 계산기의 related_slugs에서 참조된 수)
5. 변경 빈도 (제공된 git 커밋 수, 높은 쪽 먼저)
6. slug 오름차순 (동률 시 결정적 순서)
"""
from __future__ import annotations

import json
import subprocess
from collections import Counter
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
CONTRACT_INSTANCES_DIR = _BASE / "docs" / "contract_schema" / "instances"
GROUND_TRUTH_DIR = _BASE / "ground_truth"
SITE_DIR = _BASE / "data" / "workspace" / "_site"

RISK_LEVEL_SCORE = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}

# 금전·법률 영향이 큰 분류
HIGH_RISK_CATEGORIES = frozenset({
    "금융/대출", "세금", "노무/급여", "노동/고용법", "고용/보험",
    "세금/정부혜택", "노무/급여/보험",
})
# 금전·법률 영향이 중간인 분류
MEDIUM_RISK_CATEGORIES = frozenset({"부동산/임대", "병역/공무"})

PRIORITY_BAND_LABELS = {
    "high_risk": "① 공개 중·금전·법률 영향 큼",
    "missing_expected_source": "② 기대값 출처 없음",
    "other": "④ 기타",
}


def assess_risk(slug: str, entry: dict) -> dict:
    """분류(category)와 법령 참조로 위험도를 판정한다."""
    entry = entry or {}
    category = str(entry.get("category") or "").strip()
    legal_refs = entry.get("legal_refs") or []
    if category in HIGH_RISK_CATEGORIES:
        level = "HIGH"
    elif category in MEDIUM_RISK_CATEGORIES:
        level = "MEDIUM"
    elif category:
        level = "LOW"
    else:
        level = "MEDIUM"  # 분류 미상은 보수적으로 MEDIUM
    reasons = [f"category={category or 'unknown'}"]
    if legal_refs:
        reasons.append(f"legal_refs={len(legal_refs)}")
    if entry.get("needs_human_legal") is True:
        reasons.append("needs_human_legal=true")
    return {
        "level": level,
        "score": RISK_LEVEL_SCORE[level],
        "category": category,
        "reasons": reasons,
    }


def load_contract_instances(directory=None) -> dict:
    """docs/contract_schema/instances/*.yaml → slug별 Contract 테스트 케이스 수."""
    out = {}
    root = Path(directory) if directory is not None else CONTRACT_INSTANCES_DIR
    if not root.exists():
        return out
    try:
        import yaml
    except ImportError:  # pragma: no cover - PyYAML은 프로젝트 의존성
        return out
    for f in sorted(root.glob("*.yaml")):
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - 깨진 Contract는 '없음'으로 두고 계속한다
            continue
        if not isinstance(data, dict):
            continue
        slug = str(data.get("slug") or f.stem)
        cases = data.get("test_cases")
        out[slug] = {
            "file": f.name,
            "test_cases_count": len(cases) if isinstance(cases, list) else 0,
            "test_cases_status": data.get("test_cases_status"),
            "formula_status": data.get("formula_status"),
        }
    return out


def load_ground_truth_suites(directory=None) -> dict:
    """ground_truth/{slug}/*.json → slug별 최신 스위트 요약."""
    out = {}
    root = Path(directory) if directory is not None else GROUND_TRUTH_DIR
    if not root.exists():
        return out
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        files = sorted(d.glob("*.json"))
        if not files:
            continue
        latest = files[-1]
        case_count = 0
        status = None
        try:
            data = json.loads(latest.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - 깨진 GT 파일은 요약 불가로 둔다
            data = None
        if isinstance(data, dict):
            cases = data.get("cases") or data.get("test_cases") or []
            case_count = len(cases) if isinstance(cases, list) else 0
            status = data.get("status")
        elif isinstance(data, list):
            case_count = len(data)
        out[d.name] = {
            "files": [f.name for f in files],
            "latest": latest.name,
            "case_count": case_count,
            "status": status,
        }
    return out


def expected_source_evidence(slug: str, contract_instances: dict, gt_suites: dict) -> dict:
    """기대값 출처(Contract test_cases / Ground Truth) 유무와 근거를 정리한다."""
    contract = contract_instances.get(slug) or {}
    gt = gt_suites.get(slug) or {}
    contract_cases = int(contract.get("test_cases_count") or 0)
    gt_cases = int(gt.get("case_count") or 0)
    has_contract = contract_cases > 0
    has_gt = bool(gt)
    missing = not (has_contract or has_gt)
    if has_contract and has_gt:
        label = "ground_truth+contract"
    elif has_gt:
        label = "ground_truth"
    elif has_contract:
        label = "contract"
    else:
        label = "none"
    return {
        "label": label,
        "missing": missing,
        "ground_truth": {
            "present": has_gt,
            "latest": gt.get("latest"),
            "case_count": gt_cases,
            "status": gt.get("status"),
            "files": gt.get("files") or [],
        },
        "contract": {
            "present": bool(contract),
            "test_cases_count": contract_cases,
            "test_cases_status": contract.get("test_cases_status"),
            "formula_status": contract.get("formula_status"),
        },
    }


def dependency_counts(registry: dict) -> dict:
    """법령 참조 수 + 다른 계산기의 related_slugs에서 참조된 수."""
    inbound = Counter()
    for slug, entry in (registry or {}).items():
        for rel in (entry or {}).get("related_slugs") or []:
            if rel and rel != slug:
                inbound[rel] += 1
    out = {}
    for slug, entry in (registry or {}).items():
        refs = (entry or {}).get("legal_refs") or []
        legal_count = len(refs) if isinstance(refs, list) else 0
        related_in = inbound.get(slug, 0)
        out[slug] = {
            "legal_refs": legal_count,
            "related_inbound": related_in,
            "score": legal_count + related_in,
        }
    return out


def parse_git_log_changes(output: str, slugs) -> dict:
    """git log --name-only --format=%h 출력에서 slug별 변경 커밋 수를 센다.

    `data/workspace/` 아래 생성물은 제외한다(사이트 재빌드 소음 방지).
    경로에 slug가 포함된 경우만 그 계산기의 변경으로 본다.
    """
    slugs = list(slugs)
    commits = {s: set() for s in slugs}
    current = None
    for line in (output or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if len(line) == 7 and all(c in "0123456789abcdef" for c in line):
            current = line
            continue
        if line.startswith("data/workspace/"):
            continue
        for slug in slugs:
            if (f"/{slug}/" in line or line.startswith(f"{slug}/")
                    or f"/{slug}." in line or line.endswith(f"/{slug}.yaml")
                    or line.endswith(f"/{slug}.json")):
                commits[slug].add(current)
    return {s: len(commits[s]) for s in slugs}


def git_change_frequency(slugs, since: str = "2026-06-18", root=None) -> dict:
    """최근 창(since 이후)의 slug별 변경 커밋 수(git). 실패 시 빈 dict."""
    cmd = [
        "git", "-c", "core.quotepath=false", "log",
        f"--since={since}", "--name-only", "--format=%h",
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=str(root or _BASE), capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
    except OSError:
        return {}
    if proc.returncode != 0:
        return {}
    return parse_git_log_changes(proc.stdout, slugs)


def _merge_entry(v2_entry, v3_entry) -> dict:
    merged = dict(v2_entry or {})
    for key, value in (v3_entry or {}).items():
        if value is not None:
            merged[key] = value
    return merged


def _first_action(evidence: dict) -> str:
    if evidence["missing"]:
        return ("독립 기대값 출처 확보: 공식 원문/공표 기준에서 Contract 테스트 케이스 "
                "또는 Ground Truth를 작성하고 실제 계산 JS 출력과 비교")
    if evidence["ground_truth"]["present"]:
        return "기존 Ground Truth와 실제 계산 JS 출력을 재대조하고 CQ-07/CQ-15 회귀 경로에 연결"
    return "Contract test_cases와 실제 계산 JS 출력을 대조하고 불일치·검증 기록 갱신"


def build_sub_todo(item: dict) -> dict:
    """우선순위 항목 → 계산기별 하위 Todo 초안."""
    slug = item["slug"]
    name = item.get("name") or slug
    evidence = item["expected_source"]
    return {
        "id": f"CQ-17-{item['rank']:02d}",
        "slug": slug,
        "title": f"{name} ({slug}) 개선",
        "priority_rank": item["rank"],
        "risk_level": item["risk"]["level"],
        "first_action": _first_action(evidence),
        "scope": [
            "현재 계산 로직·공식·입력 검증 범위 확인",
            "기대값 출처(Contract/GT) 또는 신규 독립 기대값과 실제 JS 출력 대조",
            "불일치가 있으면 원인 기록 후 수정안 작성(운영 반영은 별도 승인)",
        ],
        "completion_criteria": (
            "계산기별 비교 결과(입력/기대/JS 출력/판정)를 남기고, "
            "수정한 경우 회귀 테스트가 통과한다"
        ),
        "verification": "계산기별 비교 테스트",
        "approval_required": True,
        "evidence_gap": evidence["label"],
    }


def collect_priority_list(registry=None, registry_v3=None, *,
                          contract_dir=None, ground_truth_dir=None,
                          site_dir=None, usage=None,
                          change_frequency=None, change_window=None) -> dict:
    """기존 계산기 개선 우선순위 목록과 하위 Todo 초안을 반환한다."""
    if registry is None or registry_v3 is None:
        from modules import registry_loader
        if registry is None:
            registry = registry_loader.load_registry()
        if registry_v3 is None:
            registry_v3 = registry_loader.load_registry_v3()
    registry = registry or {}
    registry_v3 = registry_v3 or {}

    contracts = load_contract_instances(contract_dir)
    gt_suites = load_ground_truth_suites(ground_truth_dir)
    usage_map = usage or {}
    cf_map = change_frequency or {}
    site_root = Path(site_dir) if site_dir is not None else SITE_DIR

    slugs = sorted(set(registry) | set(registry_v3))
    # 의존성은 v3 + v2의 related_slugs/legal_refs를 합쳐 계산한다.
    merged_all = {
        slug: _merge_entry(registry.get(slug), registry_v3.get(slug))
        for slug in slugs
    }
    deps = dependency_counts(merged_all)

    items = []
    for slug in slugs:
        entry = merged_all[slug]
        risk = assess_risk(slug, entry)
        evidence = expected_source_evidence(slug, contracts, gt_suites)
        dep = deps.get(slug) or {"legal_refs": 0, "related_inbound": 0, "score": 0}
        usage_measured = slug in usage_map
        usage_count = int(usage_map.get(slug, 0) or 0)
        cf_measured = slug in cf_map
        cf_count = int(cf_map.get(slug, 0) or 0)
        status = registry_v3.get(slug, {}).get("status") or entry.get("status") or "LEGACY"
        site_path = site_root / slug / "index.html"
        public_site = site_path.exists()

        if risk["level"] == "HIGH":
            band = "high_risk"
        elif evidence["missing"]:
            band = "missing_expected_source"
        else:
            band = "other"

        item = {
            "slug": slug,
            "name": entry.get("name") or slug,
            "category": entry.get("category") or "",
            "status": status,
            "public_site": public_site,
            "priority_band": band,
            "risk": risk,
            "expected_source": evidence,
            "usage": {"count": usage_count, "measured": usage_measured},
            "dependencies": dep,
            "change_frequency": {"commits": cf_count, "measured": cf_measured},
        }
        items.append(item)

    items.sort(key=lambda it: (
        -it["risk"]["score"],
        -int(it["expected_source"]["missing"]),
        -it["usage"]["count"],
        -it["dependencies"]["score"],
        -it["change_frequency"]["commits"],
        it["slug"],
    ))

    for idx, item in enumerate(items, start=1):
        item["rank"] = idx
        item["priority_label"] = PRIORITY_BAND_LABELS[item["priority_band"]]
        item["sub_todo"] = build_sub_todo(item)

    return {
        "items": items,
        "total": len(items),
        "usage_measured": bool(usage_map),
        "change_window": change_window,
        "rules": {
            "sort_order": [
                "risk(HIGH>MEDIUM>LOW)", "expected_source_missing",
                "usage", "dependency", "change_frequency", "slug",
            ],
            "notes": [
                "사용량 데이터 소스가 없으면 count=0, measured=false로 두고 순위에 쓰지 않는다.",
                "변경 빈도는 slug가 포함된 경로의 git 커밋 수이며 data/workspace/ 생성물은 제외한다.",
                "이 목록은 개선 순서 제안이며 Registry·승인 버전·배포를 바꾸지 않는다.",
            ],
        },
    }


def _source_summary(evidence: dict) -> str:
    parts = []
    gt = evidence["ground_truth"]
    if gt["present"]:
        status = f", {gt['status']}" if gt.get("status") else ""
        parts.append(f"GT {gt['latest']} ({gt['case_count']}건{status})")
    contract = evidence["contract"]
    if contract["present"]:
        parts.append(
            f"Contract test_cases {contract['test_cases_count']}건"
            f" (status={contract.get('test_cases_status')})"
        )
    return " + ".join(parts) if parts else "없음 (독립 기대값 출처 없음)"


def render_priority_report(result: dict, *, title: str, note: str = "") -> str:
    """collect_priority_list() 결과를 Markdown 보고서로 렌더링한다."""
    lines = [f"# {title}", ""]
    if note:
        lines += [note, ""]
    lines += [
        "## 정렬 규칙",
        "",
        "1. 위험도: 금전·법률 영향 (HIGH > MEDIUM > LOW)",
        "2. 기대값 출처 없음 (Ground Truth도 Contract test_cases도 없음)",
        "3. 사용량 (측정값이 있을 때만)",
        "4. 의존성 (참조 법령 수 + related_slugs 역참조 수)",
        "5. 변경 빈도 (기준 기간의 git 커밋 수, `data/workspace/` 생성물 제외)",
        "6. slug 오름차순",
        "",
    ]
    window = result.get("change_window")
    if window:
        lines.append(f"- 변경 빈도 기준 기간: {window}")
    if not result.get("usage_measured"):
        lines.append("- 사용량: 데이터 소스 없음 — 전 계산기 미측정(0)으로 두고 순위에 쓰지 않음")
    lines += [
        "- 이 목록은 개선 순서 제안이며 Registry·승인 버전·배포를 변경하지 않는다.",
        "",
        "## 우선순위 목록",
        "",
        "| 순위 | slug | 이름 | 위험도 | 기대값 출처 | 사용량 | 의존성(법령+참조) | 변경 빈도 | 공개 사이트 | 우선순위 묶음 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for it in result["items"]:
        usage = f"{it['usage']['count']}" if it["usage"]["measured"] else "미측정"
        cf = f"{it['change_frequency']['commits']}" if it["change_frequency"]["measured"] else "미측정"
        dep = it["dependencies"]
        lines.append(
            f"| {it['rank']} | `{it['slug']}` | {it['name']} | {it['risk']['level']} | "
            f"{_source_summary(it['expected_source'])} | {usage} | "
            f"{dep['score']} ({dep['legal_refs']}+{dep['related_inbound']}) | {cf} | "
            f"{'예' if it['public_site'] else '아니오'} | {it['priority_label']} |"
        )
    lines += ["", "## 계산기별 하위 Todo (초안)", ""]
    for it in result["items"]:
        st = it["sub_todo"]
        lines += [
            f"### {st['id']} — {st['title']}",
            f"- **우선순위:** {it['rank']}위 ({it['priority_label']}) · 위험도 {it['risk']['level']}",
            f"- **현재 비교 근거:** {_source_summary(it['expected_source'])}",
            f"- **첫 작업:** {st['first_action']}",
            f"- **범위:** {'; '.join(st['scope'])}",
            f"- **완료 기준:** {st['completion_criteria']}",
            f"- **검증 방법:** {st['verification']}",
            "- **승인 필요:** 예 (구현·Registry/운영 반영은 별도 승인)",
            "",
        ]
    return "\n".join(lines).rstrip() + "\n"
