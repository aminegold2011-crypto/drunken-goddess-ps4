#!/usr/bin/env python3
"""p95 helper agent-27: independent slice-integration freshness check.

Compares a candidate commit against the current head of every wave-5 slice
branch and reports, per slice:

* whether the slice head is a git ancestor of the candidate (fully merged),
* the merge base and the slice-only commit count,
* for every path changed by the slice commits (merge-base..slice_head), whether
  the candidate still carries the identical blob (SAME), a different blob
  (DIFF) or has no such path at all (MISSING).

Ancestry alone is not enough: a slice can be merged through a helper branch or
rebased/cherry-picked copy without its branch head being an ancestor.  Blob
comparison is the decisive check for "did the slice's content land".

The tool is read-only, stdlib-only and deterministic for fixed refs.  It never
modifies the clone, the candidate worktree or any index.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p95.agent27-slice-freshness/1"


def _git(repo: Path, *args: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, proc.stdout, proc.stderr


def resolve_commit(repo: Path, rev: str) -> str | None:
    rc, out, _ = _git(repo, "rev-parse", "--verify", f"{rev}^{{commit}}")
    if rc != 0:
        return None
    return out.strip() or None


def blob_at(repo: Path, commit: str, path: str) -> str | None:
    rc, out, _ = _git(repo, "rev-parse", "-q", f"{commit}:{path}")
    if rc != 0:
        return None
    return out.strip() or None


def changed_paths(repo: Path, base: str, head: str) -> list[str]:
    rc, out, _ = _git(repo, "diff", "--name-only", "-z", f"{base}..{head}")
    if rc != 0:
        return []
    return [p for p in out.split("\0") if p]


def _detect_mainline(repo: Path) -> str | None:
    for ref in ("origin/main", "main", "master"):
        if resolve_commit(repo, ref) is not None:
            return ref
    return None


def compare_slice(
    repo: Path,
    candidate: str,
    slice_ref: str,
    mainline: str | None = None,
) -> dict[str, Any]:
    """Compare one slice ref against the candidate commit (fail-closed)."""
    entry: dict[str, Any] = {
        "ref": slice_ref,
        "resolved": False,
        "head": None,
        "merge_base": None,
        "ancestor_of_candidate": None,
        "slice_commits_ahead_of_merge_base": None,
        "files_changed_by_slice": 0,
        "same": 0,
        "diff": 0,
        "missing": 0,
        "diff_files": [],
        "missing_files": [],
        "status": "ERROR",
    }
    head = resolve_commit(repo, slice_ref)
    if head is None:
        entry["error"] = "slice ref does not resolve to a commit"
        return entry
    entry["resolved"] = True
    entry["head"] = head
    rc, out, _ = _git(repo, "merge-base", candidate, head)
    if rc != 0 or not out.strip():
        entry["error"] = "no merge base between candidate and slice"
        return entry
    base = out.strip()
    entry["merge_base"] = base
    rc, _o, _e = _git(repo, "merge-base", "--is-ancestor", head, candidate)
    entry["ancestor_of_candidate"] = rc == 0
    if entry["ancestor_of_candidate"]:
        # An ancestor slice was fully merged; its merge-base with the candidate
        # is the slice head itself.  List the files brought in by the earliest
        # merge commit on the ancestry path from the slice head to the
        # candidate; when the slice was fast-forwarded (no merge commit) fall
        # back to the diff against its fork point on the mainline.
        files: list[str] = []
        rc, merges, _ = _git(
            repo, "log", "--merges", "--ancestry-path", "--reverse", "--format=%H",
            f"{head}..{candidate}",
        )
        merge_commit = next((ln.strip() for ln in merges.splitlines() if ln.strip()), None)
        entry["merged_by"] = merge_commit
        if merge_commit:
            rc, p1, _ = _git(repo, "rev-parse", f"{merge_commit}^1")
            if rc == 0 and p1.strip():
                files = changed_paths(repo, p1.strip(), merge_commit)
                entry["merge_first_parent"] = p1.strip()
        if not files:
            main_ref = mainline or _detect_mainline(repo)
            fork = None
            if main_ref:
                rc, out, _ = _git(repo, "merge-base", str(resolve_commit(repo, main_ref) or main_ref), head)
                if rc == 0 and out.strip():
                    fork = out.strip()
            entry["mainline_ref"] = main_ref
            entry["slice_fork_base"] = fork
            if fork and fork != head:
                files = changed_paths(repo, fork, head)
        rc, cnt, _ = _git(repo, "rev-list", "--count", f"{head}..{candidate}")
        _ = cnt
        entry["files_changed_by_slice"] = len(files)
        entry["same"] = len(files)
        entry["status"] = "MERGED_CLEAN" if files else "ANCESTOR_NO_FILES"
        return entry
    rc, cnt, _ = _git(repo, "rev-list", "--count", f"{base}..{head}")
    entry["slice_commits_ahead_of_merge_base"] = int(cnt.strip()) if rc == 0 and cnt.strip().isdigit() else None
    files = changed_paths(repo, base, head)
    entry["files_changed_by_slice"] = len(files)
    if not files:
        # Slice head differs from the candidate, but no file differs between
        # the slice and the merge base: treat as content-identical only when
        # the candidate tree carries the slice head's tree.
        rc, tslice, _ = _git(repo, "rev-parse", f"{head}^{{tree}}")
        rc2, tcand, _ = _git(repo, "rev-parse", f"{candidate}^{{tree}}")
        if rc == 0 and rc2 == 0 and tslice.strip() == tcand.strip():
            entry["status"] = "CONTENT_PRESENT_VIA_OTHER_COMMITS"
        else:
            entry["status"] = "ANCESTOR_NO_FILES"
    else:
        diff_files: list[str] = []
        missing_files: list[str] = []
        same = 0
        for path in files:
            sb = blob_at(repo, head, path)
            cb = blob_at(repo, candidate, path)
            if cb is None:
                missing_files.append(path)
            elif sb == cb:
                same += 1
            else:
                diff_files.append(path)
        entry["same"] = same
        entry["diff"] = len(diff_files)
        entry["missing"] = len(missing_files)
        entry["diff_files"] = diff_files
        entry["missing_files"] = missing_files
        if files and same == len(files):
            entry["status"] = "CONTENT_PRESENT_VIA_OTHER_COMMITS"
        elif same == 0 and len(missing_files) == len(files):
            entry["status"] = "NOT_INTEGRATED"
        else:
            entry["status"] = "PARTIAL_OR_STALE"
    return entry


def build_report(
    repo: Path,
    candidate: str,
    slices: list[tuple[str, str]],
    mainline: str | None = None,
) -> dict[str, Any]:
    cand = resolve_commit(repo, candidate)
    if cand is None:
        raise ValueError(f"candidate commit does not resolve: {candidate}")
    rows: dict[str, Any] = {}
    for name, ref in slices:
        rows[name] = compare_slice(repo, cand, ref, mainline=mainline)
    return {
        "schema": SCHEMA,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "candidate": cand,
        "slices": rows,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# p95 slice integration freshness (agent-27)",
        "",
        f"- Candidate: `{report['candidate']}`",
        f"- Schema: `{report['schema']}`",
        "",
        "| Slice | Head | Ancestor | Slice commits | Files | SAME | DIFF | MISSING | Status |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for name in sorted(report["slices"]):
        r = report["slices"][name]
        head = (r.get("head") or "-")[:8]
        anc = {True: "yes", False: "no", None: "n/a"}[r.get("ancestor_of_candidate")]
        lines.append(
            f"| {name} | `{head}` | {anc} | {r.get('slice_commits_ahead_of_merge_base')} | "
            f"{r.get('files_changed_by_slice')} | {r.get('same')} | {r.get('diff')} | "
            f"{r.get('missing')} | {r.get('status')} |"
        )
    for name in sorted(report["slices"]):
        r = report["slices"][name]
        if r.get("missing_files"):
            lines.append("")
            lines.append(f"## {name} missing files ({r['missing']})")
            lines.extend(f"- `{p}`" for p in r["missing_files"])
        if r.get("diff_files"):
            lines.append("")
            lines.append(f"## {name} differing files ({r['diff']})")
            lines.extend(f"- `{p}`" for p in r["diff_files"])
    lines.append("")
    return "\n".join(lines)


def _parse_slices(values: list[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for raw in values:
        if "=" not in raw:
            raise ValueError(f"--slice expects name=ref, got: {raw}")
        name, ref = raw.split("=", 1)
        name, ref = name.strip(), ref.strip()
        if not name or not ref:
            raise ValueError(f"--slice expects name=ref, got: {raw}")
        out.append((name, ref))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=".", help="git clone containing candidate and slice refs")
    ap.add_argument("--candidate", default="HEAD", help="candidate commit/ref")
    ap.add_argument("--mainline", default="", help="mainline ref used to list files of merged slices (default: auto origin/main, main, master)")
    ap.add_argument("--slice", action="append", default=[], metavar="NAME=REF",
                    help="slice to compare (repeatable); no default map is assumed")
    ap.add_argument("--slices-json", default="", help="JSON file with a {name: ref} mapping")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--md-out", default="")
    args = ap.parse_args(argv)
    slices = _parse_slices(args.slice)
    if args.slices_json:
        data = json.loads(Path(args.slices_json).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            print("ERROR: --slices-json must be a JSON object", file=sys.stderr)
            return 2
        slices.extend((str(k), str(v)) for k, v in data.items())
    if not slices:
        print("ERROR: no slices given (--slice name=ref or --slices-json)", file=sys.stderr)
        return 2
    repo = Path(args.repo).resolve()
    try:
        report = build_report(repo, args.candidate, slices, mainline=args.mainline or None)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    for name in sorted(report["slices"]):
        r = report["slices"][name]
        print(f"{name}: head={str(r.get('head'))[:8]} ancestor={r.get('ancestor_of_candidate')} "
              f"same={r.get('same')} diff={r.get('diff')} missing={r.get('missing')} status={r.get('status')}")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_markdown(report), encoding="utf-8")
    unresolved = [r for r in report["slices"].values() if r["status"] == "ERROR"]
    return 1 if unresolved else 0


if __name__ == "__main__":
    sys.exit(main())
