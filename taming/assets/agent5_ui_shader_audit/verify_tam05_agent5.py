#!/usr/bin/env python3
"""Independent tam05 rendering-asset verifier (agent-5 helper slice).

Written from scratch (stdlib only) to independently verify the tam05 overlay
delivered by agent-52 on a fresh AssetRipper export (run 52768422933) and to
audit import semantics that other slices do not cover:

  * 59 DummyShaderTextExporter stubs replaced, stub GUIDs preserved, no dummy markers
  * ShaderGraph .meta ScriptedImporter contract for Unity 6000.0.85f1
    (script GUID 625f186215c104763be7675aa2d941aa = ShaderGraphImporter.cs.meta
    from Unity-Technologies/Graphics 6000.0/staging)
  * upstream TMP 3.2.0-pre.15 provenance (byte compare of graphs, 8 classic TMP
    shaders and 5 support files; meta GUID equality; SDFFunctions function source)
  * ShaderGraph generated property list vs the Properties block exported in the
    original stub
  * SRP main-object fileID -6465566751694194690 provenance from upstream TMP
    example materials, and all 6 graph-bound materials resolving to it
  * material diff discipline (6 fileID-only rewrites, 1 keyword move, 47 untouched)
  * graph property vs material saved-property contract
  * tree diff scope + MassageRoom debug component prune semantics
  * added-meta GUID provenance (graph metas inherit target stub GUIDs; 11
    support metas use fresh GUIDs absent from pristine and from stub GUIDs;
    upstream TMP example graph GUIDs are not leaked into the project)
  * optional owner-manifest consistency (--manifest-dir): overlay tree hashes,
    GUID-normalised patched-vs-overlay equality, material patch records, stub
    list, scene hash, upstream tarball/bridge sha256
  * local include / fallback closure, YAML GUID reference integrity
  * independent UI shader (UI/HeartSaturation, UI/Multiply) property, structure,
    material/scene/script evidence and semantic audit

Graph filename semantics: the 3 TMP SRP graphs are expected to be named
TMP_SDF-<target>.shadergraph so that Unity's ShaderGraphImporter generates the
same shader names as the exported stubs (TextMeshPro/SRP/TMP_SDF-*).  The
owner overlay ships them flattened as TextMeshPro_SRP_TMP_SDF-*.shadergraph,
which makes shader_name_contract FAIL in strict mode (exit 1).  Pass
--allow-graph-name-mismatch to downgrade that single check to WARN.

Exit code 0 if no FAIL, 1 if any FAIL. WARN does not fail.
"""
from __future__ import annotations

import argparse
import collections
import difflib
import hashlib
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

EXPECTED_UNITY = "6000.0.85f1"
SHADERGRAPH_IMPORTER_GUID = "625f186215c104763be7675aa2d941aa"
TMP_TARBALL_SHA256 = "31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940"
SRP_MAIN_OBJECT_FILEID = "-6465566751694194690"
SDF_FUNCTIONS_GUID = "96de908384869cd409c75efa351d5edf"
BUILTIN_GUID_RE = re.compile(r"^0{16}[0-9a-f]0{15}$")
GUID_META_RE = re.compile(r"^guid: ([0-9a-f]{32})\s*$", re.M)
YAML_GUID_REF_RE = re.compile(r"\{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}")
EXCLUDE_DIRS = {"Library", "Temp", "Logs", "obj", "UserSettings", "Build", "Builds"}

URP_TARGET_INJECTED_PROPS = {
    "_QueueControl",
    "_QueueOffset",
    "unity_Lightmaps",
    "unity_LightmapsInd",
    "unity_ShadowMasks",
}


# --------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: str | Path) -> str:
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        return f.read()


def lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def rel_posix(path: str | Path, root: str | Path) -> str:
    return os.path.relpath(str(path), str(root)).replace("\\", "/")


def scan_tree(root: str | Path, with_hashes: bool = True) -> dict[str, dict]:
    out = {}
    for r, ds, fs in os.walk(root):
        ds[:] = sorted(d for d in ds if d not in EXCLUDE_DIRS)
        for f in sorted(fs):
            p = os.path.join(r, f)
            rel = rel_posix(p, root)
            if with_hashes:
                out[rel] = {"sha256": sha256_file(p), "bytes": os.path.getsize(p)}
            else:
                out[rel] = {"bytes": os.path.getsize(p)}
    return out


def scan_meta_guids(root: str | Path):
    """Return (guid -> [rel target paths], duplicates, orphan_metas, meta_count)."""
    by_guid = collections.defaultdict(list)
    duplicates = []
    orphans = []
    count = 0
    for r, ds, fs in os.walk(root):
        ds[:] = sorted(d for d in ds if d not in EXCLUDE_DIRS)
        for f in sorted(fs):
            if not f.endswith(".meta"):
                continue
            p = os.path.join(r, f)
            count += 1
            text = read_text(p)
            m = GUID_META_RE.search(text)
            if m:
                by_guid[m.group(1)].append(rel_posix(p, root))
            target = p[:-5]
            if not os.path.exists(target):
                orphans.append(rel_posix(p, root))
    for g, paths in by_guid.items():
        if len(paths) > 1:
            duplicates.append({"guid": g, "metas": paths})
    return dict(by_guid), duplicates, orphans, count


def meta_guid(path: str | Path):
    text = read_text(path)
    m = GUID_META_RE.search(text)
    return m.group(1) if m else None


# --------------------------------------------------------------------------
# ShaderLab / ShaderGraph parsers
# --------------------------------------------------------------------------
def shader_name(text: str):
    m = re.search(r'(?m)^\s*Shader\s+"([^"]+)"', lf(text))
    return m.group(1) if m else None


def parse_property_declarations(text: str):
    """Parse ShaderLab Properties block into ordered dict name -> declaration dict."""
    s = lf(text)
    # Strip // comments for parsing only.
    s_no_comments = re.sub(r"//[^\n]*", "", s)
    m = re.search(r"\bProperties\s*\{", s_no_comments)
    if not m:
        return {}
    start = m.end()
    depth = 1
    i = start
    while i < len(s_no_comments) and depth:
        c = s_no_comments[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    block = s_no_comments[start:i - 1]
    decls = {}
    order = []
    # One property declaration per line is the Unity convention; join lines
    # defensively if a declaration is wrapped before ')' or after '='.
    raw_lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
    logical = []
    for ln in raw_lines:
        if logical and (logical[-1].count("(") > logical[-1].count(")") or logical[-1].rstrip().endswith("=")):
            logical[-1] += " " + ln
        else:
            logical.append(ln)
    for ln in logical:
        # Type may itself contain parentheses, e.g. Range(1, 2); match
        # non-greedily up to the closing ')' that is followed by '='.
        mm = re.match(
            r'^(?P<attrs>(?:\[[^\]]*\]\s*)*)(?P<name>[A-Za-z_]\w*)\s*\(\s*"(?P<display>[^"]*)"\s*,\s*(?P<type>.+?)\)\s*=\s*(?P<default>.*)$',
            ln,
        )
        if not mm:
            continue
        attrs = re.findall(r"\[([^\]]*)\]", mm.group("attrs"))
        entry = {
            "name": mm.group("name"),
            "display": mm.group("display"),
            "type": re.sub(r"\s+", " ", mm.group("type").strip()),
            "default": re.sub(r"\s+", " ", mm.group("default").strip()),
            "attrs": [re.sub(r"\s+", " ", a.strip()) for a in attrs],
            "raw": ln,
        }
        if entry["name"] in decls:
            raise ValueError("duplicate property " + entry["name"])
        decls[entry["name"]] = entry
        order.append(entry["name"])
    return decls


def split_json_docs(text: str):
    dec = json.JSONDecoder()
    i = 0
    n = len(text)
    out = []
    while True:
        while i < n and text[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        obj, j = dec.raw_decode(text, i)
        out.append(obj)
        i = j
    return out


def parse_shadergraph(path: str | Path):
    text = read_text(path)
    objs = split_json_docs(text)
    m_path = None
    props = []
    for o in objs:
        if isinstance(o, dict) and isinstance(o.get("m_Path"), str) and m_path is None:
            m_path = o["m_Path"]
        t = o.get("m_Type", "") if isinstance(o, dict) else ""
        if t.startswith("UnityEditor.ShaderGraph.") and t.endswith("ShaderProperty"):
            name = o.get("m_OverrideReferenceName") or o.get("m_DefaultReferenceName")
            props.append({
                "name": name,
                "type": t.rsplit(".", 1)[-1],
                "display": o.get("m_Name"),
                "default": o.get("m_Value"),
                "guid": (o.get("m_Guid") or {}).get("m_GuidSerialized"),
            })
    func_sources = collections.Counter(re.findall(r'"m_FunctionSource":\s*"([0-9a-fA-F]{32})"', text))
    return {
        "objects": len(objs),
        "m_Path": m_path,
        "properties": props,
        "function_sources": dict(func_sources),
        "function_source_total": sum(func_sources.values()),
        "raw": text,
    }


def graph_property_refs(graph_info):
    """Graph properties exposed to materials (excludes SamplerState helper props)."""
    return {p["name"] for p in graph_info["properties"]
            if p["type"] != "SamplerStateShaderProperty" and p["name"]}


def parse_graph_meta(path: str | Path):
    text = read_text(path)
    m_guid = GUID_META_RE.search(text)
    m_script = re.search(r"script:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", text)
    return {
        "guid": m_guid.group(1) if m_guid else None,
        "is_scripted_importer": bool(re.search(r"(?m)^ScriptedImporter:\s*$", text)),
        "has_shader_importer": bool(re.search(r"(?m)^ShaderImporter:\s*$", text)),
        "script": {
            "fileID": m_script.group(1),
            "guid": m_script.group(2),
            "type": m_script.group(3),
        } if m_script else None,
        "raw": text,
    }


def parse_material(path: str | Path):
    text = lf(read_text(path))
    m_name = re.search(r"^  m_Name: ?(.*)$", text, re.M)
    m_shader = re.search(
        r"^  m_Shader: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: (\d+)\}\s*$",
        text,
        re.M,
    )
    keywords = {}
    for key in ("m_ValidKeywords", "m_InvalidKeywords"):
        mm = re.search(r"^  " + key + r":(.*?)(?=^  m_\w+:|\Z)", text, re.M | re.S)
        if not mm:
            keywords[key] = []
            continue
        body = mm.group(1)
        inline = re.match(r"\s*\[(.*)\]\s*$", body.strip())
        if inline:
            vals = [v.strip() for v in inline.group(1).split(",") if v.strip()]
        else:
            vals = re.findall(r"^\s*-\s*(\S+)\s*$", body, re.M)
        keywords[key] = vals
    saved = {}
    block_m = re.search(r"^  m_SavedProperties:\n(.*?)(?=^  m_\w+:|\Z)", text, re.M | re.S)
    if block_m:
        blk = block_m.group(1)
        sections = re.split(r"(?m)^    (m_TexEnvs|m_Floats|m_Colors|m_Ints):\s*$", blk)
        # sections = [pre, name, body, name, body...]
        for idx in range(1, len(sections), 2):
            name, body = sections[idx], sections[idx + 1]
            keys = set()
            if "{}" in body.strip()[:4]:
                keys = set()
            else:
                # nested blocks: property header at 6 spaces
                for km in re.finditer(r"^      ([A-Za-z_]\w*):", body, re.M):
                    keys.add(km.group(1))
            saved[name] = sorted(keys)
    extra = {}
    for key in ("_EnableExternalAlpha",):
        mm = re.search(r"^      " + re.escape(key) + r":\s*([^\n]+)$", text, re.M)
        if mm:
            extra[key] = mm.group(1).strip()
    mat_color = re.search(r"^      _Color:\s*\{r: ([^,]+), g: ([^,]+), b: ([^,]+), a: ([^}]+)\}", text, re.M)
    return {
        "name": m_name.group(1).strip() if m_name else None,
        "shader_fileID": m_shader.group(1) if m_shader else None,
        "shader_guid": m_shader.group(2) if m_shader else None,
        "shader_type": m_shader.group(3) if m_shader else None,
        "valid_keywords": keywords["m_ValidKeywords"],
        "invalid_keywords": keywords["m_InvalidKeywords"],
        "saved": saved,
        "saved_keys": sorted(set().union(*saved.values())) if saved else [],
        "saved_floats": {
            k: v
            for k, v in re.findall(r"^      ([A-Za-z_]\w*):\s*([^\n]+)$", _section_text(text, "m_Floats"), re.M)
        },
        "saved_colors": {
            k: v
            for k, v in re.findall(r"^      ([A-Za-z_]\w*):\s*([^\n]+)$", _section_text(text, "m_Colors"), re.M)
        },
        "raw": text,
    }


def _section_text(mat_text: str, section: str) -> str:
    m = re.search(r"^    " + section + r":\s*\n(.*?)(?=^    m_\w+:|\Z)", mat_text, re.M | re.S)
    return m.group(1) if m else ""


def _brace_block(text: str, keyword: str):
    """Return body of the first `Keyword { ... }` block (brace-balanced)."""
    m = re.search(r"\b" + keyword + r"\s*\{", text)
    if not m:
        return ""
    i = m.end()
    depth = 1
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    return text[m.end():i - 1]


def _stencil_block(text: str):
    return _brace_block(text, "Stencil")


def parse_shaderlab_directives(text: str):
    s = lf(text)
    s_nc = re.sub(r"//[^\n]*", "", s)
    includes = re.findall(r'#include\s+"([^"]+)"', s_nc)
    fallbacks = re.findall(r'Fallback\s+"([^"]+)"', s_nc)
    blend = [re.sub(r"\s+", " ", b.strip()) for b in re.findall(r"(?m)^\s*Blend\s+([^\n]+)$", s_nc)]
    tags = {}
    tag_body = re.search(r"Tags\s*\{(.*?)\}", s_nc, re.S)
    if tag_body:
        for k, v in re.findall(r'"([^"]+)"\s*=\s*"([^"]*)"', tag_body.group(1)):
            tags[k] = v
    return {
        "includes": includes,
        "fallbacks": fallbacks,
        "blend": blend,
        "tags": tags,
        "cull_off": bool(re.search(r"(?m)^\s*Cull\s+Off\b", s_nc)),
        "zwrite_off": bool(re.search(r"(?m)^\s*ZWrite\s+Off\b", s_nc)),
        "ztest": (re.search(r"(?m)^\s*ZTest\s+([^\n]+)$", s_nc) or [None, None])[1],
        "colormask": (re.search(r"(?m)^\s*ColorMask\s+([^\n]+)$", s_nc) or [None, None])[1],
        "stencil_lines": [t for t in re.findall(r"(?m)^\s*(Ref|Comp|Pass|ReadMask|WriteMask)\s+(\[[^\]\n]+\])\s*$", _stencil_block(s_nc))],
        "pragmas": re.findall(r"(?m)^\s*#pragma\s+(.+)$", s_nc),
        "cgprogram": len(re.findall(r"(?m)^\s*CGPROGRAM\b", s_nc)),
        "endcg": len(re.findall(r"(?m)^\s*ENDCG\b", s_nc)),
        "brace_balance": s_nc.count("{") - s_nc.count("}"),
    }


def split_unity_docs(scene_text: str):
    """Split Unity YAML into docs keyed by fileID (strip trailing newline)."""
    t = lf(scene_text)
    parts = re.split(r"(?m)^--- !u!(\d+) &(-?\d+)( stripped)?\r?$", t)
    docs = {}
    # parts[0] is header preamble; then groups of 4: class_id, file_id, stripped, body
    for i in range(1, len(parts), 4):
        class_id, file_id, stripped, body = parts[i], parts[i + 1], parts[i + 2], parts[i + 3]
        docs[file_id] = {"class_id": class_id, "stripped": bool(stripped), "body": body.rstrip("\n")}
    return docs


def doc_field(body: str, field: str):
    m = re.search(r"^  " + re.escape(field) + r":\s*(.*)$", body, re.M)
    return m.group(1).strip() if m else None


def go_name_from_doc(body: str):
    m = re.search(r"^  m_Name:\s*(.*)$", body, re.M)
    return m.group(1).strip() if m else None


# --------------------------------------------------------------------------
# upstream TMP package loader (tgz -> unitypackage tar.gz in memory)
# --------------------------------------------------------------------------
def load_tmp_upstream(tgz_path: str | Path):
    tgz_sha = sha256_file(tgz_path)
    packages = {}
    with tarfile.open(tgz_path, "r:gz") as outer:
        for member in outer.getmembers():
            if not member.isfile():
                continue
            if member.name.endswith(("TMP Essential Resources.unitypackage", "TMP Examples & Extras.unitypackage")):
                label = "essential" if "Essential" in member.name else "examples"
                data = outer.extractfile(member).read()
                entries = {}
                with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as inner:
                    raw = {}
                    for m in inner.getmembers():
                        if not m.isfile():
                            continue
                        p = m.name.strip("./").split("/")
                        if len(p) >= 2:
                            raw.setdefault(p[0], {})[p[-1]] = inner.extractfile(m).read()
                    for guid, d in raw.items():
                        pathname = d.get("pathname", b"").decode("utf-8", "replace").splitlines()
                        entries[guid] = {
                            "guid": guid,
                            "pathname": pathname[0] if pathname else "",
                            "asset": d.get("asset"),
                            "meta": d.get("asset.meta"),
                        }
                packages[label] = entries
    return {"tgz_sha256": tgz_sha, "packages": packages}


# --------------------------------------------------------------------------
# tree diff
# --------------------------------------------------------------------------
def tree_diff(pristine: str, patched: str):
    a = scan_tree(pristine)
    b = scan_tree(patched)
    added = sorted(set(b) - set(a))
    removed = sorted(set(a) - set(b))
    changed = sorted(k for k in set(a) & set(b) if a[k]["sha256"] != b[k]["sha256"])
    return {
        "pristine_files": len(a),
        "patched_files": len(b),
        "added": added,
        "removed": removed,
        "changed": changed,
        "pristine": a,
        "patched": b,
    }


# --------------------------------------------------------------------------
# verifier
# --------------------------------------------------------------------------
class Verifier:
    def __init__(self, project: str, pristine: str, upstream_tgz: str | None = None,
                 allow_graph_name_mismatch: bool = False, allow_missing_upstream: bool = False,
                 manifest_dir: str | None = None):
        self.project = os.path.abspath(project)
        self.pristine = os.path.abspath(pristine)
        self.upstream_tgz = os.path.abspath(upstream_tgz) if upstream_tgz else None
        self.manifest_dir = os.path.abspath(manifest_dir) if manifest_dir else None
        self.allow_graph_name_mismatch = allow_graph_name_mismatch
        self.allow_missing_upstream = allow_missing_upstream
        self.checks = []
        self.evidence = {}

    @staticmethod
    def _norm_guid_text(data: bytes) -> str:
        t = data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
        return re.sub(r"(?<![0-9a-fA-F])[0-9a-f]{32}(?![0-9a-fA-F])", "<GUID>", t)

    def add(self, cid, ok, details, warn=False, skip=False):
        status = "SKIP" if skip else ("PASS" if ok else ("WARN" if warn else "FAIL"))
        self.checks.append({"id": cid, "status": status, "details": details})
        return status

    # -- 1 baseline ---------------------------------------------------------
    def check_baseline(self):
        stub_dir = os.path.join(self.pristine, "Assets", "Shader")
        stubs = []
        for name in sorted(os.listdir(stub_dir)):
            if not name.endswith(".shader"):
                continue
            p = os.path.join(stub_dir, name)
            text = read_text(p)
            shader = shader_name(text)
            meta = p + ".meta"
            guid = meta_guid(meta) if os.path.isfile(meta) else None
            is_dummy = "//DummyShaderTextExporter" in text
            stubs.append({
                "file": name,
                "path": "Assets/Shader/" + name,
                "shader_name": shader,
                "guid": guid,
                "dummy": is_dummy,
                "bytes": os.path.getsize(p),
                "sha256": sha256_file(p),
            })
        dummy_count = sum(1 for s in stubs if s["dummy"])
        ok = (len(stubs) == 59 and dummy_count == 59
              and all(s["shader_name"] and s["guid"] for s in stubs)
              and len({s["shader_name"] for s in stubs}) == 59
              and len({s["guid"] for s in stubs}) == 59)
        self.stubs = stubs
        self.stub_by_guid = {s["guid"]: s for s in stubs}
        self.add("pristine_baseline_stubs", ok, {
            "stub_shader_files": len(stubs),
            "dummy_markers": dummy_count,
            "unique_shader_names": len({s["shader_name"] for s in stubs}),
            "unique_guids": len({s["guid"] for s in stubs}),
            "dir": "Assets/Shader",
        })
        return ok

    # -- 2 patched counts/no dummy -----------------------------------------
    def check_patched_assets(self):
        shader_dir = os.path.join(self.project, "Assets", "Shader")
        shaders = sorted(f for f in os.listdir(shader_dir) if f.endswith(".shader"))
        graphs = sorted(f for f in os.listdir(shader_dir) if f.endswith(".shadergraph"))
        dummy_hits = []
        for r, ds, fs in os.walk(os.path.join(self.project, "Assets")):
            for f in fs:
                if f.endswith((".shader", ".shadergraph", ".hlsl", ".cginc")):
                    p = os.path.join(r, f)
                    if "//DummyShaderTextExporter" in read_text(p):
                        dummy_hits.append(rel_posix(p, self.project))
        ok = len(shaders) == 56 and len(graphs) == 3 and not dummy_hits
        self.patched_shaders = shaders
        self.patched_graphs = graphs
        self.add("patched_no_dummy_and_asset_counts", ok, {
            "shader_files_in_Assets_Shader": len(shaders),
            "shadergraph_files_in_Assets_Shader": len(graphs),
            "logical_shader_assets": len(shaders) + len(graphs),
            "dummy_marker_hits": dummy_hits,
        })
        return ok

    # -- 3 meta maps / guid preservation -----------------------------------
    def load_meta_maps(self):
        self.metas, self.dup_metas, self.orphan_metas, self.meta_count = scan_meta_guids(self.project)
        self.meta_guid_to_target = {}
        self.meta_guid_to_meta = {}
        for g, paths in self.metas.items():
            if len(paths) == 1:
                meta_rel = paths[0]
                target_rel = meta_rel[:-5]
                self.meta_guid_to_target[g] = target_rel
                self.meta_guid_to_meta[g] = meta_rel

    def check_shader_mapping_and_guides(self):
        self.load_meta_maps()
        mapping = {}
        missing = []
        for stub in self.stubs:
            target = self.meta_guid_to_target.get(stub["guid"])
            mapping[stub["guid"]] = {
                "stub_file": stub["file"],
                "stub_name": stub["shader_name"],
                "patched_asset": target,
            }
            if not target or not os.path.isfile(os.path.join(self.project, *target.split("/"))):
                missing.append(stub["file"])
        self.stub_mapping = mapping
        # Duplicates among shader graph metas/stubs? check full project uniqueness
        ok = (not missing and not self.dup_metas and not self.orphan_metas
              and len(self.metas) == self.meta_count - len(self.dup_metas))
        self.add("stub_guid_preservation_and_meta_uniqueness", ok, {
            "stubs_resolved_in_patched": len(self.stubs) - len(missing),
            "missing": missing,
            "project_meta_files": self.meta_count,
            "unique_guids": len(self.metas),
            "duplicate_guids": self.dup_metas[:5],
            "duplicate_guid_count": len(self.dup_metas),
            "orphan_metas": self.orphan_metas[:10],
            "orphan_meta_count": len(self.orphan_metas),
        })
        return ok

    # -- 4 shader name contract --------------------------------------------
    def check_shader_names(self):
        mismatches = []
        names_found = 0
        graph_counts = 0
        for stub in self.stubs:
            target = self.meta_guid_to_target.get(stub["guid"])
            if not target:
                mismatches.append({"stub": stub["file"], "reason": "unmapped"})
                continue
            p = os.path.join(self.project, *target.split("/"))
            if target.endswith(".shader"):
                n = shader_name(read_text(p))
                names_found += 1
            elif target.endswith(".shadergraph"):
                graph_counts += 1
                gi = parse_shadergraph(p)
                stem = os.path.splitext(os.path.basename(target))[0]
                n = (gi["m_Path"].rstrip("/") + "/" + stem) if gi["m_Path"] else stem
            else:
                n = None
            if n != stub["shader_name"]:
                mismatches.append({
                    "stub": stub["file"],
                    "expected_shader_name": stub["shader_name"],
                    "generated_shader_name": n,
                    "patched_asset": target,
                })
        self.graph_name_mismatches = [m for m in mismatches if m.get("patched_asset", "").endswith(".shadergraph")]
        ok = not mismatches
        warn = (not ok) and self.allow_graph_name_mismatch and len(self.graph_name_mismatches) == len(mismatches)
        status = self.add("shader_name_contract", ok, {
            "classic_shaders_checked": names_found,
            "shadergraphs_checked": graph_counts,
            "mismatch_count": len(mismatches),
            "shadergraph_name_contract_basis": "m_Path + '/' + filename stem (Unity ShaderGraphImporter/Generator)",
            "mismatches": mismatches,
        }, warn=warn)
        return status == "PASS"

    # -- 5 shadergraph meta contract ---------------------------------------
    def check_graph_meta_contract(self):
        details = []
        ok = True
        for g in self.patched_graphs:
            asset = os.path.join(self.project, "Assets", "Shader", g)
            meta = asset + ".meta"
            gi = parse_shadergraph(asset)
            gm = parse_graph_meta(meta)
            stub = self.stub_by_guid.get(gm["guid"])
            stem = os.path.splitext(g)[0]
            leftover_shader = os.path.isfile(os.path.join(self.project, "Assets", "Shader", stem + ".shader"))
            leftover_meta = os.path.isfile(os.path.join(self.project, "Assets", "Shader", stem + ".shader.meta"))
            entry_ok = (
                gm["is_scripted_importer"]
                and not gm["has_shader_importer"]
                and gm["script"] == {"fileID": "11500000", "guid": SHADERGRAPH_IMPORTER_GUID, "type": "3"}
                and stub is not None
                and not leftover_shader
                and not leftover_meta
                and gi["m_Path"] == "TextMeshPro/SRP"
            )
            ok = ok and entry_ok
            details.append({
                "graph": g,
                "guid": gm["guid"],
                "preserved_stub_guid": stub["file"] if stub else None,
                "scripted_importer": gm["is_scripted_importer"],
                "shader_importer_leftover": gm["has_shader_importer"],
                "script": gm["script"],
                "leftover_stub_shader": leftover_shader,
                "leftover_stub_meta": leftover_meta,
                "m_Path": gi["m_Path"],
                "objects": gi["objects"],
                "ok": entry_ok,
            })
        self.graph_meta_details = details
        self.add("shadergraph_meta_importer_contract", ok, {
            "expected_script_guid": SHADERGRAPH_IMPORTER_GUID,
            "expected_script_guid_provenance": "Unity-Technologies/Graphics 6000.0/staging Packages/com.unity.shadergraph/Editor/Importers/ShaderGraphImporter.cs.meta",
            "graphs": details,
        })
        return ok

    # -- 6 upstream TMP provenance -----------------------------------------
    def check_upstream_tmp(self):
        if not self.upstream_tgz:
            self.add("tmp_upstream_provenance", False, {"reason": "no --upstream-tgz supplied"},
                     skip=self.allow_missing_upstream)
            return False
        up = load_tmp_upstream(self.upstream_tgz)
        self.upstream = up
        ess = up["packages"].get("essential", {})
        ex = up["packages"].get("examples", {})
        sha_ok = up["tgz_sha256"] == TMP_TARBALL_SHA256
        # index upstream by pathname
        ess_by_path = {v["pathname"]: v for v in ess.values()}
        # 3 graphs
        graph_checks = []
        graph_ok = True
        graph_map = {
            "TMP_SDF-URP Lit.shadergraph": "TMP_SDF-URP Lit.shadergraph",
            "TMP_SDF-HDRP LIT.shadergraph": "TMP_SDF-HDRP LIT.shadergraph",
            "TMP_SDF-HDRP UNLIT.shadergraph": "TMP_SDF-HDRP UNLIT.shadergraph",
        }
        for patched_name in graph_map:
            # patched assets are flattened TextMeshPro_SRP_<name>
            candidates = [g for g in self.patched_graphs if g.endswith(patched_name)]
            if not candidates:
                graph_ok = False
                graph_checks.append({"graph": patched_name, "found": False})
                continue
            p = os.path.join(self.project, "Assets", "Shader", candidates[0])
            up_entry = ess_by_path.get("Assets/TextMesh Pro/Shaders/" + patched_name)
            data = open(p, "rb").read()
            raw_eq = bool(up_entry and data == up_entry["asset"])
            norm_eq = bool(up_entry and lf(data.decode("utf-8")) == lf(up_entry["asset"].decode("utf-8")))
            gi = parse_shadergraph(p)
            fs = gi["function_sources"]
            fs_ok = fs == {SDF_FUNCTIONS_GUID: 10}
            graph_ok = graph_ok and norm_eq and fs_ok
            graph_checks.append({
                "patched_graph": candidates[0],
                "upstream_pathname": up_entry["pathname"] if up_entry else None,
                "upstream_guid": up_entry["guid"] if up_entry else None,
                "bytes": len(data),
                "sha256": sha256_bytes(data),
                "byte_identical": raw_eq,
                "lf_normalized_identical": norm_eq,
                "function_sources": fs,
                "function_sources_ok": fs_ok,
            })
        # 8 classic TMP shaders: map by Shader header name
        class_checks = []
        class_ok = True
        up_classic = {v["pathname"]: v for v in ess.values()
                      if v["pathname"].endswith(".shader") and v["asset"] is not None}
        patched_classic = {}
        for f in self.patched_shaders:
            p = os.path.join(self.project, "Assets", "Shader", f)
            n = shader_name(read_text(p))
            patched_classic[n] = (f, p)
        matched_names = set()
        for pathname, up_entry in sorted(up_classic.items()):
            n = shader_name(up_entry["asset"].decode("utf-8", "replace"))
            if n not in patched_classic:
                continue
            matched_names.add(n)
            f, p = patched_classic[n]
            data = open(p, "rb").read()
            raw_eq = data == up_entry["asset"]
            norm_eq = lf(data.decode("utf-8")) == lf(up_entry["asset"].decode("utf-8"))
            class_ok = class_ok and norm_eq
            class_checks.append({
                "shader_name": n,
                "patched_file": f,
                "upstream_pathname": pathname,
                "upstream_guid": up_entry["guid"],
                "bytes": len(data),
                "byte_identical": raw_eq,
                "lf_normalized_identical": norm_eq,
            })
        # 5 TMP support files
        support_checks = []
        support_ok = True
        support_names = ["SDFFunctions.hlsl", "TMPro.cginc", "TMPro_Mobile.cginc",
                         "TMPro_Properties.cginc", "TMPro_Surface.cginc"]
        for name in support_names:
            p = os.path.join(self.project, "Assets", "Shader", name)
            up_entry = ess_by_path.get("Assets/TextMesh Pro/Shaders/" + name)
            if not os.path.isfile(p) or not up_entry:
                support_ok = False
                support_checks.append({"file": name, "found": bool(os.path.isfile(p)), "upstream": bool(up_entry)})
                continue
            data = open(p, "rb").read()
            raw_eq = data == up_entry["asset"]
            norm_eq = lf(data.decode("utf-8")) == lf(up_entry["asset"].decode("utf-8"))
            up_meta_bytes = up_entry.get("meta") or b""
            up_meta_guid = None
            if up_meta_bytes:
                mm = GUID_META_RE.search(up_meta_bytes.decode("utf-8", "replace"))
                up_meta_guid = mm.group(1) if mm else None
            patched_guid = meta_guid(p + ".meta")
            guid_eq = up_meta_guid == patched_guid
            patched_meta_bytes = open(p + ".meta", "rb").read()
            meta_exact = up_meta_bytes == patched_meta_bytes
            meta_lf_eq = lf(up_meta_bytes.decode("utf-8", "replace")) == lf(patched_meta_bytes.decode("utf-8", "replace"))
            support_ok = support_ok and norm_eq and guid_eq and meta_exact
            support_checks.append({
                "file": name,
                "upstream_pathname": up_entry["pathname"],
                "sha256": sha256_bytes(data),
                "byte_identical": raw_eq,
                "lf_normalized_identical": norm_eq,
                "upstream_meta_guid": up_meta_guid,
                "patched_meta_guid": patched_guid,
                "meta_guid_equal": guid_eq,
                "meta_byte_identical": meta_exact,
                "meta_lf_identical": meta_lf_eq,
                "meta_bytes": len(patched_meta_bytes),
            })
        ok = sha_ok and graph_ok and class_ok and support_ok and len(ess) == 39
        self.add("tmp_upstream_provenance", ok, {
            "tgz_sha256": up["tgz_sha256"],
            "tgz_sha256_matches_manifest": sha_ok,
            "essential_entries": len(ess),
            "examples_entries": len(ex),
            "graphs": graph_checks,
            "tmp_classic_shaders_matched": len(class_checks),
            "tmp_classic_shaders": class_checks,
            "tmp_support": support_checks,
        })
        return ok

    # -- 7 graph property contract vs stub exported properties -------------
    def check_graph_properties_vs_stubs(self):
        details = []
        ok = True
        for stub in self.stubs:
            target = self.meta_guid_to_target.get(stub["guid"])
            if not target or not target.endswith(".shadergraph"):
                continue
            stub_decls = parse_property_declarations(read_text(os.path.join(self.pristine, *stub["path"].split("/"))))
            gi = parse_shadergraph(os.path.join(self.project, *target.split("/")))
            gnames = graph_property_refs(gi)
            stub_names = set(stub_decls)
            graph_only = sorted(gnames - stub_names)
            stub_only = sorted(stub_names - gnames)
            allowed_stub_only = sorted(set(stub_only) & URP_TARGET_INJECTED_PROPS)
            unexpected_stub_only = sorted(set(stub_only) - URP_TARGET_INJECTED_PROPS)
            entry_ok = not graph_only and not unexpected_stub_only
            ok = ok and entry_ok
            details.append({
                "stub": stub["file"],
                "patched_graph": target,
                "stub_property_count": len(stub_names),
                "graph_property_count": len(gnames),
                "graph_only": graph_only,
                "stub_only": stub_only,
                "stub_only_explained_as_srp_target_injected": allowed_stub_only,
                "stub_only_unexpected": unexpected_stub_only,
                "ok": entry_ok,
            })
        self.add("graph_property_contract_vs_exported_stub_properties", ok, {
            "graphs_checked": len(details),
            "injected_explainer": sorted(URP_TARGET_INJECTED_PROPS),
            "graphs": details,
        })
        return ok

    # -- 8 SRP main-object fileID provenance -------------------------------
    def check_srp_fileid_provenance(self):
        examples_hits = []
        ok = True
        up_graph_guids = set()
        if self.upstream:
            ex = self.upstream["packages"].get("examples", {})
            ess = self.upstream["packages"].get("essential", {})
            up_graph_guids = {v["guid"] for v in ess.values()
                              if v["pathname"].endswith((".shadergraph",)) and v["asset"] is not None}
            for guid, e in sorted(ex.items()):
                if not e["pathname"].endswith(".mat") or not e["asset"]:
                    continue
                t = e["asset"].decode("utf-8", "replace")
                m = re.search(r"m_Shader: \{fileID: (-?\d+), guid: ([0-9a-f]{32}), type: 3\}", t)
                if m and m.group(2) in up_graph_guids:
                    examples_hits.append({
                        "pathname": e["pathname"],
                        "fileID": m.group(1),
                        "graph_guid": m.group(2),
                        "matches": m.group(1) == SRP_MAIN_OBJECT_FILEID,
                    })
            ok = bool(examples_hits) and all(h["matches"] for h in examples_hits)
            provenance_source = "upstream TMP Examples & Extras materials bound to TMP SRP shadergraphs"
        else:
            provenance_source = "not checked (no upstream tgz)"
            ok = False
        self.srp_main_fileid_provenance = examples_hits
        self.add("srp_main_object_fileid_provenance", ok, {
            "expected_fileID": SRP_MAIN_OBJECT_FILEID,
            "source": provenance_source,
            "upstream_example_materials": examples_hits,
        })
        return ok

    # -- 9 material binding + 10 semantic diff + 11 graph property contract -
    def scan_materials(self):
        mats = {}
        for r, ds, fs in os.walk(os.path.join(self.project, "Assets")):
            for f in fs:
                if f.endswith(".mat"):
                    p = os.path.join(r, f)
                    rel = rel_posix(p, self.project)
                    mats[rel] = parse_material(p)
        self.materials = mats

    def check_material_binding(self):
        self.scan_materials()
        graph_guids = {meta_guid(os.path.join(self.project, "Assets", "Shader", g) + ".meta"): g
                       for g in self.patched_graphs}
        resolved = 0
        unresolved = []
        graph_mats = []
        shader_mats = 0
        bad_bindings = []
        for rel, mat in sorted(self.materials.items()):
            if mat["shader_guid"] not in self.meta_guid_to_target:
                unresolved.append({"material": rel, "shader_guid": mat["shader_guid"]})
                continue
            resolved += 1
            target = self.meta_guid_to_target[mat["shader_guid"]]
            if target.endswith(".shadergraph"):
                graph_mats.append({"material": rel, "shader_fileID": mat["shader_fileID"],
                                   "graph": target, "shader_guid": mat["shader_guid"]})
                if mat["shader_fileID"] != SRP_MAIN_OBJECT_FILEID:
                    bad_bindings.append({"material": rel, "fileID": mat["shader_fileID"]})
            elif target.endswith(".shader"):
                shader_mats += 1
                if mat["shader_fileID"] != "4800000":
                    bad_bindings.append({"material": rel, "fileID": mat["shader_fileID"], "target": target})
            else:
                bad_bindings.append({"material": rel, "target": target})
        self.graph_guids = graph_guids
        self.graph_bound_materials = graph_mats
        ok = (len(self.materials) == 54 and resolved == 54 and len(graph_mats) == 6
              and not bad_bindings and not unresolved)
        self.add("material_shader_binding", ok, {
            "materials": len(self.materials),
            "resolved": resolved,
            "classic_shader_bound": shader_mats,
            "graph_bound": len(graph_mats),
            "graph_bound_materials": graph_mats,
            "unresolved": unresolved,
            "bad_bindings": bad_bindings,
        })
        return ok

    def check_material_semantic_diff(self):
        changed_mats = []
        problems = []
        pristine_mats = {}
        for r, ds, fs in os.walk(os.path.join(self.pristine, "Assets")):
            for f in fs:
                if f.endswith(".mat"):
                    p = os.path.join(r, f)
                    pristine_mats[rel_posix(p, self.pristine)] = parse_material(p)
        fileid_patches = []
        keyword_patches = []
        for rel, pmat in sorted(pristine_mats.items()):
            pat = self.materials.get(rel)
            if pat is None:
                problems.append({"material": rel, "issue": "missing in patched"})
                continue
            if pmat["raw"] == pat["raw"]:
                continue
            changed_mats.append(rel)
            before = pmat["raw"]
            after = pat["raw"]
            expected = before.replace(
                f"m_Shader: {{fileID: 4800000, guid: {pmat['shader_guid']}, type: 3}}",
                f"m_Shader: {{fileID: {SRP_MAIN_OBJECT_FILEID}, guid: {pmat['shader_guid']}, type: 3}}",
            )
            if expected == after and pmat["shader_fileID"] == "4800000" and pat["shader_fileID"] == SRP_MAIN_OBJECT_FILEID:
                fileid_patches.append({"material": rel, "guid": pmat["shader_guid"]})
                continue
            # keyword-only move: OUTLINE_ON valid -> invalid
            if (pmat["shader_fileID"] == pat["shader_fileID"]
                    and pmat["shader_guid"] == pat["shader_guid"]
                    and "OUTLINE_ON" in pmat["valid_keywords"]
                    and [k for k in pmat["valid_keywords"] if k != "OUTLINE_ON"] == pat["valid_keywords"]
                    and "OUTLINE_ON" not in pat["valid_keywords"]
                    and pmat["invalid_keywords"] == []
                    and pat["invalid_keywords"] == ["OUTLINE_ON"]):
                # verify nothing else changed: normalize keyword block
                def norm_kw(t):
                    t = re.sub(r"^  m_ValidKeywords:.*?^  m_InvalidKeywords:.*?(?=^  m_\w+:)", "", t, flags=re.M | re.S)
                    return t
                if norm_kw(before) == norm_kw(after):
                    keyword_patches.append({
                        "material": rel,
                        "valid_before": pmat["valid_keywords"],
                        "valid_after": pat["valid_keywords"],
                        "invalid_before": pmat["invalid_keywords"],
                        "invalid_after": pat["invalid_keywords"],
                    })
                    continue
            problems.append({"material": rel, "issue": "change outside allowed semantic patches"})
        ok = (len(fileid_patches) == 6 and len(keyword_patches) == 1
              and len(changed_mats) == 7 and not problems)
        # Also verify TMP_SDF classic has no OUTLINE_ON token.
        outliner = None
        mg = next((p for p in keyword_patches if p["material"].endswith("LiberationSans SDF - Metalic Green.mat")), None)
        if mg:
            mat = self.materials[mg["material"]]
            tgt = self.meta_guid_to_target.get(mat["shader_guid"])
            if tgt:
                st = read_text(os.path.join(self.project, *tgt.split("/")))
                outliner = {
                    "material": mg["material"],
                    "shader_asset": tgt,
                    "shader_has_OUTLINE_ON_token": bool(re.search(r"OUTLINE_ON", st)),
                }
                ok = ok and not outliner["shader_has_OUTLINE_ON_token"]
        self.add("material_semantic_diff", ok, {
            "pristine_materials": len(pristine_mats),
            "changed_materials": len(changed_mats),
            "fileid_only_patches": fileid_patches,
            "keyword_patches": keyword_patches,
            "unchanged_materials": len(pristine_mats) - len(changed_mats),
            "outline_keyword_shader_check": outliner,
            "problems": problems,
        })
        return ok

    def check_graph_material_properties(self):
        details = []
        ok = True
        for entry in self.graph_bound_materials:
            rel = entry["material"]
            mat = self.materials[rel]
            graph_path = os.path.join(self.project, *entry["graph"].split("/"))
            gi = parse_shadergraph(graph_path)
            refs = graph_property_refs(gi)
            # _ST texture scale props are configured through m_TexEnvs m_Scale,
            # not separate saved m_Floats; they are not expected as own keys.
            expected = {r for r in refs if not r.endswith("_ST")}
            saved = set(mat["saved_keys"])
            missing = sorted(expected - saved)
            extra = sorted(saved - refs)
            entry_ok = not missing
            ok = ok and entry_ok
            details.append({
                "material": rel,
                "graph": entry["graph"],
                "graph_refs": len(refs),
                "expected_saved_keys": len(expected),
                "saved_keys": len(saved),
                "missing_graph_props_in_material": missing,
                "extra_saved_keys_stale": len(extra),
                "ok": entry_ok,
            })
        self.add("graph_material_saved_property_contract", ok, {
            "materials_checked": len(details),
            "criterion": "every non-_ST graph property is present in material m_SavedProperties (stale legacy keys are ignored by Unity)",
            "materials": details,
        })
        return ok

    # -- 12 tree diff scope + scene prune ----------------------------------
    def check_tree_diff(self):
        diff = tree_diff(self.pristine, self.project)
        self.tree_diff = diff
        expected_removed = {
            "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader",
            "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shader.meta",
            "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader",
            "Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shader.meta",
            "Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader",
            "Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shader.meta",
        }
        changed = set(diff["changed"])
        expected_changed = {
            "Assets/Scenes/MassageRoom.unity",
            "Assets/Resources/fonts & materials/Bangers SDF Logo - URP.mat",
            "Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat",
            "Assets/Resources/fonts & materials/Roboto-Bold SDF - HDRP Unlit.mat",
            "Assets/Resources/fonts & materials/Roboto-Bold SDF - URP.mat",
            "Assets/Resources/fonts & materials/Unity Atlas Material.mat",
            "Assets/Resources/fonts & materials/Unity SDF - HDRP LIT - Bloom.mat",
            "Assets/Resources/fonts & materials/Unity SDF - HDRP LIT - Outline.mat",
        } | {s["path"] for s in self.stubs if not s["file"].startswith("TextMeshPro_SRP_")}
        added = set(diff["added"])
        removed = set(diff["removed"])
        # expected added = 3 graph + 3 graph meta + 22 support (11 files + 11 metas).
        # Graph filenames are structural here (the canonical TMP_SDF-* vs
        # flattened naming is judged by shader_name_contract), so detect them
        # from the tree and require the 11 pinned support files + their metas.
        added_graphs = sorted(r for r in added if r.endswith(".shadergraph"))
        added_graph_metas = sorted(r for r in added if r.endswith(".shadergraph.meta"))
        expected_support = {
            "Assets/CGIncludes/Spine-BlendModes-NormalPass.cginc",
            "Assets/CGIncludes/Spine-BlendModes-ShadowCasterPass.cginc",
            "Assets/CGIncludes/Spine-Common.cginc",
            "Assets/Shader/CGIncludes/Spine-Common.cginc",
            "Assets/Shader/CGIncludes/Spine-SkeletonGraphic-NormalPass.cginc",
            "Assets/Shader/SDFFunctions.hlsl",
            "Assets/Shader/SubpixelMorphologicalAntialiasingBridge.hlsl",
            "Assets/Shader/TMPro.cginc",
            "Assets/Shader/TMPro_Mobile.cginc",
            "Assets/Shader/TMPro_Properties.cginc",
            "Assets/Shader/TMPro_Surface.cginc",
        }
        expected_added = (
            {g + ".meta" for g in added_graphs}
            | set(added_graphs)
            | expected_support
            | {p + ".meta" for p in expected_support}
        )
        support_files = sorted(r for r in added if not r.endswith(".shadergraph") and not r.endswith(".shadergraph.meta"))
        unexpected_added = sorted(added - expected_added)
        unexpected_removed = sorted(removed - expected_removed)
        missing_removed = sorted(expected_removed - removed)
        missing_changed = sorted(expected_changed - changed)
        unexpected_changed = sorted(changed - expected_changed)
        # 3 removed stub stems must each yield one graph asset (matched to the
        # stub by shader name; flattened TextMeshPro_SRP_<stem> and canonical
        # <stem> are both recognised structurally and judged by shader_name_contract)
        graph_tails = sorted((os.path.basename(r)[:-len(".shadergraph")]).replace("TextMeshPro_SRP_", "", 1)
                             if os.path.basename(r).startswith("TextMeshPro_SRP_")
                             else os.path.basename(r)[:-len(".shadergraph")]
                             for r in added_graphs)
        expected_stems = sorted(s["shader_name"].rsplit("/", 1)[-1] for s in self.stubs
                                if s["file"].startswith("TextMeshPro_SRP_"))
        ok = (len(added) == 28 and len(removed) == 6 and len(changed) == 64
              and len(added_graphs) == 3 and len(added_graph_metas) == 3
              and graph_tails == expected_stems
              and not unexpected_added and not unexpected_removed
              and not missing_removed and not missing_changed and not unexpected_changed)
        self.add("tree_diff_scope", ok, {
            "pristine_files": diff["pristine_files"],
            "patched_files": diff["patched_files"],
            "added": len(added),
            "removed": len(removed),
            "changed": len(changed),
            "added_graphs": added_graphs,
            "added_support_files": len(support_files),
            "expected_graph_stems": expected_stems,
            "actual_graph_stems": graph_tails,
            "unexpected_added": unexpected_added,
            "unexpected_removed": unexpected_removed,
            "missing_removed": missing_removed,
            "missing_changed": missing_changed,
            "unexpected_changed": unexpected_changed,
        })
        return ok

    def check_scene_prune(self):
        rel = "Assets/Scenes/MassageRoom.unity"
        pre_p = os.path.join(self.pristine, *rel.split("/"))
        post_p = os.path.join(self.project, *rel.split("/"))
        pre_t, post_t = lf(read_text(pre_p)), lf(read_text(post_p))
        pre_d, post_d = split_unity_docs(pre_t), split_unity_docs(post_t)
        pre_ids, post_ids = set(pre_d), set(post_d)
        removed_ids = sorted(pre_ids - post_ids)
        added_ids = sorted(post_ids - pre_ids)
        removed_docs = []
        for fid in removed_ids:
            body = pre_d[fid]["body"]
            sm = re.search(r"m_Script: \{fileID: -?\d+, guid: ([0-9a-f]{32}), type: 3\}", body)
            removed_docs.append({
                "fileID": fid,
                "class_id": pre_d[fid]["class_id"],
                "script_guid": sm.group(1) if sm else None,
                "game_object": (re.search(r"m_GameObject: \{fileID: (\d+)\}", body) or [None, None])[1],
                "lines": len(body.splitlines()),
                "has_serialized_fields": bool(re.search(r"m_Name:\s*\n\s+m_EditorClassIdentifier:", body))
                and len(body.splitlines()) > 12,
            })
        changed_docs = []
        for fid in sorted(pre_ids & post_ids):
            if pre_d[fid]["body"] != post_d[fid]["body"]:
                changed_docs.append(fid)
        changed_detail = []
        remove_refs_ok = True
        for fid in changed_docs:
            before = pre_d[fid]["body"].splitlines()
            after = post_d[fid]["body"].splitlines()
            d = [x for x in difflib.ndiff(before, after) if x.startswith(("- ", "+ "))]
            changed_detail.append({"fileID": fid, "diff": d})
            expected_minus = [x for x in d if x.startswith("- ")]
            expected_plus = [x for x in d if x.startswith("+ ")]
            if expected_plus or not all(re.match(r"-   - component: \{fileID: (1108|1388)\}$", x) for x in expected_minus):
                remove_refs_ok = False
        expected_removed_docs_ok = (
            set(removed_ids) == {"1108", "1388"}
            and {d["script_guid"] for d in removed_docs} == {
                "dbbf95a7d8276e45c738f588a71798c2", "b59dea4edaf6998877c99268e575505e"}
            and all(d["class_id"] == "114" for d in removed_docs)
            and len(changed_docs) == 2 and remove_refs_ok
            and not added_ids
            and not any(d["has_serialized_fields"] for d in removed_docs)
        )
        # cross-check removed script GUIDs are absent from project metas.
        guids_absent = all(g not in self.metas for g in
                           ("dbbf95a7d8276e45c738f588a71798c2", "b59dea4edaf6998877c99268e575505e"))
        ok = expected_removed_docs_ok and guids_absent
        self.scene_prune_info = {
            "before": {"sha256": sha256_file(pre_p), "bytes": os.path.getsize(pre_p)},
            "after": {"sha256": sha256_file(post_p), "bytes": os.path.getsize(post_p)},
            "removed_doc_ids": removed_ids,
            "added_doc_ids": added_ids,
            "removed_docs": removed_docs,
            "changed_doc_ids": changed_docs,
            "changed_docs": changed_detail,
            "removed_script_guids_absent_from_metas": guids_absent,
        }
        self.add("scene_prune_semantics", ok, self.scene_prune_info)
        return ok

    # -- 13 includes / fallbacks -------------------------------------------
    def check_includes_and_fallbacks(self):
        builtin_includes = {"UnityCG.cginc", "UnityUI.cginc", "HLSLSupport.cginc", "UnityShaderVariables.cginc"}
        local_resolved = 0
        package_includes = 0
        builtin_count = 0
        unresolved = []
        files_scanned = 0
        fallback_values = collections.Counter()
        for r, ds, fs in os.walk(os.path.join(self.project, "Assets")):
            for f in fs:
                if not f.endswith((".shader", ".shadergraph", ".hlsl", ".cginc")):
                    continue
                p = os.path.join(r, f)
                rel = rel_posix(p, self.project)
                files_scanned += 1
                text = read_text(p)
                if not f.endswith(".shadergraph"):
                    text_nc = re.sub(r"//[^\n]*", "", lf(text))
                    for inc in re.findall(r'#include\s+"([^"]+)"', text_nc):
                        if inc.startswith("Packages/"):
                            package_includes += 1
                            continue
                        if inc in builtin_includes:
                            builtin_count += 1
                            continue
                        cand = os.path.normpath(os.path.join(os.path.dirname(p), inc.replace("/", os.sep)))
                        if os.path.isfile(cand):
                            local_resolved += 1
                        else:
                            unresolved.append({"file": rel, "include": inc})
                    if f.endswith(".shader"):
                        for fb in re.findall(r'Fallback\s+"([^"]+)"', text_nc):
                            fallback_values[fb] += 1
        project_shader_names = set()
        for f in self.patched_shaders:
            n = shader_name(read_text(os.path.join(self.project, "Assets", "Shader", f)))
            if n:
                project_shader_names.add(n)
        unity_builtin_fallbacks = {"Diffuse", "VertexLit", "UI/Default", "Sprites/Default", "Transparent/Diffuse"}
        unresolved_fallbacks = []
        for fb in sorted(fallback_values):
            if fb in project_shader_names or fb in unity_builtin_fallbacks:
                continue
            unresolved_fallbacks.append(fb)
        ok = not unresolved and not unresolved_fallbacks
        self.add("local_include_and_fallback_closure", ok, {
            "files_scanned": files_scanned,
            "local_includes_resolved": local_resolved,
            "builtin_includes": builtin_count,
            "package_includes_external": package_includes,
            "unresolved_local_includes": unresolved,
            "fallbacks": dict(fallback_values),
            "unresolved_fallbacks": unresolved_fallbacks,
        })
        return ok

    # -- 14 YAML guid refs --------------------------------------------------
    def check_yaml_guid_refs(self):
        total = 0
        unresolved = []
        builtin_refs = 0
        for r, ds, fs in os.walk(os.path.join(self.project, "Assets")):
            for f in fs:
                if f.endswith(".meta"):
                    continue
                if not f.endswith((".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
                                   ".fontsettings", ".overrideController", ".playable", ".mask",
                                   ".spriteatlas", ".renderTexture", ".shadervariants", ".asmdef", ".asmref")):
                    continue
                p = os.path.join(r, f)
                text = read_text(p)
                for m in YAML_GUID_REF_RE.finditer(text):
                    g = m.group(2)
                    if BUILTIN_GUID_RE.match(g):
                        builtin_refs += 1
                        continue
                    total += 1
                    if g not in self.metas:
                        unresolved.append({"file": rel_posix(p, self.project), "ref": m.group(0)})
        self.yaml_ref_info = {
            "non_builtin_refs": total,
            "builtin_refs_excluded": builtin_refs,
            "unresolved_count": len(unresolved),
            "unresolved": unresolved[:20],
        }
        ok = not unresolved
        self.add("yaml_guid_reference_integrity", ok, self.yaml_ref_info)
        return ok

    # -- manifest / added-meta GUID provenance ------------------------------
    def check_guid_provenance(self):
        pristine_guids, p_dups, p_orphans, p_meta_count = scan_meta_guids(self.pristine)
        added_metas = [r for r in self.tree_diff["added"] if r.endswith(".meta")]
        removed_metas = [r for r in self.tree_diff["removed"] if r.endswith(".meta")]
        graph_meta_details = []
        support_meta_details = []
        unexpected = []
        for rel in added_metas:
            p = os.path.join(self.project, *rel.split("/"))
            g = meta_guid(p)
            target = rel[:-5]
            if target.endswith(".shadergraph"):
                stem = os.path.basename(target)[:-len(".shadergraph")]
                if stem.startswith("TextMeshPro_SRP_"):
                    stem = stem[len("TextMeshPro_SRP_"):]
                stub = next((s for s in self.stubs
                             if s["shader_name"] == "TextMeshPro/SRP/" + stem), None)
                removed_meta_rel = (stub["path"] + ".meta") if stub else None
                removed_meta_p = os.path.join(self.pristine, *removed_meta_rel.split("/")) if removed_meta_rel else None
                g_removed = meta_guid(removed_meta_p) if removed_meta_p and os.path.isfile(removed_meta_p) else None
                ok_entry = (stub is not None and g == g_removed and g_removed is not None
                            and removed_meta_rel in removed_metas
                            and g_removed in pristine_guids)
                graph_meta_details.append({
                    "meta": rel, "guid": g,
                    "matched_stub_by_shader_name": stub["file"] if stub else None,
                    "replaced_stub_meta": removed_meta_rel,
                    "replaced_stub_meta_guid": g_removed,
                    "inherits_stub_guid": g == g_removed,
                    "ok": ok_entry,
                })
                if not ok_entry:
                    unexpected.append(rel)
            else:
                in_pristine = g in pristine_guids
                # GUIDs of removed stub metas are being vacated by .shader files but
                # 3 of them are re-used by .shadergraph metas, so a support meta must
                # not take any of them either.
                ok_entry = (not in_pristine) and g not in self.stub_by_guid
                support_meta_details.append({
                    "meta": rel, "guid": g,
                    "present_in_pristine_metas": in_pristine,
                    "collides_with_stub_guid": g in self.stub_by_guid,
                    "ok": ok_entry,
                })
                if not ok_entry:
                    unexpected.append(rel)
        upstream_graph_guids = {}
        if getattr(self, "upstream", None):
            for e in self.upstream["packages"].get("essential", {}).values():
                if e["pathname"].endswith(".shadergraph") and e.get("asset") is not None:
                    mm = GUID_META_RE.search((e.get("meta") or b"").decode("utf-8", "replace"))
                    if mm:
                        upstream_graph_guids[mm.group(1)] = e["pathname"]
        upstream_hits = []
        for g, label in sorted(upstream_graph_guids.items()):
            upstream_hits.append({
                "guid": g, "source": label,
                "present_in_patched_metas": g in self.meta_guid_to_target,
                "present_in_pristine_metas": g in pristine_guids,
            })
        upstream_ok = bool(upstream_hits) and all(
            not x["present_in_patched_metas"] and not x["present_in_pristine_metas"] for x in upstream_hits)
        ok = (len(added_metas) == 14 and len(graph_meta_details) == 3
              and len(support_meta_details) == 11 and not unexpected and upstream_ok)
        self.add("added_meta_guid_provenance", ok, {
            "pristine_metas": p_meta_count,
            "pristine_unique_guids": len(pristine_guids),
            "added_metas": len(added_metas),
            "removed_metas": removed_metas,
            "graph_metas_inheriting_stub_guid": graph_meta_details,
            "support_metas_fresh_guids": support_meta_details,
            "support_metas_fresh_guid_count": sum(1 for x in support_meta_details if x["ok"]),
            "unexpected_added_metas": unexpected,
            "upstream_graph_guid_collisions": upstream_hits,
            "upstream_graph_guids_absent": upstream_ok,
        })
        return ok

    def check_manifest_consistency(self):
        if not self.manifest_dir:
            self.add("owner_manifest_consistency", False, {"reason": "no --manifest-dir supplied"}, skip=True)
            return True
        mdir = self.manifest_dir
        mpath = os.path.join(mdir, "tam05_manifest.json")
        with open(mpath, "r", encoding="utf-8") as f:
            man = json.load(f)
        files = man.get("files", [])
        overlay_root = os.path.join(mdir, "overlay")
        ov_tree = set()
        for r, ds, fs in os.walk(overlay_root):
            for f in fs:
                ov_tree.add(rel_posix(os.path.join(r, f), mdir))
        ov_bad = []
        proj_exact = 0
        proj_guid_norm = 0
        proj_guid_norm_bad = []
        per_category_exact = collections.Counter()
        per_category_total = collections.Counter()
        for e in files:
            t = e["target"]
            cat = e.get("category", "?")
            per_category_total[cat] += 1
            ovp = os.path.join(mdir, *e["overlay"].split("/"))
            if not os.path.isfile(ovp):
                ov_bad.append({"target": t, "issue": "overlay missing"})
                continue
            ob = open(ovp, "rb").read()
            if sha256_bytes(ob) != e["sha256"] or len(ob) != e["bytes"]:
                ov_bad.append({"target": t, "issue": "overlay sha/bytes mismatch"})
            pp = os.path.join(self.project, *t.split("/"))
            if not os.path.isfile(pp):
                proj_guid_norm_bad.append(t)
                continue
            pb = open(pp, "rb").read()
            if pb == ob:
                proj_exact += 1
                per_category_exact[cat] += 1
            if self._norm_guid_text(pb) == self._norm_guid_text(ob):
                proj_guid_norm += 1
            else:
                proj_guid_norm_bad.append(t)
        manifest_overlay_set = {e["overlay"] for e in files}
        removed_absent = all(
            not os.path.exists(os.path.join(self.project, *x["target"].split("/")))
            for x in man.get("removed_files", []))
        # material patches after_sha256 vs overlay and GUID-normalized patched target
        by_target = {e["target"]: e for e in files}
        matpatch_details = []
        matpatch_ok = len(man.get("material_patches", [])) == 7
        for mp in man.get("material_patches", []):
            t = mp["target"]
            e = by_target.get(t)
            if not e:
                matpatch_ok = False
                matpatch_details.append({"target": t, "overlay_entry": False})
                continue
            ob = open(os.path.join(mdir, *e["overlay"].split("/")), "rb").read()
            pb = open(os.path.join(self.project, *t.split("/")), "rb").read()
            after_ok = sha256_bytes(ob) == mp["after_sha256"]
            gn_ok = self._norm_guid_text(pb) == self._norm_guid_text(ob)
            matpatch_ok = matpatch_ok and after_ok and gn_ok
            matpatch_details.append({
                "target": t,
                "issue": mp.get("issue"),
                "overlay_sha_equals_after_sha256": after_ok,
                "patched_guid_normalized_equals_overlay": gn_ok,
            })
        # stub list matches pristine baseline
        stub_list = man.get("stubs", [])
        start_by_file = {s["file"]: s for s in self.stubs}
        # shader_name/file/stub_sha256 are export-invariant; GUIDs are recorded
        # from the manifest's declared base export (old run) and are expected to
        # differ from the re-exported (new run) target GUIDs, per
        # manifest.portability.reexport_guid_randomization.
        stub_list_ok = len(stub_list) == 59 and all(
            start_by_file.get(x["file"], {}).get("shader_name") == x["shader_name"]
            and start_by_file.get(x["file"], {}).get("sha256") == x["stub_sha256"]
            for x in stub_list)
        stub_guid_matches_new_export = sum(
            1 for x in stub_list
            if start_by_file.get(x["file"], {}).get("guid") == x["guid"])
        port = man.get("portability", {})
        portability_ok = (isinstance(port, dict) and bool(port.get("base_export"))
                          and bool(port.get("reexport_guid_randomization")))
        # scene normalized hash
        sp = man.get("scene_patch", {})
        scene_p = os.path.join(self.project, *sp.get("target", "").split("/"))
        scene_text = lf(read_text(scene_p))
        scene_norm = sha256_bytes(re.sub(r"\b[0-9a-f]{32}\b", "<GUID>", scene_text).encode("utf-8"))
        scene_ok = (scene_norm == sp.get("expected_after_normalized_sha256")
                    and os.path.getsize(scene_p) == sp.get("expected_after_bytes"))
        tmp_sha_ok = False
        if getattr(self, "upstream", None):
            tmp_sha_ok = (man.get("upstream_sources", {}).get("tmp", {}).get("tarball_sha256")
                          == self.upstream["tgz_sha256"])
        bridge_rel = "Assets/Shader/SubpixelMorphologicalAntialiasingBridge.hlsl"
        bridge_p = os.path.join(self.project, *bridge_rel.split("/"))
        bridge_sha = sha256_file(bridge_p) if os.path.isfile(bridge_p) else None
        bridge_ok = bridge_sha == man.get("upstream_sources", {}).get("urp_sma_bridge", {}).get("sha256")
        ok = (
            man.get("task") == "tam05"
            and len(files) == 91 and len(man.get("removed_files", [])) == 6
            and len(ov_bad) == 0 and ov_tree == manifest_overlay_set
            and proj_guid_norm == 91 and not proj_guid_norm_bad
            and removed_absent and matpatch_ok and stub_list_ok and portability_ok
            and scene_ok and tmp_sha_ok and bridge_ok
        )
        self.add("owner_manifest_consistency", ok, {
            "manifest": mpath,
            "manifest_files": len(files),
            "overlay_tree_files": len(ov_tree),
            "overlay_sha256_and_bytes_match": len(files) - len(ov_bad),
            "overlay_problems": ov_bad,
            "patched_vs_overlay_exact_bytes": proj_exact,
            "patched_vs_overlay_guid_normalized_equal": proj_guid_norm,
            "patched_vs_overlay_guid_normalized_bad": proj_guid_norm_bad,
            "patched_exact_by_category": dict(sorted(per_category_exact.items())),
            "files_by_category": dict(sorted(per_category_total.items())),
            "removed_files_absent": removed_absent,
            "material_patches": matpatch_details,
            "stub_list_matches_pristine": stub_list_ok,
            "stub_list_fields_checked": ["file", "shader_name", "stub_sha256"],
            "stub_list_guid_matches_new_export": stub_guid_matches_new_export,
            "stub_list_guid_note": "manifest.stubs[].guid and overlay .shadergraph.meta carry base-export (old run 52746669712) GUIDs; applier inherits target baseline GUIDs per manifest.portability",
            "portability_declared": portability_ok,
            "scene_normalized_sha256": scene_norm,
            "scene_expected_normalized_sha256": sp.get("expected_after_normalized_sha256"),
            "scene_ok": scene_ok,
            "tmp_tarball_sha_matches_manifest": tmp_sha_ok,
            "sma_bridge_sha256": bridge_sha,
            "sma_bridge_matches_manifest": bridge_ok,
        })
        return ok

    # -- 15..17 UI shader audit --------------------------------------------
    def _find_meta_guid_by_rel(self, rel):
        p = os.path.join(self.project, *rel.split("/"))
        return meta_guid(p + ".meta")

    def _material_by_name(self, name):
        for rel, mat in self.materials.items():
            if mat["name"] == name:
                return rel, mat
        return None, None

    def check_ui_shaders(self):
        ui_defs = {
            "UI/HeartSaturation": {
                "stub_file": "Assets/Shader/UI_HeartSaturation.shader",
                "shader_file": "Assets/Shader/UI_HeartSaturation.shader",
                "material_name": "HeartObedience_Mat",
                "required_blend": "SrcAlpha OneMinusSrcAlpha",
                "needs_saturation": True,
            },
            "UI/Multiply": {
                "stub_file": "Assets/Shader/UI_Multiply.shader",
                "shader_file": "Assets/Shader/UI_Multiply.shader",
                "material_name": "MultiplyMaterial",
                "required_blend": "DstColor Zero",
                "needs_saturation": False,
            },
        }
        prop_details = []
        struct_details = []
        props_ok = True
        struct_ok = True
        ui_info = {}
        for shader_name_str, cfg in ui_defs.items():
            stub_p = os.path.join(self.pristine, *cfg["stub_file"].split("/"))
            sh_p = os.path.join(self.project, *cfg["shader_file"].split("/"))
            stub_text = read_text(stub_p)
            sh_text = read_text(sh_p)
            stub_props = parse_property_declarations(stub_text)
            sh_props = parse_property_declarations(sh_text)
            diffs = []
            for name in sorted(set(stub_props) | set(sh_props)):
                a, b = stub_props.get(name), sh_props.get(name)
                if a != b:
                    diffs.append({"property": name, "stub": a, "patched": b})
            # name/type/default only comparison for duplicate check; attrs also recorded
            core_equal = (
                list(stub_props.keys()) == list(sh_props.keys())
                and all(
                    stub_props[n]["display"] == sh_props[n]["display"]
                    and stub_props[n]["type"] == sh_props[n]["type"]
                    and stub_props[n]["default"] == sh_props[n]["default"]
                    and stub_props[n]["attrs"] == sh_props[n]["attrs"]
                    for n in stub_props
                )
            )
            props_ok = props_ok and core_equal
            prop_details.append({
                "shader": shader_name_str,
                "stub_properties": len(stub_props),
                "patched_properties": len(sh_props),
                "property_order_equal": list(stub_props.keys()) == list(sh_props.keys()),
                "properties_equal_including_attrs_display_type_default": core_equal,
                "diffs": diffs,
            })
            # structure/semantics
            s = lf(sh_text)
            s_nc = re.sub(r"//[^\n]*", "", s)
            d = parse_shaderlab_directives(sh_text)
            name_ok = shader_name(sh_text) == shader_name_str
            blend_ok = d["blend"] == [cfg["required_blend"]]
            tags_ok = all(d["tags"].get(k) == v for k, v in {
                "Queue": "Transparent",
                "IgnoreProjector": "True",
                "RenderType": "Transparent",
                "PreviewType": "Plane",
                "CanUseSpriteAtlas": "True",
            }.items())
            stencil_ok = sorted(d["stencil_lines"]) == sorted([
                ("Ref", "[_Stencil]"), ("Comp", "[_StencilComp]"), ("Pass", "[_StencilOp]"),
                ("ReadMask", "[_StencilReadMask]"), ("WriteMask", "[_StencilWriteMask]"),
            ])
            state_ok = d["cull_off"] and d["zwrite_off"] and d["ztest"] == "[unity_GUIZTestMode]" \
                and d["colormask"] == "[_ColorMask]"
            includes_ok = "UnityCG.cginc" in d["includes"] and "UnityUI.cginc" in d["includes"]
            cg_ok = d["cgprogram"] == 1 and d["endcg"] == 1 and d["brace_balance"] == 0
            pragmas = " ".join(d["pragmas"])
            pragma_ok = all(x in pragmas for x in ("vertex vert", "fragment frag", "target 2.0",
                                                   "UNITY_UI_CLIP_RECT", "UNITY_UI_ALPHACLIP"))
            common_cg_ok = all(x in s_nc for x in (
                "v.color * _Color",
                "tex2D(_MainTex, IN.texcoord)",
                "UnityGet2DClipping(IN.worldPosition.xy, _ClipRect)",
                "clip(color.a - 0.001)",
                "UNITY_VERTEX_INPUT_INSTANCE_ID",
                "UNITY_VERTEX_OUTPUT_STEREO",
                "sampler2D _MainTex",
                "fixed4 _Color",
            ))
            fallback_ok = d["fallbacks"] == ["UI/Default"]
            saturation_ok = True
            if cfg["needs_saturation"]:
                saturation_ok = (
                    re.search(r"\bfloat\s+_Saturation\s*;", s_nc) is not None
                    and "dot(color.rgb, half3(0.2126, 0.7152, 0.0722))" in s_nc
                    and "lerp(luma.xxx, color.rgb, saturate(_Saturation))" in s_nc
                )
            else:
                saturation_ok = "_Saturation" not in s_nc
            entry_ok = all([name_ok, blend_ok, tags_ok, stencil_ok, state_ok, includes_ok,
                            cg_ok, pragma_ok, common_cg_ok, fallback_ok, saturation_ok])
            struct_ok = struct_ok and entry_ok
            struct_details.append({
                "shader": shader_name_str,
                "shader_name_ok": name_ok,
                "blend": d["blend"],
                "blend_ok": blend_ok,
                "tags": d["tags"],
                "tags_ok": tags_ok,
                "stencil_ok": stencil_ok,
                "state_ok": state_ok,
                "includes": d["includes"],
                "includes_ok": includes_ok,
                "cg_ok": cg_ok,
                "pragma_ok": pragma_ok,
                "common_cg_ok": common_cg_ok,
                "fallback": d["fallbacks"],
                "fallback_ok": fallback_ok,
                "saturation_ok": saturation_ok,
                "ok": entry_ok,
            })
            ui_info[shader_name_str] = {
                "shader_guid": meta_guid(sh_p + ".meta"),
                "stub_guid": meta_guid(stub_p + ".meta"),
                "bytes": os.path.getsize(sh_p),
                "sha256": sha256_file(sh_p),
                "stub_bytes": os.path.getsize(stub_p),
                "stub_sha256": sha256_file(stub_p),
                "patched_properties": sh_props,
            }
        self.add("ui_shader_properties_contract", props_ok, {
            "shaders_checked": len(prop_details),
            "criterion": "Properties block (order, attributes, display names, types, defaults) verbatim from exported stub",
            "shaders": prop_details,
        })
        self.add("ui_shader_structure_and_semantics", struct_ok, {
            "shaders_checked": len(struct_details),
            "shaders": struct_details,
        })
        self.ui_info = ui_info
        return props_ok and struct_ok

    def check_ui_evidence(self):
        ok = True
        evidence = {}
        # ---- material bindings ----
        mat_details = []
        for shader_name_str, cfg in {
            "UI/HeartSaturation": ("HeartObedience_Mat", "SrcAlpha OneMinusSrcAlpha"),
            "UI/Multiply": ("MultiplyMaterial", "DstColor Zero"),
        }.items():
            rel, mat = self._material_by_name(cfg[0])
            sh_guid = self.ui_info[shader_name_str]["shader_guid"]
            stub_guid = self.ui_info[shader_name_str]["stub_guid"]
            shader_path = f"Assets/Shader/{'UI_HeartSaturation' if shader_name_str.endswith('HeartSaturation') else 'UI_Multiply'}.shader"
            shader_props = parse_property_declarations(read_text(os.path.join(self.project, *shader_path.split("/"))))
            neutral_extras = {}
            for key, val in mat["saved_floats"].items():
                if key not in shader_props:
                    neutral_extras[key] = val
            for key, val in mat["saved_colors"].items():
                if key not in shader_props:
                    neutral_extras[key] = val
            entry = {
                "shader": shader_name_str,
                "material": rel,
                "material_name": mat["name"],
                "material_shader_guid": mat["shader_guid"],
                "shader_meta_guid": sh_guid,
                "stub_meta_guid": stub_guid,
                "shader_guid_matches_material": mat["shader_guid"] == sh_guid,
                "stub_guid_preserved": sh_guid == stub_guid,
                "m_Shader_fileID": mat["shader_fileID"],
                "saved_floats": mat["saved_floats"],
                "saved_colors": mat["saved_colors"],
                "ignored_saved_properties": neutral_extras,
                "material_sha256": sha256_bytes(mat["raw"].encode("utf-8")),
            }
            # neutral extra checks
            if shader_name_str == "UI/HeartSaturation":
                entry["saturation_default_in_material"] = mat["saved_floats"].get("_Saturation")
                entry["material_ok"] = (
                    entry["shader_guid_matches_material"] and entry["stub_guid_preserved"]
                    and mat["shader_fileID"] == "4800000"
                    and entry["saturation_default_in_material"] == "0"
                    and neutral_extras.get("_EnableExternalAlpha") == "0"
                    and neutral_extras.get("_RendererColor") == "{r: 1, g: 1, b: 1, a: 1}"
                )
            else:
                entry["material_ok"] = (
                    entry["shader_guid_matches_material"] and entry["stub_guid_preserved"]
                    and mat["shader_fileID"] == "4800000"
                    and mat["saved_colors"].get("_Color") == "{r: 1, g: 1, b: 1, a: 1}"
                    and neutral_extras.get("_EnableExternalAlpha") == "0"
                    and neutral_extras.get("_RendererColor") == "{r: 1, g: 1, b: 1, a: 1}"
                )
            ok = ok and entry["material_ok"]
            mat_details.append(entry)
            evidence[shader_name_str] = {"material": entry}
        # ---- usage enumeration (materials per shader, scene references per material) ----
        usage = {}
        for sh_name in ("UI/HeartSaturation", "UI/Multiply"):
            sh_guid = self.ui_info[sh_name]["shader_guid"]
            mats_using = sorted(rel for rel, m in self.materials.items() if m["shader_guid"] == sh_guid)
            refs_by_mat = {}
            for mrel in mats_using:
                mguid = self._find_meta_guid_by_rel(mrel)
                rpat = re.compile(r"guid: " + re.escape(mguid) + r"\b")
                hits = []
                for r, ds, fs in os.walk(os.path.join(self.project, "Assets")):
                    for f in fs:
                        if f.endswith((".unity", ".prefab", ".asset")):
                            p = os.path.join(r, f)
                            if rpat.search(read_text(p)):
                                hits.append(rel_posix(p, self.project))
                refs_by_mat[mrel] = sorted(hits)
            usage[sh_name] = {
                "materials_using_shader": mats_using,
                "references_to_material_in_yaml": refs_by_mat,
                "exactly_one_material": len(mats_using) == 1,
                "exactly_one_scene_reference": (len(refs_by_mat) == 1 and
                                                all(len(v) == 1 for v in refs_by_mat.values())),
            }
            ok = ok and usage[sh_name]["exactly_one_material"] and usage[sh_name]["exactly_one_scene_reference"]
        evidence["usage_enumeration"] = usage
        # ---- HeartSaturation scene/script evidence ----
        heart_mat_rel, heart_mat = self._material_by_name("HeartObedience_Mat")
        heart_mat_guid = self._find_meta_guid_by_rel(heart_mat_rel)
        rec_path = os.path.join(self.project, "Assets", "Scenes", "Reception.unity")
        rec_text = read_text(rec_path)
        rec_docs = split_unity_docs(rec_text)
        img_comp_id = None
        for fid, doc in rec_docs.items():
            if f"m_Material: {{fileID: 2100000, guid: {heart_mat_guid}, type: 2}}" in doc["body"]:
                img_comp_id = fid
                break
        heart_scene = {"scene": "Assets/Scenes/Reception.unity", "image_component": img_comp_id}
        heart_ok = img_comp_id is not None
        if img_comp_id:
            body = rec_docs[img_comp_id]["body"]
            go_id = (re.search(r"m_GameObject: \{fileID: (\d+)\}", body) or [None, None])[1]
            heart_scene["image_game_object"] = go_id
            heart_scene["image_game_object_name"] = go_name_from_doc(rec_docs[go_id]["body"]) if go_id in rec_docs else None
            heart_scene["image_color"] = doc_field(body, "m_Color")
            heart_scene["image_sprite"] = doc_field(body, "m_Sprite")
            sp_guid_m = re.search(r"guid: ([0-9a-f]{32})", heart_scene["image_sprite"] or "")
            sp_guid = sp_guid_m.group(1) if sp_guid_m else None
            heart_scene["image_sprite_guid"] = sp_guid
            heart_scene["image_sprite_asset"] = self.meta_guid_to_target.get(sp_guid) if sp_guid else None
            heart_scene["image_type"] = doc_field(body, "m_Type")
            heart_scene["image_fill_method"] = doc_field(body, "m_FillMethod")
            heart_scene["image_fill_amount"] = doc_field(body, "m_FillAmount")
            # parent chain: Transform/RectTransform docs map GO -> (transform fileID, father transform fileID)
            transforms = {}
            for tf_id, doc in rec_docs.items():
                if doc["class_id"] in ("4", "224"):
                    gm = re.search(r"(?m)^  m_GameObject: \{fileID: (\d+)\}\s*$", doc["body"])
                    fm = re.search(r"(?m)^  m_Father: \{fileID: (\d+)\}\s*$", doc["body"])
                    if gm and fm:
                        transforms[gm.group(1)] = (tf_id, fm.group(1))
            tfid_to_go = {tf: go for go, (tf, _) in transforms.items()}
            chain = []
            cur_go = go_id
            seen = set()
            while cur_go in transforms and cur_go not in seen:
                seen.add(cur_go)
                father_tf = transforms[cur_go][1]
                if father_tf == "0" or father_tf not in tfid_to_go:
                    break
                parent_found = tfid_to_go[father_tf]
                chain.append({"go": parent_found, "name": go_name_from_doc(rec_docs[parent_found]["body"])})
                cur_go = parent_found
            heart_scene["parent_chain"] = chain
            # StatusHeartsUI script + component
            sh_rel = next((rel for rel in self._all_cs_rels() if rel.endswith("/Reception/UI/StatusHeartsUI.cs")), None)
            sh_guid = self._find_meta_guid_by_rel(sh_rel) if sh_rel else None
            heart_scene["script"] = sh_rel
            heart_scene["script_guid"] = sh_guid
            comp_id = None
            if sh_guid:
                for fid, doc in rec_docs.items():
                    if f"guid: {sh_guid}, type: 3" in doc["body"] and doc["class_id"] == "114":
                        comp_id = fid
                        heart_scene["status_hearts_ui_component"] = fid
                        heart_scene["obedienceFillImage_field"] = doc_field(doc["body"], "obedienceFillImage")
                        break
            heart_scene["obedienceFillImage_points_to_image"] = (
                comp_id is not None and doc_field(rec_docs[comp_id]["body"], "obedienceFillImage") == f"{{fileID: {img_comp_id}}}"
            )
            if sh_rel:
                cs = lf(read_text(os.path.join(self.project, *sh_rel.split("/"))))
                heart_scene["script_sets_Saturation"] = 'material.SetFloat("_Saturation", num3);' in cs
                heart_scene["script_clamps_0_to_1"] = ("if (!(0f > num3))" in cs and "if (num3 > 1f)" in cs
                                                       and "num3 = 1f;" in cs and "num3 = 0f;" in cs)
                heart_scene["script_formula"] = "num3 = clamp((obedienceLevel - 1) / 29f, 0, 1)"
                heart_scene["script_has_formula"] = "(float)obj / 29f" in cs and "object obj = gameState.obedienceLevel - 1;" in cs
            heart_ok = (
                heart_ok and comp_id is not None
                and heart_scene["obedienceFillImage_points_to_image"]
                and heart_scene.get("script_sets_Saturation")
                and heart_scene.get("script_clamps_0_to_1")
                and heart_scene.get("script_has_formula")
                and heart_scene.get("image_game_object_name") == "Fill"
                and heart_scene.get("image_sprite_asset") == "Assets/Sprite/heart inside_Obd_0.asset"
            )
        heart_scene["ok"] = bool(heart_ok)
        ok = ok and heart_ok
        evidence["UI/HeartSaturation"]["scene_script_evidence"] = heart_scene
        # ---- Multiply scene/script evidence ----
        mul_mat_rel, mul_mat = self._material_by_name("MultiplyMaterial")
        mul_mat_guid = self._find_meta_guid_by_rel(mul_mat_rel)
        lobby_path = os.path.join(self.project, "Assets", "Scenes", "Lobby.unity")
        lobby_text = read_text(lobby_path)
        lobby_docs = split_unity_docs(lobby_text)
        mul_comp_id = None
        for fid, doc in lobby_docs.items():
            if doc["class_id"] == "114" and f"m_Material: {{fileID: 2100000, guid: {mul_mat_guid}, type: 2}}" in doc["body"]:
                mul_comp_id = fid
                break
        mul_scene = {"scene": "Assets/Scenes/Lobby.unity", "image_component": mul_comp_id}
        mul_ok = mul_comp_id is not None
        if mul_comp_id:
            body = lobby_docs[mul_comp_id]["body"]
            go_id = (re.search(r"m_GameObject: \{fileID: (\d+)\}", body) or [None, None])[1]
            mul_scene["image_game_object"] = go_id
            mul_scene["image_game_object_name"] = go_name_from_doc(lobby_docs[go_id]["body"]) if go_id in lobby_docs else None
            mul_scene["image_color"] = doc_field(body, "m_Color")
            mul_scene["image_sprite"] = doc_field(body, "m_Sprite")
            mul_scene["image_raycastTarget"] = doc_field(body, "m_RaycastTarget")
            # now find MapManager script and component whose `night` field references this GO
            mm_rel = next((rel for rel in self._all_cs_rels() if rel.endswith("/MapManager.cs")), None)
            mm_guid = self._find_meta_guid_by_rel(mm_rel) if mm_rel else None
            mul_scene["script"] = mm_rel
            mul_scene["script_guid"] = mm_guid
            mm_comp = None
            if mm_guid:
                for fid, doc in lobby_docs.items():
                    if doc["class_id"] == "114" and f"guid: {mm_guid}, type: 3" in doc["body"]:
                        mm_comp = fid
                        mul_scene["map_manager_component"] = fid
                        mul_scene["night_field"] = doc_field(doc["body"], "night")
                        break
            mul_scene["night_field_points_to_go"] = (
                mm_comp is not None and doc_field(lobby_docs[mm_comp]["body"], "night") == f"{{fileID: {go_id}}}"
            )
            if mm_rel:
                cs = lf(read_text(os.path.join(self.project, *mm_rel.split("/"))))
                mul_scene["script_activates_night_in_SetLobbyForClosed"] = (
                    "private void SetLobbyForClosed()" in cs and "night.SetActive(value: true);" in cs
                )
                mul_scene["script_EnterNightMode_calls_SetLobbyForClosed"] = (
                    "public void EnterNightMode()" in cs
                    and "SetLobbyForClosed();" in cs
                    and "fadeInOut.FadeThrough(onBlack);" in cs
                )
            mul_ok = (
                mul_scene["image_game_object_name"] == "night"
                and mul_scene["night_field_points_to_go"]
                and mul_scene.get("script_activates_night_in_SetLobbyForClosed")
                and mul_scene.get("script_EnterNightMode_calls_SetLobbyForClosed")
                and mul_scene["image_color"] == "{r: 0.58431375, g: 0.627451, b: 0.7490196, a: 1}"
                and mul_scene["image_sprite"] == "{fileID: 0}"
            )
        mul_scene["ok"] = bool(mul_ok)
        ok = ok and mul_ok
        evidence["UI/Multiply"]["scene_script_evidence"] = mul_scene
        # ---- shader naming usage search ----
        shader_find_hits = []
        for rel in self._all_cs_rels():
            p = os.path.join(self.project, *rel.split("/"))
            t = read_text(p)
            for needle in ("UI/HeartSaturation", "UI/Multiply", "HeartObedience_Mat", "MultiplyMaterial"):
                if needle in t:
                    shader_find_hits.append({"file": rel, "needle": needle})
        evidence["shader_name_lookup_hits_in_scripts"] = shader_find_hits
        evidence["reconstruction_caveats"] = {
            "original_shader_bodies_recovered": False,
            "basis": "DummyShaderTextExporter stub exports the Properties block only; original CG bodies were not in the AssetRipper export (AuxiliaryFiles contains only GameAssemblies).",
            "ui_heart_saturation_luma": "Rec.709 coefficients 0.2126/0.7152/0.0722 (convention; original coefficients not recoverable from export).",
            "ui_multiply_blend": "Blend DstColor Zero = dst * src; with night Image tint (0.5843,0.6275,0.7490,1) over white this yields exactly that tint (night darkening), matching MultiplyMaterial / UI/Multiply naming and MapManager night activation.",
            "no_script_shader_name_lookup": not shader_find_hits,
        }
        self.ui_evidence = evidence
        self.add("ui_shader_material_scene_script_evidence", ok, evidence)
        return ok

    def _all_cs_rels(self):
        out = []
        scripts_root = os.path.join(self.project, "Assets", "Scripts")
        for r, ds, fs in os.walk(scripts_root):
            for f in fs:
                if f.endswith(".cs"):
                    out.append(rel_posix(os.path.join(r, f), self.project))
        return out

    # -- run ---------------------------------------------------------------
    def run(self):
        if not self.check_baseline():
            return self.result()
        self.check_patched_assets()
        self.check_shader_mapping_and_guides()
        self.check_shader_names()
        self.check_graph_meta_contract()
        self.check_upstream_tmp()
        self.check_graph_properties_vs_stubs()
        self.check_srp_fileid_provenance()
        self.check_material_binding()
        self.check_material_semantic_diff()
        self.check_graph_material_properties()
        self.check_tree_diff()
        self.check_scene_prune()
        self.check_guid_provenance()
        self.check_manifest_consistency()
        self.check_includes_and_fallbacks()
        self.check_yaml_guid_refs()
        self.check_ui_shaders()
        self.check_ui_evidence()
        return self.result()

    def result(self):
        counts = collections.Counter(c["status"] for c in self.checks)
        fails = [c["id"] for c in self.checks if c["status"] == "FAIL"]
        warns = [c["id"] for c in self.checks if c["status"] == "WARN"]
        return {
            "tool": "verify_tam05_agent5.py",
            "schema": 1,
            "project": self.project,
            "pristine": self.pristine,
            "summary": {
                "checks": len(self.checks),
                "status_counts": dict(counts),
                "fails": fails,
                "warns": warns,
                "result": "PASS" if not fails else "FAIL",
            },
            "checks": self.checks,
        }


def print_report(result):
    print("=== independent tam05 verification (agent-5) ===")
    for c in result["checks"]:
        print("[%s] %s" % (c["status"], c["id"]))
        if c["status"] in ("FAIL", "WARN"):
            print("       " + json.dumps(c["details"], sort_keys=True)[:1500])
    s = result["summary"]
    print("SUMMARY: %s (%d checks: %s)" % (
        s["result"], s["checks"],
        ", ".join("%s=%d" % (k, v) for k, v in sorted(s["status_counts"].items()))))
    if s["fails"]:
        print("FAILS: " + ", ".join(s["fails"]))
    if s["warns"]:
        print("WARNS: " + ", ".join(s["warns"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Independent tam05 rendering asset verifier (agent-5)")
    ap.add_argument("--project", required=True, help="patched Unity project directory")
    ap.add_argument("--pristine", required=True, help="pristine prepared Unity project directory")
    ap.add_argument("--upstream-tgz", default=None, help="com.unity.textmeshpro-3.2.0-pre.15.tgz")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--manifest-dir", default=None,
                    help="owner asset dir containing tam05_manifest.json and overlay/ (optional)")
    ap.add_argument("--allow-graph-name-mismatch", action="store_true",
                    help="downgrade flattened TMP SRP graph filename mismatch to WARN")
    ap.add_argument("--allow-missing-upstream", action="store_true")
    args = ap.parse_args(argv)
    v = Verifier(args.project, args.pristine, args.upstream_tgz,
                 allow_graph_name_mismatch=args.allow_graph_name_mismatch,
                 allow_missing_upstream=args.allow_missing_upstream,
                 manifest_dir=args.manifest_dir)
    result = v.run()
    print_report(result)
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
        print("wrote " + args.json_out)
    return 0 if result["summary"]["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
