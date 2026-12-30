#!/usr/bin/env python3
"""Offline Roslyn compile check using an installed Unity Editor's reference DLLs.

Usage:
  roslyn_compile_check.py --unity-data C:/Unity6000/Editor/Data \
      [--iosbuild scripts/taming/iOSBuild.cs] [--project C:/taming/UnityProject] \
      [--json-out report.json]

This is a host-side fast feedback harness (Windows/Linux with dotnet SDK); it is
not a replacement for the macOS Unity batch-mode job, which also imports assets,
compiles shaders and runs IL2CPP. It compiles iOSBuild.cs against the exact
Unity 6000.0.85f1 UnityEditor/UnityEngine assemblies and, when --project is
given, compiles Assembly-CSharp-firstpass then Assembly-CSharp with the same
Unity reference set. Exit code 0 only if every requested compilation succeeds.

Baseline results on the public 52746669712 export are captured under
taming/ci/baseline/roslyn_baseline.json.
"""
import argparse
import collections
import glob
import json
import os
import re
import shutil
import subprocess
import sys


def find_csc():
    candidates = []
    env_csc = os.environ.get("TAMING_CSC")
    if env_csc:
        candidates.append(env_csc)
    for root in (
        os.environ.get("DOTNET_ROOT", ""),
        r"C:\Program Files\dotnet",
        os.path.expanduser("~/.dotnet"),
        "/usr/share/dotnet",
        "/usr/local/share/dotnet",
    ):
        if root and os.path.isdir(os.path.join(root, "sdk")):
            for sdk in sorted(os.listdir(os.path.join(root, "sdk")), reverse=True):
                candidates.append(os.path.join(root, "sdk", sdk, "Roslyn", "bincore", "csc.dll"))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def gather_unity_refs(unity_data):
    refs = []
    refs += glob.glob(os.path.join(unity_data, "NetStandard", "ref", "2.1.0", "*.dll"))
    refs += glob.glob(
        os.path.join(unity_data, "NetStandard", "compat", "2.1.0", "shims", "**", "*.dll"),
        recursive=True,
    )
    refs += glob.glob(os.path.join(unity_data, "Managed", "UnityEngine", "*.dll"))
    refs += glob.glob(os.path.join(unity_data, "Managed", "UnityEngine.dll"))
    refs += glob.glob(os.path.join(unity_data, "Managed", "UnityEditor*.dll"))
    return sorted(set(refs))


DEFINES = (
    "UNITY_EDITOR;UNITY_6000_0_OR_NEWER;UNITY_6000_0;UNITY_2021_2_OR_NEWER;"
    "UNITY_2021_3_OR_NEWER;UNITY_IOS;PLATFORM_IOS;ENABLE_MONO;NET_STANDARD_2_1;"
    "NETSTANDARD2_1;NETSTANDARD;UNITY_64"
)
NOWARN = "1701,1702,0618,0649,0414,0169,0219,0162,0168"


def run_csc(csc, out_dir, name, sources, refs, defines=DEFINES, extra_args=None):
    os.makedirs(out_dir, exist_ok=True)
    rsp = os.path.join(out_dir, name + ".rsp")
    dll = os.path.join(out_dir, name + ".dll")
    with open(rsp, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("-nologo\n-target:library\n-nostdlib+\n-langversion:9.0\n-unsafe+\n")
        handle.write("-nowarn:%s\n" % NOWARN)
        handle.write("-define:%s\n" % defines)
        for ref in refs:
            handle.write('-r:"%s"\n' % ref)
        if extra_args:
            for arg in extra_args:
                handle.write(arg + "\n")
        handle.write('-out:"%s"\n' % dll)
        for src in sources:
            handle.write('"%s"\n' % src)
    proc = subprocess.run(["dotnet", csc, "@" + rsp], capture_output=True, text=True)
    output = (proc.stdout or "") + "\n" + (proc.stderr or "")
    lines = [line for line in output.splitlines() if line.strip()]
    errors = [line for line in lines if re.search(r": error CS\d+:", line)]
    codes = collections.Counter()
    for line in errors:
        m = re.search(r": error (CS\d+):", line)
        if m:
            codes[m.group(1)] += 1
    return {
        "name": name,
        "ok": proc.returncode == 0 and not errors,
        "exit_code": proc.returncode,
        "sources": len(sources),
        "error_count": len(errors),
        "error_codes": dict(codes.most_common()),
        "sample_errors": [line[:320] for line in errors[:25]],
        "dll": dll if os.path.isfile(dll) else None,
    }, errors


def compile_project(unity_data, project, out_dir):
    refs = gather_unity_refs(unity_data)
    plugin_dlls = sorted(glob.glob(os.path.join(project, "Assets", "Plugins", "*.dll")))
    first_sources = sorted(
        glob.glob(
            os.path.join(project, "Assets", "Plugins", "Assembly-CSharp-firstpass", "**", "*.cs"),
            recursive=True,
        )
    )
    main_sources = sorted(
        glob.glob(os.path.join(project, "Assets", "Scripts", "Assembly-CSharp", "**", "*.cs"), recursive=True)
    )

    def per_file(errors):
        counts = collections.Counter()
        for line in errors:
            path = line.split("(", 1)[0]
            counts[os.path.relpath(path, project).replace(os.sep, "/")] += 1
        return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

    firstpass, first_errors = run_csc(
        find_csc(), out_dir, "Assembly-CSharp-firstpass", first_sources, refs + plugin_dlls
    )
    firstpass["errors_by_file"] = per_file(first_errors)
    main_refs = list(refs) + plugin_dlls
    if firstpass.get("dll"):
        main_refs.append(firstpass["dll"])
    main, main_errors = run_csc(
        find_csc(), out_dir, "Assembly-CSharp", main_sources, main_refs
    )
    main["errors_by_file"] = per_file(main_errors)
    if not firstpass.get("dll"):
        main["note"] = "Assembly-CSharp compiled without Assembly-CSharp-firstpass output (firstpass failed)"
    return {"firstpass": firstpass, "assembly_csharp": main}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--unity-data", required=True)
    parser.add_argument("--iosbuild", default=None)
    parser.add_argument("--project", default=None)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)
    csc = find_csc()
    if not csc:
        print("ERROR: could not find Roslyn csc.dll (set TAMING_CSC or install dotnet SDK)", file=sys.stderr)
        return 1
    if not os.path.isdir(args.unity_data):
        print("ERROR: Unity Editor Data directory not found: " + args.unity_data, file=sys.stderr)
        return 1
    out_dir = args.out_dir or os.path.join(os.path.dirname(os.path.abspath(args.json_out or "report.json")), "roslyn-out")
    report = {"csc": csc, "unity_data": args.unity_data, "defines": DEFINES}
    overall_ok = True
    if args.iosbuild:
        refs = gather_unity_refs(args.unity_data)
        iosbuild, errors = run_csc(csc, out_dir, "iOSBuild", [args.iosbuild], refs)
        report["iosbuild"] = iosbuild
        overall_ok = overall_ok and iosbuild["ok"]
        print("[roslyn] iOSBuild: ok=%s errors=%d" % (iosbuild["ok"], iosbuild["error_count"]))
        for line in errors[:20]:
            print("  " + line[:300])
    if args.project:
        project_report = compile_project(args.unity_data, os.path.abspath(args.project), out_dir)
        report["project"] = project_report
        for key in ("firstpass", "assembly_csharp"):
            item = project_report[key]
            overall_ok = overall_ok and item["ok"]
            print(
                "[roslyn] %s: ok=%s sources=%d errors=%d codes=%s"
                % (key, item["ok"], item["sources"], item["error_count"], item["error_codes"])
            )
            for path, count in list(item["errors_by_file"].items())[:30]:
                print("    %4d %s" % (count, path))
    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    print("[roslyn] RESULT: %s" % ("OK" if overall_ok else "FAILED"))
    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
