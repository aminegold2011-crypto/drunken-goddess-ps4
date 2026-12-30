#!/usr/bin/env python3
"""p20 agent-8 independent validator (new files only).

Independently validates a ``dg_playthrough`` host full-playthrough trace and
its save artefacts against the committed p13 recovery evidence:

* derives the direct top-level ``PlaySE`` / ``PlayBGM`` commands for all 126
  cooked EventScripts straight from ``analysis/gameplay/story_bundle.json``
  (root ``Commands`` order == script execution order, asset paths taken from the
  serialized ``Sound`` property) and maps each cue through
  ``data/audio/audio_cue_manifest.json``;
* checks that every audio record in the trace is the exact ordered projection
  of that independent table for the scripts actually dispatched in the trace
  (cue, channel, action, loop, volume, dispatch tick, record window);
* cross-checks the runtime ``analysis/parity/p20_av_cue_table.json`` against
  the independent derivation (the 5 dispatched scripts must match exactly; the
  full 109-entry table is reported with any non-dispatched divergences);
* verifies the save/load lifecycle, GameData/SystemData/settings sha256+size
  round-trips, the recovered p73 GVAS/INI containers and the on-disk files
  (GameData.sav, SystemData.sav, GameUserSettings.ini) written by the run;
* reconciles the trace summary counters with values recomputed from the trace,
  checks the expected r15 session hash from the repository's own test, and
  checks an optional second trace for byte-identical determinism;
* records honest gaps (static cue projection / no EventScript VM, single
  fixture save state round-trip, legacy flat record layout).

No original game files are read; only committed derived manifests and the
trace/save outputs under test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "dgps4.p20-agent8-validation/1"
TOOL = "tools/parity/p20_agent8_validate.py"
REQUIRED_SCREENS = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "pause",
    "settings",
    "save",
    "load",
)
AUDIO_CLASSES = ("BCS_ChobiCommand_PlaySE", "BCS_ChobiCommand_PlayBGM")
REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[2]

HONEST_GAPS = [
    {
        "id": "eventscript_vm_not_linked",
        "detail": (
            "dg_playthrough links the recovered host modules but not the EventScript VM / "
            "BCS_ChobiCommand handlers; audio cue records are a static projection of the p13 "
            "cue table emitted at each script's dispatch tick. Intra-script Wait offsets are "
            "not modelled and no PCM audio is decoded or played."
        ),
    },
    {
        "id": "save_load_single_fixture_state",
        "detail": (
            "Save/load round-trips one host-constructed profile/system/settings state through the "
            "recovered p73 GVAS (GameData.sav, SystemData.sav) and INI (GameUserSettings.ini) "
            "serializers and re-parses the written bytes; it does not cross-load a save produced "
            "by the original Windows shipping game and pins LastSavedTime=0 for determinism."
        ),
    },
    {
        "id": "legacy_flat_record_layout",
        "detail": (
            "The trace header claims dg-parity-trace-v1 and lists 12 screens, but body records "
            "use the legacy flat host layout (no per-record schema/seq fields); this is the "
            "format accepted by tools/parity/run_parity.py validate and the host parser."
        ),
    },
    {
        "id": "post_title_fixed_tick_bases",
        "detail": (
            "After the boot/title prefix, menu/bar_round/search/result/save/load stages are "
            "driven by host scenario inputs on fixed tick bases rather than a complete input "
            "replay."
        ),
    },
    {
        "id": "result_growth_fixed_inputs",
        "detail": (
            "Result growth values (xp=0, level=1, alcohol=0) are the r15 GameOver transition "
            "inputs for this scenario, not a full player-progression state."
        ),
    },
    {
        "id": "no_original_runtime_capture",
        "detail": (
            "The trace is a port host composition; it was not compared byte-for-byte against "
            "a live original Windows UE 5.8 capture in this validator."
        ),
    },
]

SAVE_LIFECYCLE = [
    ("load", "system"),
    ("save", "system"),
    ("save", "GameData"),
    ("save", "SystemData"),
    ("save", "settings"),
    ("load", "GameData"),
    ("load", "SystemData"),
    ("load", "settings"),
]


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_trace(path: Path) -> Tuple[List[Dict[str, Any]], bytes, str]:
    raw = Path(path).read_bytes()
    text = raw.decode("utf-8")
    records: List[Dict[str, Any]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
    return records, raw, sha256_bytes(raw)


def _prop_map(export: Dict[str, Any]) -> Dict[str, Any]:
    return {p.get("name"): p.get("value") for p in (export.get("properties") or [])}


def _sound_path(props: Dict[str, Any]) -> str:
    sound = props.get("Sound") or {}
    inst = sound.get("instanced_struct") if isinstance(sound, dict) else None
    inner = (inst or {}).get("properties") or {}
    return str(inner.get("Path") or "")


def _parse_audio_path(path: str) -> Tuple[str, str, str]:
    """Return (raw_category, asset_name, logical_asset) from a cooked audio path."""
    if not path.startswith("/Game/Bacchus/Audio/"):
        raise ValueError(f"unexpected audio asset path: {path!r}")
    parts = path.split("/")
    raw_category = parts[4]
    file_name = parts[-1].split(".")[0]
    logical = "/".join(parts[:-1] + [file_name])
    return raw_category, file_name, logical


# ---------------------------------------------------------------------------
# independent p13 AV derivation (story_bundle.json)
# ---------------------------------------------------------------------------

def derive_direct_av(repo_root: Path) -> Dict[str, Any]:
    """Derive direct top-level PlaySE/PlayBGM commands from story_bundle.json.

    A command is direct/top-level iff its export index appears in the root
    script export's ``Commands`` reference list (which equals the script's
    ``execution_order_export_indices``). Nested branch commands are only
    reachable via other commands' references and are excluded.
    """
    bundle = load_json(repo_root / "analysis" / "gameplay" / "story_bundle.json")
    manifest = load_json(repo_root / "data" / "audio" / "audio_cue_manifest.json")
    manifest_assets = manifest.get("assets") or {}
    manifest_cues = manifest.get("cues") or {}

    scripts: Dict[str, List[Dict[str, Any]]] = {}
    assets_checked = 0
    root_order_match = 0
    root_order_mismatch: List[str] = []
    unknown_assets: List[str] = []
    sound_cue_resolutions: List[Dict[str, Any]] = []
    total_commands = 0

    for asset in bundle.get("assets") or []:
        assets_checked += 1
        name = asset.get("basename") or ""
        by_idx = {e["export_index"]: e for e in (asset.get("exports") or [])}
        root = by_idx.get(asset.get("root_export_index"))
        exec_order = list(asset.get("execution_order_export_indices") or [])
        root_tokens = ((root or {}).get("references") or {}).get("Commands") or []
        root_cmds = [int(tok.split("#")[-1]) for tok in root_tokens if str(tok).split("#")[-1].isdigit()]
        if root is not None and root_cmds == exec_order:
            root_order_match += 1
        else:
            root_order_mismatch.append(name)

        entries: List[Dict[str, Any]] = []
        for order_index, export_index in enumerate(exec_order):
            export = by_idx.get(export_index)
            if export is None:
                continue
            cls = export.get("class_name") or ""
            if cls not in AUDIO_CLASSES:
                continue
            props = _prop_map(export)
            sound_path = _sound_path(props)
            try:
                raw_cat, file_name, logical = _parse_audio_path(sound_path)
            except ValueError as exc:
                unknown_assets.append(f"{name}#{export_index}: {exc}")
                continue
            if cls == "BCS_ChobiCommand_PlayBGM":
                channel = "bgm"
                action = "play"
                category = "bgm"
                cue = f"bgm/{file_name}"
                loop: Optional[bool] = None
                cue_kind = "wave"
                cue_mode: Optional[str] = None
                manifest_missing = False
                manifest_entry = manifest_assets.get(cue)
                if manifest_entry is not None:
                    flags = manifest_entry.get("flags") or []
                    loop = "loop" in flags
                elif file_name in manifest_cues:
                    # SoundCue asset (e.g. BGM/SC_bgm210_Once): the cue manifest
                    # ``cues`` table owns its identity/category/mode. A SoundCue
                    # with mode ``once`` is a non-looping one-shot cue -> loop
                    # false; it is NOT a wave asset so it has no ``/`` asset id
                    # and no manifest loop flag.
                    cue_def = manifest_cues[file_name]
                    cue = file_name
                    category = str(cue_def.get("cat") or "bgm")
                    cue_kind = "sound_cue"
                    cue_mode = cue_def.get("mode")
                    if cue_mode == "once":
                        loop = False
                    manifest_entry = cue_def
                else:
                    manifest_missing = True
                entry: Dict[str, Any] = {
                    "script": name,
                    "export_index": export_index,
                    "order": order_index,
                    "command": "PlayBGM",
                    "action": action,
                    "channel": channel,
                    "category": category,
                    "cue": cue,
                    "cue_kind": cue_kind,
                    "asset": logical,
                    "loop": loop,
                    "keep_after_script_end": bool(props.get("bKeepAfterScriptEnd", False)),
                    "sound_path": sound_path,
                }
                if cue_mode is not None:
                    entry["cue_mode"] = cue_mode
                if manifest_missing:
                    entry["manifest_missing"] = True
                if cue_kind == "sound_cue":
                    sound_cue_resolutions.append(
                        {
                            "script": name,
                            "export_index": export_index,
                            "order": order_index,
                            "command": "PlayBGM",
                            "asset": logical,
                            "cue": cue,
                            "category": category,
                            "cue_mode": cue_mode,
                            "variants": list((manifest_entry or {}).get("variants") or []),
                            "loop": loop,
                        }
                    )
            else:
                raw_lower = raw_cat.lower()
                category = raw_lower
                channel = raw_lower
                cue = f"{raw_lower}/{file_name}"
                cue_kind = "wave"
                cue_mode = None
                manifest_missing = False
                manifest_entry = manifest_assets.get(cue)
                if manifest_entry is not None:
                    category = str(manifest_entry.get("cat") or raw_lower)
                    channel = category
                elif file_name in manifest_cues:
                    # SoundCue referenced by PlaySE: resolve via the cue table
                    # (cue id = SoundCue asset name, category = cue category).
                    cue_def = manifest_cues[file_name]
                    cue = file_name
                    category = str(cue_def.get("cat") or raw_lower)
                    channel = category
                    cue_kind = "sound_cue"
                    cue_mode = cue_def.get("mode")
                    manifest_entry = cue_def
                    sound_cue_resolutions.append(
                        {
                            "script": name,
                            "export_index": export_index,
                            "order": order_index,
                            "command": "PlaySE",
                            "asset": logical,
                            "cue": cue,
                            "category": category,
                            "cue_mode": cue_mode,
                            "variants": list(cue_def.get("variants") or []),
                        }
                    )
                else:
                    manifest_missing = True
                entry = {
                    "script": name,
                    "export_index": export_index,
                    "order": order_index,
                    "command": "PlaySE",
                    "action": "one_shot",
                    "channel": channel,
                    "category": category,
                    "cue": cue,
                    "cue_kind": cue_kind,
                    "asset": logical,
                    "loop": bool(props.get("Loop", False)),
                    "volume": float(props.get("Volume", 1.0)),
                    "keep_after_script_end": bool(props.get("bKeepAfterScriptEnd", False)),
                    "sound_path": sound_path,
                }
                if cue_mode is not None:
                    entry["cue_mode"] = cue_mode
                if props.get("Name"):
                    entry["name"] = props["Name"]
                if manifest_missing:
                    entry["manifest_missing"] = True
            entries.append(entry)
            total_commands += 1
        if entries:
            scripts[name] = entries

    counts = {
        "assets_checked": assets_checked,
        "root_order_match": root_order_match,
        "root_order_mismatch": root_order_mismatch,
        "scripts_with_direct_cues": len(scripts),
        "direct_entries": total_commands,
        "play_bgm": sum(1 for es in scripts.values() for e in es if e["command"] == "PlayBGM"),
        "play_se": sum(1 for es in scripts.values() for e in es if e["command"] == "PlaySE"),
        "sound_cue_entries": sum(1 for es in scripts.values() for e in es if e.get("cue_kind") == "sound_cue"),
        "unknown_assets": unknown_assets,
    }
    return {
        "scripts": scripts,
        "counts": counts,
        "manifest": manifest,
        "sound_cue_resolutions": sound_cue_resolutions,
    }


def expected_trace_audio_fields(entry: Dict[str, Any]) -> Dict[str, Any]:
    """Map a derived cue entry to the trace audio record payload (no type/tick)."""
    out: Dict[str, Any] = {
        "action": entry["action"],
        "channel": entry["channel"],
        "cue": entry["cue"],
        "loop": entry["loop"],
    }
    if entry["command"] == "PlaySE":
        out["volume"] = entry.get("volume", 1.0)
        if entry.get("name"):
            out["name"] = entry["name"]
    return out


# ---------------------------------------------------------------------------
# validator
# ---------------------------------------------------------------------------

class Checker:
    def __init__(self) -> None:
        self.checks: List[Dict[str, Any]] = []

    def add(
        self,
        cid: str,
        category: str,
        ok: bool,
        detail: str,
        *,
        fail_detail: Optional[str] = None,
        warn_only: bool = False,
    ) -> bool:
        status = "pass" if ok else ("warn" if warn_only else "fail")
        entry = {"id": cid, "category": category, "status": status, "detail": detail}
        if not ok and fail_detail:
            entry["fail_detail"] = fail_detail
        self.checks.append(entry)
        return ok

    def info(self, cid: str, category: str, detail: str, *, status: str = "info") -> None:
        self.checks.append({"id": cid, "category": category, "status": status, "detail": detail})

    def counts(self) -> Dict[str, int]:
        out = {"passed": 0, "failed": 0, "warnings": 0, "info": 0}
        for c in self.checks:
            key = {
                "pass": "passed",
                "fail": "failed",
                "warn": "warnings",
                "info": "info",
            }[c["status"]]
            out[key] += 1
        return out

    def failures(self) -> List[Dict[str, Any]]:
        return [c for c in self.checks if c["status"] == "fail"]

    def warnings(self) -> List[Dict[str, Any]]:
        return [c for c in self.checks if c["status"] == "warn"]


def _extract_expected_session_hash(repo_root: Path) -> Tuple[Optional[str], Optional[str]]:
    path = repo_root / "tests" / "gameplay" / "test_main_game_session_scenario.cpp"
    if not path.exists():
        return None, None
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(
        r'DG_CHECK_EQ\(\s*first\.trace_hash\s*,\s*std::string\(\s*"([0-9a-f]{16})"\s*\)\s*\)',
        text,
    )
    if not m:
        return None, str(path)
    return m.group(1), str(path)


def validate(
    trace_path: Path,
    *,
    repo_root: Path = REPO_ROOT_DEFAULT,
    summary_path: Optional[Path] = None,
    save_dir: Optional[Path] = None,
    second_trace: Optional[Path] = None,
    av_table: Optional[Path] = None,
) -> Dict[str, Any]:
    chk = Checker()
    trace_path = Path(trace_path)
    records, raw, trace_sha = load_trace(trace_path)
    body = records[1:-1] if len(records) >= 2 else []

    report: Dict[str, Any] = {
        "schema": SCHEMA,
        "tool": TOOL,
        "trace": {
            "path": str(trace_path),
            "bytes": len(raw),
            "sha256": trace_sha,
            "records": len(records),
        },
    }

    # -- header / summary / coverage -------------------------------------
    if len(records) < 2:
        chk.add("trace.structure", "trace", False, "trace needs at least header+summary records")
        report.update(_finish(chk, report))
        return report

    header, summary = records[0], records[-1]
    chk.add(
        "trace.header",
        "trace",
        header.get("type") == "header" and header.get("schema") == "dg-parity-trace-v1",
        f"header type={header.get('type')!r} schema={header.get('schema')!r} source={header.get('source')!r}",
    )
    chk.add(
        "trace.header_source",
        "trace",
        header.get("source") == "port" and header.get("tick_rate") == 60,
        f"source={header.get('source')!r} tick_rate={header.get('tick_rate')!r}",
    )
    header_screens = list(header.get("screens") or [])
    chk.add(
        "trace.header_screens",
        "trace",
        set(REQUIRED_SCREENS).issubset(set(header_screens)),
        f"header screens={header_screens}",
        fail_detail=f"missing required screens: {sorted(set(REQUIRED_SCREENS) - set(header_screens))}",
    )
    chk.add(
        "trace.summary",
        "trace",
        summary.get("type") == "summary" and summary.get("result") == "ok",
        f"summary type={summary.get('type')!r} result={summary.get('result')!r}",
    )
    observed_screens = sorted(
        {str(r["screen"]) for r in body if isinstance(r.get("screen"), str) and r["screen"]}
    )
    chk.add(
        "screens.observed_coverage",
        "trace",
        set(REQUIRED_SCREENS).issubset(set(observed_screens)),
        f"observed screens ({len(observed_screens)}): {observed_screens}",
        fail_detail=f"missing observed screens: {sorted(set(REQUIRED_SCREENS) - set(observed_screens))}",
    )
    chk.add(
        "screens.header_matches_observed",
        "trace",
        set(header_screens) == set(observed_screens),
        f"header={sorted(header_screens)} observed={observed_screens}",
        warn_only=True,
    )
    ticks = [r.get("tick") for r in body]
    monotonic = all(isinstance(t, int) for t in ticks) and all(
        ticks[i] <= ticks[i + 1] for i in range(len(ticks) - 1)
    )
    chk.add(
        "trace.ticks_monotonic",
        "trace",
        bool(monotonic),
        f"body ticks monotonic non-decreasing ({len(ticks)} records, {ticks[0] if ticks else None}..{ticks[-1] if ticks else None})",
    )
    state_records = [r for r in body if r.get("type") == "state"]
    last_state = state_records[-1] if state_records else None
    final_screen = summary.get("final_screen")
    chk.add(
        "trace.final_screen",
        "trace",
        bool(last_state) and last_state.get("screen") == final_screen,
        f"summary.final_screen={final_screen!r} last state screen={last_state.get('screen') if last_state else None!r} tick={last_state.get('tick') if last_state else None}",
        warn_only=True,
    )

    # -- determinism ------------------------------------------------------
    if second_trace is not None:
        try:
            _, raw2, sha2 = load_trace(Path(second_trace))
            identical = raw == raw2
            detail = (
                f"trace sha256={trace_sha} second sha256={sha2} bytes={len(raw)}/{len(raw2)} "
                f"byte_identical={identical}"
            )
            chk.add("determinism.byte_identical", "determinism", identical, detail)
            report["determinism"] = {
                "checked": True,
                "second_trace": str(second_trace),
                "second_sha256": sha2,
                "second_bytes": len(raw2),
                "byte_identical": identical,
            }
        except Exception as exc:  # noqa: BLE001 - report read failures as failed check
            chk.add("determinism.byte_identical", "determinism", False, f"cannot read second trace: {exc}")
            report["determinism"] = {"checked": True, "error": str(exc)}
    else:
        report["determinism"] = {"checked": False}

    # -- independent AV derivation ---------------------------------------
    derived = derive_direct_av(repo_root)
    dcounts = derived["counts"]
    derived_scripts = derived["scripts"]
    manifest = derived["manifest"]
    manifest_assets = manifest.get("assets") or {}

    chk.add(
        "av.story_bundle_root_order",
        "audio",
        dcounts["root_order_match"] == dcounts["assets_checked"] == 126 and not dcounts["root_order_mismatch"],
        f"{dcounts['root_order_match']}/{dcounts['assets_checked']} script root Commands == execution_order",
        fail_detail=f"mismatches: {dcounts['root_order_mismatch']}",
    )
    chk.add(
        "av.direct_command_counts",
        "audio",
        dcounts["scripts_with_direct_cues"] == 50
        and dcounts["direct_entries"] == 109
        and dcounts["play_bgm"] == 27
        and dcounts["play_se"] == 82
        and not dcounts["unknown_assets"],
        f"derived from story_bundle.json: {dcounts['scripts_with_direct_cues']} scripts / "
        f"{dcounts['direct_entries']} direct top-level commands "
        f"(PlayBGM={dcounts['play_bgm']}, PlaySE={dcounts['play_se']})",
        fail_detail=f"unexpected counts or unknown assets: {dcounts['unknown_assets']}",
    )

    # -- trace script dispatch events ------------------------------------
    dispatch_pos = [
        (i, r) for i, r in enumerate(records)
        if r.get("type") == "event" and r.get("name") == "script"
    ]
    dispatches = []
    for i, r in dispatch_pos:
        detail = str(r.get("detail") or "")
        script = detail.split()[0] if detail.split() else ""
        dispatches.append({"index": i, "tick": r.get("tick"), "script": script})
    completed = [
        (str(r.get("detail") or "").split()[0] if str(r.get("detail") or "").split() else "", r.get("tick"))
        for r in records
        if r.get("type") == "event" and r.get("name") == "script_completed"
    ]
    dispatch_pairs = [(d["script"], d["tick"]) for d in dispatches]
    chk.add(
        "trace.script_dispatch_pairs",
        "trace",
        len(dispatches) > 0 and len(completed) == len(dispatches) and completed == dispatch_pairs,
        f"script dispatches={len(dispatches)} script_completed={len(completed)} paired name+tick equal",
    )
    dispatched_names = sorted({d["script"] for d in dispatches})
    dispatched_with_cues = [d for d in dispatches if derived_scripts.get(d["script"])]

    # expected audio sequence in dispatch order
    expected_windows: List[Dict[str, Any]] = []
    expected_seq: List[Dict[str, Any]] = []
    for d in dispatches:
        entries = derived_scripts.get(d["script"], [])
        if not entries:
            continue
        payloads = [expected_trace_audio_fields(e) for e in entries]
        expected_windows.append(
            {
                "script": d["script"],
                "tick": d["tick"],
                "count": len(entries),
                "expected": payloads,
                "entries": [
                    {k: e[k] for k in ("export_index", "order", "command", "cue", "channel", "action", "loop") if k in e}
                    for e in entries
                ],
            }
        )
        for p in payloads:
            expected_seq.append({**p, "tick": d["tick"], "script": d["script"]})

    # -- audio record checks ---------------------------------------------
    audio_indices = [i for i, r in enumerate(records) if r.get("type") == "audio"]
    audio_records = [records[i] for i in audio_indices]
    chk.add(
        "audio.record_count",
        "audio",
        len(audio_records) == len(expected_seq),
        f"trace audio records={len(audio_records)} expected from dispatched scripts={len(expected_seq)} "
        f"(scripts with cues={len(expected_windows)})",
        fail_detail=f"expected {len(expected_seq)}, found {len(audio_records)}",
    )
    chk.add(
        "audio.classification_counts",
        "audio",
        sum(1 for r in audio_records if r.get("action") == "play" and r.get("channel") == "bgm") == 5
        and sum(1 for r in audio_records if r.get("action") == "one_shot") == 9
        and len({d["script"] for d in dispatched_with_cues}) == 5,
        f"bgm play={sum(1 for r in audio_records if r.get('action') == 'play')} "
        f"one_shot={sum(1 for r in audio_records if r.get('action') == 'one_shot')} "
        f"cue scripts={sorted({d['script'] for d in dispatched_with_cues})}",
        fail_detail=f"expected bgm=5 one_shot=9 scripts=5; got bgm={sum(1 for r in audio_records if r.get('action') == 'play')} "
        f"one_shot={sum(1 for r in audio_records if r.get('action') == 'one_shot')} "
        f"scripts={sorted({d['script'] for d in dispatched_with_cues})}",
    )

    # sequence comparison in trace order
    seq_diffs: List[str] = []
    for k in range(max(len(audio_records), len(expected_seq))):
        if k >= len(audio_records):
            seq_diffs.append(f"#{k}: missing actual record, expected {expected_seq[k]}")
            continue
        if k >= len(expected_seq):
            seq_diffs.append(f"#{k}: unexpected actual record {audio_records[k]}")
            continue
        act = audio_records[k]
        exp = expected_seq[k]
        act_payload = {kk: vv for kk, vv in act.items() if kk not in ("type", "tick")}
        exp_payload = {kk: vv for kk, vv in exp.items() if kk not in ("type", "tick", "script")}
        if act_payload != exp_payload or act.get("tick") != exp["tick"]:
            seq_diffs.append(
                f"#{k} tick {act.get('tick')} vs {exp['tick']} ({exp['script']}): "
                f"actual={act_payload} expected={exp_payload}"
            )
    chk.add(
        "audio.sequence_matches_p13_derivation",
        "audio",
        not seq_diffs and len(audio_records) == len(expected_seq),
        f"{len(audio_records)} audio records match the independent p13 projection in order "
        f"(cue/channel/action/loop/volume/tick)",
        fail_detail="; ".join(seq_diffs[:8]),
    )

    # per-dispatch windows: audio must only occur between a script dispatch and
    # the next dispatch, at that dispatch's tick, matching that script's cues.
    window_reports: List[Dict[str, Any]] = []
    window_failures: List[str] = []
    audio_seen_in_windows = 0
    for k, (idx, rec) in enumerate(dispatch_pos):
        script = dispatches[k]["script"]
        tick = dispatches[k]["tick"]
        end = dispatch_pos[k + 1][0] if k + 1 < len(dispatch_pos) else len(records) - 1
        aud = [records[j] for j in range(idx + 1, end) if records[j].get("type") == "audio"]
        if not aud and not derived_scripts.get(script):
            continue
        audio_seen_in_windows += len(aud)
        entries = derived_scripts.get(script, [])
        expected_payloads = [expected_trace_audio_fields(e) for e in entries]
        actual_payloads = [
            {kk: vv for kk, vv in r.items() if kk not in ("type", "tick")} for r in aud
        ]
        ok = (
            actual_payloads == expected_payloads
            and all(r.get("tick") == tick for r in aud)
        )
        if not ok:
            window_failures.append(
                f"{script}@{tick}: actual={actual_payloads} expected={expected_payloads} "
                f"ticks={[r.get('tick') for r in aud]}"
            )
        window_reports.append(
            {
                "script": script,
                "dispatch_index": idx,
                "tick": tick,
                "count": len(aud),
                "cues": [r.get("cue") for r in aud],
                "expected_cues": [p["cue"] for p in expected_payloads],
                "match": ok,
            }
        )
    chk.add(
        "audio.dispatch_windows",
        "audio",
        not window_failures and audio_seen_in_windows == len(audio_records),
        "audio records attributed to dispatch windows: "
        + ", ".join(f"{w['script']}@{w['tick']}x{w['count']}" for w in window_reports),
        fail_detail="; ".join(window_failures[:6])
        + ("" if audio_seen_in_windows == len(audio_records) else
           f"; {len(audio_records) - audio_seen_in_windows} audio records outside script dispatch windows"),
    )
    chk.add(
        "audio.required_script_attribution",
        "audio",
        [w["script"] for w in window_reports] == ["CS_EVENT_000_00", "CS_EVENT_010_00", "CS_Battle_Win", "CS_Battle_Lose", "CS_EVENT_020_00"]
        and [w["tick"] for w in window_reports] == [2571, 2590, 2590, 2596, 2601],
        "cue scripts in dispatch order: "
        + ", ".join(f"{w['script']}@{w['tick']}" for w in window_reports),
        fail_detail="unexpected script/tick attribution",
    )

    # cue manifest + semantics checks
    cue_issues: List[str] = []
    bgm_loop_issues: List[str] = []
    for r in audio_records:
        cue = r.get("cue")
        ch = r.get("channel")
        if not isinstance(cue, str) or "/" not in cue:
            cue_issues.append(f"bad cue {cue!r}")
            continue
        mf = manifest_assets.get(cue)
        if mf is None:
            cue_issues.append(f"{cue}: not in audio_cue_manifest assets")
            continue
        if mf.get("cat") != ch:
            cue_issues.append(f"{cue}: manifest cat={mf.get('cat')!r} != channel={ch!r}")
        if r.get("action") == "play":
            if ch != "bgm" or r.get("loop") is not True or "volume" in r:
                cue_issues.append(f"{cue}: bad bgm payload {r}")
            if "loop" not in (mf.get("flags") or []):
                bgm_loop_issues.append(f"{cue}: manifest lacks loop flag")
        elif r.get("action") == "one_shot":
            if r.get("loop") is not False or r.get("volume") != 1.0:
                cue_issues.append(f"{cue}: bad one_shot payload volume={r.get('volume')} loop={r.get('loop')}")
        else:
            cue_issues.append(f"{cue}: unknown action {r.get('action')!r}")
    chk.add(
        "audio.manifest_cues",
        "audio",
        not cue_issues,
        f"all {len(audio_records)} audio cues exist in data/audio/audio_cue_manifest.json with matching category",
        fail_detail="; ".join(cue_issues[:8]),
    )
    chk.add(
        "audio.bgm_loop_semantics",
        "audio",
        not bgm_loop_issues,
        "all bgm PlayBGM cues are manifest assets flagged loop and emitted as action=play/channel=bgm/loop=true without volume",
        fail_detail="; ".join(bgm_loop_issues[:8]),
    )

    # -- runtime av cue table cross-check --------------------------------
    table_path = Path(av_table) if av_table is not None else repo_root / "analysis" / "parity" / "p20_av_cue_table.json"
    counters = summary.get("counters") or {}
    table_report: Dict[str, Any] = {"path": str(table_path), "present": table_path.exists()}
    if table_path.exists():
        table_sha = sha256_file(table_path)
        table = load_json(table_path)
        table_report.update(
            {
                "sha256": table_sha,
                "schema": table.get("schema"),
                "counts": table.get("counts"),
            }
        )
        if "av_cue_table_sha256" in counters:
            chk.add(
                "av.table_sha256",
                "audio",
                counters.get("av_cue_table_sha256") == table_sha,
                f"trace summary av_cue_table_sha256={counters.get('av_cue_table_sha256')} == table file sha256={table_sha}",
            )
        else:
            chk.add(
                "av.table_sha256",
                "audio",
                False,
                "trace summary has no av_cue_table_sha256 counter",
                warn_only=True,
            )
        table_scripts = table.get("scripts") or {}
        # dispatched scripts must match derived entries exactly
        dispatched_diffs: List[str] = []
        fields = ("action", "category", "channel", "command", "cue", "export_index", "loop", "order", "asset")
        for d in dispatched_with_cues:
            script = d["script"]
            de = derived_scripts.get(script, [])
            te = table_scripts.get(script, [])
            if len(de) != len(te):
                dispatched_diffs.append(f"{script}: len table={len(te)} derived={len(de)}")
                continue
            for i, (a, b) in enumerate(zip(de, te)):
                for k in fields:
                    if k == "loop" and a["command"] == "PlayBGM":
                        # the runtime table omits `loop` when the SoundCue/wave
                        # is not a looping manifest asset; absent == false.
                        if bool(b.get("loop", False)) != bool(a.get("loop", False)):
                            dispatched_diffs.append(
                                f"{script}[{i}].loop: table={b.get('loop')!r} derived={a.get('loop')!r}"
                            )
                        continue
                    if a.get(k) != b.get(k):
                        dispatched_diffs.append(f"{script}[{i}].{k}: table={b.get(k)!r} derived={a.get(k)!r}")
                if a["command"] == "PlaySE":
                    if float(b.get("volume", 1.0)) != float(a.get("volume", 1.0)):
                        dispatched_diffs.append(f"{script}[{i}].volume: table={b.get('volume')!r} derived={a.get('volume')!r}")
                    if a.get("name") != b.get("name"):
                        dispatched_diffs.append(f"{script}[{i}].name: table={b.get('name')!r} derived={a.get('name')!r}")
        chk.add(
            "av.table_dispatched_scripts",
            "audio",
            not dispatched_diffs,
            f"runtime table entries for the 5 dispatched cue scripts match the independent story_bundle derivation "
            f"({sum(len(derived_scripts[d['script']]) for d in dispatched_with_cues)} cues)",
            fail_detail="; ".join(dispatched_diffs[:10]),
        )
        # whole table comparison: every entry of the runtime table must match
        # the independent story_bundle derivation (wave assets via manifest
        # ``assets``, SoundCues via manifest ``cues`` - e.g. SC_bgm210_Once).
        all_diffs: List[Dict[str, Any]] = []
        matched_entries = 0
        for script in sorted(set(derived_scripts) | set(table_scripts)):
            de = derived_scripts.get(script, [])
            te = table_scripts.get(script, [])
            if len(de) != len(te):
                all_diffs.append({"script": script, "kind": "len", "derived": len(de), "table": len(te)})
                continue
            for i, (a, b) in enumerate(zip(de, te)):
                mism = {}
                for k in fields:
                    if k == "loop" and a["command"] == "PlayBGM":
                        if bool(b.get("loop", False)) != bool(a.get("loop", False)):
                            mism[k] = {"derived": a.get("loop"), "table": b.get("loop")}
                        continue
                    if a.get(k) != b.get(k):
                        mism[k] = {"derived": a.get(k), "table": b.get(k)}
                if a["command"] == "PlaySE" and float(a.get("volume", 1.0)) != float(b.get("volume", 1.0)):
                    mism["volume"] = {"derived": a.get("volume"), "table": b.get("volume")}
                if a["command"] == "PlaySE" and a.get("name") != b.get("name"):
                    mism["name"] = {"derived": a.get("name"), "table": b.get("name")}
                if mism:
                    all_diffs.append({
                        "script": script,
                        "order": a.get("order"),
                        "cue": a.get("cue"),
                        "cue_kind": a.get("cue_kind"),
                        "diff": mism,
                    })
                else:
                    matched_entries += 1
        table_counts = table.get("counts") or {}
        counts_ok = (
            table_counts.get("entries") == dcounts["direct_entries"] == 109
            and table_counts.get("play_bgm") == dcounts["play_bgm"] == 27
            and table_counts.get("play_se") == dcounts["play_se"] == 82
            and table_counts.get("scripts") == dcounts["scripts_with_direct_cues"] == 50
        )
        table_report.update(
            {
                "table_entries": sum(len(v) for v in table_scripts.values()),
                "derived_entries": dcounts["direct_entries"],
                "matched_entries": matched_entries,
                "divergences": all_diffs,
                "sound_cue_resolutions": derived.get("sound_cue_resolutions", []),
                "table_counts_match": counts_ok,
            }
        )
        chk.add(
            "av.table_full_crosscheck",
            "audio",
            len(all_diffs) == 0 and matched_entries == dcounts["direct_entries"] == 109 and counts_ok,
            f"full table cross-check: {matched_entries}/{dcounts['direct_entries']} entries identical to the independent "
            f"derivation (wave assets via manifest assets, {dcounts['sound_cue_entries']} SoundCue entry via manifest cues)",
            fail_detail=(
                f"{len(all_diffs)} divergence(s): {json.dumps(all_diffs[:4], ensure_ascii=False)}; counts_ok={counts_ok}"
            ),
        )
    else:
        chk.add(
            "av.table_present",
            "audio",
            False,
            f"runtime cue table not found at {table_path}",
            warn_only=False,
        )
    report["av_table"] = table_report

    # -- save / load (recovered p73 GVAS + INI) ---------------------------
    saves = [(i, r) for i, r in enumerate(records) if r.get("type") == "save"]
    lifecycle = [(r.get("action"), r.get("slot")) for _, r in saves]
    chk.add(
        "save.lifecycle",
        "save",
        lifecycle == SAVE_LIFECYCLE and all(r.get("result") == "ok" for _, r in saves),
        f"save records={len(saves)} lifecycle={lifecycle} all result=ok",
        fail_detail=f"expected {SAVE_LIFECYCLE}, found {lifecycle} results={[r.get('result') for _, r in saves]}",
    )
    save_by: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for _, r in saves:
        save_by[(str(r.get("action")), str(r.get("slot")))] = r

    def _roundtrip(slot: str, cid: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        s = save_by.get(("save", slot))
        l = save_by.get(("load", slot))
        if s is None or l is None:
            return None, f"missing save/load record for {slot}"
        s_sha, l_sha = s.get("sha256"), l.get("sha256")
        s_size, l_size = s.get("size"), l.get("size")
        ok = (
            isinstance(s_sha, str) and len(s_sha) == 64
            and s_sha == l_sha
            and isinstance(s_size, int) and s_size > 0 and s_size == l_size
        )
        chk.add(
            cid,
            "save",
            ok,
            f"{slot} save sha256={s_sha} size={s_size}; load sha256={l_sha} size={l_size}",
            fail_detail=f"{slot} save/load digest or size mismatch: save=({s_sha},{s_size}) load=({l_sha},{l_size})",
        )
        return s, None

    save_gamedata, _ = _roundtrip("GameData", "save.roundtrip_GameData")
    save_system, _ = _roundtrip("SystemData", "save.roundtrip_SystemData")
    save_settings, _ = _roundtrip("settings", "save.roundtrip_settings")
    chk.add(
        "save.system_save_load",
        "save",
        ("load", "system") in save_by
        and ("save", "system") in save_by
        and save_by[("load", "system")].get("tick") == 0
        and save_by[("save", "system")].get("result") == "ok",
        f"system load tick={save_by.get(('load', 'system'), {}).get('tick')} "
        f"system save tick={save_by.get(('save', 'system'), {}).get('tick')}",
    )
    verified_ev = next(
        (r for r in body if r.get("type") == "event" and r.get("name") == "save_load_verified"),
        None,
    )
    vdata = (verified_ev or {}).get("data") or {}
    search_ev_for_coins = next(
        (r for r in body if r.get("type") == "event" and r.get("name") == "search_log_summary"),
        None,
    )
    search_coins = ((search_ev_for_coins or {}).get("data") or {}).get("coins")
    chk.add(
        "save.verified_event",
        "save",
        verified_ev is not None
        and vdata.get("format") == "GVAS+INI"
        and vdata.get("profile_equal") is True
        and vdata.get("system_equal") is True
        and vdata.get("settings_equal") is True
        and vdata.get("save_data_version") == 3
        and vdata.get("coins") == search_coins
        and vdata.get("unlocked_drinks") == 2
        and vdata.get("acquired_souls") == 1
        and vdata.get("player_level") == 1
        and vdata.get("game_level") == 1
        and vdata.get("sound_volume_master") == 100,
        f"save_load_verified event tick={(verified_ev or {}).get('tick')}: {vdata}",
        fail_detail=f"missing or inconsistent save_load_verified event: {vdata}",
    )

    # on-disk save files (recovered BcsPaths layout directly under save_dir)
    resolved_save_dir: Optional[Path] = Path(save_dir) if save_dir is not None else None
    if resolved_save_dir is None:
        candidate = trace_path.parent / "save_state"
        if candidate.is_dir():
            resolved_save_dir = candidate
    save_files_report: Dict[str, Any] = {"checked": False}
    summary_counters = summary.get("counters", {})
    if resolved_save_dir is not None:
        save_files_report["dir"] = str(resolved_save_dir)
        expected_files = {
            "GameData": ("GameData.sav", save_gamedata, "save_profile_bytes", "save_profile_sha256", "gvas"),
            "SystemData": ("SystemData.sav", save_system, "save_system_bytes", "save_system_sha256", "gvas"),
            "settings": ("GameUserSettings.ini", save_settings, "save_settings_bytes", "save_settings_sha256", "ini"),
        }
        for slot, (filename, rec, byte_counter, sha_counter, kind) in expected_files.items():
            fp = resolved_save_dir / filename
            if not fp.exists():
                chk.add(
                    f"save.file_{slot}",
                    "save",
                    False,
                    f"{slot} save file missing: {fp}",
                )
                continue
            data = fp.read_bytes()
            digest = sha256_bytes(data)
            size = len(data)
            save_files_report[slot] = {
                "path": str(fp),
                "sha256": digest,
                "size": size,
                "magic": data[:4].decode("latin-1", errors="replace"),
            }
            ok = (
                rec is not None
                and rec.get("sha256") == digest
                and rec.get("size") == size
                and summary_counters.get(byte_counter) == size
                and summary_counters.get(sha_counter) == digest
            )
            chk.add(
                f"save.file_{slot}",
                "save",
                ok,
                f"{slot} file {fp.name}: sha256={digest} size={size}; matches save/load trace records and summary "
                f"{byte_counter}={summary_counters.get(byte_counter)} {sha_counter}={summary_counters.get(sha_counter)}",
                fail_detail=f"trace record={rec} summary.{byte_counter}={summary_counters.get(byte_counter)} "
                f"summary.{sha_counter}={summary_counters.get(sha_counter)}",
            )
            if kind == "gvas":
                container_ok = data[:4] == b"GVAS"
                container_detail = (
                    f"{slot} {fp.name} header={data[:16]!r} magic="
                    f"{'GVAS' if container_ok else data[:4].decode('latin-1', errors='replace')} "
                    f"(recovered UE 5.8 GVAS save container)"
                )
                container_fail = (
                    f"{slot} expected GVAS header, got {data[:8]!r} "
                    f"(clean-room DGRS container is not acceptable)"
                )
            else:
                text = data.decode("utf-8", errors="replace")
                lines = text.splitlines()
                first_line = lines[0] if lines else ""
                has_crlf = "\r\n" in text
                container_ok = (
                    first_line.strip() == "[/Script/Bacchus.BCS_GameUserSettings]"
                    and "SoundVolumeMaster=" in text
                    and has_crlf
                )
                container_detail = (
                    f"{slot} {fp.name} first line={first_line!r}, CRLF={has_crlf}, "
                    f"UTF-8 text with SoundVolumeMaster key (recovered BCS_GameUserSettings INI)"
                )
                container_fail = f"{slot} unexpected INI content: first line={first_line!r}"
            chk.add(
                f"save.container_{slot}",
                "save",
                container_ok,
                container_detail,
                fail_detail=container_fail,
            )
        save_files_report["checked"] = True
    else:
        chk.add(
            "save.files_available",
            "save",
            False,
            "no --save-dir supplied and no save_state directory next to the trace; file digests not re-hashed",
            warn_only=True,
        )
    report["save_load"] = {
        "records": [{"index": i, **r} for i, r in saves],
        "verified_event": verified_ev,
        "files": save_files_report,
    }

    # -- summary counter reconciliation -----------------------------------
    derived_counters: Dict[str, int] = {}
    derived_counters["records"] = len(records)
    derived_counters["body_records"] = len(records) - 2
    derived_counters["final_tick"] = max((r.get("tick", -1) for r in body), default=-1)
    derived_counters["script_dispatches"] = len(dispatch_pos)
    derived_counters["audio_cue_records"] = len(audio_records)
    derived_counters["audio_cue_bgm"] = sum(1 for r in audio_records if r.get("action") == "play")
    derived_counters["audio_cue_one_shot"] = sum(1 for r in audio_records if r.get("action") == "one_shot")
    derived_counters["audio_cue_scripts"] = len({w["script"] for w in window_reports if w["count"] > 0})
    if save_gamedata is not None:
        derived_counters["save_profile_bytes"] = save_gamedata.get("size")
    if save_system is not None:
        derived_counters["save_system_bytes"] = save_system.get("size")
    if save_settings is not None:
        derived_counters["save_settings_bytes"] = save_settings.get("size")

    # bar session derivation
    seq_events = [r for r in body if r.get("type") == "event" and isinstance(r.get("data"), dict) and isinstance(r["data"].get("seq"), int)]
    enter_states = [r for r in body if r.get("type") == "state" and r.get("screen") == "bar_round" and r.get("phase") == "enter"]
    bar_states = [r for r in body if r.get("type") == "state" and r.get("screen") == "bar_round"]
    session_window = seq_events + enter_states
    if session_window:
        tmin = min(r["tick"] for r in session_window)
        tmax = max(r["tick"] for r in session_window)
    else:
        tmin = tmax = 0
    derived_counters["session_entries"] = len(seq_events) + len(enter_states)
    derived_counters["session_ticks"] = (tmax - tmin + 1) if session_window else 0
    derived_counters["session_states"] = len({r.get("raw") for r in bar_states})
    derived_counters["session_score_records"] = sum(
        1 for r in body if r.get("type") == "score" and tmin <= r.get("tick", -1) <= tmax
    )

    # boot prefix derivation
    boot_ticks = counters.get("boot_harness_ticks")
    if isinstance(boot_ticks, int):
        prefix = [r for r in body if r.get("tick", 10**9) < boot_ticks]
        derived_counters["boot_harness_records"] = len(prefix)
        chk.add(
            "summary.boot_prefix_boundary",
            "summary",
            bool(prefix) and max(r["tick"] for r in prefix) == boot_ticks - 1,
            f"boot prefix ticks < boot_harness_ticks={boot_ticks}: records={len(prefix)}, max tick={max((r['tick'] for r in prefix), default=None)}",
            fail_detail=f"expected max tick {boot_ticks - 1}, got {max((r['tick'] for r in prefix), default=None)}",
        )

    search_ev = next((r for r in body if r.get("type") == "event" and r.get("name") == "search_log_summary"), None)
    search_data = (search_ev or {}).get("data") or {}
    if search_ev is not None:
        if "coins" in search_data:
            derived_counters["search_coins"] = search_data.get("coins")
        if "events" in search_data:
            derived_counters["search_events"] = search_data.get("events")
        if "rabbit_coin_awarded" in search_data:
            derived_counters["search_rabbit_coin"] = search_data.get("rabbit_coin_awarded")
        if isinstance(search_data.get("hash"), str):
            derived_counters["search_log_hash_low32"] = int(search_data["hash"], 16) & 0xFFFFFFFF
        # rabbit score record cross-check
        rabbit_scores = [
            r for r in body
            if r.get("type") == "score" and r.get("reason") == "rabbit_reward"
        ]
        chk.add(
            "summary.rabbit_reward_score",
            "summary",
            len(rabbit_scores) == 1
            and rabbit_scores[0].get("target") == "coins"
            and rabbit_scores[0].get("delta") == search_data.get("rabbit_coin_awarded")
            and rabbit_scores[0].get("value", 0) >= rabbit_scores[0].get("delta", 0),
            f"rabbit_reward score={rabbit_scores} search rabbit_coin_awarded={search_data.get('rabbit_coin_awarded')}",
        )
    else:
        chk.add("summary.search_log_summary", "summary", False, "no search_log_summary event in trace")

    # reconcile numeric counters
    for cname in sorted(derived_counters):
        expected_val = derived_counters[cname]
        actual_val = counters.get(cname)
        chk.add(
            f"summary.counter_{cname}",
            "summary",
            actual_val == expected_val,
            f"counters.{cname}={actual_val!r} (recomputed {expected_val!r})",
            fail_detail=f"counters.{cname}={actual_val!r} != recomputed {expected_val!r}",
        )
    chk.add(
        "summary.tick_matches_final",
        "summary",
        summary.get("tick") == counters.get("final_tick") == derived_counters["final_tick"],
        f"summary.tick={summary.get('tick')} counters.final_tick={counters.get('final_tick')} max body tick={derived_counters['final_tick']}",
    )
    for slot, rec, sha_counter in (
        ("GameData", save_gamedata, "save_profile_sha256"),
        ("SystemData", save_system, "save_system_sha256"),
        ("settings", save_settings, "save_settings_sha256"),
    ):
        if rec is not None:
            chk.add(
                f"summary.counter_{sha_counter}",
                "summary",
                counters.get(sha_counter) == rec.get("sha256"),
                f"counters.{sha_counter}={counters.get(sha_counter)!r} == {slot} save record sha256={rec.get('sha256')!r}",
            )

    # string hash counters
    expected_session_hash, hash_source = _extract_expected_session_hash(repo_root)
    observed_session_hash = counters.get("session_trace_hash")
    if expected_session_hash is not None:
        ok_hash = observed_session_hash == expected_session_hash
        chk.add(
            "summary.session_trace_hash",
            "summary",
            ok_hash,
            f"counters.session_trace_hash={observed_session_hash!r} == repository scenario test expectation {expected_session_hash!r}",
            fail_detail=f"counters.session_trace_hash={observed_session_hash!r} != {expected_session_hash!r} from {hash_source}",
        )
    else:
        chk.add(
            "summary.session_trace_hash",
            "summary",
            isinstance(observed_session_hash, str) and len(observed_session_hash) == 16,
            f"counters.session_trace_hash={observed_session_hash!r} (no source expectation found)",
            warn_only=True,
        )
    if isinstance(search_data.get("hash"), str) and "search_log_hash" in counters:
        chk.add(
            "summary.search_log_hash",
            "summary",
            counters.get("search_log_hash") == search_data.get("hash"),
            f"counters.search_log_hash={counters.get('search_log_hash')!r} == search_log_summary.data.hash={search_data.get('hash')!r}",
        )
    status_rows = counters.get("result_status_rows")
    post_p86 = observed_session_hash != "18ab32864d7c9869"
    if post_p86:
        victory_ev = next(
            (r for r in body if r.get("type") == "event" and r.get("name") == "victory_coin"),
            None,
        )
        add_coin_ev = next(
            (r for r in body if r.get("type") == "event" and r.get("name") == "add_coin"),
            None,
        )
        coin_scores = [
            r for r in body
            if r.get("type") == "score" and r.get("reason") == "bust_bartender_victory_coin"
        ]
        chk.add(
            "summary.scoring_profile",
            "summary",
            status_rows == 4
            and victory_ev is not None
            and victory_ev.get("detail") == "base=0 coins=0 resolved=true unresolved="
            and add_coin_ev is not None
            and add_coin_ev.get("detail") == "amount=0 coin=0->0"
            and len(coin_scores) == 1
            and coin_scores[0].get("target") == "coins"
            and coin_scores[0].get("delta") == 0
            and coin_scores[0].get("value") == 0,
            f"post-p86 session hash {observed_session_hash}: result_status_rows={status_rows}, "
            f"victory_coin={(victory_ev or {}).get('detail')!r}, add_coin={(add_coin_ev or {}).get('detail')!r}, "
            f"coin_score={coin_scores}",
            fail_detail=(
                f"post-p86 scoring mismatch: status_rows={status_rows} (expect 4), "
                f"victory_coin={(victory_ev or {}).get('detail')!r} (expect 'base=0 coins=0 resolved=true unresolved='), "
                f"add_coin={(add_coin_ev or {}).get('detail')!r} (expect 'amount=0 coin=0->0'), "
                f"coin score={coin_scores} (expect single delta=0 value=0)"
            ),
        )
    else:
        chk.add(
            "summary.scoring_profile",
            "summary",
            status_rows == 6,
            f"pre-p86 baseline session hash 18ab32864d7c9869; result_status_rows={status_rows} (pre-p86 expects 6; p86 scoring merge not present in this trace)",
            fail_detail=f"pre-p86 hash but result_status_rows={status_rows} (expected 6)",
            warn_only=True,
        )
        chk.add(
            "summary.p86_merge_status",
            "summary",
            False,
            "trace uses the pre-p86 r15 session hash 18ab32864d7c9869; agent-47 audit reports p86 expects session hash 9b591e95711a7b4e, "
            "result_status_rows=4 and victory_coin base=0/coins=0 (no synthetic U08 victory coin). Owner should merge p86 and regenerate if not already merged.",
            warn_only=True,
        )
    for cname in ("menu_bound", "result_bound"):
        if cname in counters:
            chk.info(
                f"summary.counter_{cname}",
                "summary",
                f"counters.{cname}={counters.get(cname)!r} is an owner-reported scoring_ui binding count not recomputable from trace records alone "
                f"(covered by UI/scoring helper audits)",
            )

    report["counters_recomputed"] = derived_counters
    report["counters_trace_summary"] = counters

    # -- standalone summary.json consistency -----------------------------
    if summary_path is not None:
        sp = Path(summary_path)
        if sp.exists():
            standalone = load_json(sp)
            s_issues: List[str] = []
            if standalone.get("records") != len(records):
                s_issues.append(f"records={standalone.get('records')} != {len(records)}")
            if standalone.get("body_records") not in (None, len(body)) or standalone.get("body_records") != len(body):
                s_issues.append(f"body_records={standalone.get('body_records')} != {len(body)}")
            if standalone.get("sha256") != trace_sha:
                s_issues.append(f"sha256={standalone.get('sha256')} != {trace_sha}")
            if standalone.get("final_tick") != summary.get("tick"):
                s_issues.append(f"final_tick={standalone.get('final_tick')} != {summary.get('tick')}")
            if standalone.get("final_screen") != summary.get("final_screen"):
                s_issues.append(f"final_screen={standalone.get('final_screen')} != {summary.get('final_screen')}")
            if standalone.get("ok") is not True:
                s_issues.append(f"ok={standalone.get('ok')!r}")
            if set(standalone.get("screens") or []) != set(header_screens):
                s_issues.append(f"screens mismatch: {standalone.get('screens')}")
            scount = standalone.get("counters") or {}
            common_diffs = []
            for k, v in scount.items():
                if k in counters and counters[k] != v:
                    common_diffs.append(f"{k}: standalone={v!r} trace={counters[k]!r}")
            missing_in_standalone = sorted(k for k in counters if k not in scount)
            expected_missing = {
                "session_trace_hash",
                "search_log_hash",
                "av_cue_table_sha256",
                "save_profile_sha256",
                "save_system_sha256",
                "save_settings_sha256",
            }
            unexpected_missing = [k for k in missing_in_standalone if k not in expected_missing]
            chk.add(
                "summary.standalone_consistency",
                "summary",
                not s_issues and not common_diffs and not unexpected_missing,
                f"standalone {sp.name} consistent with trace: records/body_records/final_tick/final_screen/sha256/ok/screens + "
                f"{len(scount)} common counters match; omitted string counters={missing_in_standalone}",
                fail_detail="; ".join(s_issues + common_diffs + [f"unexpected missing {unexpected_missing}"]),
            )
            if expected_missing.issubset(set(missing_in_standalone)):
                chk.info(
                    "summary.standalone_string_counters",
                    "summary",
                    f"standalone summary.json omits string counters {sorted(expected_missing)} that are present in the trace summary record",
                    status="warn",
                )
            report["standalone_summary"] = {
                "path": str(sp),
                "sha256": sha256_file(sp),
                "common_counters": len(scount),
                "missing_counters": missing_in_standalone,
            }
        else:
            chk.add("summary.standalone_consistency", "summary", False, f"summary file not found: {sp}")

    report["audio"] = {
        "traces_records": len(audio_records),
        "expected_count": len(expected_seq),
        "dispatch_windows": window_reports,
        "derived_scripts_total": dcounts["scripts_with_direct_cues"],
        "derived_entries_total": dcounts["direct_entries"],
        "derived_counts": dcounts,
        "dispatched_scripts": dispatched_names,
        "dispatched_scripts_with_cues": [w["script"] for w in window_reports],
        "expected_sequence": expected_seq,
        "actual_sequence": audio_records,
    }
    report["honest_gaps"] = HONEST_GAPS
    report.update(_finish(chk, report))
    return report


def _finish(chk: Checker, report: Dict[str, Any]) -> Dict[str, Any]:
    counts = chk.counts()
    return {
        "result": "PASS" if counts["failed"] == 0 else "FAIL",
        "counts": counts,
        "checks": list(chk.checks),
        "failures": chk.failures(),
        "warnings": chk.warnings(),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def print_report(report: Dict[str, Any]) -> None:
    trace = report.get("trace", {})
    print(f"trace: {trace.get('path')} bytes={trace.get('bytes')} sha256={trace.get('sha256')} records={trace.get('records')}")
    det = report.get("determinism") or {}
    if det.get("checked"):
        print(f"determinism: byte_identical={det.get('byte_identical')} second_sha256={det.get('second_sha256')}")
    av = report.get("audio") or {}
    if av:
        print(
            f"independent p13 derivation: {av.get('derived_scripts_total')} scripts / "
            f"{av.get('derived_entries_total')} direct commands; dispatched cue scripts="
            f"{av.get('dispatched_scripts_with_cues')}"
        )
        for w in av.get("dispatch_windows", []):
            print(f"  {w['script']}@{w['tick']} x{w['count']}: {', '.join(str(c) for c in w['cues'])}")
    sl = report.get("save_load") or {}
    files = sl.get("files") or {}
    if files.get("checked"):
        parts = []
        for slot in ("GameData", "SystemData", "settings"):
            f = files.get(slot)
            if f:
                parts.append(f"{f.get('path')} sha256={f.get('sha256')} size={f.get('size')}")
        print("save/load files: " + "; ".join(parts))
    counts = report.get("counts", {})
    print(
        f"checks: {counts.get('passed', 0)} passed, {counts.get('failed', 0)} failed, "
        f"{counts.get('warnings', 0)} warnings, {counts.get('info', 0)} info -> {report.get('result')}"
    )
    for w in report.get("warnings", []):
        print(f"  WARN {w['id']}: {w.get('detail') if w['status'] != 'fail' else w.get('fail_detail') or w.get('detail')}")
    for f in report.get("failures", []):
        print(f"  FAIL {f['id']}: {f.get('fail_detail') or f.get('detail')}")


def _scrub_paths(value: Any, maps: Sequence[Tuple[str, str]]) -> Any:
    if isinstance(value, dict):
        return {k: _scrub_paths(v, maps) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_paths(v, maps) for v in value]
    if isinstance(value, str):
        out = value.replace("\\", "/")
        for old, new in maps:
            out = out.replace(old, new)
        return out
    return value


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--trace", required=True, type=Path)
    parser.add_argument("--second-trace", type=Path, default=None)
    parser.add_argument("--summary", type=Path, default=None)
    parser.add_argument("--save-dir", type=Path, default=None)
    parser.add_argument("--av-table", type=Path, default=None)
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT_DEFAULT)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument(
        "--path-map",
        action="append",
        default=[],
        metavar="OLD=NEW",
        help="rewrite path prefix OLD to NEW in the JSON evidence output (repeatable)",
    )
    args = parser.parse_args(argv)

    report = validate(
        args.trace,
        repo_root=args.repo_root,
        summary_path=args.summary,
        save_dir=args.save_dir,
        second_trace=args.second_trace,
        av_table=args.av_table,
    )
    if args.json_out:
        maps: List[Tuple[str, str]] = []
        for item in args.path_map:
            if "=" not in item:
                parser.error(f"--path-map expects OLD=NEW, got {item!r}")
            old, new = item.split("=", 1)
            maps.append((old.replace("\\", "/"), new))
        evidence = _scrub_paths(report, maps)
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print_report(report)
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
