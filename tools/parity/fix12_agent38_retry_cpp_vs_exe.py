#!/usr/bin/env python3
"""fix12 helper agent-38 round 2: differential conformance of the shipped C++
GetRetryOpenLevelOptions implementations against the original exe.

Why this exists
---------------
* Round 1 (``tools/rev/fix12_agent38_retry_open_level_options_emulation.py``)
  executed the original Shipping exe function ``0x144e65a70`` in Unicorn over
  a 192-row canonical grid and a 1600-row extended edge grid and compared the
  exe output with the Python truth table (0 mismatches, 1600/1600 + 192/192).
* ``tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py`` closes the
  C++-vs-exe gap for 14 scoring groups, but its GROUP_RUNNERS map does NOT
  include ``get_retry_open_level_options`` or ``challenge_check`` (verified:
  ``reports/evidence/fix12/agent43/cpp_probe43_results.json`` mentions neither).
* The committed corpus has only 10 ``get_retry_open_level_options`` vectors and
  the C++ tests exercise a 32-row truth table.  The shipped tree also carries
  TWO independent C++ copies of the F6 contract:
    - ``src/gameplay/scoring_recovered.cpp`` (gameplay/session source of truth;
      driveable via ``dg_p16_agent5_scoring_conformance --vectors``)
    - ``src/scoring_ui/recovered_result_composition.cpp`` (r17 result UI copy;
      driveable via ``dg_fix12_agent38_retry_ui_harness``)

This tool (re)emulates the original exe over both grids and compares the exact
string returned by EACH shipped C++ implementation, row by row, against the
emulated exe output (and records the Python model agreement).  No exe bytes are
stored; only derived outputs, counts and hashes are written to evidence.

Usage:
  python tools/parity/fix12_agent38_retry_cpp_vs_exe.py \
      --gameplay-harness build/tests/gameplay/dg_p16_agent5_scoring_conformance.exe \
      --ui-harness build/bin/dg_fix12_agent38_retry_ui_harness.exe \
      --out reports/evidence/fix12/agent38
Optional: --exe <pinned original exe> (default C:/dgps4-cache/original/...).
Exit code 0 on PASS, 1 on FAIL, 2 on missing dependency / harness.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
EMU_TOOL = (
    REPO_ROOT
    / "tools"
    / "rev"
    / "fix12_agent38_retry_open_level_options_emulation.py"
)
DEFAULT_EXE = (
    "C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/"
    "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
PINNED_EXE_SHA256 = (
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
)
PINNED_EXE_SIZE = 151393064
RUNNER = "get_retry_open_level_options"
PROBE_NAME = "fix12_agent38_retry_cpp_vs_exe"

CANONICAL_GRID = (
    "has_gi(2) x has_subsystem(2) x demo_build(2) x f3f0{0,1,2} x "
    "f1b7{0,1} x f1d4{0,1} x f1b5{0,1}"
)
EXTENDED_GRID = (
    "has_gi=1 x has_subsystem{0,1} x demo_build{0,1} x "
    "f3f0{0,1,2,0x80,0xFF} x f1b7{0,1,0x7F,0x80,0xFF} x "
    "f1d4{0,1,0x80,0xFF} x f1b5{0,1,0x80,0xFF}"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _row_tuple_to_inputs(t: tuple[int, int, int, int, int, int, int]) -> dict:
    """(has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5) -> runner inputs."""
    has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5 = t
    return {
        "has_gi": bool(has_gi),
        "has_subsystem": bool(has_sub),
        "challenge_flag_3f0": int(f3f0),
        "continue_flag_1b7": int(f1b7),
        "flag_1d4": int(f1d4),
        "flag_1b5": int(f1b5),
        "demo_build": bool(demo),
    }


def canonical_entries() -> list[dict]:
    """192-row canonical grid (same enumeration order as round 1)."""
    out = []
    idx = 0
    for has_gi in (0, 1):
        for has_sub in (0, 1):
            for demo in (0, 1):
                for f3f0 in (0, 1, 2):
                    for f1b7 in (0, 1):
                        for f1d4 in (0, 1):
                            for f1b5 in (0, 1):
                                out.append(
                                    {
                                        "id": "canon_%04d" % idx,
                                        "grid": "canonical",
                                        "tuple": (has_gi, has_sub, demo, f3f0,
                                                  f1b7, f1d4, f1b5),
                                        "inputs": _row_tuple_to_inputs(
                                            (has_gi, has_sub, demo, f3f0, f1b7,
                                             f1d4, f1b5)),
                                    }
                                )
                                idx += 1
    return out


def extended_entries() -> list[dict]:
    """1600-row extended edge grid (same enumeration order as round 1)."""
    out = []
    idx = 0
    for has_sub in (0, 1):
        for demo in (0, 1):
            for f3f0 in (0, 1, 2, 0x80, 0xFF):
                for f1b7 in (0, 1, 0x7F, 0x80, 0xFF):
                    for f1d4 in (0, 1, 0x80, 0xFF):
                        for f1b5 in (0, 1, 0x80, 0xFF):
                            t = (1, has_sub, demo, f3f0, f1b7, f1d4, f1b5)
                            out.append(
                                {
                                    "id": "ext_%04d" % idx,
                                    "grid": "extended",
                                    "tuple": t,
                                    "inputs": _row_tuple_to_inputs(t),
                                }
                            )
                            idx += 1
    return out


def build_vector_document(entries: list[dict]) -> dict:
    return {
        "schema": "dgps4.fix12.agent38.retry-grid.v1",
        "vectors": [
            {"id": e["id"], "runner": RUNNER, "inputs": e["inputs"]}
            for e in entries
        ],
    }


def parse_gameplay_stdout(text: str):
    """Parse dg_p16_agent5_scoring_conformance JSONL output.

    Returns (outputs: dict[id -> expected-typed str], errors: dict[id -> msg],
    parse_issues: list[str]).  Anything that is not a string output is kept in
    ``errors`` so a malformed/silent harness can never pass as a match.
    """
    outputs: dict[str, object] = {}
    errors: dict[str, str] = {}
    parse_issues: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception as exc:  # noqa: BLE001
            parse_issues.append("line %d: JSON error %s" % (lineno, exc))
            continue
        if not isinstance(rec, dict):
            parse_issues.append("line %d: record is not an object" % lineno)
            continue
        rid = rec.get("id")
        if not isinstance(rid, str) or not rid:
            parse_issues.append("line %d: missing string id" % lineno)
            continue
        if rid in outputs or rid in errors:
            parse_issues.append("line %d: duplicate id %s" % (lineno, rid))
            continue
        if "error" in rec:
            errors[rid] = str(rec["error"])
        elif "output" in rec:
            outputs[rid] = rec["output"]
        else:
            errors[rid] = "record has neither output nor error"
    return outputs, errors, parse_issues


def parse_ui_stdout(text: str):
    """Parse the stdin-driven scoring_ui harness TSV output.

    Returns (outputs: dict[id -> str], errors: dict[id -> msg],
    parse_issues: list[str]).
    """
    outputs: dict[str, str] = {}
    errors: dict[str, str] = {}
    parse_issues: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if line == "":
            continue
        if "\t" not in line:
            parse_issues.append("line %d: missing tab separator" % lineno)
            continue
        rid, value = line.split("\t", 1)
        if not rid:
            parse_issues.append("line %d: empty id" % lineno)
            continue
        if rid in outputs or rid in errors:
            parse_issues.append("line %d: duplicate id %s" % (lineno, rid))
            continue
        outputs[rid] = value
    return outputs, errors, parse_issues


def evaluate_rows(
    rows: list[dict],
    gameplay_outputs: dict,
    gameplay_errors: dict,
    ui_outputs: dict,
    ui_errors: dict,
    max_samples: int = 10,
) -> dict:
    """Compare per-row emulated exe output against both C++ implementations.

    ``rows`` entries need keys: id, grid, observed (exe string), expected
    (python model string), inputs.  Pure function (no exe/harness needed).
    """
    grids = {}
    for g in ("canonical", "extended"):
        grids[g] = {
            "rows": 0,
            "gameplay_mismatches": 0,
            "scoring_ui_mismatches": 0,
            "exe_vs_python_model_mismatches": 0,
            "counts_by_result": {},
        }
    total_mismatch = 0
    samples: list[dict] = []
    for row in rows:
        rid = row["id"]
        grid = row["grid"]
        gstat = grids[grid]
        exe = row["observed"]
        gstat["rows"] += 1
        counts = gstat["counts_by_result"]
        counts[exe] = counts.get(exe, 0) + 1

        g_ok = (rid not in gameplay_errors) and (rid in gameplay_outputs)
        gp = gameplay_outputs.get(rid) if g_ok else None
        if not (isinstance(gp, str) and gp == exe):
            g_ok = False

        u_ok = (rid not in ui_errors) and (rid in ui_outputs)
        u = ui_outputs.get(rid) if u_ok else None
        if not (isinstance(u, str) and u == exe):
            u_ok = False

        m_ok = row.get("expected") == exe

        if not g_ok:
            gstat["gameplay_mismatches"] += 1
        if not u_ok:
            gstat["scoring_ui_mismatches"] += 1
        if not m_ok:
            gstat["exe_vs_python_model_mismatches"] += 1
        if not (g_ok and u_ok and m_ok):
            total_mismatch += 1
            if len(samples) < max_samples:
                samples.append(
                    {
                        "id": rid,
                        "grid": grid,
                        "inputs": row["inputs"],
                        "exe_emulated": exe,
                        "python_model": row.get("expected"),
                        "gameplay_cpp": gp if g_ok else gameplay_errors.get(
                            rid, gp),
                        "scoring_ui_cpp": u if u_ok else ui_errors.get(rid, u),
                    }
                )
    for gstat in grids.values():
        gstat["counts_by_result"] = dict(
            sorted(gstat["counts_by_result"].items()))
    return {
        "grids": grids,
        "totals": {
            "rows": len(rows),
            "gameplay_mismatches": sum(
                g["gameplay_mismatches"] for g in grids.values()),
            "scoring_ui_mismatches": sum(
                g["scoring_ui_mismatches"] for g in grids.values()),
            "exe_vs_python_model_mismatches": sum(
                g["exe_vs_python_model_mismatches"] for g in grids.values()),
            "rows_with_any_mismatch": total_mismatch,
        },
        "mismatch_samples": samples,
    }


def load_emulator_module():
    spec = importlib.util.spec_from_file_location(
        "fix12_agent38_retry_exe_emu", EMU_TOOL)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load emulator module: %s" % EMU_TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_gameplay_harness(harness: Path, vectors_path: Path):
    proc = subprocess.run(
        [str(harness), "--vectors", str(vectors_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    outputs, errors, issues = parse_gameplay_stdout(proc.stdout)
    return proc, outputs, errors, issues


def run_ui_harness(harness: Path, entries: list[dict]):
    lines = []
    for e in entries:
        has_gi, has_sub, demo, f3f0, f1b7, f1d4, f1b5 = e["tuple"]
        lines.append(
            "%s %d %d %d %d %d %d %d"
            % (e["id"], has_gi, has_sub, f3f0, f1b7, f1d4, f1b5, demo)
        )
    stdin_text = "\n".join(lines) + "\n"
    proc = subprocess.run(
        [str(harness)],
        input=stdin_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    outputs, errors, issues = parse_ui_stdout(proc.stdout)
    return proc, outputs, errors, issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--gameplay-harness", required=True)
    ap.add_argument("--ui-harness", required=True)
    ap.add_argument("--out", default=str(
        REPO_ROOT / "reports" / "evidence" / "fix12" / "agent38"))
    args = ap.parse_args(argv)

    exe = Path(args.exe)
    gameplay_harness = Path(args.gameplay_harness)
    ui_harness = Path(args.ui_harness)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []

    def emit(msg: str) -> None:
        print(msg)
        lines.append(msg)

    if not exe.exists():
        print("missing original exe: %s" % exe)
        return 2
    for label, hp in (("gameplay", gameplay_harness), ("scoring_ui", ui_harness)):
        if not hp.exists():
            print("missing %s harness: %s" % (label, hp))
            return 2

    t0 = time.time()
    exe_bytes = exe.read_bytes()
    exe_sha = sha256_bytes(exe_bytes)
    pin_ok = (len(exe_bytes) == PINNED_EXE_SIZE
              and exe_sha == PINNED_EXE_SHA256)
    emit("exe %s size %d sha256 %s pin_ok %s"
         % (exe, len(exe_bytes), exe_sha, pin_ok))
    if not pin_ok:
        emit("PIN MISMATCH: refusing to emit evidence")
        return 2

    try:
        import unicorn  # noqa: F401
    except ImportError as exc:
        print("MISSING DEPENDENCY: unicorn (%s)" % exc)
        return 2
    emu_mod = load_emulator_module()
    pe = emu_mod.PE(exe)
    emu = emu_mod.Emu(pe, unicorn)

    entries = canonical_entries() + extended_entries()
    rows: list[dict] = []
    oracle_row_errors = 0
    for e in entries:
        t = e["tuple"]
        r = emu_mod.collect_row(emu, t[0], t[1], t[2], t[3], t[4], t[5], t[6])
        if r.get("errors"):
            oracle_row_errors += 1
        row = dict(r)
        row["id"] = e["id"]
        row["grid"] = e["grid"]
        row["inputs"] = e["inputs"]
        rows.append(row)
    t_emu = time.time()
    emit("grid rows canonical %d extended %d total %d oracle_row_errors %d"
         % (sum(1 for r in rows if r["grid"] == "canonical"),
            sum(1 for r in rows if r["grid"] == "extended"), len(rows),
            oracle_row_errors))

    doc = build_vector_document(entries)
    vectors_bytes = (json.dumps(doc, sort_keys=True, separators=(",", ":"))
                     + "\n").encode("utf-8")
    vectors_sha = sha256_bytes(vectors_bytes)

    with tempfile.TemporaryDirectory(prefix="a38_retry_grid_") as td:
        vectors_path = Path(td) / "retry_grid_vectors.json"
        vectors_path.write_bytes(vectors_bytes)
        gp_proc, gp_out, gp_err, gp_issues = run_gameplay_harness(
            gameplay_harness, vectors_path)
    ui_proc, ui_out, ui_err, ui_issues = run_ui_harness(ui_harness, entries)
    t_harness = time.time()

    gp_sha = sha256_file(gameplay_harness)
    ui_sha = sha256_file(ui_harness)
    emit("gameplay harness %s sha256 %s rc %d emitted %d parse_issues %d"
         % (gameplay_harness.name, gp_sha, gp_proc.returncode,
            len(gp_out) + len(gp_err), len(gp_issues)))
    emit("scoring_ui harness %s sha256 %s rc %d emitted %d parse_issues %d"
         % (ui_harness.name, ui_sha, ui_proc.returncode,
            len(ui_out) + len(ui_err), len(ui_issues)))
    if gp_proc.stderr.strip():
        emit("gameplay stderr: %s" % gp_proc.stderr.strip()[:400])
    if ui_proc.stderr.strip():
        emit("scoring_ui stderr: %s" % ui_proc.stderr.strip()[:400])

    result = evaluate_rows(rows, gp_out, gp_err, ui_out, ui_err)
    for g in ("canonical", "extended"):
        gs = result["grids"][g]
        emit("%s rows %d gameplay_mismatches %d scoring_ui_mismatches %d "
             "exe_vs_python_model_mismatches %d counts %s"
             % (g, gs["rows"], gs["gameplay_mismatches"],
                gs["scoring_ui_mismatches"],
                gs["exe_vs_python_model_mismatches"],
                json.dumps(gs["counts_by_result"], sort_keys=True)))
    emit("totals %s" % json.dumps(result["totals"], sort_keys=True))
    for s in result["mismatch_samples"]:
        emit("mismatch %s" % json.dumps(s, sort_keys=True))

    checks = {
        "pin_ok": pin_ok,
        "oracle_row_errors": oracle_row_errors,
        "gameplay_harness_rc": gp_proc.returncode,
        "gameplay_harness_emitted": len(gp_out) + len(gp_err),
        "gameplay_parse_issues": len(gp_issues),
        "scoring_ui_harness_rc": ui_proc.returncode,
        "scoring_ui_harness_emitted": len(ui_out) + len(ui_err),
        "scoring_ui_parse_issues": len(ui_issues),
        "gameplay_mismatches": result["totals"]["gameplay_mismatches"],
        "scoring_ui_mismatches": result["totals"]["scoring_ui_mismatches"],
        "exe_vs_python_model_mismatches": result["totals"][
            "exe_vs_python_model_mismatches"],
        "rows": result["totals"]["rows"],
    }
    verdict = "PASS" if (
        pin_ok
        and oracle_row_errors == 0
        and gp_proc.returncode == 0
        and len(gp_out) + len(gp_err) == len(rows)
        and not gp_issues
        and ui_proc.returncode == 0
        and len(ui_out) + len(ui_err) == len(rows)
        and not ui_issues
        and result["totals"]["gameplay_mismatches"] == 0
        and result["totals"]["scoring_ui_mismatches"] == 0
        and result["totals"]["exe_vs_python_model_mismatches"] == 0
        and result["totals"]["rows_with_any_mismatch"] == 0
    ) else "FAIL"
    elapsed = time.time() - t0
    emit("elapsed emulation %.2fs harnesses %.2fs total %.2fs"
         % (t_emu - t0, t_harness - t_emu, elapsed))
    emit("verdict %s evidence %s"
         % (verdict, outdir / "retry_cpp_vs_exe.json"))

    evidence = {
        "probe": PROBE_NAME,
        "verdict": verdict,
        "exe": {
            "path": str(exe),
            "size": len(exe_bytes),
            "sha256": exe_sha,
            "pin_ok": pin_ok,
            "image_base": hex(pe.image_base),
        },
        "oracle": {
            "tool": "tools/rev/fix12_agent38_retry_open_level_options_emulation.py",
            "function_va": hex(emu_mod.IMPL),
            "method": "Unicorn emulation of original Shipping exe bytes",
            "unicorn_version": getattr(unicorn, "__version__", "unknown"),
        },
        "candidate_harnesses": {
            "gameplay": {
                "path": str(gameplay_harness),
                "sha256": gp_sha,
                "runner": RUNNER,
                "mode": "dg_p16_agent5_scoring_conformance --vectors",
                "returncode": gp_proc.returncode,
                "emitted": len(gp_out) + len(gp_err),
                "parse_issues": gp_issues,
            },
            "scoring_ui": {
                "path": str(ui_harness),
                "sha256": ui_sha,
                "runner": RUNNER,
                "mode": "stdin rows -> id<TAB>result",
                "returncode": ui_proc.returncode,
                "emitted": len(ui_out) + len(ui_err),
                "parse_issues": ui_issues,
            },
        },
        "grid_vectors": {
            "canonical_rows": sum(1 for e in entries
                                  if e["grid"] == "canonical"),
            "extended_rows": sum(1 for e in entries
                                 if e["grid"] == "extended"),
            "total_rows": len(entries),
            "vectors_json_sha256": vectors_sha,
        },
        "grids": {
            "canonical": dict(result["grids"]["canonical"],
                              grid=CANONICAL_GRID),
            "extended": dict(result["grids"]["extended"], grid=EXTENDED_GRID),
        },
        "totals": result["totals"],
        "mismatch_samples": result["mismatch_samples"],
        "checks": checks,
        "elapsed_seconds": {
            "emulation": round(t_emu - t0, 3),
            "harnesses": round(t_harness - t_emu, 3),
            "total": round(elapsed, 3),
        },
    }
    outfile = outdir / "retry_cpp_vs_exe.json"
    outfile.write_text(json.dumps(evidence, indent=1, sort_keys=False) + "\n",
                       encoding="utf-8")
    (outdir / "retry_cpp_vs_exe_stdout.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
