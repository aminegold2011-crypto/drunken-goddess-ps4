#!/usr/bin/env python3
"""fix10 agent-19: self-contained C++ save-layer probe runner.

Compiles tools/rev/fix10_agent19_save_layer_probe.cpp against a candidate
worktree's sources (src/save/src/*.cpp + src/runtime/bcs_runtime.cpp) with the
local MinGW g++ and runs it against the four live original captures (GameData
run1/run2, SystemData, GameUserSettings.ini) plus the committed BCS fixtures.

Checks cover:
  * default typed loaders accept the live original GameData (SaveDataVersion
    19) / SystemData (SaveDataVersion 1, CultureName "en") and re-save them
    byte-exact (header/properties preserved);
  * GVAS FileVersion >= 3 tolerance (4/999, zero package versions) with
    byte-exact header-preserving re-save, FileVersion 2 rejection, magic /
    truncation rejection;
  * SaveDataVersion has no upper bound (future 4/19 accepted + preserved,
    negative rejected ValidationFailed);
  * live INI lossless parse + typed re-apply no-op, and the fresh INI shape;
  * BcsBootSaveStore (src/runtime/bcs_runtime.cpp) loads live SystemData v1,
    preserves it on save, writes fresh SystemData with SaveDataVersion=1 and
    accepts SaveDataVersion>=0 without a cap.

The probe is intentionally independent of the candidate's own test suite; it
links no prebuilt libraries and recompiles the five save translation units and
bcs_runtime.cpp from the candidate tree.

Usage:
  python -X utf8 tools/rev/fix10_agent19_save_layer_probe.py \
      --tree work/wt-a19-owner \
      --live-dir work/fix10/live_orig \
      [--out-dir work/fix10/a19_probe_build] [--emit FILE] [--check] [--gate]

--gate exits 1 when any probe check FAILs.  --check re-runs and compares the
JSON output against --emit byte-for-byte (tree source hashes included).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

SCHEMA = "dgps4.fix10.agent19.save_layer_probe.v1"
GENERATOR = "tools/rev/fix10_agent19_save_layer_probe.py"

# Live original captures (shipping original exe, par06 agent-39 live runs),
# pinned by size and sha256.
LIVE_INPUTS = {
    "GameData_live.sav": (2190, "29699fef643e2bcf208cce72b8d7ef33be44cd0794bc84f4a38ba176d4d6dd72"),
    "GameData_live_run2.sav": (2190, "67899788d0fa0522a5b0053e4583b7398bcded1f010cc6a507cba56694d9f80a"),
    "SystemData.sav": (1866, "7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0"),
    "GameUserSettings.ini": (2232, "270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d"),
}

PROBE_SOURCES = [
    "src/runtime/bcs_runtime.cpp",
    "src/save/src/bcs_paths.cpp",
    "src/save/src/bcs_save.cpp",
    "src/save/src/bcs_settings_ini.cpp",
    "src/save/src/gvas.cpp",
    "src/save/src/save_io.cpp",
]
PROBE_HEADERS = [
    "src/runtime/bcs_runtime.h",
    "src/save/include/dg/save/bcs_paths.hpp",
    "src/save/include/dg/save/bcs_save.hpp",
    "src/save/include/dg/save/bcs_settings_ini.hpp",
    "src/save/include/dg/save/error.hpp",
    "src/save/include/dg/save/gvas.hpp",
    "src/save/include/dg/save/save_io.hpp",
]

LINE_RE = re.compile(r"^\[(PASS|FAIL)\] (\S+) : (.*)$")
SUMMARY_RE = re.compile(r"^probe summary: (\d+) PASS, (\d+) FAIL$")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_cxx(explicit: str | None) -> str:
    candidates = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("CXX"):
        candidates.append(os.environ["CXX"])
    candidates.append("C:/mingw64/bin/g++.exe")
    found = shutil.which("g++")
    if found:
        candidates.append(found)
    for c in candidates:
        if c and (pathlib.Path(c).is_file() or shutil.which(c)):
            return c
    raise SystemExit("no C++ compiler found (pass --cxx or set CXX to g++)")


def git_head(tree: pathlib.Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "-C", str(tree), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=30, check=False,
        )
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tree", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2],
                    help="candidate source tree (default: this repo)")
    ap.add_argument("--live-dir", type=pathlib.Path, required=True,
                    help="directory holding the 4 live original captures")
    ap.add_argument("--out-dir", type=pathlib.Path, default=None,
                    help="scratch build directory (default: <temp>/fix10_agent19_save_layer_probe)")
    ap.add_argument("--cxx", default=None, help="g++ executable (default: C:/mingw64/bin/g++.exe or PATH)")
    ap.add_argument("--no-compile", action="store_true", help="reuse an existing probe binary in --out-dir")
    ap.add_argument("--emit", type=pathlib.Path, default=None, help="write deterministic JSON result here")
    ap.add_argument("--check", action="store_true", help="compare fresh JSON against --emit file")
    ap.add_argument("--gate", action="store_true", help="exit 1 when any probe check FAILs")
    args = ap.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[2]
    tree = args.tree.resolve()
    probe_cpp = repo_root / "tools" / "rev" / "fix10_agent19_save_layer_probe.cpp"
    if not probe_cpp.is_file():
        raise SystemExit(f"probe source missing: {probe_cpp}")
    for rel in PROBE_SOURCES + PROBE_HEADERS:
        if not (tree / rel).is_file():
            raise SystemExit(f"candidate tree missing {rel}: {tree}")

    live_inputs = {}
    for name, (size, digest) in LIVE_INPUTS.items():
        p = args.live_dir / name
        if not p.is_file():
            raise SystemExit(f"missing live capture {p}")
        got = sha256_file(p)
        if p.stat().st_size != size or got != digest:
            raise SystemExit(
                f"live capture {name} mismatch: size={p.stat().st_size} sha256={got} "
                f"(expected {size} {digest})"
            )
        live_inputs[name] = {"size": size, "sha256": got}

    tree_files = {}
    for rel in PROBE_SOURCES + PROBE_HEADERS:
        tree_files[rel] = sha256_file(tree / rel)

    out_dir = args.out_dir or (
        pathlib.Path(os.environ.get("TEMP", ".")) / "fix10_agent19_save_layer_probe"
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    exe = out_dir / "fix10_agent19_save_layer_probe.exe"
    tmp_dir = out_dir / "probe_tmp"

    if not args.no_compile:
        cxx = find_cxx(args.cxx)
        cmd = [
            cxx, "-std=c++20", "-O2",
            f"-I{tree / 'src' / 'save' / 'include'}",
            f"-I{tree / 'src' / 'runtime'}",
            f"-I{tree / 'src' / 'gameplay'}",
            f"-I{tree / 'src'}",
            str(probe_cpp),
            *[str(tree / rel) for rel in PROBE_SOURCES],
            "-o", str(exe),
        ]
        comp = subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=False)
        if comp.returncode != 0:
            sys.stderr.write(comp.stdout)
            sys.stderr.write(comp.stderr)
            raise SystemExit(f"probe compile failed ({cxx}, rc={comp.returncode})")
        print(f"compiled probe: {exe} ({exe.stat().st_size} B)")

    if not exe.is_file():
        raise SystemExit(f"probe binary missing (remove --no-compile): {exe}")

    run = subprocess.run(
        [str(exe), str(args.live_dir), str(tree / "src" / "save" / "tests" / "fixtures"), str(tmp_dir)],
        capture_output=True, text=True, timeout=120, check=False,
    )
    checks = []
    summary_pass = summary_fail = None
    for line in run.stdout.splitlines():
        line = line.rstrip("\r")
        m = LINE_RE.match(line)
        if m:
            checks.append({"id": m.group(2), "ok": m.group(1) == "PASS", "detail": m.group(3)})
            continue
        sm = SUMMARY_RE.match(line)
        if sm:
            summary_pass, summary_fail = int(sm.group(1)), int(sm.group(2))

    passed = sum(1 for c in checks if c["ok"])
    failed = len(checks) - passed
    result = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "tree_head": git_head(tree),
        "tree_sources": tree_files,
        "live_inputs": live_inputs,
        "probe_exit_code": run.returncode,
        "checks_total": len(checks),
        "checks_passed": passed,
        "checks_failed": failed,
        "checks": checks,
    }
    for c in checks:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']} : {c['detail']}")
    print(f"fix10 agent19 save-layer probe: {passed}/{len(checks)} checks passed")
    if run.stderr.strip():
        print("probe stderr:", run.stderr.strip())

    if summary_pass is not None and (summary_pass != passed or summary_fail != failed):
        raise SystemExit(
            f"probe summary mismatch: parsed {passed}/{failed} vs summary {summary_pass}/{summary_fail}"
        )
    if summary_pass is None:
        raise SystemExit(f"probe produced no summary line (rc={run.returncode})")

    payload = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.emit is not None:
        out = args.emit if args.emit.is_absolute() else (repo_root / args.emit)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(payload, encoding="utf-8")
        print(f"evidence written: {out}")
    if args.check:
        if args.emit is None:
            raise SystemExit("--check requires --emit FILE")
        out = args.emit if args.emit.is_absolute() else (repo_root / args.emit)
        if not out.is_file():
            raise SystemExit(f"evidence check FAILED: missing {out}")
        fresh = json.loads(payload)
        committed = json.loads(out.read_text(encoding="utf-8"))
        if fresh != committed:
            raise SystemExit(f"evidence check FAILED: {out} differs from fresh run")
        print(f"evidence check OK: {out}")
    if args.gate and failed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
