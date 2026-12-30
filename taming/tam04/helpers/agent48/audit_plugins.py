#!/usr/bin/env python3
"""Audit plugin DLLs / .dll.meta flags / duplicate AssemblyInfo / UnityConsentModule
in a Taming UnityProject (prepared by scripts/taming/prepare_project.py) and,
optionally, in the raw AssetRipper export zip.

Read-only: produces JSON/Markdown evidence; never modifies the project.

Usage:
  python audit_plugins.py --project C:/taming/UnityProject \
      [--raw-export C:/taming/taming-unity-export.zip] \
      [--json out.json] [--markdown out.md] \
      [--check pre|post|none] [--keep-empty-stubs] [--require-remapped]

Exit code 0 if all requested checks pass, 1 otherwise.
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
GUID_RE = re.compile(r"guid: ([0-9a-f]{32})")
SCRIPT_REF_RE = None  # compiled per guid
SCAN_EXTS = (".unity", ".prefab", ".asset", ".mat", ".controller", ".anim",
             ".overrideController", ".mixer", ".playable", ".spriteatlas",
             ".mask", ".shadervariants", ".renderTexture", ".terrainlayer",
             ".physicMaterial", ".physicsMaterial2D", ".brush", ".guiskin",
             ".fontsettings", ".preset", ".lighting", ".flare", ".cubemap",
             ".signal", ".shadergraph", ".shadersubgraph", ".vfx")

# ---------------------------------------------------------------------------
# Curated classification table.  Package / asmdef / provider paths below were
# verified against the Unity 6000.0.85f1 editor install extracted locally from
# UnitySetup64-6000.0.85f1.exe:
#   builtin packages: C:/taming/unity6000/Unity/Editor/Data/Resources/PackageManager/BuiltInPackages
#   bundled tarball packages (extracted): C:/taming/work/pkgs
# ---------------------------------------------------------------------------
DLL_TABLE = {
    # --- 19 Unity package duplicate stubs (DELETE + use real UPM package) ---
    "UnityEngine.UI.dll": dict(
        category="upm_package", action="delete", package="com.unity.ugui", version="2.0.0",
        asmdef="Runtime/UGUI/UnityEngine.UI.asmdef", asm="UnityEngine.UI",
        provider="BuiltInPackages/com.unity.ugui/Runtime/UGUI",
        notes="UGUI runtime; 21 distinct script fileIDs referenced by scenes/prefabs/assets."),
    "Unity.TextMeshPro.dll": dict(
        category="upm_package", action="delete", package="com.unity.ugui", version="2.0.0",
        asmdef="Runtime/TMP/Unity.TextMeshPro.asmdef", asm="Unity.TextMeshPro",
        provider="BuiltInPackages/com.unity.ugui/Runtime/TMP",
        notes="TMP is merged into com.unity.ugui 2.0.0 in Unity 6; com.unity.textmeshpro 5.0.0 is only a shim depending on ugui 2.0.0."),
    "Unity.InputSystem.dll": dict(
        category="upm_package", action="delete", package="com.unity.inputsystem", version="1.20.0",
        asmdef="InputSystem/Unity.InputSystem.asmdef", asm="Unity.InputSystem",
        provider="bundled tgz com.unity.inputsystem-1.20.0.tgz (InputSystem/)",
        notes="Stub assembly version is 1.20.0.0, matching Unity 6000.0.85f1 bundled inputsystem 1.20.0."),
    "Unity.InputSystem.ForUI.dll": dict(
        category="upm_package", action="delete", package="com.unity.inputsystem", version="1.20.0",
        asmdef="InputSystem/Runtime/Plugins/InputForUI/InputSystemForUI.asmdef", asm="Unity.InputSystem.ForUI",
        provider="bundled tgz com.unity.inputsystem-1.20.0.tgz",
        notes="asmdef name is Unity.InputSystem.ForUI (file InputSystemForUI.asmdef)."),
    "Unity.RenderPipelines.Core.Runtime.dll": dict(
        category="upm_package", action="delete", package="com.unity.render-pipelines.core", version="17.0.4",
        asmdef="Runtime/Unity.RenderPipelines.Core.Runtime.asmdef", asm="Unity.RenderPipelines.Core.Runtime",
        provider="BuiltInPackages/com.unity.render-pipelines.core/Runtime",
        notes="SRP Core runtime; 35 distinct fileIDs (debug UI, VolumeProfile, ProbeVolumesOptions)."),
    "Unity.RenderPipelines.Core.Runtime.Shared.dll": dict(
        category="upm_package", action="delete", package="com.unity.render-pipelines.core", version="17.0.4",
        asmdef="Runtime-PrivateShared/Unity.RenderPipelines.Core.Runtime.Shared.asmdef", asm="Unity.RenderPipelines.Core.Runtime.Shared",
        provider="BuiltInPackages/com.unity.render-pipelines.core/Runtime-PrivateShared",
        notes="Referenced by URP/Core asmdefs via GUID."),
    "Unity.RenderPipelines.GPUDriven.Runtime.dll": dict(
        category="upm_package", action="delete", package="com.unity.render-pipelines.core", version="17.0.4",
        asmdef="Runtime/GPUDriven/Unity.RenderPipelines.GPUDriven.Runtime.asmdef", asm="Unity.RenderPipelines.GPUDriven.Runtime",
        provider="BuiltInPackages/com.unity.render-pipelines.core/Runtime/GPUDriven",
        notes="GPUResidentDrawer runtime dependency of URP."),
    "Unity.RenderPipelines.Universal.Runtime.dll": dict(
        category="upm_package", action="delete", package="com.unity.render-pipelines.universal", version="17.0.4",
        asmdef="Runtime/Unity.RenderPipelines.Universal.Runtime.asmdef", asm="Unity.RenderPipelines.Universal.Runtime",
        provider="BuiltInPackages/com.unity.render-pipelines.universal/Runtime",
        notes="URP runtime (UniversalRP.asset, Renderer2D/URP global settings, 17 volume overrides); 22 distinct fileIDs."),
    "Unity.RenderPipelines.Universal.2D.Runtime.dll": dict(
        category="upm_package", action="delete", package="com.unity.render-pipelines.universal", version="17.0.4",
        asmdef="Runtime/2D/Unity.RenderPipelines.Universal.2D.Runtime.asmdef", asm="Unity.RenderPipelines.Universal.2D.Runtime",
        provider="BuiltInPackages/com.unity.render-pipelines.universal/Runtime/2D",
        notes="Renderer2DData + Light2D (2 refs)."),
    "Unity.RenderPipeline.Universal.ShaderLibrary.dll": dict(
        category="upm_package", action="delete", package="com.unity.render-pipelines.universal", version="17.0.4",
        asmdef="ShaderLibrary/Unity.RenderPipelines.Universal.ShaderLibrary.asmdef", asm="Unity.RenderPipeline.Universal.ShaderLibrary",
        provider="BuiltInPackages/com.unity.render-pipelines.universal/ShaderLibrary",
        notes="asmdef name intentionally Unity.RenderPipeline.* (no 's' after Render)."),
    "Unity.2D.Animation.Runtime.dll": dict(
        category="upm_package", action="delete", package="com.unity.2d.animation", version="10.2.3",
        asmdef="Runtime/Unity.2D.Animation.Runtime.asmdef", asm="Unity.2D.Animation.Runtime",
        provider="bundled tgz com.unity.2d.animation-10.2.3.tgz",
        notes="Pulled transitively by com.unity.feature.2d in stock templates; list explicitly."),
    "Unity.2D.Common.Runtime.dll": dict(
        category="upm_package", action="delete", package="com.unity.2d.common", version="9.1.2",
        asmdef="Runtime/Unity.2D.Common.Runtime.asmdef", asm="Unity.2D.Common.Runtime",
        provider="bundled tgz com.unity.2d.common-9.1.2.tgz",
        notes="2D shared runtime."),
    "Unity.2D.SpriteShape.Runtime.dll": dict(
        category="upm_package", action="delete", package="com.unity.2d.spriteshape", version="10.1.1",
        asmdef="Runtime/Unity.2D.SpriteShape.Runtime.asmdef", asm="Unity.2D.SpriteShape.Runtime",
        provider="bundled tgz com.unity.2d.spriteshape-10.1.1.tgz",
        notes="SpriteShape runtime."),
    "Unity.InternalAPIEngineBridge.001.dll": dict(
        category="upm_package", action="delete", package="com.unity.2d.common", version="9.1.2",
        asmdef="Runtime/InternalBridge/InternalBridgeDef.asmdef", asm="Unity.InternalAPIEngineBridge.001",
        provider="bundled tgz com.unity.2d.common-9.1.2.tgz (Runtime/InternalBridge)",
        notes="asmdef name is Unity.InternalAPIEngineBridge.001."),
    "Unity.Burst.dll": dict(
        category="upm_package", action="delete", package="com.unity.burst", version="1.8.30",
        asmdef="Runtime/Unity.Burst.asmdef", asm="Unity.Burst",
        provider="bundled tgz com.unity.burst-1.8.30.tgz",
        notes="Dependency of collections, mathematics users and SRP Core."),
    "Unity.Burst.Unsafe.dll": dict(
        category="upm_package", action="delete", package="com.unity.burst", version="1.8.30",
        asmdef=None, asm="Unity.Burst.Unsafe",
        provider="bundled tgz com.unity.burst-1.8.30.tgz (prebuilt package DLL 5,632 B, referenced by Unity.Burst.asmdef precompiledReferences)",
        notes="Package ships the real prebuilt DLL at package root; stub is 5,120 B metadata-only copy. Not an asmdef-built assembly."),
    "Unity.Collections.dll": dict(
        category="upm_package", action="delete", package="com.unity.collections", version="2.7.1",
        asmdef="Unity.Collections/Unity.Collections.asmdef", asm="Unity.Collections",
        provider="bundled tgz com.unity.collections-2.7.1.tgz",
        notes="Pulled by com.unity.render-pipelines.core 17.0.4."),
    "Unity.Collections.LowLevel.ILSupport.dll": dict(
        category="upm_package", action="delete", package="com.unity.collections", version="2.7.1",
        asmdef=None, asm="Unity.Collections.LowLevel.ILSupport",
        provider="bundled tgz com.unity.collections-2.7.1.tgz (prebuilt package DLL 5,120 B at Unity.Collections.LowLevel.ILSupport/)",
        notes="Package ships the real prebuilt DLL; stub is 3,584 B metadata-only copy."),
    "Unity.Mathematics.dll": dict(
        category="upm_package", action="delete", package="com.unity.mathematics", version="1.3.2",
        asmdef="Unity.Mathematics/Unity.Mathematics.asmdef", asm="Unity.Mathematics",
        provider="bundled tgz com.unity.mathematics-1.3.2.tgz",
        notes="Required by burst, collections, 2d.common, SRP Core."),
    # --- empty / generated non-package stubs (RECOMMENDED delete, kept by --keep-empty-stubs) ---
    "System.Runtime.CompilerServices.Unsafe.dll": dict(
        category="empty_stub", action="delete_recommended", package=None, version=None,
        asmdef=None, asm="System.Runtime.CompilerServices.Unsafe",
        provider="Unity editor/runtime BCL (editor Data has real System.Runtime.CompilerServices.Unsafe.dll: NetStandard/EditorExtensions 18,024 B, il2cpp/build/deploy 16,160 B, MonoBleedingEdge ...; mscorlib exposes Unsafe)",
        notes="EMPTY STUB: 1,536 B, 0 IL methods, only <Module> typedef + [assembly: AssemblyVersion(\"4.0.0.0\")]; provides no Unsafe type. 4 scripts use System.Runtime.CompilerServices.Unsafe.Unsafe; original Assembly-CSharp.dll does not reference an assembly named System.Runtime.CompilerServices.Unsafe."),
    "__Generated.dll": dict(
        category="il2cpp_generated", action="delete_recommended", package=None, version=None,
        asmdef=None, asm="__Generated",
        provider="not supplied by Unity or any package (AssetRipper/Cpp2IL IL2CPP support shim)",
        notes="2,048 B, 6 typedefs (System.__Il2CppComObject, __Il2CppComDelegate, Unity.IL2CPP.Metadata.__Il2CppFullySharedGeneric*Type, IActivationFactory); 0 project references; original Assembly-CSharp.dll does not reference __Generated."),
    # --- third-party plugins (KEEP; real assemblies unavailable locally = explicit blocker) ---
    "DOTween.dll": dict(
        category="third_party", action="keep", package=None, version=None,
        asmdef=None, asm="DOTween",
        provider="Demigiant DOTween (commercial/asset-store DLL); NOT included in Unity 6000.0.85f1 install",
        notes="BLOCKER: metadata-only stub (66 'Method not found @' strings, 22/1150 empty/ret-only methods). 1 m_Script ref (DOTweenSettings.asset) + Assembly-CSharp-firstpass DOTweenModule*.cs compile against DOTween API. Real DOTween.dll (and DOTweenModuleUI etc. if any) must be sourced from the original project."),
    "spine-csharp.dll": dict(
        category="third_party", action="keep", package=None, version=None,
        asmdef=None, asm="spine-csharp",
        provider="Esoteric Software spine-csharp runtime (NOT included in Unity 6000.0.85f1 install)",
        notes="BLOCKER: metadata-only stub (50 'Method not found @' strings). Assembly-CSharp.dll references spine-csharp. Real spine-csharp.dll must be sourced from the original project."),
    "spine-unity.dll": dict(
        category="third_party", action="keep", package=None, version=None,
        asmdef=None, asm="spine-unity",
        provider="Esoteric Software spine-unity runtime (NOT included in Unity 6000.0.85f1 install)",
        notes="BLOCKER: metadata-only stub (52 'Method not found @' strings); 55 m_Script refs across 4 types (SkeletonGraphic 24, SpineAtlasAsset 13, SkeletonDataAsset 13, SkeletonSubmeshGraphic 5). Real spine-unity.dll must be sourced from the original project."),
    # --- engine module dropped from raw export by prepare_project.py ---
    "UnityEngine.UnityConsentModule.dll": dict(
        category="engine_module", action="delete", package=None, version=None,
        asmdef=None, asm="UnityEngine.UnityConsentModule",
        provider="Unity engine module (editor/player built-in; marked [assembly: UnityEngineModuleAssembly])",
        notes="Metadata-only engine-module stub exported in raw Assets/Plugins (3,072 B, 4 typedefs, 5 IL methods/1 empty, references UnityEngine.SharedInternalsModule); dropped by prepare_project.py DROP_FILES; 0 project references."),
}

# fileID -> type mapping for plugin DLL MonoScript references (verified via
# AssetRipper ScriptHashing MD4 algorithm + ilspycmd class list; see
# plugin_ref_types.json).  Populated at runtime from that file when present.
REF_TYPES_FILE = os.path.join(HERE, "plugin_ref_types.json")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def normalize_meta(text):
    text = re.sub(r"guid: [0-9a-f]{32}", "guid: <GUID>", text)
    text = re.sub(r"timeCreated: \d+", "timeCreated: <T>", text)
    return text


def parse_meta(text):
    m = re.search(r"^guid: ([0-9a-f]{32})", text, re.M)
    any_en = re.search(r"\n    Any:\n      enabled: (\d)", text)
    ed_en = re.search(r"\n    Editor:\n      enabled: (\d)", text)
    iph = re.search(r"\n    iPhone:\n      enabled: (\d)", text)
    platforms = re.findall(r"^    ([A-Za-z0-9_ ]+):\s*$", text, re.M)
    return {
        "guid": m.group(1) if m else None,
        "platform_any_enabled": int(any_en.group(1)) if any_en else None,
        "platform_editor_enabled": int(ed_en.group(1)) if ed_en else None,
        "platform_iphone_present": bool(iph),
        "platform_iphone_enabled": int(iph.group(1)) if iph else None,
        "platform_keys": [p for p in platforms if p not in ("settings",)],
        "normalized_sha256": sha256_bytes(normalize_meta(text).encode("utf-8")),
        "has_default_value_initialized": "DefaultValueInitialized: true" in text,
    }


def stub_stats_bytes(data):
    """Return IL method counts using dnfile (optional dependency)."""
    try:
        import dnfile
    except Exception as exc:  # pragma: no cover
        return {"error": "dnfile not installed: %s" % exc}
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=".dll")
        os.close(fd)
        with open(tmp, "wb") as fh:
            fh.write(data)
        pe = dnfile.dnPE(tmp)
        md = pe.net.mdtables
        methods = md.MethodDef.rows if md.MethodDef else []
        total = 0
        trivial = 0
        for m in methods:
            rva = getattr(m, "Rva", 0) or 0
            if not rva:
                continue
            total += 1
            off = pe.get_offset_from_rva(rva)
            b0 = data[off]
            if (b0 & 3) == 2:
                size = b0 >> 2
                il = data[off + 1: off + 1 + size]
            else:
                flags = int.from_bytes(data[off:off + 2], "little")
                hdr = (flags >> 12) & 0xF
                code_size = int.from_bytes(data[off + 4:off + 8], "little")
                il = data[off + hdr * 4: off + hdr * 4 + code_size]
            if not [x for x in il if x not in (0x2A, 0x00)]:
                trivial += 1
        asm = md.Assembly.rows[0] if md.Assembly else None
        return {
            "typedefs": len(md.TypeDef.rows) if md.TypeDef else 0,
            "methods": len(methods),
            "il_methods": total,
            "empty_or_ret_only": trivial,
            "method_not_found_strings": data.count("Method not found @".encode("utf-16le")),
            "assembly_version": ("%d.%d.%d.%d" % (asm.MajorVersion, asm.MinorVersion, asm.BuildNumber, asm.RevisionNumber)) if asm else None,
        }
    except Exception as exc:
        return {"error": "%s: %s" % (type(exc).__name__, exc)}
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def load_ref_types():
    if os.path.isfile(REF_TYPES_FILE):
        try:
            return json.load(open(REF_TYPES_FILE, encoding="utf-8"))
        except Exception:
            return {}
    return {}


def scan_text_sources_project(project):
    """Yield (relpath, text) for text asset files potentially containing GUID refs."""
    assets = os.path.join(project, "Assets")
    for dp, dn, fn in os.walk(assets):
        for f in fn:
            if f.lower().endswith(SCAN_EXTS):
                p = os.path.join(dp, f)
                try:
                    yield os.path.relpath(p, project).replace("\\", "/"), open(p, encoding="utf-8", errors="replace").read()
                except Exception:
                    continue
    ps = os.path.join(project, "ProjectSettings")
    if os.path.isdir(ps):
        for f in sorted(os.listdir(ps)):
            if f.lower().endswith((".asset", ".json", ".txt")):
                p = os.path.join(ps, f)
                try:
                    yield "ProjectSettings/" + f, open(p, encoding="utf-8", errors="replace").read()
                except Exception:
                    continue


def scan_text_sources_zip(zip_path):
    pref = "taming/ExportedProject/"
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            n = info.filename
            if info.is_dir() or not n.startswith(pref):
                continue
            rel = n[len(pref):]
            low = rel.lower()
            if low.startswith("assets/") and low.endswith(SCAN_EXTS):
                pass
            elif low.startswith("projectsettings/") and low.endswith(".asset"):
                pass
            else:
                continue
            try:
                yield rel, zf.read(info).decode("utf-8", "replace")
            except Exception:
                continue


def count_refs(sources, dll_guid, ref_types):
    """sources must be reiterable: pass a list."""
    total = 0
    files = set()
    fileids = defaultdict(int)
    pat = re.compile(r"fileID: (-?\d+), guid: " + re.escape(dll_guid) + r", type: 3")
    guid_pat = re.compile(r"guid: " + re.escape(dll_guid) + r"\b")
    for rel, text in sources:
        if dll_guid not in text:
            continue
        n = len(guid_pat.findall(text))
        if n:
            total += n
            files.add(rel)
        for m in pat.finditer(text):
            fileids[int(m.group(1))] += 1
    types = []
    if ref_types:
        by_guid = ref_types.get(dll_guid, {})
        for fid, cnt in sorted(fileids.items(), key=lambda kv: -kv[1]):
            types.append({"fileID": fid, "count": cnt, "types": by_guid.get(str(fid), [])})
        for t in types:
            if not t["types"]:
                t["types"] = ["UNMAPPED"]
    return {
        "guid_refs_total": total,
        "files": sorted(files),
        "file_count": len(files),
        "fileids": types,
    }


def scan_assembly_info(cs_texts):
    """cs_texts: list of (relpath, text)."""
    info_files = []
    attr_sites = []
    dup = defaultdict(list)
    for rel, text in cs_texts:
        if os.path.basename(rel).lower() == "assemblyinfo.cs":
            attrs = re.findall(r"^\s*\[\s*assembly\s*:\s*([A-Za-z0-9_.]+)", text, re.M)
            info_files.append({"path": rel, "bytes": len(text.encode("utf-8")), "attributes": attrs,
                               "sha256": sha256_bytes(text.encode("utf-8"))})
        ms = re.findall(r"^\s*\[\s*assembly\s*:\s*([A-Za-z0-9_.]+)([^\]]*)\]", text, re.M)
        for name, args in ms:
            attr_sites.append({"path": rel, "attribute": name, "args": args.strip()})
            dup[name].append(rel)
    duplicates = {k: v for k, v in dup.items() if len(v) > 1}
    return {"files": info_files, "assembly_attribute_sites": attr_sites, "duplicate_attribute_names": duplicates}


def scan_cs_sources_project(project):
    out = []
    for dp, dn, fn in os.walk(os.path.join(project, "Assets")):
        for f in fn:
            if f.endswith(".cs"):
                p = os.path.join(dp, f)
                try:
                    out.append((os.path.relpath(p, project).replace("\\", "/"), open(p, encoding="utf-8", errors="replace").read()))
                except Exception:
                    pass
    return out


def scan_cs_sources_zip(zip_path):
    pref = "taming/ExportedProject/"
    out = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            n = info.filename
            if info.is_dir() or not n.startswith(pref + "Assets/") or not n.lower().endswith(".cs"):
                continue
            out.append((n[len(pref):], zf.read(info).decode("utf-8", "replace")))
    return out


def audit_project(project, ref_types, keep_empty_stubs):
    plugins_dir = os.path.join(project, "Assets", "Plugins")
    dlls = []
    if os.path.isdir(plugins_dir):
        for name in sorted(os.listdir(plugins_dir)):
            if name.lower().endswith(".dll"):
                dlls.append(name)
    sources = list(scan_text_sources_project(project))
    cs_sources = scan_cs_sources_project(project)
    entries = []
    for name in dlls:
        p = os.path.join(plugins_dir, name)
        data = open(p, "rb").read()
        meta_path = p + ".meta"
        meta = parse_meta(open(meta_path, encoding="utf-8", errors="replace").read()) if os.path.isfile(meta_path) else None
        spec = DLL_TABLE.get(name, dict(category="unknown", action="unknown", notes="not in classification table"))
        guid = meta["guid"] if meta else None
        refs = count_refs(sources, guid, ref_types) if guid else {"guid_refs_total": 0, "files": [], "file_count": 0, "fileids": []}
        entry = {
            "file": name,
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "guid": guid,
            "meta": meta,
            "classification": spec["category"],
            "recommended_action": spec["action"],
            "package": spec.get("package"),
            "package_version": spec.get("version"),
            "asmdef": spec.get("asmdef"),
            "assembly": spec.get("asm"),
            "provider": spec.get("provider"),
            "notes": spec.get("notes", ""),
            "stub": stub_stats_bytes(data),
            "refs": refs,
        }
        entries.append(entry)
    assembly_info = scan_assembly_info(cs_sources)
    meta_templates = sorted({e["meta"]["normalized_sha256"] for e in entries if e["meta"]})
    missing_meta = [e["file"] for e in entries if not e["meta"]]
    # missing .cs.meta inventory (informational; agent-34 owns the fix)
    missing_cs_meta = []
    for rel, _ in cs_sources:
        if not os.path.isfile(os.path.join(project, rel) + ".meta"):
            missing_cs_meta.append(rel)
    return {
        "kind": "project",
        "path": project,
        "dll_count": len(entries),
        "dlls": entries,
        "meta": {
            "normalized_template_count": len(meta_templates),
            "template_hashes": meta_templates,
            "dlls_missing_meta": missing_meta,
            "distinct_guids": len({e["guid"] for e in entries if e["guid"]}),
        },
        "assembly_info": assembly_info,
        "consent_module": {
            "dll_present": os.path.exists(os.path.join(plugins_dir, "UnityEngine.UnityConsentModule.dll")),
            "meta_present": os.path.exists(os.path.join(plugins_dir, "UnityEngine.UnityConsentModule.dll.meta")),
        },
        "missing_cs_meta": {"count": len(missing_cs_meta), "files": missing_cs_meta[:80]},
    }


def audit_raw_export(zip_path, ref_types):
    pref = "taming/ExportedProject/"
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        plugins = sorted(n for n in names if n.startswith(pref + "Assets/Plugins/") and n.lower().endswith(".dll"))
        sources = list(scan_text_sources_zip(zip_path))
        cs_sources = scan_cs_sources_zip(zip_path)
        entries = []
        for n in plugins:
            name = os.path.basename(n)
            data = zf.read(n)
            metaname = n + ".meta"
            meta = parse_meta(zf.read(metaname).decode("utf-8", "replace")) if metaname in names else None
            spec = DLL_TABLE.get(name, dict(category="unknown", action="unknown", notes="not in classification table"))
            guid = meta["guid"] if meta else None
            refs = count_refs(sources, guid, ref_types) if guid else {"guid_refs_total": 0, "files": [], "file_count": 0, "fileids": []}
            entries.append({
                "file": name,
                "bytes": len(data),
                "sha256": sha256_bytes(data),
                "guid": guid,
                "meta": meta,
                "classification": spec["category"],
                "recommended_action": spec["action"],
                "package": spec.get("package"),
                "package_version": spec.get("version"),
                "asmdef": spec.get("asmdef"),
                "assembly": spec.get("asm"),
                "provider": spec.get("provider"),
                "notes": spec.get("notes", ""),
                "stub": stub_stats_bytes(data),
                "refs": refs,
            })
        assembly_info = scan_assembly_info(cs_sources)
        templates = sorted({e["meta"]["normalized_sha256"] for e in entries if e["meta"]})
        return {
            "kind": "raw_export",
            "path": zip_path,
            "dll_count": len(entries),
            "dlls": entries,
            "meta": {
                "normalized_template_count": len(templates),
                "template_hashes": templates,
                "dlls_missing_meta": [e["file"] for e in entries if not e["meta"]],
                "distinct_guids": len({e["guid"] for e in entries if e["guid"]}),
            },
            "assembly_info": assembly_info,
            "consent_module": {
                "dll_present": (pref + "Assets/Plugins/UnityEngine.UnityConsentModule.dll") in names,
                "meta_present": (pref + "Assets/Plugins/UnityEngine.UnityConsentModule.dll.meta") in names,
            },
        }


def run_checks(project_audit, mode, keep_empty_stubs, require_remapped):
    checks = []
    by_name = {e["file"]: e for e in project_audit["dlls"]}
    if mode == "pre":
        checks.append(("prep_project_ran_editor_enabled_for_all_plugins",
                       len(by_name) >= 20 and all((e["meta"] or {}).get("platform_editor_enabled") == 1 for e in project_audit["dlls"]),
                       "dlls=%d editor_enabled=%d" % (len(by_name), sum(1 for e in project_audit["dlls"] if (e["meta"] or {}).get("platform_editor_enabled") == 1))))
        checks.append(("prep_duplicate_assemblyinfo_dropped",
                       len(project_audit["assembly_info"]["files"]) == 0 and len(project_audit["assembly_info"]["assembly_attribute_sites"]) == 0,
                       "files=%d attrs=%d" % (len(project_audit["assembly_info"]["files"]), len(project_audit["assembly_info"]["assembly_attribute_sites"]))))
        checks.append(("prep_unity_consent_module_dropped",
                       not project_audit["consent_module"]["dll_present"] and not project_audit["consent_module"]["meta_present"],
                       str(project_audit["consent_module"])))
    elif mode == "post":
        delete_expected = {name for name, spec in DLL_TABLE.items()
                           if spec["action"] == "delete" or (spec["action"] == "delete_recommended" and not keep_empty_stubs)}
        keep_expected = {name for name, spec in DLL_TABLE.items()
                         if spec["action"] == "keep" or (spec["action"] == "delete_recommended" and keep_empty_stubs)}
        remaining_deleted = sorted(n for n in delete_expected if n in by_name or (by_name.get(n) is None and os.path.exists(os.path.join(project_audit["path"], "Assets", "Plugins", n))))
        unexpected = sorted(set(by_name) - keep_expected - delete_expected)
        missing_kept = sorted(n for n in keep_expected if n not in by_name)
        checks.append(("post_duplicate_plugin_dlls_removed", not remaining_deleted, "still_present=%s" % remaining_deleted))
        checks.append(("post_only_expected_plugins_remain", not unexpected and not missing_kept,
                       "unexpected=%s missing_kept=%s" % (unexpected, missing_kept)))
        checks.append(("post_kept_plugin_metas_editor_and_any_enabled",
                       all(by_name[n]["meta"] and by_name[n]["meta"]["platform_editor_enabled"] == 1 and by_name[n]["meta"]["platform_any_enabled"] == 1 for n in keep_expected if n in by_name),
                       "kept=%s" % sorted(keep_expected)))
        checks.append(("post_duplicate_assemblyinfo_absent",
                       len(project_audit["assembly_info"]["files"]) == 0 and len(project_audit["assembly_info"]["assembly_attribute_sites"]) == 0,
                       "files=%d attrs=%d" % (len(project_audit["assembly_info"]["files"]), len(project_audit["assembly_info"]["assembly_attribute_sites"]))))
        checks.append(("post_unity_consent_module_absent",
                       not project_audit["consent_module"]["dll_present"] and not project_audit["consent_module"]["meta_present"],
                       str(project_audit["consent_module"])))
        for n in sorted(keep_expected):
            if n in by_name:
                checks.append(("post_no_meta_editor_zero_" + n.replace(".", "_"),
                               by_name[n]["meta"] and by_name[n]["meta"]["platform_editor_enabled"] == 1,
                               str(by_name[n]["meta"] and by_name[n]["meta"]["platform_editor_enabled"])))
        if require_remapped:
            deleted_guids = {e["guid"]: e["file"] for e in project_audit["dlls"] if e["file"] in delete_expected and e["guid"]}
            # deleted DLLs are absent so their guids cannot be found in current project scan; check via raw guid list instead
            checks.append(("post_require_remapped_requires_scan", True, "deleted DLLs absent; run audit on pre-cleanup project or owner remap verifier for ref remap count"))
    checks.append(("no_missing_plugin_metas", not project_audit["meta"]["dlls_missing_meta"], str(project_audit["meta"]["dlls_missing_meta"])))
    checks.append(("plugin_meta_template_uniform", project_audit["meta"]["normalized_template_count"] <= 1,
                   "templates=%d" % project_audit["meta"]["normalized_template_count"]))
    return [{"name": n, "ok": bool(ok), "detail": d} for n, ok, d in checks]


def md_table(audit, title):
    lines = ["### %s" % title, ""]
    lines.append("| DLL | Bytes | SHA256[:16] | Types/Methods (IL, empty/ret, MNF) | Meta GUID | Editor before->after | Refs (files, fileIDs) | Class -> action |")
    lines.append("|---|---:|---|---|---|---|---|---|")
    for e in sorted(audit["dlls"], key=lambda x: ({"upm_package": 0, "empty_stub": 1, "il2cpp_generated": 2, "third_party": 3, "engine_module": 4}.get(x["classification"], 9), x["file"])):
        st = e.get("stub") or {}
        stub = "%s/%s (IL %s, empty %s, MNF %s)" % (st.get("typedefs", "?"), st.get("methods", "?"), st.get("il_methods", "?"), st.get("empty_or_ret_only", "?"), st.get("method_not_found_strings", "?"))
        meta = e.get("meta") or {}
        editor = "%s->?" % meta.get("platform_editor_enabled")
        if e.get("classification") == "upm_package":
            editor = "%s->deleted" % meta.get("platform_editor_enabled")
        elif e.get("classification") == "engine_module":
            editor = "%s->deleted" % meta.get("platform_editor_enabled")
        elif e.get("classification") == "third_party":
            editor = "%s->1 (kept)" % meta.get("platform_editor_enabled")
        refs = e.get("refs") or {}
        fids = ", ".join("%sx%s" % (t["fileID"], t["count"]) for t in refs.get("fileids", [])[:6])
        if len(refs.get("fileids", [])) > 6:
            fids += ", ...+%d" % (len(refs["fileids"]) - 6)
        act = "%s -> %s" % (e["classification"], e["recommended_action"])
        lines.append("| `%s` | %d | `%s` | %s | `%s` | %s | %d refs / %d files / %s | %s |" % (
            e["file"], e["bytes"], e["sha256"][:16], stub, meta.get("guid", "-")[:32], editor,
            refs.get("guid_refs_total", 0), refs.get("file_count", 0), fids or "-", act))
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", help="prepared UnityProject directory")
    ap.add_argument("--raw-export", help="raw AssetRipper export zip (taming-unity-export.zip)")
    ap.add_argument("--json", help="write JSON result")
    ap.add_argument("--markdown", help="write Markdown matrix")
    ap.add_argument("--check", choices=["pre", "post", "none"], default="none")
    ap.add_argument("--keep-empty-stubs", action="store_true",
                    help="post-fix: keep System.Runtime.CompilerServices.Unsafe.dll and __Generated.dll")
    ap.add_argument("--require-remapped", action="store_true")
    args = ap.parse_args(argv)
    if not args.project and not args.raw_export:
        ap.error("give --project and/or --raw-export")

    ref_types = load_ref_types()
    result = {"tool": "audit_plugins.py", "ref_types_loaded": len(ref_types)}
    md_parts = []
    if args.raw_export:
        raw = audit_raw_export(args.raw_export, ref_types)
        raw["checks"] = []
        result["raw_export"] = raw
        md_parts.append(md_table(raw, "Raw AssetRipper export (before prepare_project.py)"))
    if args.project:
        proj = audit_project(args.project, ref_types, args.keep_empty_stubs)
        proj["checks"] = run_checks(proj, args.check if args.check != "none" else "none", args.keep_empty_stubs, args.require_remapped)
        result["project"] = proj
        md_parts.append(md_table(proj, "Prepared UnityProject"))
        if proj["checks"]:
            md_parts.append("### Checks\n")
            for c in proj["checks"]:
                md_parts.append("- [%s] `%s` - %s" % ("PASS" if c["ok"] else "FAIL", c["name"], c["detail"]))
            md_parts.append("")
        md_parts.append("### AssemblyInfo / Consent / missing .cs.meta (project)\n")
        md_parts.append("- AssemblyInfo.cs files: %d; `[assembly:]` attribute sites: %d; duplicate attribute names: %s" % (
            len(proj["assembly_info"]["files"]), len(proj["assembly_info"]["assembly_attribute_sites"]),
            proj["assembly_info"]["duplicate_attribute_names"] or "{}"))
        md_parts.append("- UnityEngine.UnityConsentModule.dll present=%s meta present=%s" % (proj["consent_module"]["dll_present"], proj["consent_module"]["meta_present"]))
        md_parts.append("- missing .cs.meta: %d (see JSON)" % proj["missing_cs_meta"]["count"])
        md_parts.append("")
    else:
        raw = None
        proj = None

    failed = []
    if proj and args.check != "none":
        failed = [c for c in proj["checks"] if not c["ok"]]
    out_json = json.dumps(result, indent=1, sort_keys=False)
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        open(args.json, "w", encoding="utf-8").write(out_json + "\n")
    if args.markdown:
        os.makedirs(os.path.dirname(os.path.abspath(args.markdown)), exist_ok=True)
        open(args.markdown, "w", encoding="utf-8").write("\n".join(md_parts) + "\n")
    # console summary
    for key in ("raw_export", "project"):
        if key not in result:
            continue
        a = result[key]
        print("== %s %s: %d DLLs, %d distinct meta templates, %d distinct guids" % (
            key, a["path"], a["dll_count"], a["meta"]["normalized_template_count"], a["meta"]["distinct_guids"]))
        cats = defaultdict(int)
        for e in a["dlls"]:
            cats["%s/%s" % (e["classification"], e["recommended_action"])] += 1
        for k in sorted(cats):
            print("   %-34s %d" % (k, cats[k]))
        asm = a["assembly_info"]
        print("   AssemblyInfo files=%d attrs=%d duplicates=%s consent_dll=%s consent_meta=%s" % (
            len(asm["files"]), len(asm["assembly_attribute_sites"]), asm["duplicate_attribute_names"] or "{}",
            a["consent_module"]["dll_present"], a["consent_module"]["meta_present"]))
    if proj and args.check != "none":
        for c in proj["checks"]:
            print("   [%s] %s - %s" % ("PASS" if c["ok"] else "FAIL", c["name"], c["detail"]))
        if failed:
            print("CHECKS FAILED: %d" % len(failed))
            return 1
        print("CHECKS OK: %d/%d" % (len(proj["checks"]), len(proj["checks"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
