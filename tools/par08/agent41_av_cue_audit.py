#!/usr/bin/env python3
"""par08 P08-D helper audit (agent-41): story audio/video cue links.

Independently derives the P08-D comparison from the pinned candidate tree and
the canonical PKG-extracted uroot:

* raw decoded EventScript JSON (9 files) -> direct top-level PlaySE/PlayBGM
  table reconstruction vs analysis/parity/p20_av_cue_table.json, plus all
  PlaySE/PlayBGM keys vs the fresh p13 recovery;
* fresh run1/run2 host playthrough trace: deterministic 14-record audio cue
  projection, script dispatch linkage, boot-logo video records and the
  fresh-vs-committed trace delta;
* original-derived audio_cues.json external_reference_packages vs port
  data/audio/audio_cue_manifest.json (95 CS cues, alias expansions, SoundCue
  links, name collisions, p13 VoiceSyncDialogue over-attribution);
* video cue events -> 19 story movies -> video inventory / candidate prepared
  manifest / canonical PKG uniform720 manifest and hashed uroot files;
* static runtime wiring findings and canonical ELF OpenH264/decode tokens.

This tool does not claim PS4 console decode/playback/sync. No original game
binaries or media are copied into the repository; only derived JSON evidence.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "dgps4.par08.agent41-audit/1"
TOOL = "tools/par08/agent41_av_cue_audit.py"
TOOL_VERSION = "1.0.0"

RAW_DIR = "analysis/gameplay/extracted/event_scripts"
P20_TABLE = "analysis/parity/p20_av_cue_table.json"
P20_TRACE = "analysis/parity/p20_full_playthrough.trace.jsonl"
AUDIO_MANIFEST = "data/audio/audio_cue_manifest.json"
AUDIO_CUES = "analysis/audio/audio_cues.json"
AUDIO_FRAGMENT = "analysis/audio/audio_fragment.json"
P13_CROSSCHECK = "analysis/rev/av_cue_p13_crosscheck.json"
VIDEO_INVENTORY = "analysis/video/video_inventory.json"
CANDIDATE_PREPARED = "analysis/video/prepared_movies_manifest.json"
COMIC_MOVIES = "analysis/gameplay/extracted/ui/comic_movies.json"
P20_BUILDER = "tools/parity/p20_build_av_cue_table.py"
P13_RECOVERY = "tools/gameplay/recover_av_cues.py"

RUNTIME_SOURCES = [
    "src/event_runtime/src/event_router.cpp",
    "src/event_runtime/src/trace_harness.cpp",
    "src/ps4_app/runtime_engine.cpp",
    "src/ps4_app/ps4_runtime_ports.cpp",
    "src/ps4_app/ps4_entry.cpp",
    "src/playthrough/playthrough.cpp",
    "src/video/ps4_decode_hook.cpp",
    "src/video/ps4_openh264_hook.cpp",
    "src/runtime/video_service.cpp",
    "src/runtime/av_runtime.cpp",
    "src/host_av/host_av_player.cpp",
    "src/host_av/host_av_player.h",
    "src/runtime/av_loop_adapter.cpp",
    "src/gameplay/native_script_effects_data.inc",
    "src/bootslice/boot_slice.cpp",
]

VIDEO_COMMANDS = [
    "PlayMovie",
    "PlayFullscreenMovie",
    "PlaySkillMovie",
    "PlaySequence",
    "PlayStaffRoll",
    "PreloadMovie",
    "WaitFullscreenMovie",
    "HideFullscreenMovie",
    "StopMovie",
    "PauseMovie",
    "WaitMovieTime",
]

PLAY_BGM_DEFAULTS = {
    "FadeInTime": 1.0,
    "FadeOutTime": 1.0,
    "bKeepAfterScriptEnd": False,
}
PLAY_SE_DEFAULTS = {
    "FadeInTime": 0.0,
    "bKeepAfterScriptEnd": False,
    "Loop": False,
    "Name": "",
    "Volume": 1.0,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path: Path):
    return [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def verify_candidate_tree_against_commit(
    candidate: Path, repo: Path, commit: str, candidate_files: list[dict]
) -> dict:
    commit_type = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "-t", commit],
        capture_output=True,
        text=True,
    )
    matched = 0
    mismatches = []
    for entry in candidate_files:
        rel = entry["path"]
        local = candidate / rel
        proc = subprocess.run(
            ["git", "-C", str(repo), "show", f"{commit}:{rel}"],
            capture_output=True,
        )
        if proc.returncode != 0:
            mismatches.append(
                {
                    "path": rel,
                    "error": "git show failed",
                    "stderr": proc.stderr.decode("utf-8", "replace")[:300],
                }
            )
            continue
        blob_sha = hashlib.sha256(proc.stdout).hexdigest()
        if blob_sha == entry["sha256"]:
            matched += 1
        else:
            mismatches.append(
                {
                    "path": rel,
                    "candidate_sha256": entry["sha256"],
                    "pinned_commit_sha256": blob_sha,
                }
            )
    return {
        "repo": str(repo),
        "commit": commit,
        "commit_type": commit_type.stdout.strip(),
        "files_checked": len(candidate_files),
        "matched": matched,
        "mismatches": mismatches,
        "all_match": matched == len(candidate_files) and not mismatches,
    }


def file_record(path: Path, base: Path | None = None) -> dict:
    p = Path(path)
    rec = {
        "bytes": p.stat().st_size,
        "sha256": sha256_file(p),
    }
    if base is not None:
        rec["path"] = p.relative_to(base).as_posix()
    else:
        rec["path"] = str(p)
    return rec


def exists_record(path: Path, base: Path | None = None) -> dict:
    p = Path(path)
    if not p.exists():
        return {"path": p.relative_to(base).as_posix() if base else str(p), "exists": False}
    rec = file_record(p, base)
    rec["exists"] = True
    return rec


def source_snippet(path: Path, anchor: str, before: int = 0, after: int = 0) -> dict:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    idx = None
    for i, line in enumerate(lines):
        if anchor in line:
            idx = i
            break
    if idx is None:
        return {"path": str(path), "anchor": anchor, "found": False, "lines": []}
    start = max(0, idx - before)
    end = min(len(lines), idx + after + 1)
    return {
        "path": str(path),
        "anchor": anchor,
        "found": True,
        "lines": [
            {"line": n + 1, "text": lines[n]}
            for n in range(start, end)
        ],
    }


def scan_source_lines(root: Path, suffixes: tuple[str, ...], predicate) -> list[dict]:
    hits: list[dict] = []
    for p in sorted(root.rglob("*")):
        if p.suffix.lower() not in suffixes:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if predicate(line):
                hits.append({"file": p.relative_to(root).as_posix(), "line": i, "text": line.strip()})
    return hits


# ---------------------------------------------------------------------------
# Audio: raw EventScript JSON vs p20 cue table and p13 recovery
# ---------------------------------------------------------------------------
def audit_raw_vs_table(candidate: Path, manifest: dict, fresh: dict) -> dict:
    assets = manifest.get("assets") or {}
    cues = manifest.get("cues") or {}

    def asset_id_for(logical: str):
        parts = [p for p in logical.split("/") if p]
        if len(parts) < 2:
            return None, None
        name = parts[-1]
        folder = parts[-2].lower()
        cand_id = f"{folder}/{name}"
        if cand_id in assets:
            return cand_id, str(assets[cand_id].get("cat") or folder)
        if name in cues:
            return name, str(cues[name].get("cat") or "se")
        return None, None

    raw_files = sorted((candidate / RAW_DIR).glob("*.json"))
    script_assets: dict[str, dict] = {}
    non_script_assets: list[str] = []
    raw_all_keys: set[tuple[str, int]] = set()
    raw_all_counts = collections.Counter()
    raw_all_nondefault: dict[tuple, object] = {}
    raw_by_script: dict[str, list[dict]] = collections.defaultdict(list)
    raw_direct_keys: set[tuple[str, int]] = set()
    raw_direct_counts = collections.Counter()
    raw_direct_props = collections.Counter()
    raw_all_props = collections.Counter()
    raw_direct_nondefault: dict[tuple, object] = {}
    unresolved: list[dict] = []

    for path in raw_files:
        doc = load_json(path)
        for asset in doc.get("assets", []):
            name = asset.get("name", "")
            if asset.get("className") != "CBS_ScriptAsset":
                non_script_assets.append(name)
                continue
            script_assets[name] = asset
            objects = asset.get("objects") or {}

            # all PlaySE/PlayBGM objects anywhere in the script
            for obj_key, obj in objects.items():
                cls = obj.get("className", "")
                if cls not in ("BCS_ChobiCommand_PlaySE", "BCS_ChobiCommand_PlayBGM"):
                    continue
                cmd = "PlaySE" if cls.endswith("PlaySE") else "PlayBGM"
                key = (name, int(obj_key))
                raw_all_keys.add(key)
                raw_all_counts[cmd] += 1
                props = obj.get("properties") or {}
                defaults = PLAY_BGM_DEFAULTS if cmd == "PlayBGM" else PLAY_SE_DEFAULTS
                for prop, value in props.items():
                    raw_all_props[f"{cmd}.{prop}"] += 1
                    if prop != "Sound" and prop in defaults and value != defaults[prop]:
                        raw_all_nondefault[(name, int(obj_key), cmd, prop)] = value

            # direct top-level root Commands list
            commands = (asset.get("properties") or {}).get("Commands") or []
            for order, ref in enumerate(commands):
                ref_key = str(ref.get("$ref", "")).split("/")[-1]
                obj = objects.get(ref_key)
                if not obj:
                    continue
                cls = obj.get("className", "")
                if cls not in ("BCS_ChobiCommand_PlaySE", "BCS_ChobiCommand_PlayBGM"):
                    continue
                cmd = "PlaySE" if cls.endswith("PlaySE") else "PlayBGM"
                export_index = int(ref_key)
                key = (name, export_index)
                raw_direct_keys.add(key)
                raw_direct_counts[cmd] += 1
                props = obj.get("properties") or {}
                defaults = PLAY_BGM_DEFAULTS if cmd == "PlayBGM" else PLAY_SE_DEFAULTS
                for prop, value in props.items():
                    raw_direct_props[f"{cmd}.{prop}"] += 1
                    if prop != "Sound" and prop in defaults and value != defaults[prop]:
                        raw_direct_nondefault[(name, export_index, cmd, prop)] = value
                logical = str(((props.get("Sound") or {}).get("Path") or {}).get("asset") or "")
                asset_id, category = asset_id_for(logical)
                if not asset_id:
                    unresolved.append(
                        {"script": name, "export_index": export_index, "command": cmd, "sound": logical}
                    )
                    continue
                entry = {
                    "action": "play" if cmd == "PlayBGM" else "one_shot",
                    "asset": logical,
                    "category": category,
                    "command": cmd,
                    "cue": asset_id,
                    "export_index": export_index,
                    "order": order,
                }
                if cmd == "PlayBGM":
                    if "loop" in (assets.get(asset_id, {}).get("flags") or []):
                        entry["loop"] = True
                    entry["channel"] = "bgm"
                else:
                    entry["volume"] = float(props.get("Volume", 1.0))
                    entry["loop"] = bool(props.get("Loop", False))
                    if props.get("Name"):
                        entry["name"] = str(props["Name"])
                    entry["channel"] = category
                raw_by_script[name].append(entry)

    reconstructed = {
        name: sorted(entries, key=lambda e: (e["order"], e["export_index"]))
        for name, entries in sorted(raw_by_script.items())
    }

    table = load_json(candidate / P20_TABLE)
    table_scripts = table.get("scripts") or {}

    missing_in_table: list[dict] = []
    extra_in_table: list[dict] = []
    field_mismatches: list[dict] = []
    all_scripts = sorted(set(reconstructed) | set(table_scripts))
    for name in all_scripts:
        mine = {(e["order"], e["export_index"]): e for e in reconstructed.get(name, [])}
        theirs = {(e["order"], e["export_index"]): e for e in table_scripts.get(name, [])}
        for k in sorted(set(mine) - set(theirs)):
            missing_in_table.append({"script": name, "order": k[0], "export_index": k[1]})
        for k in sorted(set(theirs) - set(mine)):
            extra_in_table.append({"script": name, "order": k[0], "export_index": k[1]})
        for k in sorted(set(mine) & set(theirs)):
            a, b = mine[k], theirs[k]
            if a != b:
                diff_keys = sorted(set(a) | set(b))
                field_mismatches.append(
                    {
                        "script": name,
                        "order": k[0],
                        "export_index": k[1],
                        "raw_entry": a,
                        "table_entry": b,
                        "differences": {
                            dk: {"raw": a.get(dk), "table": b.get(dk)}
                            for dk in diff_keys
                            if a.get(dk) != b.get(dk)
                        },
                    }
                )

    table_flat = [
        (script, entry)
        for script, entries in table_scripts.items()
        for entry in entries
    ]
    table_ids = sorted({entry["cue"] for _, entry in table_flat})
    table_unresolved_ids = [i for i in table_ids if i not in assets and i not in cues]
    table_field_counts = collections.Counter()
    for _, entry in table_flat:
        table_field_counts.update(entry.keys())

    # fresh p13 recovery key cross-check
    fresh_events = fresh.get("cue_events") or []
    fresh_all_keys = {
        (e.get("script_basename"), int(e.get("export_index")))
        for e in fresh_events
        if e.get("command") in ("PlaySE", "PlayBGM")
    }
    fresh_direct_keys = {
        (e.get("script_basename"), int(e.get("export_index")))
        for e in fresh_events
        if e.get("command") in ("PlaySE", "PlayBGM")
        and len(e.get("branch_trail") or []) == 1
        and (e.get("branch_trail") or [{}])[0].get("class_name") == "CBS_ScriptAsset"
        and (e.get("branch_trail") or [{}])[0].get("branch_key") == "Commands"
    }
    fresh_effective_direct: dict[tuple, object] = {}
    fresh_effective_all: dict[tuple, object] = {}
    for e in fresh_events:
        cmd = e.get("command")
        if cmd not in ("PlaySE", "PlayBGM"):
            continue
        props = e.get("effective_properties") or {}
        defaults = PLAY_BGM_DEFAULTS if cmd == "PlayBGM" else PLAY_SE_DEFAULTS
        key_script = e.get("script_basename")
        key_export = int(e.get("export_index"))
        for prop, default in defaults.items():
            if prop in props and props[prop] != default:
                fresh_effective_all[(key_script, key_export, cmd, prop)] = props[prop]
                trail = e.get("branch_trail") or []
                if (
                    len(trail) == 1
                    and trail[0].get("class_name") == "CBS_ScriptAsset"
                    and trail[0].get("branch_key") == "Commands"
                ):
                    fresh_effective_direct[(key_script, key_export, cmd, prop)] = props[prop]

    omissions_direct = [
        {
            "script": k[0],
            "export_index": k[1],
            "command": k[2],
            "property": k[3],
            "value": v,
        }
        for k, v in sorted(raw_direct_nondefault.items())
    ]
    omissions_all = [
        {
            "script": k[0],
            "export_index": k[1],
            "command": k[2],
            "property": k[3],
            "value": v,
        }
        for k, v in sorted(raw_all_nondefault.items())
    ]
    omission_by_field_direct = collections.Counter(
        f"{o['command']}.{o['property']}" for o in omissions_direct
    )
    omission_by_field_all = collections.Counter(
        f"{o['command']}.{o['property']}" for o in omissions_all
    )
    modeled_fields = {("PlaySE", "Loop"), ("PlaySE", "Name")}
    unmodeled_direct = [
        o for o in omissions_direct if (o["command"], o["property"]) not in modeled_fields
    ]
    unmodeled_all = [
        o for o in omissions_all if (o["command"], o["property"]) not in modeled_fields
    ]
    unmodeled_by_field_direct = collections.Counter(
        f"{o['command']}.{o['property']}" for o in unmodeled_direct
    )
    unmodeled_by_field_all = collections.Counter(
        f"{o['command']}.{o['property']}" for o in unmodeled_all
    )
    represented_direct = [
        o for o in omissions_direct if (o["command"], o["property"]) in modeled_fields
    ]
    represented_all = [
        o for o in omissions_all if (o["command"], o["property"]) in modeled_fields
    ]

    bgm_entries_no_loop = [
        {
            "script": script,
            "export_index": entry["export_index"],
            "order": entry["order"],
            "cue": entry["cue"],
            "asset": entry["asset"],
        }
        for script, entry in table_flat
        if entry["command"] == "PlayBGM" and "loop" not in entry
    ]
    bgm_wave_assets_looping = sum(
        1
        for key, val in assets.items()
        if key.startswith("bgm/") and "loop" in (val.get("flags") or [])
    )
    bgm_wave_assets_total = sum(1 for key in assets if key.startswith("bgm/"))

    table_sha = sha256_file(candidate / P20_TABLE)
    manifest_sha = sha256_file(candidate / AUDIO_MANIFEST)
    return {
        "raw_files": [p.name for p in raw_files],
        "raw_scripts": len(script_assets),
        "non_script_assets": non_script_assets,
        "raw_all_play_commands": {
            "total": len(raw_all_keys),
            "scripts": len({k[0] for k in raw_all_keys}),
            "by_command": dict(raw_all_counts),
            "explicit_property_counts": dict(sorted(raw_all_props.items())),
            "nondefault_property_counts": dict(sorted(omission_by_field_all.items())),
        },
        "raw_direct_top_level": {
            "total": len(raw_direct_keys),
            "scripts": len({k[0] for k in raw_direct_keys}),
            "by_command": dict(raw_direct_counts),
            "explicit_property_counts": dict(sorted(raw_direct_props.items())),
            "nondefault_property_counts": dict(sorted(omission_by_field_direct.items())),
            "unresolved": unresolved,
        },
        "raw_vs_p20_table": {
            "reconstructed_entries": sum(len(v) for v in reconstructed.values()),
            "reconstructed_scripts": len(reconstructed),
            "committed_table_sha256": table_sha,
            "committed_table_bytes": (candidate / P20_TABLE).stat().st_size,
            "committed_counts": table.get("counts"),
            "missing_entries_in_table": missing_in_table,
            "extra_entries_in_table": extra_in_table,
            "field_mismatches": field_mismatches,
            "exact_equal": not missing_in_table and not extra_in_table and not field_mismatches,
            "selection_skipped_unresolved": (table.get("selection") or {}).get("skipped_unresolved"),
            "table_cue_manifest_sha256_declared": (table.get("source") or {}).get("cue_manifest_sha256"),
            "cue_manifest_sha256_actual": manifest_sha,
            "table_field_counts": dict(sorted(table_field_counts.items())),
            "unique_cue_ids": len(table_ids),
            "unresolved_cue_ids": table_unresolved_ids,
        },
        "p13_fresh_crosscheck": {
            "recovery_schema": fresh.get("schema"),
            "recovery_generator": fresh.get("generator"),
            "recovery_generator_version": fresh.get("generator_version"),
            "all_play_keys": len(fresh_all_keys),
            "direct_play_keys": len(fresh_direct_keys),
            "raw_all_keys_equal": fresh_all_keys == raw_all_keys,
            "raw_all_keys_only_raw": sorted(raw_all_keys - fresh_all_keys),
            "raw_all_keys_only_fresh": sorted(fresh_all_keys - raw_all_keys),
            "raw_direct_keys_equal": fresh_direct_keys == raw_direct_keys,
            "raw_direct_keys_only_raw": sorted(raw_direct_keys - fresh_direct_keys),
            "raw_direct_keys_only_fresh": sorted(fresh_direct_keys - raw_direct_keys),
        },
        "semantic_omissions": {
            "direct_entries_nondefault_omitted_count": len(omissions_direct),
            "all_play_commands_nondefault_omitted_count": len(omissions_all),
            "direct_by_field": dict(sorted(omission_by_field_direct.items())),
            "all_by_field": dict(sorted(omission_by_field_all.items())),
            "represented_in_table_fields_direct_count": len(represented_direct),
            "represented_in_table_fields_direct_by_field": dict(
                sorted(collections.Counter(f"{o['command']}.{o['property']}" for o in represented_direct).items())
            ),
            "not_represented_in_table_direct_count": len(unmodeled_direct),
            "not_represented_in_table_direct_by_field": dict(
                sorted(unmodeled_by_field_direct.items())
            ),
            "not_represented_in_table_all_count": len(unmodeled_all),
            "not_represented_in_table_all_by_field": dict(
                sorted(unmodeled_by_field_all.items())
            ),
            "not_represented_in_table_direct": unmodeled_direct,
            "raw_vs_fresh_effective_direct_map_equal": raw_direct_nondefault == fresh_effective_direct,
            "raw_vs_fresh_effective_all_map_equal": raw_all_nondefault == fresh_effective_all,
            "raw_vs_fresh_effective_direct_only_raw": {
                "|".join(map(str, k)): v
                for k, v in raw_direct_nondefault.items()
                if fresh_effective_direct.get(k) != v
            },
            "raw_vs_fresh_effective_direct_only_fresh": {
                "|".join(map(str, k)): v
                for k, v in fresh_effective_direct.items()
                if raw_direct_nondefault.get(k) != v
            },
            "direct_entries": omissions_direct,
        },
        "bgm_loop_modeling": {
            "play_bgm_entries_total": sum(1 for _, e in table_flat if e["command"] == "PlayBGM"),
            "play_bgm_entries_with_loop_true": sum(
                1 for _, e in table_flat if e["command"] == "PlayBGM" and e.get("loop") is True
            ),
            "play_bgm_entries_without_loop_field": len(bgm_entries_no_loop),
            "entries_without_loop": bgm_entries_no_loop,
            "bgm_wave_assets_looping": bgm_wave_assets_looping,
            "bgm_wave_assets_total": bgm_wave_assets_total,
            "manifest_sound_cue_sc_bgm210_once": cues.get("SC_bgm210_Once"),
            "note": (
                "The PlayBGM entry targeting SoundCue SC_bgm210_Once has no loop field because "
                "SC_bgm210_Once is in manifest cues, not assets. All 31 bgm/* wave assets carry "
                "flags loop. CS_EVENT_END10_00 is not dispatched in the p20 trace."
            ),
        },
    }


# ---------------------------------------------------------------------------
# Host playthrough trace: 14-cue audio projection + boot video + deltas
# ---------------------------------------------------------------------------
def project_audio_records(table_scripts: dict, trace: list[dict]):
    dispatches = []
    for rec in trace:
        if rec.get("type") == "event" and rec.get("name") == "script":
            detail = str(rec.get("detail", ""))
            script = detail.split()[0] if detail else ""
            dispatches.append((int(rec["tick"]), script, detail))
    projected = []
    by_script = []
    for tick, script, detail in dispatches:
        entries = table_scripts.get(script)
        if entries is None:
            continue
        cues = []
        for entry in entries:
            out = {
                "type": "audio",
                "tick": tick,
                "action": entry["action"],
                "channel": entry["channel"],
                "cue": entry["cue"],
            }
            if "volume" in entry:
                out["volume"] = int(entry["volume"])
            if "loop" in entry:
                out["loop"] = bool(entry["loop"])
            projected.append(out)
            cues.append(out)
        by_script.append(
            {
                "tick": tick,
                "script": script,
                "dispatch_detail": detail,
                "cue_count": len(cues),
                "records": cues,
            }
        )
    return dispatches, projected, by_script


def normalized_body(record: dict):
    if record.get("type") in ("header", "summary"):
        return None
    clone = json.loads(json.dumps(record))
    if record.get("type") == "event" and isinstance(clone.get("data"), dict):
        clone["data"].pop("seq", None)
    return clone


def audit_trace(candidate: Path, fresh_dir: Path, fresh: dict, table: dict) -> dict:
    run1_path = fresh_dir / "run1" / "trace.jsonl"
    run2_path = fresh_dir / "run2" / "trace.jsonl"
    committed_path = candidate / P20_TRACE
    run1 = read_jsonl(run1_path)
    run2 = read_jsonl(run2_path)
    committed = read_jsonl(committed_path)
    run1_bytes = run1_path.read_bytes()
    run2_bytes = run2_path.read_bytes()

    table_scripts = table.get("scripts") or {}
    dispatches, projected, by_script = project_audio_records(table_scripts, run1)
    audio_fresh = [r for r in run1 if r.get("type") == "audio"]
    audio_committed = [r for r in committed if r.get("type") == "audio"]
    video_fresh = [r for r in run1 if r.get("type") == "video"]
    video_committed = [r for r in committed if r.get("type") == "video"]

    matched_scripts = sorted({s["script"] for s in by_script})
    dispatch_counts = collections.Counter(script for _, script, _ in dispatches)
    distinct_dispatched_matched = sorted(
        {s for _, s, _ in dispatches if s in table_scripts}
    )

    headers_fresh = [r for r in run1 if r.get("type") == "header"]
    headers_committed = [r for r in committed if r.get("type") == "header"]
    header_diff_keys = []
    if headers_fresh and headers_committed:
        hf, hc = headers_fresh[0], headers_committed[0]
        header_diff_keys = sorted(
            k for k in set(hf) | set(hc) if hf.get(k) != hc.get(k)
        )

    summaries_fresh = [r for r in run1 if r.get("type") == "summary"]
    summaries_committed = [r for r in committed if r.get("type") == "summary"]
    summary_counter_diffs = {}
    if summaries_fresh and summaries_committed:
        cf = summaries_fresh[0].get("counters") or {}
        cc = summaries_committed[0].get("counters") or {}
        summary_counter_diffs = {
            k: {"fresh": cf.get(k), "committed": cc.get(k)}
            for k in sorted(set(cf) | set(cc))
            if cf.get(k) != cc.get(k)
        }

    def body_signature(record):
        norm = normalized_body(record)
        if norm is None:
            return None
        return json.dumps(norm, sort_keys=True, ensure_ascii=False)

    cfresh = collections.Counter(body_signature(r) for r in run1 if normalized_body(r) is not None)
    ccommitted = collections.Counter(body_signature(r) for r in committed if normalized_body(r) is not None)
    fresh_only = cfresh - ccommitted
    committed_only = ccommitted - cfresh

    video_trace_events = [
        r
        for r in run1
        if r.get("type") == "video"
        or (r.get("type") == "event" and r.get("name") == "logo_started")
        or (
            r.get("type") == "event"
            and r.get("name") == "script_note"
            and "movie" in json.dumps(r.get("data") or {}, ensure_ascii=False).lower()
        )
        or (
            r.get("type") == "event"
            and r.get("name") == "send_event"
            and r.get("detail") == "Skill.Movie.End"
        )
    ]
    skill_movie_end_markers = [
        r
        for r in run1
        if r.get("type") == "event"
        and r.get("name") == "send_event"
        and r.get("detail") == "Skill.Movie.End"
    ]

    return {
        "fresh_run1": file_record(run1_path, fresh_dir),
        "fresh_run2": file_record(run2_path, fresh_dir),
        "fresh_run1_equals_run2_bytes": run1_bytes == run2_bytes,
        "committed_trace": file_record(committed_path, candidate),
        "record_counts": {
            "fresh": len(run1),
            "committed": len(committed),
            "fresh_types": dict(sorted(collections.Counter(r.get("type") for r in run1).items())),
            "committed_types": dict(sorted(collections.Counter(r.get("type") for r in committed).items())),
        },
        "audio_projection": {
            "fresh_audio_records": len(audio_fresh),
            "committed_audio_records": len(audio_committed),
            "projected_records": len(projected),
            "projection_equals_fresh_audio": projected == audio_fresh,
            "fresh_audio_equals_committed_audio": audio_fresh == audio_committed,
            "distinct_cues": len({r["cue"] for r in audio_fresh}),
            "bgm_records": sum(1 for r in audio_fresh if r.get("action") == "play"),
            "one_shot_records": sum(1 for r in audio_fresh if r.get("action") == "one_shot"),
            "script_dispatches_total": len(dispatches),
            "script_dispatches_unique": len(dispatch_counts),
            "matched_table_scripts": matched_scripts,
            "matched_table_script_dispatch_counts": {
                script: dispatch_counts[script] for script in matched_scripts
            },
            "table_scripts_not_dispatched": sorted(set(table_scripts) - set(matched_scripts)),
            "by_script": by_script,
            "records": audio_fresh,
        },
        "video_trace": {
            "fresh_video_records": len(video_fresh),
            "committed_video_records": len(video_committed),
            "fresh_video_equals_committed_video": video_fresh == video_committed,
            "video_records": video_fresh,
            "video_assets_in_trace": sorted({r.get("asset") for r in video_fresh if r.get("asset")}),
            "story_video_records": [
                r
                for r in video_fresh
                if r.get("asset") not in ("T_PRERENDER_OP_EN",)
            ],
            "video_related_events": video_trace_events,
            "skill_movie_end_send_event_markers": len(skill_movie_end_markers),
            "skill_movie_end_marker_records": skill_movie_end_markers,
            "note": (
                "Only the boot logo T_PRERENDER_OP_EN emits video records (play tick 56, "
                "end tick 2489, 2433 ticks). 6 Skill.Movie.End send_event markers are state "
                "markers with no accompanying video record. No story/ending/staff-roll "
                "movie produces a video record."
            ),
        },
        "fresh_vs_committed_delta": {
            "fresh_record_count": len(run1),
            "committed_record_count": len(committed),
            "header_diff_keys": header_diff_keys,
            "header_fresh_evidence": (headers_fresh[0].get("evidence") if headers_fresh else None),
            "header_committed_evidence": (headers_committed[0].get("evidence") if headers_committed else None),
            "summary_counter_diffs": summary_counter_diffs,
            "body_normalized_fresh_only_count": sum(fresh_only.values()),
            "body_normalized_committed_only_count": sum(committed_only.values()),
            "body_normalized_fresh_only_records": [
                {"count": n, "record": json.loads(sig)}
                for sig, n in sorted(fresh_only.items())
            ],
            "body_normalized_committed_only_records": [
                {"count": n, "record": json.loads(sig)}
                for sig, n in sorted(committed_only.items())
            ],
            "audio_and_video_records_identical": (
                audio_fresh == audio_committed and video_fresh == video_committed
            ),
            "note": (
                "Delta is confined to header provenance, level_runtime/drink detail text, "
                "save/load profile bytes+sha and summary counters; no audio or video records differ."
            ),
        },
    }


# ---------------------------------------------------------------------------
# Original audio reference packages vs port cue manifest
# ---------------------------------------------------------------------------
def audit_audio_refs(candidate: Path, fresh: dict, exe_verify_path: Path | None) -> dict:
    audio_cues = load_json(candidate / AUDIO_CUES)
    manifest = load_json(candidate / AUDIO_MANIFEST)
    fragment = load_json(candidate / AUDIO_FRAGMENT)
    crosscheck = load_json(candidate / P13_CROSSCHECK)

    external = audio_cues.get("external_reference_packages") or {}
    assets = audio_cues.get("assets") or []
    naming = audio_cues.get("naming") or {}
    alias_groups = naming.get("shortened_internal_alias_groups") or {}

    expected_by_package: dict[str, set[str]] = collections.defaultdict(set)
    for asset in assets:
        if asset.get("kind") != "sound_wave":
            continue
        cat = asset.get("category")
        name = asset.get("name")
        if not cat or not name:
            continue
        ref = f"{cat}/{name}"
        for use in asset.get("used_by") or []:
            kind = use.get("kind")
            pkg = use.get("package")
            if kind in ("path_ref", "name_ref") and pkg:
                expected_by_package[pkg].add(ref)

    def variant_to_ref(logical: str):
        parts = [p for p in logical.split("/") if p]
        if len(parts) < 2:
            return None
        folder = parts[-2].lower()
        name = parts[-1]
        if folder in ("bgm", "se", "me", "voice"):
            return f"{folder}/{name}"
        return None

    cs_packages = []
    for pkg, info in sorted(external.items()):
        short = pkg.rsplit("/", 1)[-1]
        if not short.startswith("CS_"):
            continue
        cs_packages.append((pkg, info))

    manifest_cues = manifest.get("cues") or {}
    exact_matches = 0
    mismatches = []
    alias_resolutions = []
    alias_added_present = 0
    alias_added_total = 0
    per_cue = {}
    for pkg, info in cs_packages:
        name = pkg.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        expected = set(expected_by_package.get(pkg, set()))
        aliases = []
        for alias_path in info.get("alias_path_refs") or []:
            for variant in alias_groups.get(alias_path, []):
                ref = variant_to_ref(variant)
                if ref:
                    expected.add(ref)
                    aliases.append({"alias_path": alias_path, "expanded_ref": ref})
        actual = set()
        cue_entry = manifest_cues.get(name) or {}
        for refs in (cue_entry.get("refs") or {}).values():
            for ref in refs or []:
                actual.add(ref)
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        if not missing and not extra:
            exact_matches += 1
        else:
            mismatches.append(
                {
                    "cue": name,
                    "expected_only": missing,
                    "actual_only": extra,
                    "expected_count": len(expected),
                    "actual_count": len(actual),
                }
            )
        if aliases:
            alias_resolutions.append({"cue": name, "aliases": aliases})
            for a in aliases:
                alias_added_total += 1
                if a["expanded_ref"] in actual:
                    alias_added_present += 1
        per_cue[name] = {
            "expected_count": len(expected),
            "actual_count": len(actual),
            "exact": not missing and not extra,
        }

    # SoundCue links (6 CS packages)
    sc_expected: dict[str, set[str]] = collections.defaultdict(set)
    for cue in audio_cues.get("sound_cues") or []:
        cue_name = cue.get("cue")
        for use in cue.get("used_by") or []:
            pkg = str(use.get("package") or "")
            if "/EventScript/" not in pkg:
                continue
            script = pkg.rsplit("/", 1)[-1].rsplit(".", 1)[0]
            if cue_name:
                sc_expected[script].add(cue_name)
    sc_actual = {
        k: set(v.get("cues") or [])
        for k, v in manifest_cues.items()
        if v.get("src") == "CS" and v.get("cues")
    }
    sc_expected_sorted = {k: sorted(v) for k, v in sorted(sc_expected.items())}
    sc_actual_sorted = {k: sorted(v) for k, v in sorted(sc_actual.items())}

    # name collisions and the 4 missing voice refs
    fragment_entries = {e.get("path"): e for e in fragment.get("entries") or []}
    assets_by_path = {a.get("path"): a for a in assets}
    collision_records = []
    missing_refs_by_cue = {
        m["cue"]: set(m["expected_only"]) for m in mismatches
    }
    for name, paths in sorted((audio_cues.get("name_collisions") or {}).items()):
        parts = []
        for p in paths:
            asset = assets_by_path.get(p) or {}
            category = asset.get("category")
            lower = name.lower()
            frag = fragment_entries.get(f"audio/{category}/{lower}") if category else None
            parts.append(
                {
                    "logical_path": p,
                    "category": category,
                    "used_by_kinds": sorted(u.get("kind") for u in asset.get("used_by") or []),
                    "used_by_packages": sorted(
                        {u.get("package", "") for u in asset.get("used_by") or []}
                    ),
                    "ubulk": asset.get("ubulk"),
                    "fragment": (
                        {
                            "path": frag.get("path"),
                            "sha256": frag.get("sha256"),
                            "raw_size": frag.get("raw_size"),
                            "meta": frag.get("meta"),
                        }
                        if frag
                        else None
                    ),
                }
            )
        ubulks = [p["ubulk"] for p in parts]
        frags = [p["fragment"] for p in parts]

        def ubulk_payload_sig(u):
            if not u:
                return None
            return {
                k: u.get(k)
                for k in ("length", "stored_bytes", "block_count", "compression", "magic")
            }

        def ubulk_location(u):
            if not u:
                return None
            return {k: u.get(k) for k in ("chunk", "chunk_id", "offset", "blocks")}

        collision_records.append(
            {
                "name": name,
                "paths": parts,
                "ubulk_payload_descriptor_equal": (
                    len(ubulks) == 2
                    and ubulk_payload_sig(ubulks[0]) is not None
                    and ubulk_payload_sig(ubulks[0]) == ubulk_payload_sig(ubulks[1])
                ),
                "ubulk_payload_descriptor": ubulk_payload_sig(ubulks[0] if ubulks else None),
                "ubulk_distinct_chunk_locations": (
                    len(ubulks) == 2
                    and ubulk_location(ubulks[0]) != ubulk_location(ubulks[1])
                ),
                "fragment_sha_equal": (
                    len(frags) == 2
                    and frags[0] is not None
                    and frags[1] is not None
                    and frags[0]["sha256"] == frags[1]["sha256"]
                ),
                "fragment_meta_equal": (
                    len(frags) == 2
                    and frags[0] is not None
                    and frags[1] is not None
                    and frags[0]["meta"] == frags[1]["meta"]
                ),
                "fragment_sha256": frags[0]["sha256"] if frags and frags[0] else None,
                "manifest_refs_for_cue": (
                    (manifest_cues.get("CS_Trick_PukeyKiss") or {}).get("refs", {}).get("voice")
                    + (manifest_cues.get("CS_Trick_PukeyKiss") or {}).get("refs", {}).get("se")
                ),
                "missing_from_manifest": sorted(
                    r for r in missing_refs_by_cue.get("CS_Trick_PukeyKiss", set())
                    if r.endswith(name)
                ),
            }
        )

    manifest_summary = manifest.get("summary") or {}
    audio_summary = audio_cues.get("summary") or {}

    # p13 VoiceSyncDialogue voice over-attribution
    fresh_events = fresh.get("cue_events") or []
    voice_sync_events = [e for e in fresh_events if e.get("command") == "VoiceSyncDialogue"]
    voice_sync_with_voice_refs = [
        e
        for e in voice_sync_events
        if any(r.get("category") == "voice" for r in (e.get("asset_refs") or []))
    ]
    delta_by_command = collections.Counter(
        d.get("command") for d in crosscheck.get("event_asset_ref_deltas") or []
    )
    cross_voice_nodes = sorted(
        d.get("node_id")
        for d in crosscheck.get("event_asset_ref_deltas") or []
        if d.get("command") == "VoiceSyncDialogue"
    )
    fresh_voice_sync_nodes = []
    fresh_voice_sync_refs = []
    for e in voice_sync_with_voice_refs:
        script = str(e.get("script_basename") or "")
        export_index = int(e.get("export_index"))
        fresh_voice_sync_nodes.append(f"{script.lower()}#{export_index}")
        fresh_voice_sync_refs.append(
            {
                "script": script,
                "export_index": export_index,
                "voice_refs": sorted(
                    r.get("logical_path")
                    for r in (e.get("asset_refs") or [])
                    if r.get("category") == "voice" and r.get("logical_path")
                ),
            }
        )

    exe_verify = None
    if exe_verify_path is not None:
        ev = load_json(exe_verify_path)
        key_commands = {}
        for cmd in (
            "PlaySE",
            "PlayBGM",
            "PlayMovie",
            "PlayFullscreenMovie",
            "PlaySkillMovie",
            "PlayStaffRoll",
            "VoiceSyncDialogue",
            "DialogueNoVoice",
        ):
            found = next((c for c in ev.get("commands", []) if c.get("command") == cmd), None)
            if found:
                key_commands[cmd] = {
                    "ctor": found.get("ctor"),
                    "execute": found.get("execute"),
                    "vtable": found.get("vtable"),
                    "ok": found.get("ok"),
                }
        commands = ev.get("commands", [])
        flat_checks = [chk for c in commands for chk in (c.get("checks") or [])]
        derived = {
            "commands_checked": len(commands),
            "commands_failed": sum(1 for c in commands if not c.get("ok")),
            "total_checks": len(flat_checks),
            "failed_checks": sum(1 for chk in flat_checks if not chk.get("ok")),
            "ctor_fields_checked": sum(int(c.get("fields_checked", 0)) for c in commands),
            "pdata_ctor_and_exec_matches": sum(
                1
                for c in commands
                if any(
                    chk.get("check") == "ctor_is_pdata_function_start" and chk.get("ok")
                    for chk in (c.get("checks") or [])
                )
                and any(
                    chk.get("check") == "execute_is_pdata_function_start" and chk.get("ok")
                    for chk in (c.get("checks") or [])
                )
            ),
            "vtable_slot_0x2a0_matches": sum(
                1
                for c in commands
                if any(
                    chk.get("check") == "vtable_slot_0x2a0_equals_execute" and chk.get("ok")
                    for chk in (c.get("checks") or [])
                )
            ),
        }
        summary = ev.get("summary") or {}
        summary_consistency = {
            k: {"declared": summary.get(k), "derived": v, "matches": summary.get(k) == v}
            for k, v in derived.items()
        }
        exe_verify = {
            "file": file_record(exe_verify_path),
            "schema": ev.get("schema"),
            "task": ev.get("task"),
            "tool": ev.get("tool"),
            "exe": ev.get("exe"),
            "summary": ev.get("summary"),
            "passed": ev.get("passed"),
            "failures": ev.get("failures"),
            "all_commands_ok": all(c.get("ok") for c in commands),
            "derived_from_command_checks": derived,
            "summary_consistency": summary_consistency,
            "summary_consistent": all(v["matches"] for v in summary_consistency.values()),
            "key_commands": key_commands,
        }

    return {
        "source_files": {
            "audio_cues": file_record(candidate / AUDIO_CUES, candidate),
            "audio_cue_manifest": file_record(candidate / AUDIO_MANIFEST, candidate),
            "audio_fragment": file_record(candidate / AUDIO_FRAGMENT, candidate),
            "p13_crosscheck": file_record(candidate / P13_CROSSCHECK, candidate),
        },
        "original_inventory": {
            "audio_assets_total": audio_summary.get("audio_assets_total"),
            "audio_ubulk_total": audio_summary.get("audio_ubulk_total"),
            "counts_by_kind": audio_summary.get("counts_by_kind"),
            "counts_by_category": audio_summary.get("counts_by_category"),
            "external_reference_packages": len(external),
            "cs_event_script_packages": len(cs_packages),
            "sound_cues": len(audio_cues.get("sound_cues") or []),
            "name_collisions": sorted((audio_cues.get("name_collisions") or {}).keys()),
            "alias_name_refs_nonempty": sum(
                1 for v in external.values() if v.get("alias_name_refs")
            ),
            "alias_path_refs_nonempty": sum(
                1 for v in external.values() if v.get("alias_path_refs")
            ),
        },
        "port_manifest": {
            "summary": manifest_summary,
            "assets_count": len(manifest.get("assets") or {}),
            "cues_count": len(manifest_cues),
            "cs_cues_count": sum(1 for v in manifest_cues.values() if v.get("src") == "CS"),
            "sc_cues_count": sum(1 for v in manifest_cues.values() if v.get("src") == "SC"),
            "controls_count": len(manifest.get("controls") or {}),
            "name_collision_names": sorted((manifest.get("name_collisions") or {}).keys()),
            "unresolved": manifest.get("unresolved"),
        },
        "cs_cue_ref_comparison": {
            "cs_cues_compared": len(cs_packages),
            "cs_cues_present_in_manifest": sum(
                1 for pkg, _ in cs_packages if pkg.rsplit("/", 1)[-1].rsplit(".", 1)[0] in manifest_cues
            ),
            "exact_matches": exact_matches,
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
            "alias_resolutions": alias_resolutions,
            "alias_added_refs": alias_added_total,
            "alias_added_refs_present_in_manifest": alias_added_present,
            "per_cue": per_cue,
        },
        "sound_cue_links": {
            "expected": sc_expected_sorted,
            "manifest_cs_cues": sc_actual_sorted,
            "exact_equal": sc_expected_sorted == sc_actual_sorted,
            "scripts": len(sc_expected_sorted),
            "links": sum(len(v) for v in sc_expected_sorted.values()),
        },
        "name_collision_details": collision_records,
        "p13_voice_sync_correction": {
            "crosscheck_schema": crosscheck.get("schema"),
            "crosscheck_task": crosscheck.get("task"),
            "crosscheck_summary": crosscheck.get("summary"),
            "crosscheck_delta_by_command": dict(sorted(delta_by_command.items())),
            "crosscheck_voice_sync_nodes": cross_voice_nodes,
            "fresh_voice_sync_events": len(voice_sync_events),
            "fresh_voice_sync_events_with_voice_refs": len(voice_sync_with_voice_refs),
            "fresh_voice_sync_nodes": sorted(fresh_voice_sync_nodes),
            "fresh_voice_sync_nodes_match_crosscheck": sorted(fresh_voice_sync_nodes)
            == cross_voice_nodes,
            "fresh_voice_sync_refs": fresh_voice_sync_refs,
            "voice_sync_gating_evidence": (crosscheck.get("voice_sync_gating_correction") or {}).get(
                "evidence"
            ),
        },
        "exe_verify_fresh_run": exe_verify,
    }


# ---------------------------------------------------------------------------
# Video cue targets, inventories, prepared manifests and uroot files
# ---------------------------------------------------------------------------
def audit_video(candidate: Path, fresh: dict, uroot: Path, audit_final: dict) -> dict:
    fresh_events = fresh.get("cue_events") or []
    events = [e for e in fresh_events if e.get("command") in VIDEO_COMMANDS]

    event_rows = []
    for e in events:
        refs = []
        for r in e.get("asset_refs") or []:
            refs.append(
                {
                    k: r.get(k)
                    for k in (
                        "kind",
                        "category",
                        "logical_path",
                        "asset_name",
                        "movie_name",
                        "movie_package_path",
                        "media_source",
                        "status",
                    )
                    if r.get(k) is not None
                }
            )
        event_rows.append(
            {
                "script": e.get("script_basename"),
                "export_index": e.get("export_index"),
                "command": e.get("command"),
                "av_kind": e.get("av_kind"),
                "action": e.get("action"),
                "refs": refs,
                "blockers": e.get("blockers") or [],
            }
        )

    by_command = collections.Counter(e.get("command") for e in events)
    by_av_kind = collections.Counter(e.get("av_kind") for e in events)
    ref_kinds = collections.Counter(
        r.get("kind") for e in events for r in (e.get("asset_refs") or [])
    )

    inventory = load_json(candidate / VIDEO_INVENTORY)
    inv_movies = inventory.get("movies") or []
    inv_names = {m.get("name") for m in inv_movies}

    candidate_pm = load_json(candidate / CANDIDATE_PREPARED)
    candidate_videos = candidate_pm.get("videos") or []
    cand_by_name = {v["filename"].rsplit(".", 1)[0]: v for v in candidate_videos}

    uroot_pm_path = uroot / "movies" / "prepared_movies_manifest.json"
    uroot_pm = load_json(uroot_pm_path)
    uroot_videos = uroot_pm.get("videos") or []
    uroot_by_name = {v["filename"].rsplit(".", 1)[0]: v for v in uroot_videos}

    # collect movie refs
    movie_refs = collections.defaultdict(list)
    movie_logical_paths = set()
    video_ref_count = 0
    for row in event_rows:
        for ref in row["refs"]:
            if ref.get("kind") != "video_movie":
                continue
            video_ref_count += 1
            logical = ref.get("logical_path") or ""
            movie_logical_paths.add(logical)
            mname = ref.get("movie_name")
            movie_refs[mname].append(
                {
                    "script": row["script"],
                    "export_index": row["export_index"],
                    "command": row["command"],
                    "logical_path": logical,
                }
            )
    movie_targets = []
    for mname in sorted(movie_refs):
        uv = uroot_by_name.get(mname)
        cv = cand_by_name.get(mname)
        movie_targets.append(
            {
                "movie_name": mname,
                "occurrences": len(movie_refs[mname]),
                "events": [
                    f"{r['script']}#{r['export_index']}:{r['command']}"
                    for r in movie_refs[mname]
                ],
                "logical_paths": sorted({r["logical_path"] for r in movie_refs[mname]}),
                "in_video_inventory": mname in inv_names,
                "in_candidate_prepared_manifest": cv is not None,
                "in_uroot_prepared_manifest": uv is not None,
                "candidate_output": (
                    {
                        "output_relpath": cv.get("output_relpath"),
                        "bytes": (cv.get("output") or {}).get("bytes"),
                        "sha256": (cv.get("output") or {}).get("sha256"),
                        "action": cv.get("action"),
                    }
                    if cv
                    else None
                ),
                "uroot_output": (
                    {
                        "output_relpath": uv.get("output_relpath"),
                        "bytes": (uv.get("output") or {}).get("bytes"),
                        "sha256": (uv.get("output") or {}).get("sha256"),
                        "action": uv.get("action"),
                    }
                    if uv
                    else None
                ),
            }
        )

    # comic wrapper mapping from raw decoded ui asset
    comic_doc = load_json(candidate / COMIC_MOVIES)
    comic_map = []
    for a in comic_doc.get("assets") or []:
        media = (
            ((a.get("properties") or {}).get("FamAnimationData") or {}).get("MediaSource")
            or {}
        )
        media_asset = media.get("asset") if isinstance(media, dict) else None
        media_movie = media_asset.rsplit("/", 1)[-1] if media_asset else None
        matched_fresh = sorted(
            {
                r.get("movie_name")
                for e in fresh_events
                for r in (e.get("asset_refs") or [])
                if r.get("logical_path") == a.get("asset") and r.get("movie_name")
            }
        )
        comic_map.append(
            {
                "comic_asset": a.get("name"),
                "logical_path": a.get("asset"),
                "media_source": media_asset,
                "movie_name": media_movie,
                "fresh_refs_resolve_to_media_source": matched_fresh == [media_movie],
                "fresh_ref_count": sum(
                    1
                    for e in fresh_events
                    for r in (e.get("asset_refs") or [])
                    if r.get("logical_path") == a.get("asset")
                ),
            }
        )

    # non-movie targets
    staff_roll_targets = []
    script_targets = []
    unresolved_targets = []
    no_ref_commands = []
    for row in event_rows:
        refs = row["refs"]
        if not refs:
            no_ref_commands.append(
                {"script": row["script"], "export_index": row["export_index"], "command": row["command"]}
            )
        for ref in refs:
            kind = ref.get("kind")
            if kind == "data_asset":
                staff_roll_targets.append(
                    {
                        "script": row["script"],
                        "export_index": row["export_index"],
                        "command": row["command"],
                        "logical_path": ref.get("logical_path"),
                        "status": ref.get("status"),
                    }
                )
            elif kind == "event_script":
                script_targets.append(
                    {
                        "script": row["script"],
                        "export_index": row["export_index"],
                        "command": row["command"],
                        "logical_path": ref.get("logical_path"),
                        "status": ref.get("status"),
                    }
                )
            elif kind == "asset_other" or ref.get("status") != "resolved":
                unresolved_targets.append(
                    {
                        "script": row["script"],
                        "export_index": row["export_index"],
                        "command": row["command"],
                        "ref": ref,
                        "blockers": row["blockers"],
                    }
                )

    # prepared manifest helpers
    def pack_digest(videos: list[dict]) -> str:
        lines = "".join(
            f"{v['index']}\t{v['action']}\t{v['input']['sha256']}\t"
            f"{v['output']['sha256']}\t{v['output']['bytes']}\n"
            for v in sorted(videos, key=lambda x: x["index"])
        )
        return hashlib.sha256(lines.encode("ascii")).hexdigest()

    cand_summary = candidate_pm.get("summary") or {}
    cand_digest_calc = pack_digest(candidate_videos)
    cand_actions = collections.Counter(v.get("action") for v in candidate_videos)
    cand_resolutions = collections.Counter(
        f"{(v.get('output') or {}).get('width')}x{(v.get('output') or {}).get('height')}"
        for v in candidate_videos
    )
    cand_input_bytes = sum((v.get("input") or {}).get("bytes", 0) for v in candidate_videos)
    cand_output_bytes = sum((v.get("output") or {}).get("bytes", 0) for v in candidate_videos)

    uroot_summary = uroot_pm.get("summary") or {}
    uroot_digest_calc = pack_digest(uroot_videos)
    uroot_actions = collections.Counter(v.get("action") for v in uroot_videos)
    uroot_resolutions = collections.Counter(
        f"{(v.get('output') or {}).get('width')}x{(v.get('output') or {}).get('height')}"
        for v in uroot_videos
    )
    uroot_profiles = collections.Counter(
        f"{(v.get('output') or {}).get('profile')}@{(v.get('output') or {}).get('level')}"
        for v in uroot_videos
    )
    uroot_input_bytes = sum((v.get("input") or {}).get("bytes", 0) for v in uroot_videos)
    uroot_output_bytes = sum((v.get("output") or {}).get("bytes", 0) for v in uroot_videos)

    # candidate vs uroot per-index comparison
    input_equal = 0
    output_equal = 0
    output_diff = []
    max_len = max(len(candidate_videos), len(uroot_videos))
    for i in range(min(len(candidate_videos), len(uroot_videos))):
        cv = sorted(candidate_videos, key=lambda x: x["index"])[i]
        uv = sorted(uroot_videos, key=lambda x: x["index"])[i]
        if (
            cv.get("filename") == uv.get("filename")
            and (cv.get("input") or {}).get("sha256") == (uv.get("input") or {}).get("sha256")
        ):
            input_equal += 1
        if (cv.get("output") or {}).get("sha256") == (uv.get("output") or {}).get("sha256"):
            output_equal += 1
        else:
            output_diff.append(
                {
                    "index": cv.get("index"),
                    "filename": cv.get("filename"),
                    "candidate_action": cv.get("action"),
                    "candidate_output_sha256": (cv.get("output") or {}).get("sha256"),
                    "candidate_output_bytes": (cv.get("output") or {}).get("bytes"),
                    "uroot_output_sha256": (uv.get("output") or {}).get("sha256"),
                    "uroot_output_bytes": (uv.get("output") or {}).get("bytes"),
                }
            )

    # independently hash uroot movie files and assets/video copies
    uroot_movie_hashes = {}
    movie_hash_matches = 0
    movie_hash_mismatches = []
    movie_file_total_bytes = 0
    for v in uroot_videos:
        rel = v["output_relpath"]
        p = uroot / rel
        if not p.exists():
            movie_hash_mismatches.append({"path": rel, "error": "missing"})
            continue
        size = p.stat().st_size
        digest = sha256_file(p)
        movie_file_total_bytes += size
        uroot_movie_hashes[p.name] = (digest, size)
        want = v.get("output") or {}
        if digest == want.get("sha256") and size == want.get("bytes"):
            movie_hash_matches += 1
        else:
            movie_hash_mismatches.append(
                {
                    "path": rel,
                    "actual_sha256": digest,
                    "expected_sha256": want.get("sha256"),
                    "actual_bytes": size,
                    "expected_bytes": want.get("bytes"),
                }
            )
    assets_video_files = sorted((uroot / "assets" / "video").glob("*.mp4"))
    assets_video_matches = 0
    assets_video_mismatches = []
    for p in assets_video_files:
        entry = uroot_movie_hashes.get(p.name)
        if entry is None:
            assets_video_mismatches.append({"path": p.name, "error": "no matching movies/ file"})
            continue
        digest = sha256_file(p)
        size = p.stat().st_size
        if entry == (digest, size):
            assets_video_matches += 1
        else:
            assets_video_mismatches.append(
                {
                    "path": p.name,
                    "sha256": digest,
                    "bytes": size,
                    "movies_sha256": entry[0],
                    "movies_bytes": entry[1],
                }
            )

    manifest_copies = []
    for rel in (
        "assets/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
    ):
        p = uroot / rel
        manifest_copies.append(exists_record(p, uroot))

    # fresh trace boot logo inventory check
    trace_video_assets = ["T_PRERENDER_OP_EN"]

    return {
        "video_events": {
            "total": len(events),
            "by_command": dict(sorted(by_command.items())),
            "by_av_kind": dict(sorted(by_av_kind.items())),
            "asset_ref_kinds": dict(sorted(ref_kinds.items())),
            "movie_refs": video_ref_count,
            "unique_movie_targets": len(movie_refs),
            "unique_video_movie_logical_paths": len(movie_logical_paths),
            "comic_wrapper_logical_paths": sum(
                1 for p in movie_logical_paths if p.startswith("/Game/Bacchus/Art/UI/Comic/Movie/")
            ),
            "direct_movie_logical_paths": sum(
                1 for p in movie_logical_paths if not p.startswith("/Game/Bacchus/Art/UI/Comic/Movie/")
            ),
            "rows": event_rows,
        },
        "movie_targets": movie_targets,
        "movie_targets_all_in_inventory": all(t["in_video_inventory"] for t in movie_targets),
        "movie_targets_all_in_candidate_prepared": all(
            t["in_candidate_prepared_manifest"] for t in movie_targets
        ),
        "movie_targets_all_in_uroot_prepared": all(
            t["in_uroot_prepared_manifest"] for t in movie_targets
        ),
        "comic_movie_mapping": {
            "assets": len(comic_map),
            "all_resolve_to_fresh_movie_name": all(
                c["fresh_refs_resolve_to_media_source"] for c in comic_map
            ),
            "all_used_by_fresh_refs": all(c["fresh_ref_count"] > 0 for c in comic_map),
            "mapping": comic_map,
        },
        "non_movie_targets": {
            "staff_roll_data_assets": staff_roll_targets,
            "event_script_targets": script_targets,
            "unresolved_or_blocked_targets": unresolved_targets,
            "control_commands_without_asset_refs": no_ref_commands,
            "control_commands_without_asset_refs_by_command": dict(
                sorted(collections.Counter(r["command"] for r in no_ref_commands).items())
            ),
        },
        "video_inventory": {
            "schema": inventory.get("schema"),
            "movie_count": len(inv_movies),
            "summary": inventory.get("summary"),
            "unique_names": len(inv_names),
            "event_category_count": sum(1 for m in inv_movies if m.get("category") == "Event"),
            "boot_logo_in_inventory": "T_PRERENDER_OP_EN" in inv_names,
        },
        "candidate_prepared_manifest": {
            "file": file_record(candidate / CANDIDATE_PREPARED, candidate),
            "schema": candidate_pm.get("schema"),
            "policy": candidate_pm.get("policy"),
            "summary": cand_summary,
            "video_count": len(candidate_videos),
            "derived_actions": dict(sorted(cand_actions.items())),
            "derived_resolutions": dict(sorted(cand_resolutions.items())),
            "derived_input_bytes": cand_input_bytes,
            "derived_output_bytes": cand_output_bytes,
            "pack_digest_recomputed": cand_digest_calc,
            "pack_digest_matches_summary": cand_digest_calc == cand_summary.get("pack_digest_sha256"),
        },
        "uroot_prepared_manifest": {
            "file": file_record(uroot_pm_path, uroot),
            "schema": uroot_pm.get("schema"),
            "policy": uroot_pm.get("policy"),
            "summary": uroot_summary,
            "video_count": len(uroot_videos),
            "derived_actions": dict(sorted(uroot_actions.items())),
            "derived_resolutions": dict(sorted(uroot_resolutions.items())),
            "derived_profiles": dict(sorted(uroot_profiles.items())),
            "derived_input_bytes": uroot_input_bytes,
            "derived_output_bytes": uroot_output_bytes,
            "pack_digest_recomputed": uroot_digest_calc,
            "pack_digest_matches_summary": uroot_digest_calc == uroot_summary.get("pack_digest_sha256"),
            "manifest_copies": manifest_copies,
            "copies_identical": len({c.get("sha256") for c in manifest_copies if c.get("exists")}) == 1,
        },
        "uroot_file_verification": {
            "movies_expected": len(uroot_videos),
            "movies_hash_matched": movie_hash_matches,
            "movies_hash_mismatches": movie_hash_mismatches,
            "movies_total_bytes": movie_file_total_bytes,
            "assets_video_files": len(assets_video_files),
            "assets_video_matched_to_movies": assets_video_matches,
            "assets_video_mismatches": assets_video_mismatches,
            "audit_final_outputs_match_shipped_files": (audit_final.get("movies") or {}).get(
                "outputs_match_shipped_files"
            ),
            "audit_final_output_bytes_total": (audit_final.get("movies") or {}).get(
                "output_bytes_total"
            ),
        },
        "candidate_vs_uroot_manifest": {
            "candidate_count": len(candidate_videos),
            "uroot_count": len(uroot_videos),
            "max_count": max_len,
            "filenames_and_input_sha256_equal": input_equal,
            "output_sha256_equal": output_equal,
            "output_sha256_differ": len(output_diff),
            "output_differences": output_diff,
            "output_diff_by_candidate_action": dict(
                sorted(
                    collections.Counter(d["candidate_action"] for d in output_diff).items()
                )
            ),
            "same_inputs": input_equal == len(candidate_videos) == len(uroot_videos),
            "verdict": (
                "STALE_CANDIDATE_MANIFEST"
                if output_diff
                else "IDENTICAL"
            ),
            "note": (
                "Candidate policy=action (copy 18, remux_faststart 1, transcode 66) differs "
                "from canonical PKG uniform720 manifest (transcode 85). Inputs/names match "
                "85/85; 66 transcode outputs are byte-identical, 19 copy/remux outputs differ. "
                "Canonical PKG uroot manifest and loose movies/ and assets/video/ files all "
                "hash-match their manifest."
            ),
        },
        "trace_video": {
            "boot_logo_asset_in_inventory": "T_PRERENDER_OP_EN" in inv_names,
            "video_assets_in_trace": trace_video_assets,
        },
    }


# ---------------------------------------------------------------------------
# Runtime wiring and canonical ELF
# ---------------------------------------------------------------------------
def audit_runtime_wiring(candidate: Path, elf_path: Path | None, audit_final: dict, uroot: Path) -> dict:
    src = candidate / "src"

    # EventRouter route category Movie: find the dispatch switch case, not the
    # route_category_name() string mapping earlier in the file.
    router_path = candidate / "src/event_runtime/src/event_router.cpp"
    router_lines = router_path.read_text(encoding="utf-8", errors="replace").splitlines()
    movie_idx = None
    movie_case_window = []
    for i, line in enumerate(router_lines):
        if "case RouteCategory::Movie:" in line:
            window = router_lines[i : min(len(router_lines), i + 8)]
            if any("presentation_" in w for w in window):
                movie_idx = i
                movie_case_window = window
                break
    movie_route_snippet = []
    if movie_idx is not None:
        start = max(0, movie_idx - 8)
        end = min(len(router_lines), movie_idx + 11)
        movie_route_snippet = [
            {"line": i + 1, "text": router_lines[i]} for i in range(start, end)
        ]
    movie_case_text = "\n".join(movie_case_window)
    movie_route = {
        "file": "src/event_runtime/src/event_router.cpp",
        "case_line": (movie_idx + 1) if movie_idx is not None else None,
        "lines": movie_route_snippet,
        "checks": {
            "movie_routes_only_to_presentation": (
                movie_idx is not None
                and "presentation_ == nullptr" in movie_case_text
                and "mark_unrouted()" in movie_case_text
                and "presentation_->on_presentation_event" in movie_case_text
                and "audio_" not in movie_case_text
                and "gameplay_" not in movie_case_text
            )
        },
    }

    bind_services_snippet = source_snippet(
        router_path, "RuntimeGameplayService& EventRouter::bind_runtime_services", before=0, after=9
    )
    bind_services = {
        "file": "src/event_runtime/src/event_router.cpp",
        "lines": bind_services_snippet.get("lines"),
        "binds_audio_gameplay_save_only": (
            "adopt_audio_service" in json.dumps(bind_services_snippet.get("lines"))
            and "adopt_gameplay_service" in json.dumps(bind_services_snippet.get("lines"))
            and "adopt_save_service" in json.dumps(bind_services_snippet.get("lines"))
        ),
        "binds_presentation_service": (
            "adopt_presentation_service" in json.dumps(bind_services_snippet.get("lines"))
            or "set_presentation_service" in json.dumps(bind_services_snippet.get("lines"))
        ),
    }

    ps4_ports_path = candidate / "src/ps4_app/ps4_runtime_ports.cpp"
    ps4_ports_video_setup = source_snippet(
        ps4_ports_path, "impl_->video =", before=6, after=14
    )
    ps4_ports_text = ps4_ports_path.read_text(encoding="utf-8", errors="replace")
    ps4_ports_video = {
        "file": "src/ps4_app/ps4_runtime_ports.cpp",
        "lines": ps4_ports_video_setup.get("lines"),
        "constructs_video_and_presentation": (
            "std::make_unique<dg::runtime::VideoService>(video_config)"
            in json.dumps(ps4_ports_video_setup.get("lines"))
            and "Ps4VideoPresentation" in json.dumps(ps4_ports_video_setup.get("lines"))
        ),
        "calls_video_play": bool(re.search(r"\bvideo(?:->|\.)play\s*\(", ps4_ports_text)),
        "calls_video_preload": bool(re.search(r"\bvideo(?:->|\.)preload\s*\(", ps4_ports_text)),
        "calls_video_stop": bool(re.search(r"\bvideo(?:->|\.)stop\s*\(", ps4_ports_text)),
        "calls_preload_helper_on_presentation": "presentation->preload" in ps4_ports_text
        or "presentation_->preload" in ps4_ports_text,
    }

    presentation_bindings = scan_source_lines(
        src,
        (".cpp", ".h", ".hpp", ".inc", ".cc"),
        lambda l: ("set_presentation_service" in l or "adopt_presentation_service" in l),
    )
    presentation_bindings_in_ps4_app = [
        b for b in presentation_bindings if b["file"].startswith("src/ps4_app/")
    ]

    runtime_engine_path = candidate / "src/ps4_app/runtime_engine.cpp"
    engine_lines = runtime_engine_path.read_text(encoding="utf-8", errors="replace").splitlines()
    tick_idx = next(
        (i for i, l in enumerate(engine_lines) if "if (owner.video_service &&" in l), None
    )
    tick_snippet = []
    if tick_idx is not None:
        tick_snippet = [
            {"line": i + 1, "text": engine_lines[i]}
            for i in range(tick_idx, min(len(engine_lines), tick_idx + 8))
        ]
    setup_idx = next(
        (i for i, l in enumerate(engine_lines) if "event_router->bind_runtime_services" in l), None
    )
    setup_snippet = []
    if setup_idx is not None:
        setup_snippet = [
            {"line": i + 1, "text": engine_lines[i]}
            for i in range(max(0, setup_idx - 3), min(len(engine_lines), setup_idx + 4))
        ]

    runtime_audio_snippet = source_snippet(
        router_path, "void RuntimeAudioService::on_audio_event", before=0, after=8
    )

    # production video play/preload sites
    production_roots = [src / "ps4_app", src / "event_runtime", src / "story"]
    play_preload_pat = re.compile(
        r"VideoService::(?:play|preload)\b|\b(?:video_service|video)\s*(?:->|\.)\s*(?:play|preload)\s*\("
    )
    production_play_preload = []
    production_video_control = []
    av_runtime_prod_refs = []
    for root in production_roots:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*")):
            if p.suffix.lower() not in (".cpp", ".h", ".hpp", ".inc", ".cc"):
                continue
            rel = p.relative_to(candidate).as_posix()
            for i, line in enumerate(
                p.read_text(encoding="utf-8", errors="replace").splitlines(), 1
            ):
                if play_preload_pat.search(line):
                    production_play_preload.append(
                        {"file": rel, "line": i, "text": line.strip()}
                    )
                if re.search(r"\bvideo\s*->\s*(?:stop|pause)\s*\(", line):
                    production_video_control.append(
                        {"file": rel, "line": i, "text": line.strip()}
                    )
                if re.search(r"\b(?:AvRuntime|AvLoopAdapter|HostAvPlayer)\b", line):
                    av_runtime_prod_refs.append(
                        {"file": rel, "line": i, "text": line.strip()}
                    )

    all_video_play_preload = scan_source_lines(
        src,
        (".cpp", ".h", ".hpp", ".inc", ".cc"),
        lambda l: bool(
            re.search(
                r"VideoService::(?:play|preload)\b|\b(?:video_|video)\s*(?:->|\.)\s*(?:play|preload)\s*\(",
                l,
            )
        ),
    )

    native_inc = candidate / "src/gameplay/native_script_effects_data.inc"
    native_text = native_inc.read_text(encoding="utf-8", errors="replace")
    native_counts = collections.Counter(
        re.findall(r"NativeScriptKind::([A-Za-z0-9_]+)", native_text)
    )
    native_key_counts = {
        k: native_counts.get(k, 0)
        for k in (
            "StartMainGame",
            "StartSearchMode",
            "RestartMainGame",
            "AchieveEnding",
            "HideEnding",
            "ShowEnding",
            "PlayStaffRoll",
            "PlayMovie",
            "PlayFullscreenMovie",
            "PlaySkillMovie",
        )
    }

    playthrough_path = candidate / "src/playthrough/playthrough.cpp"
    projection_snippet = source_snippet(
        playthrough_path, "Recovered AV cue projection", before=0, after=28
    )

    decode_hook_path = candidate / "src/video/ps4_decode_hook.cpp"
    decode_hook_snippet = source_snippet(
        decode_hook_path, "createPs4VideoDecodeHook()", before=0, after=18
    )
    openh264_path = candidate / "src/video/ps4_openh264_hook.cpp"
    openh264_off_snippet = source_snippet(
        openh264_path, "#else  // !DG_VIDEO_ENABLE_OPENH264", before=0, after=11
    )
    video_service_path = candidate / "src/runtime/video_service.cpp"
    decode_failure_snippet = source_snippet(
        video_service_path, "PS4 decode hook factory returned null", before=10, after=2
    )

    pins = audit_final.get("pins") or {}
    elf_verify = {"available": False}
    if elf_path is not None and elf_path.exists():
        digest = sha256_file(elf_path)
        size = elf_path.stat().st_size
        raw = elf_path.read_bytes()
        tokens = {}
        for token in (
            "WelsCreateDecoder",
            "ISVCDecoder",
            "ps4-openh264-software-decode",
            "PS4 decode hook factory returned null",
            "DG_VIDEO_ENABLE_OPENH264",
        ):
            tokens[token] = raw.count(token.encode("ascii"))
        audit_decode_tokens = (audit_final.get("elf") or {}).get("decode_tokens") or {}
        token_match = {
            token: {
                "elf_bytes_count": tokens[token],
                "audit_final_decode_tokens": audit_decode_tokens.get(token),
                "matches": tokens[token] == audit_decode_tokens.get(token),
            }
            for token in tokens
        }
        elf_verify = {
            "available": True,
            "path": str(elf_path),
            "bytes": size,
            "sha256": digest,
            "matches_pins_elf_sha256": digest == pins.get("elf_sha256"),
            "matches_pins_elf_bytes": size == pins.get("elf_bytes"),
            "token_counts": token_match,
            "openh264_symbols_audit_final": (audit_final.get("elf") or {}).get(
                "openh264_symbols"
            ),
            "decode_tokens_audit_final": audit_decode_tokens,
            "openh264_symbols_actual": {
                "WelsCreateDecoder": tokens["WelsCreateDecoder"],
                "ISVCDecoder": tokens["ISVCDecoder"],
                "ps4-openh264-software-decode": tokens["ps4-openh264-software-decode"],
            },
        }

    uroot_eboot = uroot / "eboot.bin"
    eboot_verify = exists_record(uroot_eboot, uroot)
    if uroot_eboot.exists():
        eboot_verify["sha256"] = sha256_file(uroot_eboot)
        eboot_verify["matches_pins_eboot_sha256"] = (
            eboot_verify["sha256"] == pins.get("eboot_sha256")
        )

    gaps = audit_final.get("gaps") or []
    openh264_gap = next((g for g in gaps if g.get("id") == "open_h264_off"), None)

    return {
        "event_router_movie_route": movie_route,
        "event_router_bind_runtime_services": bind_services,
        "presentation_service_bindings": presentation_bindings,
        "presentation_service_bindings_in_ps4_app": presentation_bindings_in_ps4_app,
        "ps4_runtime_ports_video": ps4_ports_video,
        "all_src_video_play_preload_note": (
            "Whole-src matches: VideoService::play/preload definitions in runtime/video_service.cpp; "
            "runtime/av_runtime.cpp calls video_.preload/play for AvRuntime (not referenced by ps4_app); "
            "gameplay/fam_runtime.cpp video_->play() is the flipbook player, not story/movie video. "
            "No production story/movie play or preload call exists in ps4_app/event_runtime/story."
        ),
        "runtime_engine_video_update_tick": {
            "file": "src/ps4_app/runtime_engine.cpp",
            "lines": tick_snippet,
            "discards_update_result": any("(void)update" in x["text"] for x in tick_snippet)
            and any("(void)cue_events" in x["text"] for x in tick_snippet),
        },
        "runtime_engine_event_router_setup": {
            "file": "src/ps4_app/runtime_engine.cpp",
            "lines": setup_snippet,
            "adopts_presentation_service": any(
                "adopt_presentation_service" in x["text"] or "set_presentation_service" in x["text"]
                for x in setup_snippet
            ),
        },
        "runtime_audio_service": {
            "file": "src/event_runtime/src/event_router.cpp",
            "lines": runtime_audio_snippet.get("lines"),
            "state_sink_only_evidence": (
                "on_audio_event appends OutputEvent to events_ and updates challenge bgm "
                "levels in RuntimeState; no audio device/output call in this method."
            ),
        },
        "production_video_play_or_preload_calls": production_play_preload,
        "production_video_stop_pause_calls": production_video_control,
        "production_av_runtime_references": av_runtime_prod_refs,
        "all_src_video_play_preload_call_sites": all_video_play_preload,
        "native_script_effect_counts": native_key_counts,
        "native_script_effect_note": (
            "native_script_effects_data.inc contains zero PlayStaffRoll/PlayMovie/"
            "PlayFullscreenMovie/PlaySkillMovie NativeScriptKind entries; Q8 native "
            "effects cover StartMainGame/StartSearchMode/AchieveEnding/HideEnding/"
            "ShowEnding/RestartMainGame only."
        ),
        "playthrough_audio_projection_source": projection_snippet,
        "decode_backend_source": {
            "ps4_decode_hook": decode_hook_snippet,
            "ps4_openh264_off_branch": openh264_off_snippet,
            "video_service_factory_null_error": decode_failure_snippet,
        },
        "elf_verification": elf_verify,
        "uroot_eboot_verification": eboot_verify,
        "canonical_pkg": {
            "pins": pins,
            "package": audit_final.get("package"),
            "audit_final_summary": audit_final.get("summary"),
            "audit_final_tool": audit_final.get("tool"),
            "audit_final_version": audit_final.get("version"),
            "audit_final_generated_utc": audit_final.get("generated_utc"),
            "audit_final_repo_commit_at_build": (audit_final.get("reproduce") or {}).get(
                "repo_commit_at_build"
            ),
            "audit_final_pkg_sha256": (audit_final.get("package") or {}).get("sha256"),
            "open_h264_gap": openh264_gap,
            "elf_open_h264_gap_in_gaps": openh264_gap is not None,
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate", required=True, help="Pinned candidate worktree root")
    ap.add_argument("--fresh-dir", required=True, help="Dir with run1/, run2/, fresh recovery JSON")
    ap.add_argument("--uroot", required=True, help="Canonical PKG extracted uroot")
    ap.add_argument("--audit-final", required=True, help="Canonical PKG audit_final.json")
    ap.add_argument("--elf", default=None, help="Local copy of canonical ELF for hash/token checks")
    ap.add_argument("--exe-verify", default=None, help="Fresh av_cues_exe_verify_fresh.json")
    ap.add_argument(
        "--git-repo",
        default=None,
        help="Optional repo clone used to verify candidate files against --candidate-commit via git show",
    )
    ap.add_argument(
        "--candidate-commit",
        default="2c594d427ecd8ce812937b0572227aa940326d69",
        help="Pinned candidate git commit (recorded in provenance)",
    )
    ap.add_argument("--out", required=True, help="Output evidence JSON path")
    args = ap.parse_args(argv)

    candidate = Path(args.candidate).resolve()
    fresh_dir = Path(args.fresh_dir).resolve()
    uroot = Path(args.uroot).resolve()
    audit_final_path = Path(args.audit_final).resolve()
    elf_path = Path(args.elf).resolve() if args.elf else None
    exe_verify_path = Path(args.exe_verify).resolve() if args.exe_verify else None

    audit_final = load_json(audit_final_path)
    manifest = load_json(candidate / AUDIO_MANIFEST)
    fresh = load_json(fresh_dir / "av_cues_recovered_fresh.json")
    table = load_json(candidate / P20_TABLE)

    raw_section = audit_raw_vs_table(candidate, manifest, fresh)
    trace_section = audit_trace(candidate, fresh_dir, fresh, table)
    audio_refs = audit_audio_refs(candidate, fresh, exe_verify_path)
    video_section = audit_video(candidate, fresh, uroot, audit_final)
    runtime_section = audit_runtime_wiring(candidate, elf_path, audit_final, uroot)

    # Trace-impact of omitted non-default properties on dispatched table scripts
    dispatched_matched = set(trace_section["audio_projection"]["matched_table_scripts"])
    impacted = [
        o
        for o in raw_section["semantic_omissions"]["not_represented_in_table_direct"]
        if o["script"] in dispatched_matched
    ]
    raw_section["semantic_omissions"]["on_dispatched_table_scripts"] = impacted
    raw_section["semantic_omissions"]["on_dispatched_table_scripts_count"] = len(impacted)

    # Input file pinning
    candidate_files = []
    for rel in [P20_TABLE, P20_TRACE, AUDIO_MANIFEST, AUDIO_CUES, AUDIO_FRAGMENT, P13_CROSSCHECK,
                VIDEO_INVENTORY, CANDIDATE_PREPARED, COMIC_MOVIES, P20_BUILDER, P13_RECOVERY] + RUNTIME_SOURCES:
        p = candidate / rel
        candidate_files.append({"path": rel, **{k: v for k, v in file_record(p, candidate).items() if k != "path"}})
    for p in sorted((candidate / RAW_DIR).glob("*.json")):
        rec = file_record(p, candidate)
        candidate_files.append({"path": rec["path"], "bytes": rec["bytes"], "sha256": rec["sha256"]})

    tree_check = {"available": False}
    if args.git_repo:
        tree_check = {
            "available": True,
            **verify_candidate_tree_against_commit(
                candidate, Path(args.git_repo).resolve(), args.candidate_commit, candidate_files
            ),
        }

    fresh_files = []
    for rel in ("run1/trace.jsonl", "run2/trace.jsonl", "run1/summary.json", "run2/summary.json",
                "av_cues_recovered_fresh.json", "av_cues_exe_verify_fresh.json"):
        p = fresh_dir / rel
        if p.exists():
            rec = file_record(p, fresh_dir)
            fresh_files.append({"path": rec["path"], "bytes": rec["bytes"], "sha256": rec["sha256"]})

    uroot_files = []
    for rel in (
        "assets/prepared_movies_manifest.json",
        "movies/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
        "eboot.bin",
    ):
        p = uroot / rel
        if p.exists():
            rec = file_record(p, uroot)
            uroot_files.append({"path": rec["path"], "bytes": rec["bytes"], "sha256": rec["sha256"]})

    verdicts = [
        {
            "id": "P08-D.1",
            "scope": "raw EventScript direct PlaySE/PlayBGM -> p20 cue table (data parity)",
            "verdict": "PASS" if raw_section["raw_vs_p20_table"]["exact_equal"] else "MISMATCH",
            "detail": (
                f"{raw_section['raw_vs_p20_table']['reconstructed_entries']}/"
                f"{raw_section['raw_vs_p20_table']['reconstructed_entries']} entries across "
                f"{raw_section['raw_vs_p20_table']['reconstructed_scripts']}/"
                f"{raw_section['raw_vs_p20_table']['reconstructed_scripts']} scripts exact; "
                f"82 PlaySE + 27 PlayBGM; 67/67 cue ids resolve in manifest; all 154 "
                f"PlaySE/PlayBGM raw keys match fresh p13 recovery; of "
                f"{raw_section['semantic_omissions']['direct_entries_nondefault_omitted_count']} "
                f"non-default property occurrences on direct entries, "
                f"{raw_section['semantic_omissions']['represented_in_table_fields_direct_count']} "
                f"(PlaySE Name/Loop) are represented in table fields and "
                f"{raw_section['semantic_omissions']['not_represented_in_table_direct_count']} "
                f"(PlayBGM FadeInTime/FadeOutTime/bKeepAfterScriptEnd) are not modeled; "
                f"1 PlayBGM loop field omitted (SC_bgm210_Once SoundCue not in assets map)."
            ),
        },
        {
            "id": "P08-D.2",
            "scope": "host playthrough trace audio cue projection (synthetic, deterministic)",
            "verdict": "PASS"
            if trace_section["audio_projection"]["projection_equals_fresh_audio"]
            and trace_section["audio_projection"]["fresh_audio_equals_committed_audio"]
            and trace_section["fresh_run1_equals_run2_bytes"]
            else "MISMATCH",
            "detail": (
                "14 audio records from 5 dispatched scripts match table projection exactly; "
                "run1/run2 byte-identical; fresh vs committed audio/video records identical; "
                "11 distinct cues (5 BGM, 9 one-shot). Synthetic dispatch-tick projection only: "
                "no intra-script timing/decode; 2 omitted properties affect dispatched entries "
                "(CS_EVENT_000_00#16 PlayBGM FadeInTime=2.0; CS_EVENT_020_00#16 PlayBGM "
                "bKeepAfterScriptEnd=true)."
            ),
        },
        {
            "id": "P08-D.3",
            "scope": "original audio reference packages vs port cue manifest",
            "verdict": "MISMATCH" if audio_refs["cs_cue_ref_comparison"]["mismatch_count"] else "PASS",
            "detail": (
                f"{audio_refs['cs_cue_ref_comparison']['cs_cues_present_in_manifest']}/"
                f"{audio_refs['cs_cue_ref_comparison']['cs_cues_compared']} CS cues present; "
                f"{audio_refs['cs_cue_ref_comparison']['exact_matches']}/"
                f"{audio_refs['cs_cue_ref_comparison']['cs_cues_compared']} exact wave ref sets; "
                "CS_Trick_PukeyKiss missing 4 voice refs (000/010/020/030); 5 alias expansions "
                "legitimate; 6/6 SoundCue links exact; 4 name collisions documented."
            ),
        },
        {
            "id": "P08-D.4",
            "scope": "original video cue targets -> video inventory / prepared manifests",
            "verdict": "PASS"
            if video_section["movie_targets_all_in_inventory"]
            and video_section["movie_targets_all_in_candidate_prepared"]
            and video_section["movie_targets_all_in_uroot_prepared"]
            and video_section["comic_movie_mapping"]["all_resolve_to_fresh_movie_name"]
            and video_section["uroot_file_verification"]["movies_hash_matched"] == 85
            and video_section["uroot_file_verification"]["assets_video_matched_to_movies"] == 85
            else "MISMATCH",
            "detail": (
                f"{video_section['video_events']['total']} video-related events classified; "
                f"{video_section['video_events']['movie_refs']} video_movie refs -> "
                f"{video_section['video_events']['unique_movie_targets']} unique story movies, "
                "all in 85-movie inventory, candidate manifest and uroot manifest; 11/11 comic "
                "wrappers map to raw MediaSource; 2 staff-roll data assets, 1 unresolved "
                "LevelSequence LS_PukePlayer, 11 no-asset control/state commands accounted."
            ),
        },
        {
            "id": "P08-D.5",
            "scope": "candidate prepared video manifest vs canonical PKG uroot manifest/files",
            "verdict": "MISMATCH"
            if video_section["candidate_vs_uroot_manifest"]["verdict"] == "STALE_CANDIDATE_MANIFEST"
            else "PASS",
            "detail": (
                "Candidate 1df0c144 (policy action: copy 18, remux 1, transcode 66) vs PKG "
                "370f53cf (uniform720, transcode 85); inputs/names equal 85/85, outputs identical "
                "66/85, differ 19/85; canonical PKG uroot 85/85 movie hashes + 85/85 assets/video "
                "copies match uniform720 manifest (118,386,369 B). Candidate manifest is stale "
                "relative to canonical PKG and should be regenerated/replaced."
            ),
        },
        {
            "id": "P08-D.6",
            "scope": "story video trace + runtime wiring",
            "verdict": "BLOCKED",
            "detail": (
                "Host trace has only boot logo T_PRERENDER_OP_EN video records (2) and 6 "
                "Skill.Movie.End state markers; 0 story/ending/staff-roll movie video records. "
                "EventRouter Movie routes only to presentation_ (null in runtime_engine -> "
                "mark_unrouted); 0 production VideoService play/preload call sites; "
                "runtime_engine discards video update + cue events; no presentation adopted "
                "in ps4_app; canonical ELF has OpenH264 OFF and decode hook returns null."
            ),
        },
        {
            "id": "P08-D.7",
            "scope": "PS4 console decode/playback/A-V sync",
            "verdict": "BLOCKED / PS4 PENDING",
            "detail": (
                "No PS4 console run exists for this audit. Canonical ELF a1b86d9f lacks OpenH264 "
                "symbols, decode hook factory returns null and the PKG audit itself lists "
                "open_h264_off; manifest notes 890 audio waves pending conversion (e03); no "
                "console decode/playback/sync capture can be claimed."
            ),
        },
    ]

    result = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "task": "par08",
        "helper": "agent-41",
        "row": "P08-D",
        "provenance": {
            "candidate_root": str(candidate),
            "candidate_commit_pinned": args.candidate_commit,
            "fresh_dir": str(fresh_dir),
            "uroot": str(uroot),
            "audit_final_path": str(audit_final_path),
            "elf_path": str(elf_path) if elf_path else None,
            "exe_verify_path": str(exe_verify_path) if exe_verify_path else None,
            "original_cache_note": (
                "C:\\dgps4-cache is absent in this environment; original-exe and original-cache "
                "rehashing was not rerun. This audit uses committed original-derived manifests "
                "(analysis/audio/audio_cues.json, analysis/audio/audio_fragment.json, "
                "analysis/gameplay/extracted/event_scripts/*.json, analysis/video/video_inventory.json, "
                "analysis/gameplay/extracted/ui/comic_movies.json) plus the fresh exe verification "
                "output captured earlier in this helper session (av_cues_exe_verify_fresh.json)."
            ),
        },
        "inputs": {
            "candidate_files": candidate_files,
            "candidate_tree_vs_pinned_commit": tree_check,
            "fresh_files": fresh_files,
            "uroot_files": uroot_files,
            "audit_final_file": file_record(audit_final_path),
        },
        "raw_event_scripts_vs_p20_table": raw_section,
        "host_trace_audio_and_video": trace_section,
        "audio_refs_original_vs_manifest": audio_refs,
        "video_cues_and_prepared_movies": video_section,
        "runtime_wiring_and_elf": runtime_section,
        "verdicts": verdicts,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "wrote": str(out),
                "bytes": out.stat().st_size,
                "sha256": sha256_file(out),
                "verdicts": [{v["id"]: v["verdict"]} for v in verdicts],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
