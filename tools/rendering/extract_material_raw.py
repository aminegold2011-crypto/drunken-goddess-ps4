#!/usr/bin/env python3
"""Extract compact material metadata from the raw CUE4Parse probe dump.

Task p79 (material/shader -> GNM mapping). Input is the per-package JSONL dump
produced by tools/rendering/probe (raw, never committed). Output is the small,
deterministic derived file analysis/rendering/material_raw.json
(schema dgps4.material_raw/1) that build_material_gnm_map.py consumes together
with the other committed analysis inventories.

What is preserved from each Material / MaterialInstanceConstant:
  * Material: domain, blend mode, shading model, two-sided/disable-depth-test
    and other material properties, runtime parameter names (scalars, vectors,
    texture slots, static switches), default texture values, referenced
    textures, engine function names (graph is NOT cooked), cached expression
    flags and usage flags.
  * MaterialInstanceConstant: parent asset path, raw BasePropertyOverrides
    (including bOverride_* flags), texture/scalar/vector parameter values and
    static switch overrides, referenced default textures.
  * For every MaterialInterface record: game packages that reference it
    directly (derived by scanning the raw dump; the defining package itself is
    excluded).
  * MaterialFunction / MaterialFunctionMaterialLayer / MaterialParameterCollection
    records (names/paths only; function graphs are not cooked).

Usage:
  python tools/rendering/extract_material_raw.py \
      --dump C:/dgps4-cache/tools/render_pipeline/render_dump_all.jsonl \
      --out analysis/rendering/material_raw.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import defaultdict

SCHEMA = "dgps4.material_raw/1"
CONTENT_PREFIX = "PUKEY_GODDESS_SHOT_TRICK/Content/"

MATERIAL_TYPES = ("Material", "MaterialInstanceConstant")
FUNCTION_TYPES = ("MaterialFunction", "MaterialFunctionMaterialLayer")

CACHED_FLAG_KEYS = (
    "bHasWorldPosition",
    "bHasSceneColor",
    "bHasCustomizedUVs",
    "bHasPerInstanceCustomData",
    "bHasPerInstanceRandom",
    "bHasVertexInterpolator",
    "bHasMeshPaintTexture",
    "bUsesTemporalResponsiveness",
    "bHasMaterialLayers",
)

# Material properties carried into the derived file.
MATERIAL_PROPERTY_KEYS = (
    "MaterialDomain",
    "BlendMode",
    "ShadingModel",
    "TwoSided",
    "bDisableDepthTest",
    "bUseMaterialAttributes",
    "OpacityMaskClipValue",
    "TranslucencyPass",
    "TranslucencyLightingMode",
    "BlendableLocation",
    "BlendablePriority",
    "BlendableOutputAlpha",
    "bIsBlendable",
    "AllowTranslucentCustomDepthWrites",
    "bUseTranslucencyVertexFog",
    "bCanMaskedBeAssumedOpaque",
    "bUsedWithSkeletalMesh",
    "bUsedWithStaticMesh",
    "bUsedWithParticleSprites",
    "bUsedWithNiagaraSprites",
    "bUsedWithNiagaraMeshParticles",
    "bUsedWithPaperSprite",
    "bUsedWithMeshParticles",
    "bUsedWithBeamTrails",
)


def short_path(path: str) -> str:
    return path[len(CONTENT_PREFIX):] if path.startswith(CONTENT_PREFIX) else path


def origin_of(short: str) -> str:
    return "game" if short.startswith(("Bacchus/", "_Fab/")) else "engine"


def enum_tail(value):
    if value is None:
        return None
    s = str(value)
    return s.split("::")[-1] if "::" in s else s


def object_ref_path(value):
    """Return the object path/name carried by an engine object reference."""
    if value is None:
        return None
    if isinstance(value, dict):
        for key in ("ObjectPath", "AssetPathName", "ObjectName"):
            v = value.get(key)
            if v:
                return str(v)
        return None
    return str(value)


def asset_path_of_ref(value):
    """Normalise an object reference (``/Game/X/T_Foo.T_Foo`` or ``.../T_Foo.0``) to
    the asset package path (``/Game/X/T_Foo``). Returns None for null/empty refs."""
    s = object_ref_path(value)
    if not s or s == "None":
        return None
    head, _, last = s.rpartition("/")
    if "." in last:
        last = last.split(".", 1)[0]
    return f"{head}/{last}" if head else last


def ref_paths(values):
    out = []
    for v in values or []:
        p = asset_path_of_ref(v)
        if p:
            out.append(p)
    return out


def runtime_param_names(cached: dict, index: int):
    if not isinstance(cached, dict):
        return []
    names = []
    for key, value in cached.items():
        m = re.match(r"^RuntimeEntries(?:\[(\d+)\])?$", key)
        if not m:
            continue
        idx = int(m.group(1) or 0)
        if idx != index or not isinstance(value, dict):
            continue
        for info in value.get("ParameterInfoSet") or []:
            if isinstance(info, dict) and info.get("Name"):
                names.append(str(info["Name"]))
    return names


def extract_material(record: dict, data: dict, line_path: str):
    props = data.get("Properties") or {}
    cached = data.get("CachedExpressionData") or {}
    tex_values = [asset_path_of_ref(x) for x in (cached.get("TextureValues") or [])]
    slot_names = runtime_param_names(cached, 3)
    slots = []
    for i, name in enumerate(slot_names):
        default = tex_values[i] if i < len(tex_values) else None
        slots.append({"slot": name, "default": default})
    if len(tex_values) > len(slot_names):
        for i in range(len(slot_names), len(tex_values)):
            slots.append({"slot": f"Texture_{i}", "default": tex_values[i]})

    functions = []
    for fi in cached.get("FunctionInfos") or []:
        if isinstance(fi, dict):
            p = asset_path_of_ref(fi.get("Function"))
            if p:
                functions.append(p)

    usage_flags = sorted(k for k, v in props.items() if k.startswith("bUsedWith") and v)
    cached_flags = {k: bool(cached.get(k, False)) for k in CACHED_FLAG_KEYS}
    cached_flags["PropertyConnectedMask"] = cached.get("PropertyConnectedMask")

    rec = {
        "name": data.get("Name"),
        "type": "Material",
        "origin": record["origin"],
        "package": record["package"],
        "asset_path": record["asset_path"],
        "defining_line": line_path,
        "domain": enum_tail(props.get("MaterialDomain")) or "Surface",
        "blend": enum_tail(props.get("BlendMode")) or "Opaque",
        "shading": enum_tail(props.get("ShadingModel")) or "DefaultLit",
        "two_sided": bool(props.get("TwoSided", False)),
        "disable_depth_test": bool(props.get("bDisableDepthTest", False)),
        "use_material_attributes": bool(props.get("bUseMaterialAttributes", False)),
        "opacity_mask_clip": props.get("OpacityMaskClipValue"),
        "translucency_pass": enum_tail(props.get("TranslucencyPass")),
        "translucency_lighting_mode": enum_tail(props.get("TranslucencyLightingMode")),
        "blendable_location": enum_tail(props.get("BlendableLocation")),
        "blendable_priority": props.get("BlendablePriority"),
        "blendable_output_alpha": bool(props.get("BlendableOutputAlpha", False)),
        "is_blendable": bool(props.get("bIsBlendable", False)),
        "allow_translucent_custom_depth_writes": bool(
            props.get("AllowTranslucentCustomDepthWrites", False)
        ),
        "use_translucency_vertex_fog": bool(props.get("bUseTranslucencyVertexFog", False)),
        "can_masked_be_assumed_opaque": bool(props.get("bCanMaskedBeAssumedOpaque", False)),
        "usage_flags": usage_flags,
        "scalar_params": runtime_param_names(cached, 0),
        "vector_params": runtime_param_names(cached, 1),
        "texture_slots": slots,
        "static_switch_params": runtime_param_names(cached, 8),
        "texture_values": [t for t in tex_values if t],
        "referenced_textures": sorted(set(ref_paths(data.get("ReferencedTextures")))),
        "referenced_default_textures": sorted(
            set(ref_paths(props.get("ReferencedDefaultTextures")))
        ),
        "functions": functions,
        "cached_flags": cached_flags,
        "other_properties": {
            k: enum_tail(v) if isinstance(v, str) else v
            for k, v in props.items()
            if k in MATERIAL_PROPERTY_KEYS and k not in ("MaterialDomain", "BlendMode",
                                                         "ShadingModel", "TwoSided",
                                                         "bDisableDepthTest")
        },
    }
    return rec


def extract_mic(record: dict, data: dict, line_path: str):
    props = data.get("Properties") or {}
    bpo = props.get("BasePropertyOverrides") or {}

    def param_list(key, value_fn):
        out = []
        for item in props.get(key) or []:
            if not isinstance(item, dict):
                continue
            info = item.get("ParameterInfo") or {}
            name = info.get("Name")
            if not name:
                continue
            out.append({"name": str(name), "value": value_fn(item.get("ParameterValue"))})
        return out

    def simple_value(v):
        if isinstance(v, dict):
            if "ObjectPath" in v or "ObjectName" in v:
                return asset_path_of_ref(v)
            if "X" in v and "Y" in v:
                return {k: v.get(k) for k in ("R", "G", "B", "A", "X", "Y", "Z", "W", "Hex") if k in v}
        return v

    tex_params = []
    for item in props.get("TextureParameterValues") or []:
        if not isinstance(item, dict):
            continue
        info = item.get("ParameterInfo") or {}
        name = info.get("Name")
        path = asset_path_of_ref(item.get("ParameterValue"))
        if name:
            tex_params.append({"name": str(name), "texture": path})

    static_switches = []
    spr = props.get("StaticParametersRuntime") or {}
    for item in spr.get("StaticSwitchParameters") or []:
        if not isinstance(item, dict):
            continue
        info = item.get("ParameterInfo") or {}
        if info.get("Name"):
            static_switches.append(
                {"name": str(info["Name"]), "value": item.get("Value"),
                 "override": bool(item.get("bOverride", False))}
            )

    override_flags = sorted(k for k, v in bpo.items() if k.startswith("bOverride_") and v)
    rec = {
        "name": data.get("Name"),
        "type": "MaterialInstanceConstant",
        "origin": record["origin"],
        "package": record["package"],
        "asset_path": record["asset_path"],
        "defining_line": line_path,
        "parent": asset_path_of_ref(props.get("Parent")),
        "base_property_overrides": {
            "blend": enum_tail(bpo.get("BlendMode")),
            "shading": enum_tail(bpo.get("ShadingModel")),
            "two_sided": bool(bpo["TwoSided"]) if "TwoSided" in bpo else None,
            "opacity_mask_clip": bpo.get("OpacityMaskClipValue"),
            "usage_flags": bpo.get("UsageFlags"),
            "override_flags": override_flags,
        },
        "texture_params": tex_params,
        "scalar_params": param_list("ScalarParameterValues", simple_value),
        "vector_params": param_list("VectorParameterValues", simple_value),
        "static_switches": static_switches,
        "referenced_default_textures": sorted(
            set(ref_paths(props.get("ReferencedDefaultTextures")))
        ),
    }
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--dump",
        default=r"C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl",
        help="Path to the raw CUE4Parse probe dump (JSONL).",
    )
    ap.add_argument(
        "--out",
        default="analysis/rendering/material_raw.json",
        help="Output JSON path (relative to repo root unless absolute).",
    )
    args = ap.parse_args(argv)

    dump_path = args.dump
    if not os.path.isfile(dump_path):
        print(f"error: raw dump not found: {dump_path}", file=sys.stderr)
        return 2

    sha = hashlib.sha256()
    with open(dump_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
    dump_sha = sha.hexdigest()
    dump_bytes = os.path.getsize(dump_path)

    # Pass 1: collect records and line index for reference scanning.
    materials = []
    functions = []
    mpcs = []
    package_records = {}  # asset package path -> lightweight identity record
    line_count = 0
    for line in open(dump_path, "r", encoding="utf-8"):
        if not line.strip():
            continue
        row = json.loads(line)
        src_path = row.get("path", "")
        line_count += 1
        for exp in row.get("exports") or []:
            data = exp.get("data") or {}
            typ = data.get("Type")
            pkg = data.get("Package") or ""
            if typ in MATERIAL_TYPES:
                record = {
                    "name": data.get("Name"),
                    "type": typ,
                    "origin": origin_of(short_path(src_path)),
                    "package": short_path(src_path),
                    "asset_path": pkg,
                }
                package_records[pkg] = {
                    "name": record["name"],
                    "type": typ,
                    "origin": record["origin"],
                }
                if typ == "Material":
                    materials.append(extract_material(record, data, src_path))
                else:
                    materials.append(extract_mic(record, data, src_path))
            elif typ in FUNCTION_TYPES:
                functions.append(
                    {
                        "name": data.get("Name"),
                        "type": typ,
                        "origin": origin_of(short_path(src_path)),
                        "package": short_path(src_path),
                        "asset_path": pkg,
                    }
                )
            elif typ == "MaterialParameterCollection":
                mpcs.append(
                    {
                        "name": data.get("Name"),
                        "type": typ,
                        "origin": origin_of(short_path(src_path)),
                        "package": short_path(src_path),
                        "asset_path": pkg,
                    }
                )

    # Pass 2: direct references from packages to Material/MIC asset packages.
    # Matches any occurrence of the asset package path not followed by an
    # identifier character (covers ObjectPath "/X/M.M", "/X/M.0", and raw path
    # strings), excluding occurrences inside the asset's own defining package.
    pkgs_by_len = sorted(package_records.keys(), key=len, reverse=True)
    ref_pattern = None
    if pkgs_by_len:
        ref_pattern = re.compile(
            "(?:" + "|".join(re.escape(p) for p in pkgs_by_len) + r")(?![A-Za-z0-9_])"
        )
    defining_by_pkg = {}
    for m in materials:
        defining_by_pkg[m["asset_path"]] = m["defining_line"]
    refs = defaultdict(lambda: {"game_packages": set(), "total_hits": 0})
    if ref_pattern is not None:
        for line in open(dump_path, "r", encoding="utf-8"):
            if not line.strip():
                continue
            row = json.loads(line)
            src_path = row.get("path", "")
            short_src = short_path(src_path)
            src_is_game = origin_of(short_src) == "game"
            for match in ref_pattern.finditer(line):
                pkg = match.group(0)
                if defining_by_pkg.get(pkg) == src_path:
                    continue
                entry = refs[pkg]
                entry["total_hits"] += 1
                if src_is_game:
                    entry["game_packages"].add(short_src)
    for m in materials:
        r = refs.get(m["asset_path"])
        m["referenced_by_game_packages"] = sorted(r["game_packages"]) if r else []
        m["reference_hits"] = r["total_hits"] if r else 0

    materials.sort(key=lambda x: (x["origin"], x["type"], x["name"] or "", x["asset_path"]))
    functions.sort(key=lambda x: (x["origin"], x["type"], x["name"] or "", x["package"]))
    mpcs.sort(key=lambda x: (x["origin"], x["name"] or "", x["package"]))

    game_materials = [m for m in materials if m["origin"] == "game"]
    game_mic = [m for m in game_materials if m["type"] == "MaterialInstanceConstant"]
    game_mat = [m for m in game_materials if m["type"] == "Material"]
    engine_materials = [m for m in materials if m["origin"] == "engine"]
    game_functions = [f for f in functions if f["origin"] == "game"]
    document = {
        "schema": SCHEMA,
        "generator": "tools/rendering/extract_material_raw.py",
        "source": {
            "dump": os.path.basename(dump_path),
            "dump_bytes": dump_bytes,
            "dump_sha256": dump_sha,
            "packages_scanned": line_count,
        },
        "summary": {
            "material_interfaces_total": len(materials),
            "game_material": len(game_mat),
            "game_mic": len(game_mic),
            "game_material_interfaces": len(game_materials),
            "engine_material_interfaces": len(engine_materials),
            "game_functions": len(game_functions),
            "game_material_functions": sum(
                1 for f in game_functions if f["type"] == "MaterialFunction"
            ),
            "game_material_layers": sum(
                1 for f in game_functions if f["type"] == "MaterialFunctionMaterialLayer"
            ),
            "engine_functions": len(functions) - len(game_functions),
            "mpcs": len(mpcs),
        },
        "materials": materials,
        "material_functions": functions,
        "material_parameter_collections": mpcs,
    }

    out_path = args.out
    if not os.path.isabs(out_path):
        # Resolve relative to repo root (two levels above tools/rendering).
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        out_path = os.path.join(repo_root, out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(document, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(
        f"wrote {out_path}: {document['summary']['material_interfaces_total']} material "
        f"interfaces ({len(game_mat)} game Material + {len(game_mic)} game MIC, "
        f"{len(engine_materials)} engine), {len(functions)} functions, {len(mpcs)} MPCs; "
        f"{os.path.getsize(out_path)} bytes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
