#!/usr/bin/env python3
"""Agent-35 (helper p49): materialize the pinned, read-only dependency set.

Task p49 (helper slice agent-35) runs the *original* shipping exe under D3D11
WARP from a seeded post-round autosave and densely probes the search branch
around the p02 golden screen ``162_search_bar_choose5``.  The capture
transport (p02 interactive agent), the golden reference PNGs (p02), and the
verified driver helpers (agent-51, helper p49) live on their own branches and
are NOT copied into this branch.  This script extracts the exact pinned
commits into a work directory outside git so the run is reproducible and the
delivery branch stays additive and text-only.

Pinned inputs:
  * p02 harness + 32 golden reference PNGs  -> branch agent-6/p02  @ cd65c4ac...
  * agent-51 driver helpers                 -> branch agent-51/help-p49 @ 4760ccd8...

Usage::

    python tools/rev/capture/p49_agent35_prepare.py --dest C:\\dgps4-a35\\work\\p49a35\\deps
    python tools/rev/capture/p49_agent35_prepare.py --dest ... --check

Nothing is fabricated: every file is read from git at the pinned commit and
its sha256 is recorded in ``deps_manifest.json``; ``--check`` re-verifies it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

PINNED = {
    "p02": {
        "branch": "agent-6/p02",
        "commit": "cd65c4ac595ba5c4a741fbc042bd1a9d554f4f44",
        "files": [
            "tools/rev/capture/dg_capture_interactive.py",
            "tools/rev/capture/dg_capture_agent.py",
            "tools/rev/capture/dg_capture_ctl.py",
            "tools/rev/capture/run_in_session.ps1",
            "tools/rev/capture/validate_capture.py",
            "analysis/rev/captures/golden_manifest.json",
            "schemas/rev/capture_trace.schema.json",
        ],
        "globs": ["analysis/rev/captures/shots/*.png"],
    },
    "a51": {
        "branch": "agent-51/help-p49",
        "commit": "4760ccd8f916792d9587bbb17d49947bf05c1fa6",
        "files": [
            "tools/rev/capture/p49_agent51_replay.py",
            "tools/rev/capture/p49_agent51_continue.py",
            "tools/rev/capture/p49_agent51_publish.py",
            "tools/rev/capture/p49_agent51_verify.py",
        ],
        "globs": [],
    },
}

EXPECTED_REF_PNGS = 32


def sha256_bytes(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def git_capture(repo: Path, args: list[str]) -> bytes:
    proc = subprocess.run(["git", "-C", str(repo)] + args, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout


def resolve_files(repo: Path, spec: dict) -> list[str]:
    files = list(spec["files"])
    for pattern in spec.get("globs", []):
        directory, _, suffix = pattern.partition("*")
        directory = directory.rstrip("/")
        out = git_capture(repo, ["ls-tree", "-r", "--name-only", spec["commit"], "--", directory]).decode("utf-8")
        files.extend(sorted(line for line in out.splitlines() if line.strip().endswith(suffix)))
    # de-duplicate, keep order
    seen, result = set(), []
    for f in files:
        if f not in seen:
            seen.add(f)
            result.append(f)
    return result


def materialize(repo: Path, dest: Path) -> dict:
    manifest = {
        "schema": "dgps4.agent35.p49_deps/1",
        "task": "p49",
        "helper": "agent-35",
        "sets": {},
        "files": {},
    }
    for key, spec in PINNED.items():
        files = resolve_files(repo, spec)
        manifest["sets"][key] = {
            "branch": spec["branch"],
            "commit": spec["commit"],
            "source": "git show <commit>:<path>",
            "file_count": len(files),
        }
        for rel in files:
            blob = git_capture(repo, ["show", f"{spec['commit']}:{rel}"])
            out = dest / key / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(blob)
            manifest["files"][f"{key}/{rel}"] = {"sha256": sha256_bytes(blob), "bytes": len(blob)}
    ref_pngs = [f for f in manifest["files"] if f.startswith("p02/analysis/rev/captures/shots/") and f.endswith(".png")]
    if len(ref_pngs) != EXPECTED_REF_PNGS:
        raise RuntimeError(f"expected {EXPECTED_REF_PNGS} p02 golden reference PNGs, got {len(ref_pngs)}")
    manifest["golden_ref_count"] = len(ref_pngs)
    (dest / "deps_manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def check(dest: Path) -> tuple[bool, list[str]]:
    mpath = dest / "deps_manifest.json"
    if not mpath.exists():
        return False, [f"missing {mpath}"]
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    problems = []
    for rel, meta in manifest.get("files", {}).items():
        p = dest / rel
        if not p.exists():
            problems.append(f"missing {rel}")
            continue
        blob = p.read_bytes()
        if len(blob) != meta["bytes"]:
            problems.append(f"{rel}: bytes {len(blob)} != {meta['bytes']}")
        elif sha256_bytes(blob) != meta["sha256"]:
            problems.append(f"{rel}: sha256 mismatch")
    if manifest.get("golden_ref_count") != EXPECTED_REF_PNGS:
        problems.append(f"golden_ref_count != {EXPECTED_REF_PNGS}")
    return (not problems), problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Materialize pinned p49 agent-35 dependency set")
    ap.add_argument("--repo", default=str(REPO_ROOT))
    ap.add_argument("--dest", required=True)
    ap.add_argument("--check", action="store_true", help="verify an existing dependency dir instead of extracting")
    a = ap.parse_args(argv)
    dest = Path(a.dest).resolve()
    if a.check:
        ok, problems = check(dest)
        print(json.dumps({"check": "ok" if ok else "failed", "dest": str(dest), "problems": problems}))
        return 0 if ok else 1
    dest.mkdir(parents=True, exist_ok=True)
    manifest = materialize(Path(a.repo).resolve(), dest)
    ok, problems = check(dest)
    print(json.dumps({
        "dest": str(dest),
        "files": len(manifest["files"]),
        "golden_ref_count": manifest["golden_ref_count"],
        "sets": {k: v["commit"] for k, v in manifest["sets"].items()},
        "check": "ok" if ok else "failed",
        "problems": problems,
    }))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
