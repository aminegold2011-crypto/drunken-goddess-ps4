#!/usr/bin/env python3
"""Spine 4.2 atlas/skeleton/material/shader chain audit for the Taming export.

Agent-50 helper slice D2 for tam05.  Pure standard library, deterministic.

Checks (per project, baseline or overlaid):
  * 6 Spine 4.2 shaders: DummyShaderTextExporter stub markers, shader name,
    meta GUID presence/uniqueness, property-name contract vs upstream source,
    byte/body identity vs upstream ref source, local include closure + sha256
    against the upstream CGIncludes manifest, package include prerequisites.
  * 13 SkeletonDataAssets -> AtlasAsset(s) -> atlas text -> pages/regions ->
    PNG page textures (dimensions, proportional pre-scale, importer
    maxTextureSize, wrap/mipmap risk notes) -> materials -> shader + _MainTex.
  * Skeleton JSON: Spine version (expect 4.2.x), hash, bones/slots/skins/
    animations counts; atlas pages/regions; blendModeMaterials pageName and
    material variant mapping; scene/prefab GUID references.

Exit codes with --check:
  0 = PASS (chain clean and all 6 Spine shaders are non-stub with includes)
  2 = CHAIN_PASS_SHADER_BLOCKED (assets chain clean, shader stubs/includes blocked)
  1 = FAIL (unresolved asset/material/shader chain problems)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tam05_shader_audit as audit  # noqa: E402

SCHEMA = "agent50.tam05.spine_chain.v1"
BUILTIN_CGINCLUDES = {"UnityCG.cginc", "UnityUI.cginc", "HLSLSupport.cginc", "UnityShaderVariables.cginc"}
EXPECTED_SPINE_MAJOR = "4.2"
SPINE_SCRIPT_DLL = "Assets/Plugins/spine-unity.dll"
SPINE_MULTIPLY_SHADER = "Spine/Blend Modes/Skeleton PMA Multiply"
SPINE_SKELETON_SHADER = "Spine/Skeleton"
SPINE_GRAPHIC_SHADERS = {
    "Spine/SkeletonGraphic",
    "Spine/SkeletonGraphic Additive",
    "Spine/SkeletonGraphic Multiply",
    "Spine/SkeletonGraphic Screen",
}
BLEND_KIND_TO_EXPECTED_SHADERS = {
    "additiveMaterials": {"Spine/SkeletonGraphic Additive"},
    "multiplyMaterials": {SPINE_MULTIPLY_SHADER, "Spine/SkeletonGraphic Multiply"},
    "screenMaterials": {"Spine/SkeletonGraphic Screen"},
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def guid_from_meta(meta_path: Path) -> str | None:
    if not meta_path.exists():
        return None
    m = re.search(r"^guid:\s*([0-9a-f]{32})\s*$", read_text(meta_path)[:2048], re.M)
    return m.group(1) if m else None


def parse_png_size(path: Path):
    with open(path, "rb") as fh:
        head = fh.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


def parse_atlas_text(text: str):
    """Parse Spine 4.x .atlas text (supports multiple pages)."""
    pages = []
    cur_page = None
    cur_region = None
    errors = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if low.endswith(".png") and ":" not in line:
            cur_page = {"name": line, "size": None, "filter": None, "pma": None,
                        "scale": None, "repeat": None, "format": None, "regions": []}
            pages.append(cur_page)
            cur_region = None
            continue
        if cur_page is None:
            errors.append(f"content before first page line: {line[:40]!r}")
            continue
        key_probe = line.partition(":")[0].strip().lower()
        if ":" in line and key_probe in ("bounds", "offsets", "rotate", "index", "size", "filter",
                                         "pma", "scale", "repeat", "format"):
            key, _, val = line.partition(":")
            key = key.strip().lower()
            val = val.strip()
            if key == "size" and cur_region is None:
                try:
                    w, h = [int(x.strip()) for x in val.split(",")[:2]]
                    cur_page["size"] = [w, h]
                except ValueError:
                    errors.append(f"{cur_page['name']}: bad size {val!r}")
            elif key == "size" and cur_region is not None:
                # region-level "size:" is invalid in Spine 4 atlas; keep as error note
                errors.append(f"{cur_page['name']}: unexpected region-level size {val!r}")
            elif key in ("filter", "pma", "scale", "repeat", "format") and cur_region is None:
                cur_page[key] = val
            elif key in ("bounds", "offsets", "rotate", "index") and cur_region is not None:
                cur_region[key] = val
            else:
                errors.append(f"{cur_page['name']}: unexpected key {line[:40]!r}")
            continue
        cur_region = {"name": line, "bounds": None, "rotate": None, "offsets": None}
        cur_page["regions"].append(cur_region)
    for p in pages:
        if p["size"] is None:
            errors.append(f"page {p['name']} has no size")
        for r in p["regions"]:
            if r["bounds"] is None:
                errors.append(f"page {p['name']} region {r['name']!r} has no bounds")
                continue
            try:
                r["bounds"] = [int(x.strip()) for x in r["bounds"].split(",")[:4]]
            except ValueError:
                errors.append(f"page {p['name']} region {r['name']!r} bad bounds")
    return {"pages": pages, "errors": errors}


def parse_png_meta(meta_path: Path):
    if not meta_path.exists():
        return {}
    text = read_text(meta_path)
    meta = {}
    for key in ("maxTextureSize", "enableMipMap", "nPOTScale", "textureFormat",
                "textureCompression", "alphaIsTransparency", "sRGBTexture"):
        m = re.search(r"^\s*" + key + r":\s*(-?\d+)\s*$", text, re.M)
        meta[key] = int(m.group(1)) if m else None
    meta["maxTextureSizes"] = [int(x) for x in re.findall(r"maxTextureSize:\s*(\d+)", text)]
    meta["wrap"] = [int(x) for x in re.findall(r"wrap[UVW]:\s*(\d+)", text)]
    meta["platforms"] = re.findall(r"buildTarget:\s*(\S+)", text)
    return meta


def parse_skeleton_json(path: Path, rel: str, idx):
    issues = []
    try:
        data = json.loads(read_text(path))
    except Exception as exc:  # noqa: BLE001
        return {"valid": False, "errors": [f"JSON parse error: {exc}"], "counts": {}}, [f"{rel}: JSON parse error: {exc}"]
    sk = data.get("skeleton") or {}
    skins = data.get("skins")
    if isinstance(skins, list):
        skin_names = [s.get("name") for s in skins if isinstance(s, dict)]
        skin_count = len(skins)
    elif isinstance(skins, dict):
        skin_names = list(skins.keys())
        skin_count = len(skins)
    else:
        skin_names, skin_count = [], 0
    info = {
        "valid": True,
        "errors": [],
        "relpath": rel,
        "guid": idx["rel_to_guid"].get(rel),
        "sha256": audit.sha256_file(path),
        "size": path.stat().st_size,
        "spine_version": sk.get("spine"),
        "hash": sk.get("hash"),
        "images": sk.get("images"),
        "counts": {
            "bones": len(data.get("bones") or []),
            "slots": len(data.get("slots") or []),
            "skins": skin_count,
            "animations": len(data.get("animations") or []),
            "events": len(data.get("events") or []),
            "ik": len(data.get("ik") or []),
            "transform": len(data.get("transform") or []),
            "path": len(data.get("path") or []),
        },
        "skin_names": skin_names,
        "has_audio": bool(sk.get("audio")),
    }
    if not str(info["spine_version"] or "").startswith(EXPECTED_SPINE_MAJOR + "."):
        issues.append(f"{rel}: skeleton version {info['spine_version']!r} != {EXPECTED_SPINE_MAJOR}.x")
    if info["counts"]["bones"] == 0:
        issues.append(f"{rel}: skeleton has zero bones")
    return info, issues


def load_ref_spine(ref_root: Path | None):
    out = {"shaders": {}, "shaders_by_file": {}, "cginc": {}, "cginc_by_name": {}, "issues": []}
    if ref_root is None:
        return out
    sdir = ref_root / "spine"
    if sdir.is_dir():
        for f in sorted(sdir.glob("*.shader")):
            text = read_text(f)
            m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
            if not m:
                continue
            entry = {"path": f"spine/{f.name}", "file": f.name, "shader_name": m.group(1),
                     "sha256": sha256_bytes(f.read_bytes()), "text": text, "size": f.stat().st_size}
            out["shaders"][m.group(1)] = entry
            out["shaders_by_file"][f.name] = entry
    cdir = ref_root / "spine-cg"
    if cdir.is_dir():
        for f in sorted(cdir.glob("*.cginc")):
            raw = f.read_bytes()
            out["cginc"][f"spine-cg/{f.name}"] = {"name": f.name, "sha256": sha256_bytes(raw),
                                                  "size": len(raw), "text": raw.decode("utf-8", errors="replace")}
            out["cginc_by_name"][f.name] = out["cginc"][f"spine-cg/{f.name}"]
    if not out["shaders"]:
        out["issues"].append("no upstream Spine shader sources in ref/spine")
    if not out["cginc"]:
        out["issues"].append("no upstream Spine CGIncludes in ref/spine-cg")
    return out


def _resolve_ref_cginc(inc: str, ref_info):
    bn = posixpath.basename(inc.replace("\\", "/"))
    return ref_info["cginc_by_name"].get(bn)


def expected_spine_contract(ref_info):
    """Expected local include targets + package refs per logical shader name.

    Simulates placing each verbatim upstream shader at the project target path
    (Assets/Shader/<flattened name>.shader) and resolving relative includes.
    """
    contract = {}
    for name, src in sorted(ref_info["shaders"].items()):
        rel = "Assets/Shader/" + src["file"].replace("-", "_", 0)  # placeholder, replaced by caller
        ctx = {"referencing_shader": name, "source_file": src["file"],
               "source_sha256": src["sha256"], "local_includes": [], "package_includes": [],
               "unresolved": []}
        contract[name] = ctx
    return contract


def resolve_expected_includes_for_target(name: str, target_rel: str, ref_info):
    """Walk upstream shader text as if placed at target_rel, collecting include targets."""
    src = ref_info["shaders"][name]
    local, package, unresolved = [], [], []
    seen = set()

    def walk(text, cur_rel):
        for m in re.finditer(r'^\s*#\s*include(?:_with_pragmas)?\s+([<"])([^">]+)[>"]', text, re.M):
            inc = m.group(2)
            norm_inc = inc.replace("\\", "/")
            if norm_inc in BUILTIN_CGINCLUDES:
                continue
            if norm_inc.startswith("Packages/"):
                pkg = norm_inc.split("/")[1]
                package.append({"include": norm_inc, "package": pkg, "from": cur_rel})
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(cur_rel), norm_inc))
            key = (cur_rel, norm_inc)
            if key in seen:
                continue
            seen.add(key)
            ref_file = _resolve_ref_cginc(norm_inc, ref_info)
            local.append({
                "include": norm_inc, "from": cur_rel, "expected_target": target,
                "upstream_name": ref_file["name"] if ref_file else posixpath.basename(norm_inc),
                "upstream_sha256": ref_file["sha256"] if ref_file else None,
            })
            if ref_file is None:
                unresolved.append({"include": norm_inc, "from": cur_rel, "expected_target": target,
                                   "reason": "not in ref/spine-cg"})
                continue
            walk(ref_file["text"], target)

    walk(src["text"], target_rel)
    return {"local_includes": local, "package_includes": package, "unresolved": unresolved}


def audit_spine_chain(project: Path, ref_root: Path | None):
    t0 = time.time()
    idx = audit.build_meta_index(project)
    ref_info = load_ref_spine(ref_root)
    chain_errors, warnings, shader_blockers = [], [], []

    # ------------------------------------------------------------------
    # 1) Spine shaders in project
    # ------------------------------------------------------------------
    shader_entries = {}
    for rel in audit.walk_files(project, "Assets"):
        if not rel.endswith(".shader"):
            continue
        text = read_text(project / rel)
        m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
        if m and m.group(1).startswith("Spine/"):
            e = audit.parse_shader_text(text, rel, idx["rel_to_guid"].get(rel))
            shader_entries[rel] = e
    by_name = {e["shader_name"]: e for e in shader_entries.values() if e.get("shader_name")}

    # project cginc files
    project_cginc = {}
    for rel in audit.walk_files(project, "Assets"):
        if rel.lower().endswith((".cginc", ".hlsl")):
            project_cginc[rel] = {"sha256": audit.sha256_file(project / rel), "size": (project / rel).stat().st_size}

    # expected logical shader set = upstream 6 (if ref available) else project set
    expected_names = sorted(ref_info["shaders"].keys()) if ref_info["shaders"] else sorted(by_name.keys())
    shader_reports = []
    expected_local_includes = defaultdict(lambda: {"expected_target": None, "upstream_sha256": None,
                                                    "referencing_shaders": [], "include": None})
    expected_packages = defaultdict(set)
    for name in expected_names:
        rec = {"shader_name": name, "present": name in by_name}
        e = by_name.get(name)
        if e:
            rel = e["relpath"]
            rec.update({
                "relpath": rel, "guid": e.get("guid"), "sha256": audit.sha256_file(project / rel),
                "size": (project / rel).stat().st_size,
                "format": e["format"], "stub": e["stub"],
                "properties": e.get("properties", []),
                "fallbacks": e.get("fallbacks", []),
            })
            if not e.get("guid"):
                chain_errors.append(f"{rel}: missing meta GUID")
            if e["stub"]:
                shader_blockers.append(f"{rel}: DummyShaderTextExporter stub (Spine shader body not replaced)")
            up = ref_info["shaders"].get(name)
            if up:
                rec["upstream_path"] = up["path"]
                rec["upstream_sha256"] = up["sha256"]
                rec["identical_normalized"] = (
                    e["sha256"] == up["sha256"] or
                    e["stub"] is False and
                    read_text(project / rel).replace("\ufeff", "").replace("\r\n", "\n").rstrip("\n") ==
                    up["text"].replace("\ufeff", "").replace("\r\n", "\n").rstrip("\n"))
                if not e["stub"] and not rec["identical_normalized"]:
                    warnings.append(f"{rel}: body differs from upstream Spine 4.2 source")
                # property contract
                up_props = audit.parse_shader_text(up["text"], up["path"]).get("properties", [])
                rec["upstream_properties"] = up_props
                rec["properties_match_upstream"] = (set(up_props) == set(e.get("properties", [])))
                if e["properties"] and not rec["properties_match_upstream"]:
                    # report as error only for non-stub bodies (stub property block is expected to match)
                    if not e["stub"]:
                        chain_errors.append(
                            f"{rel}: property contract mismatch vs upstream {up['path']}: "
                            f"missing={sorted(set(up_props) - set(e.get('properties', [])))} "
                            f"extra={sorted(set(e.get('properties', [])) - set(up_props))}")
                # expected include closure if upstream copied verbatim here
                exp = resolve_expected_includes_for_target(name, rel, ref_info)
                rec["expected_local_includes"] = exp["local_includes"]
                rec["expected_package_includes"] = exp["package_includes"]
                rec["unresolved_expected_includes"] = exp["unresolved"]
                for li in exp["local_includes"]:
                    d = expected_local_includes[li["expected_target"]]
                    d["expected_target"] = li["expected_target"]
                    d["include"] = li["include"]
                    d["upstream_sha256"] = li["upstream_sha256"]
                    d["upstream_name"] = li["upstream_name"]
                    if name not in d["referencing_shaders"]:
                        d["referencing_shaders"].append(name)
                for pi in exp["package_includes"]:
                    expected_packages[pi["package"]].add(name)
                # actual include closure on project (only meaningful for non-stub shaders)
                if not e["stub"]:
                    resolved_local = []
                    unresolved_local = []
                    for inc in e.get("includes", []):
                        norm_inc = inc["path"].replace("\\", "/")
                        if norm_inc in BUILTIN_CGINCLUDES:
                            continue
                        if norm_inc.startswith("Packages/"):
                            continue
                        target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), norm_inc))
                        if (project / target).is_file():
                            resolved_local.append({"include": inc["path"], "target": target,
                                                   "sha256": audit.sha256_file(project / target)})
                        else:
                            unresolved_local.append({"include": inc["path"], "target": target})
                    rec["resolved_local_includes_direct"] = resolved_local
                    rec["unresolved_local_includes_direct"] = unresolved_local
                    if unresolved_local:
                        for u in unresolved_local:
                            shader_blockers.append(f"{rel}: include {u['include']!r} -> {u['target']} missing")
        else:
            chain_errors.append(f"expected Spine shader {name!r} not present in project")
        shader_reports.append(rec)

    # expected local includes presence + sha
    project_include_reports = []
    for target, d in sorted(expected_local_includes.items()):
        present = (project / target).is_file()
        sha = audit.sha256_file(project / target) if present else None
        rec = {"expected_target": target, "include": d["include"],
               "upstream_name": d.get("upstream_name"),
               "referencing_shaders": sorted(d["referencing_shaders"]),
               "present_in_project": present, "sha256": sha,
               "upstream_sha256": d["upstream_sha256"],
               "matches_upstream": bool(present and d["upstream_sha256"] and sha == d["upstream_sha256"])}
        project_include_reports.append(rec)
        if not present:
            shader_blockers.append(f"missing Spine local include {target} (needed by {sorted(d['referencing_shaders'])})")
        elif d["upstream_sha256"] and sha != d["upstream_sha256"]:
            chain_errors.append(f"{target}: sha256 {sha[:12]} != upstream {d['upstream_sha256'][:12]}")

    # package prerequisites (for Spine shaders)
    manifest_deps, embedded, _ = audit.load_manifest_deps(project)
    pkg_report = []
    for pkg, names in sorted(expected_packages.items()):
        declared = pkg in manifest_deps
        emb = pkg in embedded or (project / "Packages" / pkg).is_dir()
        pkg_report.append({"package": pkg, "referenced_by": sorted(names),
                           "declared_in_manifest": declared, "embedded_dir": emb,
                           "resolved": declared or emb})
        if not declared and not emb:
            shader_blockers.append(f"Spine shader package include requires {pkg} (not declared/embedded)")

    # project include files not expected (informational)
    expected_targets = set(expected_local_includes)
    extra_cginc = sorted(rel for rel in project_cginc
                         if rel.endswith(".cginc") and rel not in expected_targets)

    # ------------------------------------------------------------------
    # 2) SkeletonDataAsset -> AtlasAsset -> atlas text -> PNG -> material
    # ------------------------------------------------------------------
    def ref_guid(text, field):
        m = re.search(r"^\s*" + re.escape(field) + r":\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}",
                      text, re.M)
        return (m.group(2), m.group(1)) if m else (None, None)

    def guid_list_block(text, field):
        m = re.search(r"^\s*" + re.escape(field) + r":\s*\n((?:\s*-\s*\{[^}]+\}\s*\n?)+)", text, re.M)
        if not m:
            return []
        return re.findall(r"-\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", m.group(1))

    # gather all assets
    skeleton_assets = []
    atlas_assets = {}
    for rel in audit.walk_files(project, "Assets"):
        if not rel.endswith(".asset"):
            continue
        text = read_text(project / rel)
        if re.search(r"^\s*skeletonJSON:\s*\{", text, re.M) and re.search(r"^\s*atlasAssets:\s*$", text, re.M):
            skeleton_assets.append(rel)
        if re.search(r"^\s*atlasFile:\s*\{", text, re.M) and re.search(r"^\s*materials:\s*$", text, re.M):
            atlas_assets[rel] = text

    # png inventory by basename
    png_by_basename = defaultdict(list)
    for dp, dn, fn in os.walk(project / "Assets"):
        for f in fn:
            if f.lower().endswith(".png"):
                p = Path(dp) / f
                png_by_basename[f].append(p)

    # materials scan (reuse audit)
    mats = audit.scan_materials(project)
    mat_shader_name = {}
    for mrel, m in mats.items():
        sg = m.get("shader_guid")
        srel = idx["guid_to_rel"].get(sg) if sg else None
        mat_shader_name[mrel] = None
        if srel and srel.endswith(".shader"):
            stext = read_text(project / srel)
            mm = re.search(r'^\s*Shader\s+"([^"]+)"', stext, re.M)
            mat_shader_name[mrel] = mm.group(1) if mm else None
            mat_shader_name[mrel + "#kind"] = "stub" if audit.has_dummy_stub_marker(stext) else "shader"
        else:
            mat_shader_name[mrel + "#kind"] = "unresolved"

    skeleton_reports = []
    atlas_reports = {}
    used_atlas_assets = set()
    used_atlas_texts = set()
    used_materials = set()
    page_png_paths = {}
    for srel in sorted(skeleton_assets):
        text = read_text(project / srel)
        sg = idx["rel_to_guid"].get(srel)
        rec = {"relpath": srel, "guid": sg, "sha256": audit.sha256_file(project / srel),
               "issues": [], "shader_issues": []}
        script_g, _ = ref_guid(text, "m_Script")
        rec["script_guid"] = script_g
        rec["script_resolves_to"] = idx["guid_to_rel"].get(script_g) if script_g else None
        if script_g and idx["guid_to_rel"].get(script_g) != SPINE_SCRIPT_DLL:
            rec["issues"].append(f"m_Script resolves to {idx['guid_to_rel'].get(script_g)!r}, not {SPINE_SCRIPT_DLL}")
        atlas_refs = guid_list_block(text, "atlasAssets")
        rec["atlas_assets"] = []
        for fid, ag, ty in atlas_refs:
            arel = idx["guid_to_rel"].get(ag)
            if not arel or not (project / arel).is_file():
                rec["issues"].append(f"atlasAssets GUID {ag} unresolved")
                continue
            if arel not in atlas_assets:
                rec["issues"].append(f"atlasAssets -> {arel} is not an AtlasAsset-shaped file")
                continue
            used_atlas_assets.add(arel)
            if arel not in atlas_reports:
                atext = atlas_assets[arel]
                arep = {"relpath": arel, "guid": idx["rel_to_guid"].get(arel),
                        "sha256": audit.sha256_file(project / arel), "issues": []}
                af_g, _ = ref_guid(atext, "atlasFile")
                arep["atlas_file_guid"] = af_g
                atrel = idx["guid_to_rel"].get(af_g) if af_g else None
                arep["atlas_file"] = atrel
                if not atrel or not (project / atrel).is_file():
                    arep["issues"].append(f"atlasFile GUID {af_g} unresolved")
                    atlas_reports[arel] = arep
                else:
                    used_atlas_texts.add(atrel)
                    atext_file = read_text(project / atrel)
                    parsed = parse_atlas_text(atext_file)
                    arep["atlas_file_sha256"] = audit.sha256_file(project / atrel)
                    arep["atlas_parse_errors"] = parsed["errors"]
                    arep["pages"] = []
                    if parsed["errors"]:
                        arep["issues"].extend(parsed["errors"])
                    mat_refs = guid_list_block(atext, "materials")
                    arep["materials"] = []
                    if len(mat_refs) != len(parsed["pages"]):
                        arep["issues"].append(
                            f"materials count {len(mat_refs)} != pages count {len(parsed['pages'])}")
                    for i, page in enumerate(parsed["pages"]):
                        pref = {"name": page["name"], "atlas_size": page["size"],
                                "filter": page["filter"], "pma": page["pma"],
                                "region_count": len(page["regions"]), "issues": [],
                                "shader_issues": []}
                        # PNG lookup: exact basename preferred in Assets/Texture2D, else unique
                        hits = png_by_basename.get(page["name"], [])
                        if not hits:
                            pref["issues"].append(f"atlas page PNG {page['name']!r} not found in Assets")
                            png_path = None
                        else:
                            png_path = sorted(hits, key=lambda p: (p.parent.name != "Texture2D", str(p)))[0]
                            pref["png"] = str(png_path.relative_to(project)).replace(os.sep, "/")
                            pref["png_guid"] = guid_from_meta(Path(str(png_path) + ".meta"))
                            pref["png_sha256"] = audit.sha256_file(png_path)
                            size = parse_png_size(png_path)
                            pref["png_size"] = list(size) if size else None
                            pmeta = parse_png_meta(Path(str(png_path) + ".meta"))
                            pref["png_importer"] = pmeta
                            if not pmeta:
                                pref["issues"].append("PNG .meta missing/unreadable")
                            if size and page["size"]:
                                aw, ah = page["size"]
                                pw, ph = size
                                sx, sy = pw / aw, ph / ah
                                pref["png_to_atlas_scale"] = [round(sx, 5), round(sy, 5)]
                                pref["pre_scaled_proportional"] = (abs(sx - sy) <= 0.01 * max(sx, sy, 1e-9)
                                                                   or abs(sx - sy) <= 0.005)
                                if sx > 1.01 or sy > 1.01:
                                    pref["issues"].append(f"PNG {pw}x{ph} larger than atlas size {aw}x{ah}")
                                if not pref["pre_scaled_proportional"]:
                                    pref["issues"].append(
                                        f"PNG aspect {pw}x{ph} not proportional to atlas size {aw}x{ah}")
                                elif abs(sx - 1.0) > 0.01:
                                    pref["note"] = (f"PNG is proportionally pre-scaled {sx:.4f}x of atlas page size "
                                                    f"({aw}x{ah} -> {pw}x{ph}); normalized UVs remain valid")
                                    warnings.append(f"{pref['png']}: {pref['note']}")
                                max_tex = pmeta.get("maxTextureSizes") or []
                                if max_tex and max(max_tex) < max(pw, ph):
                                    pref["issues"].append(
                                        f"PNG {pw}x{ph} exceeds importer maxTextureSize {max(max_tex)} (Unity will downscale)")
                            wrap = pmeta.get("wrap") or []
                            if wrap and any(w == 0 for w in wrap):
                                pref["note_wrap"] = "wrap mode Repeat (0) on atlas page; Clamp (1) expected to avoid edge bleed"
                                warnings.append(f"{pref['png']}: {pref['note_wrap']}")
                            if pmeta.get("enableMipMap") == 1:
                                pref["issues"].append("mipmaps enabled on spine atlas page (unexpected)")
                            page_png_paths[png_path] = {"page": page["name"], "atlas": atrel, "size": page["size"]}
                        # material binding by page index
                        if i < len(mat_refs):
                            fid, mg, ty = mat_refs[i]
                            mrel = idx["guid_to_rel"].get(mg)
                            pref["material_guid"] = mg
                            pref["material"] = mrel
                            if not mrel or not (project / mrel).is_file():
                                pref["issues"].append(f"atlas material GUID {mg} unresolved")
                            else:
                                used_materials.add(mrel)
                                pref["material_shader"] = mat_shader_name.get(mrel)
                                pref["material_kind"] = mat_shader_name.get(mrel + "#kind")
                                pref["material_maintex_guids"] = mats.get(mrel, {}).get("maintex_guids", [])
                                maintex = pref["material_maintex_guids"][0] if pref["material_maintex_guids"] else None
                                pref["material_maintex"] = idx["guid_to_rel"].get(maintex) if maintex else None
                                if pref["material_shader"] not in (SPINE_SKELETON_SHADER, *SPINE_GRAPHIC_SHADERS, SPINE_MULTIPLY_SHADER):
                                    pref["issues"].append(f"atlas material shader {pref['material_shader']!r} is not a Spine shader")
                                if pref["material_kind"] == "stub":
                                    # Shader stub is a shader blocker (chain assets are fine);
                                    # only non-shader page problems are chain errors.
                                    pref["shader_issues"].append(
                                        "atlas material shader is still a DummyShaderTextExporter stub")
                                if maintex and pref["material_maintex"] != pref.get("png"):
                                    # Materials may bind a byte-identical duplicate texture asset
                                    # (e.g. cut_face2_Material_0 -> cut_face2_0.png where the
                                    # atlas page name is still cut_face2.png).  Accept exact-byte
                                    # duplicates with a warning; different pixels are a chain error.
                                    mt_rel = pref["material_maintex"]
                                    mt_path = project / mt_rel if mt_rel else None
                                    same_bytes = bool(
                                        mt_path and mt_path.is_file() and png_path
                                        and audit.sha256_file(mt_path) == pref.get("png_sha256"))
                                    if same_bytes:
                                        pref["note_duplicate_texture"] = (
                                            f"material _MainTex {mt_rel} is a byte-identical duplicate of page PNG "
                                            f"{pref.get('png')} (sha256 {pref.get('png_sha256', '')[:12]})")
                                        warnings.append(f"{mrel}: {pref['note_duplicate_texture']}")
                                    else:
                                        pref["issues"].append(
                                            f"atlas material _MainTex {mt_rel} ({'missing' if not (mt_path and mt_path.is_file()) else 'different bytes'}) != page PNG {pref.get('png')}")
                        else:
                            pref["issues"].append("no material for page index")
                        if pref["issues"]:
                            arep["issues"].extend([f"page {page['name']}: {x}" for x in pref["issues"]])
                        if pref["shader_issues"]:
                            arep.setdefault("shader_issues", []).extend(
                                [f"page {page['name']}: {x}" for x in pref["shader_issues"]])
                        arep["pages"].append(pref)
                    # regions summary
                    arep["region_total"] = sum(len(p["regions"]) for p in parsed["pages"])
                    arep["pma_all_true"] = all((p["pma"] or "").lower() == "true" for p in parsed["pages"])
                    if not arep["pma_all_true"]:
                        warnings.append(f"{atrel}: not all pages declare pma:true")
                    atlas_reports[arel] = arep
            rec["atlas_assets"].append(arel)
        # skeleton JSON
        jg, _ = ref_guid(text, "skeletonJSON")
        jrel = idx["guid_to_rel"].get(jg) if jg else None
        rec["skeleton_json"] = jrel
        if not jrel or not (project / jrel).is_file():
            rec["issues"].append(f"skeletonJSON GUID {jg} unresolved")
        else:
            jinfo, jissues = parse_skeleton_json(project / jrel, jrel, idx)
            rec["skeleton"] = jinfo
            rec["issues"].extend(jissues)
        # blend mode materials
        rec["blend_mode_materials"] = {"requires": None, "entries": []}
        bm = re.search(r"^\s*blendModeMaterials:\s*\n((?:[ \t]+[^\n]*\n?)+?)(?=^  [A-Za-z_]|\Z)", text, re.M)
        if bm:
            btext = bm.group(1)
            req = re.search(r"requiresBlendModeMaterials:\s*(\d+)", btext)
            rec["blend_mode_materials"]["requires"] = int(req.group(1)) if req else None
            for kind in BLEND_KIND_TO_EXPECTED_SHADERS:
                km = re.search(r"^\s*" + kind + r":\s*\n((?:\s+-\s+pageName:.*\n\s+material:.*\n)+)", btext, re.M)
                if not km:
                    continue
                for em in re.finditer(r"-\s+pageName:\s*(\S+)\s*\n\s+material:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32})", km.group(1)):
                    page_name, mg = em.group(1), em.group(3)
                    mrel = idx["guid_to_rel"].get(mg)
                    entry = {"kind": kind, "pageName": page_name, "material_guid": mg, "material": mrel,
                             "shader": mat_shader_name.get(mrel), "kind_state": mat_shader_name.get(mrel + "#kind")}
                    rec["blend_mode_materials"]["entries"].append(entry)
                    if not mrel or not (project / mrel).is_file():
                        rec["issues"].append(f"blendModeMaterials {kind} material GUID {mg} unresolved")
                    else:
                        used_materials.add(mrel)
                        if entry["shader"] not in BLEND_KIND_TO_EXPECTED_SHADERS[kind]:
                            rec["issues"].append(
                                f"blendModeMaterials {kind} page {page_name}: shader {entry['shader']!r} "
                                f"not in {sorted(BLEND_KIND_TO_EXPECTED_SHADERS[kind])}")
                        if entry["kind_state"] == "stub":
                            rec["shader_issues"].append(
                                f"blendModeMaterials {kind} page {page_name}: shader is stub")
                        elif entry["kind_state"] != "shader":
                            rec["issues"].append(
                                f"blendModeMaterials {kind} page {page_name}: shader is {entry['kind_state']}")
        if rec["issues"]:
            chain_errors.extend([f"{srel}: {x}" for x in rec["issues"]])
        if rec["shader_issues"]:
            shader_blockers.extend([f"{srel}: {x}" for x in rec["shader_issues"]])
        skeleton_reports.append(rec)

    # Atlas-level page/material issues (missing PNG, unresolved material GUID,
    # non-Spine shader, _MainTex mismatch, parse errors) are chain problems;
    # stub-shader bindings are shader blockers (chain itself is intact).
    for arel, arep in sorted(atlas_reports.items()):
        for issue in arep.get("issues", []):
            chain_errors.append(f"{arel}: {issue}")
        for issue in arep.get("shader_issues", []):
            shader_blockers.append(f"{arel}: {issue}")

    # atlas assets not referenced by any SkeletonData
    unused_atlas_assets = sorted(set(atlas_assets) - used_atlas_assets)
    if unused_atlas_assets:
        warnings.append(f"{len(unused_atlas_assets)} AtlasAsset(s) not referenced by SkeletonData: {unused_atlas_assets}")
    # all atlas text files in project
    all_atlas_texts = sorted(rel for rel in audit.walk_files(project, "Assets")
                             if ".atlas" in posixpath.basename(rel) and rel.endswith(".txt"))
    unused_atlas_texts = sorted(set(all_atlas_texts) - used_atlas_texts)

    # Spine materials inventory
    spine_mats = sorted(m for m, s in mat_shader_name.items()
                        if not m.endswith("#kind") and (s or "").startswith("Spine/"))
    unattached_spine_mats = sorted(set(spine_mats) - used_materials)

    # scene/prefab refs
    skel_guids = {r["guid"]: r["relpath"] for r in skeleton_reports if r.get("guid")}
    atlas_guids = {r["guid"]: r["relpath"] for r in atlas_reports.values() if r.get("guid")}
    mat_guids = {idx["rel_to_guid"].get(m): m for m in spine_mats + list(used_materials)}
    scene_refs = {"skeletonDataAssets": {}, "atlasAssets": {}, "materials": {}, "skeletonDataAsset_fields": []}
    guid_ref_re = re.compile(r"guid:\s*([0-9a-f]{32})")
    sda_field_re = re.compile(r"^\s*skeletonDataAsset:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", re.M)
    for rel in audit.walk_files(project, "Assets"):
        if not rel.endswith((".unity", ".prefab")):
            continue
        text = read_text(project / rel)
        found = set(guid_ref_re.findall(text))
        for g in found:
            if g in skel_guids:
                scene_refs["skeletonDataAssets"].setdefault(skel_guids[g], []).append(rel)
            if g in atlas_guids:
                scene_refs["atlasAssets"].setdefault(atlas_guids[g], []).append(rel)
            if g in mat_guids:
                scene_refs["materials"].setdefault(mat_guids[g], []).append(rel)
        for m in sda_field_re.finditer(text):
            g = m.group(2)
            scene_refs["skeletonDataAsset_fields"].append({
                "file": rel, "guid": g, "resolved": skel_guids.get(g) or idx["guid_to_rel"].get(g)})
            if g not in idx["guid_to_rel"]:
                chain_errors.append(f"{rel}: skeletonDataAsset GUID {g} unresolved")
            elif g not in skel_guids:
                warnings.append(f"{rel}: skeletonDataAsset -> {idx['guid_to_rel'].get(g)} is not a SkeletonDataAsset")

    # ------------------------------------------------------------------
    # summary / status
    # ------------------------------------------------------------------
    chain_errors = sorted(set(chain_errors))
    shader_blockers = sorted(set(shader_blockers))
    warnings = sorted(set(warnings))
    if chain_errors:
        status = "FAIL"
    elif shader_blockers:
        status = "CHAIN_PASS_SHADER_BLOCKED"
    else:
        status = "PASS"
    shader_non_stub = sum(1 for r in shader_reports if r.get("present") and not r.get("stub"))
    summary = {
        "status": status,
        "spine_shaders_total": len(shader_reports),
        "spine_shaders_non_stub": shader_non_stub,
        "spine_shaders_identical_upstream": sum(1 for r in shader_reports if r.get("identical_normalized")),
        "spine_shaders_property_contract_match": sum(1 for r in shader_reports if r.get("properties_match_upstream")),
        "expected_local_includes": len(project_include_reports),
        "present_local_includes": sum(1 for r in project_include_reports if r["present_in_project"]),
        "matching_upstream_local_includes": sum(1 for r in project_include_reports if r["matches_upstream"]),
        "package_prereqs": len(pkg_report),
        "missing_package_prereqs": sum(1 for r in pkg_report if not r["resolved"]),
        "skeleton_data_assets": len(skeleton_reports),
        "skeleton_jsons": sum(1 for r in skeleton_reports if r.get("skeleton")),
        "atlas_assets": len(atlas_reports),
        "atlas_texts_total": len(all_atlas_texts),
        "atlas_texts_used": len(used_atlas_texts),
        "atlas_pages": sum(len(a["pages"]) for a in atlas_reports.values()),
        "atlas_regions": sum(a.get("region_total", 0) for a in atlas_reports.values()),
        "spine_materials_total": len(spine_mats),
        "spine_materials_bound_to_atlas": len(set(spine_mats) & used_materials),
        "spine_materials_unattached": len(unattached_spine_mats),
        "scene_skeletonDataAsset_field_refs": len(scene_refs["skeletonDataAsset_fields"]),
        "chain_error_count": len(chain_errors),
        "shader_blocker_count": len(shader_blockers),
        "warning_count": len(warnings),
    }
    result = {
        "schema": SCHEMA,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "spine_chain",
        "arguments": {"project": str(project), "ref": str(ref_root) if ref_root else None},
        "summary": summary,
        "chain_errors": chain_errors,
        "shader_blockers": shader_blockers,
        "warnings": warnings,
        "ref_manifest": {
            "spine_shaders": [{"file": v["file"], "shader_name": k, "sha256": v["sha256"]}
                              for k, v in sorted(ref_info["shaders"].items())],
            "spine_cginc": [{"name": v["name"], "sha256": v["sha256"]} for v in ref_info["cginc"].values()],
            "issues": ref_info["issues"],
        },
        "shaders": shader_reports,
        "local_includes": project_include_reports,
        "extra_cginc_in_project": extra_cginc,
        "package_prereqs": pkg_report,
        "skeleton_data_assets": skeleton_reports,
        "atlas_assets": [atlas_reports[k] for k in sorted(atlas_reports)],
        "all_atlas_texts": all_atlas_texts,
        "unused_atlas_texts": unused_atlas_texts,
        "unused_atlas_assets": unused_atlas_assets,
        "spine_materials": [{"material": m, "shader": mat_shader_name.get(m),
                             "shader_kind": mat_shader_name.get(m + "#kind"),
                             "attached_to_atlas": m in used_materials}
                            for m in spine_mats],
        "unattached_spine_materials": unattached_spine_mats,
        "scene_refs": scene_refs,
        "elapsed_seconds": round(time.time() - t0, 2),
    }
    return result, status


def main(argv=None):
    ap = argparse.ArgumentParser(description="Spine 4.2 atlas/skeleton/material/shader chain audit")
    ap.add_argument("--project", required=True, type=Path)
    ap.add_argument("--ref", type=Path, default=None)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--check", action="store_true", help="exit 0 PASS, 2 chain pass/shader blocked, 1 FAIL")
    args = ap.parse_args(argv)
    result, status = audit_spine_chain(args.project, args.ref)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
    s = result["summary"]
    print(f"spine_chain: {status} shaders={s['spine_shaders_non_stub']}/{s['spine_shaders_total']} non_stub "
          f"includes={s['present_local_includes']}/{s['expected_local_includes']} "
          f"skeletons={s['skeleton_data_assets']} atlases={s['atlas_assets']} pages={s['atlas_pages']} "
          f"regions={s['atlas_regions']} spine_mats={s['spine_materials_total']} "
          f"bound={s['spine_materials_bound_to_atlas']} chain_errors={s['chain_error_count']} "
          f"shader_blockers={s['shader_blocker_count']} warnings={s['warning_count']}")
    for label, items, prefix in (("ERROR", result["chain_errors"], "ERROR"),):
        for x in items[:30]:
            print(f"  {prefix}: {x}")
    for x in result["shader_blockers"][:20]:
        print(f"  BLOCKER: {x}")
    for x in result["warnings"][:20]:
        print(f"  WARN: {x}")
    if args.check:
        if status == "PASS":
            return 0
        if status == "CHAIN_PASS_SHADER_BLOCKED":
            return 2
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
