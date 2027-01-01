#!/usr/bin/env python3
"""par10 P10-C/P10-D audit (agent-53 owner).

Compares the committed p20 trace/golden/AV table and original capture goldens
against a fresh p95 rerun, and audits the PS4 runtime AV wiring in the p95
source tree. Read-only; emits work/par10/p10cd_audit.json + stdout summary.
"""
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(r"C:\dgps4-a53")
WT = ROOT / "work" / "wt_p95"
P = ROOT / "work" / "par10"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_info(path):
    return {"path": str(path), "bytes": os.path.getsize(path), "sha256": sha256_file(path)}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.run(["git", "-C", str(WT), *args], capture_output=True, text=True, encoding="utf-8").stdout.strip()


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def match_lines(rel_path, pattern, limit=12, flags=0):
    path = WT / rel_path
    if not path.exists():
        return {"file": rel_path, "exists": False, "matches": []}
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    regex = re.compile(pattern, flags)
    matches = []
    for idx, line in enumerate(lines, 1):
        if regex.search(line):
            matches.append({"line": idx, "text": line.strip()[:260]})
            if len(matches) >= limit:
                break
    return {"file": rel_path, "exists": True, "matches": matches}


out = {
    "schema": "par10.p10cd-audit/1",
    "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "candidate_source": {
        "worktree": str(WT),
        "head": git("rev-parse", "HEAD"),
        "head_subject": git("log", "-1", "--format=%s"),
        "dirty_tracked_files": len(git("status", "--porcelain").splitlines()),
    },
}

# ---------------- inputs ----------------
fresh_trace_path = P / "p20_trace_rerun.jsonl"
committed_trace_path = WT / "analysis/parity/p20_full_playthrough.trace.jsonl"
golden_path = WT / "analysis/parity/p20_trace_golden.json"
summary_path = P / "p20_summary_rerun.json"
check_golden_path = P / "p20_check_golden_rerun.json"
av_table_path = WT / "analysis/parity/p20_av_cue_table.json"
originals_index_path = WT / "analysis/parity/p20_original_goldens.json"
recovered_path = P / "av_cues_recovered.json"

out["inputs"] = {
    "fresh_trace": file_info(fresh_trace_path),
    "committed_trace": file_info(committed_trace_path),
    "trace_golden": file_info(golden_path),
    "fresh_summary": file_info(summary_path),
    "check_golden_result": file_info(check_golden_path),
    "p20_av_cue_table": file_info(av_table_path),
    "p20_original_goldens": file_info(originals_index_path),
    "p13_av_cues_recovered": file_info(recovered_path),
}

fresh = read_jsonl(fresh_trace_path)
committed = read_jsonl(committed_trace_path)
summary = read_json(summary_path)
check_golden = read_json(check_golden_path)
golden = read_json(golden_path)


def records_by_type(recs):
    return dict(sorted(collections.Counter(r.get("type", "?") for r in recs).items()))


def normalize_record(r):
    """Strip occurrence-order seq numbers so renumbering is not counted as a diff."""
    c = json.loads(json.dumps(r))
    if c.get("type") == "event" and isinstance(c.get("data"), dict):
        c["data"].pop("seq", None)
    return json.dumps(c, sort_keys=True, ensure_ascii=False)


fresh_norm = collections.Counter(normalize_record(r) for r in fresh if r.get("type") not in ("header", "summary"))
committed_norm = collections.Counter(normalize_record(r) for r in committed if r.get("type") not in ("header", "summary"))
only_committed = [json.loads(k) for k in (committed_norm - fresh_norm).elements()]
only_fresh = [json.loads(k) for k in (fresh_norm - committed_norm).elements()]

fresh_av = [r for r in fresh if r.get("type") in ("audio", "video")]
committed_av = [r for r in committed if r.get("type") in ("audio", "video")]
header_equal = fresh[0] == committed[0]
summary_record_fresh = [r for r in fresh if r.get("type") == "summary"]
summary_record_committed = [r for r in committed if r.get("type") == "summary"]

out["trace_compare"] = {
    "fresh": {"sha256": sha256_file(fresh_trace_path), "bytes": os.path.getsize(fresh_trace_path), "records": len(fresh),
              "record_types": records_by_type(fresh)},
    "committed": {"sha256": sha256_file(committed_trace_path), "bytes": os.path.getsize(committed_trace_path),
                  "records": len(committed), "record_types": records_by_type(committed)},
    "golden": {"trace_sha256": golden.get("sha256") or golden.get("trace_sha256"),
               "trace_bytes": golden.get("trace_bytes"), "records": golden.get("records")},
    "fresh_summary_sha256": summary.get("sha256"),
    "fresh_summary_ok": summary.get("ok"),
    "header_equal": header_equal,
    "summary_record_equal": summary_record_fresh == summary_record_committed,
    "audio_video_records_equal_committed_vs_fresh": fresh_av == committed_av,
    "audio_video_record_count": len(fresh_av),
    "normalized_body_only_committed": only_committed,
    "normalized_body_only_fresh": only_fresh,
    "check_golden_against_committed_golden": {
        "pass": check_golden.get("pass"),
        "validation_pass": check_golden.get("validation_pass"),
        "mismatches": check_golden.get("mismatches"),
    },
    "conclusion": "Committed p20 trace/golden are stale relative to p95 tip: fresh rerun adds 1 level_runtime event at "
                  "tick 2571, emits Fam drink intoxication denominators /6 instead of /14 (6 drink records), shifts event "
                  "seq by +1 after tick 2571, and writes a smaller GameData save (4623 B sha 7d65aa32... vs 5752 B sha "
                  "7a3a1ba2...); all 14 audio + 2 video records are byte-identical between committed and fresh traces.",
}

# ---------------- audio/video records + video timeline ----------------
audio_records = [r for r in fresh if r.get("type") == "audio"]
video_records = [r for r in fresh if r.get("type") == "video"]
ticks = sorted(r["tick"] for r in audio_records)
video_play = [r for r in video_records if r.get("action") == "play"]
video_end = [r for r in video_records if r.get("action") == "end"]
tick_rate = 60  # src/boot_harness/boot_harness.h:55 inline constexpr int kTickRate = 60
out["audio_video_records"] = {
    "tick_rate_hz": tick_rate,
    "tick_rate_evidence": "src/boot_harness/boot_harness.h:55 inline constexpr int kTickRate = 60; "
                          "boot_harness.cpp:1323 logo_duration_ticks_ = llround(duration_seconds * kTickRate)",
    "audio_records": audio_records,
    "video_records": video_records,
    "audio_tick_range": [min(ticks), max(ticks)],
    "first_audio_tick": min(ticks),
    "last_audio_tick": max(ticks),
    "video_play_tick": video_play[0]["tick"] if video_play else None,
    "video_end_tick": video_end[0]["tick"] if video_end else None,
    "video_duration_ticks": video_play[0].get("duration_ticks") if video_play else None,
    "video_play_seconds": round(video_play[0]["tick"] / tick_rate, 4) if video_play else None,
    "video_end_seconds": round(video_end[0]["tick"] / tick_rate, 4) if video_end else None,
    "gap_video_end_to_first_audio_ticks": (min(ticks) - video_end[0]["tick"]) if video_end else None,
    "gap_video_end_to_first_audio_seconds": round((min(ticks) - video_end[0]["tick"]) / tick_rate, 4) if video_end else None,
    "video_audio_overlap": bool(video_end and min(ticks) <= video_end[0]["tick"]),
    "video_note": "Only video record is the boot logo T_PRERENDER_OP_EN; CS_EVENT_END03_00 (PlayMovie x3, WaitMovieTime x2) "
                  "has a p20_av_cue_table entry but is not dispatched in the p20 host trace.",
}

# scripts dispatched in the trace (state-tagged event records)
script_dispatches = []
for r in fresh:
    if r.get("type") == "event" and r.get("name") == "script":
        detail = r.get("detail") or (r.get("data", {}).get("detail") if isinstance(r.get("data"), dict) else "")
        script_dispatches.append({"tick": r.get("tick"), "detail": detail,
                                  "state": (r.get("data") or {}).get("state") if isinstance(r.get("data"), dict) else None})
out["trace_script_dispatches"] = script_dispatches
executed_audio_scripts = ["CS_EVENT_000_00", "CS_EVENT_010_00", "CS_EVENT_020_00", "CS_Battle_Win", "CS_Battle_Lose"]
out["executed_audio_scripts"] = executed_audio_scripts
dispatch_by_tick = collections.defaultdict(list)
for d in script_dispatches:
    for s in executed_audio_scripts:
        if d["detail"] and d["detail"].split()[0] == s:
            dispatch_by_tick[d["tick"]].append(s)
out["dispatch_ticks_for_audio_scripts"] = {str(k): sorted(set(v)) for k, v in sorted(dispatch_by_tick.items())}

# ---------------- recovered p13 script commands ----------------
recovered = read_json(recovered_path)
focus_scripts = executed_audio_scripts + ["CS_EVENT_END03_00"]
AUDIO_VIDEO_COMMANDS = {"PlayBGM", "StopBGM", "PlaySE", "StopSE", "SetSEVolume", "SetBGMVolume",
                        "PlayMovie", "PauseMovie", "ResumeMovie", "PreloadMovie", "WaitMovieTime",
                        "HideEnding", "ShowEnding"}
scripts_view = {}
for name in focus_scripts:
    entry = next((s for s in recovered["scripts"] if s.get("basename") == name), None)
    events = [e for e in recovered["cue_events"] if e.get("script_basename") == name]
    commands = []
    for e in events:
        cmd = e.get("command")
        if cmd not in AUDIO_VIDEO_COMMANDS:
            continue
        refs = e.get("asset_refs", [])
        names = [a.get("asset_name") for a in refs]
        cats = [a.get("category") or a.get("kind") for a in refs]
        eff = e.get("effective_properties", {})
        bt = e.get("branch_trail", [])
        unconditional = len(bt) <= 1 and not e.get("blockers") and all(
            (a.get("status") in (None, "resolved")) for a in refs
        )
        commands.append({
            "export_index": e.get("export_index"),
            "command": cmd,
            "action": e.get("action"),
            "asset_names": names,
            "asset_categories": cats,
            "unconditional_top_level": unconditional,
            "branch_depth": len(bt),
            "blockers": e.get("blockers"),
            "effective_properties": eff,
        })
    scripts_view[name] = {
        "cue_counts_by_command": entry.get("cue_counts_by_command") if entry else None,
        "cue_event_count": entry.get("cue_event_count") if entry else None,
        "has_video_cues": entry.get("has_video_cues") if entry else None,
        "commands": commands,
    }
out["recovered_scripts"] = scripts_view

# Compare trace audio records at each tick with unconditional PlayBGM/PlaySE in dispatched scripts
trace_vs_recovered = []
for tick in sorted(set(ticks)):
    at_tick = [r for r in audio_records if r["tick"] == tick]
    snames = sorted(set(dispatch_by_tick.get(tick, [])))
    # scripts dispatched at an earlier tick may still be "executing"; use scripts dispatched at this tick
    unconditional_plays = []
    all_audio_cmds = []
    for s in snames:
        for c in scripts_view[s]["commands"]:
            if c["command"] in ("PlayBGM", "PlaySE"):
                all_audio_cmds.append({"script": s, **{k: c[k] for k in ("export_index", "command", "asset_names",
                                                                         "unconditional_top_level", "branch_depth")}})
                if c["unconditional_top_level"]:
                    unconditional_plays.append({"script": s, "command": c["command"],
                                                "asset": c["asset_names"][0] if c["asset_names"] else None})
    other_typed = []
    for s in snames:
        for c in scripts_view[s]["commands"]:
            if c["command"] in ("StopBGM", "StopSE", "SetBGMVolume", "SetSEVolume", "PlayMovie", "WaitMovieTime", "PauseMovie"):
                other_typed.append({"script": s, "command": c["command"], "export_index": c["export_index"],
                                    "unconditional_top_level": c["unconditional_top_level"],
                                    "effective_properties": c["effective_properties"]})
    trace_view = [{"channel": r["channel"], "cue": r["cue"], "action": r["action"], "loop": r.get("loop"),
                   "volume": r.get("volume")} for r in at_tick]
    # map expected rel cue names
    def cue_matches(asset_name, cue):
        return bool(asset_name) and cue.split("/")[-1].lower() == str(asset_name).lower()
    expected = [{"channel": "bgm" if p["command"] == "PlayBGM" else ("me" if p["asset"] in ("me002", "me004") else "se"),
                 "cue_name": p["asset"], "script": p["script"], "command": p["command"]} for p in unconditional_plays]
    trace_names = [t["cue"].split("/")[-1].lower() for t in trace_view]
    exp_names = [e["cue_name"].lower() for e in expected]
    trace_vs_recovered.append({
        "tick": tick,
        "scripts_dispatched_at_tick": snames,
        "trace_audio_cues": trace_view,
        "recovered_unconditional_play_commands": expected,
        "recovered_branch_dependent_play_commands_omitted": [c for c in all_audio_cmds if not c["unconditional_top_level"]],
        "recovered_non_play_audio_video_commands_not_in_trace": other_typed,
        "expected_names": exp_names,
        "trace_names": trace_names,
        "match_as_multiset": collections.Counter(exp_names) == collections.Counter(trace_names),
        "note": "Trace emits one record per unconditional top-level PlayBGM/PlaySE at the dispatch tick; "
                "no fade/duration/volume/duck/stop fields exist in the record schema.",
    })
out["trace_vs_recovered_by_tick"] = trace_vs_recovered

# duplicate same-cue same-tick plays
cue_tick_counter = collections.Counter((r["tick"], r["channel"], r["cue"]) for r in audio_records)
out["duplicate_same_tick_cues"] = [
    {"tick": k[0], "channel": k[1], "cue": k[2], "count": v} for k, v in sorted(cue_tick_counter.items()) if v > 1
]

# ---------------- p20 AV cue table ----------------
av_table = read_json(av_table_path)
entries = []
for script_name, lst in av_table.get("scripts", {}).items():
    for e in lst:
        entries.append({"script": script_name, **e})
loops = [e for e in entries if e.get("loop")]
non_bgm_loops = [e for e in loops if e.get("channel") != "bgm"]
non_wave = [e for e in entries if e.get("asset") and not e.get("cue")]
out["p20_av_cue_table"] = {
    "counts": av_table.get("counts"),
    "selection": av_table.get("selection"),
    "loop_entries": len(loops),
    "non_bgm_loop_entries": non_bgm_loops,
    "entries_without_catalog_cue": non_wave,
    "loop_mismatch_note": "SC_bgm210_Once (CS_EVENT_END10_00 PlayBGM) is a SoundCue asset with no catalog wave entry; "
                          "port bgm210 catalog entry is loop=true while the asset name is *_Once (not resolved to a wave).",
}

# ---------------- original capture goldens ----------------
orig_idx = read_json(originals_index_path)
orig_captures = []
for cap in orig_idx.get("captures", []):
    g = cap.get("golden", {})
    rel = g.get("path")
    info = {"capture": cap.get("capture"), "kind": cap.get("kind"), "entry_id": cap.get("entry_id"),
            "path": rel, "record_types": g.get("record_types"), "records": g.get("records"),
            "sha256": g.get("sha256")}
    if rel and (WT / rel).exists():
        recs = read_jsonl(WT / rel)
        info["record_types_actual"] = records_by_type(recs)
        info["audio_records"] = sum(1 for r in recs if r.get("type") == "audio")
        info["video_records"] = sum(1 for r in recs if r.get("type") == "video")
        info["audio_cue_like_lines"] = sum(
            1 for r in recs
            if any(k in json.dumps(r).lower() for k in ("playbgm", "playse", "bgm/", "se/"))
        )
        info["file_present"] = True
    else:
        info["file_present"] = False
    orig_captures.append(info)
out["original_capture_goldens"] = {
    "index": str(originals_index_path.relative_to(WT)).replace("\\", "/"),
    "captures": orig_captures,
    "audio_sync_reference_available": any(c.get("audio_records", 0) > 0 for c in orig_captures),
    "conclusion": "The 3 imported original captures contain only state/screenshot/input/event records and zero audio cue "
                  "or audio-clock records; no original runtime audio timing/sync reference exists in the repo.",
}

# ---------------- PS4 runtime AV wiring ----------------
checks = []


def add_check(cid, desc, rel_path, pattern, expect="present", flags=0, limit=12):
    res = match_lines(rel_path, pattern, limit=limit, flags=flags)
    found = bool(res.get("matches"))
    checks.append({
        "id": cid,
        "description": desc,
        "file": rel_path,
        "pattern": pattern,
        "expect": expect,
        "found": found,
        "pass": (found if expect == "present" else not found),
        "matches": res.get("matches", []),
    })


# CueController event drain discarded
add_check("ps4_cue_events_discarded", "PS4 app drains CueController events into (void)cue_events (discarded)",
          "src/ps4_app/runtime_engine.cpp", r"\(void\)cue_events", "present")
add_check("ps4_takeevents_call", "PS4 app calls cue_controller.takeEvents()",
          "src/ps4_app/runtime_engine.cpp", r"takeEvents\(", "present")
add_check("ps4_memory_provider", "PS4 app builds CueController with MemoryCueAssetProvider only",
          "src/ps4_app/runtime_engine.cpp", r"MemoryCueAssetProvider", "present")
# no putClip/putStream in ps4_app
add_check("ps4_no_putclip", "No putClip call in PS4 app", "src/ps4_app/runtime_engine.cpp", r"putClip", "absent")
add_check("ps4_no_putstream", "No putStream call in PS4 app", "src/ps4_app/runtime_engine.cpp", r"putStream", "absent")
add_check("ps4_no_audioservice", "No AudioService in PS4 app", "src/ps4_app/runtime_engine.cpp", r"AudioService", "absent")
add_check("ps4_no_cue_render", "No cue_controller render/renderBlock in PS4 app",
          "src/ps4_app/runtime_engine.cpp", r"cue_controller.*render|renderBlock|audio_service", "absent")
add_check("ps4_port_no_audioservice", "No AudioService in ps4_runtime_ports.cpp",
          "src/ps4_app/ps4_runtime_ports.cpp", r"AudioService|CueController|audio_service", "absent")
add_check("ps4_port_openwithmixer", "PS4 audio device opened with Mixer via openWithMixer",
          "src/ps4_app/ps4_runtime_ports.cpp", r"openWithMixer", "present")
add_check("ps4_port_mixer_ctor", "Mixer constructed in ps4_runtime_ports.cpp",
          "src/ps4_app/ps4_runtime_ports.cpp", r"make_unique<dg::audio::Mixer>|new dg::audio::Mixer", "present")
add_check("ps4_port_mixer_submit", "No per-frame voice/mix submission into impl_->mixer in ps4_runtime_ports.cpp",
          "src/ps4_app/ps4_runtime_ports.cpp", r"impl_->mixer->(submit|render|mix|addVoice|process)|cue_controller|CueController",
          "absent")
add_check("ps4_port_clockobserver", "No setClockObserver in ps4_runtime_ports.cpp",
          "src/ps4_app/ps4_runtime_ports.cpp", r"setClockObserver|submitGrain", "absent")
add_check("ps4_app_cmake_no_audio_service", "dg_ps4_app links dg_audio but not dg_audio_service",
          "src/ps4_app/CMakeLists.txt", r"dg_audio_service", "absent")
add_check("ps4_app_cmake_no_audio_service_alias", "dg_ps4_app does not link dg::audio_service",
          "src/ps4_app/CMakeLists.txt", r"audio_service", "absent")
# video/audio sync wiring
add_check("video_clock_submitgrain_def", "Ps4AudioOutClock::submitGrain defined in ps4_audio_clock.cpp",
          "src/video/ps4_audio_clock.cpp", r"submitGrain", "present")
add_check("runtime_setclockobserver_def", "Ps4AudioRuntime::setClockObserver defined in ps4_audio_runtime.cpp",
          "src/audio/ps4_audio_out_backend/ps4_audio_runtime.cpp", r"setClockObserver", "present")
add_check("ps4_concrete_setclockobserver", "No setClockObserver call in concrete PS4 runtime ports / entry",
          "src/ps4_app/ps4_runtime_ports.cpp", r"setClockObserver", "absent")
add_check("ps4_video_presentation_audio_clock", "PS4 video presentation config uses Ps4AudioOutClock",
          "src/runtime/ps4_video_presentation.cpp", r"Ps4AudioOutClock|AudioSyncMode", "present")
add_check("ps4_video_service_audio_available_default", "VideoService audioAvailable_ defaults to true",
          "src/runtime/video_service.h", r"audioAvailable_\s*=\s*true", "present")
add_check("ps4_video_service_audio_fallback", "VideoService tracks audio fallback/driven stats",
          "src/runtime/video_service.cpp", r"audioFallback|audioDriven|wallDriven", "present")
add_check("ps4_no_video_audio_decode", "No movie audio decode call in ps4_runtime_ports.cpp",
          "src/ps4_app/ps4_runtime_ports.cpp", r"decodeHostMovieAudio|movieAudio|setMovieAudio|decodeAudio", "absent")
add_check("ps4_entry_default_repo_root", "ps4_entry kDefaultRepoRoot=/app0",
          "src/ps4_app/ps4_entry.cpp", r"kDefaultRepoRoot|/app0", "present")
# host_av playback path exists
add_check("host_av_cli_decode", "Host CLI decode path (host-only) exists",
          "src/host_av/host_av_cli.cpp", r"decodeHostMovieAudio|decode", "present")
# rg for global callers of putClip/putStream and setClockObserver in src
def grep_all(pattern, roots=("src",), exclude_substr=()):
    rx = re.compile(pattern)
    hits = []
    for base in roots:
        for path in (WT / base).rglob("*"):
            if path.suffix.lower() not in (".cpp", ".h", ".hpp", ".cc", ".c"):
                continue
            rel = str(path.relative_to(WT)).replace("\\", "/")
            if any(ex in rel for ex in exclude_substr):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if rx.search(line):
                    hits.append({"file": rel, "line": i, "text": line.strip()[:220]})
    return hits


putclip_hits = grep_all(r"\bputClip\b|\bputStream[A-Za-z]*\b")
# exclude declarations/definitions in cue_controller.hpp/.cpp
def is_production(hit):
    f = hit["file"].replace("\\", "/")
    return "/tests/" not in f and not f.endswith(".h") and not f.endswith(".hpp")


putclip_callers = [h for h in putclip_hits if "src/audio/src/cue_controller.cpp" not in h["file"]
                   and "src/audio/include/dg/audio/cue_controller.hpp" not in h["file"]]
putclip_prod_callers = [h for h in putclip_callers if is_production(h)]
clockobs_hits = grep_all(r"\bsetClockObserver\b")
clockobs_callers = [h for h in clockobs_hits if "src/audio/ps4_audio_out_backend/ps4_audio_runtime.cpp" not in h["file"]
                    and "src/audio/ps4_audio_out_backend/ps4_audio_runtime.h" not in h["file"]]
clockobs_prod_callers = [h for h in clockobs_callers if is_production(h)]
submitgrain_hits = grep_all(r"\bsubmitGrain\b")
submitgrain_callers = [h for h in submitgrain_hits if "src/video/ps4_audio_clock.cpp" not in h["file"]
                       and "src/video/ps4_audio_clock.h" not in h["file"]]
submitgrain_prod_callers = [h for h in submitgrain_callers if is_production(h)]
audioservice_hits = grep_all(r"\bAudioService\b")
audio_service_non_audio = [h for h in audioservice_hits if not h["file"].startswith("src/audio/")]

out["wiring_checks"] = checks
out["wiring_global_greps"] = {
    "putClip_putStream_references_all": putclip_hits[:60],
    "putClip_putStream_callers_outside_cue_controller": putclip_callers[:60],
    "putClip_putStream_production_callers": putclip_prod_callers,
    "setClockObserver_references_all": clockobs_hits[:40],
    "setClockObserver_callers_outside_ps4_audio_runtime": clockobs_callers[:40],
    "setClockObserver_production_callers": clockobs_prod_callers,
    "submitGrain_references_all": submitgrain_hits[:40],
    "submitGrain_callers_outside_ps4_audio_clock": submitgrain_callers[:40],
    "submitGrain_production_callers": submitgrain_prod_callers,
    "AudioService_references_outside_src_audio": audio_service_non_audio[:60],
}
for c in checks:
    if "takeEvents" in c["id"] or "cue_events" in c["id"] or "memory_provider" in c["id"] or "add" in c["id"]:
        pass

# extra: production callers of RuntimeEngine / ps4 runtime ports
out["wiring_global_greps"]["runtime_engine_include_hits"] = grep_all(r"runtime_engine\.h|RuntimeEngine",
                                                                    roots=("src/ps4_app",))
out["wiring_global_greps"]["ps4_runtime_ports_audio_lines"] = match_lines(
    "src/ps4_app/ps4_runtime_ports.cpp", r"Mixer|Ps4AudioRuntime|openWithMixer|mixer\.reset|audio runtime", limit=40)
out["wiring_global_greps"]["runtime_engine_audio_lines"] = match_lines(
    "src/ps4_app/runtime_engine.cpp", r"audio_cue_manifest|cue_controller|MemoryCueAssetProvider|takeEvents|audio",
    limit=40)

out["wiring_checks_summary"] = {
    "total": len(checks),
    "passed": sum(1 for c in checks if c["pass"]),
    "failed": [c["id"] for c in checks if not c["pass"]],
}

out_path = P / "p10cd_audit.json"
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)
print("wrote", out_path, os.path.getsize(out_path), "bytes sha256", sha256_file(out_path))
print("trace: fresh", len(fresh), "committed", len(committed), "audio/video equal", fresh_av == committed_av)
print("check_golden pass", check_golden.get("pass"), "mismatches", len(check_golden.get("mismatches", [])))
print("only_committed", len(only_committed), "only_fresh", len(only_fresh))
for r in only_committed:
    print("  C-only", json.dumps(r, ensure_ascii=False)[:200])
for r in only_fresh:
    print("  F-only", json.dumps(r, ensure_ascii=False)[:200])
print("trace_vs_recovered match:", [(x["tick"], x["match_as_multiset"], x["scripts_dispatched_at_tick"]) for x in trace_vs_recovered])
print("original captures audio records:", [(c.get("capture"), c.get("audio_records"), c.get("video_records")) for c in orig_captures])
print("wiring checks:", out["wiring_checks_summary"])
print("putClip/putStream callers outside cue_controller:", len(putclip_callers), "production:", len(putclip_prod_callers))
print("setClockObserver callers outside ps4_audio_runtime:", len(clockobs_callers), "production:", len(clockobs_prod_callers))
print("submitGrain callers outside ps4_audio_clock:", len(submitgrain_callers), "production:", len(submitgrain_prod_callers))
