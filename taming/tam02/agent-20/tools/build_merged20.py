#!/usr/bin/env python3
"""agent-20 tam02 verifier: build merged Assembly-CSharp tree from newpass7 +
pushed override branches and report per-file provenance/conflicts/markers.

Usage:
  python build_merged20.py --out C:\taming\merged20 --json C:\taming\merged20_report.json [--branches ...]
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

REPO = Path(r"C:\dgps4-a20\repo")
BASE = Path(r"C:\taming\newpass7")
PREFIX = "taming/overrides/Assets/Scripts/Assembly-CSharp/"


def git(args):
    return subprocess.run(["git"] + args, cwd=str(REPO), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--base", default=str(BASE))
    ap.add_argument("--branches", nargs="*", default=None,
                    help="explicit ordered branch list (later wins); default = all tam02 refs")
    ap.add_argument("--owner-first", action="store_true",
                    help="apply owner branch AFTER helpers (owner wins)")
    ap.add_argument("--with-wip", action="store_true",
                    help="also overlay taming/tam02/wip_partial from each branch")
    args = ap.parse_args()

    base = Path(args.base)
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out)

    if args.branches is not None:
        branches = args.branches
    else:
        refs = [b for b in git(["for-each-ref", "--format=%(refname:short)"]).stdout.split()
                if b.startswith("origin/") and "tam02" in b and b != "origin/claims/tam02"
                and not b.startswith("origin/helpers/") and not b.startswith("origin/talk/")]
        # dedupe to branch tips only (agent-N/help-tam02 and agent-59/tam02)
        branches = [b for b in refs if re.match(r"origin/(agent-\d+/help-tam02|agent-59/tam02)$", b)]
        # owner branch first (so later helper overrides supersede stale cp3 files)
        branches.sort(key=lambda b: (b != "origin/agent-59/tam02", b))

    owner = next((b for b in branches if b == "origin/agent-59/tam02"), None)
    owner_sha = git(["rev-parse", owner]).stdout.strip() if owner else ""

    def own_files(br):
        """Only files this branch itself added/modified under PREFIX, not files
        inherited from a parent branch (e.g. helper branches created on top of
        owner checkpoint 3 carry the whole owner override tree)."""
        if br == owner:
            r = git(["ls-tree", "-r", "--name-only", br, "taming/overrides/Assets/Scripts/Assembly-CSharp"])
            return [x[len(PREFIX):] for x in r.stdout.splitlines()
                    if x.startswith(PREFIX) and x.endswith(".cs")]
        # latest common commit with the owner branch: for branches created on
        # top of a checkpoint/copy of the owner tree this is that checkpoint;
        # for branches cut from main it is the main merge-base.
        base = git(["merge-base", br, owner_sha]).stdout.strip() if owner_sha else ""
        if not base:
            base = git(["merge-base", br, "origin/main"]).stdout.strip()
        r = git(["diff", "--name-only", f"{base}..{br}", "--", "taming/overrides/Assets/Scripts/Assembly-CSharp"])
        return [x[len(PREFIX):] for x in r.stdout.splitlines()
                if x.startswith(PREFIX) and x.endswith(".cs")]

    applied = {}     # rel -> list of (branch, sha)
    conflicts = []
    per_branch_files = {}
    for br in branches:
        files = own_files(br)
        present = []
        for rel in sorted(files):
            blob = git(["show", f"{br}:{PREFIX}{rel}"])
            if blob.returncode != 0:
                continue
            data = blob.stdout.encode("utf-8")
            sha = hashlib.sha256(data).hexdigest()
            dst = out / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            prev = applied.get(rel)
            if prev:
                conflicts.append({"path": rel, "earlier": prev[-1][0], "later": br,
                                  "different": prev[-1][1] != sha})
            dst.write_bytes(data)
            applied.setdefault(rel, []).append((br, sha))
            present.append(rel)
        per_branch_files[br] = len(present)

    # optional WIP overlays (not zero-error; only for reproducing integrated tree)
    wip_applied = {}
    if args.with_wip:
        WPREFIX = "taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/"
        for br in ([owner] if owner else branches):
            r = git(["ls-tree", "-r", "--name-only", br, WPREFIX])
            for x in r.stdout.splitlines():
                if not (x.startswith(WPREFIX) and x.endswith(".cs")):
                    continue
                rel = x[len(WPREFIX):]
                if rel in applied:
                    continue  # never let wip overwrite a zero-error override
                blob = git(["show", f"{br}:{WPREFIX}{rel}"])
                if blob.returncode != 0:
                    continue
                dst = out / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(blob.stdout.encode("utf-8"))
                wip_applied[rel] = br

    # markers + per-file sha
    markers = {}
    for rel in sorted(applied):
        txt = (out / rel).read_text(encoding="utf-8", errors="replace")
        markers[rel] = {
            "IL_": txt.count("//IL_"),
            "NoteDecompilerIssue": txt.count("NoteDecompilerIssue"),
            "MethodNotFound": txt.count("Method not found @"),
            "NotImplemented": txt.count("NotImplementedException"),
            "Dummy_class": len(re.findall(r"\bclass\s+Dummy\b", txt)),
        }

    report = {
        "branches": per_branch_files,
        "override_files": len(applied),
        "provenance": {k: v[-1][0] for k, v in applied.items()},
        "all_sources": {k: [list(x) for x in v] for k, v in applied.items()},
        "conflicts": conflicts,
        "wip_applied": wip_applied,
        "markers": markers,
        "with_markers": {k: v for k, v in markers.items()
                         if v["IL_"] + v["NoteDecompilerIssue"] + v["MethodNotFound"] > 0},
    }
    Path(args.json).write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({"branches": per_branch_files, "override_files": len(applied),
                      "conflicts": len(conflicts),
                      "with_markers": len(report["with_markers"])}, indent=1))


if __name__ == "__main__":
    main()
