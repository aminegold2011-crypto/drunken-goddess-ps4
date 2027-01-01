#!/usr/bin/env python3
"""Check that the package payload is complete and current for the canonical ELF source tree.

Agent-9, p93 P93-12 (independent check of the "swap ELF only" concern: does
p95+p87 / 5ad3c14a need data or analysis files that the ef7-era 321-extra
payload does not ship?).

Inputs:
  --uroot DIR     extracted package root (or staging tree)
  --tsv FILE      extra_files_313 TSV: "<host src>\\t<stage relpath>" per line
  --repo DIR      git repo root (optional; for content comparison)
  --ref REF       canonical source commit/ref to compare blob contents against
                  (default 5ad3c14af19980e608cbaf7f840f82773c52d967)
  --ef7-ref REF   previous source commit for reporting (default ef7b95f43dca79f0469ef2de3903aa1245cfa03c)

Checks:
  1. Every TSV relpath exists in uroot (missing => FAIL).
  2. For each shipped extra that exists as a blob in --ref, the shipped bytes
     must equal the canonical blob, except run-variant files whitelisted by
     --run-variant (default: prepared_movies_manifest.json copies, whose raw
     sha varies per generator run while semantics are verified separately).
  3. Runtime path literals in src/ps4_app and src/runtime of --ref (data/,
     analysis/, assets/, movies/ prefixes) exist in uroot (missing => FAIL),
     with a small allowlist for probe-only literals.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

DEFAULT_TIP = "5ad3c14af19980e608cbaf7f840f82773c52d967"
DEFAULT_EF7 = "ef7b95f43dca79f0469ef2de3903aa1245cfa03c"
RUN_VARIANT_DEFAULT = ("analysis/video/prepared_movies_manifest.json",
                       "movies/prepared_movies_manifest.json",
                       "assets/prepared_movies_manifest.json")
# Literals found in runtime sources that are intentionally not shipped:
#   movies/movie_XX.mp4 is a template (real files are movie_00..84.mp4).
RUNTIME_LITERAL_ALLOW = {"movies/movie_XX.mp4"}


def git_blob_sha1(data: bytes) -> str:
    h = hashlib.sha1()
    h.update(b"blob %d\0" % len(data))
    h.update(data)
    return h.hexdigest()


def git_ls_tree(repo: Path, ref: str) -> dict[str, str]:
    out = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-z", ref],
                         capture_output=True, check=True).stdout
    m: dict[str, str] = {}
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        _mode, _typ, sha = meta.split(b" ")
        m[path.decode("utf-8")] = sha.decode()
    return m


def runtime_literals(repo: Path, ref: str) -> dict[str, list[str]]:
    """Return shipped-prefix path literals found in ps4_app/runtime sources at ref."""
    import re
    lit = re.compile(r'"([^"\n]{3,200}?\.(?:json|jsonl|sav|bin|dat|txt|cfg|yaml|umap|mp4|sb|r8|dgpack|csv))"')
    out = subprocess.run(
        ["git", "-C", str(repo), "grep", "-h", "-E", r'\.(json|jsonl|mp4|sb|r8|dgpack)[^"]*"', ref, "--",
         "src/ps4_app", "src/runtime"],
        capture_output=True, text=True)
    hits: dict[str, list[str]] = {}
    for line in out.stdout.splitlines():
        for m in lit.finditer(line):
            s = m.group(1)
            if not s.startswith(("data/", "analysis/", "assets/", "movies/")):
                continue
            if any(c in s for c in "{}%*"):
                continue
            hits.setdefault(s, []).append(ref)
    return hits


def verify(uroot: Path, tsv: Path, repo: Path | None, ref: str, ef7: str | None,
           run_variant: tuple[str, ...]) -> dict:
    rows: list[str] = []
    for line in tsv.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        rows.append(parts[1].strip().replace("\\", "/"))
    errs: list[str] = []
    if len(rows) != len(set(rows)):
        errs.append(f"TSV has duplicate relpaths: {len(rows)} rows / {len(set(rows))} unique")

    missing: list[str] = []
    shipped: dict[str, tuple[int, str, str]] = {}
    for rel in rows:
        p = uroot / rel
        if not p.is_file():
            missing.append(rel)
            continue
        data = p.read_bytes()
        shipped[rel] = (len(data), git_blob_sha1(data), hashlib.sha256(data).hexdigest())
    if missing:
        errs.append(f"{len(missing)} TSV extras missing from uroot: {missing[:5]}")

    tip_map: dict[str, str] = {}
    ef7_map: dict[str, str] = {}
    if repo is not None and ref:
        tip_map = git_ls_tree(repo, ref)
        if ef7:
            ef7_map = git_ls_tree(repo, ef7)

    stale_vs_tip: list[dict] = []
    stale_vs_ef7: list[str] = []
    absent_in_tip = 0
    absent_in_ef7 = 0
    rv = set(run_variant)
    for rel in rows:
        if rel not in shipped:
            continue
        blob = shipped[rel][1]
        if tip_map:
            if rel not in tip_map:
                absent_in_tip += 1
            elif tip_map[rel] != blob:
                if rel in rv:
                    pass  # run-variant whitelisted (semantics checked elsewhere)
                else:
                    stale_vs_tip.append({"path": rel, "shipped_blob": blob, "tip_blob": tip_map[rel]})
        if ef7_map:
            if rel not in ef7_map:
                absent_in_ef7 += 1
            elif ef7_map[rel] != blob and rel not in rv:
                stale_vs_ef7.append(rel)
    if stale_vs_tip:
        errs.append(f"{len(stale_vs_tip)} shipped extras differ from {ref[:10]}: "
                    + ", ".join(x["path"] for x in stale_vs_tip[:5]))

    lit_results: dict[str, str] = {}
    if repo is not None and ref:
        for s in sorted(runtime_literals(repo, ref)):
            if s in RUNTIME_LITERAL_ALLOW:
                lit_results[s] = "allowlisted"
            elif (uroot / s).exists():
                lit_results[s] = "present"
            else:
                lit_results[s] = "MISSING"
                errs.append(f"runtime literal missing from uroot: {s}")

    return {
        "uroot": str(uroot),
        "tsv": str(tsv),
        "tsv_rows": len(rows),
        "ref": ref,
        "ef7_ref": ef7,
        "extras_present": len(shipped),
        "extras_missing": missing,
        "extras_absent_in_canonical_tree": absent_in_tip,
        "extras_absent_in_ef7_tree": absent_in_ef7,
        "stale_vs_canonical_tree": stale_vs_tip,
        "stale_vs_ef7_tree": stale_vs_ef7,
        "run_variant_whitelist": list(run_variant),
        "extras_by_prefix": dict(sorted(Counter(
            "/".join(r.split("/")[:2]) for r in rows).items())),
        "runtime_literals": lit_results,
        "errors": errs,
        "verdict": "PASS" if not errs else "FAIL",
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--uroot", required=True)
    ap.add_argument("--tsv", required=True)
    ap.add_argument("--repo")
    ap.add_argument("--ref", default=DEFAULT_TIP)
    ap.add_argument("--ef7-ref", default=DEFAULT_EF7)
    ap.add_argument("--run-variant", action="append", default=None,
                    help="extra relpath exempt from byte-stale check (repeatable)")
    ap.add_argument("--json-out")
    a = ap.parse_args(argv)
    rv = tuple(a.run_variant) if a.run_variant else RUN_VARIANT_DEFAULT
    res = verify(Path(a.uroot), Path(a.tsv), Path(a.repo) if a.repo else None,
                 a.ref, a.ef7_ref, rv)
    text = json.dumps(res, indent=2)
    if a.json_out:
        Path(a.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
