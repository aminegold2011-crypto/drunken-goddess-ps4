#!/usr/bin/env python3
"""fix11 helper agent-60 (H3): stale-pin, provenance-claim and build-host-path scan.

Scans a candidate worktree (tracked files only) for provenance pins and host
paths, and reports every hit with line numbers, split into:
  * live  - docs/, scripts/, tools/, tests/, src/, cmake/, .github/, analysis/
            (excluding analysis/release_gate/ historical snapshots)
  * analysis_evidence - analysis/release_gate/** (historical run evidence)
  * reports - reports/** (historical owner/helper reports; not rewritten here)
Also extracts C:/... build-host paths embedded in the canonical extracted PKG
eboot and any text payload listed in --extract-root.

Read-only; writes JSON report (--out).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

PATTERNS = {
    "stale_manifest_1df0c144": r"1df0c144",
    "canonical_manifest_370f53cf": r"370f53cf",
    "tag_35e15dee": r"35e15dee",
    "declared_source_5ad3c14a": r"5ad3c14a",
    "elf_a1b86d9f": r"a1b86d9f",
    "pkg_c1d9a22a": r"c1d9a22a",
    "eboot_38ff5b9e": r"38ff5b9e",
    "oelf_8314eaeb": r"8314eaeb",
    "pathfree_eboot_438d8177": r"438d8177",
    "pathfree_oelf_a4e1caf3": r"a4e1caf3",
    "host_dgps4_a30": r"dgps4-a30",
    "host_p93_a44_tree": r"p93_a44_final_p95p87",
    "pkg_report_sha256_label": r"pkg_report_sha256",
    "runtime_engine_symbol": r"runtime_engine",
    "main_branch_claim": r"origin/main",
    "v21_tag_claim": r"ps4-fake-pkg-v2\.1",
}


def classify(path: str) -> str:
    if path.startswith("reports/"):
        return "reports"
    if path.startswith("analysis/release_gate/"):
        return "analysis_evidence"
    return "live"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worktree", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--extract-root", default=None,
                    help="canonical PKG extracted uroot (optional binary/text host-path scan)")
    ap.add_argument("--max-line", type=int, default=220)
    ap.add_argument("--max-hits", type=int, default=60)
    args = ap.parse_args()
    wt = os.path.abspath(args.worktree)
    files = subprocess.run(["git", "ls-files"], cwd=wt, capture_output=True, text=True).stdout.splitlines()
    res = {"schema": "dgps4.fix11.agent60.pin_scan.v1", "worktree": wt, "patterns": {},
           "host_paths_in_extracted_pkg": {}}
    for name, pat in PATTERNS.items():
        rx = re.compile(pat)
        hits = []
        counts = {"live": 0, "analysis_evidence": 0, "reports": 0}
        files_by_cls = {"live": set(), "analysis_evidence": set(), "reports": set()}
        for f in files:
            try:
                data = open(os.path.join(wt, f), "rb").read()
            except OSError:
                continue
            if len(data) > 12_000_000:
                continue
            if not rx.search(data.decode("utf-8", "ignore")):
                continue
            cls = classify(f)
            text = data.decode("utf-8", "ignore")
            lines = text.splitlines()
            n = 0
            for i, line in enumerate(lines, 1):
                if rx.search(line):
                    n += 1
                    if len(hits) < args.max_hits or cls == "live":
                        hits.append({"cls": cls, "file": f, "line": i,
                                     "text": line.strip()[:args.max_line]})
            if n:
                counts[cls] += n
                files_by_cls[cls].add(f)
        res["patterns"][name] = {
            "regex": pat,
            "counts": counts,
            "files": {k: sorted(v) for k, v in files_by_cls.items()},
            "hits": hits,
        }
    if args.extract_root:
        ext = os.path.abspath(args.extract_root)
        # eboot embedded host paths
        eb = os.path.join(ext, "eboot.bin")
        if os.path.isfile(eb):
            b = open(eb, "rb").read()
            hp = []
            for m in re.finditer(rb"[A-Za-z]:[/\\][ -~]{2,160}", b):
                s = m.group(0).decode("latin-1")
                if s not in [x["text"] for x in hp]:
                    hp.append({"offset": "0x%x" % m.start(), "text": s})
            res["host_paths_in_extracted_pkg"]["eboot"] = {
                "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "paths": hp}
        # text/json payload host paths
        rx = re.compile(r"(?<![A-Za-z0-9])[A-Z]:(?:\\\\|\\|/)[A-Za-z0-9_.][ -~]{1,140}")
        text_hits = []
        for dp, _dn, fn in os.walk(ext):
            for f in fn:
                if not f.lower().endswith((".json", ".txt", ".md", ".sh", ".log", ".yaml", ".yml", ".cfg", ".ini")):
                    continue
                p = os.path.join(dp, f)
                if os.path.getsize(p) > 4_000_000:
                    continue
                try:
                    t = open(p, encoding="utf-8", errors="ignore").read()
                except OSError:
                    continue
                ms = sorted(set(m.group(0)[:180] for m in rx.finditer(t)))
                if ms:
                    text_hits.append({"path": os.path.relpath(p, ext).replace("\\", "/"), "paths": ms[:8]})
        res["host_paths_in_extracted_pkg"]["text_payloads"] = text_hits
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=2, sort_keys=True)
    for name, v in res["patterns"].items():
        c = v["counts"]
        print(f"{name:30s} live={c['live']:5d}/{len(v['files']['live']):3d}f "
              f"analysis_ev={c['analysis_evidence']:5d} reports={c['reports']:5d}")
    if "eboot" in res["host_paths_in_extracted_pkg"]:
        e = res["host_paths_in_extracted_pkg"]["eboot"]
        print("eboot", e["bytes"], e["sha256"][:12], "host_paths", len(e["paths"]))
        for x in e["paths"][:5]:
            print("   ", x["offset"], x["text"])
        print("text payload files with host paths:", len(res["host_paths_in_extracted_pkg"]["text_payloads"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
