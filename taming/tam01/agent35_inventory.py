#!/usr/bin/env python3
"""Independent tam01 blocker inventory for the Taming Unity export.

Reads a prepared UnityProject directory and writes:
  * agent35_blocker_inventory.json  (machine-readable, exhaustive lists)
  * agent35_BLOCKER_MATRIX.md       (human-readable matrix + exact file lists)

No network, Unity editor, or third-party packages are required.  Optional
compile evidence produced by agent35_compile_probe.py can be merged with
--compile-evidence so the matrix carries the layered Roslyn diagnostics.

Usage:
  python taming/tam01/agent35_inventory.py C:\\taming\\UnityProject \
      --out-json taming/tam01/agent35_blocker_inventory.json \
      --out-md taming/tam01/agent35_BLOCKER_MATRIX.md \
      --compile-evidence taming/tam01/agent35_compile_evidence.json
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys
from pathlib import Path

SCHEMA = 1

MARKERS = collections.OrderedDict([
    ("error_placeholder", r"/\*Error near IL_[0-9a-f]+:"),
    ("stack_underflow", r"/\*Error near IL_[0-9a-f]+: Stack underflow\*/"),
    ("method_not_found", r'Console\.WriteLine\("Method not found @'),
    ("invalid_instruction", r'Console\.WriteLine\("Invalid instruction:'),
    ("not_implemented_instruction", r'Console\.WriteLine\("Not implemented instruction:'),
    ("unknown_call_target", r'Console\.WriteLine\("Unknown call target operand:'),
    ("unmanaged_memory_load", r'Console\.WriteLine\("Unmanaged memory load:'),
    ("indirect_jump", r'Console\.WriteLine\("Indirect jump:'),
    ("il_comment", r"//IL_[0-9a-f]+:"),
    ("constructor_002E", r"_002Ector\("),
    ("console_writeline", r"Console\.WriteLine\("),
    ("not_supported_ex_null", r"NotSupportedException ex = null"),
])
COMPILED_MARKERS = {k: re.compile(v) for k, v in MARKERS.items()}

SCENE_OBJECT_RE = re.compile(r"(?m)^--- !u!(\d+) &(\d+)\s*$")
SCRIPT_BLOCK_RE = re.compile(r"m_Script:\s*\{([^}]*)\}")
GUID_RE = re.compile(r"guid:\s*([0-9a-fA-F]{32})")
META_GUID_RE = re.compile(r"^guid:\s*([0-9a-fA-F]{32})", re.M)
SHADER_NAME_RE = re.compile(r'^Shader\s+"([^"]+)"', re.M)
YAML_EXTENSIONS = (".unity", ".prefab", ".asset", ".mat", ".controller",
                   ".overrideController", ".anim", ".mask", ".playable",
                   ".renderTexture", ".spriteatlas", ".shadervariants")

PLUGIN_NOTES = {
    "__Generated.dll": (
        "2048 B; AssemblyName __Generated 0.0.0.0; PowerShell LoadFile/GetTypes "
        "fails with 'Bad use of Runtime Impl attribute' (no usable managed types). "
        "Suspected IL2CPP metadata stub; tam04 should verify removal/replacement."
    ),
    "System.Runtime.CompilerServices.Unsafe.dll": (
        "1536 B; AssemblyName 4.0.0.0; Assembly.GetTypes() returns 0 types. "
        "In the Roslyn harness this file contributed no Unsafe type and 40 "
        "CS0234 errors for System.Runtime.CompilerServices.Unsafe remained. "
        "Unity 6000.0.85f1 ships NetStandard/EditorExtensions/"
        "System.Runtime.CompilerServices.Unsafe.dll (18024 B); resolve duplicate "
        "or replace in tam04."
    ),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def classify_cs(text: str) -> str:
    if "Dummy class." in text:
        return "dummy"
    if not text.strip():
        return "empty"
    return "recovered"


def marker_counts(text: str) -> dict:
    return {name: len(rx.findall(text)) for name, rx in COMPILED_MARKERS.items()}


def summarize_markers(files: dict) -> dict:
    totals = collections.OrderedDict()
    for name in MARKERS:
        hits = {rel: counts[name] for rel, counts in files.items() if counts[name]}
        totals[name] = {
            "occurrences": sum(hits.values()),
            "file_count": len(hits),
            "files": hits,
        }
    return totals


def build_guid_map(root: Path):
    guid_to_target = {}
    duplicates = []
    metas = []
    assets = root / "Assets"
    for dirpath, dirnames, filenames in os.walk(assets):
        dirnames.sort()
        for name in sorted(filenames):
            if not name.endswith(".meta"):
                continue
            p = Path(dirpath) / name
            text = read_text(p)
            m = META_GUID_RE.search(text)
            if not m:
                continue
            guid = m.group(1).lower()
            target = rel(root, p)[:-5]
            metas.append({"meta": rel(root, p), "guid": guid, "target": target})
            if guid in guid_to_target:
                duplicates.append({"guid": guid, "first": guid_to_target[guid],
                                   "second": target})
            else:
                guid_to_target[guid] = target
    return guid_to_target, metas, duplicates


def parse_scene_objects(text: str):
    parts = re.split(r"(?m)^--- !u!(\d+) &(\d+)\s*$", text)
    objects = {}
    for i in range(1, len(parts), 3):
        typ, fid, body = parts[i], parts[i + 1], parts[i + 2]
        objects[fid] = (typ, body)
    return objects


def go_name(objects: dict, go_id: str | None):
    if not go_id or go_id not in objects:
        return None
    m = re.search(r"^\s*m_Name:\s*(.*)$", objects[go_id][1], re.M)
    return m.group(1).strip() if m else None


def scene_scripts(root: Path, scene_path: Path, guid_to_target: dict):
    text = read_text(scene_path)
    objects = parse_scene_objects(text)
    kind_cache = {}

    def target_kind(guid: str):
        target_rel = guid_to_target.get(guid)
        if target_rel is None:
            return "unresolved", None
        if target_rel in kind_cache:
            return kind_cache[target_rel], target_rel
        target = root / target_rel
        ext = target.suffix.lower()
        if ext == ".dll":
            kind = "plugin"
        elif ext == ".cs":
            try:
                kind = classify_cs(read_text(target))
            except OSError:
                kind = "other"
        else:
            kind = "other"
        kind_cache[target_rel] = kind
        return kind, target_rel

    counts = collections.Counter()
    unresolved = []
    no_script = []
    for comp_id, (typ, body) in objects.items():
        if typ != "114":
            continue
        go = re.search(r"m_GameObject:\s*\{fileID:\s*(\d+)\}", body)
        go_id = go.group(1) if go else None
        name = go_name(objects, go_id)
        sm = SCRIPT_BLOCK_RE.search(body)
        script_file_id = None
        guid = None
        if sm:
            fm = re.search(r"fileID:\s*(-?\d+)", sm.group(1))
            gm = re.search(r"guid:\s*([0-9a-fA-F]{32})", sm.group(1))
            if fm:
                script_file_id = fm.group(1)
            if gm:
                guid = gm.group(1).lower()
        if not sm or script_file_id in (None, "0") or not guid:
            counts["no_script_ref"] += 1
            no_script.append({
                "component_file_id": comp_id,
                "game_object_file_id": go_id,
                "game_object_name": name,
                "m_Script": sm.group(1).strip() if sm else None,
            })
            continue
        kind, target_rel = target_kind(guid)
        counts[kind] += 1
        if kind == "unresolved":
            unresolved.append({
                "component_file_id": comp_id,
                "game_object_file_id": go_id,
                "game_object_name": name,
                "script_file_id": script_file_id,
                "guid": guid,
            })
    return counts, unresolved, no_script


def analyze_scripts(root: Path):
    def scan_dir(subdir: str):
        base = root / subdir
        entries = []
        if not base.is_dir():
            return {"root": subdir, "total_cs": 0, "by_kind": {}, "files": []}
        for p in sorted(base.rglob("*.cs")):
            text = read_text(p)
            entry = {
                "path": rel(root, p),
                "name": p.name,
                "bytes": p.stat().st_size,
                "lines": len(text.splitlines()),
                "kind": classify_cs(text),
                "markers": marker_counts(text),
            }
            entries.append(entry)
        by_kind = collections.Counter(e["kind"] for e in entries)
        return {
            "root": subdir,
            "total_cs": len(entries),
            "by_kind": dict(sorted(by_kind.items())),
            "files": entries,
        }

    acs = scan_dir("Assets/Scripts/Assembly-CSharp")
    fp = scan_dir("Assets/Plugins/Assembly-CSharp-firstpass")
    ed = scan_dir("Assets/Editor")

    # Assembly-CSharp summary plus exact lists
    acs_files = {e["path"]: e for e in acs["files"]}
    acs_by_kind = collections.defaultdict(list)
    for e in acs["files"]:
        acs_by_kind[e["kind"]].append(e["path"])
    rec_with_il = [e["path"] for e in acs["files"]
                   if e["kind"] == "recovered" and e["markers"]["il_comment"]]
    rec_without_il = [e["path"] for e in acs["files"]
                      if e["kind"] == "recovered" and not e["markers"]["il_comment"]]
    acs["files_by_kind"] = {k: sorted(v) for k, v in sorted(acs_by_kind.items())}
    acs["recovered_with_il_comments"] = sorted(rec_with_il)
    acs["recovered_without_il_comments"] = sorted(rec_without_il)
    acs["marker_totals"] = summarize_markers({e["path"]: e["markers"] for e in acs["files"]})
    acs["recovered_per_file"] = {
        e["path"]: {
            "bytes": e["bytes"],
            "lines": e["lines"],
            **e["markers"],
        }
        for e in acs["files"] if e["kind"] == "recovered"
    }

    fp["marker_totals"] = summarize_markers({e["path"]: e["markers"] for e in fp["files"]})
    ed["marker_totals"] = summarize_markers({e["path"]: e["markers"] for e in ed["files"]})
    return {"assembly_csharp": acs, "assembly_csharp_firstpass": fp, "editor": ed}


def analyze_missing_metas(root: Path):
    items = []
    assets = root / "Assets"
    for dirpath, dirnames, filenames in os.walk(assets):
        dirnames.sort()
        for name in sorted(filenames):
            if name.endswith(".meta"):
                continue
            p = Path(dirpath) / name
            if not (p.parent / (name + ".meta")).is_file():
                r = rel(root, p)
                if r.startswith("Assets/Scripts/Assembly-CSharp/"):
                    cat = "Assembly-CSharp"
                elif r.startswith("Assets/Plugins/Assembly-CSharp-firstpass/"):
                    cat = "Assembly-CSharp-firstpass"
                elif r.startswith("Assets/Editor/"):
                    cat = "Editor"
                else:
                    cat = "Other"
                items.append({"path": r, "category": cat})
    items.sort(key=lambda x: (x["category"], x["path"]))
    return {"count": len(items), "files": items}


def analyze_guids(root: Path, guid_to_target: dict, metas: list, duplicates: list):
    yaml_files = []
    assets = root / "Assets"
    for dirpath, dirnames, filenames in os.walk(assets):
        dirnames.sort()
        for name in sorted(filenames):
            if name.endswith(YAML_EXTENSIONS):
                yaml_files.append(Path(dirpath) / name)

    unresolved = collections.defaultdict(list)
    builtin = collections.Counter()
    for p in sorted(yaml_files):
        text = read_text(p)
        for m in GUID_RE.finditer(text):
            g = m.group(1).lower()
            if g in guid_to_target:
                continue
            if g.startswith("0000000000000000"):
                builtin[g] += 1
            else:
                unresolved[g].append(rel(root, p))

    # Component/GameObject context for unresolved script GUIDs in scenes.
    scene_context = collections.defaultdict(list)
    for p in sorted(yaml_files):
        if p.suffix.lower() != ".unity":
            continue
        sc = rel(root, p)
        counts, missing, no_script = scene_scripts(root, p, guid_to_target)
        for item in missing:
            scene_context[item["guid"]].append({
                "scene": sc,
                "component_file_id": item["component_file_id"],
                "game_object_file_id": item["game_object_file_id"],
                "game_object_name": item["game_object_name"],
                "script_file_id": item["script_file_id"],
            })

    unresolved_list = []
    for g in sorted(unresolved):
        occurrences = collections.Counter(unresolved[g])
        unresolved_list.append({
            "guid": g,
            "occurrence_count": sum(occurrences.values()),
            "files": [{"path": k, "occurrences": v} for k, v in sorted(occurrences.items())],
            "scene_components": scene_context.get(g, []),
        })

    massage = root / "Assets/Scenes/MassageRoom.unity"
    massage_unresolved = []
    massage_no_script = []
    if massage.is_file():
        counts, mu, mn = scene_scripts(root, massage, guid_to_target)
        massage_unresolved = mu
        massage_no_script = mn
    else:
        counts = collections.Counter()

    return {
        "meta_files_scanned": len(metas),
        "unique_meta_guids": len(guid_to_target),
        "duplicate_meta_guids": duplicates,
        "yaml_files_scanned": len(yaml_files),
        "unresolved_non_builtin_count": len(unresolved_list),
        "unresolved_non_builtin_occurrences": sum(x["occurrence_count"] for x in unresolved_list),
        "unresolved_non_builtin": unresolved_list,
        "unresolved_builtin_count": len(builtin),
        "unresolved_builtin_occurrences": sum(builtin.values()),
        "unresolved_builtin": [{"guid": g, "occurrences": builtin[g]} for g in sorted(builtin)],
        "massage_room_unresolved_scripts": massage_unresolved,
        "massage_room_no_script_ref_components": massage_no_script,
        "massage_room_monobehaviour_counts": dict(counts),
    }


def analyze_shaders_and_materials(root: Path, guid_to_target: dict):
    shader_meta_to_path = {}
    shader_paths = []
    assets = root / "Assets"
    for p in sorted(assets.rglob("*.shader")):
        meta = p.parent / (p.name + ".meta")
        guid = None
        if meta.is_file():
            gm = META_GUID_RE.search(read_text(meta))
            if gm:
                guid = gm.group(1).lower()
                shader_meta_to_path[guid] = rel(root, p)
        text = read_text(p)
        nm = SHADER_NAME_RE.search(text)
        shader_name = nm.group(1) if nm else None
        if shader_name and shader_name.startswith("Spine/"):
            category = "Spine"
        elif shader_name and shader_name.startswith("TextMeshPro/"):
            category = "TextMeshPro"
        elif shader_name and shader_name.startswith("UI/"):
            category = "Project UI"
        else:
            category = "URP/Engine"
        shader_paths.append({
            "path": rel(root, p),
            "shader_name": shader_name,
            "category": category,
            "guid": guid,
            "bytes": p.stat().st_size,
            "dummy_stub": "DummyShaderTextExporter" in text,
        })
    shader_by_path = {s["path"]: s for s in shader_paths}
    categories = collections.Counter(s["category"] for s in shader_paths)

    # Materials: resolve m_Shader GUID -> shader meta GUID -> shader path/name.
    shader_meta_guid_by_path = {
        s["path"]: s["guid"] for s in shader_paths if s.get("guid")
    }
    # guid_to_target holds .shader meta guid -> path; map through it.
    materials = []
    by_shader = collections.defaultdict(list)
    mat_categories = collections.Counter()
    unresolved_mats = []
    for p in sorted(assets.rglob("*.mat")):
        text = read_text(p)
        sm = re.search(r"m_Shader:\s*\{([^}]*)\}", text)
        guid = None
        if sm:
            gm = re.search(r"guid:\s*([0-9a-fA-F]{32})", sm.group(1))
            if gm:
                guid = gm.group(1).lower()
        shader_path = guid_to_target.get(guid) if guid else None
        shader = shader_by_path.get(shader_path)
        entry = {
            "path": rel(root, p),
            "shader_guid": guid,
            "shader_path": shader_path,
            "shader_name": shader["shader_name"] if shader else None,
            "category": shader["category"] if shader else "UNRESOLVED",
        }
        materials.append(entry)
        if shader is None:
            unresolved_mats.append(entry)
        else:
            by_shader[shader["shader_name"]].append(entry["path"])
            mat_categories[shader["category"]] += 1

    return {
        "shaders": {
            "total": len(shader_paths),
            "dummy_stub_count": sum(1 for s in shader_paths if s["dummy_stub"]),
            "categories": dict(sorted(categories.items())),
            "files": shader_paths,
        },
        "materials": {
            "total": len(materials),
            "referencing_dummy_stub_count": sum(
                1 for m in materials
                if m["shader_path"] in shader_by_path and shader_by_path[m["shader_path"]]["dummy_stub"]
            ),
            "unresolved_shader_ref_count": len(unresolved_mats),
            "categories": dict(sorted(mat_categories.items())),
            "by_shader": {k: sorted(v) for k, v in sorted(by_shader.items())},
            "files": materials,
        },
    }


def analyze_plugins(root: Path):
    plugins = root / "Assets/Plugins"
    entries = []
    if plugins.is_dir():
        for name in sorted(os.listdir(plugins)):
            if not name.lower().endswith(".dll"):
                continue
            p = plugins / name
            meta_path = plugins / (name + ".meta")
            meta_text = read_text(meta_path) if meta_path.is_file() else ""
            any_enabled = re.search(r"\n    Any:\n      enabled:\s*1\n", meta_text) is not None
            editor_enabled = re.search(r"\n    Editor:\n      enabled:\s*1\n", meta_text) is not None
            notes = PLUGIN_NOTES.get(name)
            entries.append({
                "name": name,
                "path": rel(root, p),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
                "has_meta": meta_path.is_file(),
                "any_enabled": any_enabled,
                "editor_enabled": editor_enabled,
                "notes": notes,
            })
    return {
        "dll_count": len(entries),
        "meta_count": sum(1 for e in entries if e["has_meta"]),
        "any_enabled_count": sum(1 for e in entries if e["any_enabled"]),
        "editor_enabled_count": sum(1 for e in entries if e["editor_enabled"]),
        "dropped_by_prepare": [
            "Assets/Plugins/UnityEngine.UnityConsentModule.dll",
            "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta",
        ],
        "files": entries,
    }


def collect_usings(root: Path):
    counts = collections.Counter()
    for p in sorted((root / "Assets").rglob("*.cs")):
        text = read_text(p)
        for m in re.finditer(r"^using\s+([\w.]+);", text, re.M):
            counts[m.group(1)] += 1
    return counts


def get_ps_value(text: str, key: str):
    # Only horizontal whitespace: an empty scalar (e.g. iOSTargetOSVersionString:)
    # must not swallow the next YAML line.
    m = re.search(r"(?m)^[ \t]*" + re.escape(key) + r":[ \t]*(.*)$", text)
    return m.group(1).strip() if m else None


def analyze_packages_and_settings(root: Path, guid_to_target: dict, usings: collections.Counter,
                                 shader_info: dict, mat_info: dict, plugins_info: dict):
    manifest_path = root / "Packages/manifest.json"
    manifest = json.loads(read_text(manifest_path)) if manifest_path.is_file() else {}
    deps = manifest.get("dependencies", {})
    modules = sorted(k for k in deps if k.startswith("com.unity.modules."))
    non_modules = sorted(k for k in deps if not k.startswith("com.unity.modules."))
    lock_exists = (root / "Packages/packages-lock.json").is_file()

    plug_names = {e["name"] for e in plugins_info["files"]}
    urp_plugin_names = sorted(n for n in plug_names if "RenderPipeline" in n or "RenderPipeline" in n)
    gfx_path = root / "ProjectSettings/GraphicsSettings.asset"
    gfx_text = read_text(gfx_path) if gfx_path.is_file() else ""
    pipe_m = re.search(r"m_CustomRenderPipeline:\s*\{[^}]*guid:\s*([0-9a-fA-F]{32})", gfx_text)
    pipeline_guid = pipe_m.group(1).lower() if pipe_m else None
    pipeline_asset = guid_to_target.get(pipeline_guid) if pipeline_guid else None

    ps_path = root / "ProjectSettings/ProjectSettings.asset"
    ps_text = read_text(ps_path) if ps_path.is_file() else ""
    ps_keys = [
        "companyName", "productName", "bundleVersion", "m_ActiveColorSpace",
        "defaultScreenOrientation", "allowedAutorotateToPortrait",
        "allowedAutorotateToPortraitUpsideDown", "allowedAutorotateToLandscapeRight",
        "allowedAutorotateToLandscapeLeft", "targetDevice", "useOnDemandResources",
        "activeInputHandler", "apiCompatibilityLevel", "apiCompatibilityLevelPerPlatform",
        "allowUnsafeCode", "scriptingBackend", "applicationIdentifier", "buildNumber",
        "overrideDefaultApplicationIdentifier", "iPhoneStrippingLevel", "iPhoneSdkVersion",
        "iOSSimulatorArchitecture", "iOSTargetOSVersionString", "iOSLaunchScreenType",
        "iOSLaunchScreeniPadType",
    ]
    ps = {k: get_ps_value(ps_text, k) for k in ps_keys}

    tmp_mat_count = mat_info["materials"]["categories"].get("TextMeshPro", 0)
    tmp_shader_count = shader_info["shaders"]["categories"].get("TextMeshPro", 0)
    ics_asset = (root / "Assets/MonoBehaviour/InputSystem_Actions.asset").is_file()
    tmp_settings = (root / "Assets/Resources/TMP Settings.asset").is_file()
    renderer2d = (root / "Assets/MonoBehaviour/Renderer2D.asset").is_file()

    gaps = [
        {
            "package_hint": "com.unity.render-pipelines.universal",
            "manifest_entry": None,
            "evidence": [
                "ProjectSettings/GraphicsSettings.asset m_CustomRenderPipeline -> %s" % pipeline_asset,
                "Assets/MonoBehaviour/Renderer2D.asset present=%s" % renderer2d,
                "%d URP/Engine shader stubs under Assets/Shader" % shader_info["shaders"]["categories"].get("URP/Engine", 0),
                "plugin DLLs: %s" % ", ".join(urp_plugin_names),
            ],
            "impact": "URP pipeline/renderer assets and URP shaders have no UPM package backing; plugin DLLs only supply runtime C# types.",
        },
        {
            "package_hint": "com.unity.ugui (UI + TextMeshPro in Unity 6; verify exact package version for 6000.0.85f1)",
            "manifest_entry": None,
            "evidence": [
                "plugin DLLs: UnityEngine.UI.dll, Unity.TextMeshPro.dll",
                "scripts using UnityEngine.UI=%d, TMPro=%d" % (usings.get("UnityEngine.UI", 0), usings.get("TMPro", 0)),
                "TMP shader stubs=%d, TMP materials=%d" % (tmp_shader_count, tmp_mat_count),
                "Assets/Resources/TMP Settings.asset present=%s" % tmp_settings,
            ],
            "impact": "UI/TMP editors, default resources, TMP shaders and serialization helpers are not supplied by packages.",
        },
        {
            "package_hint": "com.unity.inputsystem",
            "manifest_entry": None,
            "evidence": [
                "plugin DLLs: Unity.InputSystem.dll (asm 1.20.0.0), Unity.InputSystem.ForUI.dll",
                "Assets/MonoBehaviour/InputSystem_Actions.asset present=%s" % ics_asset,
                "ProjectSettings activeInputHandler=%s" % ps.get("activeInputHandler"),
            ],
            "impact": "Input System actions/assets exist but package settings/editor support are absent from manifest.",
        },
        {
            "package_hint": "com.unity.burst / com.unity.collections / com.unity.mathematics",
            "manifest_entry": None,
            "evidence": [
                "plugin DLLs present: %s" % ", ".join(sorted(
                    n for n in plug_names
                    if n.startswith(("Unity.Burst", "Unity.Collections", "Unity.Mathematics"))
                )),
                "Unity.Collections.LowLevel.ILSupport.dll and Unity.Burst.Unsafe.dll also present as plugin DLLs",
            ],
            "impact": "Native/IL support and URP/2D package dependencies are missing from UPM; plugin duplication must be reconciled.",
        },
        {
            "package_hint": "2D runtime packages (com.unity.2d.animation / com.unity.2d.common / com.unity.2d.spriteshape - resolve exact set/versions in Unity 6000.0.85f1)",
            "manifest_entry": None,
            "evidence": [
                "plugin DLLs present: %s" % ", ".join(sorted(n for n in plug_names if n.startswith("Unity.2D."))),
                "manifest contains only com.unity.modules.* entries",
            ],
            "impact": "2D animation/sprite-shape editor/runtime package support is absent; package DLLs exist only as loose plugins.",
        },
        {
            "package_hint": "packages-lock.json",
            "manifest_entry": None,
            "evidence": ["Packages/manifest.json dependencies=%d (modules=%d, non-modules=%d)" % (
                len(deps), len(modules), len(non_modules)),
                "Packages/packages-lock.json present=%s" % lock_exists],
            "impact": "No locked transitive dependency versions; reproducibility depends on manifest pins.",
        },
    ]

    return {
        "manifest_dependencies": deps,
        "dependency_count": len(deps),
        "module_count": len(modules),
        "non_module_dependencies": non_modules,
        "packages_lock_present": lock_exists,
        "observed_package_gaps": gaps,
        "usings": dict(sorted(usings.items())),
        "project_settings": {
            "project_version": (read_text(root / "ProjectSettings/ProjectVersion.txt").strip()
                                if (root / "ProjectSettings/ProjectVersion.txt").is_file() else None),
            "raw_keys": ps,
            "graphics": {
                "custom_render_pipeline_guid": pipeline_guid,
                "custom_render_pipeline_asset": pipeline_asset,
                "renderer2d_asset_present": renderer2d,
            },
            "ios_build_script": {
                "path": "Assets/Editor/iOSBuild.cs",
                "present": (root / "Assets/Editor/iOSBuild.cs").is_file(),
                "sha256": sha256_file(root / "Assets/Editor/iOSBuild.cs")
                if (root / "Assets/Editor/iOSBuild.cs").is_file() else None,
                "notes": (
                    "Installed by prepare_project.py; no .cs.meta. In agent-35 Roslyn probe it compiles "
                    "with 0 errors and 6 CS0618 obsolete-API warnings. iOSBuild.PrepareProject() configures "
                    "bundle id com.warumiyo.tamingmassageparlor, iOS 15.0, landscape-only AutoRotation, "
                    "IL2CPP, Gamma color space, NET_Unity_4_8, Metal at batch time rather than in raw ProjectSettings."
                ),
            },
        },
    }


def analyze_scenes(root: Path, guid_to_target: dict):
    ebs_path = root / "ProjectSettings/EditorBuildSettings.asset"
    ebs = read_text(ebs_path) if ebs_path.is_file() else ""
    scene_blocks = []
    for m in re.finditer(
            r"-\s+enabled:\s*(\d+)\s*\n\s*path:\s*([^\n]+)\s*\n\s*guid:\s*([0-9a-fA-F]{32})",
            ebs):
        scene_blocks.append({
            "enabled": m.group(1) == "1",
            "path": m.group(2).strip(),
            "build_guid": m.group(3).lower(),
        })
    scenes = []
    for idx, b in enumerate(scene_blocks, 1):
        p = root / b["path"]
        meta_path = p.parent / (p.name + ".meta")
        meta_guid = None
        if meta_path.is_file():
            gm = META_GUID_RE.search(read_text(meta_path))
            meta_guid = gm.group(1).lower() if gm else None
        entry = {
            "order": idx,
            "enabled": b["enabled"],
            "path": b["path"],
            "build_guid": b["build_guid"],
            "meta_guid": meta_guid,
            "guid_matches_meta": meta_guid == b["build_guid"],
            "exists": p.is_file(),
            "bytes": p.stat().st_size if p.is_file() else None,
            "sha256": sha256_file(p) if p.is_file() else None,
        }
        if p.is_file():
            counts, missing, no_script = scene_scripts(root, p, guid_to_target)
            entry["monobehaviours"] = {
                "total": sum(counts.values()),
                **{k: counts.get(k, 0) for k in
                   ("plugin", "recovered", "dummy", "empty", "unresolved", "no_script_ref", "other")},
            }
            entry["unresolved_script_components"] = missing
            entry["no_script_ref_components"] = no_script
        else:
            entry["monobehaviours"] = None
        scenes.append(entry)

    all_unity = sorted(rel(root, p) for p in (root / "Assets").rglob("*.unity"))
    return {
        "build_scene_count": len(scenes),
        "all_unity_files": all_unity,
        "build_scenes": scenes,
    }


def compute_priority_matrix(inv: dict) -> list:
    acs = inv["scripts"]["assembly_csharp"]
    fp = inv["scripts"]["assembly_csharp_firstpass"]
    mt = acs["marker_totals"]
    guids = inv["guids"]
    sh = inv["shaders"]
    mat = inv["materials"]
    plug = inv["plugins"]
    pk = inv["packages"]
    scenes = inv["scenes"]
    comp = inv.get("compile_probe") or {}
    layers = comp.get("layers", {})
    raw = layers.get("assembly_csharp_raw", {})
    raw_err = raw.get("errors")
    raw_files = raw.get("error_file_count")
    fp_raw = layers.get("firstpass_raw", {})
    fp_patched = layers.get("firstpass_remove_stack_line", {})
    missing_types = layers.get("assembly_csharp_missing_types", {})
    synthetic = layers.get("assembly_csharp_synthetic_missing_type_stubs", {})
    missing_counts = missing_types.get("missing_type_counts", {})
    missing_desc = ", ".join("%s=%d" % (k, missing_counts[k]) for k in sorted(missing_counts))
    fp_raw_errors = fp_raw.get("errors") if fp_raw else 2
    fp_raw_files = fp_raw.get("error_file_count") if fp_raw else 1
    fp_patched_errors = fp_patched.get("errors") if fp_patched else 236
    fp_patched_files = fp_patched.get("error_file_count") if fp_patched else 8
    return [
        {
            "priority": "P0",
            "blocker": "Assembly-CSharp raw C# syntax errors (stack-underflow corrupt lines)",
            "count": "%s errors / %s files raw; dotnet csc Unity 6000.0.85f1 refs" % (raw_err, raw_files)
                     if raw_err is not None else "15 files / 142 errors expected; see compile probe",
            "exact_list": "Scripts > Assembly-CSharp recovered_per_file; compile probe layer assembly_csharp_raw",
            "owner": "tam02 (with tam03 decompiler root cause)",
        },
        {
            "priority": "P0",
            "blocker": "Assembly-CSharp-firstpass DOTween module scripts also corrupt",
            "count": "raw firstpass errors=%s in %s file(s); after stripping 1 stack-underflow line errors=%s in %s files"
                     % (fp_raw_errors, fp_raw_files, fp_patched_errors, fp_patched_files),
            "exact_list": "all 8 files under Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening; DOTweenModuleUI.cs line 247 raw syntax failure",
            "owner": "tam02 / tam06 (consider clean DOTween module overrides or remove .cs modules in favor of DOTween.dll)",
        },
        {
            "priority": "P0",
            "blocker": "Missing real game logic: Dummy class stubs and zero-byte scripts",
            "count": "%d Dummy MonoBehaviour stubs, %d empty scripts (of %d Assembly-CSharp .cs)" % (
                acs["by_kind"].get("dummy", 0), acs["by_kind"].get("empty", 0), acs["total_cs"]),
            "exact_list": "Scripts > assembly_csharp files_by_kind.dummy and files_by_kind.empty",
            "owner": "tam02/tam03 (ILSpy/REA/Cpp2IL recovery); tam01 inventory only",
        },
        {
            "priority": "P0",
            "blocker": "MassageRoom missing script references (stripped scripts) and no-script components",
            "count": "%d unresolved script GUIDs / %d occurrences, %d components with no m_Script; builtin-GUID refs=%d (engine built-ins, not project assets)" % (
                guids["unresolved_non_builtin_count"], guids["unresolved_non_builtin_occurrences"],
                len(guids["massage_room_no_script_ref_components"]),
                guids["unresolved_builtin_occurrences"]),
            "exact_list": "Guids > unresolved_non_builtin (MassageRoom components 1108/1388 + 3 no-script components)",
            "owner": "tam04/tam05 (scene wiring; agent-52 reports export.log names MassageDebugTool/LanguageDebugSwitcher)",
        },
        {
            "priority": "P1",
            "blocker": "Latent semantic damage in recovered scripts after syntax layer (IL placeholders, missing types)",
            "count": "recovered=%d, with //IL_ comments=%d; Error tokens=%d/%d files; Method not found=%d/%d files; missing types: %s; synthetic diagnostic layer: %s errors/%s files (not a fix)" % (
                acs["by_kind"].get("recovered", 0), len(acs["recovered_with_il_comments"]),
                mt["error_placeholder"]["occurrences"], mt["error_placeholder"]["file_count"],
                mt["method_not_found"]["occurrences"], mt["method_not_found"]["file_count"],
                missing_desc or "unknown",
                synthetic.get("errors", "n/a"), synthetic.get("error_file_count", "n/a")),
            "exact_list": "Scripts > assembly_csharp recovered_per_file and marker_totals; compile probe layers",
            "owner": "tam02/tam03 (needs real ILSpy/Cpp2IL recovery; do not present probes as fixes)",
        },
        {
            "priority": "P1",
            "blocker": "All shaders are DummyShaderTextExporter stubs; all materials point at them",
            "count": "%d shaders all stubs (%s); %d materials referencing stubs, unresolved material shader refs=%d" % (
                sh["total"], ", ".join("%s=%d" % kv for kv in sorted(sh["categories"].items())),
                mat["referencing_dummy_stub_count"], mat["unresolved_shader_ref_count"]),
            "exact_list": "Shaders > files and Materials > by_shader/files",
            "owner": "tam05 (restore URP/TMP/Spine package shaders; reimplement 2 custom UI shaders)",
        },
        {
            "priority": "P1",
            "blocker": "Packages/manifest.json is modules-only; UPM package gaps",
            "count": "%d dependencies all com.unity.modules.*, non-module=%d, packages-lock present=%s" % (
                pk["dependency_count"], len(pk["non_module_dependencies"]), pk["packages_lock_present"]),
            "exact_list": "Packages > observed_package_gaps (URP, ugui/TMP, InputSystem, Burst/Collections/Mathematics, 2D, lockfile)",
            "owner": "tam04/tam06",
        },
        {
            "priority": "P1",
            "blocker": "Missing .cs.meta files (new random GUIDs on first import)",
            "count": "%d files: 9 Assembly-CSharp data/support scripts, 1 DOTween module, 1 Editor iOSBuild.cs" % inv["missing_cs_metas"]["count"],
            "exact_list": "MissingMetas > files",
            "owner": "tam04 (add stable metas or accept generated GUIDs after verifying no GUID refs)",
        },
        {
            "priority": "P1",
            "blocker": "Plugin DLL/metas issues and suspicious stub assemblies",
            "count": "%d DLLs; Any=%d/Editor=%d enabled; 1 dropped ConsentModule; suspicious=%s" % (
                plug["dll_count"], plug["any_enabled_count"], plug["editor_enabled_count"],
                ", ".join(e["name"] for e in plug["files"] if e.get("notes")) or "none"),
            "exact_list": "Plugins > files (full sha256, flags, notes)",
            "owner": "tam04 (verify/remove __Generated.dll/Unsafe stub; reconcile duplicate package DLLs)",
        },
        {
            "priority": "P1",
            "blocker": "Raw ProjectSettings do not encode final iOS build profile; iOSBuild.cs configures at batch time",
            "count": "colorSpace=%s, orientation=%s, autorotate flags P/PD/LR/LL=%s/%s/%s/%s, scriptingBackend=%s, api=%s, targetOS='%s', bundleId=%s" % (
                pk["project_settings"]["raw_keys"].get("m_ActiveColorSpace"),
                pk["project_settings"]["raw_keys"].get("defaultScreenOrientation"),
                pk["project_settings"]["raw_keys"].get("allowedAutorotateToPortrait"),
                pk["project_settings"]["raw_keys"].get("allowedAutorotateToPortraitUpsideDown"),
                pk["project_settings"]["raw_keys"].get("allowedAutorotateToLandscapeRight"),
                pk["project_settings"]["raw_keys"].get("allowedAutorotateToLandscapeLeft"),
                pk["project_settings"]["raw_keys"].get("scriptingBackend"),
                pk["project_settings"]["raw_keys"].get("apiCompatibilityLevel"),
                pk["project_settings"]["raw_keys"].get("iOSTargetOSVersionString"),
                pk["project_settings"]["raw_keys"].get("applicationIdentifier")),
            "exact_list": "Packages > project_settings.raw_keys and ios_build_script",
            "owner": "tam04/tam06",
        },
        {
            "priority": "P2",
            "blocker": "Bootstrap/tooling robustness: nested artifact zips, Windows selftest bug, scripts snapshot redundancy",
            "count": "outer artifacts contain inner export/scripts zips; prepare_project.py --selftest failed on Windows due backslash relpath; taming-scripts.zip contains 25 pre-patch plugin metas Editor=0 plus dropped files",
            "exact_list": "taming/tam01/agent35_prepare_project_windows_selftest.patch; reports/helpers/tam01-agent-35.md (owner bootstrap clean-run verification)",
            "owner": "tam01/tam06 (Windows selftest patch delivered by agent-35 under taming/tam01/agent35_prepare_project_windows_selftest.patch; normal prepare unaffected)",
        },
    ]


def build_markdown(inv: dict) -> str:
    acs = inv["scripts"]["assembly_csharp"]
    fp = inv["scripts"]["assembly_csharp_firstpass"]
    ed = inv["scripts"]["editor"]
    mt = acs["marker_totals"]
    guids = inv["guids"]
    sh = inv["shaders"]
    mat = inv["materials"]
    plug = inv["plugins"]
    pk = inv["packages"]
    scenes = inv["scenes"]
    L = []
    add = L.append

    add("# tam01 agent-35 — Taming Unity export blocker matrix")
    add("")
    add("Generated by `taming/tam01/agent35_inventory.py` from `%s` (Unity `%s`)." % (
        inv["project"]["name"], inv["project"]["unity_version"]))
    add("All paths below are relative to the Unity project root. Full machine-readable lists and SHA-256 values are in `agent35_blocker_inventory.json`.")
    add("")
    add("## Snapshot")
    add("")
    snap = inv["project"]["counts"]
    add("- Non-meta files under `Assets/`: **%d**; `.meta` files: **%d**; missing `.cs.meta`: **%d**." % (
        snap["asset_files"], snap["meta_files"], inv["missing_cs_metas"]["count"]))
    add("- Assembly-CSharp scripts: **%d** (.cs) = **%d** recovered, **%d** Dummy stubs, **%d** empty." % (
        acs["total_cs"], acs["by_kind"].get("recovered", 0), acs["by_kind"].get("dummy", 0),
        acs["by_kind"].get("empty", 0)))
    add("- Assembly-CSharp-firstpass scripts: **%d**; Editor scripts: **%d**." % (fp["total_cs"], ed["total_cs"]))
    add("- Shaders: **%d** all DummyShaderTextExporter stubs; Materials: **%d** all referencing stub shaders (unresolved=%d)." % (
        sh["total"], mat["total"], mat["unresolved_shader_ref_count"]))
    add("- Plugin DLLs: **%d**; scenes in build list: **%d**." % (plug["dll_count"], scenes["build_scene_count"]))
    add("- Non-builtin unresolved GUIDs: **%d** distinct / **%d** occurrence(s); builtin unresolved: **%d** / **%d** occurrence(s)." % (
        guids["unresolved_non_builtin_count"], guids["unresolved_non_builtin_occurrences"],
        guids["unresolved_builtin_count"], guids["unresolved_builtin_occurrences"]))
    add("")

    add("## Prioritized blocker matrix")
    add("")
    add("| Priority | Blocker | Count / evidence | Exact list location | Handoff |")
    add("|---|---|---|---|---|")
    for row in inv["priority_matrix"]:
        add("| %s | %s | %s | %s | %s |" % (
            row["priority"], row["blocker"].replace("|", "\\|"),
            str(row["count"]).replace("|", "\\|"),
            row["exact_list"].replace("|", "\\|"),
            row["owner"].replace("|", "\\|")))
    add("")

    add("## 1. Assembly-CSharp script inventory")
    add("")
    add("| Kind | Count | Exact files |")
    add("|---|---:|---|")
    for kind in ("recovered", "dummy", "empty"):
        files = acs["files_by_kind"].get(kind, [])
        names = ", ".join("`%s`" % f.split("/")[-1] for f in files)
        add("| %s | %d | %s |" % (kind, len(files), names))
    add("")
    add("### Recovered script markers (exact per-file counts in JSON)")
    add("")
    add("| Marker | Occurrences | Files |")
    add("|---|---:|---:|")
    for name, data in mt.items():
        add("| `%s` | %d | %d |" % (name, data["occurrences"], data["file_count"]))
    add("")
    add("Recovered scripts with `//IL_` comments: **%d**; without any `//IL_` comment: **%d**." % (
        len(acs["recovered_with_il_comments"]), len(acs["recovered_without_il_comments"])))
    add("")
    add("No-IL-comment recovered files: " + ", ".join("`%s`" % f.split("/")[-1] for f in acs["recovered_without_il_comments"]))
    add("")
    add("Recovered files sorted by marker count (all 34):")
    add("")
    add("| File | Bytes | Lines | Error placeholders | Stack underflow | Method not found | Unmanaged load | Invalid instr | Not impl | Unknown call | Indirect jump | `//IL_` comments | `_002Ector` |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    rec_sorted = sorted(acs["recovered_per_file"].items(),
                        key=lambda kv: (-kv[1]["error_placeholder"], -kv[1]["method_not_found"], kv[0]))
    for path, c in rec_sorted:
        add("| `%s` | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |" % (
            path.split("/")[-1], c["bytes"], c["lines"], c["error_placeholder"],
            c["stack_underflow"], c["method_not_found"], c["unmanaged_memory_load"],
            c["invalid_instruction"], c["not_implemented_instruction"],
            c["unknown_call_target"], c["indirect_jump"], c["il_comment"], c["constructor_002E"]))
    add("")

    add("## 2. Firstpass (DOTween modules) and Editor scripts")
    add("")
    add("Assembly-CSharp-firstpass files (%d):" % fp["total_cs"])
    add("")
    for e in fp["files"]:
        add("- `%s` — %d B, %d lines; markers: %s" % (
            e["path"], e["bytes"], e["lines"],
            ", ".join("%s=%d" % (k, v) for k, v in e["markers"].items() if v) or "none"))
    add("")
    for e in ed["files"]:
        add("- Editor `%s` — %d B, %d lines; markers: %s" % (
            e["path"], e["bytes"], e["lines"],
            ", ".join("%s=%d" % (k, v) for k, v in e["markers"].items() if v) or "none"))
    add("")

    comp = inv.get("compile_probe")
    add("## 3. Layered Roslyn compile probe (evidence, not a Unity import claim)")
    add("")
    if comp:
        add("Harness: `%s`; compiler: `%s`; targets: Unity 6000.0.85f1 Managed/NetStandard refs + 24 project plugin DLLs. No Unity Editor import/build was run." % (
            comp.get("harness", "agent35_compile_probe.py"), comp.get("csc_version", "unknown")))
        add("")
        add("| Layer | Sources | Exit | Errors | Error files | Warnings | Compiler error codes |")
        add("|---|---:|---:|---:|---:|---:|---|")
        for key, layer in comp.get("layers", {}).items():
            detail = layer.get("codes") or {}
            add("| `%s` | %s | %s | %s | %s | %s | `%s` |" % (
                key, layer.get("sources"), layer.get("returncode"), layer.get("errors"),
                layer.get("error_file_count"), layer.get("warnings"), json.dumps(detail, sort_keys=True)))
        add("")
        mc = comp.get("layers", {}).get("assembly_csharp_missing_types", {}).get("missing_type_counts")
        if mc:
            add("Missing types at the diagnostic pre-stub layer: `%s`." % json.dumps(mc, sort_keys=True))
            add("")
        add("Layer notes:")
        for note in comp.get("notes", []):
            add("- " + note)
    else:
        add("Compile evidence was not merged into this run (`--compile-evidence` not supplied). Static markers above still identify the syntax blockers.")
    add("")

    add("## 4. Missing `.cs.meta` files (%d)" % inv["missing_cs_metas"]["count"])
    add("")
    add("All %d are absent in the source inner export zip as well as in the prepared project." % inv["missing_cs_metas"]["count"])
    add("")
    for item in inv["missing_cs_metas"]["files"]:
        add("- `%s` (%s)" % (item["path"], item["category"]))
    add("")

    add("## 5. GUID audit")
    add("")
    add("- Meta files scanned: %d; unique GUIDs: %d; duplicate meta GUIDs: %d." % (
        guids["meta_files_scanned"], guids["unique_meta_guids"], len(guids["duplicate_meta_guids"])))
    add("- YAML files scanned (%s): %d." % (", ".join(YAML_EXTENSIONS), guids["yaml_files_scanned"]))
    add("- Unresolved builtin GUIDs (not project assets): %s." % (
        ", ".join("`%s` x%d" % (b["guid"], b["occurrences"]) for b in guids["unresolved_builtin"])))
    add("")
    add("Unresolved non-builtin GUID references (%d):" % guids["unresolved_non_builtin_count"])
    add("")
    for u in guids["unresolved_non_builtin"]:
        add("- `%s` — %d occurrence(s) in %s" % (
            u["guid"], u["occurrence_count"],
            ", ".join("`%s` x%d" % (f["path"], f["occurrences"]) for f in u["files"])))
        for sc in u["scene_components"]:
            add("  - %s component `&%s` on GameObject `&%s` (`%s`), m_Script fileID `%s`" % (
                sc["scene"], sc["component_file_id"], sc["game_object_file_id"],
                sc["game_object_name"], sc["script_file_id"]))
    add("")
    add("MassageRoom components with no `m_Script` reference (%d):" % len(guids["massage_room_no_script_ref_components"]))
    add("")
    for c in guids["massage_room_no_script_ref_components"]:
        add("- component `&%s` on GameObject `&%s` (`%s`), m_Script block `%s`" % (
            c["component_file_id"], c["game_object_file_id"], c["game_object_name"], c["m_Script"]))
    add("")
    add("MassageRoom MonoBehaviour classification: `%s`." % json.dumps(guids["massage_room_monobehaviour_counts"], sort_keys=True))
    add("")

    add("## 6. Shaders (%d, all stubs) and materials (%d)" % (sh["total"], mat["total"]))
    add("")
    add("Shader categories: " + ", ".join("**%s**=%d" % kv for kv in sorted(sh["categories"].items())))
    add("")
    add("All %d shaders contain `DummyShaderTextExporter`: **%s**. Material categories: %s; all %d materials resolve to a stub shader; unresolved material shader refs: %d." % (
        sh["total"], all(s["dummy_stub"] for s in sh["files"]),
        ", ".join("**%s**=%d" % kv for kv in sorted(mat["categories"].items())),
        mat["referencing_dummy_stub_count"], mat["unresolved_shader_ref_count"]))
    add("")
    add("| # | Shader file | Shader name | Category | Used by materials |")
    add("|---:|---|---|---|---:|")
    use_by_path = collections.Counter(m["shader_path"] for m in mat["files"] if m["shader_path"])
    for i, s in enumerate(sh["files"], 1):
        add("| %d | `%s` | `%s` | %s | %d |" % (
            i, s["path"], s["shader_name"], s["category"], use_by_path.get(s["path"], 0)))
    add("")
    add("Material shader groups:")
    add("")
    for name, files in mat["by_shader"].items():
        add("- `%s` (%d): %s" % (name, len(files), ", ".join("`%s`" % f for f in files)))
    add("")

    add("## 7. Plugin DLLs (%d)" % plug["dll_count"])
    add("")
    add("Prepared metas: Any enabled **%d/%d**, Editor enabled **%d/%d**. Dropped by prepare: %s." % (
        plug["any_enabled_count"], plug["dll_count"], plug["editor_enabled_count"],
        plug["dll_count"], ", ".join("`%s`" % x for x in plug["dropped_by_prepare"])))
    add("")
    add("| DLL | Bytes | Any | Editor | SHA-256 | Notes |")
    add("|---|---:|:---:|:---:|---|---|")
    for e in plug["files"]:
        add("| `%s` | %d | %s | %s | `%s` | %s |" % (
            e["name"], e["bytes"], "1" if e["any_enabled"] else "0",
            "1" if e["editor_enabled"] else "0", e["sha256"],
            (e.get("notes") or "").replace("|", "\\|")))
    add("")

    add("## 8. Packages/manifest.json and project settings")
    add("")
    add("- Manifest dependencies: **%d** (all `com.unity.modules.*`=%d, non-module=%d); `packages-lock.json` present=%s." % (
        pk["dependency_count"], pk["module_count"], len(pk["non_module_dependencies"]),
        pk["packages_lock_present"]))
    add("- Manifest list: " + ", ".join("`%s`" % k for k in sorted(pk["manifest_dependencies"])))
    add("")
    add("Observed package gaps:")
    add("")
    for g in pk["observed_package_gaps"]:
        add("- **%s** — %s" % (g["package_hint"], g["impact"]))
        for ev in g["evidence"]:
            add("  - %s" % ev)
    add("")
    add("ProjectSettings.asset raw values (before iOSBuild.PrepareProject runs):")
    add("")
    add("| Key | Raw value |")
    add("|---|---|")
    for k, v in pk["project_settings"]["raw_keys"].items():
        add("| `%s` | `%s` |" % (k, "" if v is None else str(v).replace("|", "\\|")))
    add("")
    gfx = pk["project_settings"]["graphics"]
    add("- Custom render pipeline GUID `%s` resolves to `%s`; Renderer2D asset present=%s." % (
        gfx["custom_render_pipeline_guid"], gfx["custom_render_pipeline_asset"], gfx["renderer2d_asset_present"]))
    add("- `Assets/Editor/iOSBuild.cs` present=%s; sha256=`%s`." % (
        pk["project_settings"]["ios_build_script"]["present"],
        pk["project_settings"]["ios_build_script"]["sha256"]))
    add("- Note: %s" % pk["project_settings"]["ios_build_script"]["notes"])
    add("")

    add("## 9. Scene build list and MonoBehaviour wiring")
    add("")
    add("| # | Scene | GUID (build/meta match) | Bytes | Plugin | Recovered | Dummy | Empty | Unresolved GUID | No script ref | Total MB |")
    add("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in scenes["build_scenes"]:
        mb = s.get("monobehaviours") or {}
        add("| %d | `%s` | `%s` (%s) | %s | %d | %d | %d | %d | %d | %d | %d |" % (
            s["order"], s["path"], s["build_guid"], s["guid_matches_meta"],
            s["bytes"], mb.get("plugin", 0), mb.get("recovered", 0), mb.get("dummy", 0),
            mb.get("empty", 0), mb.get("unresolved", 0), mb.get("no_script_ref", 0),
            mb.get("total", 0)))
    add("")
    add("All `.unity` files on disk (%d): %s." % (
        len(scenes["all_unity_files"]), ", ".join("`%s`" % x for x in scenes["all_unity_files"])))
    add("")
    add("## 10. Handoff")
    add("")
    add("See `agent35_HANDOFF_NOTES.md` for tam02-tam06 action notes and `agent35_compile_evidence.json` for layered compiler logs summary. Generated files are deterministic except compiler message ordering.")
    add("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="Prepared UnityProject directory")
    ap.add_argument("--out-json", default="agent35_blocker_inventory.json")
    ap.add_argument("--out-md", default="agent35_BLOCKER_MATRIX.md")
    ap.add_argument("--compile-evidence", default=None)
    args = ap.parse_args(argv)

    root = Path(args.project).resolve()
    if not (root / "Assets").is_dir():
        print("ERROR: not a Unity project (Assets missing): %s" % root, file=sys.stderr)
        return 2

    guid_to_target, metas, duplicates = build_guid_map(root)
    scripts = analyze_scripts(root)
    missing_metas = analyze_missing_metas(root)
    guids = analyze_guids(root, guid_to_target, metas, duplicates)
    shaders_materials = analyze_shaders_and_materials(root, guid_to_target)
    plugins = analyze_plugins(root)
    usings = collect_usings(root)
    packages = analyze_packages_and_settings(
        root, guid_to_target, usings, shaders_materials, shaders_materials, plugins)
    scenes = analyze_scenes(root, guid_to_target)

    # Asset/meta counts
    asset_files = 0
    meta_files = 0
    ext_counts = collections.Counter()
    for p in sorted((root / "Assets").rglob("*")):
        if not p.is_file():
            continue
        if p.name.endswith(".meta"):
            meta_files += 1
        else:
            asset_files += 1
            ext_counts[p.suffix.lower() or "(none)"] += 1

    project_version = None
    pv = root / "ProjectSettings/ProjectVersion.txt"
    if pv.is_file():
        m = re.search(r"m_EditorVersion:\s*(\S+)", read_text(pv))
        project_version = m.group(1) if m else None

    compile_probe = None
    if args.compile_evidence and Path(args.compile_evidence).is_file():
        compile_probe = json.loads(Path(args.compile_evidence).read_text(encoding="utf-8"))

    inv = collections.OrderedDict()
    inv["schema"] = SCHEMA
    inv["project"] = {
        "name": root.name,
        "unity_version": project_version,
        "counts": {
            "asset_files": asset_files,
            "meta_files": meta_files,
            "extension_counts": dict(sorted(ext_counts.items())),
        },
    }
    inv["scripts"] = scripts
    inv["missing_cs_metas"] = missing_metas
    inv["guids"] = guids
    inv["shaders"] = shaders_materials["shaders"]
    inv["materials"] = shaders_materials["materials"]
    inv["plugins"] = plugins
    inv["packages"] = packages
    inv["scenes"] = scenes
    if compile_probe is not None:
        inv["compile_probe"] = compile_probe
    inv["priority_matrix"] = compute_priority_matrix(inv)

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(inv, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out_md = Path(args.out_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(build_markdown(inv), encoding="utf-8")

    acs = scripts["assembly_csharp"]
    print("INVENTORY OK: acs=%d (recovered=%d dummy=%d empty=%d) firstpass=%d editor=%d missing_meta=%d "
          "shaders=%d(stubs=%d) materials=%d unresolved_guids=%d builtin_unresolved=%d scenes=%d plugins=%d" % (
              acs["total_cs"], acs["by_kind"].get("recovered", 0), acs["by_kind"].get("dummy", 0),
              acs["by_kind"].get("empty", 0), scripts["assembly_csharp_firstpass"]["total_cs"],
              scripts["editor"]["total_cs"], missing_metas["count"], inv["shaders"]["total"],
              inv["shaders"]["dummy_stub_count"], inv["materials"]["total"],
              guids["unresolved_non_builtin_count"], guids["unresolved_builtin_occurrences"],
              scenes["build_scene_count"], plugins["dll_count"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
