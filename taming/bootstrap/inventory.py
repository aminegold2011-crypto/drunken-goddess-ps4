#!/usr/bin/env python3
"""Deterministic tam01 inventory for the prepared Taming Unity project.

Usage:
    python inventory.py <UnityProject dir> --out inventory.json [--check expected.json]
    python inventory.py <UnityProject dir> --export-log export.log --roslyn-json roslyn_syntax.json

Only the Python standard library is required.  The script never modifies the
project; it walks the prepared project and writes a stable JSON report used by
taming/tam01/blocker_matrix.md and by bootstrap.py --check.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys

SCHEMA = "taming-tam01-inventory-v1"
BUILTIN_GUIDS = {
    "0000000000000000e000000000000000": "unity_builtin_extra_or_default_resources",
    "0000000000000000f000000000000000": "unity_default_resources",
}
YAML_EXTS = (
    ".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
    ".overrideController", ".playable", ".mixer", ".mask", ".physicMaterial",
    ".physicsMaterial2D", ".renderTexture", ".lighting", ".flare", ".guiskin",
    ".fontsettings", ".preset", ".spriteatlas", ".shadervariants",
)
EXPECTED_PACKAGE_FOR_PLUGIN = {
    "UnityEngine.UI.dll": "com.unity.ugui",
    "Unity.TextMeshPro.dll": "com.unity.ugui",
    "Unity.InputSystem.dll": "com.unity.inputsystem",
    "Unity.InputSystem.ForUI.dll": "com.unity.inputsystem",
    "Unity.RenderPipelines.Core.Runtime.dll": "com.unity.render-pipelines.core",
    "Unity.RenderPipelines.Core.Runtime.Shared.dll": "com.unity.render-pipelines.core",
    "Unity.RenderPipelines.Universal.Runtime.dll": "com.unity.render-pipelines.universal",
    "Unity.RenderPipelines.Universal.2D.Runtime.dll": "com.unity.render-pipelines.universal",
    "Unity.RenderPipeline.Universal.ShaderLibrary.dll": "com.unity.render-pipelines.universal",
    "Unity.RenderPipelines.GPUDriven.Runtime.dll": "com.unity.render-pipelines.universal",
    "Unity.Burst.dll": "com.unity.burst",
    "Unity.Burst.Unsafe.dll": "com.unity.burst",
    "Unity.Collections.dll": "com.unity.collections",
    "Unity.Collections.LowLevel.ILSupport.dll": "com.unity.collections",
    "Unity.Mathematics.dll": "com.unity.mathematics",
    "Unity.2D.Animation.Runtime.dll": "com.unity.2d.animation",
    "Unity.2D.Common.Runtime.dll": "com.unity.2d.common",
    "Unity.2D.SpriteShape.Runtime.dll": "com.unity.2d.spriteshape",
    "System.Runtime.CompilerServices.Unsafe.dll": "com.unity.collections-or-mscorlib",
    "Unity.InternalAPIEngineBridge.001.dll": "unity-internal-engine-bridge",
    "__Generated.dll": "assetripper-generated-stub",
    "DOTween.dll": "asset-store:Demigiant.DOTween",
    "spine-csharp.dll": "asset-store:Spine.Runtime",
    "spine-unity.dll": "asset-store:Spine.Unity",
}

RE_SCRIPT_IL_WARN = re.compile(r"//IL_[0-9A-Fa-f]+")
RE_ERROR_NEAR_IL = re.compile(r"Error near IL_[0-9A-Fa-f]+")
RE_MNF = re.compile(r"Method not found @([0-9A-Fa-f]+)")
RE_EXPECTED_GOT = re.compile(r"Expected [A-Za-z0-9]+, but got")
RE_UNKNOWN_RESULT = re.compile(r"Unknown result type")
RE_BOGUS_CTOR = re.compile(r"_002Ector")
RE_UNMANAGED = re.compile(r"Console\.WriteLine\(\"Unmanaged memory (?:load|store|write)")
RE_GUID = re.compile(r"guid:\s*([0-9a-fA-F]{32})")
RE_DOC = re.compile(r"^--- !u!(\d+) &(\d+)", re.M)
RE_SCRIPT_REF = re.compile(r"m_Script:\s*\{([^}]*)\}")
RE_CS_USING = re.compile(r"^\s*using\s+(?:static\s+)?([A-Za-z0-9_.]+)\s*;", re.M)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def rel_posix(path, root):
    return os.path.relpath(path, root).replace(os.sep, "/")


def walk_assets(project):
    assets = os.path.join(project, "Assets")
    out = []
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            out.append(os.path.join(root, name))
    return out


def parse_guid_meta(path):
    try:
        head = read_text(path)[:2048]
    except OSError:
        return None
    m = re.search(r"^guid:\s*([0-9a-fA-F]{32})\s*$", head, re.M)
    return m.group(1).lower() if m else None


def classify_scripts(root, project):
    rows = []
    counts = collections.Counter()
    if not os.path.isdir(root):
        return rows, dict(counts)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if not name.endswith(".cs"):
                continue
            p = os.path.join(dirpath, name)
            raw = read_text(p)
            rel = rel_posix(p, root)
            dummy = "Dummy class." in raw
            empty = raw.strip() == ""
            il_warn = len(RE_SCRIPT_IL_WARN.findall(raw))
            err_il = len(RE_ERROR_NEAR_IL.findall(raw))
            mnf_addrs = RE_MNF.findall(raw)
            mnf = len(mnf_addrs)
            expected_got = len(RE_EXPECTED_GOT.findall(raw))
            unknown_res = len(RE_UNKNOWN_RESULT.findall(raw))
            bogus_ctor = len(RE_BOGUS_CTOR.findall(raw))
            unmanaged = len(RE_UNMANAGED.findall(raw))
            if dummy:
                category = "dummy_stub"
            elif empty:
                category = "empty_decompile_failed"
            elif err_il:
                category = "non_dummy_syntax_error"
            elif il_warn or mnf or err_il:
                category = "non_dummy_il_damaged"
            else:
                category = "non_dummy_clean_or_semantic_risk"
            counts[category] += 1
            rows.append({
                "file": rel,
                "bytes": os.path.getsize(p),
                "lines": raw.count("\n") + 1,
                "sha256": sha256_file(p),
                "category": category,
                "dummy": dummy,
                "empty": empty,
                "syntax_error_markers": err_il,
                "il_warn": il_warn,
                "method_not_found": mnf,
                "method_not_found_addresses": sorted(set(mnf_addrs)),
                "expected_got": expected_got,
                "unknown_result_type": unknown_res,
                "bogus_ctor_002Ector": bogus_ctor,
                "unmanaged_memory_markers": unmanaged,
            })
    rows.sort(key=lambda r: r["file"])
    return rows, dict(sorted(counts.items()))


def aggregate_script_rows(rows):
    def agg(pred, value=None):
        hit = [r for r in rows if pred(r)]
        if value is None:
            return {"files": len(hit), "occurrences": sum(1 for _ in hit)}
        return {"files": len(hit), "occurrences": sum(value(r) for r in hit)}

    mnf_addresses = sorted({a for r in rows for a in r["method_not_found_addresses"]})
    return {
        "total": len(rows),
        "categories": dict(sorted(collections.Counter(r["category"] for r in rows).items())),
        "dummy_stub": agg(lambda r: r["dummy"]),
        "empty_decompile_failed": {
            "files": [r["file"] for r in rows if r["empty"]],
        },
        "with_il_warnings": agg(lambda r: r["il_warn"] > 0, lambda r: r["il_warn"]),
        "with_method_not_found": {
            "files": sum(1 for r in rows if r["method_not_found"] > 0),
            "occurrences": sum(r["method_not_found"] for r in rows),
            "unique_addresses": len(mnf_addresses),
            "addresses": mnf_addresses,
        },
        "with_error_near_il": agg(lambda r: r["syntax_error_markers"] > 0, lambda r: r["syntax_error_markers"]),
        "with_expected_got": agg(lambda r: r["expected_got"] > 0, lambda r: r["expected_got"]),
        "with_unknown_result_type": agg(lambda r: r["unknown_result_type"] > 0, lambda r: r["unknown_result_type"]),
        "with_bogus_ctor_002Ector": agg(lambda r: r["bogus_ctor_002Ector"] > 0, lambda r: r["bogus_ctor_002Ector"]),
        "with_unmanaged_memory_markers": agg(lambda r: r["unmanaged_memory_markers"] > 0, lambda r: r["unmanaged_memory_markers"]),
        "syntax_error_files": [
            {"file": r["file"], "markers": r["syntax_error_markers"]}
            for r in sorted(rows, key=lambda r: (-r["syntax_error_markers"], r["file"]))
            if r["syntax_error_markers"] > 0
        ],
        "files": rows,
    }


def parse_mb_script(block):
    m = RE_SCRIPT_REF.search(block)
    if not m:
        return None
    inner = m.group(1)
    fm = re.search(r"fileID:\s*(-?\d+)", inner)
    gm = re.search(r"guid:\s*([0-9a-fA-F]{32})", inner)
    return {
        "file_id": fm.group(1) if fm else None,
        "guid": gm.group(1).lower() if gm else None,
    }


def doc_blocks(raw):
    parts = RE_DOC.split(raw)
    # parts: [header, classid, fileid, body, classid, fileid, body, ...]
    docs = []
    for i in range(1, len(parts), 3):
        docs.append((parts[i], parts[i + 1], parts[i + 2]))
    return docs


def collect_yaml_unresolved(project, guid_map):
    assets = os.path.join(project, "Assets")
    scanned = 0
    builtin = collections.Counter()
    non_builtin = collections.Counter()
    per_file = {}
    non_builtin_examples = []
    for root, dirs, files in os.walk(assets):
        dirs.sort()
        for name in sorted(files):
            if not name.endswith(YAML_EXTS):
                continue
            p = os.path.join(root, name)
            raw = read_text(p)
            scanned += 1
            miss_b = collections.Counter()
            miss_n = collections.Counter()
            for g in RE_GUID.findall(raw):
                g = g.lower()
                if g in guid_map:
                    continue
                if g in BUILTIN_GUIDS:
                    miss_b[g] += 1
                    builtin[g] += 1
                else:
                    miss_n[g] += 1
                    non_builtin[g] += 1
                    if len(non_builtin_examples) < 100:
                        non_builtin_examples.append({"file": rel_posix(p, project), "guid": g})
            if miss_b or miss_n:
                per_file[rel_posix(p, project)] = {
                    "builtin": dict(miss_b),
                    "non_builtin": dict(miss_n),
                }
    return {
        "yaml_files_scanned": scanned,
        "unresolved_builtin": dict(sorted(builtin.items())),
        "unresolved_builtin_total": sum(builtin.values()),
        "unresolved_non_builtin": dict(sorted(non_builtin.items())),
        "unresolved_non_builtin_total": sum(non_builtin.values()),
        "unresolved_non_builtin_examples": non_builtin_examples,
        "per_file": per_file,
    }


def parse_scene_file(path, project, guid_map, build_guid=None):
    raw = read_text(path)
    docs = doc_blocks(raw)
    by_id = {fid: (cid, body) for cid, fid, body in docs}
    class_counts = collections.Counter(cid for cid, fid, body in docs)

    def go_name(go_fid):
        if go_fid in by_id:
            body = by_id[go_fid][1]
            m = re.search(r"m_Name:\s*(.*)", body)
            if m:
                return m.group(1).strip()
        return None

    mbs = [(fid, body) for cid, fid, body in docs if cid == "114"]
    missing_script_refs = []
    unresolved_script_refs = []
    for fid, body in mbs:
        ref = parse_mb_script(body)
        gm = re.search(r"m_GameObject:\s*\{fileID:\s*(\d+)\}", body)
        go_fid = gm.group(1) if gm else None
        if ref is None or ref["guid"] is None or ref["file_id"] == "0":
            missing_script_refs.append({
                "fileID": fid,
                "m_Script": ref,
                "game_object_fileID": go_fid,
                "game_object_name": go_name(go_fid),
            })
            continue
        if ref["guid"] in guid_map:
            continue
        unresolved_script_refs.append({
            "fileID": fid,
            "guid": ref["guid"],
            "game_object_fileID": go_fid,
            "game_object_name": go_name(go_fid),
        })
    return {
        "bytes": os.path.getsize(path),
        "sha256": sha256_file(path),
        "docs": len(docs),
        "mono_behaviours": len(mbs),
        "doc_class_counts": dict(sorted(class_counts.items(), key=lambda kv: int(kv[0]))),
        "meta_present": os.path.isfile(path + ".meta"),
        "guid": build_guid,
        "missing_script_refs": sorted(missing_script_refs, key=lambda x: int(x["fileID"])),
        "unresolved_script_refs": sorted(unresolved_script_refs, key=lambda x: int(x["fileID"])),
    }


def parse_build_settings(project):
    path = os.path.join(project, "ProjectSettings", "EditorBuildSettings.asset")
    raw = read_text(path)
    scenes = []
    # Each scene entry: enabled, path, guid in a block beginning with "- enabled:"
    for block in re.split(r"\n\s*-\s+", raw.split("m_Scenes:")[-1])[1:]:
        pm = re.search(r"path:\s*(Assets/[^\n]+\.unity)", block)
        gm = re.search(r"guid:\s*([0-9a-fA-F]{32})", block)
        em = re.search(r"enabled:\s*(\d)", block)
        if pm:
            scenes.append({
                "path": pm.group(1).strip(),
                "guid": gm.group(1).lower() if gm else None,
                "enabled": int(em.group(1)) if em else None,
            })
    return scenes


def parse_plugin_meta(meta_path):
    txt = read_text(meta_path)
    platforms = {}
    for m in re.finditer(r"^    (\w+):\n      enabled: (\d)", txt, re.M):
        platforms[m.group(1)] = int(m.group(2))
    editor = re.search(r"\n    Editor:\n      enabled: (\d)", txt)
    return {
        "guid": parse_guid_meta(meta_path),
        "platforms": platforms,
        "editor_enabled": int(editor.group(1)) if editor else None,
        "validate_references": int(re.search(r"validateReferences:\s*(\d)", txt).group(1)) if re.search(r"validateReferences:\s*(\d)", txt) else None,
        "is_explicitly_referenced": int(re.search(r"isExplicitlyReferenced:\s*(\d)", txt).group(1)) if re.search(r"isExplicitlyReferenced:\s*(\d)", txt) else None,
        "dll_type": int(re.search(r"dllType:\s*(\d)", txt).group(1)) if re.search(r"dllType:\s*(\d)", txt) else None,
    }


def parse_export_log(path):
    if not path or not os.path.isfile(path):
        return None
    raw = read_text(path)
    decompile_failures = []
    for m in re.finditer(r"Error decompiling @([0-9A-Fa-f]+)\s+([A-Za-z0-9_.<>`$]+)", raw):
        item = m.group(1) + " " + m.group(2).strip()
        if item not in decompile_failures:
            decompile_failures.append(item)
    mb_read_failures = []
    for m in re.finditer(r"Could not read MonoBehaviour structure for `([^`]+)`\. Reason: ([^\r\n]+)", raw):
        mb_read_failures.append({"type": m.group(1), "reason": m.group(2).strip()})
    return {
        "decompile_failures": decompile_failures,
        "monobehaviour_read_failures": mb_read_failures,
    }


def build_inventory(project, export_log=None, roslyn_json=None):
    project = os.path.abspath(project)
    assets = os.path.join(project, "Assets")
    files = walk_assets(project)
    rel_files = [rel_posix(p, project) for p in files]

    # GUID map and meta files
    guid_map = {}
    meta_files = 0
    dup = collections.defaultdict(list)
    for p in files:
        if not p.endswith(".meta"):
            continue
        meta_files += 1
        g = parse_guid_meta(p)
        if g:
            target = rel_posix(p[:-5], project)
            if g in guid_map:
                dup[g].append(target)
            guid_map[g] = target

    # File type counts and assets without meta
    ext_counts = collections.Counter()
    ext_bytes = collections.Counter()
    missing_meta = []
    for p in files:
        if p.endswith(".meta"):
            continue
        rel = rel_posix(p, project)
        ext = os.path.splitext(p)[1].lower() or "<none>"
        ext_counts[ext] += 1
        ext_bytes[ext] += os.path.getsize(p)
        if not os.path.isfile(p + ".meta"):
            missing_meta.append(rel)
    missing_meta.sort()

    # Scripts
    acs_root = os.path.join(assets, "Scripts", "Assembly-CSharp")
    fp_root = os.path.join(assets, "Plugins", "Assembly-CSharp-firstpass")
    acs_rows, _ = classify_scripts(acs_root, project)
    fp_rows, _ = classify_scripts(fp_root, project)
    acs = aggregate_script_rows(acs_rows)
    fp = aggregate_script_rows(fp_rows)
    acs["root"] = rel_posix(acs_root, project)
    fp["root"] = rel_posix(fp_root, project)

    # Script references in scenes and prefabs
    cs_by_rel = {r["file"]: r for r in acs_rows}
    dll_refs = collections.Counter()
    cs_refs = collections.Counter()
    all_mb_missing = []
    all_mb_unresolved = []
    prefab_scan = {"prefabs_scanned": 0, "mono_behaviours": 0}
    for p in files:
        if p.endswith(".prefab"):
            prefab_scan["prefabs_scanned"] += 1
            raw = read_text(p)
            for cid, fid, body in doc_blocks(raw):
                if cid != "114":
                    continue
                prefab_scan["mono_behaviours"] += 1
                ref = parse_mb_script(body)
                if ref is None or ref["guid"] is None or ref["file_id"] == "0":
                    all_mb_missing.append({"file": rel_posix(p, project), "fileID": fid})
                elif ref["guid"] not in guid_map:
                    all_mb_unresolved.append({"file": rel_posix(p, project), "fileID": fid, "guid": ref["guid"]})
        if not (p.endswith(".unity") or p.endswith(".prefab")):
            continue
        raw = read_text(p)
        for cid, fid, body in doc_blocks(raw):
            if cid != "114":
                continue
            ref = parse_mb_script(body)
            if ref is None or ref["guid"] is None or ref["file_id"] == "0":
                continue
            target = guid_map.get(ref["guid"])
            if not target:
                continue
            if target.endswith(".dll"):
                dll_refs[os.path.basename(target)] += 1
            elif target.startswith("Assets/Scripts/Assembly-CSharp/") and target.endswith(".cs"):
                cs_rel = target[len("Assets/Scripts/Assembly-CSharp/"):]
                cs_refs[cs_rel] += 1
    cs_ref_categories = collections.Counter(
        cs_by_rel.get(rel, {}).get("category", "unknown") for rel in cs_refs
    )
    cs_never_referenced = len(acs_rows) - len(cs_refs)
    script_refs = {
        "distinct_cs_scripts_referenced": len(cs_refs),
        "referenced_by_category": dict(sorted(cs_ref_categories.items())),
        "unreferenced_cs_scripts": cs_never_referenced,
        "cs_scripts": {k: {"count": v, "category": cs_by_rel.get(k, {}).get("category")} for k, v in sorted(cs_refs.items())},
        "dll_scripts": dict(sorted(dll_refs.items())),
        "prefab_monobehaviour_missing_script": [x for x in all_mb_missing if x["file"].endswith(".prefab")],
        "prefab_monobehaviour_unresolved_script": [x for x in all_mb_unresolved if x["file"].endswith(".prefab")],
    }

    # Scenes
    build_scenes = parse_build_settings(project)
    scene_items = []
    disk_scenes = sorted(rel for rel in rel_files if rel.endswith(".unity"))
    listed = set()
    for idx, entry in enumerate(build_scenes):
        sp = entry["path"]
        listed.add(sp)
        p = os.path.join(project, sp.replace("/", os.sep))
        if not os.path.isfile(p):
            scene_items.append({"build_index": idx, **entry, "exists": False})
            continue
        stats = parse_scene_file(p, project, guid_map, entry["guid"])
        scene_items.append({"build_index": idx, **entry, "exists": True, **stats})
    scenes = {
        "build_scene_count": len(build_scenes),
        "build_scenes": scene_items,
        "all_scene_files": disk_scenes,
        "unlisted_scene_files": [s for s in disk_scenes if s not in listed],
        "missing_scene_files": [e["path"] for e in build_scenes if not os.path.isfile(os.path.join(project, e["path"].replace("/", os.sep)))],
        "scene_build_meta_missing": [e["path"] for e in build_scenes if not os.path.isfile(os.path.join(project, e["path"].replace("/", os.sep)) + ".meta")],
    }

    # YAML GUID refs
    guid_scan = collect_yaml_unresolved(project, guid_map)

    # Shaders and materials
    mat_shader_refs = collections.Counter()
    mat_unresolved = []
    material_rels = []
    for p in files:
        if not p.endswith(".mat"):
            continue
        material_rels.append(rel_posix(p, project))
        raw = read_text(p)
        m = re.search(r"m_Shader:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-fA-F]{32})", raw)
        if not m:
            mat_unresolved.append({"material": rel_posix(p, project), "shader_guid": None})
            continue
        g = m.group(2).lower()
        mat_shader_refs[g] += 1
        if g not in guid_map:
            mat_unresolved.append({"material": rel_posix(p, project), "shader_guid": g})
    shader_items = []
    shader_guids = {}
    for p in files:
        if not p.endswith(".shader"):
            continue
        raw = read_text(p)
        rel = rel_posix(p, project)
        meta_path = p + ".meta"
        g = parse_guid_meta(meta_path) if os.path.isfile(meta_path) else None
        if g:
            shader_guids[g] = rel
        nm = re.search(r'^\s*Shader\s+"([^"]+)"', raw, re.M)
        shader_items.append({
            "file": rel,
            "name": nm.group(1) if nm else None,
            "bytes": os.path.getsize(p),
            "sha256": sha256_file(p),
            "dummy_shader_text_exporter": "DummyShaderTextExporter" in raw,
            "has_hlsl_or_cg": ("HLSLPROGRAM" in raw or "CGPROGRAM" in raw),
            "guid": g,
            "has_meta": os.path.isfile(meta_path),
            "material_refs": mat_shader_refs.get(g, 0),
        })
    shader_items.sort(key=lambda x: x["file"])
    shaders = {
        "total": len(shader_items),
        "dummy_stub_count": sum(1 for s in shader_items if s["dummy_shader_text_exporter"]),
        "non_dummy_files": [s["file"] for s in shader_items if not s["dummy_shader_text_exporter"]],
        "with_meta": sum(1 for s in shader_items if s["has_meta"]),
        "referenced_by_materials": sum(1 for s in shader_items if s["material_refs"] > 0),
        "unreferenced_by_materials": sum(1 for s in shader_items if s["material_refs"] == 0),
        "materials_total": len(material_rels),
        "materials_unresolved_shader": mat_unresolved,
        "materials": sorted(material_rels),
        "items": shader_items,
    }

    # Plugins
    plugins_dir = os.path.join(assets, "Plugins")
    plugin_items = []
    for p in files:
        if not p.endswith(".dll"):
            continue
        rel = rel_posix(p, project)
        if not rel.startswith("Assets/Plugins/"):
            continue
        meta_path = p + ".meta"
        meta = parse_plugin_meta(meta_path) if os.path.isfile(meta_path) else None
        plugin_items.append({
            "path": rel,
            "bytes": os.path.getsize(p),
            "sha256": sha256_file(p),
            "has_meta": os.path.isfile(meta_path),
            "meta": meta,
            "expected_package_if_upm": EXPECTED_PACKAGE_FOR_PLUGIN.get(os.path.basename(p)),
        })
    plugin_items.sort(key=lambda x: x["path"])
    plugins = {
        "dll_count": len(plugin_items),
        "meta_count": sum(1 for x in plugin_items if x["has_meta"]),
        "editor_enabled_count": sum(1 for x in plugin_items if x["meta"] and x["meta"]["editor_enabled"] == 1),
        "editor_disabled_files": [x["path"] for x in plugin_items if not x["meta"] or x["meta"]["editor_enabled"] != 1],
        "any_enabled_count": sum(1 for x in plugin_items if x["meta"] and x["meta"]["platforms"].get("Any") == 1),
        "unity_consent_module_present": os.path.isfile(os.path.join(plugins_dir, "UnityEngine.UnityConsentModule.dll")),
        "firstpass_assemblyinfo_present": os.path.isfile(os.path.join(plugins_dir, "Assembly-CSharp-firstpass", "Properties", "AssemblyInfo.cs")),
        "dlls": plugin_items,
    }

    # Packages
    manifest_path = os.path.join(project, "Packages", "manifest.json")
    manifest = json.loads(read_text(manifest_path)) if os.path.isfile(manifest_path) else {}
    deps = manifest.get("dependencies", {})
    using_counter = collections.Counter()
    cs_scanned = 0
    for root in (os.path.join(assets, "Scripts"), fp_root):
        if not os.path.isdir(root):
            continue
        for dp, dns, fns in os.walk(root):
            dns.sort()
            for fn in sorted(fns):
                if not fn.endswith(".cs"):
                    continue
                cs_scanned += 1
                raw = read_text(os.path.join(dp, fn))
                for ns in RE_CS_USING.findall(raw):
                    using_counter[ns] += 1
    candidates = collections.defaultdict(list)
    for item in plugin_items:
        pkg = item["expected_package_if_upm"]
        if pkg:
            candidates[pkg].append(os.path.basename(item["path"]))
    missing_entries = [
        {"package": pkg, "evidenced_by_plugin_dlls": sorted(dlls), "in_manifest": pkg in deps}
        for pkg, dlls in sorted(candidates.items())
        if pkg not in deps
    ]
    packages = {
        "manifest_path": "Packages/manifest.json",
        "manifest_dependencies": dict(sorted(deps.items())),
        "manifest_dependency_count": len(deps),
        "packages_lock_present": os.path.isfile(os.path.join(project, "Packages", "packages-lock.json")),
        "cs_files_scanned_for_usings": cs_scanned,
        "using_namespaces": dict(using_counter.most_common()),
        "external_assemblies_in_plugins": [os.path.basename(x["path"]) for x in plugin_items],
        "manifest_missing_external_packages_inferred": missing_entries,
    }

    # Project settings snapshot (observed values only)
    pv_path = os.path.join(project, "ProjectSettings", "ProjectVersion.txt")
    unity_version = None
    if os.path.isfile(pv_path):
        m = re.search(r"m_EditorVersion:\s*(\S+)", read_text(pv_path))
        unity_version = m.group(1) if m else None
    ps_path = os.path.join(project, "ProjectSettings", "ProjectSettings.asset")
    ps_raw = read_text(ps_path) if os.path.isfile(ps_path) else ""

    def ps_value(name):
        m = re.search(r"^\s*" + re.escape(name) + r":\s*(.*)$", ps_raw, re.M)
        return m.group(1).strip() if m else None

    gs_path = os.path.join(project, "ProjectSettings", "GraphicsSettings.asset")
    gs_raw = read_text(gs_path) if os.path.isfile(gs_path) else ""
    rp = re.search(r"m_CustomRenderPipeline:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-fA-F]{32})", gs_raw)
    rp_guid = rp.group(2).lower() if rp else None
    rp_asset = guid_map.get(rp_guid) if rp_guid else None
    urp_info = {}
    if rp_asset:
        urp_path = os.path.join(project, rp_asset.replace("/", os.sep))
        if os.path.isfile(urp_path):
            urp_raw = read_text(urp_path)
            sm = re.search(r"m_Script:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-fA-F]{32})", urp_raw)
            urp_script_guid = sm.group(2).lower() if sm else None
            urp_info = {
                "asset": rp_asset,
                "script_guid": urp_script_guid,
                "script_guid_target": guid_map.get(urp_script_guid) if urp_script_guid else None,
                "renderer_data_list": [g.lower() for g in re.findall(r"- \{fileID:\s*-?\d+,\s*guid:\s*([0-9a-fA-F]{32})", urp_raw)],
            }
            urp_info["renderer_data_targets"] = [guid_map.get(g) for g in urp_info["renderer_data_list"]]

    missing_meta_cs = [r for r in missing_meta if r.endswith(".cs")]
    acs_missing_meta = [r for r in missing_meta_cs if r.startswith("Assets/Scripts/Assembly-CSharp/")]
    firstpass_missing_meta = [r for r in missing_meta_cs if r.startswith("Assets/Plugins/Assembly-CSharp-firstpass/")]
    editor_missing_meta = [r for r in missing_meta_cs if r.startswith("Assets/Editor/")]
    settings = {
        "unity_version": unity_version,
        "company_name": ps_value("companyName"),
        "product_name": ps_value("productName"),
        "bundle_version": ps_value("bundleVersion"),
        "application_identifier": ps_value("applicationIdentifier"),
        "allowed_autorotate_to_portrait": ps_value("allowedAutorotateToPortrait"),
        "allowed_autorotate_to_portrait_upside_down": ps_value("allowedAutorotateToPortraitUpsideDown"),
        "allowed_autorotate_to_landscape_right": ps_value("allowedAutorotateToLandscapeRight"),
        "allowed_autorotate_to_landscape_left": ps_value("allowedAutorotateToLandscapeLeft"),
        "default_interface_orientation": ps_value("defaultInterfaceOrientation"),
        "active_color_space": ps_value("m_ActiveColorSpace"),
        "active_input_handler": ps_value("activeInputHandler"),
        "scripting_backend": ps_value("scriptingBackend"),
        "api_compatibility_level": ps_value("apiCompatibilityLevel"),
        "api_compatibility_level_per_platform": ps_value("apiCompatibilityLevelPerPlatform"),
        "strip_engine_code": ps_value("stripEngineCode"),
        "show_unity_splash_screen": ps_value("m_ShowUnitySplashScreen"),
        "iphone_sdk_version": ps_value("iPhoneSdkVersion"),
        "target_device": ps_value("targetDevice"),
        "target_os_version": ps_value("targetOSVersion"),
        "m_custom_render_pipeline_guid": rp_guid,
        "m_custom_render_pipeline_asset": rp_asset,
        "render_pipeline_global_settings_map_empty": bool(re.search(r"m_RenderPipelineGlobalSettingsMap:\s*\{\}", gs_raw)),
        "urp_asset_info": urp_info,
        "quality_settings_custom_render_pipeline_values": sorted(set(
            re.findall(r"customRenderPipeline:\s*(\{[^}]*\})", read_text(os.path.join(project, "ProjectSettings", "QualitySettings.asset"))) if os.path.isfile(os.path.join(project, "ProjectSettings", "QualitySettings.asset")) else []
        )),
    }

    # Roslyn syntax summary if supplied
    roslyn_summary = None
    if roslyn_json and os.path.isfile(roslyn_json):
        rd = json.loads(read_text(roslyn_json))
        results = rd.get("results", [])
        diag_ids = collections.Counter()
        per_file = []
        for r in results:
            if r.get("syntax_errors"):
                ids = collections.Counter(e["id"] for e in r.get("errors", []))
                diag_ids.update(ids)
                per_file.append({"file": r["file"], "syntax_errors": r["syntax_errors"], "by_id": dict(sorted(ids.items()))})
        roslyn_summary = {
            "files": rd.get("files", len(results)),
            "files_with_syntax_errors": rd.get("files_with_syntax_errors"),
            "total_syntax_errors": rd.get("total_syntax_errors"),
            "diagnostics_by_id": dict(sorted(diag_ids.items())),
            "per_file": sorted(per_file, key=lambda x: (-x["syntax_errors"], x["file"])),
        }

    export_log_data = parse_export_log(export_log) if export_log else None
    massage_room = next((s for s in scene_items if s.get("path") == "Assets/Scenes/MassageRoom.unity"), None)
    blockers = {
        "assembly_csharp_syntax_error_files": sorted(
            r["file"] for r in acs_rows if r["category"] == "non_dummy_syntax_error"
        ),
        "assembly_csharp_empty_files": sorted(
            r["file"] for r in acs_rows if r["category"] == "empty_decompile_failed"
        ),
        "assembly_csharp_dummy_stub_files": sorted(
            r["file"] for r in acs_rows if r["category"] == "dummy_stub"
        ),
        "assembly_csharp_il_damaged_files": sorted(
            r["file"] for r in acs_rows if r["category"] == "non_dummy_il_damaged"
        ),
        "assembly_csharp_clean_or_semantic_risk_files": sorted(
            r["file"] for r in acs_rows if r["category"] == "non_dummy_clean_or_semantic_risk"
        ),
        "firstpass_syntax_error_files": sorted(
            r["file"] for r in fp_rows if r["category"] == "non_dummy_syntax_error"
        ),
        "acs_cs_without_meta": sorted(acs_missing_meta),
        "massage_room_missing_script_refs": [
            {
                "fileID": x["fileID"],
                "m_Script_fileID": x["m_Script"]["file_id"] if x["m_Script"] else None,
                "game_object_fileID": x["game_object_fileID"],
                "game_object_name": x["game_object_name"],
            }
            for x in (massage_room["missing_script_refs"] if massage_room and massage_room.get("exists") else [])
        ],
        "massage_room_unresolved_script_refs": [
            {
                "fileID": x["fileID"],
                "guid": x["guid"],
                "game_object_fileID": x["game_object_fileID"],
                "game_object_name": x["game_object_name"],
            }
            for x in (massage_room["unresolved_script_refs"] if massage_room and massage_room.get("exists") else [])
        ],
        "export_log_decompile_failures": export_log_data["decompile_failures"] if export_log_data else [],
        "export_log_monobehaviour_read_failures": [
            "%s: %s" % (x["type"], x["reason"])
            for x in (export_log_data["monobehaviour_read_failures"] if export_log_data else [])
        ],
    }

    # Summary (checked by --check against expected_inventory.json)
    summary = {
        "unity_version": unity_version,
        "assets_files": len(files),
        "meta_files": meta_files,
        "unique_guids": len(guid_map),
        "duplicate_guid_count": len(dup),
        "assets_without_meta": len(missing_meta),
        "cs_without_meta": len(missing_meta_cs),
        "acs_cs_without_meta": len(acs_missing_meta),
        "firstpass_cs_without_meta": len(firstpass_missing_meta),
        "editor_cs_without_meta": len(editor_missing_meta),
        "acs_scripts_total": acs["total"],
        "acs_dummy_stub": acs["categories"].get("dummy_stub", 0),
        "acs_empty_decompile_failed": acs["categories"].get("empty_decompile_failed", 0),
        "acs_non_dummy_syntax_error": acs["categories"].get("non_dummy_syntax_error", 0),
        "acs_non_dummy_il_damaged": acs["categories"].get("non_dummy_il_damaged", 0),
        "acs_non_dummy_clean_or_semantic_risk": acs["categories"].get("non_dummy_clean_or_semantic_risk", 0),
        "acs_il_warning_files": acs["with_il_warnings"]["files"],
        "acs_il_warning_occurrences": acs["with_il_warnings"]["occurrences"],
        "acs_method_not_found_files": acs["with_method_not_found"]["files"],
        "acs_method_not_found_occurrences": acs["with_method_not_found"]["occurrences"],
        "acs_method_not_found_unique_addresses": acs["with_method_not_found"]["unique_addresses"],
        "acs_error_near_il_files": acs["with_error_near_il"]["files"],
        "acs_error_near_il_occurrences": acs["with_error_near_il"]["occurrences"],
        "acs_expected_got_files": acs["with_expected_got"]["files"],
        "acs_expected_got_occurrences": acs["with_expected_got"]["occurrences"],
        "acs_unknown_result_type_files": acs["with_unknown_result_type"]["files"],
        "acs_unknown_result_type_occurrences": acs["with_unknown_result_type"]["occurrences"],
        "firstpass_scripts_total": fp["total"],
        "firstpass_dummy_stub": fp["categories"].get("dummy_stub", 0),
        "firstpass_syntax_error_files": len(fp["syntax_error_files"]),
        "firstpass_il_warning_files": fp["with_il_warnings"]["files"],
        "firstpass_method_not_found_occurrences": fp["with_method_not_found"]["occurrences"],
        "cs_scripts_referenced_by_scene_or_prefab": len(cs_refs),
        "cs_scripts_unreferenced": cs_never_referenced,
        "prefabs_scanned": prefab_scan["prefabs_scanned"],
        "shader_total": shaders["total"],
        "shader_dummy_stub": shaders["dummy_stub_count"],
        "shader_with_meta": shaders["with_meta"],
        "shader_referenced_by_materials": shaders["referenced_by_materials"],
        "shader_unreferenced_by_materials": shaders["unreferenced_by_materials"],
        "material_total": shaders["materials_total"],
        "material_unresolved_shader": len(shaders["materials_unresolved_shader"]),
        "yaml_files_scanned": guid_scan["yaml_files_scanned"],
        "unresolved_builtin_e000": guid_scan["unresolved_builtin"].get("0000000000000000e000000000000000", 0),
        "unresolved_builtin_f000": guid_scan["unresolved_builtin"].get("0000000000000000f000000000000000", 0),
        "unresolved_non_builtin_refs": guid_scan["unresolved_non_builtin_total"],
        "unresolved_non_builtin_guids": len(guid_scan["unresolved_non_builtin"]),
        "build_scene_count": scenes["build_scene_count"],
        "scene_missing_script_refs": sum(len(s.get("missing_script_refs", [])) for s in scene_items),
        "scene_unresolved_script_refs": sum(len(s.get("unresolved_script_refs", [])) for s in scene_items),
        "plugin_dll_count": plugins["dll_count"],
        "plugin_meta_count": plugins["meta_count"],
        "plugin_editor_enabled_count": plugins["editor_enabled_count"],
        "manifest_dependency_count": packages["manifest_dependency_count"],
    }

    inventory = {
        "schema": SCHEMA,
        "project": {
            "unity_version": unity_version,
            "files_total_under_assets": len(files),
            "file_type_counts": dict(sorted(ext_counts.items())),
            "file_type_bytes": dict(sorted(ext_bytes.items())),
            "meta_files": meta_files,
            "unique_guids": len(guid_map),
            "duplicate_guids": {k: v for k, v in sorted(dup.items())},
            "assets_without_meta": missing_meta,
            "cs_without_meta": missing_meta_cs,
            "acs_cs_without_meta": acs_missing_meta,
            "firstpass_cs_without_meta": firstpass_missing_meta,
            "editor_cs_without_meta": editor_missing_meta,
            "build_scenes_from_editorbuildsettings": [
                {"path": s["path"], "guid": s["guid"], "enabled": s["enabled"]} for s in build_scenes
            ],
        },
        "scripts": {
            "assembly_csharp": acs,
            "assembly_csharp_firstpass": fp,
            "references": script_refs,
        },
        "shaders": shaders,
        "guids": guid_scan,
        "scenes": scenes,
        "plugins": plugins,
        "packages": packages,
        "project_settings": settings,
        "export_log": export_log_data,
        "roslyn_syntax": roslyn_summary,
        "blockers": blockers,
        "summary": summary,
    }
    return inventory


def print_summary(inv):
    s = inv["summary"]
    print("== tam01 inventory summary ==")
    for k in s:
        print("%-46s %s" % (k, s[k]))
    print("\nnon-dummy Assembly-CSharp files:")
    for r in inv["scripts"]["assembly_csharp"]["files"]:
        if r["category"] != "dummy_stub":
            print("  %-46s %-32s syn=%-2d ilw=%-3d mnf=%-3d exp=%-3d unk=%-2d" % (
                r["file"], r["category"], r["syntax_error_markers"], r["il_warn"],
                r["method_not_found"], r["expected_got"], r["unknown_result_type"]))
    print("\nobjects without .meta:")
    for x in inv["project"]["assets_without_meta"]:
        print("  " + x)
    print("\nscene summary:")
    for sc in inv["scenes"]["build_scenes"]:
        if sc.get("exists"):
            print("  [%d] %-62s docs=%-5d MB=%-4d missingScript=%d unresolvedScript=%d" % (
                sc["build_index"], sc["path"], sc["docs"], sc["mono_behaviours"],
                len(sc["missing_script_refs"]), len(sc["unresolved_script_refs"])))
            for x in sc["unresolved_script_refs"]:
                print("        unresolved guid=%s MB &%s GO &%s %r" % (
                    x["guid"], x["fileID"], x["game_object_fileID"], x["game_object_name"]))
            for x in sc["missing_script_refs"]:
                print("        missing m_Script MB &%s GO &%s %r" % (
                    x["fileID"], x["game_object_fileID"], x["game_object_name"]))
    print("\nplugins: %d dlls, %d meta with Editor enabled" % (
        s["plugin_dll_count"], s["plugin_editor_enabled_count"]))
    print("packages: %d manifest dependencies (built-in modules only)" % s["manifest_dependency_count"])


def subset_match(expected, actual, path=""):
    mismatches = []
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return ["%s: expected dict, got %r" % (path or "<root>", type(actual).__name__)]
        for k, v in expected.items():
            if k not in actual:
                mismatches.append("%s.%s: missing in actual" % (path, k))
                continue
            mismatches.extend(subset_match(v, actual[k], (path + "." + k) if path else k))
        return mismatches
    if isinstance(expected, list):
        if expected != actual:
            mismatches.append("%s: expected %r, got %r" % (path, expected, actual))
        return mismatches
    if expected != actual:
        mismatches.append("%s: expected %r, got %r" % (path, expected, actual))
    return mismatches


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project", help="prepared UnityProject directory")
    ap.add_argument("--out", default="-", help="inventory JSON output ('-' for stdout only)")
    ap.add_argument("--check", default=None, help="expected_inventory.json subset to verify")
    ap.add_argument("--export-log", default=None, help="optional export.log for decompile error evidence")
    ap.add_argument("--roslyn-json", default=None, help="optional Roslyn syntax JSON to embed")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.isdir(os.path.join(args.project, "Assets")):
        print("ERROR: %s does not look like a Unity project (Assets/ missing)" % args.project, file=sys.stderr)
        return 2
    inv = build_inventory(args.project, export_log=args.export_log, roslyn_json=args.roslyn_json)
    if args.out and args.out != "-":
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(inv, f, indent=2, sort_keys=False)
            f.write("\n")
    if not args.quiet:
        print_summary(inv)
    if args.check:
        expected = json.loads(read_text(args.check))
        mismatches = subset_match(expected, inv, "")
        if mismatches:
            print("\nCHECK FAILED (%d mismatches):" % len(mismatches), file=sys.stderr)
            for m in mismatches:
                print("  " + m, file=sys.stderr)
            return 1
        print("\nCHECK OK: %s matches expected inventory baseline" % os.path.basename(args.check))
    return 0


if __name__ == "__main__":
    sys.exit(main())
