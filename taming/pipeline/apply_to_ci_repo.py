#!/usr/bin/env python3
"""Copy the tam03 pipeline overlay into a Taming CI-repo checkout.

Usage: python apply_to_ci_repo.py <path-to-ci-repo>
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREES = [".github", "scripts"]


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: apply_to_ci_repo.py <ci-repo>", file=sys.stderr)
        return 2
    target = Path(sys.argv[1])
    if not (target / ".github" / "workflows").is_dir() or not (target / "scripts" / "taming").is_dir():
        print(f"not a Taming CI repo checkout (missing .github/workflows or scripts/taming): {target}", file=sys.stderr)
        return 2
    copied = 0
    for tree in TREES:
        src = HERE / tree
        for path in sorted(src.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(HERE)
            dst = target / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dst)
            copied += 1
            print(f"copied {rel.as_posix()}")
    print(f"Applied tam03 pipeline overlay ({copied} files) to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
