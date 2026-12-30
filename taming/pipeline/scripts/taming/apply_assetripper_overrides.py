#!/usr/bin/env python3
"""Apply Taming/Meiko AssetRipper customizations onto upstream AssetRipper Source.

The MeikoMei16/AssetRipper-CLI ExportRunner CLI depends on Meiko's primary-export
parallelism/profile-selection API and parallel asset loading. Real IL2CPP IL
recovery for Unity 6000.0.x metadata v31.1 requires Cpp2IL.Core 1.0.11 (1.0.9,
pinned by upstream 39e7088, mis-resolves static fields that have constant siblings
and corrupts float/object locals), which needs AssetRipper.CIL 1.3.2 and dropped
the legacy Arm64InstructionSet (IL2CppManager.cs override switches that
registration to NewArmV8InstructionSet and keeps AsmResolver.DotNet 6.0.1).

The ILSpy engine is also upgraded from AssetRipper's stale fork
AssetRipper.ICSharpCode.Decompiler 11.0.0.9313-rc to upstream
ICSharpCode.Decompiler 11.3.0.10298. With 11.0.0.9313-rc, 31/1040 types in the
Cpp2IL-recovered Assembly-CSharp.dll throw during decompilation (5 bad methods);
WholeProjectDecompiler aborts the entire assembly on the first exception and
AssetRipper then writes 'Dummy class' files for every missing script (295/331).
ILSpy 11.3 recovers per method: all 1040 types and all 386 project files
decompile (0 failures, 0 Dummy, 0 empty) with failed members isolated as
'// ILSpy could not decompile this member' comments instead of wiping the
project. Two compatibility overrides keep AssetRipper building against 11.3:
  - AssetRipper.Export/Scripts/ILSpyAssemblyResolver.cs
    (new IAssemblyResolver.BeginSnapshot() + nullable MetadataFile signatures)
  - AssetRipper.Export.PrimaryContent/Scripts/ProjectFileWriter.cs
    (WriteReference now takes IAssemblyReference instead of AssemblyReference)

Usage: apply_assetripper_overrides.py <path-to-vendor/assetripper/Source>
"""
from __future__ import annotations

from pathlib import Path
import shutil
import sys

# Override files copied verbatim over the upstream Source tree.
# Each file is based on upstream AssetRipper 39e7088af8 with Meiko's customizations
# re-applied (parallel GameBundle loading, PrimaryContentExporter profile/parallel
# export API + stats records, per-collection export locks, texture export error
# handling, and streamed texture data priority fixes).
EXPECTED_OVERRIDES = [
    "AssetRipper.Assets/Bundles/GameBundle.FromPaths.cs",
    "AssetRipper.Export.PrimaryContent/ExportCollectionBase.cs",
    "AssetRipper.Export.PrimaryContent/PrimaryContentExporter.cs",
    "AssetRipper.Export.PrimaryContent/Scripts/ProjectFileWriter.cs",
    "AssetRipper.Export.PrimaryContent/Scripts/ScriptExportCollection.cs",
    "AssetRipper.Export.PrimaryContent/SingleExportCollection.cs",
    "AssetRipper.Export/Scripts/ILSpyAssemblyResolver.cs",
    "AssetRipper.Export.PrimaryContent/Textures/TextureExporter.cs",
    "AssetRipper.Import/Structure/Assembly/Managers/IL2CppManager.cs",
    "AssetRipper.SourceGenerated.Extensions/ImageTextureExtensions.cs",
    "AssetRipper.SourceGenerated.Extensions/Texture2DArrayExtensions.cs",
    "AssetRipper.SourceGenerated.Extensions/Texture2DExtensions.cs",
]

# Cpp2IL.Core 1.0.11 contains the IL recovery fixes needed for Unity 6000.0.x
# (x86 LEA decoding, float/constant handling, static field constant checks,
# generic method resolution) and requires AsmResolver.DotNet 6.0.1 and
# AssetRipper.CIL 1.3.2. The IL2CppManager.cs override adapts the removed
# Arm64InstructionSet registration to NewArmV8InstructionSet.
CSPROJ_EDITS = {
    "AssetRipper.Import/AssetRipper.Import.csproj": [
        (
            '<PackageReference Include="AssetRipper.Cpp2IL.Core" Version="1.0.9" />',
            '<PackageReference Include="AssetRipper.Cpp2IL.Core" Version="1.0.11" />',
        ),
        # Required transitively by Cpp2IL 1.0.11; make it explicit alongside Cpp2IL.
        (
            '<PackageReference Include="AssetRipper.Cpp2IL.Core" Version="1.0.11" />',
            '<PackageReference Include="AssetRipper.Cpp2IL.Core" Version="1.0.11" />\n'
            '\t\t<PackageReference Include="AssetRipper.CIL" Version="1.3.2" />',
        ),
    ],
    "AssetRipper.Processing/AssetRipper.Processing.csproj": [
        (
            '<PackageReference Include="AssetRipper.CIL" Version="1.3.1" />',
            '<PackageReference Include="AssetRipper.CIL" Version="1.3.2" />',
        ),
    ],
    # Upstream ILSpy 11.3.0.10298 recovers per method instead of aborting the
    # whole assembly/type, and fixes the BitSet/IndexOutOfRange crashes seen
    # with AssetRipper's stale 11.0.0.9313-rc fork pin.
    "AssetRipper.Export/AssetRipper.Export.csproj": [
        (
            '<PackageReference Include="AssetRipper.ICSharpCode.Decompiler" Version="11.0.0.9313-rc" />',
            '<PackageReference Include="ICSharpCode.Decompiler" Version="11.3.0.10298" />',
        ),
    ],
    "AssetRipper.AssemblyDumper.Recompiler/AssetRipper.AssemblyDumper.Recompiler.csproj": [
        (
            '<PackageReference Include="AssetRipper.ICSharpCode.Decompiler" Version="11.0.0.9313-rc" />',
            '<PackageReference Include="ICSharpCode.Decompiler" Version="11.3.0.10298" />',
        ),
    ],
}


def apply(root: Path) -> None:
    overrides_root = Path(__file__).resolve().parent / "assetripper_overrides"
    for rel in EXPECTED_OVERRIDES:
        src = overrides_root / rel
        if not src.is_file():
            raise SystemExit(f"missing override file: {src}")
        dst = root / rel
        if not dst.is_file():
            raise SystemExit(f"upstream source missing target file: {dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        print(f"override: {rel}")

    for rel, replacements in CSPROJ_EDITS.items():
        p = root / rel
        if not p.is_file():
            raise SystemExit(f"upstream source missing csproj: {p}")
        text = p.read_text(encoding="utf-8-sig")
        for old, new in replacements:
            if old not in text:
                raise SystemExit(f"anchor not found in {rel}: {old!r}")
            text = text.replace(old, new, 1)
        p.write_text(text, encoding="utf-8-sig")
        print(f"patched: {rel}")

    # Verify final dependency pins required for IL recovery / AsmResolver 6.0.1 compatibility.
    checks = {
        "AssetRipper.Import/AssetRipper.Import.csproj": [
            'Include="AsmResolver.DotNet" Version="6.0.1"',
            'Include="AssetRipper.Cpp2IL.Core" Version="1.0.11"',
            'Include="AssetRipper.CIL" Version="1.3.2"',
        ],
        "AssetRipper.Processing/AssetRipper.Processing.csproj": [
            'Include="AssetRipper.CIL" Version="1.3.2"',
        ],
        "AssetRipper.SerializationLogic/AssetRipper.SerializationLogic.csproj": [
            'Include="AsmResolver.DotNet" Version="6.0.1"',
        ],
        "AssetRipper.Export/AssetRipper.Export.csproj": [
            'Include="ICSharpCode.Decompiler" Version="11.3.0.10298"',
        ],
        "AssetRipper.AssemblyDumper.Recompiler/AssetRipper.AssemblyDumper.Recompiler.csproj": [
            'Include="ICSharpCode.Decompiler" Version="11.3.0.10298"',
        ],
    }
    for rel, needles in checks.items():
        text = (root / rel).read_text(encoding="utf-8-sig")
        for needle in needles:
            if needle not in text:
                raise SystemExit(f"verification failed: {rel} lacks {needle}")
    # Make sure no csproj still pulls AssetRipper's stale ILSpy fork.
    for csproj in root.rglob("*.csproj"):
        text = csproj.read_text(encoding="utf-8-sig", errors="replace")
        if "AssetRipper.ICSharpCode.Decompiler" in text:
            raise SystemExit(
                f"verification failed: {csproj.relative_to(root)} still references AssetRipper.ICSharpCode.Decompiler"
            )
    print(
        f"Applied {len(EXPECTED_OVERRIDES)} overrides, Cpp2IL 1.0.11 / CIL 1.3.2, "
        f"and ILSpy ICSharpCode.Decompiler 11.3.0.10298 pins"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: apply_assetripper_overrides.py <vendor Source dir>")
    source_root = Path(sys.argv[1])
    if not (source_root / "AssetRipper.Import").is_dir():
        raise SystemExit(f"not an AssetRipper Source tree: {source_root}")
    apply(source_root)
