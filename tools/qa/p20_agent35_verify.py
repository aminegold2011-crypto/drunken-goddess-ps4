#!/usr/bin/env python3
"""Independent p20 host-playthrough verification (agent-35 helper audit).

Runs the host dg_runtime binary through a deterministic scripted boot ->
language -> title -> gameplay -> pause -> settings -> back flow, checks
run-to-run determinism, validates the produced JSONL trace with both parity
contracts in-tree, checks the p14 parity gate with and without originals, and
probes persistence by resuming from the generated save directory.  It also
records static source facts showing which playthrough stages are actually
wired into the app shell vs. the clean-room app state cards.

This script is a measurement/audit tool, not a product acceptance gate: it
exits 0 when every measurement completed and 2 when the measured product
still fails the p20 acceptance conditions (while still writing the JSON).

Usage:
  python tools/qa/p20_agent35_verify.py --runtime build/bin/dg_runtime.exe \
      --repo-root . --out analysis/parity/p20_agent35_verification.json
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
import tempfile
from pathlib import Path

FLOW_SCRIPT_LINES = [
    "# agent-35 full-flow probe: boot -> language -> title -> newgame -> gameplay -> pause -> settings -> back",
    "idle 40",
    "press Enter",
    "idle 40",
    "press Enter",
    "idle 4",
    "press Enter",
    "idle 4",
    "press Enter",
    "idle 6",
    "press Escape",
    "idle 4",
    "press Down",
    "idle 4",
    "press Enter",
    "idle 4",
    "press Down",
    "idle 4",
    "press Enter",
    "idle 4",
    "press Escape",
    "idle 4",
]

REQUIRED_STAGES = [
    ("boot", "present in trace (boot_checks/loading/boot_notice/boot_logo/language_select)"),
    ("title", "present in trace"),
    ("bar_round", "missing: gameplay state is a clean-room card, no round/board/search state"),
    ("search", "missing: search runtime/state not wired into dg_runtime_app"),
    ("result", "missing: no result/level screen state wired"),
    ("pause", "partial: clean-room 3-item card (RESUME/SETTINGS/QUIT), not recovered UI"),
    ("settings", "partial: clean-room audio-tone toggle, not recovered tabs/settings persistence"),
    ("save_load", "partial: boot SystemData.sav + INI only; no GameData.sav gameplay save/load"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd, cwd: Path, timeout: int = 180):
    proc = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return {
        "cmd": [str(c) for c in cmd],
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def parse_jsonl(path: Path):
    records = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def summarize_jsonl(records):
    by_type = {}
    for rec in records:
        t = rec.get("type", "<none>")
        by_type[t] = by_type.get(t, 0) + 1
    transitions = [
        {
            "tick": rec.get("tick"),
            "kind": rec.get("kind"),
            "state": rec.get("state"),
            "top": rec.get("top"),
            "stack": rec.get("stack"),
            "replaced": rec.get("replaced"),
        }
        for rec in records
        if rec.get("type") == "state_transition"
    ]
    summary = next((r for r in records if r.get("type") == "summary"), {})
    header = next((r for r in records if r.get("type") == "header"), {})
    screens = sorted({r.get("screen") for r in records if r.get("type") == "screen"})
    return {
        "record_counts": by_type,
        "records_total": len(records),
        "header": header,
        "screens": screens,
        "transitions": transitions,
        "top_sequence": [t["top"] for t in transitions if t.get("top")],
        "summary": summary,
    }


def trace_state_tick_counts(path: Path):
    counts = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("tick="):
            continue
        m = re.search(r"\bstate=(\S+)", line)
        if m:
            counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    return counts


def save_dir_files(path: Path):
    out = []
    if path.is_dir():
        for p in sorted(x for x in path.rglob("*") if x.is_file()):
            out.append(
                {
                    "name": p.relative_to(path).as_posix(),
                    "bytes": p.stat().st_size,
                    "sha256": sha256_file(p),
                }
            )
    return out


def static_audit(repo: Path):
    app_scene = (repo / "src/runtime/app_scene.cpp").read_text(encoding="utf-8", errors="replace")
    app_scene_h = (repo / "src/runtime/app_scene.h").read_text(encoding="utf-8", errors="replace")
    app_scene_h_norm = re.sub(r"\s+", " ", app_scene_h.replace("//", " ")).strip().lower()
    runtime_app = (repo / "src/runtime/runtime_app.cpp").read_text(encoding="utf-8", errors="replace")
    runtime_cmake = (repo / "src/runtime/CMakeLists.txt").read_text(encoding="utf-8", errors="replace")
    runtime_sources = "\n".join(
        p.read_text(encoding="utf-8", errors="replace")
        for p in sorted((repo / "src/runtime").glob("*.cpp"))
    )
    runtime_sources += "\n" + "\n".join(
        p.read_text(encoding="utf-8", errors="replace")
        for p in sorted((repo / "src/runtime").glob("*.h"))
    )
    factories = sorted(set(re.findall(r"\bmake_[a-z0-9_]+_state\b", app_scene + runtime_app)))
    return {
        "app_scene_clean_room_comment": "deliberately small clean room states" in app_scene_h_norm,
        "app_scene_bitmap_fallback_comment": "bitmap fallback font" in app_scene_h,
        "app_scene_clean_room_score_increment": "shared_->score += 10" in app_scene,
        "app_scene_clean_room_pause_items": all(x in app_scene for x in ('"RESUME"', '"SETTINGS"', '"QUIT"')),
        "app_scene_clean_room_settings_toggle": "AUDIO UI TONE:" in app_scene,
        "state_factories_defined": factories,
        "state_factories_called_in_runtime_app": sorted(
            set(re.findall(r"\bmake_[a-z0-9_]+_state\b", runtime_app))
        ),
        "runtime_sources_tokens": {
            "search_runtime": "search_runtime" in runtime_sources,
            "SearchRuntime": "SearchRuntime" in runtime_sources,
            "make_search_state": "make_search_state" in runtime_sources,
            "result_state": any(t in runtime_sources for t in ("make_result_state", "ResultState", "result_state")),
            "main_game_session": any(t in runtime_sources for t in ("MainGameSession", "main_game_session")),
            "ui_flow_runtime": "ui_flow_runtime" in runtime_sources,
            "gameplay_save_writer": any(
                t in (app_scene + "\n" + runtime_app)
                for t in ("save_game", "write_game_data", "GameData")
            ),
        },
        "runtime_cmake_deps": sorted(
            set(re.findall(r"dg_[a-z0-9_]+", runtime_cmake.split("set(_dg_runtime_app_deps", 1)[-1].split(")", 1)[0]))
        ),
        "runtime_cmake_has_main_game_session": "main_game_session" in runtime_cmake,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runtime", required=True, help="path to host dg_runtime executable")
    ap.add_argument("--repo-root", default=".", help="repository root")
    ap.add_argument("--out", default="", help="write JSON evidence to this path")
    ap.add_argument("--work-dir", default="", help="optional working directory (default: temp dir)")
    ap.add_argument("--ticks", type=int, default=150)
    ap.add_argument("--resume-ticks", type=int, default=60)
    ap.add_argument("--skip-gate", action="store_true")
    args = ap.parse_args()

    repo = Path(args.repo_root).resolve()
    runtime = Path(args.runtime).resolve()
    if not runtime.is_file():
        print(f"runtime not found: {runtime}", file=sys.stderr)
        return 1

    work = Path(args.work_dir).resolve() if args.work_dir else Path(tempfile.mkdtemp(prefix="p20_agent35_"))
    work.mkdir(parents=True, exist_ok=True)

    script_path = work / "full_flow.script"
    script_bytes = ("\n".join(FLOW_SCRIPT_LINES) + "\n").encode("ascii")
    script_path.write_bytes(script_bytes)

    evidence = {
        "schema": "dgps4.p20_agent35_verification/1",
        "agent": "agent-35",
        "role": "review/verify helper p20",
        "repo_head": run(["git", "rev-parse", "HEAD"], repo)["stdout"].strip(),
        "repo_head_oneline": run(["git", "log", "-1", "--oneline"], repo)["stdout"].strip(),
        "runtime": {
            "path": str(runtime),
            "bytes": runtime.stat().st_size,
            "sha256": sha256_file(runtime),
        },
        "input_script": {
            "path": str(script_path),
            "bytes": len(script_bytes),
            "sha256": hashlib.sha256(script_bytes).hexdigest(),
            "lines": FLOW_SCRIPT_LINES,
        },
        "runs": {},
        "resume": {},
        "trace_contracts": {},
        "parity_gate": {},
        "static_audit": static_audit(repo),
        "stage_assessment": [
            {"stage": stage, "status": status} for stage, status in REQUIRED_STAGES
        ],
    }

    for idx in (1, 2):
        save_dir = work / f"save_run{idx}"
        if save_dir.exists():
            shutil.rmtree(save_dir)
        out_prefix = work / f"run{idx}"
        cmd = [
            runtime,
            "--ticks", str(args.ticks),
            "--script", script_path,
            "--jsonl-trace", str(out_prefix) + ".jsonl",
            "--trace", str(out_prefix) + ".trace",
            "--golden", str(out_prefix) + ".golden",
            "--save-dir", save_dir,
            "--data-root", repo,
            "--no-telemetry",
            "--log-level", "off",
        ]
        proc = run(cmd, repo)
        run_info = {
            "returncode": proc["returncode"],
            "stdout": proc["stdout"].strip(),
            "stderr": proc["stderr"].strip(),
            "files": {
                ext: {
                    "bytes": (out_prefix.with_suffix("." + ext)).stat().st_size
                    if out_prefix.with_suffix("." + ext).exists() else 0,
                    "sha256": sha256_file(out_prefix.with_suffix("." + ext))
                    if out_prefix.with_suffix("." + ext).exists() else "",
                }
                for ext in ("jsonl", "trace", "golden")
            },
            "save_dir_files": save_dir_files(save_dir),
        }
        if out_prefix.with_suffix(".jsonl").exists():
            parsed = summarize_jsonl(parse_jsonl(out_prefix.with_suffix(".jsonl")))
            run_info.update(
                {
                    "record_counts": parsed["record_counts"],
                    "records_total": parsed["records_total"],
                    "header": parsed["header"],
                    "screens": parsed["screens"],
                    "top_sequence": parsed["top_sequence"],
                    "transitions": parsed["transitions"],
                    "summary": parsed["summary"],
                }
            )
        if out_prefix.with_suffix(".trace").exists():
            run_info["trace_state_tick_counts"] = trace_state_tick_counts(out_prefix.with_suffix(".trace"))
        evidence["runs"][f"run{idx}"] = run_info

    r1 = evidence["runs"].get("run1", {})
    r2 = evidence["runs"].get("run2", {})
    deterministic = bool(
        r1.get("returncode") == 0
        and r2.get("returncode") == 0
        and all(
            r1.get("files", {}).get(ext, {}).get("sha256")
            == r2.get("files", {}).get(ext, {}).get("sha256")
            and r1.get("files", {}).get(ext, {}).get("sha256")
            for ext in ("jsonl", "trace", "golden")
        )
    )
    evidence["deterministic_two_fresh_runs"] = deterministic

    # Trace contract checks: p51 raw JSONL contract vs p14 canonical golden schema.
    run1_jsonl = work / "run1.jsonl"
    if run1_jsonl.exists():
        p51 = run(
            [sys.executable, repo / "tools/parity/trace_contract.py", run1_jsonl],
            repo,
        )
        p14 = run(
            [sys.executable, repo / "tools/parity/run_parity.py", "validate", "--trace", run1_jsonl],
            repo,
        )
        evidence["trace_contracts"] = {
            "p51_trace_contract": {
                "cmd": p51["cmd"],
                "returncode": p51["returncode"],
                "stdout": p51["stdout"].strip()[:2000],
                "stderr": p51["stderr"].strip()[:1000],
            },
            "p14_run_parity_validate": {
                "cmd": p14["cmd"],
                "returncode": p14["returncode"],
                "stdout": p14["stdout"].strip()[:500],
                "stderr": p14["stderr"].strip()[:500],
            },
        }

    # p14 parity gate: default (synthetic-only manifest) and --require-original.
    if not args.skip_gate:
        gate_report = work / "gate_report.json"
        gate_cmd = [
            sys.executable,
            repo / "tools/parity/run_parity.py",
            "gate",
            "--manifest", repo / "tools/parity/goldens/manifest.json",
            "--host-binary", runtime,
            "--host-smoke",
            "--report", gate_report,
            "--json",
        ]
        gate = run(gate_cmd, repo)
        gate_parsed = None
        if gate_report.exists():
            try:
                gate_parsed = json.loads(gate_report.read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                gate_parsed = {"parse_error": str(exc)}
        if gate_parsed is None and gate["stdout"].strip():
            try:
                gate_parsed = json.loads(gate["stdout"])
            except Exception:
                gate_parsed = None
        # Same gate invocation without --report, plus --require-original.
        req_cmd = [
            sys.executable,
            repo / "tools/parity/run_parity.py",
            "gate",
            "--manifest", repo / "tools/parity/goldens/manifest.json",
            "--host-binary", runtime,
            "--host-smoke",
            "--require-original",
            "--json",
        ]
        req = run(req_cmd, repo)
        req_parsed = None
        if req["stdout"].strip():
            try:
                req_parsed = json.loads(req["stdout"])
            except Exception:
                req_parsed = None
        evidence["parity_gate"] = {
            "default_cmd": gate_cmd,
            "default_returncode": gate["returncode"],
            "default": gate_parsed,
            "require_original_cmd": req_cmd,
            "require_original_returncode": req["returncode"],
            "require_original": req_parsed,
            "require_original_stdout": req["stdout"].strip()[:1000],
            "require_original_stderr": req["stderr"].strip()[:500],
        }

    # Persistence resume probe using the save dir created by run 1.
    save_run1 = work / "save_run1"
    if save_run1.is_dir():
        resume_jsonl = work / "resume.jsonl"
        resume_trace = work / "resume.trace"
        resume_cmd = [
            runtime,
            "--ticks", str(args.resume_ticks),
            "--jsonl-trace", resume_jsonl,
            "--trace", resume_trace,
            "--save-dir", save_run1,
            "--data-root", repo,
            "--no-telemetry",
            "--log-level", "off",
        ]
        resume = run(resume_cmd, repo)
        resume_info = {
            "returncode": resume["returncode"],
            "stdout": resume["stdout"].strip(),
            "stderr": resume["stderr"].strip(),
            "save_dir_files_after": save_dir_files(save_run1),
        }
        if resume_jsonl.exists():
            parsed = summarize_jsonl(parse_jsonl(resume_jsonl))
            resume_info.update(
                {
                    "top_sequence": parsed["top_sequence"],
                    "transitions": parsed["transitions"],
                    "screens": parsed["screens"],
                    "summary": parsed["summary"],
                }
            )
        evidence["resume"]["run"] = resume_info

    # Acceptance blockers measured from the data above.
    blockers = []
    if not deterministic:
        blockers.append("two_fresh_runs_not_byte_identical")
    obs_screens = set(r1.get("screens", []))
    if "search" not in obs_screens and "search" not in " ".join(r1.get("top_sequence", [])):
        blockers.append("no_search_stage_in_host_trace")
    if not any(
        ("result" in s.lower() or "level" in s.lower())
        for s in obs_screens
    ):
        blockers.append("no_result_stage_in_host_trace")
    static = evidence["static_audit"]
    if static["app_scene_clean_room_score_increment"]:
        blockers.append("gameplay_state_is_clean_room_score_increment_not_bar_round")
    if not static["runtime_sources_tokens"]["search_runtime"] and not static["runtime_sources_tokens"]["make_search_state"]:
        blockers.append("search_runtime_not_wired_into_runtime_app")
    if not static["runtime_sources_tokens"]["main_game_session"]:
        blockers.append("main_game_session_not_wired_into_runtime_app")
    if not static["runtime_sources_tokens"]["gameplay_save_writer"]:
        blockers.append("no_gameplay_save_writer_in_runtime_app")
    save_names = {f["name"] for f in r1.get("save_dir_files", [])}
    if "SystemData.sav" not in save_names:
        blockers.append("system_save_not_confirmed")
    if "GameData.sav" not in save_names:
        blockers.append("no_gamedata_sav_after_playthrough")
    tc = evidence["trace_contracts"]
    if tc.get("p51_trace_contract", {}).get("returncode") != 0:
        blockers.append("p51_trace_contract_failed")
    if tc.get("p14_run_parity_validate", {}).get("returncode") != 0:
        blockers.append("raw_jsonl_rejected_by_p14_schema")
    gate = evidence.get("parity_gate", {})
    if gate:
        if gate.get("default_returncode") != 0:
            blockers.append("p14_gate_default_failed")
        if gate.get("require_original_returncode") != 0:
            blockers.append("p14_gate_require_original_failed_zero_originals")

    evidence["blockers"] = blockers
    evidence["acceptance_verdict"] = "BLOCKED" if blockers else "PASS"
    evidence["work_dir"] = str(work)
    evidence["generated_utc"] = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')"],
        capture_output=True,
        text=True,
    ).stdout.strip()

    text = json.dumps(evidence, indent=2, ensure_ascii=False, default=str) + "\n"
    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = repo / out_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"evidence written: {out_path}")
    else:
        print(text)

    print(json.dumps({
        "deterministic_two_fresh_runs": deterministic,
        "top_sequence": r1.get("top_sequence"),
        "trace_contracts": {
            "p51": tc.get("p51_trace_contract", {}).get("returncode"),
            "p14_validate": tc.get("p14_run_parity_validate", {}).get("returncode"),
        },
        "gate": {
            "default": gate.get("default_returncode"),
            "require_original": gate.get("require_original_returncode"),
        },
        "blockers": blockers,
        "acceptance_verdict": evidence["acceptance_verdict"],
    }, indent=2))
    return 0 if not blockers else 2


if __name__ == "__main__":
    raise SystemExit(main())
