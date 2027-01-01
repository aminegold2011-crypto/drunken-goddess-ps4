#!/usr/bin/env python3
"""P95 helper agent-58: deterministic audit of p95 owner claims vs tree files.

Reads a checkout of the owner candidate tip (origin/agent-2/p95) and the
release-gate rerun JSON produced against that tip, and emits a compact JSON
record of which claims are backed by the committed files and which are stale
or missing. Stdlib only; read-only on the worktree.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args],
                          capture_output=True, text=True, timeout=120)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tip-worktree", required=True)
    ap.add_argument("--tip-gate-json", required=True)
    ap.add_argument("--merge-gate-json", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    root = Path(args.tip_worktree).resolve()
    final_dir = root / "analysis" / "release_gate" / "final"
    out: dict[str, Any] = {
        "schema": "dgps4.p95.agent58.owner_claim_audit/1",
        "tree": {
            "head": git(root, "rev-parse", "HEAD"),
            "head_subject": git(root, "log", "-1", "--format=%s"),
            "parent": git(root, "rev-parse", "HEAD^"),
            "branch": git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        },
    }

    # Stored final verdict at tip
    fv_path = root / "analysis" / "release_gate" / "final_verdict.json"
    signoff = root / "docs" / "ps4" / "release_signoff.md"
    actual_signoff = sha256_file(signoff) if signoff.is_file() else None
    if fv_path.is_file():
        fv = load(fv_path)
        comps = fv.get("components") or []
        out["stored_final_verdict"] = {
            "path": "analysis/release_gate/final_verdict.json",
            "sha256": sha256_file(fv_path),
            "generated_utc": fv.get("generated_utc"),
            "tree": fv.get("tree"),
            "components": len(comps),
            "statuses": {s: sum(1 for c in comps if c.get("status") == s)
                         for s in ("PASS", "FAIL", "BLOCKED")},
            "blockers_total": sum(len(c.get("blockers") or []) for c in comps),
            "signoff_sha256_pin": (fv.get("inputs") or {}).get("signoff_sha256"),
            "actual_release_signoff_sha256": actual_signoff,
            "signoff_pin_matches_actual": (fv.get("inputs") or {}).get("signoff_sha256") == actual_signoff,
            "verdict": fv.get("verdict"),
        }
        out["stored_final_verdict"]["final_verdict_touched_by_tip_commit"] = bool(
            git(root, "diff", "--name-only", "HEAD^", "HEAD", "--",
                "analysis/release_gate/final_verdict.json"))

    # Refreshed bundle in analysis/release_gate/final
    cj_path = final_dir / "components.json"
    if cj_path.is_file():
        cj = load(cj_path)
        comps = cj.get("components") or []
        blocker_lines = []
        for c in comps:
            for b in c.get("blockers") or []:
                blocker_lines.append(f"[{c.get('id')}] {b}")
        out["refreshed_bundle"] = {
            "components_json_sha256": sha256_file(cj_path),
            "generated_utc": cj.get("generated_utc"),
            "tree_label": cj.get("tree_label"),
            "candidate_tree": cj.get("candidate_tree"),
            "components": len(comps),
            "statuses": {s: sum(1 for c in comps if c.get("status") == s)
                         for s in ("PASS", "FAIL", "BLOCKED")},
            "blockers_total": len(blocker_lines),
            "component_statuses": [[c.get("id"), c.get("status"), len(c.get("blockers") or [])]
                                   for c in comps],
            "blockers": blocker_lines,
        }
        man_path = final_dir / "evidence_manifest.json"
        if man_path.is_file():
            man = load(man_path)
            files = man.get("files") if isinstance(man, dict) else man
            bad, missing = [], []
            for item in files or []:
                p = final_dir / item["path"]
                if not p.is_file():
                    missing.append(item["path"])
                elif sha256_file(p) != item.get("sha256"):
                    bad.append(item["path"])
            out["refreshed_bundle"]["evidence_manifest"] = {
                "entries": len(files or []),
                "sha256": sha256_file(man_path),
                "bad_hashes": bad,
                "missing": missing,
            }
        rr_path = final_dir / "refresh_run_agent4.json"
        if rr_path.is_file():
            rr = load(rr_path)
            steps = rr.get("steps") or []
            out["refreshed_bundle"]["refresh_run"] = {
                "sha256": sha256_file(rr_path),
                "generated_utc": rr.get("generated_utc"),
                "tree": rr.get("tree"),
                "step_count": len(steps),
                "nonzero_steps": [
                    {"step": s.get("step"), "rc": s.get("rc"),
                     "argv_tail": (s.get("argv") or [])[-3:]}
                    for s in steps if isinstance(s, dict) and s.get("rc") not in (0, None)],
                "post_run_git_status": (steps[-1].get("stdout_tail") if steps else None),
            }

    # Report claims
    rep_path = root / "reports" / "tasks" / "p95.md"
    if rep_path.is_file():
        text = rep_path.read_text(encoding="utf-8", errors="replace")
        headings = [ln.strip() for ln in text.splitlines() if ln.startswith("#")]
        gate_headings = [h for h in headings if "gate" in h.lower()]
        out["report"] = {
            "path": "reports/tasks/p95.md",
            "bytes": rep_path.stat().st_size,
            "sha256": sha256_file(rep_path),
            "last_commit": git(root, "log", "-1", "--format=%H", "--", "reports/tasks/p95.md"),
            "touched_by_tip_commit": bool(
                git(root, "diff", "--name-only", "HEAD^", "HEAD", "--", "reports/tasks/p95.md")),
            "headings": headings,
            "gate_results_headings": gate_headings,
            "contains_gate_results_heading": bool(gate_headings),
            "contains_appended_promise": ("appended" in text.lower()),
            "mentions_198_198": ("198/198" in text),
            "mentions_19_blocker": ("19 blocker" in text or "19-blocker" in text),
            "mentions_validate_repo": ("validate_repo" in text),
            "mentions_blocked": ("BLOCKED" in text),
        }

    # Gate rerun on tip
    gate_tip = load(Path(args.tip_gate_json))
    gcomps = gate_tip.get("components") or []
    out["gate_rerun_on_tip"] = {
        "json_sha256": sha256_file(Path(args.tip_gate_json)),
        "generated_utc": gate_tip.get("generated_utc"),
        "tree": gate_tip.get("tree"),
        "verdict": gate_tip.get("verdict"),
        "components": len(gcomps),
        "statuses": {s: sum(1 for c in gcomps if c.get("status") == s)
                     for s in ("PASS", "FAIL", "BLOCKED")},
        "blockers_total": sum(len(c.get("blockers") or []) for c in gcomps),
        "component_statuses": [[c.get("id"), c.get("status"), len(c.get("blockers") or [])]
                               for c in gcomps],
    }
    if args.merge_gate_json:
        mg = load(Path(args.merge_gate_json))
        mcomps = mg.get("components") or []
        out["gate_rerun_on_merge"] = {
            "json_sha256": sha256_file(Path(args.merge_gate_json)),
            "generated_utc": mg.get("generated_utc"),
            "tree": mg.get("tree"),
            "verdict": mg.get("verdict"),
            "components": len(mcomps),
            "statuses": {s: sum(1 for c in mcomps if c.get("status") == s)
                         for s in ("PASS", "FAIL", "BLOCKED")},
            "blockers_total": sum(len(c.get("blockers") or []) for c in mcomps),
        }

    # Optional: successor metadata summary when the stage dir exists.
    outp = Path(args.out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "schema": out["schema"],
        "stored_final_verdict": {
            k: out.get("stored_final_verdict", {}).get(k)
            for k in ("generated_utc", "tree", "components", "blockers_total",
                      "signoff_pin_matches_actual", "final_verdict_touched_by_tip_commit")},
        "refreshed_bundle": {
            k: out.get("refreshed_bundle", {}).get(k)
            for k in ("generated_utc", "tree_label", "candidate_tree", "components",
                      "statuses", "blockers_total")},
        "report": {k: out.get("report", {}).get(k) for k in
                   ("bytes", "last_commit", "touched_by_tip_commit", "headings",
                    "contains_gate_results_heading", "contains_appended_promise",
                    "mentions_validate_repo")},
        "gate_rerun_on_tip": {k: out.get("gate_rerun_on_tip", {}).get(k) for k in
                              ("generated_utc", "tree", "verdict", "statuses", "blockers_total")},
        "gate_rerun_on_merge": {k: out.get("gate_rerun_on_merge", {}).get(k) for k in
                                ("generated_utc", "tree", "verdict", "statuses", "blockers_total")}
        if "gate_rerun_on_merge" in out else None,
        "out": str(outp),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
