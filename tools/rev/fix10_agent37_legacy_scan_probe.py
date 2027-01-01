#!/usr/bin/env python3
"""fix10 agent-37 - runtime probe for the recovered legacy save scan.

Runs a built dg_runtime binary against synthetic %LOCALAPPDATA% trees that
mirror the original Windows layout (VA 0x1461b0cf0 semantics: legacy
DrunkenGoddessReflux/*.sav copied into the active PUKEY_GODDESS_SHOT_TRICK
root only when the active root does not exist yet; legacy files left in
place; non-.sav entries ignored; copy failures roll back the active root).

The probe is build-agnostic: run it on the baseline (pre-fix) and fixed
dg_runtime.exe to obtain before/after evidence.

Usage:
  python tools/rev/fix10_agent37_legacy_scan_probe.py \
      --bin <path-to-dg_runtime.exe> \
      --fixture-dir src/save/tests/fixtures \
      --label fixed --out reports/evidence/fix10/agent37/runtime_probe_fixed.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TICKS = "30"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    return sha256_bytes(path.read_bytes())


def tree_listing(root: Path) -> dict[str, dict]:
    out = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            out[rel + "/"] = {"type": "dir"}
        else:
            data = p.read_bytes()
            out[rel] = {"type": "file", "size": len(data), "sha256": sha256_bytes(data)}
    return out


class Scenario:
    def __init__(self, runtime: Path, fixtures: Path, name: str, seed):
        self.name = name
        self.dir = Path(tempfile.mkdtemp(prefix=f"fix10_a37_{name}_"))
        self.local = self.dir / "Local"
        self.local.mkdir(parents=True)
        self.active = Path(os.path.normpath(str(self.local / ".." / "LocalLow" /
                                               "AllianceArts" / "PUKEY_GODDESS_SHOT_TRICK")))
        self.legacy = self.dir / "LocalLow" / "AllianceArts" / "DrunkenGoddessReflux"
        self.ini = self.local / "PUKEY_GODDESS_SHOT_TRICK" / "Saved" / "Config" / "Windows" / "GameUserSettings.ini"
        self.trace = self.dir / "trace.txt"
        self.runtime = runtime
        self.fixtures = fixtures
        self.seed = seed

    def run(self):
        cmd = [str(self.runtime), "--local-app-data", str(self.local),
               "--ticks", TICKS, "--trace", str(self.trace), "--quiet"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        trace_text = self.trace.read_text(encoding="utf-8", errors="replace") if self.trace.is_file() else ""
        return {
            "command": cmd,
            "exit": proc.returncode,
            "stdout": proc.stdout.strip().splitlines()[-3:],
            "stderr": proc.stderr.strip().splitlines()[-3:],
            "trace_sha256": sha256_bytes(trace_text.encode("utf-8")) if trace_text else None,
            "trace_first_state_lines": [ln for ln in trace_text.splitlines()
                                        if ln.startswith("tick=")][:4],
        }

    def snapshot(self, run_info):
        return {
            "name": self.name,
            "run": run_info,
            "active_exists": self.active.is_dir(),
            "active_files": tree_listing(self.active),
            "legacy_files": tree_listing(self.legacy),
            "settings_ini": sha256_file(self.ini),
        }

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def seed_legacy(sc: Scenario):
    sc.legacy.mkdir(parents=True)
    shutil.copyfile(sc.fixtures / "bcs_system_culture.sav", sc.legacy / "SystemData.sav")
    shutil.copyfile(sc.fixtures / "bcs_savegame_default.sav", sc.legacy / "GameData.sav")
    (sc.legacy / "notes.txt").write_bytes(b"not a save\n")
    nested = sc.legacy / "nested.sav"
    nested.mkdir()
    (nested / "inner.sav").write_bytes(b"directory named *.sav must not be copied")


def seed_active(sc: Scenario, system_fixture: str):
    sc.active.mkdir(parents=True)
    shutil.copyfile(sc.fixtures / system_fixture, sc.active / "SystemData.sav")


def run_scenario(runtime: Path, fixtures: Path, name: str, seed):
    sc = Scenario(runtime, fixtures, name, seed)
    seed(sc)
    info = sc.run()
    snap = sc.snapshot(info)
    sc.cleanup()
    return snap


def evaluate(label: str, runtime: Path, fixtures: Path) -> dict:
    seeded_legacy = {
        "SystemData.sav": sha256_file(fixtures / "bcs_system_culture.sav"),
        "GameData.sav": sha256_file(fixtures / "bcs_savegame_default.sav"),
        "notes.txt": sha256_bytes(b"not a save\n"),
    }

    # 1. legacy-only (active root absent): migration must copy *.sav.
    legacy_only = run_scenario(runtime, fixtures, "legacy_only", seed_legacy)
    # 2. control: same two files placed directly in the active root.
    control_active = run_scenario(
        runtime, fixtures, "control_active",
        lambda sc: (sc.active.mkdir(parents=True),
                    shutil.copyfile(fixtures / "bcs_system_culture.sav",
                                    sc.active / "SystemData.sav"),
                    shutil.copyfile(fixtures / "bcs_savegame_default.sav",
                                    sc.active / "GameData.sav")))
    # 3. active exists (different SystemData) + legacy present: scan must skip.
    legacy_and_active = run_scenario(
        runtime, fixtures, "legacy_and_active",
        lambda sc: (seed_active(sc, "bcs_system_default.sav"), seed_legacy(sc)))
    control_active_default = run_scenario(
        runtime, fixtures, "control_active_default",
        lambda sc: seed_active(sc, "bcs_system_default.sav"))
    # 4. fresh control (no legacy, no active) and empty-legacy-dir case.
    fresh_control = run_scenario(runtime, fixtures, "fresh_control", lambda sc: None)
    legacy_empty = run_scenario(runtime, fixtures, "legacy_empty",
                                lambda sc: sc.legacy.mkdir(parents=True))

    expected_game = sha256_file(fixtures / "bcs_savegame_default.sav")
    expected_system_culture = sha256_file(fixtures / "bcs_system_culture.sav")
    expected_system_default = sha256_file(fixtures / "bcs_system_default.sav")

    legacy_active = legacy_only["active_files"]
    legacy_sources = legacy_only["legacy_files"]
    active_active = control_active["active_files"]

    checks = []

    def check(cid, ok, detail):
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    # C1: legacy-only migration copies GameData.sav/SystemData.sav byte-identical.
    check("C1_legacy_only_copies_sav",
          legacy_active.get("GameData.sav", {}).get("sha256") == expected_game and
          legacy_active.get("SystemData.sav", {}).get("sha256") == expected_system_culture,
          {"active_GameData.sav": legacy_active.get("GameData.sav"),
           "active_SystemData.sav": legacy_active.get("SystemData.sav"),
           "expected_game": expected_game, "expected_system": expected_system_culture})

    # C2: non-.sav and directory-not-recursed entries are not copied.
    check("C2_only_top_level_sav_copied",
          "notes.txt" not in legacy_active and
          not any(k.startswith("nested.sav") for k in legacy_active) and
          sorted(k for k in legacy_active if not k.endswith("/")) == ["GameData.sav", "SystemData.sav"],
          {"active_entries": sorted(legacy_active)})

    # C3: legacy sources are untouched (copy, not move/delete).
    check("C3_legacy_sources_untouched",
          legacy_sources.get("SystemData.sav", {}).get("sha256") == seeded_legacy["SystemData.sav"] and
          legacy_sources.get("GameData.sav", {}).get("sha256") == seeded_legacy["GameData.sav"] and
          legacy_sources.get("notes.txt", {}).get("sha256") == seeded_legacy["notes.txt"],
          {"legacy_entries": sorted(legacy_sources)})

    # C4: boot behaves exactly like an install whose saves are already active.
    check("C4_legacy_only_matches_control_active_trace",
          legacy_only["run"]["trace_sha256"] == control_active["run"]["trace_sha256"] and
          legacy_only["run"]["stdout"] == control_active["run"]["stdout"],
          {"legacy_only_trace": legacy_only["run"]["trace_sha256"],
           "control_active_trace": control_active["run"]["trace_sha256"],
           "legacy_only_stdout": legacy_only["run"]["stdout"],
           "control_active_stdout": control_active["run"]["stdout"]})

    # C5: existing active root suppresses the scan (legacy must NOT overwrite).
    la_active = legacy_and_active["active_files"]
    check("C5_active_exists_skips_scan",
          la_active.get("SystemData.sav", {}).get("sha256") == expected_system_default and
          "GameData.sav" not in la_active and
          legacy_and_active["run"]["trace_sha256"] == control_active_default["run"]["trace_sha256"],
          {"active_SystemData.sav": la_active.get("SystemData.sav"),
           "expected_active_system": expected_system_default,
           "active_entries": sorted(la_active),
           "trace": legacy_and_active["run"]["trace_sha256"],
           "control_trace": control_active_default["run"]["trace_sha256"]})

    # C6: legacy_and_active leaves legacy files untouched.
    check("C6_active_exists_legacy_untouched",
          legacy_and_active["legacy_files"].get("SystemData.sav", {}).get("sha256") == expected_system_culture and
          legacy_and_active["legacy_files"].get("GameData.sav", {}).get("sha256") == expected_game,
          {"legacy_entries": sorted(legacy_and_active["legacy_files"])})

    # C7: empty legacy dir -> active root created, runtime result equals fresh boot.
    check("C7_empty_legacy_matches_fresh_boot",
          legacy_empty["active_exists"] and
          legacy_empty["run"]["trace_sha256"] == fresh_control["run"]["trace_sha256"] and
          legacy_empty["active_files"].get("SystemData.sav", {}).get("sha256") ==
          fresh_control["active_files"].get("SystemData.sav", {}).get("sha256"),
          {"legacy_empty_active": legacy_empty["active_files"],
           "fresh_active": fresh_control["active_files"],
           "legacy_empty_trace": legacy_empty["run"]["trace_sha256"],
           "fresh_trace": fresh_control["run"]["trace_sha256"]})

    # Informational deltas for baseline (pre-fix) visibility.
    baseline_active = legacy_active
    result = {
        "label": label,
        "binary": str(runtime),
        "binary_sha256": sha256_file(runtime),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "checks_total": len(checks),
        "verdict": "PASS" if all(c["ok"] for c in checks) else "MISMATCH",
        "checks": checks,
        "scenarios": {
            "legacy_only": legacy_only,
            "control_active": control_active,
            "legacy_and_active": legacy_and_active,
            "control_active_default": control_active_default,
            "fresh_control": fresh_control,
            "legacy_empty": legacy_empty,
        },
        "baseline_observation": {
            "legacy_only_active_entries": sorted(k for k in baseline_active if not k.endswith("/")),
            "legacy_only_trace": legacy_only["run"]["trace_sha256"],
            "control_active_trace": control_active["run"]["trace_sha256"],
        },
    }
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bin", required=True, help="path to dg_runtime.exe")
    ap.add_argument("--fixture-dir", default="src/save/tests/fixtures")
    ap.add_argument("--label", default="fixed")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    runtime = Path(args.bin).resolve()
    fixtures = Path(args.fixture_dir).resolve()
    if not runtime.is_file():
        print(f"error: runtime binary not found: {runtime}", file=sys.stderr)
        return 2
    if not (fixtures / "bcs_system_culture.sav").is_file():
        print(f"error: fixtures not found: {fixtures}", file=sys.stderr)
        return 2

    result = evaluate(args.label, runtime, fixtures)
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    for c in result["checks"]:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['id']}")
    print(f"fix10 agent37 runtime legacy-scan probe ({args.label}): "
          f"{result['checks_passed']}/{result['checks_total']} PASS -> {result['verdict']}")
    print(f"  legacy_only active entries: {result['baseline_observation']['legacy_only_active_entries']}")
    print(f"  legacy_only trace={result['baseline_observation']['legacy_only_trace']} "
          f"control_active trace={result['baseline_observation']['control_active_trace']}")
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
