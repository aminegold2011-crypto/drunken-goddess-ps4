#!/usr/bin/env python3
"""agent-29 P08-D: original-vs-port story cue/media link verifier.

Re-derives the story cue/media links from the raw extracted original EventScript
JSON and checks them end-to-end against the candidate port worktree and the
extracted canonical PS4 PKG root:

  raw UAsset EventScript JSON -> p20 cue table -> story_bundle -> trace records
  p20 target cues -> cue manifest -> audio catalog/fragment -> PKG pack slices
  raw movie/staff commands -> DA_ComicMovie/staff data -> inventory -> manifests
  boot_config logo media -> inventory/manifests -> trace boot video -> PKG mp4

It never copies original game files; output is one deterministic evidence JSON
with input hashes, counts, mismatches and per-section verdicts.  Output verdicts
use only PASS / MISMATCH / BLOCKED and console-PENDING where applicable.

Usage:
  python tools/parity/agent29/verify_p08d_cue_media_links.py \
      --candidate <candidate-worktree> --pkg-root <extracted-pkg-root> \
      --trace-fresh <run1-trace.jsonl> [--trace-fresh-2 <run2-trace.jsonl>] \
      [--exe <original-shipping.exe> --verify-json <verify_av_cues_exe.json>] \
      --out <evidence.json>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "dgps4.par08.p08d-evidence/1"
TOOL = "tools/parity/agent29/verify_p08d_cue_media_links.py"

AUDIO_PLAY = ("PlaySE", "PlayBGM")
MOVIE_PLAY = ("PlayMovie", "PlayFullscreenMovie", "PlaySkillMovie", "PreloadMovie")
MOVIE_OTHER = ("StopMovie", "PlayStaffRoll", "PlayFullscreenFlipbook")
ALL_MEDIA = AUDIO_PLAY + MOVIE_PLAY + MOVIE_OTHER


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_info(path: Path) -> dict:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": h.hexdigest()}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def short_value(v):
    if isinstance(v, str):
        return v if len(v) <= 160 else v[:157] + "..."
    if isinstance(v, (list, dict)):
        text = json.dumps(v, ensure_ascii=True, sort_keys=True)
        return text if len(text) <= 160 else text[:157] + "..."
    return v


def deep_diff(a, b, path: str = "", out=None, limit: int = 40):
    if out is None:
        out = []
    if len(out) >= limit:
        return out
    if type(a) is not type(b):
        out.append({"path": path, "left": short_value(a), "right": short_value(b)})
        return out
    if isinstance(a, dict):
        for key in sorted(set(a) | set(b)):
            if len(out) >= limit:
                break
            p = f"{path}/{key}"
            if key not in a:
                out.append({"path": p, "left": "<missing>", "right": short_value(b[key])})
            elif key not in b:
                out.append({"path": p, "left": short_value(a[key]), "right": "<missing>"})
            else:
                deep_diff(a[key], b[key], p, out, limit)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append({"path": path + "/length", "left": len(a), "right": len(b)})
        for idx, (x, y) in enumerate(zip(a, b)):
            if len(out) >= limit:
                break
            deep_diff(x, y, f"{path}[{idx}]", out, limit)
    elif a != b:
        out.append({"path": path, "left": short_value(a), "right": short_value(b)})
    return out


def raw_asset_path(struct) -> str | None:
    if not isinstance(struct, dict):
        return None
    path = struct.get("Path")
    if isinstance(path, dict):
        value = path.get("asset")
        if isinstance(value, str):
            return value
    return None


def normalize_duplicate_suffix(path: str) -> str:
    # story_bundle renders asset paths as /Game/.../Name.Name
    if not isinstance(path, str) or "/" not in path:
        return path
    head, tail = path.rsplit("/", 1)
    if "." in tail:
        name = tail.split(".", 1)[0]
        if tail == f"{name}.{name}":
            return f"{head}/{name}"
    return path


# ---------------------------------------------------------------------------
# Raw original EventScript extraction and raw -> p20 table recomputation
# ---------------------------------------------------------------------------

def inspect_raw_scripts(cand: Path) -> tuple[dict, list[dict]]:
    base = cand / "analysis/gameplay/extracted/event_scripts"
    files = sorted(base.glob("*.json"))
    file_infos = []
    scripts: list[dict] = []
    non_script_assets = []
    total_assets = 0
    for path in files:
        info = file_info(path)
        file_infos.append({"name": path.name, **info})
        data = load_json(path)
        assets = data.get("assets") or []
        total_assets += len(assets)
        for asset in assets:
            if asset.get("className") == "CBS_ScriptAsset":
                scripts.append({
                    "name": asset.get("name"),
                    "asset_path": asset.get("asset"),
                    "export_index": asset.get("exportIndex"),
                    "properties": asset.get("properties") or {},
                    "objects": asset.get("objects") or {},
                    "source_file": path.name,
                })
            else:
                non_script_assets.append({
                    "name": asset.get("name"),
                    "class_name": asset.get("className"),
                    "asset_path": asset.get("asset"),
                    "source_file": path.name,
                })

    cmd_counts = Counter()
    media_counts = Counter()
    prop_key_counts = Counter()
    media_links: list[dict] = []
    top_links: list[dict] = []
    for script in scripts:
        root_refs = []
        for ref in script["properties"].get("Commands") or []:
            if isinstance(ref, dict) and isinstance(ref.get("$ref"), str):
                root_refs.append(ref["$ref"].rsplit("/", 1)[-1])
        top_ids = set(root_refs)
        script["top_level_ids"] = top_ids
        script["top_level_order"] = {oid: idx for idx, oid in enumerate(root_refs)}
        for oid, obj in script["objects"].items():
            cls = obj.get("className") or ""
            if not cls.startswith("BCS_ChobiCommand_"):
                continue
            short = cls[len("BCS_ChobiCommand_"):]
            cmd_counts[short] += 1
            if short not in ALL_MEDIA:
                continue
            media_counts[short] += 1
            props = obj.get("properties") or {}
            if short in AUDIO_PLAY:
                for key in props:
                    prop_key_counts[f"{short}.{key}"] += 1
            link = {
                "script": script["name"],
                "export_index": int(oid),
                "class": short,
                "top_level": oid in top_ids,
                "top_level_order": script["top_level_order"].get(oid),
            }
            if short in AUDIO_PLAY:
                link["prop"] = "Sound"
                link["path"] = raw_asset_path(props.get("Sound"))
            elif short in ("PlayMovie", "PlayFullscreenMovie", "PlaySkillMovie", "PreloadMovie"):
                link["prop"] = "Movie"
                link["path"] = raw_asset_path(props.get("Movie"))
                if short == "PlaySkillMovie":
                    link["script_ref"] = raw_asset_path(props.get("Script"))
            elif short == "PlayStaffRoll":
                link["prop"] = "Data"
                link["path"] = raw_asset_path(props.get("Data"))
            elif short == "PlayFullscreenFlipbook":
                link["prop"] = "Flipbook"
                link["path"] = raw_asset_path(props.get("Flipbook"))
            elif short == "StopMovie":
                link["prop"] = None
                link["path"] = None
            # raw Loop/Name are needed to explain the p20 table metadata nuance
            if short == "PlaySE" and props.get("Loop") is True:
                link["raw_loop_true"] = True
            if short in AUDIO_PLAY and "Name" in props:
                link["raw_name"] = props.get("Name")
            media_links.append(link)
            if oid in top_ids:
                top_links.append(link)
            if short == "PlayFullscreenFlipbook" and link.get("script_ref") is not None:
                pass

    direct_audio = [l for l in top_links if l["class"] in AUDIO_PLAY]
    nested_audio = [l for l in media_links if l["class"] in AUDIO_PLAY and not l["top_level"]]
    summary = {
        "files": len(files),
        "file_infos": file_infos,
        "raw_assets": total_assets,
        "script_assets": len(scripts),
        "non_script_assets": non_script_assets,
        "script_asset_paths": sorted(s["asset_path"] for s in scripts if s["asset_path"]),
        "command_census_selected": {
            "PlaySE": cmd_counts["PlaySE"],
            "PlayBGM": cmd_counts["PlayBGM"],
            "StopSE": cmd_counts["StopSE"],
            "StopBGM": cmd_counts["StopBGM"],
            "SetBGMVolume": cmd_counts["SetBGMVolume"],
            **{k: cmd_counts[k] for k in ALL_MEDIA if k not in ("PlaySE", "PlayBGM")},
        },
        "audio_cue_counts": {
            "PlaySE_total": media_counts["PlaySE"],
            "PlayBGM_total": media_counts["PlayBGM"],
            "top_level_direct_total": len(direct_audio),
            "top_level_direct_PlaySE": sum(1 for l in direct_audio if l["class"] == "PlaySE"),
            "top_level_direct_PlayBGM": sum(1 for l in direct_audio if l["class"] == "PlayBGM"),
            "nested_or_branch_total": len(nested_audio),
            "nested_or_branch_PlaySE": sum(1 for l in nested_audio if l["class"] == "PlaySE"),
            "nested_or_branch_PlayBGM": sum(1 for l in nested_audio if l["class"] == "PlayBGM"),
        },
        "audio_raw_property_key_counts": dict(sorted(prop_key_counts.items())),
        "media_command_counts": dict(sorted(media_counts.items())),
    }
    return {"summary": summary, "scripts": scripts, "media_links": media_links, "top_links": top_links}


def resolve_cue_id(logical: str | None, assets: dict, cues: dict):
    if not logical:
        return None, None
    parts = [p for p in logical.split("/") if p]
    if len(parts) < 2:
        return None, None
    name = parts[-1]
    folder = parts[-2].lower()
    cand = f"{folder}/{name}"
    if cand in assets:
        return cand, str(assets[cand].get("cat") or folder)
    if name in cues:
        return name, str(cues[name].get("cat") or "se")
    return None, None


def recompute_p20_table(cand: Path, raw: dict) -> dict:
    table_path = cand / "analysis/parity/p20_av_cue_table.json"
    committed = load_json(table_path)
    manifest = load_json(cand / "data/audio/audio_cue_manifest.json")
    assets = manifest.get("assets") or {}
    cues = manifest.get("cues") or {}
    by_script: dict[str, list[dict]] = {}
    skipped = []
    for script in raw["scripts"]:
        for order, oid in enumerate(
            ref["$ref"].rsplit("/", 1)[-1]
            for ref in script["properties"].get("Commands") or []
            if isinstance(ref, dict) and isinstance(ref.get("$ref"), str)
        ):
            obj = script["objects"].get(oid)
            if not isinstance(obj, dict):
                continue
            cls = obj.get("className") or ""
            if cls not in ("BCS_ChobiCommand_PlaySE", "BCS_ChobiCommand_PlayBGM"):
                continue
            command = cls[len("BCS_ChobiCommand_"):]
            props = obj.get("properties") or {}
            logical = raw_asset_path(props.get("Sound"))
            asset_id, category = resolve_cue_id(logical, assets, cues)
            if not asset_id:
                skipped.append({"script": script["name"], "command": command, "sound": logical})
                continue
            entry = {
                "action": "play" if command == "PlayBGM" else "one_shot",
                "asset": logical,
                "category": category,
                "command": command,
                "cue": asset_id,
                "export_index": int(oid),
                "order": order,
            }
            if command == "PlayBGM":
                if "loop" in (assets.get(asset_id, {}).get("flags") or []):
                    entry["loop"] = True
                entry["channel"] = "bgm"
            else:
                # The recovered PlaySE defaults (exe ctor fields, verified by
                # verify_av_cues_exe.py) are Volume=1.0 and Loop=false; raw cooks
                # only serialize non-default properties.
                entry["volume"] = float(props.get("Volume", 1.0))
                entry["loop"] = bool(props.get("Loop", False))
                if props.get("Name"):
                    entry["name"] = str(props["Name"])
                entry["channel"] = category
            by_script.setdefault(script["name"], []).append(entry)
    scripts = {
        name: sorted(entries, key=lambda e: (e["order"], e["export_index"]))
        for name, entries in sorted(by_script.items())
    }
    counts = {
        "scripts": len(scripts),
        "entries": sum(len(v) for v in scripts.values()),
        "play_bgm": sum(1 for v in scripts.values() for e in v if e["command"] == "PlayBGM"),
        "play_se": sum(1 for v in scripts.values() for e in v if e["command"] == "PlaySE"),
    }
    diffs = []
    if scripts != committed.get("scripts"):
        diffs.extend(deep_diff(committed.get("scripts"), scripts, "/scripts", [], limit=30))
    if counts != committed.get("counts"):
        diffs.append({"path": "/counts", "left": committed.get("counts"), "right": counts})
    selection = committed.get("selection") or {}
    recomputed_selection = {
        "branch_trail": ["CBS_ScriptAsset/Commands"],
        "commands": ["PlaySE", "PlayBGM"],
        "skipped_unresolved": skipped,
    }
    for key, val in recomputed_selection.items():
        if selection.get(key) != val:
            diffs.append({"path": f"/selection/{key}", "left": selection.get(key), "right": val})
    manifest_info = file_info(cand / "data/audio/audio_cue_manifest.json")
    table_info = file_info(table_path)
    source = committed.get("source") or {}
    return {
        "verdict": "PASS" if not diffs else "MISMATCH",
        "raw_recompute_rule": "raw CBS_ScriptAsset Commands refs in order; direct PlaySE/PlayBGM only; "
        "PlaySE defaults Volume=1.0/Loop=false from exe ctor fields; PlayBGM loop from manifest asset flags",
        "committed_table": {"file": "analysis/parity/p20_av_cue_table.json", **table_info},
        "committed_source": {
            "source_exe_sha256": source.get("source_exe_sha256"),
            "cue_manifest_sha256": source.get("cue_manifest_sha256"),
            "recovery_generator_version": source.get("recovery_generator_version"),
        },
        "cue_manifest_sha256_actual": manifest_info["sha256"],
        "recomputed_scripts_sha256": sha256_bytes((canon(scripts) + "\n").encode("utf-8")),
        "committed_scripts_sha256": sha256_bytes((canon(committed.get("scripts")) + "\n").encode("utf-8")),
        "recomputed_counts": counts,
        "committed_counts": committed.get("counts"),
        "skipped_unresolved": skipped,
        "diff_count": len(diffs),
        "diff_samples": diffs[:12],
        "scripts": scripts,
    }


# ---------------------------------------------------------------------------
# Trace parsing and cue projection
# ---------------------------------------------------------------------------

def parse_trace(path: Path) -> dict:
    raw = path.read_bytes()
    lines = [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]
    header = next((x for x in lines if x.get("type") == "header"), {})
    summary = next((x for x in reversed(lines) if x.get("type") == "summary"), {})
    type_counts = Counter(x.get("type") for x in lines if x.get("type") not in ("header", "summary"))
    dispatches = []
    for x in lines:
        if x.get("type") == "event" and x.get("name") == "script":
            detail = str(x.get("detail") or "")
            dispatches.append({
                "tick": x.get("tick"),
                "script": detail.split()[0] if detail else "",
                "detail": detail,
            })
    audio = [x for x in lines if x.get("type") == "audio"]
    video = [x for x in lines if x.get("type") == "video"]
    saves = [x for x in lines if x.get("type") == "save"]
    return {
        "info": {"bytes": len(raw), "sha256": sha256_bytes(raw), "lines": len(lines)},
        "header": header,
        "summary": summary,
        "type_counts": dict(sorted(type_counts.items())),
        "dispatches": dispatches,
        "audio": audio,
        "video": video,
        "saves": saves,
        "records": lines,
    }


def audio_key(rec: dict):
    vol = rec.get("volume")
    return (
        rec.get("tick"),
        rec.get("action"),
        rec.get("cue"),
        rec.get("channel"),
        bool(rec.get("loop")),
        None if vol is None else float(vol),
    )


def project_trace_audio(trace: dict, table_scripts: dict) -> dict:
    expected = []
    covered = []
    for dispatch in trace["dispatches"]:
        script = dispatch["script"]
        entries = table_scripts.get(script)
        if not entries:
            continue
        covered.append({"tick": dispatch["tick"], "script": script, "entries": len(entries)})
        for entry in entries:
            rec = {
                "tick": dispatch["tick"],
                "action": entry["action"],
                "cue": entry["cue"],
                "channel": entry["channel"],
                "loop": entry["loop"],
            }
            if "volume" in entry:
                rec["volume"] = entry["volume"]
            expected.append(rec)
    expected_keys = [audio_key(r) for r in expected]
    actual_keys = [audio_key(r) for r in trace["audio"]]
    diff = []
    for idx, (e, a) in enumerate(zip(expected_keys, actual_keys)):
        if e != a:
            diff.append({"index": idx, "expected": expected[idx], "actual": trace["audio"][idx]})
    if len(expected_keys) != len(actual_keys):
        diff.append({"length": {"expected": len(expected_keys), "actual": len(actual_keys)}})
    covered_scripts = sorted({c["script"] for c in covered})
    distinct_dispatched = sorted({d["script"] for d in trace["dispatches"]})
    return {
        "verdict": "PASS" if not diff else "MISMATCH",
        "dispatches": len(trace["dispatches"]),
        "distinct_dispatched_scripts": len(distinct_dispatched),
        "covered_table_scripts": covered_scripts,
        "covered_entries": len(expected),
        "actual_audio_records": len(trace["audio"]),
        "actual_bgm_play_records": sum(1 for r in trace["audio"] if r.get("action") == "play"),
        "actual_one_shot_records": sum(1 for r in trace["audio"] if r.get("action") == "one_shot"),
        "projection_matches_actual": not diff,
        "expected_audio_records": expected,
        "diff_samples": diff[:10],
        "dispatched_no_table_scripts": sorted(set(distinct_dispatched) - set(table_scripts)),
    }


def story_bundle_links(raw: dict, cand: Path) -> dict:
    sb = load_json(cand / "analysis/gameplay/story_bundle.json")
    raw_links = []
    for link in raw["media_links"]:
        short = link["class"]
        if link.get("path"):
            prop = link["prop"]
            raw_links.append({
                "script": link["script"],
                "export_index": link["export_index"],
                "class": short,
                "prop": prop,
                "path": normalize_duplicate_suffix(link["path"]),
            })
        if short == "PlaySkillMovie" and link.get("script_ref"):
            raw_links.append({
                "script": link["script"],
                "export_index": link["export_index"],
                "class": short,
                "prop": "Script",
                "path": normalize_duplicate_suffix(link["script_ref"]),
            })
    sb_links = []
    sb_names = set()
    for asset in sb.get("assets") or []:
        name = asset.get("basename")
        sb_names.add(name)
        for exp in asset.get("exports") or []:
            cls = exp.get("class_name") or ""
            if not cls.startswith("BCS_ChobiCommand_"):
                continue
            short = cls[len("BCS_ChobiCommand_"):]
            if short not in ALL_MEDIA:
                continue
            props_list = exp.get("properties") or []
            wanted = []
            if short in AUDIO_PLAY:
                wanted = [("Sound", "Sound")]
            elif short in ("PlayMovie", "PlayFullscreenMovie", "PreloadMovie"):
                wanted = [("Movie", "Movie")]
            elif short == "PlaySkillMovie":
                wanted = [("Movie", "Movie"), ("Script", "Script")]
            elif short == "PlayStaffRoll":
                wanted = [("Data", "Data")]
            elif short == "PlayFullscreenFlipbook":
                wanted = [("Flipbook", "Flipbook")]
            prop_map = {p.get("name"): p.get("value") for p in props_list if isinstance(p, dict)}
            for src_key, out_key in wanted:
                val = prop_map.get(src_key)
                if val is None:
                    continue
                path = None
                if isinstance(val, dict):
                    inst = val.get("instanced_struct") or {}
                    iprops = inst.get("properties") or {}
                    if isinstance(iprops.get("Path"), str):
                        path = iprops["Path"]
                    elif isinstance(val.get("Path"), str):
                        path = val["Path"]
                if path:
                    sb_links.append({
                        "script": name,
                        "export_index": exp.get("export_index"),
                        "class": short,
                        "prop": out_key,
                        "path": normalize_duplicate_suffix(path),
                    })

    def key(link):
        return (link["script"], link["export_index"], link["class"], link["prop"], link["path"])

    raw_sorted = sorted(raw_links, key=key)
    sb_sorted = sorted(sb_links, key=key)
    raw_set = {key(x) for x in raw_sorted}
    sb_set = {key(x) for x in sb_sorted}
    only_raw = sorted(raw_set - sb_set)
    only_sb = sorted(sb_set - raw_set)
    raw_class_counts = Counter(x["class"] for x in raw_sorted)
    sb_class_counts = Counter(x["class"] for x in sb_sorted)
    raw_names = {s["name"] for s in raw["scripts"]}
    return {
        "verdict": "PASS" if not only_raw and not only_sb and raw_names == sb_names else "MISMATCH",
        "story_bundle_file": file_info(cand / "analysis/gameplay/story_bundle.json"),
        "raw_script_names": len(raw_names),
        "story_bundle_asset_names": len(sb_names),
        "missing_from_story_bundle": sorted(raw_names - sb_names),
        "extra_in_story_bundle": sorted(sb_names - raw_names),
        "raw_media_links": len(raw_sorted),
        "story_bundle_media_links": len(sb_sorted),
        "raw_link_counts_by_class": dict(sorted(raw_class_counts.items())),
        "story_link_counts_by_class": dict(sorted(sb_class_counts.items())),
        "only_in_raw_count": len(only_raw),
        "only_in_story_bundle_count": len(only_sb),
        "only_in_raw_samples": [list(x) for x in only_raw[:10]],
        "only_in_story_bundle_samples": [list(x) for x in only_sb[:10]],
    }


def verify_audio_assets(cand: Path, pkg: Path, table: dict, raw: dict) -> dict:
    manifest_path = cand / "data/audio/audio_cue_manifest.json"
    manifest = load_json(manifest_path)
    cfg = load_json(cand / "data/config/audio_cues.json")
    frag = load_json(cand / "analysis/audio/audio_fragment.json")
    pkg_catalog_path = pkg / "data/audio/audio_catalog.json"
    catalog = load_json(pkg_catalog_path)
    pkg_manifest_path = pkg / "assets/manifest.json"
    pkg_manifest = load_json(pkg_manifest_path)
    analysis_cues = load_json(cand / "analysis/audio/audio_cues.json")

    man_assets = manifest.get("assets") or {}
    man_cues = manifest.get("cues") or {}
    cfg_assets = cfg.get("assets") or {}
    cfg_cues = cfg.get("cues") or {}
    frag_by_id = {}
    frag_bad_note = []
    for entry in frag.get("entries") or []:
        note = entry.get("note") or ""
        if "asset_id=" in note:
            aid = note.split("asset_id=", 1)[1].strip()
            if aid in frag_by_id:
                frag_bad_note.append(aid)
            frag_by_id[aid] = entry
        else:
            frag_bad_note.append(note[:80])
    cat_by_id = {e["asset_id"]: e for e in catalog.get("entries") or []}
    pkg_audio_entries = [e for e in pkg_manifest.get("entries") or [] if e.get("type") == "audio"]
    pkg_audio_by_path = {e["path"]: e for e in pkg_audio_entries}
    packs_by_id = {p["id"]: p for p in pkg_manifest.get("packs") or []}

    table_scripts = table["scripts"]
    entries_all = [(s, e) for s, es in table_scripts.items() for e in es]
    distinct_cues = sorted({e["cue"] for _, e in entries_all})
    cue_targets = []
    missing_cues = []
    wave_assets = set()
    for cue in distinct_cues:
        if cue in man_assets:
            cue_targets.append({"cue": cue, "kind": "asset", "category": man_assets[cue].get("cat"), "wave_assets": [cue]})
            wave_assets.add(cue)
        elif cue in man_cues:
            variants = [v for v in man_cues[cue].get("variants") or [] if isinstance(v, str)]
            cue_targets.append({
                "cue": cue,
                "kind": "sound_cue",
                "category": man_cues[cue].get("cat"),
                "mode": man_cues[cue].get("mode"),
                "wave_assets": variants,
            })
            wave_assets.update(variants)
        else:
            missing_cues.append(cue)
    wave_assets = sorted(wave_assets)

    # Every table cue's wave assets must be in every audio layer.
    target_checks = []
    target_missing = []
    for aid in wave_assets:
        cat = cat_by_id.get(aid)
        cfg_asset = cfg_assets.get(aid)
        pkg_e = pkg_audio_by_path.get(cat["registry_path"]) if cat else None
        ok = bool(aid in man_assets and cat and cfg_asset and pkg_e)
        if not ok:
            target_missing.append({
                "asset_id": aid,
                "manifest": aid in man_assets,
                "catalog": bool(cat),
                "config": bool(cfg_asset),
                "pkg_audio_manifest": bool(pkg_e),
            })
        target_checks.append({
            "asset_id": aid,
            "registry_path": cat.get("registry_path") if cat else None,
            "sha256": cat.get("sha256") if cat else None,
            "raw_size": cat.get("raw_size") if cat else None,
            "priority": cat.get("priority") if cat else None,
            "ok": ok,
        })

    # Full catalog <-> fragment <-> manifest <-> config <-> PKG asset manifest.
    frag_sha_mismatch = 0
    frag_field_mismatches = []
    for aid, cat in cat_by_id.items():
        f = frag_by_id.get(aid)
        if not f:
            frag_field_mismatches.append({"asset_id": aid, "issue": "missing_fragment"})
            continue
        checks = {
            "path": (f.get("path"), cat.get("registry_path")),
            "sha256": (f.get("sha256"), cat.get("sha256")),
            "raw_size": (f.get("raw_size"), cat.get("raw_size")),
            "residency": (f.get("residency"), cat.get("residency")),
            "priority": (f.get("priority"), cat.get("priority")),
            "format": (f.get("format"), cat.get("format")),
            "codec": (f.get("codec"), cat.get("codec")),
            "meta": (f.get("meta"), cat.get("meta")),
        }
        bad = {k: {"fragment": v[0], "catalog": v[1]} for k, v in checks.items() if v[0] != v[1]}
        if bad:
            if "sha256" in bad:
                frag_sha_mismatch += 1
            if len(frag_field_mismatches) < 20:
                frag_field_mismatches.append({"asset_id": aid, "diffs": bad})
    meta_mismatches = []
    pkg_catalog_field_mismatches = []
    for aid, cat in cat_by_id.items():
        pkg_e = pkg_audio_by_path.get(cat.get("registry_path"))
        if not pkg_e:
            pkg_catalog_field_mismatches.append({"asset_id": aid, "issue": "missing_pkg_audio_entry"})
            continue
        check_pairs = {
            "sha256": (pkg_e.get("sha256"), cat.get("sha256")),
            "size": (pkg_e.get("size"), cat.get("raw_size")),
            "raw_size": (pkg_e.get("raw_size"), cat.get("raw_size")),
            "format": (pkg_e.get("format"), cat.get("format")),
            "codec": (pkg_e.get("codec"), cat.get("codec")),
            "residency": (pkg_e.get("residency"), cat.get("residency")),
            "priority": (pkg_e.get("priority"), cat.get("priority")),
        }
        bad = {k: {"pkg_manifest": v[0], "catalog": v[1]} for k, v in check_pairs.items() if v[0] != v[1]}
        if bad:
            pkg_catalog_field_mismatches.append({"asset_id": aid, "diffs": bad})
        pm = pkg_e.get("meta") or {}
        cm = cat.get("meta") or {}
        if pm != cm:
            keys = sorted(set(pm) | set(cm))
            differing = {k: {"catalog": cm.get(k), "pkg_manifest": pm.get(k)} for k in keys if cm.get(k) != pm.get(k)}
            meta_mismatches.append({"asset_id": aid, "differing_keys": differing})

    manifest_cfg_mismatches = []
    for aid, man_asset in man_assets.items():
        cfg_asset = cfg_assets.get(aid)
        if not cfg_asset:
            manifest_cfg_mismatches.append({"asset_id": aid, "issue": "missing_config_asset"})
            continue
        for key in ("cat", "fam", "prio", "conf"):
            if man_asset.get(key) != cfg_asset.get(key):
                manifest_cfg_mismatches.append({
                    "asset_id": aid, "key": key,
                    "manifest": man_asset.get(key), "config": cfg_asset.get(key),
                })
    cue_key_mismatch = []
    cue_cfg_mismatch = []
    for cue, val in man_cues.items():
        if cue not in cfg_cues:
            cue_key_mismatch.append(cue)
        elif cfg_cues[cue] != val:
            cue_cfg_mismatch.append(cue)
    cue_cfg_extra = sorted(set(cfg_cues) - set(man_cues))

    # PKG packs and all 890 pack slices.
    used_pack_ids = sorted({e.get("pack") for e in pkg_audio_entries if e.get("pack")})
    pack_checks = []
    for pack_id in used_pack_ids:
        pack = packs_by_id.get(pack_id)
        if not pack:
            pack_checks.append({"id": pack_id, "issue": "missing_pack_record"})
            continue
        pack_path = pkg / "assets" / pack["path"]
        if not pack_path.exists():
            pack_checks.append({"id": pack_id, "path": pack["path"], "issue": "missing_file"})
            continue
        info = file_info(pack_path)
        pack_checks.append({
            "id": pack_id,
            "path": pack["path"],
            "bytes": info["bytes"],
            "sha256": info["sha256"],
            "manifest_bytes": pack.get("bytes"),
            "manifest_sha256": pack.get("sha256"),
            "matches_manifest": info["bytes"] == pack.get("bytes") and info["sha256"] == pack.get("sha256"),
        })

    slice_checked = 0
    slice_bytes = 0
    slice_failures = []
    slice_fail_by_asset = {}
    # group slice checks by pack for sequential-ish reads; still simple per-entry read.
    for aid, cat in sorted(cat_by_id.items()):
        pkg_e = pkg_audio_by_path.get(cat.get("registry_path"))
        if not pkg_e:
            continue
        pack_id = pkg_e.get("pack")
        pack = packs_by_id.get(pack_id)
        if not pack:
            slice_failures.append({"asset_id": aid, "issue": "unknown_pack", "pack": pack_id})
            slice_fail_by_asset[aid] = "unknown_pack"
            continue
        pack_path = pkg / "assets" / pack["path"]
        offset = int(pkg_e.get("offset", 0))
        size = int(pkg_e.get("size", 0))
        try:
            with pack_path.open("rb") as fh:
                fh.seek(offset)
                data = fh.read(size)
        except OSError as exc:
            slice_failures.append({"asset_id": aid, "issue": f"read_error:{exc}"})
            slice_fail_by_asset[aid] = "read_error"
            continue
        slice_checked += 1
        slice_bytes += len(data)
        digest = sha256_bytes(data)
        if len(data) != size or digest != cat.get("sha256") or digest != pkg_e.get("sha256"):
            issue = {
                "asset_id": aid,
                "expected_size": size,
                "read_size": len(data),
                "expected_sha256": cat.get("sha256"),
                "actual_sha256": digest,
            }
            slice_fail_by_asset[aid] = "hash_or_size_mismatch"
            if len(slice_failures) < 20:
                slice_failures.append(issue)

    table_wave_slice_failures = [aid for aid in wave_assets if aid in slice_fail_by_asset]
    table_wave_meta_mismatches = [m for m in meta_mismatches if m["asset_id"] in set(wave_assets)]
    table_entries_raw_loop_true = [
        {"script": s, "export_index": e.get("export_index"), "cue": e["cue"], "cue_loop": e.get("loop")}
        for s, e in entries_all if e.get("loop") is True
    ]
    raw_loop_true = [
        {"script": l["script"], "export_index": l["export_index"], "path": l["path"], "class": l["class"]}
        for l in raw["media_links"] if l.get("raw_loop_true")
    ]
    sound_cues = analysis_cues.get("sound_cues") or []
    sound_cue_names = sorted(sc.get("cue") for sc in sound_cues if isinstance(sc, dict))
    sound_cues_in_manifest = [n for n in sound_cue_names if n in man_cues]

    link_ok = (
        not missing_cues
        and not target_missing
        and not frag_field_mismatches
        and not pkg_catalog_field_mismatches
        and not manifest_cfg_mismatches
        and not cue_key_mismatch
        and not cue_cfg_mismatch
        and not slice_failures
        and all(not p.get("issue") and p.get("matches_manifest", False) for p in pack_checks)
    )
    metadata_ok = not meta_mismatches
    return {
        "verdict": "PASS" if link_ok else "MISMATCH",
        "metadata_verdict": "PASS" if metadata_ok else "MISMATCH",
        "inputs": {
            "cue_manifest": {"path": "data/audio/audio_cue_manifest.json", **file_info(manifest_path)},
            "config_audio_cues": {"path": "data/config/audio_cues.json", **file_info(cand / "data/config/audio_cues.json")},
            "audio_fragment": {"path": "analysis/audio/audio_fragment.json", **file_info(cand / "analysis/audio/audio_fragment.json")},
            "pkg_audio_catalog": {"path": "data/audio/audio_catalog.json", **file_info(pkg_catalog_path)},
            "pkg_assets_manifest": {"path": "assets/manifest.json", **file_info(pkg_manifest_path)},
        },
        "manifest_equals_pkg_manifest": file_info(manifest_path)["sha256"] == file_info(pkg / "data/audio/audio_cue_manifest.json")["sha256"]
        if (pkg / "data/audio/audio_cue_manifest.json").exists() else None,
        "counts": {
            "manifest_assets": len(man_assets),
            "config_assets": len(cfg_assets),
            "fragment_entries": len(frag_by_id),
            "catalog_entries": len(cat_by_id),
            "pkg_audio_entries": len(pkg_audio_entries),
            "manifest_cues": len(man_cues),
            "config_cues": len(cfg_cues),
            "table_scripts": len(table_scripts),
            "table_entries": len(entries_all),
            "distinct_table_cue_targets": len(distinct_cues),
            "table_cue_targets_asset": sum(1 for c in cue_targets if c["kind"] == "asset"),
            "table_cue_targets_sound_cue": sum(1 for c in cue_targets if c["kind"] == "sound_cue"),
            "distinct_table_wave_assets": len(wave_assets),
        },
        "table_cue_targets": cue_targets,
        "missing_cues": missing_cues,
        "table_wave_asset_checks": target_checks,
        "table_wave_missing": target_missing,
        "fragment_note_bad": frag_bad_note[:10],
        "fragment_field_mismatch_count": len(frag_field_mismatches),
        "fragment_field_mismatch_samples": frag_field_mismatches[:10],
        "pkg_catalog_field_mismatch_count": len(pkg_catalog_field_mismatches),
        "pkg_catalog_field_mismatch_samples": pkg_catalog_field_mismatches[:10],
        "config_vs_manifest_asset_mismatch_count": len(manifest_cfg_mismatches),
        "config_vs_manifest_asset_mismatch_samples": manifest_cfg_mismatches[:10],
        "cue_key_missing_in_config": cue_key_mismatch[:20],
        "cue_config_mismatch_count": len(cue_cfg_mismatch),
        "cue_config_mismatch_samples": cue_cfg_mismatch[:10],
        "cue_config_extra": cue_cfg_extra[:20],
        "table_scripts_in_manifest_cues": sum(1 for s in table_scripts if s in man_cues),
        "analysis_sound_cues": sound_cue_names,
        "analysis_sound_cues_present_in_manifest": sound_cues_in_manifest,
        "metadata_mismatch_count": len(meta_mismatches),
        "metadata_mismatches": meta_mismatches,
        "metadata_mismatches_on_table_wave_assets": table_wave_meta_mismatches,
        "table_entries_with_loop_true": table_entries_raw_loop_true,
        "raw_playse_loop_true_properties": raw_loop_true,
        "pack_checks": pack_checks,
        "pack_slices_checked": slice_checked,
        "pack_slice_bytes": slice_bytes,
        "pack_slice_failure_count": len(slice_fail_by_asset),
        "pack_slice_failure_samples": slice_failures,
        "table_wave_slice_failures": table_wave_slice_failures,
    }


def dispatch_coverage(raw: dict, table: dict, trace: dict) -> dict:
    raw_by_name = {s["name"]: s for s in raw["scripts"]}
    table_scripts = table["scripts"]
    dispatched = sorted({d["script"] for d in trace["dispatches"]})
    rows = []
    for name in dispatched:
        script = raw_by_name.get(name)
        if not script:
            rows.append({"script": name, "raw_asset": False, "table_entries": len(table_scripts.get(name, []))})
            continue
        top_ids = script["top_level_ids"]
        direct_audio = []
        nested_audio = []
        # raw_scripts store objects; recount from class directly here
        for oid, obj in script["objects"].items():
            cls = obj.get("className") or ""
            if cls in ("BCS_ChobiCommand_PlaySE", "BCS_ChobiCommand_PlayBGM"):
                item = {
                    "export_index": int(oid),
                    "class": cls[len("BCS_ChobiCommand_"):],
                    "top_level": oid in top_ids,
                }
                (direct_audio if item["top_level"] else nested_audio).append(item)
        rows.append({
            "script": name,
            "raw_asset": True,
            "raw_direct_top_level_audio_objects": len(direct_audio),
            "raw_nested_audio_objects": len(nested_audio),
            "table_entries": len(table_scripts.get(name, [])),
        })
    no_table = [r for r in rows if r["table_entries"] == 0]
    no_table_with_direct = [r for r in no_table if r.get("raw_direct_top_level_audio_objects", 0) > 0]
    return {
        "verdict": "PASS" if not no_table_with_direct else "MISMATCH",
        "distinct_dispatched_scripts": len(dispatched),
        "table_covered_scripts": sum(1 for r in rows if r["table_entries"] > 0),
        "no_table_scripts": len(no_table),
        "no_table_scripts_with_raw_direct_audio": len(no_table_with_direct),
        "rows": rows,
    }


def _video_ref_set(video: dict) -> set[str]:
    refs = set(video.get("referenced_by") or [])
    for detail in video.get("reference_details") or []:
        if isinstance(detail, dict) and isinstance(detail.get("package"), str):
            refs.add(detail["package"])
    return refs


def verify_video_media(cand: Path, pkg: Path, raw: dict) -> tuple[dict, dict]:
    vi_path = cand / "analysis/video/video_inventory.json"
    vi = load_json(vi_path)
    videos = vi.get("movies") or []
    inv_by_pkg = {m["movie_package_path"]: m for m in videos if m.get("movie_package_path")}
    inv_by_name = {m["name"]: m for m in videos if m.get("name")}
    comic_path = cand / "analysis/gameplay/extracted/ui/comic_movies.json"
    comic_data = load_json(comic_path)
    comic_by_asset = {a["asset"]: a for a in comic_data.get("assets") or []}
    comic_by_name = {a["name"]: a for a in comic_data.get("assets") or []}
    staff_path = cand / "analysis/gameplay/extracted/ui/staff_rolls.json"
    staff_data = load_json(staff_path)
    staff_by_asset = {a["asset"]: a for a in staff_data.get("assets") or []}
    staff_by_name = {a["name"]: a for a in staff_data.get("assets") or []}

    cand_man_path = cand / "analysis/video/prepared_movies_manifest.json"
    pkg_man_rel = "movies/prepared_movies_manifest.json"
    pkg_man_path = pkg / pkg_man_rel
    cand_man = load_json(cand_man_path)
    pkg_man = load_json(pkg_man_path)
    assets_man_path = pkg / "assets/manifest.json"
    assets_man = load_json(assets_man_path)
    pkg_manifest_alias_infos = {}
    for rel in ("movies/prepared_movies_manifest.json", "analysis/video/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json"):
        p = pkg / rel
        pkg_manifest_alias_infos[rel] = file_info(p) if p.exists() else {"missing": True}
    alias_shas = {v.get("sha256") for v in pkg_manifest_alias_infos.values()}
    alias_equal = len(alias_shas) == 1 and all(not v.get("missing") for v in pkg_manifest_alias_infos.values())
    for rel in ("analysis/video/prepared_movies_manifest.json", "assets/prepared_movies_manifest.json"):
        p = pkg / rel
        if p.exists():
            try:
                if load_json(p) != pkg_man:
                    alias_equal = False
            except Exception:
                alias_equal = False

    cand_videos = {v.get("filename"): v for v in cand_man.get("videos") or []}
    pkg_videos = {v.get("filename"): v for v in pkg_man.get("videos") or []}
    mapping_fields = ("index", "filename", "category", "source_relpath", "output_relpath", "app0_path")
    mapping_diffs = []
    input_diffs = []
    output_diffs = []
    output_diff_details = []
    for fn in sorted(set(cand_videos) | set(pkg_videos)):
        cv = cand_videos.get(fn)
        pv = pkg_videos.get(fn)
        if not cv or not pv:
            mapping_diffs.append({"filename": fn, "missing": "candidate" if not cv else "pkg"})
            continue
        for key in mapping_fields:
            if cv.get(key) != pv.get(key):
                mapping_diffs.append({"filename": fn, "field": key, "candidate": cv.get(key), "pkg": pv.get(key)})
        if cv.get("input") != pv.get("input"):
            input_diffs.append(fn)
        if cv.get("output", {}).get("sha256") != pv.get("output", {}).get("sha256"):
            output_diffs.append(fn)
            if len(output_diff_details) < 25:
                output_diff_details.append({
                    "filename": fn,
                    "candidate_action": cv.get("action"),
                    "pkg_action": pv.get("action"),
                    "candidate_sha256": cv.get("output", {}).get("sha256"),
                    "pkg_sha256": pv.get("output", {}).get("sha256"),
                    "candidate_bytes": cv.get("output", {}).get("bytes"),
                    "pkg_bytes": pv.get("output", {}).get("bytes"),
                    "candidate_resolution": f"{cv.get('output', {}).get('width')}x{cv.get('output', {}).get('height')}",
                    "pkg_resolution": f"{pv.get('output', {}).get('width')}x{pv.get('output', {}).get('height')}",
                })

    def pack_digest(man: dict) -> str:
        lines = ""
        for v in sorted(man.get("videos") or [], key=lambda x: x.get("index", 0)):
            out = v.get("output") or {}
            lines += f"{v.get('index')}\t{v.get('action')}\t{(v.get('input') or {}).get('sha256')}\t{out.get('sha256')}\t{out.get('bytes')}\n"
        return sha256_bytes(lines.encode("ascii"))

    cand_digest = pack_digest(cand_man)
    pkg_digest = pack_digest(pkg_man)
    cand_reported_digest = (cand_man.get("summary") or {}).get("pack_digest_sha256")
    pkg_reported_digest = (pkg_man.get("summary") or {}).get("pack_digest_sha256")

    # Verify every PKG mp4 in both /app0/movies and /app0/assets/video.
    pkg_file_map = {}
    pkg_movies_ok = 0
    pkg_assets_video_ok = 0
    pkg_file_failures = []
    for v in pkg_man.get("videos") or []:
        fn = v["filename"]
        out = v.get("output") or {}
        base = Path(v["output_relpath"]).name
        movie_p = pkg / v["output_relpath"]
        asset_p = pkg / "assets/video" / base
        info_m = file_info(movie_p) if movie_p.exists() else {"missing": True}
        info_a = file_info(asset_p) if asset_p.exists() else {"missing": True}
        ok_m = not info_m.get("missing") and info_m["bytes"] == out.get("bytes") and info_m["sha256"] == out.get("sha256")
        ok_a = not info_a.get("missing") and info_a["bytes"] == out.get("bytes") and info_a["sha256"] == out.get("sha256")
        if ok_m:
            pkg_movies_ok += 1
        if ok_a:
            pkg_assets_video_ok += 1
        if not (ok_m and ok_a) and len(pkg_file_failures) < 20:
            pkg_file_failures.append({"filename": fn, "movie": info_m, "assets_video": info_a, "output": {"bytes": out.get("bytes"), "sha256": out.get("sha256")}})
        pkg_file_map[fn] = {
            "movie": info_m,
            "assets_video": info_a,
            "ok_movie": ok_m,
            "ok_assets_video": ok_a,
            "output": out,
            "output_relpath": v["output_relpath"],
        }

    # Verify PKG assets/manifest.json video entries against the PKG prepared manifest.
    pkg_video_entries = {Path(e.get("path", "")).name: e for e in assets_man.get("entries") or [] if e.get("type") == "video"}
    assets_manifest_video_ok = 0
    assets_manifest_video_mismatches = []

    def parse_fps(value):
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str) and "/" in value:
            a, b = value.split("/", 1)
            return float(a) / float(b) if float(b) else None
        try:
            return float(value)
        except Exception:
            return None

    for v in pkg_man.get("videos") or []:
        fn = v["filename"]
        base = Path(v["output_relpath"]).name
        out = v.get("output") or {}
        e = pkg_video_entries.get(base)
        if not e:
            assets_manifest_video_mismatches.append({"filename": fn, "issue": "missing_assets_manifest_entry"})
            continue
        meta = e.get("meta") or {}
        checks = {
            "sha256": e.get("sha256") == out.get("sha256"),
            "size": e.get("size") == out.get("bytes"),
            "raw_size": e.get("raw_size") == out.get("bytes"),
            "width": meta.get("width") == out.get("width"),
            "height": meta.get("height") == out.get("height"),
            "has_audio": meta.get("has_audio") == out.get("has_audio"),
            "video_codec": meta.get("video_codec") == out.get("video_codec"),
            "audio_codec": (meta.get("audio_codec") == out.get("audio_codec")) if out.get("has_audio") else True,
            "fps": abs((meta.get("fps") or 0) - (parse_fps(out.get("fps")) or 0)) < 0.001,
            "duration_ms": meta.get("duration_ms") == round((out.get("duration") or 0) * 1000),
        }
        bad = {k: {"meta_or_entry": {"sha256": e.get("sha256"), "size": e.get("size"), "meta": meta}.get(k, meta.get(k)), "output": out.get(k)} for k, ok in checks.items() if not ok}
        if bad:
            if len(assets_manifest_video_mismatches) < 20:
                assets_manifest_video_mismatches.append({"filename": fn, "bad": bad})
        else:
            assets_manifest_video_ok += 1

    # Resolve raw script movie/staff/flipbook commands against real data.
    raw_scripts_by_name = {s["name"]: s for s in raw["scripts"]}
    raw_script_paths = {s["name"]: s["asset_path"] for s in raw["scripts"] if s.get("asset_path")}
    movie_links = []
    unresolved_movie_links = []
    staff_commands = []
    flipbook_commands = []
    stop_movie_count = 0
    skill_script_targets = []

    sorted_links = sorted(raw["media_links"], key=lambda l: (l["script"], l["export_index"], l["class"]))
    for link in sorted_links:
        short = link["class"]
        if short == "StopMovie":
            stop_movie_count += 1
            continue
        if short == "PlayFullscreenFlipbook":
            ref = link.get("path")
            flipbook_commands.append({
                "script": link["script"], "export_index": link["export_index"],
                "ref": ref, "in_video_inventory": ref in inv_by_pkg,
                "is_video_asset": ref in inv_by_pkg,
            })
            continue
        if short == "PlayStaffRoll":
            ref = link.get("path")
            sa = staff_by_asset.get(ref)
            rows_table = None
            if sa:
                rows_table = (sa.get("properties") or {}).get("RowsTable", {}).get("asset")
            staff_commands.append({
                "script": link["script"], "export_index": link["export_index"],
                "ref": ref, "staff_name": sa.get("name") if sa else None,
                "in_staff_rolls": bool(sa), "rows_table": rows_table,
                "has_movie_video_link": bool(sa and ("/Movie/" in json.dumps(sa) or ".mp4" in json.dumps(sa))),
            })
            continue
        if short not in MOVIE_PLAY:
            continue
        ref = link.get("path")
        record = {
            "script": link["script"], "export_index": link["export_index"],
            "class": short, "top_level": link["top_level"], "ref": ref,
        }
        if short == "PlaySkillMovie" and link.get("script_ref"):
            sref = link["script_ref"]
            target_name = sref.rsplit("/", 1)[-1]
            target = {
                "command_script": link["script"], "export_index": link["export_index"],
                "ref": sref, "target_name": target_name,
                "in_raw_scripts": target_name in raw_scripts_by_name,
            }
            skill_script_targets.append(target)
        if ref in inv_by_pkg:
            video = inv_by_pkg[ref]
            record.update({
                "resolution": "direct_movie_asset",
                "video_name": video["name"],
                "category": video.get("category"),
                "movie_package_path": video.get("movie_package_path"),
            })
            expected_ref_pkg = None
            if link["script"] in raw_script_paths:
                expected_ref_pkg = raw_script_paths[link["script"]].removeprefix("/Game/") + ".uasset"
            refs = _video_ref_set(video)
            record["inventory_referrer_expected"] = expected_ref_pkg
            record["inventory_referrer_present"] = bool(expected_ref_pkg and expected_ref_pkg in refs)
        elif ref in comic_by_asset:
            comic = comic_by_asset[ref]
            media = (((comic.get("properties") or {}).get("FamAnimationData") or {}).get("MediaSource") or {}).get("asset")
            video = inv_by_pkg.get(media) if isinstance(media, str) else None
            record.update({
                "resolution": "comic_movie_chain",
                "comic_name": comic.get("name"),
                "comic_media_asset": media,
                "video_name": video.get("name") if video else None,
                "category": video.get("category") if video else None,
            })
            expected_ref_pkg = ref.removeprefix("/Game/") + ".uasset"
            refs = _video_ref_set(video) if video else set()
            record["inventory_referrer_expected"] = expected_ref_pkg
            record["inventory_referrer_present"] = bool(expected_ref_pkg in refs)
        else:
            record["resolution"] = "unresolved"
            record["video_name"] = None
            unresolved_movie_links.append(record)
            movie_links.append(record)
            continue
        if not record.get("video_name"):
            record["resolution"] += "_target_missing_in_video_inventory"
            unresolved_movie_links.append(record)
            movie_links.append(record)
            continue
        vname = record["video_name"]
        video = inv_by_name.get(vname, {})
        fn = vname + ".mp4"
        cv = cand_videos.get(fn)
        pv = pkg_videos.get(fn)
        pf = pkg_file_map.get(fn)
        record.update({
            "inventory_source_sha256": video.get("sha256"),
            "inventory_source_bytes": video.get("data_size"),
            "in_candidate_manifest": bool(cv),
            "in_pkg_manifest": bool(pv),
            "candidate_output_sha256": (cv or {}).get("output", {}).get("sha256"),
            "pkg_output_sha256": (pv or {}).get("output", {}).get("sha256"),
            "pkg_output_file_ok": bool(pf and pf.get("ok_movie") and pf.get("ok_assets_video")),
        })
        record["candidate_vs_pkg_output_same"] = record["candidate_output_sha256"] == record["pkg_output_sha256"]
        movie_links.append(record)

    # Distinct linked video summary.
    linked_by_video = {}
    for l in movie_links:
        if l.get("video_name"):
            linked_by_video.setdefault(l["video_name"], []).append(l)
    linked_output_diff = sorted({
        name for name, links in linked_by_video.items()
        if links and not links[0].get("candidate_vs_pkg_output_same")
    })
    referrer_missing = [l for l in movie_links if l.get("video_name") and not l.get("inventory_referrer_present")]
    link_ok = (
        not unresolved_movie_links
        and all(l.get("in_candidate_manifest") and l.get("in_pkg_manifest") and l.get("pkg_output_file_ok") for l in movie_links if l.get("video_name"))
        and not pkg_file_failures
    )
    movie_section = {
        "verdict": "PASS" if link_ok else "MISMATCH",
        "inputs": {
            "video_inventory": {"path": "analysis/video/video_inventory.json", **file_info(vi_path)},
            "comic_movies": {"path": "analysis/gameplay/extracted/ui/comic_movies.json", **file_info(comic_path)},
            "staff_rolls": {"path": "analysis/gameplay/extracted/ui/staff_rolls.json", **file_info(staff_path)},
        },
        "inventory_movie_count": len(videos),
        "raw_movie_command_links": len(movie_links),
        "raw_movie_commands_by_class": dict(sorted(Counter(l["class"] for l in movie_links).items())),
        "unresolved_movie_links_count": len(unresolved_movie_links),
        "unresolved_movie_links": unresolved_movie_links[:20],
        "distinct_linked_videos": len(linked_by_video),
        "linked_video_names": sorted(linked_by_video),
        "movie_links": movie_links,
        "stop_movie_command_count": stop_movie_count,
        "inventory_referrer_missing_count": len(referrer_missing),
        "inventory_referrer_missing_samples": [
            {"script": l["script"], "class": l["class"], "ref": l.get("ref"),
             "expected": l.get("inventory_referrer_expected"), "video": l.get("video_name")}
            for l in referrer_missing[:10]
        ],
        "linked_videos_candidate_vs_pkg_output_diff_count": len(linked_output_diff),
        "linked_videos_candidate_vs_pkg_output_diff_names": linked_output_diff,
        "flipbook_commands": flipbook_commands,
        "skill_script_targets": skill_script_targets,
        "comic_movie_assets": [
            {
                "name": c.get("name"), "asset": c.get("asset"),
                "media_source_asset": (((c.get("properties") or {}).get("FamAnimationData") or {}).get("MediaSource") or {}).get("asset"),
                "in_video_inventory": ((((c.get("properties") or {}).get("FamAnimationData") or {}).get("MediaSource") or {}).get("asset") in inv_by_pkg),
            }
            for c in comic_data.get("assets") or []
        ],
        "staff_roll_assets": [
            {
                "name": a.get("name"), "asset": a.get("asset"),
                "rows_table": ((a.get("properties") or {}).get("RowsTable") or {}).get("asset"),
                "entries": len((a.get("properties") or {}).get("Entries") or []),
                "in_video_inventory": bool(a.get("name") in inv_by_name),
            }
            for a in staff_data.get("assets") or []
        ],
        "staff_roll_commands": staff_commands,
        "staff_roll_summary": {
            "asset_count": len(staff_data.get("assets") or []),
            "commands": len(staff_commands),
            "all_commands_resolved": all(c["in_staff_rolls"] for c in staff_commands),
            "any_movie_video_link": any(c["has_movie_video_link"] for c in staff_commands)
            or any(a.get("name") in inv_by_name for a in staff_data.get("assets") or []),
            "raw_asset_has_movie_path": any(("/Movie/" in json.dumps(a) or ".mp4" in json.dumps(a)) for a in staff_data.get("assets") or []),
            "verdict": "PASS" if all(c["in_staff_rolls"] for c in staff_commands) and not any(a.get("name") in inv_by_name for a in staff_data.get("assets") or []) else "MISMATCH",
        },
        "prepared_manifests": {
            "candidate": {
                "path": "analysis/video/prepared_movies_manifest.json", **file_info(cand_man_path),
                "policy": cand_man.get("policy"), "generated_utc": cand_man.get("generated_utc"),
                "videos": len(cand_man.get("videos") or []),
                "summary": {k: (cand_man.get("summary") or {}).get(k) for k in
                            ("inputs", "outputs", "passed", "failed", "actions", "input_bytes", "output_bytes",
                             "output_resolutions", "output_video_profiles", "pack_digest_sha256", "wall_seconds")},
                "digest_recomputed": cand_digest,
                "digest_matches": cand_digest == cand_reported_digest,
            },
            "pkg": {
                "path": pkg_man_rel, **file_info(pkg_man_path),
                "policy": pkg_man.get("policy"), "generated_utc": pkg_man.get("generated_utc"),
                "videos": len(pkg_man.get("videos") or []),
                "summary": {k: (pkg_man.get("summary") or {}).get(k) for k in
                            ("inputs", "outputs", "passed", "failed", "actions", "input_bytes", "output_bytes",
                             "output_resolutions", "output_video_profiles", "pack_digest_sha256", "wall_seconds")},
                "digest_recomputed": pkg_digest,
                "digest_matches": pkg_digest == pkg_reported_digest,
            },
            "pkg_alias_files": pkg_manifest_alias_infos,
            "pkg_alias_files_identical": alias_equal,
            "mapping_field_differences": mapping_diffs[:20],
            "mapping_identical_count": sum(1 for fn in pkg_videos if fn in cand_videos and all(cand_videos[fn].get(k) == pkg_videos[fn].get(k) for k in mapping_fields)),
            "input_object_mismatch_count": len(input_diffs),
            "output_sha256_equal_count": sum(1 for fn in pkg_videos if fn in cand_videos and cand_videos[fn].get("output", {}).get("sha256") == pkg_videos[fn].get("output", {}).get("sha256")),
            "output_sha256_diff_count": len(output_diffs),
            "output_sha256_diff_details": output_diff_details,
            "candidate_vs_pkg_policy_same": cand_man.get("policy") == pkg_man.get("policy"),
            "candidate_vs_pkg_manifest_verdict": "PASS" if not mapping_diffs and not output_diffs and alias_equal and cand_man.get("policy") == pkg_man.get("policy") else "MISMATCH",
        },
        "pkg_movie_files": {
            "manifest_videos": len(pkg_man.get("videos") or []),
            "movies_dir_verified": pkg_movies_ok,
            "assets_video_dir_verified": pkg_assets_video_ok,
            "failures": pkg_file_failures,
            "verdict": "PASS" if pkg_movies_ok == len(pkg_man.get("videos") or []) and pkg_assets_video_ok == len(pkg_man.get("videos") or []) and not pkg_file_failures else "MISMATCH",
        },
        "pkg_assets_manifest_video": {
            "entries": len(pkg_video_entries),
            "verified": assets_manifest_video_ok,
            "mismatches": assets_manifest_video_mismatches,
            "verdict": "PASS" if assets_manifest_video_ok == len(pkg_man.get("videos") or []) and not assets_manifest_video_mismatches else "MISMATCH",
        },
    }
    return movie_section, pkg_file_map


def verify_boot_media(cand: Path, pkg: Path, boot: dict, traces: dict, pkg_file_map: dict) -> dict:
    vi = load_json(cand / "analysis/video/video_inventory.json")
    inv_by_name = {m["name"]: m for m in vi.get("movies") or []}
    cand_man = load_json(cand / "analysis/video/prepared_movies_manifest.json")
    pkg_man = load_json(pkg / "movies/prepared_movies_manifest.json")
    cand_by_fn = {v["filename"]: v for v in cand_man.get("videos") or []}
    pkg_by_fn = {v["filename"]: v for v in pkg_man.get("videos") or []}
    logo = boot.get("logo_media") or {}
    variant_map = boot.get("logo_variant_for_language") or {}
    default_lang = boot.get("default_language")
    default_variant = variant_map.get(default_lang)
    movies = logo.get("movies") or {}
    variants = []
    for variant, meta in sorted(movies.items()):
        rel = meta.get("relative_path")
        name = Path(rel).stem if rel else None
        fn = Path(rel).name if rel else None
        inv = inv_by_name.get(name) if name else None
        cv = cand_by_fn.get(fn)
        pv = pkg_by_fn.get(fn)
        pf = pkg_file_map.get(fn)
        variants.append({
            "variant": variant,
            "relative_path": rel,
            "name": name,
            "configured": {"bytes": meta.get("bytes"), "sha256": meta.get("sha256"),
                           "video": meta.get("video"), "audio": meta.get("audio"),
                           "companion_asset": meta.get("companion_asset")},
            "inventory": {
                "present": bool(inv), "name": inv.get("name") if inv else None,
                "category": inv.get("category") if inv else None,
                "relative_path": inv.get("relative_path") if inv else None,
                "sha256": inv.get("sha256") if inv else None,
                "bytes": inv.get("data_size") if inv else None,
                "sha_matches_config": bool(inv and inv.get("sha256") == meta.get("sha256")),
                "bytes_match_config": bool(inv and inv.get("data_size") == meta.get("bytes")),
                "relative_path_matches": bool(inv and inv.get("relative_path") == rel),
            },
            "candidate_manifest_input_matches": bool(cv and cv.get("input", {}).get("sha256") == meta.get("sha256") and cv.get("input", {}).get("bytes") == meta.get("bytes")),
            "pkg_manifest_input_matches": bool(pv and pv.get("input", {}).get("sha256") == meta.get("sha256") and pv.get("input", {}).get("bytes") == meta.get("bytes")),
            "pkg_output_sha256": (pv or {}).get("output", {}).get("sha256"),
            "pkg_output_bytes": (pv or {}).get("output", {}).get("bytes"),
            "pkg_output_resolution": f"{(pv or {}).get('output', {}).get('width')}x{(pv or {}).get('output', {}).get('height')}" if pv else None,
            "pkg_file_ok": bool(pf and pf.get("ok_movie") and pf.get("ok_assets_video")),
        })
    fam = logo.get("fam_clip") or {}
    fam_name = fam.get("name")
    fam_fn = Path(fam.get("relative_path", "")).name if fam.get("relative_path") else fam_name + ".mp4"
    fam_inv = inv_by_name.get(fam_name)
    fam_pv = pkg_by_fn.get(fam_fn)
    fam_cv = cand_by_fn.get(fam_fn)
    fam_pf = pkg_file_map.get(fam_fn)
    fam_record = {
        "name": fam_name, "relative_path": fam.get("relative_path"),
        "configured_sha256": fam.get("sha256"), "configured_bytes": fam.get("bytes"),
        "inventory_present": bool(fam_inv),
        "inventory_sha_matches": bool(fam_inv and fam_inv.get("sha256") == fam.get("sha256")),
        "inventory_bytes_matches": bool(fam_inv and fam_inv.get("data_size") == fam.get("bytes")),
        "candidate_manifest_input_matches": bool(fam_cv and fam_cv.get("input", {}).get("sha256") == fam.get("sha256")),
        "pkg_manifest_input_matches": bool(fam_pv and fam_pv.get("input", {}).get("sha256") == fam.get("sha256")),
        "pkg_output_sha256": (fam_pv or {}).get("output", {}).get("sha256"),
        "pkg_file_ok": bool(fam_pf and fam_pf.get("ok_movie") and fam_pf.get("ok_assets_video")),
    }
    duration_s = logo.get("movie_duration_seconds")
    duration_ticks = math.ceil(duration_s * 60) if isinstance(duration_s, (int, float)) else None
    trace_video_checks = []
    for label, tr in traces.items():
        vids = tr["video"]
        play = next((v for v in vids if v.get("action") == "play"), None)
        end = next((v for v in vids if v.get("action") == "end"), None)
        expected_name = (movies.get(default_variant) or {}).get("relative_path")
        expected_name = Path(expected_name).stem if expected_name else None
        ok = bool(
            play and end
            and play.get("asset") == expected_name
            and play.get("duration_ticks") == duration_ticks
            and end.get("asset") == play.get("asset")
            and end.get("duration_ticks") == duration_ticks
            and end.get("tick") == play.get("tick") + duration_ticks
            and not play.get("loop") and not end.get("loop")
        )
        trace_video_checks.append({
            "trace": label, "verdict": "PASS" if ok else "MISMATCH",
            "expected_asset": expected_name, "expected_duration_ticks": duration_ticks,
            "play": play, "end": end,
            "duration_formula": f"ceil({duration_s} * 60) = {duration_ticks}",
            "end_equals_play_plus_duration": bool(play and end and end.get("tick") == play.get("tick") + duration_ticks),
        })
    all_variants_ok = all(
        v["inventory"]["sha_matches_config"] and v["inventory"]["bytes_match_config"]
        and v["inventory"]["relative_path_matches"]
        and v["candidate_manifest_input_matches"] and v["pkg_manifest_input_matches"]
        and v["pkg_file_ok"]
        for v in variants
    )
    fam_ok = bool(fam_record["inventory_present"] and fam_record["inventory_sha_matches"] and fam_record["inventory_bytes_matches"]
                  and fam_record["candidate_manifest_input_matches"] and fam_record["pkg_manifest_input_matches"] and fam_record["pkg_file_ok"])
    trace_ok = all(t["verdict"] == "PASS" for t in trace_video_checks)
    return {
        "verdict": "PASS" if all_variants_ok and fam_ok and trace_ok and default_variant == "EN" else "MISMATCH",
        "default_language": default_lang,
        "default_variant": default_variant,
        "movie_duration_seconds": duration_s,
        "movie_duration_ticks": duration_ticks,
        "variants": variants,
        "fam_clip": fam_record,
        "trace_video_checks": trace_video_checks,
    }


def scan_eboot(pkg: Path) -> dict:
    path = pkg / "eboot.bin"
    data = path.read_bytes()
    info = {"bytes": len(data), "sha256": sha256_bytes(data)}
    expected_present = [
        "/app0/movies/prepared_movies_manifest.json",
        "/app0/assets/prepared_movies_manifest.json",
        "/app0/prepared_movies_manifest.json",
        "/analysis/video/prepared_movies_manifest.json",
        "analysis/video/prepared_movies_manifest.json",
        "/prepared_movies_manifest.json",
        "data/audio/audio_cue_manifest.json",
        "dgps4.audio_cue_manifest/v1",
        "analysis/gameplay/story_bundle.json",
        "BCS_ChobiCommand_PlaySE",
        "BCS_ChobiCommand_PlayBGM",
        "BCS_ChobiCommand_PlayFullscreenMovie",
        "BCS_ChobiCommand_PlayMovie",
        "BCS_ChobiCommand_PlayStaffRoll",
        "story runtime is not loaded",
        "script run faulted",
    ]
    expected_absent = [
        "p20_av_cue_table",
        "audio_catalog",
        "script_metadata",
        "movies/movie_",
        "assets/video",
        "audio_bgm.dgpack",
    ]
    found_present = {n: {"count": data.count(n.encode("ascii")), "ok": n.encode("ascii") in data} for n in expected_present}
    found_absent = {n: {"count": data.count(n.encode("ascii")), "ok": n.encode("ascii") not in data} for n in expected_absent}
    verdict = "PASS" if all(v["ok"] for v in found_present.values()) and all(v["ok"] for v in found_absent.values()) else "MISMATCH"
    return {
        "verdict": verdict,
        "file": {"path": "eboot.bin", **info},
        "expected_present": found_present,
        "expected_absent": found_absent,
        "note": "Static string scan only; PS4 runtime execution remains console-PENDING.",
    }


def golden_check(golden_path: Path, traces: dict) -> dict:
    golden = load_json(golden_path)
    golden_info = file_info(golden_path)

    def actual_counts(trace: dict) -> dict:
        counts = dict(trace["type_counts"])
        counts["header"] = 1
        counts["summary"] = 1
        return counts

    def check_one(label: str, trace: dict) -> dict:
        mismatches = []
        info = trace["info"]
        if golden.get("trace_sha256") != info["sha256"]:
            mismatches.append({"field": "trace_sha256", "golden": golden.get("trace_sha256"), "actual": info["sha256"]})
        if golden.get("trace_bytes") != info["bytes"]:
            mismatches.append({"field": "trace_bytes", "golden": golden.get("trace_bytes"), "actual": info["bytes"]})
        if golden.get("records") != info["lines"]:
            mismatches.append({"field": "records", "golden": golden.get("records"), "actual": info["lines"]})
        gcounts = golden.get("record_counts") or {}
        acounts = actual_counts(trace)
        for key, val in gcounts.items():
            if acounts.get(key) != val:
                mismatches.append({"field": f"record_counts.{key}", "golden": val, "actual": acounts.get(key)})
        gcue = golden.get("cues") or {}
        for key, val in gcue.items():
            if trace["type_counts"].get(key, 0) != val:
                mismatches.append({"field": f"cues.{key}", "golden": val, "actual": trace["type_counts"].get(key, 0)})
        if golden.get("header_screens") != (trace.get("header") or {}).get("screens"):
            mismatches.append({"field": "header_screens", "golden": golden.get("header_screens"), "actual": (trace.get("header") or {}).get("screens")})
        summary = trace.get("summary") or {}
        counters = summary.get("counters") or {}
        slot_map = {
            "GameData": ("save_profile_bytes", "save_profile_sha256"),
            "SystemData": ("save_system_bytes", "save_system_sha256"),
            "settings": ("save_settings_bytes", "save_settings_sha256"),
        }
        for slot_entry in (golden.get("save_load") or {}).get("saves") or []:
            slot = slot_entry.get("slot")
            mapping = slot_map.get(slot)
            if not mapping:
                continue
            actual = {"sha256": counters.get(mapping[1]), "size": counters.get(mapping[0]), "slot": slot}
            expected = {"sha256": slot_entry.get("sha256"), "size": slot_entry.get("size"), "slot": slot}
            if actual != expected:
                mismatches.append({"field": f"save_load.saves[{slot}]", "golden": expected, "actual": actual})
        return {"trace": label, "matches_golden": not mismatches, "mismatch_count": len(mismatches), "mismatches": mismatches}

    results = {label: check_one(label, tr) for label, tr in traces.items()}
    return {
        "golden_file": {"path": "analysis/parity/p20_trace_golden.json", **golden_info},
        "label": golden.get("label"),
        "golden_records": golden.get("records"),
        "golden_trace_sha256": golden.get("trace_sha256"),
        "results": results,
        "committed_matches": results.get("committed", {}).get("matches_golden", False),
        "all_fresh_match": all(r["matches_golden"] for label, r in results.items() if label != "committed"),
    }


def pkg_candidate_files(cand: Path, pkg: Path) -> dict:
    rels = [
        "data/audio/audio_cue_manifest.json",
        "data/audio/audio_catalog.json",
        "data/config/audio_cues.json",
        "data/config/boot_config.json",
        "analysis/gameplay/story_bundle.json",
        "analysis/video/video_inventory.json",
        "analysis/video/prepared_movies_manifest.json",
        "data/gameplay/script_metadata.json",
        "data/gameplay/audio_metadata.json",
        "data/gameplay/fam_animations.json",
        "data/gameplay/index.json",
        "data/gameplay/r03_bundle.json",
    ]
    entries = []
    for rel in rels:
        cp = cand / rel
        pp = pkg / rel
        ce = cp.exists()
        pe = pp.exists()
        row = {"path": rel, "candidate_exists": ce, "pkg_exists": pe}
        if ce:
            row["candidate"] = file_info(cp)
        if pe:
            row["pkg"] = file_info(pp)
        if ce and pe:
            row["equal"] = row["candidate"]["sha256"] == row["pkg"]["sha256"]
            if not row["equal"] and rel.endswith(".json"):
                try:
                    ca = load_json(cp)
                    pa = load_json(pp)
                    diff = deep_diff(ca, pa, "", [], limit=30)
                    row["json_diff_key_count_sample"] = len(diff)
                    row["json_diff_paths_sample"] = [x["path"] for x in diff[:15]]
                except Exception as exc:
                    row["json_diff_error"] = str(exc)
        entries.append(row)
    artifact_rels = [
        "analysis/parity/p20_av_cue_table.json",
        "analysis/parity/p20_full_playthrough.trace.jsonl",
        "analysis/parity/p20_trace_golden.json",
        "analysis/gameplay/av_cues_recovered.json",
    ]
    artifacts = []
    for rel in artifact_rels:
        cp = cand / rel
        pp = pkg / rel
        artifacts.append({
            "path": rel,
            "candidate_exists": cp.exists(),
            "candidate": file_info(cp) if cp.exists() else None,
            "pkg_exists": pp.exists(),
        })
    return {
        "files": entries,
        "recovery_artifacts": artifacts,
        "equal_paths": [e["path"] for e in entries if e.get("equal") is True],
        "differing_paths": [e["path"] for e in entries if e.get("equal") is False],
        "missing_in_pkg": [e["path"] for e in entries if e["candidate_exists"] and not e["pkg_exists"]],
        "missing_in_candidate": [e["path"] for e in entries if e["pkg_exists"] and not e["candidate_exists"]],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate", required=True, help="Candidate worktree root (pinned commit)")
    ap.add_argument("--pkg-root", required=True, help="Extracted canonical PS4 PKG root")
    ap.add_argument("--trace-fresh", required=True, help="Fresh host playthrough trace (run1)")
    ap.add_argument("--trace-fresh-2", help="Optional second fresh trace for determinism")
    ap.add_argument("--trace-committed", help="Committed p20 trace (default candidate analysis/parity/p20_full_playthrough.trace.jsonl)")
    ap.add_argument("--golden", help="Committed p20 golden (default candidate analysis/parity/p20_trace_golden.json)")
    ap.add_argument("--exe", help="Original shipping exe (hash/evidence only; never copied)")
    ap.add_argument("--verify-json", help="verify_av_cues_exe.py output JSON")
    ap.add_argument("--candidate-commit", help="Pinned candidate commit SHA (recorded in evidence)")
    ap.add_argument("--out", required=True, help="Output evidence JSON")
    args = ap.parse_args(argv)

    cand = Path(args.candidate).resolve()
    pkg = Path(args.pkg_root).resolve()
    committed_path = Path(args.trace_committed).resolve() if args.trace_committed else cand / "analysis/parity/p20_full_playthrough.trace.jsonl"
    golden_path = Path(args.golden).resolve() if args.golden else cand / "analysis/parity/p20_trace_golden.json"

    raw_result = inspect_raw_scripts(cand)
    raw_scripts = raw_result["scripts"]
    raw_summary = raw_result["summary"]
    media_links = raw_result["media_links"]
    raw = {"scripts": raw_scripts, "media_links": media_links, "summary": raw_summary}

    table = recompute_p20_table(cand, raw)
    table_scripts = table["scripts"]
    raw_verdict = "PASS" if raw_summary["script_assets"] == 126 and raw_summary["audio_cue_counts"]["top_level_direct_total"] == table["recomputed_counts"]["entries"] else "MISMATCH"

    # Traces.
    traces = {"committed": parse_trace(committed_path), "fresh1": parse_trace(Path(args.trace_fresh).resolve())}
    if args.trace_fresh_2:
        traces["fresh2"] = parse_trace(Path(args.trace_fresh_2).resolve())
    boot = load_json(cand / "data/config/boot_config.json")
    trace_projection = {}
    for label, tr in traces.items():
        info = dict(tr["info"])
        trace_projection[label] = {
            "info": info,
            "header": {k: tr["header"].get(k) for k in ("capture_tool", "scenario", "schema", "source", "screens", "tick_rate", "type")},
            "summary": tr["summary"],
            "type_counts": tr["type_counts"],
            "projection": project_trace_audio(tr, table_scripts),
            "audio_records": tr["audio"],
            "video_records": tr["video"],
        }

    committed = traces["committed"]
    fresh1 = traces["fresh1"]
    cvf = {}
    cvf["audio_records_identical"] = canon(committed["audio"]) == canon(fresh1["audio"])
    cvf["video_records_identical"] = canon(committed["video"]) == canon(fresh1["video"])
    cs = committed["summary"].get("counters") or {}
    fs = fresh1["summary"].get("counters") or {}
    cvf["summary_counter_differences"] = {
        k: {"committed": cs.get(k), "fresh": fs.get(k)}
        for k in sorted(set(cs) | set(fs)) if cs.get(k) != fs.get(k)
    }
    cvf["summary_other_differences"] = {
        k: {"committed": committed["summary"].get(k), "fresh": fresh1["summary"].get(k)}
        for k in ("final_screen", "result", "tick")
        if committed["summary"].get(k) != fresh1["summary"].get(k)
    }
    cbody = [canon(x) for x in committed["records"] if x.get("type") not in ("header", "summary")]
    fbody = [canon(x) for x in fresh1["records"] if x.get("type") not in ("header", "summary")]
    ccount = Counter(cbody)
    fcount = Counter(fbody)
    common = sum((ccount & fcount).values())
    cvf["body_records_multiset"] = {
        "committed": len(cbody), "fresh": len(fbody),
        "common": common,
        "only_committed": len(cbody) - common,
        "only_fresh": len(fbody) - common,
    }
    cvf["new_event_types_fresh"] = {
        k: {"committed": committed["type_counts"].get(k, 0), "fresh": fresh1["type_counts"].get(k, 0)}
        for k in sorted(set(committed["type_counts"]) | set(fresh1["type_counts"]))
        if committed["type_counts"].get(k, 0) != fresh1["type_counts"].get(k, 0)
    }
    cvf["fresh_level_runtime_records"] = [
        x for x in fresh1["records"] if x.get("type") == "event" and x.get("name") == "level_runtime"
    ]
    if "fresh2" in traces:
        cvf["fresh1_vs_fresh2_byte_identical"] = traces["fresh1"]["info"]["sha256"] == traces["fresh2"]["info"]["sha256"]
        cvf["fresh1_vs_fresh2_audio_identical"] = canon(traces["fresh1"]["audio"]) == canon(traces["fresh2"]["audio"])
        cvf["fresh1_vs_fresh2_video_identical"] = canon(traces["fresh1"]["video"]) == canon(traces["fresh2"]["video"])

    golden = golden_check(golden_path, traces)

    # Other sections.
    story_links = story_bundle_links(raw, cand)
    audio = verify_audio_assets(cand, pkg, table, raw)
    coverage = dispatch_coverage(raw, table, fresh1)
    video_section, pkg_file_map = verify_video_media(cand, pkg, raw)
    boot_section = verify_boot_media(cand, pkg, boot, traces, pkg_file_map)
    eboot_section = scan_eboot(pkg)
    files_section = pkg_candidate_files(cand, pkg)

    exe_section = None
    if args.exe:
        exe_path = Path(args.exe).resolve()
        exe_info = file_info(exe_path)
        exe_section = {
            "file_basename": exe_path.name,
            **exe_info,
            "table_source_exe_sha256": table["committed_source"].get("source_exe_sha256"),
            "matches_table_source_exe": exe_info["sha256"] == table["committed_source"].get("source_exe_sha256"),
        }
        if args.verify_json:
            vj_path = Path(args.verify_json).resolve()
            vj = load_json(vj_path)
            exe_section["verify_json_file"] = file_info(vj_path)
            exe_section["verify_json"] = {
                "schema": vj.get("schema"),
                "tool": vj.get("tool"),
                "passed": vj.get("passed"),
                "failures": vj.get("failures"),
                "summary": vj.get("summary"),
            }
        exe_section["verdict"] = "PASS" if exe_section["matches_table_source_exe"] and (
            exe_section.get("verify_json") is None or exe_section["verify_json"].get("passed") is True
        ) else "MISMATCH"

    # Remove helper-only keys from output.
    table_output = {k: v for k, v in table.items() if k != "scripts"}
    raw_output = {"verdict": raw_verdict, **raw_summary}
    trace_verdict = "PASS" if all(v["projection"]["verdict"] == "PASS" for v in trace_projection.values()) else "MISMATCH"
    trace_section = {
        "verdict": trace_verdict,
        "traces": trace_projection,
        "committed_vs_fresh": cvf,
        "golden": golden,
        "stale_evidence_verdict": "PASS" if golden["committed_matches"] and golden["all_fresh_match"] else "MISMATCH",
    }

    prepared = video_section["prepared_manifests"]
    staff_ok = video_section["staff_roll_summary"]["verdict"] == "PASS"
    flipbooks_not_video = all(not f["is_video_asset"] for f in video_section["flipbook_commands"])
    movie_staff_verdict = "PASS" if video_section["verdict"] == "PASS" and staff_ok and flipbooks_not_video else "MISMATCH"
    movie_files_verdict = "PASS" if video_section["pkg_movie_files"]["verdict"] == "PASS" and video_section["pkg_assets_manifest_video"]["verdict"] == "PASS" else "MISMATCH"
    core_equal = {
        rel: any(e["path"] == rel and e.get("equal") is True for e in files_section["files"])
        for rel in (
            "data/audio/audio_cue_manifest.json",
            "data/audio/audio_catalog.json",
            "data/config/audio_cues.json",
            "data/config/boot_config.json",
            "analysis/gameplay/story_bundle.json",
            "analysis/video/video_inventory.json",
        )
    }
    pkg_candidate_core_verdict = "PASS" if all(core_equal.values()) else "MISMATCH"
    verdicts = {
        "raw_event_script_extraction": raw_verdict,
        "raw_to_p20_table_recompute": table["verdict"],
        "story_bundle_links": story_links["verdict"],
        "trace_cue_projection": trace_verdict,
        "audio_asset_links": audio["verdict"],
        "audio_metadata_consistency": audio["metadata_verdict"],
        "dispatch_no_table_exclusion": coverage["verdict"],
        "movie_staff_links": movie_staff_verdict,
        "boot_logo_links": boot_section["verdict"],
        "prepared_movie_manifest_candidate_vs_pkg": prepared["candidate_vs_pkg_manifest_verdict"],
        "pkg_movie_files": movie_files_verdict,
        "pkg_eboot_runtime_strings": eboot_section["verdict"],
        "committed_trace_golden_vs_fresh": "PASS" if golden["committed_matches"] and golden["all_fresh_match"] else "MISMATCH",
        "pkg_vs_candidate_shared_inputs": pkg_candidate_core_verdict,
        "ps4_runtime_playback": "console-PENDING",
    }
    mismatch_keys = [k for k, v in verdicts.items() if v == "MISMATCH"]
    overall = "PASS" if not mismatch_keys else "MISMATCH"
    evidence = {
        "schema": SCHEMA,
        "tool": TOOL,
        "inputs": {
            "candidate_commit": args.candidate_commit,
            "pkg_eboot": {"path": "eboot.bin", **file_info(pkg / "eboot.bin")},
            "fresh_traces": {k: v["info"] for k, v in trace_projection.items()},
        },
        "verdicts": verdicts,
        "overall": overall,
        "mismatch_keys": mismatch_keys,
        "console": "console-PENDING (no PS4 hardware execution in this evidence)",
        "sections": {
            "raw_event_scripts": raw_output,
            "p20_table_recompute": table_output,
            "story_bundle_links": story_links,
            "traces": trace_section,
            "audio_assets": audio,
            "dispatch_coverage": coverage,
            "video_media": video_section,
            "boot_logo_media": boot_section,
            "pkg_eboot_strings": eboot_section,
            "pkg_vs_candidate_files": files_section,
            "pkg_vs_candidate_core_equal": core_equal,
            "original_exe": exe_section,
        },
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_text = json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
    out_path.write_text(out_text, encoding="utf-8", newline="\n")
    out_info = file_info(out_path)
    print(f"WROTE {out_path} bytes={out_info['bytes']} sha256={out_info['sha256']}")
    print(f"overall={overall} mismatch_keys={mismatch_keys}")
    print("verdicts=" + json.dumps(verdicts, ensure_ascii=True, sort_keys=True))
    return 0 if not mismatch_keys else 0  # evidence tool always exits 0 when it completes


if __name__ == "__main__":
    raise SystemExit(main())

