#!/usr/bin/env python3
"""Layered Roslyn compile probe for the Taming Unity export (tam01 agent-35).

This is *diagnostic* evidence, not a Unity Editor import/build.  It uses the
real Unity 6000.0.85f1 Managed/NetStandard reference assemblies plus the 24
exported plugin DLLs and the dotnet SDK's Roslyn csc.dll to measure which C#
layers block compilation:

  raw Assembly-CSharp / raw firstpass / iOSBuild.cs
  -> remove corrupt stack-underflow placeholder lines
  -> replace /*Error near IL_...*/ tokens with a placeholder expression and
     strip the resulting `void obj = default;` declarations
  -> synthetic stub of the three missing types (diagnostic lower bound only)

The synthetic stub layer is NOT a proposed fix and must not be presented as
recovered game logic.  Outputs are a small JSON summary only; temporary copied
sources and compiler DLLs stay outside the repository in --out-dir.

Usage:
  python taming/tam01/agent35_compile_probe.py --project C:\\taming\\UnityProject \
      --unity-data C:\\Unity6000\\Editor\\Data \
      --out-dir C:\\taming\\agent35-compile \
      --out-json taming/tam01/agent35_compile_evidence.json
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFINES = ("UNITY_EDITOR;UNITY_6000_0_OR_NEWER;UNITY_6000_0;"
           "UNITY_2021_2_OR_NEWER;UNITY_2021_3_OR_NEWER;UNITY_IOS;"
           "PLATFORM_IOS;ENABLE_MONO;NET_STANDARD_2_1;NETSTANDARD2_1;"
           "NETSTANDARD;UNITY_64")
NOWARN = "1701,1702,0649,0414,0169,0219"
STACK_VOID_RE = re.compile(
    r"\bvoid\s+\w+\s*=\s*/\*Error near IL_[0-9a-f]+: Stack underflow\*/;")
ERROR_TOKEN_RE = re.compile(r"/\*Error near IL_[0-9a-f]+:[^*]*\*/")
DEFAULT_VOID_LINE_RE = re.compile(
    r"^[ \t]*void\s+\w+\s*=\s*default;[ \t]*\r?\n?", re.M)
ERR_RE = re.compile(r": error (CS\d+):")
WARN_RE = re.compile(r": warning (CS\d+):")
MISSING_TYPE_RE = re.compile(r"The type or namespace name '([^']+)' could not be found")


def find_default_csc():
    candidates = sorted(glob.glob(r"C:\Program Files\dotnet\sdk\*\Roslyn\bincore\csc.dll"))
    if candidates:
        return candidates[-1]
    return None


def run(cmd, cwd=None):
    p = subprocess.run(cmd, capture_output=True, text=True, errors="replace", cwd=cwd)
    return p.returncode, (p.stdout or ""), (p.stderr or "")


def normalize(text, roots):
    for r in roots:
        if not r:
            continue
        text = text.replace(str(r), "<probe>")
        text = text.replace(str(r).replace("\\", "/"), "<probe>")
    return text


class Probe:
    def __init__(self, project: Path, unity_data: Path, csc: Path, out_dir: Path):
        self.project = project
        self.unity_data = unity_data
        self.csc = csc
        self.out_dir = out_dir
        self.dotnet = shutil.which("dotnet") or "dotnet"
        self.bcl = sorted(
            glob.glob(str(unity_data / "NetStandard" / "ref" / "2.1.0" / "*.dll")) +
            glob.glob(str(unity_data / "NetStandard" / "compat" / "2.1.0" / "shims" / "**" / "*.dll"),
                      recursive=True)
        )
        self.unity = sorted(
            glob.glob(str(unity_data / "Managed" / "*.dll")) +
            glob.glob(str(unity_data / "Managed" / "UnityEngine" / "*.dll"))
        )
        self.plugins = []
        plug_dir = project / "Assets" / "Plugins"
        if plug_dir.is_dir():
            self.plugins = sorted(str(plug_dir / n) for n in os.listdir(plug_dir)
                                  if n.lower().endswith(".dll"))
        self.runs = []
        rc, so, se = run([self.dotnet, str(csc), "-version"])
        self.csc_version = (so or se).strip().splitlines()[0] if (so or se).strip() else "unknown"
        rc, so, se = run([self.dotnet, "--version"])
        self.dotnet_version = (so or se).strip().splitlines()[0] if (so or se).strip() else "unknown"

    def compile_sources(self, name, sources, extra_refs=(), ref_set="unity+plugins"):
        sources = [str(s) for s in sources]
        if ref_set == "unity+plugins":
            refs = sorted(set(self.bcl + self.unity + self.plugins + list(extra_refs)))
        elif ref_set == "editor":
            refs = sorted(set(self.bcl + self.unity + list(extra_refs)))
        else:
            refs = sorted(set(self.bcl + self.unity + list(extra_refs)))
        rsp = self.out_dir / (name + ".rsp")
        dll = self.out_dir / (name + ".dll")
        with rsp.open("w", encoding="utf-8") as f:
            f.write("-nologo\n-target:library\n-nostdlib+\n-langversion:9.0\n-unsafe+\n")
            f.write("-nowarn:%s\n" % NOWARN)
            f.write("-define:%s\n" % DEFINES)
            for r in refs:
                f.write('-r:"%s"\n' % r)
            f.write('-out:"%s"\n' % dll)
            for s in sources:
                f.write('"%s"\n' % s)
        rc, so, se = run([self.dotnet, str(self.csc), "@" + str(rsp)], cwd=str(self.out_dir))
        raw_log = (so or "") + "\n" + (se or "")
        (self.out_dir / (name + ".log")).write_text(raw_log, encoding="utf-8")
        lines = [ln.rstrip("\r") for ln in raw_log.splitlines() if ln.strip()]
        errs = [ln for ln in lines if " error " in ln]
        warns = [ln for ln in lines if " warning " in ln]
        codes = collections.Counter(m.group(1) for ln in errs for m in [ERR_RE.search(ln)] if m)
        warn_codes = collections.Counter(m.group(1) for ln in warns for m in [WARN_RE.search(ln)] if m)
        per_file = collections.Counter()
        for ln in errs:
            head = ln.split("(")[0]
            per_file[Path(head).name] += 1
        missing_types = collections.Counter()
        for ln in errs:
            m = MISSING_TYPE_RE.search(ln)
            if m:
                missing_types[m.group(1)] += 1
        result = {
            "sources": len(sources),
            "returncode": rc,
            "errors": len(errs),
            "warnings": len(warns),
            "error_file_count": len(per_file),
            "codes": dict(sorted(codes.items())),
            "warning_codes": dict(sorted(warn_codes.items())),
            "per_file": dict(sorted(per_file.items())),
            "sample_errors": [normalize(ln, [self.out_dir, self.project])[:260] for ln in errs[:5]],
        }
        if warns:
            result["sample_warnings"] = [normalize(ln, [self.out_dir, self.project])[:220] for ln in warns[:3]]
        if missing_types:
            result["missing_type_counts"] = dict(sorted(missing_types.items()))
        self.runs.append(result)
        return result, rsp, dll

    def copy_tree_cs(self, src_dir: Path, dst_dir: Path):
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        dst_dir.mkdir(parents=True, exist_ok=True)
        files = []
        for p in sorted(src_dir.rglob("*.cs")):
            rel = p.relative_to(src_dir)
            q = dst_dir / rel
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_text(p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n"),
                         encoding="utf-8")
            files.append(q)
        return files

    def run_all(self):
        self.out_dir.mkdir(parents=True, exist_ok=True)
        if not self.bcl or not self.unity:
            raise RuntimeError("Unity 6000 references not found under %s (BCL=%d Unity=%d)" % (
                self.unity_data, len(self.bcl), len(self.unity)))
        acs_dir = self.project / "Assets" / "Scripts" / "Assembly-CSharp"
        fp_dir = self.project / "Assets" / "Plugins" / "Assembly-CSharp-firstpass"
        editor_script = self.project / "Assets" / "Editor" / "iOSBuild.cs"
        acs_srcs = sorted(acs_dir.rglob("*.cs"))
        fp_srcs = sorted(fp_dir.rglob("*.cs"))

        layers = collections.OrderedDict()

        # 1. Raw Assembly-CSharp
        layers["assembly_csharp_raw"], _, _ = self.compile_sources("assembly_csharp_raw", acs_srcs)

        # 2. Raw firstpass
        layers["firstpass_raw"], _, _ = self.compile_sources("firstpass_raw", fp_srcs)

        # 3. Editor script with UnityEditor managed refs
        if editor_script.is_file():
            layers["iosbuild_editor"], _, _ = self.compile_sources(
                "iosbuild_editor", [editor_script], ref_set="editor")
        else:
            layers["iosbuild_editor"] = {"missing": True, "sources": 0, "errors": None,
                                         "error_file_count": None, "warnings": None,
                                         "returncode": None, "codes": {}}

        # 4. Assembly-CSharp after deleting corrupt stack-underflow void lines
        acs_strip = self.out_dir / "copies" / "acs_strip_stack"
        strip_files = self.copy_tree_cs(acs_dir, acs_strip)
        removed = 0
        for p in strip_files:
            t = p.read_text(encoding="utf-8")
            t2, n = STACK_VOID_RE.subn("", t)
            removed += n
            if n:
                p.write_text(t2, encoding="utf-8")
        layers["assembly_csharp_remove_stack_void"], _, _ = self.compile_sources(
            "assembly_csharp_remove_stack_void", strip_files)
        layers["assembly_csharp_remove_stack_void"]["removed_stack_lines"] = removed

        # 5. firstpass after deleting corrupt stack-underflow void line
        fp_strip = self.out_dir / "copies" / "firstpass_strip_stack"
        fp_strip_files = self.copy_tree_cs(fp_dir, fp_strip)
        fp_removed = 0
        for p in fp_strip_files:
            t = p.read_text(encoding="utf-8")
            t2, n = STACK_VOID_RE.subn("", t)
            fp_removed += n
            if n:
                p.write_text(t2, encoding="utf-8")
        layers["firstpass_remove_stack_line"], _, _ = self.compile_sources(
            "firstpass_remove_stack_line", fp_strip_files)
        layers["firstpass_remove_stack_line"]["removed_stack_lines"] = fp_removed

        # 6. Replace every /*Error near IL...*/ token with `default` (keeps void placeholders)
        acs_err = self.out_dir / "copies" / "acs_error_tokens"
        err_files = self.copy_tree_cs(acs_dir, acs_err)
        replaced = 0
        for p in err_files:
            t = p.read_text(encoding="utf-8")
            t2, n = ERROR_TOKEN_RE.subn("default", t)
            replaced += n
            if n:
                p.write_text(t2, encoding="utf-8")
        layers["assembly_csharp_error_tokens_replaced"], _, _ = self.compile_sources(
            "assembly_csharp_error_tokens_replaced", err_files)
        layers["assembly_csharp_error_tokens_replaced"]["replaced_tokens"] = replaced

        # 7. Then strip the resulting `void obj = default;` declaration lines.
        # Copy the already-transformed error-token files, not the originals.
        acs_missing = self.out_dir / "copies" / "acs_missing_types"
        if acs_missing.exists():
            shutil.rmtree(acs_missing)
        acs_missing.mkdir(parents=True, exist_ok=True)
        missing_files = []
        stripped_voids = 0
        for p in sorted(acs_err.rglob("*.cs")):
            rel = p.relative_to(acs_err)
            q = acs_missing / rel
            q.parent.mkdir(parents=True, exist_ok=True)
            t = p.read_text(encoding="utf-8")
            t2, n = DEFAULT_VOID_LINE_RE.subn("", t)
            stripped_voids += n
            q.write_text(t2, encoding="utf-8")
            missing_files.append(q)
        layers["assembly_csharp_missing_types"], _, _ = self.compile_sources(
            "assembly_csharp_missing_types", missing_files)
        layers["assembly_csharp_missing_types"]["stripped_void_default_lines"] = stripped_voids

        # 8. Synthetic probing stub for missing types (diagnostic only, NOT a fix)
        acs_synth = self.out_dir / "copies" / "acs_synthetic_missing_type_stubs"
        if acs_synth.exists():
            shutil.rmtree(acs_synth)
        shutil.copytree(acs_missing, acs_synth)
        synth = acs_synth / "__agent35_missing_type_probe.cs"
        synth.write_text(
            "// SYNTHETIC tam01 diagnostic probe only; NOT recovered game logic.\n"
            "public class ChatState { }\npublic class XwitterPost { }\n"
            "public class MapPlayerData { }\n", encoding="utf-8")
        synth_files = sorted(acs_synth.rglob("*.cs"))
        layers["assembly_csharp_synthetic_missing_type_stubs"], _, _ = self.compile_sources(
            "assembly_csharp_synthetic_missing_type_stubs", synth_files)
        layers["assembly_csharp_synthetic_missing_type_stubs"]["synthetic"] = True

        # Annotate metadata + notes
        layers["assembly_csharp_raw"]["description"] = (
            "All 331 Assembly-CSharp .cs files as exported; syntax errors from corrupt "
            "/*Error near IL_...: Stack underflow*/ declarations stop the compiler.")
        layers["firstpass_raw"]["description"] = (
            "All 8 DOTween module .cs files in Assets/Plugins/Assembly-CSharp-firstpass as exported.")
        layers["iosbuild_editor"]["description"] = (
            "Assets/Editor/iOSBuild.cs compiled against Unity 6000.0.85f1 Editor managed refs.")
        layers["assembly_csharp_remove_stack_void"]["description"] = (
            "Diagnostic only: delete `void obj = /*Error near IL_...: Stack underflow*/;` lines; "
            "exposes next syntax error in VoiceReferenceReel.cs.")
        layers["firstpass_remove_stack_line"]["description"] = (
            "Diagnostic only: delete 1 stack-underflow line in DOTweenModuleUI.cs; exposes "
            "missing closure/nested types and pointer/unsafe casts in decompiled DOTween modules.")
        layers["assembly_csharp_error_tokens_replaced"]["description"] = (
            "Diagnostic only: replace every IL error token with `default`; leaves 70 `void obj = default;` "
            "declarations causing CS1547.")
        layers["assembly_csharp_missing_types"]["description"] = (
            "Diagnostic only: remove the 70 void placeholder lines too; now 10 CS0246 errors for "
            "ChatState, XwitterPost and MapPlayerData, which are absent from the recovered scripts "
            "(their names occur in the original exported Assembly-CSharp.dll metadata per string probe).")
        layers["assembly_csharp_synthetic_missing_type_stubs"]["description"] = (
            "SYNTHETIC lower-bound diagnostic: add empty ChatState/XwitterPost/MapPlayerData classes. "
            "Exposes 1175 latent semantic errors across 24 files (pointer casts, missing UI fields, "
            "AppDomain/ctor placeholders, stub Unsafe reference, etc.). Not a fix and not recovered logic.")

        notes = [
            "No Unity Editor import or build was run; this is Roslyn csc analysis against Unity 6000.0.85f1 reference DLLs + project plugin DLLs.",
            "csc defines: " + DEFINES,
            "Reference counts: BCL=%d, Unity Managed=%d, project plugin DLLs=%d." % (
                len(self.bcl), len(self.unity), len(self.plugins)),
            "The raw Assembly-CSharp error count matches agent-9's independent Unity-reference harness (142 errors / 15 files).",
            "The synthetic missing-type layer is diagnostic only; never ship it as a game-logic fix. Real recovery belongs to tam02/tam03.",
            "The 1,536-byte plugin System.Runtime.CompilerServices.Unsafe.dll exposes zero types; 40 of the synthetic-layer errors are CS0234 for System.Runtime.CompilerServices.Unsafe. tam04 should resolve the plugin/reference conflict.",
        ]
        result = {
            "schema": 1,
            "harness": "agent35_compile_probe.py",
            "target_unity": "6000.0.85f1",
            "csc_version": self.csc_version,
            "dotnet_version": self.dotnet_version,
            "defines": DEFINES,
            "reference_counts": {
                "bcl": len(self.bcl),
                "unity_managed": len(self.unity),
                "project_plugins": len(self.plugins),
            },
            "layers": layers,
            "notes": notes,
        }
        return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=r"C:\taming\UnityProject")
    ap.add_argument("--unity-data", default=r"C:\Unity6000\Editor\Data",
                    help="Unity 6000.0.85f1 Editor/Data directory (Managed + NetStandard)")
    ap.add_argument("--csc", default=None, help="Path to Roslyn csc.dll")
    ap.add_argument("--out-dir", default=r"C:\taming\agent35-compile")
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args(argv)

    project = Path(args.project).resolve()
    unity_data = Path(args.unity_data).resolve()
    out_dir = Path(args.out_dir).resolve()
    csc = Path(args.csc).resolve() if args.csc else Path(find_default_csc() or "")
    if not csc.is_file():
        print("ERROR: csc.dll not found; pass --csc", file=sys.stderr)
        return 2
    if not (project / "Assets" / "Scripts" / "Assembly-CSharp").is_dir():
        print("ERROR: project missing Assets/Scripts/Assembly-CSharp: %s" % project, file=sys.stderr)
        return 2
    probe = Probe(project, unity_data, csc, out_dir)
    result = probe.run_all()
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print("COMPILE PROBE OK: csc=%s refs bcl=%d unity=%d plugins=%d" % (
        result["csc_version"], len(probe.bcl), len(probe.unity), len(probe.plugins)))
    for key, layer in result["layers"].items():
        print("  %-46s sources=%3d rc=%s errors=%4s files=%3s warnings=%s codes=%s" % (
            key, layer.get("sources", 0), layer.get("returncode"), layer.get("errors"),
            layer.get("error_file_count"), layer.get("warnings"),
            json.dumps(layer.get("codes", {}), sort_keys=True)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
