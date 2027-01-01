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
  * save/load integrity: trace digests/sizes equal the files actually written
    and the load digests match the save digests; the file magic is recorded
    honestly (clean-room DGRS vs recovered original GVAS);
  * save codec reload (P93-12): the committed independent Python codec
    (tools/gameplay/bcs_save_codec.py) re-parses the C++-written GameData.sav /
    SystemData.sav byte-exact (generic + typed roundtrip, zero unknown
    fields) and its decoded values match the playthrough save_load_verified
    event (coins/levels/lists/culture/volume);
  * CLI / launch-argument contract (P93-12): --help/usage surfaces and
    required options, unknown-argument and missing-value rejection, invalid
    --seed rejection, seeded determinism, relative-path/cwd independence of
    the trace and save files, --trace/--summary custom targets, and
    --no-reset-save preserving an existing save dir vs the default reset;
  * module linkage: the built dg_playthrough.exe links the recovered libraries
    (boot harness, gameplay session, search runtime, scoring UI, persistence,
    UI, scoring, save) and not the clean-room runtime shell.

Evidence is emitted path-free and deterministic: every known host path
(repo, work dir, build dir, executables) is replaced with a stable token
(<repo>, <work>, <build_dir>, <playthrough_exe>, <boot_harness_cli>,
<trace_tool>) and the `portable_evidence` check fails if any Windows drive
path, POSIX home path or /Users/ home remains anywhere in the JSON. Running
the same tree on two different machines/directories therefore produces
byte-identical evidence.

This tool only reads the repository and runs the host binaries into a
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
    "libdg_persistence.a",
    "libdg_ui.a",
    "libdg_scoring.a",
    "libdg_save.a",
]
FORBIDDEN_LIBS = ["libdg_runtime.a"]
TRICK_LIST_FOCUS = "PauseRoot/MainContent/MenuButtons/TrickListButton"
PLAYTHROUGH_OPTIONS = (
    "--repo-root",
    "--out",
    "--save-dir",
    "--trace",
    "--summary",
    "--seed",
    "--no-reset-save",
    "--help",
)
BOOT_HARNESS_OPTIONS = (
    "--repo-root",
    "--output-dir",
    "--scenario",
    "--fresh",
    "--save-dir",
)
INVALID_SEED_VALUES = ("abc", "12x", "-1", "", "18446744073709551616")
PATH_TOKEN_NAMES = (
    "repo",
    "work",
    "build_dir",
    "playthrough_exe",
    "boot_harness_cli",
    "trace_tool",
)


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


def check_save_load(
    records: list[dict[str, Any]], run_dir: Path, repo: Path
) -> dict[str, Any]:
    errors: list[str] = []
    body = body_records(records)
    save_root = run_dir / "save_state"
    files = {
        "GameData": save_root / "GameData.sav",
        "SystemData": save_root / "SystemData.sav",
        "settings": save_root / "GameUserSettings.ini",
    }
    saves: dict[str, dict[str, Any]] = {}
    loads: dict[str, dict[str, Any]] = {}
    for r in body:
        if r.get("type") == "save" and r.get("sha256"):
            if r.get("action") == "save":
                saves[str(r.get("slot"))] = r
            elif r.get("action") == "load":
                loads[str(r.get("slot"))] = r
    file_info: dict[str, dict[str, Any]] = {}
    ini_section_ok = False
    for slot, path in files.items():
        if not path.is_file():
            errors.append(f"save file missing: {path}")
            continue
        sha, size = sha256_file(path)
        raw = path.read_bytes()
        magic = raw[:4].decode("latin-1")
        if slot == "settings":
            text = raw.decode("utf-8", errors="replace")
            ini_section_ok = "[/Script/Bacchus.BCS_GameUserSettings]" in text
            if not ini_section_ok:
                errors.append(
                    "settings: missing [/Script/Bacchus.BCS_GameUserSettings] section"
                )
            kind = "ini"
        else:
            kind = "gvas" if magic == "GVAS" else "other"
        file_info[slot] = {
            "path": path.relative_to(run_dir).as_posix(),
            "sha256": sha,
            "size": size,
            "magic": magic,
            "magic_hex": raw[:4].hex(),
            "kind": kind,
        }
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
    verified = [r for r in body if r.get("type") == "event" and r.get("name") == "save_load_verified"]
    if not verified:
        errors.append("missing save_load_verified event")
    else:
        data = verified[0].get("data") or {}
        if (
            data.get("profile_equal") is not True
            or data.get("system_equal") is not True
            or data.get("settings_equal") is not True
        ):
            errors.append(f"save_load_verified not equal: {data}")
    fixture = repo / "src" / "save" / "tests" / "fixtures" / "bcs_savegame_default.sav"
    fixture_magic = fixture.read_bytes()[:4].decode("latin-1") if fixture.is_file() else None
    recovered_gvas = (
        bool(file_info)
        and all(
            v["kind"] == "gvas" for k, v in file_info.items() if k != "settings"
        )
        and file_info.get("settings", {}).get("kind") == "ini"
        and ini_section_ok
    )
    gap = None
    if not recovered_gvas:
        gap = (
            "playthrough save/load stage does not use the recovered p73 GVAS/INI "
            f"serializers (files={sorted(file_info)}, "
            f"magics={sorted({v['magic'] for v in file_info.values()})}); "
            "the recovered src/save fixture magic is "
            f"{fixture_magic!r} and settings must use GameUserSettings.ini with "
            "[/Script/Bacchus.BCS_GameUserSettings]"
        )
    return {
        "pass": not errors,
        "errors": errors,
        "files": file_info,
        "recovered_gvas_format": recovered_gvas,
        "recovered_fixture_magic": fixture_magic,
        "gap": gap,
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


def source_state(repo: Path, exclude: tuple[str, ...] = ()) -> dict[str, Any]:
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
            dirty: list[str] = []
            for ln in r.stdout.splitlines():
                if not ln.strip():
                    continue
                path_part = ln[3:].strip() if len(ln) > 3 else ln.strip()
                if " -> " in path_part:
                    path_part = path_part.split(" -> ", 1)[1]
                path_part = path_part.strip('"').replace("\\", "/")
                if path_part in exclude:
                    continue
                dirty.append(ln)
            state["dirty"] = dirty
    except Exception as exc:  # pragma: no cover - git optional
        state["error"] = str(exc)
    for rel in (
        "src/playthrough/playthrough.cpp",
        "src/playthrough/playthrough.h",
        "src/playthrough/playthrough_main.cpp",
        "src/playthrough/CMakeLists.txt",
        "analysis/parity/p20_av_cue_table.json",
        "tools/parity/p20_trace_tool.py",
        "CMakeLists.txt",
    ):
        p = repo / rel
        if p.is_file():
            state["file_sha256"][rel] = sha256_file(p)[0]
    return state


def _path_regex(path_str: str) -> str:
    parts = re.split(r"[\\/]+", path_str)
    return r"[\\/]+".join(re.escape(p) for p in parts if p)


def sanitize_evidence(obj: Any, path_tokens: list[tuple[str, str]]) -> Any:
    """Recursively replace known host path prefixes with stable tokens.

    ``path_tokens`` must be ordered longest path first so nested paths win.
    Windows/POSIX separators inside the matched prefix and the directly
    following path tail are normalised to ``/`` so Linux and Windows runs of
    the same tree produce identical evidence text.
    """
    tokens = list(path_tokens)

    def fix(text: str) -> str:
        out = text
        for path_str, token in tokens:
            if not path_str:
                continue
            flags = re.IGNORECASE if os.name == "nt" else 0
            out = re.sub(_path_regex(path_str), lambda _m, t=token: t, out, flags=flags)
        for name in PATH_TOKEN_NAMES:
            tok = f"<{name}>"
            if tok not in out:
                continue
            pat = re.compile(re.escape(tok) + r"([^\s\"'`,;)\]]*)")
            out = pat.sub(lambda m: tok + m.group(1).replace("\\", "/"), out)
        return out

    def walk(value: Any) -> Any:
        if isinstance(value, str):
            return fix(value)
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        return value

    return walk(obj)


_HOST_PATH_PATTERNS = (
    ("windows_drive_path", re.compile(r"(?i)(?<![A-Za-z0-9])[A-Za-z]:[\\/]")),
    ("windows_user_home", re.compile(r"(?i)[\\/]Users[\\/][^\\/\s\"']+")),
    ("posix_home_path", re.compile(r"(?<![A-Za-z0-9._-])/(?:home|Users|tmp|var|workspace|opt|root)/")),
)


def find_host_path_leaks(text: str) -> list[dict[str, str]]:
    """Return every host-path-looking substring remaining in evidence text."""
    leaks: list[dict[str, str]] = []
    for kind, pat in _HOST_PATH_PATTERNS:
        for m in pat.finditer(text):
            start = max(0, m.start() - 30)
            end = min(len(text), m.end() + 50)
            leaks.append({"kind": kind, "context": text[start:end]})
    return leaks


def check_cli_contract(
    playthrough_exe: Path, boot_exe: Path, repo: Path, work: Path
) -> dict[str, Any]:
    """P93-12 launch-argument contract + seeded/path-independent runs."""
    errors: list[str] = []
    cases: dict[str, dict[str, Any]] = {}

    def record(name: str, res: dict[str, Any], ok: bool, detail: str = "") -> None:
        cases[name] = {
            "returncode": res["returncode"],
            "ok": ok,
            "detail": detail,
            "stdout": res["stdout"].strip(),
            "stderr": res["stderr"].strip(),
        }
        if not ok:
            errors.append(f"cli.{name}: {detail or 'failed'}")

    pt_help = run_cmd([str(playthrough_exe), "--help"], cwd=work)
    missing_opts = [o for o in PLAYTHROUGH_OPTIONS if o not in pt_help["stdout"]]
    record("playthrough_help", pt_help,
           pt_help["returncode"] == 0 and not missing_opts,
           f"missing options in usage: {missing_opts}" if missing_opts else "")

    pt_unknown = run_cmd([str(playthrough_exe), "--definitely-not-a-flag"], cwd=work)
    record("playthrough_unknown_arg", pt_unknown,
           pt_unknown["returncode"] != 0
           and "unknown argument" in (pt_unknown["stdout"] + pt_unknown["stderr"])
           and "usage:" in (pt_unknown["stdout"] + pt_unknown["stderr"]),
           "unknown argument must exit non-zero with usage")

    pt_missing = run_cmd([str(playthrough_exe), "--seed"], cwd=work)
    record("playthrough_seed_missing_value", pt_missing,
           pt_missing["returncode"] != 0
           and "requires a value" in (pt_missing["stdout"] + pt_missing["stderr"]),
           "missing --seed value must exit non-zero")

    bad_seed_results: dict[str, int] = {}
    for bad in INVALID_SEED_VALUES:
        res = run_cmd(
            [str(playthrough_exe), "--repo-root", str(repo),
             "--out", str(work / "cli_bad_seed"), "--seed", bad],
            cwd=work,
        )
        bad_seed_results[repr(bad)] = res["returncode"]
        record(f"playthrough_seed_invalid{'_empty' if bad == '' else '_' + re.sub(r'[^A-Za-z0-9]+', '_', bad).strip('_')}",
               res, res["returncode"] != 0,
               f"--seed {bad!r} must be rejected as non-numeric, got rc={res['returncode']}")

    bh_help = run_cmd([str(boot_exe), "--help"], cwd=work)
    bh_missing = [o for o in BOOT_HARNESS_OPTIONS if o not in bh_help["stdout"]]
    record("boot_harness_help", bh_help,
           bh_help["returncode"] == 0 and not bh_missing,
           f"missing options in usage: {bh_missing}" if bh_missing else "")
    bh_unknown = run_cmd([str(boot_exe), "--definitely-not-a-flag"], cwd=work)
    record("boot_harness_unknown_arg", bh_unknown,
           bh_unknown["returncode"] != 0
           and "unknown" in (bh_unknown["stdout"] + bh_unknown["stderr"]).lower(),
           "unknown boot harness argument must exit non-zero")

    # Seeded path/cwd independence: run A uses absolute paths from `work`,
    # run B uses relative paths from `work`; both must emit identical traces
    # and identical save bytes; `--trace` must honour a custom target.
    seed = "12345"
    abs_out = work / "cli_seed_abs"
    rel_out_name = "cli_seed_rel"
    abs_trace = abs_out / "custom_trace.jsonl"
    abs_summary = abs_out / "custom_summary.json"
    run_a = run_cmd(
        [
            str(playthrough_exe),
            "--repo-root", str(repo),
            "--out", str(abs_out),
            "--trace", str(abs_trace),
            "--summary", str(abs_summary),
            "--seed", seed,
        ],
        cwd=work,
    )
    # Note: the executable itself stays absolute because Windows CreateProcess
    # does not resolve a relative argv[0] against subprocess cwd=; the
    # --repo-root and --out launch arguments are relative to `work`.
    rel_repo = os.path.relpath(repo, work)
    run_b = run_cmd(
        [
            str(playthrough_exe),
            "--repo-root", rel_repo,
            "--out", rel_out_name,
            "--seed", seed,
        ],
        cwd=work,
    )
    rel_out = work / rel_out_name
    seed_errors_before = len(errors)
    seed_determinism: dict[str, Any] = {
        "seed": seed,
        "run_a_returncode": run_a["returncode"],
        "run_b_returncode": run_b["returncode"],
        "run_a_stdout": run_a["stdout"].strip(),
        "run_b_stdout": run_b["stdout"].strip(),
    }
    if run_a["returncode"] != 0 or run_b["returncode"] != 0:
        errors.append(
            f"cli.seeded_runs: run_a rc={run_a['returncode']} run_b rc={run_b['returncode']}: "
            f"{run_a['stderr'].strip()[:160]} {run_b['stderr'].strip()[:160]}"
        )
    else:
        a_trace = abs_trace
        b_trace = rel_out / "trace.jsonl"
        if not a_trace.is_file():
            errors.append("cli.custom_trace: --trace target was not written")
        if (abs_out / "trace.jsonl").exists():
            errors.append("cli.custom_trace: default out/trace.jsonl written despite --trace")
        if not abs_summary.is_file():
            errors.append("cli.custom_summary: --summary target was not written")
        if not b_trace.is_file():
            errors.append("cli.seeded_runs: relative --out did not produce trace.jsonl")
        sha_a = sha256_file(a_trace) if a_trace.is_file() else (None, 0)
        sha_b = sha256_file(b_trace) if b_trace.is_file() else (None, 0)
        seed_determinism.update(
            {
                "trace_sha256": sha_a[0],
                "trace_bytes": sha_a[1],
                "trace_equal": sha_a == sha_b and sha_a[0] is not None,
            }
        )
        if sha_a != sha_b or sha_a[0] is None:
            errors.append("cli.seeded_runs: relative/absolute path runs differ")
        save_equal: dict[str, bool] = {}
        for rel in (
            "save_state/GameData.sav",
            "save_state/SystemData.sav",
            "save_state/GameUserSettings.ini",
        ):
            p_a, p_b = abs_out / rel, rel_out / rel
            same = p_a.is_file() and p_b.is_file() and p_a.read_bytes() == p_b.read_bytes()
            save_equal[rel] = same
            if not same:
                errors.append(f"cli.seeded_runs: {rel} differs between relative/absolute runs")
        seed_determinism["save_files_identical"] = save_equal
        seed_summary = load_json(abs_summary) if abs_summary.is_file() else {}
        seed_determinism["records"] = seed_summary.get("records")
        seed_determinism["sha256"] = seed_summary.get("sha256")
        if seed_summary.get("sha256") != sha_a[0]:
            errors.append("cli.seeded_runs: custom summary sha256 != trace file sha256")
    seed_determinism["ok"] = len(errors) == seed_errors_before
    cases["seeded_path_independence"] = seed_determinism

    # --no-reset-save must preserve an existing save dir; default must reset it.
    reset_root = work / "cli_reset"
    save_root = reset_root / "save_state"
    save_root.mkdir(parents=True, exist_ok=True)
    sentinel_keep = save_root / "sentinel_keep.txt"
    sentinel_keep.write_text("keep\n", encoding="utf-8")
    run_c = run_cmd(
        [
            str(playthrough_exe),
            "--repo-root", str(repo),
            "--out", str(reset_root / "out_keep"),
            "--save-dir", str(save_root),
            "--no-reset-save",
            "--seed", seed,
        ],
        cwd=work,
    )
    keep_preserved = sentinel_keep.is_file() and run_c["returncode"] == 0
    cases["no_reset_save"] = {
        "returncode": run_c["returncode"],
        "sentinel_preserved": sentinel_keep.is_file(),
        "ok": keep_preserved,
        "stdout": run_c["stdout"].strip(),
        "stderr": run_c["stderr"].strip(),
    }
    if not keep_preserved:
        errors.append("cli.no_reset_save: existing save dir sentinel was not preserved")
    keep_save_bytes = {
        f: (save_root / f).read_bytes()
        for f in ("GameData.sav", "SystemData.sav", "GameUserSettings.ini")
        if (save_root / f).is_file()
    }
    sentinel_removed = save_root / "sentinel_remove.txt"
    sentinel_removed.write_text("remove\n", encoding="utf-8")
    run_d = run_cmd(
        [
            str(playthrough_exe),
            "--repo-root", str(repo),
            "--out", str(reset_root / "out_reset"),
            "--save-dir", str(save_root),
            "--seed", seed,
        ],
        cwd=work,
    )
    reset_ok = (
        run_d["returncode"] == 0
        and not sentinel_removed.exists()
        and (save_root / "GameData.sav").is_file()
    )
    cases["default_reset_save"] = {
        "returncode": run_d["returncode"],
        "sentinel_removed": not sentinel_removed.exists(),
        "ok": reset_ok,
        "stdout": run_d["stdout"].strip(),
        "stderr": run_d["stderr"].strip(),
    }
    if not reset_ok:
        errors.append("cli.default_reset_save: default run did not reset the save dir")
    if run_c["returncode"] == 0 and run_d["returncode"] == 0:
        same_saves = all(
            f in keep_save_bytes
            and (save_root / f).is_file()
            and keep_save_bytes[f] == (save_root / f).read_bytes()
            for f in ("GameData.sav", "SystemData.sav", "GameUserSettings.ini")
        )
        cases["no_reset_save"]["saves_identical_to_default_run"] = same_saves
        if not same_saves:
            errors.append("cli.no_reset_save: save bytes differ from default-reset run")

    return {
        "pass": not errors,
        "errors": errors,
        "cases": cases,
        "invalid_seed_returncodes": bad_seed_results,
    }


def check_save_codec(
    run_dir: Path, records: list[dict[str, Any]], repo: Path
) -> dict[str, Any]:
    """P93-12 independent Python codec reload of the C++-written save files."""
    codec = repo / "tools" / "gameplay" / "bcs_save_codec.py"
    if not codec.is_file():
        return {
            "pass": None,
            "skipped": True,
            "reason": "tools/gameplay/bcs_save_codec.py not present in this tree",
        }
    errors: list[str] = []
    save_root = run_dir / "save_state"
    verified = next(
        (
            r for r in body_records(records)
            if r.get("type") == "event" and r.get("name") == "save_load_verified"
        ),
        None,
    )
    expected = (verified or {}).get("data") or {}
    if not expected:
        errors.append("missing save_load_verified event data in trace")
    files: dict[str, Any] = {}
    for slot, name, class_name in (
        ("GameData", "GameData.sav", "/Script/Bacchus.BCS_SaveGame"),
        ("SystemData", "SystemData.sav", "/Script/Bacchus.BCS_SystemSaveGame"),
    ):
        path = save_root / name
        if not path.is_file():
            errors.append(f"save file missing: {name}")
            continue
        rt = run_cmd([sys.executable, str(codec), "roundtrip", str(path)], cwd=repo)
        out = rt["stdout"]
        roundtrip_ok = (
            rt["returncode"] == 0
            and "ROUNDTRIP_OK" in out
            and "TYPED_ROUNDTRIP_OK" in out
            and f"class={class_name}" in out
            and "unknown=0" in out
        )
        if not roundtrip_ok:
            errors.append(f"{name}: codec roundtrip failed rc={rt['returncode']}")
        valid = run_cmd([sys.executable, str(codec), "validate", str(path)], cwd=repo)
        values: dict[str, Any] = {}
        parsed: dict[str, Any] = {}
        if valid["returncode"] == 0:
            try:
                parsed = json.loads(valid["stdout"])
                values = parsed.get("values") or {}
            except json.JSONDecodeError as exc:
                errors.append(f"{name}: codec validate output is not JSON: {exc}")
        else:
            errors.append(f"{name}: codec validate failed rc={valid['returncode']}")
        if values:
            if values.get("SaveDataVersion") != expected.get("save_data_version"):
                errors.append(
                    f"{name}: SaveDataVersion={values.get('SaveDataVersion')!r} != trace "
                    f"{expected.get('save_data_version')!r}"
                )
            if slot == "GameData":
                if values.get("Coins") != expected.get("coins"):
                    errors.append(f"{name}: Coins={values.get('Coins')!r} != trace {expected.get('coins')!r}")
                if values.get("GameLevel") != expected.get("game_level"):
                    errors.append(f"{name}: GameLevel={values.get('GameLevel')!r} != trace")
                if values.get("PlayerLevel") != expected.get("player_level"):
                    errors.append(f"{name}: PlayerLevel={values.get('PlayerLevel')!r} != trace")
                if len(values.get("UnlockedDrinkIDs") or []) != expected.get("unlocked_drinks"):
                    errors.append("GameData: len(UnlockedDrinkIDs) != trace unlocked_drinks")
                if len(values.get("AcquiredSoulCounts") or []) != expected.get("acquired_souls"):
                    errors.append("GameData: len(AcquiredSoulCounts) != trace acquired_souls")
                if values.get("bHasAcquiredRabbitMemo") != expected.get("has_acquired_rabbit_memo"):
                    errors.append("GameData: bHasAcquiredRabbitMemo != trace")
            if slot == "SystemData" and values.get("CultureName") != expected.get("culture_name"):
                errors.append(
                    f"SystemData: CultureName={values.get('CultureName')!r} != trace {expected.get('culture_name')!r}"
                )
        files[slot] = {
            "roundtrip_ok": roundtrip_ok,
            "roundtrip_stdout": out.strip(),
            "validate_returncode": valid["returncode"],
            "save_data_version": values.get("SaveDataVersion"),
            "coins": values.get("Coins"),
            "game_level": values.get("GameLevel"),
            "player_level": values.get("PlayerLevel"),
            "culture_name": values.get("CultureName"),
            "unknown_fields": parsed.get("unknown_fields") if valid["returncode"] == 0 and values else None,
        }
    settings_path = save_root / "GameUserSettings.ini"
    if settings_path.is_file():
        text = settings_path.read_text(encoding="utf-8", errors="replace")
        expected_master = expected.get("sound_volume_master")
        ini_ok = (
            "[/Script/Bacchus.BCS_GameUserSettings]" in text
            and expected_master is not None
            and f"SoundVolumeMaster={expected_master}" in text.replace("\r\n", "\n")
        )
        if not ini_ok:
            errors.append("GameUserSettings.ini section or SoundVolumeMaster != trace")
        files["settings"] = {
            "ini_section": "[/Script/Bacchus.BCS_GameUserSettings]" in text,
            "sound_volume_master_match": f"SoundVolumeMaster={expected_master}" in text,
        }
    else:
        errors.append("save file missing: GameUserSettings.ini")
    return {
        "pass": not errors,
        "errors": errors,
        "codec": "<repo>/tools/gameplay/bcs_save_codec.py",
        "codec_sha256": sha256_file(codec)[0],
        "files": files,
    }


def exclude_paths_for(args: argparse.Namespace, repo: Path) -> tuple[str, ...]:
    """Repo-relative path(s) the checker itself writes (--out) are not dirty."""
    out = getattr(args, "out", None)
    if not out:
        return ()
    try:
        return (Path(out).resolve().relative_to(repo.resolve()).as_posix(),)
    except ValueError:
        return ()


def path_tokens_for(
    args: argparse.Namespace,
    repo: Path,
    work: Path,
    playthrough_exe: Path,
    boot_exe: Path,
    build_dir: Path | None,
) -> list[tuple[str, str]]:
    trace_tool = (
        Path(args.trace_tool).resolve()
        if getattr(args, "trace_tool", None)
        else repo / "tools" / "parity" / "p20_trace_tool.py"
    )
    pairs = [
        (str(repo), "<repo>"),
        (str(work), "<work>"),
        (str(playthrough_exe), "<playthrough_exe>"),
        (str(boot_exe), "<boot_harness_cli>"),
        (str(trace_tool), "<trace_tool>"),
        (str(build_dir), "<build_dir>") if build_dir is not None else ("", ""),
    ]
    return sorted([p for p in pairs if p[0]], key=lambda kv: len(kv[0]), reverse=True)


def finalize_evidence(
    evidence: dict[str, Any], path_tokens: list[tuple[str, str]]
) -> dict[str, Any]:
    """Make evidence path-free/deterministic and compute the final pass flag."""
    sanitized = sanitize_evidence(evidence, path_tokens)
    scan_text = json.dumps(sanitized, sort_keys=True, ensure_ascii=True)
    leaks = find_host_path_leaks(scan_text)
    checks = sanitized.setdefault("checks", {})
    checks["portable_evidence"] = {"pass": not leaks, "leaks": leaks}
    sanitized["portability"] = {
        "path_free": not leaks,
        "tokens": sorted(t for _, t in path_tokens),
    }
    sanitized["pass"] = all(
        c.get("pass") is True for c in checks.values() if c.get("pass") is not None
    )
    return sanitized


def run_check(args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(args.repo).resolve()
    work = Path(args.work_dir).resolve()
    playthrough_exe = Path(args.playthrough_exe).resolve()
    boot_exe = Path(args.boot_harness_exe).resolve()
    build_dir = Path(args.build_dir).resolve() if args.build_dir else None
    path_tokens = path_tokens_for(args, repo, work, playthrough_exe, boot_exe, build_dir)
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
        "source_state": source_state(repo, exclude_paths_for(args, repo)),
        "checks": {},
        "gaps": [],
        "warnings": [],
    }
    checks = evidence["checks"]
    if not playthrough_exe.is_file() or not boot_exe.is_file():
        evidence["pass"] = False
        evidence["error"] = "playthrough or boot harness executable not found"
        return finalize_evidence(evidence, path_tokens)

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
        return finalize_evidence(evidence, path_tokens)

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
    for rel in (
        "save_state/GameData.sav",
        "save_state/SystemData.sav",
        "save_state/GameUserSettings.ini",
    ):
        p1, p2 = run1_dir / rel, Path(runs[1]["dir"]) / rel
        same = p1.is_file() and p2.is_file() and p1.read_bytes() == p2.read_bytes()
        save_bytes_equal[rel] = same
        if not same:
            det_errors.append(f"{rel} differs between runs")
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
                "id": "save_format_clean_room_dgrs",
                "severity": "high",
                "detail": checks["save_load"]["gap"],
            }
        )
    checks["save_codec"] = check_save_codec(run1_dir, records1, repo)
    checks["cli_contract"] = check_cli_contract(playthrough_exe, boot_exe, repo, work)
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
    return finalize_evidence(evidence, path_tokens_for(args, repo, work, playthrough_exe, boot_exe, build_dir))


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
