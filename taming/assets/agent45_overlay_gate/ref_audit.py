#!/usr/bin/env python3
"""Deterministic rendering/script/shader GUID cross-reference audit for the
Taming Massage Parlor Unity 6000.0.85f1 export (tam05, agent-45 helper slice).

Usage:
  ref_audit.py --project <UnityProject> [--json out.json]
               [--summary-json out.json] [--strict] [--quiet]

What it checks (stdlib only, read-only):
  * GUID / .meta integrity: every Assets/**/*.meta GUID parsed, duplicate GUIDs,
    files missing a .meta, orphan .meta files.
  * Every Unity YAML object reference `{fileID: N, guid: G, type: T}` in
    Assets/**/*.{unity,prefab,asset,mat,...} and ProjectSettings/*.asset:
    builtin `0000000000000000*` GUIDs vs unresolved project GUIDs.
  * MonoBehaviour `m_Script` references: resolved scripts / DLLs, missing script
    GUIDs (`ERR_MISSING_SCRIPT_GUID`) and scriptless docs (`m_Script: {fileID: 0}`).
  * Shader inventory: 59 `.shader` files (AssetRipper DummyShaderTextExporter
    stub detection, ShaderLab name + Properties contract) and `.shadergraph`
    assets (multi-document JSON parse, GraphData m_Path, expected shader name).
  * Material inventory: m_Shader GUID -> shader/shadergraph path, fileID contract
    (`4800000` for `.shader`, `-6465566751694194690` for `.shadergraph`), dummy
    target detection, texture GUID resolution, keyword lists.
  * Non-material assets referencing shader GUIDs (e.g. PostProcessData.asset,
    Renderer2D.asset) so shader GUID remaps can be verified.
  * Render-reference fields (m_Font, m_LightingDataAsset, m_LightingSettings).
  * Stored TMP font GUID scalar fields (m_SourceFontFileGUID,
    m_CreationSettings.sourceFontFileGUID, referencedFontAssetGUID).

Exit codes: 0 = audit completed; with --strict: 0 only when error issues == 0,
1 otherwise; 2 = bad arguments. No network access, no project writes.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import re
import sys

SCHEMA = "taming-tam05-agent45-ref-audit/1"
SHADER_FID = "4800000"
SHADERGRAPH_FID = "-6465566751694194690"
BUILTIN_PREFIX = "0000000000000000"
TMP_STORED_GUID_FIELDS = {
    "m_SourceFontFileGUID",
    "sourceFontFileGUID",
    "referencedFontAssetGUID",
}
SCAN_EXTENSIONS = (
    ".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
    ".overrideController", ".mask", ".playable", ".shadervariants", ".mixer",
    ".renderTexture", ".physicMaterial", ".physicsMaterial2D", ".guiskin",
    ".flare", ".fontsettings", ".lighting", ".signal", ".spriteatlas",
    ".brush",
)
OBJECT_REF_RE = re.compile(
    r"\{fileID:\s*(-?\d+)(?:,\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(-?\d+))?\s*\}"
)
META_GUID_RE = re.compile(r"^guid:\s*([0-9a-f]{32})\s*$", re.M)
M_SCRIPT_RE = re.compile(r"^[ \t]*m_Script:[ \t]*(.+?)[ \t]*$", re.M)
SCALAR_GUID_RE = re.compile(
    r"^[ \t]*(?:-[ \t]+)?([A-Za-z_][\w.]*[Gg][Uu][Ii][Dd]):[ \t]*([0-9a-f]{32})[ \t]*$",
    re.M,
)
RENDER_FIELD_RE = re.compile(
    r"^[ \t]*(m_Font|m_LightingDataAsset|m_LightingSettings):[ \t]*(\{[^\r\n]*\})[ \t]*$",
    re.M,
)
SHADER_NAME_RE = re.compile(r'^[ \t]*Shader[ \t]+"([^"]+)"', re.M)
# AssetRipper emits this exact marker line inside real stubs.  Do not use a
# bare substring search: reconstructed shaders may mention the exporter in a
# prose comment.
DUMMY_MARKER_RE = re.compile(r"^[ \t]*//DummyShaderTextExporter[ \t]*\r?$", re.M)
PROP_BLOCK_RE = re.compile(r"^[ \t]*Properties[ \t]*\{(.*?)^[ \t]*\}", re.M | re.S)
PROP_RE = re.compile(
    r'^[ \t]*(?:\[[^\]]*\][ \t]*)*([A-Za-z_]\w*)[ \t]*\([ \t]*"[^"]*"[ \t]*,[ \t]*([^)]+?)[ \t]*\)[ \t]*=[ \t]*(.+?)[ \t]*$',
    re.M,
)
MAT_SHADER_RE = re.compile(
    r"^[ \t]*m_Shader:[ \t]*\{fileID:\s*(-?\d+)(?:,\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(-?\d+))?\s*\}",
    re.M,
)
MAT_TEX_RE = re.compile(
    r"^([ \t]*)([A-Za-z_]\w*):[ \t]*\r?\n[ \t]*m_Texture:[ \t]*\{fileID:\s*(-?\d+)(?:,\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(-?\d+))?\s*\}",
    re.M,
)
KEYWORD_LIST_RE = r"^[ \t]*%s:[ \t]*(.*?)(?=^[ \t]*[A-Za-z_]|^\S|\Z)"


class AuditError(RuntimeError):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def read_text(path: str) -> str:
    raw = read_bytes(path)
    if b"\x00" in raw[:4096]:
        return ""
    return raw.decode("utf-8", errors="replace")


def rel_posix(path: str, root: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def load_guid_map(project: str):
    """Return (guids, duplicates, meta_paths, stats). Scans Assets and Packages."""
    guids: dict[str, str] = {}
    duplicates: dict[str, list[str]] = collections.defaultdict(list)
    meta_paths: list[str] = []
    for top in ("Assets", "Packages"):
        base = os.path.join(project, top)
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs.sort()
            for name in sorted(files):
                if not name.endswith(".meta"):
                    continue
                path = os.path.join(root, name)
                meta_paths.append(path)
                text = read_text(path)
                m = META_GUID_RE.search(text)
                if not m:
                    continue
                guid = m.group(1)
                asset_rel = rel_posix(path[:-5], project)
                if guid in guids:
                    duplicates[guid].append(asset_rel)
                else:
                    guids[guid] = asset_rel
    return guids, dict(duplicates), meta_paths


def parse_properties(text: str):
    m = PROP_BLOCK_RE.search(text)
    if not m:
        return []
    props = []
    for pm in PROP_RE.finditer(m.group(1)):
        props.append({
            "name": pm.group(1),
            "type": " ".join(pm.group(2).split()),
        })
    return props


def parse_shadergraph_documents(text: str):
    """ShaderGraph files are concatenated JSON objects (GraphData + nodes).

    Returns (document_count, graph_data_dict_or_None, error_or_None).
    """
    decoder = json.JSONDecoder()
    idx = 0
    length = len(text)
    count = 0
    graph_data = None
    first_error = None
    while idx < length:
        while idx < length and text[idx] in " \t\r\n\ufeff":
            idx += 1
        if idx >= length:
            break
        try:
            obj, end = decoder.raw_decode(text, idx)
        except ValueError as exc:
            first_error = "offset %d: %s" % (idx, exc)
            break
        count += 1
        if isinstance(obj, dict) and obj.get("m_Type") == "UnityEditor.ShaderGraph.GraphData":
            graph_data = obj
        idx = end
    return count, graph_data, first_error


def graph_shader_name_contract(graph_data, graph_path: str):
    """Return (generated_name, recovered_contract_name, suggested_filename, mismatch).

    ShaderGraphImporter generates `Shader "m_Path/filename"`.  AssetRipper
    flattened original stub filenames by replacing `/` with `_`
    (`TextMeshPro/SRP/TMP_SDF-URP Lit` -> `TextMeshPro_SRP_TMP_SDF-URP Lit`).
    Renaming the recovered graph to the flattened stub basename therefore makes
    the generated shader name repeat the path (`TextMeshPro/SRP/TextMeshPro_SRP_...`)
    instead of matching the exported shader name.  Detect that pattern.
    """
    if not isinstance(graph_data, dict):
        return None, None, None, False
    path = graph_data.get("m_Path")
    if not isinstance(path, str):
        return None, None, None, False
    base = os.path.splitext(os.path.basename(graph_path))[0]
    stripped = path.strip("/")
    generated = (stripped + "/" + base) if stripped else base
    contract = None
    suggested = None
    mismatch = False
    if stripped:
        flattened_prefix = stripped.replace("/", "_") + "_"
        if base.startswith(flattened_prefix) and len(base) > len(flattened_prefix):
            original_base = base[len(flattened_prefix):]
            contract = stripped + "/" + original_base
            suggested = original_base + ".shadergraph"
            mismatch = contract != generated
    return generated, contract, suggested, mismatch


def parse_keyword_list(text: str, field: str):
    m = re.search(KEYWORD_LIST_RE % re.escape(field), text, re.M)
    if not m:
        return []
    inline = m.group(1).strip()
    if inline.startswith("[") and inline.endswith("]"):
        inner = inline[1:-1].strip()
        return [x.strip() for x in inner.split(",") if x.strip()]
    rest = m.group(0).split("\n", 1)[1] if "\n" in m.group(0) else ""
    out = []
    for line in rest.splitlines():
        s = line.strip()
        if s.startswith("- "):
            out.append(s[2:].strip())
        elif s:
            break
    return out


def audit_project(project: str):
    project = os.path.abspath(project)
    if not os.path.isdir(os.path.join(project, "Assets")):
        raise AuditError("not a Unity project (Assets missing): " + project)

    guids, duplicates, meta_paths = load_guid_map(project)
    issues: list[dict] = []
    stats = {}

    def add_issue(code: str, severity: str, **kw):
        item = {"code": code, "severity": severity}
        item.update(kw)
        issues.append(item)

    for guid, extra in sorted(duplicates.items()):
        add_issue("ERR_DUPLICATE_GUID", "error", guid=guid,
                  assets=sorted([guids[guid]] + extra))

    # --- Missing / orphan .meta ------------------------------------------------
    files_no_meta = collections.defaultdict(list)
    assets_files = []
    assets_base = os.path.join(project, "Assets")
    for root, dirs, files in os.walk(assets_base):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(root, name)
            rel = rel_posix(path, project)
            if name.endswith(".meta"):
                target = path[:-5]
                if not os.path.exists(target):
                    add_issue("ERR_ORPHAN_META", "error", path=rel)
                continue
            assets_files.append(rel)
            if not os.path.exists(path + ".meta"):
                ext = os.path.splitext(name)[1].lower() or "(noext)"
                files_no_meta[ext].append(rel)
                if ext == ".cs":
                    add_issue("WARN_SCRIPT_WITHOUT_META", "warning", path=rel)
                else:
                    add_issue("ERR_MISSING_META", "error", path=rel)
    stats["files_under_assets"] = len(assets_files)
    stats["metas_total"] = len(meta_paths)
    stats["unique_guids"] = len(guids)
    stats["duplicate_guids"] = len(duplicates)
    stats["files_without_meta"] = {k: len(v) for k, v in sorted(files_no_meta.items())}

    # --- Shaders & ShaderGraphs ------------------------------------------------
    shaders = []
    shadergraphs = []
    for rel in assets_files:
        if rel.endswith(".shader"):
            path = os.path.join(project, *rel.split("/"))
            raw = read_bytes(path)
            text = raw.decode("utf-8", errors="replace")
            meta_path = path + ".meta"
            guid = None
            if os.path.isfile(meta_path):
                m = META_GUID_RE.search(read_text(meta_path))
                guid = m.group(1) if m else None
            nm = SHADER_NAME_RE.search(text)
            props = parse_properties(text)
            entry = {
                "path": rel,
                "guid": guid,
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
                "dummy": bool(DUMMY_MARKER_RE.search(text)),
                "shader_name": nm.group(1) if nm else None,
                "properties": props,
            }
            shaders.append(entry)
            if entry["dummy"]:
                add_issue("ERR_SHADER_DUMMY_STUB", "error", path=rel, guid=guid,
                          shader_name=entry["shader_name"])
        elif rel.endswith(".shadergraph"):
            path = os.path.join(project, *rel.split("/"))
            raw = read_bytes(path)
            text = raw.decode("utf-8", errors="replace")
            meta_path = path + ".meta"
            guid = None
            if os.path.isfile(meta_path):
                m = META_GUID_RE.search(read_text(meta_path))
                guid = m.group(1) if m else None
            count, graph_data, error = parse_shadergraph_documents(text)
            generated, contract, suggested, mismatch = graph_shader_name_contract(
                graph_data, rel)
            entry = {
                "path": rel,
                "guid": guid,
                "bytes": len(raw),
                "sha256": sha256_bytes(raw),
                "json_documents": count,
                "graph_json_error": error,
                "graph_shader_name": generated,
                "contract_shader_name": contract,
                "suggested_graph_filename": suggested,
                "shader_name_mismatch": mismatch,
                "graph_sg_version": graph_data.get("m_SGVersion") if isinstance(graph_data, dict) else None,
                "keywords_declared": text.count("ShaderKeyword"),
            }
            shadergraphs.append(entry)
            if error or graph_data is None:
                add_issue("ERR_SHADERGRAPH_INVALID_JSON", "error", path=rel,
                          detail=error or "GraphData document missing")
            if guid is None:
                add_issue("ERR_SHADERGRAPH_NO_META", "error", path=rel)
            if mismatch:
                add_issue("WARN_SHADERGRAPH_SHADER_NAME_MISMATCH", "warning",
                          path=rel, generated_shader_name=generated,
                          contract_shader_name=contract,
                          suggested_filename=suggested)
    stats["shaders"] = len(shaders)
    stats["dummy_shaders"] = sum(1 for s in shaders if s["dummy"])
    stats["shadergraphs"] = len(shadergraphs)
    stats["shadergraph_name_mismatches"] = sum(
        1 for g in shadergraphs if g["shader_name_mismatch"])

    # --- Materials -------------------------------------------------------------
    materials = []
    for rel in assets_files:
        if not rel.endswith(".mat"):
            continue
        path = os.path.join(project, *rel.split("/"))
        text = read_text(path)
        mm = MAT_SHADER_RE.search(text)
        entry = {"path": rel, "shader_ref": None, "shader_path": None,
                 "shader_kind": None, "shader_dummy": None,
                 "shader_name": None, "fileid_ok": None,
                 "valid_keywords": [], "invalid_keywords": [],
                 "tex_refs": 0, "tex_unresolved": 0}
        if not mm:
            add_issue("ERR_MATERIAL_NO_SHADER_REF", "error", path=rel)
        else:
            fid, guid, typ = mm.group(1), mm.group(2), mm.group(3)
            entry["shader_ref"] = {"fileID": int(fid), "guid": guid,
                                   "type": int(typ) if typ is not None else None}
            target = guids.get(guid) if guid else None
            entry["shader_path"] = target
            if not guid or target is None:
                add_issue("ERR_MATERIAL_SHADER_UNRESOLVED", "error", path=rel,
                          guid=guid)
            else:
                entry["shader_kind"] = os.path.splitext(target)[1].lstrip(".")
                stub = next((s for s in shaders if s["path"] == target), None)
                graph = next((g for g in shadergraphs if g["path"] == target), None)
                if stub:
                    entry["shader_dummy"] = stub["dummy"]
                    entry["shader_name"] = stub["shader_name"]
                    expected_fid = SHADER_FID
                elif graph:
                    entry["shader_dummy"] = False
                    entry["shader_name"] = graph["graph_shader_name"]
                    expected_fid = SHADERGRAPH_FID
                else:
                    expected_fid = None
                    add_issue("ERR_MATERIAL_SHADER_TYPE", "error", path=rel,
                              shader_path=target)
                if expected_fid is not None:
                    entry["fileid_ok"] = (fid == expected_fid)
                    if not entry["fileid_ok"]:
                        add_issue("ERR_MATERIAL_SHADER_FILEID", "error", path=rel,
                                  shader_path=target, expected_fileID=int(expected_fid),
                                  actual_fileID=int(fid))
                if entry["shader_dummy"]:
                    add_issue("ERR_MATERIAL_SHADER_DUMMY", "error", path=rel,
                              shader_path=target)
        entry["valid_keywords"] = parse_keyword_list(text, "m_ValidKeywords")
        entry["invalid_keywords"] = parse_keyword_list(text, "m_InvalidKeywords")
        for tm in MAT_TEX_RE.finditer(text):
            _indent, prop, tfid, tguid, _ttyp = tm.groups()
            entry["tex_refs"] += 1
            if tguid and not tguid.startswith(BUILTIN_PREFIX) and tguid not in guids:
                entry["tex_unresolved"] += 1
                add_issue("ERR_MATERIAL_TEXTURE_UNRESOLVED", "error", path=rel,
                          property=prop, guid=tguid)
        materials.append(entry)
    stats["materials"] = len(materials)
    stats["material_shader_resolved"] = sum(
        1 for m in materials if m["shader_path"] is not None)
    stats["material_shader_dummy"] = sum(
        1 for m in materials if m["shader_dummy"])
    stats["material_fileid_bad"] = sum(
        1 for m in materials if m["fileid_ok"] is False)
    stats["material_tex_refs"] = sum(m["tex_refs"] for m in materials)
    stats["material_tex_unresolved"] = sum(m["tex_unresolved"] for m in materials)

    # --- Object references across YAML assets + ProjectSettings ---------------
    yaml_files = []
    for rel in assets_files:
        if rel.lower().endswith(SCAN_EXTENSIONS):
            yaml_files.append(rel)
    settings_dir = os.path.join(project, "ProjectSettings")
    if os.path.isdir(settings_dir):
        for name in sorted(os.listdir(settings_dir)):
            if name.endswith(".asset"):
                yaml_files.append("ProjectSettings/" + name)

    unresolved_object = collections.OrderedDict()
    missing_scripts = []
    scriptless_docs = []
    resolved_script_guids = set()
    non_material_shader_refs = {}
    render_fields = collections.defaultdict(lambda: collections.Counter())
    render_field_unresolved = []
    scalar_unresolved = collections.Counter()
    scalar_resolved = collections.Counter()
    scalar_details = collections.defaultdict(list)
    total_refs = 0
    builtin_refs = 0
    shaders_by_guid = {}
    shadergraphs_by_guid = {}

    for s in shaders:
        if s["guid"]:
            shaders_by_guid[s["guid"]] = s["path"]
    for g in shadergraphs:
        if g["guid"]:
            shadergraphs_by_guid[g["guid"]] = g["path"]

    for rel in yaml_files:
        path = os.path.join(project, *rel.split("/"))
        try:
            text = read_text(path)
        except OSError:
            continue
        if not text or len(text) > 8_000_000:
            continue

        # m_Script lines (scenes, prefabs, assets)
        for sm in M_SCRIPT_RE.finditer(text):
            line_no = text.count("\n", 0, sm.start()) + 1
            value = sm.group(1).strip()
            ref = OBJECT_REF_RE.fullmatch(value)
            if not ref:
                continue
            fid, guid, typ = ref.groups()
            if int(fid) == 0 and not guid:
                scriptless_docs.append({"path": rel, "line": line_no})
                add_issue("WARN_SCRIPTLESS_MONOBEHAVIOUR", "warning",
                          path=rel, line=line_no)
                continue
            if guid and guid.startswith(BUILTIN_PREFIX):
                continue
            target = guids.get(guid) if guid else None
            if target is None:
                missing_scripts.append({
                    "path": rel, "line": line_no, "fileID": int(fid),
                    "guid": guid, "type": int(typ) if typ is not None else None,
                })
                add_issue("ERR_MISSING_SCRIPT_GUID", "error", path=rel,
                          line=line_no, fileID=int(fid), guid=guid)
            else:
                resolved_script_guids.add(guid)

        # all object refs
        file_shader_guids = collections.Counter()
        for om in OBJECT_REF_RE.finditer(text):
            fid, guid, typ = om.groups()
            if not guid:
                continue
            total_refs += 1
            if guid.startswith(BUILTIN_PREFIX):
                builtin_refs += 1
                continue
            target = guids.get(guid)
            if target is None:
                bucket = unresolved_object.setdefault(guid, {
                    "guid": guid, "count": 0, "examples": [],
                })
                bucket["count"] += 1
                if len(bucket["examples"]) < 6:
                    line_no = text.count("\n", 0, om.start()) + 1
                    bucket["examples"].append({
                        "path": rel, "line": line_no, "fileID": int(fid),
                        "type": int(typ) if typ is not None else None,
                    })
            elif guid in shaders_by_guid or guid in shadergraphs_by_guid:
                file_shader_guids[guid] += 1
        if file_shader_guids and not rel.endswith(".mat"):
            non_material_shader_refs[rel] = [
                {
                    "guid": g,
                    "shader_path": shaders_by_guid.get(g) or shadergraphs_by_guid.get(g),
                    "count": c,
                }
                for g, c in sorted(file_shader_guids.items())
            ]

        # render-reference fields (m_Font etc.)
        for rm in RENDER_FIELD_RE.finditer(text):
            field, ref_text = rm.group(1), rm.group(2)
            ref = OBJECT_REF_RE.fullmatch(ref_text.strip())
            if not ref:
                continue
            fid, guid, _typ = ref.groups()
            if int(fid) == 0 and not guid:
                render_fields[field]["null_reference"] += 1
            elif guid and guid.startswith(BUILTIN_PREFIX):
                render_fields[field]["builtin"] += 1
            elif not guid:
                render_fields[field]["local"] += 1
            elif guid in guids:
                render_fields[field]["resolved"] += 1
            else:
                render_fields[field]["unresolved"] += 1
                line_no = text.count("\n", 0, rm.start()) + 1
                render_field_unresolved.append({
                    "path": rel, "line": line_no, "field": field,
                    "fileID": int(fid), "guid": guid,
                })

        # scalar GUID-valued fields (TMP stored font GUIDs etc.)
        for gm in SCALAR_GUID_RE.finditer(text):
            field, guid = gm.group(1), gm.group(2)
            if guid.startswith(BUILTIN_PREFIX):
                continue
            if guid in guids:
                scalar_resolved[field] += 1
            else:
                scalar_unresolved[field] += 1
                if len(scalar_details[field]) < 12:
                    line_no = text.count("\n", 0, gm.start()) + 1
                    scalar_details[field].append({
                        "path": rel, "line": line_no, "guid": guid,
                    })

    for guid, bucket in unresolved_object.items():
        add_issue("ERR_UNRESOLVED_GUID", "error", guid=guid,
                  count=bucket["count"], examples=bucket["examples"])
    for field, count in sorted(scalar_unresolved.items()):
        key = field.split(".")[-1]
        severity = "warning" if key in TMP_STORED_GUID_FIELDS else "error"
        code = ("WARN_TMP_STORED_FONT_GUID_UNRESOLVED"
                if severity == "warning" else "ERR_UNRESOLVED_SCALAR_GUID")
        add_issue(code, severity, field=field, count=count,
                  examples=scalar_details[field])
    for item in render_field_unresolved:
        add_issue("ERR_RENDER_FIELD_UNRESOLVED", "error", **item)

    stats["yaml_files_scanned"] = len(yaml_files)
    stats["object_guids_total"] = total_refs
    stats["object_guids_builtin"] = builtin_refs
    stats["unresolved_object_guids"] = len(unresolved_object)
    stats["unresolved_object_occurrences"] = sum(
        b["count"] for b in unresolved_object.values())
    stats["missing_script_guid_docs"] = len(missing_scripts)
    stats["scriptless_monobehaviour_docs"] = len(scriptless_docs)
    stats["resolved_script_guids"] = len(resolved_script_guids)
    stats["non_material_shader_ref_files"] = len(non_material_shader_refs)
    stats["non_material_shader_ref_edges"] = sum(
        len(v) for v in non_material_shader_refs.values())
    stats["scalar_guids_resolved"] = dict(sorted(scalar_resolved.items()))
    stats["scalar_guids_unresolved"] = dict(sorted(scalar_unresolved.items()))
    stats["render_ref_fields"] = {
        k: dict(v) for k, v in sorted(render_fields.items())
    }

    error_counts = collections.Counter(
        i["code"] for i in issues if i["severity"] == "error")
    warning_counts = collections.Counter(
        i["code"] for i in issues if i["severity"] == "warning")

    return {
        "schema": SCHEMA,
        "project": project,
        "summary": {
            "stats": stats,
            "errors": sum(error_counts.values()),
            "warnings": sum(warning_counts.values()),
            "error_codes": dict(sorted(error_counts.items())),
            "warning_codes": dict(sorted(warning_counts.items())),
        },
        "issues": issues,
        "shaders": shaders,
        "shadergraphs": shadergraphs,
        "materials": materials,
        "missing_script_guid_docs": missing_scripts,
        "scriptless_monobehaviour_docs": scriptless_docs,
        "unresolved_object_guids": unresolved_object,
        "non_material_shader_refs": non_material_shader_refs,
        "render_ref_unresolved": render_field_unresolved,
        "duplicate_guids": duplicates,
    }


def compact_summary(report: dict):
    return {
        "schema": report["schema"],
        "project": os.path.basename(report["project"]),
        "summary": report["summary"],
        "missing_script_guid_docs": report["missing_script_guid_docs"],
        "scriptless_monobehaviour_docs": report["scriptless_monobehaviour_docs"],
        "unresolved_object_guids": report["unresolved_object_guids"],
        "non_material_shader_refs": report["non_material_shader_refs"],
        "duplicate_guids": report["duplicate_guids"],
        "shader_names": {s["path"]: s["shader_name"] for s in report["shaders"]},
    }


def print_report(report: dict, quiet: bool = False):
    s = report["summary"]
    st = s["stats"]
    lines = [
        "assets=%d metas=%d unique_guids=%d dup_guids=%d missing_meta=%s" % (
            st["files_under_assets"], st["metas_total"], st["unique_guids"],
            st["duplicate_guids"], st["files_without_meta"]),
        "shaders=%d dummy=%d shadergraphs=%d" % (
            st["shaders"], st["dummy_shaders"], st["shadergraphs"]),
        "materials=%d shader_resolved=%d shader_dummy=%d fileid_bad=%d tex_refs=%d tex_unresolved=%d" % (
            st["materials"], st["material_shader_resolved"],
            st["material_shader_dummy"], st["material_fileid_bad"],
            st["material_tex_refs"], st["material_tex_unresolved"]),
        "yaml_files=%d object_refs=%d builtin=%d unresolved_guid=%d (%d occ) missing_script_guid_docs=%d scriptless_mb=%d" % (
            st["yaml_files_scanned"], st["object_guids_total"],
            st["object_guids_builtin"], st["unresolved_object_guids"],
            st["unresolved_object_occurrences"],
            st["missing_script_guid_docs"],
            st["scriptless_monobehaviour_docs"]),
        "non_material_shader_ref_files=%d edges=%d render_ref_fields=%s" % (
            st["non_material_shader_ref_files"],
            st["non_material_shader_ref_edges"],
            json.dumps(st["render_ref_fields"], sort_keys=True)),
        "errors=%d warnings=%d" % (s["errors"], s["warnings"]),
    ]
    for line in lines:
        print(line)
    if quiet:
        return
    for code, count in s["error_codes"].items():
        print("  [%s] %d" % (code, count))
    for code, count in s["warning_codes"].items():
        print("  [%s] %d" % (code, count))
    for item in report["missing_script_guid_docs"]:
        print("  missing script: %s:%d fileID=%s guid=%s" % (
            item["path"], item["line"], item["fileID"], item["guid"]))
    for item in report["scriptless_monobehaviour_docs"]:
        print("  scriptless MB: %s:%d" % (item["path"], item["line"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project", required=True)
    parser.add_argument("--json", default=None, help="write full JSON report")
    parser.add_argument("--summary-json", default=None, help="write compact JSON summary")
    parser.add_argument("--strict", action="store_true",
                        help="exit 1 when any error-level issue exists")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = audit_project(args.project)
    except AuditError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2
    print_report(report, quiet=args.quiet)
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=1, sort_keys=True)
            handle.write("\n")
    if args.summary_json:
        os.makedirs(os.path.dirname(os.path.abspath(args.summary_json)), exist_ok=True)
        with open(args.summary_json, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(compact_summary(report), handle, indent=2, sort_keys=True)
            handle.write("\n")
    if args.strict and report["summary"]["errors"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
