#!/usr/bin/env python3
"""Audit (and safely normalize keywords in) Taming Unity materials for tam05.

Standard-library only. Works against the exported Unity project assembled by
scripts/taming/prepare_project.py and the verified shader contract in
shader_contract.json (built by build_contract.py from Unity 6000.0.85f1 URP/
Core/ShaderGraph 17.0.4, Spine 4.2, and TMP 3.2.0-pre.15 sources).

What it checks
--------------
* every .mat m_Shader GUID resolves to a project shader stub and a contract entry;
* m_ValidKeywords / m_InvalidKeywords agree with keywords explicitly declared by
  the real upstream shader (#pragma multi_compile / shader_feature);
* m_TexEnvs / m_Ints / m_Floats / m_Colors keys against the shader Properties,
  reporting stale saved properties, absent declared properties, and section/category
  mismatches (e.g. Color declared but stored as Float);
* every non-null material texture GUID resolves to an existing asset;
* every shader stub still carries the //DummyShaderTextExporter marker.

Patch mode
----------
--apply rewrites ONLY m_ValidKeywords / m_InvalidKeywords (order-preserving list
membership fix; the set of enabled keywords is unchanged). It preserves UTF-8 BOM
and line endings, writes nothing unless the parsed lists actually change, verifies
the re-parsed lists, and is idempotent. No property is added or removed; stale
saved properties are reported but intentionally left untouched (see README).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONTRACT = os.path.join(SCRIPT_DIR, "shader_contract.json")
SCHEMA = "agent41-tam05-material-audit/1"

CLEANUP_RULES = [
    {
        "id": "R1-keyword-membership",
        "rule": "A material keyword belongs in m_ValidKeywords iff the real upstream shader declares it with #pragma multi_compile / shader_feature (or a built-in shortcut keyword). Otherwise it belongs in m_InvalidKeywords.",
        "action": "Reclassify list membership only; keep every enabled keyword in the union m_ValidKeywords + m_InvalidKeywords. Never add/remove enabled keywords.",
        "implemented_by": "material_audit.py --apply",
    },
    {
        "id": "R2-stale-saved-properties",
        "rule": "Keys in m_SavedProperties not declared in the shader Properties block are stale leftovers from older shaders (Standard/URP/HDRP/full-TMP). Unity ignores them at render time, and they are original material provenance.",
        "action": "Do not prune during compile/rendering repair. Leave untouched; only remove if a material is deliberately re-authored.",
        "implemented_by": "audit only (no property deletion)",
    },
    {
        "id": "R3-absent-declared-properties",
        "rule": "Shader-declared Properties missing from m_SavedProperties simply use shader defaults (and _ST vectors are represented by m_TexEnvs scale/offset). This is valid Unity material serialization.",
        "action": "No patch needed; informational only.",
        "implemented_by": "audit only",
    },
    {
        "id": "R4-custom-ui-shaders",
        "rule": "UI/HeartSaturation and UI/Multiply have no upstream source; original export-stub Properties are the contract. HeartObedience_Mat/MultiplyMaterial carry legacy UI leftovers (_EnableExternalAlpha, _ZWrite float; _RendererColor color) not present in those Properties.",
        "action": "Leave the saved values in the materials; do not add properties to the reconstructed shaders without original-shader evidence.",
        "implemented_by": "audit only",
    },
    {
        "id": "R5-spine-material-toggle",
        "rule": "Spine _USE8NEIGHBOURHOOD_ON is a Property MaterialToggle expression, not a #pragma keyword in Spine 4.2 shaders; it must stay in m_InvalidKeywords.",
        "action": "No change; already correctly classified in all 15 Spine materials.",
        "implemented_by": "audit only",
    },
    {
        "id": "R6-tmp-srp-keywords",
        "rule": "TMP SRP .shadergraph files declare zero shader keywords; Boolean graph properties (_BevelType, _OutlineMode) are float properties. HDRP/URP global keywords on those materials are stale and belong in m_InvalidKeywords.",
        "action": "Audit only; no material currently needs a TMP-SRP keyword move.",
        "implemented_by": "audit only",
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def relpath(path: str, root: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def parse_shader_name(text: str):
    m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
    return m.group(1) if m else None


def parse_keyword_list(text: str, key: str):
    """Parse a Unity 2021+ material keyword list; returns None when absent."""
    text = text.replace("\r\n", "\n")
    if re.search(rf"^  {key}: \[\]\s*$", text, re.M):
        return []
    m = re.search(rf"^  {key}:[ \t]*\n((?:  - [^\n]*(?:\n|$))*)", text, re.M)
    if not m:
        return None
    return [line[4:].strip() for line in m.group(1).splitlines() if line.startswith("  - ")]


def parse_saved_properties(text: str) -> dict:
    """Parse m_SavedProperties sections from Unity material YAML."""
    props = {"m_TexEnvs": {}, "m_Ints": {}, "m_Floats": {}, "m_Colors": {}}
    in_saved = False
    section = None
    current_tex = None
    for line in text.splitlines():
        if line.startswith("  m_SavedProperties:"):
            in_saved = True
            continue
        if not in_saved:
            continue
        if re.match(r"^  [A-Za-z_][A-Za-z0-9_]*:", line):
            break
        m = re.match(r"^    (m_TexEnvs|m_Ints|m_Floats|m_Colors):(.*)$", line)
        if m:
            section = m.group(1)
            current_tex = None
            continue
        if section is None:
            continue
        if line.startswith("      ") and not line.startswith("        "):
            em = re.match(r"^      ([A-Za-z_][A-Za-z0-9_]*):(.*)$", line)
            if em:
                name = em.group(1)
                if section == "m_TexEnvs":
                    props["m_TexEnvs"][name] = {"m_Texture": None}
                    current_tex = name
                else:
                    props[section][name] = em.group(2).strip()
                    current_tex = None
            continue
        if section == "m_TexEnvs" and current_tex and line.startswith("        m_Texture:"):
            tm = re.search(
                r"\{fileID: (\d+)(?:, guid: ([0-9a-f]{32}), type: (\d+))?\}",
                line,
            )
            if tm:
                props["m_TexEnvs"][current_tex]["m_Texture"] = {
                    "fileID": int(tm.group(1)),
                    "guid": tm.group(2),
                    "type": int(tm.group(3)) if tm.group(3) else None,
                }
    return props


def parse_material_header(text: str) -> dict:
    text = text.replace("\r\n", "\n")

    def grab(pattern):
        m = re.search(pattern, text, re.M)
        return m.group(1) if m else None

    shader = re.search(
        r"^  m_Shader: \{fileID: (\d+), guid: ([0-9a-f]{32}), type: (\d+)\}",
        text,
        re.M,
    )
    queue = grab(r"^  m_CustomRenderQueue: (-?\d+)\s*$")
    lm = grab(r"^  m_LightmapFlags: (\d+)\s*$")
    disabled = re.search(
        r"^  disabledShaderPasses:\n((?:  - [^\n]*(?:\n|$))*)", text, re.M
    )
    return {
        "name": grab(r"^  m_Name: (.*?)\s*$"),
        "shader_file_id": int(shader.group(1)) if shader else None,
        "shader_guid": shader.group(2) if shader else None,
        "shader_type": int(shader.group(3)) if shader else None,
        "custom_render_queue": int(queue) if queue is not None else None,
        "lightmap_flags": int(lm) if lm is not None else None,
        "disabled_shader_passes": [
            x[4:].strip() for x in disabled.group(1).splitlines() if x.startswith("  - ")
        ]
        if disabled
        else [],
    }


def build_guid_index(project: str):
    assets = os.path.join(project, "Assets")
    index = {}
    duplicates = []
    for dp, _dn, fn in os.walk(assets):
        for fname in fn:
            if not fname.endswith(".meta"):
                continue
            mpath = os.path.join(dp, fname)
            with open(mpath, "r", encoding="utf-8-sig", errors="replace") as fh:
                head = fh.read(1024)
            m = re.search(r"^guid: ([0-9a-f]{32})\s*$", head, re.M)
            if not m:
                continue
            guid = m.group(1)
            target = mpath[: -len(".meta")]
            if guid in index:
                duplicates.append(
                    {"guid": guid, "first": relpath(index[guid], project), "duplicate": relpath(target, project)}
                )
            else:
                index[guid] = target
    return index, duplicates


def scan_shader_stubs(project: str):
    """Return ({shader_name: info}, {guid: shader_name}, list_of_files)."""
    shader_dir = os.path.join(project, "Assets", "Shader")
    by_name = {}
    by_guid = {}
    stubs = []
    for fname in sorted(os.listdir(shader_dir)):
        if not fname.endswith(".shader"):
            continue
        path = os.path.join(shader_dir, fname)
        text = read_text(path)
        name = parse_shader_name(text)
        meta_path = path + ".meta"
        meta = read_text(meta_path) if os.path.exists(meta_path) else ""
        gm = re.search(r"^guid: ([0-9a-f]{32})\s*$", meta, re.M)
        guid = gm.group(1) if gm else None
        info = {
            "file": relpath(path, project),
            "name": name,
            "guid": guid,
            "dummy_marker": "//DummyShaderTextExporter" in text,
            "bytes": os.path.getsize(path),
            "sha256": sha256_file(path),
        }
        stubs.append(info)
        if name:
            by_name[name] = info
        if guid:
            by_guid[guid] = name
    return by_name, by_guid, stubs


def contract_shader_map(contract: dict) -> dict:
    shaders = contract.get("shaders") or {}
    out = {}
    for name, entry in shaders.items():
        props = entry.get("properties") or {}
        out[name] = {
            "category": entry.get("category"),
            "source_id": entry.get("source_id"),
            "source_sha256": entry.get("source_sha256"),
            "declared_keywords": sorted(set(entry.get("declared_keywords") or [])),
            "properties": props,
            "property_names": set(props),
        }
    return out


def classify_saved_property_mismatch(contract_prop: dict, sections: list) -> bool:
    cat = contract_prop.get("category")
    if cat == "tex":
        allowed = {"m_TexEnvs"}
    elif cat in ("color", "vector"):
        allowed = {"m_Colors"}
    elif cat == "float":
        allowed = {"m_Floats", "m_Ints"}
    else:
        return False
    return any(s not in allowed for s in sections)


def dedupe(seq):
    seen = set()
    out = []
    for item in seq:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def rewrite_keyword_lists(text: str, valid, invalid) -> str:
    """Rewrite only the two keyword list blocks in LF-normalized material text."""
    def block_lines(key, values):
        if not values:
            return [f"  {key}: []"]
        return [f"  {key}:"] + [f"  - {v}" for v in values]

    def replace_once(text_in, key, values):
        lines = text_in.split("\n")
        idx = None
        single = f"  {key}: []"
        header = f"  {key}:"
        for i, line in enumerate(lines):
            if line.rstrip("\r") == single:
                idx = i
                end = i + 1
                break
            if line.rstrip("\r") == header:
                idx = i
                end = i + 1
                while end < len(lines) and lines[end].startswith("  - "):
                    end += 1
                break
        if idx is None:
            raise ValueError(f"could not locate {key} block")
        new_lines = lines[:idx] + block_lines(key, values) + lines[end:]
        return "\n".join(new_lines)

    new_text = replace_once(text, "m_ValidKeywords", valid)
    new_text = replace_once(new_text, "m_InvalidKeywords", invalid)
    return new_text


def audit(project: str, contract: dict, contract_sha: str) -> dict:
    shaders_by_name, shaders_by_guid, stubs = scan_shader_stubs(project)
    cshaders = contract_shader_map(contract)
    guid_index, dup_guids = build_guid_index(project)

    materials = []
    issues = []
    patch_actions = []
    asset_globs = []
    for dp, _dn, fn in os.walk(os.path.join(project, "Assets")):
        for fname in sorted(fn):
            if fname.endswith(".mat"):
                asset_globs.append(os.path.join(dp, fname))
    asset_globs.sort()

    summary_totals = {
        "stale_properties": 0,
        "absent_properties": 0,
        "category_mismatches": 0,
        "texture_refs": 0,
        "resolved_texture_refs": 0,
        "unresolved_texture_guids": 0,
        "missing_texture_files": 0,
        "valid_to_invalid": 0,
        "invalid_to_valid": 0,
    }

    for path in asset_globs:
        rel = relpath(path, project)
        raw = read_bytes(path)
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        raw_text = raw.decode("utf-8-sig" if has_bom else "utf-8", errors="strict")
        crlf = "\r\n" in raw_text
        # Parse on LF-normalized text so CRLF materials behave identically.
        text = raw_text.replace("\r\n", "\n")
        header = parse_material_header(text)
        valid = parse_keyword_list(text, "m_ValidKeywords")
        invalid = parse_keyword_list(text, "m_InvalidKeywords")
        saved = parse_saved_properties(text)

        mat_issues = []
        shader_name = None
        shader_stub = None
        cshader = None
        if header["shader_guid"] is None:
            mat_issues.append({"severity": "error", "code": "missing_shader_reference"})
        else:
            shader_name = shaders_by_guid.get(header["shader_guid"])
            if shader_name is None:
                shader_stub = guid_index.get(header["shader_guid"])
                if shader_stub:
                    shader_stub = relpath(shader_stub, project)
                mat_issues.append(
                    {
                        "severity": "error",
                        "code": "unresolved_shader_guid",
                        "guid": header["shader_guid"],
                        "target": shader_stub,
                    }
                )
            else:
                shader_stub = shaders_by_name[shader_name]["file"]
                cshader = cshaders.get(shader_name)
                if cshader is None:
                    mat_issues.append(
                        {
                            "severity": "error",
                            "code": "shader_missing_from_contract",
                            "shader": shader_name,
                        }
                    )

        # --- keyword audit ---
        kw_info = {
            "valid": valid,
            "invalid": invalid,
            "expected_valid": valid,
            "expected_invalid": invalid,
            "changed": False,
            "moved_to_invalid": [],
            "moved_to_valid": [],
        }
        declared = None
        if cshader is not None and valid is not None and invalid is not None:
            declared = cshader["declared_keywords"]
            declared_set = set(declared)
            exp_valid = dedupe(
                [k for k in valid if k in declared_set] + [k for k in invalid if k in declared_set]
            )
            exp_invalid = dedupe(
                [k for k in invalid if k not in declared_set] + [k for k in valid if k not in declared_set]
            )
            moved_invalid = [k for k in valid if k not in declared_set]
            moved_valid = [k for k in invalid if k in declared_set]
            kw_info["expected_valid"] = exp_valid
            kw_info["expected_invalid"] = exp_invalid
            kw_info["moved_to_invalid"] = moved_invalid
            kw_info["moved_to_valid"] = moved_valid
            kw_info["declared_keywords"] = declared
            if valid != exp_valid or invalid != exp_invalid:
                kw_info["changed"] = True
                summary_totals["valid_to_invalid"] += len(moved_invalid)
                summary_totals["invalid_to_valid"] += len(moved_valid)
                mat_issues.append(
                    {
                        "severity": "warning",
                        "code": "keyword_misclassified",
                        "shader": shader_name,
                        "moved_to_invalid": moved_invalid,
                        "moved_to_valid": moved_valid,
                        "reason": "shader contract declares: " + (", ".join(declared) if declared else "(none)"),
                    }
                )
                new_lf = rewrite_keyword_lists(text, exp_valid, exp_invalid)
                # Verify the rewrite before recording it.
                chk_valid = parse_keyword_list(new_lf, "m_ValidKeywords")
                chk_invalid = parse_keyword_list(new_lf, "m_InvalidKeywords")
                if chk_valid != exp_valid or chk_invalid != exp_invalid:
                    raise RuntimeError(f"keyword rewrite validation failed for {rel}")
                newline = "\r\n" if crlf else "\n"
                new_text = new_lf.replace("\n", newline)
                new_bytes = (b"\xef\xbb\xbf" if has_bom else b"") + new_text.encode("utf-8")
                patch_actions.append(
                    {
                        "path": rel,
                        "sha256_before": sha256_bytes(raw),
                        "sha256_after": sha256_bytes(new_bytes),
                        "bytes_before": len(raw),
                        "bytes_after": len(new_bytes),
                        "moved_to_invalid": moved_invalid,
                        "moved_to_valid": moved_valid,
                    }
                )
        elif valid is None or invalid is None:
            mat_issues.append(
                {
                    "severity": "error",
                    "code": "keyword_lists_missing",
                    "valid_found": valid is not None,
                    "invalid_found": invalid is not None,
                }
            )

        # --- saved property audit ---
        saved_sections_by_key = {}
        for sec in ("m_TexEnvs", "m_Ints", "m_Floats", "m_Colors"):
            for key in saved[sec]:
                saved_sections_by_key.setdefault(key, []).append(sec)
        stale = {}
        category_mismatches = []
        absent = []
        if cshader is not None:
            contract_props = cshader["properties"]
            for key, sections in sorted(saved_sections_by_key.items()):
                if key not in contract_props:
                    for sec in sections:
                        stale.setdefault(sec, []).append(key)
                elif classify_saved_property_mismatch(contract_props[key], sections):
                    category_mismatches.append(
                        {
                            "property": key,
                            "declared_type": contract_props[key].get("type"),
                            "declared_category": contract_props[key].get("category"),
                            "saved_sections": sections,
                        }
                    )
            absent = sorted(k for k in contract_props if k not in saved_sections_by_key)
            if stale:
                total = sum(len(v) for v in stale.values())
                summary_totals["stale_properties"] += total
                mat_issues.append(
                    {
                        "severity": "info",
                        "code": "stale_saved_properties",
                        "count": total,
                        "action": "leave untouched (Unity ignores; original material provenance)",
                    }
                )
            if absent:
                summary_totals["absent_properties"] += len(absent)
            if category_mismatches:
                summary_totals["category_mismatches"] += len(category_mismatches)
                mat_issues.append(
                    {
                        "severity": "warning",
                        "code": "property_category_mismatch",
                        "details": category_mismatches,
                    }
                )

        # --- texture reference audit ---
        texture_refs = []
        for tex_name, tex in sorted(saved["m_TexEnvs"].items()):
            ref = tex.get("m_Texture")
            if not ref or ref.get("fileID", 0) == 0:
                continue
            summary_totals["texture_refs"] += 1
            guid = ref.get("guid")
            target_path = guid_index.get(guid) if guid else None
            target_rel = relpath(target_path, project) if target_path else None
            exists = bool(target_path and os.path.isfile(target_path))
            resolved = bool(target_rel and exists)
            if resolved:
                summary_totals["resolved_texture_refs"] += 1
            else:
                if guid and guid in guid_index:
                    summary_totals["missing_texture_files"] += 1
                    mat_issues.append(
                        {
                            "severity": "error",
                            "code": "missing_texture_file",
                            "property": tex_name,
                            "guid": guid,
                            "target": target_rel,
                        }
                    )
                else:
                    summary_totals["unresolved_texture_guids"] += 1
                    mat_issues.append(
                        {
                            "severity": "error",
                            "code": "unresolved_texture_guid",
                            "property": tex_name,
                            "guid": guid,
                            "fileID": ref.get("fileID"),
                        }
                    )
            texture_refs.append(
                {
                    "property": tex_name,
                    "guid": guid,
                    "fileID": ref.get("fileID"),
                    "resolved_path": target_rel,
                    "resolved": resolved,
                }
            )

        material_entry = {
            "path": rel,
            "name": header["name"],
            "sha256": sha256_bytes(raw),
            "bytes": len(raw),
            "bom": has_bom,
            "line_endings": "crlf" if crlf else "lf",
            "shader_name": shader_name,
            "shader_guid": header["shader_guid"],
            "shader_stub": shader_stub,
            "shader_category": cshader["category"] if cshader else None,
            "shader_source": cshader["source_id"] if cshader else None,
            "m_CustomRenderQueue": header["custom_render_queue"],
            "disabledShaderPasses": header["disabled_shader_passes"],
            "keywords": kw_info,
            "saved_property_counts": {k: len(saved[k]) for k in ("m_TexEnvs", "m_Ints", "m_Floats", "m_Colors")},
            "stale_properties": stale,
            "absent_properties": absent,
            "category_mismatches": category_mismatches,
            "texture_refs": texture_refs,
            "issues": mat_issues,
        }
        materials.append(material_entry)
        issues.extend({"path": rel, **iss} for iss in mat_issues)

    # --- contract <-> stub consistency ---
    contract_issues = []
    project_shader_names = set(shaders_by_name)
    contract_names = set(cshaders)
    for name in sorted(project_shader_names - contract_names):
        contract_issues.append({"severity": "error", "code": "stub_shader_not_in_contract", "shader": name})
    for name in sorted(contract_names - project_shader_names):
        contract_issues.append({"severity": "error", "code": "contract_shader_missing_stub", "shader": name})
    stub_prop_diffs = []
    for name in sorted(project_shader_names & contract_names):
        entry = contract["shaders"].get(name, {})
        if entry.get("stub_only_properties") or entry.get("reference_only_properties"):
            stub_prop_diffs.append(
                {
                    "shader": name,
                    "category": entry.get("category"),
                    "stub_only_properties": entry.get("stub_only_properties", []),
                    "reference_only_properties": entry.get("reference_only_properties", []),
                }
            )
    if stub_prop_diffs:
        contract_issues.append(
            {
                "severity": "info",
                "code": "stub_vs_reference_property_differences",
                "details": stub_prop_diffs,
            }
        )
    non_dummy = [s["name"] for s in stubs if not s["dummy_marker"]]
    if non_dummy:
        # Expected once the tam05 owner replaces export stubs with real shader
        # bodies. The contract does not depend on the stub marker.
        contract_issues.append(
            {
                "severity": "info",
                "code": "shader_file_without_dummy_marker",
                "count": len(non_dummy),
                "note": "expected after real shaders replace DummyShaderTextExporter stubs",
            }
        )

    materials_with_kw_changes = [m["path"] for m in materials if m["keywords"]["changed"]]
    materials_with_stale = [m["path"] for m in materials if m["stale_properties"]]
    materials_with_absent = [m["path"] for m in materials if m["absent_properties"]]
    materials_with_mismatch = [m["path"] for m in materials if m["category_mismatches"]]
    unresolved_shader = [m["path"] for m in materials if m["shader_name"] is None]
    resolved_shader = len(materials) - len(unresolved_shader)
    resolved_texture_refs = summary_totals["resolved_texture_refs"]
    all_issues = list(issues) + list(contract_issues)
    error_issues = sum(1 for iss in all_issues if iss.get("severity") == "error")
    warning_issues = sum(1 for iss in all_issues if iss.get("severity") == "warning")

    evidence = {
        "schema": SCHEMA,
        "contract": {
            "schema": contract.get("schema"),
            "sha256": contract_sha,
            "shader_count": len(cshaders),
            "project_baseline": contract.get("project_baseline"),
        },
        "summary": {
            "shader_stubs": len(stubs),
            "shader_stubs_with_dummy_marker": sum(1 for s in stubs if s["dummy_marker"]),
            "contract_shaders": len(cshaders),
            "materials": len(materials),
            "materials_with_resolved_shader": resolved_shader,
            "materials_with_unresolved_shader": len(unresolved_shader),
            "unique_shaders_referenced_by_materials": len(
                {m["shader_name"] for m in materials if m["shader_name"]}
            ),
            "materials_with_keyword_changes": len(materials_with_kw_changes),
            "materials_with_stale_properties": len(materials_with_stale),
            "materials_with_absent_declared_properties": len(materials_with_absent),
            "materials_with_property_category_mismatches": len(materials_with_mismatch),
            "total_stale_properties": summary_totals["stale_properties"],
            "total_absent_declared_properties": summary_totals["absent_properties"],
            "total_property_category_mismatches": summary_totals["category_mismatches"],
            "material_texture_refs_nonnull": summary_totals["texture_refs"],
            "material_texture_refs_resolved": resolved_texture_refs,
            "unresolved_texture_guids": summary_totals["unresolved_texture_guids"],
            "missing_texture_files": summary_totals["missing_texture_files"],
            "keyword_moves_valid_to_invalid": summary_totals["valid_to_invalid"],
            "keyword_moves_invalid_to_valid": summary_totals["invalid_to_valid"],
            "duplicate_guid_meta_entries": len(dup_guids),
            "error_issues": error_issues,
            "warning_issues": warning_issues,
        },
        "cleanup_rules": CLEANUP_RULES,
        "contract_issues": contract_issues,
        "patch_plan": {
            "mode": "keyword-list-only",
            "files": patch_actions,
        },
        "materials": materials,
    }
    return evidence


def apply_patch_plan(project: str, evidence: dict) -> list:
    applied = []
    for action in evidence["patch_plan"]["files"]:
        path = os.path.join(project, action["path"])
        raw = read_bytes(path)
        if sha256_bytes(raw) != action["sha256_before"]:
            raise RuntimeError(f"material changed on disk since audit: {action['path']}")
        has_bom = raw.startswith(b"\xef\xbb\xbf")
        text = raw.decode("utf-8-sig" if has_bom else "utf-8")
        newline = "\r\n" if "\r\n" in text else "\n"
        lf = text.replace("\r\n", "\n")
        # Recompute expected lists from the audited plan (exact post-audit state).
        # Locate material entry by path.
        mat = next(m for m in evidence["materials"] if m["path"] == action["path"])
        new_lf = rewrite_keyword_lists(
            lf, mat["keywords"]["expected_valid"], mat["keywords"]["expected_invalid"]
        )
        new_text = new_lf.replace("\n", newline)
        new_bytes = (b"\xef\xbb\xbf" if has_bom else b"") + new_text.encode("utf-8")
        if sha256_bytes(new_bytes) != action["sha256_after"]:
            raise RuntimeError(f"post-patch hash mismatch for {action['path']}")
        if new_bytes == raw:
            continue
        with open(path, "wb") as fh:
            fh.write(new_bytes)
        applied.append(action["path"])
    return applied


def print_summary(ev: dict):
    s = ev["summary"]
    print(
        "materials={materials} shaders(ref)={unique_shaders_referenced_by_materials} "
        "stubs={shader_stubs} kw_changes={materials_with_keyword_changes} "
        "stale_mats={materials_with_stale_properties} stale_props={total_stale_properties} "
        "absent_props={total_absent_declared_properties} type_mismatch={total_property_category_mismatches} "
        "tex_refs={material_texture_refs_resolved}/{material_texture_refs_nonnull} "
        "unresolved_tex={unresolved_texture_guids} missing_tex_files={missing_texture_files}".format(
            **s
        )
    )
    for m in ev["materials"]:
        if m["keywords"]["changed"]:
            print(
                "  PATCH {path}: valid {v} -> {ev_}; invalid {i} -> {ei}".format(
                    path=m["path"],
                    v=m["keywords"]["valid"],
                    ev_=m["keywords"]["expected_valid"],
                    i=m["keywords"]["invalid"],
                    ei=m["keywords"]["expected_invalid"],
                )
            )
    errors = [iss for iss in ev["materials"] for iss in iss["issues"] if iss["severity"] == "error"]
    for iss in errors:
        print(f"  ERROR {iss.get('path')}: {iss.get('code')} {iss}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", required=True, help="UnityProject root containing Assets/")
    ap.add_argument("--contract", default=DEFAULT_CONTRACT, help="shader_contract.json path")
    ap.add_argument("--out", help="write full evidence JSON here")
    ap.add_argument("--check", action="store_true", help="exit 1 if any material needs keyword normalization")
    ap.add_argument("--apply", action="store_true", help="apply keyword normalization in place, then re-audit")
    args = ap.parse_args()

    if not os.path.isdir(os.path.join(args.project, "Assets")):
        print(f"ERROR: no Assets/ under {args.project}", file=sys.stderr)
        return 2
    if not os.path.isfile(args.contract):
        print(f"ERROR: contract not found: {args.contract}", file=sys.stderr)
        return 2
    with open(args.contract, "r", encoding="utf-8") as fh:
        contract = json.load(fh)
    contract_sha = sha256_file(args.contract)

    evidence = audit(args.project, contract, contract_sha)
    if args.apply and evidence["patch_plan"]["files"]:
        applied = apply_patch_plan(args.project, evidence)
        after = audit(args.project, contract, contract_sha)
        after["patch_application"] = {
            "mode": "apply",
            "files_applied": applied,
            "pre_patch_summary": evidence["summary"],
            "post_patch_summary": after["summary"],
        }
        evidence = after
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(evidence, fh, indent=2, sort_keys=False)
            fh.write("\n")
    print_summary(evidence)
    remaining = evidence["summary"]["materials_with_keyword_changes"]
    errs = evidence["summary"]["error_issues"]
    if args.apply:
        print(
            f"APPLIED files={len(evidence.get('patch_application', {}).get('files_applied', []))}; "
            f"remaining kw_changes={remaining}; errors={errs}"
        )
        return 0 if remaining == 0 and errs == 0 else 1
    if args.check and (remaining or errs):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
