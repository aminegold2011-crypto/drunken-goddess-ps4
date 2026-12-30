#!/usr/bin/env python3
"""Collect small, derived rendering-related source metadata for task e09.

Reads files extracted from the original Windows build (never committed):
  * PUKEY_GODDESS_SHOT_TRICK.uproject
  * Config/DefaultEngine.ini, Config/DefaultGame.ini, Config/DefaultScalability.ini
  * cooked shader cache archives (Engine/GlobalShaderCache-PCD3D_SM5.bin, ...)
  * the shipping IoStore/Pak files (byte size and SHA-256 only)

Emits a compact JSON document consumed by aggregate_rendering.py. No original
asset bytes are copied; only selected config keys, plugin names, and hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_ini(path: str) -> dict:
    """Parse an Unreal .ini into {section: {key: str | [str, ...]}}.

    Duplicate keys (UE '+Key=' / '.Key=' / '-Key=' array operations) are kept
    in encounter order as a list under the bare key name.
    """
    sections: dict[str, dict] = {}
    cur: dict | None = None
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            s = raw.strip()
            if not s or s.startswith(";") or s.startswith("#"):
                continue
            if s.startswith("[") and s.endswith("]"):
                cur = sections.setdefault(s[1:-1], {})
                continue
            if cur is None or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip()
            v = v.strip()
            op = ""
            if k[:1] in "+.-!":
                op, k = k[0], k[1:].strip()
            if op:
                entry = (op + v) if op != "!" else v
                cur.setdefault(k, [])
                if isinstance(cur[k], list):
                    cur[k].append(entry)
                else:
                    cur[k] = [cur[k], entry]
            else:
                if k in cur:
                    if not isinstance(cur[k], list):
                        cur[k] = [cur[k]]
                    cur[k].append(v)
                else:
                    cur[k] = v
    return sections


def pick_section(section: dict | None, keys: list[str] | None = None) -> dict:
    if not section:
        return {}
    if keys is None:
        return {k: section[k] for k in sorted(section)}
    return {k: section[k] for k in keys if k in section}


def filter_keys(sections: dict, pattern: str) -> dict:
    rx = re.compile(pattern, re.IGNORECASE)
    out = {}
    for sec in sorted(sections):
        hits = {k: v for k, v in sections[sec].items() if rx.search(k)}
        if hits:
            out[sec] = {k: hits[k] for k in sorted(hits)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--uproject", required=True)
    ap.add_argument("--config-dir", required=True)
    ap.add_argument("--shader-dir", required=True)
    ap.add_argument("--pak-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.uproject, encoding="utf-8-sig") as f:
        up = json.load(f)
    plugins = up.get("Plugins") or []
    enabled = sorted(p.get("Name", "") for p in plugins if p.get("Enabled"))
    disabled = sorted(p.get("Name", "") for p in plugins if not p.get("Enabled"))
    m = re.search(r"\"EngineAssociation\"\s*:\s*\"([^\"]+)\"", open(args.uproject, encoding="utf-8-sig").read())
    uproject = {
        "engine_association": (up.get("EngineAssociation") or (m.group(1) if m else None)),
        "file_version": up.get("FileVersion"),
        "category": up.get("Category", ""),
        "plugins": {
            "total": len(plugins),
            "enabled_count": len(enabled),
            "disabled_count": len(disabled),
            "enabled": enabled,
            "disabled": disabled,
        },
    }

    de = parse_ini(os.path.join(args.config_dir, "DefaultEngine.ini"))
    dg = parse_ini(os.path.join(args.config_dir, "DefaultGame.ini"))
    ds_path = os.path.join(args.config_dir, "DefaultScalability.ini")
    ds = parse_ini(ds_path) if os.path.exists(ds_path) else {}

    engine_sections = {
        "GameMapsSettings": pick_section(de.get("/Script/EngineSettings.GameMapsSettings"), [
            "EditorStartupMap", "GameDefaultMap", "ServerDefaultMap", "TransitionMap",
            "GlobalDefaultGameMode", "GameInstanceClass", "LocalMapOptions",
        ]),
        "RendererSettings": pick_section(de.get("/Script/Engine.RendererSettings")),
        "WindowsTargetSettings": pick_section(de.get("/Script/WindowsTargetPlatform.WindowsTargetSettings")),
        "HardwareTargetingSettings": pick_section(de.get("/Script/HardwareTargeting.HardwareTargetingSettings")),
        "UserInterfaceSettings": pick_section(de.get("/Script/Engine.UserInterfaceSettings")),
        "Engine": pick_section(de.get("/Script/Engine.Engine"), [
            "bSmoothFrameRate", "WorldSettingsClassName", "GameUserSettingsClassName",
            "GameViewportClientClassName", "bPauseOnLossOfFocus",
        ]),
        "SlateRenderer": pick_section(de.get("SlateRenderer")),
        "SystemSettings": pick_section(de.get("SystemSettings")),
        "PlatformFeatures": pick_section(de.get("PlatformFeatures")),
        "OnlineSubsystem": pick_section(de.get("OnlineSubsystem")),
    }
    engine_sections = {k: v for k, v in engine_sections.items() if v}

    packaging_keys = [
        "Build", "BuildConfiguration", "FullRebuild", "ForDistribution", "UsePakFile",
        "bUseIoStore", "bUseZenStore", "bUsePakFile", "bCompressed", "PackageCompressionFormat",
        "PackageCompressionMethod", "PackageCompressionLevel_DebugDevelopment",
        "PackageCompressionLevel_TestShipping", "PackageCompressionLevel_Distribution",
        "bShareMaterialShaderCode", "bDeterministicShaderCodeOrder",
        "bSharedMaterialNativeLibraries", "bSkipMovies", "bCookMapsOnly", "bCookAll",
        "bSkipEditorContent", "MapsToCook", "DirectoriesToAlwaysCook", "DirectoriesToNeverCook",
        "DirectoriesToAlwaysStageAsUFS", "DirectoriesToAlwaysStageAsNonUFS",
        "InternationalizationPreset", "CulturesToStage",
    ]
    game_sections = {
        "ProjectPackagingSettings": pick_section(dg.get("/Script/UnrealEd.ProjectPackagingSettings"), packaging_keys),
        "BinkMoviePlayerSettings": pick_section(dg.get("/Script/BinkMediaPlayer.BinkMoviePlayerSettings")),
        "CommonUISettings": pick_section(dg.get("/Script/CommonUI.CommonUISettings")),
        "GeneralProjectSettings": pick_section(dg.get("/Script/EngineSettings.GeneralProjectSettings"), [
            "ProjectName", "ProjectVersion", "CompanyName", "ProjectId", "Description",
            "ProjectDisplayedTitle", "bShouldWindowPreserveAspectRatio", "bUseBorderlessWindow",
        ]),
        "BCS_DeveloperSettings_Demo": pick_section(dg.get("/Script/Bacchus.BCS_DeveloperSettings_Demo"), [
            "DemoLabel", "DemoSteamAppId",
        ]),
    }
    game_sections = {k: v for k, v in game_sections.items() if v}
    game_selected = filter_keys(dg, r"(ComicMedia|MediaPlayer|MediaTexture|Movie|SoundClass)")

    def shader_kind(rel: str) -> str:
        base = os.path.basename(rel)
        if base.startswith("GlobalShaderCache-"):
            return "global_shader_cache"
        if base.endswith(".ushaderbytecode"):
            return "shader_archive"
        if base.endswith(".stinfo"):
            return "shader_type_info"
        return "other_extracted"

    all_extracted = []
    if os.path.isdir(args.shader_dir):
        for root, _dirs, files in os.walk(args.shader_dir):
            for fn in files:
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, args.shader_dir).replace("\\", "/")
                all_extracted.append({
                    "path": rel,
                    "kind": shader_kind(rel),
                    "bytes": os.path.getsize(full),
                    "sha256": sha256_file(full),
                })
    all_extracted.sort(key=lambda x: x["path"])
    shader_archives = [e for e in all_extracted if e["kind"] != "other_extracted"]
    other_extracted = [e for e in all_extracted if e["kind"] == "other_extracted"]

    pak_files = []
    if os.path.isdir(args.pak_dir):
        for fn in sorted(os.listdir(args.pak_dir)):
            full = os.path.join(args.pak_dir, fn)
            if not os.path.isfile(full):
                continue
            pak_files.append({"name": fn, "bytes": os.path.getsize(full), "sha256": sha256_file(full)})

    doc = {
        "schema": "dg.rendering.sources/1",
        "uproject": uproject,
        "ini": {
            "DefaultEngine.ini": engine_sections,
            "DefaultGame.ini": {
                "sections": game_sections,
                "selected_media_movie_keys": game_selected,
            },
            "DefaultScalability.ini": ds,
        },
        "shader_archives": shader_archives,
        "other_extracted": other_extracted,
        "pak_files": pak_files,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=2, ensure_ascii=True)
        f.write("\n")
    print(f"wrote {args.out}: {os.path.getsize(args.out)} bytes, {len(shader_archives)} shader files, {len(other_extracted)} other extracted, {len(pak_files)} pak files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
