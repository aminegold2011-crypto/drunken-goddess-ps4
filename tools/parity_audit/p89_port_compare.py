#!/usr/bin/env python3
"""p89 owner audit: port dg_runtime replays vs real original goldens.

Generates deterministic, audit-only ``dg-runtime`` replay specs (driven by the
curated keyboard inputs of the original goldens p49.boot_title and
p02.full_flow), executes them through ``tools/parity/run_parity.py replay``,
diffs each resulting port ``dg-parity-trace-v1`` trace against all three
source=original goldens using the p14 diff engine (exact and runtime
profiles), performs explicit semantic sequence comparisons, and writes
``analysis/parity/p89_port_vs_original.json``.

These port replays are NOT added to the golden manifest and are NOT gate
entries: source=port traces cannot pass original reference-only goldens today.
The report records the real parity gap instead of hiding it.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

REPLAY_SCHEMA = "dg-parity-replay-v1"
REPLAY_DEFS = (
    {
        "original_id": "p49.boot_title",
        "id": "p89.port.p49_boot_title",
        "scenario": "p89_port_p49_boot_title",
        "ticks": 102399,
        "file": "p89.port.p49_boot_title.replay.json",
        "trace": "p89.port.p49_boot_title.jsonl",
        "screens": ["boot", "title", "gameplay"],
        "description": (
            "p89 audit-only port replay probe: dg_runtime host driven by the curated keyboard input "
            "ticks of original golden p49.boot_title (ENTER@43536, SPACE@98124), 102399 ticks at "
            "tick_rate=1000, null render backend. NOT a gate golden; header source=port."
        ),
    },
    {
        "original_id": "p02.full_flow",
        "id": "p89.port.p02_full_flow",
        "scenario": "p89_port_p02_full_flow",
        "ticks": 300000,
        "file": "p89.port.p02_full_flow.replay.json",
        "trace": "p89.port.p02_full_flow.jsonl",
        "screens": ["boot", "title", "gameplay"],
        "description": (
            "p89 audit-only port replay probe: dg_runtime host driven by the first two curated "
            "keyboard inputs of original golden p02.full_flow (ENTER@136524, ENTER@138695), truncated "
            "to 300000 ticks (runner cap 1000000 ticks vs original capture 3532767 ms), null render "
            "backend. NOT a gate golden; header source=port."
        ),
    },
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_trace(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_script(original_records: List[Dict[str, Any]], ticks_limit: int) -> List[str]:
    lines: List[str] = []
    pos = 0
    for rec in original_records:
        if rec.get("type") != "input" or rec.get("device") != "keyboard":
            continue
        if rec.get("state") not in ("press", "hold"):
            continue
        tick = int(rec["tick"])
        if tick >= ticks_limit:
            break
        if tick < pos:
            raise SystemExit(f"overlapping input tick {tick} < {pos}")
        if tick > pos:
            lines.append(f"idle {tick - pos}")
        lines.append(f"keys {str(rec['key']).lower()}")
        pos = tick + 1
        lines.append("keys none")
        pos += 1
    if ticks_limit > pos:
        lines.append(f"idle {ticks_limit - pos}")
    return lines


def build_replay_spec(defn: Dict[str, Any], originals: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    records = originals[defn["original_id"]]
    return {
        "schema": REPLAY_SCHEMA,
        "id": defn["id"],
        "scenario": defn["scenario"],
        "producer": "dg-runtime",
        "tick_rate": 1000,
        "ticks": defn["ticks"],
        "screens": defn["screens"],
        "description": defn["description"],
        "script_lines": build_script(records, defn["ticks"]),
        "extra_args": ["--backend=null"],
        "width": 160,
        "height": 90,
        "timeout_s": 120,
    }


def run_cmd(cmd: List[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def state_screens(records: List[Dict[str, Any]]) -> List[str]:
    return [r["screen"] for r in records if r.get("type") == "state" and "screen" in r]


def input_keys(records: List[Dict[str, Any]]) -> List[str]:
    return [
        str(r.get("key", "")).upper()
        for r in records
        if r.get("type") == "input" and r.get("device") == "keyboard"
    ]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--host-binary", default="build-p89/bin/dg_runtime.exe")
    ap.add_argument("--manifest", default="tools/parity/goldens/manifest.json")
    ap.add_argument("--replays-dir", default="analysis/parity/p89_port_replays")
    ap.add_argument("--traces-dir", default="analysis/parity/p89_port_traces")
    ap.add_argument("--out", default="analysis/parity/p89_port_vs_original.json")
    ap.add_argument("--generate-replays", action="store_true")
    ap.add_argument(
        "--agent",
        default="agent-34 (p89 owner)",
        help="agent/provenance label recorded in the audit JSON",
    )
    ap.add_argument(
        "--host-note",
        default=(
            "Host binary built from agent-34/p89 HEAD (p14 + p20 originals + parity test fix) "
            "with CMake/Ninja/MinGW Release; not committed (build artifact)."
        ),
        help="provenance note for the dg_runtime binary recorded in the audit JSON",
    )
    args = ap.parse_args(argv)

    repo = Path(args.repo_root).resolve()
    run_parity = repo / "tools" / "parity" / "run_parity.py"
    host_binary = Path(args.host_binary)
    if not host_binary.is_absolute():
        host_binary = (repo / host_binary).resolve()
    if not host_binary.is_file():
        raise SystemExit(f"host binary not found: {host_binary}")

    manifest_path = repo / args.manifest
    manifest = load_json(manifest_path)
    original_entries = [e for e in manifest["entries"] if e.get("source") == "original"]
    if not original_entries:
        raise SystemExit("manifest has no source=original entries")
    originals: Dict[str, List[Dict[str, Any]]] = {}
    original_info: List[Dict[str, Any]] = []
    for entry in original_entries:
        golden_path = repo / "tools" / "parity" / "goldens" / entry["path"]
        recs = load_trace(golden_path)
        originals[entry["id"]] = recs
        original_info.append(
            {
                "id": entry["id"],
                "scenario": entry.get("scenario"),
                "sha256": entry.get("sha256"),
                "bytes": entry.get("bytes"),
                "records": len(recs),
                "gate": entry.get("gate"),
                "gate_reason": entry.get("gate_reason"),
                "screens_manifest": entry.get("screens", []),
                "state_screens_observed": state_screens(recs),
                "input_keys": input_keys(recs),
                "screenshot_records": sum(1 for r in recs if r.get("type") == "screenshot"),
                "event_records": sum(1 for r in recs if r.get("type") == "event"),
            }
        )

    replays_dir = repo / args.replays_dir
    traces_dir = repo / args.traces_dir
    replays_dir.mkdir(parents=True, exist_ok=True)
    traces_dir.mkdir(parents=True, exist_ok=True)

    replay_info = []
    for defn in REPLAY_DEFS:
        spec = build_replay_spec(defn, originals)
        spec_path = replays_dir / defn["file"]
        spec_text = json.dumps(spec, indent=2, sort_keys=True) + "\n"
        if args.generate_replays or not spec_path.exists():
            spec_path.write_text(spec_text, encoding="utf-8", newline="\n")
        elif spec_path.read_text(encoding="utf-8") != spec_text:
            raise SystemExit(
                f"{spec_path} differs from generated spec; rerun with --generate-replays"
            )
        trace_rel = (Path(args.traces_dir) / defn["trace"]).as_posix()
        spec_rel = (Path(args.replays_dir) / defn["file"]).as_posix()
        trace_path = repo / trace_rel
        cmd = [
            sys.executable,
            str(run_parity),
            "replay",
            "--replay",
            spec_rel,
            "--out",
            trace_rel,
            "--host-binary",
            str(host_binary),
            "--force",
        ]
        proc = run_cmd(cmd, repo)
        if proc.returncode != 0:
            raise SystemExit(f"replay failed ({proc.returncode}): {proc.stderr or proc.stdout}")
        first_sha = sha256_file(trace_path)
        # Determinism check: second run to a temp path must be byte-identical.
        with tempfile.TemporaryDirectory(prefix="p89-determinism-") as tmp:
            tmp_rel = Path(tmp)  # absolute temp path is fine for --out
            cmd2 = [
                sys.executable,
                str(run_parity),
                "replay",
                "--replay",
                spec_rel,
                "--out",
                str(tmp_rel / defn["trace"]),
                "--host-binary",
                str(host_binary),
                "--force",
            ]
            proc2 = run_cmd(cmd2, repo)
            if proc2.returncode != 0:
                raise SystemExit(f"determinism replay failed: {proc2.stderr or proc2.stdout}")
            second_sha = sha256_file(tmp_rel / defn["trace"])
        trace_records = load_trace(trace_path)
        header = trace_records[0]
        summary = trace_records[-1]
        replay_info.append(
            {
                "id": defn["id"],
                "scenario": defn["scenario"],
                "original_source_id": defn["original_id"],
                "spec_path": spec_rel,
                "spec_sha256": sha256_file(spec_path),
                "trace_path": trace_rel,
                "trace_sha256": first_sha,
                "trace_bytes": trace_path.stat().st_size,
                "records": len(trace_records),
                "record_type_counts": {
                    k: sum(1 for r in trace_records if r.get("type") == k)
                    for k in sorted({r.get("type") for r in trace_records})
                },
                "tick_rate": spec["tick_rate"],
                "ticks_requested": spec["ticks"],
                "header": {
                    "source": header.get("source"),
                    "screens": header.get("screens"),
                    "capture_tool": header.get("capture_tool"),
                    "provenance": header.get("provenance"),
                },
                "state_screens_observed": state_screens(trace_records),
                "input_keys": input_keys(trace_records),
                "screenshot_records": sum(1 for r in trace_records if r.get("type") == "screenshot"),
                "summary": {
                    "result": summary.get("result"),
                    "final_screen": summary.get("final_screen"),
                    "tick": summary.get("tick"),
                    "boot_title_reached": summary.get("counters", {}).get("boot_title_reached"),
                    "entered_gameplay": summary.get("counters", {}).get("entered_gameplay"),
                    "boot_trace_entries": summary.get("counters", {}).get("boot_trace_entries"),
                    "render_backend": summary.get("counters", {}).get("render_backend"),
                    "audio_missing_assets": summary.get("counters", {}).get("audio_missing_assets"),
                    "assets_status": summary.get("counters", {}).get("assets_status"),
                },
                "deterministic_replay": first_sha == second_sha,
                "second_run_sha256": second_sha,
                "command": f"python tools/parity/run_parity.py replay --replay {spec_rel} --out {trace_rel} --host-binary <dg_runtime.exe> --force",
            }
        )
        if first_sha != second_sha:
            raise SystemExit(f"replay {defn['id']} is not deterministic: {first_sha} != {second_sha}")

    diffs_exact = []
    diffs_runtime = []
    with tempfile.TemporaryDirectory(prefix="p89-diffs-") as tmpdir:
        for replay in replay_info:
            for entry in original_entries:
                golden_rel = (Path("tools/parity/goldens") / entry["path"]).as_posix()
                actual_rel = replay["trace_path"]
                for profile, sink in (("exact", diffs_exact), ("runtime", diffs_runtime)):
                    out_json = Path(tmpdir) / f"{replay['id']}__{entry['id']}__{profile}.json"
                    cmd = [
                        sys.executable,
                        str(run_parity),
                        "diff",
                        "--golden",
                        golden_rel,
                        "--actual",
                        actual_rel,
                        "--profile",
                        profile,
                        "--json-out",
                        str(out_json),
                    ]
                    proc = run_cmd(cmd, repo)
                    if proc.returncode not in (0, 1) or not out_json.exists():
                        raise SystemExit(f"diff failed ({proc.returncode}): {proc.stderr or proc.stdout}")
                    report = load_json(out_json)
                    kinds = Counter(m.get("kind") for m in report.get("mismatches", []))
                    sink.append(
                        {
                            "port_replay": replay["id"],
                            "golden_id": entry["id"],
                            "profile": profile,
                            "pass": report.get("pass") is True,
                            "counts": report.get("counts"),
                            "mismatch_kinds": dict(sorted(kinds.items())),
                            "max_float_delta": report.get("max_float_delta"),
                            "command": (
                                f"python tools/parity/run_parity.py diff --golden {golden_rel} "
                                f"--actual {actual_rel} --profile {profile} --json"
                            ),
                        }
                    )

    semantic_pairs = []
    for replay in replay_info:
        port_recs = load_trace(repo / replay["trace_path"])
        for info in original_info:
            orig_recs = originals[info["id"]]
            orig_states = state_screens(orig_recs)
            port_states = state_screens(port_recs)
            orig_keys = input_keys(orig_recs)
            port_keys = input_keys(port_recs)
            observed_port_screens = set(port_states) | set(replay["header"]["screens"])
            manifest_screens = set(info["screens_manifest"])
            screens_covered = manifest_screens.issubset(observed_port_screens)
            shots_equal = info["screenshot_records"] == replay["screenshot_records"]
            semantic_pairs.append(
                {
                    "port_replay": replay["id"],
                    "golden_id": info["id"],
                    "original_state_screens": orig_states,
                    "port_state_screens": port_states,
                    "state_screen_sequence_equal": orig_states == port_states,
                    "original_input_keys": orig_keys,
                    "port_input_keys": port_keys,
                    "input_key_sequence_equal": orig_keys == port_keys,
                    "original_manifest_screens": info["screens_manifest"],
                    "port_observed_screens": sorted(observed_port_screens),
                    "screens_covered": screens_covered,
                    "missing_original_screens": sorted(manifest_screens - observed_port_screens),
                    "original_screenshot_records": info["screenshot_records"],
                    "port_screenshot_records": replay["screenshot_records"],
                    "screenshot_count_equal": shots_equal,
                    "semantic_match": bool(
                        orig_states == port_states
                        and orig_keys == port_keys
                        and screens_covered
                        and shots_equal
                    ),
                }
            )

    diff_pass_exact = sum(1 for d in diffs_exact if d["pass"])
    diff_pass_runtime = sum(1 for d in diffs_runtime if d["pass"])
    semantic_matches = sum(1 for s in semantic_pairs if s["semantic_match"])
    original_screens_union = sorted({s for i in original_info for s in i["screens_manifest"]})
    port_screens_union = sorted({s for r in replay_info for s in r["state_screens_observed"]})
    missing_port_screens = sorted(set(original_screens_union) - set(port_screens_union))
    port_only_screens = sorted(set(port_screens_union) - set(original_screens_union))
    total_original_shots = sum(i["screenshot_records"] for i in original_info)
    total_port_shots = sum(r["screenshot_records"] for r in replay_info)
    parity_gap = not (diff_pass_exact == len(diffs_exact) and semantic_matches == len(semantic_pairs))

    host_info = {
        "binary_name": host_binary.name,
        "binary_sha256": sha256_file(host_binary),
        "binary_bytes": host_binary.stat().st_size,
        "built_from_branch_head": True,
        "note": args.host_note,
    }

    replay_reach = "; ".join(
        f"{r['id']} reaches final screen {r['summary']['final_screen']} at tick "
        f"{r['summary']['tick']} (state screens {r['state_screens_observed']})"
        for r in replay_info
    )

    payload = {
        "schema": "dgps4.p89_port_vs_original/1",
        "agent": args.agent,
        "verdict": "ORIGINAL_PARITY_GAP" if parity_gap else "ORIGINAL_PARITY_PASS",
        "summary": (
            f"Port dg_runtime replays vs real original goldens: {len(replay_info)} port replays "
            f"({', '.join(str(r['records']) + ' records' for r in replay_info)}), {len(original_info)} "
            f"source=original goldens; exact-profile diffs {diff_pass_exact}/{len(diffs_exact)} pass, "
            f"runtime-profile diffs {diff_pass_runtime}/{len(diffs_runtime)} pass, semantic matches "
            f"{semantic_matches}/{len(semantic_pairs)}, port screenshots {total_port_shots} vs original "
            f"{total_original_shots}. Original screens absent from port replays: {missing_port_screens}."
        ),
        "manifest": {
            "path": args.manifest,
            "sha256": sha256_file(manifest_path),
            "entries_total": len(manifest["entries"]),
            "entries_original": sum(1 for e in manifest["entries"] if e.get("source") == "original"),
            "entries_synthetic": sum(1 for e in manifest["entries"] if e.get("source") == "synthetic"),
            "originals_gate_false_reference_only": all(e.get("gate") is False for e in original_entries),
        },
        "host_binary": host_info,
        "originals": original_info,
        "port_replays": replay_info,
        "diffs_exact": {
            "profile": "exact",
            "total": len(diffs_exact),
            "passed": diff_pass_exact,
            "failed": len(diffs_exact) - diff_pass_exact,
            "results": diffs_exact,
        },
        "diffs_runtime": {
            "profile": "runtime",
            "total": len(diffs_runtime),
            "passed": diff_pass_runtime,
            "failed": len(diffs_runtime) - diff_pass_runtime,
            "results": diffs_runtime,
        },
        "semantic_comparison": {
            "total_pairs": len(semantic_pairs),
            "semantic_matches": semantic_matches,
            "state_screen_sequence_equal_pairs": sum(
                1 for s in semantic_pairs if s["state_screen_sequence_equal"]
            ),
            "input_key_sequence_equal_pairs": sum(
                1 for s in semantic_pairs if s["input_key_sequence_equal"]
            ),
            "pairs": semantic_pairs,
        },
        "coverage_gaps": {
            "original_screens_union": original_screens_union,
            "port_screens_union": port_screens_union,
            "missing_port_screens": missing_port_screens,
            "port_only_screens": port_only_screens,
            "original_screenshot_records": total_original_shots,
            "port_screenshot_records": total_port_shots,
            "missing_screens_breakdown": [s for s in missing_port_screens],
        },
        "blockers_and_next_steps": [
            "Port host replays driven by the original curated keyboard input ticks follow the user-gated fresh-launch boot flow: "
            + replay_reach
            + ". The keyboard-only original goldens do not contain the original Language Select mouse click or the splash/logo Skip click, so reaching Title within the probe window depends on the auto-timed splash/logo path; the replays do not emit state/screenshot records for menu/bar_round/search/result/load/settings/pause/cutscene screens observed in the original goldens.",
            "Original goldens are reference-only (gate=false, no screenshots emitted by dg_runtime) and remain loaded-only entries in the p14 gate; gate PASS proves corpus/schema/host-smoke integrity, not gameplay parity.",
            "dg_runtime original-vs-port record schema differs structurally (port transcribes boot trace/runtime events, has no screenshot records, and emits summary counters); parity requires a dedicated shim mapping recovered runtime state/events/screenshots to the capture-trace semantics, or per-domain emitters gated against originals.",
            "Replay tick cap (runner validator ticks<=1000000) prevents tick-faithful replay of the 3,532,767 ms p02.full_flow capture; current p02 probe is truncated to 300,000 ms and covers only the first two ENTER inputs.",
        ],
        "limitations": [
            "Port replay specs use extra_args ['--backend=null'] for deterministic headless speed; no framebuffer/screenshot comparison is possible from these traces.",
            "p89 audit replays are NOT listed in tools/parity/goldens/manifest.json and do not alter gate pass counts (still 6 synthetic gate entries + 3 loaded-only originals).",
            "Semantic match requires equal ordered state screen sequence, equal normalized keyboard key sequence, manifest screen coverage, and equal screenshot record counts; state/input booleans are reported separately for truthfulness.",
        ],
    }

    out_path = repo / args.out
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "verdict": payload["verdict"],
                "port_replays": [f"{r['id']}:{r['records']} records sha {r['trace_sha256']}" for r in replay_info],
                "diffs_exact": f"{diff_pass_exact}/{len(diffs_exact)}",
                "diffs_runtime": f"{diff_pass_runtime}/{len(diffs_runtime)}",
                "semantic_matches": f"{semantic_matches}/{len(semantic_pairs)}",
                "missing_port_screens": missing_port_screens,
                "port_screens": port_screens_union,
                "out": args.out,
                "out_sha256": sha256_file(out_path),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
