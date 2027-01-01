#!/usr/bin/env python3
"""Negative controls for the fix11 packaging lock (helper agent-6).

Runs `scripts/ps4/packaging_lock.py verify` from an owner-branch worktree
against real locked payloads, then introduces one controlled defect per case
and records the exact exit code + error text. The positive case must pass and
every negative case must fail closed.

Usage:
  python h4_negative_controls.py --worktree <wt_fix11_a6> \
      --bundle-dir <bundle_v2> --inputs-root <inputs> \
      --out reports/evidence/fix11/agent6/negative_controls.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def link_or_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def mirror(src: Path, dst: Path) -> int:
    n = 0
    for dp, _, fns in os.walk(src):
        for f in fns:
            s = Path(dp) / f
            rel = s.relative_to(src)
            link_or_copy(s, dst / rel)
            n += 1
    return n


def run_verify(py: str, worktree: Path, lock: Path, repo_root: Path,
               bundle: Path, inputs: Path) -> dict:
    cmd = [
        py, "scripts/ps4/packaging_lock.py", "verify",
        "--lock", str(lock), "--repo-root", str(repo_root),
        "--bundle-dir", str(bundle), "--inputs-root", str(inputs),
    ]
    p = subprocess.run(cmd, cwd=str(worktree), capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip()
    lines = [l for l in out.splitlines() if l.strip()]
    return {
        "returncode": p.returncode,
        "ok": p.returncode == 0,
        "output_tail": "\n".join(lines[-3:])[:1200],
    }


def mutate_lock(src: Path, dst: Path, fn) -> None:
    lock = json.loads(src.read_text(encoding="utf-8"))
    fn(lock)
    dst.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worktree", required=True)
    ap.add_argument("--bundle-dir", required=True)
    ap.add_argument("--inputs-root", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    worktree = Path(args.worktree).resolve()
    repo_root = Path(args.worktree).resolve()
    bundle_src = Path(args.bundle_dir).resolve()
    inputs_src = Path(args.inputs_root).resolve()
    out = Path(args.out)
    py = sys.executable
    lock_src = worktree / "analysis" / "packaging" / "release_inputs.lock.json"
    scratch = Path(os.environ.get("TEMP", tempfile.gettempdir())) / "fix11_a6_negative_controls"
    if scratch.exists():
        shutil.rmtree(scratch)
    scratch.mkdir(parents=True)

    # Mirror bundle + inputs with hardlinks so one file can be mutated/replaced
    # without touching the canonical extraction.
    bundle_tmp = scratch / "bundle_v2"
    inputs_tmp = scratch / "inputs"
    nb = mirror(bundle_src, bundle_tmp)
    ni = mirror(inputs_src, inputs_tmp)

    results: dict = {
        "schema": "dg.ps4-fix11.agent6.negative-controls/1",
        "worktree": str(worktree),
        "lock": str(lock_src),
        "bundle_files_mirrored": nb,
        "inputs_files_mirrored": ni,
        "cases": [],
    }

    def add(name: str, expect_fail: bool, res: dict, detail: str) -> None:
        res["case"] = name
        res["expected"] = "fail" if expect_fail else "pass"
        res["verdict"] = "PASS" if (res["ok"] != expect_fail) else "UNEXPECTED"
        res["detail"] = detail
        results["cases"].append(res)
        print(f"{res['verdict']:10s} {name:34s} rc={res['returncode']} {detail}")

    # 0. Positive control: real lock + real payloads.
    add("positive_real_lock", False,
        run_verify(py, worktree, lock_src, repo_root, bundle_tmp, inputs_tmp),
        "real lock, real repo, hardlink mirrors of bundle+inputs")

    locks = scratch / "locks"
    locks.mkdir()

    # 1. Tamper one repo-origin extra sha256 in the lock JSON.
    def tamper_repo(lock: dict) -> None:
        for e in lock["extras"]:
            if e["origin"] == "repo":
                e["sha256"] = "0" * 64
                return
        raise RuntimeError("no repo extra")
    p1 = locks / "lock_repo_sha.json"
    mutate_lock(lock_src, p1, tamper_repo)
    add("tampered_repo_extra_sha", True,
        run_verify(py, worktree, p1, repo_root, bundle_tmp, inputs_tmp),
        "first origin=repo extra sha256 -> 64 zeros")

    # 2. Tamper one bundle-origin extra sha256.
    def tamper_bundle(lock: dict) -> None:
        for e in lock["extras"]:
            if e["origin"] == "bundle":
                e["sha256"] = "0" * 64
                return
        raise RuntimeError("no bundle extra")
    p2 = locks / "lock_bundle_sha.json"
    mutate_lock(lock_src, p2, tamper_bundle)
    add("tampered_bundle_extra_sha", True,
        run_verify(py, worktree, p2, repo_root, bundle_tmp, inputs_tmp),
        "first origin=bundle extra sha256 -> 64 zeros")

    # 3. Tamper one shader entry sha256.
    def tamper_shader(lock: dict) -> None:
        lock["shaders"]["entries"][0]["sha256"] = "0" * 64
    p3 = locks / "lock_shader_sha.json"
    mutate_lock(lock_src, p3, tamper_shader)
    add("tampered_shader_sha", True,
        run_verify(py, worktree, p3, repo_root, bundle_tmp, inputs_tmp),
        "first locked shader sha256 -> 64 zeros")

    # 4. Tamper lock counts.extras (self-consistency check).
    def tamper_counts(lock: dict) -> None:
        lock["counts"]["extras"] = lock["counts"]["extras"] - 1
    p4 = locks / "lock_counts.json"
    mutate_lock(lock_src, p4, tamper_counts)
    add("tampered_counts_extras", True,
        run_verify(py, worktree, p4, repo_root, bundle_tmp, inputs_tmp),
        "counts.extras decremented by 1")

    # 5. Tamper prepared_movies_manifest pinned sha256.
    def tamper_prep(lock: dict) -> None:
        lock["prepared_movies_manifest"]["sha256"] = "0" * 64
    p5 = locks / "lock_prep_sha.json"
    mutate_lock(lock_src, p5, tamper_prep)
    add("tampered_prepared_manifest_sha", True,
        run_verify(py, worktree, p5, repo_root, bundle_tmp, inputs_tmp),
        "prepared_movies_manifest.sha256 -> 64 zeros")

    # 6. Missing one locked external input file.
    lock = json.loads(lock_src.read_text(encoding="utf-8"))
    inp = next(e for e in lock["extras"] if e["origin"] == "inputs")
    target = inputs_tmp / inp["path"]
    target.unlink()
    add("missing_locked_input_file", True,
        run_verify(py, worktree, lock_src, repo_root, bundle_tmp, inputs_tmp),
        f"removed inputs mirror file {inp['path']}")
    link_or_copy(inputs_src / inp["path"], target)

    # 7. Corrupt one locked bundle payload in the mirror.
    bun = next(e for e in lock["extras"] if e["origin"] == "bundle")
    target = bundle_tmp / bun["path"]
    target.unlink()  # remove hardlink before writing
    data = bytearray((bundle_src / bun["path"]).read_bytes())
    data[-1] ^= 0xFF
    target.write_bytes(bytes(data))
    add("corrupted_bundle_payload", True,
        run_verify(py, worktree, lock_src, repo_root, bundle_tmp, inputs_tmp),
        f"flipped last byte of bundle mirror {bun['path']}")
    link_or_copy(bundle_src / bun["path"], target)

    # 8. Wrong repo root (lock must not silently pass with missing repo files).
    add("missing_repo_root", True,
        run_verify(py, worktree, lock_src, scratch / "no_such_repo", bundle_tmp, inputs_tmp),
        "repo-root points at nonexistent directory")

    results["summary"] = {
        "total": len(results["cases"]),
        "pass": sum(1 for c in results["cases"] if c["verdict"] == "PASS"),
        "unexpected": [c["case"] for c in results["cases"] if c["verdict"] != "PASS"],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    shutil.rmtree(scratch, ignore_errors=True)
    print(f"wrote {out} summary={results['summary']}")
    return 0 if not results["summary"]["unexpected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
