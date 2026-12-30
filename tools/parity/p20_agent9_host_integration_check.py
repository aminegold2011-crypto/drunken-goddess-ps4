#!/usr/bin/env python3
"""p20 helper (agent-9): independent host integration + trace reproduction check.

Reproduces the owner's `dg_playthrough` host full-playthrough trace from two
fresh runs and checks that every composed stage is wired to the real recovered
modules / committed datasets rather than being a fabricated trace:

  * determinism: two fresh runs produce byte-identical traces + save files;
  * p20 trace profile: dg-parity-trace-v1 header/summary, 10 required screens,
    cue record types input/event/audio/video/ui/save, save/load digest pair;
  * boot/title/pause/settings integration: the playthrough prefix (ticks
    0..2549) equals the p75 `dg_boot_harness_cli` `replay_boot_flow` body cut at
    the final `title_entered` event (with the known emit_snapshots delta of the
    tick-2500 TrickListButton ui focus record, which the CLI hides because
    capture_snapshot() overwrites last_focus_reported_);
  * audio provenance: every audio record is emitted at a tick where the r15
    session dispatches the script, and matches the unconditional direct
    PlaySE/PlayBGM table (analysis/parity/p20_av_cue_table.json) in order; each
    cue resolves to a real asset in data/audio/audio_cue_manifest.json and a
    decoded in-game WAV record in analysis/audio/extracted_manifest.json;
  * video provenance: the logo movie asset exists in the original video
    inventory and play/end ticks match its duration;
  * UI provenance: mounted screens exist as extracted layouts, and bound widget
    paths exist in the corresponding extracted layout JSON;
  * save/load integrity + recovered format: trace digests/sizes equal the
    three files actually written (GameData.sav, SystemData.sav,
    GameUserSettings.ini), the load digests match the save digests, and the
    GVAS/INI bytes are parsed independently and checked against the recovered
    p12/p73 format schema (analysis/gameplay/save_format_recovered.json):
    GVAS magic, FileVersion 3, UE4 522 / UE5 1018, engine 5.8.4 @ 58902052
    ++UE5+Release-5.8, custom-version format 3 with the exact 83-entry table,
    typed class name (/Script/Bacchus.BCS_SaveGame or
    /Script/Bacchus.BCS_SystemSaveGame), tagged property types/order/values,
    None terminator, 4-byte zero trailer, plus the 16-key
    [/Script/Bacchus.BCS_GameUserSettings] INI. Clean-room DGRS files are a
    hard failure, and SystemData.sav is required to be byte-identical to the
    recovered fixture src/save/tests/fixtures/bcs_system_culture.sav;
  * post-p86 scoring/result rows: when the owner tree carries p86 scoring the
    trace must show merged-p20 post-p86 values (session_trace_hash
    f142f4eacaa64e57, 559 session entries, result_status_rows 4, result_bound
    37, victory_coin base=0 coins=0 resolved=true unresolved=, add_coin
    amount=0 coin=0->0, coin score 0, choice dialog keys). A pre-p86 trace
    (session_trace_hash 18ab32864d7c9869, 6 status rows) is reported honestly
    as a gap;
  * docs consistency: docs/parity_playthrough.md exists and its record counts,
    trace sha256, save sizes/sha256 and stage descriptions match the trace
    actually produced (stale pre-GVAS / pre-p86 claims are flagged);
  * module linkage: the built dg_playthrough.exe links the recovered libraries
    (boot harness, gameplay session, search runtime, scoring UI, UI, scoring,
    save) and not the clean-room runtime shell.

This tool only reads the repository and runs the two host binaries into a
caller-provided work directory; it never edits owner files. Exit code 0 means
all integration checks passed (recorded gaps are reported separately).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.p20-agent9-host-integration/2"
REQUIRED_SCREENS = [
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
]
REQUIRED_CUE_TYPES = ["input", "event", "audio", "video", "ui", "save"]
REQUIRED_LIBS = [
    "libdg_boot_harness.a",
    "libdg_gameplay_session.a",
    "libdg_search_runtime.a",
    "libdg_scoring_ui.a",
    "libdg_ui.a",
    "libdg_scoring.a",
    "libdg_save.a",
]
FORBIDDEN_LIBS = ["libdg_runtime.a"]
TRICK_LIST_FOCUS = "PauseRoot/MainContent/MenuButtons/TrickListButton"

GAME_DATA_CLASS = "/Script/Bacchus.BCS_SaveGame"
SYSTEM_DATA_CLASS = "/Script/Bacchus.BCS_SystemSaveGame"
INI_SECTION_LINE = "[/Script/Bacchus.BCS_GameUserSettings]"
INI_KEYS = [
    "TextSpeedType",
    "SoundVolumeMaster",
    "SoundVolumeBGM",
    "SoundVolumeSE",
    "SoundVolumeVoice",
    "LookSensitivityMouse",
    "LookSensitivityGamepad",
    "bSpecialScreenEffect",
    "SearchFieldOfView",
    "SearchMoveSpeedPercent",
    "bInvertLookYMouse",
    "bInvertLookYGamepad",
    "MoveKeyPreset",
    "BorderlessRenderResolution",
    "bBacchusDefaultsApplied",
    "bMoveKeyPresetInitialized",
]
SAVE_FILES = {
    "GameData": "save_state/GameData.sav",
    "SystemData": "save_state/SystemData.sav",
    "settings": "save_state/GameUserSettings.ini",
}
LEGACY_DGRS_FILES = ["save_state/save/profile.sav", "save_state/config/settings.sav"]
GVAS_FIXTURE = "src/save/tests/fixtures/bcs_savegame_default.sav"
GVAS_SYSTEM_FIXTURE = "src/save/tests/fixtures/bcs_system_culture.sav"
# Expected post-p86 values on the merged p20 tree (origin/agent-44/p20 @48388701,
# which merges origin/agent-5/p86 @3249452b on top of the p20 base with newer
# p15/p16 gameplay changes). Independently reproduced by a31/a47/a22:
#   r15 default trace: 559 entries, 32 ticks, hash f142f4eacaa64e57
#   (p86-only base was 547 entries / 9b591e95711a7b4e; the pre-p86 p20 trace was
#    559 entries / 18ab32864d7c9869)
#   tests/gameplay/test_main_game_session_scenario.cpp: victory_coin
#     "base=0 coins=0 resolved=true unresolved=", add_coin "amount=0 coin=0->0"
#   tests/scoring_ui/test_scoring_ui.cpp: bind_game_over status_rows==4;
#     result_bound 37 (was 47 pre-p86)
P86_SESSION_TRACE_HASH = "f142f4eacaa64e57"
P86_SESSION_ENTRIES = 559
P86_RESULT_STATUS_ROWS = 4
P86_RESULT_BOUND = 37
PRE_P86_SESSION_TRACE_HASH = "18ab32864d7c9869"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def canonical(record: dict[str, Any]) -> str:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            text = line.rstrip("\n")
            if not text:
                raise ValueError(f"{path}:{line_no}: empty line")
            records.append(json.loads(text))
    return records


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def body_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in records if r.get("type") not in ("header", "summary")]


def run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 300) -> dict[str, Any]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return {
        "cmd": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def check_p20_profile(records: list[dict[str, Any]]) -> dict[str, Any]:
    errors: list[str] = []
    if not records or records[0].get("type") != "header":
        errors.append("missing header")
    if not records or records[-1].get("type") != "summary":
        errors.append("missing summary")
    header = records[0] if records else {}
    summary = records[-1] if records else {}
    body = body_records(records)
    if header.get("schema") != "dg-parity-trace-v1":
        errors.append(f"header.schema={header.get('schema')!r}")
    if header.get("source") != "port":
        errors.append(f"header.source={header.get('source')!r}")
    if summary.get("result") != "ok":
        errors.append(f"summary.result={summary.get('result')!r}")
    header_screens = set(header.get("screens") or [])
    state_screens = {r.get("screen") for r in body if r.get("type") == "state"}
    missing_header = [s for s in REQUIRED_SCREENS if s not in header_screens]
    missing_state = [s for s in REQUIRED_SCREENS if s not in state_screens]
    if missing_header:
        errors.append(f"header.screens missing {missing_header}")
    if missing_state:
        errors.append(f"state records missing {missing_state}")
    present_types = {r.get("type") for r in body}
    missing_types = [t for t in REQUIRED_CUE_TYPES if t not in present_types]
    if missing_types:
        errors.append(f"missing cue record types {missing_types}")
    saves: list[dict[str, Any]] = []
    loads: list[dict[str, Any]] = []
    for r in body:
        if r.get("type") != "save":
            continue
        if r.get("action") == "save" and r.get("sha256") and r.get("size") is not None:
            saves.append(r)
        if r.get("action") == "load" and r.get("sha256") and r.get("size") is not None:
            loads.append(r)
    matched = []
    for load in loads:
        for save in saves:
            if (
                load.get("slot") == save.get("slot")
                and load.get("sha256") == save.get("sha256")
                and load.get("size") == save.get("size")
                and int(load.get("tick", -1)) > int(save.get("tick", -1))
            ):
                matched.append(load.get("slot"))
                break
    if not saves:
        errors.append("no save record with sha256/size")
    if sorted(matched) != sorted([s.get("slot") for s in saves]):
        errors.append(f"save/load digest pairs unmatched: saves={[s.get('slot') for s in saves]} matched={matched}")
    for r in body:
        if r.get("type") == "save" and r.get("result") not in (None, "ok"):
            errors.append(f"non-ok save record at tick {r.get('tick')}: {r.get('result')}")
    return {
        "pass": not errors,
        "errors": errors,
        "records": len(records),
        "body_records": len(body),
        "header_screens": sorted(header_screens),
        "state_screens": sorted(state_screens),
        "cue_record_types_present": sorted(t for t in present_types if t in REQUIRED_CUE_TYPES),
        "save_digest_pairs": sorted(matched),
    }


def check_boot_prefix(
    pt_records: list[dict[str, Any]], bh_records: list[dict[str, Any]]
) -> dict[str, Any]:
    errors: list[str] = []
    bh_body = body_records(bh_records)
    pt_body = body_records(pt_records)
    cut = -1
    for i, r in enumerate(bh_body):
        if r.get("type") == "event" and r.get("name") == "title_entered":
            cut = i
    if cut < 0:
        return {"pass": False, "errors": ["boot harness trace has no title_entered event"]}
    bh_prefix = bh_body[: cut + 1]
    last_tick = int(bh_prefix[-1].get("tick", 0))
    pt_prefix = [r for r in pt_body if int(r.get("tick", -1)) <= last_tick]
    if not pt_prefix or pt_prefix[-1].get("type") != "event" or pt_prefix[-1].get("name") != "title_entered":
        errors.append("playthrough prefix does not end at title_entered")
    # The playthrough runs the harness with emit_snapshots=false; the CLI
    # default (emit_snapshots=true) overwrites last_focus_reported_ inside
    # capture_snapshot(), hiding the tick-2500 TrickListButton ui focus record.
    expected_extra = {
        "type": "ui",
        "tick": 2500,
        "screen": "pause",
        "widget": TRICK_LIST_FOCUS,
        "focus": True,
        "visible": True,
    }
    bh_keys = [canonical(r) for r in bh_prefix]
    pt_keys = [canonical(r) for r in pt_prefix]
    extra: list[dict[str, Any]] = []
    pt_filtered: list[str] = []
    j = 0
    for rec, key in zip(pt_prefix, pt_keys):
        if j < len(bh_keys) and key == bh_keys[j]:
            pt_filtered.append(key)
            j += 1
        else:
            extra.append(rec)
    if j != len(bh_keys):
        errors.append(f"only {j}/{len(bh_keys)} harness prefix records matched in order")
    if len(extra) != 1 or canonical(extra[0]) != canonical(expected_extra):
        errors.append(
            "unexpected prefix delta: " + json.dumps([canonical(e) for e in extra], ensure_ascii=True)[:400]
        )
    return {
        "pass": not errors,
        "errors": errors,
        "boot_harness_prefix_records": len(bh_prefix),
        "playthrough_prefix_records": len(pt_prefix),
        "prefix_last_tick": last_tick,
        "matched_records": j,
        "known_emit_snapshots_delta": [expected_extra] if extra else [],
        "note": (
            "p75 run_boot_harness(emit_snapshots=false, write_outputs=false, fresh=false) "
            "cut at the final title_entered event is byte-identical to the playthrough "
            "prefix; the CLI default emit_snapshots=true hides the tick-2500 "
            "TrickListButton ui focus record via capture_snapshot() setting "
            "last_focus_reported_"
        ),
    }


def _cue_trace_fields(entry: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "action": entry.get("action"),
        "cue": entry.get("cue"),
        "channel": entry.get("channel"),
    }
    if "volume" in entry:
        out["volume"] = int(round(float(entry["volume"])))
    if "loop" in entry:
        out["loop"] = bool(entry["loop"])
    return out


def check_audio_provenance(
    records: list[dict[str, Any]],
    table: dict[str, Any],
    manifest: dict[str, Any],
    extracted: dict[str, Any],
) -> dict[str, Any]:
    errors: list[str] = []
    body = body_records(records)
    summary = records[-1] if records else {}
    scripts_by_tick: dict[int, list[str]] = {}
    for r in body:
        if r.get("type") == "event" and r.get("name") == "script":
            detail = str(r.get("detail", ""))
            name = detail.split(" ", 1)[0]
            if name:
                scripts_by_tick.setdefault(int(r.get("tick", -1)), []).append(name)
    audio_by_tick: dict[int, list[dict[str, Any]]] = {}
    for r in body:
        if r.get("type") == "audio":
            audio_by_tick.setdefault(int(r.get("tick", -1)), []).append(r)
    table_scripts = table.get("scripts") or {}
    manifest_assets = manifest.get("assets") or {}
    extracted_assets = extracted.get("assets") or []
    extracted_index: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for a in extracted_assets:
        if not isinstance(a, dict):
            continue
        out_name = str(a.get("output_name", ""))
        stem = out_name.rsplit(".", 1)[0].lower()
        cat = str(a.get("category", "")).lower()
        if stem:
            extracted_index.setdefault((cat, stem), []).append(a)
        src = str(a.get("source_asset", ""))
        if src:
            extracted_index.setdefault(("src", src.rsplit("/", 1)[-1].lower()), []).append(a)
    emitted_scripts: set[str] = set()
    cue_resolution: list[dict[str, Any]] = []
    total_records = 0
    bgm = 0
    one_shot = 0
    for tick in sorted(audio_by_tick):
        actual = audio_by_tick[tick]
        total_records += len(actual)
        scripts = scripts_by_tick.get(tick, [])
        if not scripts:
            errors.append(f"audio records at tick {tick} without a script dispatch event")
            continue
        expected: list[dict[str, Any]] = []
        for script in scripts:
            if script not in table_scripts:
                continue
            emitted_scripts.add(script)
            for entry in table_scripts[script]:
                expected.append(_cue_trace_fields(entry))
        actual_fields = [
            {k: v for k, v in r.items() if k not in ("type", "tick")} for r in actual
        ]
        if actual_fields != expected:
            errors.append(
                f"tick {tick}: audio records {actual_fields} != table projection {expected}"
            )
        for r in actual:
            cue = str(r.get("cue", ""))
            if cue not in manifest_assets:
                errors.append(f"cue {cue} missing from audio_cue_manifest assets")
            if "/" in cue:
                cat, stem = cue.split("/", 1)
                hits = extracted_index.get((cat.lower(), stem.lower()), [])
            else:
                hits = []
            if not hits:
                errors.append(f"cue {cue} has no decoded asset in extracted_manifest")
                continue
            ingame = [a for a in hits if a.get("in_game_audio") is True]
            if not ingame:
                errors.append(f"cue {cue} decoded asset is not in_game_audio")
            cue_resolution.append(
                {
                    "tick": tick,
                    "cue": cue,
                    "manifest": True,
                    "extracted_output": ingame[0].get("output_name") if ingame else hits[0].get("output_name"),
                }
            )
            if r.get("action") == "play":
                bgm += 1
            else:
                one_shot += 1
    table_sha, table_size = None, 0
    counters = summary.get("counters") or {}
    # table sha is checked by the caller which knows the repo path
    if counters.get("audio_cue_records") != total_records:
        errors.append(
            f"summary audio_cue_records={counters.get('audio_cue_records')} != actual {total_records}"
        )
    if counters.get("audio_cue_scripts") not in (None, len(emitted_scripts)):
        errors.append(
            f"summary audio_cue_scripts={counters.get('audio_cue_scripts')} != actual {len(emitted_scripts)}"
        )
    return {
        "pass": not errors,
        "errors": errors,
        "audio_records": total_records,
        "ticks": sorted(audio_by_tick),
        "scripts": sorted(emitted_scripts),
        "bgm_records": bgm,
        "one_shot_records": one_shot,
        "distinct_cues": sorted({c["cue"] for c in cue_resolution}),
        "table_sha256": table_sha,
        "table_bytes": table_size,
    }


def check_video_provenance(
    records: list[dict[str, Any]], video_inventory: dict[str, Any]
) -> dict[str, Any]:
    errors: list[str] = []
    body = body_records(records)
    movies = video_inventory.get("movies") or []
    names = {str(m.get("name")) for m in movies if isinstance(m, dict)}
    video_records = [r for r in body if r.get("type") == "video"]
    plays: dict[str, dict[str, Any]] = {}
    ends: dict[str, dict[str, Any]] = []
    for r in video_records:
        asset = str(r.get("asset", ""))
        if asset not in names:
            errors.append(f"video asset {asset} missing from analysis/video/video_inventory.json")
        if r.get("action") == "play":
            plays[asset] = r
        elif r.get("action") == "end":
            ends.append(r)
    for end in ends:
        asset = str(end.get("asset", ""))
        play = plays.get(asset)
        if play is None:
            errors.append(f"video end without play for {asset}")
            continue
        dur = int(play.get("duration_ticks", -1))
        if int(end.get("duration_ticks", -2)) != dur:
            errors.append(f"{asset}: end duration_ticks != play duration_ticks")
        if int(end.get("tick", 0)) - int(play.get("tick", 0)) != dur:
            errors.append(
                f"{asset}: end.tick-play.tick={int(end.get('tick',0))-int(play.get('tick',0))} != {dur}"
            )
    return {
        "pass": not errors,
        "errors": errors,
        "video_records": len(video_records),
        "assets": sorted(plays),
        "durations": {k: int(v.get("duration_ticks", -1)) for k, v in plays.items()},
        "inventory_movies": len(movies),
    }


def build_layout_index(
    repo: Path,
) -> tuple[dict[str, set[str]], dict[str, set[str]], dict[str, set[str]]]:
    by_asset: dict[str, set[str]] = {}
    by_path: dict[str, set[str]] = {}
    names_by_asset: dict[str, set[str]] = {}
    root = repo / "analysis" / "ui" / "layouts" / "widgets"
    if not root.is_dir():
        return by_asset, by_path, names_by_asset
    for path in root.rglob("*.json"):
        try:
            doc = load_json(path)
        except Exception:
            continue
        if not isinstance(doc, dict):
            continue
        asset = str(doc.get("asset_name") or path.stem)
        paths: set[str] = set()
        names: set[str] = set()
        for w in doc.get("widgets") or []:
            if not isinstance(w, dict):
                continue
            if isinstance(w.get("path"), str):
                paths.add(w["path"])
                names.add(w["path"].rsplit("/", 1)[-1])
            if isinstance(w.get("name"), str):
                names.add(w["name"])
        by_asset[asset] = paths
        names_by_asset[asset] = names
        for p in paths:
            by_path.setdefault(p, set()).add(asset)
    return by_asset, by_path, names_by_asset


def load_settings_ui_screen_paths(repo: Path) -> tuple[set[str], list[str]]:
    """Literal node paths defined by the r23 settings_ui screen model."""
    header = repo / "src" / "settings_ui" / "include" / "dg" / "settings_ui" / "settings_ui_screens.hpp"
    paths: set[str] = set()
    sources: list[str] = []
    if not header.is_file():
        return paths, sources
    text = header.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r'constexpr\s+const\s+char\*\s+\w+\s*=\s*"([^"]+)"', text):
        paths.add(m.group(1))
    sources.append("src/settings_ui/include/dg/settings_ui/settings_ui_screens.hpp")
    return paths, sources


SETTINGS_ROW_PATH_RE = re.compile(
    r"^SettingsRoot/MainContent/(?:GeneralPage|SoundPage|LanguagePage)/"
    r"Row_[A-Za-z0-9_]+/(?:Prev|Next|Toggle|Value|Label|Toggle/Label)$"
)


def resolve_layout_path(
    widget: str,
    by_asset: dict[str, set[str]],
    by_path: dict[str, set[str]],
    names_by_asset: dict[str, set[str]],
    want_assets: set[str],
) -> tuple[str | None, str | None, str | None]:
    """Resolve a trace widget path to (asset, mode, reason).

    Modes:
      exact            full path exists in the extracted layout;
      mounted-child    composite runtime path of a mounted child widget whose
                       root widget name is omitted (e.g. Card_Normal/Overlay_Root/
                       NavButton -> WB_DifficultyCard SizeBox_Root/Overlay_Root/NavButton);
      leaf-name        trace schema caps widget at 128 chars, owner falls back
                       to the leaf widget name (playthrough.cpp);
    """
    candidates = want_assets if want_assets else set(by_path.get(widget, set()))
    if "/" not in widget:
        hits = sorted(a for a in candidates if widget in names_by_asset.get(a, set()))
        if hits:
            return hits[0], "leaf-name", None
        return None, None, f"leaf widget name {widget!r} not in expected layouts {sorted(want_assets)}"
    if widget in by_path:
        hits = sorted(by_path[widget])
        if not want_assets or want_assets.intersection(hits):
            return hits[0], "exact", None
        return None, None, f"path {widget!r} found only in {hits}, expected {sorted(want_assets)}"
    for asset in sorted(candidates):
        for p in by_asset.get(asset, set()):
            parts = p.split("/")
            if len(parts) < 2:
                continue
            tail = "/".join(parts[1:])
            if widget.endswith("/" + tail):
                return asset, "mounted-child", None
    return None, None, f"path {widget!r} not found in expected layouts {sorted(want_assets)}"


def check_ui_provenance(records: list[dict[str, Any]], repo: Path) -> dict[str, Any]:
    errors: list[str] = []
    body = body_records(records)
    by_asset, by_path, names_by_asset = build_layout_index(repo)
    r23_paths, r23_sources = load_settings_ui_screen_paths(repo)
    mounted: list[str] = []
    bound_checked = 0
    resolved: list[dict[str, Any]] = []
    mode_counts: dict[str, int] = {}
    for r in body:
        if r.get("type") != "ui":
            continue
        screen = str(r.get("screen", ""))
        widget = str(r.get("widget", ""))
        tag = str(r.get("tag", ""))
        if tag == "mounted" or (widget.startswith("WB_") and "/" not in widget):
            if widget not in by_asset:
                errors.append(f"mounted widget {widget} has no extracted layout JSON")
            else:
                mounted.append(widget)
            continue
        if screen == "title":
            asset, mode, err = resolve_layout_path(
                widget, by_asset, by_path, names_by_asset,
                {"WB_Title", "WB_UINavButton_UseImage"},
            )
            if err:
                errors.append(f"title focus: {err}")
                continue
            resolved.append({"tick": r.get("tick"), "screen": screen, "widget": widget,
                             "asset": asset, "mode": mode})
            mode_counts[mode or "unknown"] = mode_counts.get(mode or "unknown", 0) + 1
            continue
        if screen in ("pause", "settings"):
            if widget in r23_paths or SETTINGS_ROW_PATH_RE.match(widget):
                resolved.append({"tick": r.get("tick"), "screen": screen, "widget": widget,
                                 "asset": "settings_ui_screens(r23)", "mode": "r23-screen-model"})
                mode_counts["r23-screen-model"] = mode_counts.get("r23-screen-model", 0) + 1
            else:
                errors.append(f"{screen} focus path {widget!r} not defined by r23 settings_ui screen model")
            continue
        if tag.startswith(("label_", "value_", "bound_")) or (screen == "menu" and r.get("focus")):
            bound_checked += 1
            if tag.startswith(("label_", "value_")):
                want = {"WB_DifficultySelect"}
            elif tag == "bound_gauge":
                want = {"WB_GameOver_Gauge"}
            elif tag == "bound_choice":
                want = {"WB_Choise"}
            elif screen == "menu":
                want = {"WB_DifficultySelect", "WB_DifficultyCard"}
            else:
                want = set()
            asset, mode, err = resolve_layout_path(widget, by_asset, by_path, names_by_asset, want)
            if err:
                errors.append(err)
                continue
            resolved.append({"tick": r.get("tick"), "screen": screen, "tag": tag, "widget": widget,
                             "asset": asset, "mode": mode})
            mode_counts[mode or "unknown"] = mode_counts.get(mode or "unknown", 0) + 1
    return {
        "pass": not errors,
        "errors": errors,
        "mounted_widgets": sorted(set(mounted)),
        "bound_paths_checked": bound_checked,
        "layouts_indexed": len(by_asset),
        "resolution_modes": mode_counts,
        "r23_screen_model_paths": len(r23_paths),
        "r23_sources": r23_sources,
        "resolved": resolved,
    }


def _i32(data: bytes, off: int) -> tuple[int, int]:
    if off + 4 > len(data):
        raise ValueError(f"truncated i32 at offset {off}")
    return struct.unpack_from("<i", data, off)[0], off + 4


def _u32(data: bytes, off: int) -> tuple[int, int]:
    if off + 4 > len(data):
        raise ValueError(f"truncated u32 at offset {off}")
    return struct.unpack_from("<I", data, off)[0], off + 4


def _u16(data: bytes, off: int) -> tuple[int, int]:
    if off + 2 > len(data):
        raise ValueError(f"truncated u16 at offset {off}")
    return struct.unpack_from("<H", data, off)[0], off + 2


def _read_fstring(data: bytes, off: int) -> tuple[str, int]:
    """Read a UE FString (p12 save_format_recovered.json fstring_wire)."""
    length, off = _i32(data, off)
    if length == 0:
        return "", off
    if length > 0:
        if off + length > len(data):
            raise ValueError(f"truncated ANSI FString at offset {off}")
        raw = data[off : off + length]
        off += length
        if raw[-1:] != b"\x00":
            raise ValueError("ANSI FString missing NUL terminator")
        return raw[:-1].decode("latin-1"), off
    units = -length
    if units > 1 << 20 or off + units * 2 > len(data):
        raise ValueError(f"truncated UTF-16 FString at offset {off}")
    raw = data[off : off + units * 2]
    off += units * 2
    if raw[-2:] != b"\x00\x00":
        raise ValueError("UTF-16 FString missing NUL terminator")
    return raw[:-2].decode("utf-16-le"), off


def _read_type_tree(data: bytes, off: int, depth: int = 0) -> tuple[dict[str, Any], int]:
    if depth > 16:
        raise ValueError("TypeTree nesting too deep")
    type_name, off = _read_fstring(data, off)
    if not type_name:
        raise ValueError("empty TypeTree type name")
    count, off = _i32(data, off)
    if count < 0 or count > 64:
        raise ValueError(f"bad TypeTree child count {count} for {type_name}")
    children = []
    for _ in range(count):
        child, off = _read_type_tree(data, off, depth + 1)
        children.append(child)
    return {"type": type_name, "children": children}, off


def _schema_type_tree(node: Any) -> dict[str, Any]:
    if not isinstance(node, dict):
        return {"type": str(node), "children": []}
    children: list[dict[str, Any]] = []
    raw_children = node.get("children")
    if isinstance(raw_children, list):
        for child in raw_children:
            if isinstance(child, dict):
                children.append(_schema_type_tree(child))
            elif isinstance(child, str) and child:
                children.append({"type": child, "children": []})
    return {"type": str(node.get("type", "")), "children": children}


def _decode_tagged_value(prop_type: str, payload: bytes, tag: int) -> Any:
    if prop_type == "IntProperty":
        if len(payload) != 4:
            raise ValueError(f"IntProperty payload size {len(payload)} != 4")
        return struct.unpack("<i", payload)[0]
    if prop_type == "BoolProperty":
        if payload:
            raise ValueError("BoolProperty carries a non-empty payload")
        if tag not in (0x00, 0x10):
            raise ValueError(f"BoolProperty tag 0x{tag:02x} not 0x00/0x10")
        return tag == 0x10
    if prop_type in ("StrProperty", "NameProperty", "EnumProperty"):
        value, end = _read_fstring(payload, 0)
        if end != len(payload):
            raise ValueError(f"{prop_type} has trailing payload bytes")
        return value
    if prop_type == "FloatProperty":
        if len(payload) != 4:
            raise ValueError("FloatProperty payload size != 4")
        return struct.unpack("<f", payload)[0]
    if prop_type == "ArrayProperty":
        count, off = _i32(payload, 0)
        if count < 0 or count > 1_000_000:
            raise ValueError(f"bad array count {count}")
        if off + count * 4 == len(payload):
            return list(struct.unpack_from(f"<{count}i", payload, off))
        return {"count": count, "raw_bytes": len(payload)}
    if prop_type == "MapProperty":
        field0, off = _i32(payload, 0)
        count, off = _i32(payload, off)
        if field0 != 0:
            raise ValueError(f"MapProperty field0={field0} != 0")
        if count < 0 or count > 1_000_000:
            raise ValueError(f"bad map count {count}")
        if off + count * 8 == len(payload):
            pairs = [list(struct.unpack_from("<ii", payload, off + i * 8)) for i in range(count)]
            return {"field0": 0, "count": count, "pairs": pairs}
        return {"field0": 0, "count": count, "raw_bytes": len(payload)}
    return {"size": len(payload), "tag": tag}


def parse_gvas(data: bytes) -> dict[str, Any]:
    """Independent GVAS envelope + tagged-property-list parser (stdlib only)."""
    out: dict[str, Any] = {"ok": False, "errors": []}
    try:
        if len(data) < 4:
            raise ValueError("file shorter than GVAS magic")
        out["magic"] = data[:4].decode("latin-1")
        off = 4
        out["file_version"], off = _i32(data, off)
        out["ue4_version"], off = _i32(data, off)
        out["ue5_version"], off = _i32(data, off)
        out["engine_major"], off = _u16(data, off)
        out["engine_minor"], off = _u16(data, off)
        out["engine_patch"], off = _u16(data, off)
        out["engine_changelist"], off = _u32(data, off)
        out["engine_branch"], off = _read_fstring(data, off)
        out["custom_version_format"], off = _i32(data, off)
        count, off = _i32(data, off)
        out["custom_version_count"] = count
        if count < 0 or count > 4096 or off + count * 20 > len(data):
            raise ValueError(f"bad custom version count {count}")
        custom_versions = []
        for _ in range(count):
            guid = data[off : off + 16].hex()
            version = struct.unpack_from("<i", data, off + 16)[0]
            off += 20
            custom_versions.append([guid, version])
        out["custom_versions"] = custom_versions
        out["class_name"], off = _read_fstring(data, off)
        if off >= len(data):
            raise ValueError("missing post-class byte")
        out["post_class_byte"] = data[off]
        off += 1
        properties: list[dict[str, Any]] = []
        while True:
            name, off = _read_fstring(data, off)
            if name == "None":
                break
            tree, off = _read_type_tree(data, off)
            size, off = _i32(data, off)
            if size < 0 or off >= len(data) or off + 1 + size > len(data):
                raise ValueError(f"bad payload size {size} for property {name}")
            tag = data[off]
            off += 1
            payload = data[off : off + size]
            off += size
            value = _decode_tagged_value(tree["type"], payload, tag)
            properties.append(
                {
                    "name": name,
                    "type": tree["type"],
                    "type_tree": tree,
                    "size": size,
                    "tag": tag,
                    "value": value,
                }
            )
        out["properties"] = properties
        if off + 4 > len(data):
            raise ValueError("missing 4-byte trailer after None terminator")
        out["trailer"] = data[off : off + 4].hex()
        off += 4
        out["end_offset"] = off
        out["total_bytes"] = len(data)
        out["ok"] = True
    except ValueError as exc:
        out["errors"].append(str(exc))
    return out


def check_gvas_bytes(
    data: bytes, schema: dict[str, Any], expected_class: str
) -> dict[str, Any]:
    parsed = parse_gvas(data)
    errors: list[str] = list(parsed.get("errors") or [])
    if not parsed.get("ok"):
        return {"ok": False, "errors": errors, "parsed": parsed}
    header = schema.get("gvas_header") or {}
    defaults = header.get("writer_defaults") or {}
    for key in (
        "file_version",
        "ue4_version",
        "ue5_version",
        "engine_major",
        "engine_minor",
        "engine_patch",
        "engine_changelist",
        "custom_version_format",
        "custom_version_count",
    ):
        if key in defaults and parsed.get(key) != defaults[key]:
            errors.append(f"{key}={parsed.get(key)} != recovered writer default {defaults[key]}")
    if parsed.get("engine_branch") != "++UE5+Release-5.8":
        errors.append(f"engine_branch={parsed.get('engine_branch')!r}")
    expected_cv = [
        [str(c.get("guid")), int(c.get("version", 0))]
        for c in header.get("custom_versions") or []
    ]
    if parsed.get("custom_versions") != expected_cv:
        errors.append("83-entry custom version table differs from recovered p12 schema")
    if parsed.get("class_name") != expected_class:
        errors.append(f"class_name={parsed.get('class_name')!r} != {expected_class!r}")
    if parsed.get("post_class_byte") != 0:
        errors.append(f"post_class_byte=0x{parsed.get('post_class_byte', -1):02x} != 0x00")
    if parsed.get("trailer") != "00000000":
        errors.append(f"trailer={parsed.get('trailer')!r} != '00000000'")
    if parsed.get("end_offset") != parsed.get("total_bytes"):
        errors.append(
            f"parser consumed {parsed.get('end_offset')} of {parsed.get('total_bytes')} bytes"
        )
    class_key = expected_class.rsplit(".", 1)[-1]
    schema_props = ((schema.get("schemas") or {}).get(class_key) or {}).get("properties") or []
    schema_by_name = {str(p.get("name")): p for p in schema_props if isinstance(p, dict)}
    schema_order = [str(p.get("name")) for p in schema_props if isinstance(p, dict)]
    names = [p["name"] for p in parsed["properties"]]
    unknown = [n for n in names if n not in schema_by_name]
    if unknown:
        errors.append(f"unknown properties not in recovered {class_key} schema: {unknown}")
    known_names = [n for n in names if n in schema_by_name]
    expected_order = [n for n in schema_order if n in set(known_names)]
    if known_names != expected_order:
        errors.append(
            f"property order {known_names} != recovered schema order subset {expected_order}"
        )
    for prop in parsed["properties"]:
        decl = schema_by_name.get(prop["name"])
        if decl is None:
            continue
        want_tree = _schema_type_tree(decl.get("type_tree"))
        if prop["type_tree"] != want_tree:
            errors.append(
                f"{prop['name']}: TypeTree {json.dumps(prop['type_tree'], sort_keys=True)} "
                f"!= recovered {json.dumps(want_tree, sort_keys=True)}"
            )
    parsed["class_key"] = class_key
    parsed["property_names"] = names
    parsed["values"] = {p["name"]: p["value"] for p in parsed["properties"]}
    parsed["schema_property_count"] = len(schema_props)
    return {"ok": not errors, "errors": errors, "parsed": parsed}


def check_settings_ini(data: bytes) -> dict[str, Any]:
    errors: list[str] = []
    if data.startswith(b"\xef\xbb\xbf"):
        errors.append("GameUserSettings.ini has a UTF-8 BOM")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return {"ok": False, "errors": [f"GameUserSettings.ini is not UTF-8: {exc}"]}
    if "\r\n" not in text:
        errors.append("GameUserSettings.ini has no CRLF line endings")
    if re.search(r"(?<!\r)\n", text):
        errors.append("GameUserSettings.ini mixes bare LF with CRLF")
    lines = [ln.rstrip("\r") for ln in text.split("\n")]
    if lines and lines[-1] == "":
        lines.pop()
    sections = [ln for ln in lines if ln.startswith("[")]
    if sections != [INI_SECTION_LINE]:
        errors.append(f"sections={sections} != [{INI_SECTION_LINE!r}]")
    kv: list[tuple[str, str]] = []
    for ln in lines:
        if not ln or ln.startswith("[") or ln.startswith(";") or ln.startswith("#"):
            continue
        if "=" not in ln:
            errors.append(f"malformed INI line {ln!r}")
            continue
        key, value = ln.split("=", 1)
        kv.append((key, value))
    keys = [k for k, _ in kv]
    if keys != INI_KEYS:
        missing = [k for k in INI_KEYS if k not in keys]
        extra = [k for k in keys if k not in INI_KEYS]
        errors.append(
            f"INI keys/order mismatch: missing={missing} extra={extra} order_ok={keys == [k for k in INI_KEYS if k in set(keys)]}"
        )
    values = dict(kv)
    if values.get("SoundVolumeMaster") != "100":
        errors.append(f"SoundVolumeMaster={values.get('SoundVolumeMaster')!r} != '100'")
    for key in ("SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE", "SoundVolumeVoice",
                "LookSensitivityMouse", "LookSensitivityGamepad", "SearchFieldOfView",
                "SearchMoveSpeedPercent"):
        if key in values and not re.fullmatch(r"-?\d+", values[key]):
            errors.append(f"{key}={values[key]!r} is not an integer")
    for key in ("bSpecialScreenEffect", "bInvertLookYMouse", "bInvertLookYGamepad",
                "bBacchusDefaultsApplied", "bMoveKeyPresetInitialized"):
        if key in values and values[key] not in ("True", "False"):
            errors.append(f"{key}={values[key]!r} is not True/False")
    if "BorderlessRenderResolution" in values and not re.fullmatch(
        r"\(X=-?\d+,Y=-?\d+\)", values["BorderlessRenderResolution"]
    ):
        errors.append(f"BorderlessRenderResolution={values['BorderlessRenderResolution']!r}")
    if errors:
        return {"ok": False, "errors": errors}
    return {
        "ok": True,
        "errors": [],
        "section": sections[0],
        "keys": keys,
        "values": values,
        "crlf": True,
    }


def check_save_load(
    records: list[dict[str, Any]], run_dir: Path, repo: Path
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    body = body_records(records)
    save_root = run_dir / "save_state"
    files = {slot: run_dir / rel for slot, rel in SAVE_FILES.items()}
    saves: dict[str, dict[str, Any]] = {}
    loads: dict[str, dict[str, Any]] = {}
    for r in body:
        if r.get("type") == "save" and r.get("sha256"):
            if r.get("action") == "save":
                saves[str(r.get("slot"))] = r
            elif r.get("action") == "load":
                loads[str(r.get("slot"))] = r
    for legacy in LEGACY_DGRS_FILES:
        if (run_dir / legacy).exists():
            errors.append(f"legacy clean-room DGRS file still written: {legacy}")
    if save_root.is_dir():
        actual_files = sorted(
            p.relative_to(run_dir).as_posix() for p in save_root.rglob("*") if p.is_file()
        )
        expected_files = sorted(SAVE_FILES.values())
        if actual_files != expected_files:
            errors.append(f"save_state files {actual_files} != expected {expected_files}")
    else:
        errors.append(f"save_state directory missing: {save_root}")

    schema_path = repo / "analysis" / "gameplay" / "save_format_recovered.json"
    schema = load_json(schema_path) if schema_path.is_file() else {}
    if not schema:
        errors.append("analysis/gameplay/save_format_recovered.json missing")
    expected_classes = {"GameData": GAME_DATA_CLASS, "SystemData": SYSTEM_DATA_CLASS}

    file_info: dict[str, Any] = {}
    for slot, path in files.items():
        if not path.is_file():
            errors.append(f"save file missing: {path}")
            continue
        data = path.read_bytes()
        sha, size = sha256_file(path)
        info: dict[str, Any] = {
            "path": path.relative_to(run_dir).as_posix(),
            "sha256": sha,
            "size": size,
            "magic": data[:4].decode("latin-1"),
            "magic_hex": data[:4].hex(),
        }
        if slot in expected_classes:
            gvas = check_gvas_bytes(data, schema, expected_classes[slot]) if schema else {
                "ok": False,
                "errors": ["no recovered GVAS schema"],
                "parsed": {},
            }
            info["gvas_ok"] = gvas["ok"]
            info["gvas_errors"] = gvas["errors"]
            parsed = gvas.get("parsed") or {}
            if gvas["ok"]:
                info["class_name"] = parsed.get("class_name")
                info["file_version"] = parsed.get("file_version")
                info["ue4_version"] = parsed.get("ue4_version")
                info["ue5_version"] = parsed.get("ue5_version")
                info["engine"] = (
                    f"{parsed.get('engine_major')}.{parsed.get('engine_minor')}."
                    f"{parsed.get('engine_patch')}@{parsed.get('engine_changelist')}"
                )
                info["custom_version_count"] = parsed.get("custom_version_count")
                info["properties"] = parsed.get("property_names")
                info["values"] = parsed.get("values")
            else:
                errors.extend(f"{slot}: {e}" for e in gvas["errors"])
            values = parsed.get("values") or {}
            if slot == "GameData":
                if values.get("SaveDataVersion") != 3:
                    errors.append(f"GameData SaveDataVersion={values.get('SaveDataVersion')} != 3")
                if values.get("Coins") != 50:
                    errors.append(f"GameData Coins={values.get('Coins')} != 50")
                if values.get("UnlockedDrinkIDs") != [10, 20]:
                    errors.append(f"GameData UnlockedDrinkIDs={values.get('UnlockedDrinkIDs')} != [10, 20]")
                souls = values.get("AcquiredSoulCounts")
                if not isinstance(souls, dict) or souls.get("count") != 1:
                    errors.append(f"GameData AcquiredSoulCounts={souls} != 1 soul entry")
                if "SearchState" not in (parsed.get("property_names") or []):
                    errors.append("GameData GVAS has no SearchState struct property")
            if slot == "SystemData":
                if values.get("SaveDataVersion") != 3:
                    errors.append(f"SystemData SaveDataVersion={values.get('SaveDataVersion')} != 3")
                if values.get("CultureName") != "en-US":
                    errors.append(f"SystemData CultureName={values.get('CultureName')!r} != 'en-US'")
        else:
            ini = check_settings_ini(data) if slot == "settings" else {"ok": False, "errors": ["?"]}
            info["ini_ok"] = ini["ok"]
            info["ini_errors"] = ini["errors"]
            if not ini["ok"]:
                errors.extend(f"settings: {e}" for e in ini["errors"])
            else:
                info["section"] = ini["section"]
                info["keys"] = ini["keys"]
                info["values"] = ini["values"]
        file_info[slot] = info
        sv = saves.get(slot)
        ld = loads.get(slot)
        if sv is None:
            errors.append(f"no save trace record for slot {slot}")
        else:
            if sv.get("sha256") != sha or int(sv.get("size", -1)) != size:
                errors.append(f"{slot}: save record digest/size != file")
        if ld is None:
            errors.append(f"no load trace record for slot {slot}")
        else:
            if ld.get("sha256") != sha or int(ld.get("size", -1)) != size:
                errors.append(f"{slot}: load record digest/size != file")
            if sv is not None and (
                ld.get("sha256") != sv.get("sha256") or ld.get("size") != sv.get("size")
            ):
                errors.append(f"{slot}: load record does not match save record")
            if int(ld.get("tick", -1)) <= int((sv or {}).get("tick", -1)):
                errors.append(f"{slot}: load tick does not follow save tick")

    extra_slots = sorted(set(saves) - set(files))
    if extra_slots:
        errors.append(f"trace save records for unknown slots: {extra_slots}")

    verified = [r for r in body if r.get("type") == "event" and r.get("name") == "save_load_verified"]
    if not verified:
        errors.append("missing save_load_verified event")
    else:
        data = verified[0].get("data") or {}
        if data.get("format") != "GVAS+INI":
            errors.append(f"save_load_verified format={data.get('format')!r} != 'GVAS+INI'")
        for flag in ("profile_equal", "system_equal", "settings_equal"):
            if data.get(flag) is not True:
                errors.append(f"save_load_verified {flag}={data.get(flag)!r} != true")
        for key, want in (
            ("save_data_version", 3),
            ("coins", 50),
            ("game_level", 1),
            ("player_level", 1),
            ("unlocked_drinks", 2),
            ("acquired_souls", 1),
            ("has_acquired_rabbit_memo", False),
            ("culture_name", "en-US"),
            ("sound_volume_master", 100),
        ):
            if data.get(key) != want:
                errors.append(f"save_load_verified {key}={data.get(key)!r} != {want!r}")

    summary = records[-1] if records else {}
    counters = summary.get("counters") or {}
    for slot, size_key, sha_key in (
        ("GameData", "save_profile_bytes", "save_profile_sha256"),
        ("SystemData", "save_system_bytes", "save_system_sha256"),
        ("settings", "save_settings_bytes", "save_settings_sha256"),
    ):
        info = file_info.get(slot)
        if not info:
            continue
        if counters.get(size_key) != info["size"]:
            errors.append(
                f"summary {size_key}={counters.get(size_key)} != {slot} file size {info['size']}"
            )
        if counters.get(sha_key) != info["sha256"]:
            errors.append(f"summary {sha_key} != {slot} file sha256")

    fixture = repo / GVAS_FIXTURE
    fixture_magic = fixture.read_bytes()[:4].decode("latin-1") if fixture.is_file() else None
    system_fixture = repo / GVAS_SYSTEM_FIXTURE
    system_fixture_sha = sha256_file(system_fixture)[0] if system_fixture.is_file() else None
    system_fixture_bytes = system_fixture.stat().st_size if system_fixture.is_file() else None
    system_matches_fixture = None
    if fixture_magic is None:
        errors.append(f"recovered GVAS fixture missing: {GVAS_FIXTURE}")
    if system_fixture_sha is None:
        warnings.append(f"recovered fixture missing: {GVAS_SYSTEM_FIXTURE}")
    elif "SystemData" in file_info:
        system_matches_fixture = (
            file_info["SystemData"]["sha256"] == system_fixture_sha
            and file_info["SystemData"]["size"] == system_fixture_bytes
        )
        if not system_matches_fixture:
            errors.append(
                "SystemData.sav is not byte-identical to recovered fixture "
                f"{GVAS_SYSTEM_FIXTURE} (size {file_info['SystemData']['size']} vs {system_fixture_bytes})"
            )
    recovered_gvas = bool(file_info) and all(
        file_info[s]["magic"] == "GVAS" and file_info[s].get("gvas_ok")
        for s in ("GameData", "SystemData")
        if s in file_info
    ) and "GameData" in file_info and "SystemData" in file_info
    gap = None
    if not recovered_gvas:
        gap = (
            "playthrough save/load stage is not writing valid recovered GVAS files: "
            + "; ".join(errors[:6])
        )
    return {
        "pass": not errors,
        "errors": errors,
        "warnings": warnings,
        "files": file_info,
        "recovered_gvas_format": recovered_gvas,
        "recovered_fixture_magic": fixture_magic,
        "system_fixture_sha256": system_fixture_sha,
        "system_data_matches_fixture": system_matches_fixture,
        "gap": gap,
    }


def check_scoring_p86(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify post-p86 scoring/result values in the trace (p86 @3249452b)."""
    body = body_records(records)
    summary = records[-1] if records else {}
    counters = summary.get("counters") or {}
    session_hash = counters.get("session_trace_hash")
    session_entries = counters.get("session_entries")
    status_rows = counters.get("result_status_rows")
    victory = [r for r in body if r.get("type") == "event" and r.get("name") == "victory_coin"]
    add_coin = [r for r in body if r.get("type") == "event" and r.get("name") == "add_coin"]
    coin_scores = [
        r
        for r in body
        if r.get("type") == "score"
        and r.get("target") == "coins"
        and r.get("reason") == "bust_bartender_victory_coin"
    ]
    xp_scores = [
        r for r in body if r.get("type") == "score" and r.get("target") == "xp.total"
    ]
    level_scores = [
        r for r in body if r.get("type") == "score" and r.get("target") == "player.level"
    ]
    result_choice = [
        r
        for r in body
        if r.get("type") == "event"
        and r.get("name") == "choice_dialog"
        and isinstance(r.get("data"), dict)
        and "left_key" in r["data"]
        and "state" not in r["data"]
    ]
    gameover_choice = [
        r
        for r in body
        if r.get("type") == "event"
        and r.get("name") == "choice_dialog"
        and isinstance(r.get("data"), dict)
        and r["data"].get("state") == "GameOver"
    ]
    observed = {
        "session_trace_hash": session_hash,
        "session_entries": session_entries,
        "result_status_rows": status_rows,
        "result_bound": counters.get("result_bound"),
        "victory_coin_details": [r.get("detail") for r in victory],
        "add_coin_details": [r.get("detail") for r in add_coin],
        "coin_score": [(r.get("delta"), r.get("value"), r.get("tick")) for r in coin_scores],
        "xp_score": [(r.get("delta"), r.get("value")) for r in xp_scores],
        "level_score": [(r.get("delta"), r.get("value")) for r in level_scores],
        "result_choice_dialog": result_choice[0].get("data") if result_choice else None,
        "gameover_choice_detail": gameover_choice[0].get("detail") if gameover_choice else None,
    }
    errors: list[str] = []
    if not victory:
        errors.append("no victory_coin event in trace")
    for detail in observed["victory_coin_details"]:
        if detail != "base=0 coins=0 resolved=true unresolved=":
            errors.append(f"victory_coin detail {detail!r} != post-p86 'base=0 coins=0 resolved=true unresolved='")
    if not add_coin:
        errors.append("no add_coin event in trace")
    for detail in observed["add_coin_details"]:
        if detail != "amount=0 coin=0->0":
            errors.append(f"add_coin detail {detail!r} != post-p86 'amount=0 coin=0->0'")
    if not coin_scores:
        errors.append("no bust_bartender_victory_coin score record")
    for r in coin_scores:
        if r.get("delta") != 0 or r.get("value") != 0:
            errors.append(f"coin score delta/value={r.get('delta')}/{r.get('value')} != 0/0")
    if session_hash != P86_SESSION_TRACE_HASH:
        errors.append(f"session_trace_hash={session_hash!r} != p86 {P86_SESSION_TRACE_HASH!r}")
    if session_entries != P86_SESSION_ENTRIES:
        errors.append(f"session_entries={session_entries!r} != p86 {P86_SESSION_ENTRIES}")
    if status_rows != P86_RESULT_STATUS_ROWS:
        errors.append(f"result_status_rows={status_rows!r} != p86 {P86_RESULT_STATUS_ROWS}")
    result_bound = counters.get("result_bound")
    if result_bound != P86_RESULT_BOUND:
        errors.append(f"result_bound={result_bound!r} != p86 {P86_RESULT_BOUND}")
    if not xp_scores or any(r.get("delta") != 0 or r.get("value") != 0 for r in xp_scores):
        errors.append(f"growth xp.total score {observed['xp_score']} != (delta 0, value 0)")
    if not level_scores or any(r.get("delta") != 0 or r.get("value") != 1 for r in level_scores):
        errors.append(f"growth player.level score {observed['level_score']} != (delta 0, value 1)")
    if not result_choice:
        errors.append("no result-stage choice_dialog event")
    else:
        data = result_choice[0].get("data") or {}
        for key, want in (
            ("left_key", "SYS_05BTN_END_000"),
            ("right_key", "SYS_05BTN_TTL_000"),
            ("use_money", False),
            ("retry_text_resolved", True),
            ("hide_retry_button", False),
        ):
            if data.get(key) != want:
                errors.append(f"result choice_dialog {key}={data.get(key)!r} != {want!r}")
    if gameover_choice:
        detail = str(gameover_choice[0].get("detail", ""))
        for token in (
            "left=SYS_05BTN_END_000",
            "right=SYS_05BTN_TTL_000",
            "use_money=false",
            "retry_text_resolved=true",
        ):
            if token not in detail:
                errors.append(f"GameOver choice_dialog detail missing {token!r}: {detail!r}")
    pre_p86 = (
        session_hash == PRE_P86_SESSION_TRACE_HASH
        or status_rows == 6
        or any("unresolved=U08" in str(d) or "base=100" in str(d) for d in observed["victory_coin_details"])
    )
    if pre_p86 and not errors:
        errors.append("pre-p86 scoring values present (unexpected combination)")
    return {
        "pass": not errors,
        "errors": errors,
        "scoring_state": "pre_p86" if pre_p86 else ("post_p86" if not errors else "post_p86_mismatch"),
        "observed": observed,
        "expected": {
            "session_trace_hash": P86_SESSION_TRACE_HASH,
            "session_entries": P86_SESSION_ENTRIES,
            "result_status_rows": P86_RESULT_STATUS_ROWS,
            "result_bound": P86_RESULT_BOUND,
            "victory_coin_detail": "base=0 coins=0 resolved=true unresolved=",
            "add_coin_detail": "amount=0 coin=0->0",
            "coin_score_delta": 0,
        },
        "provenance": (
            "origin/agent-44/p20 @48388701 (merges origin/agent-5/p86 @3249452b): "
            "r15 default trace 559 entries/hash f142f4eacaa64e57 (p20 base carries newer "
            "p15/p16 changes; p86-only base was 547/9b591e95711a7b4e), victory_coin "
            "base=0 coins=0 resolved=true, add_coin amount=0 coin=0->0, "
            "bind_game_over status_rows==4, result_bound 37; independently reproduced "
            "by helpers a31/a47/a22"
        ),
    }


def check_docs_consistency(
    records: list[dict[str, Any]], repo: Path, trace_sha256: str | None = None
) -> dict[str, Any]:
    """docs/parity_playthrough.md exists and matches the trace actually emitted."""
    errors: list[str] = []
    missing: list[str] = []
    stale: list[str] = []
    doc_path = repo / "docs" / "parity_playthrough.md"
    if not doc_path.is_file():
        return {
            "pass": False,
            "errors": ["docs/parity_playthrough.md missing"],
            "missing": ["docs/parity_playthrough.md"],
            "stale_claims": [],
        }
    text = doc_path.read_text(encoding="utf-8", errors="replace")
    if len(text) < 2000:
        errors.append(f"docs/parity_playthrough.md too short ({len(text)} bytes)")
    body = body_records(records)
    summary = records[-1] if records else {}
    counters = summary.get("counters") or {}
    total = len(records)
    body_count = len(body)
    final_tick = summary.get("tick")
    saves: dict[str, dict[str, Any]] = {}
    for r in body:
        if r.get("type") == "save" and r.get("action") == "save" and r.get("sha256"):
            saves[str(r.get("slot"))] = r

    def need_token(label: str, token: str) -> None:
        if token and token not in text:
            missing.append(label)
            errors.append(f"doc missing {label} ({token})")

    if not re.search(rf"\b{total}\b", text):
        need_token("record count", str(total))
    if not re.search(rf"\b{body_count}\b", text):
        need_token("body record count", str(body_count))
    if trace_sha256:
        short = trace_sha256[:8]
        if trace_sha256 not in text and short not in text:
            missing.append("trace sha256")
            errors.append(f"doc does not mention current trace sha256 {short}...")
    need_token("GVAS format", "GVAS")
    if not re.search(rf"records={total}\b", text):
        missing.append("ctest regex records=<current>")
        errors.append(f"doc test regex does not show records={total}")
    for slot, r in saves.items():
        sha = str(r.get("sha256"))
        size = str(r.get("size"))
        if sha[:8] not in text:
            missing.append(f"{slot} sha256")
            errors.append(f"doc missing {slot} save sha256 {sha[:8]}...")
        if not re.search(rf"\b{size}\b", text):
            missing.append(f"{slot} save size")
            errors.append(f"doc missing {slot} save size {size}")
    for token in ("GameData", "SystemData", "GameUserSettings.ini"):
        if token not in text:
            missing.append(token)
            errors.append(f"doc missing save artifact name {token}")

    # Stale claims from the pre-GVAS / pre-p86 stages of this branch. A line
    # that explicitly marks the old DGRS/PersistenceService format as historical
    # or no longer used (e.g. a limitations/history note) is not a stale claim.
    legacy_negations = (
        "no longer",
        "not used",
        "replaced",
        "earlier",
        "old ",
        "previously",
        "historical",
        "removed",
        "obsolete",
    )

    def stale_line_hit(pattern: str) -> bool:
        for line in text.splitlines():
            if not re.search(pattern, line, flags=re.IGNORECASE):
                continue
            if any(neg in line.lower() for neg in legacy_negations):
                continue
            return True
        return False

    stale_patterns = [
        ("DGRS", r"\bDGRS\b"),
        ("profile.sav", r"save/profile\.sav"),
        ("settings.sav", r"config/settings\.sav"),
        ("pre-GVAS trace sha e5c546ee", r"e5c546ee"),
        ("PersistenceService stage", r"PersistenceService"),
    ]
    if total != 730:
        stale_patterns.append(("pre-GVAS record count 730", r"\brecords=730\b"))
    if final_tick != 2673:
        stale_patterns.append(("pre-GVAS final_tick 2673", r"final_tick\s+2673"))
    for label, pattern in stale_patterns:
        if stale_line_hit(pattern):
            stale.append(label)
            errors.append(f"doc contains stale pre-GVAS/pre-p86 claim: {label}")
    if (
        counters.get("result_status_rows") not in (None, 4)
        and stale_line_hit(r"\b6 status rows\b")
    ):
        stale.append("pre-p86 6 status rows")
        errors.append("doc still claims 6 status rows (pre-p86)")
    return {
        "pass": not errors,
        "errors": errors,
        "doc": "docs/parity_playthrough.md",
        "doc_bytes": len(text.encode("utf-8")),
        "expected_records": total,
        "expected_body_records": body_count,
        "expected_trace_sha256": trace_sha256,
        "missing": missing,
        "stale_claims": stale,
    }


def check_linkage(build_dir: Path, exe_path: Path) -> dict[str, Any]:
    errors: list[str] = []
    ninja = build_dir / "build.ninja"
    libs: list[str] = []
    if not ninja.is_file():
        errors.append(f"build.ninja not found under {build_dir}")
    else:
        lines = ninja.read_text(encoding="utf-8", errors="replace").splitlines()
        for i, line in enumerate(lines):
            if line.startswith("build bin/dg_playthrough.exe:"):
                block = "\n".join(lines[i : i + 10])
                for token in block.replace("|", " ").split():
                    name = token.rsplit("/", 1)[-1]
                    if name.startswith("libdg_") and name.endswith(".a"):
                        libs.append(name)
                break
        if not libs:
            errors.append("no LINK_LIBRARIES libdg_*.a found for dg_playthrough.exe")
    for req in REQUIRED_LIBS:
        if req not in libs:
            errors.append(f"required recovered library not linked: {req}")
    for bad in FORBIDDEN_LIBS:
        if bad in libs:
            errors.append(f"clean-room runtime library linked: {bad}")
    exe_has_app_scene = None
    if exe_path.is_file():
        exe_has_app_scene = b"app_scene" in exe_path.read_bytes()
        if exe_has_app_scene:
            errors.append("dg_playthrough.exe contains clean-room app_scene symbols/strings")
    else:
        errors.append(f"executable not found: {exe_path}")
    return {
        "pass": not errors,
        "errors": errors,
        "linked_dg_libs": sorted(set(libs)),
        "required_present": all(r in libs for r in REQUIRED_LIBS),
        "forbidden_absent": all(b not in libs for b in FORBIDDEN_LIBS),
        "exe_contains_app_scene": exe_has_app_scene,
    }


def source_state(repo: Path) -> dict[str, Any]:
    state: dict[str, Any] = {"head": None, "dirty": [], "file_sha256": {}}
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r.returncode == 0:
            state["head"] = r.stdout.strip()
        r = subprocess.run(
            ["git", "-C", str(repo), "status", "--short"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        if r.returncode == 0:
            state["dirty"] = [ln for ln in r.stdout.splitlines() if ln.strip()]
    except Exception as exc:  # pragma: no cover - git optional
        state["error"] = str(exc)
    for rel in (
        "src/playthrough/playthrough.cpp",
        "src/playthrough/playthrough.h",
        "src/playthrough/playthrough_main.cpp",
        "src/playthrough/CMakeLists.txt",
        "analysis/parity/p20_av_cue_table.json",
        "analysis/parity/p20_full_playthrough.trace.jsonl",
        "tools/parity/p20_trace_tool.py",
        "tests/playthrough/CMakeLists.txt",
        "docs/parity_playthrough.md",
        "CMakeLists.txt",
    ):
        p = repo / rel
        if p.is_file():
            state["file_sha256"][rel] = sha256_file(p)[0]
    return state


def run_check(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    work = Path(args.work_dir).resolve()
    playthrough_exe = Path(args.playthrough_exe).resolve()
    boot_exe = Path(args.boot_harness_exe).resolve()
    build_dir = Path(args.build_dir).resolve() if args.build_dir else None
    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "tool": "tools/parity/p20_agent9_host_integration_check.py",
        "repo": str(repo),
        "binaries": {
            "playthrough": str(playthrough_exe),
            "playthrough_sha256": sha256_file(playthrough_exe)[0] if playthrough_exe.is_file() else None,
            "boot_harness_cli": str(boot_exe),
            "boot_harness_cli_sha256": sha256_file(boot_exe)[0] if boot_exe.is_file() else None,
        },
        "source_state": source_state(repo),
        "checks": {},
        "gaps": [],
        "warnings": [],
    }
    checks = evidence["checks"]
    if not playthrough_exe.is_file() or not boot_exe.is_file():
        evidence["pass"] = False
        evidence["error"] = "playthrough or boot harness executable not found"
        return evidence

    runs: list[dict[str, Any]] = []
    for name in ("run1", "run2"):
        out_dir = work / name
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True)
        summary_path = out_dir / "summary.json"
        res = run_cmd(
            [
                str(playthrough_exe),
                "--repo-root",
                str(repo),
                "--out",
                str(out_dir),
                "--summary",
                str(summary_path),
            ]
        )
        trace_path = out_dir / "trace.jsonl"
        info: dict[str, Any] = {
            "dir": str(out_dir),
            "returncode": res["returncode"],
            "stdout": res["stdout"].strip(),
            "stderr": res["stderr"].strip(),
            "trace": str(trace_path),
        }
        if trace_path.is_file():
            sha, size = sha256_file(trace_path)
            info["trace_sha256"] = sha
            info["trace_bytes"] = size
            info["records"] = len(load_jsonl(trace_path))
        if summary_path.is_file():
            info["summary"] = load_json(summary_path)
        runs.append(info)
    evidence["runs"] = runs
    if any(r["returncode"] != 0 for r in runs):
        evidence["pass"] = False
        evidence["error"] = "dg_playthrough run failed"
        checks["determinism"] = {"pass": False, "errors": ["dg_playthrough failed"]}
        return evidence

    run1_dir = Path(runs[0]["dir"])
    trace1 = Path(runs[0]["trace"])
    records1 = load_jsonl(trace1)
    det_errors: list[str] = []
    if runs[0].get("trace_sha256") != runs[1].get("trace_sha256"):
        det_errors.append("trace sha256 differs between runs")
    if runs[0].get("trace_bytes") != runs[1].get("trace_bytes"):
        det_errors.append("trace bytes differ between runs")
    if trace1.read_bytes() != Path(runs[1]["trace"]).read_bytes():
        det_errors.append("trace bytes not identical")
    if runs[0].get("summary") != runs[1].get("summary"):
        det_errors.append("summary.json differs between runs")
    save_bytes_equal = {}
    for rel in SAVE_FILES.values():
        p1, p2 = run1_dir / rel, Path(runs[1]["dir"]) / rel
        same = p1.is_file() and p2.is_file() and p1.read_bytes() == p2.read_bytes()
        save_bytes_equal[rel] = same
        if not same:
            det_errors.append(f"{rel} differs between runs")
    for legacy in LEGACY_DGRS_FILES:
        if (run1_dir / legacy).exists():
            det_errors.append(f"legacy clean-room DGRS artifact present: {legacy}")
    checks["determinism"] = {
        "pass": not det_errors,
        "errors": det_errors,
        "trace_sha256": runs[0].get("trace_sha256"),
        "trace_bytes": runs[0].get("trace_bytes"),
        "records": runs[0].get("records"),
        "save_files_identical": save_bytes_equal,
    }

    checks["p20_profile"] = check_p20_profile(records1)

    # p14 schema validator (tools/parity/run_parity.py validate)
    run_parity = repo / "tools" / "parity" / "run_parity.py"
    if run_parity.is_file():
        rp = run_cmd([sys.executable, str(run_parity), "validate", "--trace", str(trace1)])
        checks["p14_schema"] = {
            "pass": rp["returncode"] == 0,
            "returncode": rp["returncode"],
            "stdout": rp["stdout"].strip(),
            "stderr": rp["stderr"].strip(),
        }
    else:
        checks["p14_schema"] = {"pass": False, "errors": ["run_parity.py not found"]}

    # Optional p20_trace_tool.py profile gate (a7 tool once committed)
    trace_tool = (
        Path(args.trace_tool).resolve()
        if args.trace_tool
        else repo / "tools" / "parity" / "p20_trace_tool.py"
    )
    if trace_tool.is_file():
        out_json = work / "p20_trace_tool_validate.json"
        if out_json.exists():
            out_json.unlink()
        tp = run_cmd(
            [
                sys.executable,
                str(trace_tool),
                "validate",
                "--trace",
                str(trace1),
                "--json",
                "--out",
                str(out_json),
            ]
        )
        parsed = load_json(out_json) if out_json.is_file() else None
        checks["p20_trace_tool"] = {
            "pass": tp["returncode"] == 0 and bool(parsed and parsed.get("pass")),
            "returncode": tp["returncode"],
            "tool": str(trace_tool),
            "tool_sha256": sha256_file(trace_tool)[0],
            "stdout": tp["stdout"].strip(),
            "stderr": tp["stderr"].strip(),
            "result": parsed,
        }
    else:
        checks["p20_trace_tool"] = {
            "pass": None,
            "skipped": True,
            "reason": "tools/parity/p20_trace_tool.py not present in this tree",
        }

    # Boot prefix equivalence with p75 dg_boot_harness_cli (memory store).
    bh_dir = work / "boot_harness"
    if bh_dir.exists():
        shutil.rmtree(bh_dir)
    bh_res = run_cmd(
        [
            str(boot_exe),
            "--repo-root",
            str(repo),
            "--output-dir",
            str(bh_dir),
            "--scenario",
            "replay_boot_flow",
            "--fresh",
        ]
    )
    bh_trace = bh_dir / "trace.jsonl"
    if bh_res["returncode"] == 0 and bh_trace.is_file():
        checks["boot_prefix"] = check_boot_prefix(records1, load_jsonl(bh_trace))
        checks["boot_prefix"]["boot_harness_trace_sha256"] = sha256_file(bh_trace)[0]
        checks["boot_prefix"]["boot_harness_trace_bytes"] = bh_trace.stat().st_size
        checks["boot_prefix"]["boot_harness_records"] = len(load_jsonl(bh_trace))
    else:
        checks["boot_prefix"] = {
            "pass": False,
            "errors": [f"boot harness failed rc={bh_res['returncode']}: {bh_res['stderr'][:200]}"],
        }

    # Audio provenance against p20 AV cue table + manifests.
    table_path = repo / "analysis" / "parity" / "p20_av_cue_table.json"
    manifest_path = repo / "data" / "audio" / "audio_cue_manifest.json"
    extracted_path = repo / "analysis" / "audio" / "extracted_manifest.json"
    if table_path.is_file() and manifest_path.is_file() and extracted_path.is_file():
        table = load_json(table_path)
        audio_check = check_audio_provenance(
            records1, table, load_json(manifest_path), load_json(extracted_path)
        )
        t_sha, t_size = sha256_file(table_path)
        audio_check["table_sha256"] = t_sha
        audio_check["table_bytes"] = t_size
        audio_check["table_counts"] = table.get("counts")
        summary = records1[-1] if records1 else {}
        counters = summary.get("counters") or {}
        if counters.get("av_cue_table_sha256") not in (None, t_sha):
            audio_check["pass"] = False
            audio_check["errors"].append(
                f"summary av_cue_table_sha256={counters.get('av_cue_table_sha256')} != {t_sha}"
            )
        generator = repo / "tools" / "parity" / "p20_build_av_cue_table.py"
        if generator.is_file():
            gen = run_cmd(
                [sys.executable, str(generator), "--repo", str(repo), "--check"]
            )
            audio_check["table_generator_check"] = {
                "pass": gen["returncode"] == 0,
                "stdout": gen["stdout"].strip(),
                "stderr": gen["stderr"].strip(),
            }
            if gen["returncode"] != 0:
                audio_check["pass"] = False
                audio_check["errors"].append("p20_build_av_cue_table.py --check failed")
        checks["audio_provenance"] = audio_check
    else:
        checks["audio_provenance"] = {
            "pass": False,
            "errors": [
                "missing "
                + ", ".join(
                    str(p)
                    for p in (table_path, manifest_path, extracted_path)
                    if not p.is_file()
                )
            ],
        }

    video_path = repo / "analysis" / "video" / "video_inventory.json"
    if video_path.is_file():
        checks["video_provenance"] = check_video_provenance(records1, load_json(video_path))
    else:
        checks["video_provenance"] = {"pass": False, "errors": ["video_inventory.json missing"]}

    checks["ui_provenance"] = check_ui_provenance(records1, repo)
    checks["save_load"] = check_save_load(records1, run1_dir, repo)
    if checks["save_load"].get("gap"):
        evidence["gaps"].append(
            {
                "id": "save_format_not_recovered_gvas",
                "severity": "high",
                "detail": checks["save_load"]["gap"],
            }
        )
    checks["scoring_p86"] = check_scoring_p86(records1)
    if checks["scoring_p86"].get("scoring_state") == "pre_p86":
        evidence["gaps"].append(
            {
                "id": "pre_p86_scoring_result_rows",
                "severity": "medium",
                "detail": (
                    "owner tree/trace is pre-p86: session_trace_hash="
                    f"{checks['scoring_p86']['observed']['session_trace_hash']} "
                    "and result_status_rows="
                    f"{checks['scoring_p86']['observed']['result_status_rows']}; "
                    f"expected post-p86 session hash {P86_SESSION_TRACE_HASH} "
                    f"({P86_SESSION_ENTRIES} entries) and {P86_RESULT_STATUS_ROWS} status rows"
                ),
            }
        )
    checks["docs_consistency"] = check_docs_consistency(
        records1, repo, runs[0].get("trace_sha256")
    )
    if not checks["docs_consistency"].get("pass"):
        evidence["gaps"].append(
            {
                "id": "docs_parity_playthrough_stale",
                "severity": "medium",
                "detail": "; ".join(checks["docs_consistency"].get("errors") or []),
            }
        )
    committed_trace = repo / "analysis" / "parity" / "p20_full_playthrough.trace.jsonl"
    if committed_trace.is_file():
        c_sha, c_size = sha256_file(committed_trace)
        c_match = c_sha == runs[0].get("trace_sha256")
        checks["committed_trace"] = {
            "pass": c_match,
            "errors": [] if c_match else [
                f"committed trace sha256={c_sha} != reproduced {runs[0].get('trace_sha256')}"
            ],
            "committed_sha256": c_sha,
            "committed_bytes": c_size,
            "matches_reproduced": c_match,
        }
        if not c_match:
            evidence["gaps"].append(
                {
                    "id": "committed_trace_stale",
                    "severity": "medium",
                    "detail": checks["committed_trace"]["errors"][0],
                }
            )
    else:
        checks["committed_trace"] = {
            "pass": None,
            "skipped": True,
            "reason": "analysis/parity/p20_full_playthrough.trace.jsonl not committed in this tree",
        }
    if build_dir is not None:
        checks["linkage"] = check_linkage(build_dir, playthrough_exe)
    else:
        checks["linkage"] = {"pass": None, "skipped": True, "reason": "--build-dir not given"}

    evidence["warnings"].append(
        "audio cue records are a recovered p13 table projection emitted at each "
        "executed EventScript dispatch tick; the playthrough does not instantiate "
        "the dg::audio CueController/mixer or decode/play WAV samples"
    )
    evidence["warnings"].append(
        "video records come from the p75 boot harness logo timeline "
        "(T_PRERENDER_OP_EN); no host video decode is exercised by this trace"
    )
    evidence["pass"] = all(
        c.get("pass") is True for c in checks.values() if c.get("pass") is not None
    )
    return evidence


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True, help="repository root")
    ap.add_argument("--playthrough-exe", required=True, help="path to dg_playthrough.exe")
    ap.add_argument("--boot-harness-exe", required=True, help="path to dg_boot_harness_cli.exe")
    ap.add_argument("--work-dir", required=True, help="scratch dir for runs (recreated)")
    ap.add_argument("--out", help="write JSON evidence to this path")
    ap.add_argument("--build-dir", help="CMake build dir (enables linkage check)")
    ap.add_argument("--trace-tool", help="path to p20_trace_tool.py override")
    args = ap.parse_args(argv)
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    evidence = run_check(args)
    text = json.dumps(evidence, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8", newline="\n")
    failed = [k for k, v in evidence.get("checks", {}).items() if v.get("pass") is False]
    skipped = [k for k, v in evidence.get("checks", {}).items() if v.get("pass") is None]
    print(
        f"{'PASS' if evidence.get('pass') else 'FAIL'} "
        f"checks={len(evidence.get('checks', {}))} failed={failed} skipped={skipped} "
        f"gaps={[g['id'] for g in evidence.get('gaps', [])]} "
        f"trace_sha256={(evidence.get('checks', {}).get('determinism') or {}).get('trace_sha256')} "
        f"records={(evidence.get('checks', {}).get('determinism') or {}).get('records')}"
    )
    return 0 if evidence.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
