#!/usr/bin/env python3
"""Deterministic verifier for the agent-33 tam02 slice.

Slice (baseline: new export run 52768422933, artifacts taming-unity-export
18249570915 / taming-scripts 18248389564):
  * 8 firstpass DOTween module files under
    Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening/
  * Assets/Scripts/Assembly-CSharp/InteractionOptionButton.cs

What it checks:
  1. Every override file is present, text-only (no NUL bytes), and free of
     Cpp2IL/ILSpy recovery markers (//IL_..., "Method not found @",
     NoteDecompilerIssue, "Dummy class", "throw null").
  2. Every override target exists in the extracted export and the override
     differs from the raw recovered file (records raw bytes/sha256/markers).
  3. Optional Roslyn compile (--csc + --mscorlib-dir + --ref-dir):
       - Assembly-CSharp-firstpass: the 8 override files + the export's
         Cpp2ILInjected/Cpp2ILHelpers.cs + Properties/AssemblyInfo.cs
       - InteractionOptionButton.cs standalone against the same refs
     Both must produce zero CS errors.

Example (paths as used on agent-33):
  python verify_agent33.py \
    --export-root C:/taming/new-export-extract/taming \
    --csc "C:/Program Files/dotnet/sdk/10.0.405/Roslyn/bincore/csc.dll" \
    --mscorlib-dir C:/Users/RDP/.nuget/packages/microsoft.netframework.referenceassemblies.net48/1.0.3/build/.NETFramework/v4.8 \
    --ref-dir C:/taming/new-export-extract/taming/AuxiliaryFiles/GameAssemblies \
    --out verification.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SLICE_DIRS = [
    "Assets/Plugins/Assembly-CSharp-firstpass/DG/Tweening",
]
SLICE_FILES = [
    "Assets/Scripts/Assembly-CSharp/InteractionOptionButton.cs",
]
EXPECTED_DOTWEEN = [
    "DOTweenCYInstruction.cs",
    "DOTweenModuleAudio.cs",
    "DOTweenModulePhysics.cs",
    "DOTweenModulePhysics2D.cs",
    "DOTweenModuleSprite.cs",
    "DOTweenModuleUI.cs",
    "DOTweenModuleUnityVersion.cs",
    "DOTweenModuleUtils.cs",
]
MARKERS = {
    "il_warn": re.compile(r"//\s*IL_[0-9A-Fa-f]+:"),
    "method_not_found": re.compile(r"Method not found @"),
    "note_decompiler_issue": re.compile(r"NoteDecompilerIssue"),
    "dummy_class": re.compile(r"Dummy class"),
    "throw_null": re.compile(r"throw null;"),
}
FORBIDDEN_EXTENSIONS = {
    ".dll", ".exe", ".so", ".dylib", ".a", ".lib", ".pdb", ".zip", ".ipa",
    ".7z", ".gz", ".tar", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tga",
    ".psd", ".exr", ".mp3", ".wav", ".ogg", ".wem", ".bnk", ".mp4", ".mov",
    ".webm", ".ttf", ".otf", ".woff", ".woff2", ".fbx", ".obj", ".blend",
}
DEFINES = ";".join([
    "UNITY_6000_0_OR_NEWER", "UNITY_6000_0", "UNITY_6000", "UNITY_5_3_OR_NEWER",
    "UNITY_2017_1_OR_NEWER", "UNITY_2018_1_OR_NEWER", "UNITY_2019_1_OR_NEWER",
    "UNITY_2020_1_OR_NEWER", "UNITY_2021_1_OR_NEWER", "UNITY_2022_1_OR_NEWER",
    "UNITY_2023_1_OR_NEWER", "NET_4_6", "NET_STANDARD_2_0", "NET_STANDARD_2_1",
    "NET_STANDARD",
])


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def marker_counts(text: str) -> dict[str, int]:
    return {name: len(rx.findall(text)) for name, rx in MARKERS.items()}


def collect_refs(mscorlib_dir: Path, ref_dir: Path) -> list[Path]:
    refs: list[Path] = []
    for name in ("mscorlib.dll", "System.dll", "System.Core.dll"):
        p = mscorlib_dir / name
        if not p.is_file():
            raise SystemExit(f"missing reference assembly: {p}")
        refs.append(p)
    skip = {
        "mscorlib.dll", "System.dll", "System.Core.dll",
        "Assembly-CSharp.dll", "Assembly-CSharp-firstpass.dll", "__Generated.dll",
    }
    for p in sorted(ref_dir.glob("*.dll")):
        if p.name in skip:
            continue
        refs.append(p)
    return refs


def run_csc(csc: Path, refs: list[Path], sources: list[Path], out_dll: Path,
            unsafe: bool = False) -> dict:
    rsp = out_dll.with_suffix(".rsp")
    lines = [
        "-nologo",
        "-target:library",
        "-langversion:9.0",
        "-nostdlib+",
        f"-define:{DEFINES}",
        "-nowarn:0618,0219,0414,0169,0649",
        f"-out:{out_dll}",
    ]
    if unsafe:
        lines.append("-unsafe+")
    lines += [f'-r:"{r}"' for r in refs]
    lines += [f'"{s}"' for s in sources]
    rsp.write_text("\n".join(lines) + "\n", encoding="ascii")
    proc = subprocess.run(
        ["dotnet", str(csc), f"@{rsp}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    output = (proc.stdout + proc.stderr).splitlines()
    errors = [ln for ln in output if "error CS" in ln]
    warnings = [ln for ln in output if "warning CS" in ln]
    codes: dict[str, int] = {}
    for ln in errors:
        m = re.search(r"error (CS\d+)", ln)
        if m:
            codes[m.group(1)] = codes.get(m.group(1), 0) + 1
    return {
        "exit_code": proc.returncode,
        "sources": len(sources),
        "errors": len(errors),
        "warnings": len(warnings),
        "error_codes": dict(sorted(codes.items(), key=lambda kv: (-kv[1], kv[0]))),
        "sample_errors": errors[:10],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--export-root", required=True, type=Path,
                    help="extracted taming export root (contains ExportedProject/ and AuxiliaryFiles/)")
    ap.add_argument("--overrides", type=Path,
                    default=Path(__file__).resolve().parents[2] / "overrides",
                    help="overrides directory (default: ../../overrides)")
    ap.add_argument("--csc", type=Path, help="path to Roslyn csc.dll (run via dotnet)")
    ap.add_argument("--mscorlib-dir", type=Path, help="dir containing mscorlib/System/System.Core")
    ap.add_argument("--ref-dir", type=Path, help="dir containing Unity/plugin reference DLLs")
    ap.add_argument("--out", type=Path, help="write JSON result to this path")
    args = ap.parse_args()

    export_assets = args.export_root / "ExportedProject"
    overrides: Path = args.overrides
    failures: list[str] = []
    files_report = []

    override_files: list[Path] = []
    for rel_dir in SLICE_DIRS:
        d = overrides / rel_dir
        if not d.is_dir():
            failures.append(f"missing override dir: {d}")
            continue
        for name in EXPECTED_DOTWEEN:
            p = d / name
            if not p.is_file():
                failures.append(f"missing override file: {rel_dir}/{name}")
            else:
                override_files.append(p)
        extra = sorted(x.name for x in d.glob("*.cs") if x.name not in EXPECTED_DOTWEEN)
        if extra:
            failures.append(f"unexpected .cs files in {rel_dir}: {extra}")
    for rel in SLICE_FILES:
        p = overrides / rel
        if not p.is_file():
            failures.append(f"missing override file: {rel}")
        else:
            override_files.append(p)

    for p in override_files:
        rel = p.relative_to(overrides).as_posix()
        data = p.read_bytes()
        text = data.decode("utf-8-sig")
        entry = {
            "path": rel,
            "bytes": len(data),
            "sha256": sha256(data),
            "has_bom": data.startswith(b"\xef\xbb\xbf"),
            "nul_byte": b"\x00" in data[:8192],
            "extension_forbidden": p.suffix.lower() in FORBIDDEN_EXTENSIONS,
            "markers": marker_counts(text),
        }
        if entry["nul_byte"]:
            failures.append(f"NUL byte in override: {rel}")
        if entry["extension_forbidden"]:
            failures.append(f"forbidden extension in override: {rel}")
        marker_total = sum(entry["markers"].values())
        if marker_total:
            failures.append(f"recovery markers remain in {rel}: {entry['markers']}")
        target = export_assets / rel
        if not target.is_file():
            failures.append(f"override target missing in export: {rel}")
        else:
            raw = target.read_bytes()
            raw_text = raw.decode("utf-8-sig", errors="replace")
            entry["target"] = {
                "path": "ExportedProject/" + rel,
                "bytes": len(raw),
                "sha256": sha256(raw),
                "markers": marker_counts(raw_text),
            }
            if sha256(raw) == entry["sha256"]:
                failures.append(f"override identical to raw export: {rel}")
        files_report.append(entry)

    compile_report = None
    if args.csc:
        if not (args.mscorlib_dir and args.ref_dir):
            raise SystemExit("--csc requires --mscorlib-dir and --ref-dir")
        refs = collect_refs(args.mscorlib_dir, args.ref_dir)
        fp_dir = overrides / SLICE_DIRS[0]
        fp_sources = [fp_dir / n for n in EXPECTED_DOTWEEN]
        fp_sources += [
            export_assets / "Assets/Plugins/Assembly-CSharp-firstpass/Cpp2ILInjected/Cpp2ILHelpers.cs",
            export_assets / "Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs",
        ]
        with tempfile.TemporaryDirectory(prefix="tam02-agent33-") as tmp:
            tmp_path = Path(tmp)
            fp = run_csc(args.csc, refs, fp_sources, tmp_path / "Assembly-CSharp-firstpass.dll")
            iob = run_csc(args.csc, refs, [overrides / SLICE_FILES[0]],
                          tmp_path / "InteractionOptionButton.dll")
        compile_report = {
            "refs": [r.name for r in refs],
            "firstpass": fp,
            "interaction_option_button": iob,
        }
        if fp["errors"]:
            failures.append(f"firstpass compile errors: {fp['errors']}")
        if iob["errors"]:
            failures.append(f"InteractionOptionButton compile errors: {iob['errors']}")

    result = {
        "slice": "tam02-agent-33",
        "overrides": str(overrides),
        "export_root": str(args.export_root),
        "files": files_report,
        "compile": compile_report,
        "failures": failures,
        "verdict": "PASS" if not failures else "FAIL",
    }
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(f"files={len(files_report)} markers={sum(sum(f['markers'].values()) for f in files_report)} "
          f"failures={len(failures)} verdict={result['verdict']}")
    if compile_report:
        fp = compile_report["firstpass"]
        iob = compile_report["interaction_option_button"]
        print(f"firstpass compile: exit={fp['exit_code']} errors={fp['errors']} warnings={fp['warnings']} sources={fp['sources']}")
        print(f"InteractionOptionButton compile: exit={iob['exit_code']} errors={iob['errors']} warnings={iob['warnings']}")
    for f in failures:
        print("FAIL:", f)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
