#!/usr/bin/env python3
"""Build analysis/rendering/material_gnm_map.json (task p79).

Combines the committed material metadata extract (material_raw.json, derived
from the raw CUE4Parse probe dump) with the committed model/texture/UI/
flipbook/post-process inventories and the static GNM rules in
tools/rendering/material_gnm_rules.py.

Output schema: dgps4.material_gnm_map/1
  * 263 renderable game Material/MaterialInterface records in 16 categories
    (104 Material + 159 MaterialInstanceConstant = 263; plus 42 game
    MaterialFunctions = the 305 entries of model_inventory.assets.materials,
    plus 2 MaterialFunctionMaterialLayer records recorded separately).
  * 75 engine Material/MIC records and their direct game-package references.
  * 16 concrete GNM pipeline-state / texture / shader mappings with counts,
    effective property distributions, texture format/sRGB profiles, evidence,
    fidelity labels and explicit gaps.
  * Per-texture reference table (format, sRGB, dims, mips, GNM target,
    categories/materials using it), UI/UMG material refs, media/chroma-key and
    Texture2DArray tables, post-process blendables, flipbook material usage.

Usage:
  python tools/rendering/build_material_gnm_map.py
  python tools/rendering/build_material_gnm_map.py --check
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import material_gnm_rules as rules  # noqa: E402

SCHEMA = "dgps4.material_gnm_map/1"
TASK = "p79"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_REL = "analysis/rendering/material_gnm_map.json"

INPUT_PATHS = {
    "material_raw": "analysis/rendering/material_raw.json",
    "model_inventory": "analysis/models/model_inventory.json",
    "texture_semantics": "analysis/textures/texture_semantics.json",
    "texture_inventory": "analysis/textures/texture_inventory.json",
    "features": "analysis/rendering/features.json",
    "widget_inventory": "analysis/ui/widget_inventory.json",
    "flipbook_manifest": "analysis/flipbooks/flipbook_manifest.json",
    "material_gnm_rules": "tools/rendering/material_gnm_rules.py",
    "builder": "tools/rendering/build_material_gnm_map.py",
    "raw_extractor": "tools/rendering/extract_material_raw.py",
}

# Snapshot of the baseline GNM implementation in this repo (read from
# src/render/renderer.h, src/render/ps4/ps4_gnm_device.h and
# src/render/ps4/ps4_gnm_device_ps4.cpp at task time).  Kept explicit so a
# reviewer can diff code vs. this study.
BASELINE_GNM = {
    "evidence_files": [
        "src/render/renderer.h",
        "src/render/ps4/ps4_gnm_device.h",
        "src/render/ps4/ps4_gnm_device_ps4.cpp",
        "src/render/ps4/gnm_backend.cpp",
        "src/render/ps4/ps4_gnm_backend.cpp",
        "src/render/ps4/scripts/compile_shaders.py",
    ],
    "renderer_api": {
        "texture_formats": ["RGBA8", "RGB8"],
        "blend_modes": ["None", "Alpha"],
        "filter_modes": ["Nearest", "Linear"],
        "wrap_modes": ["Clamp", "Repeat"],
        "pipeline_desc": ["topology", "blend", "filter", "wrap"],
    },
    "gnm_device_enums": {
        "blend_factors": ["Zero", "One", "SrcAlpha", "OneMinusSrcAlpha"],
        "blend_combine": ["Add (GNM_COMB_DST_PLUS_SRC)"],
        "filter": ["Point", "Bilinear"],
        "wrap": ["ClampLastTexel", "Repeat"],
        "vertex_2d": "Gnm2DVertex 32 bytes, pos/uv/colour; PS user-data0 {GnmTexture, GnmSampler} 0x30 bytes; VS user-data2 3 vertex buffers",
    },
    "gnm_device_ps4": {
        "render_target": "single GNM_FMT_R8G8B8A8_SRGB colour target; no depth target; GNM_DEPTH_COMPARE_NEVER; GNM_CULL_NONE; GNM_FACE_CCW",
        "texture": "GNM_FMT_R8G8B8A8_UNORM, GNM_TEXTURE_2D, GNM_TM_DISPLAY_LINEAR_GENERAL, 1 mip, no tiling/BCn/array",
        "shaders_gnm": ["clear.frag", "dg_2d.vert", "dg_2d.frag", "tri_static.vert", "tri_static.frag"],
        "max_buffers_constant": "kMaxBuffers in gnm_backend.cpp (prototype)",
    },
    "peers": {
        "p23": "GNM 3D renderer: models, skeletal animation, materials, flipbooks, cut-ins (owner agent-18)",
        "p24": "PS4 texture format/upload: rgba8/bgra8/r8/bc1/bc3/bc4/bc5/bc7, GNM THIN_2D_THIN tiling (owner agent-34)",
        "p57": "shader bank / rendering coordination (owner agent-30)",
        "p60": "GNM 2D/UI renderer and video path; 2D vertex ABI 32 bytes, PS user-data0, alpha blend SRC_ALPHA/ONE_MINUS_SRC_ALPHA + separate alpha ONE/ONE_MINUS_SRC_ALPHA, bilinear clamp-last, RGBA8_SRGB RT (owner agent-32)",
        "p67": "GNM shader bank docs/ps4/gnm_shader_bank.md + dg_ui/dg_text/dg_mesh/dg_skinned/dg_flipbook/dg_postprocess; dg_mesh layout POSITION f32x3@0, NORMAL f32x3@12, TEXCOORD_0 f32x2@24, TANGENT f32x4@32, COLOR_0 unorm8x4@48, TEXCOORD_1 f32x2@52, stride 60/64 (owner agent-56)",
    },
    "baseline_statement": (
        "Baseline GNM can draw 2D textured/coloured triangles into one LDR RGBA8_SRGB target with "
        "Alpha (SRC_ALPHA/ONE_MINUS_SRC_ALPHA) blending, nearest/linear and clamp/repeat sampling; "
        "it has no depth/stencil, cull control, alpha-test discard, BCn/array/float/media textures, "
        "3D mesh/skinned lighting shader, HDR target, MRT/custom-depth or post-process pass. "
        "None of the 263 game Material/MIC shaders can run unmodified; the state/format tables below "
        "define the target GNM pipeline for p23/p24/p57/p60/p67 and mark what is not implemented yet."
    ),
}


def sha256_bytes(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json_rel(rel: str):
    path = os.path.join(ROOT, rel)
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def input_manifest() -> dict:
    out = {}
    for key, rel in INPUT_PATHS.items():
        path = os.path.join(ROOT, rel)
        out[key] = {
            "path": rel,
            "bytes": os.path.getsize(path),
            "sha256": sha256_bytes(path),
        }
    # material_raw is derived from the raw probe dump; carry its provenance.
    raw = load_json_rel(INPUT_PATHS["material_raw"])
    out["material_raw"]["source_dump"] = raw.get("source")
    return out


def short(path: str | None) -> str | None:
    if not path:
        return None
    return path.rstrip("/").split("/")[-1] if "/" in path else path


def distinct_sorted(values):
    return sorted(set(v for v in values if v is not None))


def counter_dict(values):
    c = collections.Counter(values)
    return {str(k): c[k] for k in sorted(c, key=lambda x: (str(type(x)), str(x)))}


class TextureResolver:
    def __init__(self, semantics, inventory):
        self.sem = semantics.get("entries", {})
        self.inv = {t["asset_path"]: t for t in inventory.get("textures", [])}
        self.unresolved = collections.Counter()

    def resolve(self, asset_path: str | None):
        if not asset_path:
            return None
        sem = self.sem.get(asset_path)
        inv = self.inv.get(asset_path)
        if sem is None and inv is None:
            self.unresolved[asset_path] += 1
            return {
                "asset_path": asset_path,
                "resolved": False,
                "class": None,
                "pixel_format": None,
                "srgb": None,
                "compression": None,
                "lod_group": None,
                "mip_count": None,
                "width": None,
                "height": None,
                "status": None,
                "gnm": None,
                "gnm_status": "unresolved",
            }
        cls = (sem or {}).get("class") or (inv or {}).get("asset_class")
        fmt = (sem or {}).get("pixel_format") or (inv or {}).get("container_format")
        srgb = (sem or {}).get("srgb")
        if cls in rules.TEXTURE_FORMAT_MAP:
            mapping = rules.TEXTURE_FORMAT_MAP[cls]
        elif fmt in rules.TEXTURE_FORMAT_MAP:
            mapping = rules.TEXTURE_FORMAT_MAP[fmt]
        else:
            mapping = {
                "gnm": "unmapped format - extend TEXTURE_FORMAT_MAP",
                "linear_gnm": None,
                "srgb_gnm": None,
                "owner": "tbd",
                "status": "unmapped",
            }
        return {
            "asset_path": asset_path,
            "resolved": True,
            "class": cls,
            "pixel_format": fmt,
            "srgb": srgb,
            "compression": (sem or {}).get("compression"),
            "lod_group": (sem or {}).get("lod_group"),
            "mip_count": (sem or {}).get("mip_count") if sem else (inv or {}).get("mip_count"),
            "width": (inv or {}).get("width"),
            "height": (inv or {}).get("height"),
            "status": (inv or {}).get("status"),
            "gnm": mapping["gnm"],
            "gnm_linear": mapping["linear_gnm"],
            "gnm_srgb": mapping["srgb_gnm"],
            "gnm_owner": mapping["owner"],
            "gnm_status": mapping["status"],
            "semantics_known": sem is not None,
        }


class MaterialModel:
    """Indexes the 338 raw Material/MIC records and resolves MIC inheritance."""

    def __init__(self, raw, resolver):
        self.raw = raw
        self.resolver = resolver
        self.by_path = {m["asset_path"]: m for m in raw["materials"]}
        self.game = [m for m in raw["materials"] if m["origin"] == "game"]
        self.engine = [m for m in raw["materials"] if m["origin"] == "engine"]
        self.game_by_path = {m["asset_path"]: m for m in self.game}
        self._effective = {}
        self._root = {}

    def root_of(self, asset_path: str):
        seen = set()
        cur = self.by_path.get(asset_path)
        while cur is not None and cur["type"] == "MaterialInstanceConstant":
            if cur["asset_path"] in seen:
                raise ValueError(f"MIC parent cycle at {asset_path}")
            seen.add(cur["asset_path"])
            parent = cur.get("parent")
            if not parent:
                raise ValueError(f"MIC without parent: {asset_path}")
            nxt = self.by_path.get(parent)
            if nxt is None:
                raise ValueError(f"MIC parent missing from raw dump: {asset_path} -> {parent}")
            cur = nxt
        if cur is None or cur["type"] != "Material":
            raise ValueError(f"root not found for {asset_path}")
        return cur

    def effective(self, asset_path: str):
        if asset_path in self._effective:
            return self._effective[asset_path]
        m = self.by_path[asset_path]
        if m["type"] == "Material":
            eff = {
                "domain": m.get("domain"),
                "blend": m.get("blend"),
                "shading": m.get("shading"),
                "two_sided": bool(m.get("two_sided")),
                "disable_depth_test": bool(m.get("disable_depth_test")),
                "use_material_attributes": bool(m.get("use_material_attributes")),
                "opacity_mask_clip": m.get("opacity_mask_clip"),
                "translucency_pass": m.get("translucency_pass"),
                "translucency_lighting_mode": m.get("translucency_lighting_mode"),
                "blendable_location": m.get("blendable_location"),
                "blendable_priority": m.get("blendable_priority"),
                "blendable_output_alpha": bool(m.get("blendable_output_alpha")),
                "is_blendable": bool(m.get("is_blendable")),
                "allow_translucent_custom_depth_writes": bool(
                    m.get("allow_translucent_custom_depth_writes")
                ),
                "use_translucency_vertex_fog": bool(m.get("use_translucency_vertex_fog")),
                "can_masked_be_assumed_opaque": bool(m.get("can_masked_be_assumed_opaque")),
            }
        else:
            parent = m.get("parent")
            if parent not in self.by_path:
                raise ValueError(f"MIC parent missing: {asset_path} -> {parent}")
            base = dict(self.effective(parent))
            bpo = m.get("base_property_overrides") or {}
            if bpo.get("blend"):
                base["blend"] = bpo["blend"]
            if bpo.get("shading"):
                base["shading"] = bpo["shading"]
            if bpo.get("two_sided") is not None:
                base["two_sided"] = bool(bpo["two_sided"])
            if bpo.get("opacity_mask_clip") is not None:
                base["opacity_mask_clip"] = bpo["opacity_mask_clip"]
            # Domain and all other properties are inherited unchanged (BPO has
            # no domain field); verified in material_raw by the builder audit.
            eff = base
        self._effective[asset_path] = eff
        return eff

    def category_of(self, asset_path: str):
        if asset_path in self._root:
            return self._root[asset_path]
        root = self.root_of(asset_path)
        name = root["name"]
        if name not in rules.ROOT_CATEGORY:
            raise ValueError(f"unclassified root Material {name} ({root['asset_path']})")
        self._root[asset_path] = (rules.ROOT_CATEGORY[name], root)
        return self._root[asset_path]

    def own_texture_refs(self, m):
        """Occurrences directly attached to one record (slot/param defaults and
        referenced texture lists), each with a role label."""
        refs = []
        if m["type"] == "Material":
            for s in m.get("texture_slots") or []:
                if s.get("default"):
                    refs.append(("texture_slot_default", s.get("slot"), s["default"]))
            for p in m.get("referenced_textures") or []:
                refs.append(("referenced_texture", None, p))
            for p in m.get("referenced_default_textures") or []:
                refs.append(("referenced_default_texture", None, p))
        else:
            for t in m.get("texture_params") or []:
                if t.get("texture"):
                    refs.append(("texture_param", t.get("name"), t["texture"]))
            for p in m.get("referenced_default_textures") or []:
                refs.append(("referenced_default_texture", None, p))
        return refs

    def own_texture_records(self, m):
        out = []
        seen = set()
        for source, slot, path in self.own_texture_refs(m):
            key = (source, slot, path)
            if key in seen:
                continue
            seen.add(key)
            r = self.resolver.resolve(path)
            rec = {
                "source": source,
                "slot": slot,
                "asset_path": path,
                "name": short(path),
            }
            if r is None:
                continue
            for k in ("resolved", "class", "pixel_format", "srgb", "mip_count", "width",
                      "height", "gnm", "gnm_status", "gnm_owner"):
                rec[k] = r.get(k)
            out.append(rec)
        out.sort(key=lambda x: (x["source"], x["slot"] or "", x["asset_path"]))
        return out

    def functions_for_asset(self, m):
        """Unique MaterialFunctions effective for this asset (inherited from
        root Material for MICs).  A root's raw FunctionInfos list repeats a
        function once per invocation in the uncooked graph; the occurrence
        count is preserved as a graph-size clue."""
        root = m if m["type"] == "Material" else self.root_of(m["asset_path"])
        counts = collections.Counter(root.get("functions") or [])
        return [
            {
                "asset_path": f,
                "name": short(f),
                "function_info_occurrences": counts[f],
            }
            for f in sorted(counts, key=lambda p: (short(p) or "", p))
        ]


def build_usage_index(model_inventory, widget_inventory, flipbook_manifest, features):
    """Collect every committed usage fact that points at a game Material/MIC."""
    usage = collections.defaultdict(dict)

    def entry(path):
        return usage[path]

    # Static mesh slots (125 slots total in model_inventory; some engine/None).
    for mesh in model_inventory["assets"].get("staticMeshes", []):
        for i, s in enumerate(mesh.get("materials") or []):
            pkg = s.get("package")
            if pkg:
                e = entry(pkg)
                e.setdefault("mesh_slots", []).append(
                    {"mesh": mesh.get("name"), "mesh_asset_path": mesh.get("assetPath"),
                     "slot": s.get("slot"), "index": i}
                )
    # Paper2D sprites.
    for sp in model_inventory["assets"].get("paperSprites", []):
        pkg = sp.get("materialPackage")
        if pkg:
            e = entry(pkg)
            e["sprite_count"] = e.get("sprite_count", 0) + 1
            ex = e.setdefault("sprite_examples", [])
            if len(ex) < 3 and sp.get("name"):
                ex.append(sp["name"])
    # Flipbooks default materials + render hints.
    for fb in flipbook_manifest.get("flipbooks", []):
        pkg = fb.get("default_material_package")
        if pkg:
            e = entry(pkg)
            e["flipbook_default_count"] = e.get("flipbook_default_count", 0) + 1
            hints = fb.get("render_hints") or {}
            key = ",".join(
                f"{k}={int(bool(hints.get(k)))}"
                for k in ("alpha_test", "depth_test", "overlay")
            )
            e.setdefault("flipbook_render_hints", {})
            e["flipbook_render_hints"][key] = e["flipbook_render_hints"].get(key, 0) + 1
    # UMG/Slate widget material references.
    for w in widget_inventory.get("widgets", []):
        refs = (w.get("references") or {}).get("materials") or []
        for r in refs:
            pkg = r.get("package")
            if pkg:
                e = entry(pkg)
                e.setdefault("widget_refs", []).append(
                    {"widget": w.get("name"), "widget_package": w.get("package"),
                     "count": r.get("count"), "scope": r.get("scope"),
                     "class": r.get("class")}
                )
    # Non-widget UI material assets.
    for a in widget_inventory.get("non_widget_assets", []):
        if a.get("cooked_class") in ("Material", "MaterialInstanceConstant"):
            e = entry(a.get("package"))
            e.setdefault("ui_non_widget_asset", []).append(
                {"asset_id": a.get("asset_id"), "class": a.get("cooked_class")}
            )
    # Weighted post-process blendables (exact material asset keys only; volume
    # actor keys ending in .N are kept separately at top level).
    for key, count in (features["facts"].get("postprocess", {})
                       .get("weighted_blendables") or {}).items():
        if "." not in key.rpartition("/")[2]:
            e = entry(key)
            e["postprocess_weighted_blendable_occurrences"] = count
    # PP dark DataAsset material references.
    for item in features["facts"].get("materials", {}).get("pp_dark_blendables", []):
        pkg = item.get("material")
        if pkg:
            e = entry(pkg)
            e.setdefault("pp_dark_dataasset_refs", []).append(
                {"path": item.get("path"), "properties": item.get("properties")}
            )
    return usage


def runtime_gnm_state(eff: dict, category: str):
    """Concrete GNM state for one asset from its effective UE properties."""
    blend = eff["blend"]
    bs = rules.BLEND_STATES.get(blend)
    if bs is None:
        raise ValueError(f"no GNM blend mapping for {blend}")
    screen_pass = (
        eff["domain"] in ("MD_UI", "MD_PostProcess")
        or category in (
            "postprocess_gameplay",
            "postprocess_srs_outline_library",
            "postprocess_debug_calibration",
        )
    )
    if screen_pass:
        depth_compare = "GNM_DEPTH_COMPARE_ALWAYS (depth test disabled)"
        depth_write = False
        cull = "GNM_CULL_NONE"
    else:
        if eff["disable_depth_test"]:
            depth_compare = "GNM_DEPTH_COMPARE_ALWAYS (bDisableDepthTest)"
            depth_write = False
        else:
            depth_compare = "GNM_DEPTH_COMPARE_LESS"
            depth_write = bs["depth_write"]
        cull = "GNM_CULL_NONE" if eff["two_sided"] else "GNM_CULL_BACK"
    masked = blend == "BLEND_Masked"
    # UE's default OpacityMaskClipValue is 0.3333; cooked root Materials omit the
    # default, while MIC BasePropertyOverrides may store it explicitly.
    clip = eff.get("opacity_mask_clip")
    if clip is None:
        clip = 0.3333
    state = {
        "screen_pass": screen_pass,
        "blend_enable": bs["blend_enable"],
        "color_func": bs["color_combine"],
        "color_src": bs["color_src"],
        "color_dst": bs["color_dst"],
        "alpha_func": bs["alpha_combine"],
        "alpha_src": bs["alpha_src"],
        "alpha_dst": bs["alpha_dst"],
        "depth_test": depth_compare,
        "depth_write": depth_write,
        "cull": cull,
        "alpha_test": (
            f"fragment discard if opacity < {clip} (UE default 0.3333 when not overridden)"
            if masked else "none"
        ),
    }
    if eff["domain"] == "MD_PostProcess":
        state["postprocess_inputs"] = (
            "scene HDR colour + depth + custom-depth/stencil; fullscreen triangle; "
            "blendable location/priority per material"
        )
        if eff.get("blendable_output_alpha"):
            state["postprocess_alpha_composite"] = (
                "weighted blendable composite: SRC_ALPHA / ONE_MINUS_SRC_ALPHA (colour), "
                "ONE / ONE_MINUS_SRC_ALPHA (alpha) when BlendableOutputAlpha=true"
            )
    if eff["domain"] == "MD_UI":
        state["ui_target"] = "LDR GNM_FMT_R8G8B8A8_SRGB backbuffer (2D orthographic, pixel coords)"
    return state


def build_asset_record(m, model, usage, category_specs):
    ap = m["asset_path"]
    category, root = model.category_of(ap)
    eff = model.effective(ap)
    spec = category_specs[category]
    u = usage.get(ap, {})
    tex_records = model.own_texture_records(m)
    unique_tex = sorted({r["asset_path"] for r in tex_records})
    funcs = model.functions_for_asset(m)
    root_functions_raw_count = 0
    if m["type"] == "Material":
        root_functions_raw_count = len(m.get("functions") or [])
    else:
        root_functions_raw_count = len(root.get("functions") or [])
    raw_record = {
        "parent": m.get("parent") if m["type"] == "MaterialInstanceConstant" else None,
        "use_material_attributes": m.get("use_material_attributes")
        if m["type"] == "Material" else None,
        "two_sided": m.get("two_sided") if m["type"] == "Material" else None,
        "disable_depth_test": m.get("disable_depth_test") if m["type"] == "Material" else None,
        "base_property_overrides": m.get("base_property_overrides")
        if m["type"] == "MaterialInstanceConstant" else None,
        "cached_flags": m.get("cached_flags") if m["type"] == "Material" else None,
        "other_properties": m.get("other_properties") if m["type"] == "Material" else None,
    }
    params = {
        "scalar_params": m.get("scalar_params") or [],
        "vector_params": m.get("vector_params") or [],
        "static_switch_params": m.get("static_switch_params") or [],
        "texture_slots": m.get("texture_slots") or [],
        "texture_params": m.get("texture_params") or [],
        "scalar_values": m.get("scalar_values") or [],
        "vector_values": m.get("vector_values") or [],
        "static_switches": m.get("static_switches") or [],
    }
    usage_out = {
        "mesh_slots": u.get("mesh_slots", []),
        "mesh_slot_count": len(u.get("mesh_slots", [])),
        "sprite_count": u.get("sprite_count", 0),
        "sprite_examples": u.get("sprite_examples", []),
        "flipbook_default_count": u.get("flipbook_default_count", 0),
        "flipbook_render_hints": u.get("flipbook_render_hints", {}),
        "widget_refs": u.get("widget_refs", []),
        "ui_non_widget_asset": u.get("ui_non_widget_asset", []),
        "postprocess_weighted_blendable_occurrences": u.get(
            "postprocess_weighted_blendable_occurrences", 0
        ),
        "pp_dark_dataasset_refs": u.get("pp_dark_dataasset_refs", []),
    }
    return {
        "name": m["name"],
        "asset_path": ap,
        "package": m["package"],
        "type": m["type"],
        "origin": m["origin"],
        "category": category,
        "root_material": {"name": root["name"], "asset_path": root["asset_path"]},
        "parent": m.get("parent") if m["type"] == "MaterialInstanceConstant" else None,
        "effective": eff,
        "raw": raw_record,
        "parameters": params,
        "functions": funcs,
        "function_count": len(funcs),
        "function_info_entries": root_functions_raw_count,
        "texture_refs": tex_records,
        "unique_texture_count": len(unique_tex),
        "game_refs": {
            "package_count": len(m.get("referenced_by_game_packages") or []),
            "sample_packages": (m.get("referenced_by_game_packages") or [])[:20],
            "raw_reference_hits_all_packages": m.get("reference_hits", 0),
            "full_package_list_source": (
                "analysis/rendering/material_raw.json materials[].referenced_by_game_packages"
            ),
        },
        "usage": usage_out,
        "gnm": runtime_gnm_state(eff, category),
        "fidelity_level": spec["fidelity"]["level"],
    }


def summarize_assets(assets):
    return {
        "total": len(assets),
        "game_material": sum(1 for a in assets if a["type"] == "Material"),
        "game_mic": sum(1 for a in assets if a["type"] == "MaterialInstanceConstant"),
        "by_domain": counter_dict(a["effective"]["domain"] for a in assets),
        "by_blend": counter_dict(a["effective"]["blend"] for a in assets),
        "by_shading": counter_dict(a["effective"]["shading"] for a in assets),
        "two_sided_true": sum(1 for a in assets if a["effective"]["two_sided"]),
        "disable_depth_test_true": sum(
            1 for a in assets if a["effective"]["disable_depth_test"]
        ),
        "use_material_attributes_true": sum(
            1 for a in assets if a["effective"]["use_material_attributes"]
        ),
        "opacity_mask_clip_values": counter_dict(
            str(a["effective"]["opacity_mask_clip"]) for a in assets
        ),
        "blendable_location": counter_dict(
            str(a["effective"]["blendable_location"]) for a in assets
        ),
        "blendable_priority": counter_dict(
            str(a["effective"]["blendable_priority"]) for a in assets
        ),
        "blendable_output_alpha_true": sum(
            1 for a in assets if a["effective"]["blendable_output_alpha"]
        ),
        "is_blendable_true": sum(1 for a in assets if a["effective"]["is_blendable"]),
        "translucency_pass": counter_dict(
            str(a["effective"]["translucency_pass"]) for a in assets
        ),
        "allow_translucent_custom_depth_writes_true": sum(
            1 for a in assets
            if a["effective"]["allow_translucent_custom_depth_writes"]
        ),
        "use_translucency_vertex_fog_true": sum(
            1 for a in assets if a["effective"]["use_translucency_vertex_fog"]
        ),
        "with_direct_game_package_refs": sum(
            1 for a in assets if a["game_refs"]["package_count"] > 0
        ),
        "zero_direct_game_package_refs": sum(
            1 for a in assets if a["game_refs"]["package_count"] == 0
        ),
        "by_fidelity_level": counter_dict(a["fidelity_level"] for a in assets),
    }


def build_category_record(cat, assets, spec, resolver):
    counts = {
        "total": len(assets),
        "game_material": sum(1 for a in assets if a["type"] == "Material"),
        "game_mic": sum(1 for a in assets if a["type"] == "MaterialInstanceConstant"),
    }
    roots = collections.Counter(
        (a["root_material"]["name"], a["root_material"]["asset_path"]) for a in assets
    )
    slots = collections.Counter()
    scalar_overrides = collections.Counter()
    vector_overrides = collections.Counter()
    switch_overrides = collections.Counter()
    function_usage = collections.Counter()
    tex_occ = collections.Counter()
    tex_assets = collections.defaultdict(set)
    for a in assets:
        for r in a["texture_refs"]:
            tex_occ[r["asset_path"]] += 1
            tex_assets[r["asset_path"]].add(a["asset_path"])
            if r["source"] in ("texture_slot_default", "texture_param") and r.get("slot"):
                slots[r["slot"]] += 1
        for s in a["parameters"]["scalar_values"]:
            scalar_overrides[s["name"]] += 1
        for v in a["parameters"]["vector_values"]:
            vector_overrides[v["name"]] += 1
        for sw in a["parameters"]["static_switches"]:
            switch_overrides[sw["name"]] += 1
        for f in a["functions"]:
            function_usage[f["name"]] += 1
    by_class = collections.Counter()
    by_format = collections.Counter()
    by_srgb = collections.Counter()
    by_compression = collections.Counter()
    by_gnm = collections.Counter()
    textures = []
    unresolved = []
    for path in sorted(tex_occ):
        r = resolver.resolve(path)
        if r is None:
            continue
        by_class[r["class"]] += 1
        by_format[str(r["pixel_format"])] += 1
        by_srgb[str(r["srgb"])] += 1
        by_compression[str(r["compression"])] += 1
        by_gnm[r["gnm"]] += 1
        if not r.get("resolved"):
            unresolved.append(path)
        textures.append(
            {
                "asset_path": path,
                "name": short(path),
                "class": r["class"],
                "pixel_format": r["pixel_format"],
                "srgb": r["srgb"],
                "compression": r["compression"],
                "mip_count": r["mip_count"],
                "width": r["width"],
                "height": r["height"],
                "gnm": r["gnm"],
                "gnm_status": r["gnm_status"],
                "category_reference_occurrences": tex_occ[path],
                "category_asset_count": len(tex_assets[path]),
            }
        )
    total_occurrences = sum(tex_occ.values())
    texture_profile = {
        "unique_textures": len(tex_occ),
        "reference_occurrences": total_occurrences,
        "resolved": len(tex_occ) - len(unresolved),
        "unresolved": unresolved,
        "by_class": dict(sorted(by_class.items())),
        "by_pixel_format": dict(sorted(by_format.items())),
        "by_srgb": dict(sorted(by_srgb.items())),
        "by_compression": dict(sorted(by_compression.items())),
        "by_gnm_mapping": dict(sorted(by_gnm.items())),
        "textures": textures,
    }
    zero_ref_assets = sorted(
        a["asset_path"] for a in assets if a["game_refs"]["package_count"] == 0
    )
    evidence = [
        {
            "metric": "asset_counts",
            "value": counts,
            "source": "analysis/rendering/material_raw.json (263 game Material/MIC) + analysis/models/model_inventory.json (305 materials incl 42 MaterialFunctions)",
        },
        {
            "metric": "root_materials",
            "value": [
                {"name": n, "asset_path": p, "descendant_count": c}
                for (n, p), c in sorted(roots.items(), key=lambda kv: (-kv[1], kv[0][0]))
            ],
            "source": "material_raw.json parent chains resolved by tools/rendering/build_material_gnm_map.py",
        },
        {
            "metric": "texture_profile",
            "value": {
                "unique_textures": texture_profile["unique_textures"],
                "reference_occurrences": total_occurrences,
                "by_pixel_format": texture_profile["by_pixel_format"],
                "by_srgb": texture_profile["by_srgb"],
                "by_class": texture_profile["by_class"],
            },
            "source": "analysis/textures/texture_semantics.json + texture_inventory.json",
        },
        {
            "metric": "zero_direct_reference_assets",
            "value": len(zero_ref_assets),
            "source": "material_raw.json referenced_by_game_packages (raw dump scan)",
        },
        {
            "metric": "gnm_target",
            "value": spec["gnm"]["pass"],
            "source": "docs/ps4/renderer_plan.md section 6, src/render/ps4/ps4_gnm_device.{h,cpp}, p24/p60/p67 peer notes",
        },
    ]
    gap_notes = []
    for gid in spec["fidelity"]["gap_ids"]:
        for g in rules.COMMON_GAPS:
            if g.startswith(gid + " "):
                gap_notes.append(g)
                break
    return {
        "id": cat,
        "title": spec["title"],
        "role": spec["role"],
        "ue_semantics": spec["ue_semantics"],
        "counts": counts,
        "root_materials": [
            {"name": n, "asset_path": p, "descendant_count": c}
            for (n, p), c in sorted(roots.items(), key=lambda kv: (-kv[1], kv[0][0]))
        ],
        "effective_distributions": {
            "domain": counter_dict(a["effective"]["domain"] for a in assets),
            "blend": counter_dict(a["effective"]["blend"] for a in assets),
            "shading": counter_dict(a["effective"]["shading"] for a in assets),
            "two_sided": counter_dict(
                "true" if a["effective"]["two_sided"] else "false" for a in assets
            ),
            "disable_depth_test": counter_dict(
                "true" if a["effective"]["disable_depth_test"] else "false"
                for a in assets
            ),
            "use_material_attributes": counter_dict(
                "true" if a["effective"]["use_material_attributes"] else "false"
                for a in assets
            ),
            "opacity_mask_clip": counter_dict(
                str(a["effective"]["opacity_mask_clip"]) for a in assets
            ),
            "blendable_location": counter_dict(
                str(a["effective"]["blendable_location"]) for a in assets
            ),
            "blendable_priority": counter_dict(
                str(a["effective"]["blendable_priority"]) for a in assets
            ),
            "blendable_output_alpha": counter_dict(
                "true" if a["effective"]["blendable_output_alpha"] else "false"
                for a in assets
            ),
            "is_blendable": counter_dict(
                "true" if a["effective"]["is_blendable"] else "false" for a in assets
            ),
        },
        "texture_slot_usage": [
            {"slot": k, "asset_count": v} for k, v in slots.most_common()
        ],
        "parameter_override_usage": {
            "scalar": [{"name": k, "asset_count": v} for k, v in scalar_overrides.most_common()],
            "vector": [{"name": k, "asset_count": v} for k, v in vector_overrides.most_common()],
            "static_switch": [
                {"name": k, "asset_count": v} for k, v in switch_overrides.most_common()
            ],
        },
        "function_usage_by_asset": [
            {"function": k, "asset_count": v} for k, v in function_usage.most_common()
        ],
        "texture_profile": texture_profile,
        "direct_reference_stats": {
            "assets_with_refs": len(assets) - len(zero_ref_assets),
            "assets_zero_refs": len(zero_ref_assets),
            "zero_ref_assets": zero_ref_assets,
        },
        "gnm": spec["gnm"],
        "fidelity": spec["fidelity"],
        "gap_notes": gap_notes,
        "baseline_gnm_status": (
            "NOT executable in committed baseline GNM device: no material shader for this "
            "category (see baseline_gnm); target state/texture/shader mapping is specified below."
        ),
        "evidence": evidence,
        "members": sorted(a["asset_path"] for a in assets),
    }


def build_document():
    raw = load_json_rel(INPUT_PATHS["material_raw"])
    model_inventory = load_json_rel(INPUT_PATHS["model_inventory"])
    semantics = load_json_rel(INPUT_PATHS["texture_semantics"])
    texture_inventory = load_json_rel(INPUT_PATHS["texture_inventory"])
    features = load_json_rel(INPUT_PATHS["features"])
    widget_inventory = load_json_rel(INPUT_PATHS["widget_inventory"])
    flipbook_manifest = load_json_rel(INPUT_PATHS["flipbook_manifest"])

    resolver = TextureResolver(semantics, texture_inventory)
    model = MaterialModel(raw, resolver)
    usage = build_usage_index(model_inventory, widget_inventory, flipbook_manifest, features)

    # ---- classify all 263 game Material/MIC records -----------------------
    game_raw = [m for m in raw["materials"] if m["origin"] == "game"]
    engine_raw = [m for m in raw["materials"] if m["origin"] == "engine"]
    game_assets = [
        build_asset_record(m, model, usage, rules.CATEGORY_SPECS) for m in game_raw
    ]
    order = {cat: i for i, cat in enumerate(rules.CATEGORY_ORDER)}
    game_assets.sort(key=lambda a: (order[a["category"]], a["asset_path"]))

    grouped = collections.defaultdict(list)
    for a in game_assets:
        grouped[a["category"]].append(a)
    unknown_cats = sorted(set(grouped) - set(rules.CATEGORY_ORDER))
    if unknown_cats:
        raise ValueError(f"unexpected categories: {unknown_cats}")
    categories = [
        build_category_record(cat, grouped.get(cat, []), rules.CATEGORY_SPECS[cat], resolver)
        for cat in rules.CATEGORY_ORDER
    ]
    category_by_id = {c["id"]: c for c in categories}

    # ---- material functions / MPCs ----------------------------------------
    game_functions_raw = [
        f for f in raw.get("material_functions", []) if f.get("origin") == "game"
    ]
    engine_functions_raw = [
        f for f in raw.get("material_functions", []) if f.get("origin") == "engine"
    ]
    materials_by_root_function = collections.defaultdict(list)
    for m in [x for x in game_raw if x["type"] == "Material"]:
        for fp in m.get("functions") or []:
            materials_by_root_function[fp].append(
                {"name": m["name"], "asset_path": m["asset_path"]}
            )
    game_functions = []
    for f in sorted(game_functions_raw, key=lambda x: (x["type"], x["name"] or "")):
        used = sorted(
            materials_by_root_function.get(f["asset_path"], []),
            key=lambda x: x["asset_path"],
        )
        game_functions.append(
            {
                "name": f["name"],
                "asset_path": f["asset_path"],
                "package": f["package"],
                "type": f["type"],
                "used_by_material_count": len(used),
                "used_by_materials": used,
                "in_model_inventory": f["type"] == "MaterialFunction",
            }
        )
    model_inv_materials = model_inventory["assets"].get("materials", [])
    model_inv_paths = {m["assetPath"]: m["class"] for m in model_inv_materials}
    material_class_counts = counter_dict(m["class"] for m in model_inv_materials)
    raw_game_interface_paths = {m["asset_path"] for m in game_raw}
    raw_game_function_paths = {f["asset_path"] for f in game_functions_raw}
    raw_game_function_material_paths = {
        f["asset_path"] for f in game_functions_raw if f["type"] == "MaterialFunction"
    }
    layer_functions = [
        {"name": f["name"], "asset_path": f["asset_path"], "type": f["type"]}
        for f in game_functions_raw
        if f["type"] == "MaterialFunctionMaterialLayer"
    ]
    missing_in_raw = sorted(
        p for p in model_inv_paths
        if p not in raw_game_interface_paths and p not in raw_game_function_material_paths
    )
    unmatched_raw_game = sorted(
        (raw_game_interface_paths | raw_game_function_material_paths)
        - set(model_inv_paths)
    )
    extra_functions_not_in_inventory = sorted(
        p for p in raw_game_function_paths if p not in model_inv_paths
    )
    inventory_alignment = {
        "model_inventory_materials_total": len(model_inv_materials),
        "model_inventory_class_counts": material_class_counts,
        "raw_game_material_interfaces": len(game_raw),
        "raw_game_material_functions": len(
            [f for f in game_functions_raw if f["type"] == "MaterialFunction"]
        ),
        "raw_game_material_layers": len(layer_functions),
        "raw_game_functions_total": len(game_functions_raw),
        "matched_model_inventory_entry_for_every_raw_asset": (
            len(missing_in_raw) == 0 and len(unmatched_raw_game) == 0
        ),
        "missing_in_raw": missing_in_raw,
        "unmatched_raw_game": unmatched_raw_game,
        "extra_raw_game_functions_not_in_model_inventory": extra_functions_not_in_inventory,
        "extra_layer_records": layer_functions,
        "explanation": (
            "model_inventory.assets.materials lists 104 Material + 159 MIC + 42 "
            "MaterialFunction = 305. The raw probe additionally contains 2 "
            "MaterialFunctionMaterialLayer exports (ML_SRS_Master, "
            "ML_SRS_Translucent) that are Material-layer graph data, not renderable "
            "materials. Renderable game MaterialInterfaces = 104 + 159 = 263."
        ),
    }

    # ---- overall game material summary ------------------------------------
    overall_summary = summarize_assets(game_assets)

    # ---- engine materials --------------------------------------------------
    engine_by_path = {m["asset_path"]: m for m in engine_raw}
    engine_eff_cache = {}

    def engine_effective(path, stack=()):
        if path in engine_eff_cache:
            return engine_eff_cache[path]
        if path in stack:
            raise ValueError(f"engine MIC parent cycle: {' -> '.join(stack + (path,))}")
        m = engine_by_path.get(path)
        if m is None:
            return None
        if m["type"] == "Material":
            eff = {
                "domain": m.get("domain"),
                "blend": m.get("blend"),
                "shading": m.get("shading"),
                "two_sided": bool(m.get("two_sided")),
                "opacity_mask_clip": m.get("opacity_mask_clip"),
            }
        else:
            parent = m.get("parent")
            base = engine_effective(parent, stack + (path,)) if parent else None
            eff = (
                dict(base)
                if base
                else {
                    "domain": None,
                    "blend": None,
                    "shading": None,
                    "two_sided": False,
                    "opacity_mask_clip": None,
                }
            )
            bpo = m.get("base_property_overrides") or {}
            if bpo.get("blend"):
                eff["blend"] = bpo["blend"]
            if bpo.get("shading"):
                eff["shading"] = bpo["shading"]
            if bpo.get("two_sided") is not None:
                eff["two_sided"] = bool(bpo["two_sided"])
            if bpo.get("opacity_mask_clip") is not None:
                eff["opacity_mask_clip"] = bpo["opacity_mask_clip"]
        engine_eff_cache[path] = eff
        return eff

    engine_records = []
    for idx, m in enumerate(
        sorted(engine_raw, key=lambda x: (x["package"], x["name"] or ""))
    ):
        rec = {
            "name": m["name"],
            "type": m["type"],
            "package": m["package"],
            "asset_path": m["asset_path"],
            "defining_line": m["defining_line"],
            "domain": m.get("domain"),
            "blend": m.get("blend"),
            "shading": m.get("shading"),
            "two_sided": m.get("two_sided"),
            "disable_depth_test": m.get("disable_depth_test"),
            "parent": m.get("parent"),
            "base_property_overrides": m.get("base_property_overrides"),
            "effective": engine_effective(m["asset_path"]),
            "referenced_by_game_package_count": len(
                m.get("referenced_by_game_packages") or []
            ),
            "referenced_by_game_packages": m.get("referenced_by_game_packages") or [],
            "raw_reference_hits_all_packages": m.get("reference_hits", 0),
        }
        engine_records.append(rec)
    engine_pkg_counter = collections.Counter(m["package"] for m in engine_raw)
    duplicate_engine_packages = [
        {
            "package": pkg,
            "count": cnt,
            "exports": [
                m["name"] for m in engine_raw if m["package"] == pkg
            ],
        }
        for pkg, cnt in sorted(engine_pkg_counter.items())
        if cnt > 1
    ]
    engine_direct = [
        {
            "name": r["name"],
            "type": r["type"],
            "asset_path": r["asset_path"],
            "package": r["package"],
            "domain": r["effective"]["domain"] if r["effective"] else r["domain"],
            "blend": r["effective"]["blend"] if r["effective"] else r["blend"],
            "shading": r["effective"]["shading"] if r["effective"] else r["shading"],
            "two_sided": r["effective"]["two_sided"] if r["effective"] else r["two_sided"],
            "opacity_mask_clip": (
                r["effective"]["opacity_mask_clip"]
                if r["effective"]
                else None
            ),
            "parent": r["parent"],
            "base_property_overrides": r["base_property_overrides"],
            "effective": r["effective"],
            "referenced_by_game_package_count": r["referenced_by_game_package_count"],
            "referenced_by_game_packages": r["referenced_by_game_packages"],
            "raw_reference_hits_all_packages": r["raw_reference_hits_all_packages"],
            "gnm_note": (
                "Engine default material referenced by original game packages; maps to the "
                "same GNM category state rules as game materials of equal domain/blend/shading."
            ),
        }
        for r in engine_records
        if r["referenced_by_game_package_count"] > 0
    ]
    engine_summary = {
        "engine_material_interface_export_count": len(engine_raw),
        "unique_engine_packages": len(engine_pkg_counter),
        "by_type": counter_dict(m["type"] for m in engine_raw),
        "duplicate_package_exports": duplicate_engine_packages,
        "directly_referenced_by_game_packages": len(engine_direct),
        "directly_referenced_game_package_refs": sum(
            r["referenced_by_game_package_count"] for r in engine_direct
        ),
        "engine_functions_total": len(engine_functions_raw),
        "engine_function_names": sorted(
            {f["name"] for f in engine_functions_raw if f.get("name")}
        ),
        "engine_mpcs_or_other": "none; raw material_parameter_collections has 3 game MPCs only",
    }

    # ---- unique texture reference table (game materials only) -------------
    tex_table = {}
    for a in game_assets:
        for rec in a["texture_refs"]:
            p = rec["asset_path"]
            if p not in tex_table:
                r = resolver.resolve(p)
                tex_table[p] = {
                    "asset_path": p,
                    "name": short(p),
                    "resolved": r.get("resolved") if r else False,
                    "class": r.get("class") if r else None,
                    "pixel_format": r.get("pixel_format") if r else None,
                    "srgb": r.get("srgb") if r else None,
                    "compression": r.get("compression") if r else None,
                    "lod_group": r.get("lod_group") if r else None,
                    "mip_count": r.get("mip_count") if r else None,
                    "width": r.get("width") if r else None,
                    "height": r.get("height") if r else None,
                    "texture_inventory_status": r.get("status") if r else None,
                    "gnm": r.get("gnm") if r else None,
                    "gnm_linear": r.get("gnm_linear") if r else None,
                    "gnm_srgb": r.get("gnm_srgb") if r else None,
                    "gnm_owner": r.get("gnm_owner") if r else None,
                    "gnm_status": r.get("gnm_status") if r else "unresolved",
                    "reference_occurrences": 0,
                    "source_roles": collections.Counter(),
                    "used_by_materials": set(),
                    "used_by_categories": set(),
                }
            e = tex_table[p]
            e["reference_occurrences"] += 1
            e["source_roles"][rec["source"]] += 1
            e["used_by_materials"].add(a["asset_path"])
            e["used_by_categories"].add(a["category"])
    texture_reference_table = []
    for p in sorted(tex_table):
        e = tex_table[p]
        e["source_roles"] = dict(sorted(e["source_roles"].items()))
        e["used_by_materials"] = sorted(e["used_by_materials"])
        e["used_by_categories"] = sorted(e["used_by_categories"])
        e["used_by_material_count"] = len(e["used_by_materials"])
        e["used_by_category_count"] = len(e["used_by_categories"])
        texture_reference_table.append(e)
    t_summary = {
        "unique_textures": len(texture_reference_table),
        "reference_occurrences": sum(
            e["reference_occurrences"] for e in texture_reference_table
        ),
        "resolved_unique": sum(1 for e in texture_reference_table if e["resolved"]),
        "unresolved_unique": sum(1 for e in texture_reference_table if not e["resolved"]),
        "by_class": counter_dict(e["class"] for e in texture_reference_table),
        "by_pixel_format": counter_dict(
            e["pixel_format"] for e in texture_reference_table
        ),
        "by_srgb": counter_dict(e["srgb"] for e in texture_reference_table),
        "by_compression": counter_dict(e["compression"] for e in texture_reference_table),
        "by_gnm_owner": counter_dict(e["gnm_owner"] for e in texture_reference_table),
        "semantics_srgb_true": sum(
            1 for e in texture_reference_table if e["srgb"] is True
        ),
        "semantics_srgb_false": sum(
            1 for e in texture_reference_table if e["srgb"] is False
        ),
        "semantics_srgb_unknown": sum(
            1 for e in texture_reference_table if e["srgb"] is None
        ),
        "semantics_srgb_unknown_media_textures": sum(
            1 for e in texture_reference_table
            if e["srgb"] is None and e["class"] == "MediaTexture"
        ),
        "semantics_srgb_unknown_non_media": [
            {"asset_path": e["asset_path"], "class": e["class"], "pixel_format": e["pixel_format"]}
            for e in texture_reference_table
            if e["srgb"] is None and e["class"] != "MediaTexture"
        ],
        "mip_counts": counter_dict(
            str(e["mip_count"]) for e in texture_reference_table
        ),
        "note": (
            "Reference occurrences combine Material default TextureValues slots, "
            "ReferencedTextures/ReferencedDefaultTextures, and MIC TextureParameterValues. "
            "Only textures reached by the 263 game Material/MIC assets are in this table."
        ),
    }

    # ---- UI / UMG material reference section ------------------------------
    ui_pkg_map = {}
    for w in widget_inventory.get("widgets", []):
        for r in (w.get("references") or {}).get("materials") or []:
            pkg = r.get("package")
            if not pkg:
                continue
            e = ui_pkg_map.setdefault(
                pkg,
                {
                    "package": pkg,
                    "name": r.get("name") or short(pkg),
                    "declared_class": r.get("class"),
                    "scope": r.get("scope"),
                    "widget_refs": [],
                    "total_widget_occurrences": 0,
                },
            )
            e["widget_refs"].append(
                {
                    "widget": w.get("name"),
                    "widget_package": w.get("package"),
                    "count": r.get("count", 1),
                    "scope": r.get("scope"),
                    "class": r.get("class"),
                }
            )
            e["total_widget_occurrences"] += r.get("count", 1) or 0
    ui_materials = []
    for pkg in sorted(ui_pkg_map):
        e = ui_pkg_map[pkg]
        raw_entry = model.by_path.get(pkg)
        in_game = pkg in model.game_by_path
        if raw_entry:
            e["raw_type"] = raw_entry["type"]
            e["raw_origin"] = raw_entry["origin"]
            e["raw_asset_path"] = raw_entry["asset_path"]
        else:
            e["raw_type"] = None
            e["raw_origin"] = None
        if in_game:
            e["category"] = model.category_of(pkg)[0]
            e["root_material"] = model.category_of(pkg)[1]["name"]
        elif raw_entry and raw_entry["origin"] == "engine":
            e["category"] = "engine_material_referenced_by_ui"
            e["root_material"] = None
        else:
            e["category"] = "unresolved_ui_material"
            e["root_material"] = None
        e["widget_refs"].sort(key=lambda x: (x["widget"] or "", x["widget_package"] or ""))
        e["widget_count"] = len(e["widget_refs"])
        ui_materials.append(e)
    ui_non_widget = []
    for a in widget_inventory.get("non_widget_assets", []):
        if a.get("cooked_class") not in ("Material", "MaterialInstanceConstant"):
            continue
        pkg = a.get("package")
        ui_non_widget.append(
            {
                "name": a.get("name"),
                "package": pkg,
                "cooked_class": a.get("cooked_class"),
                "asset_id": a.get("asset_id"),
                "in_raw_dump": pkg in model.by_path,
                "category": model.category_of(pkg)[0]
                if pkg in model.game_by_path else None,
            }
        )
    ui_external_refs = [
        {
            "name": r.get("name"),
            "package": r.get("package"),
            "class": r.get("class"),
            "kind": r.get("kind"),
            "occurrences": r.get("occurrences"),
            "referenced_by": r.get("referenced_by") or [],
        }
        for r in widget_inventory.get("external_references", [])
        if r.get("kind") == "materials"
    ]
    ui_summary = {
        "material_packages_referenced_by_widgets": len(ui_materials),
        "widget_material_ref_entries": sum(e["widget_count"] for e in ui_materials),
        "widget_reference_occurrences": sum(
            e["total_widget_occurrences"] for e in ui_materials
        ),
        "game_materials_referenced_by_widgets": sum(
            1 for e in ui_materials if e["raw_origin"] == "game"
        ),
        "engine_materials_referenced_by_widgets": sum(
            1 for e in ui_materials if e["raw_origin"] == "engine"
        ),
        "unresolved_ui_materials": sum(
            1 for e in ui_materials if e["raw_origin"] is None
        ),
        "non_widget_ui_material_assets": len(ui_non_widget),
        "external_reference_material_entries": len(ui_external_refs),
        "ui_target": "LDR GNM_FMT_R8G8B8A8_SRGB 2D orthographic pass, alpha blend, bilinear+clamp; no depth",
        "note": (
            "Widget material refs come from widget_inventory.json references.materials; "
            "PTex/SlateUI texture values are widget render-target/batching handles, not "
            "cooked texture assets, and are not expected in the texture table."
        ),
    }

    # ---- media / chroma-key material refs --------------------------------
    media_refs = []
    for a in game_assets:
        for rec in a["texture_refs"]:
            if rec.get("class") == "MediaTexture":
                media_refs.append(
                    {
                        "material": a["name"],
                        "material_asset_path": a["asset_path"],
                        "category": a["category"],
                        "domain": a["effective"]["domain"],
                        "blend": a["effective"]["blend"],
                        "shading": a["effective"]["shading"],
                        "slot_or_source": rec.get("slot") or rec.get("source"),
                        "media_texture": rec["asset_path"],
                        "media_texture_name": rec.get("name"),
                        "gnm": rec.get("gnm"),
                        "gnm_status": rec.get("gnm_status"),
                    }
                )
    media_refs.sort(key=lambda x: (x["material_asset_path"], x["media_texture"]))
    media_textures_referenced = sorted({r["media_texture"] for r in media_refs})
    media_inventory_entries = [
        {
            "asset_path": t.get("asset_path"),
            "asset_class": t.get("asset_class"),
            "status": t.get("status"),
            "width": t.get("width"),
            "height": t.get("height"),
            "source": t.get("source") or t.get("source_container"),
        }
        for t in texture_inventory.get("textures", [])
        if t.get("asset_class") == "MediaTexture"
    ]
    ui_media_inventory = [
        {
            "package": m.get("package"),
            "name": m.get("name"),
            "class": m.get("class"),
            "scope": m.get("scope"),
            "media_player": m.get("media_player"),
            "loop": m.get("loop"),
            "referenced_by": m.get("referenced_by") or [],
        }
        for m in widget_inventory.get("media_inventory", [])
    ]
    media_summary = {
        "game_material_media_ref_occurrences": len(media_refs),
        "unique_material_media_texture_pairs": len(
            {(r["material_asset_path"], r["media_texture"]) for r in media_refs}
        ),
        "game_materials_referencing_media_texture": len(
            {r["material_asset_path"] for r in media_refs}
        ),
        "unique_media_textures_referenced_by_game_materials": len(media_textures_referenced),
        "texture_inventory_media_textures_total": len(media_inventory_entries),
        "ui_media_inventory_entries": len(ui_media_inventory),
        "status": "BLOCKED: MediaTexture assets carry no cooked pixels; requires p60 video decode + per-frame RGBA upload",
        "gnm_target": "dynamic GNM_FMT_R8G8B8A8_UNORM/SRGB texture updated per decoded frame; clamped bilinear sample in dg_ui/chroma-key shader",
    }

    # ---- Texture2DArray refs ----------------------------------------------
    array_refs = []
    for a in game_assets:
        for rec in a["texture_refs"]:
            if rec.get("class") == "Texture2DArray":
                array_refs.append(
                    {
                        "material": a["name"],
                        "material_asset_path": a["asset_path"],
                        "category": a["category"],
                        "domain": a["effective"]["domain"],
                        "slot_or_source": rec.get("slot") or rec.get("source"),
                        "texture_array": rec["asset_path"],
                        "texture_array_name": rec.get("name"),
                        "gnm": rec.get("gnm"),
                        "gnm_status": rec.get("gnm_status"),
                    }
                )
    array_refs.sort(key=lambda x: (x["material_asset_path"], x["texture_array"]))
    sem_entries = semantics.get("entries", {})
    game_arrays = []
    for t in texture_inventory.get("textures", []):
        ap = t.get("asset_path", "")
        if t.get("asset_class") == "Texture2DArray" and ap.startswith("/Game/"):
            sem = sem_entries.get(ap, {})
            mapping = rules.TEXTURE_FORMAT_MAP.get("Texture2DArray", {})
            game_arrays.append(
                {
                    "asset_path": ap,
                    "name": short(ap),
                    "width": t.get("width"),
                    "height": t.get("height"),
                    "slices": t.get("slices"),
                    "mip_count": t.get("mip_count"),
                    "container_format": t.get("container_format"),
                    "decoded_pixel_format": t.get("decoded_pixel_format"),
                    "srgb": sem.get("srgb"),
                    "compression": sem.get("compression"),
                    "status": t.get("status"),
                    "gnm": mapping.get("gnm"),
                    "gnm_status": mapping.get("status"),
                }
            )
    game_arrays.sort(key=lambda x: x["asset_path"])
    t2d_summary = {
        "game_texture2darrays": len(game_arrays),
        "array_reference_occurrences_in_game_materials": len(array_refs),
        "game_materials_referencing_arrays": len(
            {r["material_asset_path"] for r in array_refs}
        ),
        "formats": counter_dict(a["container_format"] for a in game_arrays),
        "status": "BLOCKED: baseline device only creates GNM_TEXTURE_2D; GNM array texture upload + slice index are PENDING p24/p23",
    }

    # ---- post-process stack ------------------------------------------------
    pp_assets = [
        a for a in game_assets
        if a["effective"]["domain"] == "MD_PostProcess"
        or a["category"].startswith("postprocess")
    ]
    blendable_location_assets = [
        {
            "name": a["name"],
            "asset_path": a["asset_path"],
            "category": a["category"],
            "type": a["type"],
            "domain": a["effective"]["domain"],
            "blend": a["effective"]["blend"],
            "blendable_location": a["effective"]["blendable_location"],
            "blendable_priority": a["effective"]["blendable_priority"],
            "blendable_output_alpha": a["effective"]["blendable_output_alpha"],
            "is_blendable": a["effective"]["is_blendable"],
            "direct_game_refs": a["game_refs"]["package_count"],
            "used_by_weighted_blendables": a["usage"][
                "postprocess_weighted_blendable_occurrences"
            ],
        }
        for a in sorted(
            (a for a in game_assets if a["effective"]["blendable_location"]),
            key=lambda x: x["asset_path"],
        )
    ]
    pp_facts = features["facts"].get("postprocess", {})
    postprocess = {
        "summary": {
            "total_postprocess_assets": len(pp_assets),
            "by_category": counter_dict(a["category"] for a in pp_assets),
            "by_type": counter_dict(a["type"] for a in pp_assets),
            "md_postprocess_effective_domain_assets": sum(
                1 for a in game_assets if a["effective"]["domain"] == "MD_PostProcess"
            ),
            "assets_with_blendable_location": len(blendable_location_assets),
            "blendable_location_assets_by_location": counter_dict(
                a["blendable_location"] for a in blendable_location_assets
            ),
            "blendable_output_alpha_true_assets": sum(
                1 for a in pp_assets if a["effective"]["blendable_output_alpha"]
            ),
            "is_blendable_true_assets": sum(
                1 for a in pp_assets if a["effective"]["is_blendable"]
            ),
            "weighted_blendable_entries": len(pp_facts.get("weighted_blendables", {})),
            "post_process_volumes": pp_facts.get("post_process_volume"),
            "post_process_components": pp_facts.get("post_process_component"),
            "with_settings": pp_facts.get("with_settings"),
            "unbound_components": pp_facts.get("unbound"),
            "status": (
                "BLOCKED: no HDR scene colour, depth, custom-depth/stencil or "
                "fullscreen post-process pass in committed baseline GNM device"
            ),
        },
        "weighted_blendables": pp_facts.get("weighted_blendables", {}),
        "pp_dark_blendables": features["facts"].get("materials", {}).get(
            "pp_dark_blendables", []
        ),
        "post_process_volume_facts": {
            "post_process_volume": pp_facts.get("post_process_volume"),
            "post_process_component": pp_facts.get("post_process_component"),
            "with_settings": pp_facts.get("with_settings"),
            "unbound": pp_facts.get("unbound"),
            "override_key_counts": pp_facts.get("override_key_counts", {}),
            "setting_key_counts": pp_facts.get("setting_key_counts", {}),
        },
        "blendable_location_assets": blendable_location_assets,
        "assets": [
            {
                "name": a["name"],
                "asset_path": a["asset_path"],
                "type": a["type"],
                "category": a["category"],
                "blendable_location": a["effective"]["blendable_location"],
                "blendable_priority": a["effective"]["blendable_priority"],
                "blendable_output_alpha": a["effective"]["blendable_output_alpha"],
                "is_blendable": a["effective"]["is_blendable"],
                "direct_game_refs": a["game_refs"]["package_count"],
                "texture_slot_count": len(
                    [t for t in a["texture_refs"] if t["source"] in
                     ("texture_slot_default", "texture_param")]
                ),
                "function_count": a["function_count"],
            }
            for a in sorted(pp_assets, key=lambda x: x["asset_path"])
        ],
    }

    # ---- model-inventory material usage (meshes/sprites/flipbooks) --------
    mesh_slot_total = 0
    mesh_slot_by_kind = collections.Counter()
    mesh_engine_material_slots = collections.Counter()
    mesh_none_slots = 0
    mesh_unique_game_materials = set()
    mesh_unique_engine_materials = set()
    for mesh in model_inventory["assets"].get("staticMeshes", []):
        for s in mesh.get("materials") or []:
            mesh_slot_total += 1
            pkg = s.get("package")
            if not pkg:
                mesh_slot_by_kind["none"] += 1
                mesh_none_slots += 1
            elif pkg in model.game_by_path:
                mesh_slot_by_kind["game_material"] += 1
                mesh_unique_game_materials.add(pkg)
            elif any(r["asset_path"] == pkg for r in engine_records):
                mesh_slot_by_kind["engine_material"] += 1
                mesh_engine_material_slots[pkg] += 1
                mesh_unique_engine_materials.add(pkg)
            else:
                mesh_slot_by_kind["unresolved"] += 1
    sprite_mats = collections.Counter()
    sprite_texture_counts = collections.Counter()
    sprite_texture_info = {}
    for sp in model_inventory["assets"].get("paperSprites", []):
        pkg = sp.get("materialPackage")
        sprite_mats[pkg or "(none)"] += 1
        tp = sp.get("texturePackage")
        if tp:
            sprite_texture_counts[tp] += 1
            if tp not in sprite_texture_info:
                r = resolver.resolve(tp)
                sprite_texture_info[tp] = {
                    "asset_path": tp,
                    "name": short(tp),
                    "class": r.get("class") if r else None,
                    "pixel_format": r.get("pixel_format") if r else None,
                    "srgb": r.get("srgb") if r else None,
                    "width": r.get("width") if r else None,
                    "height": r.get("height") if r else None,
                    "gnm": r.get("gnm") if r else None,
                    "sprite_count": 0,
                }
            sprite_texture_info[tp]["sprite_count"] += 1
    sprite_texture_profile = {
        "unique_sprite_textures": len(sprite_texture_counts),
        "sprite_count": len(model_inventory["assets"].get("paperSprites", [])),
        "by_pixel_format": counter_dict(
            v["pixel_format"] for v in sprite_texture_info.values()
        ),
        "by_srgb": counter_dict(
            str(v["srgb"]) for v in sprite_texture_info.values()
        ),
        "by_gnm": counter_dict(v["gnm"] for v in sprite_texture_info.values()),
        "textures": [
            sprite_texture_info[k]
            for k in sorted(sprite_texture_info)
        ],
    }
    fb_mat_counter = collections.Counter()
    for fb in model_inventory["assets"].get("paperFlipbooks", []):
        pkg = fb.get("defaultMaterialPackage")
        fb_mat_counter[pkg] += 1
    fb_mat_by_pkg = {
        fb.get("defaultMaterialPackage"): fb.get("defaultMaterial")
        for fb in model_inventory["assets"].get("paperFlipbooks", [])
        if fb.get("defaultMaterialPackage")
    }
    model_usage = {
        "static_meshes": len(model_inventory["assets"].get("staticMeshes", [])),
        "mesh_material_slots_total": mesh_slot_total,
        "mesh_material_slots_by_kind": dict(sorted(mesh_slot_by_kind.items())),
        "mesh_material_slots_none": mesh_none_slots,
        "mesh_unique_game_material_assets": len(mesh_unique_game_materials),
        "mesh_unique_engine_material_assets": len(mesh_unique_engine_materials),
        "mesh_engine_material_slots": [
            {"asset_path": k, "slot_count": v}
            for k, v in sorted(mesh_engine_material_slots.items())
        ],
        "paper_sprites_total": len(model_inventory["assets"].get("paperSprites", [])),
        "paper_sprites_by_material": [
            {"material_package": k, "sprite_count": v}
            for k, v in sorted(sprite_mats.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        "paper_sprite_texture_profile": sprite_texture_profile,
        "paper_flipbooks_total": len(model_inventory["assets"].get("paperFlipbooks", [])),
        "paper_flipbooks_by_default_material": [
            {
                "material": fb_mat_by_pkg.get(k),
                "material_package": k,
                "flipbook_count": v,
            }
            for k, v in sorted(
                fb_mat_counter.items(), key=lambda kv: (-kv[1], str(kv[0]))
            )
        ],
    }

    # ---- flipbook material usage ------------------------------------------
    manifest_fb_by_path = {
        fb.get("asset_path"): fb for fb in flipbook_manifest.get("flipbooks", [])
    }
    model_fb_by_path = {
        fb.get("assetPath"): fb
        for fb in model_inventory["assets"].get("paperFlipbooks", [])
    }
    fb_hint_counts = collections.Counter()
    fb_hints_by_default = collections.Counter()
    fb_no_default = []
    fb_srgb_counts = collections.Counter()
    fb_format_counts = collections.Counter()
    for path in sorted(set(manifest_fb_by_path) | set(model_fb_by_path)):
        mfb = model_fb_by_path.get(path, {})
        man = manifest_fb_by_path.get(path, {})
        mat_name = mfb.get("defaultMaterial")
        mat_pkg = mfb.get("defaultMaterialPackage")
        h = man.get("render_hints") or {}
        key = (
            f"alpha_test={int(bool(h.get('alpha_test')))};"
            f"depth_test={int(bool(h.get('depth_test')))};"
            f"overlay={int(bool(h.get('overlay')))}"
        )
        fb_hint_counts[key] += 1
        fb_hints_by_default[(mat_name or "(none)", key)] += 1
        fb_srgb_counts[str(man.get("srgb"))] += 1
        fb_format_counts[str(man.get("pixel_format"))] += 1
        if not mat_pkg:
            fb_no_default.append(
                {
                    "asset_path": path,
                    "name": mfb.get("name") or man.get("asset_name"),
                    "default_material": mat_name,
                    "render_hints": h,
                }
            )
    flipbook_usage = {
        "flipbooks_total": len(flipbook_manifest.get("flipbooks", [])),
        "model_inventory_flipbooks_total": len(
            model_inventory["assets"].get("paperFlipbooks", [])
        ),
        "manifest_summary": flipbook_manifest.get("summary", {}),
        "default_material_usage": model_usage[
            "paper_flipbooks_by_default_material"
        ],
        "render_hints_distribution": dict(sorted(fb_hint_counts.items())),
        "render_hints_by_default_material": [
            {"default_material": k[0], "render_hints": k[1], "count": v}
            for k, v in sorted(fb_hints_by_default.items())
        ],
        "manifest_pixel_format": dict(sorted(fb_format_counts.items())),
        "manifest_srgb": dict(sorted(fb_srgb_counts.items())),
        "flipbooks_without_default_material_count": len(fb_no_default),
        "flipbooks_without_default_material": fb_no_default,
        "sprite_texture_profile": sprite_texture_profile,
        "gnm_mapping": (
            "Flipbook frames are pre-rasterised RGBA8 sRGB atlases in flipbook_manifest "
            "(not cooked UE textures): upload RGBA8_SRGB via p24/p60, UV into the atlas "
            "cell per frame. overlay=1/depth_test=0 -> dg_flipbook overlay permutation "
            "(depth compare ALWAYS, write off, CULL_NONE, alpha blend); alpha_test=1 -> "
            "Masked discard; depth_test=1 -> dg_flipbook translucent depth-tested pass."
        ),
    }

    # ---- gaps / limitations -------------------------------------------------
    gap_records = []
    for full in rules.COMMON_GAPS:
        gid, _, text = full.partition(" ")
        gap_records.append({"id": gid, "text": text.strip(), "full": full})
    limitations = [
        "Cooked material graphs are absent: no HLSL/expression nodes are cooked, so shader math (BRDF, gradients, blur, chroma-key threshold, dissolve) is reconstructed rather than decompiled byte-for-byte.",
        "Raw material dump contains both game and engine packages; 75 engine Material/MIC exports are inventoried separately and excluded from the 263 game renderable count.",
        "One engine package (/Engine/EditorMaterials/Dataflow/DataflowTwoSidedVertexMaterial) exports two Material objects (DataflowTwoSidedVertexMaterial and SculptMaterial); engine exports=75, unique engine package paths=74. It has zero game refs.",
        "40 game Material/MIC assets have zero direct package references in the raw dump (25 M_SRS_Outline01..25, radial/DOF blur/run-skill instances, skill-card, postprocess drunk instances, board eye, warning MICs, calibration). They are still categorized/mapped; runtime activation must be probed.",
        "MediaTextures (8 in inventory, 7 referenced by game materials) contain no cooked pixels; output is blocked on video decode (p60).",
        "Texture2DArray (9 game arrays) cannot be sampled by the baseline GNM device; GNM array upload is PENDING p24.",
        "Console/hardware validation is PENDING for all categories: no PS4 hardware or shader-binary test of these target states was run in this research task.",
        "Engine material property records for MICs whose parent is not in the raw dump have null domain/blend/shading; they are still counted and their game-package references are preserved.",
        "Model inventory 305 'materials' includes 42 MaterialFunctions (not renderable) and raw adds 2 MaterialFunctionMaterialLayer; the renderable material interface count is 263.",
    ]

    # ---- verification invariants -------------------------------------------
    cat_counts_actual = {c["id"]: c["counts"]["total"] for c in categories}
    checks = [
        {
            "name": "raw_material_interfaces_total_338",
            "ok": len(raw["materials"]) == 338,
            "actual": len(raw["materials"]),
            "expected": 338,
        },
        {
            "name": "raw_game_material_interfaces_263",
            "ok": len(game_raw) == 263
            and overall_summary["game_material"] == 104
            and overall_summary["game_mic"] == 159,
            "actual": {
                "game_total": len(game_raw),
                "Material": overall_summary["game_material"],
                "MIC": overall_summary["game_mic"],
            },
            "expected": {"game_total": 263, "Material": 104, "MIC": 159},
        },
        {
            "name": "category_counts_match_expected",
            "ok": cat_counts_actual == rules.EXPECTED_CATEGORY_COUNTS,
            "actual": cat_counts_actual,
            "expected": rules.EXPECTED_CATEGORY_COUNTS,
        },
        {
            "name": "category_counts_sum_263",
            "ok": sum(cat_counts_actual.values()) == 263,
            "actual": sum(cat_counts_actual.values()),
            "expected": 263,
        },
        {
            "name": "all_game_assets_have_gnm_state",
            "ok": all(a.get("gnm") and a.get("category") for a in game_assets),
            "actual": len(game_assets),
            "expected": 263,
        },
        {
            "name": "model_inventory_305_fully_matched",
            "ok": len(model_inv_materials) == 305
            and inventory_alignment["matched_model_inventory_entry_for_every_raw_asset"],
            "actual": {
                "model_inventory": len(model_inv_materials),
                "missing_in_raw": len(missing_in_raw),
                "unmatched_raw_game": len(unmatched_raw_game),
                "extra_layers": len(layer_functions),
            },
            "expected": {
                "model_inventory": 305,
                "missing_in_raw": 0,
                "unmatched_raw_game": 0,
                "extra_layers": 2,
            },
        },
        {
            "name": "engine_material_interface_exports_75",
            "ok": len(engine_raw) == 75 and len(engine_summary["duplicate_package_exports"]) == 1,
            "actual": {
                "engine_exports": len(engine_raw),
                "unique_packages": len(engine_pkg_counter),
                "duplicate_packages": len(engine_summary["duplicate_package_exports"]),
            },
            "expected": {"engine_exports": 75, "unique_packages": 74, "duplicate_packages": 1},
        },
        {
            "name": "engine_materials_directly_referenced_by_game_5",
            "ok": len(engine_direct) == 5,
            "actual": [e["name"] for e in engine_direct],
            "expected": 5,
        },
        {
            "name": "game_material_functions_44_and_layers_2",
            "ok": len(game_functions_raw) == 44
            and len(layer_functions) == 2
            and len(
                [f for f in game_functions_raw if f["type"] == "MaterialFunction"]
            ) == 42,
            "actual": {
                "game_functions_total": len(game_functions_raw),
                "MaterialFunction": len(
                    [f for f in game_functions_raw if f["type"] == "MaterialFunction"]
                ),
                "MaterialLayer": len(layer_functions),
            },
            "expected": 44,
        },
        {
            "name": "texture_references_all_resolved",
            "ok": len(resolver.unresolved) == 0
            and t_summary["unresolved_unique"] == 0
            and t_summary["resolved_unique"] == t_summary["unique_textures"],
            "actual": {
                "unique": t_summary["unique_textures"],
                "unresolved_resolver": len(resolver.unresolved),
                "unresolved_table": t_summary["unresolved_unique"],
            },
            "expected": 0,
        },
        {
            "name": "postprocess_domain_61",
            "ok": len(pp_assets) == 61
            and sum(1 for a in game_assets if a["effective"]["domain"] == "MD_PostProcess") == 61
            and postprocess["summary"]["total_postprocess_assets"] == 61,
            "actual": len(pp_assets),
            "expected": 61,
        },
        {
            "name": "ui_widget_material_packages_12",
            "ok": len(ui_materials) == 12
            and ui_summary["game_materials_referenced_by_widgets"] == 10
            and ui_summary["engine_materials_referenced_by_widgets"] == 2,
            "actual": {
                "packages": len(ui_materials),
                "game": ui_summary["game_materials_referenced_by_widgets"],
                "engine": ui_summary["engine_materials_referenced_by_widgets"],
            },
            "expected": {"packages": 12, "game": 10, "engine": 2},
        },
        {
            "name": "texture_reference_table_nonempty",
            "ok": len(texture_reference_table) > 0
            and t_summary["reference_occurrences"] > 0,
            "actual": {
                "unique": len(texture_reference_table),
                "occurrences": t_summary["reference_occurrences"],
            },
            "expected": "> 0",
        },
        {
            "name": "masked_assets_have_numeric_alpha_threshold",
            "ok": all(
                "opacity < 0.3333" in a["gnm"]["alpha_test"]
                or "opacity < 0.5" in a["gnm"]["alpha_test"]
                for a in game_assets
                if a["effective"]["blend"] == "BLEND_Masked"
            ),
            "actual": sum(
                1 for a in game_assets if a["effective"]["blend"] == "BLEND_Masked"
            ),
            "expected": "every BLEND_Masked asset has explicit discard threshold",
        },
    ]
    all_ok = all(c["ok"] for c in checks)

    # ---- top-level document -------------------------------------------------
    sources = input_manifest()
    unused_functions = [
        f["name"] for f in game_functions if f["used_by_material_count"] == 0
    ]
    categories_summary = {
        c["id"]: {
            "title": c["title"],
            "total": c["counts"]["total"],
            "game_material": c["counts"]["game_material"],
            "game_mic": c["counts"]["game_mic"],
            "fidelity_level": c["fidelity"]["level"],
            "unique_textures": c["texture_profile"]["unique_textures"],
        }
        for c in categories
    }
    document = {
        "schema": SCHEMA,
        "task": TASK,
        "title": "UE5.8 material/shader to PS4 GNM mapping study (Drunken Goddess Reflux)",
        "generator": "tools/rendering/build_material_gnm_map.py",
        "sources": sources,
        "summary": {
            "scope": {
                "original_build": "UE 5.8 shipping Windows build: PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe + cooked IoStore data",
                "renderable_game_material_interfaces": 263,
                "renderable_game_split": {"Material": 104, "MaterialInstanceConstant": 159},
                "model_inventory_materials_305": {
                    "total": 305,
                    "Material": 104,
                    "MaterialInstanceConstant": 159,
                    "MaterialFunction": 42,
                },
                "extra_game_function_layers": 2,
                "engine_material_interface_exports": 75,
                "engine_material_interface_unique_packages": 74,
                "material_parameter_collections": len(
                    raw.get("material_parameter_collections", [])
                ),
                "categories": len(categories),
            },
            "by_category": categories_summary,
            "effective_totals": overall_summary,
            "texture_reference_summary": t_summary,
            "engine_material_summary": {
                "engine_material_interface_export_count": engine_summary[
                    "engine_material_interface_export_count"
                ],
                "unique_engine_packages": engine_summary["unique_engine_packages"],
                "by_type": engine_summary["by_type"],
                "directly_referenced_by_game_packages": engine_summary[
                    "directly_referenced_by_game_packages"
                ],
                "directly_referenced_game_package_refs": engine_summary[
                    "directly_referenced_game_package_refs"
                ],
                "engine_functions_total": engine_summary["engine_functions_total"],
            },
            "ui_summary": ui_summary,
            "media_summary": media_summary,
            "t2darray_summary": t2d_summary,
            "postprocess_summary": postprocess["summary"],
            "material_functions": {
                "game_functions_total": len(game_functions),
                "MaterialFunction": len(
                    [f for f in game_functions if f["type"] == "MaterialFunction"]
                ),
                "MaterialFunctionMaterialLayer": len(layer_functions),
                "unused_by_any_game_material_count": len(unused_functions),
                "unused_by_any_game_material": unused_functions,
            },
            "fidelity_totals": overall_summary["by_fidelity_level"],
            "gaps_count": len(gap_records),
        },
        "baseline_gnm": BASELINE_GNM,
        "gnm_texture_format_map": rules.TEXTURE_FORMAT_MAP,
        "gnm_blend_state_map": rules.BLEND_STATES,
        "categories": categories,
        "materials": game_assets,
        "material_functions": game_functions,
        "material_parameter_collections": raw.get(
            "material_parameter_collections", []
        ),
        "inventory_alignment": inventory_alignment,
        "engine_materials": engine_records,
        "engine_material_summary": engine_summary,
        "engine_materials_directly_referenced_by_game": engine_direct,
        "texture_reference_summary": t_summary,
        "texture_reference_table": texture_reference_table,
        "ui_materials": {
            "summary": ui_summary,
            "widget_material_packages": ui_materials,
            "non_widget_ui_material_assets": ui_non_widget,
            "external_material_references": ui_external_refs,
            "recommended_gnm_mapping": {
                "pass": "2D UI pass after post-process: orthographic pixel-space quads, LDR target",
                "render_target": "GNM_FMT_R8G8B8A8_SRGB (existing baseline RT format)",
                "blend": "per material effective blend: Opaque => no blend; Translucent => SRC_ALPHA/ONE_MINUS_SRC_ALPHA (color), ONE/ONE_MINUS_SRC_ALPHA (alpha); Additive => SRC_ALPHA/ONE; Masked => discard",
                "sampler": "bilinear, clamp; sRGB colour UI textures, linear masks/font data",
                "vertex_layout": "p60/p67 2D vertex ABI 32 bytes (pos, uv, colour); PS user-data0 {GnmTexture,GnmSampler}",
                "shaders": "dg_ui / dg_text (p67 shader bank) - PENDING; baseline dg_2d is prototype only",
                "gap_ids": ["G-01", "G-02", "G-03", "G-04", "G-08"],
            },
        },
        "media_materials": {
            "summary": media_summary,
            "material_refs": media_refs,
            "media_textures_referenced_by_game_materials": media_textures_referenced,
            "texture_inventory_media_textures": media_inventory_entries,
            "widget_media_inventory": ui_media_inventory,
        },
        "t2darray_materials": {
            "summary": t2d_summary,
            "material_refs": array_refs,
            "game_texture2darrays": game_arrays,
        },
        "postprocess": postprocess,
        "model_material_usage": model_usage,
        "flipbook_material_usage": flipbook_usage,
        "gaps": gap_records,
        "limitations": limitations,
        "verification": {
            "all_ok": all_ok,
            "invariants": checks,
            "check_command": "python tools/rendering/build_material_gnm_map.py --check",
            "builder_deterministic": True,
        },
    }
    return document


def serialize(document) -> str:
    return json.dumps(document, indent=1, ensure_ascii=False) + "\n"


def validate_document(document, path_text=None):
    failures = []
    if document.get("schema") != SCHEMA:
        failures.append(f"schema mismatch: {document.get('schema')}")
    for chk in document.get("verification", {}).get("invariants", []):
        if not chk.get("ok"):
            failures.append(f"invariant failed: {chk.get('name')} actual={chk.get('actual')}")
    cats = document.get("categories", [])
    mats = document.get("materials", [])
    if len(cats) != 16:
        failures.append(f"expected 16 categories, got {len(cats)}")
    if sum(c["counts"]["total"] for c in cats) != 263:
        failures.append("category totals do not sum to 263")
    if len(mats) != 263:
        failures.append(f"expected 263 materials, got {len(mats)}")
    seen = set()
    for m in mats:
        if m["asset_path"] in seen:
            failures.append(f"duplicate material {m['asset_path']}")
        seen.add(m["asset_path"])
        if not m.get("category") or not m.get("gnm"):
            failures.append(f"missing category/gnm on {m['asset_path']}")
    if len(document.get("texture_reference_table", [])) != document[
        "texture_reference_summary"
    ]["unique_textures"]:
        failures.append("texture reference table length mismatch")
    if path_text is not None:
        rebuilt = serialize(build_document())
        if rebuilt != path_text:
            failures.append(
                "generated JSON is stale or non-deterministic vs build_document()"
            )
    return failures


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--check",
        action="store_true",
        help="validate existing material_gnm_map.json, hashes, counts and invariants",
    )
    args = ap.parse_args(argv)
    out_path = os.path.join(ROOT, OUT_REL)
    if args.check:
        if not os.path.isfile(out_path):
            print(f"error: output not found: {out_path}", file=sys.stderr)
            return 2
        with open(out_path, "r", encoding="utf-8") as fh:
            text = fh.read()
        try:
            doc = json.loads(text)
        except json.JSONDecodeError as exc:
            print(f"error: invalid JSON: {exc}", file=sys.stderr)
            return 1
        failures = validate_document(doc, path_text=text)
        if failures:
            for f in failures:
                print(f"FAIL: {f}", file=sys.stderr)
            return 1
        print(
            "PASS material_gnm_map.json: schema={} categories={} materials={} "
            "unique_textures={} invariants={}".format(
                doc["schema"],
                len(doc["categories"]),
                len(doc["materials"]),
                doc["texture_reference_summary"]["unique_textures"],
                len(doc["verification"]["invariants"]),
            )
        )
        return 0

    doc = build_document()
    failures = validate_document(doc)
    if failures:
        for f in failures:
            print(f"FAIL: {f}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(serialize(doc))
    print(
        "wrote {}: {} bytes; 16 categories summing {} game Material/MIC; "
        "{} unique textures; {} engine exports; {} game functions; invariants={}".format(
            out_path,
            os.path.getsize(out_path),
            sum(c["counts"]["total"] for c in doc["categories"]),
            doc["texture_reference_summary"]["unique_textures"],
            doc["engine_material_summary"]["engine_material_interface_export_count"],
            len(doc["material_functions"]),
            len(doc["verification"]["invariants"]),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
