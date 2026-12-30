#!/usr/bin/env python3
"""Compile an Assembly-CSharp source tree against Unity 6000.0.85f1 reference
assemblies and report per-file Roslyn diagnostics. Deterministic; no network."""
from __future__ import annotations
import argparse, glob, json, os, re, subprocess, sys, tempfile, time
from collections import Counter, defaultdict
from pathlib import Path

UNITY_MANAGED = Path(r"C:\Unity6000\Editor\Data\Managed")
UNITY_NETSTANDARD = Path(r"C:\Unity6000\Editor\Data\NetStandard")
DEFAULT_PLUGINS = Path(r"C:\taming\new-scripts\inner\Assets\Plugins")
DEFAULT_AUX = Path(r"C:\taming\new-export\extracted\taming\AuxiliaryFiles\GameAssemblies")
DEFAULT_CSC = Path(r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll")
# Real Unsafe implementation (the exported Plugins stub is a 1,536 B empty assembly).
REAL_UNSAFE = Path(r"C:\taming\refs\System.Runtime.CompilerServices.Unsafe.dll")

DEFINES = "UNITY_6000_0_OR_NEWER;UNITY_6000_85;UNITY_IOS;UNITY_IPHONE;ENABLE_IL2CPP;UNITY_64;UNITY_STANDALONE_OSX;PLATFORM_IOS"

DIAG_RE = re.compile(r"^(?P<file>[^\(].*?)\((?P<line>\d+),(?P<col>\d+)\): (?P<sev>error|warning) (?P<code>CS\d+): (?P<msg>.*?)(?: \[.*\])?$")


def build_refs(plugins: Path, aux: Path, extra_refs: list[str]) -> list[str]:
    refs: list[str] = []
    # .NET Standard 2.1 ref + netfx compat shims (mirrors Unity's compilation profile)
    refs.append(str(UNITY_NETSTANDARD / "ref" / "2.1.0" / "netstandard.dll"))
    for p in sorted((UNITY_NETSTANDARD / "compat" / "2.1.0" / "shims" / "netfx").glob("*.dll")):
        refs.append(str(p))
    # Unity engine modules + UnityEngine facade
    for p in sorted((UNITY_MANAGED / "UnityEngine").glob("*.dll")):
        refs.append(str(p))
    fac = UNITY_MANAGED / "UnityEngine.dll"
    if fac.exists():
        refs.append(str(fac))
    # Plugins shipped in Assets/Plugins (skip consent module per prepare_project.py)
    for p in sorted(plugins.glob("*.dll")):
        if p.name == "UnityEngine.UnityConsentModule.dll":
            continue
        if p.name == "System.Runtime.CompilerServices.Unsafe.dll" and p.stat().st_size < 10000:
            continue  # empty stub (0 types); use real implementation below
        refs.append(str(p))
    if REAL_UNSAFE.exists():
        refs.append(str(REAL_UNSAFE))
    # Compiled firstpass assembly (owns DG.Tweening + Cpp2ILInjected types)
    fp = aux / "Assembly-CSharp-firstpass.dll"
    if fp.exists():
        refs.append(str(fp))
    refs.extend(extra_refs)
    # de-dupe by filename, preserve first
    seen, out = set(), []
    for r in refs:
        n = os.path.basename(r).lower()
        if n in seen:
            continue
        seen.add(n)
        out.append(r)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="Assembly-CSharp source dir")
    ap.add_argument("--out", required=True, help="output JSON report path")
    ap.add_argument("--log", help="optional raw csc log path")
    ap.add_argument("--plugins", default=str(DEFAULT_PLUGINS))
    ap.add_argument("--aux", default=str(DEFAULT_AUX))
    ap.add_argument("--extra-ref", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[], help="glob(s) of files to exclude")
    ap.add_argument("--defines", default=DEFINES)
    ap.add_argument("--csc", default=str(DEFAULT_CSC))
    ap.add_argument("--langversion", default="9.0")
    ap.add_argument("--out-dll", default="")
    args = ap.parse_args()

    src = Path(args.src).resolve()
    files = sorted(p for p in src.rglob("*.cs"))
    excluded = set()
    for pat in args.exclude:
        excluded.update(p.resolve() for p in src.rglob(pat))
    files = [f for f in files if f.resolve() not in excluded]

    refs = build_refs(Path(args.plugins), Path(args.aux), args.extra_ref)
    with tempfile.TemporaryDirectory(prefix="acs_compile_") as td:
        rsp = Path(td) / "args.rsp"
        out_dll = Path(args.out_dll) if args.out_dll else Path(td) / "Assembly-CSharp.dll"
        lines = [
            "-nologo", "-noconfig", "-nostdlib+", "-target:library",
            f"-langversion:{args.langversion}", "-unsafe+", "-nowarn:CS0618,CS0649,CS0414,CS0169,CS0219,CS0168,CS0162,CS1998,CS0108,CS0114",
            f"-define:{args.defines}",
            f"-out:{out_dll}",
        ]
        lines += [f"-r:\"{r}\"" for r in refs]
        lines += [f"\"{f}\"" for f in files]
        rsp.write_text("\n".join(lines), encoding="utf-8")
        t0 = time.time()
        proc = subprocess.run(["dotnet", args.csc, f"@{rsp}"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        dur = time.time() - t0
        raw = proc.stdout + "\n" + proc.stderr

    if args.log:
        Path(args.log).write_text(raw, encoding="utf-8")

    per_file: dict[str, Counter] = defaultdict(Counter)
    codes = Counter()
    msgs_by_code: dict[str, list[str]] = defaultdict(list)
    errors = 0
    warnings = 0
    unparsed = []
    for line in raw.splitlines():
        m = DIAG_RE.match(line.strip())
        if not m:
            if line.strip() and ("error CS" in line or "warning CS" in line):
                unparsed.append(line.strip())
            continue
        sev = m.group("sev")
        code = m.group("code")
        f = m.group("file")
        try:
            rel = str(Path(f).resolve().relative_to(src))
        except Exception:
            rel = f
        if sev == "error":
            errors += 1
            per_file[rel][code] += 1
            codes[code] += 1
            if len(msgs_by_code[code]) < 12:
                msgs_by_code[code].append(f"{rel}:{m.group('line')}: {m.group('msg')} [{code}]")
        else:
            warnings += 1

    report = {
        "src": str(src),
        "file_count": len(files),
        "ref_count": len(refs),
        "exit_code": proc.returncode,
        "seconds": round(dur, 2),
        "errors": errors,
        "warnings_parsed": warnings,
        "error_codes": dict(codes.most_common()),
        "files_with_errors": len(per_file),
        "per_file": {k: {"total": sum(v.values()), "codes": dict(v.most_common())} for k, v in sorted(per_file.items(), key=lambda kv: (-sum(kv[1].values()), kv[0]))},
        "sample_messages": dict(msgs_by_code),
        "unparsed": unparsed[:20],
    }
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"files={len(files)} refs={len(refs)} exit={proc.returncode} errors={errors} files_with_errors={len(per_file)} secs={dur:.1f}")
    print("top codes:", ", ".join(f"{c}={n}" for c, n in codes.most_common(12)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
