#!/usr/bin/env python3
"""agent-20 tam02 verifier: check an owner manifest's sha256/status/marker claims
against the actual git blobs in a branch and against the raw baseline tree.

Usage: python verify_manifest20.py --branch origin/agent-59/tam02
       [--manifest taming/tam02/evidence/manifest.json] [--baseline C:\taming\newpass7]
"""
import argparse, hashlib, json, re, subprocess
from pathlib import Path

REPO = Path(r"C:\dgps4-a20\repo")
OV = "taming/overrides/Assets/Scripts/Assembly-CSharp/"
WIP = "taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/"


def git(args, binary=False):
    return subprocess.run(["git"] + args, cwd=str(REPO), capture_output=True,
                          text=not binary, encoding=None if binary else "utf-8",
                          errors=None if binary else "replace")


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def marker_counts(txt):
    return {
        "markers": txt.count("//IL_") + txt.count("NoteDecompilerIssue") + txt.count("Method not found @"),
        "IL": txt.count("//IL_"),
        "NDI": txt.count("NoteDecompilerIssue"),
        "MNF": txt.count("Method not found @"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--branch", default="origin/agent-59/tam02")
    ap.add_argument("--manifest", default="taming/tam02/evidence/manifest.json")
    ap.add_argument("--baseline", default=r"C:\taming\newpass7")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    r = git(["show", f"{args.branch}:{args.manifest}"])
    if r.returncode != 0:
        raise SystemExit(f"cannot read manifest {args.manifest} on {args.branch}: {r.stderr}")
    m = json.loads(r.stdout)
    base = Path(args.baseline)
    ov_tree = git(["ls-tree", "-r", "--name-only", args.branch, OV.rstrip("/")]).stdout.splitlines()
    wip_tree = git(["ls-tree", "-r", "--name-only", args.branch, WIP.rstrip("/")]).stdout.splitlines()
    ov_files = {x[len(OV):] for x in ov_tree if x.startswith(OV) and x.endswith(".cs")}
    wip_files = {x[len(WIP):] for x in wip_tree if x.startswith(WIP) and x.endswith(".cs")}

    issues = []
    rows = m.get("files", [])
    for row in rows:
        rel = row["path"]
        rep_sha = row["sha256_repaired"]
        raw_sha = row["sha256_raw"]
        bp = base / rel
        base_sha = sha_bytes(bp.read_bytes()) if bp.exists() else None
        if base_sha != raw_sha:
            issues.append(f"raw sha mismatch {rel}: manifest {raw_sha[:12]} vs baseline {str(base_sha)[:12]}")
        if base_sha == rep_sha:
            actual_blob = bp.read_bytes()
            src = "baseline"
        elif rel in ov_files:
            g = git(["show", f"{args.branch}:{OV}{rel}"], binary=True)
            actual_blob = g.stdout
            src = "override"
        elif rel in wip_files:
            g = git(["show", f"{args.branch}:{WIP}{rel}"], binary=True)
            actual_blob = g.stdout
            src = "wip"
        else:
            issues.append(f"missing repaired blob for {rel} (status {row['status']})")
            continue
        if sha_bytes(actual_blob) != rep_sha:
            issues.append(f"repaired sha mismatch {rel}: manifest {rep_sha[:12]} vs {src} {sha_bytes(actual_blob)[:12]}")
        txt = actual_blob.decode("utf-8", errors="replace")
        ir = re.search(r"repaired_error", str(row.get("errors")))
        actual_mk = marker_counts(txt)["markers"]
        if actual_mk != row.get("markers"):
            issues.append(f"marker count mismatch {rel}: manifest {row.get('markers')} vs actual {actual_mk}")
        status = row["status"]
        if status.startswith("repaired_zero_error") or status.startswith("raw_zero_error"):
            if rel not in ov_files:
                issues.append(f"status {status} but file absent from overrides/: {rel}")
            if status.endswith("_clean") and actual_mk != 0:
                issues.append(f"status claims clean but markers={actual_mk}: {rel}")
            if status.endswith("_with_markers") and actual_mk == 0:
                issues.append(f"status claims with_markers but markers=0: {rel}")
        if status.startswith("unresolved") and rel in ov_files:
            issues.append(f"status {status} but file present in overrides/: {rel}")
        if status.startswith("unresolved") and row.get("changed") and rel not in wip_files:
            issues.append(f"status {status} changed but absent from wip_partial: {rel}")
        if status.startswith("raw_clean") and row.get("changed"):
            issues.append(f"raw_clean but changed=True: {rel}")
        if (status.startswith("repaired_") or status == "unresolved_repaired_partial") and not row.get("changed"):
            issues.append(f"status {status} but changed=False: {rel}")

    # tree vs manifest list consistency
    m_ov = {row["path"] for row in rows if row["errors"] == 0}
    m_wip = {row["path"] for row in rows if row["errors"] > 0 and row["changed"]}
    if m_ov != ov_files:
        issues.append(f"overrides/ dir != manifest zero-error set: extra={sorted(ov_files - m_ov)[:5]} missing={sorted(m_ov - ov_files)[:5]}")
    if m_wip != wip_files:
        issues.append(f"wip_partial/ dir != manifest unresolved-changed set: extra={sorted(wip_files - m_wip)[:5]} missing={sorted(m_wip - wip_files)[:5]}")
    counts = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    if counts != m.get("counts"):
        issues.append(f"counts mismatch: recomputed {counts} vs manifest {m.get('counts')}")
    if sorted(m.get("override_files", [])) != sorted(ov_files):
        issues.append("override_files list != overrides dir")

    out = {
        "branch": args.branch, "manifest": args.manifest,
        "rows": len(rows), "overrides_in_branch": len(ov_files), "wip_in_branch": len(wip_files),
        "recomputed_counts": counts, "issues": issues,
    }
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
