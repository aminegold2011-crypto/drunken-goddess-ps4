#!/usr/bin/env python3
"""TMP SRP ShaderGraph provenance + internal integrity + runtime-usage defer gate.

Helper slice (agent-18) for board task tam05 (Taming Massage Parlor iOS Unity
6000.0.85f1 recompile).  Read-only, stdlib-only, deterministic static audit.
No network, no Unity editor, no original game assets are required at runtime.

Usage:
    python srp_graph_gate.py --project <Unity project dir> \
        [--pristine <pristine export dir>] [--upstream-ess <extracted TMP Essentials dir>] \
        [--json report.json] [--summary-json summary.json] [--label NAME] [--strict]

Exit codes: 0 audit completed; 1 --strict and a FAIL-level check exists;
2 invalid arguments / missing project directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

SCHEMA = "agent18.tam05.srp_graph_gate.v1"
TOOL_NAME = "srp_graph_gate.py"
TOOL_VERSION = "1.0.0"

SHADERGRAPH_MAIN_FILEID = -6465566751694194690

# ---------------------------------------------------------------------------
# Upstream reference constants (derived metadata only; no upstream source is
# embedded here).  Retrieved 2026-12-30 from the public Unity registry package
# com.unity.textmeshpro 3.2.0-pre.15 (tarball sha256 pinned below); its
# "Package Resources/TMP Essential Resources.unitypackage" contains the four
# TMP SRP ShaderGraphs and Assets/TextMesh Pro/Shaders/SDFFunctions.hlsl.
# ---------------------------------------------------------------------------
UPSTREAM_TMP_VERSION = "3.2.0-pre.15"
UPSTREAM_TMP_TARBALL_URL = (
    "https://download.packages.unity.com/com.unity.textmeshpro/-/"
    "com.unity.textmeshpro-3.2.0-pre.15.tgz"
)
UPSTREAM_TMP_TARBALL_SHA256 = (
    "31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940"
)
UPSTREAM_GRAPHS = {
    "TMP_SDF-URP Lit.shadergraph": {
        "sha256": "e0148ce8e5904232a4e711376a45b7af2a007fb9690c5a69c1cb4952a696cdbf",
        "bytes": 283866,
        "pathname": "Assets/TextMesh Pro/Shaders/TMP_SDF-URP Lit.shadergraph",
        "target": "urp",
    },
    "TMP_SDF-HDRP LIT.shadergraph": {
        "sha256": "bf68062f68b38b588abd1c354f64e905f824d9a2c47f92ebdd70a32989eb2097",
        "bytes": 287427,
        "pathname": "Assets/TextMesh Pro/Shaders/TMP_SDF-HDRP LIT.shadergraph",
        "target": "hdrp",
    },
    "TMP_SDF-HDRP UNLIT.shadergraph": {
        "sha256": "8a969c2d775079cce4e1c45d5eb6d3964b27d44dc884178363050c74fd5e9742",
        "bytes": 279909,
        "pathname": "Assets/TextMesh Pro/Shaders/TMP_SDF-HDRP UNLIT.shadergraph",
        "target": "hdrp",
    },
}
UPSTREAM_EXTRA_GRAPHS = {
    "TMP_SDF-URP Unlit.shadergraph": {
        "sha256": "dc15b6819ad87a4b34ed888ae2c274624efc0ada902d1a9e7752d87922414dcc",
        "bytes": 277012,
        "pathname": "Assets/TextMesh Pro/Shaders/TMP_SDF-URP Unlit.shadergraph",
        "note": "present in upstream TMP 3.2.0-pre.15 Essentials but not exported "
                "as a stub by AssetRipper for this project",
    },
}
UPSTREAM_CFN_SOURCE = {
    "guid": "96de908384869cd409c75efa351d5edf",
    "upstream_pathname": "Assets/TextMesh Pro/Shaders/SDFFunctions.hlsl",
    "sha256": "88cf0f62e4000b71750c059d0886b19504cd1cf10f39bb61ddc11b77a882d417",
    "bytes": 6021,
}
# GUIDs embedded inside graph default values (m_SerializedTexture/m_SerializedMesh).
EMBEDDED_GUID_INFO = {
    "0000000000000000e000000000000000": {
        "class": "builtin_extra",
        "detail": "Unity builtin extra resources GUID (preview mesh fileID 10210)",
    },
    "0000000000000000f000000000000000": {
        "class": "builtin_default",
        "detail": "Unity builtin default resources GUID",
    },
    "8f586378b4e144a9851e7b34d9b748ee": {
        "class": "upstream_tmp_reference",
        "detail": "upstream TMP 3.2.0-pre.15 LiberationSans SDF.asset GUID "
                  "(TMP PackageConversionData_Assets.json); project export assets "
                  "were re-GUIDed, so this embedded graph default does not resolve "
                  "in the exported project",
    },
    "dda5bcb0d1e9515498f6e4e038bbefe6": {
        "class": "upstream_embedded_unresolved",
        "detail": "embedded in all 4 upstream TMP 3.2.0-pre.15 SRP graphs and in "
                  "ShaderGraph 17.0.4 samples; absent from TMP Essentials metas, the "
                  "project, and Unity builtin-extra GUIDs; hypothesis: upstream stale "
                  "default texture hint, PENDING Unity import",
    },
}

# Public upstream package dependency facts (Unity-Technologies/Graphics,
# branch 6000.0/staging, package.json retrieved 2026-12-30).  Used only to
# report the import prerequisite chain; no package sources are stored here.
TARGET_PREREQS = {
    "urp": {
        "target_type_prefix": "UnityEditor.Rendering.Universal.ShaderGraph.",
        "packages": {
            "com.unity.shadergraph": {
                "version": "17.0.4",
                "dependencies": {
                    "com.unity.render-pipelines.core": "17.0.4",
                    "com.unity.searcher": "4.9.3",
                },
            },
            "com.unity.render-pipelines.universal": {
                "version": "17.0.4",
                "dependencies": {
                    "com.unity.render-pipelines.core": "17.0.4",
                    "com.unity.shadergraph": "17.0.4",
                    "com.unity.render-pipelines.universal-config": "17.0.3",
                },
            },
        },
    },
    "hdrp": {
        "target_type_prefix": "UnityEditor.Rendering.HighDefinition.ShaderGraph.",
        "packages": {
            "com.unity.shadergraph": {
                "version": "17.0.4",
                "dependencies": {
                    "com.unity.render-pipelines.core": "17.0.4",
                    "com.unity.searcher": "4.9.3",
                },
            },
            "com.unity.render-pipelines.high-definition": {
                "version": "17.0.4",
                "dependencies": {
                    "com.unity.modules.video": "1.0.0",
                    "com.unity.modules.animation": "1.0.0",
                    "com.unity.modules.imageconversion": "1.0.0",
                    "com.unity.render-pipelines.core": "17.0.4",
                    "com.unity.shadergraph": "17.0.4",
                    "com.unity.visualeffectgraph": "17.0.4",
                    "com.unity.render-pipelines.high-definition-config": "17.0.4",
                },
            },
        },
    },
}

YAML_REF_EXTS = {
    ".unity", ".prefab", ".mat", ".asset", ".controller", ".animator",
    ".overrideController", ".mixer", ".renderTexture", ".lighting", ".guiskin",
    ".fontsettings", ".physicMaterial", ".physicsMaterial2D", ".terrainlayer",
    ".flare", ".mask", ".preset", ".spriteatlas",
}
DOC_RE = re.compile(r"^--- !u!(\d+) &(-?\d+)(?: stripped)?\s*$", re.M)
GUID_LINE_RE = re.compile(r"^guid:\s*([0-9a-f]{32})\s*$", re.M)
GUID_ANY_RE = re.compile(r"guid:\s*([0-9a-f]{32})")
EMBEDDED_GUID_RE = re.compile(r"guid[^0-9a-f]{1,12}([0-9a-f]{32})", re.I)
HEX32_GUID_RE = re.compile(r"^[0-9a-f]{32}$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def posix_rel(path: Path, base: Path) -> str:
    return str(path)[len(str(base)) + 1:].replace("\\", "/")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def make_check(checks, cid, status, detail, **extra):
    item = {"id": cid, "status": status, "detail": detail}
    if extra:
        item["data"] = extra
    checks.append(item)
    return item


# ---------------------------------------------------------------------------
# Project index helpers
# ---------------------------------------------------------------------------
def build_asset_index(project: Path):
    assets = project / "Assets"
    idx = {
        "assets": {},        # rel -> Path
        "meta_guid": {},     # rel -> guid
        "guid_to_rel": {},   # guid -> rel
        "duplicate_guids": defaultdict(list),
        "meta_without_asset": [],
        "asset_without_meta": [],
        "guid_to_meta": {},  # guid -> rel (meta file)
    }
    if not assets.is_dir():
        return idx
    all_rels = []
    for dp, dn, fns in os.walk(assets):
        for fn in fns:
            p = Path(dp) / fn
            rel = posix_rel(p, project)
            all_rels.append(rel)
            if not rel.endswith(".meta"):
                idx["assets"][rel] = p
    for rel in sorted(all_rels):
        if not rel.endswith(".meta"):
            continue
        asset_rel = rel[:-5]
        p = project / rel
        txt = read_text(p)[:4000]
        m = GUID_LINE_RE.search(txt)
        if not m:
            idx["meta_without_asset"].append(rel + " (meta has no guid)")
            continue
        guid = m.group(1)
        idx["guid_to_meta"][guid] = rel
        if asset_rel not in idx["assets"]:
            idx["meta_without_asset"].append(asset_rel)
            continue
        idx["meta_guid"][asset_rel] = guid
        idx["duplicate_guids"][guid].append(asset_rel)
        idx["guid_to_rel"][guid] = asset_rel
    for rel in sorted(idx["assets"]):
        if rel not in idx["meta_guid"]:
            idx["asset_without_meta"].append(rel)
    idx["duplicate_guids"] = {
        g: v for g, v in idx["duplicate_guids"].items() if len(v) > 1
    }
    return idx


def build_upstream_ess_index(ess_dir: Path):
    """Index an extracted unitypackage (dirs containing 'pathname' + 'asset')."""
    idx = {}
    if not ess_dir or not ess_dir.is_dir():
        return idx
    for dp, dn, fns in os.walk(ess_dir):
        if "pathname" in fns and "asset" in fns:
            p = Path(dp)
            try:
                pathname = (p / "pathname").read_text(encoding="utf-8").strip()
            except OSError:
                continue
            idx[pathname] = p / "asset"
    return idx


# ---------------------------------------------------------------------------
# ShaderGraph parsing / structural audit
# ---------------------------------------------------------------------------
def parse_shadergraph_stream(text: str):
    """Parse Unity ShaderGraph multi-JSON object stream. Returns (objects, error)."""
    if text.startswith("\ufeff"):
        text = text[1:]
    dec = json.JSONDecoder()
    objs = []
    i = 0
    n = len(text)
    try:
        while True:
            while i < n and text[i] in " \r\n\t":
                i += 1
            if i >= n:
                break
            obj, end = dec.raw_decode(text, i)
            if end <= i:
                return objs, "decoder made no progress at offset %d" % i
            objs.append(obj)
            i = end
        if not objs:
            return objs, "empty shadergraph stream"
        return objs, None
    except Exception as exc:  # json.JSONDecodeError or similar
        return objs, "%s at offset %d" % (exc, i)


def walk_id_refs(node, path, out):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "m_Id" and isinstance(v, str) and v:
                out.append((v, path + "/" + k))
            else:
                walk_id_refs(v, path + "/" + k, out)
    elif isinstance(node, list):
        for j, v in enumerate(node):
            walk_id_refs(v, path + "[%d]" % j, out)


def extract_embedded_guids(raw_text: str):
    counts = Counter(EMBEDDED_GUID_RE.findall(raw_text))
    return dict(sorted(counts.items()))


def classify_embedded_guid(guid: str, asset_index) -> dict:
    if guid in EMBEDDED_GUID_INFO:
        info = dict(EMBEDDED_GUID_INFO[guid])
        info["resolved_in_project"] = guid in asset_index["guid_to_rel"]
        info["project_path"] = asset_index["guid_to_rel"].get(guid)
        return info
    if guid in asset_index["guid_to_rel"]:
        return {
            "class": "project_resolved",
            "detail": "resolves in project Assets metas",
            "resolved_in_project": True,
            "project_path": asset_index["guid_to_rel"][guid],
        }
    return {
        "class": "unresolved_unknown",
        "detail": "not a Unity builtin GUID, not in project Assets, not in pinned upstream table",
        "resolved_in_project": False,
        "project_path": None,
    }


def parse_saved_material_properties(text: str):
    """Return sorted union of saved property names from m_TexEnvs/m_Ints/m_Floats/m_Colors."""
    out = set()
    for sec in ("m_TexEnvs", "m_Ints", "m_Floats", "m_Colors"):
        mm = re.search(r"^    " + sec + r":[ \t]*\n", text, re.M)
        if not mm:
            continue
        for line in text[mm.end():].splitlines():
            if re.match(r"^ {0,4}\S", line):
                break
            m = re.match(r"^ {6}([A-Za-z_][A-Za-z0-9_]*):", line)
            if m:
                out.add(m.group(1))
    return out


def parse_material_shader_ref(text: str):
    m = re.search(
        r"m_Shader:\s*\{fileID:\s*(-?\d+)(?:,\s*guid:\s*([0-9a-f]{32}))?", text
    )
    if not m:
        return None
    return {"fileID": int(m.group(1)), "guid": m.group(2)}


def parse_stub_shader_name(path: Path):
    if not path.is_file() or path.suffix.lower() != ".shader":
        return None
    txt = read_text(path)
    m = re.search(r'^\s*Shader\s+"([^"]+)"', txt, re.M)
    return m.group(1) if m else None


def find_cfn_definition(source_text: str, func_name: str) -> bool:
    if not func_name:
        return False
    pat = re.compile(r"\b" + re.escape(func_name) + r"(?:_(?:float|half|real))?\s*\(")
    return bool(pat.search(source_text))


def audit_graph(project: Path, graph_rel: str, asset_index, pristine_index, pristine_root, checks):
    p = project / graph_rel
    guid = asset_index["meta_guid"].get(graph_rel)
    file_stem = Path(graph_rel).name
    if file_stem.endswith(".shadergraph"):
        file_stem = file_stem[: -len(".shadergraph")]
    result = {
        "path": graph_rel,
        "guid": guid,
        "sha256": sha256_file(p),
        "bytes": p.stat().st_size,
        "file_stem": file_stem,
        "meta_present": bool(guid),
        "structural": {"errors": [], "warnings": []},
        "counts": {},
        "targets": [],
        "provenance": {},
        "embedded_guids": {},
        "declared_property_refs": [],
        "declared_property_defaults": {},
        "cfn": {"count": 0, "names": [], "sources": {}},
        "runtime": {},
    }
    errs = result["structural"]["errors"]
    warns = result["structural"]["warnings"]

    if not guid:
        errs.append("GRAPH_META_MISSING: %s has no .meta GUID" % graph_rel)
        make_check(checks, "GRAPH_META_%s" % file_stem, "FAIL",
                   "graph has no .meta GUID", path=graph_rel)
    raw = read_text(p)
    objs, parse_err = parse_shadergraph_stream(raw)
    if parse_err:
        errs.append("GRAPH_JSON_PARSE_ERROR: %s" % parse_err)
        make_check(checks, "GRAPH_JSON_PARSE_%s" % file_stem, "FAIL",
                   "multi-JSON stream parse failed: %s" % parse_err, path=graph_rel)
        result["runtime"] = {"reachable": False, "reason": "parse_error"}
        return result
    if not isinstance(objs[0], dict) or objs[0].get("m_Type") != "UnityEditor.ShaderGraph.GraphData":
        errs.append("GRAPH_FIRST_OBJECT_NOT_GRAPH_DATA")
    graph = objs[0] if isinstance(objs[0], dict) else {}
    if graph.get("m_Type") != "UnityEditor.ShaderGraph.GraphData":
        errs.append("GRAPH_TYPE_INVALID: %r" % graph.get("m_Type"))

    # unique object ids
    id_objs = [o for o in objs if isinstance(o, dict) and "m_ObjectId" in o]
    ids = [o.get("m_ObjectId") for o in id_objs]
    dup_ids = [k for k, c in Counter(ids).items() if c > 1]
    if dup_ids:
        errs.append("GRAPH_DUPLICATE_OBJECT_IDS: %s" % dup_ids[:5])
    byid = {o["m_ObjectId"]: o for o in id_objs if isinstance(o.get("m_ObjectId"), str)}
    bad_ids = [i for i in ids if not (isinstance(i, str) and HEX32_GUID_RE.match(i))]
    if bad_ids:
        errs.append("GRAPH_INVALID_OBJECT_ID_FORMAT: %s" % bad_ids[:5])
    result["counts"]["objects"] = len(objs)
    result["counts"]["objects_with_id"] = len(id_objs)

    # graph-level lists
    for key in ("m_Properties", "m_Nodes", "m_GroupDatas", "m_KeywordDatas",
                "m_CategoryDatas", "m_StickyNoteDatas", "m_Dropdowns",
                "m_CategoryData", "m_Keywords"):
        val = graph.get(key)
        if val is None:
            continue
        items = val if isinstance(val, list) else [val]
        for it in items:
            if isinstance(it, dict) and it.get("m_Id") and it.get("m_Id") not in byid:
                errs.append("GRAPH_%s_REF_MISSING: %s" % (key, it.get("m_Id")))

    # every {"m_Id": non-empty string} inside the whole GraphData object must resolve
    id_refs = []
    walk_id_refs(graph, "", id_refs)
    for rid, rpath in id_refs:
        if rid not in byid:
            errs.append("GRAPH_ID_REF_UNRESOLVED: %s at %s" % (rid, rpath))
    # all objects: generic id refs outside slot objects too
    for o in objs[1:]:
        if not isinstance(o, dict):
            continue
        orefs = []
        for k, v in o.items():
            if k in ("m_Id",):
                continue
            if isinstance(v, (dict, list)):
                walk_id_refs(v, "", orefs)
        for rid, rpath in orefs:
            if rid not in byid:
                errs.append("OBJECT_ID_REF_UNRESOLVED: %s on %s %s" % (
                    rid, o.get("m_Type"), o.get("m_ObjectId")))

    # node slots -> slot objects, collect integer slot ids
    node_slots = {}
    slot_objects = {}
    for o in objs:
        if not isinstance(o, dict):
            continue
        if "m_ObjectId" in o and isinstance(o.get("m_Slots"), list):
            ints = set()
            for ref in o["m_Slots"]:
                sid = ref.get("m_Id") if isinstance(ref, dict) else None
                so = byid.get(sid)
                if so is None:
                    errs.append("NODE_SLOT_OBJECT_MISSING: %s on %s" % (
                        sid, o.get("m_ObjectId")))
                    continue
                if not isinstance(so.get("m_Id"), int):
                    errs.append("SLOT_INT_ID_MISSING: %s" % sid)
                    continue
                ints.add(so["m_Id"])
                slot_objects[id(so)] = o
            node_slots[o["m_ObjectId"]] = ints

    # edges
    edges = graph.get("m_Edges") or []
    for e in edges:
        for side, exp_type in (("m_OutputSlot", 1), ("m_InputSlot", 0)):
            s = e.get(side) or {}
            nid = (s.get("m_Node") or {}).get("m_Id")
            slotid = s.get("m_SlotId")
            node = byid.get(nid)
            if node is None:
                errs.append("EDGE_NODE_MISSING: %s" % nid)
                continue
            if slotid not in node_slots.get(nid, set()):
                errs.append("EDGE_SLOT_INT_MISSING: %s node %s slot %s" % (
                    side, node.get("m_Type"), slotid))
                continue
            sl = None
            for ref in node.get("m_Slots", []):
                so = byid.get(ref.get("m_Id"))
                if so is not None and so.get("m_Id") == slotid:
                    sl = so
                    break
            if sl is None or sl.get("m_SlotType") != exp_type:
                errs.append("EDGE_SLOT_DIRECTION_INVALID: %s node %s slot %s type %s" % (
                    side, node.get("m_Type"), slotid,
                    sl.get("m_SlotType") if sl else None))

    # property nodes
    prop_nodes = 0
    for o in objs:
        if isinstance(o, dict) and str(o.get("m_Type", "")).endswith("PropertyNode"):
            prop_nodes += 1
            pid = (o.get("m_Property") or {}).get("m_Id")
            pobj = byid.get(pid)
            if pobj is None:
                errs.append("PROPERTY_NODE_PROPERTY_MISSING: %s" % pid)
            elif not str(pobj.get("m_Type", "")).startswith("UnityEditor.ShaderGraph.Internal."):
                errs.append("PROPERTY_NODE_TARGET_NOT_SHADER_PROPERTY: %s" % pobj.get("m_Type"))

    # groups
    group_refs = set()
    group_objs = 0
    for o in objs:
        if isinstance(o, dict) and str(o.get("m_Type", "")).endswith("GroupData"):
            group_objs += 1
    for o in objs:
        if o is graph or not isinstance(o, dict):
            continue
        g = o.get("m_Group")
        if isinstance(g, dict) and g.get("m_Id"):
            group_refs.add(g["m_Id"])
            if g["m_Id"] not in byid:
                errs.append("GROUP_REF_MISSING: %s" % g["m_Id"])

    # shader properties
    props = [o for o in objs if isinstance(o, dict)
             and str(o.get("m_Type", "")).startswith("UnityEditor.ShaderGraph.Internal.")
             and str(o.get("m_Type", "")).endswith("ShaderProperty")]
    declared_refs = {}
    property_defaults = {}
    for pr in props:
        refname = pr.get("m_OverrideReferenceName") or pr.get("m_DefaultReferenceName") or ""
        if refname:
            declared_refs[refname] = pr.get("m_ObjectId")
            val = pr.get("m_Value")
            if isinstance(val, dict) and val and all(
                isinstance(x, (int, float)) for x in val.values()
            ):
                default_val = val
            elif isinstance(val, (int, float, bool, str)):
                default_val = val
            else:
                default_val = "<complex>" if val is not None else None
            property_defaults[refname] = {
                "type": pr.get("m_Type"),
                "name": pr.get("m_Name"),
                "default": default_val,
            }
    result["declared_property_refs"] = sorted(declared_refs)
    result["declared_property_defaults"] = property_defaults

    # custom function nodes
    cfn_sources = {}
    cfn_nodes = [o for o in objs if isinstance(o, dict)
                 and str(o.get("m_Type", "")).endswith("CustomFunctionNode")]
    cfn_names = []
    for o in cfn_nodes:
        name = o.get("m_FunctionName") or ""
        cfn_names.append(name)
        src_guid = o.get("m_FunctionSource")
        if not src_guid:
            if o.get("m_SourceType") == 1:
                body = o.get("m_FunctionBody") or ""
                if not body or "Enter function body here" in body:
                    errs.append("CFN_INLINE_BODY_PLACEHOLDER: %s" % name)
            else:
                errs.append("CFN_SOURCE_GUID_EMPTY: %s" % name)
            continue
        if src_guid not in cfn_sources:
            src_rel = asset_index["guid_to_rel"].get(src_guid)
            if src_rel is None:
                cfn_sources[src_guid] = {
                    "guid": src_guid,
                    "resolved": False,
                    "path": None,
                    "sha256": None,
                    "bytes": None,
                    "functions": [],
                }
            else:
                sp = asset_index["assets"][src_rel]
                cfn_sources[src_guid] = {
                    "guid": src_guid,
                    "resolved": True,
                    "path": src_rel,
                    "sha256": sha256_file(sp),
                    "bytes": sp.stat().st_size,
                    "functions": [],
                }
        info = cfn_sources[src_guid]
        if not info["resolved"]:
            errs.append("CFN_SOURCE_UNRESOLVED: %s guid %s" % (name, src_guid))
        else:
            stxt = read_text(asset_index["assets"][info["path"]])
            found = find_cfn_definition(stxt, name)
            info["functions"].append({"name": name, "definition_found": found})
            if not found:
                warns.append("CFN_FUNCTION_DEFINITION_NOT_FOUND: %s in %s" % (
                    name, info["path"]))
    result["cfn"] = {
        "count": len(cfn_nodes),
        "names": sorted(set(cfn_names)),
        "sources": cfn_sources,
    }

    # active targets
    targets = []
    for tref in graph.get("m_ActiveTargets") or []:
        tid = tref.get("m_Id") if isinstance(tref, dict) else tref
        tobj = byid.get(tid)
        if tobj is None:
            errs.append("TARGET_REF_MISSING: %s" % tid)
            continue
        ttype = tobj.get("m_Type")
        st_id = (tobj.get("m_ActiveSubTarget") or {}).get("m_Id")
        st_obj = byid.get(st_id) if st_id else None
        if st_id and st_obj is None:
            errs.append("TARGET_SUBTARGET_REF_MISSING: %s" % st_id)
        stype = st_obj.get("m_Type") if isinstance(st_obj, dict) else None
        pipeline = None
        for pname, pinfo in TARGET_PREREQS.items():
            if str(ttype).startswith(pinfo["target_type_prefix"]):
                pipeline = pname
        if pipeline is None:
            warns.append("UNKNOWN_TARGET_TYPE: %s" % ttype)
        targets.append({
            "object_id": tid,
            "type": ttype,
            "subtarget_type": stype,
            "pipeline": pipeline,
            "custom_editor_gui": tobj.get("m_CustomEditorGUI"),
        })
    result["targets"] = targets

    # block nodes / subgraphs
    block_descriptors = sorted(
        str(o.get("m_SerializedDescriptor")) for o in objs
        if isinstance(o, dict) and str(o.get("m_Type", "")).endswith("BlockNode")
    )
    subgraph_count = sum(1 for o in objs if isinstance(o, dict)
                         and "SubGraph" in str(o.get("m_Type", "")))
    result["counts"].update({
        "nodes": len(graph.get("m_Nodes") or []),
        "edges": len(edges),
        "properties": len(props),
        "property_nodes": prop_nodes,
        "groups": group_objs,
        "groups_referenced": len(group_refs),
        "custom_function_nodes": len(cfn_nodes),
        "block_nodes": len(block_descriptors),
        "subgraph_objects": subgraph_count,
        "active_targets": len(targets),
    })
    result["block_descriptors"] = block_descriptors

    # embedded GUIDs
    embedded = {}
    for g, count in extract_embedded_guids(raw).items():
        info = classify_embedded_guid(g, asset_index)
        info["count"] = count
        embedded[g] = info
        if info["class"] == "unresolved_unknown":
            warns.append("EMBEDDED_GUID_UNRESOLVED: %s x%d" % (g, count))
    result["embedded_guids"] = embedded
    classes = Counter(info["class"] for info in embedded.values())
    if any(k == "unresolved_unknown" for k in classes):
        make_check(checks, "GRAPH_EMBEDDED_GUIDS_%s" % file_stem, "WARN",
                   "embedded GUIDs: %s" % dict(sorted(classes.items())), path=graph_rel)
    else:
        detail = "embedded default-value GUIDs classified: %s" % dict(sorted(classes.items()))
        if "dda5bcb0d1e9515498f6e4e038bbefe6" in embedded:
            detail += ("; upstream-embedded hint dda5bcb0.. (present in all 4 upstream TMP "
                       "3.2.0-pre.15 SRP graphs) is not in project/upstream Essentials metas "
                       "(unresolved upstream artifact, PENDING Unity import)")
        make_check(checks, "GRAPH_EMBEDDED_GUIDS_%s" % file_stem, "INFO",
                   detail, path=graph_rel)

    # provenance vs pinned upstream
    gsha = result["sha256"]
    upstream_name = None
    for name, uinfo in UPSTREAM_GRAPHS.items():
        if uinfo["sha256"] == gsha:
            upstream_name = name
            break
    prov = {
        "pinned_upstream_version": UPSTREAM_TMP_VERSION,
        "pinned_upstream_tarball_sha256": UPSTREAM_TMP_TARBALL_SHA256,
        "sha256": gsha,
        "upstream_match": upstream_name is not None,
        "upstream_name": upstream_name,
        "upstream_expected_sha256": UPSTREAM_GRAPHS[upstream_name]["sha256"] if upstream_name else None,
    }
    result["provenance"] = prov
    if upstream_name and file_stem + ".shadergraph" != upstream_name:
        warns.append(
            "GRAPH_FILENAME_STEM_DIFFERS_UPSTREAM: file stem %r vs upstream %r "
            "(m_Path + stem gives %r); owner overlay flattened filenames; fix owned by agent-45"
            % (file_stem, upstream_name[:-len(".shadergraph")],
               (graph.get("m_Path") or "").rstrip("/") + "/" + file_stem))
    elif upstream_name is None:
        warns.append("GRAPH_NOT_PINNED_UPSTREAM: sha256 %s does not match pinned TMP 3.2.0-pre.15 graphs" % gsha)

    # generated shader name contract + pristine stub check
    m_path = (graph.get("m_Path") or "").rstrip("/")
    gen_name = (m_path + "/" + file_stem) if m_path else file_stem
    prov["graph_path"] = m_path
    prov["generated_shader_name"] = gen_name
    prov["upstream_stem"] = upstream_name[:-len(".shadergraph")] if upstream_name else None
    if upstream_name:
        prov["generated_shader_name_if_renamed_upstream"] = (
            (m_path + "/" + upstream_name[:-len(".shadergraph")]) if m_path else upstream_name[:-len(".shadergraph")]
        )
    if pristine_index is not None and guid:
        stub_rel = pristine_index["guid_to_rel"].get(guid)
        if stub_rel is None:
            errs.append("PRISTINE_STUB_NOT_FOUND: no pristine asset with graph GUID %s" % guid)
            prov["pristine_stub"] = None
        else:
            stub_path = pristine_root / stub_rel if pristine_root else None
            stub_name = parse_stub_shader_name(stub_path) if stub_path else None
            stub_obj = {
                "path": stub_rel,
                "declared_shader_name": stub_name,
                "sha256": sha256_file(stub_path) if stub_path and stub_path.is_file() else None,
                "guid_matches": True,
                "declared_name_matches_generated": stub_name == gen_name if stub_name else None,
            }
            prov["pristine_stub"] = stub_obj
            if stub_name and stub_name != gen_name:
                warns.append("GRAPH_GENERATED_NAME_MISMATCH: generated %r != stub declared %r" % (gen_name, stub_name))
            elif stub_name is None:
                prov["pristine_stub"]["note"] = "pristine asset is not a .shader stub with Shader header"
    elif pristine_index is None:
        prov["pristine_stub"] = None

    # structural checks summary
    if errs:
        make_check(checks, "GRAPH_STRUCTURE_%s" % file_stem, "FAIL",
                   "%d structural error(s)" % len(errs), errors=errs[:12], path=graph_rel)
    else:
        make_check(checks, "GRAPH_STRUCTURE_%s" % file_stem, "PASS",
                   "internal graph structure valid: %d objs, %d nodes, %d edges, %d props, %d CFNs"
                   % (len(objs), result["counts"]["nodes"], result["counts"]["edges"],
                      result["counts"]["properties"], result["counts"]["custom_function_nodes"]),
                   path=graph_rel)
    if warns:
        make_check(checks, "GRAPH_WARNINGS_%s" % file_stem, "WARN",
                   "; ".join(w[:220] for w in warns[:6]), path=graph_rel)
    else:
        make_check(checks, "GRAPH_WARNINGS_%s" % file_stem, "PASS",
                   "no graph warnings", path=graph_rel)
    if upstream_name:
        make_check(checks, "GRAPH_PROVENANCE_%s" % file_stem, "PASS",
                   "byte-identical upstream %s (%s)" % (upstream_name, UPSTREAM_TMP_VERSION),
                   sha256=gsha, path=graph_rel)
    else:
        make_check(checks, "GRAPH_PROVENANCE_%s" % file_stem, "WARN",
                   "sha256 not pinned to upstream TMP %s" % UPSTREAM_TMP_VERSION, sha256=gsha, path=graph_rel)
    result["structural"]["errors"] = errs
    result["structural"]["warnings"] = warns
    return result


# ---------------------------------------------------------------------------
# Runtime closure / usages
# ---------------------------------------------------------------------------
def parse_build_scenes(project: Path, asset_index, checks):
    out = {"path": "ProjectSettings/EditorBuildSettings.asset", "present": False,
           "scenes": [], "errors": []}
    p = project / "ProjectSettings" / "EditorBuildSettings.asset"
    if not p.is_file():
        make_check(checks, "BUILD_SCENES_FILE", "WARN",
                   "ProjectSettings/EditorBuildSettings.asset absent")
        return out
    out["present"] = True
    txt = read_text(p)
    blocks = re.findall(
        r"-\s*enabled:\s*(\d+)\s*\n\s*path:\s*(.+?)\s*\n\s*guid:\s*([0-9a-f]{32})",
        txt,
    )
    for enabled, path, guid in blocks:
        rel = path.strip().replace("\\", "/")
        exists = (project / rel).is_file()
        meta_guid = asset_index["meta_guid"].get(rel)
        entry = {
            "enabled": enabled == "1",
            "path": rel,
            "listed_guid": guid,
            "exists": exists,
            "meta_guid": meta_guid,
            "guid_matches": meta_guid == guid,
        }
        out["scenes"].append(entry)
        if entry["enabled"]:
            if not exists:
                out["errors"].append("BUILD_SCENE_MISSING: %s" % rel)
            elif meta_guid != guid:
                out["errors"].append("BUILD_SCENE_GUID_MISMATCH: %s listed %s meta %s" % (
                    rel, guid, meta_guid))
    if not blocks:
        out["errors"].append("BUILD_SCENES_PARSE_EMPTY")
    if out["errors"]:
        make_check(checks, "BUILD_SCENES", "FAIL",
                   "; ".join(out["errors"][:6]), scenes=len(blocks))
    else:
        make_check(checks, "BUILD_SCENES", "PASS",
                   "%d build scenes resolve; enabled GUIDs match metas" % len(blocks))
    return out


def scan_script_resources_loads(project: Path, asset_index):
    """Parse literal Resources.Load* paths in .cs files and resolve to Assets/Resources files.

    Also classifies dynamic (non-literal) Resources.Load calls by requested generic type.
    A call typed AudioClip/TextAsset/Sprite/Texture2D cannot return a .mat or .shadergraph
    (Unity Resources.Load returns null / wrong-type object for a mismatched asset type).
    """
    assets = project / "Assets"
    literals = []
    dynamic_calls = []
    scan_re = re.compile(
        r'Resources\.Load(?:All|Async)?\s*(?:<\s*([^>]+?)\s*>)?\s*\(\s*"([^"]+)"'
    )
    dyn_re = re.compile(
        r'Resources\.Load(?:All|Async)?\s*(?:<\s*([^>]+?)\s*>)?\s*\(\s*([^"\s)])'
    )
    for dp, dn, fns in os.walk(assets):
        for fn in fns:
            if not fn.endswith(".cs"):
                continue
            p = Path(dp) / fn
            rel = posix_rel(p, project)
            txt = read_text(p)
            lines = txt.splitlines()
            for m in scan_re.finditer(txt):
                line = txt[: m.start()].count("\n") + 1
                literals.append({
                    "script": rel,
                    "line": line,
                    "type": (m.group(1) or "").strip() or "unspecified",
                    "path": m.group(2),
                })
            for m in dyn_re.finditer(txt):
                line = txt[: m.start()].count("\n") + 1
                stmt = lines[line - 1].strip()[:220] if line - 1 < len(lines) else ""
                dynamic_calls.append({
                    "script": rel,
                    "line": line,
                    "type": (m.group(1) or "").strip() or "unspecified",
                    "statement": stmt,
                })
    # index Assets/Resources files by rel-without-extension and basename stem, case-insensitive
    res_root = assets / "Resources"
    by_stem = defaultdict(list)
    by_full = defaultdict(list)
    if res_root.is_dir():
        for dp, dn, fns in os.walk(res_root):
            for fn in fns:
                p = Path(dp) / fn
                rel = posix_rel(p, project)
                if rel.endswith(".meta"):
                    continue
                sub = posix_rel(p, res_root)
                noext = sub[: -len(Path(sub).suffix)] if Path(sub).suffix else sub
                by_full[sub.lower()].append(rel)
                by_stem[noext.lower()].append(rel)
    resolved = []
    unresolved = []
    for lit in literals:
        q = lit["path"].strip().replace("\\", "/").lstrip("/")
        ql = q.lower()
        matches = set()
        if ql in by_full:
            matches.update(by_full[ql])
        if ql in by_stem:
            matches.update(by_stem[ql])
        if not matches:
            unresolved.append({"script": lit["script"], "line": lit["line"],
                               "type": lit["type"], "path": lit["path"]})
        for mrel in sorted(matches):
            resolved.append({"script": lit["script"], "line": lit["line"],
                             "type": lit["type"],
                             "load_path": lit["path"], "asset": mrel,
                             "exact_case": posix_rel(project / mrel, res_root).lower().startswith(ql)})
    dynamic_types = Counter(c["type"] for c in dynamic_calls)
    # Types that could legally return or wrap a Material/Shader/FontAsset.  Unspecified generic
    # types return UnityEngine.Object and are treated as ambiguous.
    risky_types = {"unspecified", "Object", "UnityEngine.Object", "Material", "Shader",
                   "TMP_FontAsset", "Font", "ScriptableObject", "MonoBehaviour"}
    risky_calls = [c for c in dynamic_calls if c["type"] in risky_types]
    return {
        "literal_loads": len(literals),
        "literal_types": dict(sorted(Counter(l["type"] for l in literals).items())),
        "dynamic_load_calls_not_statically_resolvable": len(dynamic_calls),
        "dynamic_types": dict(sorted(dynamic_types.items())),
        "dynamic_calls": dynamic_calls,
        "dynamic_calls_with_graph_capable_or_unspecified_type": risky_calls,
        "resolved_roots": sorted({r["asset"] for r in resolved}),
        "resolved": resolved,
        "unresolved_literals": unresolved,
    }


def scan_script_shader_finds(project: Path):
    """Find literal and dynamic Shader.Find calls in .cs scripts."""
    assets = project / "Assets"
    literal = []
    dynamic = []
    lit_re = re.compile(r'Shader\.Find\s*\(\s*"([^"]+)"')
    dyn_re = re.compile(r'Shader\.Find\s*\(\s*([^"\s)])')
    for dp, dn, fns in os.walk(assets):
        for fn in fns:
            if not fn.endswith(".cs"):
                continue
            p = Path(dp) / fn
            rel = posix_rel(p, project)
            txt = read_text(p)
            lines = txt.splitlines()
            for m in lit_re.finditer(txt):
                line = txt[: m.start()].count("\n") + 1
                literal.append({"script": rel, "line": line, "shader_name": m.group(1)})
            for m in dyn_re.finditer(txt):
                line = txt[: m.start()].count("\n") + 1
                stmt = lines[line - 1].strip()[:220] if line - 1 < len(lines) else ""
                dynamic.append({"script": rel, "line": line, "statement": stmt})
    return {"literal": literal, "dynamic": dynamic}


def scan_script_mentions(project: Path, needles):
    """Find script mentions of interesting basenames/paths (case-insensitive)."""
    assets = project / "Assets"
    hits = defaultdict(list)
    low = [(n, n.lower()) for n in needles if n]
    for dp, dn, fns in os.walk(assets):
        for fn in fns:
            if not fn.endswith(".cs"):
                continue
            p = Path(dp) / fn
            rel = posix_rel(p, project)
            txt = read_text(p).lower()
            for orig, n in low:
                if n in txt:
                    if len(hits[orig]) < 8:
                        hits[orig].append(rel)
    return dict(sorted(hits.items()))


def scan_tmp_components(project: Path, asset_index, build_scene_rels, prefab_rels, graph_guid_to_rel, checks):
    assets = project / "Assets"
    tmp_dll_guids = set()
    for rel in asset_index["assets"]:
        if rel.endswith("/Unity.TextMeshPro.dll") or rel == "Assets/Plugins/Unity.TextMeshPro.dll":
            g = asset_index["meta_guid"].get(rel)
            if g:
                tmp_dll_guids.add(g)
    entries = []
    if tmp_dll_guids:
        for rel in list(build_scene_rels) + list(prefab_rels):
            p = project / rel
            if not p.is_file():
                continue
            txt = read_text(p)
            docs = list(DOC_RE.finditer(txt))
            for i, m in enumerate(docs):
                if m.group(1) != "114":
                    continue
                end = docs[i + 1].start() if i + 1 < len(docs) else len(txt)
                body = txt[m.end():end]
                if "m_fontAsset:" not in body:
                    continue
                sm = re.search(r"m_Script:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", body)
                if not sm or sm.group(1) not in tmp_dll_guids:
                    continue
                fm = re.search(r"m_fontAsset:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", body)
                fg = fm.group(1) if fm else None
                font_rel = asset_index["guid_to_rel"].get(fg) if fg else None
                mm = re.search(r"m_sharedMaterial:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", body)
                mg = mm.group(1) if mm else None
                mat_rel = asset_index["guid_to_rel"].get(mg) if mg else None
                # font asset's own m_Material
                font_mat_rel = None
                font_mat_guid = None
                font_shader_name = None
                if font_rel and font_rel in asset_index["assets"]:
                    ftxt = read_text(asset_index["assets"][font_rel])
                    fmm = re.search(r"m_Material:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", ftxt)
                    if fmm:
                        font_mat_guid = fmm.group(1)
                        font_mat_rel = asset_index["guid_to_rel"].get(font_mat_guid)
                if mat_rel and mat_rel in asset_index["assets"]:
                    mtxt = read_text(asset_index["assets"][mat_rel])
                    sref = parse_material_shader_ref(mtxt)
                    if sref and sref["guid"]:
                        sh_rel = asset_index["guid_to_rel"].get(sref["guid"])
                        font_shader_name = sh_rel
                en = re.search(r"m_Enabled:\s*(\d+)", body)
                entries.append({
                    "file": rel,
                    "component_id": m.group(2),
                    "enabled": (en.group(1) == "1") if en else None,
                    "font_asset": font_rel,
                    "font_asset_guid": fg,
                    "shared_material": mat_rel,
                    "shared_material_guid": mg,
                    "font_material": font_mat_rel,
                    "font_material_guid": font_mat_guid,
                    "material_shader": font_shader_name,
                    "shared_material_shader": None,
                })
    # compute graph classification for both the font asset material and the TMP sharedMaterial
    graph_guids = set(graph_guid_to_rel)
    for e in entries:
        for mat_key, sh_key, flag in (
            ("font_material", "material_shader", "material_shader_is_shadergraph"),
            ("shared_material", "shared_material_shader", "shared_material_shader_is_shadergraph"),
        ):
            sh_rel = e.get(sh_key)
            if not sh_rel and e.get(mat_key) in asset_index["assets"]:
                mtxt = read_text(asset_index["assets"][e[mat_key]])
                sref = parse_material_shader_ref(mtxt)
                if sref and sref.get("guid"):
                    sh_rel = asset_index["guid_to_rel"].get(sref["guid"])
                    e[sh_key] = sh_rel
            g = asset_index["meta_guid"].get(sh_rel) if sh_rel else None
            e[flag] = bool(g and g in graph_guids)
    used_fonts = Counter(e["font_asset"] for e in entries if e["font_asset"])
    used_font_shaders = Counter(e["material_shader"] for e in entries if e["material_shader"])
    used_shared_shaders = Counter(e["shared_material_shader"] for e in entries
                                  if e["shared_material_shader"])
    graph_components = [e for e in entries
                        if e["material_shader_is_shadergraph"]
                        or e["shared_material_shader_is_shadergraph"]]
    out = {
        "tmp_runtime_dll_guids": sorted(tmp_dll_guids),
        "components_with_font_asset": len(entries),
        "enabled_components": sum(1 for e in entries if e["enabled"]),
        "fonts_used": dict(used_fonts.most_common()),
        "font_material_shaders_used": dict(used_font_shaders.most_common()),
        "shared_material_shaders_used": dict(used_shared_shaders.most_common()),
        "graph_shader_components": len(graph_components),
        "components": entries,
    }
    if not tmp_dll_guids:
        make_check(checks, "TMP_COMPONENT_CENSUS", "WARN",
                   "Unity.TextMeshPro.dll meta not found; TMP component census skipped")
    elif graph_components:
        make_check(checks, "TMP_COMPONENT_CENSUS", "FAIL",
                   "%d TMP scene/prefab component(s) use a graph-shader material" % len(graph_components))
    else:
        make_check(checks, "TMP_COMPONENT_CENSUS", "PASS",
                   "%d TMP components in build scenes/prefabs; 0 use graph-shader materials; fonts: %s"
                   % (len(entries), ", ".join(sorted(used_fonts))))
    return out


def scan_tmp_settings(project: Path, asset_index):
    out = {"path": None, "default_font_asset": None, "default_font_material": None,
           "default_font_shader": None, "default_font_shader_is_shadergraph": None,
           "default_sprite_asset": None, "default_style_sheet": None,
           "refs": [], "ref_targets": []}
    res_root = project / "Assets" / "Resources"
    settings_rel = None
    if res_root.is_dir():
        for dp, dn, fns in os.walk(res_root):
            for fn in fns:
                if fn.lower() == "tmp settings.asset":
                    settings_rel = posix_rel(Path(dp) / fn, project)
    out["path"] = settings_rel
    if not settings_rel or settings_rel not in asset_index["assets"]:
        return out
    txt = read_text(asset_index["assets"][settings_rel])
    out["refs"] = sorted(set(GUID_ANY_RE.findall(txt)))
    out["ref_targets"] = [
        {"guid": g, "path": asset_index["guid_to_rel"].get(g),
         "resolved": g in asset_index["guid_to_rel"]}
        for g in out["refs"]
    ]
    stm = re.search(r"m_defaultStyleSheet:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", txt)
    if stm:
        out["default_style_sheet"] = asset_index["guid_to_rel"].get(stm.group(1))
    dm = re.search(r"m_defaultFontAsset:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", txt)
    sm = re.search(r"m_defaultSpriteAsset:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", txt)
    if dm:
        out["default_font_asset"] = asset_index["guid_to_rel"].get(dm.group(1))
        if out["default_font_asset"]:
            ftxt = read_text(project / out["default_font_asset"])
            fmm = re.search(r"m_Material:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", ftxt)
            if fmm:
                out["default_font_material"] = asset_index["guid_to_rel"].get(fmm.group(1))
                if out["default_font_material"]:
                    mtxt = read_text(project / out["default_font_material"])
                    sref = parse_material_shader_ref(mtxt)
                    if sref and sref["guid"]:
                        out["default_font_shader"] = asset_index["guid_to_rel"].get(sref["guid"])
    if sm:
        out["default_sprite_asset"] = asset_index["guid_to_rel"].get(sm.group(1))
    return out


def compute_runtime_closure(project: Path, asset_index, graph_results, checks):
    assets = project / "Assets"
    # outgoing guid refs per YAML asset
    out_refs = {}
    in_refs = defaultdict(set)
    for rel, p in asset_index["assets"].items():
        if Path(rel).suffix.lower() not in YAML_REF_EXTS:
            continue
        txt = read_text(p)
        gs = set(GUID_ANY_RE.findall(txt))
        out_refs[rel] = gs
        for g in gs:
            in_refs[g].add(rel)

    build = parse_build_scenes(project, asset_index, checks)
    scene_rels = [s["path"] for s in build["scenes"] if s["enabled"]]
    prefab_rels = sorted(r for r in asset_index["assets"] if r.endswith(".prefab"))
    script_loads = scan_script_resources_loads(project, asset_index)
    tmp_settings = scan_tmp_settings(project, asset_index)
    tmp_components = scan_tmp_components(project, asset_index, scene_rels, prefab_rels,
                                         {r["guid"]: r["path"] for r in graph_results if r["guid"]},
                                         checks)
    graph_guids = {r["guid"] for r in graph_results if r.get("guid")}
    def_sh = tmp_settings.get("default_font_shader")
    tmp_settings["default_font_shader_is_shadergraph"] = bool(
        def_sh and asset_index["meta_guid"].get(def_sh) in graph_guids
    )
    if graph_results:
        if not tmp_settings["path"]:
            make_check(checks, "TMP_SETTINGS_DEFAULT_FONT", "WARN",
                       "TMP Settings.asset not found; default font chain unknown")
        elif tmp_settings["default_font_shader_is_shadergraph"]:
            make_check(checks, "TMP_SETTINGS_DEFAULT_FONT", "FAIL",
                       "TMP default font asset uses graph shader %s" % def_sh)
        elif tmp_settings.get("default_font_shader"):
            make_check(checks, "TMP_SETTINGS_DEFAULT_FONT", "PASS",
                       "TMP default font = %s -> material %s -> classic shader %s"
                       % (tmp_settings.get("default_font_asset"),
                          tmp_settings.get("default_font_material"),
                          tmp_settings.get("default_font_shader")))
        else:
            make_check(checks, "TMP_SETTINGS_DEFAULT_FONT", "WARN",
                       "TMP default font material/shader could not be resolved")
        risky_dyn = script_loads["dynamic_calls_with_graph_capable_or_unspecified_type"]
        if risky_dyn:
            make_check(checks, "RUNTIME_SCRIPT_DYNAMIC_LOADS", "WARN",
                       "%d dynamic Resources.Load call(s) have graph-capable or unspecified generic type; "
                       "static runtime-dead proof is incomplete for these call sites"
                       % len(risky_dyn),
                       samples=risky_dyn[:8])
        else:
            make_check(checks, "RUNTIME_SCRIPT_DYNAMIC_LOADS", "PASS",
                       "%d dynamic Resources.Load calls all typed %s; none can return a Material/Shader/FontAsset"
                       % (script_loads["dynamic_load_calls_not_statically_resolvable"],
                          ", ".join("%s x%d" % (k, v) for k, v in script_loads["dynamic_types"].items())))

    roots = {}
    for sr in scene_rels:
        if sr in asset_index["assets"]:
            roots[sr] = "build_scene"
    for pr in prefab_rels:
        roots[pr] = "prefab"
    if tmp_settings["path"]:
        roots[tmp_settings["path"]] = "tmp_settings"
    for rr in script_loads["resolved_roots"]:
        roots.setdefault(rr, "script_resources_load_literal")

    # graph/material basenames for script mention scan
    graph_by_guid = {r["guid"]: r for r in graph_results if r["guid"]}
    graph_mats = defaultdict(list)
    material_audit = {}
    for rel, p in sorted(asset_index["assets"].items()):
        if not rel.endswith(".mat"):
            continue
        txt = read_text(p)
        sref = parse_material_shader_ref(txt)
        if not sref or sref["guid"] not in graph_by_guid:
            continue
        gr = graph_by_guid[sref["guid"]]
        keys = parse_saved_material_properties(txt)
        declared = set(gr.get("declared_property_refs") or [])
        defaults = gr.get("declared_property_defaults") or {}
        missing = sorted(declared - keys)
        missing_defaults = {k: defaults.get(k) for k in missing}
        all_missing_defaulted = all(
            isinstance(missing_defaults[k], dict)
            and missing_defaults[k].get("default") not in (None, "<complex>")
            for k in missing
        )
        mat_info = {
            "path": rel,
            "graph": gr["path"],
            "graph_guid": sref["guid"],
            "shader_fileID": sref["fileID"],
            "fileID_ok": sref["fileID"] == SHADERGRAPH_MAIN_FILEID,
            "saved_property_count": len(keys),
            "missing_declared_properties": missing,
            "missing_declared_property_defaults": missing_defaults,
            "all_missing_declared_properties_have_graph_defaults": all_missing_defaulted,
            "extra_saved_properties_count": len(keys - declared),
        }
        material_audit[rel] = mat_info
        graph_mats[gr["path"]].append(rel)
        if not mat_info["fileID_ok"]:
            make_check(checks, "MATERIAL_FILEID_%s" % Path(rel).name, "FAIL",
                       "m_Shader fileID %s != ShaderGraph main fileID %s"
                       % (sref["fileID"], SHADERGRAPH_MAIN_FILEID), material=rel)
    for gr in graph_results:
        mats = graph_mats.get(gr["path"], [])
        omit = sum(1 for m in mats if material_audit[m]["missing_declared_properties"])
        omit_defaulted = sum(1 for m in mats if material_audit[m]["missing_declared_properties"]
                             and material_audit[m]["all_missing_declared_properties_have_graph_defaults"])
        make_check(checks, "MATERIAL_BINDINGS_%s" % gr["file_stem"],
                   "PASS" if mats else "INFO",
                   "%d material(s) bind graph with fileID %s; %d omit declared props (%d all graph-defaulted)"
                   % (len(mats), SHADERGRAPH_MAIN_FILEID, omit, omit_defaulted),
                   materials=mats)
    if material_audit:
        missing_all = {m: info["missing_declared_properties"]
                       for m, info in material_audit.items()
                       if info["missing_declared_properties"]}
        bad_default = [m for m, info in material_audit.items()
                       if info["missing_declared_properties"]
                       and not info["all_missing_declared_properties_have_graph_defaults"]]
        if bad_default:
            make_check(checks, "MATERIAL_PROPERTY_DEFAULTS", "WARN",
                       "material(s) omit declared properties without a simple graph default: %s"
                       % ", ".join(sorted(bad_default)),
                       missing=missing_all)
        else:
            default_summary = {}
            for m, info in material_audit.items():
                for k in info["missing_declared_properties"]:
                    d = info["missing_declared_property_defaults"].get(k) or {}
                    default_summary.setdefault(k, set()).add(
                        "%s=%s" % (d.get("type", "?").split(".")[-1], json.dumps(d.get("default")))
                    )
            desc = "; ".join(
                "%s: %s" % (k, ", ".join(sorted(v))) for k, v in sorted(default_summary.items())
            )
            make_check(checks, "MATERIAL_PROPERTY_DEFAULTS", "PASS",
                       "%d material(s): the only omitted declared properties are graph properties with "
                       "simple non-null defaults (%s); default-value omission is benign by Unity shader "
                       "default semantics (hypothesis; final confirmation PENDING Unity import)"
                       % (len(material_audit), desc),
                       missing=missing_all)

    # script Shader.Find and text mention scans
    shader_finds = scan_script_shader_finds(project)
    needle_names = set()
    for gr in graph_results:
        needle_names.add(Path(gr["path"]).name)
        needle_names.add(gr["file_stem"])
        prov = gr.get("provenance") or {}
        for key in ("upstream_name", "generated_shader_name",
                    "generated_shader_name_if_renamed_upstream"):
            val = prov.get(key)
            if val:
                needle_names.add(val)
                needle_names.add(val.replace(".shadergraph", ""))
        mpath = prov.get("graph_path") or ""
        ustem = prov.get("upstream_stem")
        if mpath and ustem:
            needle_names.add((mpath.rstrip("/") + "/" + ustem).lstrip("/"))
    for mrel in material_audit:
        needle_names.add(Path(mrel).stem)
        needle_names.add(Path(mrel).name)
    script_mentions = scan_script_mentions(project, sorted(needle_names))

    shader_find_matches_total = 0
    for gr in graph_results:
        gguid = gr.get("guid")
        prov = gr.get("provenance") or {}
        candidate_names = set()
        for key in ("generated_shader_name", "generated_shader_name_if_renamed_upstream"):
            if prov.get(key):
                candidate_names.add(prov[key])
        if prov.get("graph_path") and prov.get("upstream_stem"):
            candidate_names.add(prov["graph_path"].rstrip("/") + "/" + prov["upstream_stem"])
        stub_obj = prov.get("pristine_stub") or {}
        if stub_obj.get("declared_shader_name"):
            candidate_names.add(stub_obj["declared_shader_name"])
        find_matches = [f for f in shader_finds["literal"] if f["shader_name"] in candidate_names]
        shader_find_matches_total += len(find_matches)
        runtime = {
            "reachable": False,
            "reachability_paths": [],
            "reverse_closure": [],
            "direct_referrer_materials": graph_mats.get(gr["path"], []),
            "resources_folder_chain": [],
            "all_referrers_static": [],
            "candidate_shader_names": sorted(candidate_names),
            "script_shader_find_matches": find_matches,
        }
        if find_matches:
            make_check(checks, "RUNTIME_SHADER_FIND_%s" % gr["file_stem"], "FAIL",
                       "script literal Shader.Find matches graph shader name(s): %s"
                       % ", ".join(sorted({f["shader_name"] for f in find_matches})),
                       path=gr["path"])
        if gguid:
            visited = {gguid}
            # queue entries: (guid, path_from_node_to_graph)
            q = deque([(gguid, [gr["path"]])])
            paths = []
            while q:
                g, chain = q.popleft()
                for ref_file in sorted(in_refs.get(g, set())):
                    if ref_file in chain:
                        continue
                    new_chain = [ref_file] + chain
                    if ref_file in roots:
                        paths.append({
                            "root": ref_file,
                            "root_kind": roots[ref_file],
                            "chain": new_chain,
                        })
                    runtime["all_referrers_static"].append({
                        "referrer": ref_file,
                        "target_guid": g,
                        "refers_to": asset_index["guid_to_rel"].get(g),
                        "is_root": ref_file in roots,
                        "root_kind": roots.get(ref_file),
                    })
                    file_guid = asset_index["meta_guid"].get(ref_file)
                    if file_guid and file_guid not in visited and Path(ref_file).suffix.lower() in YAML_REF_EXTS:
                        visited.add(file_guid)
                        runtime["reverse_closure"].append(ref_file)
                        q.append((file_guid, new_chain))
            runtime["reachable"] = bool(paths)
            runtime["reachability_paths"] = paths[:8]
            runtime["reverse_closure"] = sorted(set(runtime["reverse_closure"]))
            runtime["resources_folder_chain"] = sorted(
                r for r in set(runtime["reverse_closure"] + graph_mats.get(gr["path"], []))
                if r.startswith("Assets/Resources/")
            )
        gr["runtime"] = runtime
        if runtime["reachable"]:
            make_check(checks, "RUNTIME_REACHABLE_%s" % gr["file_stem"], "FAIL",
                       "graph reachable from runtime root(s): %s"
                       % "; ".join("%s -> %s" % (p["root_kind"], " -> ".join(p["chain"]))
                                   for p in runtime["reachability_paths"][:2]),
                       path=gr["path"])
        else:
            make_check(checks, "RUNTIME_REACHABLE_%s" % gr["file_stem"], "PASS",
                       "not reachable from build scenes, prefabs, TMP Settings, script literal "
                       "Resources.Load roots, or script Shader.Find names; Resources-folder-only "
                       "chain: %s"
                       % (", ".join(runtime["resources_folder_chain"]) or "none"),
                       path=gr["path"])

    if graph_results:
        dyn_finds = shader_finds["dynamic"]
        if shader_find_matches_total:
            # per-graph RUNTIME_SHADER_FIND_* FAIL checks were already added
            pass
        elif dyn_finds:
            make_check(checks, "RUNTIME_SHADER_FIND", "WARN",
                       "%d dynamic Shader.Find call(s) not statically resolvable; graph name match unproven"
                       % len(dyn_finds), samples=dyn_finds[:8])
        else:
            make_check(checks, "RUNTIME_SHADER_FIND", "PASS",
                       "0 of %d literal Shader.Find call(s) match graph shader names; 0 dynamic Shader.Find calls%s"
                       % (len(shader_finds["literal"]),
                          " (calls: %s)" % ", ".join(sorted({f["shader_name"] for f in shader_finds["literal"]}))
                          if shader_finds["literal"] else ""))
    return {
        "roots": {
            "build_scenes": scene_rels,
            "prefab_count": len(prefab_rels),
            "tmp_settings": tmp_settings["path"],
            "script_resources_load_resolved_count": len(script_loads["resolved_roots"]),
        },
        "build_scenes": build,
        "script_loads": script_loads,
        "script_shader_find_literal": shader_finds["literal"],
        "script_shader_find_dynamic": shader_finds["dynamic"],
        "script_mentions_of_graph_materials": script_mentions,
        "tmp_settings": tmp_settings,
        "tmp_components": tmp_components,
        "material_audit": material_audit,
    }


# ---------------------------------------------------------------------------
# Packages / prerequisites
# ---------------------------------------------------------------------------
def audit_packages_and_prereqs(project: Path, asset_index, graph_results, checks):
    manifest_path = project / "Packages" / "manifest.json"
    manifest = {}
    manifest_err = None
    if manifest_path.is_file():
        try:
            mj = json.loads(read_text(manifest_path))
            manifest = mj.get("dependencies") or {}
        except Exception as exc:
            manifest_err = str(exc)
    else:
        manifest_err = "missing Packages/manifest.json"
    pipelines = sorted({t["pipeline"] for gr in graph_results for t in gr.get("targets", [])
                        if t.get("pipeline")})
    required = {}
    for pl in pipelines:
        for pkg, pinfo in TARGET_PREREQS[pl]["packages"].items():
            required.setdefault(pkg, {
                "version": pinfo["version"],
                "dependencies": pinfo["dependencies"],
                "required_by": [],
            })["required_by"].append(pl)

    package_state = {}
    for pkg, info in sorted(required.items()):
        embedded_dir = project / "Packages" / pkg
        emb = {"present": embedded_dir.is_dir(), "version": None, "cs_files": 0,
               "asmdef_files": 0, "hlsl_files": 0, "package_json": None}
        if embedded_dir.is_dir():
            pj = embedded_dir / "package.json"
            if pj.is_file():
                try:
                    j = json.loads(read_text(pj))
                    emb["package_json"] = {"name": j.get("name"), "version": j.get("version"),
                                           "dependencies": j.get("dependencies") or {}}
                    emb["version"] = j.get("version")
                except Exception:
                    pass
            for dp, dn, fns in os.walk(embedded_dir):
                for fn in fns:
                    low = fn.lower()
                    if low.endswith(".cs"):
                        emb["cs_files"] += 1
                    elif low.endswith(".asmdef"):
                        emb["asmdef_files"] += 1
                    elif low.endswith((".hlsl", ".cginc", ".shader", ".shadergraph")):
                        emb["hlsl_files"] += 1
        package_state[pkg] = {
            "manifest_version": manifest.get(pkg),
            "embedded": emb,
            "required_version": info["version"],
            "required_dependencies": info["dependencies"],
            "required_by": sorted(set(info["required_by"])),
            "satisfied": manifest.get(pkg) is not None or emb["present"],
        }

    dlls = sorted(
        Path(rel).name[: -len(".dll")]
        for rel in asset_index["assets"]
        if rel.startswith("Assets/Plugins/") and rel.lower().endswith(".dll")
    )
    precompiled_render_dlls = [
        d for d in dlls
        if d.startswith("Unity.RenderPipelines")
        or d.startswith("Unity.RenderPipeline.")
        or d == "Unity.TextMeshPro"
    ]
    editor_markers = []
    for root in (project / "Assets", project / "Packages"):
        if not root.is_dir():
            continue
        for dp, dn, fns in os.walk(root):
            for fn in fns:
                low = fn.lower()
                if fn.endswith((".dll", ".asmdef")) and any(
                    k in low for k in ("shadergraph.editor", "textmeshpro.editor",
                                       "renderpipeline.universal.editor", "highdefinition.editor")
                ):
                    editor_markers.append(posix_rel(Path(dp) / fn, project))

    custom_guis = sorted({t.get("custom_editor_gui") for gr in graph_results
                          for t in gr.get("targets", []) if t.get("custom_editor_gui")})
    out = {
        "manifest_path": "Packages/manifest.json",
        "manifest_present": manifest_path.is_file(),
        "manifest_error": manifest_err,
        "manifest_dependency_count": len(manifest),
        "manifest_dependencies": sorted(manifest),
        "required_packages": package_state,
        "pipelines": pipelines,
        "target_prereq_table": {pl: TARGET_PREREQS[pl] for pl in pipelines},
        "plugin_dll_count": len(dlls),
        "plugin_dlls": dlls,
        "precompiled_render_pipeline_runtime_dlls": precompiled_render_dlls,
        "precompiled_tmp_runtime_dll_present": "Unity.TextMeshPro" in dlls,
        "editor_assembly_markers": sorted(set(editor_markers)),
        "custom_editor_gui_classes": custom_guis,
    }
    if not graph_results:
        return out
    missing = [p for p, st in package_state.items() if not st["satisfied"]]
    full_dupe = []
    for p, st in package_state.items():
        if st["embedded"]["present"] and st["embedded"]["cs_files"] > 0:
            full_dupe.append(p)
    if missing:
        make_check(checks, "PACKAGE_PREREQS", "WARN",
                   "packages required by graph targets are absent from manifest and Packages/: %s; "
                   "%d precompiled plugin DLL(s) include %d render-pipeline/TMP runtime DLL(s); "
                   "shader-only embed option has 0 C#/asmdef"
                   % (", ".join(missing), len(dlls), len(precompiled_render_dlls)),
                   missing=missing,
                   required_versions={p: package_state[p]["required_version"] for p in missing},
                   precompiled_render_pipeline_runtime_dlls=precompiled_render_dlls,
                   source="Unity-Technologies/Graphics 6000.0/staging package.json (derived metadata)")
    else:
        make_check(checks, "PACKAGE_PREREQS",
                   "WARN" if full_dupe else "PASS",
                   "graph packages present in manifest/Packages%s" % (
                       " (full embed with C#: %s)" % ", ".join(full_dupe) if full_dupe else ""),
                   packages=sorted(package_state))
    if custom_guis and not editor_markers:
        make_check(checks, "GRAPH_CUSTOM_EDITOR_GUI", "WARN",
                   "graph targets request TMP ShaderGUI classes %s; no TMP/ShaderGraph editor assembly "
                   "(.dll/.asmdef) is present in Assets or Packages"
                   % ", ".join(custom_guis))
    return out


def audit_sdf_functions(project: Path, asset_index, pristine_index, checks):
    guid = UPSTREAM_CFN_SOURCE["guid"]
    rel = asset_index["guid_to_rel"].get(guid)
    out = {"expected_guid": guid, "present": rel is not None, "path": rel,
           "meta_guid_matches": rel is not None, "sha256": None,
           "upstream_match": False, "bytes": None}
    if rel:
        p = asset_index["assets"][rel]
        out["sha256"] = sha256_file(p)
        out["bytes"] = p.stat().st_size
        out["upstream_match"] = out["sha256"] == UPSTREAM_CFN_SOURCE["sha256"]
        if out["upstream_match"]:
            make_check(checks, "SDFFUNCTIONS_PROVENANCE", "PASS",
                       "SDFFunctions.hlsl at %s is byte-identical to TMP %s (%d B)"
                       % (rel, UPSTREAM_TMP_VERSION, out["bytes"]), sha256=out["sha256"])
        else:
            make_check(checks, "SDFFUNCTIONS_PROVENANCE", "WARN",
                       "%s sha256 differs from pinned TMP %s" % (rel, UPSTREAM_TMP_VERSION),
                       sha256=out["sha256"], expected=UPSTREAM_CFN_SOURCE["sha256"])
    else:
        make_check(checks, "SDFFUNCTIONS_PROVENANCE", "INFO",
                   "SDFFunctions.hlsl (guid %s) not present; CFN source resolution is reported per graph" % guid)
    if pristine_index is not None:
        out["pristine_present"] = guid in pristine_index["guid_to_rel"]
        out["pristine_path"] = pristine_index["guid_to_rel"].get(guid)
    return out


def audit_upstream_ess(project: Path, ess_index, graph_results, sdf_info):
    out = {"provided": bool(ess_index), "graphs": {}, "extra_upstream_graphs": {},
           "sdf_functions": {}}
    if not ess_index:
        return out
    up_by_sha = {}
    for pathname, fp in ess_index.items():
        if fp.is_file():
            up_by_sha[pathname] = {"sha256": sha256_file(fp), "bytes": fp.stat().st_size}
    for gr in graph_results:
        cand = [n for n, u in UPSTREAM_GRAPHS.items() if u["sha256"] == gr["sha256"]]
        if not cand:
            out["graphs"][gr["path"]] = {"match": False,
                                         "reason": "graph sha256 not pinned to upstream"}
            continue
        name = cand[0]
        up = up_by_sha.get(UPSTREAM_GRAPHS[name]["pathname"])
        out["graphs"][gr["path"]] = {
            "upstream_name": name,
            "upstream_pathname": UPSTREAM_GRAPHS[name]["pathname"],
            "upstream_found": up is not None,
            "upstream_sha256": up["sha256"] if up else None,
            "match": bool(up and up["sha256"] == gr["sha256"]),
        }
    for name, u in UPSTREAM_EXTRA_GRAPHS.items():
        up = up_by_sha.get(u["pathname"])
        out["extra_upstream_graphs"][name] = {
            "upstream_pathname": u["pathname"],
            "upstream_found": up is not None,
            "upstream_sha256": up["sha256"] if up else None,
            "pinned_sha256": u["sha256"],
            "match_pinned": bool(up and up["sha256"] == u["sha256"]),
            "note": u["note"],
        }
    up_sf = up_by_sha.get(UPSTREAM_CFN_SOURCE["upstream_pathname"])
    out["sdf_functions"] = {
        "upstream_pathname": UPSTREAM_CFN_SOURCE["upstream_pathname"],
        "upstream_found": up_sf is not None,
        "upstream_sha256": up_sf["sha256"] if up_sf else None,
        "match": bool(up_sf and sdf_info.get("sha256") == up_sf["sha256"]),
    }
    return out


# ---------------------------------------------------------------------------
# Top-level audit
# ---------------------------------------------------------------------------
def run_audit(project: Path, pristine: Path | None = None, upstream_ess: Path | None = None,
              label: str | None = None):
    project = Path(project)
    if not (project / "Assets").is_dir():
        raise FileNotFoundError("not a Unity project (missing Assets/): %s" % project)
    checks = []
    asset_index = build_asset_index(project)
    pristine_index = build_asset_index(Path(pristine)) if pristine else None
    ess_index = build_upstream_ess_index(Path(upstream_ess)) if upstream_ess else {}

    # graph discovery
    graph_rels = sorted(
        rel for rel in asset_index["assets"] if rel.endswith(".shadergraph")
    )
    graph_results = []
    for rel in graph_rels:
        graph_results.append(
            audit_graph(project, rel, asset_index, pristine_index, Path(pristine) if pristine else None, checks)
        )

    # global checks
    if asset_index["duplicate_guids"]:
        make_check(checks, "ASSET_META_DUPLICATE_GUIDS", "FAIL",
                   "%d duplicate GUID(s)" % len(asset_index["duplicate_guids"]),
                   duplicates={g: v for g, v in list(asset_index["duplicate_guids"].items())[:8]})
    else:
        make_check(checks, "ASSET_META_DUPLICATE_GUIDS", "PASS",
                   "%d assets with unique meta GUIDs; %d asset(s) without meta; %d orphan meta(s)"
                   % (len(asset_index["meta_guid"]), len(asset_index["asset_without_meta"]),
                      len(asset_index["meta_without_asset"])))

    sdf_info = audit_sdf_functions(project, asset_index, pristine_index, checks)
    runtime_info = compute_runtime_closure(project, asset_index, graph_results, checks)
    pkg_info = audit_packages_and_prereqs(project, asset_index, graph_results, checks)
    upstream_ess_info = audit_upstream_ess(project, ess_index, graph_results, sdf_info)
    if ess_index and graph_results:
        ess_graphs_ok = bool(upstream_ess_info["graphs"]) and all(
            v.get("match") for v in upstream_ess_info["graphs"].values()
        )
        ess_extra_ok = all(v.get("match_pinned")
                           for v in upstream_ess_info["extra_upstream_graphs"].values())
        ess_sdf_ok = bool(upstream_ess_info["sdf_functions"].get("match"))
        if ess_graphs_ok and ess_extra_ok and ess_sdf_ok:
            make_check(checks, "UPSTREAM_ESS_PROVENANCE", "PASS",
                       "--upstream-ess verified: %d project graph(s), %d unused extra upstream graph(s), "
                       "and SDFFunctions.hlsl are byte-identical to extracted TMP %s Essentials"
                       % (len(upstream_ess_info["graphs"]),
                          len(upstream_ess_info["extra_upstream_graphs"]), UPSTREAM_TMP_VERSION))
        else:
            make_check(checks, "UPSTREAM_ESS_PROVENANCE", "WARN",
                       "upstream Essentials verification mismatch: graphs_ok=%s extra_ok=%s sdf_ok=%s"
                       % (ess_graphs_ok, ess_extra_ok, ess_sdf_ok))

    # remaining DummyShaderTextExporter stubs: canonical stub marker is a standalone
    # //DummyShaderTextExporter line (59/59 in pristine export); explanatory comments
    # in hand-reconstructed shaders are tracked separately and are not stubs.
    dummy_count = 0
    dummy_paths = []
    comment_mentions = []
    stub_marker_re = re.compile(r"^\s*//DummyShaderTextExporter\s*$", re.M)
    for rel, p in sorted(asset_index["assets"].items()):
        if rel.endswith(".shader"):
            txt = read_text(p)
            if stub_marker_re.search(txt):
                dummy_count += 1
                if len(dummy_paths) < 10:
                    dummy_paths.append(rel)
            elif "DummyShaderTextExporter" in txt:
                comment_mentions.append(rel)
    if graph_results:
        if dummy_count == 0:
            make_check(checks, "DUMMY_SHADER_STUBS", "PASS",
                       "0 standalone //DummyShaderTextExporter stub markers remain; %d reconstructed "
                       "shader(s) mention the marker only in explanatory comments"
                       % len(comment_mentions),
                       comment_mentions=comment_mentions)
        else:
            make_check(checks, "DUMMY_SHADER_STUBS", "WARN",
                       "%d DummyShaderTextExporter shader stub(s) remain" % dummy_count,
                       examples=dummy_paths)
    else:
        make_check(checks, "DUMMY_SHADER_STUBS", "INFO",
                   "%d DummyShaderTextExporter shader stub(s) present (baseline/export before overlay)"
                   % dummy_count,
                   examples=dummy_paths)

    # project-level root census check
    if graph_results:
        roots = runtime_info["roots"]
        make_check(checks, "RUNTIME_ROOTS", "INFO",
                   "%d build scene(s), %d prefab(s), TMP Settings=%s, %d script Resources.Load literal root(s), %d dynamic load call(s) not statically resolvable"
                   % (len(roots["build_scenes"]), roots["prefab_count"],
                      runtime_info["tmp_settings"]["path"],
                      roots["script_resources_load_resolved_count"],
                      runtime_info["script_loads"]["dynamic_load_calls_not_statically_resolvable"]))
    else:
        make_check(checks, "RUNTIME_ROOTS", "INFO",
                   "no .shadergraph assets present; runtime graph closure skipped")

    # verdict
    graph_fail = any(
        c["status"] == "FAIL" and (c["id"].startswith("GRAPH_") or c["id"].startswith("MATERIAL_")
                                    or c["id"].startswith("SDFFUNCTIONS"))
        for c in checks
    )
    runtime_fail = any(
        c["status"] == "FAIL" and (
            c["id"].startswith("RUNTIME_REACHABLE_")
            or c["id"].startswith("RUNTIME_SHADER_FIND_")
            or c["id"] in ("TMP_COMPONENT_CENSUS", "TMP_SETTINGS_DEFAULT_FONT")
        )
        for c in checks
    )
    runtime_unproven = any(
        c["status"] == "WARN" and c["id"] in (
            "RUNTIME_SCRIPT_DYNAMIC_LOADS", "RUNTIME_SHADER_FIND",
            "TMP_COMPONENT_CENSUS", "TMP_SETTINGS_DEFAULT_FONT"
        )
        for c in checks
    )
    if not graph_results:
        verdict = "NO_GRAPHS"
    elif graph_fail:
        verdict = "GRAPH_STRUCTURAL_FAIL"
    elif runtime_fail:
        verdict = "RUNTIME_IMPACT"
    elif runtime_unproven:
        verdict = "RUNTIME_DEFER_UNPROVEN"
    else:
        verdict = "RUNTIME_SAFE_TO_DEFER"

    counts = Counter(c["status"] for c in checks)
    name_mismatch_warnings = [
        gr for gr in graph_results
        if any("GRAPH_FILENAME_STEM_DIFFERS_UPSTREAM" in w or "GRAPH_GENERATED_NAME_MISMATCH" in w
               for w in gr["structural"]["warnings"])
    ]
    summary = {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "tool_version": TOOL_VERSION,
        "project_label": label or project.name,
        "verdict": verdict,
        "defer_safe": verdict == "RUNTIME_SAFE_TO_DEFER",
        "check_counts": {"PASS": counts.get("PASS", 0), "WARN": counts.get("WARN", 0),
                         "FAIL": counts.get("FAIL", 0), "INFO": counts.get("INFO", 0)},
        "graphs": [
            {
                "path": gr["path"],
                "guid": gr["guid"],
                "sha256": gr["sha256"],
                "upstream_match": gr["provenance"].get("upstream_match"),
                "upstream_name": gr["provenance"].get("upstream_name"),
                "generated_shader_name": gr["provenance"].get("generated_shader_name"),
                "stem_matches_upstream": gr["provenance"].get("upstream_stem") == gr["file_stem"]
                if gr["provenance"].get("upstream_stem") else None,
                "structural_errors": len(gr["structural"]["errors"]),
                "structural_warnings": len(gr["structural"]["warnings"]),
                "target_pipelines": sorted({t["pipeline"] for t in gr.get("targets", []) if t.get("pipeline")}),
                "runtime_reachable": gr["runtime"].get("reachable", False),
                "resources_folder_chain": gr["runtime"].get("resources_folder_chain", []),
            }
            for gr in graph_results
        ],
        "filename_stem_mismatch_graphs": [gr["path"] for gr in name_mismatch_warnings],
        "graph_referencing_materials": len(runtime_info["material_audit"]),
        "materials_missing_declared_properties": {
            m: info["missing_declared_properties"]
            for m, info in runtime_info["material_audit"].items()
            if info["missing_declared_properties"]
        },
        "materials_missing_declared_property_defaults": {
            m: info["missing_declared_property_defaults"]
            for m, info in runtime_info["material_audit"].items()
            if info["missing_declared_properties"]
        },
        "tmp_components_with_graph_shader": runtime_info["tmp_components"]["graph_shader_components"],
        "tmp_component_count": runtime_info["tmp_components"]["components_with_font_asset"],
        "tmp_settings_default_font": {
            "font_asset": runtime_info["tmp_settings"].get("default_font_asset"),
            "material": runtime_info["tmp_settings"].get("default_font_material"),
            "shader": runtime_info["tmp_settings"].get("default_font_shader"),
            "is_shadergraph": runtime_info["tmp_settings"].get("default_font_shader_is_shadergraph"),
        },
        "script_dynamic_load_types": runtime_info["script_loads"].get("dynamic_types"),
        "script_shader_find_literal_count": len(runtime_info.get("script_shader_find_literal") or []),
        "script_shader_find_dynamic_count": len(runtime_info.get("script_shader_find_dynamic") or []),
        "script_mentions_of_graph_materials": runtime_info.get("script_mentions_of_graph_materials"),
        "dummy_shader_stub_count": dummy_count,
        "dummy_shader_reconstruction_mentions": comment_mentions,
        "import_prerequisites": {
            "missing_packages": [
                p for p, st in pkg_info["required_packages"].items() if not st["satisfied"]
            ],
            "required_versions": {
                p: st["required_version"]
                for p, st in pkg_info["required_packages"].items() if not st["satisfied"]
            },
            "precompiled_tmp_runtime_dll_present": pkg_info.get("precompiled_tmp_runtime_dll_present"),
            "precompiled_render_pipeline_runtime_dlls": pkg_info.get(
                "precompiled_render_pipeline_runtime_dlls", []),
            "custom_editor_gui_classes": pkg_info.get("custom_editor_gui_classes", []),
            "editor_assembly_markers": pkg_info.get("editor_assembly_markers", []),
            "graph_rename_to_match_pristine_stub": [
                gr["path"] for gr in name_mismatch_warnings
            ],
            "note": "static import prerequisites only; Unity 6000.0.85f1 editor import remains PENDING",
        },
        "required_packages": {
            p: {"satisfied": st["satisfied"], "required_version": st["required_version"],
                "manifest_version": st["manifest_version"],
                "embedded_present": st["embedded"]["present"],
                "embedded_cs_files": st["embedded"]["cs_files"]}
            for p, st in pkg_info["required_packages"].items()
        },
        "fail_checks": [
            {"id": c["id"], "detail": c["detail"]} for c in checks if c["status"] == "FAIL"
        ],
        "warn_checks": [
            {"id": c["id"], "detail": c["detail"]} for c in checks if c["status"] == "WARN"
        ],
    }
    report = {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "tool_version": TOOL_VERSION,
        "project_label": label or project.name,
        "verdict": verdict,
        "summary": summary,
        "checks": checks,
        "graphs": graph_results,
        "sdf_functions": sdf_info,
        "upstream_ess": upstream_ess_info,
        "runtime": runtime_info,
        "packages": pkg_info,
        "asset_index": {
            "asset_count": len(asset_index["assets"]),
            "meta_guid_count": len(asset_index["meta_guid"]),
            "asset_without_meta_count": len(asset_index["asset_without_meta"]),
            "asset_without_meta_sample": asset_index["asset_without_meta"][:12],
            "meta_without_asset_count": len(asset_index["meta_without_asset"]),
            "meta_without_asset_sample": asset_index["meta_without_asset"][:12],
            "duplicate_guid_count": len(asset_index["duplicate_guids"]),
        },
        "pristine_compared": pristine_index is not None,
        "upstream_ess_provided": bool(ess_index),
    }
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="TMP SRP ShaderGraph provenance + integrity + runtime defer gate (agent-18 tam05)"
    )
    ap.add_argument("--project", required=True, help="Unity project root (contains Assets/)")
    ap.add_argument("--pristine", help="optional pristine export root for stub GUID/name comparison")
    ap.add_argument("--upstream-ess", help="optional extracted TMP Essentials unitypackage dir")
    ap.add_argument("--json", dest="json_out", help="write full JSON report")
    ap.add_argument("--summary-json", dest="summary_out", help="write compact summary JSON")
    ap.add_argument("--label", help="label stored in report instead of project basename")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 if any FAIL check exists (structural fail/runtime impact/build scene issue)")
    ap.add_argument("--quiet", action="store_true", help="do not print summary to stdout")
    args = ap.parse_args(argv)

    project = Path(args.project)
    if not (project / "Assets").is_dir():
        print("error: --project must be a Unity project directory containing Assets/: %s"
              % args.project, file=sys.stderr)
        return 2
    try:
        report = run_audit(
            project,
            pristine=Path(args.pristine) if args.pristine else None,
            upstream_ess=Path(args.upstream_ess) if args.upstream_ess else None,
            label=args.label,
        )
    except FileNotFoundError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(text, encoding="utf-8", newline="\n")
    if args.summary_out:
        Path(args.summary_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.summary_out).write_text(
            json.dumps(report["summary"], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8", newline="\n",
        )
    if not args.quiet:
        s = report["summary"]
        print("verdict: %s | checks PASS=%d WARN=%d FAIL=%d INFO=%d | graphs=%d | materials=%d"
              % (s["verdict"], s["check_counts"]["PASS"], s["check_counts"]["WARN"],
                 s["check_counts"]["FAIL"], s["check_counts"]["INFO"], len(s["graphs"]),
                 s["graph_referencing_materials"]))
        for f in s["fail_checks"]:
            print("  FAIL %s: %s" % (f["id"], f["detail"]))
        for w in s["warn_checks"]:
            print("  WARN %s: %s" % (w["id"], w["detail"][:240]))
    if args.strict and any(c["status"] == "FAIL" for c in report["checks"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
