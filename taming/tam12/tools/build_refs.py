#!/usr/bin/env python3
"""Rebuild the Roslyn reference set (unityrefs/refs2) used by the tam12 compile harness.

Inputs (all public / local): an extracted Unity 6000.0.85f1 editor, the taming-scripts.zip
plugin DLLs, the real System.Runtime.CompilerServices.Unsafe.dll (NuGet 6.0.0, 18,024 B),
and Assembly-CSharp-firstpass.dll from the MDRG export artifact. The 1,536-byte Unsafe
facade exported by AssetRipper is skipped; compile_real.py adds the real assembly.
"""
import argparse
import shutil
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unity-data", default=r"C:\Unity6000\Editor\Data")
    ap.add_argument("--plugins", default=r"C:\taming\scripts-raw\Assets\Plugins")
    ap.add_argument("--unsafe", required=True, help="real System.Runtime.CompilerServices.Unsafe.dll")
    ap.add_argument("--firstpass", required=True, help="Assembly-CSharp-firstpass.dll")
    ap.add_argument("--out", default=r"C:\taming\unityrefs\refs2")
    args = ap.parse_args()

    U = Path(args.unity_data)
    refs = Path(args.out)
    if refs.exists():
        shutil.rmtree(refs)
    refs.mkdir(parents=True)
    cands = [U / "NetStandard" / "ref" / "2.1.0" / "netstandard.dll"]
    cands += sorted((U / "NetStandard" / "compat" / "2.1.0" / "shims" / "netfx").glob("*.dll"))
    cands += sorted((U / "NetStandard" / "compat" / "2.1.0" / "shims" / "netstandard").glob("*.dll"))
    cands += sorted((U / "Managed" / "UnityEngine").glob("*.dll"))
    cands.append(U / "Managed" / "UnityEngine.dll")
    for p in sorted(Path(args.plugins).glob("*.dll")):
        if p.name == "UnityEngine.UnityConsentModule.dll":
            continue
        if p.name == "System.Runtime.CompilerServices.Unsafe.dll" and p.stat().st_size < 10000:
            continue
        cands.append(p)
    cands.append(Path(args.unsafe))
    cands.append(Path(args.firstpass))
    seen = set()
    out = []
    for c in cands:
        if not c.exists():
            print("missing", c)
            continue
        n = c.name.lower()
        if n in seen:
            continue
        seen.add(n)
        out.append(c)
    for c in out:
        shutil.copy2(c, refs / c.name)
    print("refs", len(out))
    print("unsafe bytes", (refs / "System.Runtime.CompilerServices.Unsafe.dll").stat().st_size)


if __name__ == "__main__":
    main()
