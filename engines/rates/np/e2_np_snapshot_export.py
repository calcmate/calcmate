"""Write a 국민연금 premium snapshot to a file.

Usage::

    python -m engines.rates.np.e2_np_snapshot_export YYYY-MM OUTPUT_PATH

The output path must be given explicitly; there is no default location and
nothing is written into another repository unless the caller names it. The
file is written only if the snapshot builds and verifies; an existing file is
replaced atomically. Exit code 0 on success, 2 on bad arguments, 1 when the
billing month has no recorded rate or income-limit notice.
"""

import os
import re
import sys
import tempfile
from typing import List, Optional

from .e2_np_rate_lookup import RateLookupError
from .e2_np_snapshot import build_np_snapshot, snapshot_json, verify_snapshot

_MONTH = re.compile(r"(\d{4})-(\d{2})")


def write_np_snapshot(year: int, month: int, output_path: str) -> str:
    """Build, verify and write the snapshot; return the snapshot_sha256."""
    snapshot = build_np_snapshot(year, month)
    if not verify_snapshot(snapshot):
        raise RuntimeError("snapshot failed self-verification")
    text = snapshot_json(snapshot)
    directory = os.path.dirname(os.path.abspath(output_path))
    fd, tmp = tempfile.mkstemp(prefix=".np_snapshot_", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, output_path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return snapshot["snapshot_sha256"]


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or not _MONTH.fullmatch(args[0]):
        print("usage: python -m engines.rates.np.e2_np_snapshot_export YYYY-MM OUTPUT_PATH", file=sys.stderr)
        return 2
    year, month = int(args[0][:4]), int(args[0][5:])
    try:
        digest = write_np_snapshot(year, month, args[1])
    except (RateLookupError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
