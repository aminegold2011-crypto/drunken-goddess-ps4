#!/usr/bin/env python3
"""Build and validate the Drunken Goddess 3D content inventory (task p57).

Outputs ``analysis/models/scene3d_inventory.json``: a deterministic, sorted-key,
compact JSON inventory covering every original static mesh, skeletal/animation
audit, material, referenced texture, flipbook, sprite, cut-in, camera/lighting
asset and all 22 cooked maps (actors, components, resolved world transforms,
meshes/materials/flipbooks/sprites, lights, cameras, post-process and usage).

The builder is stdlib-only. Raw cook-package facts come from a JSONL dump of the
shipping packages (``--raw-dump``, produced by tools/rendering/run_dump.ps1 +
ProbeE09.dll; never committed because it is derived from original game data).
Committed inventories/manifests are read from the repository and their sha256 is
recorded in the output provenance block. Converted payloads are checked against
the models cache (GLB / material JSON / flipbook WebP).

Examples (run from the repository root):
  python tools/rendering/build_scene3d_inventory.py --build \
      --raw-dump C:/dgps4-cache/tools/render_pipeline/render_dump_all.jsonl \
      --models-cache C:/dgps4-cache/analysis/models
  python tools/rendering/build_scene3d_inventory.py --validate \
      --raw-dump C:/dgps4-cache/tools/render_pipeline/render_dump_all.jsonl \
      --models-cache C:/dgps4-cache/analysis/models
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import re
import struct
import sys
import tempfile
from pathlib import Path

SCHEMA = "dgps4.scene3d_inventory.v1"
GENERATOR = "tools/rendering/build_scene3d_inventory.py"
GENERATOR_VERSION = "1.0.0"

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "analysis" / "models" / "scene3d_inventory.json"
DEFAULT_RAW_DUMP = Path(os.environ.get("DGPS4_RAW_DUMP", r"C:\dgps4-cache\tools\render_pipeline\render_dump_all.jsonl"))
DEFAULT_MODELS_CACHE = Path(os.environ.get("DGPS4_MODELS_CACHE", r"C:\dgps4-cache\analysis\models"))
DEFAULT_FLIPBOOKS_CACHE = Path(os.environ.get("DGPS4_FLIPBOOKS_CACHE", r"C:\dgps4-cache\analysis\flipbooks"))
DEFAULT_TEXTURES_CACHE = Path(os.environ.get("DGPS4_TEXTURES_CACHE", r"C:\dgps4-cache\analysis\textures"))
DEFAULT_VIDEO_CACHE = Path(os.environ.get("DGPS4_VIDEO_CACHE", r"C:\dgps4-cache\analysis\video"))
def _default_p79_map() -> Path:
    env = os.environ.get("DGPS4_P79_MAP")
    if env:
        return Path(env)
    repo_file = REPO_ROOT / "analysis" / "rendering" / "material_gnm_map.json"
    if repo_file.is_file():
        return repo_file
    return Path(r"C:\dgps4-cache\tools\p57\material_gnm_map.json")


DEFAULT_P79_MAP = _default_p79_map()

SOURCE_FILES = [
    "analysis/models/model_inventory.json",
    "analysis/flipbooks/flipbook_manifest.json",
    "analysis/flipbooks/flipbook_fragment.json",
    "analysis/textures/texture_inventory.json",
    "analysis/textures/texture_fragment.json",
    "analysis/video/video_inventory.json",
    "analysis/gameplay/fam_animations.json",
    "analysis/rendering/features.json",
    "analysis/rendering/render_sources.json",
    "analysis/bundle/manifest.json",
    "data/gameplay/level_looks.json",
    "data/gameplay/chobi_assets.json",
    "data/gameplay/fam_mouth_table.json",
]

REF_RE = re.compile(r"^([A-Za-z0-9_]+)'(.+)'$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def shrink_for_output(obj):
    """Deterministic output compaction: omit dict keys whose value is null/empty
    (list positions are preserved so slot-indexed arrays stay aligned) and emit
    integral floats as integers. Shrinks the committed JSON below the 5 MiB
    repository file limit without dropping any non-null fact."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            v2 = shrink_for_output(v)
            if v2 is None:
                continue
            if isinstance(v2, (dict, list)) and len(v2) == 0:
                continue
            out[k] = v2
        return out
    if isinstance(obj, list):
        return [shrink_for_output(x) for x in obj]
    if isinstance(obj, float):
        if obj.is_integer() and abs(obj) < 1e15:
            return int(obj)
        return obj
    return obj


def dump_compact(obj) -> str:
    return json.dumps(shrink_for_output(obj), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (dump_compact(obj) + "\n").encode("utf-8")
    with open(path, "wb") as f:
        f.write(data)


def sorted_counts(seq) -> dict:
    c = collections.Counter(seq)
    return {k: c[k] for k in sorted(c)}


def parse_ref(obj):
    """Return (class_name, inner) for a UE ObjectName reference string."""
    if not isinstance(obj, str):
        return None, None
    m = REF_RE.match(obj)
    if m:
        return m.group(1), m.group(2)
    return None, obj


def ref_info(ref, default_path=None):
    """Return {'ref_name','class','path'} for a {ObjectName,ObjectPath} reference."""
    if not isinstance(ref, dict):
        return None
    on = ref.get("ObjectName")
    if not isinstance(on, str):
        return None
    cls, inner = parse_ref(on)
    path = ref.get("ObjectPath", default_path)
    return {"class": cls, "name": inner, "ref": on, "path": path}


def ref_asset_path(ref):
    """Resolve a {ObjectName,ObjectPath} asset reference to a package asset path."""
    if not isinstance(ref, dict):
        return None
    path = ref.get("ObjectPath")
    if isinstance(path, str) and path.startswith("/"):
        base, _, tail = path.rpartition(".")
        if base and tail.isdigit():
            return base
        return path.split(".", 1)[0]
    on = ref.get("ObjectName")
    cls, inner = parse_ref(on)
    return inner


def normalize_refs(value, drop_path=False):
    """Convert ObjectName/ObjectPath dicts to compact refs; recursively copy."""
    if isinstance(value, dict):
        if "ObjectName" in value and set(value.keys()) <= {"ObjectName", "ObjectPath"}:
            cls, inner = parse_ref(value.get("ObjectName"))
            out = {"ref": inner if inner is not None else value.get("ObjectName")}
            if cls:
                out["type"] = cls
            if not drop_path and value.get("ObjectPath"):
                out["path"] = value.get("ObjectPath")
            return out
        return {k: normalize_refs(v, drop_path) for k, v in value.items()}
    if isinstance(value, list):
        return [normalize_refs(v, drop_path) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def iter_refs(value):
    """Yield every {ObjectName,ObjectPath} reference dict found recursively."""
    if isinstance(value, dict):
        if "ObjectName" in value and isinstance(value.get("ObjectName"), str):
            yield value
            return
        for v in value.values():
            yield from iter_refs(v)
    elif isinstance(value, list):
        for v in value:
            yield from iter_refs(v)


def deep_merge(base, override):
    if isinstance(base, dict) and isinstance(override, dict):
        out = dict(base)
        for k, v in override.items():
            if k in out and isinstance(out[k], dict) and isinstance(v, dict):
                out[k] = deep_merge(out[k], v)
            else:
                out[k] = v
        return out
    if override is not None:
        return override
    return base


def package_name_from_path(raw_path: str) -> str:
    p = raw_path
    if "Content/" in p:
        p = p.split("Content/", 1)[1]
    p = p.rsplit(".", 1)[0]
    return p


def derive_package_asset_path(raw_path: str) -> str:
    """Map a cooked-package path from the dump to its UE package asset path."""
    rel = package_name_from_path(raw_path)
    if raw_path.startswith("PUKEY_GODDESS_SHOT_TRICK/Content/"):
        return "/Game/" + rel
    if raw_path.startswith("Engine/Content/"):
        return "/Engine/" + rel
    return "/" + rel


def is_game_package(path: str) -> bool:
    return "PUKEY_GODDESS_SHOT_TRICK/Content/" in path or path.startswith("/Game/")


class RawDump:
    def __init__(self, path: Path):
        self.path = path
        self.packages = []
        self.by_path = {}
        self.game_packages = []
        self.engine_packages = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                o = json.loads(line)
                o["_by_n"] = {e["n"]: e for e in o.get("exports", [])}
                o["_is_game"] = is_game_package(o["path"])
                self.packages.append(o)
                self.by_path[o["path"]] = o
                (self.game_packages if o["_is_game"] else self.engine_packages).append(o)
        self.package_asset_path = {}
        self.by_asset_path = {}
        self.raw_export_by_key = {}
        for o in self.packages:
            pp = None
            for e in o.get("exports", []):
                d = e.get("data") or {}
                if d.get("Package"):
                    pp = d["Package"]
                    break
            if pp is None:
                pp = derive_package_asset_path(o["path"])
            self.package_asset_path[o["path"]] = pp
            self.by_asset_path.setdefault(pp, o)
        self.game_exports_by_class = collections.defaultdict(list)
        self.engine_exports_by_class = collections.defaultdict(list)
        for o in self.packages:
            bucket = self.game_exports_by_class if o["_is_game"] else self.engine_exports_by_class
            for e in o.get("exports", []):
                bucket[e["t"]].append((o, e))
        self.game_class_counts = {k: len(v) for k, v in self.game_exports_by_class.items()}
        self.engine_class_counts = {k: len(v) for k, v in self.engine_exports_by_class.items()}

    def package_for_ref_path(self, object_path):
        if not isinstance(object_path, str):
            return None
        base, _, tail = object_path.rpartition(".")
        if base and tail.isdigit():
            return self.by_asset_path.get(base)
        return self.by_asset_path.get(object_path)

    def find_export(self, package, inner_name: str, types=None):
        for e in package.get("exports", []):
            d = e.get("data") or {}
            if d.get("Name") == inner_name and (types is None or e["t"] in types):
                return e
        return None


# ---------------------------------------------------------------------------
# GLB audit
# ---------------------------------------------------------------------------

COMPONENT_TYPES = {5120: ("int8", 1), 5121: ("uint8", 1), 5122: ("int16", 2), 5123: ("uint16", 2), 5125: ("uint32", 4), 5126: ("float32", 4)}
TYPE_COUNTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def audit_glb(path: Path) -> dict:
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"not glTF 2.0 binary: {path}")
    off = 12
    json_chunk = None
    bin_len = 0
    while off + 8 <= len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        payload = data[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A:
            json_chunk = json.loads(payload.decode("utf-8"))
        elif ctype == 0x004E4942:
            bin_len = clen
        off += 8 + clen
    if json_chunk is None:
        raise ValueError(f"missing GLB JSON chunk: {path}")
    j = json_chunk
    accessors = j.get("accessors", [])
    prims = []
    vertex_total = 0
    index_total = 0
    attr_sets = set()
    index_types = set()
    index_type_bytes = {}
    prim_material_count = 0
    for mesh in j.get("meshes", []):
        for p in mesh.get("primitives", []):
            attrs = p.get("attributes", {})
            attr_sets.update(attrs.keys())
            pos_idx = attrs.get("POSITION")
            pos_count = accessors[pos_idx].get("count", 0) if isinstance(pos_idx, int) and pos_idx < len(accessors) else 0
            idx_idx = p.get("indices")
            idx_count = accessors[idx_idx].get("count", 0) if isinstance(idx_idx, int) and idx_idx < len(accessors) else 0
            idx_type = None
            if isinstance(idx_idx, int) and idx_idx < len(accessors):
                ct = accessors[idx_idx].get("componentType")
                idx_type, idx_bytes = COMPONENT_TYPES.get(ct, (str(ct), 0))
                index_types.add(idx_type)
                index_type_bytes[idx_type] = idx_bytes
            if "material" in p:
                prim_material_count += 1
            vertex_total += pos_count
            index_total += idx_count
            prims.append({"position_count": pos_count, "index_count": idx_count, "index_type": idx_type, "attributes": sorted(attrs.keys()), "material": p.get("material")})
    return {
        "gltf_version": j.get("asset", {}).get("version"),
        "generator": j.get("asset", {}).get("generator"),
        "scenes": len(j.get("scenes", [])),
        "nodes": len(j.get("nodes", [])),
        "meshes": len(j.get("meshes", [])),
        "primitives": len(prims),
        "materials": len(j.get("materials", [])),
        "material_names": [m.get("name") for m in j.get("materials", [])],
        "textures": len(j.get("textures", [])),
        "images": len(j.get("images", [])),
        "skins": len(j.get("skins", [])),
        "animations": len(j.get("animations", [])),
        "extensions_used": j.get("extensionsUsed", []),
        "extensions_required": j.get("extensionsRequired", []),
        "vertices": vertex_total,
        "indices": index_total,
        "triangles": index_total // 3,
        "primitive_material_slots": prim_material_count,
        "attribute_sets": sorted(attr_sets),
        "index_types": sorted(index_types),
        "index_element_bytes": {k: index_type_bytes[k] for k in sorted(index_type_bytes)},
        "primitive_details": prims,
        "bin_bytes": bin_len,
    }


def aggregate_glb_audit(meshes: list) -> dict:
    prims = sum(m["glb"]["primitives"] for m in meshes) if meshes and "glb" in meshes[0] else 0
    glbs = [m["glb"] for m in meshes if m.get("glb")]
    if not glbs:
        return {}
    attr_counter = collections.Counter()
    for g in glbs:
        for a in g["attribute_sets"]:
            attr_counter[a] += 1
    return {
        "gltf_version": sorted({g["gltf_version"] for g in glbs}),
        "generators": sorted({g["generator"] for g in glbs}),
        "glb_files": len(glbs),
        "glb_bytes": sum(m["conversion"]["bytes"] for m in meshes if m.get("conversion", {}).get("bytes")),
        "meshes": sum(g["meshes"] for g in glbs),
        "nodes": sum(g["nodes"] for g in glbs),
        "scenes": sum(g["scenes"] for g in glbs),
        "primitives": prims,
        "vertices": sum(g["vertices"] for g in glbs),
        "indices": sum(g["indices"] for g in glbs),
        "triangles": sum(g["triangles"] for g in glbs),
        "materials": sum(g["materials"] for g in glbs),
        "textures": sum(g["textures"] for g in glbs),
        "images": sum(g["images"] for g in glbs),
        "primitive_material_slots": sum(g["primitive_material_slots"] for g in glbs),
        "skins": sum(g["skins"] for g in glbs),
        "animations": sum(g["animations"] for g in glbs),
        "attribute_presence": {k: attr_counter[k] for k in sorted(attr_counter)},
        "index_types": sorted({t for g in glbs for t in g["index_types"]}),
        "extensions_used": sorted({x for g in glbs for x in g["extensions_used"]}),
        "extensions_required": sorted({x for g in glbs for x in g["extensions_required"]}),
        "mesh_counts": {"one_mesh": sum(1 for g in glbs if g["meshes"] == 1), "other": sum(1 for g in glbs if g["meshes"] != 1)},
        "skin_animation_free_meshes": sum(1 for g in glbs if g["skins"] == 0 and g["animations"] == 0),
    }


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def short_enum(v):
    if isinstance(v, str) and "::" in v:
        return v.rsplit("::", 1)[1]
    return v


def clean_props(value):
    if isinstance(value, dict):
        if "ObjectName" in value and set(value.keys()) <= {"ObjectName", "ObjectPath"}:
            ri = ref_info(value)
            return {"ref": ri["name"], "type": ri["class"]} if ri else None
        return {k: clean_props(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean_props(v) for v in value]
    if isinstance(value, str):
        return short_enum(value)
    return value


def param_entries(raw_list):
    out = []
    for ent in raw_list or []:
        if not isinstance(ent, dict):
            continue
        pi = ent.get("ParameterInfo") or {}
        name = pi.get("Name") if isinstance(pi, dict) else None
        pv = ent.get("ParameterValue")
        out.append({"name": name, "association": short_enum(pi.get("Association")) if isinstance(pi, dict) else None,
                    "index": pi.get("Index") if isinstance(pi, dict) else None, "value": clean_props(pv)})
    return out


def texture_ref_record(ref):
    ri = ref_info(ref)
    if not ri:
        return None
    ap = ref_asset_path(ref)
    return {"name": ri["name"], "class": ri["class"], "asset_path": ap, "raw_path": ri["path"]}


def raw_texture_params(props):
    out = []
    for ent in props.get("TextureParameterValues") or []:
        if not isinstance(ent, dict):
            continue
        pi = ent.get("ParameterInfo") or {}
        tr = texture_ref_record(ent.get("ParameterValue"))
        if tr:
            out.append({"parameter": pi.get("Name"), "texture": tr["name"], "class": tr["class"], "asset_path": tr["asset_path"]})
    return out


def raw_scalar_params(props):
    out = {}
    for ent in props.get("ScalarParameterValues") or []:
        if isinstance(ent, dict):
            pi = ent.get("ParameterInfo") or {}
            if pi.get("Name") is not None:
                out[pi["Name"]] = ent.get("ParameterValue")
    return out


def raw_vector_params(props):
    out = {}
    for ent in props.get("VectorParameterValues") or []:
        if isinstance(ent, dict):
            pi = ent.get("ParameterInfo") or {}
            if pi.get("Name") is not None:
                out[pi["Name"]] = clean_props(ent.get("ParameterValue"))
    return out


def raw_switch_params(props):
    out = {}
    rt = props.get("StaticParametersRuntime")
    if isinstance(rt, dict):
        for ent in rt.get("StaticSwitchParameters") or []:
            if isinstance(ent, dict):
                pi = ent.get("ParameterInfo") or {}
                if pi.get("Name") is not None:
                    out[pi["Name"]] = ent.get("Value")
    return out


def bool_props(props):
    return {k: v for k, v in props.items() if isinstance(v, bool)}


def build_materials(raw: RawDump, model_inventory: dict, level_looks: dict, p79_map=None):
    p79_by_ap = {}
    p79_by_name = {}
    p79_fn_by_ap = {}
    p79_fn_by_name = {}
    if p79_map:
        for ent in p79_map.get("materials") or []:
            if ent.get("asset_path"):
                p79_by_ap[ent["asset_path"]] = ent
            if ent.get("name"):
                p79_by_name[ent["name"]] = ent
        for ent in p79_map.get("material_functions") or []:
            if ent.get("asset_path"):
                p79_fn_by_ap[ent["asset_path"]] = ent
            if ent.get("name"):
                p79_fn_by_name[ent["name"]] = ent
    # index every raw Material / MIC export (game + engine) by unique name
    raw_mats = collections.defaultdict(list)
    for o in raw.packages:
        for e in o.get("exports", []):
            if e["t"] in ("Material", "MaterialInstanceConstant"):
                d = e.get("data") or {}
                raw_mats[d.get("Name")].append((o, e))
    raw_mat_single = {}
    for name, items in raw_mats.items():
        # prefer game export for duplicate engine/plugin names
        items_sorted = sorted(items, key=lambda oe: (not oe[0]["_is_game"], oe[0]["path"], oe[1]["n"]))
        raw_mat_single[name] = items_sorted[0]

    def raw_props(entry):
        return ((entry[1].get("data") or {}).get("Properties") or {}) if entry else {}

    def resolve_material_meta(name, seen=None):
        """Walk raw Material/MIC parent chain, root -> leaf. Returns (chain, errors)."""
        seen = seen or set()
        if name in seen or len(seen) > 16:
            return [], [f"cycle_or_depth:{name}"]
        seen = seen | {name}
        if name not in raw_mat_single:
            return [], [f"parent_not_in_raw_dump:{name}"]
        o, e = raw_mat_single[name]
        pr = (e.get("data") or {}).get("Properties") or {}
        if e["t"] == "Material":
            return [(name, "Material", o, e, pr)], []
        par = texture_ref_record(pr.get("Parent"))
        if not par:
            return [(name, "MaterialInstanceConstant", o, e, pr)], [f"mic_without_parent:{name}"]
        chain, errs = resolve_material_meta(par["name"], seen)
        return chain + [(name, "MaterialInstanceConstant", o, e, pr)], errs

    def effective_hint(chain):
        blend, shading, domain, two_sided, clip = "BLEND_Opaque", "MSM_DefaultLit", "MD_Surface", False, None
        source = {"blend": "ue_class_default", "shading": "ue_class_default", "domain": "ue_class_default", "two_sided": "ue_class_default"}
        if not chain:
            return {"blend_mode": blend, "shading_model": shading, "material_domain": domain, "two_sided": two_sided,
                    "opacity_mask_clip_value": clip, "sources": source, "override_layers": []}
        root_pr = chain[0][4]
        # Material base properties
        for key, field in (("BlendMode", "blend"), ("ShadingModel", "shading"), ("MaterialDomain", "domain"), ("TwoSided", "two_sided")):
            if key in root_pr:
                val = short_enum(root_pr[key])
                if field == "blend":
                    blend = val
                elif field == "shading":
                    shading = val
                elif field == "domain":
                    domain = val
                else:
                    two_sided = bool(val)
                source[field] = f"{chain[0][0]}:serialized"
        if "OpacityMaskClipValue" in root_pr:
            clip = root_pr["OpacityMaskClipValue"]
        layers = []
        for mname, mtype, o, e, pr in chain[1:]:
            bpo = pr.get("BasePropertyOverrides") or {}
            layer = {"mic": mname}
            if isinstance(bpo, dict):
                if "BlendMode" in bpo and bpo["BlendMode"] is not None:
                    blend = short_enum(bpo["BlendMode"]); source["blend"] = f"{mname}:BasePropertyOverrides"; layer["blend_mode"] = blend
                if "ShadingModel" in bpo and bpo["ShadingModel"] is not None:
                    shading = short_enum(bpo["ShadingModel"]); source["shading"] = f"{mname}:BasePropertyOverrides"; layer["shading_model"] = shading
                if "TwoSided" in bpo:
                    two_sided = bool(bpo["TwoSided"]); source["two_sided"] = f"{mname}:BasePropertyOverrides"; layer["two_sided"] = two_sided
                if "OpacityMaskClipValue" in bpo:
                    clip = bpo["OpacityMaskClipValue"]; layer["opacity_mask_clip_value"] = clip
            if layer:
                layers.append(layer)
        return {"blend_mode": blend, "shading_model": shading, "material_domain": domain, "two_sided": two_sided,
                "opacity_mask_clip_value": clip, "sources": source, "override_layers": layers}

    materials = []
    texture_ref_events = collections.defaultdict(list)
    unresolved_parents = []
    missing_raw_exports = []
    # index model_inventory by (name,class)
    for item in model_inventory["assets"]["materials"]:
        name = item["name"]
        cls = item["class"]
        conv = dict(item.get("conversion") or {})
        rec = {
            "name": name, "asset_path": item.get("assetPath"), "path": item.get("path"), "class": cls,
            "conversion": {"status": conv.get("status"), "format": conv.get("format"), "output": conv.get("output"),
                           "bytes": conv.get("bytes"), "sha256": conv.get("sha256"), "error": conv.get("error")},
        }
        if cls == "MaterialFunction":
            raw_entry = next(((o, e) for o, e in raw.game_exports_by_class.get("MaterialFunction", []) if (e.get("data") or {}).get("Name") == name), None)
            pr = ((raw_entry[1].get("data") or {}).get("Properties") or {}) if raw_entry else {}
            rec["shader_function"] = {"state_id": pr.get("StateId"), "serialized_properties": sorted(pr.keys()),
                                      "note": "MaterialFunction has no cooked parameter JSON; conversion is not_applicable (graph logic not extracted)"}
            pfn = p79_fn_by_ap.get(rec.get("asset_path")) or p79_fn_by_name.get(name)
            if pfn:
                rec["p79"] = {
                    "used_by_material_count": pfn.get("used_by_material_count"),
                    "used_by_materials": sorted({x.get("name") for x in (pfn.get("used_by_materials") or []) if isinstance(x, dict) and x.get("name")}),
                }
            materials.append(rec)
            continue
        raw_entry = raw_mat_single.get(name)
        if not raw_entry or raw_entry[1]["t"] != cls:
            missing_raw_exports.append(name)
            raw_entry = raw_mat_single.get(name)
        pr = raw_props(raw_entry)
        params = item.get("params") or {}
        chain, errs = resolve_material_meta(name)
        for er in errs:
            if er.startswith("parent_not_in") or er.startswith("cycle"):
                unresolved_parents.append(er)
        hint = effective_hint(chain)
        # serialized property subset (noise / duplicate streaming arrays removed)
        serialized = {k: clean_props(v) for k, v in pr.items() if k not in ("TextureStreamingData", "ReferencedDefaultTextures", "TextureParameterValues", "ScalarParameterValues", "VectorParameterValues", "Parent", "BasePropertyOverrides")}
        if "StateId" in pr:
            serialized["StateId"] = pr["StateId"]
        rec["serialized"] = serialized
        rec["bool_flags"] = bool_props(pr)
        rec["referenced_default_textures"] = [texture_ref_record(r) for r in (pr.get("ReferencedDefaultTextures") or []) if isinstance(r, dict)]
        for tr in rec["referenced_default_textures"]:
            if tr:
                texture_ref_events[tr["name"]].append({"role": "material_referenced_default", "material": name, "asset_path": tr["asset_path"], "class": tr["class"]})
        own_tex = raw_texture_params(pr)
        if own_tex:
            rec["own_texture_parameters"] = own_tex
        own_scalar = raw_scalar_params(pr)
        if own_scalar:
            rec["own_scalar_parameters"] = {k: own_scalar[k] for k in sorted(own_scalar)}
        own_vec = raw_vector_params(pr)
        if own_vec:
            rec["own_vector_parameters"] = {k: own_vec[k] for k in sorted(own_vec)}
        own_sw = raw_switch_params(pr)
        if own_sw:
            rec["own_switch_parameters"] = {k: own_sw[k] for k in sorted(own_sw)}
        if params:
            rec["e05_params"] = {
                "texture_parameters": sorted((params.get("Textures") or {}).keys()),
                "scalars": {k: params.get("Scalars", {})[k] for k in sorted(params.get("Scalars", {}))},
                "colors": {k: params.get("Colors", {})[k] for k in sorted(params.get("Colors", {}))},
                "switches": {k: params.get("Switches", {})[k] for k in sorted(params.get("Switches", {}))},
                "flags": {k: params.get(k) for k in ("HasTopDiffuse", "HasTopNormals", "HasTopSpecularMasks", "HasTopEmissive", "IsTranslucent", "IsNull")},
                "note": "e05 params.Textures keys include both parameter names and referenced texture names; ShadingModel=0 in e05 is a parser artifact, raw serialized/effective hints are authoritative",
            }
        if cls == "MaterialInstanceConstant":
            par = texture_ref_record(pr.get("Parent"))
            rec["parent"] = par
            rec["parent_chain"] = [x[0] for x in chain]
            rec["root_material"] = chain[0][0] if chain else None
            bpo = pr.get("BasePropertyOverrides") or {}
            rec["base_property_overrides"] = clean_props(bpo) if isinstance(bpo, dict) else {}
            # effective params along chain (root material params from e05 not merged into texture map because e05 mixes keys)
            eff_tex = {}
            eff_scalar, eff_vec, eff_switch = {}, {}, {}
            for cm_name, cm_type, co, ce, cpr in chain:
                if cm_type == "MaterialInstanceConstant":
                    for tp in raw_texture_params(cpr):
                        eff_tex[tp["parameter"]] = {"texture": tp["texture"], "class": tp["class"], "asset_path": tp["asset_path"]}
                    eff_scalar.update(raw_scalar_params(cpr))
                    eff_vec.update(raw_vector_params(cpr))
                    eff_switch.update(raw_switch_params(cpr))
            rec["effective_texture_parameters"] = {k: eff_tex[k] for k in sorted(eff_tex)}
            rec["effective_scalar_parameters"] = {k: eff_scalar[k] for k in sorted(eff_scalar)}
            rec["effective_vector_parameters"] = {k: eff_vec[k] for k in sorted(eff_vec)}
            rec["effective_switch_parameters"] = {k: eff_switch[k] for k in sorted(eff_switch)}
            for pname, t in sorted(eff_tex.items()):
                texture_ref_events[t["texture"]].append({"role": "mic_texture_parameter", "material": name, "parameter": pname, "asset_path": t["asset_path"], "class": t["class"]})
        else:
            # root Material: e05 texture references are the recovered parameter set
            e05_tex = {}
            for pname, ref in sorted((params.get("Textures") or {}).items()):
                tr = texture_ref_record(ref)
                if tr:
                    e05_tex[pname] = {"texture": tr["name"], "class": tr["class"], "asset_path": tr["asset_path"]}
                    texture_ref_events[tr["name"]].append({"role": "material_texture_parameter", "material": name, "parameter": pname, "asset_path": tr["asset_path"], "class": tr["class"]})
            rec["texture_parameters"] = e05_tex
            for t in own_tex:
                texture_ref_events[t["texture"]].append({"role": "material_texture_parameter", "material": name, "parameter": t["parameter"], "asset_path": t["asset_path"], "class": t["class"]})
        rec["shader_hint"] = hint
        rec["raw_package"] = raw.package_asset_path.get(raw_entry[0]["path"]) if raw_entry else None
        p79_ent = p79_by_ap.get(rec.get("asset_path")) or p79_by_name.get(name)
        if p79_ent:
            peff = p79_ent.get("effective") or {}
            root = p79_ent.get("root_material")
            root_name = root.get("name") if isinstance(root, dict) else root
            fn_names = sorted({f.get("name") for f in (p79_ent.get("functions") or []) if isinstance(f, dict) and f.get("name")})
            rec["p79"] = {
                "category": p79_ent.get("category"),
                "fidelity_level": p79_ent.get("fidelity_level"),
                "type": p79_ent.get("type"),
                "root_material": root_name,
                "function_count": p79_ent.get("function_count"),
                "function_names": fn_names,
                "unique_texture_count": p79_ent.get("unique_texture_count"),
                "p79_texture_ref_occurrences": len(p79_ent.get("texture_refs") or []),
                "gnm": p79_ent.get("gnm") or {},
                "effective_extra": {k: peff.get(k) for k in (
                    "opacity_mask_clip", "translucency_pass", "translucency_lighting_mode", "blendable_location",
                    "blendable_priority", "blendable_output_alpha", "is_blendable", "disable_depth_test",
                    "use_material_attributes", "allow_translucent_custom_depth_writes", "use_translucency_vertex_fog",
                    "can_masked_be_assumed_opaque",
                ) if k in peff},
            }
            for tr in p79_ent.get("texture_refs") or []:
                if not isinstance(tr, dict):
                    continue
                tname = tr.get("name") or ((tr.get("asset_path") or "").rsplit("/", 1)[-1] or None)
                if not tname:
                    continue
                texture_ref_events[tname].append({
                    "role": "p79_texture_ref", "material": name, "source": tr.get("source"),
                    "slot": tr.get("slot"), "asset_path": tr.get("asset_path"), "class": tr.get("class"),
                })
        materials.append(rec)

    materials.sort(key=lambda x: (x["class"], x["name"], x["asset_path"] or ""))
    summary = {
        "total": len(materials),
        "by_class": sorted_counts(m["class"] for m in materials),
        "by_effective_blend_mode": sorted_counts(m.get("shader_hint", {}).get("blend_mode") for m in materials if m["class"] != "MaterialFunction"),
        "by_effective_shading_model": sorted_counts(m.get("shader_hint", {}).get("shading_model") for m in materials if m["class"] != "MaterialFunction"),
        "by_effective_material_domain": sorted_counts(m.get("shader_hint", {}).get("material_domain") for m in materials if m["class"] != "MaterialFunction"),
        "two_sided_effective": sum(1 for m in materials if m.get("shader_hint", {}).get("two_sided")),
        "converted_payloads": sum(1 for m in materials if m["conversion"]["status"] == "converted"),
        "not_applicable": sum(1 for m in materials if m["conversion"]["status"] == "not_applicable"),
        "converted_bytes": sum(m["conversion"].get("bytes") or 0 for m in materials if m["conversion"]["status"] == "converted"),
        "raw_material_class_counts_game": {k: raw.game_class_counts.get(k, 0) for k in ("Material", "MaterialInstanceConstant", "MaterialFunction", "MaterialInstanceDynamic")},
        "raw_material_class_counts_engine": {k: raw.engine_class_counts.get(k, 0) for k in ("Material", "MaterialInstanceConstant", "MaterialFunction")},
        "p79_join": {
            "present": bool(p79_map),
            "joined_interface_materials": sum(1 for m in materials if m["class"] != "MaterialFunction" and m.get("p79")),
            "interface_materials_total": sum(1 for m in materials if m["class"] != "MaterialFunction"),
            "joined_material_functions": sum(1 for m in materials if m["class"] == "MaterialFunction" and m.get("p79")),
            "missing_interface_materials": sorted(m["name"] for m in materials if m["class"] != "MaterialFunction" and not m.get("p79")),
        },
        "by_p79_category": sorted_counts(m["p79"].get("category") for m in materials if m.get("p79") and m["class"] != "MaterialFunction" and "gnm" in m["p79"]),
        "by_p79_fidelity_level": sorted_counts(m["p79"].get("fidelity_level") for m in materials if m.get("p79") and m["class"] != "MaterialFunction" and "gnm" in m["p79"]),
        "by_p79_gnm_blend_enable": sorted_counts(bool((m["p79"].get("gnm") or {}).get("blend_enable")) for m in materials if m.get("p79") and "gnm" in m["p79"]),
        "by_p79_gnm_cull": sorted_counts((m["p79"].get("gnm") or {}).get("cull") for m in materials if m.get("p79") and "gnm" in m["p79"]),
        "by_p79_gnm_depth_write": sorted_counts(bool((m["p79"].get("gnm") or {}).get("depth_write")) for m in materials if m.get("p79") and "gnm" in m["p79"]),
    }
    return materials, summary, dict(texture_ref_events), {
        "unresolved_parents": sorted(set(unresolved_parents)),
        "missing_raw_exports": sorted(set(missing_raw_exports)),
        "raw_material_index_size": len(raw_mat_single),
    }


# ---------------------------------------------------------------------------
# Material instances created at cook time (serialized map MIDs)
# ---------------------------------------------------------------------------

def build_map_mids(raw: RawDump):
    mids = []
    for o in raw.packages:
        if not o["path"].endswith(".umap"):
            continue
        map_name = Path(o["path"]).stem
        for export_index, e in enumerate(o.get("exports", [])):
            if e["t"] != "MaterialInstanceDynamic":
                continue
            d = e.get("data") or {}
            pr = d.get("Properties") or {}
            outer_cls, outer_inner = parse_ref((d.get("Outer") or {}).get("ObjectName")) if isinstance(d.get("Outer"), dict) else (None, None)
            owner_actor, owner_component = None, None
            if outer_inner:
                tail = outer_inner.split(":", 1)[-1]
                parts = tail.split(".")
                if len(parts) >= 2 and parts[0] == "PersistentLevel":
                    owner_actor = parts[1]
                    if len(parts) >= 3:
                        owner_component = ".".join(parts[2:])
                elif parts:
                    owner_actor = parts[0]
                    if len(parts) > 1:
                        owner_component = ".".join(parts[1:])
            mids.append({
                "map": map_name, "map_path": o["path"], "export_index": export_index, "name": d.get("Name"),
                "outer_type": outer_cls, "outer": outer_inner, "owner_actor": owner_actor, "owner_component": owner_component,
                "parent": texture_ref_record(pr.get("Parent")),
                "texture_parameters": raw_texture_params(pr),
                "scalar_parameters": {k: v for k, v in sorted(raw_scalar_params(pr).items())},
                "vector_parameters": {k: v for k, v in sorted(raw_vector_params(pr).items())},
                "raw_path": (d.get("Outer") or {}).get("ObjectPath") if isinstance(d.get("Outer"), dict) else None,
            })
    mids.sort(key=lambda x: (x["map"], x["export_index"], x["name"]))
    return mids


def map_mids_compact(mids):
    """Compact map-scoped MID records (used inside each map record and for texture events)."""
    out = collections.defaultdict(list)
    for m in mids:
        out[m["map"]].append({
            "export_index": m["export_index"],
            "name": m["name"],
            "outer_type": m["outer_type"],
            "owner_actor": m["owner_actor"],
            "owner_component": m["owner_component"],
            "parent": m["parent"],
            "texture_parameters": m["texture_parameters"],
            "scalar_parameters": m["scalar_parameters"],
            "vector_parameters": m["vector_parameters"],
        })
    return out


# ---------------------------------------------------------------------------
# Transform math (UE FRotator basis, row-vector 4x4 matrices)
# ---------------------------------------------------------------------------

def rnum(v, nd=4):
    try:
        x = round(float(v), nd)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if x == 0 else x


def vec3_from(v, default=None, keys=("X", "Y", "Z")):
    if isinstance(v, dict):
        arr = [v.get(k) for k in keys]
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in arr):
            return [rnum(x) for x in arr]
    elif isinstance(v, (list, tuple)) and len(v) >= 3:
        return [rnum(x) for x in v[:3]]
    return list(default) if default is not None else None


def rot_from(v):
    if isinstance(v, dict):
        return [rnum(v.get("Pitch", 0.0)), rnum(v.get("Yaw", 0.0)), rnum(v.get("Roll", 0.0))]
    return [0.0, 0.0, 0.0]


def scale_from(v):
    return vec3_from(v, default=[1.0, 1.0, 1.0])


def ue_rotation_rows(pitch_deg, yaw_deg, roll_deg):
    p = math.radians(pitch_deg)
    y = math.radians(yaw_deg)
    r = math.radians(roll_deg)
    sp, cp = math.sin(p), math.cos(p)
    sy, cy = math.sin(y), math.cos(y)
    sr, cr = math.sin(r), math.cos(r)
    return [
        [cp * cy, cp * sy, sp],
        [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp],
        [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp],
    ]


def local_matrix(loc, rot, scale):
    rr = ue_rotation_rows(*rot)
    return [
        [rr[0][0] * scale[0], rr[0][1] * scale[0], rr[0][2] * scale[0], 0.0],
        [rr[1][0] * scale[1], rr[1][1] * scale[1], rr[1][2] * scale[1], 0.0],
        [rr[2][0] * scale[2], rr[2][1] * scale[2], rr[2][2] * scale[2], 0.0],
        [float(loc[0]), float(loc[1]), float(loc[2]), 1.0],
    ]


def mat_mul(a, b):
    out = [[0.0] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            out[i][j] = sum(a[i][k] * b[k][j] for k in range(4))
    return out


IDENTITY_MATRIX = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]]


def world_transform_dict(m):
    return {
        "location": [rnum(m[3][0]), rnum(m[3][1]), rnum(m[3][2])],
        "basis": [
            [rnum(m[0][0]), rnum(m[0][1]), rnum(m[0][2])],
            [rnum(m[1][0]), rnum(m[1][1]), rnum(m[1][2])],
            [rnum(m[2][0]), rnum(m[2][1]), rnum(m[2][2])],
        ],
    }


def local_transform_dict(props):
    return {
        "location": vec3_from(props.get("RelativeLocation"), default=[0.0, 0.0, 0.0]),
        "rotation": rot_from(props.get("RelativeRotation")),
        "scale": scale_from(props.get("RelativeScale3D")),
    }


# ---------------------------------------------------------------------------
# Payload cache verification
# ---------------------------------------------------------------------------

def check_cache_payload(cache_root, conversion):
    if not conversion or conversion.get("status") != "converted" or not conversion.get("output"):
        return None
    p = Path(cache_root) / conversion["output"]
    if not p.is_file():
        return {"exists": False, "bytes_match": False, "sha256_match": False}
    actual_bytes = p.stat().st_size
    actual_sha = sha256_file(p)
    return {
        "exists": True,
        "bytes": actual_bytes,
        "bytes_match": actual_bytes == conversion.get("bytes"),
        "sha256_match": actual_sha == conversion.get("sha256"),
    }


def copy_conversion(conv):
    conv = conv or {}
    return {k: conv.get(k) for k in ("status", "format", "output", "bytes", "sha256", "error")}


# ---------------------------------------------------------------------------
# Flipbooks and sprites
# ---------------------------------------------------------------------------

def build_flipbooks_section(model_inventory, flipbook_manifest, models_cache):
    manifest_by_ap = {f["asset_path"]: f for f in flipbook_manifest.get("flipbooks", [])}
    flipbooks = []
    for item in model_inventory["assets"]["paperFlipbooks"]:
        ap = item["assetPath"]
        m = manifest_by_ap.get(ap)
        conv = copy_conversion(item.get("conversion"))
        rec = {
            "name": item["name"], "asset_path": ap, "raw_package": item.get("path"), "class": item.get("class"),
            "fps": item.get("fps"), "frame_count": item.get("keyFrameCount"), "duration_seconds": item.get("durationSeconds"),
            "sprite_count": item.get("spriteCount"), "default_material": item.get("defaultMaterial"),
            "default_material_package": item.get("defaultMaterialPackage"),
            "keyframes_count": len(item.get("keyFrames") or []),
            "conversion": conv,
            "payload_check": check_cache_payload(models_cache, conv),
        }
        if m is not None:
            src = m.get("source") or {}
            atlas = m.get("atlas") or {}
            pages = atlas.get("pages") or []
            frames = m.get("frames") or []
            keyframes = m.get("keyframes") or []
            rec.update({
                "id": m.get("id"), "group": m.get("group"), "category": m.get("category"),
                "canvas": m.get("canvas"), "content_rect": m.get("content_rect"),
                "pixel_format": m.get("pixel_format"), "srgb": m.get("srgb"),
                "fps_rational": m.get("fps"), "frame_count": m.get("frame_count"),
                "duration_ms": m.get("duration_ms"), "duration_seconds_manifest": m.get("duration_seconds"),
                "loop": m.get("loop"), "loop_source": m.get("loop_source"),
                "render_hints": m.get("render_hints"), "fam_bindings": m.get("fam_bindings") or [],
                "source": {
                    "webp_file": src.get("webp_file"), "webp_sha256": src.get("webp_sha256"),
                    "webp_bytes": src.get("webp_bytes"), "container": src.get("container"),
                    "frame_durations_ms": src.get("frame_durations_ms"), "duration_source": src.get("duration_source"),
                },
                "atlas": {
                    "pixel_format": atlas.get("pixel_format"), "cell_width": atlas.get("cell_width"),
                    "cell_height": atlas.get("cell_height"), "page_count": atlas.get("page_count"),
                    "pages": [
                        {k: pg.get(k) for k in ("page", "path", "width", "height", "columns", "rows", "slots", "bytes", "sha256", "codec")}
                        for pg in pages
                    ],
                    "total_bytes": sum(pg.get("bytes") or 0 for pg in pages),
                    "total_slots": sum(pg.get("slots") or 0 for pg in pages),
                },
                "frame_slots": sorted({fr.get("slot") for fr in frames if fr.get("slot") is not None}),
                "unique_frame_pixel_hashes": len({fr.get("pixel_sha256") for fr in frames if fr.get("pixel_sha256")}),
                "unique_canvas_pixel_hashes": len({fr.get("canvas_sha256") for fr in frames if fr.get("canvas_sha256")}),
                "keyframe_count": len(keyframes),
                "frames_ref": "analysis/flipbooks/flipbook_manifest.json#id=" + str(m.get("id")),
                "frames_fingerprint": sha256_bytes(dump_compact(frames).encode("utf-8")),
                "atlas_fingerprint": sha256_bytes(dump_compact(atlas).encode("utf-8")),
            })
            # cross-check manifest payload fields against model_inventory conversion
            rec["manifest_matches_model_inventory"] = (
                src.get("webp_bytes") == conv.get("bytes") and src.get("webp_sha256") == conv.get("sha256")
                and src.get("webp_file") == conv.get("output")
            )
        else:
            rec["manifest_missing"] = True
        flipbooks.append(rec)
    flipbooks.sort(key=lambda x: (x["name"], x["asset_path"]))
    groups = collections.Counter(f.get("group") for f in flipbooks)
    cats = collections.Counter(f.get("category") for f in flipbooks)
    def fps_label(f):
        r = f.get("fps_rational") or f.get("fps")
        if isinstance(r, dict):
            return f"{r.get('num')}/{r.get('den')}"
        return str(r) if r is not None else "unknown"

    fps_vals = collections.Counter(fps_label(f) for f in flipbooks)
    summary = {
        "count": len(flipbooks),
        "raw_paper_flipbook_exports_game": None,  # filled by caller
        "manifest_entries": len(flipbook_manifest.get("flipbooks", [])),
        "unmatched_in_manifest": sorted(f["asset_path"] for f in flipbooks if f.get("manifest_missing")),
        "groups": {k: groups[k] for k in sorted(groups)},
        "categories": {k: cats[k] for k in sorted(cats)},
        "fps_histogram": {k: fps_vals[k] for k in sorted(fps_vals)},
        "total_frames": sum(f.get("frame_count") or 0 for f in flipbooks),
        "total_unique_frame_pixel_hashes": sum(f.get("unique_frame_pixel_hashes") or 0 for f in flipbooks),
        "total_atlas_pages": sum((f.get("atlas") or {}).get("page_count") or 0 for f in flipbooks),
        "total_atlas_bytes": sum((f.get("atlas") or {}).get("total_bytes") or 0 for f in flipbooks),
        "total_frames_fingerprint": sha256_bytes(dump_compact(sorted((f.get("frames_fingerprint") for f in flipbooks))).encode("utf-8")),
        "converted_payloads": sum(1 for f in flipbooks if (f.get("conversion") or {}).get("status") == "converted"),
        "total_webp_bytes": sum((f.get("conversion") or {}).get("bytes") or 0 for f in flipbooks if (f.get("conversion") or {}).get("status") == "converted"),
        "loop_true": sum(1 for f in flipbooks if f.get("loop") is True),
        "loop_false": sum(1 for f in flipbooks if f.get("loop") is False),
        "manifest_cross_check_failures": sorted(f["asset_path"] for f in flipbooks if f.get("manifest_matches_model_inventory") is False),
    }
    return flipbooks, summary


def build_sprites_section(model_inventory, tex_ctx, flipbooks, flipbook_manifest):
    # map sprite name -> flipbooks using it (from frames + keyframes? frames carry sprite names)
    sprite_in_flipbooks = collections.defaultdict(set)
    for m in flipbook_manifest.get("flipbooks", []):
        for fr in m.get("frames") or []:
            if fr.get("sprite"):
                sprite_in_flipbooks[fr["sprite"]].add(m.get("asset_name"))
    sprites = []
    for item in model_inventory["assets"]["paperSprites"]:
        tex_pkg = item.get("texturePackage")
        tex_name = item.get("texture")
        t = texture_lookup(tex_ctx, tex_pkg, tex_name)
        tex_link = None
        if t:
            tex_link = {
                "resolved": t.get("status") == "extracted", "status": t.get("status"),
                "asset_path": t.get("asset_path"), "width": t.get("width"), "height": t.get("height"),
                "container_format": t.get("container_format"), "converted_filename": t.get("converted_filename"),
                "converted_bytes": t.get("converted_bytes"), "sha256": t.get("sha256"),
            }
        else:
            tex_link = {"resolved": False, "status": "not_in_texture_inventory", "asset_path": tex_pkg, "name": tex_name}
        rec = {
            "name": item["name"], "asset_path": item["assetPath"], "raw_package": item.get("path"), "class": item.get("class"),
            "texture": {"name": tex_name, "class": item.get("textureClass"), "package": tex_pkg},
            "texture_link": tex_link,
            "material": {"name": item.get("material"), "package": item.get("materialPackage")},
            "pixels_per_unreal_unit": item.get("pixelsPerUnrealUnit"),
            "source_uv": item.get("sourceUV"), "source_dimension": item.get("sourceDimension"),
            "render_vertex_count": item.get("renderVertexCount"), "render_vertices": item.get("renderVertices"),
            "used_by_flipbooks": sorted(sprite_in_flipbooks.get(item["name"], [])),
            "conversion": {"status": "metadata_only", "format": "sprite-render-vertices", "output": None, "bytes": None, "sha256": None},
        }
        sprites.append(rec)
    sprites.sort(key=lambda x: (x["name"], x["asset_path"]))
    ext = collections.Counter((s["texture_link"] or {}).get("status") for s in sprites)
    summary = {
        "count": len(sprites),
        "unique_textures": len({(s.get("texture") or {}).get("package") for s in sprites}),
        "texture_status_counts": {k: ext[k] for k in sorted(ext)},
        "sprites_used_by_flipbooks": sum(1 for s in sprites if s["used_by_flipbooks"]),
        "total_render_vertices": sum(s.get("render_vertex_count") or 0 for s in sprites),
        "source_dimensions": sorted({tuple(s.get("source_dimension") or []) for s in sprites}),
    }
    summary["source_dimensions"] = [list(x) for x in summary["source_dimensions"]]
    return sprites, summary


# ---------------------------------------------------------------------------
# Textures (joined against analysis/textures/texture_inventory.json)
# ---------------------------------------------------------------------------

TEXTURE_FIELDS = (
    "asset_path", "export_name", "export_class", "asset_class", "status", "package_path",
    "width", "height", "slices", "output_width", "output_height", "container_format",
    "decoded_pixel_format", "mip_count", "virtual_texture", "in_asset_registry",
    "converted_filename", "converted_bytes", "sha256",
)


def make_texture_lookup(texture_inventory):
    by_ap = {}
    by_name = collections.defaultdict(list)
    for t in texture_inventory.get("textures", []):
        by_ap[t.get("asset_path")] = t
        nm = t.get("export_name") or (t.get("asset_path") or "").rsplit("/", 1)[-1]
        by_name[nm].append(t)
    return by_ap, by_name


def texture_lookup(tex_ctx, asset_path=None, name=None):
    by_ap, by_name = tex_ctx
    if asset_path and asset_path in by_ap:
        return by_ap[asset_path]
    if name and name in by_name:
        cands = sorted(by_name[name], key=lambda x: (not (x.get("asset_path") or "").startswith("/Game/"), x.get("asset_path") or ""))
        return cands[0]
    return None


def texture_link_dict(t):
    if not t:
        return None
    return {
        "resolved": t.get("status") == "extracted",
        "status": t.get("status"),
        "asset_path": t.get("asset_path"),
        "width": t.get("width"), "height": t.get("height"),
        "container_format": t.get("container_format"),
        "decoded_pixel_format": t.get("decoded_pixel_format"),
        "mip_count": t.get("mip_count"), "virtual_texture": t.get("virtual_texture"),
        "converted_filename": t.get("converted_filename"),
        "converted_bytes": t.get("converted_bytes"), "sha256": t.get("sha256"),
    }


def enrich_texture_entry(entry, tex_ctx):
    """Attach texture inventory link fields to a texture reference entry (in place)."""
    if not isinstance(entry, dict):
        return entry
    ap = entry.get("asset_path")
    nm = entry.get("texture") or entry.get("name")
    t = texture_lookup(tex_ctx, ap, nm)
    if t:
        entry["resolved"] = t.get("status") == "extracted"
        entry["status"] = t.get("status")
        entry["texture_asset_path"] = t.get("asset_path")
        entry["converted_filename"] = t.get("converted_filename")
        entry["converted_bytes"] = t.get("converted_bytes")
        entry["sha256"] = t.get("sha256")
    else:
        entry["resolved"] = False
        entry["status"] = "not_in_texture_inventory"
    return entry


def build_textures_section(texture_inventory, tex_ctx, texture_ref_events, sprites, materials, extra_events=None):
    """Build compact texture table for every referenced texture + usage summary."""
    events = collections.defaultdict(list)
    for tname, evs in (texture_ref_events or {}).items():
        for ev in evs:
            e2 = dict(ev)
            e2.setdefault("texture", tname)
            events[tname].append(e2)
    for ev in extra_events or []:
        tname = ev.get("texture") or ev.get("name")
        events[tname].append({k: v for k, v in ev.items() if k not in ("texture", "name")})
    # sprite events (aggregate per texture to avoid 527 near-identical rows)
    sprite_counts = collections.Counter()
    sprite_examples = collections.defaultdict(list)
    for sp in sprites:
        tex = sp.get("texture") or {}
        key = tex.get("name") or tex.get("package")
        sprite_counts[key] += 1
        if len(sprite_examples[key]) < 3:
            sprite_examples[key].append(sp["name"])
    # Collect referenced texture asset paths
    ref_keys = {k for k in events if k}
    entries = []
    unresolved = []
    skipped = []
    referenced_aps = set()
    for key in sorted(ref_keys):
        evs = events[key]
        # resolve via event asset_paths first then name
        ap = None
        for ev in evs:
            if ev.get("asset_path"):
                ap = ev["asset_path"]
                if texture_lookup(tex_ctx, ap, None):
                    break
        t = texture_lookup(tex_ctx, ap, key)
        role_counts = collections.Counter(ev.get("role") for ev in evs)
        if not t:
            unresolved.append({"texture": key, "asset_path": ap, "roles": {k: role_counts[k] for k in sorted(role_counts)}, "reason": "not_in_texture_inventory"})
            continue
        referenced_aps.add(t["asset_path"])
        compact = {k: t.get(k) for k in ("asset_path", "export_name", "asset_class", "status", "width", "height", "slices", "container_format", "decoded_pixel_format", "mip_count", "virtual_texture", "converted_filename", "converted_bytes", "sha256")}
        files = t.get("converted_files") or []
        compact["converted_files_count"] = len(files) if files else (1 if t.get("converted_filename") else 0)
        if len(files) > 1:
            compact["converted_files"] = [
                {k: f.get(k) for k in ("filename", "width", "height", "bytes", "sha256")} for f in files
            ]
        compact["usage"] = {
            "role_counts": {k: role_counts[k] for k in sorted(role_counts)},
            "event_count": len(evs),
            "sprite_count": sprite_counts.get(key, 0),
            "sprite_examples": sprite_examples.get(key, []),
        }
        if t.get("status") != "extracted":
            skipped.append({"texture": t.get("export_name"), "asset_path": t.get("asset_path"), "status": t.get("status"), "roles": compact["usage"]["role_counts"]})
        entries.append(compact)
    entries.sort(key=lambda x: (x.get("export_name") or "", x.get("asset_path") or ""))
    summary = {
        "inventory_total": texture_inventory.get("summary", {}).get("texture_assets", len(texture_inventory.get("textures", []))),
        "inventory_extracted": texture_inventory.get("summary", {}).get("extracted"),
        "inventory_skipped": texture_inventory.get("summary", {}).get("skipped"),
        "referenced_unique_textures": len(entries),
        "referenced_extracted": sum(1 for e in entries if e.get("status") == "extracted"),
        "referenced_not_extracted": len(skipped),
        "referenced_unresolved": len(unresolved),
        "referenced_converted_bytes": sum((e.get("converted_bytes") or 0) for e in entries),
        "roles": sorted({r for k in events for r in (events[k] and [ev.get("role") for ev in events[k]]) if r}),
    }
    return entries, summary, {
        "unresolved": unresolved,
        "referenced_skipped": skipped,
    }


# ---------------------------------------------------------------------------
# Movies, cut-ins, cameras and sequences
# ---------------------------------------------------------------------------

def make_movie_lookup(video_inventory):
    by_pkg = {}
    by_companion = {}
    by_name = {}
    for m in video_inventory.get("movies", []):
        by_name[m.get("name")] = m
        if m.get("movie_package_path"):
            by_pkg[m["movie_package_path"]] = m
        ca = m.get("companion_asset") or {}
        if ca.get("package_path"):
            by_companion[ca["package_path"]] = m
    return by_pkg, by_companion, by_name


def movie_compact(m, include_refs=True):
    if not m:
        return None
    cont = m.get("container") or {}
    vid = m.get("video") or {}
    aud = m.get("audio") or {}
    ca = m.get("companion_asset") or {}
    rec = {
        "name": m.get("name"), "category": m.get("category"), "relative_path": m.get("relative_path"),
        "movie_package_path": m.get("movie_package_path"),
        "pak_path_relative_to_mount": m.get("pak_path_relative_to_mount"),
        "data_size": m.get("data_size"), "compression": m.get("compression"), "encrypted": m.get("encrypted"),
        "sha256": m.get("sha256"),
        "container": {
            "format_name": cont.get("format_name"), "duration_seconds": cont.get("duration_seconds"),
            "bit_rate_bps": cont.get("bit_rate_bps"), "size_bytes": cont.get("size_bytes"),
            "nb_streams": cont.get("nb_streams"), "major_brand": cont.get("major_brand"),
            "moov_before_mdat": cont.get("moov_before_mdat"), "faststart": cont.get("faststart"),
        },
        "video": {
            "codec_name": vid.get("codec_name"), "profile": vid.get("profile"), "level": vid.get("level"),
            "width": vid.get("width"), "height": vid.get("height"), "pix_fmt": vid.get("pix_fmt"),
            "r_frame_rate": vid.get("r_frame_rate"), "avg_frame_rate": vid.get("avg_frame_rate"),
            "duration_seconds": vid.get("duration_seconds"), "nb_frames": vid.get("nb_frames"),
            "bit_rate_bps": vid.get("bit_rate_bps"),
        },
        "audio": {
            "present": aud.get("present"), "codec_name": aud.get("codec_name"), "profile": aud.get("profile"),
            "sample_rate_hz": aud.get("sample_rate_hz"), "channels": aud.get("channels"),
            "bit_rate_bps": aud.get("bit_rate_bps"), "duration_seconds": aud.get("duration_seconds"),
        },
        "companion_asset": {
            "file": ca.get("file"), "package_path": ca.get("package_path"),
            "media_path_string": ca.get("media_path_string"),
            "name_matches_file_stem": ca.get("name_matches_file_stem"),
            "naming_note": ca.get("naming_note"),
        },
    }
    if include_refs:
        rec["referenced_by"] = m.get("referenced_by") or []
        rec["reference_count"] = len(m.get("referenced_by") or [])
    return rec


def build_movies_section(video_inventory, bundle_manifest):
    movies = [movie_compact(m) for m in video_inventory.get("movies", [])]
    movies.sort(key=lambda x: (x.get("category") or "", x.get("name") or ""))
    vi_sum = video_inventory.get("summary") or {}
    b_videos = [e for e in (bundle_manifest.get("entries") or []) if e.get("type") == "video"]
    b_bytes = sum(e.get("size") or 0 for e in b_videos)
    summary = {
        "movie_count": len(movies),
        "total_bytes": sum((m.get("data_size") or 0) for m in movies),
        "total_duration_seconds": rnum(sum((((m.get("container") or {}).get("duration_seconds") or 0) for m in movies)), 3),
        "total_video_frames": sum(((m.get("video") or {}).get("nb_frames") or 0) for m in movies),
        "by_category": {},
        "video_codecs": {},
        "audio_codecs": {},
        "with_audio": sum(1 for m in movies if (m.get("audio") or {}).get("present")),
        "unique_movie_packages": len({m.get("movie_package_path") for m in movies}),
        "unique_companion_packages": len({(m.get("companion_asset") or {}).get("package_path") for m in movies}),
        "bundle_manifest_video_count": len(b_videos),
        "bundle_manifest_video_bytes": b_bytes,
        "bundle_manifest_cross_check": {
            "authoritative": False,
            "count_match": len(b_videos) == len(movies),
            "total_bytes_match": b_bytes == sum((m.get("data_size") or 0) for m in movies),
            "bundle_total_bytes": b_bytes,
            "pak_video_inventory_total_bytes": sum((m.get("data_size") or 0) for m in movies),
            "video_inventory_summary_total_bytes": vi_sum.get("total_bytes"),
            "bundle_entry_names_generic": all(re.match(r"^video/movie_\d+\.mp4$", e.get("path") or "") for e in b_videos),
            "reason": "analysis/bundle/manifest.json is a separate downloadable asset-bundle manifest (generic movie_00.mp4..movie_84.mp4, 1280x720 preview encodes, 118,386,369 B). It is not the authoritative original movie payload: original cooked pak entries are inventoried in analysis/video/video_inventory.json (85 movies, 484,012,981 B, full-resolution native h264 sizes/hashes). Only the 85-entry count cross-checks; byte sizes and sha256 intentionally differ.",
        },
        "video_inventory_summary": {
            k: vi_sum.get(k) for k in ("movie_count", "total_bytes", "total_duration_seconds", "total_video_frames", "all_mp4_entries_in_pak", "video_extensions_found", "by_category")
        },
    }
    cats = collections.Counter(m.get("category") for m in movies)
    summary["by_category"] = {k: cats[k] for k in sorted(cats)}
    vc = collections.Counter((m.get("video") or {}).get("codec_name") for m in movies)
    ac = collections.Counter((m.get("audio") or {}).get("codec_name") for m in movies if (m.get("audio") or {}).get("present"))
    summary["video_codecs"] = {k: vc[k] for k in sorted(vc)}
    summary["audio_codecs"] = {k: ac[k] for k in sorted(ac)}
    return movies, summary


def strip_assetpathname(s):
    """Convert 'AssetPathName' style path (/Game/X/Y.Y) to package asset path (/Game/X/Y)."""
    if not isinstance(s, str):
        return None
    s = s.strip()
    if "." in s:
        base, tail = s.rsplit(".", 1)
        if tail and "/" not in tail and base.rsplit("/", 1)[-1] == tail:
            return base
        # also handle paths where subobject follows dot
        if "/" not in tail:
            return base
    return s


def build_cutins_section(raw, model_inventory, fam_animations, chobi_assets, fam_mouth, movie_ctx, flipbooks, flipbook_by_ap, sprites_by_ap, tex_ctx, materials_by_ap, cameras_section):
    by_pkg, by_companion, by_name = movie_ctx
    fb_by_ap = flipbook_by_ap

    def fb_link(ap_raw, name_hint=None):
        ap = strip_assetpathname(ap_raw)
        rec = fb_by_ap.get(ap)
        if not rec:
            return {"resolved": False, "asset_path": ap, "name": name_hint, "reason": "not_in_flipbook_inventory"}
        return {
            "resolved": True, "name": rec["name"], "asset_path": rec["asset_path"],
            "group": rec.get("group"), "category": rec.get("category"),
            "frame_count": rec.get("frame_count"), "fps": rec.get("fps"), "fps_rational": rec.get("fps_rational"),
            "duration_ms": rec.get("duration_ms"), "loop": rec.get("loop"),
            "canvas": rec.get("canvas"), "content_rect": rec.get("content_rect"),
            "webp_file": (rec.get("conversion") or {}).get("output"),
            "webp_bytes": (rec.get("conversion") or {}).get("bytes"),
            "webp_sha256": (rec.get("conversion") or {}).get("sha256"),
            "default_material": rec.get("default_material"),
            "payload_check": rec.get("payload_check"),
        }

    def movie_link(media_source_package, media_source=None):
        candidates = []
        if media_source_package:
            candidates.append(("movie_package_path", by_pkg.get(media_source_package)))
            candidates.append(("companion_package_path", by_companion.get(media_source_package)))
            stripped = strip_assetpathname(media_source_package)
            if stripped != media_source_package:
                candidates.append(("movie_package_path", by_pkg.get(stripped)))
                candidates.append(("companion_package_path", by_companion.get(stripped)))
        if media_source:
            candidates.append(("name", by_name.get(media_source)))
        for via, m in candidates:
            if m:
                c = movie_compact(m, include_refs=False)
                return {
                    "resolved": True, "matched_by": via,
                    "name": c["name"], "category": c["category"], "relative_path": c["relative_path"],
                    "movie_package_path": c["movie_package_path"],
                    "companion_package_path": (c["companion_asset"] or {}).get("package_path"),
                    "data_size": c["data_size"], "sha256": c["sha256"],
                    "duration_seconds": (c["container"] or {}).get("duration_seconds"),
                    "width": (c["video"] or {}).get("width"), "height": (c["video"] or {}).get("height"),
                    "video_codec": (c["video"] or {}).get("codec_name"),
                    "audio_present": (c["audio"] or {}).get("present"),
                    "naming_note": (c["companion_asset"] or {}).get("naming_note"),
                }
        return {
            "resolved": False, "media_source": media_source, "media_source_package": media_source_package,
            "reason": "no movie in analysis/video/video_inventory.json matches movie_package_path, companion package_path or name",
        }

    fam_anim_list = (fam_animations.get("animations") or {}).get("animations") or []
    fam_json_by_name = {x.get("name"): x for x in fam_anim_list if x.get("name")}
    fam_assets = []
    kind_counts = collections.Counter()
    matched_backend_counts = collections.Counter()
    media_sources = collections.Counter()
    for item in sorted(model_inventory["assets"]["famAnimationDataAssets"], key=lambda x: (x["name"], x["assetPath"])):
        data = dict(item.get("data") or {})
        data.pop("propertyNames", None)
        fa = fam_json_by_name.get(item["name"])
        rec = {
            "name": item["name"], "asset_path": item["assetPath"], "raw_package": item.get("path"),
            "class": item.get("class"), "kind": item.get("kind"), "data": data,
            "in_fam_animations_json": fa is not None,
            "fam_animations_backend": fa.get("backend") if fa else None,
        }
        if fa:
            matched_backend_counts[fa.get("backend")] += 1
            vm = fa.get("media") or {}
            vvid = vm.get("video") or {}
            fb_info = fa.get("flipbook") or {}
            rec["fam_animation_ref"] = {
                "phase": fa.get("phase"), "phase_key": fa.get("phase_key"),
                "character_type": fa.get("character_type"),
                "character_type_inferred": fa.get("character_type_inferred"),
                "backend": fa.get("backend"), "sequence_index": fa.get("sequence_index"),
                "variant": fa.get("variant"), "suffix": fa.get("suffix"),
                "duration_seconds": fa.get("duration_seconds"),
                "script": fa.get("script"),
                "referenced_by_script_path": fa.get("referenced_by_script_path"),
                "script_command_ref_count": fa.get("script_command_ref_count"),
                "media": ({
                    "source_name": vm.get("source_name"), "source_package_path": vm.get("source_package_path"),
                    "file_path": vm.get("file_path"), "mp4_filename": vm.get("mp4_filename"),
                    "duration_seconds": vm.get("duration_seconds"),
                    "width": vvid.get("width"), "height": vvid.get("height"),
                    "avg_frame_rate": vvid.get("avg_frame_rate"), "nb_frames": vvid.get("nb_frames"),
                    "source_resolves": vm.get("source_resolves"),
                } if vm else None),
                "flipbook": ({k: fb_info.get(k) for k in ("front", "front_path", "back", "back_path", "front_resolves", "back_resolves", "loop", "keep_loaded", "front_frames", "back_frames", "front_duration_seconds", "back_duration_seconds")} if fb_info else None),
            }
        kind_counts[item.get("kind")] += 1
        if item.get("kind") == "comicMovie":
            media_sources[data.get("mediaSource")] += 1
            rec["movie"] = movie_link(data.get("mediaSourcePackage"), data.get("mediaSource"))
        elif item.get("kind") == "flipbookPair":
            rec["front"] = fb_link(data.get("flipbookFront"))
            rec["back"] = fb_link(data.get("flipbookBack"))
            rec["pair_summary"] = {
                "looping": data.get("looping"), "keep_loaded": data.get("keepLoaded"),
                "both_resolved": bool((rec["front"] or {}).get("resolved") and (rec["back"] or {}).get("resolved")),
            }
        fam_assets.append(rec)
    fam_summary = {
        "count": len(fam_assets),
        "by_kind": {k: kind_counts[k] for k in sorted(kind_counts)},
        "in_fam_animations_json": sum(1 for x in fam_assets if x["in_fam_animations_json"]),
        "not_in_fam_animations_json": sorted(x["name"] for x in fam_assets if not x["in_fam_animations_json"]),
        "not_in_fam_animations_json_by_kind": sorted_counts(x["kind"] for x in fam_assets if not x["in_fam_animations_json"]),
        "fam_animations_json_matched_backends": {k: matched_backend_counts[k] for k in sorted(matched_backend_counts)},
        "comic_movie_count": kind_counts.get("comicMovie", 0),
        "flipbook_pair_count": kind_counts.get("flipbookPair", 0),
        "unique_media_source_names": len(media_sources),
        "movie_resolution": {
            "resolved": sum(1 for x in fam_assets if x["kind"] == "comicMovie" and (x.get("movie") or {}).get("resolved")),
            "unresolved": sum(1 for x in fam_assets if x["kind"] == "comicMovie" and not (x.get("movie") or {}).get("resolved")),
            "aliases_via_companion": sorted(
                x["name"] for x in fam_assets if x["kind"] == "comicMovie" and (x.get("movie") or {}).get("matched_by") == "companion_package_path"
            ),
            "unresolved_assets": sorted(
                x["name"] for x in fam_assets if x["kind"] == "comicMovie" and not (x.get("movie") or {}).get("resolved")
            ),
        },
        "flipbook_pair_resolution": {
            "both_resolved": sum(1 for x in fam_assets if x["kind"] == "flipbookPair" and (x.get("pair_summary") or {}).get("both_resolved")),
            "unresolved": sorted(
                x["name"] for x in fam_assets if x["kind"] == "flipbookPair" and not (x.get("pair_summary") or {}).get("both_resolved")
            ),
        },
        "fam_animations_json_count": len(fam_json_by_name),
        "fam_animations_json_backends": sorted_counts(x.get("backend") for x in fam_json_by_name.values()),
        "fam_animations_json_phases": sorted_counts(x.get("phase") for x in fam_json_by_name.values()),
        "fam_animations_json_character_types": sorted_counts(x.get("character_type") for x in fam_json_by_name.values()),
        "note": "fam_animations.json#animations.animations holds the 72 Fam character animations (62 media-backed / 10 flipbookPair). The 11 extra BCS_FamAnimationDataAsset exports are DA_ComicMovie_* comic-movie cut-in data assets; they are not in that table but each resolves to an original movie in video_inventory.json (see movie_resolution).",
    }

    # DA_FamTrickCutIn
    trick_entries = []
    trick_pkg = None
    for o in raw.game_packages:
        for e in o.get("exports", []):
            if e["t"] == "BCS_FamTrickCutInDataAsset":
                pr = (e.get("data") or {}).get("Properties") or {}
                trick_pkg = raw.package_asset_path.get(o["path"])
                for ent in pr.get("Flipbooks") or []:
                    key = ent.get("Key")
                    val = ent.get("Value") or {}
                    ap = strip_assetpathname(val.get("AssetPathName"))
                    short_key = key.rsplit("::", 1)[-1] if isinstance(key, str) else key
                    trick_entries.append({"key": key, "short_key": short_key, "asset_path_raw": val.get("AssetPathName"), "flipbook": fb_link(ap, short_key)})
    trick_entries.sort(key=lambda x: str(x.get("key")))
    trick = {
        "asset_path": trick_pkg or "/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamTrickCutIn",
        "class": "BCS_FamTrickCutInDataAsset",
        "count": len(trick_entries),
        "entries": trick_entries,
        "all_resolved": all((x.get("flipbook") or {}).get("resolved") for x in trick_entries),
    }

    # Chobi asset table (raw, cross-checked with data/gameplay/chobi_assets.json)
    chobi_raw_entries = []
    chobi_pkg = None
    for o in raw.game_packages:
        for e in o.get("exports", []):
            if e["t"] == "BCS_ChobiAssetTable":
                pr = (e.get("data") or {}).get("Properties") or {}
                chobi_pkg = raw.package_asset_path.get(o["path"])
                for ent in pr.get("Assets") or []:
                    key = ((ent.get("Key") or {}).get("TagName"))
                    ap = strip_assetpathname(((ent.get("Value") or {}).get("AssetPathName")))
                    chobi_raw_entries.append({"key": key, "asset": ap})
    chobi_data_entries = [{"key": x.get("key"), "asset": x.get("asset")} for x in (chobi_assets.get("data") or {}).get("entries", [])]
    chobi_entries = []
    for ent in sorted(chobi_data_entries, key=lambda x: str(x.get("key"))):
        ap = ent.get("asset")
        target = {"resolved": False, "kind": None}
        if ap in fb_by_ap:
            target = {"resolved": True, "kind": "paper_flipbook", "flipbook": fb_link(ap)}
        elif ap in sprites_by_ap:
            target = {"resolved": True, "kind": "paper_sprite", "name": sprites_by_ap[ap]["name"]}
        elif ap in materials_by_ap:
            target = {"resolved": True, "kind": "material", "name": materials_by_ap[ap]["name"], "class": materials_by_ap[ap]["class"]}
        else:
            t = texture_lookup(tex_ctx, ap, None)
            if t:
                target = {"resolved": True, "kind": "texture", "status": t.get("status"), "width": t.get("width"), "height": t.get("height"), "container_format": t.get("container_format"), "converted_filename": t.get("converted_filename"), "sha256": t.get("sha256")}
        if not target.get("resolved"):
            # raw dump lookup
            pkg = raw.by_asset_path.get(ap)
            if pkg:
                types = sorted({e["t"] for e in pkg.get("exports", [])})
                target = {"resolved": True, "kind": "raw_package", "raw_export_types": types, "raw_package_path": pkg["path"]}
                if "NiagaraSystem" in types:
                    target["kind"] = "niagara_system"
                elif "LevelSequence" in types:
                    target["kind"] = "level_sequence"
                    target["level_sequence"] = next((x for x in cameras_section.get("level_sequences", []) if x.get("asset_path") == ap), None)
                elif "CameraRigAsset" in types:
                    target["kind"] = "camera_rig"
                    target["camera_rig"] = next((x for x in cameras_section.get("camera_rigs", []) if x.get("asset_path") == ap), None)
                elif "CurveVector" in types:
                    target["kind"] = "curve_vector"
                    for e in pkg.get("exports", []):
                        if e["t"] == "CurveVector":
                            pr = (e.get("data") or {}).get("Properties") or {}
                            target["float_curves_count"] = len(pr.get("FloatCurves") or [])
                            target["keys"] = sorted(pr.keys())
                elif "Texture2DArray" in types:
                    target["kind"] = "texture2d_array"
                elif "PaperSprite" in types:
                    target["kind"] = "paper_sprite_raw"
        chobi_entries.append({"key": ent.get("key"), "asset_path": ap, "target": target})
    chobi = {
        "asset_path": chobi_pkg or "/Game/Bacchus/ChobiScript/DA_ChobiAssetTable",
        "class": "BCS_ChobiAssetTable",
        "count": len(chobi_entries),
        "entries": chobi_entries,
        "raw_entry_count": len(chobi_raw_entries),
        "data_json_entry_count": len(chobi_data_entries),
        "raw_matches_data_json": sorted((x["key"], x["asset"]) for x in chobi_raw_entries) == sorted((x["key"], x["asset"]) for x in chobi_data_entries),
    }

    # FamMouthTable (from data/gameplay/fam_mouth_table.json + raw cross-check)
    mouth_clips = []
    for c in (fam_mouth.get("data") or {}).get("clips", []):
        ms_path = c.get("mediaSourcePath")
        ms_ap = strip_assetpathname(ms_path)
        clip = {
            "clip_name": c.get("clipName"), "media_source_path_raw": ms_path,
            "media_source_asset_path": ms_ap,
            "source_image_size": c.get("sourceImageSize"),
            "frame_count": c.get("frameCount"), "frame_rate": c.get("frameRate"),
            "movie": movie_link(ms_ap) if ms_ap else None,
        }
        for side in ("smallOpen", "largeOpen"):
            sd = c.get(side) or {}
            tex_ap = strip_assetpathname(sd.get("texture"))
            t = texture_lookup(tex_ctx, tex_ap, None)
            extra = []
            for ex in sd.get("extraTextures") or []:
                ex_ap = strip_assetpathname(ex if isinstance(ex, str) else (ex.get("texture") if isinstance(ex, dict) else None))
                extra.append({"asset_path": ex_ap, "texture_link": texture_link_dict(texture_lookup(tex_ctx, ex_ap, None))})
            clip[side] = {
                "texture_asset_path": tex_ap,
                "texture_link": texture_link_dict(t),
                "extra_textures": extra,
                "image_position": sd.get("imagePosition"), "image_size": sd.get("imageSize"),
                "texture_position": sd.get("texturePosition"), "texture_size": sd.get("textureSize"),
                "frame_offset_y": sd.get("frameOffsetY"),
                "frame_variants_count": len(sd.get("frameVariants") or []),
                "frame_variants": sd.get("frameVariants") or [],
            }
        mouth_clips.append(clip)
    mouth_clips.sort(key=lambda x: str(x.get("clip_name")))
    raw_mouth_clip_count = None
    raw_mouth_pkg = None
    for o in raw.game_packages:
        for e in o.get("exports", []):
            if e["t"] == "BCS_FamMouthDataAsset":
                pr = (e.get("data") or {}).get("Properties") or {}
                raw_mouth_clip_count = len(pr.get("Clips") or [])
                raw_mouth_pkg = raw.package_asset_path.get(o["path"])
    mouth = {
        "asset_path": raw_mouth_pkg or (fam_mouth.get("data") or {}).get("tableAsset"),
        "class": (fam_mouth.get("data") or {}).get("className", "BCS_FamMouthDataAsset"),
        "data_json_counts": fam_mouth.get("counts"),
        "raw_clip_count": raw_mouth_clip_count,
        "count": len(mouth_clips),
        "clips": mouth_clips,
        "all_media_resolved": all((c.get("movie") or {}).get("resolved") for c in mouth_clips),
        "all_textures_resolved": all(((c.get("smallOpen") or {}).get("texture_link") or {}).get("resolved") and ((c.get("largeOpen") or {}).get("texture_link") or {}).get("resolved") for c in mouth_clips),
        "note": "Fam mouth overlay clips are lip-sync image strips composited over Fam character movies using rectangle/offset data per frame; texture refs point at 2D overlay textures in analysis/textures/texture_inventory.json.",
    }

    # Chobi command classes (raw export counts across all packages)
    cmd_counts = collections.Counter()
    cond_counts = collections.Counter()
    for k, v in raw.game_exports_by_class.items():
        if k.startswith("BCS_ChobiCommand_"):
            cmd_counts[k] += len(v)
        elif k.startswith("BCS_ChobiCondition_"):
            cond_counts[k] += len(v)
    for k, v in raw.engine_exports_by_class.items():
        if k.startswith("BCS_ChobiCommand_"):
            cmd_counts[k] += len(v)
    key_cmd_names = [
        "PlayFamAnim", "PlayFamAnimKeepCamera", "PlayFamAnimNoVoice", "PlayFamTrickCutIn", "PreloadFamTrickCutIn",
        "PlayMovie", "PlayFullscreenMovie", "PlaySkillMovie", "PlayFullscreenFlipbook", "StopFullscreenFlipbook",
        "PlaySequence", "PlayStaffRoll", "StartComic", "StartComicNoSkip", "PlaySearchFamAnim", "PlayPlayerAnim",
        "PlayPlayerAnim", "ChangeComicImage", "PreloadMovie", "PreloadFamAnim", "WaitMovieTime", "WaitFullscreenMovie",
        "ShowComicFlipbook", "PauseMovie", "StopMovie", "HideFullscreenMovie",
    ]
    key_cmd_counts = {n: cmd_counts.get("BCS_ChobiCommand_" + n, 0) for n in sorted(set(key_cmd_names))}
    chobi_commands = {
        "scope": "Raw export counts of BCS_ChobiCommand_* classes across all game packages in the render dump (each export is a script command instance; counts are static cook-data censuses, not runtime call frequencies).",
        "total_command_classes": len(cmd_counts),
        "total_command_instances": sum(cmd_counts.values()),
        "key_media_command_counts": key_cmd_counts,
        "all_command_class_counts": {k: cmd_counts[k] for k in sorted(cmd_counts)},
        "condition_class_counts": {k: cond_counts[k] for k in sorted(cond_counts)},
    }

    return {
        "fam_animation_data_assets": fam_assets,
        "fam_animation_summary": fam_summary,
        "fam_trick_cut_in": trick,
        "chobi_asset_table": chobi,
        "fam_mouth_table": mouth,
        "chobi_command_reference": chobi_commands,
    }


def build_cameras_sequences_section(raw):
    def ref_name(ref):
        ri = ref_info(ref) if isinstance(ref, dict) else None
        return ri["name"] if ri else None

    camera_rigs = []
    for o, e in raw.game_exports_by_class.get("CameraRigAsset", []):
        ap = raw.package_asset_path.get(o["path"])
        pr = (e.get("data") or {}).get("Properties") or {}
        root = pr.get("RootNode")
        root_info = ref_info(root) if isinstance(root, dict) else None
        iface = pr.get("Interface") or {}
        nodes = []
        for ne in o.get("exports", []):
            if ne["t"].endswith("CameraNode"):
                np = (ne.get("data") or {}).get("Properties") or {}
                nodes.append({"name": ne["n"], "class": ne["t"], "properties": {k: clean_props(v) for k, v in sorted(np.items())}})
        nodes.sort(key=lambda x: (x["class"], x["name"]))
        conns = ((pr.get("Connections") or {}).get("Connections") or []) if isinstance(pr.get("Connections"), dict) else []
        conn_summary = []
        for c in conns[:40]:
            src = ref_info(c.get("Source")) if isinstance(c.get("Source"), dict) else None
            tgt = ref_info(c.get("Target")) if isinstance(c.get("Target"), dict) else None
            conn_summary.append({
                "source": src["name"] if src else None, "source_property": c.get("SourcePropertyName"),
                "target": tgt["name"] if tgt else None, "target_property": c.get("TargetPropertyName"),
            })
        params = pr.get("ParameterDefinitions")
        defs = params if isinstance(params, list) else ((params or {}).get("Parameters") if isinstance(params, dict) else [])
        camera_rigs.append({
            "name": (e.get("data") or {}).get("Name"), "asset_path": ap, "raw_package": o["path"], "class": "CameraRigAsset",
            "root_node": {"name": root_info["name"], "class": root_info["class"]} if root_info else None,
            "node_count": len(nodes), "nodes": nodes,
            "node_classes": sorted_counts(n["class"] for n in nodes),
            "blendable_parameter_count": len(iface.get("BlendableParameters") or []),
            "connection_count": len(conns), "connections": conn_summary,
            "parameter_definition_count": len(defs) if isinstance(defs, list) else None,
        })
    camera_rigs.sort(key=lambda x: x["asset_path"])

    camera_shakes = []
    for o, e in raw.game_exports_by_class.get("CameraShakeAsset", []):
        ap = raw.package_asset_path.get(o["path"])
        pr = (e.get("data") or {}).get("Properties") or {}
        root = pr.get("RootNode")
        root_info = ref_info(root) if isinstance(root, dict) else None
        nodes = []
        for ne in o.get("exports", []):
            if ne["t"].endswith("CameraNode"):
                np = (ne.get("data") or {}).get("Properties") or {}
                nodes.append({"name": ne["n"], "class": ne["t"], "properties": {k: clean_props(v) for k, v in sorted(np.items())}})
        camera_shakes.append({
            "name": (e.get("data") or {}).get("Name"), "asset_path": ap, "raw_package": o["path"], "class": "CameraShakeAsset",
            "root_node": {"name": root_info["name"], "class": root_info["class"]} if root_info else None,
            "nodes": nodes, "node_classes": sorted_counts(n["class"] for n in nodes),
        })
    camera_shakes.sort(key=lambda x: x["asset_path"])

    level_sequences = []
    for o, e in raw.game_exports_by_class.get("LevelSequence", []):
        ap = raw.package_asset_path.get(o["path"])
        pr = (e.get("data") or {}).get("Properties") or {}
        ms = None
        for oe in o.get("exports", []):
            if oe["t"] == "MovieScene":
                ms = oe
                break
        mpr = ((ms.get("data") or {}).get("Properties") or {}) if ms else {}
        exports_by_idx = {i: x for i, x in enumerate(o.get("exports", []))}
        def resolve_idx(ref):
            if not isinstance(ref, dict):
                return None
            path = ref.get("ObjectPath") or ""
            base, _, tail = path.rpartition(".")
            if base == ap and tail.isdigit() and int(tail) in exports_by_idx:
                return exports_by_idx[int(tail)]
            ri = ref_info(ref)
            return None
        poss = []
        for p in mpr.get("Possessables") or []:
            poss.append({"name": p.get("Name"), "guid": p.get("Guid"), "parent_guid": p.get("ParentGuid")})
        bindings = []
        for b in mpr.get("ObjectBindings") or []:
            track_refs = b.get("Tracks") or []
            tr = []
            for tref in track_refs:
                te = resolve_idx(tref)
                ri = ref_info(tref) if isinstance(tref, dict) else None
                tr.append({"name": ri["name"] if ri else None, "class": te["t"] if te else (ri["class"] if ri else None)})
            bindings.append({"object_guid": b.get("ObjectGuid"), "tracks": tr})
        top_tracks = []
        for tref in mpr.get("Tracks") or []:
            te = resolve_idx(tref)
            ri = ref_info(tref) if isinstance(tref, dict) else None
            top_tracks.append({"name": ri["name"] if ri else None, "class": te["t"] if te else (ri["class"] if ri else None)})
        cct = mpr.get("CameraCutTrack")
        cct_summary = None
        if isinstance(cct, dict) and ("ObjectName" in cct or "ObjectPath" in cct):
            ce = resolve_idx(cct)
            cpr = ((ce.get("data") or {}).get("Properties") or {}) if ce else {}
            secs = cpr.get("Sections") or []
            cct_summary = {
                "class": ce["t"] if ce else None, "name": (ref_info(cct) or {}).get("name"),
                "section_count": len(secs),
            }
        section_classes = collections.Counter(x["t"] for x in o.get("exports", []) if "Section" in x["t"])
        track_classes = collections.Counter(x["t"] for x in o.get("exports", []) if "Track" in x["t"])
        embedded_cameras = []
        for oe in o.get("exports", []):
            if oe["t"] in ("CineCameraActor", "CameraActor"):
                cpr = (oe.get("data") or {}).get("Properties") or {}
                embedded_cameras.append({"name": oe["n"], "class": oe["t"], "properties": {k: clean_props(v) for k, v in sorted(cpr.items()) if not (isinstance(v, dict) and "ObjectName" in v)}})
        level_sequences.append({
            "name": (e.get("data") or {}).get("Name"), "asset_path": ap, "raw_package": o["path"], "class": "LevelSequence",
            "director_class": ref_name(pr.get("DirectorClass")),
            "playback_range": mpr.get("PlaybackRange"),
            "tick_resolution": mpr.get("TickResolution"),
            "display_rate": mpr.get("DisplayRate"),
            "possessables": poss,
            "object_bindings": bindings,
            "object_binding_count": len(bindings),
            "top_level_tracks": top_tracks,
            "camera_cut_track": cct_summary,
            "track_class_counts": {k: track_classes[k] for k in sorted(track_classes)},
            "section_class_counts": {k: section_classes[k] for k in sorted(section_classes)},
            "embedded_camera_actors": embedded_cameras,
            "binding_reference_count": len(((pr.get("BindingReferences") or {}).get("SortedReferences") or [])) if isinstance(pr.get("BindingReferences"), dict) else None,
        })
    level_sequences.sort(key=lambda x: x["asset_path"])

    raw_cam_counts = {}
    for cls in ("CameraComponent", "CineCameraComponent", "GameplayCameraComponent", "BCS_FaceCameraComponent", "CameraRigAsset", "CameraShakeAsset", "LevelSequence", "MovieScene", "MovieSceneSequence", "MediaPlayer", "MediaTexture", "FileMediaSource"):
        raw_cam_counts[cls] = {"game": raw.game_class_counts.get(cls, 0), "engine": raw.engine_class_counts.get(cls, 0)}
    return {
        "camera_rigs": camera_rigs,
        "camera_shakes": camera_shakes,
        "level_sequences": level_sequences,
        "summary": {
            "camera_rigs": len(camera_rigs),
            "camera_shakes": len(camera_shakes),
            "level_sequences": len(level_sequences),
            "raw_class_counts_all_packages": raw_cam_counts,
            "note": "MovieScene count includes UI widget animations (MovieScene assets under UI/widget packages); only LevelSequence assets are level sequencer scenes (LS_GlassShuffle, LS_PukePlayer).",
        },
    }


# ---------------------------------------------------------------------------
# Scene value helpers, static meshes and skeleton/animation audit
# ---------------------------------------------------------------------------

def ref_compact(ref):
    if not isinstance(ref, dict):
        return None
    ri = ref_info(ref)
    if not ri:
        return None
    out = {"ref": ri["name"], "type": ri["class"]}
    if ri.get("path"):
        out["raw_path"] = ri["path"]
        ap = ref_asset_path(ref)
        if ap:
            out["asset_path"] = ap
    return out


def normalize_scene_value(value):
    if isinstance(value, dict):
        if "ObjectName" in value and "ObjectPath" in value:
            rc = ref_compact(value)
            return rc if rc is not None else normalize_scene_value({k: v for k, v in value.items() if k not in ("ObjectName", "ObjectPath")})
        out = {}
        for k, v in value.items():
            if k == "ObjectName" and isinstance(v, str) and "ObjectPath" not in value:
                out[k] = normalize_scene_value(v)
            else:
                out[k] = normalize_scene_value(v)
        return out
    if isinstance(value, list):
        return [normalize_scene_value(v) for v in value]
    if isinstance(value, str):
        return short_enum(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def resolve_template_ref(raw: RawDump, tpl_ref):
    """Resolve a map Template {ObjectName,ObjectPath} to (pkg, export, info)."""
    if not isinstance(tpl_ref, dict):
        return None, None, None
    path = tpl_ref.get("ObjectPath")
    pkg = None
    exp = None
    how = "unresolved"
    if isinstance(path, str) and path.startswith("/"):
        base, _, tail = path.rpartition(".")
        pkg = raw.by_asset_path.get(base)
        if pkg is not None and tail.isdigit():
            idx = int(tail)
            exports = pkg.get("exports") or []
            if 0 <= idx < len(exports):
                exp = exports[idx]
                how = "path_index"
        if pkg is None:
            pkg = raw.by_asset_path.get(path)
    on = tpl_ref.get("ObjectName")
    cls, inner = parse_ref(on) if isinstance(on, str) else (None, None)
    nm = inner.split(":")[-1].split(".")[-1] if inner else None
    if exp is None and pkg is not None and nm:
        cands = [x for x in pkg.get("exports") or [] if (x.get("data") or {}).get("Name") == nm]
        if cands:
            exp = cands[0]
            how = "name_fallback"
    info = {"ref": ref_compact(tpl_ref), "how": how}
    if pkg is not None:
        info["package_asset_path"] = raw.package_asset_path.get(pkg["path"])
    if exp is not None:
        ed = exp.get("data") or {}
        info["export_name"] = ed.get("Name")
        info["export_class"] = exp.get("t")
        try:
            info["export_index"] = (pkg.get("exports") or []).index(exp)
        except ValueError:
            pass
    return pkg, exp, info


def build_meshes_section(raw: RawDump, model_inventory: dict, models_cache: Path, materials: list):
    mat_by_ap = {m.get("asset_path"): m for m in materials if m.get("asset_path")}
    mat_by_name = {}
    for m in materials:
        if m.get("name") and m.get("class") != "MaterialFunction":
            mat_by_name.setdefault(m["name"], m)
    meshes = []
    missing_raw = []
    for item in sorted(model_inventory["assets"]["staticMeshes"], key=lambda x: (x["name"], x["assetPath"])):
        ap = item["assetPath"]
        pkg = raw.by_asset_path.get(ap)
        raw_sm = None
        if pkg is not None:
            raw_sm = next((e for e in pkg.get("exports") or [] if e["t"] == "StaticMesh"), None)
        if raw_sm is None:
            missing_raw.append(ap)
        raw_data = (raw_sm.get("data") or {}) if raw_sm else {}
        raw_props = raw_data.get("Properties") or {}
        rd = raw_data.get("RenderData") or {}
        conv = copy_conversion(item.get("conversion"))
        payload_check = check_cache_payload(models_cache, conv)
        glb = None
        glb_error = None
        glb_path = None
        if conv.get("status") == "converted" and conv.get("output"):
            glb_path = Path(models_cache) / conv["output"]
            if glb_path.is_file():
                try:
                    glb = audit_glb(glb_path)
                except Exception as exc:  # pragma: no cover - corrupt payload evidence
                    glb_error = str(exc)
            else:
                glb_error = "missing_payload_file"
        raw_lods = rd.get("LODs") or []
        lod_records = []
        raw_lod_triangles = []
        for li, lod in enumerate(raw_lods):
            secs = []
            for s in lod.get("Sections") or []:
                if not isinstance(s, dict):
                    continue
                secs.append({k: clean_props(s[k]) for k in (
                    "MaterialIndex", "FirstIndex", "NumTriangles", "MinVertexIndex", "MaxVertexIndex",
                    "bEnableCollision", "bCastShadow", "bForceOpaque", "bVisibleInRayTracing",
                ) if k in s})
            ltris = sum((s.get("NumTriangles") or 0) for s in secs)
            raw_lod_triangles.append(ltris)
            lod_records.append({
                "lod_index": li,
                "section_count": len(secs),
                "triangles_by_sections": ltris,
                "sections": secs,
                "has_card_representation": bool(lod.get("CardRepresentationData")),
                "max_deviation": lod.get("MaxDeviation"),
            })
        # bounds
        braw = rd.get("Bounds") or {}
        origin = vec3_from(braw.get("Origin"))
        extent = vec3_from(braw.get("BoxExtent"))
        bounds_min = [rnum(origin[i] - extent[i]) for i in range(3)] if origin and extent else None
        bounds_max = [rnum(origin[i] + extent[i]) for i in range(3)] if origin and extent else None
        inv_b = item.get("bounds") or {}
        bounds_match = None
        if bounds_min and inv_b.get("min") and inv_b.get("max"):
            bounds_match = all(abs(bounds_min[i] - inv_b["min"][i]) <= 0.05 and abs(bounds_max[i] - inv_b["max"][i]) <= 0.05 for i in range(3))
        # nanite
        nr = rd.get("NaniteResources") or {}
        nanite = {
            "inventory_flag": item.get("nanite"),
            "raw_num_input_triangles": nr.get("NumInputTriangles"),
            "raw_num_input_vertices": nr.get("NumInputVertices"),
            "raw_num_root_pages": nr.get("NumRootPages"),
            "raw_num_clusters": nr.get("NumClusters"),
            "raw_streamable_pages_element_count": (nr.get("StreamablePages") or {}).get("ElementCount") if isinstance(nr.get("StreamablePages"), dict) else None,
            "raw_resource_flags": nr.get("ResourceFlags"),
        }
        # sockets
        sockets = []
        if pkg is not None:
            for se in pkg.get("exports") or []:
                if se["t"] != "StaticMeshSocket":
                    continue
                sp = (se.get("data") or {}).get("Properties") or {}
                sockets.append({
                    "export_name": se["n"],
                    "socket_name": sp.get("SocketName"),
                    "relative_location": vec3_from(sp.get("RelativeLocation"), default=[0.0, 0.0, 0.0]),
                    "relative_rotation": rot_from(sp.get("RelativeRotation")),
                    "relative_scale": scale_from(sp.get("RelativeScale3D")),
                    "properties": normalize_scene_value(sp),
                })
        # collision / BodySetup
        body_setups = []
        if pkg is not None:
            for be in pkg.get("exports") or []:
                if be["t"] != "BodySetup":
                    continue
                bp = (be.get("data") or {}).get("Properties") or {}
                agg = bp.get("AggGeom") if isinstance(bp.get("AggGeom"), dict) else {}
                elem_counts = {k: len(v) for k, v in sorted(agg.items()) if isinstance(v, list)}
                di = bp.get("DefaultInstance") if isinstance(bp.get("DefaultInstance"), dict) else {}
                body_setups.append({
                    "export_name": be["n"],
                    "agg_geom_counts": elem_counts,
                    "collision_trace_flag": bp.get("CollisionTraceFlag") or di.get("CollisionTraceFlag"),
                    "total_elements": sum(elem_counts.values()),
                    "has_default_instance": bool(bp.get("DefaultInstance")),
                })
        # material slots
        raw_slots = raw_props.get("StaticMaterials") or []
        inv_mats = item.get("materials") or []
        slots = []
        for i, sm in enumerate(raw_slots):
            if not isinstance(sm, dict):
                continue
            mi_ref = sm.get("MaterialInterface")
            tr = texture_ref_record(mi_ref) if isinstance(mi_ref, dict) else None
            inv_slot = inv_mats[i] if i < len(inv_mats) else {}
            resolved = None
            if tr:
                resolved = mat_by_ap.get(tr.get("asset_path")) or mat_by_name.get(tr.get("name"))
            if mi_ref is None:
                resolution = "null"
            elif resolved:
                resolution = "game_inventory"
            elif tr and (tr.get("asset_path") or "").startswith("/Engine/"):
                resolution = "engine_default"
            else:
                resolution = "unresolved"
            uv = sm.get("UVChannelData") if isinstance(sm.get("UVChannelData"), dict) else {}
            slots.append({
                "slot_index": i,
                "slot_name": sm.get("MaterialSlotName"),
                "imported_slot_name": sm.get("ImportedMaterialSlotName"),
                "model_inventory_slot": inv_slot.get("slot"),
                "model_inventory_material": inv_slot.get("material"),
                "material_ref": tr,
                "resolution": resolution,
                "resolved_material_name": resolved.get("name") if resolved else (tr.get("name") if tr else None),
                "resolved_asset_path": resolved.get("asset_path") if resolved else (tr.get("asset_path") if tr else None),
                "resolved_class": resolved.get("class") if resolved else (tr.get("class") if tr else None),
                "uv_density_override": bool(uv.get("bOverrideDensities")),
            })
        inv_slot_names = [x.get("slot") for x in inv_mats]
        raw_slot_names = [s.get("slot_name") for s in slots]
        glb_compact = None
        if glb is not None:
            glb_compact = dict(glb)
            glb_compact.pop("primitive_details", None)
            glb_compact["primitives_detail"] = glb.get("primitive_details")
        rec = {
            "name": item["name"], "asset_path": ap, "raw_package": item.get("path"), "class": item.get("class"),
            "raw_package_found": raw_sm is not None,
            "conversion": conv,
            "payload_check": payload_check,
            "glb": glb_compact,
            "glb_error": glb_error,
            "model_inventory_stats": {
                "triangles": item.get("triangles"), "vertices": item.get("vertices"),
                "raw_lods": item.get("rawLods"), "lod_triangles": item.get("lodTriangles"),
                "nanite": item.get("nanite"),
            },
            "raw_lod_count": len(raw_lods),
            "raw_lods": lod_records,
            "raw_lod_triangles": raw_lod_triangles,
            "raw_lod0_triangles": raw_lod_triangles[0] if raw_lod_triangles else None,
            "inventory_lod_triangles_match_raw": (item.get("lodTriangles") == raw_lod_triangles) if raw_lods else None,
            "inventory_triangles_lod_index": (
                raw_lod_triangles.index(item.get("triangles")) if item.get("triangles") in raw_lod_triangles else None
            ),
            "glb_triangles_lod_index": (
                raw_lod_triangles.index(glb.get("triangles")) if glb is not None and glb.get("triangles") in raw_lod_triangles else None
            ),
            "glb_triangles_match_inventory": (glb.get("triangles") == item.get("triangles")) if glb is not None else None,
            "glb_vertices_match_inventory": (glb.get("vertices") == item.get("vertices")) if glb is not None else None,
            "model_inventory_vertices": item.get("vertices"),
            "glb_vertices": glb.get("vertices") if glb else None,
            "bounds": {
                "raw_origin": origin, "raw_box_extent": extent, "raw_sphere_radius": rnum(braw.get("SphereRadius")) if braw.get("SphereRadius") is not None else None,
                "min": bounds_min, "max": bounds_max,
                "inventory_min": inv_b.get("min"), "inventory_max": inv_b.get("max"),
                "matches_inventory": bounds_match,
            },
            "extended_bounds_present": "ExtendedBounds" in raw_props,
            "nanite": nanite,
            "material_slots": slots,
            "material_slot_count": len(slots),
            "model_inventory_material_slot_count": len(inv_mats),
            "material_slot_names_match_model_inventory": raw_slot_names == inv_slot_names if raw_slots else None,
            "sockets": sorted(sockets, key=lambda s: (s.get("socket_name") or "", s.get("export_name") or "")),
            "body_setup_count": len(body_setups),
            "body_setups": body_setups,
            "raw_package_export_classes": sorted_counts(e["t"] for e in (pkg.get("exports") or [])) if pkg else {},
        }
        meshes.append(rec)
    glb_agg = aggregate_glb_audit(meshes)
    glb_tri_mis = [m["name"] for m in meshes if m.get("glb_triangles_match_inventory") is False]
    glb_vert_mis = [
        {"name": m["name"], "inventory_vertices": m["model_inventory_vertices"], "glb_vertices": m["glb_vertices"],
         "delta": (m["glb_vertices"] - m["model_inventory_vertices"]) if m.get("glb_vertices") is not None and m.get("model_inventory_vertices") is not None else None}
        for m in meshes if m.get("glb_vertices_match_inventory") is False
    ]
    non_lod0 = [
        {"name": m["name"], "model_inventory_triangles": m["model_inventory_stats"]["triangles"],
         "glb_triangles": (m["glb"] or {}).get("triangles"),
         "triangles_lod_index": m.get("inventory_triangles_lod_index"),
         "raw_lod_triangles": m["raw_lod_triangles"]}
        for m in meshes if m.get("inventory_triangles_lod_index") not in (None, 0)
    ]
    slot_counts = collections.Counter()
    null_slots = []
    engine_slots = []
    unresolved_slots = []
    for m in meshes:
        for s in m["material_slots"]:
            slot_counts[s["resolution"]] += 1
            if s["resolution"] == "null":
                null_slots.append({"mesh": m["name"], "slot": s["slot_name"]})
            elif s["resolution"] == "engine_default":
                engine_slots.append({"mesh": m["name"], "slot": s["slot_name"], "material": s["material_ref"]})
            elif s["resolution"] == "unresolved":
                unresolved_slots.append({"mesh": m["name"], "slot": s["slot_name"], "material": s["material_ref"]})
    socket_meshes = [
        {"mesh": m["name"], "socket_count": len(m["sockets"]), "socket_names": [s.get("socket_name") for s in m["sockets"]]}
        for m in meshes if m["sockets"]
    ]
    summary = {
        "count": len(meshes),
        "converted_payloads": sum(1 for m in meshes if m["conversion"]["status"] == "converted"),
        "conversion_bytes": sum(m["conversion"].get("bytes") or 0 for m in meshes),
        "payload_checks": {
            "checked": sum(1 for m in meshes if m.get("payload_check") is not None),
            "all_ok": all(m["payload_check"]["exists"] and m["payload_check"]["bytes_match"] and m["payload_check"]["sha256_match"] for m in meshes if m.get("payload_check") is not None) if any(m.get("payload_check") is not None for m in meshes) else False,
            "failed": sorted(m["name"] for m in meshes if m.get("payload_check") is not None and not (m["payload_check"]["exists"] and m["payload_check"]["bytes_match"] and m["payload_check"]["sha256_match"])),
        },
        "missing_raw_packages": sorted(missing_raw),
        "raw_lod_count_histogram": sorted_counts(str(m["raw_lod_count"]) for m in meshes),
        "multi_lod_meshes": sorted(m["name"] for m in meshes if m["raw_lod_count"] > 1),
        "raw_lod0_triangles_total": sum(m.get("raw_lod0_triangles") or 0 for m in meshes),
        "raw_all_lods_triangles_total": sum(sum(m["raw_lod_triangles"]) for m in meshes),
        "model_inventory_triangles_total": sum(m["model_inventory_stats"].get("triangles") or 0 for m in meshes),
        "glb_triangles_total": sum((m.get("glb") or {}).get("triangles") or 0 for m in meshes),
        "nanite": {
            "model_inventory_true": sum(1 for m in meshes if m["model_inventory_stats"].get("nanite")),
            "raw_num_input_triangles_positive": sum(1 for m in meshes if (m.get("nanite", {}).get("raw_num_input_triangles") or 0) > 0),
            "raw_num_root_pages_positive": sum(1 for m in meshes if (m.get("nanite", {}).get("raw_num_root_pages") or 0) > 0),
        },
        "glb_audit": glb_agg,
        "glb_vs_inventory_triangle_mismatches": sorted(glb_tri_mis),
        "glb_vs_inventory_vertex_mismatches": glb_vert_mis,
        "non_lod0_conversions": non_lod0,
        "inventory_lod_triangles_vs_raw_mismatches": sorted(m["name"] for m in meshes if m.get("inventory_lod_triangles_match_raw") is False),
        "material_slot_resolution": {k: slot_counts[k] for k in sorted(slot_counts)},
        "null_material_slots": null_slots,
        "engine_default_material_slots": engine_slots,
        "unresolved_material_slots": unresolved_slots,
        "material_slot_names_mismatch_model_inventory": sorted(m["name"] for m in meshes if m.get("material_slot_names_match_model_inventory") is False),
        "meshes_with_sockets": socket_meshes,
        "total_sockets": sum(len(m["sockets"]) for m in meshes),
        "collision": {
            "meshes_with_body_setup": sum(1 for m in meshes if m["body_setup_count"]),
            "body_setup_exports": sum(m["body_setup_count"] for m in meshes),
            "total_elements": sum(b["total_elements"] for m in meshes for b in m["body_setups"]),
            "meshes_without_body_setup": sorted(m["name"] for m in meshes if not m["body_setup_count"]),
        },
        "bounds": {
            "raw_matches_inventory": sum(1 for m in meshes if m["bounds"].get("matches_inventory") is True),
            "mismatches": sorted(m["name"] for m in meshes if m["bounds"].get("matches_inventory") is False),
            "not_checked": sorted(m["name"] for m in meshes if m["bounds"].get("matches_inventory") is None),
        },
    }
    return {
        "summary": summary,
        "items": meshes,
        "issues": {
            "missing_raw_packages": sorted(missing_raw),
            "glb_errors": [{"mesh": m["name"], "error": m["glb_error"]} for m in meshes if m.get("glb_error")],
        },
    }


def build_skeleton_animation_audit(raw: RawDump, model_inventory: dict, cutins: dict, cameras: dict, meshes_section: dict):
    skel_classes = [
        "SkeletalMesh", "Skeleton", "PhysicsAsset", "AnimSequence", "AnimMontage", "AnimBlueprint",
        "BlendSpace", "BlendSpace1D", "AnimBlueprintGeneratedClass", "SkeletalMeshComponent", "SkeletalMeshLODSettings",
        "PaperZDAnimationComponent", "PaperZDAnimSequence", "PaperZDAnimBPGeneratedClass",
    ]
    anim_classes = [
        "BCS_FamAnimationDataAsset", "CurveFloat", "CurveVector", "CurveLinearColor", "CurveLinearColorAtlas",
        "CameraRigAsset", "CameraShakeAsset", "CameraAsset", "LevelSequence", "MovieScene", "WidgetAnimation",
        "MovieSceneSkeletalAnimationTrack", "MovieSceneSkeletalAnimationSection", "AnimBoneCompressionSettings",
        "AnimBoneCompressionCodec_ACL", "AnimCurveCompressionSettings", "AnimCurveCompressionCodec_ACL",
        "NiagaraSystem", "NiagaraComponent", "PaperFlipbook", "PaperFlipbookComponent", "PaperFlipbookActor",
        "PaperSprite", "PaperSpriteComponent",
    ]
    all_classes = sorted(set(skel_classes + anim_classes))
    counts = {
        cls: {"game_exports": raw.game_class_counts.get(cls, 0), "engine_exports": raw.engine_class_counts.get(cls, 0)}
        for cls in all_classes
    }
    # list every export for animation-related classes (package asset path, name, class)
    export_index = collections.defaultdict(list)
    export_index_raw = collections.defaultdict(list)
    for bucket, label in ((raw.game_exports_by_class, "game"), (raw.engine_exports_by_class, "engine")):
        for cls in all_classes:
            for o, e in bucket.get(cls, []):
                name = (e.get("data") or {}).get("Name") or e["n"]
                export_index[cls].append([raw.package_asset_path.get(o["path"]), name, "g" if label == "game" else "e"])
                export_index_raw[cls].append((label, raw.package_asset_path.get(o["path"]) or "", e["n"]))
    for cls in export_index:
        order = sorted(range(len(export_index[cls])), key=lambda i: export_index_raw[cls][i])
        export_index[cls] = [export_index[cls][i] for i in order]
    # skeletal mesh components: confirm no mesh set anywhere in raw
    skeletal_components = []
    for o, e in raw.game_exports_by_class.get("SkeletalMeshComponent", []):
        pr = (e.get("data") or {}).get("Properties") or {}
        skeletal_components.append({
            "package": raw.package_asset_path.get(o["path"]), "export_name": e["n"],
            "skeletal_mesh_ref": ref_compact(pr.get("SkeletalMesh")),
            "has_skeletal_mesh": isinstance(pr.get("SkeletalMesh"), dict),
            "anim_class_ref": ref_compact(pr.get("AnimClass")),
            "mesh_property_keys": sorted(k for k in pr.keys() if "Mesh" in k or "Anim" in k),
        })
    # curves list (unique packages) and widget animations list
    def class_packages(cls, limit=None):
        seen = {}
        for pkg, name, origin in export_index.get(cls, []):
            if origin != "g":
                continue
            seen.setdefault((pkg, name), {"package": pkg, "name": name})
        out = sorted(seen.values(), key=lambda x: (x["package"] or "", x["name"] or ""))
        return out[:limit] if limit else out
    curve_packages = {cls: class_packages(cls) for cls in ("CurveFloat", "CurveVector", "CurveLinearColor", "CurveLinearColorAtlas")}
    widget_animations = class_packages("WidgetAnimation")
    movie_scenes = class_packages("MovieScene")
    level_sequences = class_packages("LevelSequence")
    # PaperZD components list
    paperzd_components = [
        {"package": pkg, "name": name, "origin": "game" if origin == "g" else "engine"}
        for pkg, name, origin in export_index.get("PaperZDAnimationComponent", [])
    ]
    glb_sum = meshes_section.get("summary", {}).get("glb_audit", {})
    fam_sum = cutins.get("fam_animation_summary", {})
    conclusion = {
        "skeletal_3d_meshes_in_game": counts["SkeletalMesh"]["game_exports"],
        "skeletons_in_game": counts["Skeleton"]["game_exports"],
        "anim_sequences_in_game": counts["AnimSequence"]["game_exports"],
        "anim_montages_in_game": counts["AnimMontage"]["game_exports"],
        "anim_blueprints_in_game": counts["AnimBlueprint"]["game_exports"],
        "physics_assets_in_game": counts["PhysicsAsset"]["game_exports"],
        "all_89_game_meshes_are_static": meshes_section.get("summary", {}).get("count") == 89 and counts["SkeletalMesh"]["game_exports"] == 0,
        "glb_skins_total": glb_sum.get("skins"),
        "glb_animations_total": glb_sum.get("animations"),
        "glb_has_joints_or_weights_attribute": any("JOINTS" in k or "WEIGHTS" in k for k in (glb_sum.get("attribute_presence") or {})),
        "paper_fam_animation_data_assets": fam_sum.get("count", 0),
        "paper_fam_animation_backends": fam_sum.get("by_kind", {}),
        "conclusion": (
            "The shipped game has no skeletal 3D character content: zero game SkeletalMesh/Skeleton/PhysicsAsset/AnimSequence/AnimMontage/AnimBlueprint/BlendSpace exports; all 89 static-mesh GLBs have skins=0, animations=0 and no JOINTS_0/WEIGHTS_0 attributes (no skin weights or bones). "
            "The two SkeletalMeshComponent exports have no SkeletalMesh assigned. Character/Fam/cut-in animation is 2D Paper2D (74 PaperFlipbook assets, 527 PaperSprite assets) and media (85 movies, 11 comic-movie data assets) driven by 83 BCS_FamAnimationDataAsset assets and PaperZDAnimationComponent/Chobi commands. "
            "3D motion comes from camera rigs/shakes, LevelSequences (LS_GlassShuffle, LS_PukePlayer), curve assets, widget animations and map component transforms, not skeletal animation."
        ),
    }
    return {
        "class_counts": counts,
        "export_index_format": ["package", "name", "origin"],
        "export_index_origin_codes": {"g": "game", "e": "engine"},
        "export_index": {cls: export_index.get(cls, []) for cls in sorted(export_index)},
        "skeletal_mesh_components": skeletal_components,
        "paperzd_animation_components": paperzd_components,
        "curves": curve_packages,
        "widget_animations": widget_animations,
        "movie_scenes": movie_scenes,
        "level_sequences": level_sequences,
        "glb_audit": glb_sum,
        "summary": conclusion,
        "cross_references": {
            "fam_animation_assets": "cutins.fam_animation_data_assets",
            "flipbooks": "flipbooks.items",
            "sprites": "sprites.items",
            "camera_rigs_and_shakes_and_level_sequences": "cameras",
            "movies": "movies.items",
        },
    }


# ---------------------------------------------------------------------------
# Cooked map scene composition (22 .umap packages)
# ---------------------------------------------------------------------------

LIGHT_COMPONENT_CLASSES = {
    "SpotLightComponent": "spot",
    "PointLightComponent": "point",
    "DirectionalLightComponent": "directional",
    "SkyLightComponent": "sky",
    "RectLightComponent": "rect",
}
CAMERA_COMPONENT_CLASSES = ("CameraComponent", "GameplayCameraComponent", "BCS_FaceCameraComponent")
NON_SCENE_COMPONENT_CLASSES = ("NavigationSystemConfig", "NavigationSystemModuleConfig")
STRUCTURAL_COMPONENT_KEYS = frozenset({
    "AttachParent", "AttachSocketName", "RelativeLocation", "RelativeRotation", "RelativeScale3D",
    "AbsoluteLocation", "AbsoluteRotation", "AbsoluteScale", "CreationMethod",
    "UCSSerializationIndex", "bNetAddressable", "BodyInstance",
})
BP_COMPONENT_CLASSES = (
    "StaticMeshComponent", "PaperFlipbookComponent", "PaperSpriteComponent",
    "NiagaraComponent", "WidgetComponent", "AudioComponent", "MediaSoundComponent",
)
BP_OTHER_COMPONENT_CLASSES = ("NiagaraComponent", "WidgetComponent", "AudioComponent", "MediaSoundComponent")


def _map_ref_parts(ref):
    """Parse a {ObjectName,ObjectPath} raw reference into compact parts."""
    if not isinstance(ref, dict):
        return None
    on = ref.get("ObjectName")
    if not isinstance(on, str):
        return None
    cls, inner = parse_ref(on)
    leaf = inner.rsplit(".", 1)[-1] if isinstance(inner, str) else None
    op = ref.get("ObjectPath")
    base, index = None, None
    if isinstance(op, str):
        b, _, t = op.rpartition(".")
        if b and t.isdigit():
            base = b
            index = int(t)
        else:
            base = op.split(".", 1)[0]
    return {"class": cls, "inner": inner, "leaf": leaf, "base": base, "index": index, "raw_path": op}


def material_lookup_tables(materials):
    """Return (by_asset_path, by_name) for Material + MIC interface assets (no MaterialFunction)."""
    by_ap = {}
    by_name = collections.defaultdict(list)
    for m in materials:
        if m.get("class") == "MaterialFunction":
            continue
        if m.get("asset_path"):
            by_ap[m["asset_path"]] = m
        if m.get("name"):
            by_name[m["name"]].append(m)
    chosen = {}
    for name, lst in by_name.items():
        lst2 = sorted(lst, key=lambda x: (
            not (x.get("asset_path") or "").startswith("/Game/"),
            x.get("class") != "Material",
            x.get("asset_path") or "",
        ))
        chosen[name] = lst2[0]
    return by_ap, chosen


def material_compact(m):
    if not m:
        return None
    p79 = m.get("p79") or {}
    return {
        "name": m.get("name"), "class": m.get("class"), "asset_path": m.get("asset_path"),
        "p79_category": p79.get("category"), "p79_fidelity_level": p79.get("fidelity_level"),
    }


def _component_kind(cls):
    if cls in LIGHT_COMPONENT_CLASSES:
        return "light"
    if cls in CAMERA_COMPONENT_CLASSES:
        return "camera"
    return {
        "PostProcessComponent": "post_process",
        "StaticMeshComponent": "static_mesh",
        "PaperFlipbookComponent": "flipbook",
        "PaperSpriteComponent": "sprite",
        "SkeletalMeshComponent": "skeletal_mesh",
        "NiagaraComponent": "niagara",
        "WidgetComponent": "widget",
        "AudioComponent": "audio",
        "MediaSoundComponent": "audio",
        "BoxComponent": "collision",
        "CapsuleComponent": "collision",
        "BrushComponent": "collision",
        "SceneComponent": "scene",
        "ArrowComponent": "gizmo",
        "BillboardComponent": "gizmo",
    }.get(cls, "other")


def _body_instance_compact(bi):
    if not isinstance(bi, dict):
        return None
    out = {}
    if "CollisionEnabled" in bi:
        out["collision_enabled"] = short_enum(bi.get("CollisionEnabled"))
    if "CollisionProfileName" in bi:
        out["collision_profile"] = bi.get("CollisionProfileName")
    if "bSimulatePhysics" in bi:
        out["simulate_physics"] = bi.get("bSimulatePhysics")
    if "MassInKgOverride" in bi:
        out["mass_in_kg_override"] = bi.get("MassInKgOverride")
    resp = bi.get("CollisionResponses")
    if isinstance(resp, dict) and isinstance(resp.get("ResponseArray"), list):
        out["collision_response_count"] = len(resp["ResponseArray"])
    return out or None


def _map_group(map_name):
    if map_name == "Entry":
        return "engine_entry"
    if map_name == "Boot":
        return "boot"
    if map_name == "LV_Sandbox_MainGame":
        return "main_game_persistent_world"
    if map_name.startswith("LV_Sandbox_"):
        return "main_game_streaming_level"
    return "other"


def build_maps_section(raw: RawDump, meshes_section: dict, flipbooks: list, sprites: list, materials: list, mids: list, tex_ctx=None):
    """Resolve all 22 cooked maps: actors, template-merged components, world transforms,
    renderables, lights, post-process, cameras, streaming levels and MIDs."""
    mesh_by_ap = {m.get("asset_path"): m for m in meshes_section["items"] if m.get("asset_path")}
    mesh_by_name = {}
    for m in meshes_section["items"]:
        mesh_by_name.setdefault(m["name"], m)
    fb_by_ap = {f.get("asset_path"): f for f in flipbooks if f.get("asset_path")}
    fb_by_name = {}
    for f in flipbooks:
        fb_by_name.setdefault(f["name"], f)
    sp_by_ap = {s.get("asset_path"): s for s in sprites if s.get("asset_path")}
    sp_by_name = {}
    for s in sprites:
        sp_by_name.setdefault(s["name"], s)
    mat_by_ap, mat_by_name = material_lookup_tables(materials)
    mid_by_map_index = collections.defaultdict(dict)
    mid_by_map_leaf = collections.defaultdict(lambda: collections.defaultdict(list))
    for m in mids:
        mid_by_map_index[m["map"]][m["export_index"]] = m
        mid_by_map_leaf[m["map"]][m["name"]].append(m)

    def resolve_mat_ref(ref, map_asset_path, map_exports, mid_by_index):
        rp = _map_ref_parts(ref)
        if not rp:
            return None
        if rp["base"] == map_asset_path and rp["index"] is not None and rp["index"] in mid_by_index:
            mid = mid_by_index[rp["index"]]
            par = mid.get("parent") or {}
            pm = mat_by_ap.get(par.get("asset_path")) or mat_by_name.get(par.get("name"))
            out = {
                "resolved": pm is not None, "kind": "mid", "name": mid["name"], "export_index": rp["index"],
                "parent": par.get("name"), "parent_class": par.get("class"), "parent_asset_path": par.get("asset_path"),
                "in_material_inventory": pm is not None,
            }
            if pm:
                out.update({
                    "parent_material": pm["name"], "parent_material_class": pm.get("class"),
                    "p79_category": (pm.get("p79") or {}).get("category"),
                    "p79_fidelity_level": (pm.get("p79") or {}).get("fidelity_level"),
                })
            return out
        m = mat_by_ap.get(rp["base"]) if rp["base"] else None
        if m is None and rp["leaf"]:
            m = mat_by_name.get(rp["leaf"])
        if m:
            return {"resolved": True, "kind": "material", **material_compact(m), "in_material_inventory": True}
        ap = rp["base"]
        raw_pkg = raw.by_asset_path.get(ap) if ap else None
        raw_cls = None
        underlying = None
        if raw_pkg is not None:
            exps = raw_pkg.get("exports") or []
            rexp = None
            if rp["index"] is not None and 0 <= rp["index"] < len(exps):
                rexp = exps[rp["index"]]
            if rexp is None:
                rexp = next((x for x in exps if (x.get("data") or {}).get("Name") == rp["leaf"]), None)
            if rexp is not None:
                raw_cls = rexp["t"]
                rpr = (rexp.get("data") or {}).get("Properties") or {}
                mr = rpr.get("Material")
                if isinstance(mr, dict):
                    mrp = _map_ref_parts(mr)
                    um = (mat_by_ap.get(mrp["base"]) if mrp else None) or mat_by_name.get(mrp["leaf"] if mrp else None)
                    if um:
                        underlying = material_compact(um)
                        underlying["raw_ref"] = mrp["raw_path"]
        is_blendable = bool(raw_cls and ("Blendable" in raw_cls or "PostProcess" in raw_cls))
        if is_blendable:
            kind = "custom_blendable_asset"
        elif raw_pkg is not None and (ap or "").startswith("/Engine/"):
            kind = "engine_raw_asset"
        else:
            kind = "unresolved"
        out = {
            "resolved": False, "kind": kind, "name": rp["leaf"] or rp["inner"], "class": rp["class"],
            "asset_path": ap, "in_material_inventory": False,
            "raw_asset_in_raw": raw_pkg is not None, "raw_asset_class": raw_cls,
            "engine_asset_in_raw": bool(ap and ap.startswith("/Engine/") and raw_pkg is not None),
        }
        if underlying:
            out["underlying_material"] = underlying
        return out

    def normalize_map_value(value, map_asset_path, map_exports, mid_by_index):
        if isinstance(value, dict):
            if "ObjectName" in value and isinstance(value.get("ObjectName"), str):
                rp = _map_ref_parts(value)
                out = {"ref": rp["leaf"] or rp["inner"], "type": rp["class"]}
                if rp["base"] == map_asset_path and rp["index"] is not None and 0 <= rp["index"] < len(map_exports):
                    idx = rp["index"]
                    exp = map_exports[idx]
                    out["map_export_index"] = idx
                    out["export_class"] = exp["t"]
                    if idx in mid_by_index:
                        mid = mid_by_index[idx]
                        par = mid.get("parent") or {}
                        pm = mat_by_ap.get(par.get("asset_path")) or mat_by_name.get(par.get("name"))
                        out["mid"] = {
                            "name": mid["name"], "parent": par.get("name"),
                            "parent_resolved": pm is not None, "parent_material": pm.get("name") if pm else None,
                            "p79_category": (pm.get("p79") or {}).get("category") if pm else None,
                            "p79_fidelity_level": (pm.get("p79") or {}).get("fidelity_level") if pm else None,
                        }
                elif rp["base"]:
                    out["asset_path"] = rp["base"]
                extras = {k: normalize_map_value(v, map_asset_path, map_exports, mid_by_index) for k, v in value.items() if k not in ("ObjectName", "ObjectPath")}
                if extras:
                    out["extra"] = extras
                return out
            return {k: normalize_map_value(v, map_asset_path, map_exports, mid_by_index) for k, v in value.items()}
        if isinstance(value, list):
            return [normalize_map_value(v, map_asset_path, map_exports, mid_by_index) for v in value]
        if isinstance(value, str):
            return short_enum(value)
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value

    def normalize_settings(settings, map_asset_path, map_exports, mid_by_index):
        if not isinstance(settings, dict):
            return None, []
        s = dict(settings)
        wb = s.pop("WeightedBlendables", None)
        arr = None
        if isinstance(wb, dict):
            arr = wb.get("Array")
        elif isinstance(wb, list):
            arr = wb
        blendables = []
        for ent in arr or []:
            if isinstance(ent, dict) and isinstance(ent.get("Object"), dict):
                blendables.append({"weight": ent.get("Weight"), "material": resolve_mat_ref(ent["Object"], map_asset_path, map_exports, mid_by_index)})
        out = normalize_map_value(s, map_asset_path, map_exports, mid_by_index)
        if wb is not None:
            out["WeightedBlendables"] = blendables
        return out, blendables

    # ---------- first pass: map packages, world streaming, raw actors/components ----------
    map_pkgs = [o for o in raw.packages if o["path"].endswith(".umap")]
    map_pkgs.sort(key=lambda o: Path(o["path"]).stem)
    map_names = {Path(o["path"]).stem for o in map_pkgs}
    streamed_by = collections.defaultdict(list)
    stream_links_total = 0
    stream_links_missing = []

    for o in map_pkgs:
        mn = Path(o["path"]).stem
        map_ap = raw.package_asset_path.get(o["path"])
        exports = o.get("exports") or []
        world_exp = next((e for e in exports if e["t"] == "World"), None)
        if world_exp is None:
            continue
        wd = world_exp.get("data") or {}
        for sref in wd.get("StreamingLevels") or []:
            if not isinstance(sref, dict):
                continue
            rp = _map_ref_parts(sref)
            if not rp or rp["index"] is None or not (0 <= rp["index"] < len(exports)):
                continue
            se = exports[rp["index"]]
            sp = (se.get("data") or {}).get("Properties") or {}
            wa = sp.get("WorldAsset") if isinstance(sp.get("WorldAsset"), dict) else {}
            ap = strip_assetpathname(wa.get("AssetPathName"))
            if not ap:
                # fall back to inner object name of the ref (AssetPathName style)
                ap = None
            target = ap.rsplit("/", 1)[-1] if ap else None
            stream_links_total += 1
            exists = bool(ap and ap in raw.by_asset_path and target in map_names)
            if not exists:
                stream_links_missing.append({"world": mn, "export": se["n"], "world_asset": wa})
            rec = {
                "world": mn, "world_asset_path": map_ap,
                "streaming_export": se["n"], "streaming_export_index": rp["index"], "streaming_class": se["t"],
                "map": target, "map_asset_path": ap, "target_exists": exists,
                "always_loaded": se["t"] == "LevelStreamingAlwaysLoaded",
                "dynamic": se["t"] == "LevelStreamingDynamic",
                "locked": bool(sp.get("bLocked", False)),
                "level_color": clean_props(sp.get("LevelColor")) if isinstance(sp.get("LevelColor"), dict) else None,
            }
            if target:
                streamed_by[target].append(rec)

    maps = []
    usage = {
        "meshes": collections.defaultdict(lambda: {"placements": [], "maps": []}),
        "flipbooks": collections.defaultdict(lambda: {"placements": [], "maps": []}),
        "sprites": collections.defaultdict(lambda: {"placements": [], "maps": []}),
        "materials": collections.defaultdict(lambda: {"references": [], "maps": []}),
        "other_assets": {},
        "engine_mesh_placements": [],
    }
    issues = {
        "unresolved_component_templates": [],
        "unresolved_actor_templates": [],
        "unresolved_attach_parents": [],
        "attach_cycles": [],
        "unresolved_meshes": [],
        "unresolved_flipbooks": [],
        "unresolved_sprites": [],
        "unresolved_material_refs": [],
        "unresolved_mid_parents": [],
        "engine_mesh_placements": [],
        "stream_links_missing": stream_links_missing,
        "level_actor_list_mismatches": [],
        "socket_attachments": [],
        "post_process_blendables": [],
        "components_without_asset_ref": [],
    }
    all_configs = {
        "actor_template_resolution": collections.Counter(),
        "component_template_resolution": collections.Counter(),
        "socket_attachments": [],
    }

    for o in sorted(map_pkgs, key=lambda x: (Path(x["path"]).stem)):
        mn = Path(o["path"]).stem
        map_ap = raw.package_asset_path.get(o["path"])
        exports = o.get("exports") or []
        is_game = bool(o.get("_is_game"))
        world_exp = next((e for e in exports if e["t"] == "World"), None)
        wd = (world_exp.get("data") or {}) if world_exp else {}
        mid_by_index = mid_by_map_index.get(mn, {})

        # --- streaming levels declared by this world ---
        streaming_levels = []
        for sref in wd.get("StreamingLevels") or []:
            if not isinstance(sref, dict):
                continue
            rp = _map_ref_parts(sref)
            if not rp or rp["index"] is None or not (0 <= rp["index"] < len(exports)):
                continue
            se = exports[rp["index"]]
            sp = (se.get("data") or {}).get("Properties") or {}
            wa = sp.get("WorldAsset") if isinstance(sp.get("WorldAsset"), dict) else {}
            ap = strip_assetpathname(wa.get("AssetPathName"))
            target = ap.rsplit("/", 1)[-1] if ap else None
            streaming_levels.append({
                "export_name": se["n"], "export_index": rp["index"], "class": se["t"],
                "map": target, "asset_path": ap, "sub_path": wa.get("SubPathString"),
                "target_exists": bool(ap and ap in raw.by_asset_path and target in map_names),
                "always_loaded": se["t"] == "LevelStreamingAlwaysLoaded",
                "dynamic": se["t"] == "LevelStreamingDynamic",
                "locked": bool(sp.get("bLocked", False)),
                "level_color": clean_props(sp.get("LevelColor")) if isinstance(sp.get("LevelColor"), dict) else None,
            })

        # --- actor exports and component children ---
        actors_raw = []
        comp_by_actor = collections.defaultdict(list)
        for j, e in enumerate(exports):
            d = e.get("data") or {}
            on = (d.get("Outer") or {}).get("ObjectName")
            if not isinstance(on, str) or ":" not in on:
                continue
            tail = on.split(":", 1)[1].rstrip("'")
            if tail == "PersistentLevel":
                if e["t"] not in ("Model", "Level"):
                    actors_raw.append((j, e))
            else:
                parts = tail.split(".")
                if len(parts) >= 2 and parts[0] == "PersistentLevel" and e["t"] not in NON_SCENE_COMPONENT_CLASSES:
                    comp_by_actor[parts[1]].append((j, e))

        # level actor list cross-check
        lev_exp = next((e for e in exports if e["t"] == "Level"), None)
        lev_d = (lev_exp.get("data") or {}) if lev_exp else {}
        listed_raw = lev_d.get("Actors") or []
        listed_names = []
        for a in listed_raw:
            if not isinstance(a, dict):
                continue
            rp = _map_ref_parts(a)
            inner = rp["inner"] if rp else ""
            tail = inner.split(":", 1)[-1]
            parts = tail.split(".")
            listed_names.append(parts[1] if len(parts) >= 2 and parts[0] == "PersistentLevel" else tail)
        export_actor_names = [(e.get("data") or {}).get("Name") or e["n"] for _, e in actors_raw]
        listed_set, exported_set = set(listed_names), set(export_actor_names)
        unlisted = sorted(exported_set - listed_set)
        listed_not_exported = sorted(listed_set - exported_set)
        # robust: match on export name too (Level.Actors refs use actor export object name)
        if unlisted or listed_not_exported:
            issues["level_actor_list_mismatches"].append({
                "map": mn, "exports": len(export_actor_names), "listed_non_null": len(listed_names),
                "unlisted_exports": unlisted, "listed_not_exported": listed_not_exported,
            })

        # world settings
        ws_actor = next(((j, e) for j, e in actors_raw if e["t"] == "BCS_WorldSettings"), None)
        world_settings = None
        if ws_actor:
            wsd = ws_actor[1].get("data") or {}
            wpr = wsd.get("Properties") or {}
            world_settings = {
                "export_name": wsd.get("Name") or ws_actor[1]["n"],
                "default_game_mode": normalize_map_value(wpr.get("DefaultGameMode"), map_ap, exports, mid_by_index) if isinstance(wpr.get("DefaultGameMode"), dict) else None,
                "main_game_director_class": normalize_map_value(wpr.get("MainGameDirectorClass"), map_ap, exports, mid_by_index) if isinstance(wpr.get("MainGameDirectorClass"), dict) else None,
                "audio_director_class": normalize_map_value(wpr.get("AudioDirectorClass"), map_ap, exports, mid_by_index) if isinstance(wpr.get("AudioDirectorClass"), dict) else None,
                "b_enable_navigation_system": wpr.get("bEnableNavigationSystem"),
                "bookmark_array_entries": len(wpr.get("BookmarkArray") or []) if isinstance(wpr.get("BookmarkArray"), list) else None,
            }

        # actor-level post-process volumes are handled through actor properties
        pp_volume_count = 0
        pp_components_count = 0

        actor_records = []
        map_usage_meshes = set()
        map_usage_fbs = set()
        map_usage_sps = set()

        for actor_idx, ae in actors_raw:
            ad = ae.get("data") or {}
            actor_name = ad.get("Name") or ae["n"]
            actor_cls = ae["t"]
            aprops = ad.get("Properties") or {}
            # actor template
            atpl = None
            if isinstance(ad.get("Template"), dict):
                tpkg, texp, tinfo = resolve_template_ref(raw, ad["Template"])
                all_configs["actor_template_resolution"][tinfo["how"]] += 1
                atpl = {
                    "package_asset_path": tinfo.get("package_asset_path"), "export_name": tinfo.get("export_name"),
                    "export_class": tinfo.get("export_class"), "export_index": tinfo.get("export_index"),
                    "how": tinfo["how"],
                }
                if tinfo["how"] == "unresolved":
                    issues["unresolved_actor_templates"].append({"map": mn, "actor": actor_name, "ref": tinfo.get("ref")})

            comp_entries = comp_by_actor.get(actor_name, [])
            comp_names = [(ce.get("data") or {}).get("Name") or ce["n"] for _, ce in comp_entries]
            comp_name_set = set(comp_names)
            # resolve templates, merge properties
            comp_ctx = {}
            local_mats = {}
            parents = {}
            socket_effects = {}
            for (ci, ce), cname in zip(comp_entries, comp_names):
                cd = ce.get("data") or {}
                cprops = cd.get("Properties") or {}
                ccls = ce["t"]
                tmpl_props = {}
                tmpl_info = None
                if isinstance(cd.get("Template"), dict):
                    tpkg, texp, tinfo = resolve_template_ref(raw, cd["Template"])
                    all_configs["component_template_resolution"][tinfo["how"]] += 1
                    tmpl_info = {
                        "package_asset_path": tinfo.get("package_asset_path"), "export_name": tinfo.get("export_name"),
                        "export_class": tinfo.get("export_class"), "export_index": tinfo.get("export_index"),
                        "how": tinfo["how"],
                    }
                    if texp is not None:
                        tmpl_props = (texp.get("data") or {}).get("Properties") or {}
                    if tinfo["how"] == "unresolved":
                        issues["unresolved_component_templates"].append({"map": mn, "actor": actor_name, "component": cname, "ref": tinfo.get("ref")})
                merged = deep_merge(tmpl_props, cprops)
                comp_ctx[cname] = {
                    "export_index": ci, "class": ccls, "template": tmpl_info, "merged": merged, "own": cprops,
                    "tmpl": tmpl_props, "data": cd,
                }
                lt = local_transform_dict(merged)
                local_mats[cname] = local_matrix(lt["location"], lt["rotation"], lt["scale"])
                # parent resolution
                parent = None
                ap_ref = merged.get("AttachParent")
                if isinstance(ap_ref, dict):
                    rp = _map_ref_parts(ap_ref)
                    target = None
                    if rp and isinstance(rp["inner"], str):
                        tail = rp["inner"].split(":", 1)[-1]
                        parts = tail.split(".")
                        if len(parts) >= 3 and parts[0] == "PersistentLevel" and parts[1] == actor_name:
                            target = ".".join(parts[2:])
                        elif rp["leaf"] in comp_name_set:
                            target = rp["leaf"]
                    if target and target not in comp_name_set:
                        if target.endswith("_GEN_VARIABLE") and target[:-len("_GEN_VARIABLE")] in comp_name_set:
                            target = target[:-len("_GEN_VARIABLE")]
                        elif target.rsplit(".", 1)[-1] in comp_name_set:
                            target = target.rsplit(".", 1)[-1]
                        else:
                            target = None
                    if target is None:
                        issues["unresolved_attach_parents"].append({
                            "map": mn, "actor": actor_name, "component": cname, "attach_parent": rp,
                        })
                    parent = target
                parents[cname] = parent

            # socket attachment pass (after all templates are merged so the parent can appear later in export order)
            socket_effects = {}
            socket_effects_local = {}
            for cname in comp_names:
                merged = comp_ctx[cname]["merged"]
                parent = parents.get(cname)
                sock_name = merged.get("AttachSocketName")
                if parent and isinstance(sock_name, str) and sock_name:
                    pmerged = comp_ctx[parent]["merged"]
                    pmesh_ref = pmerged.get("StaticMesh")
                    pmesh = None
                    if isinstance(pmesh_ref, dict):
                        prp = _map_ref_parts(pmesh_ref)
                        pmesh = (mesh_by_ap.get(prp["base"]) if prp else None) or mesh_by_name.get(prp["leaf"] if prp else None)
                    sock = None
                    if pmesh:
                        sock = next((s for s in pmesh.get("sockets") or [] if s.get("socket_name") == sock_name), None)
                    if sock:
                        lt_s = {"loc": sock.get("relative_location") or [0.0, 0.0, 0.0],
                                "rot": sock.get("relative_rotation") or [0.0, 0.0, 0.0],
                                "scale": sock.get("relative_scale") or [1.0, 1.0, 1.0]}
                        socket_effects_local[cname] = local_matrix(lt_s["loc"], lt_s["rot"], lt_s["scale"])
                        srec = {
                            "map": mn, "actor": actor_name, "component": cname, "parent_component": parent,
                            "parent_mesh": pmesh.get("name"), "socket": sock_name, "socket_resolved": True,
                            "socket_relative_location": lt_s["loc"], "socket_relative_rotation": lt_s["rot"],
                            "socket_relative_scale": lt_s["scale"], "socket_transform_applied_to_world": True,
                        }
                    else:
                        srec = {
                            "map": mn, "actor": actor_name, "component": cname, "parent_component": parent,
                            "parent_mesh": pmesh.get("name") if pmesh else None, "socket": sock_name,
                            "socket_resolved": False, "socket_transform_applied_to_world": False,
                        }
                    socket_effects[cname] = {"socket": sock_name, "resolved": sock is not None, "parent_mesh": srec["parent_mesh"]}
                    issues["socket_attachments"].append(srec)
                    all_configs["socket_attachments"].append(srec)

            # world transforms via attachment chain (row-vector UE transforms)
            world_cache = {}
            visiting = set()

            def get_world(cname, depth=0):
                if cname in world_cache:
                    return world_cache[cname]
                if cname in visiting:
                    issues["attach_cycles"].append({"map": mn, "actor": actor_name, "component": cname})
                    return local_mats[cname]
                visiting.add(cname)
                parent = parents.get(cname)
                lm = local_mats[cname]
                if parent and parent in local_mats:
                    pw = get_world(parent, depth + 1)
                    se = socket_effects.get(cname)
                    if se and se["resolved"]:
                        sm = socket_effects_local.get(cname)
                        if sm is not None:
                            pw = mat_mul(sm, pw)
                    w = mat_mul(lm, pw)
                else:
                    w = lm
                visiting.discard(cname)
                world_cache[cname] = w
                return w

            components = []
            pp_volume_info = None
            actor_props_norm = None
            actor_tags = None
            root_ref = aprops.get("RootComponent")
            root_name = _map_ref_parts(root_ref)["leaf"] if isinstance(root_ref, dict) and _map_ref_parts(root_ref) else None

            # actor-level post-process volume settings
            if actor_cls == "PostProcessVolume":
                pp_volume_count += 1
                s_norm, blendables = normalize_settings(aprops.get("Settings"), map_ap, exports, mid_by_index)
                root_w = world_cache.get(root_name) if root_name else None
                pp_volume_info = {
                    "unbound": aprops.get("bUnbound"), "hidden": aprops.get("bHidden"),
                    "enabled": aprops.get("Enabled"), "priority": aprops.get("Priority"),
                    "blend_weight": aprops.get("BlendWeight"), "blend_radius": aprops.get("BlendRadius"),
                    "brush_type": short_enum(aprops.get("BrushType")),
                    "settings": s_norm,
                    "blendable_materials": blendables,
                    "world_transform": world_transform_dict(root_w) if root_w else None,
                }
                for b in blendables:
                    bm = b.get("material") or {}
                    underlying = bm.get("underlying_material") or {}
                    mname = bm.get("parent_material") if bm.get("kind") == "mid" else (underlying.get("name") if underlying else bm.get("name"))
                    if mname and mname in mat_by_name:
                        usage["materials"][mname]["references"].append({
                            "map": mn, "actor": actor_name, "role": "map_post_process_volume_blendable",
                            "via_mid": bm.get("name") if bm.get("kind") == "mid" else None,
                            "via_custom_blendable": bm.get("name") if underlying else None,
                        })
                        if mn not in usage["materials"][mname]["maps"]:
                            usage["materials"][mname]["maps"].append(mn)
                    elif bm:
                        issues["post_process_blendables"].append({"map": mn, "actor": actor_name, "kind": "volume", "material": bm})

            # actor generic properties: drop structural/component shortcut keys, normalize the rest
            skip_actor_keys = {
                "RootComponent", "DefaultSceneRoot", "BlueprintCreatedComponents", "InstanceComponents",
                "NavigationSystemConfig", "NavigationSystemModuleConfig", "BookmarkArray", "Settings",
                "Brush", "BrushComponent", "SpawnCollisionHandlingMethod", "VolumeGuid", "bHidden",
                "bUnbound", "BrushType",
            }
            comp_index_set = {ctx["export_index"] for ctx in comp_ctx.values()}
            actor_props_clean = {}
            for k, v in aprops.items():
                if k in skip_actor_keys or k in comp_name_set:
                    continue
                # drop references to this actor's own components (serialized variable shortcuts)
                if isinstance(v, dict) and "ObjectName" in v:
                    rp = _map_ref_parts(v)
                    if rp and rp["base"] == map_ap and rp["index"] in comp_index_set:
                        continue
                if isinstance(v, list) and v and all(isinstance(x, dict) and "ObjectName" in x for x in v):
                    if all((_map_ref_parts(x) or {}).get("base") == map_ap and (_map_ref_parts(x) or {}).get("index") in comp_index_set for x in v):
                        continue
                actor_props_clean[k] = normalize_map_value(v, map_ap, exports, mid_by_index)
            actor_props_norm = actor_props_clean or None

            for cname in comp_names:
                ctx = comp_ctx[cname]
                ccls = ctx["class"]
                merged = ctx["merged"]
                w = get_world(cname)
                kind = _component_kind(ccls)
                rec = {
                    "name": cname, "class": ccls, "export_index": ctx["export_index"], "kind": kind,
                    "template": ctx["template"],
                    "attach_parent": parents.get(cname),
                    "attach_socket": merged.get("AttachSocketName") if isinstance(merged.get("AttachSocketName"), str) else None,
                    "creation_method": short_enum(merged.get("CreationMethod")),
                    "mobility": short_enum(merged.get("Mobility")) if merged.get("Mobility") is not None else None,
                    "local": local_transform_dict(merged),
                    "world": world_transform_dict(w),
                }
                se = socket_effects.get(cname)
                if se:
                    rec["attached_via_socket"] = {"socket": se["socket"], "socket_resolved": se["resolved"], "parent_mesh": se["parent_mesh"]}
                elif merged.get("AttachSocketName"):
                    rec["attached_via_socket"] = {"socket": merged.get("AttachSocketName"), "socket_resolved": False, "parent_mesh": None}
                bi = _body_instance_compact(merged.get("BodyInstance"))
                if bi:
                    rec["body_instance"] = bi
                wloc = [rnum(w[3][0]), rnum(w[3][1]), rnum(w[3][2])]

                if kind == "static_mesh":
                    mref = merged.get("StaticMesh")
                    mesh_info = None
                    mesh_rec = None
                    if isinstance(mref, dict):
                        rp = _map_ref_parts(mref)
                        mesh_rec = (mesh_by_ap.get(rp["base"]) if rp else None) or mesh_by_name.get(rp["leaf"] if rp else None)
                        mesh_info = {
                            "name": rp["leaf"] if rp else None, "asset_path": rp["base"] if rp else None,
                            "class": rp["class"] if rp else None,
                            "resolved": mesh_rec is not None,
                            "inventory": mesh_rec is not None,
                            "engine_primitive": bool(rp and (rp["base"] or "").startswith("/Engine/")),
                        }
                        if mesh_rec:
                            conv = mesh_rec.get("conversion") or {}
                            mesh_info["inventory_name"] = mesh_rec["name"]
                            mesh_info["conversion"] = {k: conv.get(k) for k in ("status", "format", "output", "bytes", "sha256")}
                        elif mesh_info["engine_primitive"]:
                            mesh_info["engine_asset_in_raw"] = bool(rp["base"] in raw.by_asset_path)
                            rec_eng = {
                                "map": mn, "actor": actor_name, "component": cname, "world_location": wloc,
                                "asset_path": rp["base"], "name": rp["leaf"], "engine_asset_in_raw": mesh_info["engine_asset_in_raw"],
                            }
                            usage["engine_mesh_placements"].append(rec_eng)
                            issues["engine_mesh_placements"].append(rec_eng)
                        else:
                            issues["unresolved_meshes"].append({"map": mn, "actor": actor_name, "component": cname, "mesh": mesh_info})
                    else:
                        issues["components_without_asset_ref"].append({
                            "map": mn, "actor": actor_name, "actor_class": actor_cls, "component": cname,
                            "component_class": ccls, "kind": "static_mesh", "property": "StaticMesh",
                        })
                    rec["mesh"] = mesh_info

                    # overrides
                    overrides = merged.get("OverrideMaterials")
                    override_list = overrides if isinstance(overrides, list) else []
                    ov_recs = []
                    for oi, ov in enumerate(override_list):
                        if isinstance(ov, dict) and "ObjectName" in ov:
                            rm = resolve_mat_ref(ov, map_ap, exports, mid_by_index)
                            ov_recs.append({"slot_index": oi, "kind": "override", "material": rm, "raw_ref": _map_ref_parts(ov)})
                        else:
                            ov_recs.append({"slot_index": oi, "kind": "null_reset_to_default", "material": None})
                    rec["override_materials"] = ov_recs

                    mesh_slots = (mesh_rec or {}).get("material_slots") or []
                    effective = []
                    slot_total = max(len(mesh_slots), len(ov_recs))
                    for si in range(slot_total):
                        slot = mesh_slots[si] if si < len(mesh_slots) else {}
                        slot_name = slot.get("slot_name")
                        ov = ov_recs[si] if si < len(ov_recs) else None
                        if ov and ov.get("kind") == "override":
                            rm = ov.get("material") or {}
                            via_mid = rm.get("name") if rm.get("kind") == "mid" else None
                            mname = rm.get("parent_material") if rm.get("kind") == "mid" else rm.get("name")
                            mclass = rm.get("parent_material_class") if rm.get("kind") == "mid" else rm.get("class")
                            source = "map_override_mid" if rm.get("kind") == "mid" else ("map_override_material" if rm.get("resolved") else "map_override_unresolved")
                            effective.append({
                                "slot_index": si, "slot_name": slot_name, "source": source,
                                "material": mname, "material_class": mclass, "via_mid": via_mid,
                                "resolved": bool(rm.get("resolved")),
                            })
                            if rm.get("kind") == "mid":
                                ov["material_name"] = mname
                            if mname and mname in mat_by_name:
                                ev = {
                                    "map": mn, "actor": actor_name, "component": cname, "role": "map_static_mesh_slot",
                                    "slot_index": si, "slot_name": slot_name, "source": source,
                                    "via_mid": via_mid, "mid_parent": mname if via_mid else None,
                                }
                                usage["materials"][mname]["references"].append(ev)
                                if mn not in usage["materials"][mname]["maps"]:
                                    usage["materials"][mname]["maps"].append(mn)
                            elif rm and not rm.get("resolved"):
                                issues["unresolved_material_refs"].append({
                                    "map": mn, "actor": actor_name, "component": cname, "slot_index": si, "material": rm,
                                })
                        elif ov and ov.get("kind") == "null_reset_to_default":
                            dm = slot.get("resolved_material_name")
                            dcls = slot.get("resolved_class")
                            effective.append({
                                "slot_index": si, "slot_name": slot_name, "source": "null_override_reset_to_mesh_default",
                                "material": dm, "material_class": dcls, "via_mid": None, "resolved": bool(dm),
                            })
                            if dm and dm in mat_by_name:
                                usage["materials"][dm]["references"].append({
                                    "map": mn, "actor": actor_name, "component": cname, "role": "map_static_mesh_slot",
                                    "slot_index": si, "slot_name": slot_name, "source": "mesh_default_reset",
                                })
                                if mn not in usage["materials"][dm]["maps"]:
                                    usage["materials"][dm]["maps"].append(mn)
                        else:
                            dm = slot.get("resolved_material_name")
                            dcls = slot.get("resolved_class")
                            dres = slot.get("resolution")
                            effective.append({
                                "slot_index": si, "slot_name": slot_name,
                                "source": "mesh_default" if dm else ("mesh_default_engine" if dres == "engine_default" else "mesh_default_null"),
                                "material": dm, "material_class": dcls, "via_mid": None, "resolved": bool(dm),
                            })
                            if dm and dm in mat_by_name:
                                usage["materials"][dm]["references"].append({
                                    "map": mn, "actor": actor_name, "component": cname, "role": "map_static_mesh_slot",
                                    "slot_index": si, "slot_name": slot_name, "source": "mesh_default",
                                })
                                if mn not in usage["materials"][dm]["maps"]:
                                    usage["materials"][dm]["maps"].append(mn)
                    rec["effective_slots"] = effective
                    # render flags (non-structural, non-consumed props)
                    consumed = {"StaticMesh", "OverrideMaterials"} | STRUCTURAL_COMPONENT_KEYS
                    flags = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if flags:
                        rec["render_flags"] = flags
                    if mesh_rec is not None:
                        placement = {"map": mn, "actor": actor_name, "component": cname, "world_location": wloc}
                        u = usage["meshes"][mesh_rec["name"]]
                        u["placements"].append(placement)
                        if mn not in u["maps"]:
                            u["maps"].append(mn)
                        map_usage_meshes.add(mesh_rec["name"])

                elif kind == "flipbook":
                    fref = merged.get("SourceFlipbook")
                    fb_info = None
                    fb_rec = None
                    if isinstance(fref, dict):
                        rp = _map_ref_parts(fref)
                        fb_rec = (fb_by_ap.get(rp["base"]) if rp else None) or fb_by_name.get(rp["leaf"] if rp else None)
                        fb_info = {
                            "name": rp["leaf"] if rp else None, "asset_path": rp["base"] if rp else None, "class": rp["class"] if rp else None,
                            "resolved": fb_rec is not None,
                        }
                        if fb_rec:
                            conv = fb_rec.get("conversion") or {}
                            pages = (fb_rec.get("atlas") or {}).get("pages") or []
                            fb_info.update({
                                "inventory_name": fb_rec["name"], "group": fb_rec.get("group"), "category": fb_rec.get("category"),
                                "frame_count": fb_rec.get("frame_count"), "fps": fb_rec.get("fps"),
                                "fps_rational": fb_rec.get("fps_rational"), "duration_ms": fb_rec.get("duration_ms"),
                                "loop": fb_rec.get("loop"), "canvas": fb_rec.get("canvas"), "content_rect": fb_rec.get("content_rect"),
                                "conversion": {k: conv.get(k) for k in ("status", "format", "output", "bytes", "sha256")},
                                "payload_check": fb_rec.get("payload_check"),
                                "atlas_page_count": len(pages),
                                "first_atlas_page": ({k: pages[0].get(k) for k in ("path", "width", "height", "sha256")} if pages else None),
                            })
                            placement = {"map": mn, "actor": actor_name, "component": cname, "world_location": wloc}
                            u = usage["flipbooks"][fb_rec["name"]]
                            u["placements"].append(placement)
                            if mn not in u["maps"]:
                                u["maps"].append(mn)
                            map_usage_fbs.add(fb_rec["name"])
                        else:
                            issues["unresolved_flipbooks"].append({"map": mn, "actor": actor_name, "component": cname, "flipbook": fb_info})
                    else:
                        issues["components_without_asset_ref"].append({
                            "map": mn, "actor": actor_name, "actor_class": actor_cls, "component": cname,
                            "component_class": ccls, "kind": "flipbook", "property": "SourceFlipbook",
                        })
                    rec["flipbook"] = fb_info
                    overrides = merged.get("OverrideMaterials")
                    override_list = overrides if isinstance(overrides, list) else []
                    ov_recs = []
                    for oi, ov in enumerate(override_list):
                        if isinstance(ov, dict) and "ObjectName" in ov:
                            ov_recs.append({"slot_index": oi, "kind": "override", "material": resolve_mat_ref(ov, map_ap, exports, mid_by_index)})
                        else:
                            ov_recs.append({"slot_index": oi, "kind": "null_reset_to_default", "material": None})
                    rec["override_materials"] = ov_recs
                    consumed = {"SourceFlipbook", "OverrideMaterials"} | STRUCTURAL_COMPONENT_KEYS
                    extra = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if extra:
                        rec["properties"] = extra

                elif kind == "sprite":
                    sref = merged.get("SourceSprite")
                    sp_info = None
                    sp_rec = None
                    if isinstance(sref, dict):
                        rp = _map_ref_parts(sref)
                        sp_rec = (sp_by_ap.get(rp["base"]) if rp else None) or sp_by_name.get(rp["leaf"] if rp else None)
                        sp_info = {
                            "name": rp["leaf"] if rp else None, "asset_path": rp["base"] if rp else None,
                            "class": rp["class"] if rp else None, "resolved": sp_rec is not None,
                        }
                        if sp_rec:
                            tl = sp_rec.get("texture_link") or {}
                            sp_info.update({
                                "inventory_name": sp_rec["name"],
                                "texture": {k: tl.get(k) for k in ("resolved", "status", "asset_path", "width", "height", "container_format", "converted_filename", "converted_bytes", "sha256")},
                                "material": sp_rec.get("material"),
                                "render_vertex_count": sp_rec.get("render_vertex_count"),
                            })
                            placement = {"map": mn, "actor": actor_name, "component": cname, "world_location": wloc}
                            u = usage["sprites"][sp_rec["name"]]
                            u["placements"].append(placement)
                            if mn not in u["maps"]:
                                u["maps"].append(mn)
                            map_usage_sps.add(sp_rec["name"])
                        else:
                            issues["unresolved_sprites"].append({"map": mn, "actor": actor_name, "component": cname, "sprite": sp_info})
                    else:
                        issues["components_without_asset_ref"].append({
                            "map": mn, "actor": actor_name, "actor_class": actor_cls, "component": cname,
                            "component_class": ccls, "kind": "sprite", "property": "SourceSprite",
                        })
                    rec["sprite"] = sp_info
                    consumed = {"SourceSprite"} | STRUCTURAL_COMPONENT_KEYS
                    extra = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if extra:
                        rec["properties"] = extra

                elif kind == "skeletal_mesh":
                    sref = merged.get("SkeletalMesh")
                    rec["skeletal_mesh"] = _map_ref_parts(sref)["leaf"] if isinstance(sref, dict) else None
                    rec["note"] = "SkeletalMeshComponent has no SkeletalMesh assigned (no skeletal content exists in the shipped game)"

                elif kind == "niagara":
                    aref = merged.get("Asset")
                    if isinstance(aref, dict):
                        rp = _map_ref_parts(aref)
                        nrec = {"name": rp["leaf"], "asset_path": rp["base"], "class": rp["class"], "asset_in_raw": bool(rp["base"] and rp["base"] in raw.by_asset_path)}
                        rec["niagara_asset"] = nrec
                        usage["other_assets"].setdefault("niagara_systems", []).append({"map": mn, "actor": actor_name, "component": cname, **nrec})
                    consumed = {"Asset", "OverrideParameters"} | STRUCTURAL_COMPONENT_KEYS
                    extra = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if extra:
                        rec["properties"] = extra

                elif kind == "widget":
                    wref = merged.get("WidgetClass")
                    if isinstance(wref, dict):
                        rp = _map_ref_parts(wref)
                        rec["widget_class"] = {"name": rp["leaf"], "asset_path": rp["base"], "class": rp["class"], "asset_in_raw": bool(rp["base"] and rp["base"] in raw.by_asset_path)}
                        usage["other_assets"].setdefault("widget_classes", []).append({"map": mn, "actor": actor_name, "component": cname, **rec["widget_class"]})
                    consumed = {"WidgetClass"} | STRUCTURAL_COMPONENT_KEYS
                    extra = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if extra:
                        rec["properties"] = extra

                elif kind == "light":
                    rec["light_type"] = LIGHT_COMPONENT_CLASSES[ccls]
                    consumed = STRUCTURAL_COMPONENT_KEYS
                    props = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    rec["properties"] = props
                    lc = merged.get("LightColor")
                    if isinstance(lc, dict):
                        rec["color_rgb"] = [lc.get("R"), lc.get("G"), lc.get("B")]
                        if lc.get("Hex") is not None:
                            rec["color_hex"] = lc.get("Hex")

                elif kind == "post_process":
                    pp_components_count += 1
                    s_norm, blendables = normalize_settings(merged.get("Settings"), map_ap, exports, mid_by_index)
                    rec["settings"] = s_norm
                    rec["blendable_materials"] = blendables
                    rec["blend_radius"] = merged.get("BlendRadius")
                    rec["priority"] = merged.get("Priority")
                    for b in blendables:
                        bm = b.get("material") or {}
                        underlying = bm.get("underlying_material") or {}
                        mname = bm.get("parent_material") if bm.get("kind") == "mid" else (underlying.get("name") if underlying else bm.get("name"))
                        if mname and mname in mat_by_name:
                            usage["materials"][mname]["references"].append({
                                "map": mn, "actor": actor_name, "component": cname, "role": "map_post_process_component_blendable",
                                "via_mid": bm.get("name") if bm.get("kind") == "mid" else None,
                                "via_custom_blendable": bm.get("name") if underlying else None,
                            })
                            if mn not in usage["materials"][mname]["maps"]:
                                usage["materials"][mname]["maps"].append(mn)
                        elif bm:
                            issues["post_process_blendables"].append({"map": mn, "actor": actor_name, "component": cname, "kind": "component", "material": bm})

                elif kind == "camera":
                    rec["camera_type"] = ccls
                    consumed = STRUCTURAL_COMPONENT_KEYS
                    props = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    rec["properties"] = props

                elif kind == "audio":
                    snd = merged.get("Sound")
                    if isinstance(snd, dict):
                        rp = _map_ref_parts(snd)
                        rec["sound"] = {"name": rp["leaf"], "asset_path": rp["base"], "class": rp["class"]}
                        usage["other_assets"].setdefault("sounds", []).append({"map": mn, "actor": actor_name, "component": cname, **rec["sound"]})
                    consumed = {"Sound"} | STRUCTURAL_COMPONENT_KEYS
                    extra = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if extra:
                        rec["properties"] = extra

                elif kind == "collision":
                    if ccls == "BoxComponent" and "BoxExtent" in merged:
                        rec["box_extent"] = vec3_from(merged.get("BoxExtent")) or [0.0, 0.0, 0.0]
                    if ccls == "CapsuleComponent":
                        rec["capsule_half_height"] = merged.get("CapsuleHalfHeight")
                        rec["capsule_radius"] = merged.get("CapsuleRadius")
                    if ccls == "BrushComponent" and isinstance(merged.get("Brush"), dict):
                        rp = _map_ref_parts(merged["Brush"])
                        rec["brush_model"] = {"ref": rp["leaf"] if rp else None, "class": rp["class"] if rp else None, "map_export_index": rp["index"] if rp else None}
                    consumed = {"BoxExtent", "CapsuleHalfHeight", "CapsuleRadius", "Brush", "BrushBodySetup"} | STRUCTURAL_COMPONENT_KEYS
                    extra = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if extra:
                        rec["properties"] = extra

                else:
                    consumed = STRUCTURAL_COMPONENT_KEYS
                    extra = {k: normalize_map_value(v, map_ap, exports, mid_by_index) for k, v in merged.items() if k not in consumed}
                    if extra:
                        rec["properties"] = extra

                components.append(rec)

            actor_record = {
                "name": actor_name, "export_index": actor_idx, "class": actor_cls,
                "label": ad.get("ActorLabel"), "guid": ad.get("ActorInstanceGuid"),
                "template": atpl, "root_component": root_name,
                "properties": actor_props_norm,
                "components": components,
            }
            if actor_cls == "PostProcessVolume":
                actor_record["post_process_volume"] = pp_volume_info
            actor_records.append(actor_record)

        # --- MID records scoped to this map ---
        map_mids = []
        for m in sorted([x for x in mids if x["map"] == mn], key=lambda x: (x["export_index"], x["name"])):
            par = m.get("parent") or {}
            pm = mat_by_ap.get(par.get("asset_path")) or mat_by_name.get(par.get("name"))
            tps = []
            for tp in m.get("texture_parameters") or []:
                tp2 = dict(tp)
                t = texture_lookup(tex_ctx, tp.get("asset_path"), tp.get("texture")) if tex_ctx else None
                tp2["texture_status"] = t.get("status") if t else "not_in_texture_inventory"
                tp2["texture_resolved"] = bool(t and t.get("status") == "extracted")
                if t:
                    tp2["converted_filename"] = t.get("converted_filename")
                    tp2["converted_bytes"] = t.get("converted_bytes")
                    tp2["sha256"] = t.get("sha256")
                tps.append(tp2)
            mid_rec = {
                "export_index": m["export_index"], "name": m["name"], "outer_type": m["outer_type"],
                "owner_actor": m["owner_actor"], "owner_component": m["owner_component"],
                "parent": par,
                "parent_resolution": material_compact(pm) if pm else {
                    "resolved": False, "name": par.get("name"), "class": par.get("class"), "asset_path": par.get("asset_path"),
                    "engine_asset_in_raw": bool((par.get("asset_path") or "").startswith("/Engine/") and par.get("asset_path") in raw.by_asset_path),
                },
                "texture_parameters": tps,
                "scalar_parameters": m["scalar_parameters"],
                "vector_parameters": m["vector_parameters"],
            }
            map_mids.append(mid_rec)
            if pm:
                usage["materials"][pm["name"]]["references"].append({
                    "map": mn, "mid": m["name"], "owner_actor": m["owner_actor"], "owner_component": m["owner_component"],
                    "role": "map_mid_parent",
                })
                if mn not in usage["materials"][pm["name"]]["maps"]:
                    usage["materials"][pm["name"]]["maps"].append(mn)
            else:
                issues["unresolved_mid_parents"].append({"map": mn, "mid": m["name"], "export_index": m["export_index"], "parent": par})

        # --- per-map summary ---
        actor_classes = collections.Counter(a["class"] for a in actor_records)
        comp_classes = collections.Counter()
        light_counts = collections.Counter()
        render_counts = collections.Counter()
        camera_counts = collections.Counter()
        collision_counts = collections.Counter()
        pp_vol_settings = 0
        pp_comp_settings = 0
        for a in actor_records:
            if a.get("post_process_volume") and (a["post_process_volume"].get("settings") is not None):
                pp_vol_settings += 1
            for c in a["components"]:
                comp_classes[c["class"]] += 1
                k = c["kind"]
                if k == "static_mesh":
                    render_counts["static_mesh_components"] += 1
                    m = c.get("mesh") or {}
                    if m.get("resolved"):
                        render_counts["static_mesh_resolved_inventory"] += 1
                    elif m.get("engine_primitive"):
                        render_counts["static_mesh_engine_primitives"] += 1
                    elif m:
                        render_counts["static_mesh_unresolved"] += 1
                    else:
                        render_counts["static_mesh_no_mesh_ref"] += 1
                elif k == "flipbook":
                    render_counts["flipbook_components"] += 1
                    if (c.get("flipbook") or {}).get("resolved"):
                        render_counts["flipbook_resolved"] += 1
                    elif c.get("flipbook") is None:
                        render_counts["flipbook_no_source_ref"] += 1
                    else:
                        render_counts["flipbook_unresolved"] += 1
                elif k == "sprite":
                    render_counts["sprite_components"] += 1
                    if (c.get("sprite") or {}).get("resolved"):
                        render_counts["sprite_resolved"] += 1
                    elif c.get("sprite") is None:
                        render_counts["sprite_no_source_ref"] += 1
                    else:
                        render_counts["sprite_unresolved"] += 1
                elif k == "skeletal_mesh":
                    render_counts["skeletal_mesh_components"] += 1
                    if c.get("skeletal_mesh"):
                        render_counts["skeletal_mesh_with_mesh"] += 1
                elif k == "niagara":
                    render_counts["niagara_components"] += 1
                elif k == "widget":
                    render_counts["widget_components"] += 1
                elif k == "light":
                    light_counts[c["light_type"]] += 1
                elif k == "camera":
                    camera_counts[c["class"]] += 1
                elif k == "post_process":
                    render_counts["post_process_components"] += 1
                    if c.get("settings") is not None:
                        pp_comp_settings += 1
                elif k == "audio":
                    render_counts["audio_components"] += 1
                elif k == "collision":
                    collision_counts[c["class"]] += 1
        total_comps = sum(comp_classes.values())
        map_summary = {
            "actors": len(actor_records),
            "components": total_comps,
            "actor_classes": {k: actor_classes[k] for k in sorted(actor_classes)},
            "component_classes": {k: comp_classes[k] for k in sorted(comp_classes)},
            "component_kinds": sorted_counts(_component_kind(c["class"]) for a in actor_records for c in a["components"]),
            "renderables": {k: render_counts.get(k, 0) for k in (
                "static_mesh_components", "static_mesh_resolved_inventory", "static_mesh_engine_primitives",
                "static_mesh_no_mesh_ref", "static_mesh_unresolved", "flipbook_components", "flipbook_resolved",
                "flipbook_no_source_ref", "flipbook_unresolved", "sprite_components", "sprite_resolved",
                "sprite_no_source_ref", "sprite_unresolved", "skeletal_mesh_components", "skeletal_mesh_with_mesh",
                "niagara_components", "widget_components", "post_process_components", "audio_components",
            )},
            "lights": {
                "spot": light_counts.get("spot", 0), "point": light_counts.get("point", 0),
                "directional": light_counts.get("directional", 0), "sky": light_counts.get("sky", 0),
                "rect": light_counts.get("rect", 0), "total": sum(light_counts.values()),
            },
            "post_process": {
                "volumes": pp_volume_count, "volumes_with_settings": pp_vol_settings,
                "components": pp_components_count, "components_with_settings": pp_comp_settings,
            },
            "cameras": {k: camera_counts.get(k, 0) for k in CAMERA_COMPONENT_CLASSES} | {"total": sum(camera_counts.values())},
            "collision_components": {k: collision_counts[k] for k in sorted(collision_counts)},
            "mids": len(map_mids),
            "unique_meshes_placed": sorted(map_usage_meshes),
            "unique_flipbooks_placed": sorted(map_usage_fbs),
            "unique_sprites_placed": sorted(map_usage_sps),
            "socket_attachments": sum(1 for x in issues["socket_attachments"] if x["map"] == mn),
        }

        world_info = {
            "export_name": wd.get("Name"), "package": wd.get("Package"),
            "persistent_level_ref": clean_props(wd.get("PersistentLevel")) if isinstance(wd.get("PersistentLevel"), dict) else None,
            "streaming_levels_count": len(streaming_levels),
        }
        persistent_level = {
            "export_name": lev_d.get("Name") or "PersistentLevel",
            "level_script_actor": normalize_map_value(lev_d.get("LevelScriptActor"), map_ap, exports, mid_by_index) if isinstance(lev_d.get("LevelScriptActor"), dict) else None,
            "listed_actors_total": len(listed_raw),
            "listed_actors_non_null": len(listed_names),
            "listed_actors_null_entries": len(listed_raw) - len(listed_names),
            "export_actor_count": len(export_actor_names),
            "actor_list_matches_exports": not unlisted and not listed_not_exported,
            "unlisted_exports": unlisted, "listed_not_exported": listed_not_exported,
            "model": clean_props(lev_d.get("Model")) if isinstance(lev_d.get("Model"), dict) else None,
            "model_components_count": len(lev_d.get("ModelComponents") or []),
            "level_build_data_id": lev_d.get("LevelBuildDataId"),
            "map_build_data": clean_props(lev_d.get("MapBuildData")) if isinstance(lev_d.get("MapBuildData"), dict) else None,
        }
        maps.append({
            "name": mn, "asset_path": map_ap, "raw_path": o["path"], "origin": "game" if is_game else "engine",
            "group": _map_group(mn),
            "world": world_info,
            "streaming_levels": streaming_levels,
            "streamed_by": [],
            "world_settings": world_settings,
            "persistent_level": persistent_level,
            "summary": map_summary,
            "mids": map_mids,
            "actors": actor_records,
        })

    # attach streamed_by from world streaming declarations
    stream_by_world = collections.defaultdict(list)
    for m in maps:
        for sl in m["streaming_levels"]:
            stream_by_world[sl["map"]].append({
                "world": m["name"], "world_asset_path": m["asset_path"], "streaming_export": sl["export_name"],
                "streaming_class": sl["class"], "always_loaded": sl["always_loaded"], "dynamic": sl["dynamic"],
                "locked": sl["locked"], "level_color": sl["level_color"],
            })
    for m in maps:
        m["streamed_by"] = sorted(stream_by_world.get(m["name"], []), key=lambda x: (x["world"], x["streaming_export"]))
    streams_unresolved = []
    for m in maps:
        for sl in m["streaming_levels"]:
            if not sl["target_exists"]:
                streams_unresolved.append({"world": m["name"], "streaming_export": sl["export_name"], "map": sl["map"], "asset_path": sl["asset_path"]})
    if streams_unresolved:
        issues["stream_links_missing"] = streams_unresolved

    # ---------- global maps summary ----------
    all_actors = [a for m in maps for a in m["actors"]]
    all_comps = [c for a in all_actors for c in a["components"]]
    actor_totals = collections.Counter(a["class"] for a in all_actors)
    comp_totals = collections.Counter(c["class"] for c in all_comps)
    kind_totals = collections.Counter(c["kind"] for c in all_comps)
    light_totals = collections.Counter(c.get("light_type") for c in all_comps if c["kind"] == "light")
    camera_totals = collections.Counter(c["class"] for c in all_comps if c["kind"] == "camera")
    pp_vols = [a for a in all_actors if a["class"] == "PostProcessVolume"]
    pp_vol_with_settings = sum(1 for a in pp_vols if (a.get("post_process_volume") or {}).get("settings") is not None)
    pp_comp_with_settings = sum(1 for c in all_comps if c["kind"] == "post_process" and c.get("settings") is not None)
    custom_pp_blendables = []
    for mrec in maps:
        for a in mrec["actors"]:
            for b in (a.get("post_process_volume") or {}).get("blendable_materials") or []:
                bm = b.get("material") or {}
                if bm.get("kind") == "custom_blendable_asset":
                    custom_pp_blendables.append({
                        "map": mrec["name"], "actor": a["name"],
                        "component": None, "weight": b.get("weight"), "name": bm.get("name"),
                        "asset_path": bm.get("asset_path"), "class": bm.get("class"),
                        "raw_asset_in_raw": bm.get("raw_asset_in_raw"), "raw_asset_class": bm.get("raw_asset_class"),
                        "underlying_material": bm.get("underlying_material"),
                    })
            for c in a["components"]:
                if c["kind"] != "post_process":
                    continue
                for b in c.get("blendable_materials") or []:
                    bm = b.get("material") or {}
                    if bm.get("kind") == "custom_blendable_asset":
                        custom_pp_blendables.append({
                            "map": mrec["name"], "actor": a["name"],
                            "component": c["name"], "weight": b.get("weight"), "name": bm.get("name"),
                            "asset_path": bm.get("asset_path"), "class": bm.get("class"),
                            "raw_asset_in_raw": bm.get("raw_asset_in_raw"), "raw_asset_class": bm.get("raw_asset_class"),
                            "underlying_material": bm.get("underlying_material"),
                        })
    engine_placements_by_asset = collections.defaultdict(list)
    for ev in usage["engine_mesh_placements"]:
        engine_placements_by_asset[ev["asset_path"]].append(ev)
    streaming_worlds = [m for m in maps if m["streaming_levels"]]
    non_streamed_worlds = [m["name"] for m in maps if not m["streamed_by"]]
    socket_attachments = issues["socket_attachments"]
    summary = {
        "maps_total": len(maps),
        "maps_game": sum(1 for m in maps if m["origin"] == "game"),
        "maps_engine": sum(1 for m in maps if m["origin"] == "engine"),
        "maps_by_group": sorted_counts(m["group"] for m in maps),
        "actors_total": len(all_actors),
        "components_total": len(all_comps),
        "actor_class_totals": {k: actor_totals[k] for k in sorted(actor_totals)},
        "component_class_totals": {k: comp_totals[k] for k in sorted(comp_totals)},
        "component_kind_totals": {k: kind_totals[k] for k in sorted(kind_totals)},
        "renderables": {
            "static_mesh_components": kind_totals.get("static_mesh", 0),
            "static_mesh_resolved_inventory": sum(1 for c in all_comps if c["kind"] == "static_mesh" and (c.get("mesh") or {}).get("resolved")),
            "static_mesh_engine_primitives": sum(1 for c in all_comps if c["kind"] == "static_mesh" and (c.get("mesh") or {}).get("engine_primitive")),
            "static_mesh_no_mesh_ref": sum(1 for c in all_comps if c["kind"] == "static_mesh" and c.get("mesh") is None),
            "static_mesh_unresolved": sum(1 for c in all_comps if c["kind"] == "static_mesh" and c.get("mesh") is not None and not (c.get("mesh") or {}).get("resolved") and not (c.get("mesh") or {}).get("engine_primitive")),
            "flipbook_components": kind_totals.get("flipbook", 0),
            "flipbook_resolved": sum(1 for c in all_comps if c["kind"] == "flipbook" and (c.get("flipbook") or {}).get("resolved")),
            "flipbook_no_source_ref": sum(1 for c in all_comps if c["kind"] == "flipbook" and c.get("flipbook") is None),
            "flipbook_unresolved": sum(1 for c in all_comps if c["kind"] == "flipbook" and c.get("flipbook") is not None and not (c.get("flipbook") or {}).get("resolved")),
            "sprite_components": kind_totals.get("sprite", 0),
            "sprite_resolved": sum(1 for c in all_comps if c["kind"] == "sprite" and (c.get("sprite") or {}).get("resolved")),
            "sprite_no_source_ref": sum(1 for c in all_comps if c["kind"] == "sprite" and c.get("sprite") is None),
            "sprite_unresolved": sum(1 for c in all_comps if c["kind"] == "sprite" and c.get("sprite") is not None and not (c.get("sprite") or {}).get("resolved")),
            "skeletal_mesh_components": kind_totals.get("skeletal_mesh", 0),
            "skeletal_mesh_with_mesh": sum(1 for c in all_comps if c["kind"] == "skeletal_mesh" and c.get("skeletal_mesh")),
            "niagara_components": kind_totals.get("niagara", 0),
            "widget_components": kind_totals.get("widget", 0),
            "post_process_components": kind_totals.get("post_process", 0),
            "audio_components": kind_totals.get("audio", 0),
        },
        "lights": {
            "spot": light_totals.get("spot", 0), "point": light_totals.get("point", 0),
            "directional": light_totals.get("directional", 0), "sky": light_totals.get("sky", 0),
            "rect": light_totals.get("rect", 0), "total": sum(light_totals.values()),
        },
        "post_process": {
            "volumes": len(pp_vols), "volumes_with_settings": pp_vol_with_settings,
            "components": kind_totals.get("post_process", 0), "components_with_settings": pp_comp_with_settings,
            "custom_blendable_assets_count": len({x["asset_path"] for x in custom_pp_blendables}),
            "custom_blendable_assets": sorted(custom_pp_blendables, key=lambda x: (x["map"], x["actor"], x["component"] or "", str(x["name"]))),
            "custom_blendable_assets_raw_present": sum(1 for x in custom_pp_blendables if x.get("raw_asset_in_raw")),
        },
        "cameras": {k: camera_totals.get(k, 0) for k in CAMERA_COMPONENT_CLASSES} | {"total": sum(camera_totals.values())},
        "collision_components": {
            "BoxComponent": comp_totals.get("BoxComponent", 0), "CapsuleComponent": comp_totals.get("CapsuleComponent", 0),
            "BrushComponent": comp_totals.get("BrushComponent", 0),
        },
        "mids_total": len(mids),
        "mids_by_map": sorted_counts(m["map"] for m in mids),
        "mid_parents_resolved": sum(1 for m in maps for x in m["mids"] if (x.get("parent_resolution") or {}).get("name")),
        "mid_texture_parameters": sum(len(x.get("texture_parameters") or []) for m in maps for x in m["mids"]),
        "mid_texture_parameters_resolved": sum(1 for m in maps for x in m["mids"] for tp in (x.get("texture_parameters") or []) if tp.get("texture_resolved")),
        "template_resolution": {
            "actor_templates": {k: all_configs["actor_template_resolution"].get(k, 0) for k in sorted(all_configs["actor_template_resolution"])},
            "component_templates": {k: all_configs["component_template_resolution"].get(k, 0) for k in sorted(all_configs["component_template_resolution"])},
            "actor_templates_unresolved": len(issues["unresolved_actor_templates"]),
            "component_templates_unresolved": len(issues["unresolved_component_templates"]),
        },
        "attachment": {
            "unresolved_attach_parents": len(issues["unresolved_attach_parents"]),
            "attach_cycles": len(issues["attach_cycles"]),
            "socket_attachments": len(socket_attachments),
            "socket_attachments_resolved": sum(1 for x in socket_attachments if x.get("socket_resolved")),
            "socket_attachments_detail": socket_attachments,
            "transform_note": "World transforms are derived from serialized component RelativeLocation/RelativeRotation/RelativeScale3D merged with Blueprint templates (Template export index) and composed along AttachParent chains in UE row-vector convention (local * parent_world); when AttachSocketName resolves to a socket on the parent StaticMesh (recorded on meshes[].sockets), the socket relative transform is inserted (socket_local * parent_world) before the child local transform. Runtime Blueprint construction-script/timeline motion is not applied.",
        },
        "level_actors_vs_exports": {
            "mismatch_maps": len(issues["level_actor_list_mismatches"]),
            "detail": issues["level_actor_list_mismatches"],
        },
        "streaming": {
            "worlds_with_streaming_levels": [m["name"] for m in streaming_worlds],
            "worlds_without_streamed_by_or_streaming_levels": non_streamed_worlds,
            "streaming_links_total": stream_links_total,
            "streaming_links_resolved": stream_links_total - len(streams_unresolved),
            "always_loaded_links": sum(1 for m in maps for sl in m["streaming_levels"] if sl["always_loaded"]),
            "dynamic_links": sum(1 for m in maps for sl in m["streaming_levels"] if sl["dynamic"]),
            "locked_links": sum(1 for m in maps for sl in m["streaming_levels"] if sl["locked"]),
            "levels_with_streamed_by": sorted(m["name"] for m in maps if m["streamed_by"]),
        },
        "engine_primitive_placements": {
            "total": len(usage["engine_mesh_placements"]),
            "by_asset": {
                ap: {
                    "name": evs[0]["name"], "asset_path": ap, "engine_asset_in_raw": evs[0]["engine_asset_in_raw"],
                    "placement_count": len(evs), "maps": sorted({e["map"] for e in evs}),
                    "placements": [{"map": e["map"], "actor": e["actor"], "component": e["component"]} for e in evs],
                } for ap, evs in sorted(engine_placements_by_asset.items())
            },
        },
        "issues_counts": {
            "unresolved_actor_templates": len(issues["unresolved_actor_templates"]),
            "unresolved_component_templates": len(issues["unresolved_component_templates"]),
            "unresolved_attach_parents": len(issues["unresolved_attach_parents"]),
            "unresolved_meshes": len(issues["unresolved_meshes"]),
            "unresolved_flipbooks": len(issues["unresolved_flipbooks"]),
            "unresolved_sprites": len(issues["unresolved_sprites"]),
            "unresolved_material_refs": len(issues["unresolved_material_refs"]),
            "unresolved_mid_parents": len(issues["unresolved_mid_parents"]),
            "post_process_blendables": len(issues["post_process_blendables"]),
            "components_without_asset_ref": len(issues["components_without_asset_ref"]),
            "engine_mesh_placements": len(issues["engine_mesh_placements"]),
            "stream_links_missing": len(issues["stream_links_missing"]),
            "level_actor_list_mismatches": len(issues["level_actor_list_mismatches"]),
        },
    }
    # determinism: sort usage maps lists, convert defaultdicts
    usage_out = {
        "meshes": {k: {"placements": v["placements"], "maps": sorted(v["maps"])} for k, v in sorted(usage["meshes"].items())},
        "flipbooks": {k: {"placements": v["placements"], "maps": sorted(v["maps"])} for k, v in sorted(usage["flipbooks"].items())},
        "sprites": {k: {"placements": v["placements"], "maps": sorted(v["maps"])} for k, v in sorted(usage["sprites"].items())},
        "materials": {k: {"references": v["references"], "maps": sorted(v["maps"])} for k, v in sorted(usage["materials"].items())},
        "other_assets": {k: sorted(v, key=lambda x: json.dumps(x, sort_keys=True)) for k, v in sorted(usage["other_assets"].items())},
        "engine_mesh_placements": usage["engine_mesh_placements"],
    }
    return {"summary": summary, "items": maps, "issues": issues}, usage_out



# ---------------------------------------------------------------------------
# Assembly, provenance, gaps, validation and CLI
# ---------------------------------------------------------------------------

def _rel_source_path(rel: str, repo_root: Path):
    p = repo_root / rel
    if not p.is_file():
        return None
    return {"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)}


def _external_record(label: str, path: Path, hash_file: bool = True):
    path = Path(path)
    if not path.is_file():
        return {"label": label, "present": False}
    rec = {"label": label, "present": True, "bytes": path.stat().st_size}
    if hash_file:
        rec["sha256"] = sha256_file(path)
    return rec


def collect_gaps(materials, msum, missues, meshes, flipbooks, fbsum, sprites, spsum,
                 textures, texsum, texissues, cutins, cameras, maps, audit, movies, mvsum):
    gaps = []
    mesh_sum = meshes["summary"]
    # 1. skeletal content census
    gaps.append({
        "id": "skeletal_3d_content_absent",
        "area": "skeletons_animations",
        "classification": "confirmed_finding",
        "detail": (
            "The shipped UE5.8 game contains zero skeletal 3D assets: raw render dump has 0 game exports of "
            "SkeletalMesh, Skeleton, PhysicsAsset, AnimSequence, AnimMontage, AnimBlueprint, BlendSpace and "
            "SkeletalMeshLODSettings. All 89 converted static-mesh GLBs have skins=0, animations=0 and no "
            "JOINTS_n/WEIGHTS_n attributes. The two SkeletalMeshComponent exports (one live component + CDO/template) "
            "have no SkeletalMesh assigned. There are no skin weights, bones, skeletons or 3D animation clips to convert; "
            "character/cut-in animation is 2D PaperFlipbook/Paper2D + h264 movies + camera rigs/LevelSequences."
        ),
        "evidence": {
            "skeletal_class_counts": {k: audit["class_counts"][k] for k in (
                "SkeletalMesh", "Skeleton", "PhysicsAsset", "AnimSequence", "AnimMontage", "AnimBlueprint", "BlendSpace")},
            "glb_skins_total": mesh_sum["glb_audit"].get("skins"),
            "glb_animations_total": mesh_sum["glb_audit"].get("animations"),
            "glb_attribute_presence": mesh_sum["glb_audit"].get("attribute_presence"),
            "skeletal_mesh_components": audit["skeletal_mesh_components"],
        },
        "next_probe": "None required for static content; optional runtime check that no SkeletalMesh is loaded dynamically via p50 UObject census.",
    })
    # 2. GLB vertex delta
    vmis = mesh_sum.get("glb_vs_inventory_vertex_mismatches") or []
    dto_total = mesh_sum["glb_audit"].get("vertices", 0) - sum(x.get("delta", 0) for x in vmis)
    gaps.append({
        "id": "glb_vertex_count_delta_vs_dto_inventory",
        "area": "meshes",
        "classification": "measured_divergence",
        "detail": (
            f"{len(vmis)} of {mesh_sum['count']} GLB payloads have a lower vertex count than the CUE4Parse DTO/raw "
            f"vertex count recorded in analysis/models/model_inventory.json (GLB total {mesh_sum['glb_audit'].get('vertices')} vs "
            f"DTO total {dto_total}). Index/triangle counts, material slots and bounds match; the delta is a vertex-welding/"
            "deduplication effect in the SharpGLTF export path or DTO accessor accounting, not missing triangles. "
            "Hypothesis: GLB export re-welds vertices with identical attribute tuples; confirming requires comparing "
            "per-primitive accessor counts with CUE4Parse FStaticMeshLODResources."
        ),
        "evidence": {"mismatch_count": len(vmis), "total_delta": sum(x.get("delta", 0) for x in vmis), "items": vmis},
        "next_probe": "Instrument tools/e05_models ModelProbe to log DTO vertex stream length per primitive and compare with GLB POSITION accessor count for these meshes.",
    })
    # 3. non-LOD0 conversions
    non_lod0 = mesh_sum.get("non_lod0_conversions") or []
    gaps.append({
        "id": "glb_lod_selection_policy",
        "area": "meshes",
        "classification": "documented_caveat",
        "detail": (
            "CUE4Parse EMeshQuality.Highest selected the first LOD whose bSkipLod is false, which is not always raw LOD index 0. "
            f"Meshes affected: {', '.join(x['name'] for x in non_lod0)}. These GLBs match the model_inventory triangle count but "
            "not raw LOD0; lower-detail LODs are intentionally skipped by bSkipLod. Raw LOD triangle counts for every LOD are "
            "preserved in meshes.items[].raw_lods."
        ),
        "evidence": non_lod0,
        "next_probe": "None for a single-LOD renderer; if a lower LOD is ever required, add an explicit LOD override in ModelProbe and re-export.",
    })
    # 4. Material graph / shader bytecode
    gaps.append({
        "id": "material_graph_and_shader_bytecode_not_recovered",
        "area": "materials",
        "classification": "confirmed_gap",
        "detail": (
            "305 material-family entries are inventoried: 104 Material + 159 MaterialInstanceConstant with converted parameter JSONs "
            "(263 payloads) and 42 MaterialFunction entries with no cooked parameter payload (not_applicable). The UE material graph "
            "node bytecode, HLSL translation and compiled shader bytecode were not extracted; p79's material_gnm_map.json joins "
            "263/263 interface materials with GNM pass/blend/depth/cull/sampler/lighting hints and fidelity_level, but MaterialFunction "
            "internals and exact texture-sampling math remain renderer-authoring work."
        ),
        "evidence": {
            "by_class": msum.get("by_class"),
            "p79_join": msum.get("p79_join"),
            "by_p79_category": msum.get("by_p79_category"),
            "by_p79_fidelity_level": msum.get("by_p79_fidelity_level"),
            "material_functions_without_payload": sorted(m["name"] for m in materials if m["class"] == "MaterialFunction"),
            "material_issues": missues,
        },
        "next_probe": "p79/GNM shader authoring from p79 hints + material parameter JSONs; use p23/p61 GNM probe renders to validate each category on OpenGNM.",
    })
    # 5. mesh material slots: null + engine defaults
    gaps.append({
        "id": "mesh_material_slot_engine_defaults_and_nulls",
        "area": "materials",
        "classification": "documented_caveat",
        "detail": (
            f"Material slots across 89 meshes: {mesh_sum['material_slot_resolution']}. "
            f"{len(mesh_sum['null_material_slots'])} slots are serialized null (no material asset) and "
            f"{len(mesh_sum['engine_default_material_slots'])} slots point at the engine default /Engine/EngineMaterials/WorldGridMaterial "
            "which is outside the 305 game material inventory. The renderer must choose a fallback material for these slots; no authored "
            "material payload exists for them in the game content."
        ),
        "evidence": {"null_slots": mesh_sum["null_material_slots"], "engine_default_slots": mesh_sum["engine_default_material_slots"]},
        "next_probe": "Decide renderer fallback (WorldGridMaterial checker or default gray) with p79; slot names preserved for overrides.",
    })
    # 6. skipped referenced textures
    skipped_tex = texissues.get("referenced_skipped") or []
    gaps.append({
        "id": "referenced_textures_skipped_in_texture_inventory",
        "area": "textures",
        "classification": "confirmed_gap",
        "detail": (
            f"{texsum['referenced_unique_textures']} unique textures are referenced by scene3d materials/MICs/sprites/p79; "
            f"{texsum['referenced_extracted']} have converted payloads in analysis/textures/texture_inventory.json and "
            f"{texsum['referenced_not_extracted']} are skipped there (MediaTexture/Texture2DArray/virtual or unsupported texture kinds). "
            "These are runtime media/UI helper textures (movie output / media array / logo video), not missing static albedo. "
            f"{len(skipped_tex)} listed with roles in evidence."
        ),
        "evidence": {"skipped_referenced_textures": skipped_tex, "unresolved": texissues.get("unresolved")},
        "next_probe": "Resolve through p24/p62 MediaTexture/Texture2DArray path or bind live MediaPlayer output on PS4; do not substitute placeholder textures.",
    })
    # 7. map unresolved material refs
    unresolved_mats = maps["issues"].get("unresolved_material_refs") or []
    gaps.append({
        "id": "map_engine_raw_material_overrides_outside_inventory",
        "area": "scene_composition",
        "classification": "documented_caveat",
        "detail": (
            f"{len(unresolved_mats)} map material-override references point at engine raw materials (present in the raw render dump under /Engine/...) "
            "that are not part of the 305 game material inventory (e.g. /Engine/EngineDebugMaterials/BlackUnlitMaterial and "
            "/Engine/BasicShapes/BasicShapeMaterial). They are utility/editor materials on preview/helper components, not bar art."
        ),
        "evidence": unresolved_mats,
        "next_probe": "Renderer handles engine debug/basic-shape materials as engine fallbacks (unlit black / basic gray); no game-art payload to convert.",
    })
    # 8. components without asset refs (runtime-assigned)
    comp_no_ref = maps["issues"].get("components_without_asset_ref") or []
    by_kind = collections.Counter(x.get("kind") for x in comp_no_ref)
    gaps.append({
        "id": "map_components_without_serialized_asset_ref",
        "area": "scene_composition",
        "classification": "confirmed_gap",
        "detail": (
            f"{len(comp_no_ref)} serialized map components have no asset reference in the cooked map (by kind: {dict(sorted(by_kind.items()))}). "
            "These are Blueprint components whose mesh/flipbook/sprite is assigned at runtime by construction scripts or gameplay data "
            "(e.g. board drink meshes, Fam flipbook fronts/backs, trick/prop visuals). Their world transforms and class are resolved but the "
            "runtime-bound asset cannot be recovered from the map alone."
        ),
        "evidence": {
            "by_kind": dict(sorted(by_kind.items())),
            "by_property": dict(sorted(collections.Counter(x.get("property") for x in comp_no_ref).items())),
            "components": comp_no_ref,
        },
        "next_probe": "Recover Blueprint construction-script bindings (p23/p50 live UObject snapshots) or attach runtime-discovered mesh/flipbook names keyed by map/actor/component.",
    })
    # 9. engine primitive placements
    eng = maps["summary"].get("engine_primitive_placements") or {}
    gaps.append({
        "id": "engine_primitive_placements_not_converted",
        "area": "scene_composition",
        "classification": "documented_caveat",
        "detail": (
            f"{eng.get('total', 0)} static mesh components across maps place /Engine/BasicShapes and other engine primitive meshes "
            f"({len(eng.get('by_asset') or {})} distinct assets) that are not among the 89 converted game GLBs. They are structure/helper "
            "primitives (planes, cubes, spheres, custom-depth planes) and keep their full world transforms and material overrides in scene.items."
        ),
        "evidence": eng,
        "next_probe": "Generate the small set of engine primitive meshes procedurally in the renderer (cube/plane/sphere) or export them separately; do not substitute for game meshes.",
    })
    # 10. runtime motion not baked
    gaps.append({
        "id": "runtime_blueprint_motion_not_baked",
        "area": "scene_composition",
        "classification": "documented_caveat",
        "detail": (
            "World transforms are recovered statically: serialized RelativeLocation/RelativeRotation/RelativeScale3D merged with Blueprint "
            "templates (Template export index) and composed along AttachParent chains, including resolved StaticMesh sockets (3/3 candle PF_FIRE sockets). "
            "Blueprint Construction Script / UserConstructionScript math, TimelineComponents (7 serialized), game-state animation and camera-rig runtime "
            "evaluation are not applied. Actor/component transforms are the serialized defaults at cook time."
        ),
        "evidence": {
            "attachment_summary": {k: maps["summary"]["attachment"][k] for k in ("unresolved_attach_parents", "attach_cycles", "socket_attachments", "socket_attachments_resolved")},
            "transform_note": maps["summary"]["attachment"].get("transform_note"),
            "timeline_components_in_maps": maps["summary"]["component_class_totals"].get("TimelineComponent", 0),
            "level_actor_list_mismatches": maps["summary"]["level_actors_vs_exports"],
            "unresolved_templates": maps["summary"]["template_resolution"],
        },
        "next_probe": "Capture live component world transforms from the running game via p50/p27 ueintrospect snapshots (bar_round) and diff against serialized world transforms.",
    })
    # 11. widget movie scenes are UI not 3D
    gaps.append({
        "id": "movie_scene_and_widget_animation_scope",
        "area": "cameras_sequences",
        "classification": "confirmed_finding",
        "detail": (
            f"Raw dump has {audit['class_counts'].get('MovieScene', {}).get('game_exports', 0)} game MovieScene exports and "
            f"{len(audit.get('widget_animations') or [])} WidgetAnimation packages (UMG UI animations), but only "
            f"{len(cameras.get('level_sequences') or [])} LevelSequence assets. Only LevelSequence packages are 3D level sequences "
            "(LS_GlassShuffle, LS_PukePlayer), inventoried with bindings/tracks/embedded cameras in cameras.level_sequences. "
            "Widget animations are UI-owned (p10/p61 path) and not 3D scene cameras."
        ),
        "evidence": {
            "level_sequences": [x["asset_path"] for x in cameras.get("level_sequences") or []],
            "widget_animation_package_count": len(audit.get("widget_animations") or []),
            "movie_scene_package_count": len(audit.get("movie_scenes") or []),
            "camera_rig_count": cameras["summary"].get("camera_rigs"),
            "camera_shake_count": cameras["summary"].get("camera_shakes"),
        },
        "next_probe": "UI animation ownership stays with p10/p61; 3D camera rigs need runtime playback values captured (camera rig graph nodes are inventoried statically).",
    })
    # 12. fam comic assets not in fam table
    fam = cutins.get("fam_animation_summary") or {}
    gaps.append({
        "id": "comic_movie_data_assets_outside_fam_anims_table",
        "area": "cutins",
        "classification": "confirmed_finding",
        "detail": (
            f"{fam.get('count', 0)} BCS_FamAnimationDataAsset exports exist: {fam.get('by_kind')}. "
            f"{fam.get('in_fam_animations_json', 0)} are in analysis/gameplay/fam_animations.json (fam_animations_json_count={fam.get('fam_animations_json_count')}); "
            f"the extra 11 DA_ComicMovie_* comic-movie data assets {fam.get('not_in_fam_animations_json_by_kind')} are not in that table "
            f"but resolve {fam.get('movie_resolution', {}).get('resolved', 0)}/{fam.get('comic_movie_count', 0)} to original movies in video_inventory.json."
        ),
        "evidence": {
            "not_in_fam_animations_json_by_kind": fam.get("not_in_fam_animations_json_by_kind"),
            "movie_resolution": fam.get("movie_resolution"),
            "flipbook_pair_resolution": fam.get("flipbook_pair_resolution"),
            "fam_animations_json_backends": fam.get("fam_animations_json_backends"),
            "fam_trick_cut_in_resolved": cutins.get("fam_trick_cut_in", {}).get("all_resolved"),
            "chobi_asset_table_resolved": f"{sum(1 for x in (cutins.get('chobi_asset_table', {}).get('entries') or []) if (x.get('target') or {}).get('resolved'))}/{len(cutins.get('chobi_asset_table', {}).get('entries') or [])}",
            "fam_mouth_resolution": {
                "media": cutins.get("fam_mouth_table", {}).get("all_media_resolved"),
                "textures": cutins.get("fam_mouth_table", {}).get("all_textures_resolved"),
            },
        },
        "next_probe": "p09/p40 owns script-to-Fam animation sequencing; this inventory maps the asset payloads each DA points at.",
    })
    # 13. bundle manifest video cross-check
    gaps.append({
        "id": "bundle_manifest_video_preview_encodes",
        "area": "movies",
        "classification": "documented_caveat",
        "detail": (
            "analysis/bundle/manifest.json lists 85 generic video/movie_NN.mp4 entries that are separate 1280x720 preview encodes "
            "from the downloadable asset bundle, not the original cooked movie payloads. The authoritative original h264 movies are "
            "the 85 entries in analysis/video/video_inventory.json (484,012,981 B). Only the 85 count matches; bytes/sha256 intentionally differ."
        ),
        "evidence": {k: mvsum.get(k) for k in ("movie_count", "total_bytes", "total_duration_seconds", "total_video_frames", "bundle_manifest_video_count", "bundle_manifest_video_bytes", "bundle_manifest_cross_check", "video_codecs", "audio_codecs", "with_audio")},
        "next_probe": "Use analysis/video/video_inventory.json / p55 video pipeline for original cut-ins; bundle preview encodes remain release-bundle assets only.",
    })
    # 14. textures payload verification ownership
    gaps.append({
        "id": "texture_payload_validation_owned_by_texture_tasks",
        "area": "textures",
        "classification": "documented_caveat",
        "detail": (
            "scene3d_inventory maps every referenced texture to its converted filename/sha256/bytes from analysis/textures/texture_inventory.json "
            "(p24/p62 validated all extracted payloads gold/golden). The build/validate run verifies converted mesh GLB, flipbook WebP and material JSON files "
            "in the models cache byte-for-byte; texture payload binary re-hashing remains in tools/textures validate_texture_upload.py to avoid duplicating multi-GB reads."
        ),
        "evidence": {"referenced_extracted": texsum.get("referenced_extracted"), "referenced_converted_bytes": texsum.get("referenced_converted_bytes"), "inventory_extracted": texsum.get("inventory_extracted"), "inventory_skipped": texsum.get("inventory_skipped")},
        "next_probe": "Run tools/textures texture upload validation (p62) in CI; scene3d validation verifies reference table only.",
    })
    # 15. GNM console pending
    gaps.append({
        "id": "console_gnm_rendering_pending",
        "area": "renderer",
        "classification": "blocker_external_hardware",
        "detail": (
            "No PS4 console execution evidence exists for scene rendering: this inventory is host-side static/content validation. "
            "GNM material hints come from p79 (analysis/rendering/material_gnm_map.json); actual GNM draw submission of map compositions "
            "requires the OpenGNM renderer (p23/p61) and console test hardware. Console status: PENDING."
        ),
        "evidence": {"p79_joined_interface_materials": msum.get("p79_join", {}).get("joined_interface_materials"), "console_evidence": None},
        "next_probe": "Feed scene.items maps[].actors[].components[] transforms + meshes.items GLB/material bindings into OpenGNM host probe, then console CI.",
    })
    # 16. chobi asset table test placeholder
    chobi_unres = [x for x in cutins.get("chobi_asset_table", {}).get("entries") or [] if not (x.get("target") or {}).get("resolved")]
    gaps.append({
        "id": "chobi_asset_table_test_placeholder_unresolved",
        "area": "cutins",
        "classification": "confirmed_gap",
        "detail": (
            f"{len(chobi_unres)} of 9 DA_ChobiAssetTable entries does not resolve to a cooked asset: "
            "key Bacchus.Chobi.Asset.Image.Test -> /Game/Bacchus/Art/Comic/Test/T_Comic_Test_00. No package for that path exists in the "
            "4201-package render dump and no texture inventory entry matches it; it is a leftover test-only table key (every other key is "
            "also suffixed .Test) with no cooked payload. The other 8 entries resolve (3 camera shakes, CurveVector, NiagaraSystem, "
            "PaperFlipbook, Texture2DArray, LevelSequence). No game runtime behavior should depend on the missing test image; if it does, "
            "the lookup must fail gracefully rather than substitute a placeholder texture."
        ),
        "evidence": {"entries_total": 9, "entries_resolved": 8, "unresolved": chobi_unres},
        "next_probe": "Confirm via p09/p40 EventScript traces whether any script references Bacchus.Chobi.Asset.Image.Test at runtime; if yes, capture the missing asset name from a live game run.",
    })
    return gaps


def build_inventory(raw_dump_path, models_cache, p79_map_path=DEFAULT_P79_MAP, repo_root=REPO_ROOT):
    raw_dump_path = Path(raw_dump_path)
    models_cache = Path(models_cache)
    repo_root = Path(repo_root)
    p79_map_path = Path(p79_map_path)

    raw = RawDump(raw_dump_path)
    model_inventory = load_json(repo_root / "analysis" / "models" / "model_inventory.json")
    flipbook_manifest = load_json(repo_root / "analysis" / "flipbooks" / "flipbook_manifest.json")
    texture_inventory = load_json(repo_root / "analysis" / "textures" / "texture_inventory.json")
    video_inventory = load_json(repo_root / "analysis" / "video" / "video_inventory.json")
    bundle_manifest = load_json(repo_root / "analysis" / "bundle" / "manifest.json")
    fam_animations = load_json(repo_root / "analysis" / "gameplay" / "fam_animations.json")
    chobi_assets = load_json(repo_root / "data" / "gameplay" / "chobi_assets.json")
    fam_mouth = load_json(repo_root / "data" / "gameplay" / "fam_mouth_table.json")
    level_looks = load_json(repo_root / "data" / "gameplay" / "level_looks.json")
    p79_map = load_json(p79_map_path) if p79_map_path.is_file() else None

    mats, msum, tref, missues = build_materials(raw, model_inventory, level_looks, p79_map)
    flipbooks, fbsum = build_flipbooks_section(model_inventory, flipbook_manifest, models_cache)
    fbsum["raw_paper_flipbook_exports_game"] = raw.game_class_counts.get("PaperFlipbook", 0)
    fbsum["raw_paper_sprite_exports_game"] = raw.game_class_counts.get("PaperSprite", 0)
    tex_ctx = make_texture_lookup(texture_inventory)
    sprites, spsum = build_sprites_section(model_inventory, tex_ctx, flipbooks, flipbook_manifest)
    meshes = build_meshes_section(raw, model_inventory, models_cache, mats)
    mids = build_map_mids(raw)
    cameras = build_cameras_sequences_section(raw)
    movies, mvsum = build_movies_section(video_inventory, bundle_manifest)
    fb_by_ap = {f["asset_path"]: f for f in flipbooks}
    sp_by_ap = {s["asset_path"]: s for s in sprites}
    mat_by_ap, mat_by_name = material_lookup_tables(mats)
    mat_by_ap_all = {m["asset_path"]: m for m in mats if m.get("asset_path")}
    cutins = build_cutins_section(raw, model_inventory, fam_animations, chobi_assets, fam_mouth, make_movie_lookup(video_inventory),
                                  flipbooks, fb_by_ap, sp_by_ap, tex_ctx, mat_by_ap_all, cameras)
    textures, texsum, texissues = build_textures_section(texture_inventory, tex_ctx, tref, sprites, mats)
    audit = build_skeleton_animation_audit(raw, model_inventory, cutins, cameras, meshes)
    maps, usage = build_maps_section(raw, meshes, flipbooks, sprites, mats, mids, tex_ctx)

    materials_section = {"summary": msum, "items": mats, "issues": missues}
    meshes_section = meshes
    flipbooks_section = {"summary": fbsum, "items": flipbooks}
    sprites_section = {"summary": spsum, "items": sprites}
    textures_section = {"summary": texsum, "items": textures, "issues": texissues}
    movies_section = {"summary": mvsum, "items": movies}
    scene_section = {"summary": maps["summary"], "items": maps["items"], "issues": maps["issues"], "usage": usage}

    gaps = collect_gaps(mats, msum, missues, meshes, flipbooks, fbsum, sprites, spsum,
                        textures, texsum, texissues, cutins, cameras, maps, audit, movies, mvsum)

    source_files = {}
    for rel in SOURCE_FILES:
        rec = _rel_source_path(rel, repo_root)
        if rec:
            source_files[rel] = rec
    raw_rec = _external_record("raw_dump", raw_dump_path, hash_file=True)
    raw_rec["packages"] = len(raw.packages)
    raw_rec["game_packages"] = len(raw.game_packages)
    raw_rec["engine_packages"] = len(raw.engine_packages)
    raw_rec["exports"] = sum(len(o.get("exports") or []) for o in raw.packages)
    raw_rec["game_exports"] = sum(len(o.get("exports") or []) for o in raw.game_packages)
    raw_rec["engine_exports"] = sum(len(o.get("exports") or []) for o in raw.engine_packages)
    p79_rec = _external_record("material_gnm_map", p79_map_path, hash_file=True)
    if p79_rec.get("present") and p79_map:
        p79_rec["materials"] = len(p79_map.get("materials") or [])
        p79_rec["material_functions"] = len(p79_map.get("material_functions") or [])

    payload_counts = {"glb": 0, "webp": 0, "material_json": 0}
    payload_bytes = {"glb": 0, "webp": 0, "material_json": 0}
    for item in meshes["items"]:
        c = item.get("conversion") or {}
        if c.get("status") == "converted" and c.get("output"):
            payload_counts["glb"] += 1
            payload_bytes["glb"] += c.get("bytes") or 0
    for item in flipbooks:
        c = item.get("conversion") or {}
        if c.get("status") == "converted" and c.get("output"):
            payload_counts["webp"] += 1
            payload_bytes["webp"] += c.get("bytes") or 0
    for item in mats:
        c = item.get("conversion") or {}
        if c.get("status") == "converted" and c.get("output"):
            payload_counts["material_json"] += 1
            payload_bytes["material_json"] += c.get("bytes") or 0

    converted_total = sum(payload_bytes.values())
    counts = {
        "meshes": len(meshes["items"]),
        "mesh_converted_glb": payload_counts["glb"],
        "materials_total": len(mats),
        "materials_material": sum(1 for m in mats if m["class"] == "Material"),
        "materials_material_instance_constant": sum(1 for m in mats if m["class"] == "MaterialInstanceConstant"),
        "materials_material_function": sum(1 for m in mats if m["class"] == "MaterialFunction"),
        "material_converted_jsons": payload_counts["material_json"],
        "flipbooks": len(flipbooks),
        "flipbooks_converted_webp": payload_counts["webp"],
        "sprites": len(sprites),
        "textures_referenced": texsum["referenced_unique_textures"],
        "textures_referenced_extracted": texsum["referenced_extracted"],
        "movies": len(movies),
        "fam_animation_data_assets": cutins["fam_animation_summary"]["count"],
        "fam_comic_movies": cutins["fam_animation_summary"]["comic_movie_count"],
        "fam_flipbook_pairs": cutins["fam_animation_summary"]["flipbook_pair_count"],
        "fam_trick_cutin_entries": cutins["fam_trick_cut_in"]["count"],
        "chobi_asset_entries": cutins["chobi_asset_table"]["count"],
        "fam_mouth_clips": cutins["fam_mouth_table"]["count"],
        "camera_rigs": cameras["summary"]["camera_rigs"],
        "camera_shakes": cameras["summary"]["camera_shakes"],
        "level_sequences": cameras["summary"]["level_sequences"],
        "maps": maps["summary"]["maps_total"],
        "map_actors": maps["summary"]["actors_total"],
        "map_components": maps["summary"]["components_total"],
        "map_lights": maps["summary"]["lights"]["total"],
        "map_cameras": maps["summary"]["cameras"]["total"],
        "map_post_process_volumes": maps["summary"]["post_process"]["volumes"],
        "map_mids": maps["summary"]["mids_total"],
        "skeletal_meshes": audit["class_counts"]["SkeletalMesh"]["game_exports"],
        "skeletal_animations": audit["class_counts"]["AnimSequence"]["game_exports"],
    }
    conversion_summary = {
        "total_converted_bytes": converted_total,
        "by_kind": {
            "meshes_glb": {"count": payload_counts["glb"], "bytes": payload_bytes["glb"]},
            "flipbooks_webp": {"count": payload_counts["webp"], "bytes": payload_bytes["webp"]},
            "materials_json": {"count": payload_counts["material_json"], "bytes": payload_bytes["material_json"]},
        },
        "models_cache_root": "DGPS4_MODELS_CACHE (default C:/dgps4-cache/analysis/models; derived cache, never committed)",
        "model_inventory_conversion": model_inventory.get("summary", {}).get("conversion"),
    }
    summary = {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "counts": counts,
        "conversion": conversion_summary,
        "skeletons_3d": {
            "present": False,
            "skeletal_mesh_exports": counts["skeletal_meshes"],
            "skeleton_exports": audit["class_counts"]["Skeleton"]["game_exports"],
            "anim_sequence_exports": counts["skeletal_animations"],
            "glb_skin_total": meshes["summary"]["glb_audit"].get("skins"),
            "glb_animation_total": meshes["summary"]["glb_audit"].get("animations"),
        },
        "meshes": {
            "triangles": meshes["summary"].get("glb_triangles_total"),
            "raw_lod0_triangles": meshes["summary"].get("raw_lod0_triangles_total"),
            "vertices_glb": meshes["summary"]["glb_audit"].get("vertices"),
            "vertices_dto_inventory": sum((m.get("model_inventory_stats") or {}).get("vertices") or 0 for m in meshes["items"]),
            "primitives": meshes["summary"]["glb_audit"].get("primitives"),
            "glb_bytes": meshes["summary"].get("conversion_bytes"),
            "payload_checks_all_ok": meshes["summary"]["payload_checks"]["all_ok"],
            "bounds_match_inventory": f"{meshes['summary']['bounds']['raw_matches_inventory']}/{meshes['summary']['count']}",
            "multi_lod_meshes": meshes["summary"].get("multi_lod_meshes"),
            "material_slot_resolution": meshes["summary"].get("material_slot_resolution"),
            "total_sockets": meshes["summary"].get("total_sockets"),
            "meshes_with_body_setup": meshes["summary"]["collision"]["meshes_with_body_setup"],
        },
        "materials": {
            "by_class": msum.get("by_class"),
            "blend_modes": msum.get("by_effective_blend_mode"),
            "shading_models": msum.get("by_effective_shading_model"),
            "domains": msum.get("by_effective_material_domain"),
            "two_sided": msum.get("two_sided_effective"),
            "p79_join": msum.get("p79_join"),
            "p79_categories": msum.get("by_p79_category"),
            "p79_fidelity_levels": msum.get("by_p79_fidelity_level"),
            "p79_gnm_blend_enable": msum.get("by_p79_gnm_blend_enable"),
            "p79_gnm_cull": msum.get("by_p79_gnm_cull"),
            "p79_gnm_depth_write": msum.get("by_p79_gnm_depth_write"),
        },
        "flipbooks": {k: fbsum.get(k) for k in ("count", "groups", "categories", "fps_histogram", "total_frames", "total_atlas_pages", "total_atlas_bytes", "loop_true", "loop_false", "converted_payloads", "total_webp_bytes", "manifest_cross_check_failures")},
        "sprites": spsum,
        "textures": texsum,
        "movies": {k: mvsum.get(k) for k in ("movie_count", "total_bytes", "total_duration_seconds", "total_video_frames", "by_category", "video_codecs", "audio_codecs", "with_audio", "bundle_manifest_video_count", "bundle_manifest_video_bytes")},
        "cutins": {
            "fam_animation_summary": cutins["fam_animation_summary"],
            "fam_trick_cut_in": {k: cutins["fam_trick_cut_in"].get(k) for k in ("asset_path", "class", "count", "all_resolved")},
            "chobi_asset_table": {k: cutins["chobi_asset_table"].get(k) for k in ("asset_path", "class", "count", "raw_entry_count", "data_json_entry_count", "raw_matches_data_json")},
            "fam_mouth_table": {k: cutins["fam_mouth_table"].get(k) for k in ("asset_path", "class", "count", "raw_clip_count", "all_media_resolved", "all_textures_resolved")},
            "chobi_command_reference": {k: cutins["chobi_command_reference"].get(k) for k in ("total_command_classes", "total_command_instances", "key_media_command_counts")},
        },
        "cameras": {k: cameras["summary"].get(k) for k in ("camera_rigs", "camera_shakes", "level_sequences", "note")},
        "scene": {
            "maps_total": maps["summary"]["maps_total"],
            "maps_by_group": maps["summary"]["maps_by_group"],
            "actors_total": maps["summary"]["actors_total"],
            "components_total": maps["summary"]["components_total"],
            "lights": maps["summary"]["lights"],
            "cameras": maps["summary"]["cameras"],
            "renderables": maps["summary"]["renderables"],
            "post_process": {k: maps["summary"]["post_process"].get(k) for k in ("volumes", "volumes_with_settings", "components", "components_with_settings", "custom_blendable_assets_count")},
            "mids_total": maps["summary"]["mids_total"],
            "mids_by_map": maps["summary"]["mids_by_map"],
            "mid_parents_resolved": maps["summary"]["mid_parents_resolved"],
            "mid_texture_parameters": maps["summary"]["mid_texture_parameters"],
            "mid_texture_parameters_resolved": maps["summary"]["mid_texture_parameters_resolved"],
            "attachment": {k: maps["summary"]["attachment"].get(k) for k in ("unresolved_attach_parents", "attach_cycles", "socket_attachments", "socket_attachments_resolved")},
            "template_resolution": maps["summary"]["template_resolution"],
            "streaming": maps["summary"]["streaming"],
            "engine_primitive_placements_total": maps["summary"]["engine_primitive_placements"]["total"],
            "issues_counts": maps["summary"]["issues_counts"],
            "usage_counts": {
                "meshes_placed": len(usage["meshes"]),
                "flipbooks_placed": len(usage["flipbooks"]),
                "sprites_placed": len(usage["sprites"]),
                "materials_referenced": len(usage["materials"]),
                "engine_mesh_placements": len(usage["engine_mesh_placements"]),
                "other_assets_referenced": len(usage["other_assets"]),
            },
        },
        "gaps_total": len(gaps),
        "gaps_by_classification": sorted_counts(g.get("classification") for g in gaps),
    }
    provenance = {
        "source_files": source_files,
        "external_inputs": {
            "raw_dump": raw_rec,
            "material_gnm_map": p79_rec,
            "models_cache": {
                "label": "DGPS4_MODELS_CACHE",
                "present": models_cache.is_dir(),
                "verified_payloads": {"glb": payload_counts["glb"], "webp": payload_counts["webp"], "material_json": payload_counts["material_json"]},
                "verified_bytes": payload_bytes,
            },
        },
        "reproduction": {
            "build": "python tools/rendering/build_scene3d_inventory.py --build --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>",
            "validate": "python tools/rendering/build_scene3d_inventory.py --validate --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>",
            "determinism_check": "python tools/rendering/build_scene3d_inventory.py --check --raw-dump <render_dump_all.jsonl> --models-cache <models_cache> --p79-map <material_gnm_map.json>",
            "doc": "python tools/rendering/build_scene3d_inventory_doc.py --check",
            "upstream_inputs": {
                "raw_dump": "produced by tools/rendering/build_probe.ps1 + tools/rendering/run_dump.ps1 (ProbeE09, CUE4Parse 1.2.2.202612, 4201 packages)",
                "models_cache": "produced by tools/e05_models/run_e05_models.py --mode all",
                "material_gnm_map": "p79 (agent-13) material_gnm_map.json (schema dgps4.material_gnm_map/1; committed on branch agent-13/p79 at analysis/rendering/material_gnm_map.json, resolved via --p79-map / DGPS4_P79_MAP or that committed path)",
            },
        },
    }
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "generator_version": GENERATOR_VERSION,
        "summary": summary,
        "provenance": provenance,
        "gaps": gaps,
        "skeletons_animations": audit,
        "materials": materials_section,
        "meshes": meshes_section,
        "flipbooks": flipbooks_section,
        "sprites": sprites_section,
        "textures": textures_section,
        "movies": movies_section,
        "cutins": cutins,
        "cameras": cameras,
        "scene": scene_section,
    }


def validate_inventory(data: dict, out_path=None, raw_dump=None, models_cache=None, p79_map=None, repo_root=REPO_ROOT):
    errors = []
    warnings = []
    stats = {}

    def check(cond, msg):
        if not cond:
            errors.append(msg)

    check(isinstance(data, dict) and data.get("schema") == SCHEMA, "schema mismatch")
    check(data.get("generator") == GENERATOR, "generator mismatch")
    for sec in ("summary", "provenance", "gaps", "skeletons_animations", "materials", "meshes", "flipbooks", "sprites", "textures", "movies", "cutins", "cameras", "scene"):
        check(sec in data, f"missing top-level section {sec}")
    if errors:
        return errors, warnings, stats
    c = data["summary"]["counts"]
    meshes = data["meshes"]["items"]
    mats = data["materials"]["items"]
    fbs = data["flipbooks"]["items"]
    sps = data["sprites"]["items"]
    texs = data["textures"]["items"]
    maps = data["scene"]["items"]
    gaps = data["gaps"]
    audit = data["skeletons_animations"]

    # count integrity
    check(c["meshes"] == len(meshes) == 89, f"mesh count {c['meshes']} != 89")
    check(c["materials_total"] == len(mats) == 305, f"material count {c['materials_total']} != 305")
    check(c["materials_material"] == 104 and c["materials_material_instance_constant"] == 159 and c["materials_material_function"] == 42, "material class split mismatch")
    check(c["flipbooks"] == len(fbs) == 74, f"flipbook count {c['flipbooks']} != 74")
    check(c["sprites"] == len(sps) == 527, f"sprite count {c['sprites']} != 527")
    check(c["movies"] == len(data["movies"]["items"]) == 85, f"movie count {c['movies']} != 85")
    check(c["maps"] == len(maps) == 22, f"map count {c['maps']} != 22")
    check(c["textures_referenced"] == len(texs), "texture referenced count mismatch")
    check(c["fam_animation_data_assets"] == 83, "fam animation asset count != 83")
    check(c["fam_comic_movies"] == 73 and c["fam_flipbook_pairs"] == 10, "fam backend split mismatch")
    check(c["camera_rigs"] == 11 and c["camera_shakes"] == 2 and c["level_sequences"] == 2, "camera asset counts mismatch")
    check(c["skeletal_meshes"] == 0 and c["skeletal_animations"] == 0, "skeletal content expected to be absent")
    check(c["map_actors"] == data["scene"]["summary"]["actors_total"] == 514, f"actors total {c['map_actors']} != 514")
    check(c["map_components"] == data["scene"]["summary"]["components_total"] == 836, f"components total {c['map_components']} != 836")
    check(c["map_lights"] == data["scene"]["summary"]["lights"]["total"] == 80, "light total mismatch")

    # ids unique
    for label, items, keyfn in (
        ("meshes", meshes, lambda x: x["asset_path"]),
        ("materials", mats, lambda x: x["asset_path"]),
        ("flipbooks", fbs, lambda x: x["asset_path"]),
        ("sprites", sps, lambda x: x["asset_path"]),
        ("textures", texs, lambda x: x["asset_path"]),
        ("movies", data["movies"]["items"], lambda x: x["name"]),
        ("maps", maps, lambda x: x["name"]),
    ):
        keys = [keyfn(x) for x in items]
        if len(set(keys)) != len(keys):
            errors.append(f"duplicate keys in {label}")
        if any(not k for k in keys):
            errors.append(f"missing key in {label}")
    check(len({m["name"] for m in meshes}) == 89, "mesh names not unique")
    check(len({m["name"] for m in mats}) == 305, "material names not unique")
    check(len({f["name"] for f in fbs}) == 74, "flipbook names not unique")

    # model inventory cross-check
    mi_path = Path(repo_root) / "analysis/models/model_inventory.json"
    if mi_path.is_file():
        mi = load_json(mi_path)
        mi_mesh = {x["assetPath"]: x for x in mi["assets"]["staticMeshes"]}
        mi_fb = {x["assetPath"]: x for x in mi["assets"]["paperFlipbooks"]}
        mi_sp = {x["assetPath"]: x for x in mi["assets"]["paperSprites"]}
        mi_mat = {(x["class"], x["assetPath"]): x for x in mi["assets"]["materials"]}
        check({m["asset_path"] for m in meshes} == set(mi_mesh), "mesh asset_path set differs from model_inventory")
        check({f["asset_path"] for f in fbs} == set(mi_fb), "flipbook asset_path set differs from model_inventory")
        check({s["asset_path"] for s in sps} == set(mi_sp), "sprite asset_path set differs from model_inventory")
        check({(m["class"], m["asset_path"]) for m in mats} == set(mi_mat), "material (class,asset_path) set differs from model_inventory")
        conv_mismatch_m = [m["name"] for m in meshes if (m["conversion"].get("sha256"), m["conversion"].get("bytes")) != (mi_mesh[m["asset_path"]].get("conversion", {}).get("sha256"), mi_mesh[m["asset_path"]].get("conversion", {}).get("bytes"))]
        conv_mismatch_f = [f["name"] for f in fbs if (f["conversion"].get("sha256"), f["conversion"].get("bytes")) != (mi_fb[f["asset_path"]].get("conversion", {}).get("sha256"), mi_fb[f["asset_path"]].get("conversion", {}).get("bytes"))]
        conv_mismatch_mat = [m["name"] for m in mats if (m["conversion"].get("sha256"), m["conversion"].get("bytes")) != (mi_mat[(m["class"], m["asset_path"])].get("conversion", {}).get("sha256"), mi_mat[(m["class"], m["asset_path"])].get("conversion", {}).get("bytes"))]
        check(not conv_mismatch_m, f"mesh conversion sha/bytes differs from model_inventory: {conv_mismatch_m[:5]}")
        check(not conv_mismatch_f, f"flipbook conversion sha/bytes differs from model_inventory: {conv_mismatch_f[:5]}")
        check(not conv_mismatch_mat, f"material conversion sha/bytes differs from model_inventory: {conv_mismatch_mat[:5]}")
        p79_path = Path(p79_map) if p79_map else DEFAULT_P79_MAP
        if p79_path.is_file():
            p79 = load_json(p79_path)
            p79_names = {x.get("name") for x in p79.get("materials") or []}
            check(all(m["name"] in p79_names for m in mats if m["class"] != "MaterialFunction"), "some interface materials not in p79 map")
            check(all((m.get("p79") or {}).get("gnm") for m in mats if m["class"] != "MaterialFunction"), "some interface materials lack p79.gnm join")
    else:
        warnings.append("analysis/models/model_inventory.json missing; skipped cross-check")

    # mesh integrity
    ms = data["meshes"]["summary"]
    check(ms["count"] == 89 and ms["converted_payloads"] == 89, "not all meshes converted")
    check(ms["payload_checks"]["checked"] == 89 and ms["payload_checks"]["all_ok"] is True, "mesh payload checks not all ok")
    check(ms["glb_audit"]["glb_files"] == 89 and ms["glb_audit"]["skins"] == 0 and ms["glb_audit"]["animations"] == 0, "glb audit mismatch")
    check(ms["glb_audit"]["triangles"] == 560503 and ms["glb_audit"]["primitives"] == 121 and ms["glb_audit"]["vertices"] == 639322, "glb aggregate counts differ from observed baseline")
    check(ms["bounds"]["raw_matches_inventory"] == 89 and not (ms["bounds"].get("mismatches") or []), "mesh bounds mismatch")
    check(ms["glb_audit"].get("skin_animation_free_meshes") == 89, "expected 89 skin/animation-free meshes")
    check(all(m.get("glb") is not None and m.get("glb_error") is None for m in meshes), "mesh missing glb audit")
    check(all(m["payload_check"] and m["payload_check"]["exists"] and m["payload_check"]["bytes_match"] and m["payload_check"]["sha256_match"] for m in meshes), "mesh payload_check false")
    check(ms["collision"]["meshes_with_body_setup"] == 89, "not all meshes have BodySetup")
    check(audit["summary"]["all_89_game_meshes_are_static"] is True and audit["summary"]["glb_has_joints_or_weights_attribute"] is False, "skeletal audit mismatch")
    # flipbooks
    fs = data["flipbooks"]["summary"]
    check(fs["count"] == 74 and fs["manifest_entries"] == 74, "flipbook count/manifest mismatch")
    check(not (fs.get("manifest_cross_check_failures") or []), "flipbook manifest cross-check failures")
    check(fs["raw_paper_flipbook_exports_game"] == 74, "raw PaperFlipbook export count != 74")
    check(all(f["payload_check"] and f["payload_check"]["exists"] and f["payload_check"]["bytes_match"] and f["payload_check"]["sha256_match"] for f in fbs), "flipbook payload_check false")
    check(all(f.get("manifest_matches_model_inventory") is True for f in fbs), "flipbook manifest/conversion mismatch")
    check(sum(f.get("frame_count") or 0 for f in fbs) == 1762, "flipbook total frames != 1762")
    # sprites
    check(data["sprites"]["summary"]["count"] == 527 and data["sprites"]["summary"]["sprites_used_by_flipbooks"] == 525, "sprite summary mismatch")
    check(all((s.get("texture_link") or {}).get("resolved") for s in sps), "sprite texture link unresolved")
    # materials
    msum = data["materials"]["summary"]
    check(msum["converted_payloads"] == 263 and msum["not_applicable"] == 42, "material conversion counts mismatch")
    check(msum["p79_join"]["joined_interface_materials"] == 263 and not (msum["p79_join"].get("missing_interface_materials") or []), "p79 join incomplete")
    check(all(m["conversion"]["status"] == "converted" for m in mats if m["class"] != "MaterialFunction"), "interface material not converted")
    check(all(m["conversion"]["status"] == "not_applicable" for m in mats if m["class"] == "MaterialFunction"), "material function should be not_applicable")
    check(all(m.get("shader_hint") and m["shader_hint"].get("blend_mode") for m in mats if m["class"] != "MaterialFunction"), "missing shader_hint")
    # cutins
    cu = data["cutins"]
    check(cu["fam_trick_cut_in"]["count"] == 9 and cu["fam_trick_cut_in"]["all_resolved"] is True, "fam trick cutin mismatch")
    check(cu["chobi_asset_table"]["count"] == 9 and cu["chobi_asset_table"]["raw_matches_data_json"] is True, "chobi asset table mismatch")
    chobi_entries = cu["chobi_asset_table"]["entries"]
    chobi_resolved = [x for x in chobi_entries if (x.get("target") or {}).get("resolved")]
    chobi_unresolved = [x for x in chobi_entries if not (x.get("target") or {}).get("resolved")]
    check(len(chobi_entries) == 9 and len(chobi_resolved) == 8 and len(chobi_unresolved) == 1
          and chobi_unresolved[0].get("key") == "Bacchus.Chobi.Asset.Image.Test"
          and chobi_unresolved[0].get("asset_path") == "/Game/Bacchus/Art/Comic/Test/T_Comic_Test_00",
          "chobi asset target resolution mismatch (expected 8/9 resolved, Image.Test unresolved)")
    check(cu["fam_mouth_table"]["count"] == 11 and cu["fam_mouth_table"]["all_media_resolved"] and cu["fam_mouth_table"]["all_textures_resolved"], "fam mouth table mismatch")
    check(cu["fam_animation_summary"]["movie_resolution"]["unresolved"] == 0 and cu["fam_animation_summary"]["flipbook_pair_resolution"]["both_resolved"] == 10, "fam animation resolution incomplete")
    # cameras
    cam = data["cameras"]
    check(len(cam["camera_rigs"]) == 11 and len(cam["camera_shakes"]) == 2 and len(cam["level_sequences"]) == 2, "camera asset counts mismatch")
    check(all(x.get("nodes") for x in cam["camera_rigs"]), "camera rig without nodes")
    # scene maps
    ss = data["scene"]["summary"]
    check(len(maps) == 22 and ss["maps_total"] == 22, "map count mismatch")
    check(ss["actors_total"] == sum(m["summary"]["actors"] for m in maps) == 514, "actor total != per-map sum")
    check(ss["components_total"] == sum(m["summary"]["components"] for m in maps) == 836, "component total != per-map sum")
    r = ss["renderables"]
    check(r["static_mesh_components"] == 357, "static mesh component total != 357")
    check(r["static_mesh_resolved_inventory"] + r["static_mesh_engine_primitives"] + r["static_mesh_no_mesh_ref"] + r["static_mesh_unresolved"] == r["static_mesh_components"], "static mesh component accounting mismatch")
    check(r["flipbook_resolved"] + r["flipbook_no_source_ref"] + r["flipbook_unresolved"] == r["flipbook_components"], "flipbook component accounting mismatch")
    check(r["sprite_resolved"] + r["sprite_no_source_ref"] + r["sprite_unresolved"] == r["sprite_components"], "sprite component accounting mismatch")
    check(ss["attachment"]["unresolved_attach_parents"] == 0 and ss["attachment"]["attach_cycles"] == 0, "attachment chain unresolved/cycle")
    check(ss["attachment"]["socket_attachments"] == 3 and ss["attachment"]["socket_attachments_resolved"] == 3, "socket attachment resolution mismatch")
    check(ss["template_resolution"]["actor_templates_unresolved"] == 0 and ss["template_resolution"]["component_templates_unresolved"] == 0, "unresolved blueprint templates")
    check(ss["issues_counts"]["stream_links_missing"] == 0 and ss["streaming"]["streaming_links_resolved"] == ss["streaming"]["streaming_links_total"] == 19, "missing streaming links")
    check(ss["mid_parents_resolved"] == ss["mids_total"] == 44, "MID parent resolution mismatch")
    check(ss["issues_counts"]["unresolved_meshes"] == 0 and ss["issues_counts"]["unresolved_flipbooks"] == 0 and ss["issues_counts"]["unresolved_sprites"] == 0, "unresolved scene assets")
    check(ss["post_process"]["custom_blendable_assets_count"] == 2, "custom post-process blendable asset count mismatch")
    check(all(m["summary"]["actors"] == len(m["actors"]) for m in maps), "per-map actor count mismatch")
    check(all((m.get("world") is not None) for m in maps), "map missing world data")
    # gaps must be explicit and non-empty
    check(len(gaps) >= 10, "expected >= 10 explicit gaps/caveats")
    gap_ids = [g.get("id") for g in gaps]
    check(len(set(gap_ids)) == len(gap_ids), "duplicate gap ids")
    check(all(g.get("detail") and g.get("evidence") is not None for g in gaps), "gap missing detail/evidence")
    stats.update({
        "meshes": len(meshes), "materials": len(mats), "flipbooks": len(fbs), "sprites": len(sps),
        "textures_referenced": len(texs), "movies": len(data["movies"]["items"]), "maps": len(maps),
        "actors": ss["actors_total"], "components": ss["components_total"], "gaps": len(gaps),
    })

    # optional payload re-verification against cache
    cache_root = Path(models_cache) if models_cache else DEFAULT_MODELS_CACHE
    if cache_root.is_dir():
        checked = 0
        bad = []
        for label, items, conv_key in (("glb", meshes, "conversion"), ("webp", fbs, "conversion"), ("material_json", mats, "conversion")):
            for item in items:
                cv = item.get(conv_key) or {}
                if cv.get("status") != "converted" or not cv.get("output"):
                    continue
                p = cache_root / cv["output"]
                if not p.is_file():
                    bad.append(f"{label}:{item['name']}:missing")
                    continue
                size = p.stat().st_size
                digest = sha256_file(p)
                if size != cv.get("bytes") or digest != cv.get("sha256"):
                    bad.append(f"{label}:{item['name']}:mismatch")
                checked += 1
        stats["payload_files_reverified"] = checked
        stats["payload_files_failed"] = len(bad)
        check(not bad, f"cache payload verification failed: {bad[:8]}")
    else:
        warnings.append(f"models cache not present at {cache_root}; payload files not re-hashed")
    stats["bytes"] = out_path.stat().st_size if out_path and Path(out_path).is_file() else None
    stats["sha256"] = sha256_file(Path(out_path)) if out_path and Path(out_path).is_file() else None
    return errors, warnings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build/validate the p57 3D content inventory")
    ap.add_argument("--build", action="store_true", help="build and write the inventory JSON")
    ap.add_argument("--validate", action="store_true", help="validate the inventory JSON")
    ap.add_argument("--check", action="store_true", help="rebuild in memory and verify committed JSON is byte-identical")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="inventory JSON path (default analysis/models/scene3d_inventory.json)")
    ap.add_argument("--raw-dump", default=str(DEFAULT_RAW_DUMP), help="render_dump_all.jsonl path (derived cache)")
    ap.add_argument("--models-cache", default=str(DEFAULT_MODELS_CACHE), help="converted models cache root (derived)")
    ap.add_argument("--p79-map", default=str(DEFAULT_P79_MAP), help="material_gnm_map.json path (p79)")
    args = ap.parse_args(argv)
    if not (args.build or args.validate or args.check):
        ap.print_help()
        return 2
    out_path = Path(args.out)
    rc = 0
    if args.check:
        if not Path(args.raw_dump).is_file():
            print(f"ERROR: raw dump not found: {args.raw_dump}", file=sys.stderr)
            return 2
        if not Path(args.models_cache).is_dir():
            print(f"ERROR: models cache not found: {args.models_cache}", file=sys.stderr)
            return 2
        data = build_inventory(args.raw_dump, args.models_cache, args.p79_map)
        new_bytes = (dump_compact(data) + "\n").encode("utf-8")
        if not out_path.is_file():
            print(f"ERROR: committed inventory missing: {out_path}", file=sys.stderr)
            return 1
        old_bytes = out_path.read_bytes()
        if new_bytes == old_bytes:
            print(f"CHECK OK: rebuilt inventory is byte-identical ({len(new_bytes)} bytes, sha256 {sha256_bytes(new_bytes)})")
        else:
            print(f"CHECK FAILED: rebuilt {len(new_bytes)} bytes sha256 {sha256_bytes(new_bytes)} != committed {len(old_bytes)} bytes sha256 {sha256_bytes(old_bytes)}", file=sys.stderr)
            rc = 1
    if args.build and not args.check:
        if not Path(args.raw_dump).is_file():
            print(f"ERROR: raw dump not found: {args.raw_dump}", file=sys.stderr)
            return 2
        data = build_inventory(args.raw_dump, args.models_cache, args.p79_map)
        text = dump_compact(data) + "\n"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(text.encode("utf-8"))
        print(f"WROTE {out_path}: {len(text.encode('utf-8'))} bytes sha256 {sha256_bytes(text.encode('utf-8'))}")
    if args.validate:
        if not out_path.is_file():
            print(f"ERROR: inventory not found: {out_path}", file=sys.stderr)
            return 2
        data = load_json(out_path)
        errors, warnings, stats = validate_inventory(data, out_path=out_path, raw_dump=args.raw_dump, models_cache=args.models_cache, p79_map=args.p79_map)
        for w in warnings:
            print(f"WARN: {w}")
        for e in errors[:50]:
            print(f"ERROR: {e}", file=sys.stderr)
        print(f"VALIDATE {'PASS' if not errors else 'FAIL'}: errors={len(errors)} warnings={len(warnings)} stats={json.dumps(stats, sort_keys=True)}")
        if errors:
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
