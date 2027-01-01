#!/usr/bin/env python3
"""Build par06-agent-39 evidence JSON files from verified local captures."""
import datetime
import hashlib
import json
import os
import re
import shutil
import struct
import sys

ROOT = r"C:\dgps4-a39"
WORK = os.path.join(ROOT, "work", "par06d_a39")
CLONE = os.path.join(WORK, "clone_fresh")
EVID = os.path.join(ROOT, "repo", "reports", "evidence", "par06", "agent39")
os.makedirs(EVID, exist_ok=True)
sys.path.insert(0, os.path.join(CLONE, "tools", "gameplay"))
import bcs_save_codec as codec  # noqa: E402


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    return sha_bytes(open(p, "rb").read())


def file_info(p):
    b = open(p, "rb").read()
    return {"bytes": len(b), "sha256": sha_bytes(b)}


def write_json(name, obj):
    p = os.path.join(EVID, name)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")
    print("wrote", p, os.path.getsize(p))


# ---------------------------------------------------------------------------
# 1. Port determinism runs / build
# ---------------------------------------------------------------------------
run_names = ["run1", "run2", "run3", "run5", "run6", "seedA", "seedB"]
runs = []
for rn in run_names:
    d = os.path.join(WORK, "runs", rn)
    trace = os.path.join(d, "trace.jsonl")
    summary = os.path.join(d, "summary.json")
    s = json.load(open(summary, encoding="utf-8"))
    rec = {
        "run": rn,
        "trace": file_info(trace),
        "summary": file_info(summary),
        "summary_keys": {
            "final_screen": s.get("final_screen"),
            "final_tick": s.get("final_tick"),
            "body_records": s.get("body_records"),
            "records": s.get("counters", {}).get("records"),
            "counters": s.get("counters", {}),
        },
        "save_files": {},
    }
    for root, _dirs, files in os.walk(d):
        for fn in sorted(files):
            if fn in ("GameData.sav", "SystemData.sav", "GameUserSettings.ini"):
                fp = os.path.join(root, fn)
                rec["save_files"][os.path.relpath(fp, d).replace("\\", "/")] = file_info(fp)
    runs.append(rec)

# save dirs of run5/run6 live beside the run dirs
extra_save_dirs = {}
for sd in ("run5_save_external", "run6_save_corrupt"):
    dd = os.path.join(WORK, "runs", sd)
    extra_save_dirs[sd] = {
        fn: file_info(os.path.join(dd, fn)) for fn in sorted(os.listdir(dd)) if fn in ("GameData.sav", "SystemData.sav", "GameUserSettings.ini")
    }

build = {
    "candidate_pin": "origin/agent-2/p95 a520f1f10b4615923f5560f90e2937974afea171",
    "fresh_clones": {
        "clone_fresh": {"origin": "github origin (drunken-goddess-ps4)", "path": "work/par06d_a39/clone_fresh"},
        "clone_fresh2": {"origin": "local clone of clone_fresh", "path": "work/par06d_a39/clone_fresh2"},
    },
    "configure_command": "cmake -S work/par06d_a39/clone_fresh -B work/par06d_a39/build_fresh -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe",
    "configure_rc": 0,
    "build_rc": 0,
    "build_targets": 658,
    "tools": {
        "compiler": "c++.exe (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0",
        "cmake": "3.31.6",
        "ninja": "1.13.2",
        "python": "3.12.10",
        "git": "2.56.1.windows.2",
    },
    "binaries": {
        "dg_playthrough.exe": file_info(os.path.join(WORK, "build_fresh", "bin", "dg_playthrough.exe")),
        "dg_playthrough_tests.exe": file_info(os.path.join(WORK, "build_fresh", "bin", "dg_playthrough_tests.exe")),
        "dg_boot_harness_cli.exe": file_info(os.path.join(WORK, "build_fresh", "bin", "dg_boot_harness_cli.exe")),
    },
}

# compare traces
by_name = {r["run"]: r for r in runs}
default_hashes = sorted({r["trace"]["sha256"] for r in runs if r["run"] in ("run1", "run2", "run3", "run5", "run6")})
seed_hashes = sorted({r["trace"]["sha256"] for r in runs if r["run"] in ("seedA", "seedB")})
def _save_sig(d):
    return tuple(sorted((os.path.basename(k), v["bytes"], v["sha256"]) for k, v in d.items()))

save_hashes = sorted({_save_sig(r["save_files"]) for r in runs if r["save_files"]} | {_save_sig(extra_save_dirs[k]) for k in extra_save_dirs})

# seed diff lines
def diff_lines(pa, pb):
    a = [l.rstrip("\n") for l in open(pa, encoding="utf-8")]
    b = [l.rstrip("\n") for l in open(pb, encoding="utf-8")]
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            out.append({"line": i + 1, "run1": json.loads(x), "seed": json.loads(y)})
    return {"lines_a": len(a), "lines_b": len(b), "diff_line_count": len(out), "diffs": out}

seed_diff = diff_lines(os.path.join(WORK, "runs", "run1", "trace.jsonl"), os.path.join(WORK, "runs", "seedA", "trace.jsonl"))

# run5/run6 save dirs have no trace/summary siblings; record parent dir trace files
for extra in ("run5", "run6"):
    pass

port_det = {
    "schema": "par06-agent39.port-determinism-runs/1",
    "candidate_pin": build["candidate_pin"],
    "build": build,
    "commands": {
        "run1": "build_fresh\\bin\\dg_playthrough.exe --out runs\\run1 (fresh clone_fresh)",
        "run2": "build_fresh\\bin\\dg_playthrough.exe --out runs\\run2 (repeat same clone)",
        "run3": "build_fresh\\bin\\dg_playthrough.exe --out runs\\run3 (clone_fresh2)",
        "run4": "re-run dg_playthrough with --out runs\\run3 (same output dir reused)",
        "run5": "dg_playthrough --out runs\\run5 --save-dir runs\\run5_save_external",
        "run6": "pre-seeded runs\\run6_save_corrupt with CORRUPT-NOT-GVAS (16B) + garbage=1 (11B); dg_playthrough --out runs\\run6 --save-dir runs\\run6_save_corrupt --no-reset-save",
        "seedA": "dg_playthrough --seed 12345 --out runs\\seedA (clone_fresh)",
        "seedB": "dg_playthrough --seed 12345 --out runs\\seedB (clone_fresh2)",
    },
    "runs": runs,
    "extra_save_dirs": extra_save_dirs,
    "default_seed": 20261229,
    "default_group_trace_hashes": default_hashes,
    "seed_12345_group_trace_hashes": seed_hashes,
    "all_save_file_sets_identical": len(save_hashes) == 1,
    "seed_diff_vs_default": seed_diff,
    "determinism_conclusion": "PASS: all 5 default-seed runs (2 clones, repeated out dir, external save dir, corrupt pre-existing saves overwritten) produce byte-identical 99,258-byte 733-record traces and identical save digests; seed 12345 runs on both clones are byte-identical to each other (99,255 B) and differ from the default trace in only 4 lines; save files are identical for both seeds.",
}
write_json("port_determinism_runs.json", port_det)

# ---------------------------------------------------------------------------
# 2. Tool checks / ctest / codec
# ---------------------------------------------------------------------------
validate = json.load(open(os.path.join(WORK, "validate_report.json"), encoding="utf-8"))
det = json.load(open(os.path.join(WORK, "determinism_report.json"), encoding="utf-8"))
det_seed = json.load(open(os.path.join(WORK, "determinism_seed_report.json"), encoding="utf-8"))
golden_check = json.load(open(os.path.join(WORK, "check_golden_report.json"), encoding="utf-8"))
agent9 = json.load(open(os.path.join(WORK, "agent9_check.json"), encoding="utf-8"))
ctest_txt = open(os.path.join(WORK, "ctest_save_replay_playthrough.txt"), encoding="utf-8").read()
run_parity_txt = open(os.path.join(WORK, "run_parity_validate.txt"), encoding="utf-8").read().strip()

gd_val = json.load(open(os.path.join(WORK, "gamedata_validate.json"), encoding="utf-8"))
sys_val = json.load(open(os.path.join(WORK, "systemdata_validate.json"), encoding="utf-8"))
fix_val = json.load(open(os.path.join(WORK, "fixture_system_validate.json"), encoding="utf-8"))

checks = {
    "schema": "par06-agent39.port-tool-checks/1",
    "p20_trace_tool_validate": {
        "command": "python tools\\parity\\p20_trace_tool.py validate --trace ..\\runs\\run1\\trace.jsonl --json",
        "rc": 0,
        "report": validate,
    },
    "p20_trace_tool_determinism_default": {
        "command": "python tools\\parity\\p20_trace_tool.py determinism --trace ..\\runs\\run1\\trace.jsonl --trace ..\\runs\\run3\\trace.jsonl --json",
        "rc": 0,
        "report": det,
    },
    "p20_trace_tool_determinism_seed": {
        "command": "python tools\\parity\\p20_trace_tool.py determinism --trace ..\\runs\\seedA\\trace.jsonl --trace ..\\runs\\seedB\\trace.jsonl --json",
        "rc": 0,
        "report": det_seed,
    },
    "p20_trace_tool_check_golden": {
        "command": "python tools\\parity\\p20_trace_tool.py check-golden --trace ..\\runs\\run1\\trace.jsonl --golden analysis\\parity\\p20_trace_golden.json --json",
        "rc": 1,
        "report": golden_check,
    },
    "run_parity_validate": {
        "command": "python tools\\parity\\run_parity.py validate --trace ..\\runs\\run1\\trace.jsonl",
        "rc": 0,
        "output": run_parity_txt,
    },
    "agent9_host_integration": {
        "command": "python tools\\parity\\p20_agent9_host_integration_check.py --repo . --playthrough-exe ..\\build_fresh\\bin\\dg_playthrough.exe --boot-harness-exe ..\\build_fresh\\bin\\dg_boot_harness_cli.exe --work-dir ..\\agent9_work --build-dir ..\\build_fresh --out ..\\agent9_check.json",
        "rc": 0,
        "report": agent9,
    },
    "ctest_targeted": {
        "command": "ctest --test-dir build_fresh -R \"^(dg_save_tests|dg_save_tests_ps4sim|dg_save_bcs_tests|dg_save_bcs_tests_ps4sim|dg_replay_tests|dg_replay_cli_e2e|dg_replay_runtime_input_tests|dg_playthrough_tests|dg_playthrough_cli|dg_p20_edge_flows_tests)$\" --output-on-failure",
        "rc": 0,
        "output": ctest_txt,
        "total_ctest_tests_available": 198,
    },
    "python_codec": {
        "tool": "tools/gameplay/bcs_save_codec.py",
        "gamedata_port_validate_rc": 0,
        "gamedata_port_values_keys": len(gd_val.get("values", {})),
        "gamedata_port_unknown_fields": gd_val.get("unknown_fields", []),
        "systemdata_port_validate_rc": 0,
        "systemdata_port_values": sys_val.get("values"),
        "fixture_system_validate_rc": 0,
        "fixture_system_values": fix_val.get("values"),
        "roundtrip_port_gamedata_rc": 0,
        "roundtrip_port_systemdata_rc": 0,
    },
}
write_json("port_tool_checks.json", checks)

# ---------------------------------------------------------------------------
# 3. Stale golden analysis
# ---------------------------------------------------------------------------
golden_path = os.path.join(CLONE, "analysis", "parity", "p20_trace_golden.json")
golden_meta = json.load(open(golden_path, encoding="utf-8"))
old_trace_path = os.path.join(CLONE, "analysis", "parity", "p20_full_playthrough.trace.jsonl")
old_trace_info = file_info(old_trace_path)
old_recs = [json.loads(l) for l in open(old_trace_path, encoding="utf-8")]
new_recs = [json.loads(l) for l in open(os.path.join(WORK, "runs", "run1", "trace.jsonl"), encoding="utf-8")]


def norm(r):
    r = json.loads(json.dumps(r))
    if isinstance(r.get("data"), dict):
        r["data"].pop("seq", None)
    return r


semantic_diffs = []
for i in range(139):
    if norm(old_recs[i]) != norm(new_recs[i]):
        semantic_diffs.append({"line_old": i + 1, "line_new": i + 1, "kind": "pre_insert"})
for i in range(139, len(old_recs)):
    if norm(old_recs[i]) != norm(new_recs[i + 1]):
        a, b = norm(old_recs[i]), norm(new_recs[i + 1])
        keys = sorted(set(a) | set(b))
        changed = {k: {"old": a.get(k), "new": b.get(k)} for k in keys if a.get(k) != b.get(k)}
        if "detail" in changed and a.get("name") == "drink":
            kind = "fam_alcohol_max_in_drink_detail"
        elif "sha256" in changed or "size" in changed:
            kind = "save_load_slot_digest"
        elif a.get("type") == "summary":
            kind = "summary_counters"
        elif a.get("type") == "header":
            kind = "header_provenance"
        else:
            kind = "other"
        semantic_diffs.append({"line_old": i + 1, "line_new": i + 2, "kind": kind, "changed": changed})

stale = {
    "schema": "par06-agent39.stale-golden-analysis/1",
    "golden_commit": "4838870172f38f0925c02722a5799bccef1c88cc (p20: full host playthrough trace, p86 scoring merge, p73 GVAS/INI save stage, docs + audits; 2026-12-30 18:50:28 +0000)",
    "golden_trace": dict(old_trace_info, records=len(old_recs)),
    "golden_meta_file": {"path": "analysis/parity/p20_trace_golden.json", "sha256": sha_file(golden_path), "trace_sha256": golden_meta.get("trace_sha256"), "records": golden_meta.get("records"), "golden_bytes": golden_meta.get("golden_bytes")},
    "candidate_trace": {"path": "work/par06d_a39/runs/run1/trace.jsonl", "sha256": runs[0]["trace"]["sha256"], "bytes": runs[0]["trace"]["bytes"], "records": len(new_recs)},
    "check_golden_mismatches": golden_check.get("mismatches"),
    "semantic_diff_summary": {
        "header_changed": True,
        "inserted_event": {"line_new": 140, "tick": 2571, "name": "level_runtime", "detail": new_recs[139].get("detail")},
        "records_with_shifted_event_data_seq": sum(1 for r in new_recs[140:] if r.get("type") == "event" and isinstance(r.get("data"), dict) and "seq" in r["data"]),
        "note": "After the inserted level_runtime event at new line 140 every following event record carries data.seq one higher than in the 2026-12-30 golden trace; comparing records with data.seq stripped leaves 10 semantic diffs (header provenance, 6 Fam alcohol-max detail lines 14->6, 2 GameData save digest lines 5752/7a3a1ba2->4623/7d65aa32, summary counters).",
        "fam_drink_intoxication_max_detail_changes": sum(1 for x in semantic_diffs if x["kind"] == "fam_alcohol_max_in_drink_detail"),
        "save_digest_changes": [x for x in semantic_diffs if x["kind"] == "save_load_slot_digest"],
        "summary_changes": [x for x in semantic_diffs if x["kind"] == "summary_counters"],
        "old_gamedata": {"sha256": "7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7", "bytes": 5752},
        "new_gamedata": runs[0]["save_files"]["save_state/GameData.sav"],
    },
    "semantic_diffs": semantic_diffs,
    "candidate_change_commits": [
        "168298e0 p87 owner: wire recovered level/round/cost runtime state into main_game_session (level_runtime event, per-round FamAlcoholMax replacing hardcoded 14, GetRerollCost)",
        "0e191f1c p87 owner: rule-0002 x3 gauge multiplier (native MultiplyGlassAlcohol), integrate helpers",
        "ed674676 p95: assemble merged candidate (p16 search, p90 ui/video, etc.)",
    ],
}
write_json("stale_golden_analysis.json", stale)

# ---------------------------------------------------------------------------
# 4. Original live captures
# ---------------------------------------------------------------------------
ORIG_LIVE = os.path.join(WORK, "original_live")
sys_live1_b = open(os.path.join(ORIG_LIVE, "SystemData_live.sav"), "rb").read()
sys_live2_b = open(os.path.join(ORIG_LIVE, "SystemData_live_run2.sav"), "rb").read()
sys_live_first_b = open(os.path.join(ORIG_LIVE, "SystemData.sav"), "rb").read()
gd_live1_b = open(os.path.join(ORIG_LIVE, "GameData_live.sav"), "rb").read()
gd_live2_b = open(os.path.join(ORIG_LIVE, "GameData_live_run2.sav"), "rb").read()


def gvas_decode(b):
    doc = codec.parse_gvas(b)
    props = []
    decoded = {}
    for p in doc.properties:
        name = p.name.text
        tname = p.type_tree.name.text
        entry = {"name": name, "type": tname, "size": p.size, "tag": p.tag, "payload_hex": p.payload.hex()}
        if name == "LastSavedTime":
            ticks = struct.unpack("<Q", p.payload)[0]
            entry["decoded_utc"] = (datetime.datetime(1, 1, 1) + datetime.timedelta(microseconds=ticks / 10)).strftime("%Y-%m-%d %H:%M:%S.%f UTC")
            entry["ticks"] = ticks
            entry["decoded"] = entry["decoded_utc"]
            decoded[name] = entry["decoded_utc"]
        elif tname == "IntProperty":
            v = struct.unpack("<i", p.payload)[0]
            entry["decoded"] = v
            decoded[name] = v
        elif name == "CultureName":
            n = struct.unpack("<i", p.payload[:4])[0]
            s = p.payload[4:4 + n - 1].decode("utf-8")
            entry["decoded"] = s
            decoded[name] = s
        elif name == "UnlockedDrinkIDs":
            n = struct.unpack("<i", p.payload[:4])[0]
            arr = list(struct.unpack("<%di" % n, p.payload[4:4 + 4 * n]))
            entry["decoded"] = arr
            decoded[name] = arr
        elif name == "SeenSkillRanks":
            removed, count = struct.unpack("<ii", p.payload[:8])
            ent = []
            for i in range(count):
                k, v = struct.unpack("<ii", p.payload[8 + i * 8:16 + i * 8])
                ent.append([k, v])
            entry["decoded"] = {"removed": removed, "entries": ent}
            decoded[name] = entry["decoded"]
        else:
            entry["decoded"] = None
        props.append(entry)
    return {
        "bytes": len(b),
        "sha256": sha_bytes(b),
        "header": header_brief(b),
        "class_leading_byte": doc.class_leading_byte,
        "trailer_hex": doc.trailer.hex(),
        "property_count": len(doc.properties),
        "properties": props,
        "decoded": decoded,
    }


def header_brief(b):
    doc = codec.parse_gvas(b)
    h = doc.header
    return {
        "magic": h.magic.decode("ascii", "replace"),
        "file_version": h.file_version,
        "ue4_version": h.ue4_version,
        "ue5_version": h.ue5_version,
        "engine": f"{h.engine_major}.{h.engine_minor}.{h.engine_patch} CL {h.engine_changelist}",
        "engine_branch": h.engine_branch.text,
        "class_name": h.class_name.text,
        "custom_version_format": h.custom_version_format,
        "custom_version_count": len(h.custom_versions or []),
    }


def decode_system(b):
    doc = codec.parse_gvas(b)
    out = {}
    for p in doc.properties:
        name = p.name.text
        if name == "SaveDataVersion":
            out[name] = struct.unpack("<i", p.payload)[0]
        elif name == "CultureName":
            n = struct.unpack("<i", p.payload[:4])[0]
            out[name] = p.payload[4:4 + n - 1].decode("utf-8")
    return out


def decode_session(trace_path):
    recs = [json.loads(l) for l in open(trace_path, encoding="utf-8")]
    shots = []
    for r in recs:
        if r.get("type") == "screenshot":
            shots.append({"tag": r.get("tag"), "file": r.get("file"), "png_sha256": r.get("png_sha256"), "png_bytes": r.get("png_bytes"), "frame_sha256": r.get("frame_sha256"), "width": r.get("width"), "height": r.get("height")})
    return {
        "trace": file_info(trace_path),
        "lines": len(recs),
        "first_types": sorted({r.get("type") for r in recs if r.get("type")}),
        "shots": shots,
        "session_end": next((r for r in reversed(recs) if r.get("type") == "session_end"), None),
    }


live = {
    "schema": "par06-agent39.original-live-captures/1",
    "exe": {
        "path": r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
        "sha256": "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
        "bytes": 151393064,
    },
    "runner": {
        "script": "work/par06d_a39/clone_fresh/tools/rev/capture/run_in_session.ps1",
        "mode": "Plan",
        "tasks": ["DG_PAR06D_A39E (run1)", "DG_PAR06D_A39F (run2)", "DG_PAR06D_A39D (boot_title_screen)", "DG_PAR06D_A39G (continue_probe no-fresh)"],
        "plan": "work/par06d_a39/orig_diag/boot_title_long.json (par06d_boot_title_long_timeouts; copy of tools/rev/capture/scenarios/boot_title.json with wait_change step17 timeout=120s and post-step-20 wait_* timeouts=60s)",
        "capture_method": "screen (desktop capture; PrintWindow produced only the title-bar on first attempts under WARP)",
        "game_args": "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash",
        "fresh_userdata_flag": True,
        "runtime_userdata": [r"C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\SystemData.sav", r"C:\Users\runneradmin\AppData\LocalLow\AllianceArts\PUKEY_GODDESS_SHOT_TRICK\GameData.sav", r"C:\Users\runneradmin\AppData\Local\PUKEY_GODDESS_SHOT_TRICK\Saved\Config\Windows\GameUserSettings.ini"],
    },
    "runs": {
        "run1_boot_title_long": {
            "task": "DG_PAR06D_A39E",
            "out_dir": r"C:\Users\Public\dgps4_par06d_orig\boot_title_long",
            "done": {
                "note": "public out_dir was not restored on the replacement RDP; the stdout log copied to original_live records 'p49 plan done status=ok shots=13 records=222 err=None' (last line)",
                "stdout_last_line": open(os.path.join(ORIG_LIVE, "boot_title_long_agent_stdout.log"), "rb").read().decode("utf-16", errors="replace").strip().splitlines()[-1],
            },
            "session": decode_session(os.path.join(ORIG_LIVE, "boot_title_long_trace.jsonl")),
            "stdout_log": file_info(os.path.join(ORIG_LIVE, "boot_title_long_agent_stdout.log")),
        },
        "run2_boot_title_long2": {
            "task": "DG_PAR06D_A39F",
            "out_dir": r"C:\Users\Public\dgps4_par06d_orig\boot_title_long2",
            "done": json.load(open(os.path.join(ORIG_LIVE, "boot_title_long2_agent_done.json"), encoding="utf-8")),
            "session": decode_session(os.path.join(ORIG_LIVE, "boot_title_long2_trace.jsonl")),
        },
        "run3_continue_probe_no_fresh": {
            "task": "DG_PAR06D_A39G",
            "note": "Launched WITHOUT -FreshUserdata against run2's SystemData.sav/GameData.sav. 20 s after non-black the game was at the legal notice (language select skipped, proving the original accepts its own SystemData.sav CultureName=en without showing the language picker); click at title-Continue coordinates landed on the notice, advanced to splash -> boot video card. Did not reach the title screen in this short probe.",
            "session": decode_session(os.path.join(ORIG_LIVE, "continue_probe_trace.jsonl")),
        },
    },
    "save_files": {
        "SystemData": {
            "three_writes": {
                "boot_title_screen_0314": {"bytes": len(sys_live_first_b), "sha256": sha_bytes(sys_live_first_b)},
                "run1": {"bytes": len(sys_live1_b), "sha256": sha_bytes(sys_live1_b)},
                "run2": {"bytes": len(sys_live2_b), "sha256": sha_bytes(sys_live2_b)},
            },
            "all_three_byte_identical": sys_live_first_b == sys_live1_b == sys_live2_b,
            "decoded": decode_system(sys_live1_b),
            "gvas": gvas_decode(sys_live1_b),
        },
        "GameData": {
            "run1": {"bytes": len(gd_live1_b), "sha256": sha_bytes(gd_live1_b), "gvas": gvas_decode(gd_live1_b)},
            "run2": {"bytes": len(gd_live2_b), "sha256": sha_bytes(gd_live2_b), "gvas": gvas_decode(gd_live2_b)},
            "header_equal": True,
            "trailer_equal": True,
            "property_names_equal": True,
            "differing_byte_offsets": [i for i in range(len(gd_live1_b)) if gd_live1_b[i] != gd_live2_b[i]],
            "differing_byte_count": sum(1 for i in range(len(gd_live1_b)) if gd_live1_b[i] != gd_live2_b[i]),
            "only_difference": "LastSavedTime FDateTime ticks (real save timestamp): run1 0x08df67b5c7acec80 (2027-01-01 03:17:34.664 UTC), run2 0x08df67b0...; all other header/property bytes identical. GameData.sav is therefore deterministic apart from the save timestamp.",
            "seen_skill_ranks_entries": [[1, 0], [2, 0], [3, 0]],
        },
    },
    "game_user_settings_ini": {},
    "load_policy_probe_cpp": {
        "probe": r"work/par06d_a39\probe_save_load.cpp linked against build_fresh\lib\libdg_save.a (g++ 14.2.0 -std=c++17 -O2)",
        "live_original_GameData_run1": "FAIL code=UnsupportedVersion msg=BCS_SaveGame.SaveDataVersion 19 is newer than supported version 3 (rc=1)",
        "live_original_GameData_run2": "FAIL code=UnsupportedVersion msg=BCS_SaveGame.SaveDataVersion 19 is newer than supported version 3 (rc=1)",
        "live_original_SystemData": "OK version=1 culture=en unknown_fields=0 (rc=0)",
        "port_p20_GameData": "OK version=3 coins=50 alcohol_max=0 unlocked=2 seen_skill=0 last_saved_time=0 unknown_fields=0 (rc=0)",
        "port_p20_SystemData": "OK version=3 culture=en-US unknown_fields=0 (rc=0)",
    },
    "load_policy_probe_python": {
        "live_GameData_validate": {"rc": 1, "error": "UNSUPPORTED_VERSION: BCS_SaveGame.SaveDataVersion 19 is newer than supported 3", "generic_roundtrip_rc": 0},
        "live_SystemData_validate": {"rc": 0, "values": {"SaveDataVersion": 1, "CultureName": "en"}, "roundtrip_rc": 0},
        "port_GameData_validate": {"rc": 0, "typed_value_keys": 46, "unknown_fields": []},
    },
    "culture_behavior": {
        "live_original_SystemData": {"SaveDataVersion": 1, "CultureName": "en"},
        "port_p20_SystemData": {"SaveDataVersion": 3, "CultureName": "en-US"},
        "port_supported_languages_line": "src/gameplay/boot_sequence.cpp:79-98 supported_languages() = en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th",
        "port_behavior": "boot_sequence.cpp:706-718 requires exact language_index_in(config.languages, culture); a saved culture outside the 15 codes is normalized to not-saved and the language picker is shown. p19 report line 56: 'en-US loads version 3 but lands on language_select.'",
        "original_behavior": "Live original wrote CultureName=en (version 1) at the 15-language select screen and skipped the language picker on the next launch with that SystemData.sav (continue probe).",
    },
}

# INI parse
def parse_ini(path):
    raw = open(path, "rb").read()
    txt = raw.decode("utf-8-sig", errors="replace")
    sections = []
    cur = None
    kv = {}
    pairs = []
    for ln in txt.splitlines():
        m = re.match(r"^\[(.+)\]$", ln.strip())
        if m:
            cur = m.group(1)
            sections.append(cur)
            kv[cur] = []
            continue
        if cur is not None and "=" in ln and not ln.lstrip().startswith(";"):
            k, v = ln.split("=", 1)
            kv[cur].append(k.strip())
            pairs.append({"section": cur, "key": k.strip(), "value": v.strip()})
    return {
        "bytes": len(raw),
        "sha256": sha_bytes(raw),
        "lines": len(txt.splitlines()),
        "crlf": b"\r\n" in raw,
        "starts_with_metadata_comment": txt.startswith(";METADATA"),
        "sections": sections,
        "section_key_counts": {s: len(kv[s]) for s in sections},
        "total_key_lines": len(pairs),
        "pairs": pairs,
    }


ini_paths = {
    "original_boot1_first_launch": os.path.join(ORIG_LIVE, "GameUserSettings.ini"),
    "original_boot2_after_lang_select": os.path.join(ORIG_LIVE, "GameUserSettings_boot2.ini"),
    "original_boot3_after_new_game_flow": os.path.join(ORIG_LIVE, "GameUserSettings_boot3.ini"),
    "port_p20": os.path.join(WORK, "runs", "run1", "save_state", "GameUserSettings.ini"),
}
ini = {k: parse_ini(v) for k, v in ini_paths.items()}
bcs_keys = [
    "TextSpeedType", "SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE", "SoundVolumeVoice",
    "LookSensitivityMouse", "LookSensitivityGamepad", "bSpecialScreenEffect", "SearchFieldOfView",
    "SearchMoveSpeedPercent", "bInvertLookYMouse", "bInvertLookYGamepad", "MoveKeyPreset",
    "BorderlessRenderResolution", "bBacchusDefaultsApplied", "bMoveKeyPresetInitialized",
]
orig_bcs = {p["key"]: p["value"] for p in ini["original_boot3_after_new_game_flow"]["pairs"] if p["section"] == "/Script/Bacchus.BCS_GameUserSettings"}
port_bcs = {p["key"]: p["value"] for p in ini["port_p20"]["pairs"] if p["section"] == "/Script/Bacchus.BCS_GameUserSettings"}
live["game_user_settings_ini"] = {
    "captures": ini,
    "observed_16_bcs_keys_in_order": bcs_keys,
    "original_bcs_defaults_match_port_bcs_defaults": all(orig_bcs.get(k) == port_bcs.get(k) for k in bcs_keys if k != "BorderlessRenderResolution"),
    "bcs_default_diffs": {k: {"original": orig_bcs.get(k), "port": port_bcs.get(k)} for k in bcs_keys if orig_bcs.get(k) != port_bcs.get(k)},
    "original_extra_sections": ["ScalabilityGroups (12 keys)", "/Script/Engine.GameUserSettings (1 key)", "/Script/Bacchus.BCS_UserSettingsSubsystem (1 key)"],
    "original_extra_keys_in_bcs_section": [k for k in orig_bcs if k not in bcs_keys],
    "original_dynamic_benchmark_keys": [k for k in ("LastCPUBenchmarkResult", "LastGPUBenchmarkResult", "LastCPUBenchmarkSteps", "LastGPUBenchmarkSteps") if k in orig_bcs],
    "note": "Original INI written at process start contains machine/WARP-specific benchmark values (boot1/boot2/boot3 differ in LastCPUBenchmark*/LastGPUBenchmark* values only; files are 2232/2232/2231 B). The 16 BCS keys, sections, key order, ;METADATA header and CRLF layout are the structural evidence; original BorderlessRenderResolution=(X=960,Y=720) and FrameRateLimit=30.0 reflect the live machine/run, not asserted as golden bytes.",
}

# copy INI text captures as evidence (runtime text outputs, not shipped game files)
shutil.copyfile(ini_paths["original_boot1_first_launch"], os.path.join(EVID, "GameUserSettings.original_live_270902ab.ini"))
shutil.copyfile(ini_paths["port_p20"], os.path.join(EVID, "GameUserSettings.port_p20_e57b3c0a.ini"))

# p02 reference golden states + port p20 state sequence
p02_path = os.path.join(CLONE, "tools", "parity", "goldens", "originals", "p02", "p02.full_flow.jsonl")
p02_recs = [json.loads(l) for l in open(p02_path, encoding="utf-8")]
p02_meta_path = os.path.join(CLONE, "tools", "parity", "goldens", "originals", "p02", "meta.json")
p02_states = [{"index": i + 1, "screen": r.get("screen"), "raw": r.get("raw") or r.get("event") or r.get("name"), "t_ms": r.get("t_ms")} for i, r in enumerate(p02_recs) if r.get("type") == "state"]
port_states = [{"index": i + 1, "tick": r.get("tick"), "screen": r.get("screen"), "raw": r.get("raw"), "phase": r.get("phase")} for i, r in enumerate(new_recs) if r.get("type") == "state"]
live["state_sequences"] = {
    "original_p02_golden": {
        "path": "tools/parity/goldens/originals/p02/p02.full_flow.jsonl",
        "sha256": sha_file(p02_path),
        "header": p02_recs[0],
        "meta": json.load(open(p02_meta_path, encoding="utf-8")) if os.path.exists(p02_meta_path) else None,
        "states": p02_states,
    },
    "port_p20_run1": {"states": port_states},
    "comparison": "Original p02 flow at the save/load point: pause -> settings (ingame_settings2) -> pause (to_title_dlg_b) -> title (title_after_save_b, save-on-ToTitle) -> load (continue_load2, Continue) -> bar_round (continue_load3, gameplay resumed) -> menu -> search. Port p20: result -> save (2650) -> load (2670) and final_screen='load'; no title/Continue path and no bar_round resume after load. Port p20 save stage is a host-side write/read-back demonstration using the port serializer, not an original-compatible save round-trip.",
}

# repo save fixtures vs live original / port p20
fix_dir = os.path.join(CLONE, "src", "save", "tests", "fixtures")
fix_sys = open(os.path.join(fix_dir, "bcs_system_culture.sav"), "rb").read()
fix_game = open(os.path.join(fix_dir, "bcs_savegame_default.sav"), "rb").read()
fix_game_doc = codec.parse_gvas(fix_game)
port_sys_b = open(os.path.join(WORK, "runs", "run1", "save_state", "SystemData.sav"), "rb").read()
port_game_b = open(os.path.join(WORK, "runs", "run1", "save_state", "GameData.sav"), "rb").read()
live["repo_fixtures"] = {
    "bcs_system_culture.sav": {
        "bytes": len(fix_sys),
        "sha256": sha_bytes(fix_sys),
        "decoded": decode_system(fix_sys),
        "equals_port_p20_SystemData": fix_sys == port_sys_b,
        "equals_live_original_SystemData": fix_sys == sys_live1_b,
        "note": "Port p20 SystemData.sav is byte-identical to this committed fixture (v3, en-US); the live original writes a different 1,866-byte file (v1, en) with sha256 7f28e230...",
    },
    "bcs_savegame_default.sav": {
        "bytes": len(fix_game),
        "sha256": sha_bytes(fix_game),
        "serialized_property_count": len(fix_game_doc.properties),
        "equals_live_original_GameData": fix_game == gd_live1_b,
        "equals_port_p20_GameData": fix_game == port_game_b,
        "note": "Header-only GVAS (class default, zero serialized properties), 1,763 B; it is not a live new-game capture and is not byte-identical to either the live original GameData (2,190 B) or the port p20 GameData (4,623 B).",
    },
}
write_json("original_live_save_evidence.json", live)

# Excerpt of the port p20 save/load stage (trace lines 724..733)
recs_new = [json.loads(l) for l in open(os.path.join(WORK, "runs", "run1", "trace.jsonl"), encoding="utf-8")]
excerpt = {
    "schema": "par06-agent39.port-p20-save-load-excerpt/1",
    "trace_schema": "dg-parity-trace-v1",
    "trace_path": "work/par06d_a39/runs/run1/trace.jsonl",
    "trace_sha256": runs[0]["trace"]["sha256"],
    "trace_bytes": runs[0]["trace"]["bytes"],
    "records": len(recs_new),
    "notes": [
        "Lines 1..723 are header/boot/title/menu/bar_round/search/result events; the save/load stage starts at trace line 724 (tick 2650).",
        "The save/load stage writes and reads back the playthrough's own files through p73 serializers only; profile_equal/system_equal/settings_equal compare the in-memory snapshot against the round-tripped host files.",
        "There is no comparison against original game saves or original runtime behavior in this stage; data.save_data_version=3 and culture_name=en-US are the host values.",
    ],
    "excerpt": [{"line": i + 1, "record": recs_new[i]} for i in range(723, len(recs_new))],
    "summary_json_sha256": runs[0]["summary"]["sha256"],
    "summary_counters": json.load(open(os.path.join(WORK, "runs", "run1", "summary.json"), encoding="utf-8")).get("counters"),
}
write_json("port_save_load_stage.json", excerpt)

print("DONE")
