#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""2027 요율 격리 드라이런 harness (READ_ONLY).

env CALCMATE_RATE_AS_OF를 격리하여 2026/2027 생성 산출물을 임시 디렉터리에
생성하고 비교한다. 운영 _site/DB/Registry/GT/배포는 변경하지 않는다.

revision_detector 연동(READ_ONLY, 오프라인):
  변경 계산기(registry v3 legal_refs 기준)를 revision_detector.analyze_impact로
  법령 엔티티(law/article)·영향 계산기·영향도에 연결한다. 2027+ 요율 일정이 있는
  변경은 rate_changed로 분류한다. revision_detector의 자동 감지 소스(
  legal_master source_url + rate_schedule/announced sources)가 설정된 엔티티 수
  (detectable_entities)도 함께 보고한다.

Usage:
  python scripts/dryrun_2027_rate_isolation.py [--out DIR] [--asof-2026 DATE] [--asof-2027 DATE]
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ASOF_2026_DEFAULT = "2026-12-31"
ASOF_2027_DEFAULT = "2027-01-01"

# READ_ONLY 보호 대상: 이 경로들의 해시가 실행 전/후로 같아야 한다.
PROTECTED_PATHS = [
    ROOT / "data" / "workspace" / "_site",
    ROOT / "data" / "blog_auto.db",
    ROOT / "data" / "blog_auto.db-wal",
    ROOT / "data" / "blog_auto.db-shm",
    ROOT / "data" / "legal",
    ROOT / "data" / "workspace" / "DEPLOY_FREEZE",
    ROOT / "docs" / "legal_basis.master.yaml",
    ROOT / "docs" / "registry_auto.yaml",
    ROOT / "docs" / "legal_master",
    ROOT / "docs" / "registry",
    ROOT / "docs" / "contract_schema" / "instances",
]


def _sha256(text):
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _hash_path(path):
    """파일/디렉터리의 재귀 해시. 없으면 'MISSING'."""
    path = Path(path)
    if not path.exists():
        return "MISSING"
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    h = hashlib.sha256()
    for p in sorted(x for x in path.rglob("*") if x.is_file()):
        h.update(p.relative_to(path).as_posix().encode("utf-8"))
        h.update(p.read_bytes())
    return h.hexdigest()


def _snapshot_protected():
    return {str(p): _hash_path(p) for p in PROTECTED_PATHS}


def _set_asof(asof):
    os.environ["CALCMATE_RATE_AS_OF"] = asof
    from modules.registry_loader import invalidate
    invalidate()


def _load_calcs(cfg):
    from adapters.db.factory import get_calculator_storage_adapter
    from repositories.calculator_repository import CalculatorRepository
    from modules.registry_loader import load_registry_v3

    calc_db = get_calculator_storage_adapter(cfg)
    repo = CalculatorRepository(calc_db)
    try:
        calcs = calc_db.get_all_strict(CalculatorRepository.TABLE) if hasattr(calc_db, "get_all_strict") else repo.get_all()
    except Exception:
        calcs = repo.get_all()
    v3 = load_registry_v3()
    return [c for c in (calcs or []) if (v3.get(c.get("slug", "")) or {}).get("status") != "HOLD"]


def _generate_for_asof(asof, calcs, cfg, out_root):
    _set_asof(asof)
    from modules import app_generator as AG

    target_dir = out_root / asof
    target_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for c in calcs:
        slug = c.get("slug", "")
        try:
            files = AG.generate_calculator(c, cfg)
        except Exception as e:
            result[slug] = {"error": str(e)}
            continue
        slug_dir = target_dir / slug
        slug_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("index.html", "style.css", "script.js"):
            content = files.get(fname)
            if isinstance(content, str):
                (slug_dir / fname).write_text(content, encoding="utf-8")
        result[slug] = {
            "files": {k: v for k, v in files.items() if k in ("index.html", "style.css", "script.js")},
            "script_js_sha256": _sha256(files.get("script.js", "") or ""),
        }
    return result


def _compare_js(gen_2026, gen_2027):
    changed, unchanged = [], []
    for slug in sorted(set(gen_2026) | set(gen_2027)):
        a = gen_2026.get(slug, {}).get("script_js_sha256")
        b = gen_2027.get(slug, {}).get("script_js_sha256")
        if a is None or b is None or a != b:
            changed.append({"slug": slug, "reason": "missing_in_one_side" if (a is None or b is None) else "content_differs",
                            "sha256_2026": a, "sha256_2027": b})
        else:
            unchanged.append(slug)
    return changed, unchanged


def _gt_parity(gen_data, asof):
    """검증값은 기준일에 맞는 사례만 쓰이므로, 생성할 때와 같은 기준일로 비교한다."""
    _set_asof(asof)
    from modules.engine_parity import evaluate_engine_parity
    out = {}
    for slug, info in (gen_data or {}).items():
        if "error" in info:
            out[slug] = {"status": "ERROR", "detail": info["error"]}
            continue
        js = (info.get("files") or {}).get("script.js", "") or ""
        try:
            rep = evaluate_engine_parity(slug, js)
            out[slug] = {"status": rep.get("status"), "reason": rep.get("reason"), "detail": rep.get("detail")}
        except Exception as e:
            out[slug] = {"status": "EXCEPTION", "detail": str(e)}
    return out


def _site_diff(gen_2026, operational_site):
    diff = []
    for slug, info in (gen_2026 or {}).items():
        if "error" in info:
            continue
        gen_js = (info.get("files") or {}).get("script.js", "") or ""
        op_path = operational_site / slug / "script.js"
        if not op_path.is_file():
            diff.append({"slug": slug, "status": "OPERATIONAL_MISSING"})
            continue
        try:
            op_js = op_path.read_text(encoding="utf-8")
        except Exception as e:
            diff.append({"slug": slug, "status": "READ_ERROR", "error": str(e)})
            continue
        diff.append({"slug": slug, "status": "IDENTICAL" if _sha256(gen_js) == _sha256(op_js) else "DIFFERS"})
    return diff


def _impact_analysis(changed_list):
    from modules.registry_loader import find_impacted, load_registry, load_registry_v3
    _set_asof("2026-12-31")
    reg = load_registry()
    v3 = load_registry_v3()
    scheduled = []
    for slug, entry in (reg or {}).items():
        if not isinstance(entry, dict):
            continue
        for item in (entry.get("rate_schedule") or []):
            if not isinstance(item, dict):
                continue
            ef = item.get("effective_from")
            if ef and str(ef) >= "2027-01-01":
                scheduled.append({"slug": slug, "effective_from": ef,
                                 "overrides_keys": list((item.get("overrides") or {}).keys())})
    impacted = {}
    for slug in {c["slug"] for c in changed_list}:
        entry = (reg or {}).get(slug) or {}
        refs = entry.get("legal_refs") or (v3.get(slug) or {}).get("legal_refs") or []
        for ref in refs:
            impacted.setdefault(ref, set()).update(_safe_find(ref))
    impacted = {k: sorted(v) for k, v in impacted.items()}
    return {
        "changed_slugs": sorted({c["slug"] for c in changed_list}),
        "rate_schedule_effective_2027_plus": scheduled,
        "legal_refs_impacted": impacted,
    }


def _safe_find(ref):
    try:
        from modules.registry_loader import find_impacted
        return find_impacted(ref)
    except Exception:
        return []


def _revision_linkage(cfg, changed_list, impact):
    """변경 계산기를 revision_detector.analyze_impact로 법령 엔티티에 연결한다(READ_ONLY)."""
    out = {
        "available": False,
        "entities": [],
        "change_types": [],
        "severity": "NONE",
        "detectable_entities": 0,
        "errors": [],
    }
    try:
        from modules import revision_detector as RD
        from modules.registry_loader import load_legal_master, load_registry, load_registry_v3
    except Exception as e:
        out["errors"].append(f"import_failed: {str(e)[:200]}")
        return out
    try:
        v3 = load_registry_v3() or {}
        lm = load_legal_master() or {}
        reg = load_registry() or {}
        source_urls = {
            str(s.get("url") or "").strip()
            for s in (RD._collect_sources(cfg) or [])
            if s.get("url")
        }

        def _lm_source_url(entity):
            if not isinstance(entity, dict):
                return None
            return entity.get("source_url") or ((entity.get("verification") or {}).get("source_url"))

        def _slug_source_urls(slug):
            entry = reg.get(slug) or {}
            urls = set()
            for item in (entry.get("rate_schedule") or []):
                if not isinstance(item, dict):
                    continue
                for u in (item.get("sources") or []):
                    if u:
                        urls.add(str(u).strip())
            for ann in (entry.get("announced_not_applied") or []):
                if isinstance(ann, dict) and ann.get("source_url"):
                    urls.add(str(ann.get("source_url")).strip())
            return urls

        scheduled_slugs = {s.get("slug") for s in (impact.get("rate_schedule_effective_2027_plus") or [])}
        entities = {}
        all_types = set()
        for c in (changed_list or []):
            slug = c.get("slug")
            if not slug:
                continue
            refs = (v3.get(slug) or {}).get("legal_refs") or []
            # 2027+ 요율 일정이 있는 변경만 rate_changed로 분류한다. 나머지는 유형 미분류(NONE).
            change_types = ["rate_changed"] if slug in scheduled_slugs else []
            all_types.update(change_types)
            for ref in refs:
                ent = entities.get(ref)
                if ent is None:
                    analysis = RD.analyze_impact(ref, change_types)
                    lm_ent = lm.get(ref) or {}
                    ent = {
                        "entity": ref,
                        "law": lm_ent.get("law"),
                        "article": lm_ent.get("article"),
                        "change_type": analysis.get("change_type") or [],
                        "severity": analysis.get("severity"),
                        "affected": analysis.get("affected") or [],
                        "changed_slugs": [],
                        "detectable": False,
                    }
                    entities[ref] = ent
                else:
                    merged = sorted(set(ent["change_type"]) | set(change_types))
                    if merged != ent["change_type"]:
                        ent["change_type"] = merged
                        ent["severity"] = RD.impact_level(merged)
                if slug not in ent["changed_slugs"]:
                    ent["changed_slugs"].append(slug)
        ordered = []
        for ref in sorted(entities):
            ent = entities[ref]
            ent["changed_slugs"].sort()
            lm_url = _lm_source_url(lm.get(ref))
            ent["detectable"] = bool(
                (lm_url and str(lm_url).strip() in source_urls)
                or any(_slug_source_urls(slug) & source_urls for slug in ent["changed_slugs"])
            )
            ordered.append(ent)
        out.update({
            "available": True,
            "entities": ordered,
            "change_types": sorted(all_types),
            "severity": RD.impact_level(sorted(all_types)) if all_types else "NONE",
            "detectable_entities": sum(1 for e in ordered if e.get("detectable")),
        })
    except Exception as e:
        out["errors"].append(f"linkage_failed: {str(e)[:200]}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--asof-2026", default=ASOF_2026_DEFAULT)
    ap.add_argument("--asof-2027", default=ASOF_2027_DEFAULT)
    args = ap.parse_args()

    out_root = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="dryrun_2027_"))
    out_root.mkdir(parents=True, exist_ok=True)
    created_tmp = args.out is None

    original_asof = os.environ.get("CALCMATE_RATE_AS_OF")
    original_cwd = os.getcwd()
    try:
        os.chdir(str(ROOT))
        before_snapshot = _snapshot_protected()
        from modules.config_loader import load_config
        cfg = load_config()
        calcs = _load_calcs(cfg)
        operational_site = ROOT / "data" / "workspace" / "_site"

        print(f"[DRYRUN] out_root={out_root}")
        print(f"[DRYRUN] calcs={len(calcs)} (HOLD 제외)")
        print(f"[DRYRUN] asof_2026={args.asof_2026} asof_2027={args.asof_2027}")

        gen_2026 = _generate_for_asof(args.asof_2026, calcs, cfg, out_root)
        gen_2027 = _generate_for_asof(args.asof_2027, calcs, cfg, out_root)

        changed, unchanged = _compare_js(gen_2026, gen_2027)

        print("[DRYRUN] GT parity 2026...")
        parity_2026 = _gt_parity(gen_2026, args.asof_2026)
        print("[DRYRUN] GT parity 2027...")
        parity_2027 = _gt_parity(gen_2027, args.asof_2027)

        print("[DRYRUN] operational _site diff...")
        site_diff = _site_diff(gen_2026, operational_site)

        print("[DRYRUN] impact analysis...")
        impact = _impact_analysis(changed)

        print("[DRYRUN] revision_detector linkage...")
        revision = _revision_linkage(cfg, changed, impact)

        # READ_ONLY 검증: 보호 대상 해시 비교
        after_snapshot = _snapshot_protected()
        violations = [p for p in set(before_snapshot) | set(after_snapshot)
                      if before_snapshot.get(p) != after_snapshot.get(p)]
        if violations:
            print("[DRYRUN] READ_ONLY VIOLATION:")
            for p in violations:
                print(f"  - {p}: {before_snapshot.get(p)} -> {after_snapshot.get(p)}")
            sys.exit(1)
        print("[DRYRUN] READ_ONLY check: OK (protected paths unchanged)")

        report = {
            "asof_2026": args.asof_2026,
            "asof_2027": args.asof_2027,
            "out_root": str(out_root),
            "calc_count": len(calcs),
            "changed_2026_vs_2027": changed,
            "unchanged_count": len(unchanged),
            "unchanged_slugs": unchanged,
            "parity_2026": parity_2026,
            "parity_2027": parity_2027,
            "operational_site_diff": site_diff,
            "impact": impact,
            "revision": revision,
        }
        report_path = out_root / "dryrun_report.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[DRYRUN] report written: {report_path}")

        print("\n=== 요약 ===")
        print(f"변경된 계산기 (2026 vs 2027): {len(changed)}")
        for c in changed:
            print(f"  - {c['slug']}: {c['reason']}")
        print(f"변경 없음: {len(unchanged)}")
        print(f"운영 _site 대비 차이: {sum(1 for d in site_diff if d['status'] != 'IDENTICAL')} / {len(site_diff)}")
        m26 = sum(1 for v in parity_2026.values() if v.get("status") == "MATCH")
        m27 = sum(1 for v in parity_2027.values() if v.get("status") == "MATCH")
        print(f"GT parity 2026: {m26}/{len(parity_2026)} MATCH")
        print(f"GT parity 2027: {m27}/{len(parity_2027)} MATCH")
        print(f"rate_schedule 2027+ 항목: {len(impact['rate_schedule_effective_2027_plus'])}")
        for s in impact["rate_schedule_effective_2027_plus"]:
            print(f"  - {s['slug']}: {s['effective_from']} {s['overrides_keys']}")
        print(f"revision_detector: available={revision['available']} entities={len(revision['entities'])} "
              f"severity={revision['severity']} detectable={revision['detectable_entities']}")
        for e in revision["entities"]:
            print(f"  - {e['entity']}: {e['law']} {e['article']} [{e['severity']}] <- {e['changed_slugs']}")

        summary = {
            "read_only_ok": True,
            "changed": len(changed),
            "unchanged": len(unchanged),
            "parity_2026_match": m26,
            "parity_2026_total": len(parity_2026),
            "parity_2027_match": m27,
            "parity_2027_total": len(parity_2027),
            "site_diff": sum(1 for d in site_diff if d["status"] != "IDENTICAL"),
            "site_total": len(site_diff),
            "rate_schedule_2027_plus": len(impact["rate_schedule_effective_2027_plus"]),
            "revision_available": revision["available"],
            "revision_entity_count": len(revision["entities"]),
            "revision_severity": revision["severity"],
            "revision_detectable_entities": revision["detectable_entities"],
            "report": str(report_path),
        }
        print("DRYRUN_JSON " + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))

        if created_tmp:
            print(f"\n[DRYRUN] 임시 출력 디렉터리: {out_root} (자동 삭제되지 않음)")
    finally:
        if original_asof is None:
            os.environ.pop("CALCMATE_RATE_AS_OF", None)
        else:
            os.environ["CALCMATE_RATE_AS_OF"] = original_asof
        try:
            from modules.registry_loader import invalidate
            invalidate()
        except Exception:
            pass
        os.chdir(original_cwd)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
    sys.exit(0)
