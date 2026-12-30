#!/usr/bin/env python3
"""Static audit of the exported Unity project's URP / 2D-renderer wiring.

Scope (baseline export -> C:\\taming\\UnityProject):
  ProjectSettings/GraphicsSettings.asset
  ProjectSettings/QualitySettings.asset
  Assets/MonoBehaviour/UniversalRP.asset
  Assets/MonoBehaviour/Renderer2D.asset
  Assets/MonoBehaviour/PostProcessData.asset
  Assets/MonoBehaviour/DefaultVolumeProfile.asset (+ 19 component assets)
  Assets/MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset

The audit is read-only and path/GUID agnostic (every GUID is resolved through the
project's own .meta files).  It verifies reference resolution and serialized
field presence, and records the known export defects that cannot be repaired
without the Unity 6000.0.85f1 editor:

  * the URP global settings asset is header-only (export.log: the exporter does
    not support [SerializeReference] used by
    UnityEngine.Rendering.RenderPipelineGraphicsSettingsCollection.m_List);
  * GraphicsSettings.m_RenderPipelineGlobalSettingsMap is empty, so the global
    settings asset is unregistered;
  * DefaultVolumeProfile.asset is orphaned (no asset references its GUID);
  * all 16 post-processing shaders + 2 Renderer2D debug shaders referenced by
    these assets are DummyShaderTextExporter stubs in the baseline export
    (owner agent-52's overlay supplies the bodies; --overlay-shaders-dir checks
    coverage).

Statuses: PASS / WARN / FAIL / INFO.  Exit code is 0 unless --strict is given
and any FAIL exists.  Unity import/compile/render is NOT verified by this tool
and remains PENDING.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

UPSTREAM_REF = {
    "repo": "Unity-Technologies/Graphics",
    "ref": "6000.0/staging",
    "note": "Reference source for URP 17.0.x (Unity 6000.0). Branch head may be "
            "slightly newer than the URP package bundled with 6000.0.85f1.",
    "files": [
        "Packages/com.unity.render-pipelines.universal/Runtime/UniversalRenderPipelineGlobalSettings.cs",
        "Packages/com.unity.render-pipelines.core/Runtime/RenderPipeline/RenderPipelineGlobalSettingsUtils.cs",
        "Packages/com.unity.render-pipelines.universal/Runtime/UniversalRenderPipeline.cs",
        "Packages/com.unity.render-pipelines.universal/Runtime/Data/UniversalRenderPipelineAsset.cs",
        "Packages/com.unity.render-pipelines.universal/Runtime/Data/PostProcessData.cs",
        "Packages/com.unity.render-pipelines.universal/Runtime/2D/Renderer2DData.cs",
        "Packages/com.unity.render-pipelines.universal/Runtime/Settings/URPDefaultVolumeProfileSetting.cs",
    ],
}

URP_ASSET_VERSION_EXPECTED = 12      # UniversalRenderPipelineAsset.k_LastVersion
GLOBAL_SETTINGS_EXPECTED_FIELDS = [  # UniversalRenderPipelineGlobalSettings.cs
    "m_Settings", "m_AssetVersion", "m_RenderingLayerNames",
    "m_ValidRenderingLayers", "m_ObsoleteDefaultVolumeProfile", "apvScenesData",
]
POSTPROCESS_SHADER_FIELDS = [
    "stopNanPS", "subpixelMorphologicalAntialiasingPS", "gaussianDepthOfFieldPS",
    "bokehDepthOfFieldPS", "cameraMotionBlurPS", "paniniProjectionPS",
    "lutBuilderLdrPS", "lutBuilderHdrPS", "bloomPS", "temporalAntialiasingPS",
    "LensFlareDataDrivenPS", "LensFlareScreenSpacePS", "scalingSetupPS",
    "easuPS", "uberPostPS", "finalPostPassPS",
]
REF_RE = re.compile(r'\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}')
META_GUID_RE = re.compile(r'^guid:\s*([0-9a-f]{32})\s*$', re.M)
HEADER_KEYS = {
    "m_ObjectHideFlags", "m_CorrespondingSourceObject", "m_PrefabInstance",
    "m_PrefabAsset", "m_GameObject", "m_Enabled", "m_EditorHideFlags",
    "m_Script", "m_Name", "m_EditorClassIdentifier",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_text(path: Path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def build_guid_index(assets_dir: Path):
    index = {}
    for dp, _dn, fn in os.walk(assets_dir):
        for f in fn:
            if not f.endswith(".meta"):
                continue
            p = Path(dp) / f
            txt = read_text(p)
            if not txt:
                continue
            m = META_GUID_RE.search(txt)
            if m:
                index[m.group(1)] = str((Path(dp) / f[:-5]).relative_to(assets_dir.parent)).replace("\\", "/")
    return index


def find_ref(text: str, field: str):
    """Find `field: {fileID: ..., guid: ..., type: ...}` (single or multi-line)."""
    m = re.search(r'^\s*%s:\s*(\{[^}]*\})' % re.escape(field), text, re.M | re.S)
    if not m:
        return None
    raw = m.group(1).strip()
    rm = REF_RE.search(m.group(1))
    if not rm:
        if re.fullmatch(r'\{fileID:\s*0\}', raw):
            return {"fileID": "0", "guid": None, "type": None, "raw": raw}
        return None
    return {"fileID": rm.group(1), "guid": rm.group(2), "type": rm.group(3), "raw": raw}


def resolve_ref(ref, guids, project: Path):
    if ref is None:
        return {"ref": None, "guid": None, "path": None, "exists": False, "resolved": False}
    raw = ref.get("raw") or "{fileID: %s, guid: %s, type: %s}" % (
        ref.get("fileID"), ref.get("guid"), ref.get("type"))
    if ref.get("guid") is None:
        return {"ref": raw, "guid": None, "path": None,
                "exists": False, "resolved": False, "null_ref": True}
    if ref["guid"] == "0" * 32:
        return {"ref": raw, "guid": ref["guid"], "path": None,
                "exists": False, "resolved": False, "builtin": True}
    rel = guids.get(ref["guid"])
    return {
        "ref": raw,
        "guid": ref["guid"],
        "path": rel,
        "exists": bool(rel and (project / rel).is_file()),
        "resolved": bool(rel and (project / rel).is_file()),
    }


def top_level_fields(text: str):
    fields = []
    if text is None:
        return fields
    for line in text.splitlines():
        m = re.match(r'^  ([A-Za-z_][A-Za-z0-9_]*):', line)
        if m and m.group(1) not in HEADER_KEYS:
            fields.append(m.group(1))
    return fields


def png_size(path: Path):
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
        if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
            return None
        w, h = struct.unpack(">II", head[16:24])
        return [w, h]
    except OSError:
        return None


def shader_state(path: Path):
    if not path.is_file():
        return "missing"
    t = read_text(path) or ""
    return "stub" if "DummyShaderTextExporter" in t else "body"


def parse_quality_levels(text: str):
    levels = []
    # each entry starts with `  - serializedVersion: 4` then `    name: ...`
    parts = re.split(r'\n(?=\s{2}-\s*serializedVersion:\s*4\b)', text)
    for part in parts[1:]:
        nm = re.search(r'^\s+name:\s*(.+?)\s*$', part, re.M)
        crp = re.search(r'^\s+customRenderPipeline:\s*(\{[^}]*\})\s*$', part, re.M)
        levels.append({
            "name": nm.group(1) if nm else None,
            "customRenderPipeline": crp.group(1) if crp else None,
        })
    return levels


def parse_global_settings_map(text: str):
    m = re.search(r'^  m_RenderPipelineGlobalSettingsMap:[ \t]*(.*)$', text, re.M)
    if not m:
        return {"present": False, "empty": True, "entries": {}, "raw": None}
    rest = m.group(1).strip()
    if rest.startswith("{"):
        return {"present": True, "empty": rest == "{}", "entries": {}, "raw": rest}
    entries = {}
    block = []
    for line in text[m.end():].lstrip("\r\n").splitlines():
        if not line.strip():
            continue
        if line.startswith("  ") and not line.startswith("    "):
            break
        block.append(line)
    for line in block:
        em = re.match(r'^\s+([\w.]+):\s*(\{[^}]*\})', line)
        if em:
            entries[em.group(1)] = em.group(2)
    return {"present": True, "empty": not entries, "entries": entries, "raw": "\n".join(block)}


def audit(project: Path, overlay_shaders_dir: Path | None = None):
    project = project.resolve()
    checks = []

    def add(cid, status, detail):
        checks.append({"id": cid, "status": status, "detail": detail})

    assets = project / "Assets"
    guids = build_guid_index(assets) if assets.is_dir() else {}
    files = {
        "graphics_settings": "ProjectSettings/GraphicsSettings.asset",
        "quality_settings": "ProjectSettings/QualitySettings.asset",
        "project_settings": "ProjectSettings/ProjectSettings.asset",
        "urp_asset": "Assets/MonoBehaviour/UniversalRP.asset",
        "renderer2d": "Assets/MonoBehaviour/Renderer2D.asset",
        "postprocess": "Assets/MonoBehaviour/PostProcessData.asset",
        "default_volume": "Assets/MonoBehaviour/DefaultVolumeProfile.asset",
        "global_settings": "Assets/MonoBehaviour/UniversalRenderPipelineGlobalSettings.asset",
    }
    texts = {k: read_text(project / rel) for k, rel in files.items()}
    missing = [rel for k, rel in files.items() if texts[k] is None]
    add("files_present", "PASS" if not missing else "FAIL",
        {"missing": missing, "files": files})

    # ---- colour space -------------------------------------------------------
    ps = texts["project_settings"] or ""
    cm = re.search(r'^  m_ActiveColorSpace:\s*(\d+)', ps, re.M)
    color_space = {"value": int(cm.group(1)) if cm else None,
                   "name": {0: "Gamma", 1: "Linear"}.get(int(cm.group(1)) if cm else -1, "unknown")}
    add("color_space", "INFO", color_space)

    # ---- GraphicsSettings custom pipeline ----------------------------------
    gs = texts["graphics_settings"] or ""
    crp_ref = find_ref(gs, "m_CustomRenderPipeline")
    crp = resolve_ref(crp_ref, guids, project)
    urp_ok = (crp["exists"] and crp["path"] == files["urp_asset"] and crp_ref
              and crp_ref["fileID"] == "11400000")
    add("graphics_custom_render_pipeline", "PASS" if urp_ok else "FAIL",
        {"resolved": crp, "expected_path": files["urp_asset"],
         "fileID_is_11400000": bool(crp_ref and crp_ref["fileID"] == "11400000"),
         "graphics_serializedVersion": (re.search(r'^  serializedVersion:\s*(\d+)', gs, re.M) or [None, None])[1]
         if re.search(r'^  serializedVersion:\s*(\d+)', gs, re.M) else None})

    # ---- QualitySettings ----------------------------------------------------
    qs = texts["quality_settings"] or ""
    qm = re.search(r'^  m_CurrentQuality:\s*(\d+)', qs, re.M)
    current = int(qm.group(1)) if qm else None
    levels = parse_quality_levels(qs)
    q_ok = current is not None and 0 <= current < len(levels)
    q_detail_levels = []
    for lv in levels:
        entry = dict(lv)
        cm2 = re.search(r'fileID:\s*(-?\d+)', lv["customRenderPipeline"] or "")
        fid = cm2.group(1) if cm2 else None
        gm = re.search(r'guid:\s*([0-9a-f]{32})', lv["customRenderPipeline"] or "")
        entry["inherits_graphics_default"] = (fid == "0")
        if fid not in (None, "0") and gm:
            entry["resolved_path"] = guids.get(gm.group(1))
            entry["resolves_to_urp_asset"] = entry["resolved_path"] == files["urp_asset"]
        elif fid not in (None, "0"):
            q_ok = False
        q_detail_levels.append(entry)
    add("quality_levels", "PASS" if q_ok else "FAIL",
        {"current_quality_index": current,
         "current_quality_name": levels[current]["name"] if q_ok else None,
         "level_count": len(levels),
         "all_inherit_graphics_default": all(l["inherits_graphics_default"] for l in q_detail_levels),
         "levels": q_detail_levels})

    # ---- Global settings registration --------------------------------------
    gmap = parse_global_settings_map(gs)
    urp_key = "UnityEngine.Rendering.Universal.UniversalRenderPipeline"
    map_ref = None
    if gmap["entries"].get(urp_key):
        mm = REF_RE.search(gmap["entries"][urp_key])
        if mm:
            map_ref = {"fileID": mm.group(1), "guid": mm.group(2), "type": mm.group(3)}
    map_resolved = resolve_ref(map_ref, guids, project) if map_ref else None
    registered_ok = bool(map_resolved and map_resolved["exists"]
                         and map_resolved["path"] == files["global_settings"])
    add("global_settings_registered",
        "PASS" if registered_ok else "FAIL",
        {"map": gmap, "expected_key": urp_key,
         "resolved_entry": map_resolved,
         "expected_path": files["global_settings"],
         "explanation": "URP global settings asset is not registered in "
                        "GraphicsSettings.m_RenderPipelineGlobalSettingsMap; "
                        "GraphicsSettings.GetRenderPipelineSettings<T>() can only "
                        "return settings from a registered asset."})

    # ---- UniversalRP.asset --------------------------------------------------
    urp = texts["urp_asset"] or ""
    urp_script = resolve_ref(find_ref(urp, "m_Script"), guids, project)
    urp_fields = top_level_fields(urp)
    av = re.search(r'^  k_AssetVersion:\s*(\d+)', urp, re.M)
    asset_version = int(av.group(1)) if av else None
    renderer_list = re.findall(r'^\s*-\s*(\{fileID:\s*-?\d+,\s*guid:\s*[0-9a-f]{32},\s*type:\s*\d+\})',
                               (re.search(r'^  m_RendererDataList:\s*\n((?:\s+-.*\n)+)', urp, re.M) or [None, ""])[1], re.M)
    if not renderer_list:
        block = re.search(r'^  m_RendererDataList:\s*\n((?:\s+-\s*\{[^}]*\}\s*\n)+)', urp, re.M)
        if block:
            renderer_list = re.findall(r'\{fileID:[^}]*\}', block.group(1))
    renderer_refs = []
    for raw in renderer_list:
        rm = REF_RE.search(raw)
        ref = {"fileID": rm.group(1), "guid": rm.group(2), "type": rm.group(3)} if rm else None
        res = resolve_ref(ref, guids, project)
        res["script"] = None
        if res["exists"]:
            rt = read_text(project / res["path"]) or ""
            res["script"] = resolve_ref(find_ref(rt, "m_Script"), guids, project)
        renderer_refs.append(res)
    dri = re.search(r'^  m_DefaultRendererIndex:\s*(\d+)', urp, re.M)
    default_idx = int(dri.group(1)) if dri else None
    default_renderer = (renderer_refs[default_idx]
                        if default_idx is not None and 0 <= default_idx < len(renderer_refs) else None)
    default_renderer_is_2d = bool(
        default_renderer and default_renderer.get("path") == files["renderer2d"]
        and default_renderer.get("script") and default_renderer["script"]["exists"]
        and default_renderer["script"]["path"] == "Assets/Plugins/Unity.RenderPipelines.Universal.2D.Runtime.dll")
    rtype = re.search(r'^  m_RendererType:\s*(\d+)', urp, re.M)
    rtype_val = int(rtype.group(1)) if rtype else None

    def texture_field(text, field):
        m = re.search(r'^\s+%s:\s*(\{[^}]*\})' % re.escape(field), text, re.M)
        if not m:
            return {"present": False}
        rm = REF_RE.search(m.group(1))
        ref = {"fileID": rm.group(1), "guid": rm.group(2), "type": rm.group(3)} if rm else None
        res = resolve_ref(ref, guids, project)
        res["present"] = True
        if res["exists"]:
            res["png_size"] = png_size(project / res["path"])
        return res

    bn64 = texture_field(urp, "blueNoise64LTex")
    bayer = texture_field(urp, "bayerMatrixTex")
    tex_ok = (bn64.get("exists") and bn64.get("png_size") == [64, 64]
              and bayer.get("exists") and bayer.get("png_size") == [4, 4])
    urp_ok2 = bool(urp_script["exists"]
                   and urp_script["path"] == "Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll"
                   and asset_version == URP_ASSET_VERSION_EXPECTED
                   and default_renderer_is_2d and tex_ok)
    add("urp_asset_wiring", "PASS" if urp_ok2 else "FAIL", {
        "script": urp_script,
        "k_AssetVersion": asset_version,
        "k_AssetVersion_expected": URP_ASSET_VERSION_EXPECTED,
        "m_RendererType": rtype_val,
        "m_RendererDataList": renderer_refs,
        "m_DefaultRendererIndex": default_idx,
        "default_renderer_is_Renderer2D_with_2D_runtime_script": default_renderer_is_2d,
        "m_VolumeProfile": find_ref(urp, "m_VolumeProfile"),
        "textures": {"blueNoise64LTex": bn64, "bayerMatrixTex": bayer},
        "top_level_field_count": len(urp_fields),
    })
    if rtype_val == 1 and default_renderer_is_2d:
        add("urp_renderer_type_metadata", "WARN", {
            "m_RendererType": 1,
            "enum": "UniversalRenderPipelineAsset.RendererType.UniversalRenderer (=1); "
                    "Custom=0, UniversalRenderer=1, _2DRenderer=2 in 6000.0/staging",
            "actual_renderer_data": files["renderer2d"],
            "note": "Stale/mismatched metadata: runtime renderer selection reads "
                    "m_RendererDataList[m_DefaultRendererIndex], which is the 2D "
                    "Renderer2DData asset. In 6000.0/staging m_RendererType is only "
                    "read by legacy upgrade paths: OnAfterDeserialize when "
                    "k_AssetVersion < 5 (UniversalRenderPipelineAsset.cs L1750) and "
                    "editor-only UpgradeAsset when k_AssetPreviousVersion < 5 (L1843); "
                    "this asset is k_AssetVersion 12, so neither applies.", })

    # ---- Renderer2D.asset ---------------------------------------------------
    r2 = texts["renderer2d"] or ""
    r2_script = resolve_ref(find_ref(r2, "m_Script"), guids, project)
    debug = {}
    for f in ("debugReplacementPS", "hdrDebugViewPS"):
        ref = find_ref(r2, f)
        res = resolve_ref(ref, guids, project)
        res["state"] = shader_state(project / res["path"]) if res["exists"] else "missing"
        debug[f] = res
    pp_ref = resolve_ref(find_ref(r2, "m_PostProcessData"), guids, project)
    probe_zero = bool(re.search(r'probeVolumeResources:\s*\n(?:\s+\w+:\s*\{fileID:\s*0\}\s*\n)+', r2))
    r2_ok = bool(r2_script["exists"]
                 and r2_script["path"] == "Assets/Plugins/Unity.RenderPipelines.Universal.2D.Runtime.dll"
                 and pp_ref["exists"] and pp_ref["path"] == files["postprocess"]
                 and all(d["exists"] for d in debug.values()))
    add("renderer2d_wiring", "PASS" if r2_ok else "FAIL", {
        "script": r2_script,
        "debugShaders": debug,
        "m_PostProcessData": pp_ref,
        "probeVolumeResources_all_null": probe_zero,
        "m_RendererFeatures_empty": bool(re.search(r'm_RendererFeatures:\s*\[\]', r2)),
    })

    # ---- PostProcessData.asset ---------------------------------------------
    pp = texts["postprocess"] or ""
    pp_script = resolve_ref(find_ref(pp, "m_Script"), guids, project)
    shader_refs = []
    for f in POSTPROCESS_SHADER_FIELDS:
        m = re.search(r'^\s+%s:\s*(\{[^}]*\})' % re.escape(f), pp, re.M)
        if not m:
            shader_refs.append({"field": f, "resolved": False, "path": None, "state": "missing_field"})
            continue
        rm = REF_RE.search(m.group(1))
        ref = {"fileID": rm.group(1), "guid": rm.group(2), "type": rm.group(3)} if rm else None
        res = resolve_ref(ref, guids, project)
        res["field"] = f
        res["state"] = shader_state(project / res["path"]) if res["exists"] else "missing"
        shader_refs.append(res)
    overlay = {}
    if overlay_shaders_dir and overlay_shaders_dir.is_dir():
        for res in shader_refs:
            if res.get("path"):
                ov = overlay_shaders_dir / Path(res["path"]).name
                overlay[res["field"]] = {
                    "file": ov.name, "exists": ov.is_file(),
                    "state": shader_state(ov) if ov.is_file() else "missing",
                }
        for f, d in debug.items():
            if d.get("path"):
                ov = overlay_shaders_dir / Path(d["path"]).name
                overlay["renderer2d:" + f] = {
                    "file": ov.name, "exists": ov.is_file(),
                    "state": shader_state(ov) if ov.is_file() else "missing",
                }
    def covered(res_or_field, ov_key):
        if shader_state(project / res_or_field["path"]) != "stub":
            return True
        if overlay_shaders_dir and overlay_shaders_dir.is_dir():
            ov = overlay.get(ov_key) or {}
            return bool(ov.get("exists") and ov.get("state") == "body")
        return False
    stubs = [r for r in shader_refs if r.get("state") == "stub"]
    uncovered_shader_refs = [r["field"] for r in shader_refs if not covered(r, r["field"])]
    uncovered_debug = [f for f, d in debug.items()
                       if d.get("state") == "stub" and not covered(d, "renderer2d:" + f)]
    shader_detail = {
        "fields_expected": len(POSTPROCESS_SHADER_FIELDS),
        "resolved": sum(1 for r in shader_refs if r.get("exists")),
        "stub_in_baseline": len(stubs),
        "uncovered_by_overlay": uncovered_shader_refs,
        "refs": [{k: r.get(k) for k in ("field", "path", "exists", "state")} for r in shader_refs],
        "renderer2d_debug_uncovered": uncovered_debug,
    }
    add("postprocess_shader_refs",
        "PASS" if not uncovered_shader_refs and not uncovered_debug else "FAIL",
        shader_detail)

    tex_refs = re.findall(r'\{fileID:\s*2800000,\s*guid:\s*([0-9a-f]{32}),\s*type:\s*3\}', pp)
    tex_res = []
    for g in tex_refs:
        rel = guids.get(g)
        p = project / rel if rel else None
        tex_res.append({"guid": g, "path": rel, "exists": bool(p and p.is_file()),
                        "png_size": png_size(p) if p and p.is_file() else None})
    unique_tex_ok = all(t["exists"] for t in tex_res)
    # key textures: SMAA area/search and the first BlueNoise16 + first film grain
    def first_tex_after(anchor):
        m = re.search(anchor + r':\s*\n?\s*(?:-\s*)?\{fileID:\s*2800000,\s*guid:\s*([0-9a-f]{32})', pp)
        if not m:
            return None
        rel = guids.get(m.group(1))
        p = project / rel if rel else None
        return {"guid": m.group(1), "path": rel, "png_size": png_size(p) if p and p.is_file() else None}
    key_tex = {
        "blueNoise16LTex[0]": first_tex_after("blueNoise16LTex"),
        "filmGrainTex[0]": first_tex_after("filmGrainTex"),
        "smaaAreaTex": first_tex_after("smaaAreaTex"),
        "smaaSearchTex": first_tex_after("smaaSearchTex"),
    }
    sv = re.search(r'm_ShaderResourcesVersion:\s*(\d+)', pp)
    tv = re.search(r'm_TexturesResourcesVersion:\s*(\d+)', pp)
    pp_ok = bool(pp_script["exists"] and len(tex_refs) == 44 and unique_tex_ok
                 and all(r.get("exists") for r in shader_refs)
                 and sv is not None and tv is not None)
    add("postprocess_texture_and_version_wiring", "PASS" if pp_ok else "FAIL", {
        "script": pp_script,
        "texture_ref_count": len(tex_refs),
        "texture_refs_all_exist": unique_tex_ok,
        "unique_texture_guids": len(set(t["guid"] for t in tex_res)),
        "m_ShaderResourcesVersion": int(sv.group(1)) if sv else None,
        "m_TexturesResourcesVersion": int(tv.group(1)) if tv else None,
        "key_textures": key_tex,
        "texture_dirs": sorted({str(Path(t["path"]).parent).replace("\\", "/")
                                for t in tex_res if t["path"]}),
    })

    # ---- DefaultVolumeProfile ----------------------------------------------
    dvp = texts["default_volume"] or ""
    dvp_script = resolve_ref(find_ref(dvp, "m_Script"), guids, project)
    comp_refs = [m.group(1) for m in re.finditer(
        r'^\s*-\s*\{fileID:\s*11400000,\s*guid:\s*([0-9a-f]{32}),\s*type:\s*2\}', dvp, re.M)]
    comps = []
    for g in comp_refs:
        rel = guids.get(g)
        p = project / rel if rel else None
        item = {"guid": g, "path": rel, "exists": bool(p and p.is_file()), "script": None}
        if item["exists"]:
            ct = read_text(p) or ""
            item["script"] = resolve_ref(find_ref(ct, "m_Script"), guids, project)
        comps.append(item)
    dvp_guid = META_GUID_RE.search(read_text(project / (files["default_volume"] + ".meta")) or "")
    dvp_guid = dvp_guid.group(1) if dvp_guid else None
    refs_to_dvp = []
    if dvp_guid:
        for dp, _dn, fn in os.walk(assets):
            for f in fn:
                if not f.endswith((".asset", ".unity", ".prefab", ".mat")):
                    continue
                p = Path(dp) / f
                if p == project / files["default_volume"]:
                    continue
                t = read_text(p)
                if t and dvp_guid in t:
                    refs_to_dvp.append(str(p.relative_to(project)).replace("\\", "/"))
    comps_ok = (bool(comp_refs) and all(c["exists"] for c in comps)
                and all(c["script"] and c["script"]["exists"]
                        and c["script"]["path"] in (
                            "Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll",
                            "Assets/Plugins/Unity.RenderPipelines.Core.Runtime.dll")
                        for c in comps))
    add("default_volume_profile_components",
        "PASS" if (dvp_script["exists"] and comps_ok) else "FAIL", {
            "script": dvp_script,
            "guid": dvp_guid,
            "component_count": len(comp_refs),
            "component_paths": [c["path"] for c in comps],
            "all_components_resolve_to_exported_plugin_dll_scripts": comps_ok,
        })
    add("default_volume_profile_referenced",
        "PASS" if refs_to_dvp else "WARN", {
            "guid": dvp_guid,
            "referencing_assets": refs_to_dvp,
            "urp_asset_m_VolumeProfile": find_ref(urp, "m_VolumeProfile"),
            "note": "DefaultVolumeProfile.asset is not referenced by any asset, scene, "
                    "prefab or material in the project. URP expects the default profile "
                    "to be stored in URPDefaultVolumeProfileSettings inside the URP "
                    "global settings asset (URPDefaultVolumeProfileSetting.cs); the "
                    "per-asset UniversalRP.asset m_VolumeProfile is {fileID: 0}.",
        })

    # ---- UniversalRenderPipelineGlobalSettings.asset -----------------------
    gsa = texts["global_settings"] or ""
    gsa_script = resolve_ref(find_ref(gsa, "m_Script"), guids, project)
    gsa_fields = top_level_fields(gsa)
    missing_fields = [f for f in GLOBAL_SETTINGS_EXPECTED_FIELDS if f not in gsa_fields]
    has_settings_list = bool(re.search(r'm_SettingsList:|m_List:|^\s+-\s+rid:\s+\d+', gsa, re.M))
    gsa_ok = (gsa_script["exists"] and not missing_fields and has_settings_list)
    add("global_settings_asset_complete", "PASS" if gsa_ok else "FAIL", {
        "script": gsa_script,
        "top_level_fields_present": gsa_fields,
        "expected_fields_missing": missing_fields,
        "has_serialize_reference_settings_list": has_settings_list,
        "bytes": len(gsa.encode("utf-8")),
        "lines": len(gsa.splitlines()),
        "impact_hypothesis": (
            "If Unity loads this asset as-is, it has no URPDefaultVolumeProfileSettings "
            "or any other IRenderPipelineGraphicsSettings entries. GraphicsSettings."
            "GetRenderPipelineSettings<URPDefaultVolumeProfileSettings>() then returns "
            "null (GraphicsSettings.RenderPipelineGlobalSettings.bindings.cs), while "
            "UniversalRenderPipeline's constructor dereferences settings obtained from "
            "GetRenderPipelineSettings<T>() (runtime shaders/textures at "
            "UniversalRenderPipeline.cs ~L211-217 and defaultVolumeProfileSettings."
            "volumeProfile at ~L247-248). Whether Unity's editor-side URP Ensure()/"
            "migration repopulates the settings list on import is not verified without "
            "the Unity 6000.0.85f1 editor -> PENDING editor import."),
    })

    # ---- Script references to exported plugin DLLs in scenes ----------------
    dll_guids = {"c88ab7b37c4f350242674d2efd621c19": "Universal.Runtime",
                 "841024f847a9ee126ccc5cbf660ee0d4": "Universal.2D.Runtime"}
    # discover actual guids for the runtime DLL paths instead of hardcoding only
    for g, rel in guids.items():
        if rel in ("Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll",
                   "Assets/Plugins/Unity.RenderPipelines.Universal.2D.Runtime.dll",
                   "Assets/Plugins/Unity.RenderPipelines.Core.Runtime.dll"):
            dll_guids[g] = Path(rel).stem.replace("Unity.", "")
    scene_refs = {}
    scenes_dir = assets / "Scenes"
    if scenes_dir.is_dir():
        for sp in sorted(scenes_dir.glob("*.unity")):
            t = read_text(sp) or ""
            counts = {}
            for m in re.finditer(
                    r'm_Script:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*3\}', t):
                if m.group(2) in dll_guids:
                    key = "%s:%s" % (dll_guids[m.group(2)], m.group(1))
                    counts[key] = counts.get(key, 0) + 1
            if counts:
                scene_refs[sp.name] = counts
    add("plugin_dll_script_refs_in_scenes", "INFO", {
        "dll_guids": dll_guids,
        "scene_refs": scene_refs,
        "note": "Scenes reference MonoScripts inside exported plugin DLL .meta "
                "GUIDs (e.g. fileID 938447500 and 796348501). Whether Unity "
                "6000.0.85f1 resolves these DLL MonoScript fileIDs on import is "
                "PENDING and must be checked in the editor. If the official URP "
                "package is added to Packages/manifest.json instead, package "
                ".cs.meta GUIDs differ from these DLL refs and duplicate URP "
                "assemblies (Assets/Plugins DLL + package) must be resolved.",
    })

    failed = [c for c in checks if c["status"] == "FAIL"]
    warned = [c for c in checks if c["status"] == "WARN"]
    result = {
        "project": str(project),
        "upstream_reference": UPSTREAM_REF,
        "overlay_shaders_dir": str(overlay_shaders_dir) if overlay_shaders_dir else None,
        "summary": {
            "PASS": sum(1 for c in checks if c["status"] == "PASS"),
            "WARN": len(warned),
            "FAIL": len(failed),
            "INFO": sum(1 for c in checks if c["status"] == "INFO"),
        },
        "failed_checks": [c["id"] for c in failed],
        "warned_checks": [c["id"] for c in warned],
        "checks": checks,
        "unity_import_status": "PENDING (no Unity 6000.0.85f1 editor/license on agent VMs)",
    }
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", required=True, help="Unity project root")
    ap.add_argument("--overlay-shaders-dir", default=None,
                    help="optional dir of overlay .shader bodies (e.g. Assets/Shader) "
                         "used to check coverage of referenced stub shaders")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--strict", action="store_true", help="exit 1 if any FAIL")
    args = ap.parse_args(argv)
    proj = Path(args.project)
    ov = Path(args.overlay_shaders_dir) if args.overlay_shaders_dir else None
    res = audit(proj, ov)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print("agent35 audit_urp_wiring: %s" % res["summary"])
    for c in res["checks"]:
        print("  [%-4s] %s" % (c["status"], c["id"]))
        if c["status"] in ("FAIL", "WARN"):
            d = c["detail"]
            brief = {k: d[k] for k in ("explanation", "note", "expected_path",
                                        "uncovered_by_overlay", "missing_fields",
                                        "expected_fields_missing", "referencing_assets")
                     if k in d}
            print("         %s" % json.dumps(brief)[:400])
    return 1 if (args.strict and res["summary"]["FAIL"]) else 0


if __name__ == "__main__":
    sys.exit(main())
