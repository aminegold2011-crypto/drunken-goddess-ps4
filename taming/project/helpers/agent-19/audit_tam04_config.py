#!/usr/bin/env python3
"""Agent-19 helper audit for Taming tam04 project configuration.

Scope (disjoint from other tam04 helpers):
  * ProjectSettings/ProjectVersion.txt revision line (Unity 6000.0.85f1 ee7790f1426a)
  * ProjectSettings/EditorBuildSettings.asset build list (9 scenes, order, enabled,
    path, guid == scene .meta guid, no unlisted .unity files)
  * project-wide .meta GUID uniqueness + all-9-scene reference integrity
    (m_Script GUIDs resolved to .cs.meta/.dll.meta, Unity builtin GUIDs classified,
    every unresolved reference listed with component/doc + GameObject name)
  * cross-check of ProjectSettings/ProjectSettings.asset against every value that
    scripts/taming/iOSBuild.cs ConfigurePlayer()/VerifyConfiguredPlayer() sets
    (Unity 6000.0 UnityCsReference serialization/numeric values)

Usage:
  audit_tam04_config.py <UnityProject> [--json-out FILE] [--only CATS] [--strict]

Categories: version, buildlist, metas, scenes, iossettings
Exit code: 0 normally; with --strict, 1 if any selected category has errors.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys

EXPECTED_UNITY_VERSION = "6000.0.85f1"
EXPECTED_REVISION = "ee7790f1426a"
EXPECTED_REVISION_LINE = "m_EditorVersionWithRevision: %s (%s)" % (
    EXPECTED_UNITY_VERSION,
    EXPECTED_REVISION,
)

# Same ordered list as scripts/taming/prepare_project.py EXPECTED_SCENES and
# scripts/taming/validate_taming_project.py (CI repo 4fcdb10).
EXPECTED_SCENES = (
    "Assets/Scenes/OpeningTitle.unity",
    "Assets/Scenes/StartMenu.unity",
    "Assets/Scenes/Opening.unity",
    "Assets/Scenes/Lobby.unity",
    "Assets/Scenes/MassageRoom.unity",
    "Assets/Scenes/Reception.unity",
    "Assets/Scenes/DateSkip.unity",
    "Assets/LockerMiniGame/Scenes/LockerMiniGame.unity",
    "Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity",
)

# Unity built-in extra resource GUIDs (not files under Assets, resolved by the
# editor/player). They appear legitimately in scenes/materials (e.g. built-in
# meshes/materials/default resources).
BUILTIN_GUIDS = {
    "0000000000000000e000000000000000": "unity_default_resources",
    "0000000000000000f000000000000000": "unity_builtin_extra",
}

YAML_ASSET_EXTS = {
    ".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
    ".overrideController", ".playable", ".mask", ".renderTexture", ".mixer",
    ".physicsMaterial2D", ".physicsMaterial", ".shadervariants", ".spriteatlas",
    ".lighting", ".terrainlayer", ".preset", ".brush", ".guiskin",
    ".fontsettings", ".flare", ".signal",
}

# ---------------------------------------------------------------------------
# Expected ProjectSettings.asset values, derived line-by-line from
# scripts/taming/iOSBuild.cs (CI repo 4fcdb10) and Unity 6000.0 UnityCsReference.
# ---------------------------------------------------------------------------
EXPECTED_SCALARS = [
    # (key, expected value, source reference)
    ("companyName", "Warumiyo", "iOSBuild.cs:180,244"),
    ("productName", "The Taming Massage Parlor - Arin Demo", "iOSBuild.cs:31,181,245"),
    ("bundleVersion", "1.0.0", "iOSBuild.cs:28,182,246"),
    ("defaultScreenOrientation", "4", "iOSBuild.cs:194,254 UIOrientation.AutoRotation=4"),
    ("allowedAutorotateToPortrait", "0", "iOSBuild.cs:195,255"),
    ("allowedAutorotateToPortraitUpsideDown", "0", "iOSBuild.cs:196,256"),
    ("allowedAutorotateToLandscapeRight", "1", "iOSBuild.cs:198,258"),
    ("allowedAutorotateToLandscapeLeft", "1", "iOSBuild.cs:197,257"),
    ("m_ActiveColorSpace", "0", "iOSBuild.cs:213,267 ColorSpace.Gamma=0"),
    ("iPhoneSdkVersion", "988", "iOSBuild.cs:186,250 iOSSdkVersion.DeviceSDK=988"),
    ("iOSTargetOSVersionString", "15.0", "iOSBuild.cs:30,185,249"),
    ("targetDevice", "2", "iOSBuild.cs:190,251 iOSTargetDevice.iPhoneAndiPad=2"),
    ("uIRequiresFullScreen", "1", "iOSBuild.cs:191,252 requiresFullScreen=true"),
    ("uIStatusBarHidden", "1", "iOSBuild.cs:192,253 statusBarHidden=true"),
    ("stripEngineCode", "0", "iOSBuild.cs:205,263"),
    ("allowUnsafeCode", "1", "iOSBuild.cs:206,264"),
    ("usePlayerLog", "1", "iOSBuild.cs:207,265"),
    ("appleEnableAutomaticSigning", "2",
     "iOSBuild.cs:218,272 false -> iOSAutomaticallySignValue.AutomaticallySignValueFalse=2"),
    ("apiCompatibilityLevel", "3", "iOSBuild.cs:210,266 ApiCompatibilityLevel.NET_Unity_4_8=3"),
    ("m_ShowUnitySplashScreen", "1", "iOSBuild.cs:223,273 SplashScreen.show=true"),
    ("m_ShowUnitySplashLogo", "1", "iOSBuild.cs:224,274 SplashScreen.showUnityLogo=true"),
    ("m_SplashScreenLogoStyle", "1",
     "iOSBuild.cs:226,275 UnityLogoStyle.LightOnDark=1"),
    ("m_SplashScreenBackgroundColor",
     "{r: 0.13725491, g: 0.12156863, b: 0.1254902, a: 1}",
     "iOSBuild.cs:225"),
    ("activeInputHandler", "2",
     "iOSBuild.cs:23 doc comment; original ProjectSettings activeInputHandler=2 (not written by ConfigurePlayer)"),
]

EXPECTED_MAPS = [
    # (map key, platform key, expected value, source reference)
    ("applicationIdentifier", "iPhone", "com.warumiyo.tamingmassageparlor",
     "iOSBuild.cs:27,183,247 NamedBuildTarget.iOS"),
    ("buildNumber", "iPhone", "1", "iOSBuild.cs:29,184,248"),
    ("scriptingBackend", "iPhone", "1", "iOSBuild.cs:200,259 IL2CPP=1"),
    ("platformArchitecture", "iPhone", "1", "iOSBuild.cs:201,260 ARM64=1"),
    ("il2cppCompilerConfiguration", "iPhone", "1", "iOSBuild.cs:202,261 Release=1"),
    ("managedStrippingLevel", "iPhone", "0", "iOSBuild.cs:204,262 Disabled=0"),
    ("apiCompatibilityLevelPerPlatform", "iPhone", "3", "iOSBuild.cs:210,266 NET_Unity_4_8=3"),
]

EXPECTED_GRAPHICS_APIS = {
    "m_BuildTarget": "iOSSupport",
    "m_APIs": "10000000",
    "m_Automatic": "0",
}
GRAPHICS_APIS_SOURCE = "iOSBuild.cs:214-215,268-271 Metal (0x10000000=Metal)"

EXPECTED_TEXTURE_COMPRESSION = {
    "serializedVersion": "3",
    "m_BuildTarget": "iOS",
    "m_Formats": "03000000",
}
TEXTURE_COMPRESSION_SOURCE = (
    "iOSBuild.cs:291-336 ConfigureIosTextureCompression reflection ASTC=3"
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    # Universal newlines: parsing is newline-agnostic (LF and CRLF); raw byte
    # hashes are computed separately with sha256_file().
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def rel_posix(path, start):
    return os.path.relpath(path, start).replace(os.sep, "/")


# ---------------------------------------------------------------------------
# ProjectSettings.asset parser helpers
# ---------------------------------------------------------------------------
def ps_key_line_re(key):
    return re.compile(r"(?m)^  %s:(?:[ \t]*(.*))?$" % re.escape(key))


def ps_scalar(text, key):
    """Return raw scalar string for a top-level ProjectSettings key, or None."""
    m = ps_key_line_re(key).search(text)
    if not m:
        return None
    return (m.group(1) or "").strip()


def ps_block(text, key):
    """Return lines belonging to a top-level key's nested block (indent > 2)."""
    lines = text.splitlines()
    pat = re.compile(r"^  %s:(?:[ \t]*(.*))?$" % re.escape(key))
    out = []
    started = False
    inline = None
    for line in lines:
        if not started:
            m = pat.match(line)
            if m:
                started = True
                inline = (m.group(1) or "").strip()
                if inline:
                    break
            continue
        if not line.strip():
            out.append(line)
            continue
        # Unity writes list items at the same 2-space indent as the key
        # ("  key:\n  - item") and map entries at 4 spaces.
        if line.startswith("   ") or line.startswith("  - "):
            out.append(line)
        else:
            break
    return inline, out


def ps_map(text, key):
    inline, block = ps_block(text, key)
    result = {}
    if inline in ("{}", "[]", ""):
        pass
    elif inline is not None and inline.startswith("{") and inline.endswith("}"):
        inner = inline[1:-1].strip()
        if inner:
            for part in inner.split(","):
                if ":" in part:
                    k, v = part.split(":", 1)
                    result[k.strip().strip("'\"")] = v.strip().strip("'\"")
    for line in block:
        m = re.match(r"^\s{4,}([^:#]+?):(?:\s*(.*))?$", line)
        if m:
            result[m.group(1).strip()] = (m.group(2) or "").strip()
    return result


def ps_list_of_maps(text, key):
    inline, block = ps_block(text, key)
    items = []
    current = None
    if inline not in (None, "", "[]"):
        return items, inline
    for line in block:
        if not line.strip():
            continue
        m_item = re.match(r"^  - ([^:]+):(?:\s*(.*))?$", line)
        if m_item:
            if current is not None:
                items.append(current)
            current = {m_item.group(1).strip(): (m_item.group(2) or "").strip()}
            continue
        m_kv = re.match(r"^\s{4,}([^:]+?):(?:\s*(.*))?$", line)
        if m_kv and current is not None:
            current[m_kv.group(1).strip()] = (m_kv.group(2) or "").strip()
    if current is not None:
        items.append(current)
    return items, inline


# ---------------------------------------------------------------------------
# Category: version
# ---------------------------------------------------------------------------
def audit_version(project):
    errors = []
    path = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    actual = {
        "path": "ProjectSettings/ProjectVersion.txt",
        "exists": os.path.isfile(path),
        "sha256": None,
        "bytes": None,
        "editor_version": None,
        "editor_version_with_revision": None,
        "lines": [],
    }
    if not os.path.isfile(path):
        errors.append("ProjectSettings/ProjectVersion.txt missing")
        return {"status": "FAIL", "errors": errors, "actual": actual}
    raw = read_text(path)
    actual["sha256"] = sha256_file(path)
    actual["bytes"] = os.path.getsize(path)
    actual["lines"] = raw.splitlines()
    m_ver = re.search(r"(?m)^m_EditorVersion:[ \t]*(\S+)[ \t]*$", raw)
    m_rev = re.search(r"(?m)^m_EditorVersionWithRevision:[ \t]*(\S+)[ \t]*\(([0-9a-f]+)\)[ \t]*$", raw)
    actual["editor_version"] = m_ver.group(1) if m_ver else None
    actual["editor_version_with_revision"] = m_rev.group(0) if m_rev else None
    if actual["editor_version"] != EXPECTED_UNITY_VERSION:
        errors.append(
            "m_EditorVersion is %r, expected %r" % (actual["editor_version"], EXPECTED_UNITY_VERSION)
        )
    if not m_rev:
        errors.append(
            "missing '%s' line (Unity writes both lines in ProjectVersion.txt)" % EXPECTED_REVISION_LINE
        )
    else:
        if m_rev.group(1) != EXPECTED_UNITY_VERSION or m_rev.group(2) != EXPECTED_REVISION:
            errors.append(
                "m_EditorVersionWithRevision is %r, expected %r"
                % (actual["editor_version_with_revision"], EXPECTED_REVISION_LINE)
            )
    return {"status": "PASS" if not errors else "FAIL", "errors": errors, "actual": actual}


# ---------------------------------------------------------------------------
# Category: buildlist
# ---------------------------------------------------------------------------
def parse_build_scenes(settings_text):
    inline, block = ps_block(settings_text, "m_Scenes")
    block_text = "\n".join(block)
    entry_re = re.compile(
        r"(?m)^  - enabled:[ \t]*(\d+)[ \t]*\r?\n"
        r"    path:[ \t]*([^\r\n]+?)[ \t]*\r?\n"
        r"    guid:[ \t]*([0-9a-f]{32})[ \t]*\r?$"
    )
    entries = []
    for m in entry_re.finditer(block_text):
        entries.append({
            "enabled": m.group(1),
            "path": m.group(2),
            "guid": m.group(3),
        })
    raw_items = len(re.findall(r"(?m)^  - ", block_text))
    return entries, raw_items, block_text


def meta_guid(meta_path):
    if not os.path.isfile(meta_path):
        return None
    head = read_text(meta_path)[:4096]
    m = re.search(r"(?m)^guid: ([0-9a-f]{32})[ \t]*$", head)
    return m.group(1) if m else None


def audit_buildlist(project):
    errors = []
    warnings = []
    settings_rel = "ProjectSettings/EditorBuildSettings.asset"
    settings_path = os.path.join(project, *settings_rel.split("/"))
    actual = {
        "path": settings_rel,
        "sha256": sha256_file(settings_path) if os.path.isfile(settings_path) else None,
        "entries": [],
        "unlisted_scenes": [],
        "expected_scenes": list(EXPECTED_SCENES),
    }
    if not os.path.isfile(settings_path):
        errors.append(settings_rel + " missing")
        return {"status": "FAIL", "errors": errors, "warnings": warnings, "actual": actual}
    settings = read_text(settings_path)
    entries, raw_items, block_text = parse_build_scenes(settings)
    actual["entries"] = entries
    if raw_items != len(entries):
        errors.append(
            "m_Scenes has %d list items but only %d parsed (enabled/path/guid triple)"
            % (raw_items, len(entries))
        )
    paths = tuple(e["path"] for e in entries)
    if paths != EXPECTED_SCENES:
        errors.append(
            "scene order/list mismatch: got %r, expected %r" % (list(paths), list(EXPECTED_SCENES))
        )
    if len(entries) != len(EXPECTED_SCENES):
        errors.append("expected %d scenes, got %d" % (len(EXPECTED_SCENES), len(entries)))
    seen_guids = {}
    for idx, e in enumerate(entries):
        path = e["path"]
        full = os.path.join(project, *path.split("/"))
        metapath = full + ".meta"
        e["exists"] = os.path.isfile(full)
        e["meta_exists"] = os.path.isfile(metapath)
        e["meta_guid"] = meta_guid(metapath)
        e["guid_match"] = e["meta_guid"] == e["guid"]
        if e["enabled"] != "1":
            errors.append("scene[%d] %s enabled=%s (expected 1)" % (idx, path, e["enabled"]))
        if not e["exists"]:
            errors.append("scene[%d] file missing: %s" % (idx, path))
        if not e["meta_exists"]:
            errors.append("scene[%d] .meta missing: %s.meta" % (idx, path))
        elif not e["guid_match"]:
            errors.append(
                "scene[%d] %s EditorBuildSettings guid %s != .meta guid %s"
                % (idx, path, e["guid"], e["meta_guid"])
            )
        if e["guid"] in seen_guids:
            errors.append(
                "duplicate scene guid %s used by %s and %s"
                % (e["guid"], seen_guids[e["guid"]], path)
            )
        seen_guids[e["guid"]] = path
    # All .unity files under Assets must be exactly the build-list scenes.
    all_scenes = []
    assets_dir = os.path.join(project, "Assets")
    if os.path.isdir(assets_dir):
        for root, dirs, files in os.walk(assets_dir):
            dirs.sort()
            for name in sorted(files):
                if name.endswith(".unity"):
                    all_scenes.append(rel_posix(os.path.join(root, name), project))
    actual["all_unity_files"] = sorted(all_scenes)
    actual["unlisted_scenes"] = sorted(set(all_scenes) - set(EXPECTED_SCENES))
    missing_files = sorted(set(EXPECTED_SCENES) - set(all_scenes))
    if actual["unlisted_scenes"]:
        warnings.append("unlisted .unity files not in build list: %s" % actual["unlisted_scenes"])
    if missing_files:
        errors.append("expected build scenes not found on disk: %s" % missing_files)
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "warnings": warnings,
        "actual": actual,
    }


# ---------------------------------------------------------------------------
# Category: metas (GUID uniqueness + missing .cs.meta inventory)
# ---------------------------------------------------------------------------
def build_guid_map(project):
    guid_map = collections.defaultdict(list)
    meta_count = 0
    for root, dirs, files in os.walk(project):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "Library", "Temp", "Logs", "obj"))
        for name in sorted(files):
            if not name.endswith(".meta"):
                continue
            full = os.path.join(root, name)
            g = meta_guid(full)
            if g:
                meta_count += 1
                asset = rel_posix(full[:-5], project)
                guid_map[g].append(asset)
    return guid_map, meta_count


def audit_metas(project, guid_map, meta_count):
    errors = []
    warnings = []
    duplicates = {
        g: sorted(v) for g, v in sorted(guid_map.items()) if len(v) > 1
    }
    if duplicates:
        for g, v in duplicates.items():
            errors.append("duplicate .meta GUID %s -> %s" % (g, v))
    missing_cs_meta = []
    assets_dir = os.path.join(project, "Assets")
    if os.path.isdir(assets_dir):
        for root, dirs, files in os.walk(assets_dir):
            dirs.sort()
            for name in sorted(files):
                if name.endswith(".cs"):
                    full = os.path.join(root, name)
                    if not os.path.isfile(full + ".meta"):
                        missing_cs_meta.append(rel_posix(full, project))
    missing_cs_meta.sort()
    split = collections.Counter()
    for rel in missing_cs_meta:
        if rel.startswith("Assets/Scripts/Assembly-CSharp/"):
            split["Assembly-CSharp"] += 1
        elif rel.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"):
            split["Assembly-CSharp-firstpass"] += 1
        elif rel.startswith("Assets/Editor/"):
            split["Editor"] += 1
        else:
            split["other"] += 1
    if missing_cs_meta:
        warnings.append(
            "%d .cs files have no .cs.meta (owned by agent-34 / owner): %s"
            % (len(missing_cs_meta), split)
        )
    actual = {
        "meta_files_with_guid": meta_count,
        "distinct_guids": len(guid_map),
        "duplicate_guids": len(duplicates),
        "duplicates": duplicates,
        "missing_cs_meta_count": len(missing_cs_meta),
        "missing_cs_meta_split": dict(split),
        "missing_cs_meta_files": missing_cs_meta,
    }
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "warnings": warnings,
        "actual": actual,
    }


# ---------------------------------------------------------------------------
# Category: scenes (all-9-scene reference integrity)
# ---------------------------------------------------------------------------
DOC_HEADER_RE = re.compile(r"(?m)^--- !u!(\d+) &(-?\d+)(?: stripped)?\r?\n")
SCRIPT_REF_RE = re.compile(
    r"m_Script:[ \t]*\{fileID:[ \t]*(-?\d+)(?:,[ \t]*guid:[ \t]*([0-9a-f]{32}),[ \t]*type:[ \t]*(\d+))?\}"
)
GO_REF_RE = re.compile(r"m_GameObject:[ \t]*\{fileID:[ \t]*(-?\d+)\}")
NAME_RE = re.compile(r"(?m)^  m_Name:[ \t]*(.*)$")
CLASS_NAMES = {
    "1": "GameObject", "4": "Transform", "20": "Camera", "23": "MeshRenderer",
    "33": "MeshFilter", "81": "AudioListener", "82": "AudioSource",
    "108": "Light", "114": "MonoBehaviour", "120": "LineRenderer",
    "137": "SkinnedMeshRenderer", "212": "SpriteRenderer", "222": "CanvasRenderer",
    "223": "Canvas", "224": "RectTransform", "225": "CanvasGroup",
    "114": "MonoBehaviour", "1001": "PrefabInstance", "1660057539": "SceneRoots",
}


def split_docs(text):
    headers = list(DOC_HEADER_RE.finditer(text))
    docs = {}
    for i, m in enumerate(headers):
        start = m.end()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        docs[m.group(2)] = {
            "class_id": m.group(1),
            "class_name": CLASS_NAMES.get(m.group(1), "Class" + m.group(1)),
            "text": text[start:end],
        }
    return docs


def audit_scenes(project, guid_map):
    errors = []
    scenes_dir = os.path.join(project, "Assets")
    scene_files = []
    if os.path.isdir(scenes_dir):
        for root, dirs, files in os.walk(scenes_dir):
            dirs.sort()
            for name in sorted(files):
                if name.endswith(".unity"):
                    scene_files.append(rel_posix(os.path.join(root, name), project))
    scene_files.sort()
    per_scene = {}
    asset_resolution = collections.Counter()
    total_m_script = 0
    all_unresolved = []
    for rel in scene_files:
        text = read_text(os.path.join(project, *rel.split("/")))
        docs = split_docs(text)
        stats = collections.Counter()
        unresolved = []
        raw_mscript_lines = len(re.findall(r"(?m)^  m_Script:", text))
        for doc_id, doc in docs.items():
            doc_text = doc["text"]
            go_ref = GO_REF_RE.search(doc_text)
            go_id = go_ref.group(1) if go_ref else None
            go_name = None
            if go_id and go_id in docs:
                nm = NAME_RE.search(docs[go_id]["text"])
                go_name = nm.group(1).strip() if nm else None
            for m in SCRIPT_REF_RE.finditer(doc_text):
                fid, guid, typ = m.group(1), m.group(2), m.group(3)
                stats["total"] += 1
                if guid is None:
                    if fid == "0":
                        stats["scriptless_fileID0"] += 1
                        entry = {
                            "kind": "m_Script_fileID_0",
                            "scene": rel,
                            "doc_class": doc["class_id"] + ":" + doc["class_name"],
                            "doc_id": doc_id,
                            "game_object_id": go_id,
                            "game_object_name": go_name,
                        }
                        unresolved.append(entry)
                    else:
                        stats["no_guid_other"] += 1
                        entry = {
                            "kind": "m_Script_no_guid_fileID_" + fid,
                            "scene": rel,
                            "doc_class": doc["class_id"] + ":" + doc["class_name"],
                            "doc_id": doc_id,
                            "game_object_id": go_id,
                            "game_object_name": go_name,
                        }
                        unresolved.append(entry)
                    continue
                if guid in BUILTIN_GUIDS:
                    stats["builtin_guid"] += 1
                    continue
                targets = guid_map.get(guid)
                if not targets:
                    stats["unresolved_guid"] += 1
                    entry = {
                        "kind": "m_Script_unresolved_guid",
                        "scene": rel,
                        "doc_class": doc["class_id"] + ":" + doc["class_name"],
                        "doc_id": doc_id,
                        "game_object_id": go_id,
                        "game_object_name": go_name,
                        "guid": guid,
                        "fileID": fid,
                        "type": typ,
                    }
                    unresolved.append(entry)
                    continue
                target = targets[0]
                asset_resolution[target] += 1
                if target.endswith(".cs"):
                    stats["resolved_cs"] += 1
                    if fid != "11500000":
                        stats["resolved_cs_nonstandard_fileID"] += 1
                elif target.endswith(".dll"):
                    stats["resolved_dll"] += 1
                    stats["dll:" + os.path.basename(target)] += 1
                else:
                    stats["resolved_other_asset"] += 1
                    stats["other:" + target] += 1
        if raw_mscript_lines != stats["total"]:
            errors.append(
                "%s: found %d 'm_Script:' lines but parsed %d"
                % (rel, raw_mscript_lines, stats["total"])
            )
        total_m_script += stats["total"]
        per_scene[rel] = {
            "docs": len(docs),
            "m_script_total": stats["total"],
            "resolved_cs": stats["resolved_cs"],
            "resolved_dll": stats["resolved_dll"],
            "dll_breakdown": {
                k[len("dll:"):]: v for k, v in sorted(stats.items()) if k.startswith("dll:")
            },
            "builtin_guid": stats["builtin_guid"],
            "scriptless_fileID0": stats["scriptless_fileID0"],
            "unresolved_guid": stats["unresolved_guid"],
            "unresolved": unresolved,
        }
        for u in unresolved:
            errors.append(
                "%s: %s doc &%s (%s GameObject &%s %r)%s"
                % (
                    rel,
                    u["kind"],
                    u["doc_id"],
                    u["doc_class"],
                    u.get("game_object_id"),
                    u.get("game_object_name"),
                    (" guid " + u["guid"]) if "guid" in u else "",
                )
            )
        all_unresolved.extend(unresolved)

    # Scan non-scene YAML assets for unresolved non-builtin GUIDs.
    unresolved_assets = []
    asset_files_scanned = 0
    for root, dirs, files in os.walk(scenes_dir):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "Library", "Temp"))
        for name in sorted(files):
            ext = os.path.splitext(name)[1]
            if ext not in YAML_ASSET_EXTS or ext == ".unity":
                continue
            full = os.path.join(root, name)
            asset_files_scanned += 1
            text = read_text(full)
            bad = collections.Counter()
            for g in re.findall(r"guid: ([0-9a-f]{32})", text):
                if g in BUILTIN_GUIDS:
                    continue
                if g not in guid_map:
                    bad[g] += 1
            if bad:
                unresolved_assets.append({
                    "file": rel_posix(full, project),
                    "unresolved": dict(sorted(bad.items())),
                })

    # ProjectSettings/ProjectSettings.asset preloadedAssets reference check.
    ps_path = os.path.join(project, "ProjectSettings", "ProjectSettings.asset")
    preloaded_unresolved = []
    if os.path.isfile(ps_path):
        ps_text = read_text(ps_path)
        m_pre = re.search(r"(?m)^  preloadedAssets:\s*\r?\n((?:  - .*\r?\n?)*)", ps_text)
        if m_pre:
            for g in re.findall(r"guid: ([0-9a-f]{32})", m_pre.group(1)):
                if g not in BUILTIN_GUIDS and g not in guid_map:
                    preloaded_unresolved.append(g)
    if preloaded_unresolved:
        errors.append("ProjectSettings.asset preloadedAssets unresolved GUIDs: %s" % preloaded_unresolved)

    for ua in unresolved_assets:
        for g, cnt in ua["unresolved"].items():
            errors.append(
                "non-scene asset %s references unresolved GUID %s (%d refs)"
                % (ua["file"], g, cnt)
            )

    actual = {
        "scene_count": len(scene_files),
        "total_m_script": total_m_script,
        "per_scene": per_scene,
        "unresolved_total": len(all_unresolved),
        "unresolved_by_kind": dict(collections.Counter(u["kind"] for u in all_unresolved)),
        "unresolved": all_unresolved,
        "builtin_guids": BUILTIN_GUIDS,
        "asset_files_scanned_for_guids": asset_files_scanned,
        "non_scene_unresolved_assets": unresolved_assets,
        "preloaded_assets_unresolved": preloaded_unresolved,
        "resolved_targets_top": asset_resolution.most_common(24),
    }
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "warnings": [],
        "actual": actual,
    }


# ---------------------------------------------------------------------------
# Category: iossettings
# ---------------------------------------------------------------------------
def audit_iossettings(project):
    errors = []
    path = os.path.join(project, "ProjectSettings", "ProjectSettings.asset")
    checks = []
    actual = {
        "path": "ProjectSettings/ProjectSettings.asset",
        "sha256": sha256_file(path) if os.path.isfile(path) else None,
        "checks": checks,
    }
    if not os.path.isfile(path):
        errors.append("ProjectSettings/ProjectSettings.asset missing")
        return {"status": "FAIL", "errors": errors, "actual": actual}
    text = read_text(path)

    def add(key, expected, got, source, kind):
        ok = got == expected
        checks.append({
            "key": key,
            "kind": kind,
            "expected": expected,
            "actual": got,
            "ok": ok,
            "source": source,
        })
        if not ok:
            errors.append(
                "%s%s is %r, expected %r (%s)"
                % (key, "" if kind == "scalar" else "", got, expected, source)
            )

    for key, expected, source in EXPECTED_SCALARS:
        add(key, expected, ps_scalar(text, key), source, "scalar")

    for key, platform, expected, source in EXPECTED_MAPS:
        mapping = ps_map(text, key)
        got = mapping.get(platform)
        add("%s.%s" % (key, platform), expected, got, source, "map")

    gfx_items, gfx_inline = ps_list_of_maps(text, "m_BuildTargetGraphicsAPIs")
    gfx_ios = next((it for it in gfx_items if it.get("m_BuildTarget") == "iOSSupport"), None)
    gfx_prefix = "m_BuildTargetGraphicsAPIs[iOSSupport]"
    for field in ("m_BuildTarget", "m_APIs", "m_Automatic"):
        got = gfx_ios.get(field) if gfx_ios else None
        if gfx_ios is None and field == "m_BuildTarget":
            got = None
        add(
            "%s.%s" % (gfx_prefix, field),
            EXPECTED_GRAPHICS_APIS[field],
            got,
            GRAPHICS_APIS_SOURCE,
            "list",
        )
    actual["m_BuildTargetGraphicsAPIs_inline"] = gfx_inline or ""
    actual["m_BuildTargetGraphicsAPIs_entries"] = gfx_items

    tex_items, tex_inline = ps_list_of_maps(text, "m_BuildTargetDefaultTextureCompressionFormat")
    tex_ios = next((it for it in tex_items if it.get("m_BuildTarget") == "iOS"), None)
    tex_prefix = "m_BuildTargetDefaultTextureCompressionFormat[iOS]"
    for field in ("serializedVersion", "m_BuildTarget", "m_Formats"):
        got = tex_ios.get(field) if tex_ios else None
        add(
            "%s.%s" % (tex_prefix, field),
            EXPECTED_TEXTURE_COMPRESSION[field],
            got,
            TEXTURE_COMPRESSION_SOURCE,
            "list",
        )
    actual["m_BuildTargetDefaultTextureCompressionFormat_inline"] = tex_inline or ""
    actual["m_BuildTargetDefaultTextureCompressionFormat_entries"] = tex_items

    passed = sum(1 for c in checks if c["ok"])
    actual["checks_total"] = len(checks)
    actual["checks_passed"] = passed
    actual["checks_failed"] = len(checks) - passed
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "actual": actual,
    }


ALL_CATEGORIES = ("version", "buildlist", "metas", "scenes", "iossettings")


def run_audit(project, only=None):
    project = os.path.abspath(project)
    selected = [c for c in ALL_CATEGORIES if (not only or c in only)]
    report = {
        "schema": "taming.tam04.agent19.audit.v1",
        "project": project,
        "unity_expected": EXPECTED_UNITY_VERSION,
        "unity_changeset": EXPECTED_REVISION,
        "categories": {},
    }
    guid_map, meta_count = build_guid_map(project)
    if "version" in selected:
        report["categories"]["version"] = audit_version(project)
    if "buildlist" in selected:
        report["categories"]["buildlist"] = audit_buildlist(project)
    if "metas" in selected:
        report["categories"]["metas"] = audit_metas(project, guid_map, meta_count)
    if "scenes" in selected:
        report["categories"]["scenes"] = audit_scenes(project, guid_map)
    if "iossettings" in selected:
        report["categories"]["iossettings"] = audit_iossettings(project)

    summary = {
        "errors": 0,
        "warnings": 0,
        "by_category": {},
        "guid_map_meta_files": meta_count,
    }
    for name, cat in report["categories"].items():
        e = len(cat.get("errors", []))
        w = len(cat.get("warnings", []))
        summary["by_category"][name] = {
            "status": cat["status"],
            "errors": e,
            "warnings": w,
        }
        summary["errors"] += e
        summary["warnings"] += w
    report["summary"] = summary
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("project")
    parser.add_argument("--json-out", default=None)
    parser.add_argument("--only", default=None,
                        help="comma-separated subset of: " + ",".join(ALL_CATEGORIES))
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 if any selected category has errors")
    args = parser.parse_args(argv)
    only = None
    if args.only:
        only = [c.strip() for c in args.only.split(",") if c.strip()]
        unknown = [c for c in only if c not in ALL_CATEGORIES]
        if unknown:
            parser.error("unknown --only category: %s" % unknown)
    report = run_audit(args.project, only)
    if args.json_out:
        out = os.path.abspath(args.json_out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    for name, cat in report["categories"].items():
        e = len(cat.get("errors", []))
        w = len(cat.get("warnings", []))
        print("[agent19-audit] %-11s %s errors=%d warnings=%d"
              % (name, cat["status"], e, w))
        for err in cat.get("errors", []):
            print("  FAIL: " + err)
        for warn in cat.get("warnings", []):
            print("  WARN: " + warn)
    s = report["summary"]
    print("[agent19-audit] TOTAL categories=%d errors=%d warnings=%d"
          % (len(report["categories"]), s["errors"], s["warnings"]))
    if args.strict and s["errors"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
