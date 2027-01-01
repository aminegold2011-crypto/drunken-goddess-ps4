#!/usr/bin/env python3
"""fix12 helper agent-53: independent pin/golden freshness audit.

Runs the freshly built deterministic trace binaries on a candidate tree and
compares every committed golden / hardcoded pin against the real outputs.
This tool deliberately does not import anything from the tree it audits and
does not trust committed goldens: it regenerates the traces from the built
binaries and reports byte/sha/count/hash equality plus every stale hard-coded
pin string left in current-state files (tests, tools, docs, analysis, report).

Checks
------
1. r15 full_round (`dg_gameplay_session_trace full_round`, default seed):
   entries/ticks/hash, LF-normalised byte equality vs committed
   `analysis/gameplay/r15_full_round_trace.txt`.
2. r15 seed 12345 (`--seed 12345`): entries/ticks/hash vs committed golden
   (when present).
3. p20 `dg_playthrough` executed twice into fresh dirs: determinism,
   record/byte/sha256 of `--trace` vs committed
   `analysis/parity/p20_full_playthrough.trace.jsonl`, summary counters.
4. p20 helper tools: `p20_trace_tool.py validate/check-golden`,
   `p20_agent47_scoring_flow_audit.py`, `p20_agent31_acceptance.py check`.
5. Pin scan: occurrences of known historical r15 trace hashes and p20 trace
   sha256 prefixes in current-state files vs fresh values; plus hardcoded
   `records=NNN` / session entry counters in p20 test files/tools.

Exit code 0 only if every regenerated golden matches and no stale pin token
or hardcoded count remains in a gating file (tests/, tools/, analysis/ or
CMakeLists.txt); doc-only historical hits and reports are reported separately
and are non-gating.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

KNOWN_R15_HASHES = [
    "3a80607ffc002bcb",
    "be9a6e1aeb039f74",
    "d4693f732f73531a",
    "571eb369dfbe3c52",
    "59cf0e5d7ee1cf6e",
    "a6ce4727d645f155",
    "aa251774ca587d40",
    "0d71289b94f44938",
    "59fceb22cffdb6e5",
    "9e84f08d4bc2958c",
    "703b4651f574a8a0",
    "d0bde3b8aeb579cc",
    "581e1b878bc2cfbb",
    "0518e3a233655d38",
    "fd87de64",
]

# Current-state paths that must not carry stale pins. Evidence dirs that record
# historical candidate runs are excluded on purpose (they document old heads).
CURRENT_GLOBS = [
    "tests/**/*.cpp",
    "tests/**/*.py",
    "tests/**/*.txt",
    "tools/**/*.py",
    "tools/**/*.cpp",
    "tools/**/*.h",
    "docs/**/*.md",
    "analysis/gameplay/r15_full_round_trace*.txt",
    "analysis/parity/p20_trace_golden.json",
    "analysis/parity/p20_agent21_reference_flow_evidence.json",
    "cmake/**",
    "CMakeLists.txt",
    "reports/tasks/fix12.md",
]
EXCLUDE_DIR_PREFIXES = (
    "reports/evidence/",
    "reports/helpers/",
    "agent-kit/",
    "third_party/",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def lf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def run(cmd, cwd=None, timeout=1800):
    p = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    return p.returncode, p.stdout, p.stderr


def find_exe(build_dir: Path, name: str) -> Path | None:
    candidates = [
        build_dir / "bin" / "Release" / name,
        build_dir / "bin" / name,
        build_dir / "bin" / "Debug" / name,
        build_dir / name,
    ]
    for c in candidates:
        if c.exists():
            return c
    hits = list(build_dir.rglob(name))
    return hits[0] if hits else None


def parse_r15(out: bytes) -> dict:
    text = out.decode("utf-8", "replace")
    lines = text.split("\n")
    entries = [ln for ln in lines if re.match(r"^\d+\|", ln)]
    ticks = re.search(r"^ticks=(\d+)$", text, re.M)
    h = re.search(r"^hash=([0-9a-f]+)$", text, re.M)
    states = re.search(r"^states=(.*)$", text, re.M)
    return {
        "entries": len(entries),
        "ticks": int(ticks.group(1)) if ticks else None,
        "hash": h.group(1) if h else None,
        "states": states.group(1) if states else None,
        "bytes": len(out),
        "sha256_lf": sha256_bytes(lf(out)),
    }


def parse_trace_summary(trace: Path) -> dict:
    data = trace.read_bytes()
    recs = [json.loads(ln) for ln in lf(data).decode("utf-8").split("\n") if ln.strip()]
    kinds = {}
    for r in recs:
        k = r.get("kind") or r.get("type") or "?"
        kinds[k] = kinds.get(k, 0) + 1
    return {
        "records": len(recs),
        "bytes": len(data),
        "sha256": sha256_bytes(data),
        "sha256_lf": sha256_bytes(lf(data)),
        "kinds": kinds,
    }


def scan_current_files(root: Path):
    files = []
    seen = set()
    for pat in CURRENT_GLOBS:
        for p in root.glob(pat):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if rel in seen:
                continue
            if any(rel.startswith(x) for x in EXCLUDE_DIR_PREFIXES):
                continue
            seen.add(rel)
            files.append(p)
    return sorted(files)


def pin_scan(root: Path, fresh: dict, golden_p20_sha_prefixes: list[str]) -> dict:
    tokens = {}
    for h in KNOWN_R15_HASHES:
        tokens[h] = {"token": h, "kind": "r15_hash", "fresh_equal": h in (
            fresh.get("r15_hash"), fresh.get("r15_seed12345_hash"))}
    for pref in golden_p20_sha_prefixes:
        if pref:
            tokens[pref] = {"token": pref, "kind": "p20_sha_prefix",
                            "fresh_equal": pref in (fresh.get("p20_sha256") or "")}
    hits = []
    for p in scan_current_files(root):
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = p.relative_to(root).as_posix()
        for i, ln in enumerate(lines, 1):
            for tok, meta in tokens.items():
                if tok in ln:
                    hits.append({
                        "file": rel,
                        "line": i,
                        "token": tok,
                        "kind": meta["kind"],
                        "fresh_equal": meta["fresh_equal"],
                        "text": ln.strip()[:220],
                    })
    stale = [h for h in hits if not h["fresh_equal"]]
    fresh_hits = [h for h in hits if h["fresh_equal"]]

    # Hardcoded p20 record counts / session counters in current files.
    count_patterns = [
        ("records_cli", re.compile(r"records=(\d+)\s+body_records=(\d+)")),
        ("session_entries", re.compile(r"session_entries\s*[=:]\s*(\d+)")),
        ("P86_SESSION_ENTRIES", re.compile(r"P86_SESSION_ENTRIES\s*=\s*(\d+)")),
        ("sessions_entries_json", re.compile(r'"session_entries"\s*:\s*(\d+)')),
    ]
    fresh_entries = fresh.get("r15_entries")
    fresh_p20_records = fresh.get("p20_records")
    count_hits = []
    for p in scan_current_files(root):
        if not (p.suffix in (".py", ".txt", ".json", ".md", ".cpp") or p.name == "CMakeLists.txt"):
            continue
        rel = p.relative_to(root).as_posix()
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            for name, rx in count_patterns:
                for m in rx.finditer(ln):
                    val = int(m.group(1))
                    fresh_equal = None
                    if name == "records_cli":
                        fresh_equal = (val == fresh_p20_records and
                                       int(m.group(2)) == (fresh_p20_records or 0) - 2)
                    else:
                        fresh_equal = (val == fresh_entries)
                    count_hits.append({
                        "file": rel, "line": i, "pattern": name,
                        "value": m.group(1), "fresh_equal": fresh_equal,
                        "gating": rel.startswith(("tests/", "tools/", "analysis/")) or rel == "CMakeLists.txt",
                        "text": ln.strip()[:200],
                    })
    stale_counts = [c for c in count_hits if c["fresh_equal"] is False]
    return {"stale_hits": stale, "fresh_hits": fresh_hits,
            "count_hits": count_hits, "stale_count_hits": stale_counts,
            "fresh_count_hits": [c for c in count_hits if c["fresh_equal"] is True]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", required=True, help="candidate tree root")
    ap.add_argument("--build-dir", required=True, help="CMake build directory (Release)")
    ap.add_argument("--out", required=True, help="write JSON result here")
    ap.add_argument("--work", default="", help="scratch dir for regenerated traces")
    ap.add_argument("--skip-tools", action="store_true", help="skip python helper tool runs")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    build = Path(args.build_dir).resolve()
    out_path = Path(args.out).resolve()
    work = Path(args.work).resolve() if args.work else out_path.parent / (out_path.stem + "_work")
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    result = {
        "tool": "fix12_agent53_freshness_audit",
        "root": str(root),
        "build_dir": str(build),
        "checks": {},
        "problems": [],
    }
    problems = result["problems"]

    # ---- 1. r15 full_round ------------------------------------------------
    trace_exe = find_exe(build, "dg_gameplay_session_trace.exe") or find_exe(build, "dg_gameplay_session_trace")
    r15_golden_path = root / "analysis" / "gameplay" / "r15_full_round_trace.txt"
    r15_golden = r15_golden_path.read_bytes() if r15_golden_path.exists() else None
    r15 = {"exe": str(trace_exe) if trace_exe else None}
    if not trace_exe:
        problems.append("dg_gameplay_session_trace binary not found in build dir")
    else:
        rc, out, err = run([trace_exe, "full_round"], cwd=build)
        r15["rc"] = rc
        r15["stderr_tail"] = err.decode("utf-8", "replace")[-500:]
        if rc != 0:
            problems.append(f"dg_gameplay_session_trace full_round rc={rc}")
        parsed = parse_r15(out)
        r15.update(parsed)
        (work / "r15_full_round_trace.fresh.txt").write_bytes(out)
        if r15_golden is not None:
            gp = parse_r15(r15_golden)
            r15["committed"] = {
                **gp,
                "raw_sha256": sha256_bytes(r15_golden),
                "lf_sha256": sha256_bytes(lf(r15_golden)),
            }
            r15["golden_bytes_equal_lf"] = lf(out) == lf(r15_golden)
            r15["golden_hash_equal"] = parsed["hash"] == gp["hash"]
            r15["golden_entries_equal"] = parsed["entries"] == gp["entries"]
            r15["golden_ticks_equal"] = parsed["ticks"] == gp["ticks"]
            if not r15["golden_bytes_equal_lf"]:
                problems.append("r15 full_round output != committed golden (LF-normalised)")
            if not r15["golden_hash_equal"]:
                problems.append(f"r15 hash fresh={parsed['hash']} committed={gp['hash']}")
        else:
            problems.append("analysis/gameplay/r15_full_round_trace.txt missing")
    result["checks"]["r15_full_round"] = r15

    # ---- 2. r15 seed 12345 ------------------------------------------------
    seed = {"exe": str(trace_exe) if trace_exe else None}
    seed_golden_candidates = sorted((root / "analysis").rglob("*seed12345*")) if (root / "analysis").exists() else []
    seed_golden_path = None
    for c in seed_golden_candidates:
        if c.is_file() and "full_round" in c.name:
            seed_golden_path = c
            break
    if not trace_exe:
        seed["skipped"] = "no trace exe"
    else:
        rc, out, err = run([trace_exe, "full_round", "--seed", "12345"], cwd=build)
        seed["rc"] = rc
        seed.update(parse_r15(out))
        (work / "r15_full_round_trace_seed12345.fresh.txt").write_bytes(out)
        if seed_golden_path:
            g = seed_golden_path.read_bytes()
            gp = parse_r15(g)
            seed["committed_path"] = str(seed_golden_path.relative_to(root))
            seed["committed"] = gp
            seed["golden_bytes_equal_lf"] = lf(out) == lf(g)
            seed["golden_hash_equal"] = seed["hash"] == gp["hash"]
            if not seed["golden_bytes_equal_lf"]:
                problems.append("r15 seed 12345 output != committed golden (LF-normalised)")
        else:
            seed["committed_path"] = None
        if rc != 0:
            problems.append(f"dg_gameplay_session_trace seed 12345 rc={rc}")
    result["checks"]["r15_seed12345"] = seed

    # ---- 3. p20 dg_playthrough -------------------------------------------
    play_exe = find_exe(build, "dg_playthrough.exe") or find_exe(build, "dg_playthrough")
    p20 = {"exe": str(play_exe) if play_exe else None, "runs": []}
    p20_golden_path = root / "analysis" / "parity" / "p20_full_playthrough.trace.jsonl"
    if not play_exe:
        problems.append("dg_playthrough binary not found in build dir")
    else:
        for i in (1, 2):
            run_dir = work / f"p20_run{i}"
            run_dir.mkdir(parents=True, exist_ok=True)
            trace_path = run_dir / "trace.jsonl"
            summary_path = run_dir / "summary.json"
            cmd = [play_exe, "--repo-root", root, "--out", run_dir,
                   "--trace", trace_path, "--summary", summary_path]
            rc, out, err = run(cmd, cwd=build)
            entry = {
                "run": i, "rc": rc,
                "stdout": out.decode("utf-8", "replace").strip()[-600:],
                "stderr_tail": err.decode("utf-8", "replace")[-400:],
            }
            if trace_path.exists():
                entry["trace"] = parse_trace_summary(trace_path)
                if summary_path.exists():
                    try:
                        entry["summary"] = json.loads(summary_path.read_text(encoding="utf-8"))
                    except Exception as e:  # noqa: BLE001
                        entry["summary_error"] = str(e)
            else:
                problems.append(f"dg_playthrough run{i} did not produce trace")
            p20["runs"].append(entry)
            if rc != 0:
                problems.append(f"dg_playthrough run{i} rc={rc}")
        if len(p20["runs"]) == 2 and all("trace" in r for r in p20["runs"]):
            p20["deterministic"] = (
                p20["runs"][0]["trace"]["sha256"] == p20["runs"][1]["trace"]["sha256"]
            )
            if not p20["deterministic"]:
                problems.append("dg_playthrough not deterministic across 2 runs")
            fresh_trace = work / "p20_run1" / "trace.jsonl"
            p20["fresh"] = p20["runs"][0]["trace"]
            if p20_golden_path.exists():
                gdata = p20_golden_path.read_bytes()
                gsum = parse_trace_summary(p20_golden_path)
                p20["committed"] = {
                    **gsum,
                    "raw_sha256": sha256_bytes(gdata),
                }
                p20["golden_bytes_equal"] = gdata == fresh_trace.read_bytes()
                p20["golden_sha256_equal"] = gsum["sha256"] == p20["fresh"]["sha256"]
                if not p20["golden_sha256_equal"] or not p20["golden_bytes_equal"]:
                    problems.append(
                        "p20 committed golden != fresh dg_playthrough trace "
                        f"(committed {gsum['records']} rec/{gsum['sha256'][:12]} vs fresh "
                        f"{p20['fresh']['records']} rec/{p20['fresh']['sha256'][:12]})")
            else:
                problems.append("analysis/parity/p20_full_playthrough.trace.jsonl missing")
    result["checks"]["p20_playthrough"] = p20

    # ---- 4. p20 python helper tools on the fresh trace -------------------
    tools_res = {}
    if not args.skip_tools and play_exe and p20["runs"] and "trace" in p20["runs"][0]:
        fresh_trace = work / "p20_run1" / "trace.jsonl"
        py = sys.executable

        def run_tool(name, cmd):
            rc, out, err = run(cmd, cwd=root, timeout=900)
            rec = {
                "cmd": [str(c) for c in cmd],
                "rc": rc,
                "stdout_tail": out.decode("utf-8", "replace")[-1200:],
                "stderr_tail": err.decode("utf-8", "replace")[-400:],
            }
            tools_res[name] = rec
            return rc, out, err

        tt = root / "tools" / "parity" / "p20_trace_tool.py"
        if tt.exists():
            rc, out, _ = run_tool("trace_tool_validate", [py, tt, "validate", "--trace", fresh_trace])
            if rc != 0:
                problems.append(f"p20_trace_tool validate rc={rc}")
            golden_json = root / "analysis" / "parity" / "p20_trace_golden.json"
            rc, out, _ = run_tool("trace_tool_check_golden",
                                  [py, tt, "check-golden", "--trace", fresh_trace,
                                   "--golden", golden_json])
            if rc != 0:
                problems.append(f"p20_trace_tool check-golden rc={rc}")
        a47 = root / "tools" / "parity" / "p20_agent47_scoring_flow_audit.py"
        if a47.exists():
            rc, out, _ = run_tool("agent47_scoring_flow_audit", [py, a47, "--trace", fresh_trace])
            if rc != 0:
                problems.append(f"p20_agent47_scoring_flow_audit rc={rc}")
        a31 = root / "tools" / "parity" / "p20_agent31_acceptance.py"
        if a31.exists():
            rc, out, _ = run_tool("agent31_acceptance_check",
                                  [py, a31, "check", "--trace", fresh_trace])
            if rc != 0:
                problems.append(f"p20_agent31_acceptance check rc={rc}")
    result["checks"]["p20_tools"] = tools_res

    # ---- 5. pin scan ------------------------------------------------------
    fresh_vals = {
        "r15_hash": r15.get("hash"),
        "r15_entries": r15.get("entries"),
        "r15_seed12345_hash": seed.get("hash"),
        "p20_sha256": (p20.get("fresh") or {}).get("sha256"),
        "p20_records": (p20.get("fresh") or {}).get("records"),
    }
    p20_prefixes = []
    if (p20.get("committed") or {}).get("sha256"):
        p20_prefixes.append(p20["committed"]["sha256"][:8])
    if fresh_vals.get("p20_sha256"):
        p20_prefixes.append(fresh_vals["p20_sha256"][:8])
    # historical p20 sha256 prefixes seen in reports/evidence/docs
    for pref in ("8b579471", "47417b66", "b4422c30", "1f0bf01b", "a419bbc5",
                 "2e91704b", "f1d10cba", "e8715e0c", "0f2b6b8e"):
        if pref not in p20_prefixes:
            p20_prefixes.append(pref)
    scan = pin_scan(root, fresh_vals, p20_prefixes)
    result["checks"]["pin_scan"] = scan
    result["fresh_values"] = fresh_vals
    if scan["stale_hits"]:
        gating_tok = [h for h in scan["stale_hits"]
                      if h["file"].startswith(("tests/", "tools/", "analysis/")) or h["file"] == "CMakeLists.txt"]
        if gating_tok:
            problems.append(f"stale pin tokens in gating files: {len(gating_tok)}")
    gating_counts = [c for c in scan["stale_count_hits"] if c["gating"]]
    if gating_counts:
        problems.append(f"stale count pins in gating files: {len(gating_counts)}")

    result["verdict"] = "PASS" if not problems else "FAIL"
    out_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Console summary
    print(f"r15 fresh: entries={r15.get('entries')} ticks={r15.get('ticks')} hash={r15.get('hash')} "
          f"golden_match={r15.get('golden_bytes_equal_lf')}")
    print(f"r15 seed12345 fresh: entries={seed.get('entries')} ticks={seed.get('ticks')} hash={seed.get('hash')} "
          f"golden_match={seed.get('golden_bytes_equal_lf')}")
    if p20.get("fresh"):
        print(f"p20 fresh: records={p20['fresh']['records']} bytes={p20['fresh']['bytes']} "
              f"sha256={p20['fresh']['sha256']} deterministic={p20.get('deterministic')} "
              f"golden_match={p20.get('golden_bytes_equal')}")
    if tools_res:
        print("p20 tools: " + ", ".join(f"{k}={'rc'+str(v['rc'])}" for k, v in sorted(tools_res.items())))
    print(f"pin scan: stale_hits={len(scan['stale_hits'])} fresh_hits={len(scan['fresh_hits'])} "
          f"count_hits={len(scan['count_hits'])}")
    for h in scan["stale_hits"][:40]:
        print(f"  STALE {h['file']}:{h['line']} [{h['kind']}] {h['token']}: {h['text'][:140]}")
    for pb in problems:
        print(f"PROBLEM: {pb}")
    print(f"VERDICT: {result['verdict']}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
