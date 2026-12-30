#!/usr/bin/env python3
"""Independent tam05 shader overlay + iOS/Metal compile-prerequisite audit.

Read-only against a UnityProject tree. Emitted JSON is the evidence; this tool
never edits Unity assets. Scope:
  * verify 59-shader overlay against a pristine baseline (GUID preservation,
    stub replacement, ShaderLab / ShaderGraph structural checks, upstream
    provenance, material->shader links, fallback/include closure);
  * audit iOS/Metal shader compile prerequisites (UPM packages, include files,
    pragma renderer/stage exclusions, GraphicsSettings pipeline chain).

Usage:
  python tam05_shader_audit.py overlay --baseline PRISTINE --candidate CANDIDATE \
      --ref REF_DIR [--require-material-fix] --json OUT.json
  python tam05_shader_audit.py prereq --project PROJECT --ref REF_DIR --json OUT.json

Exit codes:
  0 = requested checks passed
  2 = overlay structure passed but compile prerequisites have blockers
  1 = structural / audit failures
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
UPSTREAM_MANIFEST = SCRIPT_DIR / "upstream_reference_manifest.json"

# Unity built-in CGIncludes shipped with the editor (not project assets).
BUILTIN_CGINCLUDES = {
    "UnityCG.cginc", "UnityUI.cginc", "UnityShaderVariables.cginc",
    "HLSLSupport.cginc", "UnityPBSLighting.cginc", "UnityLightingCommon.cginc",
    "UnityStandardBRDF.cginc", "UnityStandardCore.cginc", "UnityStandardInput.cginc",
    "UnityStandardConfig.cginc", "UnityImageBasedLighting.cginc", "UnityInstancing.cginc",
    "UnityGlobalIllumination.cginc", "UnityStandardMeta.cginc", "AutoLight.cginc",
    "Lighting.cginc", "Tessellation.cginc", "UnityDeferredLibrary.cginc",
    "UnityGBuffer.cginc", "UnityShadowLibrary.cginc", "UnityStandardUtils.cginc",
    "UnityStandardCoreForward.cginc", "UnityStandardCoreForwardSimple.cginc",
    "UnityStandardCoreSimple.cginc", "UnityStandardParticleInstancing.cginc",
    "UnityStandardParticles.cginc", "UnityGC.cginc", "UnityDeprecated.cginc",
}

SHADERGRAPH_IMPORTER_GUID = "625f186215c104763be7675aa2d941aa"
# AssetRipper's DummyShaderTextExporter stub emits a standalone `//DummyShaderTextExporter`
# marker line.  Match only that marker line (not prose comments that mention the
# exporter name) so reconstructed shaders whose header comments reference the stub
# exporter are not misclassified as stubs.
DUMMY_STUB_MARKER_RE = re.compile(r"(?m)^\s*//\s*DummyShaderTextExporter\b")
BUILTIN_FALLBACK_NAMES = {
    "Hidden/Universal Render Pipeline/FallbackError",
    "Hidden/Core/FallbackError",
    "Hidden/InternalErrorShader",
    "TextMeshPro/Mobile/Distance Field",
    "UI/Default",
    "UI/DefaultETC1",
    "Sprites/Default",
    "Standard",
    "Diffuse",
}
DEFAULT_TMP_NAME_RE = re.compile(r"^TextMeshPro/")
SRP_GRAPH_NAMES = {
    "TextMeshPro/SRP/TMP_SDF-HDRP LIT": "TMP_SDF-HDRP LIT.shadergraph",
    "TextMeshPro/SRP/TMP_SDF-HDRP UNLIT": "TMP_SDF-HDRP UNLIT.shadergraph",
    "TextMeshPro/SRP/TMP_SDF-URP Lit": "TMP_SDF-URP Lit.shadergraph",
}
TMP_GAP_LINE = "LiberationSans SDF - Metalic Green.mat"
LOCAL_INCLUDE_HINTS = (
    (re.compile(r"^TMPro(_|\b)|^SDFFunctions\.hlsl$"),
     "TMP 3.2.0-pre.15 essentials: Assets/TextMesh Pro/Shaders (ref/ess32)"),
    (re.compile(r"(^|/)CGIncludes/Spine-"),
     "Spine 4.2 spine-unity Shaders (ref/spine is shaders only; CGIncludes from upstream 4.2)"),
    (re.compile(r"SubpixelMorphologicalAntialiasingBridge\.hlsl$"),
     "URP package Shaders/PostProcessing/SubpixelMorphologicalAntialiasingBridge.hlsl"),
)
PACKAGE_HINTS = {
    "com.unity.render-pipelines.universal": "URP 17.0.4 (Unity 6000.0.85f1). Required by URP ShaderLibrary includes and URP 2D renderer assets.",
    "com.unity.render-pipelines.core": "Core RP 17.0.4. Required by Packages/com.unity.render-pipelines.core includes (URP/Spine/ShaderGraph).",
    "com.unity.shadergraph": "ShaderGraph 17.0.4. Required to import the 3 TMP SRP .shadergraph assets and Hidden/Shader Graph fallback source.",
    "com.unity.render-pipelines.high-definition": "HDRP: required only if the 2 TMP HDRP .shadergraph assets are imported as ShaderGraph (HDTarget).",
    "com.unity.textmeshpro": "Optional TMP package source; runtime DLL is already embedded in Assets/Plugins/Unity.TextMeshPro.dll.",
}


# --------------------------------------------------------------------------
# basic helpers
# --------------------------------------------------------------------------
def has_dummy_stub_marker(text: str) -> bool:
    return bool(DUMMY_STUB_MARKER_RE.search(text))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def norm_rel(rel: str) -> str:
    return rel.replace("\\", "/").lstrip("./")


def walk_files(root: Path, rel: str = "Assets"):
    base = root / rel
    if not base.exists():
        return
    for dp, dns, fns in os.walk(base):
        dns.sort()
        for fn in sorted(fns):
            yield norm_rel(os.path.relpath(os.path.join(dp, fn), root))


def parse_meta_guid(path: Path):
    try:
        head = read_text(path)[:4096]
    except OSError:
        return None
    m = re.search(r"^guid:\s*([0-9a-f]{32})\s*$", head, re.M)
    return m.group(1) if m else None


def meta_importer(path: Path):
    try:
        head = read_text(path)[:4096]
    except OSError:
        return ""
    m = re.search(r"^([A-Za-z]+Importer):", head, re.M)
    return m.group(1) if m else ""


def build_meta_index(project: Path):
    """Return guid->asset_rel, asset_rel->guid, asset_rel->importer, and orphan metas."""
    guid_to_rel, rel_to_guid, rel_to_importer, orphan_metas, dup_guids = {}, {}, {}, [], []
    for rel in walk_files(project, "Assets"):
        if not rel.endswith(".meta"):
            continue
        meta_path = project / rel
        asset_rel = rel[:-5]
        guid = parse_meta_guid(meta_path)
        if not (project / asset_rel).exists():
            orphan_metas.append(rel)
        if not guid:
            continue
        if guid in guid_to_rel:
            dup_guids.append({"guid": guid, "first": guid_to_rel[guid], "second": asset_rel})
            continue
        guid_to_rel[guid] = asset_rel
        rel_to_guid[asset_rel] = guid
        rel_to_importer[asset_rel] = meta_importer(meta_path)
    return {
        "guid_to_rel": guid_to_rel,
        "rel_to_guid": rel_to_guid,
        "rel_to_importer": rel_to_importer,
        "orphan_metas": orphan_metas,
        "dup_guids": dup_guids,
    }


def read_manifest(project: Path):
    p = project / "Packages" / "manifest.json"
    if not p.exists():
        return {}, {"manifest_exists": False, "dependencies": {}, "embedded_packages": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        return {}, {"manifest_exists": True, "parse_error": str(exc), "dependencies": {}, "embedded_packages": []}
    deps = data.get("dependencies", {}) if isinstance(data, dict) else {}
    embedded = []
    pkg_dir = project / "Packages"
    if pkg_dir.is_dir():
        for child in sorted(pkg_dir.iterdir()):
            if child.is_dir() and child.name not in ("", None):
                embedded.append(child.name)
    return data, {
        "manifest_exists": True,
        "dependencies": deps,
        "embedded_packages": embedded,
        "lock_exists": (project / "Packages" / "packages-lock.json").exists(),
    }


# --------------------------------------------------------------------------
# ShaderLab / ShaderGraph parsing
# --------------------------------------------------------------------------
def strip_shader_comments_and_strings(text: str, keep_strings: bool = False):
    out = []
    i, n = 0, len(text)
    state = "code"
    while i < n:
        c = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if state == "code":
            if c == "/" and nxt == "/":
                state = "line"
                out.append("  ")
                i += 2
                continue
            if c == "/" and nxt == "*":
                state = "block"
                out.append("  ")
                i += 2
                continue
            if c == '"':
                state = "string"
                out.append('"' if keep_strings else " ")
                i += 1
                continue
            out.append(c)
            i += 1
        elif state == "line":
            if c == "\n":
                state = "code"
                out.append("\n")
            else:
                out.append(" ")
            i += 1
        elif state == "block":
            if c == "*" and nxt == "/":
                state = "code"
                out.append("  ")
                i += 2
                continue
            out.append("\n" if c == "\n" else " ")
            i += 1
        else:  # string
            if c == "\\":
                out.append(" " if not keep_strings else c)
                if i + 1 < n:
                    out.append("\n" if text[i + 1] == "\n" else (" " if not keep_strings else text[i + 1]))
                i += 2
                continue
            if c == '"':
                state = "code"
                out.append('"' if keep_strings else " ")
                i += 1
                continue
            if not keep_strings:
                out.append("\n" if c == "\n" else " ")
            else:
                out.append(c)
            i += 1
    return "".join(out)


# Preprocessor guards that are never active for the iOS/Metal target.  Used to
# separate real unresolved includes from platform-specific or optional-feature
# includes inside false #if branches (e.g. Common.hlsl SHADER_API_PS5 branch).
NON_IOS_PLATFORM_MACROS = {
    "SHADER_API_GAMECORE", "SHADER_API_XBOXONE", "SHADER_API_PS4", "SHADER_API_PS5",
    "SHADER_API_PSSL", "SHADER_API_SWITCH", "SHADER_API_SWITCH2",
    "SHADER_API_D3D11", "SHADER_API_D3D12", "SHADER_API_D3D11_9X",
    "SHADER_API_VULKAN", "SHADER_API_GLCORE", "SHADER_API_GLES3", "SHADER_API_GLES",
    "SHADER_API_WEBGPU", "UNITY_COMPILER_DXC",
}
OPTIONAL_FEATURE_MACROS = {"HAVE_VFX_MODIFICATION", "ENABLE_VFXGRAPH"}
INACTIVE_IOS_METAL_MACROS = NON_IOS_PLATFORM_MACROS | OPTIONAL_FEATURE_MACROS


def _positive_inactive_macro(term: str):
    t = term.strip()
    while t.startswith("(") and t.endswith(")"):
        depth, ok = 0, True
        for i, ch in enumerate(t):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and i != len(t) - 1:
                    ok = False
                    break
        if not ok:
            break
        t = t[1:-1].strip()
    if not t or t.startswith("!"):
        return None
    m = re.fullmatch(r"defined\s*\(?\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)?", t)
    if m:
        name = m.group(1)
    elif re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", t):
        name = t
    else:
        return None
    return name if name in INACTIVE_IOS_METAL_MACROS else None


def _condition_inactive_reason(kind: str, expr: str):
    if kind == "ifdef":
        name = expr.strip()
        if name in INACTIVE_IOS_METAL_MACROS:
            return f"#ifdef {name} is not active for iOS/Metal target"
        return None
    if kind == "ifndef":
        return None
    e = re.sub(r"\s+", "", expr)
    if not e:
        return None
    # top-level split on || then &&
    if "||" in e:
        terms = [t for t in e.split("||") if t]
        inactive = [_positive_inactive_macro(t) for t in terms]
        if terms and all(inactive):
            return f"condition false on iOS/Metal: {expr.strip()}"
        return None
    if "&&" in e:
        terms = [t for t in e.split("&&") if t]
        for t in terms:
            if _positive_inactive_macro(t):
                return f"condition false on iOS/Metal: {expr.strip()}"
        return None
    if _positive_inactive_macro(e):
        return f"condition false on iOS/Metal: {expr.strip()}"
    return None


def scan_include_directives(text: str):
    """Comment-aware #include scan tracking #if/#ifdef guard state for iOS/Metal.

    Returns [{path, delim, line, guards, inactive_for_ios_metal, inactive_reason}].
    Includes inside /* */ comments or // lines are ignored.
    """
    clean = strip_shader_comments_and_strings(text, keep_strings=True)
    stack = []
    out = []
    for line_no, line in enumerate(clean.split("\n"), 1):
        s = line.strip()
        m_if = re.match(r"^#\s*(if|ifdef|ifndef)\b(.*)$", s)
        if m_if:
            kind, expr = m_if.group(1), m_if.group(2).strip()
            stack.append({"kind": kind, "expr": expr,
                          "reason": _condition_inactive_reason(kind, expr)})
            continue
        m_elif = re.match(r"^#\s*elif\b(.*)$", s)
        if m_elif:
            expr = m_elif.group(1).strip()
            if stack:
                stack[-1] = {"kind": "if", "expr": expr,
                             "reason": _condition_inactive_reason("if", expr)}
            continue
        if re.match(r"^#\s*else\b", s):
            if stack:
                # conservative: #else branch is treated as active
                stack[-1] = {"kind": "else", "expr": "#else", "reason": None}
            continue
        if re.match(r"^#\s*endif\b", s):
            if stack:
                stack.pop()
            continue
        m_inc = re.match(r'^#\s*include(?:_with_pragmas)?\s+([<"])([^">]+)[>"]', s)
        if m_inc:
            guards = [g["expr"] for g in stack]
            reason = next((g["reason"] for g in stack if g.get("reason")), None)
            out.append({
                "path": m_inc.group(2),
                "delim": m_inc.group(1),
                "line": line_no,
                "guards": guards,
                "inactive_for_ios_metal": bool(reason),
                "inactive_reason": reason,
            })
    return out


def find_block(text: str, keyword: str, start: int = 0):
    """Return (open_idx, close_idx) of first `keyword ... { ... }` block."""
    m = re.search(r"\b" + re.escape(keyword) + r"\b\s*\{", text[start:])
    if not m:
        return None
    open_idx = start + m.end() - 1
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return open_idx, i
    return None


def parse_multijson(text: str):
    """Unity ShaderGraph files are concatenated JSON objects (not an array)."""
    objs, errors = [], []
    i, n = 0, len(text)
    while i < n:
        while i < n and text[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        if text[i] != "{":
            errors.append(f"unexpected char {text[i]!r} at offset {i}")
            break
        depth, j, in_str, esc = 0, i, False, False
        while j < n:
            ch = text[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
            j += 1
        if depth != 0:
            errors.append(f"unbalanced object starting at offset {i}")
            break
        raw = text[i:j + 1]
        try:
            objs.append(json.loads(raw))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"json error at offset {i}: {exc}")
            break
        i = j + 1
    return objs, errors


def parse_graph(text: str):
    objs, errors = parse_multijson(text)
    types = set()
    graph_path = None
    for o in objs:
        if isinstance(o, dict) and isinstance(o.get("m_Type"), str):
            types.add(o["m_Type"])
            # GraphData carries the ShaderGraph "path" (shader-name prefix).
            if o["m_Type"].endswith("ShaderGraph.GraphData") and isinstance(o.get("m_Path"), str):
                graph_path = o["m_Path"]
    targets = sorted(t for t in types if "Target" in t or "SubTarget" in t)
    pkgs = {"com.unity.shadergraph"}
    if any(t.startswith("UnityEditor.Rendering.Universal.") for t in types):
        pkgs.add("com.unity.render-pipelines.universal")
    if any(t.startswith("UnityEditor.Rendering.HighDefinition.") for t in types):
        pkgs.add("com.unity.render-pipelines.high-definition")
    return {
        "valid": bool(objs) and not errors,
        "object_count": len(objs),
        "errors": errors,
        "has_graph_data": any(t.endswith("ShaderGraph.GraphData") for t in types),
        "graph_path": graph_path,
        "targets": targets,
        "types_sample": sorted(types)[:30],
        "packages_required": sorted(pkgs),
    }


def parse_shader_text(text: str, relpath: str, guid: str | None = None):
    raw = text.encode("utf-8", errors="replace")
    first = text.lstrip()[:2]
    stripped = strip_shader_comments_and_strings(text)
    shader_names = re.findall(r'^\s*Shader\s+"([^"]+)"', text, re.M)
    stub_marker = has_dummy_stub_marker(text)
    looks_json = first.startswith("{") or '"m_SGVersion"' in text[:2000]
    ext = Path(relpath).suffix.lower()
    includes = scan_include_directives(text)
    fallbacks = re.findall(r'^\s*Fallback\s+"([^"]+)"', text, re.M)
    fallback_off = bool(re.search(r'^\s*Fallback\s+Off\b', text, re.M))
    usepasses = re.findall(r'^\s*UsePass\s+"([^"]+)"', text, re.M)
    pragmas = []
    for line_no, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\s*#pragma\s+(.+?)\s*$", line)
        if m:
            pragmas.append({"line": line_no, "text": m.group(1)})
    props = []
    block = find_block(stripped, "Properties")
    if block:
        original_block = text[block[0] + 1:block[1]]
        # drop // comments in original block before property-name scan
        block_no_comments = re.sub(r"//[^\n]*", "", original_block)
        for m in re.finditer(
                r"(?m)^\s*(?:\[[^\]\r\n]*\]\s*)*([A-Za-z_][A-Za-z0-9_]*)\s*\(",
                block_no_comments):
            props.append(m.group(1))
    balance = 0
    min_balance = 0
    for ch in stripped:
        if ch == "{":
            balance += 1
        elif ch == "}":
            balance -= 1
            min_balance = min(min_balance, balance)
    entry = {
        "relpath": relpath,
        "guid": guid,
        "sha256": sha256_bytes(raw),
        "size": len(raw),
        "bom": text.startswith("\ufeff"),
        "ext": ext,
        "stub": stub_marker,
        "dummy_marker_count": len(DUMMY_STUB_MARKER_RE.findall(text)),
        "looks_like_json": looks_json,
        "format": ("shadergraph" if ext == ".shadergraph" and looks_json else
                   "shadergraph_non_json" if ext == ".shadergraph" else
                   "shaderlab_json_masquerade" if looks_json else
                   "stub" if stub_marker else "shaderlab"),
        "shader_name": shader_names[0] if shader_names else None,
        "shader_names_all": shader_names,
        "includes": includes,
        "fallbacks": fallbacks,
        "fallback_off": fallback_off,
        "usepasses": usepasses,
        "pragmas": pragmas,
        "properties": props,
        "brace_balance": balance,
        "min_brace_balance": min_balance,
        "subshader_count": len(re.findall(r"\bSubShader\b", stripped)),
        "pass_count": len(re.findall(r"\bPass\b\s*\{", stripped)),
        "program_blocks": len(re.findall(
            r"\b(?:CGPROGRAM|HLSLPROGRAM|CGINCLUDE|HLSLINCLUDE|SurfaceShader)\b", stripped)),
        "category_count": len(re.findall(r"\bCategory\b\s*\{", stripped)),
    }
    if ext == ".shadergraph" or looks_json:
        if ext == ".shadergraph" or looks_json:
            entry["graph"] = parse_graph(text)
    return entry


def pragma_summary(entries):
    target_counts, renderer_lines, stage_lines, require_lines = Counter(), [], [], []
    for e in entries:
        for p in e.get("pragmas", []):
            txt = p["text"].strip()
            parts = txt.split()
            if not parts:
                continue
            head = parts[0]
            eid = f"{e['relpath']}:{p['line']}"
            if head == "target" and len(parts) > 1:
                target_counts[parts[1]] += 1
            if head in ("only_renderers", "exclude_renderers"):
                renderer_lines.append({"entry": eid, "pragma": txt})
            if head in ("geometry", "hull", "domain", "tessellate", "tessellation"):
                stage_lines.append({"entry": eid, "pragma": txt})
            if head == "require" and len(parts) > 1:
                require_lines.append({"entry": eid, "pragma": txt})
    metal_problems = []
    for r in renderer_lines:
        toks = r["pragma"].split()[1:]
        head = r["pragma"].split()[0]
        if head == "exclude_renderers" and "metal" in toks:
            metal_problems.append({"entry": r["entry"], "pragma": r["pragma"], "reason": "metal excluded"})
        if head == "only_renderers" and "metal" not in toks:
            metal_problems.append({"entry": r["entry"], "pragma": r["pragma"], "reason": "metal not in only_renderers"})
    return {
        "target_counts": dict(sorted(target_counts.items())),
        "renderer_pragmas": renderer_lines,
        "stage_pragmas": stage_lines,
        "require_pragmas": require_lines,
        "metal_problems": metal_problems,
    }


def include_hint(inc: str):
    for rx, hint in LOCAL_INCLUDE_HINTS:
        if rx.search(inc):
            return hint
    return ""


# --------------------------------------------------------------------------
# include closure
# --------------------------------------------------------------------------
def scan_include_files(project: Path):
    out = {}
    for rel in walk_files(project, "Assets"):
        ext = Path(rel).suffix.lower()
        if ext in (".cginc", ".hlsl", ".glslinc", ".h"):
            try:
                text = read_text(project / rel)
            except OSError:
                continue
            out[rel] = {"text": text, "sha256": sha256_file(project / rel), "size": (project / rel).stat().st_size}
    return out


def load_manifest_deps(project: Path):
    _, info = read_manifest(project)
    deps = info.get("dependencies", {}) or {}
    embedded = set(info.get("embedded_packages", []))
    return deps, embedded, info


def resolve_include_closure(project: Path, seed_relpaths, include_files=None, manifest_deps=None,
                            embedded_packages=None):
    """Resolve includes recursively from seed .shader files plus local include files.

    Returns per-root closure and aggregate unresolved/package data.
    """
    if include_files is None:
        include_files = scan_include_files(project)
    if manifest_deps is None:
        manifest_deps, embedded_packages, _ = load_manifest_deps(project)
    embedded_packages = embedded_packages or set()

    def resolve_one(inc: str, including_rel: str):
        inc = inc.replace("\\", "/").strip()
        rec = {"include": inc, "from": including_rel}
        if inc.startswith("Packages/"):
            parts = inc.split("/")
            pkg = parts[1] if len(parts) > 1 else "?"
            embedded = pkg in embedded_packages or (project / "Packages" / pkg).is_dir()
            declared = pkg in manifest_deps
            norm = posixpath.normpath(inc)
            local_file = (project / norm).is_file() and not norm.startswith("../")
            if local_file:
                resolved, via, reason = True, "embedded_file", None
            elif embedded:
                resolved, via, reason = False, None, "embedded package directory exists but include file is missing"
            elif declared:
                resolved, via, reason = True, "manifest_unverified_file", None
            else:
                resolved, via, reason = False, None, None
            rec.update({
                "kind": "package",
                "package": pkg,
                "declared_in_manifest": declared,
                "manifest_version": manifest_deps.get(pkg),
                "embedded_dir": embedded,
                "package_file_present": local_file,
                "resolved_path": norm if local_file else None,
                "resolved": resolved,
                "resolved_via": via,
                "hint": PACKAGE_HINTS.get(pkg, ""),
            })
            if reason:
                rec["reason"] = reason
            return rec
        if inc in BUILTIN_CGINCLUDES:
            rec.update({"kind": "builtin", "resolved": True})
            return rec
        attempts = []
        if inc.startswith("Assets/"):
            attempts.append(posixpath.normpath(inc))
        else:
            rel_attempt = posixpath.normpath(posixpath.join(posixpath.dirname(including_rel), inc))
            attempts.append(rel_attempt)
            attempts.append(posixpath.normpath(inc))
        seen = []
        for att in attempts:
            if att in seen or att.startswith("../") or att == "..":
                continue
            seen.append(att)
            if (project / att).is_file():
                rec.update({"kind": "local", "resolved_path": att, "resolved": True})
                return rec
        rec.update({
            "kind": "local",
            "resolved": False,
            "attempted_paths": seen,
            "hint": include_hint(inc),
        })
        return rec

    per_root = {}
    unresolved = {}
    for seed in sorted(seed_relpaths):
        seed_path = project / seed
        if not seed_path.is_file():
            per_root[seed] = {"missing_seed": True, "unresolved": [], "package_refs": [], "local_files": []}
            continue
        closures = []
        unresolved_root = []
        inactive_root = []
        pkg_refs = []
        local_files = set()
        package_files = set()
        visited = set()

        def visit(rel, stack):
            if rel in visited:
                return
            visited.add(rel)
            if rel in include_files:
                text = include_files[rel]["text"]
            else:
                text = read_text(project / rel)
            for item in scan_include_directives(text):
                inc = item["path"]
                res = resolve_one(inc, rel)
                res.update({"line": item["line"], "guards": item["guards"],
                            "inactive_for_ios_metal": item["inactive_for_ios_metal"],
                            "inactive_reason": item["inactive_reason"]})
                closures.append({"from": rel, **res})
                if item["inactive_for_ios_metal"]:
                    inactive_root.append({"from": rel, **res})
                    continue
                if res["kind"] == "package":
                    pkg_refs.append(res)
                    if res["resolved"] and res.get("resolved_path"):
                        package_files.add(res["resolved_path"])
                        if res["resolved_path"] not in stack:
                            visit(res["resolved_path"], stack | {res["resolved_path"]})
                elif res["kind"] == "local":
                    if res["resolved"]:
                        local_files.add(res["resolved_path"])
                        if res["resolved_path"] not in stack:
                            visit(res["resolved_path"], stack | {res["resolved_path"]})
                    else:
                        unresolved_root.append(res)
                if not res["resolved"]:
                    key = (rel, inc)
                    unresolved.setdefault(key, res)

        visit(seed, {seed})
        per_root[seed] = {
            "package_refs": pkg_refs,
            "package_files": sorted(package_files),
            "local_files": sorted(local_files),
            "inactive_includes": inactive_root,
            "unresolved": unresolved_root,
        }

    pkg_totals = defaultdict(lambda: {"count": 0, "declared_in_manifest": False,
                                      "manifest_version": None, "embedded_dir": False,
                                      "sources": [], "package_files": set(),
                                      "unresolved_includes": 0})
    for root, info in per_root.items():
        for pr in info["package_refs"]:
            t = pkg_totals[pr["package"]]
            t["count"] += 1
            t["declared_in_manifest"] = pr["declared_in_manifest"]
            t["manifest_version"] = pr["manifest_version"]
            t["embedded_dir"] = pr["embedded_dir"]
            if not pr["resolved"]:
                t["unresolved_includes"] += 1
            if root not in t["sources"] and len(t["sources"]) < 40:
                t["sources"].append(root)
        for pf in info.get("package_files", []):
            pkg_totals[pf.split("/")[1]]["package_files"].add(pf)
    pkg_totals_out = {}
    for pkg, t in sorted(pkg_totals.items()):
        t["package_files"] = sorted(t["package_files"])
        t["package_file_count"] = len(t["package_files"])
        t["resolved"] = bool(t["embedded_dir"] or t["declared_in_manifest"])
        pkg_totals_out[pkg] = t
    return {
        "include_files_scanned": len(include_files),
        "per_root": per_root,
        "unresolved_unique": sorted(
            [{"from": k[0], "include": k[1], **{x: y for x, y in v.items() if x not in ("from", "include")}}
             for k, v in unresolved.items()],
            key=lambda x: (x["kind"], x["include"], x["from"])),
        "package_totals": pkg_totals_out,
    }


# --------------------------------------------------------------------------
# reference sources (ref/urp, ref/spine, ref/ess32)
# --------------------------------------------------------------------------
def load_ref_sources(ref_root: Path | None):
    out = {
        "urp": {}, "spine": {}, "ess32_shaders": {}, "ess32_all": {},
        "ess32_graphs": {}, "ess30_shaders": {},
    }
    if ref_root is None or not ref_root.exists():
        return out

    def scan_shader_dir(d: Path, bucket: str):
        if not d.is_dir():
            return
        for f in sorted(d.glob("*.shader")):
            text = read_text(f)
            m = re.search(r'^\s*Shader\s+"([^"]+)"', text, re.M)
            if not m:
                continue
            name = m.group(1)
            raw = f.read_bytes()
            out[bucket].setdefault(name, {
                "file": f.name, "path": norm_rel(str(f.relative_to(ref_root))),
                "sha256": sha256_bytes(raw), "text": text,
            })

    scan_shader_dir(ref_root / "urp", "urp")
    scan_shader_dir(ref_root / "spine", "spine")

    def scan_ess(ess_dir: Path):
        all_files, shaders, graphs = {}, {}, {}
        if not ess_dir.is_dir():
            return all_files, shaders, graphs
        for sub in sorted(ess_dir.iterdir()):
            if not sub.is_dir():
                continue
            pn_file, asset_file = sub / "pathname", sub / "asset"
            if not (pn_file.exists() and asset_file.exists()):
                continue
            pn = read_text(pn_file).strip()
            raw = asset_file.read_bytes()
            meta_file = sub / "asset.meta"
            guid = parse_meta_guid(meta_file) if meta_file.exists() else None
            entry = {"pathname": pn, "text": raw.decode("utf-8", errors="replace"),
                     "sha256": sha256_bytes(raw), "guid": guid, "dir": sub.name,
                     "size": len(raw)}
            all_files[pn] = entry
            if pn.endswith(".shader"):
                m = re.search(r'^\s*Shader\s+"([^"]+)"', entry["text"], re.M)
                if m:
                    shaders[m.group(1)] = entry
            if pn.endswith(".shadergraph"):
                graphs[pn] = entry
        return all_files, shaders, graphs

    out["ess32_all"], out["ess32_shaders"], out["ess32_graphs"] = scan_ess(ref_root / "ess32")
    _, out["ess30_shaders"], _ = scan_ess(ref_root / "ess30")
    return out


def upstream_manifest():
    if UPSTREAM_MANIFEST.exists():
        try:
            return json.loads(UPSTREAM_MANIFEST.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return {}
    return {}


def map_baseline_to_refs(baseline_shaders, refs, up_manifest):
    """Map each baseline logical shader name to upstream source info."""
    mapping = {}
    for name in sorted(baseline_shaders):
        rec = {"category": "unknown", "source": None}
        if name in refs["urp"]:
            rec = {"category": "urp", "source": refs["urp"][name]}
        elif name in refs["spine"]:
            rec = {"category": "spine", "source": refs["spine"][name]}
        elif name in refs["ess32_shaders"]:
            rec = {"category": "tmp_classic", "source": refs["ess32_shaders"][name],
                   "variant": "TMP 3.2.0-pre.15 essentials (ess32)",
                   "also_in_ess30": name in refs["ess30_shaders"]}
        elif name in SRP_GRAPH_NAMES:
            fname = SRP_GRAPH_NAMES[name]
            g = next((v for k, v in refs["ess32_graphs"].items() if k.endswith("/" + fname)), None)
            if g:
                rec = {"category": "tmp_srp_graph", "source": g,
                       "graph": parse_graph(g["text"])}
        if rec["category"] == "unknown" and name.startswith("TextMeshPro/SRP/"):
            rec["category"] = "tmp_srp_graph_missing_source"
        if rec["category"] == "unknown":
            rec["category"] = "custom"
        mapping[name] = rec

    # Build virtual resolution for reference shaders copied to baseline target paths.
    for name, rec in mapping.items():
        src = rec.get("source")
        if not src:
            continue
        base_file = baseline_shaders.get(name, {}).get("relpath", "")
        if rec["category"] == "tmp_classic":
            # includes resolve inside ess32 virtual tree (Assets/TextMesh Pro/Shaders)
            vdir = posixpath.dirname(next(iter(refs["ess32_shaders"].values()))["pathname"]) if refs["ess32_shaders"] else ""
            ctx = {"category": rec["category"], "target_rel": base_file,
                   "resolved_local_refs": [], "unresolved_expected": [], "packages": []}
            _resolve_virtual_includes(src["text"], base_file or "Assets/Shader/x.shader",
                                      refs, up_manifest, ctx)
            rec.update(ctx)
        elif rec["category"] == "spine":
            ctx = {"category": rec["category"], "target_rel": base_file,
                   "resolved_local_refs": [], "unresolved_expected": [], "packages": []}
            _resolve_virtual_includes(src["text"], base_file or "Assets/Shader/Spine_Skeleton.shader",
                                      refs, up_manifest, ctx)
            rec.update(ctx)
        elif rec["category"] == "urp":
            ctx = {"category": rec["category"], "target_rel": base_file,
                   "resolved_local_refs": [], "unresolved_expected": [], "packages": []}
            _resolve_virtual_includes(src["text"], base_file or "Assets/Shader/URP.shader",
                                      refs, up_manifest, ctx)
            rec.update(ctx)
    return mapping


def _virtual_ess_file(refs, path_hint):
    """Find an ess32 virtual file by basename/relative path."""
    bn = posixpath.basename(path_hint)
    candidates = [v for k, v in refs["ess32_all"].items() if posixpath.basename(k) == bn]
    return candidates[0] if candidates else None


def _resolve_virtual_includes(text, target_rel, refs, up_manifest, ctx):
    """Resolve direct + transitive includes for a reference shader assuming it is
    copied verbatim to `target_rel` under the Unity project."""
    spine_cg = (up_manifest.get("spine_cginc") or {})
    seen = set()

    def resolve_and_walk(inc, including_rel):
        key = (including_rel, inc)
        if key in seen:
            return
        seen.add(key)
        inc_n = inc.replace("\\", "/")
        if inc_n.startswith("Packages/"):
            pkg = inc_n.split("/")[1]
            ctx["packages"].append({"include": inc_n, "package": pkg, "from": including_rel})
            return
        if inc_n in BUILTIN_CGINCLUDES:
            return
        if ctx["category"] == "tmp_classic":
            f = _virtual_ess_file(refs, inc_n)
            if f:
                ctx["resolved_local_refs"].append({
                    "include": inc_n, "from": including_rel, "virtual_path": f["pathname"],
                    "sha256": f["sha256"], "expected_target": posixpath.normpath(
                        posixpath.join(posixpath.dirname(including_rel), inc_n)),
                })
                # walk transitive includes inside virtual file
                for m in re.finditer(r'^\s*#\s*include(?:_with_pragmas)?\s+"([^"]+)"',
                                     f["text"], re.M):
                    resolve_and_walk(m.group(1), f["pathname"])
                return
            ctx["unresolved_expected"].append({"include": inc_n, "from": including_rel,
                                               "hint": include_hint(inc_n)})
            return
        # Generic relative path resolution against target_rel (Assets/Shader/...)
        norm = posixpath.normpath(posixpath.join(posixpath.dirname(including_rel), inc_n))
        if ctx["category"] == "spine":
            bn = posixpath.basename(inc_n)
            info = spine_cg.get(bn)
            ctx["resolved_local_refs"].append({
                "include": inc_n, "from": including_rel, "expected_target": norm,
                "note": "requires Spine 4.2 CGIncludes; see upstream_reference_manifest.json",
                "upstream_sha256": info.get("sha256") if info else None,
            })
            if info:
                for sub_inc in info.get("includes", []):
                    resolve_and_walk(sub_inc, norm)
            return
        if ctx["category"] == "urp":
            if inc_n.endswith(".hlsl") or "/" not in inc_n:
                ctx["unresolved_expected"].append({
                    "include": inc_n, "from": including_rel, "expected_target": norm,
                    "note": "relative include in URP upstream source; URP package copy is not in ref/urp (shaders only) - rewrite to Packages/... or copy the .hlsl next to the flattened shader.",
                })
                return
        ctx["unresolved_expected"].append({"include": inc_n, "from": including_rel,
                                           "expected_target": norm, "hint": include_hint(inc_n)})

    for m in re.finditer(r'^\s*#\s*include(?:_with_pragmas)?\s+"([^"]+)"', text, re.M):
        resolve_and_walk(m.group(1), target_rel)


# --------------------------------------------------------------------------
# material helpers
# --------------------------------------------------------------------------
def scan_materials(project: Path):
    mats = {}
    for rel in walk_files(project, "Assets"):
        if not rel.endswith(".mat"):
            continue
        text = read_text(project / rel)
        m_shader = re.search(r"^\s*m_Shader:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", text, re.M)
        valid = re.search(r"m_ValidKeywords:\s*(.*?)(?=\n\s*m_[A-Za-z]+:|\Z)", text, re.S)
        invalid = re.search(r"m_InvalidKeywords:\s*(.*?)(?=\n\s*m_[A-Za-z]+:|\Z)", text, re.S)

        def kw_list(m):
            if not m:
                return []
            return [x for x in re.findall(r"^\s*-\s*(\S+)\s*$", m.group(1), re.M)]

        props_floats = _yaml_map_keys(text, "m_Floats")
        props_colors = _yaml_map_keys(text, "m_Colors")
        props_tex = _yaml_map_keys(text, "m_TexEnvs")
        tex_guids = re.findall(r"_MainTex:\s*\n\s*m_Texture:\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", text)
        mats[rel] = {
            "sha256": sha256_bytes(text.encode("utf-8", errors="replace")),
            "shader_guid": m_shader.group(2) if m_shader else None,
            "valid_keywords": kw_list(valid),
            "invalid_keywords": kw_list(invalid),
            "float_props": props_floats,
            "color_props": props_colors,
            "tex_props": props_tex,
            "maintex_guids": tex_guids,
        }
    return mats


def _yaml_map_keys(text: str, section: str):
    # sections look like: "  m_Floats:\n    _Foo: 1\n    _Bar: 0\n"
    m = re.search(r"^  " + re.escape(section) + r":\s*\n((?:    [^\n]*\n)*)", text, re.M)
    if not m:
        return []
    return re.findall(r"^    ([A-Za-z_][A-Za-z0-9_]*):", m.group(1), re.M)


# --------------------------------------------------------------------------
# overlay verification
# --------------------------------------------------------------------------
def load_shader_set(project: Path, meta_index):
    shaders, graphs = {}, {}
    for rel in walk_files(project, "Assets"):
        if rel.endswith(".shader"):
            text = read_text(project / rel)
            guid = meta_index["rel_to_guid"].get(rel)
            shaders[rel] = parse_shader_text(text, rel, guid)
        elif rel.endswith(".shadergraph"):
            text = read_text(project / rel)
            guid = meta_index["rel_to_guid"].get(rel)
            graphs[rel] = parse_shader_text(text, rel, guid)
    return shaders, graphs


def verify_overlay(baseline: Path, candidate: Path, ref_root: Path | None,
                   require_material_fix: bool = False):
    t0 = time.time()
    errors, warnings = [], []
    base_idx = build_meta_index(baseline)
    cand_idx = build_meta_index(candidate)
    base_shaders, _ = load_shader_set(baseline, base_idx)
    cand_shaders, cand_graphs = load_shader_set(candidate, cand_idx)
    refs = load_ref_sources(ref_root)
    up_manifest = upstream_manifest()

    base_by_name = {}
    base_by_guid = {}
    for rel, e in base_shaders.items():
        base_by_name[e["shader_name"]] = e
        base_by_guid[e["guid"]] = e

    cand_by_guid = {}
    for rel, e in list(cand_shaders.items()) + list(cand_graphs.items()):
        if e.get("guid"):
            cand_by_guid.setdefault(e["guid"], []).append(e)
    cand_by_rel = {**cand_shaders, **cand_graphs}

    # Map candidate logical assets to baseline by GUID (primary) or same path.
    logical = []
    graph_name_contract_issues = []
    for rel, b in sorted(base_shaders.items()):
        rec = {
            "baseline_relpath": rel,
            "baseline_name": b["shader_name"],
            "baseline_guid": b["guid"],
            "baseline_sha256": b["sha256"],
            "candidate_relpath": None,
            "candidate_guid": None,
            "candidate_kind": None,
            "checks": {},
            "issues": [],
        }
        matches = cand_by_guid.get(b["guid"], [])
        same_rel = cand_by_rel.get(rel)
        cand = None
        if len(matches) == 1:
            cand = matches[0]
        elif len(matches) > 1:
            rec["issues"].append(f"duplicate candidate assets share baseline GUID: {[m['relpath'] for m in matches]}")
        elif same_rel is not None:
            cand = same_rel
            rec["issues"].append(
                f"same-path asset exists but GUID changed ({same_rel.get('guid')} != {b['guid']})")
        elif (candidate / (rel + ".meta")).exists():
            rec["issues"].append("candidate meta exists at same path but asset is missing or unparsed")
        if cand is None:
            rec["issues"].append("no candidate asset found for baseline GUID (stub still present or asset deleted)")
            logical.append(rec)
            continue

        rec["candidate_relpath"] = cand["relpath"]
        rec["candidate_guid"] = cand.get("guid")
        rec["candidate_kind"] = "shadergraph" if cand["relpath"].endswith(".shadergraph") else "shader"
        rec["candidate_sha256"] = cand["sha256"]
        rec["candidate_size"] = cand["size"]
        rec["candidate_format"] = cand["format"]
        rec["candidate_shader_name"] = cand.get("shader_name")
        rec["properties"] = cand.get("properties", [])

        checks = rec["checks"]
        # 1) GUID preserved via meta
        checks["guid_preserved"] = cand.get("guid") == b["guid"]
        if not checks["guid_preserved"]:
            rec["issues"].append("meta GUID mismatch")
        # 2) meta bytes (same path .shader keeps baseline meta; graph conversion needs valid importer)
        b_meta = baseline / (rel + ".meta")
        c_meta = candidate / (cand["relpath"] + ".meta")
        if c_meta.exists():
            rec["meta_bytes_identical"] = b_meta.read_bytes() == c_meta.read_bytes()
            rec["meta_sha256"] = sha256_file(c_meta)
            importer = meta_importer(c_meta)
            rec["candidate_meta_importer"] = importer
            if cand["relpath"] == rel and not rec["meta_bytes_identical"]:
                warnings.append(f"{rel}: .meta bytes differ from baseline (GUID still preserved)" if checks["guid_preserved"]
                                else f"{rel}: .meta changed and GUID lost")
            if cand["relpath"].endswith(".shadergraph"):
                meta_text = read_text(c_meta)
                checks["shadergraph_meta_importer"] = (
                    importer == "ScriptedImporter" and SHADERGRAPH_IMPORTER_GUID in meta_text)
                if not checks["shadergraph_meta_importer"]:
                    rec["issues"].append(
                        "shadergraph .meta must use ScriptedImporter with script GUID " + SHADERGRAPH_IMPORTER_GUID)
        else:
            checks["guid_preserved"] = False
            rec["issues"].append("candidate .meta missing")

        # 3) stub gone (marker line outside comments check)
        checks["no_dummy_stub"] = not cand["stub"] and not has_dummy_stub_marker(
            read_text(candidate / cand["relpath"]))
        if not checks["no_dummy_stub"]:
            rec["issues"].append("DummyShaderTextExporter stub marker still present")
        if cand["looks_like_json"] and cand["relpath"].endswith(".shader"):
            rec["issues"].append(
                "ShaderGraph JSON placed in a .shader file: Unity ShaderLab compiler will reject it; use .shadergraph + ScriptedImporter meta or generate ShaderLab")

        # 4) structure by kind
        is_graph = cand["relpath"].endswith(".shadergraph")
        if is_graph:
            g = cand.get("graph") or {}
            checks["graph_valid_multijson"] = bool(g.get("valid"))
            checks["graph_has_graph_data"] = bool(g.get("has_graph_data"))
            checks["graph_targets"] = g.get("targets", [])
            checks["graph_packages_required"] = g.get("packages_required", [])
            if not g.get("valid"):
                rec["issues"].append(f"invalid ShaderGraph multi-JSON: {g.get('errors')}")
            if not g.get("has_graph_data"):
                rec["issues"].append("ShaderGraph has no GraphData object")
            if not g.get("targets"):
                rec["issues"].append("ShaderGraph has no active target types")
            # Unity 6000.0 ShaderGraphImporter.cs:110 uses Path.GetFileNameWithoutExtension(path)
            # as primaryShaderName and Generator.cs:96 builds graphData.path + "/" +
            # primaryShaderName.  The generated shader name must equal the original stub name.
            g_stem = cand["relpath"].rsplit("/", 1)[-1][:-len(".shadergraph")]
            g_path = (g.get("graph_path") or "").strip("/")
            gen_name = f"{g_path}/{g_stem}" if g_path else g_stem
            rec["graph_generated_shader_name"] = gen_name
            checks["graph_generated_shader_name"] = gen_name
            checks["graph_generated_name_matches_stub"] = (gen_name == b["shader_name"])
            if not checks["graph_generated_name_matches_stub"]:
                msg = (f"ShaderGraph generated shader name {gen_name!r} != original stub name "
                       f"{b['shader_name']!r} (rename asset file to "
                       f"{b['shader_name'].rsplit('/', 1)[-1]}.shadergraph; m_Path={g_path!r})")
                rec.setdefault("contract_issues", []).append(msg)
                graph_name_contract_issues.append({"baseline_relpath": rel, "candidate_relpath": cand["relpath"],
                                                   "expected_name": b["shader_name"], "generated_name": gen_name,
                                                   "graph_path": g_path})
            # only TMP SRP stubs are allowed to become .shadergraph
            allowed = b["shader_name"] in SRP_GRAPH_NAMES
            checks["graph_conversion_allowed"] = allowed
            if not allowed:
                rec["issues"].append(
                    f"baseline shader {b['shader_name']!r} is not a TMP SRP ShaderGraph stub; .shadergraph conversion not expected")
        else:
            checks["shaderlab_not_json"] = (cand["format"] == "shaderlab")
            checks["shader_name_matches"] = cand.get("shader_name") == b["shader_name"]
            checks["braces_balanced"] = cand["brace_balance"] == 0 and cand["min_brace_balance"] >= 0
            checks["has_subshader"] = cand["subshader_count"] >= 1
            checks["has_pass"] = cand["pass_count"] >= 1 or cand["category_count"] >= 1 or cand["program_blocks"] >= 1
            checks["has_program_block"] = cand["program_blocks"] >= 1
            checks["not_json_masquerade"] = not cand["looks_like_json"]
            if not checks["shaderlab_not_json"]:
                rec["issues"].append(f"candidate .shader format is {cand['format']}, expected ShaderLab")
            if not checks["shader_name_matches"]:
                rec["issues"].append(
                    f"shader name mismatch: expected {b['shader_name']!r}, got {cand.get('shader_name')!r}")
            if not checks["braces_balanced"]:
                rec["issues"].append(
                    f"unbalanced braces (balance={cand['brace_balance']}, min={cand['min_brace_balance']})")
            if not checks["has_subshader"]:
                rec["issues"].append("no SubShader block found")
            if not checks["has_pass"]:
                rec["issues"].append("no Pass/Program block found")
            if not checks["has_program_block"]:
                rec["issues"].append("no CGPROGRAM/HLSLPROGRAM/CGINCLUDE/HLSLINCLUDE/SurfaceShader block")

        # 5) provenance against upstream ref
        prov = {"category": "unknown"}
        src_info = None
        if b["shader_name"] in refs["urp"]:
            prov = {"category": "urp"}; src_info = refs["urp"][b["shader_name"]]
        elif b["shader_name"] in refs["spine"]:
            prov = {"category": "spine"}; src_info = refs["spine"][b["shader_name"]]
        elif b["shader_name"] in refs["ess32_shaders"]:
            prov = {"category": "tmp_classic"}; src_info = refs["ess32_shaders"][b["shader_name"]]
        elif b["shader_name"] in SRP_GRAPH_NAMES:
            fname = SRP_GRAPH_NAMES[b["shader_name"]]
            src_info = next((v for k, v in refs["ess32_graphs"].items() if k.endswith("/" + fname)), None)
            prov = {"category": "tmp_srp_graph"}
        else:
            prov = {"category": "custom"}
        if src_info:
            src_norm = src_info["text"].replace("\ufeff", "").replace("\r\n", "\n").rstrip("\n")
            cand_norm = read_text(candidate / cand["relpath"]).replace("\ufeff", "").replace("\r\n", "\n").rstrip("\n")
            prov.update({
                "upstream_path": src_info.get("path", src_info.get("pathname")),
                "upstream_sha256": src_info["sha256"],
                "identical_normalized": src_norm == cand_norm,
            })
            if src_norm != cand_norm:
                prov["adapted"] = True
                import difflib
                diff = list(difflib.unified_diff(src_norm.splitlines(), cand_norm.splitlines(),
                                                 fromfile="upstream", tofile="candidate", lineterm=""))
                prov["diff_lines"] = len(diff)
                prov["diff_added"] = sum(1 for x in diff if x.startswith("+") and not x.startswith("+++"))
                prov["diff_removed"] = sum(1 for x in diff if x.startswith("-") and not x.startswith("---"))
                prov["diff_head"] = diff[:80]
                warnings.append(
                    f"{rel}: candidate differs from upstream source ({prov['diff_added']}+/{prov['diff_removed']}- lines)")
            else:
                prov["adapted"] = False
        rec["provenance"] = prov
        logical.append(rec)

    # Candidate extras relative to baseline
    base_rels = set(base_shaders)
    mapped_cand_rels = {r["candidate_relpath"] for r in logical if r["candidate_relpath"]}
    extra_shaders = sorted(set(cand_shaders) - base_rels - mapped_cand_rels)
    extra_graphs = sorted(set(cand_graphs) - mapped_cand_rels)
    # Include closure / packages on candidate
    cand_closure = resolve_include_closure(candidate, list(cand_shaders))
    # Map unresolved includes to logical shader names for reporting
    unresolved_list = cand_closure["unresolved_unique"]
    unresolved_local = [u for u in unresolved_list if u["kind"] == "local"]
    unresolved_pkg = [u for u in unresolved_list if u["kind"] == "package"]

    # Fallback targets resolve among candidate shader names / graphs
    available_names = {e.get("shader_name") for e in cand_shaders.values() if e.get("shader_name")}
    fallback_unresolved = []
    for rel, e in sorted(cand_shaders.items()):
        for fb in e.get("fallbacks", []):
            if fb not in available_names:
                fallback_unresolved.append({"shader": rel, "fallback": fb})
    for fb in list(fallback_unresolved):
        if fb["fallback"] not in BUILTIN_FALLBACK_NAMES and fb["fallback"] not in available_names:
            warnings.append(f"{fb['shader']}: Fallback {fb['fallback']!r} not found among 59 shaders")
    fallback_unresolved = [fb for fb in fallback_unresolved if fb["fallback"] not in BUILTIN_FALLBACK_NAMES]

    for gi in graph_name_contract_issues:
        warnings.append(f"{gi['candidate_relpath']}: {gi['expected_name']!r} vs generated {gi['generated_name']!r}"
                        " (graph filename must match original TMP graph name)")
    # Structural errors are rec issues except package/include blockers tracked separately
    structural_errors = []
    for dg in cand_idx.get("dup_guids", []):
        structural_errors.append(
            f"duplicate meta GUID {dg['guid']}: {dg['first']} and {dg['second']}")
    for om in cand_idx.get("orphan_metas", []):
        structural_errors.append(f"orphan .meta (asset missing): {om}")
    for rec in logical:
        if rec["issues"]:
            structural_errors.extend([f"{rec['baseline_relpath']}: {msg}" for msg in rec["issues"]])
    if unresolved_local:
        structural_errors.append(f"{len(unresolved_local)} unresolved local shader include(s)")
    if fallback_unresolved:
        structural_errors.append(f"{len(fallback_unresolved)} unresolved Fallback shader name(s)")
    structural_errors.extend(extra_graph_issue for extra_graph_issue in [])

    # Materials
    mats = scan_materials(candidate)
    mat_issues, mats_resolved = [], []
    for rel, m in sorted(mats.items()):
        g = m["shader_guid"]
        target_rel = cand_idx["guid_to_rel"].get(g) if g else None
        target = cand_by_rel.get(target_rel) if target_rel else None
        if target and target_rel.endswith(".shadergraph"):
            ginfo = target.get("graph") or {}
            ok = bool(target.get("format") == "shadergraph" and ginfo.get("valid")
                      and ginfo.get("has_graph_data"))
        else:
            ok = bool(target and not target["stub"] and not target["looks_like_json"]
                      and target["format"] == "shaderlab")
        mats_resolved.append({"mat": rel, "shader_guid": g, "shader_asset": target_rel,
                              "shader_name": target.get("shader_name") if target else None,
                              "shader_kind": ("shadergraph" if target and target_rel.endswith(".shadergraph")
                                              else "shader" if target else None),
                              "resolved_non_stub": ok})
        if not ok:
            mat_issues.append(f"{rel}: m_Shader GUID {g} -> {target_rel or 'UNRESOLVED'} (stub or missing)")
    if mat_issues:
        structural_errors.extend(mat_issues)

    # Material keyword fix check (agent-41 finding)
    gap_rel = "Assets/Resources/fonts & materials/" + TMP_GAP_LINE
    gap_rec = {"mat": gap_rel, "exists": False, "fix_present": False}
    if (candidate / gap_rel).exists():
        gm = mats.get(gap_rel)
        if gm:
            gap_rec.update({
                "exists": True,
                "sha256": gm["sha256"],
                "valid_keywords": gm["valid_keywords"],
                "invalid_keywords": gm["invalid_keywords"],
                "fix_present": ("OUTLINE_ON" in gm["invalid_keywords"] and
                                "OUTLINE_ON" not in gm["valid_keywords"]),
            })
    if require_material_fix and not gap_rec["fix_present"]:
        structural_errors.append(f"{gap_rel}: OUTLINE_ON keyword fix missing")

    # Package prerequisites on candidate
    manifest_deps, embedded, manifest_info = load_manifest_deps(candidate)
    required_pkgs = dict(cand_closure["package_totals"])
    for rel, g in sorted(cand_graphs.items()):
        for pkg in (g.get("graph") or {}).get("packages_required", []):
            required_pkgs.setdefault(pkg, {"count": 0, "declared_in_manifest": pkg in manifest_deps,
                                           "manifest_version": manifest_deps.get(pkg),
                                           "embedded_dir": pkg in embedded, "sources": []})
            required_pkgs[pkg]["sources"].append(rel)
    pkg_issues = []
    for pkg, info in sorted(required_pkgs.items()):
        resolved = bool(info.get("embedded_dir") or info.get("declared_in_manifest"))
        info["resolved"] = resolved
        info["hint"] = PACKAGE_HINTS.get(pkg, "")
        if not resolved:
            pkg_issues.append(f"package {pkg} required but not declared in Packages/manifest.json and not embedded")
    for u in unresolved_pkg:
        # already captured in pkg_issues via totals, keep list for reporting
        pass

    # Pragma/metal audit on candidate
    all_cand_entries = list(cand_shaders.values()) + list(cand_graphs.values())
    pra = pragma_summary(all_cand_entries)
    # also pragmas inside local include files present in candidate
    local_incl_entries = []
    for rel, info in sorted(scan_include_files(candidate).items()):
        parsed = parse_shader_text(info["text"], rel)
        local_incl_entries.append({"relpath": rel, "pragmas": parsed["pragmas"]})
    inc_pra = pragma_summary(local_incl_entries)
    pra["include_target_counts"] = inc_pra["target_counts"]
    pra["include_stage_pragmas"] = inc_pra["stage_pragmas"]
    pra["include_metal_problems"] = inc_pra["metal_problems"]
    if pra["metal_problems"] or inc_pra["metal_problems"]:
        structural_errors.append(
            f"Metal renderer pragma exclusions in {len(pra['metal_problems']) + len(inc_pra['metal_problems'])} place(s)")

    # Include file provenance against upstream manifest (if present)
    upstream_check = check_local_includes_against_manifest(candidate, up_manifest)

    # Pristine baseline check for context
    base_closure = resolve_include_closure(baseline, list(base_shaders))
    base_stub_count = sum(1 for e in base_shaders.values() if e["stub"])

    prereq_blockers = len(unresolved_local) + len(pkg_issues) + len(
        [u for u in unresolved_list if u["kind"] == "package"])
    status = "PASS" if not structural_errors and prereq_blockers == 0 else (
        "STRUCTURAL_PASS_PREREQ_BLOCKED" if not structural_errors else "FAIL")
    result = {
        "schema": "agent50.tam05.shader_audit.v1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "overlay",
        "arguments": {
            "baseline": str(baseline), "candidate": str(candidate),
            "ref": str(ref_root) if ref_root else None,
            "require_material_fix": require_material_fix,
        },
        "summary": {
            "status": status,
            "baseline_shader_stubs": base_stub_count,
            "baseline_shader_count": len(base_shaders),
            "candidate_logical_total": len(logical),
            "candidate_logical_shaderlab": sum(1 for r in logical if r["candidate_kind"] == "shader"),
            "candidate_logical_shadergraph": sum(1 for r in logical if r["candidate_kind"] == "shadergraph"),
            "candidate_unmapped_or_stub": sum(1 for r in logical if not r["candidate_relpath"]),
            "candidate_stub_count": sum(1 for e in cand_shaders.values() if e["stub"]),
            "candidate_extra_shader_assets": len(extra_shaders),
            "candidate_shadergraph_assets": len(cand_graphs),
            "candidate_materials": len(mats),
            "candidate_materials_resolved_non_stub": sum(1 for x in mats_resolved if x["resolved_non_stub"]),
            "include_files_scanned": cand_closure["include_files_scanned"],
            "unresolved_local_includes": len(unresolved_local),
            "unresolved_package_includes": len(unresolved_pkg),
            "missing_packages": len(pkg_issues),
            "structural_error_count": len(structural_errors),
            "fallback_unresolved_count": len(fallback_unresolved),
            "material_keyword_fix_present": gap_rec["fix_present"],
            "graph_name_contract_mismatches": len(graph_name_contract_issues),
            "metal_pragma_problem_count": len(pra["metal_problems"]) + len(inc_pra["metal_problems"]),
            "status_detail": {
                "structural": "PASS" if not structural_errors else "FAIL",
                "compile_prereqs": "PASS" if prereq_blockers == 0 else "BLOCKED",
            },
        },
        "structural_errors": sorted(set(structural_errors)),
        "warnings": sorted(set(warnings)),
        "graph_name_contract_issues": graph_name_contract_issues,
        "logical_shaders": logical,
        "extra_shader_assets": extra_shaders,
        "extra_shadergraph_assets": extra_graphs,
        "candidate_include_closure": cand_closure,
        "unresolved_local_includes": unresolved_local,
        "package_prereqs": {
            "manifest": manifest_info,
            "required": required_pkgs,
            "issues": pkg_issues,
        },
        "fallback_unresolved": fallback_unresolved,
        "materials": {
            "total": len(mats),
            "resolved": mats_resolved,
            "issues": mat_issues,
            "keyword_fix": gap_rec,
        },
        "pragma_audit": pra,
        "local_include_provenance": upstream_check,
        "baseline_include_closure_summary": {
            "include_files_scanned": base_closure["include_files_scanned"],
            "unresolved_local": len([u for u in base_closure["unresolved_unique"] if u["kind"] == "local"]),
            "package_totals": base_closure["package_totals"],
        },
        "elapsed_seconds": round(time.time() - t0, 2),
    }
    return result, status


def check_local_includes_against_manifest(project: Path, up_manifest):
    expected = {}
    for grp in ("spine_cginc", "tmp_cginc"):
        for name, info in (up_manifest.get(grp) or {}).items():
            expected[name] = {"group": grp, **info}
    found = []
    for rel in walk_files(project, "Assets"):
        if Path(rel).suffix.lower() not in (".cginc", ".hlsl", ".glslinc"):
            continue
        bn = posixpath.basename(rel)
        if bn in expected:
            sha = sha256_file(project / rel)
            exp = expected[bn]
            found.append({
                "path": rel, "basename": bn, "group": exp["group"],
                "sha256": sha, "expected_sha256": exp.get("sha256"),
                "matches_upstream": sha == exp.get("sha256"),
            })
    return {"manifest_entries": len(expected), "found": sorted(found, key=lambda x: x["path"])}


# --------------------------------------------------------------------------
# prereq audit (baseline or candidate project + ref sources)
# --------------------------------------------------------------------------
def audit_prereqs(project: Path, ref_root: Path | None):
    t0 = time.time()
    idx = build_meta_index(project)
    shaders, graphs = load_shader_set(project, idx)
    refs = load_ref_sources(ref_root)
    up_manifest = upstream_manifest()
    manifest_raw, manifest_info = read_manifest(project)
    manifest_deps = manifest_info.get("dependencies", {}) or {}
    embedded = set(manifest_info.get("embedded_packages", []))

    # Baseline (stub) logical shader names -> upstream refs
    # If the project is already overlaid, names still match; if .shadergraph replaced
    # a .shader, load expected names from ref + SRP map.
    logical_names = {e["shader_name"] for e in shaders.values() if e.get("shader_name")}
    # include expected names from ref/urp + ref/spine + ess32 TMP classic + 3 SRP graphs
    ref_expected = {}
    if refs["urp"]:
        for n in refs["urp"]:
            ref_expected[n] = "urp"
    if refs["spine"]:
        for n in refs["spine"]:
            ref_expected[n] = "spine"
    for n in refs["ess32_shaders"]:
        if n in logical_names or n.startswith("TextMeshPro/"):
            ref_expected[n] = "tmp_classic"
    # Map 3 SRP stubs from project if present or from ref graph names
    srp_names = set(SRP_GRAPH_NAMES)
    missing_srp_sources = []
    baseline_like = {name: {"shader_name": name, "relpath": next(
        (r for r, e in shaders.items() if e.get("shader_name") == name), "")} for name in logical_names}
    # inject SRP stub names if present in project under stubs
    for name, fname in SRP_GRAPH_NAMES.items():
        if any(e.get("shader_name") == name for e in shaders.values()):
            baseline_like[name] = next({"shader_name": name, "relpath": r}
                                       for r, e in shaders.items() if e.get("shader_name") == name)
    # already-overlaid projects carry .shadergraph files instead of the 3 TMP SRP
    # stubs: map them back to their logical names by upstream filename so the
    # ShaderGraph/URP/HDRP package prerequisites are still reported.
    graph_logical_names = {}
    for grel, ge in sorted(graphs.items()):
        bn = posixpath.basename(grel)
        name = next((n for n, fn in SRP_GRAPH_NAMES.items() if fn == bn), None)
        if name:
            graph_logical_names[grel] = name
            if name not in baseline_like:
                baseline_like[name] = {"shader_name": name, "relpath": grel}
    mapping = map_baseline_to_refs(baseline_like, refs, up_manifest)

    # Aggregate expected packages / local includes / pragmas / fallbacks from reference mapping
    expected_pkgs = defaultdict(lambda: {"count": 0, "shaders": []})
    expected_local = defaultdict(lambda: {"include": "", "referencing": [], "targets": set(),
                                          "upstream_sha256": set(), "notes": set()})
    expected_unresolved = []
    ref_pragmas = []
    ref_fallbacks = []
    for name, rec in sorted(mapping.items()):
        cat = rec.get("category")
        src = rec.get("source")
        if src:
            parsed = parse_shader_text(src["text"], src.get("path", src.get("pathname", name)))
            ref_pragmas.append({"shader": name, **parsed})
            for fb in parsed.get("fallbacks", []):
                ref_fallbacks.append({"shader": name, "fallback": fb})
        if cat == "tmp_srp_graph" and rec.get("graph"):
            for pkg in rec["graph"].get("packages_required", []):
                expected_pkgs[pkg]["count"] += 1
                expected_pkgs[pkg]["shaders"].append(name)
            continue
        for pr in rec.get("packages", []):
            pkg = pr["package"]
            expected_pkgs[pkg]["count"] += 1
            if name not in expected_pkgs[pkg]["shaders"]:
                expected_pkgs[pkg]["shaders"].append(name)
        for lr in rec.get("resolved_local_refs", []):
            d = expected_local[lr["expected_target"]]
            d["include"] = lr["include"]
            d["targets"].add(lr["expected_target"])
            if name not in d["referencing"]:
                d["referencing"].append(name)
            if lr.get("upstream_sha256"):
                d["upstream_sha256"].add(lr["upstream_sha256"])
            if lr.get("note"):
                d["notes"].add(lr["note"])
        for ue in rec.get("unresolved_expected", []):
            ue2 = {"shader": name, **ue}
            if ue2 not in expected_unresolved:
                expected_unresolved.append(ue2)
    # Union package prerequisites declared by the actual .shadergraph assets too
    # (covers graphs whose filename does not map to a known upstream logical name).
    for grel, ge in sorted(graphs.items()):
        for pkg in (ge.get("graph") or {}).get("packages_required", []):
            if pkg not in expected_pkgs:
                expected_pkgs[pkg] = {"count": 0, "shaders": []}
            label = graph_logical_names.get(grel, grel)
            if label not in expected_pkgs[pkg]["shaders"]:
                expected_pkgs[pkg]["shaders"].append(label)
    expected_local_out = []
    for target, d in sorted(expected_local.items()):
        expected_local_out.append({
            "expected_target": target,
            "include": d["include"],
            "referencing_shaders": sorted(d["referencing"]),
            "present_in_project": (project / target).is_file(),
            "upstream_sha256": sorted(d["upstream_sha256"]),
            "notes": sorted(d["notes"]),
        })

    # Project actual include closure (works for baseline stubs: zero includes)
    closure = resolve_include_closure(project, list(shaders))
    # Also scan include files present in project for missing transitive includes
    incl_files = scan_include_files(project)
    extra_unresolved = []
    if incl_files:
        inc_closure = resolve_include_closure(project, list(incl_files))
        for u in inc_closure["unresolved_unique"]:
            if u not in closure["unresolved_unique"]:
                extra_unresolved.append(u)

    # Package status against project manifest
    pkg_report = {}
    for pkg, info in sorted(expected_pkgs.items()):
        pkg_report[pkg] = {
            "required_by_count": info["count"],
            "required_by_shaders": sorted(info["shaders"]),
            "declared_in_manifest": pkg in manifest_deps,
            "manifest_version": manifest_deps.get(pkg),
            "embedded_dir": pkg in embedded or (project / "Packages" / pkg).is_dir(),
            "resolved": (pkg in manifest_deps) or (pkg in embedded) or (project / "Packages" / pkg).is_dir(),
            "hint": PACKAGE_HINTS.get(pkg, ""),
        }
    # Packages actually referenced by project closure (incl. local includes)
    for pkg, info in closure["package_totals"].items():
        pkg_report.setdefault(pkg, {"required_by_count": 0, "required_by_shaders": [],
                                    "declared_in_manifest": info["declared_in_manifest"],
                                    "manifest_version": info["manifest_version"],
                                    "embedded_dir": info["embedded_dir"],
                                    "resolved": bool(info["declared_in_manifest"] or info["embedded_dir"]),
                                    "hint": PACKAGE_HINTS.get(pkg, "")})
    missing_pkgs = [p for p, i in pkg_report.items() if not i["resolved"]]

    # Project settings / render pipeline chain
    settings = audit_project_settings(project, idx)
    # Graph assets
    graph_assets = []
    for rel, g in sorted(graphs.items()):
        graph_assets.append({
            "relpath": rel, "guid": g.get("guid"),
            "logical_name": graph_logical_names.get(rel),
            "graph": g.get("graph"),
            "meta_importer": idx["rel_to_importer"].get(rel),
        })
    shadergraph_importer_guid_resolved = SHADERGRAPH_IMPORTER_GUID in idx["guid_to_rel"]
    srp_stubs = [{"relpath": r, "name": e.get("shader_name"), "guid": e.get("guid"),
                  "is_stub": e["stub"]}
                 for r, e in sorted(shaders.items())
                 if (e.get("shader_name") or "").startswith("TextMeshPro/SRP/")]
    # TMP/Spine include files present
    expected_includes_summary = {
        "expected_local_includes_total": len(expected_local_out),
        "present": [x["expected_target"] for x in expected_local_out if x["present_in_project"]],
        "missing": [x for x in expected_local_out if not x["present_in_project"]],
    }
    # pragma metal audit on refs and project
    ref_pragma_summary = pragma_summary(ref_pragmas)
    proj_pragma_summary = pragma_summary(list(shaders.values()) + list(graphs.values()))
    # local include file pragmas
    inc_entries = [{"relpath": r, "pragmas": parse_shader_text(i["text"], r)["pragmas"]}
                   for r, i in sorted(incl_files.items())]
    inc_pragma_summary = pragma_summary(inc_entries)

    # iOS/project prereq blockers
    blockers = []
    if settings["project_version"].get("editor_version") != "6000.0.85f1":
        blockers.append("ProjectVersion.txt editor version is not 6000.0.85f1")
    if missing_pkgs:
        blockers.append(f"{len(missing_pkgs)} required UPM package(s) missing from Packages/manifest.json: {missing_pkgs}")
    missing_local = expected_includes_summary["missing"]
    if missing_local:
        blockers.append(f"{len(missing_local)} local shader include file(s) absent (verbatim flattened includes; see missing_local_includes)")
    if srp_stubs and any(s["is_stub"] for s in srp_stubs):
        blockers.append(
            f"{sum(1 for s in srp_stubs if s['is_stub'])} TMP SRP shader stubs remain; upstream sources are .shadergraph JSON (need ShaderGraph import or converted ShaderLab)")
    hdrp_graphs = [p for p in ("com.unity.render-pipelines.high-definition",) if p in expected_pkgs]
    if hdrp_graphs and "com.unity.render-pipelines.high-definition" not in manifest_deps:
        blockers.append(
            "2 TMP HDRP ShaderGraphs (HDTarget) require com.unity.render-pipelines.high-definition if imported as .shadergraph; manifest lacks HDRP (and project runs URP)")
    # Include path quirks: spine flattened `../CGIncludes`
    spine_quirk = [x for x in expected_unresolved if "CGIncludes" in x.get("include", "")]
    if spine_quirk:
        blockers.append(
            f"{len(spine_quirk)} Spine include(s) use ../CGIncludes or missing CGIncludes when upstream shaders are flattened into Assets/Shader (see expected_unresolved_includes)")
    if closure["unresolved_unique"]:
        blockers.append(f"{len(closure['unresolved_unique'])} include(s) unresolved in current project")

    status = "PASS" if not blockers else "BLOCKED"
    result = {
        "schema": "agent50.tam05.prereq_audit.v1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mode": "prereq",
        "arguments": {"project": str(project), "ref": str(ref_root) if ref_root else None},
        "summary": {
            "status": status,
            "blocker_count": len(blockers),
            "project_shader_files": len(shaders),
            "project_stub_count": sum(1 for e in shaders.values() if e["stub"]),
            "project_shadergraph_count": len(graphs),
            "project_include_files": len(incl_files),
            "expected_packages": sorted(pkg_report),
            "missing_packages": missing_pkgs,
            "expected_local_includes_missing": len(missing_local),
            "project_unresolved_includes": len(closure["unresolved_unique"]) + len(extra_unresolved),
            "ref_urp_sources": len(refs["urp"]),
            "ref_spine_sources": len(refs["spine"]),
            "ref_ess32_shaders": len(refs["ess32_shaders"]),
            "ref_ess32_graphs": len(refs["ess32_graphs"]),
            "ref_mapping_categories": dict(Counter(r["category"] for r in mapping.values())),
        },
        "blockers": blockers,
        "project_settings": settings,
        "packages": {
            "manifest_path": str(project / "Packages" / "manifest.json"),
            "manifest": manifest_info,
            "required": pkg_report,
            "issues": [f"{p}: {i['hint']}" for p, i in pkg_report.items() if not i["resolved"]],
            "shadergraph_importer_guid": SHADERGRAPH_IMPORTER_GUID,
            "shadergraph_importer_guid_resolved": shadergraph_importer_guid_resolved,
        },
        "expected_local_includes": expected_local_out,
        "expected_unresolved_includes": expected_unresolved,
        "project_include_closure": closure,
        "project_include_extra_unresolved_from_include_files": extra_unresolved,
        "reference_mapping": {
            name: {
                k: v for k, v in rec.items() if k != "source"
            } | ({"source_path": rec["source"].get("path", rec["source"].get("pathname")),
                  "source_sha256": rec["source"].get("sha256")} if rec.get("source") else {})
            for name, rec in mapping.items()
        },
        "graph_assets_in_project": graph_assets,
        "srp_shader_stubs_in_project": srp_stubs,
        "pragma_audit": {
            "reference_sources": ref_pragma_summary,
            "project": proj_pragma_summary,
            "project_include_files": inc_pragma_summary,
        },
        "fallback_names_in_reference_sources": sorted(set(x["fallback"] for x in ref_fallbacks)),
        "upstream_manifest": {
            "path": str(UPSTREAM_MANIFEST.name),
            "spine_cginc_entries": sorted((up_manifest.get("spine_cginc") or {}).keys()),
            "tmp_cginc_entries": sorted((up_manifest.get("tmp_cginc") or {}).keys()),
        },
        "elapsed_seconds": round(time.time() - t0, 2),
    }
    return result, status


def audit_project_settings(project: Path, idx):
    out = {"project_version": {}, "graphics": {}, "quality": {}, "project_settings": {},
           "plugins": {"dlls": []}}
    pv = project / "ProjectSettings" / "ProjectVersion.txt"
    if pv.exists():
        txt = read_text(pv)
        m = re.search(r"m_EditorVersion:\s*(\S+)", txt)
        out["project_version"] = {"editor_version": m.group(1) if m else None,
                                  "raw": txt.strip()}
    gs = project / "ProjectSettings" / "GraphicsSettings.asset"
    if gs.exists():
        txt = read_text(gs)
        m = re.search(r"m_CustomRenderPipeline:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32}),\s*type:\s*(\d+)\}", txt)
        guid = m.group(2) if m else None
        asset_rel = idx["guid_to_rel"].get(guid) if guid else None
        pipeline = {"custom_render_pipeline_guid": guid, "resolved_asset": asset_rel,
                    "resolved": bool(asset_rel)}
        if asset_rel and (project / asset_rel).exists():
            atxt = read_text(project / asset_rel)
            script = re.search(r"m_Script:\s*\{fileID:\s*(-?\d+),\s*guid:\s*([0-9a-f]{32})", atxt)
            sguid = script.group(2) if script else None
            pipeline.update({
                "pipeline_asset_name": re.search(r"m_Name:\s*(.*)", atxt).group(1).strip()
                if re.search(r"m_Name:\s*(.*)", atxt) else None,
                "pipeline_script_guid": sguid,
                "pipeline_script_resolves_to": idx["guid_to_rel"].get(sguid) if sguid else None,
                "renderer_list_refs": re.findall(
                    r"m_RendererDataList:\s*\n((?:\s*-\s*\{[^}]+\}\n)+)", atxt),
                "raw_renderer_guids": re.findall(
                    r"^\s*-\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", atxt, re.M),
                "supports_hdr": bool(re.search(r"m_SupportsHDR:\s*1", atxt)),
                "renderer_type": (re.search(r"m_RendererType:\s*(\d+)", atxt).group(1)
                                  if re.search(r"m_RendererType:\s*(\d+)", atxt) else None),
                "renderer_type_meaning": "0=UniversalRenderer, 1=Renderer2D (URP enum)",
                "renderer2d_asset_resolves": {
                    g: idx["guid_to_rel"].get(g) for g in re.findall(
                        r"^\s*-\s*\{fileID:\s*-?\d+,\s*guid:\s*([0-9a-f]{32})", atxt, re.M)
                },
            })
        pipeline["always_included_shader_count"] = len(
            re.findall(r"m_AlwaysIncludedShaders:\s*\n((?:\s*-\s*\{[^}]+\}\n)+)", txt)[0].splitlines()) \
            if re.findall(r"m_AlwaysIncludedShaders:\s*\n((?:\s*-\s*\{[^}]+\}\n)+)", txt) else 0
        out["graphics"] = pipeline
    qs = project / "ProjectSettings" / "QualitySettings.asset"
    if qs.exists():
        txt = read_text(qs)
        out["quality"] = {
            "current_quality": re.search(r"m_CurrentQuality:\s*(\d+)", txt).group(1)
            if re.search(r"m_CurrentQuality:\s*(\d+)", txt) else None,
            "custom_render_pipelines": re.findall(r"customRenderPipeline:\s*(\{[^}]+\})", txt),
            "pipeline_null_count": len(re.findall(r"customRenderPipeline:\s*\{fileID:\s*0\}", txt)),
        }
    ps = project / "ProjectSettings" / "ProjectSettings.asset"
    if ps.exists():
        txt = read_text(ps)
        keys = ["companyName", "productName", "bundleVersion", "m_ActiveColorSpace",
                "metalFramebufferOnly", "metalEditorSupport", "metalCompileShaderBinary",
                "iOSMetalForceHardShadows", "scriptingBackend", "apiCompatibilityLevel",
                "activeInputHandler", "iOSSimulatorArchitecture", "iOSTargetOSVersionString",
                "m_BuildTargetGraphicsAPIs", "m_BuildTargetGraphicsJobs"]
        found = {}
        for k in keys:
            m = re.search(r"^\s*" + re.escape(k) + r":\s*(.*)$", txt, re.M)
            found[k] = m.group(1).strip() if m else None
        out["project_settings"] = found
        # Note: absence of m_BuildTargetGraphicsAPIs means Unity default per platform (Metal on iOS)
        out["project_settings"]["graphics_api_overrides_present"] = "m_BuildTargetGraphicsAPIs" in txt
    plugins = []
    pdir = project / "Assets" / "Plugins"
    if pdir.is_dir():
        for f in sorted(pdir.glob("*.dll")):
            meta = Path(str(f) + ".meta")
            plugins.append({"name": f.name, "size": f.stat().st_size,
                            "guid": parse_meta_guid(meta) if meta.exists() else None})
    out["plugins"] = {"dll_count": len(plugins), "dlls": plugins}
    return out


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    ov = sub.add_parser("overlay", help="verify candidate overlay vs pristine baseline")
    ov.add_argument("--baseline", required=True, type=Path)
    ov.add_argument("--candidate", required=True, type=Path)
    ov.add_argument("--ref", type=Path, default=None)
    ov.add_argument("--require-material-fix", action="store_true")
    ov.add_argument("--json", type=Path, default=None)
    ov.add_argument("--check", action="store_true", help="exit non-zero on failure/blocked")

    pr = sub.add_parser("prereq", help="audit iOS/Metal compile prerequisites")
    pr.add_argument("--project", required=True, type=Path)
    pr.add_argument("--ref", type=Path, default=None)
    pr.add_argument("--json", type=Path, default=None)
    pr.add_argument("--check", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "overlay":
        res, status = verify_overlay(args.baseline, args.candidate, args.ref,
                                     args.require_material_fix)
        status_detail = res["summary"]["status_detail"]
        print(f"overlay: {status} structural={status_detail['structural']} "
              f"prereqs={status_detail['compile_prereqs']} "
              f"logical={res['summary']['candidate_logical_total']} "
              f"stubs_left={res['summary']['candidate_stub_count']} "
              f"errors={res['summary']['structural_error_count']} "
              f"missing_local_includes={res['summary']['unresolved_local_includes']} "
              f"missing_packages={res['summary']['missing_packages']}")
        for e in res["structural_errors"][:25]:
            print("  ERROR:", e)
        if len(res["structural_errors"]) > 25:
            print(f"  ... {len(res['structural_errors']) - 25} more errors in JSON")
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(res, indent=2), encoding="utf-8")
        if args.check:
            if status_detail["structural"] != "PASS":
                sys.exit(1)
            if status_detail["compile_prereqs"] != "PASS":
                sys.exit(2)
        sys.exit(0)
    else:
        res, status = audit_prereqs(args.project, args.ref)
        print(f"prereq: {status} blockers={res['summary']['blocker_count']} "
              f"shaders={res['summary']['project_shader_files']} "
              f"stubs={res['summary']['project_stub_count']} "
              f"missing_packages={res['summary']['missing_packages']} "
              f"expected_missing_local_includes={res['summary']['expected_local_includes_missing']}")
        for b in res["blockers"]:
            print("  BLOCKER:", b)
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(res, indent=2), encoding="utf-8")
        if args.check and status != "PASS":
            sys.exit(1)
        sys.exit(0)


if __name__ == "__main__":
    main()
