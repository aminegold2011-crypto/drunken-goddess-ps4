#!/usr/bin/env python3
"""Generate the compact runtime AV cue table from p13 recovered cues.

Task p19 helper slice (agent-33).  The canonical p13 analysis artifact
``analysis/gameplay/av_cues_recovered.json`` is ~6.8 MB (above the repository's
5 MiB per-file hygiene cap) and lives on the p13 branch only.  This generator
distils every recovered execution-needed field into a deterministic compact
table (``data/av/av_cue_table.json``) that the C++ runtime can load:

  * all 126 EventScript cue tables (106 with cue events, 20 with none) and all
    1782 cue events in recovered traversal order;
  * per-event effective properties, branch trail, blockers and asset refs;
  * a deduplicated asset catalog (830 entries for the 1521 event refs) keeping
    the recovered identity, status, hash and playback metadata;
  * the 42 recovered command semantics (av_kind/action/confidence/channels/
    defaults/ctor/execute/rules) from ``command_semantics``.

No original game media is included; only paths, hashes and recovered scalar
metadata.  Source provenance (sha256 + bytes) is pinned in the generated table.

Usage (from anywhere)::

    python tools/gameplay/gen_av_cue_table.py \
        --source <path/to/av_cues_recovered.json> [--out <table.json>]
    python tools/gameplay/gen_av_cue_table.py --check \
        --source <path/to/av_cues_recovered.json>

``--check`` regenerates the table in memory and fails if the committed bytes
differ.  The canonical source sha256/bytes are pinned below; other inputs are
rejected unless ``--allow-source-mismatch`` is passed explicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
DEFAULT_SOURCE = REPO_ROOT / "analysis" / "gameplay" / "av_cues_recovered.json"
DEFAULT_OUT = REPO_ROOT / "data" / "av" / "av_cue_table.json"

SCHEMA = "dgps4.av-cue-table/v1"
EXPECTED_SOURCE_SHA256 = "25f47d646129ac437d171a33358c6ec7e9cf89024f5481737607dd5f15f73b73"
EXPECTED_SOURCE_BYTES = 6852781

# Commands with a pure recovered decision rule ported 1:1 into the C++ runtime
# (tools/gameplay/av_cue_rules.py -> src/runtime/av_cue_sequence.cpp).
# PlayFamAnimNoVoice / PlayFamAnimKeepCamera inherit Execute 0x144d6a3b0 and
# PlaySearchFamAnim tail-jumps to 0x144d6a3b0 (docs/gameplay/av_cues_recovered.md).
MODELLED_COMMANDS = (
    "AcceptDialogue",
    "ChoiceDialogue",
    "Dialogue",
    "DialogueNoVoice",
    "HideDeathCall",
    "HideEnding",
    "HideFullscreenMovie",
    "PauseMovie",
    "PlayBGM",
    "PlayFamAnim",
    "PlayFamAnimKeepCamera",
    "PlayFamAnimNoVoice",
    "PlayFullscreenMovie",
    "PlaySearchFamAnim",
    "PlaySE",
    "PreloadMovie",
    "SetBGMVolume",
    "StopBGM",
    "StopSE",
    "VoiceSyncDialogue",
    "WaitFullscreenMovie",
    "WaitMovieTime",
)

# Commands whose Execute control flow is recorded (confirmed_exe or ctor
# defaults) but has no pure recovered selector in av_cue_rules.py yet.  The
# runtime reports them as recorded-only instead of inventing behaviour.
RECORDED_ONLY_COMMANDS = (
    "ClearVoiceEffect",
    "CountUpFamAlcoholMax",
    "PlayFamTrickCutIn",
    "PlayFullscreenFlipbook",
    "PlayMovie",
    "PlaySequence",
    "PlaySkillMovie",
    "PlayStaffRoll",
    "PreloadFamAnim",
    "PreloadFamTrickCutIn",
    "SetChallengeBGMLevel",
    "SetVoiceEffect",
    "ShowBoardPlayerAlcoholMaxPreview",
    "ShowComicFlipbook",
    "ShowDeathCall",
    "ShowEnding",
    "StopFullscreenFlipbook",
    "StopMovie",
    "VanishActor",
    "WaitPickKeyItems",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compact_voice_link(link: Dict[str, Any]) -> Dict[str, Any]:
    """Drop the repeated hypothesis note; provenance keeps one canonical copy."""
    keep = (
        "confidence",
        "exe_lookup_proven",
        "lookup_path",
        "method",
        "text_key",
        "text_table",
    )
    return {key: link[key] for key in keep if key in link}


def compact_fam_trick(trick: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key in (
        "combo_threshold",
        "combo_threshold_op",
        "entry_wait_seconds",
        "flow_script",
        "fullscreen_chroma_key",
        "fullscreen_movie",
        "fullscreen_wait",
        "trailing_animation",
    ):
        if key in trick:
            out[key] = trick[key]
    cutins = []
    for cutin in trick.get("cutins", []):
        if isinstance(cutin, dict):
            cutins.append(
                {
                    k: cutin[k]
                    for k in (
                        "enum_key",
                        "flipbook",
                        "flipbook_path",
                        "flipbook_sha256",
                        "duration_seconds",
                        "fps",
                        "num_frames",
                        "is_double",
                    )
                    if k in cutin
                }
            )
    out["cutins"] = cutins
    if "sounds" in trick:
        out["sounds"] = trick["sounds"]
    return out


def compact_asset(ref: Dict[str, Any], waves: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    kind = ref.get("kind", "unknown")
    out: Dict[str, Any] = {
        "kind": kind,
        "status": ref.get("status"),
        "confidence": ref.get("confidence"),
        "logical_path": ref.get("logical_path"),
        "role": ref.get("role"),
    }
    name = ref.get("asset_name") or ref.get("movie_name") or ref.get("tag")
    if name:
        out["asset_name"] = name
    if ref.get("sha256"):
        out["sha256"] = ref["sha256"]
    if ref.get("blockers"):
        out["blockers"] = list(ref["blockers"])
    if ref.get("category") is not None:
        out["category"] = ref["category"]

    if kind == "audio_wave":
        for key in (
            "duration_ms",
            "sample_rate",
            "channels",
            "fragment_path",
            "format",
            "raw_size",
        ):
            if key in ref:
                out[key] = ref[key]
        wave = waves.get(ref.get("logical_path", ""))
        if wave is not None:
            out["loop"] = bool(wave.get("loop", False))
            meta = wave.get("wave_meta") or {}
            if "flags" in meta:
                out["wave_flags"] = meta["flags"]
            if "duration_s" in meta and "duration_ms" not in out:
                out["duration_ms"] = round(float(meta["duration_s"]) * 1000.0)
        if "explicit_voice" in ref:
            out["explicit_voice"] = bool(ref["explicit_voice"])
        if ref.get("voice_link"):
            out["voice_link"] = compact_voice_link(ref["voice_link"])
    elif kind == "audio_sound_cue":
        cue = ref.get("cue") or {}
        for key in ("nodes", "switch_params", "exact_wave_refs", "inferred_numbered_groups"):
            if key in cue:
                out["cue_" + key] = cue[key]
        members = []
        for member in ref.get("members", []):
            if isinstance(member, dict):
                members.append(
                    {
                        k: member[k]
                        for k in (
                            "asset_name",
                            "logical_path",
                            "category",
                            "duration_ms",
                            "fragment_path",
                            "loop",
                            "sha256",
                            "status",
                        )
                        if k in member
                    }
                )
        if members:
            out["members"] = members
    elif kind == "video_movie":
        out["movie_name"] = ref.get("movie_name")
        for key in ("relative_path", "movie_package_path"):
            if key in ref:
                out[key] = ref[key]
        prepared = ref.get("prepared") or {}
        if prepared:
            out["prepared"] = {
                k: prepared[k]
                for k in (
                    "app0_path",
                    "output_relpath",
                    "duration",
                    "width",
                    "height",
                    "has_audio",
                    "sha256",
                    "video_codec",
                    "nb_frames",
                    "fps",
                    "ok",
                )
                if k in prepared
            }
        uniform = ref.get("uniform720") or {}
        if uniform:
            out["uniform720"] = {
                k: uniform[k]
                for k in (
                    "app0_path",
                    "path",
                    "duration_ms",
                    "width",
                    "height",
                    "has_audio",
                    "sha256",
                    "video_codec",
                )
                if k in uniform
            }
        video_meta = ref.get("video_meta") or {}
        if video_meta:
            out["video_meta"] = {
                k: video_meta[k]
                for k in (
                    "duration_seconds",
                    "width",
                    "height",
                    "nb_frames",
                    "codec_name",
                    "pix_fmt",
                )
                if k in video_meta
            }
        audio_meta = ref.get("audio_meta") or {}
        if "present" in audio_meta:
            out["audio_present"] = bool(audio_meta["present"])
    elif kind == "fam_animation":
        for key in ("backend", "duration_seconds", "media_source", "package_path"):
            if key in ref:
                out[key] = ref[key]
        media = ref.get("media") or {}
        if media:
            out["media"] = {
                k: media[k]
                for k in (
                    "file_path",
                    "mp4_filename",
                    "sha256",
                    "bytes",
                    "duration_seconds",
                    "width",
                    "height",
                    "fps",
                    "frame_count",
                    "has_audio",
                )
                if k in media
            }
    elif kind == "fam_gameplay_tag":
        out["tag"] = ref.get("tag") or ref.get("logical_path")
        if ref.get("direct_assets"):
            out["direct_assets"] = ref["direct_assets"]
        if ref.get("catalog_keys"):
            out["catalog_keys"] = ref["catalog_keys"]
        rows = []
        for row in ref.get("chooser_rows", []):
            if isinstance(row, dict):
                rows.append(
                    {
                        k: row[k]
                        for k in (
                            "table",
                            "row_index",
                            "result",
                            "result_kind",
                            "result_path",
                        )
                        if k in row
                    }
                )
        if rows:
            out["chooser_rows"] = rows
    elif kind == "flipbook":
        for key in (
            "duration_ms",
            "duration_seconds",
            "fps",
            "frame_count",
            "loop",
            "atlas_page_count",
        ):
            if key in ref:
                out[key] = ref[key]
    elif kind == "data_asset":
        for key in ("cooked_class", "package_path", "main_export_public_hash"):
            if key in ref:
                out[key] = ref[key]
        if ref.get("staff_roll"):
            sr = ref["staff_roll"]
            out["staff_roll"] = {
                k: sr[k]
                for k in (
                    "asset",
                    "class_name",
                    "entries_count",
                    "font_object",
                    "rows_table",
                    "scroll_speed",
                    "target_duration_seconds",
                    "end_hold_seconds",
                    "max_consecutive_blank_rows",
                    "allow_skip",
                    "audio_property_names",
                    "note",
                )
                if k in sr
            }
        if ref.get("fam_trick"):
            out["fam_trick"] = compact_fam_trick(ref["fam_trick"])
    elif kind == "event_script":
        for key in ("basename", "relative_path", "script_id"):
            if key in ref:
                out[key] = ref[key]
    elif kind == "voice_effect_preset_candidates":
        if "candidate_count" in ref:
            out["candidate_count"] = ref["candidate_count"]
        out["candidates"] = [
            {
                k: candidate[k]
                for k in ("asset_name", "logical_path", "category", "kind")
                if k in candidate
            }
            for candidate in ref.get("candidates", [])
            if isinstance(candidate, dict)
        ]
    elif kind == "voice_key_candidate":
        if ref.get("voice_link"):
            out["voice_link"] = compact_voice_link(ref["voice_link"])
    elif kind == "asset_other":
        for key in ("package_path", "resolution"):
            if key in ref:
                out[key] = ref[key]
    return out


def asset_key(ref: Dict[str, Any]) -> tuple:
    return (
        ref.get("kind"),
        ref.get("status"),
        ref.get("logical_path"),
        ref.get("role"),
        ref.get("confidence"),
    )


def build_table(source_bytes: bytes) -> Dict[str, Any]:
    source = json.loads(source_bytes.decode("utf-8"))
    if source.get("schema") != "dgps4.av-cues-recovered/1":
        raise ValueError(f"unexpected source schema: {source.get('schema')!r}")

    waves = {
        wave["logical_path"]: wave
        for wave in source["assets"]["audio_waves"]
        if isinstance(wave, dict) and "logical_path" in wave
    }

    # ---- command semantics -------------------------------------------------
    raw_cmds = source["command_semantics"]
    commands: Dict[str, Any] = {}
    for name in sorted(raw_cmds):
        sem = raw_cmds[name]
        commands[name] = {
            "av_kind": sem.get("av_kind"),
            "action": sem.get("action"),
            "confidence": sem.get("confidence"),
            "channels": list(sem.get("channels", [])),
            "ctor": sem.get("ctor"),
            "execute": sem.get("execute"),
            "defaults": sem.get("defaults", {}),
            "rules": list(sem.get("rules", [])),
        }

    # ---- events + deduplicated asset catalog -------------------------------
    events_by_script: Dict[str, List[Dict[str, Any]]] = {}
    for event in source["cue_events"]:
        events_by_script.setdefault(event["script_id"], []).append(event)

    asset_ids: Dict[tuple, int] = {}
    assets: List[Dict[str, Any]] = []

    def intern(ref: Dict[str, Any]) -> int:
        key = asset_key(ref)
        existing = asset_ids.get(key)
        if existing is not None:
            return existing
        index = len(assets)
        asset_ids[key] = index
        entry = {"id": index}
        entry.update(compact_asset(ref, waves))
        assets.append(entry)
        return index

    scripts_out: List[Dict[str, Any]] = []
    counts_by_command: Dict[str, int] = {}
    counts_by_action: Dict[str, int] = {}
    counts_by_av_kind: Dict[str, int] = {}
    refs_by_kind: Dict[str, int] = {}
    refs_by_status: Dict[str, int] = {}
    total_events = 0
    total_asset_refs = 0
    branch_steps = 0
    voice_note: Optional[str] = None

    for script in source["scripts"]:
        script_events = events_by_script.get(script["script_id"], [])
        first_event = total_events
        out_events: List[Dict[str, Any]] = []
        for event in script_events:
            total_events += 1
            if voice_note is None:
                for ref in event.get("asset_refs", []):
                    link = ref.get("voice_link")
                    if isinstance(link, dict) and link.get("note"):
                        voice_note = link["note"]
                        break
            ref_indices: List[int] = []
            for ref in event.get("asset_refs", []):
                total_asset_refs += 1
                ref_indices.append(intern(ref))
                refs_by_kind[ref.get("kind", "unknown")] = (
                    refs_by_kind.get(ref.get("kind", "unknown"), 0) + 1
                )
                status = ref.get("status", "unknown")
                refs_by_status[status] = refs_by_status.get(status, 0) + 1

            trail = []
            for step in event.get("branch_trail", []):
                trail.append(
                    [
                        step.get("export_index", -1),
                        step.get("branch_key", ""),
                        step.get("class_name", ""),
                    ]
                )
                branch_steps += 1

            out_event: Dict[str, Any] = {
                "node_id": event["node_id"],
                "command": event["command"],
                "handler_confidence": event.get("handler_confidence"),
                "category": event.get("category"),
                "export_index": event["export_index"],
                "top_level_export_index": event["top_level_export_index"],
                "top_level_order_index": event["top_level_order_index"],
                "occurrence_index": event["occurrence_index"],
                "class_name": event.get("class_name"),
                "name": event.get("name"),
                "path_export_indices": list(event.get("path_export_indices", [])),
                "branch_trail": trail,
                "effective_properties": event.get("effective_properties", {}),
                "asset_refs": ref_indices,
            }
            if event.get("blockers"):
                out_event["blockers"] = list(event["blockers"])
            out_events.append(out_event)

            cmd = event["command"]
            counts_by_command[cmd] = counts_by_command.get(cmd, 0) + 1
            action = event.get("action")
            counts_by_action[action] = counts_by_action.get(action, 0) + 1
            av_kind = event.get("av_kind")
            counts_by_av_kind[av_kind] = counts_by_av_kind.get(av_kind, 0) + 1

        out_script = {
            "script_id": script["script_id"],
            "basename": script["basename"],
            "category": script["category"],
            "relative_path": script["relative_path"],
            "asset_path": script["asset_path"],
            "sha256": script["sha256"],
            "export_count": script["export_count"],
            "root_export_index": script["root_export_index"],
            "execution_order_export_indices": list(
                script.get("execution_order_export_indices", [])
            ),
            "first_event": first_event,
            "cue_event_count": len(out_events),
            "channels": list(script.get("channels", [])),
            "cue_counts_by_command": dict(script.get("cue_counts_by_command", {})),
            "cue_counts_by_kind": dict(script.get("cue_counts_by_kind", {})),
            "has_audio_cues": bool(script.get("has_audio_cues", False)),
            "has_fam_cues": bool(script.get("has_fam_cues", False)),
            "has_video_cues": bool(script.get("has_video_cues", False)),
            "has_text_only_dialogue": bool(script.get("has_text_only_dialogue", False)),
            "unresolved_ref_count": script.get("unresolved_ref_count", 0),
            "context_dependent_ref_count": script.get("context_dependent_ref_count", 0),
            "events": out_events,
        }
        scripts_out.append(out_script)

    # ---- cross-check against p13 cross_checks ------------------------------
    checks = source.get("cross_checks", {})
    expected_commands = checks.get("counts_by_command", {})
    if counts_by_command != expected_commands:
        raise ValueError("event command counts differ from source cross_checks")
    if total_events != checks.get("cue_events_total", total_events):
        raise ValueError("cue event total differs from source cross_checks")
    if len(scripts_out) != checks.get("scripts_total", len(scripts_out)):
        raise ValueError("script total differs from source cross_checks")
    if sum(1 for s in scripts_out if s["events"]) != checks.get(
        "scripts_with_cue_events", 0
    ):
        raise ValueError("scripts-with-events count differs from source cross_checks")
    if sorted(commands) != sorted(MODELLED_COMMANDS + RECORDED_ONLY_COMMANDS):
        raise ValueError("MODELLED_COMMANDS + RECORDED_ONLY_COMMANDS != 42 commands")

    out_commands_modelled = sorted(MODELLED_COMMANDS)
    out_commands_recorded = sorted(RECORDED_ONLY_COMMANDS)
    summary = {
        "scripts_total": len(scripts_out),
        "scripts_with_cue_events": sum(1 for s in scripts_out if s["events"]),
        "scripts_without_cue_events": sum(1 for s in scripts_out if not s["events"]),
        "cue_events_total": total_events,
        "commands_total": len(commands),
        "commands_modelled": len(out_commands_modelled),
        "commands_recorded_only": len(out_commands_recorded),
        "modelled_commands": out_commands_modelled,
        "recorded_only_commands": out_commands_recorded,
        "asset_entries": len(assets),
        "asset_refs_total": total_asset_refs,
        "branch_trail_steps_total": branch_steps,
        "counts_by_command": dict(sorted(counts_by_command.items())),
        "counts_by_action": dict(sorted(counts_by_action.items())),
        "counts_by_av_kind": dict(sorted(counts_by_av_kind.items())),
        "asset_refs_by_kind": dict(sorted(refs_by_kind.items())),
        "asset_refs_by_status": dict(sorted(refs_by_status.items())),
    }

    source_meta: Dict[str, Any] = {
        "schema": source.get("schema"),
        "task": source.get("task"),
        "sha256": sha256_bytes(source_bytes),
        "bytes": len(source_bytes),
        "canonical_sha256": EXPECTED_SOURCE_SHA256,
        "canonical_bytes": EXPECTED_SOURCE_BYTES,
        "generator": source.get("generator"),
        "generator_version": source.get("generator_version"),
        "source_exe": source.get("source_exe"),
        "voice_link_hypothesis_note": voice_note,
        "label": "analysis/gameplay/av_cues_recovered.json (p13; not committed on p19)",
    }

    table = {
        "schema": SCHEMA,
        "description": (
            "Compact runtime AV cue table distilled from p13 "
            "av_cues_recovered.json: 126 EventScript cue tables, 1782 cue events, "
            "deduplicated asset catalog and 42 command semantics. No media."
        ),
        "generator": "tools/gameplay/gen_av_cue_table.py",
        "source": source_meta,
        "summary": summary,
        "commands": commands,
        "assets": assets,
        "scripts": scripts_out,
    }
    return table


def render_table(table: Dict[str, Any]) -> bytes:
    text = json.dumps(table, ensure_ascii=True, separators=(",", ":"))
    return (text + "\n").encode("utf-8")


def parse_args(argv: Optional[Iterable[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        default=str(DEFAULT_SOURCE),
        help="path to p13 av_cues_recovered.json",
    )
    parser.add_argument(
        "--out",
        default=str(DEFAULT_OUT),
        help="output compact table path (default: data/av/av_cue_table.json)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the committed table equals the regenerated bytes",
    )
    parser.add_argument(
        "--allow-source-mismatch",
        action="store_true",
        help="permit non-canonical source sha256/bytes (records actual hash)",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Optional[Iterable[str]] = None) -> int:
    args = parse_args(argv)
    source_path = Path(args.source)
    if not source_path.is_file():
        print(f"error: source JSON not found: {source_path}", file=sys.stderr)
        return 2
    source_bytes = source_path.read_bytes()
    src_sha = sha256_bytes(source_bytes)
    if (
        src_sha != EXPECTED_SOURCE_SHA256 or len(source_bytes) != EXPECTED_SOURCE_BYTES
    ) and not args.allow_source_mismatch:
        print(
            "error: source does not match canonical p13 av_cues_recovered.json "
            f"(got sha256={src_sha} bytes={len(source_bytes)}; expected "
            f"sha256={EXPECTED_SOURCE_SHA256} bytes={EXPECTED_SOURCE_BYTES}); "
            "pass --allow-source-mismatch to regenerate from another input",
            file=sys.stderr,
        )
        return 2
    try:
        table = build_table(source_bytes)
    except Exception as exc:  # noqa: BLE001
        print(f"error: failed to build table: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    rendered = render_table(table)
    out_path = Path(args.out)
    if args.check:
        if not out_path.is_file():
            print(f"error: committed table not found: {out_path}", file=sys.stderr)
            return 1
        committed = out_path.read_bytes()
        if committed != rendered:
            print(
                "error: committed table differs from regenerated output "
                f"(committed {len(committed)} B sha256={sha256_bytes(committed)}, "
                f"regenerated {len(rendered)} B sha256={sha256_bytes(rendered)})",
                file=sys.stderr,
            )
            return 1
        print(
            f"OK {out_path.name}: {len(rendered)} bytes sha256={sha256_bytes(rendered)} "
            f"scripts={table['summary']['scripts_total']} "
            f"events={table['summary']['cue_events_total']} "
            f"assets={table['summary']['asset_entries']}"
        )
        return 0
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(rendered)
    if len(rendered) >= 5 * 1024 * 1024:
        print(
            f"error: generated table is {len(rendered)} bytes (>= 5 MiB hygiene cap)",
            file=sys.stderr,
        )
        return 1
    print(
        f"wrote {out_path}: {len(rendered)} bytes sha256={sha256_bytes(rendered)} "
        f"scripts={table['summary']['scripts_total']} "
        f"events={table['summary']['cue_events_total']} "
        f"assets={table['summary']['asset_entries']} "
        f"commands={table['summary']['commands_total']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
