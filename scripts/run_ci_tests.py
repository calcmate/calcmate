# -*- coding: utf-8 -*-
"""scripts/run_ci_tests.py — AP-6.6: tests/ci_scope.yaml에 정한 범위의 테스트를 돌린다.

    python scripts/run_ci_tests.py required          PR 필수 테스트
    python scripts/run_ci_tests.py full              외부 설정이 필요한 것을 뺀 전부(매주)
    python scripts/run_ci_tests.py full --part 1/4   전체를 4묶음으로 나눈 것 중 첫째
    python scripts/run_ci_tests.py required --list   돌릴 파일만 보여 줌
뒤에 붙인 다른 인자는 pytest에 그대로 넘긴다.
"""
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "tests" / "ci_scope.yaml"


def load_scope(path=SCOPE):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"required", "needs_external"}:
        raise ValueError("ci_scope.yaml에는 required와 needs_external만 있어야 합니다")
    if not data["required"]:
        raise ValueError("required가 비어 있습니다")
    return data


def test_files(root=ROOT):
    return sorted(p.name for p in (Path(root) / "tests").glob("test_*.py"))


def select(kind, scope, files):
    if kind == "full":
        return list(files)
    chosen = [f for f in files if any(fnmatchcase(f, pat) for pat in scope["required"])]
    if not chosen:
        raise ValueError("required에 맞는 테스트가 없습니다")
    return chosen


def part_of(chosen, part):
    """'k/n' 묶음. 모든 묶음을 합치면 전체와 같다."""
    k, n = (int(x) for x in part.split("/"))
    if not 1 <= k <= n:
        raise ValueError(f"묶음 번호가 잘못되었습니다: {part}")
    return chosen[k - 1::n]


def command(scope, chosen, extra=()):
    skip = [e["test"] for e in scope["needs_external"] if e["test"].split("::")[0].split("/")[-1] in chosen]
    return [sys.executable, "-m", "pytest", "-q", "--tb=short", "-rs", "-p", "no:cacheprovider",
            # 한 파일을 읽지 못해도 나머지를 끝까지 돌린다. 읽기 오류는 그대로 실패로 남는다.
            "--continue-on-collection-errors",
            *(a for t in skip for a in ("--deselect", t)), *extra, *(f"tests/{f}" for f in chosen)]


def main(argv):
    if not argv or argv[0] not in ("required", "full"):
        print(__doc__)
        return 2
    scope, files = load_scope(), test_files()
    chosen, extra = select(argv[0], scope, files), argv[1:]
    if "--part" in extra:
        i = extra.index("--part")
        chosen = part_of(chosen, extra[i + 1])
        del extra[i:i + 2]
    print(f"[ci] {argv[0]}: 테스트 파일 {len(chosen)}개 / 전체 {len(files)}개, "
          f"외부 설정 필요로 제외 {len(scope['needs_external'])}건", flush=True)
    if "--list" in extra:
        print("\n".join(chosen))
        return 0
    return subprocess.run(command(scope, chosen, extra), cwd=ROOT).returncode


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
