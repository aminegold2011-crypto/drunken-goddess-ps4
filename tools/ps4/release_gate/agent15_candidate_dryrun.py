#!/usr/bin/env python3
"""Read-only integration dry-run matrix for the p85 final release candidate.

Task p85 helper slice (agent-15): determine, with git's own merge machinery and
without touching any owner branch or the working tree, which wave-5 owner
branches merge cleanly into the p85 owner candidate and which conflict.

The script never checks out, commits to a branch, or pushes.  It uses
`git merge-tree --write-tree` (Git >= 2.38) to compute merge results in the
object database and `git commit-tree` only to create unreferenced synthetic
merge commits so a multi-branch sequence can be evaluated deterministically.

Output schema: dgps4.p85.agent15-candidate-dryrun.v1
Exit codes: 0 all requested branches merged cleanly, 3 conflicts found,
2 error (bad ref / git failure).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.p85.agent15-candidate-dryrun.v1"
FIXED_ENV = {
    "GIT_AUTHOR_NAME": "agent-15-dryrun",
    "GIT_AUTHOR_EMAIL": "agent-15-dryrun@fleet.local",
    "GIT_COMMITTER_NAME": "agent-15-dryrun",
    "GIT_COMMITTER_EMAIL": "agent-15-dryrun@fleet.local",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
    "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
    "GIT_TERMINAL_PROMPT": "0",
}


def _env() -> dict:
    env = os.environ.copy()
    env.update(FIXED_ENV)
    return env


def git(repo: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        ["git"] + args,
        cwd=str(repo),
        env=_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed ({proc.returncode}): "
            f"{(proc.stderr or proc.stdout).strip()}"
        )
    return proc


def rev_parse(repo: Path, ref: str) -> str:
    proc = git(repo, ["rev-parse", "--verify", f"{ref}^{{commit}}"], check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"cannot resolve ref '{ref}': {(proc.stderr or '').strip()}")
    return proc.stdout.strip()


def shortstat(repo: Path, base: str, tip: str) -> dict:
    proc = git(repo, ["diff", "--shortstat", f"{base}...{tip}"], check=False)
    text = (proc.stdout or "").strip()
    files = ins = dels = 0
    for part in text.split(","):
        part = part.strip()
        toks = part.split()
        if len(toks) >= 2 and toks[0].isdigit():
            n = int(toks[0])
            if toks[1].startswith("file"):
                files = n
            elif toks[1].startswith("insertion"):
                ins = n
            elif toks[1].startswith("deletion"):
                dels = n
    return {"files_changed": files, "insertions": ins, "deletions": dels, "raw": text}


def merge_tree(repo: Path, left: str, right: str) -> dict:
    """Compute a merge without touching index/worktree.

    Returns {clean, tree, conflicts, message}.  `git merge-tree --write-tree
    --name-only` prints the tree OID on line 1, then conflicted path names (one
    per line) up to the first blank line, then informational messages.
    """
    proc = git(
        repo,
        ["merge-tree", "--write-tree", "--name-only", "--no-messages", left, right],
        check=False,
    )
    out = proc.stdout or ""
    lines = out.splitlines()
    tree = lines[0].strip() if lines and len(lines[0].strip()) == 40 else ""
    conflicts: list[str] = []
    for line in lines[1:]:
        if not line.strip():
            break
        if line.startswith(("Auto-merging ", "CONFLICT ", "Merge ", "warning:", "hint:")):
            break
        conflicts.append(line.strip())
    if proc.returncode == 0:
        if not tree:
            raise RuntimeError(f"merge-tree returned no tree for {left} + {right}")
        return {"clean": True, "tree": tree, "conflicts": [], "message": ""}
    if proc.returncode == 1 and tree:
        return {
            "clean": False,
            "tree": tree,
            "conflicts": sorted(set(conflicts)),
            "message": "",
        }
    # exit 128 or other fatal (e.g. unrelated histories / bad object)
    return {
        "clean": False,
        "tree": "",
        "conflicts": [],
        "message": (proc.stderr or proc.stdout or "").strip()[:400],
        "fatal": True,
    }


def synthetic_commit(repo: Path, tree: str, parents: list[str], message: str) -> str:
    args = ["commit-tree", tree]
    for p in parents:
        args += ["-p", p]
    args += ["-m", message]
    proc = git(repo, args)
    return proc.stdout.strip()


def run_matrix(repo: Path, base_ref: str, branch_refs: list[str]) -> dict:
    base_sha = rev_parse(repo, base_ref)
    branches = []
    for ref in branch_refs:
        sha = rev_parse(repo, ref)
        branches.append(
            {
                "ref": ref,
                "name": ref.split("/", 2)[-1] if ref.startswith("origin/") else ref,
                "sha": sha,
                "shortstat_vs_base": shortstat(repo, base_sha, sha),
            }
        )

    # Individual branch onto base (also builds synthetic merge commit for
    # clean ones, reused by pairwise checks).
    for b in branches:
        m = merge_tree(repo, base_sha, b["sha"])
        b["onto_base"] = {
            "clean": m["clean"],
            "conflicts": m["conflicts"],
            "fatal": bool(m.get("fatal")),
            "message": m.get("message", ""),
        }
        if m["clean"]:
            b["synthetic_merge_commit"] = synthetic_commit(
                repo, m["tree"], [base_sha, b["sha"]], f"dryrun merge {b['name']}"
            )
        else:
            b["synthetic_merge_commit"] = ""

    # Sequential chain in the requested order.
    current = base_sha
    current_parents = [base_sha]
    chain = []
    chain_blocked = False
    for b in branches:
        if chain_blocked:
            chain.append(
                {
                    "branch": b["name"],
                    "sha": b["sha"],
                    "status": "NOT_ATTEMPTED_AFTER_CONFLICT",
                    "conflicts": [],
                }
            )
            continue
        m = merge_tree(repo, current, b["sha"])
        step = {
            "branch": b["name"],
            "sha": b["sha"],
            "clean": m["clean"],
            "conflicts": m["conflicts"],
            "fatal": bool(m.get("fatal")),
            "message": m.get("message", ""),
        }
        if m["clean"]:
            step["status"] = "MERGED_CLEAN"
            current = synthetic_commit(
                repo,
                m["tree"],
                [current, b["sha"]],
                f"dryrun sequential merge {b['name']}",
            )
            step["result_commit"] = current
        else:
            step["status"] = "CONFLICT"
            chain_blocked = True
        chain.append(step)

    # Pairwise conflict matrix between branches that merge cleanly onto base.
    pairwise = []
    clean_branches = [b for b in branches if b["onto_base"]["clean"]]
    for i, a in enumerate(clean_branches):
        for b in clean_branches[i + 1 :]:
            m = merge_tree(repo, a["synthetic_merge_commit"], b["sha"])
            pairwise.append(
                {
                    "first": a["name"],
                    "second": b["name"],
                    "clean": m["clean"],
                    "conflicts": m["conflicts"],
                    "fatal": bool(m.get("fatal")),
                }
            )

    conflict_branches = [b["name"] for b in branches if not b["onto_base"]["clean"]]
    chain_conflicts = [s["branch"] for s in chain if s.get("status") == "CONFLICT"]
    pairwise_conflicts = [
        f"{p['first']}+{p['second']}" for p in pairwise if not p["clean"]
    ]
    return {
        "schema": SCHEMA,
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "base": {"ref": base_ref, "sha": base_sha},
        "branches": branches,
        "sequential": {
            "order": [b["name"] for b in branches],
            "steps": chain,
            "final_commit": current,
            "all_clean": not chain_conflicts and not any(
                s.get("fatal") for s in chain
            ),
        },
        "pairwise": pairwise,
        "summary": {
            "branch_count": len(branches),
            "branches_clean_onto_base": [b["name"] for b in branches if b["onto_base"]["clean"]],
            "branches_conflicting_onto_base": conflict_branches,
            "chain_conflict_branches": chain_conflicts,
            "pairwise_conflicts": pairwise_conflicts,
            "all_clean_onto_base": not conflict_branches,
            "chain_all_clean": not chain_conflicts
            and not any(s.get("fatal") for s in chain),
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--repo", default=".", help="git repository path")
    p.add_argument("--base", default="origin/agent-2/p85", help="base ref (p85 owner candidate)")
    p.add_argument("--branch", action="append", default=[], help="branch ref to merge (repeatable, ordered)")
    p.add_argument("--out", default="", help="write JSON to this path (else stdout)")
    args = p.parse_args(argv)
    if not args.branch:
        print("error: at least one --branch is required", file=sys.stderr)
        return 2
    repo = Path(args.repo).resolve()
    try:
        result = run_matrix(repo, args.base, args.branch)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(result, indent=2, sort_keys=False) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0 if result["summary"]["chain_all_clean"] else 3


if __name__ == "__main__":
    sys.exit(main())
