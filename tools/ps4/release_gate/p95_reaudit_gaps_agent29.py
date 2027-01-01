#!/usr/bin/env python3
"""p95 helper agent-29: deterministic gap checks after p86/p20/p91 integration.

Companion to ``p95_slice_wiring_audit_agent29.py``.  Re-checks the concrete gaps
that remain on the p95 candidate after the p86/p20/p91 slices were merged:

  * crash-fix inputs: the three boot-required /app0 files missing from the
    interim TEST-ONLY package (6c411665...) must be present in the tree with
    the pinned sha256 digests;
  * p93 committed v2.1 artifact evidence: is it a single-file package, does it
    reference the three boot inputs, and was its ELF built from the candidate
    head (or an ancestor)?;
  * p20 playthrough golden: committed trace sha256 vs golden vs optional fresh
    trace produced by ``dg_playthrough`` on the candidate build (runs
    ``tools/parity/p20_trace_tool.py check-golden`` and computes the differing
    line numbers);
  * p87 slice presence: key p87 files present/identical vs the p87 owner ref;
  * required task reports present (p87.md, p93.md, p95.md).

Stdlib only.  Exit codes: 0 = all gap checks pass (candidate is gap-free on
these checks), 2 = gaps remain (truthful BLOCKED), 1 = usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "dgps4.p95.reaudit-gaps.agent29.v1"

BOOT_INPUTS = {
    "analysis/gameplay/blueprint_probe.json":
        "f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9",
    "analysis/gameplay/extracted/event_scripts/title.json":
        "f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d",
    "analysis/video/video_inventory.json":
        "a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817",
}

P87_KEY_PATHS = [
    "src/gameplay/p87_agent43_fam_level_state.cpp",
    "src/gameplay/p87_agent43_fam_level_state.h",
    "tests/gameplay/p87_agent43_fam_level_state_test.cpp",
    "analysis/gameplay/p87_agent43_level_state_vectors.json",
    "reports/tasks/p87.md",
    "reports/helpers/p87-agent-43.md",
]

REQUIRED_REPORTS = ["reports/tasks/p87.md", "reports/tasks/p93.md", "reports/tasks/p95.md"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_boot_inputs(worktree: Path) -> dict:
    rows = []
    for rel, pinned in BOOT_INPUTS.items():
        p = worktree / rel
        if not p.is_file():
            rows.append({"path": rel, "present": False, "ok": False,
                         "pinned_sha256": pinned, "actual_sha256": None, "bytes": None})
            continue
        got = sha256_file(p)
        rows.append({"path": rel, "present": True, "ok": got == pinned,
                     "pinned_sha256": pinned, "actual_sha256": got, "bytes": p.stat().st_size})
    return {"ok": all(r["ok"] for r in rows), "files": rows}


def check_p93_artifact(worktree: Path) -> dict:
    art = worktree / "reports/evidence/p93/verify_p30_release_v21_artifact.json"
    elf = worktree / "reports/evidence/p93/final_elf_build_info.json"
    res: dict = {"ok": False, "artifact_present": art.is_file(), "elf_info_present": elf.is_file()}
    if not art.is_file():
        return res
    raw = art.read_text(encoding="utf-8", errors="replace")
    doc = json.loads(raw)
    summary = doc.get("summary", {}) or {}
    pkg = summary.get("package", {}) or {}
    build = summary.get("build_info", {}) or {}
    split = summary.get("split", {}) or {}
    part_count = split.get("part_count")
    refs_boot = {name: (name in raw or Path(name).name in raw) for name in BOOT_INPUTS}
    elf_info = json.loads(elf.read_text(encoding="utf-8", errors="replace")) if elf.is_file() else {}
    st = elf_info.get("source_tree", {}) or {}
    res.update({
        "verdict": doc.get("verdict"),
        "ok_flag": doc.get("ok"),
        "counts": doc.get("counts"),
        "pkg": {"sha256": pkg.get("sha256"), "bytes": pkg.get("bytes"), "name": pkg.get("name")},
        "build_info": {
            "elf_sha256": build.get("elf_sha256"),
            "elf_bytes": build.get("elf_bytes"),
            "extra_file_count": build.get("extra_file_count"),
            "extra_asset_file_count": build.get("extra_asset_file_count"),
            "split_release": build.get("split_release"),
            "shader_dir": build.get("shader_dir"),
            "bundle_manifest_sha256": build.get("bundle_manifest_sha256"),
        },
        "split": {"part_count": part_count, "chunk_bytes": split.get("chunk_bytes"),
                  "joined_sha256": split.get("joined_sha256")},
        "single_file": part_count == 1 and not bool(build.get("split_release")),
        "references_boot_inputs": refs_boot,
        "references_any_boot_input": any(refs_boot.values()),
        "final_elf_source_tree": {
            "base_commit": st.get("base_commit"),
            "integration_commit": st.get("integration_commit"),
            "upstream_base_p95": st.get("upstream_base_p95"),
        },
    })
    # The crash-fix artifact must be a single file AND reference the 3 boot
    # inputs AND pass its own verifier.
    res["ok"] = bool(doc.get("ok") and doc.get("verdict") == "PASS"
                     and part_count == 1 and all(refs_boot.values()))
    return res


def _git_blob(repo: Path, spec: str) -> bytes | None:
    p = subprocess.run(["git", "-C", str(repo), "show", spec], capture_output=True)
    return p.stdout if p.returncode == 0 else None


def check_p87(worktree: Path, repo: Path, p87_ref: str, candidate_ref: str) -> dict:
    rows = []
    for rel in P87_KEY_PATHS:
        wt = worktree / rel
        in_cand = wt.is_file()
        ref_bytes = _git_blob(repo, f"{p87_ref}:{rel}")
        ref_sha = sha256_bytes(ref_bytes) if ref_bytes is not None else None
        if in_cand:
            cand_sha = sha256_file(wt)
        else:
            cand_bytes = _git_blob(repo, f"{candidate_ref}:{rel}")
            cand_sha = sha256_bytes(cand_bytes) if cand_bytes is not None else None
        rows.append({"path": rel, "in_candidate": cand_sha is not None, "in_p87_ref": ref_sha is not None,
                     "identical": bool(ref_sha and cand_sha == ref_sha),
                     "candidate_sha256": cand_sha, "p87_sha256": ref_sha})
    present = sum(1 for r in rows if r["in_candidate"])
    identical = sum(1 for r in rows if r["identical"])
    return {"ok": identical == len(P87_KEY_PATHS), "key_paths_checked": len(P87_KEY_PATHS),
            "present_in_candidate": present, "identical_to_p87": identical, "files": rows}


def check_p20_golden(worktree: Path, fresh_trace: str | None) -> dict:
    committed = worktree / "analysis/parity/p20_full_playthrough.trace.jsonl"
    golden_p = worktree / "analysis/parity/p20_trace_golden.json"
    res: dict = {"ok": False, "fresh_trace": fresh_trace}
    if not committed.is_file() or not golden_p.is_file():
        res["error"] = "committed trace or golden missing"
        return res
    golden = json.loads(golden_p.read_text(encoding="utf-8"))
    committed_sha = sha256_file(committed)
    res["committed_trace_sha256"] = committed_sha
    res["golden_trace_sha256"] = golden.get("trace_sha256")
    res["committed_matches_golden"] = committed_sha == golden.get("trace_sha256")
    res["committed_records"] = len(committed.read_text(encoding="utf-8", errors="replace").splitlines())
    if fresh_trace:
        ft = Path(fresh_trace)
        if not ft.is_file():
            res["error"] = f"fresh trace missing: {fresh_trace}"
            return res
        fresh_bytes = ft.read_bytes()
        res["fresh_trace_sha256"] = sha256_bytes(fresh_bytes)
        res["fresh_trace_bytes"] = len(fresh_bytes)
        tool = worktree / "tools/parity/p20_trace_tool.py"
        p = subprocess.run([sys.executable, str(tool), "check-golden", "--trace", str(ft),
                            "--golden", str(golden_p)], cwd=str(worktree),
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        res["check_golden_rc"] = p.returncode
        res["check_golden_output"] = [ln for ln in (p.stdout + "\n" + p.stderr).splitlines() if ln.strip()]
        old_lines = committed.read_text(encoding="utf-8", errors="replace").splitlines()
        new_lines = fresh_bytes.decode("utf-8", errors="replace").splitlines()
        diff_lines = [i + 1 for i, (a, b) in enumerate(zip(old_lines, new_lines)) if a != b]
        res["diff_line_numbers"] = diff_lines
        res["diff_line_count"] = len(diff_lines)
        res["fresh_matches_golden"] = res["fresh_trace_sha256"] == golden.get("trace_sha256")
        # A stale golden is a gap when the fresh deterministic run disagrees.
        res["ok"] = bool(res["check_golden_rc"] == 0 and res["fresh_matches_golden"])
        if diff_lines:
            old_l = old_lines[diff_lines[0] - 1]
            new_l = new_lines[diff_lines[0] - 1]
            res["first_diff"] = {"line": diff_lines[0], "committed": old_l[:400], "fresh": new_l[:400]}
    else:
        res["ok"] = bool(res["committed_matches_golden"])
    return res


def check_reports(worktree: Path) -> dict:
    rows = [{"path": r, "present": (worktree / r).is_file(),
             "bytes": (worktree / r).stat().st_size if (worktree / r).is_file() else None}
            for r in REQUIRED_REPORTS]
    return {"ok": all(r["present"] for r in rows), "reports": rows}


def run(args) -> dict:
    worktree = Path(args.worktree).resolve()
    if not (worktree / ".git").exists() and not (worktree / "CMakeLists.txt").is_file():
        raise SystemExit(f"not a candidate worktree: {worktree}")
    repo = Path(args.repo).resolve()
    report: dict = {
        "schema": SCHEMA,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "worktree": str(worktree),
        "candidate_ref": args.candidate_ref,
        "checks": {
            "crash_fix_boot_inputs": check_boot_inputs(worktree),
            "p93_final_artifact": check_p93_artifact(worktree),
            "p87_slice": check_p87(worktree, repo, args.p87_ref, args.candidate_ref),
            "p20_playthrough_golden": check_p20_golden(worktree, args.fresh_trace),
            "required_reports": check_reports(worktree),
        },
    }
    checks = report["checks"]
    gaps = []
    if not checks["crash_fix_boot_inputs"]["ok"]:
        gaps.append("boot inputs missing/mismatched in tree")
    p93 = checks["p93_final_artifact"]
    if not p93.get("ok"):
        gaps.append("committed p93 v2.1 artifact evidence is not a single-file PASS referencing the 3 boot inputs")
    if not checks["p87_slice"]["ok"]:
        gaps.append(f"p87 slice not integrated ({checks['p87_slice']['identical_to_p87']}/"
                    f"{checks['p87_slice']['key_paths_checked']} key paths identical)")
    if not checks["p20_playthrough_golden"]["ok"]:
        gaps.append("p20 playthrough trace does not match committed golden")
    if not checks["required_reports"]["ok"]:
        missing = [r["path"] for r in checks["required_reports"]["reports"] if not r["present"]]
        gaps.append("required reports missing: " + ", ".join(missing))
    report["gaps"] = gaps
    report["gap_count"] = len(gaps)
    report["verdict"] = "GAP_FREE" if not gaps else "GAPS_REMAIN"
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="p95 agent-29 re-audit gap checks")
    ap.add_argument("--worktree", required=True, help="clean candidate worktree")
    ap.add_argument("--repo", default=".", help="git repo containing candidate/p87 refs")
    ap.add_argument("--candidate-ref", default="origin/agent-2/p95")
    ap.add_argument("--p87-ref", default="origin/agent-50/p87")
    ap.add_argument("--fresh-trace", default=None, help="fresh dg_playthrough trace.jsonl")
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    report = run(args)
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out_json:
        outp = Path(args.out_json)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(text, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(text)
    else:
        print(f"VERDICT {report['verdict']} gaps={report['gap_count']}")
        for g in report["gaps"]:
            print("  - " + g)
    return 0 if report["verdict"] == "GAP_FREE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
