#!/usr/bin/env python3
"""Deterministic tam01 deep-dive audit (agent-25 slice).

Audits a UnityProject assembled by prepare_project.py plus, optionally, the raw
AssetRipper export tree, the export zip and the export's GameAssemblies folder.
It writes a stable JSON evidence file (sorted keys/lists, no timestamps) and
prints a short summary. No binaries are copied; only derived counts/hashes.

Usage:
  python audit.py --project C:/taming/UnityProject \
      --export C:/taming/export-inner/taming/ExportedProject \
      --aux C:/taming/export-inner/taming/AuxiliaryFiles/GameAssemblies \
      --export-zip C:/taming/export/taming-unity-export.zip \
      --out taming/tam01/agent25/blocker_matrix.json

Sections:
  project      file/extension counts
  scripts      Assembly-CSharp / firstpass / editor script classification
  guid_graph   .meta map, missing/orphan metas, GUID refs, unresolved detail
  plugins      Assets/Plugins DLL hashes + .dll.meta import flags
  packages     manifest.json vs original PerformanceTestRunInfo dependencies
  shaders      59 shader stubs, material->shader usage, unused/custom shaders
  settings     ProjectSettings vs iOSBuild.cs expectations, scenes, pipeline refs
  overlay      export tree vs prepared project (dropped/added/mojibake names)
  zip_flags    non-ASCII zip entries lacking the UTF-8 flag (mojibake cause)
  blockers     prioritized blocker matrix with counts and handoff targets
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys
import zipfile

SCHEMA = "dg.taming.tam01.agent25_audit.v1"
EXPECTED_UNITY_VERSION = "6000.0.85f1"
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
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".psd", ".tga", ".bmp", ".gif", ".ico", ".exr",
    ".hdr", ".ttf", ".otf", ".ttc", ".woff", ".woff2", ".wav", ".ogg", ".mp3",
    ".dll", ".so", ".a", ".mp4", ".webm", ".mov", ".fbx", ".bin", ".dat",
    ".ress", ".resource", ".pdf", ".zip", ".gz", ".unitypackage",
}
SCRIPT_MARKERS = {
    "error_near_il": "/*Error near IL_",
    "stack_underflow": "Stack underflow",
    "method_not_found": "Method not found",
    "unmanaged_memory_load": "Unmanaged memory load",
    "indirect_call": "Indirect call",
    "constructor_not_found": "Constructor not found",
    "getCurDomain": "getCurDomain",
    "displayclass": "_003C_003Ec__DisplayClass",
    "il_diagnostic_comment": "//IL_",
    "expected_o_but_got": "Expected O, but got",
    "unknown_result_type": "Unknown result type",
}
VOID_OBJ_RE = re.compile(r"void\s+\w+\s*=\s*/\*Error near IL_")
GUID_RE = re.compile(r"^guid:\s*([0-9a-f]{32})\s*$", re.M)
GUID_REF_RE = re.compile(r"guid:\s*([0-9a-f]{32})")
DOC_SPLIT_RE = re.compile(r"(?m)^--- !u!(\d+) &(\d+)(?: stripped)?\s*$")
MSCRIPT_RE = re.compile(
    r"m_Script:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}")


def rel(path, base):
    return os.path.relpath(path, base).replace(os.sep, "/")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_files(base):
    out = []
    for root, dirs, files in os.walk(base):
        dirs.sort()
        for name in sorted(files):
            out.append(os.path.join(root, name))
    return out


def read_text(path):
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        if b"\x00" in raw[:8192]:
            return None
        return raw.decode("utf-8", errors="replace")
    except OSError:
        return None


def classify_cs(path):
    text = read_text(path)
    if text is None:
        text = ""
    info = {
        "bytes": os.path.getsize(path),
        "dummy": "Dummy class" in text,
        "empty": not text.strip(),
        "markers": {},
        "void_obj_syntax_errors": len(VOID_OBJ_RE.findall(text)),
    }
    if not info["dummy"] and not info["empty"]:
        for key, needle in SCRIPT_MARKERS.items():
            n = text.count(needle)
            if n:
                info["markers"][key] = n
    info["il_warn"] = bool(info["markers"])
    if info["dummy"]:
        info["state"] = "dummy"
    elif info["empty"]:
        info["state"] = "empty"
    elif info["il_warn"]:
        info["state"] = "il_warn_real"
    else:
        info["state"] = "clean_real"
    return info


def build_guid_map(project):
    guids = {}
    duplicates = collections.defaultdict(list)
    meta_count = 0
    for path in walk_files(project):
        if not path.endswith(".meta"):
            continue
        meta_count += 1
        text = read_text(path) or ""
        m = GUID_RE.search(text)
        if not m:
            continue
        guid = m.group(1)
        target = rel(path[:-5], project)
        guids[guid] = target
        duplicates[guid].append(target)
    dup = {g: sorted(v) for g, v in sorted(duplicates.items()) if len(v) > 1}
    return guids, meta_count, dup


def audit_project_files(project, guids):
    assets_root = os.path.join(project, "Assets")
    ext_hist = collections.Counter()
    assets_files = []
    for path in walk_files(assets_root):
        name = os.path.basename(path)
        e = os.path.splitext(name)[1].lower()
        if name.endswith(".cs.meta"):
            e = ".cs.meta"
        elif name.endswith(".dll.meta"):
            e = ".dll.meta"
        elif name.endswith(".shader.meta"):
            e = ".shader.meta"
        elif e == ".meta":
            e = ".meta(other)"
        ext_hist[e] += 1
        if not name.endswith(".meta"):
            assets_files.append(path)
    all_files = walk_files(project)
    missing_meta = []
    for path in assets_files:
        if not os.path.exists(path + ".meta"):
            missing_meta.append(rel(path, project))
    asset_set = {rel(p, project) for p in assets_files}
    meta_targets = set(guids.values())
    orphan_metas = sorted(t for t in meta_targets if t not in asset_set)
    return {
        "total_project_files": len(all_files),
        "assets_files": len(assets_files),
        "extension_histogram": dict(sorted(ext_hist.items())),
        "missing_meta_count": len(missing_meta),
        "missing_meta": sorted(missing_meta),
        "orphan_metas": orphan_metas,
    }


def audit_scripts(project, guids):
    ac_dir = os.path.join(project, "Assets", "Scripts", "Assembly-CSharp")
    fp_dir = os.path.join(project, "Assets", "Plugins", "Assembly-CSharp-firstpass")
    ed_dir = os.path.join(project, "Assets", "Editor")

    def scan(base):
        rows = {}
        for path in walk_files(base):
            if path.endswith(".cs"):
                rows[rel(path, project)] = classify_cs(path)
        return rows

    ac = scan(ac_dir)
    fp = scan(fp_dir)
    editor = scan(ed_dir)
    all_cs = [rel(p, project) for p in walk_files(os.path.join(project, "Assets"))
              if p.endswith(".cs")]
    other_cs = sorted(set(all_cs) - set(ac) - set(fp) - set(editor))

    def summarize(rows):
        states = collections.Counter(r["state"] for r in rows.values())
        markers = collections.Counter()
        for r in rows.values():
            for k, v in r["markers"].items():
                markers[k] += v
        return {
            "total": len(rows),
            "states": dict(sorted(states.items())),
            "marker_totals": dict(sorted(markers.items())),
            "syntax_error_void_obj_total": sum(
                r["void_obj_syntax_errors"] for r in rows.values()),
            "syntax_error_void_obj_files": sorted(
                ({"file": k, "count": v["void_obj_syntax_errors"]}
                 for k, v in rows.items() if v["void_obj_syntax_errors"]),
                key=lambda x: (-x["count"], x["file"])),
            "il_warn_files": sorted(
                ({"file": k, "bytes": v["bytes"], "markers": v["markers"],
                  "void_obj_syntax_errors": v["void_obj_syntax_errors"]}
                 for k, v in rows.items() if v["il_warn"]),
                key=lambda x: (-sum(x["markers"].values()), x["file"])),
            "clean_real_files": sorted(
                ({"file": k, "bytes": v["bytes"]}
                 for k, v in rows.items() if v["state"] == "clean_real"),
                key=lambda x: x["file"]),
            "empty_files": sorted(k for k, v in rows.items() if v["state"] == "empty"),
            "dummy_count": states.get("dummy", 0),
        }

    ac_sum = summarize(ac)
    fp_sum = summarize(fp)
    script_state = {}
    for rows in (ac, fp, editor):
        for k, v in rows.items():
            script_state[k] = v["state"]
    return {
        "all_assets_cs": len(all_cs),
        "assembly_csharp": ac_sum,
        "assembly_csharp_firstpass": fp_sum,
        "editor": summarize(editor),
        "other_cs": other_cs,
        "script_state_by_relpath": script_state,
    }


def parse_scene_docs(text):
    parts = DOC_SPLIT_RE.split(text)
    objs = {}
    for i in range(1, len(parts), 3):
        objs[int(parts[i + 1])] = (int(parts[i]), parts[i + 2])
    return objs


def audit_guid_graph(project, guids, script_state):
    assets_root = os.path.join(project, "Assets")
    refs_total = 0
    scanned = 0
    unresolved = collections.defaultdict(lambda: collections.Counter())
    for path in walk_files(assets_root):
        name = os.path.basename(path)
        if name.endswith(".meta"):
            continue
        ext = os.path.splitext(name)[1].lower()
        if ext in BINARY_EXTS:
            continue
        if os.path.getsize(path) > 10_000_000:
            continue
        text = read_text(path)
        if text is None:
            continue
        scanned += 1
        relp = rel(path, project)
        for g in GUID_REF_RE.findall(text):
            if g.startswith("0000000000000000"):
                continue
            refs_total += 1
            if g not in guids:
                unresolved[g][relp] += 1
    unresolved_detail = []
    for g in sorted(unresolved):
        owners = []
        for file_rel, count in sorted(unresolved[g].items()):
            entry = {"file": file_rel, "count": count, "components": []}
            fpath = os.path.join(project, *file_rel.split("/"))
            if file_rel.endswith((".unity", ".prefab")):
                text = read_text(fpath) or ""
                objs = parse_scene_docs(text)
                for fid, (cid, body) in sorted(objs.items()):
                    if cid != 114:
                        continue
                    m = MSCRIPT_RE.search(body)
                    if not m or m.group(2) != g:
                        continue
                    gm = re.search(r"m_GameObject:\s*\{fileID:\s*(\d+)\}", body)
                    go_id = int(gm.group(1)) if gm else None
                    go_name = None
                    if go_id in objs:
                        nm = re.search(r"m_Name:\s*(.*)", objs[go_id][1])
                        go_name = nm.group(1).strip() if nm else None
                    entry["components"].append({
                        "component_file_id": fid,
                        "game_object_file_id": go_id,
                        "game_object_name": go_name,
                    })
            owners.append(entry)
        unresolved_detail.append({"guid": g, "total_refs": sum(unresolved[g].values()),
                                  "owners": owners})

    scenes = []
    prefab_totals = collections.Counter()
    scene_dummy_union = set()
    prefab_dummy_union = set()
    for path in walk_files(assets_root):
        if path.endswith(".prefab"):
            text = read_text(path) or ""
            objs = parse_scene_docs(text)
            for cid, body in objs.values():
                if cid != 114:
                    continue
                m = MSCRIPT_RE.search(body)
                if not m:
                    continue
                tgt = guids.get(m.group(2))
                if tgt is None:
                    prefab_totals["unresolved"] += 1
                elif tgt.endswith(".dll"):
                    prefab_totals["dll"] += 1
                elif tgt.endswith(".cs"):
                    st = script_state.get(tgt, "unknown")
                    prefab_totals[st] += 1
                    if st in ("dummy", "empty"):
                        prefab_dummy_union.add(tgt)
                else:
                    prefab_totals["other"] += 1
            continue
        if not path.endswith(".unity"):
            continue
        text = read_text(path) or ""
        objs = parse_scene_docs(text)
        cls = collections.Counter()
        cs_states = collections.Counter()
        dummy_refs = 0
        unique_dummy = set()
        for cid, body in objs.values():
            if cid != 114:
                continue
            m = MSCRIPT_RE.search(body)
            if not m:
                cls["no_mscript"] += 1
                continue
            tgt = guids.get(m.group(2))
            if tgt is None:
                cls["unresolved"] += 1
            elif tgt.endswith(".dll"):
                cls["dll"] += 1
            elif tgt.endswith(".cs"):
                cls["cs"] += 1
                st = script_state.get(tgt, "unknown")
                cs_states[st] += 1
                if st in ("dummy", "empty"):
                    dummy_refs += 1
                    unique_dummy.add(tgt)
                    scene_dummy_union.add(tgt)
            else:
                cls["other"] += 1
        scenes.append({
            "file": rel(path, project),
            "bytes": os.path.getsize(path),
            "objects": len(objs),
            "monobehaviours": sum(cls.values()),
            "m_script_targets": dict(sorted(cls.items())),
            "cs_script_states": dict(sorted(cs_states.items())),
            "dummy_or_empty_cs_refs": dummy_refs,
            "unique_dummy_or_empty_cs": len(unique_dummy),
            "guid_refs": len(GUID_REF_RE.findall(text)),
        })
    scenes.sort(key=lambda s: s["file"])
    return {
        "meta_count": len(guids),
        "text_files_scanned": scanned,
        "external_guid_refs": refs_total,
        "unresolved_unique_guids": len(unresolved_detail),
        "unresolved": unresolved_detail,
        "scenes": scenes,
        "prefab_monobehaviour_targets": dict(sorted(prefab_totals.items())),
        "unique_dummy_or_empty_cs_in_scenes": len(scene_dummy_union),
        "unique_dummy_or_empty_cs_in_prefabs": len(prefab_dummy_union),
    }


def parse_plugin_meta(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    def flag(section):
        m = re.search(r"\n    %s:\n      enabled:\s*(\d)" % section, text)
        return int(m.group(1)) if m else None
    plats = dict(re.findall(r"\n    ([A-Za-z0-9_]+):\n      enabled:\s*(\d)", text))
    m = GUID_RE.search(text)
    return {
        "guid": m.group(1) if m else None,
        "any": flag("Any"),
        "editor": flag("Editor"),
        "platform_keys": sorted(plats.keys()),
    }


def audit_plugins(project, export_project, aux_dir):
    pdir = os.path.join(project, "Assets", "Plugins")
    rows = []
    for path in walk_files(pdir):
        if not path.endswith(".dll"):
            continue
        meta_path = path + ".meta"
        meta = parse_plugin_meta(read_text(meta_path) or "") if os.path.exists(meta_path) else {}
        raw = open(path, "rb").read()
        rows.append({
            "file": rel(path, project),
            "bytes": os.path.getsize(path),
            "sha256": sha256_file(path),
            "il2cpp_generated_stub": len(raw) <= 4096 and b"Unity.IL2CPP.Metadata" in raw,
            **meta,
        })
    rows.sort(key=lambda r: r["file"])

    def is_engine_module(relpath):
        base = os.path.basename(relpath)
        return base == "UnityEngine.dll" or (base.startswith("UnityEngine.") and base.endswith("Module.dll"))

    out = {
        "dll_count": len(rows),
        "all_any_enabled": all(r.get("any") == 1 for r in rows),
        "all_editor_enabled": all(r.get("editor") == 1 for r in rows),
        "engine_module_dlls": sorted(r["file"] for r in rows if is_engine_module(r["file"])),
        "package_ui_dlls": sorted(r["file"] for r in rows
                                  if os.path.basename(r["file"]) == "UnityEngine.UI.dll"),
        "generated_stubs": sorted(r["file"] for r in rows if r["il2cpp_generated_stub"]),
        "dlls": rows,
    }
    if export_project:
        exp_pdir = os.path.join(export_project, "Assets", "Plugins")
        pre = collections.Counter()
        pre_rows = []
        for path in walk_files(exp_pdir):
            if not path.endswith(".dll.meta"):
                continue
            meta = parse_plugin_meta(read_text(path) or "")
            pre[str(meta["editor"])] += 1
            pre_rows.append({"file": rel(path, export_project), "editor": meta["editor"],
                             "any": meta["any"]})
        out["export_prepare_state"] = {
            "dll_meta_count": len(pre_rows),
            "editor_flag_counts": dict(sorted(pre.items())),
            "export_dll_count": len([p for p in walk_files(exp_pdir) if p.endswith(".dll")]),
        }
    if aux_dir and os.path.isdir(aux_dir):
        aux_dlls = sorted(f for f in os.listdir(aux_dir) if f.endswith(".dll"))
        plug_names = {os.path.basename(r["file"]) for r in rows}
        out["game_assemblies"] = {
            "dll_count": len(aux_dlls),
            "not_in_assets_plugins": sorted(set(aux_dlls) - plug_names),
            "plugins_not_in_game_assemblies": sorted(plug_names - set(aux_dlls)),
        }
    return out


def audit_packages(project):
    manifest_path = os.path.join(project, "Packages", "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        manifest = json.load(open(manifest_path, encoding="utf-8")).get("dependencies", {})
    perf_path = os.path.join(project, "Assets", "Resources", "PerformanceTestRunInfo.json")
    original = {}
    perf_present = os.path.exists(perf_path)
    if perf_present:
        data = json.load(open(perf_path, encoding="utf-8-sig"))
        for dep in data.get("Dependencies", []):
            name, _, version = dep.partition("@")
            original[name] = version
    missing = [{"package": k, "version": original[k]} for k in sorted(original) if k not in manifest]
    extra = sorted(k for k in manifest if k not in original)
    diffs = [{"package": k, "manifest": manifest[k], "original": original[k]}
             for k in sorted(manifest) if k in original and manifest[k] != original[k]]
    return {
        "manifest_present": os.path.exists(manifest_path),
        "packages_lock_present": os.path.exists(os.path.join(project, "Packages", "packages-lock.json")),
        "manifest_dependency_count": len(manifest),
        "manifest_dependencies": dict(sorted(manifest.items())),
        "original_dependency_source": "Assets/Resources/PerformanceTestRunInfo.json" if perf_present else None,
        "original_dependency_count": len(original),
        "missing_from_manifest_count": len(missing),
        "missing_from_manifest": missing,
        "manifest_extra": extra,
        "version_diffs": diffs,
    }


def audit_shaders(project, guids):
    sdir = os.path.join(project, "Assets", "Shader")
    shaders = {}
    for name in sorted(os.listdir(sdir)):
        if not name.endswith(".shader"):
            continue
        path = os.path.join(sdir, name)
        text = read_text(path) or ""
        m = re.search(r'Shader\s+"([^"]+)"', text)
        shaders[name] = {
            "shader_name": m.group(1) if m else None,
            "bytes": os.path.getsize(path),
            "dummy_shader_text_exporter": "DummyShaderTextExporter" in text,
        }
    groups = collections.Counter()
    for name, info in shaders.items():
        nm = info["shader_name"] or ""
        if nm.startswith("Spine/"):
            g = "Spine"
        elif nm.startswith("TextMeshPro/"):
            g = "TextMeshPro"
        elif nm.startswith(("Hidden/CoreSRP/", "Hidden/Core/")):
            g = "URP/Core hidden"
        elif nm.startswith(("Hidden/Universal", "Hidden/Light2D", "Hidden/Shadow",
                            "Hidden/ShadowProjected2D", "Hidden/TerrainEngine",
                            "Hidden/Shader Graph")):
            g = "URP/2D/Terrain/ShaderGraph hidden"
        elif nm.startswith("Universal Render Pipeline/"):
            g = "URP visible"
        elif nm.startswith("UI/"):
            g = "Custom UI"
        else:
            g = "Other:" + nm
        groups[g] += 1
    by_shader = collections.Counter()
    mat_count = 0
    for path in walk_files(os.path.join(project, "Assets")):
        if not path.endswith(".mat"):
            continue
        mat_count += 1
        text = read_text(path) or ""
        m = re.search(
            r"m_Shader:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", text)
        if m:
            by_shader[guids.get(m.group(2), "UNRESOLVED:" + m.group(2))] += 1
        else:
            m2 = re.search(r"m_Shader:\s*\{fileID:\s*(-?\d+)\}", text)
            by_shader["builtin:" + (m2.group(1) if m2 else "?")] += 1
    all_shaders = {"Assets/Shader/" + n for n in shaders}
    used = {k for k in by_shader if k in all_shaders}
    return {
        "shader_count": len(shaders),
        "dummy_count": sum(1 for v in shaders.values() if v["dummy_shader_text_exporter"]),
        "all_dummy": all(v["dummy_shader_text_exporter"] for v in shaders.values()),
        "groups": dict(sorted(groups.items())),
        "custom_ui_shaders": sorted(n for n, v in shaders.items()
                                    if (v["shader_name"] or "").startswith("UI/")),
        "material_count": mat_count,
        "materials_by_shader": dict(sorted(by_shader.items())),
        "unresolved_material_shader_refs": sorted(
            k for k in by_shader if k.startswith("UNRESOLVED:")),
        "shaders_used_by_materials": len(used),
        "shaders_unused_by_materials": len(all_shaders - used),
        "unused_shaders": sorted(x.split("/")[-1] for x in all_shaders - used),
        "shaders": shaders,
    }


def audit_settings(project, guids):
    ps_dir = os.path.join(project, "ProjectSettings")
    ps_text = read_text(os.path.join(ps_dir, "ProjectSettings.asset")) or ""

    def top(key):
        m = re.search(r"(?m)^  %s:\s*(.*)$" % re.escape(key), ps_text)
        return m.group(1).strip() if m else None

    keys = ["companyName", "productName", "bundleVersion", "m_ActiveColorSpace",
            "apiCompatibilityLevel", "activeInputHandler", "defaultScreenOrientation",
            "m_ShowUnitySplashScreen", "m_ShowUnitySplashLogo", "allowUnsafeCode",
            "stripEngineCode", "iPhoneStrippingLevel", "allowedAutorotateToPortrait",
            "allowedAutorotateToPortraitUpsideDown", "allowedAutorotateToLandscapeLeft",
            "allowedAutorotateToLandscapeRight", "applicationIdentifier"]
    values = {k: top(k) for k in keys}
    version_text = read_text(os.path.join(ps_dir, "ProjectVersion.txt")) or ""
    vm = re.search(r"m_EditorVersion:\s*(\S+)", version_text)
    unity_version = vm.group(1) if vm else None

    build_text = read_text(os.path.join(ps_dir, "EditorBuildSettings.asset")) or ""
    scenes = []
    for m in re.finditer(r"- enabled:\s*(\d)\s*\n\s*path:\s*(\S+)\s*\n\s*guid:\s*([0-9a-f]{32})",
                         build_text):
        enabled, path, guid = m.group(1), m.group(2), m.group(3)
        scenes.append({
            "path": path,
            "enabled": enabled == "1",
            "guid": guid,
            "guid_resolves_to": guids.get(guid),
            "exists_on_disk": os.path.isfile(os.path.join(project, *path.split("/"))),
            "meta_exists": os.path.isfile(os.path.join(project, *path.split("/")) + ".meta"),
        })

    gs_text = read_text(os.path.join(ps_dir, "GraphicsSettings.asset")) or ""
    gm = re.search(r"m_CustomRenderPipeline:\s*\{fileID:\s*(\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", gs_text)
    pipeline = None
    if gm:
        pipeline = {"guid": gm.group(2), "file_id": gm.group(1),
                    "resolves_to": guids.get(gm.group(2))}

    id_refs = []
    for m in re.finditer(r"guid:\s*([0-9a-f]{32})", ps_text):
        g = m.group(1)
        if g.startswith("0000000000000000"):
            continue
        id_refs.append({"guid": g, "resolves_to": guids.get(g)})

    expectations = {
        "unity_version": unity_version == EXPECTED_UNITY_VERSION,
        "companyName": values["companyName"] == "Warumiyo",
        "productName": values["productName"] == "The Taming Massage Parlor - Arin Demo",
        "bundleVersion": values["bundleVersion"] == "1.0.0",
        "colorSpace_gamma": values["m_ActiveColorSpace"] == "0",
        "apiCompatibilityLevel_net4x": values["apiCompatibilityLevel"] == "3",
        "activeInputHandler_both": values["activeInputHandler"] == "2",
        "defaultScreenOrientation_autoRotation": values["defaultScreenOrientation"] == "4",
        "splash_screen_enabled": values["m_ShowUnitySplashScreen"] == "1",
        "splash_logo_enabled": values["m_ShowUnitySplashLogo"] == "1",
        "allowUnsafeCode": values["allowUnsafeCode"] == "1",
        "stripEngineCode_disabled": values["stripEngineCode"] == "0",
        "iPhoneStrippingLevel_disabled": values["iPhoneStrippingLevel"] == "0",
        "scene_count_9": len(scenes) == len(EXPECTED_SCENES),
        "scene_order_matches_expected": tuple(s["path"] for s in scenes) == EXPECTED_SCENES,
        "all_scenes_enabled": all(s["enabled"] for s in scenes),
        "all_scenes_exist_with_meta": all(s["exists_on_disk"] and s["meta_exists"] for s in scenes),
        "all_scene_guids_match_paths": all(s["guid_resolves_to"] == s["path"] for s in scenes),
        "custom_render_pipeline_resolves": bool(pipeline and pipeline["resolves_to"]),
        "projectsettings_guid_refs_resolve": all(r["resolves_to"] for r in id_refs),
    }
    return {
        "unity_version": unity_version,
        "project_settings_keys": values,
        "project_settings_guid_refs": id_refs,
        "editor_build_scenes": scenes,
        "custom_render_pipeline": pipeline,
        "iosbuild_expectations": expectations,
        "note_orientation": "original ProjectSettings allows portrait+landscape; iOSBuild.cs overrides to landscape-only on iOS",
        "note_validate_scenes": "iOSBuild.ValidateBuildScenes uses File.Exists(scene) relative to process cwd (agent-9 finding)",
    }


def audit_overlay(project, export_project, scripts_zip):
    out = {}
    if export_project and os.path.isdir(export_project):
        exp_files = {rel(p, export_project) for p in walk_files(export_project)}
        prj_files = {rel(p, project) for p in walk_files(project)}
        dropped = sorted(exp_files - prj_files)
        added = sorted(prj_files - exp_files)
        mojibake = []
        other_added = []
        for name in added:
            base = os.path.basename(name)
            decoded = None
            if any(ord(ch) > 127 for ch in base):
                try:
                    decoded = base.encode("cp437").decode("utf-8")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    decoded = None
            if decoded and any(ord(ch) > 127 for ch in decoded):
                mojibake.append({"actual": name, "original_utf8_name": decoded})
            else:
                other_added.append(name)
        out["export_vs_project"] = {
            "export_files": len(exp_files),
            "project_files": len(prj_files),
            "dropped": dropped,
            "added": added,
            "added_other": sorted(other_added),
            "mojibake_count": len(mojibake),
            "mojibake": sorted(mojibake, key=lambda x: x["actual"]),
        }
    if scripts_zip and os.path.isfile(scripts_zip):
        zf = zipfile.ZipFile(scripts_zip)
        entries = [i for i in zf.infolist() if not i.filename.endswith("/")]
        compared = 0
        same = 0
        diff = []
        missing = []
        for info in entries:
            name = info.filename
            p = os.path.join(project, *name.split("/"))
            compared += 1
            if not os.path.isfile(p):
                missing.append(name)
            else:
                if sha256_file(p) == hashlib.sha256(zf.read(info)).hexdigest():
                    same += 1
                else:
                    diff.append(name)
        out["scripts_zip_vs_project"] = {
            "file_entries": len(entries),
            "same_sha256": same,
            "different_sha256": sorted(diff),
            "missing_in_project": sorted(missing),
            "cs_entries": sum(1 for i in entries if i.filename.endswith(".cs")),
            "cs_missing_meta_in_zip": sorted(
                i.filename for i in entries
                if i.filename.endswith(".cs")
                and not any(j.filename == i.filename + ".meta" for j in entries)),
        }
    return out


def audit_zip_flags(export_zip):
    zf = zipfile.ZipFile(export_zip)
    infos = zf.infolist()
    non_ascii = [i for i in infos if any(ord(ch) > 127 for ch in i.filename)]
    no_flag = [i for i in non_ascii if not (i.flag_bits & 0x800)]
    samples = []
    for info in sorted(non_ascii, key=lambda i: i.filename)[:10]:
        raw = info.filename.encode("cp437")
        samples.append({
            "zip_decoded_name": info.filename,
            "utf8_flag": bool(info.flag_bits & 0x800),
            "raw_utf8_decoded": raw.decode("utf-8", errors="replace"),
        })
    return {
        "total_entries": len(infos),
        "non_ascii_entries": len(non_ascii),
        "non_ascii_without_utf8_flag": len(no_flag),
        "samples": samples,
    }


def build_blockers(a):
    sc = a["scripts"]
    ac = sc["assembly_csharp"]
    fp = sc["assembly_csharp_firstpass"]
    gg = a["guid_graph"]
    pl = a["plugins"]
    pk = a["packages"]
    sh = a["shaders"]
    st = a["settings"]
    ov = a.get("overlay", {}).get("export_vs_project")
    zf = a.get("zip_flags")
    blockers = []

    def add(bid, priority, category, count, summary, handoff, evidence):
        blockers.append({"id": bid, "priority": priority, "category": category,
                         "count": count, "summary": summary,
                         "handoff": handoff, "evidence": evidence})

    add("B01", "P0", "compile_csharp", ac["syntax_error_void_obj_total"],
        "Assembly-CSharp: %d `/*Error near IL_` markers across %d files (of which %d are `void obj = /*Error near IL_*/` syntax-error lines), %d real scripts carry Cpp2IL/ILSpy diagnostic markers, %d clean real, %d dummy, %d empty; peer Roslyn reports 142 errors (CS1547 x70 + CS1525 x72) on 15 files."
        % (ac["marker_totals"].get("error_near_il", 0),
           len(ac["syntax_error_void_obj_files"]),
           ac["syntax_error_void_obj_total"],
           len(ac["il_warn_files"]), len(ac["clean_real_files"]),
           ac["dummy_count"], len(ac["empty_files"])),
        "tam02/tam03 (decompiler quality / ILSpy whole-project), verified by tam06 Roslyn",
        {"syntax_error_files": ac["syntax_error_void_obj_files"],
         "il_warn_files": [x["file"] for x in ac["il_warn_files"]],
         "marker_totals": ac["marker_totals"]})
    add("B02", "P0", "compile_csharp", fp["total"],
        "Assembly-CSharp-firstpass DOTween module scripts: %d .cs files, %d IL markers, %d syntax-error line(s); peer Roslyn reports 236 errors (chat cites 9 files; disk has %d .cs)."
        % (fp["total"], sum(fp["marker_totals"].values()),
           fp["syntax_error_void_obj_total"], fp["total"]),
        "tam02/tam06 (replace with clean DOTween module overrides or regenerate from DOTween.dll)",
        {"files": fp["il_warn_files"], "marker_totals": fp["marker_totals"]})
    add("B03", "P0", "missing_script_bodies", ac["dummy_count"],
        "%d of %d Assembly-CSharp scripts are 'Dummy class' stubs (%.1f%%); scenes reference %d dummy/empty script slots across %d unique scripts (prefabs add %d dummy refs across %d unique scripts)."
        % (ac["dummy_count"], ac["total"],
           100.0 * ac["dummy_count"] / max(1, ac["total"]),
           sum(s["dummy_or_empty_cs_refs"] for s in gg["scenes"]),
           gg["unique_dummy_or_empty_cs_in_scenes"],
           gg["prefab_monobehaviour_targets"].get("dummy", 0),
           gg["unique_dummy_or_empty_cs_in_prefabs"]),
        "tam02/tam03 (AssetRipper fallback -> whole-project ILSpy real bodies)",
        {"scene_dummy_refs": sum(s["dummy_or_empty_cs_refs"] for s in gg["scenes"]),
         "unique_dummy_or_empty_cs_in_scenes": gg["unique_dummy_or_empty_cs_in_scenes"],
         "scene_cs_states": {s["file"]: s["cs_script_states"] for s in gg["scenes"]}})
    add("B04", "P1", "missing_script_bodies", len(ac["empty_files"]),
        "Zero-byte Assembly-CSharp scripts: %s; both are referenced by Lobby.unity."
        % ", ".join(ac["empty_files"]),
        "tam02/tam03",
        {"files": ac["empty_files"]})
    add("B05", "P1", "scene_wiring", gg["unresolved_unique_guids"],
        "Unresolved external GUID references: %d (only in scenes/prefabs/materials/assets text scan of %d refs): %s"
        % (gg["unresolved_unique_guids"], gg["external_guid_refs"],
           ", ".join("%s (%d)" % (u["guid"], u["total_refs"]) for u in gg["unresolved"])),
        "tam05 (script GUID recovery/decision) + tam04 (scene repair)",
        {"unresolved": gg["unresolved"]})
    add("B06", "P1", "asset_meta", a["project"]["missing_meta_count"],
        "%d .cs files lack .meta files (Unity will mint new GUIDs): %s"
        % (a["project"]["missing_meta_count"], ", ".join(a["project"]["missing_meta"])),
        "tam04 (meta generation/patch) + tam01 bootstrap post-condition",
        {"missing_meta": a["project"]["missing_meta"]})
    add("B07", "P1", "shaders", sh["dummy_count"],
        "%d/%d shaders are DummyShaderTextExporter stubs (all=%s); %d materials reference %d shaders (%d unused), including %d custom UI shaders %s."
        % (sh["dummy_count"], sh["shader_count"], sh["all_dummy"],
           sh["material_count"], sh["shaders_used_by_materials"],
           sh["shaders_unused_by_materials"], len(sh["custom_ui_shaders"]),
           ", ".join(sh["custom_ui_shaders"])),
        "tam05 (restore real URP/Core/TMP/Spine sources + reconstruct UI/HeartSaturation, UI/Multiply)",
        {"groups": sh["groups"], "materials_by_shader": sh["materials_by_shader"],
         "unresolved_material_shader_refs": sh["unresolved_material_shader_refs"]})
    add("B08", "P1", "packages", pk["missing_from_manifest_count"],
        "Packages/manifest.json lists %d deps (modules only) vs %d in original PerformanceTestRunInfo.json; %d missing (spine-csharp/spine-unity, URP/Core 17.0.4, ugui 2.0.0, inputsystem 1.20.0, burst/collections/mathematics, 2D packages, timeline, test-framework, ...); packages-lock.json present=%s."
        % (pk["manifest_dependency_count"], pk["original_dependency_count"],
           pk["missing_from_manifest_count"], pk["packages_lock_present"]),
        "tam04 (manifest restore) + tam06 (CI import/build)",
        {"missing": pk["missing_from_manifest"]})
    moj_count = ov["mojibake_count"] if ov else 0
    zip_summary = ("%d non-ASCII zip entries, %d without UTF-8 flag"
                   % (zf["non_ascii_entries"], zf["non_ascii_without_utf8_flag"])
                   if zf else "zip flags not provided")
    add("B09", "P1", "bootstrap_bug", moj_count,
        "prepare_project.py writes mojibake filenames for %d non-ASCII zip entries lacking the UTF-8 flag (cp437 fallback): Korean-named Assets/Sprite/*.asset + .meta; GUIDs preserved. Zip: %s."
        % (moj_count, zip_summary),
        "tam01 bootstrap owner (agent-33/agent-45) + tam06 prepare_project.py patch",
        {"mojibake": ov["mojibake"] if ov else [], "zip_flags": zf})
    add("B10", "P2", "plugins", pl["dll_count"],
        "Assets/Plugins has %d DLLs (Any=%s, Editor=%s after prepare; export pre-prepare Editor flags=%s); engine-module DLLs=%s; UnityEngine.UI.dll is the UGUI package assembly (com.unity.ugui 2.0.0); IL2CPP metadata stub=%s; dropped by prepare: UnityEngine.UnityConsentModule.dll."
        % (pl["dll_count"], pl["all_any_enabled"], pl["all_editor_enabled"],
           pl.get("export_prepare_state", {}).get("editor_flag_counts"),
           pl["engine_module_dlls"], pl["generated_stubs"]),
        "tam04/tam06 (plugin audit; keep Editor=1; consider dropping __Generated.dll stub)",
        {"dll_count": pl["dll_count"], "generated_stubs": pl["generated_stubs"]})
    add("B11", "P2", "bootstrap_bug", 1,
        "prepare_project.py --selftest fails on Windows: AssertionError ['Assets\\\\Plugins\\\\Test.dll.meta'] because os.path.relpath returns backslashes; main prepare path works.",
        "tam06 (CI script fix) + tam01 bootstrap",
        {"command": "python prepare_project.py --selftest", "expected": "selftest OK"})
    add("B12", "INFO", "settings", 0,
        "ProjectSettings matches iOSBuild expectations: %s; %d/9 scenes exist with matching GUID metas; custom render pipeline -> %s; Unity %s."
        % (all(st["iosbuild_expectations"].values()), len(st["editor_build_scenes"]),
           (st["custom_render_pipeline"] or {}).get("resolves_to"), st["unity_version"]),
        "tam06 (validation) / no blocker",
        {"expectations": st["iosbuild_expectations"]})
    return blockers


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", default=r"C:\taming\UnityProject")
    ap.add_argument("--export", default=None)
    ap.add_argument("--aux", default=None)
    ap.add_argument("--export-zip", default=None)
    ap.add_argument("--scripts-zip", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    project = os.path.abspath(args.project)
    if not os.path.isdir(project):
        print("ERROR: project dir not found: " + project, file=sys.stderr)
        return 2
    guids, meta_count, dup = build_guid_map(project)
    scripts = audit_scripts(project, guids)
    script_state = scripts.pop("script_state_by_relpath")
    result = {
        "schema": SCHEMA,
        "project_root_basename": os.path.basename(project),
        "project": audit_project_files(project, guids),
        "scripts": scripts,
        "guid_graph": audit_guid_graph(project, guids, script_state),
        "plugins": audit_plugins(project, args.export, args.aux),
        "packages": audit_packages(project),
        "shaders": audit_shaders(project, guids),
        "settings": audit_settings(project, guids),
    }
    result["guid_graph"]["duplicate_guids"] = dup
    overlay = audit_overlay(project, args.export, args.scripts_zip)
    if overlay:
        result["overlay"] = overlay
    if args.export_zip and os.path.isfile(args.export_zip):
        result["zip_flags"] = audit_zip_flags(args.export_zip)
    result["blockers"] = build_blockers(result)

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, indent=2, sort_keys=True)
            fh.write("\n")
    # concise stdout summary
    ac = result["scripts"]["assembly_csharp"]
    fp = result["scripts"]["assembly_csharp_firstpass"]
    print("schema:", SCHEMA)
    print("project files:", result["project"]["total_project_files"],
          "assets:", result["project"]["assets_files"],
          "missing_meta:", result["project"]["missing_meta_count"])
    print("Assembly-CSharp:", ac["total"], ac["states"],
          "syntax_void_obj:", ac["syntax_error_void_obj_total"],
          "files:", len(ac["syntax_error_void_obj_files"]))
    print("firstpass:", fp["total"], fp["states"],
          "markers:", sum(fp["marker_totals"].values()),
          "syntax_void_obj:", fp["syntax_error_void_obj_total"])
    print("guid refs:", result["guid_graph"]["external_guid_refs"],
          "unresolved:", result["guid_graph"]["unresolved_unique_guids"])
    print("plugins:", result["plugins"]["dll_count"],
          "any:", result["plugins"]["all_any_enabled"],
          "editor:", result["plugins"]["all_editor_enabled"])
    print("packages manifest:", result["packages"]["manifest_dependency_count"],
          "original:", result["packages"]["original_dependency_count"],
          "missing:", result["packages"]["missing_from_manifest_count"])
    print("shaders:", result["shaders"]["shader_count"],
          "dummy:", result["shaders"]["dummy_count"],
          "materials:", result["shaders"]["material_count"],
          "unused:", result["shaders"]["shaders_unused_by_materials"])
    print("settings expectations all true:", all(result["settings"]["iosbuild_expectations"].values()))
    if overlay.get("export_vs_project"):
        e = overlay["export_vs_project"]
        print("overlay export/project:", e["export_files"], e["project_files"],
              "dropped:", len(e["dropped"]), "mojibake:", e["mojibake_count"])
    if overlay.get("scripts_zip_vs_project"):
        s = overlay["scripts_zip_vs_project"]
        print("scripts zip:", s["file_entries"], "same:", s["same_sha256"],
              "diff:", len(s["different_sha256"]), "missing:", len(s["missing_in_project"]))
    if result.get("zip_flags"):
        print("zip non-ascii:", result["zip_flags"]["non_ascii_entries"],
              "without utf8 flag:", result["zip_flags"]["non_ascii_entries"] and result["zip_flags"]["non_ascii_without_utf8_flag"])
    print("blockers:", len(result["blockers"]))
    if args.out:
        print("wrote:", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
