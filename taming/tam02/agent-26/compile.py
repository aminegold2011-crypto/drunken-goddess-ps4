#!/usr/bin/env python3
"""Compile Taming Assembly-CSharp sources with Roslyn csc against real Unity 6000.0.85f1 refs.

Usage:
  python compile.py --src-dir <Assets/Scripts/Assembly-CSharp dir> [--extra <file.cs> ...]
                    [--out <json>] [--errors-txt <path>] [--no-baseline-fixes]

Baseline fixes (matching fleet baseline): the raw Cpp2IL/ILSpy export has 2 parse
errors in WRMY/Lobby/FertilityCycle.cs which suppress all semantic diagnostics in
Roslyn.  When --no-baseline-fixes is not given, the 2 parse errors are patched in a
temp copy so semantic diagnostics are emitted.  The 3 Spine alias fixes from
agent-41/agent-59's 19,247-error baseline are NOT applied by default; pass
--spine-aliases to match that baseline exactly.
"""
from __future__ import annotations
import argparse, glob, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

CSC = r"C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll"
UNITY = Path(r"C:\taming-tools\unity-data")
PLUGINS = Path(r"C:\taming-work\raw\Assets\Plugins")
FIRSTPASS_DLL = Path(r"C:\taming\unity-export\taming\AuxiliaryFiles\GameAssemblies\Assembly-CSharp-firstpass.dll")
STUB_UNSAFE = "system.runtime.compilerservices.unsafe.dll"


def build_refs(exclude_names=()):
    refs = []
    ns = UNITY / "NetStandard"
    refs.append(ns / "ref" / "2.1.0" / "netstandard.dll")
    for sub in ("compat/2.1.0/shims/netfx", "compat/2.1.0/shims/netstandard", "Extensions/2.0.0", "EditorExtensions/2.0.0"):
        for f in sorted((ns / sub).glob("*.dll")):
            if f.name.lower() == "system.runtime.compilerservices.unsafe.dll" and "EditorExtensions" not in sub:
                continue
            refs.append(f)
    # real Unsafe (EditorExtensions)
    refs += sorted((ns / "EditorExtensions").glob("**/*.dll"))
    for f in sorted((UNITY / "Managed" / "UnityEngine").glob("*.dll")):
        refs.append(f)
    for f in sorted(PLUGINS.glob("*.dll")):
        if f.name.lower() == STUB_UNSAFE:
            continue  # empty 1536 B stub; real Unsafe referenced above
        refs.append(f)
    if FIRSTPASS_DLL.exists():
        refs.append(FIRSTPASS_DLL)
    out, seen = [], set()
    for r in refs:
        k = r.name.lower()
        if k in exclude_names or k in seen:
            continue
        seen.add(k)
        if not r.exists():
            print(f"WARN missing ref {r}", file=sys.stderr)
            continue
        out.append(r)
    return out


def patch_baseline(src_text: str) -> str:
    # FertilityCycle.cs line ~400: two invalid ref expressions from Cpp2IL
    old1 = "object obj3 = (ref System.Runtime.CompilerServices.Unsafe.As<float, byte>(ref bust)) + (ref *(byte*)obj2);"
    new1 = "object obj3 = bust; // BASELINE-PARSE-FIX (Cpp2IL invalid ref expr; IL: imul ecx)"
    return src_text.replace(old1, new1)


def run_compile(files: list[Path], src_root: Path, out_txt: Path | None, patches: dict, extra_ref_dirs=()):
    refs = build_refs()
    work = Path(tempfile.mkdtemp(prefix="tam02csc_"))
    try:
        sources = []
        for f in files:
            rel = f.relative_to(src_root)
            txt = f.read_text(encoding="utf-8", errors="replace")
            if str(rel).replace("\\", "/") in patches:
                txt = patches[str(rel).replace("\\", "/")](txt)
            dst = work / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(txt, encoding="utf-8")
            sources.append(dst)
        rsp = work / "src.rsp"
        rsp.write_text("\n".join(f'"{s}"' for s in sources), encoding="utf-8")
        args = ["dotnet", CSC, "-nologo", "-noconfig", "-nostdlib+", "-target:library", "-langversion:9.0", "-unsafe+",
                "-nowarn:CS0162,CS0168,CS0219,CS0414,CS0649,CS0108,CS0114,CS0618,CS1998,CS0169,CS0067"]
        for r in refs:
            args.append(f"-r:{r}")
        for d in extra_ref_dirs:
            for r in sorted(Path(d).glob("*.dll")):
                args.append(f"-r:{r}")
        args.append(f"@{rsp}")
        if os.environ.get("KEEP_CSC_DBG"):
            shutil.copy(rsp, r"C:\taming-work\dbg\last.rsp")
            Path(r"C:\taming-work\dbg\last_args.txt").write_text("\n".join(args), encoding="utf-8")
        proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = proc.stdout + proc.stderr
        if os.environ.get("KEEP_CSC_DBG"):
            print("CSC returncode", proc.returncode, "outlen", len(out), "outlines", len(out.splitlines()))
        if out_txt:
            out_txt.parent.mkdir(parents=True, exist_ok=True)
            out_txt.write_text(out, encoding="utf-8")
        diags = []
        # format: C:\...\file.cs(l,c): error CSxxxx: msg
        rx = re.compile(r'^(.*?)\((\d+),(\d+)\): (error|warning) (CS\d+): (.*?)(?: \[.*\])?$')
        for line in out.splitlines():
            m = rx.match(line.strip())
            if not m:
                continue
            p, ln, col, sev, code, msg = m.groups()
            try:
                rel = str(Path(p).resolve().relative_to(work.resolve())).replace("\\", "/")
            except Exception:
                rel = p
            diags.append({"file": rel, "line": int(ln), "col": int(col), "sev": sev, "code": code, "msg": msg})
        return diags
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-dir", default=r"C:\taming-work\raw\Assets\Scripts\Assembly-CSharp")
    ap.add_argument("--out", default=r"C:\taming-work\compile-result.json")
    ap.add_argument("--errors-txt", default=None)
    ap.add_argument("--raw-parse", action="store_true", help="do not patch FertilityCycle parse error")
    ap.add_argument("--spine-aliases", action="store_true", help="also apply the 3 Spine alias fixes (19,247 baseline)")
    ap.add_argument("--files", nargs="*", default=None, help="restrict to these relative files")
    args = ap.parse_args()

    root = Path(args.src_dir)
    all_files = sorted(p for p in root.rglob("*.cs") if p.stat().st_size > 0)
    files = all_files
    if args.files:
        want = set(args.files)
        files = [p for p in all_files if str(p.relative_to(root)).replace("\\", "/") in want]
    patches = {}
    if not args.raw_parse:
        patches["WRMY/Lobby/FertilityCycle.cs"] = patch_baseline
    if args.spine_aliases:
        def spine(t):
            # qualify ambiguous Spine types (Spine.Animation/AnimationState vs UnityEngine.*)
            t = re.sub(r'(?<![\w.])AnimationState(?!\w)', 'Spine.AnimationState', t)
            t = re.sub(r'(?<![\w.])Animation(?!\w)', 'Spine.Animation', t)
            return t
        for rel in ("FacePartTransitions.cs", "SelfActions.cs", "BodyPoseController.cs"):
            p = root / rel
            if p.exists():
                patches[rel] = spine
    diags = run_compile(files, root, Path(args.errors_txt) if args.errors_txt else None, patches)
    errs = [d for d in diags if d["sev"] == "error"]
    per_file = {}
    for d in errs:
        per_file.setdefault(d["file"], []).append(d)
    by_code = {}
    for d in errs:
        by_code[d["code"]] = by_code.get(d["code"], 0) + 1
    res = {
        "src_dir": str(root), "files": len(files), "errors": len(errs),
        "error_files": len(per_file),
        "zero_error_files": sorted(str(p.relative_to(root)).replace("\\", "/") for p in files if str(p.relative_to(root)).replace("\\", "/") not in per_file),
        "by_code": dict(sorted(by_code.items(), key=lambda kv: -kv[1])),
        "per_file": {k: len(v) for k, v in sorted(per_file.items(), key=lambda kv: -len(kv[1]))},
        "diagnostics": errs,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"files={len(files)} errors={len(errs)} error_files={len(per_file)} zero_error={len(res['zero_error_files'])}")
    print("top codes:", ", ".join(f"{k}={v}" for k, v in list(res["by_code"].items())[:10]))
    if args.files:
        for fname, ds in per_file.items():
            print(f"--- {fname}: {len(ds)} errors")
            for d in ds[:80]:
                print(f"  L{d['line']}: {d['code']} {d['msg']}")
    else:
        print("top files:", ", ".join(f"{k}({v})" for k, v in list(res["per_file"].items())[:15]))


if __name__ == "__main__":
    main()
