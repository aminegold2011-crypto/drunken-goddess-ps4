#!/usr/bin/env python3
"""Build shader_contract.json for the tam05 material audit.

The contract records, for every shader stub in the exported Taming Unity project,
the Properties and explicitly declared shader keywords of the matching verified
upstream shader source:

  * Unity 6000.0.85f1 BuiltInPackages: URP/Core/ShaderGraph 17.0.4 (.shader)
  * EsotericSoftware/spine-runtimes branch 4.2 (spine-unity shaders)
  * com.unity.textmeshpro 3.2.0-pre.15 (TMP classic shaders + TMP SRP shadergraphs)
  * UI/HeartSaturation + UI/Multiply: no upstream source; original stub Properties
    are used as-is (custom shaders reconstructed by the tam05 owner).

Only small derived metadata is written (property names/categories, keyword names,
source paths and SHA-256 hashes); no upstream shader body is copied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

SPINE_SOURCE_PATHS = {
    "Spine-Skeleton.shader": "spine-unity/Assets/Spine/Runtime/spine-unity/Shaders/Spine-Skeleton.shader",
    "Spine-Skeleton-PMA-Multiply.shader": "spine-unity/Assets/Spine/Runtime/spine-unity/Shaders/BlendModes/Spine-Skeleton-PMA-Multiply.shader",
    "Spine-SkeletonGraphic.shader": "spine-unity/Assets/Spine/Runtime/spine-unity/Shaders/SkeletonGraphic/Spine-SkeletonGraphic.shader",
    "Spine-SkeletonGraphic-Additive.shader": "spine-unity/Assets/Spine/Runtime/spine-unity/Shaders/SkeletonGraphic/Spine-SkeletonGraphic-Additive.shader",
    "Spine-SkeletonGraphic-Multiply.shader": "spine-unity/Assets/Spine/Runtime/spine-unity/Shaders/SkeletonGraphic/Spine-SkeletonGraphic-Multiply.shader",
    "Spine-SkeletonGraphic-Screen.shader": "spine-unity/Assets/Spine/Runtime/spine-unity/Shaders/SkeletonGraphic/Spine-SkeletonGraphic-Screen.shader",
}

CUSTOM_SHADERS = {"UI/HeartSaturation", "UI/Multiply"}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        return fh.read()


def parse_shader_name(text: str):
    m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
    return m.group(1) if m else None


def parse_properties_block(text: str) -> dict:
    """Return {property_name: raw_type_string} from a ShaderLab Properties block."""
    pm = re.search(r"\bProperties\s*\{", text)
    props = {}
    if not pm:
        return props
    i = pm.end()
    depth = 1
    start = i
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    block = text[start : i - 1]
    pat = re.compile(
        r'^(?:\[[^\]]*\]\s*)*([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*"([^"]*)"\s*,\s*(.*)\)\s*='
    )
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("//"):
            continue
        m = pat.match(line)
        if m:
            props[m.group(1)] = m.group(3).strip()
    return props


def shader_type_category(type_str: str) -> str:
    t = type_str.strip()
    if t in ("2D", "3D", "Cube", "2DArray", "3DArray"):
        return "tex"
    if t == "Color":
        return "color"
    if t == "Vector":
        return "vector"
    if t in ("Float", "Int", "Integer") or t.startswith("Range"):
        return "float"
    return "other"


GRAPH_PROP_CATEGORY = {
    "Texture2DShaderProperty": "tex",
    "Texture2DArrayShaderProperty": "tex",
    "Texture3DShaderProperty": "tex",
    "CubemapShaderProperty": "tex",
    "ColorShaderProperty": "color",
    "Vector2ShaderProperty": "vector",
    "Vector3ShaderProperty": "vector",
    "Vector4ShaderProperty": "vector",
    "Vector1ShaderProperty": "float",
    "BooleanShaderProperty": "float",
}


def parse_declared_keywords(text: str) -> list:
    """Explicit keywords from #pragma multi_compile / shader_feature directives.

    '_' and '__' are variant placeholders, not keywords. Built-in shortcuts
    (instancing/fog) are mapped to the keywords Unity defines for them.
    """
    kws = set()
    for m in re.finditer(
        r"^[ \t]*#pragma[ \t]+(multi_compile|shader_feature)(?:_local)?(?:_vertex|_fragment)?[ \t]+([^\r\n]+)",
        text,
        re.M,
    ):
        rest = m.group(2).split("//")[0]
        for tok in rest.split():
            if tok in ("_", "__"):
                continue
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok):
                kws.add(tok)
    if re.search(r"^[ \t]*#pragma[ \t]+multi_compile_instancing\b", text, re.M):
        kws.add("INSTANCING_ON")
    if re.search(r"^[ \t]*#pragma[ \t]+multi_compile_fog\b", text, re.M):
        kws.update(("FOG_EXP", "FOG_EXP2", "FOG_LINEAR"))
    return sorted(kws)


def split_multi_json(text: str) -> list:
    """TMP SRP .shadergraph files are concatenated JSON objects."""
    objs = []
    i = 0
    n = len(text)
    while i < n:
        while i < n and text[i] != "{":
            i += 1
        if i >= n:
            break
        start = i
        depth = 0
        in_str = False
        esc = False
        while i < n:
            c = text[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            else:
                if c == '"':
                    in_str = True
                elif c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        i += 1
                        break
            i += 1
        objs.append(json.loads(text[start:i]))
    return objs


def parse_shadergraph(text: str) -> dict:
    objs = split_multi_json(text)
    gd = next(o for o in objs if o.get("m_Type") == "UnityEditor.ShaderGraph.GraphData")
    props = {}
    keywords = set()
    for o in objs:
        ty = o.get("m_Type", "")
        if ty.startswith("UnityEditor.ShaderGraph.Internal.") and ty.endswith("ShaderProperty"):
            name = o.get("m_OverrideReferenceName") or o.get("m_DefaultReferenceName")
            if not name:
                continue
            short = ty.rsplit(".", 1)[-1]
            props[name] = {
                "type": short,
                "category": GRAPH_PROP_CATEGORY.get(short, "other"),
            }
        if "Keyword" in ty:
            ref = o.get("m_OverrideReferenceName") or o.get("m_DefaultReferenceName")
            if ref:
                keywords.add(ref)
    # Only blackboard keywords count as shader keywords. Boolean properties are
    # regular float properties in these TMP graphs and are not keywords.
    return {"props": props, "keywords": sorted(keywords), "graph": gd}


def load_tmp_sources(tmp_dir: str) -> dict:
    sources = {}
    for entry in sorted(os.listdir(tmp_dir)):
        d = os.path.join(tmp_dir, entry)
        pn = os.path.join(d, "pathname")
        asset = os.path.join(d, "asset")
        if not (os.path.isfile(pn) and os.path.isfile(asset)):
            continue
        rel = read_text(pn).strip().replace("\\", "/")
        if rel.endswith(".shader"):
            text = read_text(asset)
            name = parse_shader_name(text)
            if not name:
                continue
            sources[name] = {
                "kind": "tmp",
                "source_id": "com.unity.textmeshpro@3.2.0-pre.15/" + rel,
                "source_sha256": sha256_file(asset),
                "declared_keywords": parse_declared_keywords(text),
                "properties": {
                    k: {"type": v, "category": shader_type_category(v)}
                    for k, v in parse_properties_block(text).items()
                },
            }
        elif rel.endswith(".shadergraph"):
            parsed = parse_shadergraph(read_text(asset))
            gd = parsed["graph"]
            name = gd.get("m_Path", "").rstrip("/") + "/" + os.path.basename(rel)[: -len(".shadergraph")]
            sources[name] = {
                "kind": "tmp_srp",
                "source_id": "com.unity.textmeshpro@3.2.0-pre.15/" + rel,
                "source_sha256": sha256_file(asset),
                "declared_keywords": parsed["keywords"],
                "properties": parsed["props"],
                "graph_keyword_count": len(gd.get("m_Keywords", [])),
            }
    return sources


def load_dir_sources(directory: str, kind: str, source_id_prefix: str, name_map=None) -> dict:
    sources = {}
    for fname in sorted(os.listdir(directory)):
        if not fname.endswith(".shader"):
            continue
        path = os.path.join(directory, fname)
        text = read_text(path)
        name = parse_shader_name(text)
        if not name:
            continue
        source_id = source_id_prefix + (name_map[fname] if name_map else fname)
        sources[name] = {
            "kind": kind,
            "source_id": source_id,
            "source_sha256": sha256_file(path),
            "declared_keywords": parse_declared_keywords(text),
            "properties": {
                k: {"type": v, "category": shader_type_category(v)}
                for k, v in parse_properties_block(text).items()
            },
            "_filename": fname,
        }
    return sources


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True, help="UnityProject root containing Assets/Shader")
    ap.add_argument("--urp-dir", required=True, help="dir of 40 extracted Unity 6000.0.85f1 URP/Core/ShaderGraph .shader files")
    ap.add_argument("--urp-map", required=True, help="TSV: stub filename<TAB>package-relative source path")
    ap.add_argument("--spine-dir", required=True, help="dir of 6 Spine 4.2 spine-unity .shader files")
    ap.add_argument("--tmp-dir", required=True, help="extracted TMP 3.2.0-pre.15 cache dir (guid/{pathname,asset})")
    ap.add_argument("--out", required=True, help="output shader_contract.json")
    args = ap.parse_args()

    urp_map = {}
    with open(args.urp_map, "r", encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 2:
                urp_map[parts[0]] = parts[1].replace("\\", "/")

    tmp = load_tmp_sources(args.tmp_dir)
    spine = load_dir_sources(
        args.spine_dir,
        "spine",
        "spine-runtimes-4.2/",
        {v.split("/")[-1]: v for v in SPINE_SOURCE_PATHS.values()},
    )
    urp = load_dir_sources(args.urp_dir, "unity_urp", "unity-6000.0.85f1/BuiltInPackages/", urp_map)

    shader_dir = os.path.join(args.project, "Assets", "Shader")
    if not os.path.isdir(shader_dir):
        print(f"ERROR: missing shader dir: {shader_dir}", file=sys.stderr)
        return 2

    contract = {}
    for fname in sorted(os.listdir(shader_dir)):
        if not fname.endswith(".shader"):
            continue
        path = os.path.join(shader_dir, fname)
        text = read_text(path)
        name = parse_shader_name(text)
        if not name:
            print(f"ERROR: cannot parse shader name in {fname}", file=sys.stderr)
            return 2
        stub_props_raw = parse_properties_block(text)
        stub_props = {
            k: {"type": v, "category": shader_type_category(v)}
            for k, v in stub_props_raw.items()
        }
        ref = tmp.get(name) or spine.get(name) or urp.get(name)
        if ref is None:
            if name not in CUSTOM_SHADERS:
                print(f"ERROR: no upstream reference found for shader {name!r} ({fname})", file=sys.stderr)
                return 2
            category = "custom"
            props = stub_props
            declared_keywords = parse_declared_keywords(text)
            source_id = "custom:original-stub-properties-only"
            source_sha256 = None
            stub_only = []
            ref_only = []
        else:
            category = ref["kind"]
            ref_props = ref["properties"]
            # The original stub Properties are authoritative for anything the
            # exporter recorded; upstream properties are authoritative for the
            # real shader contract. They match exactly for all classic shaders;
            # only TMP URP Lit has 5 extra generated/global stub properties.
            props = dict(ref_props)
            for k, v in stub_props.items():
                if k not in props:
                    props[k] = v
            declared_keywords = ref["declared_keywords"]
            source_id = ref["source_id"]
            source_sha256 = ref["source_sha256"]
            stub_only = sorted(set(stub_props) - set(ref_props))
            ref_only = sorted(set(ref_props) - set(stub_props))
        entry = {
            "stub_file": "Assets/Shader/" + fname,
            "category": category,
            "source_id": source_id,
            "source_sha256": source_sha256,
            "declared_keywords": declared_keywords,
            "properties": {k: props[k] for k in sorted(props)},
            "stub_property_count": len(stub_props),
            "contract_property_count": len(props),
            "stub_only_properties": stub_only,
            "reference_only_properties": ref_only,
        }
        if ref is not None and "graph_keyword_count" in ref:
            entry["graph_keyword_count"] = ref["graph_keyword_count"]
        contract[name] = entry

    out = {
        "schema": "agent41-tam05-shader-contract/1",
        "purpose": "Material keyword validity + saved-property audit contract for tam05",
        "project_baseline": {
            "unity": "6000.0.85f1 (ee7790f1426a)",
            "unity_builtin_packages": {
                "com.unity.render-pipelines.universal": "17.0.4",
                "com.unity.render-pipelines.core": "17.0.4",
                "com.unity.shadergraph": "17.0.4",
            },
            "spine_runtime": "EsotericSoftware/spine-runtimes branch 4.2 commit 0cc0803ea7003a51a1939b87262c8bedb4986494",
            "textmeshpro": "com.unity.textmeshpro 3.2.0-pre.15 (tmp-3.2.0-pre.15.tgz sha256 31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940)",
        },
        "notes": [
            "declared_keywords = explicit #pragma multi_compile / shader_feature keywords (+ instancing/fog shortcuts).",
            "TMP SRP .shadergraph graphs declare zero keywords; their Boolean properties are float properties, not keywords.",
            "Lifetime keywords such as _USE8NEIGHBOURHOOD_ON in Spine Property MaterialToggle attributes are not #pragma keywords and are therefore invalid for materials.",
            "Properties for TMP URP Lit are the union of graph properties (35) and the 5 generated/global properties present in the original stub.",
        ],
        "shaders": {k: contract[k] for k in sorted(contract)},
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=2, sort_keys=False)
        fh.write("\n")
    print(f"Wrote {args.out}: {len(contract)} shaders")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
