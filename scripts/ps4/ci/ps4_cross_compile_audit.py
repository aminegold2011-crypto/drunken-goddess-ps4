#!/usr/bin/env python3
"""Audit PS4 cross-compile artifacts and write the CI summary.

Companion to ``build-ps4-cross-compile.sh`` (task s09).  It consumes the
per-target results TSV emitted by the bash driver plus the copied libraries,
ELF executables and object files under ``--out-dir`` and verifies:

* every static library is a non-empty ``ar`` archive and every executable is
  an ELF64 x86-64 PIE (``ET_DYN``) with a non-zero entry point;
* every executable only records OpenOrbis SDK stub libraries in ``DT_NEEDED``
  and all of its undefined symbols (including ``sce*`` imports) are exported
  by those stub libraries;
* every object file is an ELF64 x86-64 relocatable file and every undefined
  ``sce*`` symbol in every object is exported by the pinned OpenOrbis stub
  libraries;
* expected PS4 backend markers are present in the objects that implement them
  (platform libkernel, audio sceAudioOut, input scePad, video sceVideoOut/GNM)
  and expected SDK libraries appear in the linked executables' ``DT_NEEDED``.

Outputs written to ``--out-dir``: ``summary.md``, ``summary.json``,
``symbol-audit.txt``, ``symbol-audit.json``, ``build-info.txt``.
Exit code 0 only when every non-skipped target built and passed its audit.
Requires only the Python standard library plus host ``readelf``/``nm``.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# OpenOrbis v0.5.4 stub libraries used by our PS4 backends.  Any DT_NEEDED
# entry outside this allow-list (for example a host libc/libstdc++ library)
# fails the audit, and every sce* import in compiled objects must be exported
# by one of these libs.
STUB_LIBS = (
    "libkernel.so",
    "libSceAudioOut.so",
    "libSceUserService.so",
    "libScePad.so",
    "libSceGnmDriver.so",
    "libSceVideoOut.so",
)

# Undefined sce* symbols each PS4 backend object group must reference.  This
# proves the PS4 source selection really happened (and not the host fallback).
TARGET_MARKERS: dict[str, tuple[str, ...]] = {
    "dg_platform": ("sceKernelGetProcessTime", "sceKernelLoadStartModule"),
    "dg_audio": ("sceAudioOutInit", "sceAudioOutOpen", "sceAudioOutOutput"),
    "dg_input": (
        "scePadInit",
        "scePadOpen",
        "scePadReadState",
        "sceUserServiceInitialize",
        "sceUserServiceGetInitialUser",
        "sceUserServiceGetForegroundUser",
        "sceUserServiceTerminate",
    ),
    "dg_video": (
        "sceVideoOutOpen",
        "sceVideoOutSubmitFlip",
        "sceGnmSubmitDone",
    ),
}

# SDK stub libraries each linked executable must list in DT_NEEDED (subset
# check; extra allowed stub libs are fine as long as they are in STUB_LIBS).
EXPECTED_ELF_LIBS: dict[str, tuple[str, ...]] = {
    "drunken_goddess.elf": ("libkernel.so",),
    "dg_headless_loop.elf": ("libkernel.so",),
    "dg_replay.elf": ("libkernel.so", "libScePad.so"),
    "dg_telemetry_demo.elf": ("libkernel.so",),
    "dg_vertical_slice.elf": (
        "libkernel.so",
        "libSceAudioOut.so",
        "libSceUserService.so",
        "libScePad.so",
        "libSceVideoOut.so",
        "libSceGnmDriver.so",
    ),
    "dg_ps4_firstlight.elf": (
        "libkernel.so",
        "libSceGnmDriver.so",
        "libSceVideoOut.so",
    ),
    "dg_ps4_probe.elf": (
        "libkernel.so",
        "libSceAudioOut.so",
        "libSceUserService.so",
        "libScePad.so",
        "libSceVideoOut.so",
        "libSceGnmDriver.so",
    ),
    "dg_ps4_video_smoke.elf": (
        "libkernel.so",
        "libSceGnmDriver.so",
        "libSceVideoOut.so",
    ),
}

TARGET_NOTES: dict[str, str] = {
    "dg_platform": "OpenOrbis libkernel backend",
    "dg_text": "wired into root build by s09",
    "dg_bar_rules": "pure C++ bar/drink/skill rules (gameplay)",
    "dg_render": "shared/null/software + PS4 fallback GCM hook (GNM backend skipped)",
    "dg_avsync": "wired into root build by s09",
    "dg_replay": "wired into root build by s09",
    "dg_replay_cli": "replay CLI executable (output bin/dg_replay.elf)",
    "dg_slice": "vertical slice integration library",
    "dg_video": "DG_VIDEO_PS4_ORBIS=ON; ps4_videoout_orbis.cpp compiled",
    "dg_audio": "PS4 sceAudioOut + UserService backend",
    "dg_input": "PS4 scePad + sceUserService backend",
    "drunken_goddess": "clean-room runtime entry",
    "dg_telemetry_demo": "telemetry demo",
    "dg_vertical_slice": "full runtime slice (audio/video/input/render/save)",
    "dg_ps4_firstlight": "skipped: requires OpenGNM headers + libopengnm.a",
    "dg_ps4_probe": "standalone PS4 device validation probe (s15)",
    "dg_ps4_video_smoke": (
        "skipped: requires OpenGNM headers + libopengnm.a "
        "(built and packaged by the ps4-gnm job)"
    ),
}

NEEDED_RE = re.compile(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]")
NM_UNDEF_RE = re.compile(r"^\s*[Uuwv]\s+(\S+)\s*$")

GAPS = [
    {
        "target": "dg_render (GNM/OpenGNM backend, DG_PS4_GNM=1)",
        "related_target": "dg_ps4_firstlight",
        "status": "skipped",
        "reason": (
            "OpenOrbis v0.5.4 does not ship OpenGNM headers or an Orbis "
            "libopengnm.a. dg_render still builds all shared/null/software "
            "sources plus the PS4 nullptr GCM hook stub (DG_RENDER_PS4_GNM=OFF)."
        ),
        "unblock": (
            "Provide OpenGNM (s06 built upstream commit "
            "4b295ca54c82c83acf308d1c646a2dfa9ae57350 for Orbis) and configure "
            "with -DDG_RENDER_PS4_GNM=ON -DDG_OPENGNM_INCLUDE_DIR=<opengnm/include> "
            "-DDG_OPENORBIS_INCLUDE_DIR=<toolchain>/include "
            "-DDG_OPENGNM_LIBRARY=<libopengnm.a>."
        ),
    },
    {
        "target": "dg_ps4_video_smoke (s10 Ps4VideoPresenter + GNM flip queue)",
        "related_target": "dg_ps4_video_smoke",
        "status": "skipped",
        "reason": (
            "Same OpenGNM/OpenOrbis dependency as dg_ps4_firstlight; this "
            "DG_RENDER_PS4_GNM=OFF matrix does not ship OpenGNM. The ps4-gnm "
            "CI job cross-compiles, ELF-verifies and packages it as "
            "DGOD00004 (video-smoke: RESULT PASS marker; console run pending)."
        ),
        "unblock": (
            "Run the ps4-gnm workflow job or build locally with pinned "
            "OpenGNM (scripts/ps4/ci/build-ps4-gnm.sh); then install the "
            "fake PKG/ELF on hardware for the on-console smoke test."
        ),
    },
    {
        "target": "dg_video (FFmpeg software decode hook, DG_VIDEO_ENABLE_FFMPEG=ON)",
        "related_target": "dg_video",
        "status": "disabled",
        "reason": (
            "OpenOrbis v0.5.4 has no FFmpeg headers/libraries; "
            "ps4_ffmpeg_hook.cpp builds its no-FFmpeg stub. The OpenOrbis "
            "sceVideoOut/sceGnmDriver backend is enabled and audited."
        ),
        "unblock": (
            "Cross-build FFmpeg for Orbis and pass -DDG_VIDEO_ENABLE_FFMPEG=ON "
            "-DDG_FFMPEG_INCLUDE_DIR=... -DDG_FFMPEG_LIBRARY_DIR=... "
            "(plus DG_FFMPEG_EXTRA_LINK_LIBRARIES if static)."
        ),
    },
]


def run_tool(tool: str, args: list[str]) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            [tool, *args],
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
    except OSError as exc:
        return 127, "", str(exc)
    return proc.returncode, proc.stdout, proc.stderr


def parse_elf_header(text: str) -> dict[str, str]:
    info: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        for key, prefix in (
            ("class", "Class:"),
            ("type", "Type:"),
            ("machine", "Machine:"),
            ("entry", "Entry point address:"),
        ):
            if stripped.startswith(prefix):
                info[key] = stripped[len(prefix) :].strip()
    return info


def parse_needed(text: str) -> list[str]:
    return sorted({m.group(1) for m in NEEDED_RE.finditer(text)})


def parse_nm_undefined(text: str) -> list[str]:
    return sorted({m.group(1) for m in (NM_UNDEF_RE.match(l) for l in text.splitlines()) if m})


def parse_nm_defined(text: str) -> set[str]:
    syms: set[str] = set()
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 3:
            syms.add(parts[-1].split("@")[0])
    return syms


def load_stub_exports(
    toolchain: Path, nm: str, errors: list[str]
) -> tuple[dict[str, set[str]], set[str]]:
    exports: dict[str, set[str]] = {}
    for lib in STUB_LIBS:
        path = toolchain / "lib" / lib
        if not path.is_file():
            errors.append(f"OpenOrbis stub library missing: {path}")
            exports[lib] = set()
            continue
        rc, out, err = run_tool(nm, ["-D", "--defined-only", str(path)])
        if rc != 0:
            errors.append(f"nm failed on {lib}: {err.strip() or 'exit ' + str(rc)}")
            exports[lib] = set()
            continue
        syms = parse_nm_defined(out)
        if not syms:
            errors.append(f"no exported dynamic symbols parsed from {lib}")
        exports[lib] = syms
    union: set[str] = set()
    for syms in exports.values():
        union |= syms
    return exports, union


def is_sce_symbol(symbol: str) -> bool:
    return symbol.startswith("sce") or symbol.startswith("__sce")


def audit_objects(
    target: str,
    objects_dir: Path,
    toolchain_lib_names: set[str],
    tool_errors: list[str],
    readelf: str,
    nm: str,
) -> dict:
    result: dict = {
        "objects_dir": str(objects_dir),
        "objects_audited": 0,
        "elf_ok": True,
        "undefined_symbols": 0,
        "sce_imports": [],
        "unresolved_sce": [],
        "errors": [],
    }
    if not objects_dir.is_dir():
        result["errors"].append(f"{target}: object directory missing: {objects_dir}")
        result["elf_ok"] = False
        return result

    obj_files = sorted(
        p for p in objects_dir.rglob("*") if p.is_file() and p.suffix in (".o", ".obj")
    )
    if not obj_files:
        result["errors"].append(f"{target}: no object files under {objects_dir}")
        result["elf_ok"] = False
        return result

    undef_total = 0
    sce_imports: set[str] = set()
    for obj in obj_files:
        rel = obj.relative_to(objects_dir).as_posix()
        rc, out, err = run_tool(readelf, ["-h", str(obj)])
        if rc != 0:
            msg = f"{target}/{rel}: readelf failed: {err.strip() or 'exit ' + str(rc)}"
            result["errors"].append(msg)
            tool_errors.append(msg)
            result["elf_ok"] = False
            continue
        header = parse_elf_header(out)
        if header.get("class") != "ELF64":
            result["errors"].append(f"{target}/{rel}: not ELF64 ({header.get('class')})")
            result["elf_ok"] = False
        if "X86-64" not in header.get("machine", ""):
            result["errors"].append(
                f"{target}/{rel}: not x86-64 ({header.get('machine')})"
            )
            result["elf_ok"] = False
        if not header.get("type", "").startswith("REL"):
            result["errors"].append(
                f"{target}/{rel}: not a relocatable object ({header.get('type')})"
            )
            result["elf_ok"] = False

        rc, out, err = run_tool(nm, ["-u", str(obj)])
        if rc != 0:
            msg = f"{target}/{rel}: nm failed: {err.strip() or 'exit ' + str(rc)}"
            result["errors"].append(msg)
            tool_errors.append(msg)
            continue
        undef = parse_nm_undefined(out)
        undef_total += len(undef)
        sce_imports.update(s for s in undef if is_sce_symbol(s))

    unresolved = sorted(s for s in sce_imports if s not in toolchain_lib_names)
    if unresolved:
        result["errors"].append(
            f"{target}: sce* imports not exported by OpenOrbis stub libs: "
            + ", ".join(unresolved)
        )
    markers = TARGET_MARKERS.get(target, ())
    missing_markers = [m for m in markers if m not in sce_imports]
    if missing_markers:
        result["errors"].append(
            f"{target}: missing expected PS4 backend imports: " + ", ".join(missing_markers)
        )
    result.update(
        {
            "objects_audited": len(obj_files),
            "undefined_symbols": undef_total,
            "sce_imports": sorted(sce_imports),
            "unresolved_sce": unresolved,
            "required_imports": list(markers),
            "missing_required_imports": missing_markers,
        }
    )
    return result


def audit_library(
    row: dict,
    out_dir: Path,
    stub_exports: dict[str, set[str]],
    stub_union: set[str],
    readelf: str,
    nm: str,
    tool_errors: list[str],
) -> dict:
    target = row["target"]
    output = row["output"]
    errors: list[str] = []
    lib_path = out_dir / "lib" / output
    archive_bytes = 0
    archive_ok = False
    if not lib_path.is_file():
        errors.append(f"{target}: static library missing: lib/{output}")
    else:
        archive_bytes = lib_path.stat().st_size
        with lib_path.open("rb") as handle:
            magic = handle.read(8)
        if magic != b"!<arch>\n":
            errors.append(f"{target}: lib/{output} is not an ar archive")
        elif archive_bytes == 0:
            errors.append(f"{target}: lib/{output} is empty")
        else:
            archive_ok = True

    obj_audit = audit_objects(
        target, out_dir / "objects" / target, stub_union, tool_errors, readelf, nm
    )
    errors.extend(obj_audit["errors"])
    if row["objects"] != obj_audit["objects_audited"]:
        errors.append(
            f"{target}: object count mismatch (results.tsv={row['objects']}, "
            f"audited={obj_audit['objects_audited']})"
        )
    return {
        "target": target,
        "module": row["module"],
        "kind": "library",
        "output": output,
        "archive_ok": archive_ok,
        "bytes": archive_bytes,
        "audit_ok": not errors,
        "errors": errors,
        "symbol_audit": obj_audit,
    }


def audit_executable(
    row: dict,
    out_dir: Path,
    toolchain: Path,
    stub_exports: dict[str, set[str]],
    readelf: str,
    nm: str,
    tool_errors: list[str],
) -> dict:
    target = row["target"]
    output = row["output"]
    errors: list[str] = []
    elf_path = out_dir / "bin" / output
    audit: dict = {
        "target": target,
        "module": row["module"],
        "kind": "executable",
        "output": output,
        "elf_ok": False,
        "bytes": 0,
        "needed": [],
        "undefined_symbols": 0,
        "sce_imports": [],
        "unresolved_symbols": [],
        "audit_ok": False,
        "errors": errors,
    }
    if not elf_path.is_file():
        errors.append(f"{target}: ELF missing: bin/{output}")
        return audit
    audit["bytes"] = elf_path.stat().st_size
    with elf_path.open("rb") as handle:
        magic = handle.read(4)
    if magic != b"\x7fELF":
        errors.append(f"{target}: bin/{output} lacks ELF magic")
        return audit
    rc, out, err = run_tool(readelf, ["-h", str(elf_path)])
    if rc != 0:
        msg = f"{target}: readelf -h failed: {err.strip() or 'exit ' + str(rc)}"
        errors.append(msg)
        tool_errors.append(msg)
        return audit
    header = parse_elf_header(out)
    if header.get("class") != "ELF64":
        errors.append(f"{target}: not ELF64 ({header.get('class')})")
    if "X86-64" not in header.get("machine", ""):
        errors.append(f"{target}: not x86-64 ({header.get('machine')})")
    if not header.get("type", "").startswith("DYN"):
        errors.append(f"{target}: not a PIE/DYN executable ({header.get('type')})")
    entry = header.get("entry", "")
    try:
        if int(entry, 16) == 0:
            errors.append(f"{target}: entry point is zero ({entry})")
    except ValueError:
        errors.append(f"{target}: could not parse entry point ({entry!r})")

    rc, out, err = run_tool(readelf, ["-d", str(elf_path)])
    if rc != 0:
        msg = f"{target}: readelf -d failed: {err.strip() or 'exit ' + str(rc)}"
        errors.append(msg)
        tool_errors.append(msg)
        return audit
    needed = parse_needed(out)
    audit["needed"] = needed
    for lib in needed:
        if lib not in STUB_LIBS:
            errors.append(f"{target}: unexpected DT_NEEDED library {lib!r}")
        elif not (toolchain / "lib" / lib).is_file():
            errors.append(f"{target}: DT_NEEDED library missing from toolchain: {lib}")
    for lib in EXPECTED_ELF_LIBS.get(output, ()):
        if lib not in needed:
            errors.append(f"{target}: expected DT_NEEDED library absent: {lib}")

    rc, out, err = run_tool(nm, ["-u", str(elf_path)])
    if rc != 0:
        msg = f"{target}: nm -u failed: {err.strip() or 'exit ' + str(rc)}"
        errors.append(msg)
        tool_errors.append(msg)
        return audit
    undef = parse_nm_undefined(out)
    available: set[str] = set()
    for lib in needed:
        available |= stub_exports.get(lib, set())
    unresolved = sorted(s for s in undef if s not in available)
    if unresolved:
        errors.append(
            f"{target}: unresolved undefined symbols (first 8): "
            + ", ".join(unresolved[:8])
        )
    sce_imports = sorted(s for s in undef if is_sce_symbol(s))
    audit.update(
        {
            "elf_ok": True,
            "undefined_symbols": len(undef),
            "sce_imports": sce_imports,
            "unresolved_symbols": unresolved,
            "audit_ok": not errors,
        }
    )
    return audit


def read_openorbis_marker(toolchain: Path) -> dict[str, str]:
    marker = toolchain / ".dgps4-openorbis-ci"
    info: dict[str, str] = {}
    if marker.is_file():
        for line in marker.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                info[key.strip()] = value.strip()
    if "openorbis_version" not in info:
        info["openorbis_version"] = os.environ.get("OPENORBIS_VERSION", "unknown")
    if "openorbis_sha256" not in info:
        info["openorbis_sha256"] = os.environ.get("OPENORBIS_SHA256", "unknown")
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--toolchain", required=True, type=Path)
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--readelf", required=True)
    parser.add_argument("--nm", required=True)
    parser.add_argument("--host", default="unknown")
    parser.add_argument("--platform-tools", default="unknown")
    parser.add_argument("--compiler", default="unknown")
    parser.add_argument("--linker", default="unknown")
    parser.add_argument("--cmake", default="unknown")
    parser.add_argument("--generator", default="unknown")
    parser.add_argument("--render-gnm", default="OFF")
    parser.add_argument("--video-orbis", default="ON")
    args = parser.parse_args()

    out_dir: Path = args.out_dir.resolve()
    toolchain: Path = args.toolchain.resolve()
    tool_errors: list[str] = []

    rows: list[dict] = []
    with args.results.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        for raw in reader:
            if not raw.get("target"):
                continue
            rows.append(
                {
                    "target": raw["target"],
                    "module": raw["module"],
                    "kind": raw["kind"],
                    "output": raw["output"],
                    "status": raw["status"],
                    "rc": int(raw["rc"]),
                    "warnings": int(raw["warnings"]),
                    "errors": int(raw["errors"]),
                    "objects": int(raw["objects"]),
                    "bytes": int(raw["bytes"]),
                    "log": raw["log"],
                }
            )
    if not rows:
        print("ERROR: results TSV contains no targets", file=sys.stderr)
        return 1

    stub_exports, stub_union = load_stub_exports(toolchain, args.nm, tool_errors)

    target_results: list[dict] = []
    for row in rows:
        entry: dict = dict(row)
        entry["note"] = TARGET_NOTES.get(row["target"], "")
        entry["audit_ok"] = False
        entry["audit_errors"] = []
        entry["symbol_audit"] = {}
        if row["status"] == "skipped":
            entry["audit_ok"] = True
            entry["note"] = TARGET_NOTES.get(
                row["target"], "skipped: external dependency unavailable"
            )
            target_results.append(entry)
            continue
        if row["status"] != "pass":
            entry["audit_errors"] = [f"{row['target']}: build failed (exit {row['rc']})"]
            target_results.append(entry)
            continue
        if row["kind"] == "library":
            lib = audit_library(
                row, out_dir, stub_exports, stub_union, args.readelf, args.nm, tool_errors
            )
            entry["symbol_audit"] = lib["symbol_audit"]
            entry["audit_ok"] = lib["audit_ok"]
            entry["audit_errors"] = lib["errors"]
            entry["bytes"] = lib["bytes"]
        elif row["kind"] == "executable":
            exe = audit_executable(
                row,
                out_dir,
                toolchain,
                stub_exports,
                args.readelf,
                args.nm,
                tool_errors,
            )
            audit_payload = dict(exe)
            audit_payload.pop("target", None)
            audit_payload.pop("module", None)
            audit_payload.pop("kind", None)
            audit_payload.pop("output", None)
            audit_payload.pop("audit_ok", None)
            audit_payload.pop("errors", None)
            entry["symbol_audit"] = audit_payload
            entry["audit_ok"] = exe["audit_ok"]
            entry["audit_errors"] = exe["errors"]
            entry["bytes"] = exe["bytes"]
        else:
            entry["audit_errors"] = [f"{row['target']}: unknown target kind {row['kind']!r}"]
        target_results.append(entry)

    if tool_errors:
        # Tool invocation failures are always fatal even if a target's error
        # list did not capture them.
        for item in target_results:
            for err in item["audit_errors"]:
                if err not in tool_errors and "stub library" in err.lower():
                    tool_errors.append(err)

    passed = [t for t in target_results if t["status"] == "pass" and t["audit_ok"]]
    failed = [
        t
        for t in target_results
        if t["status"] not in ("pass", "skipped") or (t["status"] == "pass" and not t["audit_ok"])
    ]
    skipped = [t for t in target_results if t["status"] == "skipped"]
    warnings_total = sum(t["warnings"] for t in target_results)
    objects_total = sum(t["objects"] for t in target_results if t["status"] == "pass")
    libraries = [t for t in target_results if t["kind"] == "library" and t["status"] == "pass"]
    executables = [t for t in target_results if t["kind"] == "executable" and t["status"] == "pass"]

    distinct_sce_objects: set[str] = set()
    unresolved_total = 0
    for t in target_results:
        sa = t.get("symbol_audit") or {}
        if t["kind"] == "library" and t["status"] == "pass":
            distinct_sce_objects.update(sa.get("sce_imports") or [])
            unresolved_total += len(sa.get("unresolved_sce") or [])
        if t["kind"] == "executable" and t["status"] == "pass":
            unresolved_total += len(sa.get("unresolved_symbols") or [])

    overall_ok = not failed and not tool_errors
    marker_info = read_openorbis_marker(toolchain)
    toolchain_version = marker_info.get("openorbis_version", "unknown")
    toolchain_sha = marker_info.get("openorbis_sha256", "unknown")

    artifact_checksums_present = (out_dir / "SHA256SUMS.txt").is_file()

    # ------------------------------------------------------------------ JSON
    summary_json = {
        "overall": "pass" if overall_ok else "fail",
        "openorbis": marker_info,
        "toolchain_root": str(toolchain),
        "host": args.host,
        "platform_tools": args.platform_tools,
        "compiler": args.compiler,
        "linker": args.linker,
        "cmake": args.cmake,
        "cmake_generator": args.generator,
        "cmake_options": {
            "CMAKE_TOOLCHAIN_FILE": "cmake/toolchains/ps4.cmake",
            "CMAKE_BUILD_TYPE": "Release",
            "DG_BUILD_TESTS": "OFF",
            "DG_RENDER_PS4_GNM": args.render_gnm,
            "DG_VIDEO_PS4_ORBIS": args.video_orbis,
        },
        "counts": {
            "targets_total": len(target_results),
            "targets_passed": len(passed),
            "targets_failed": len(failed),
            "targets_skipped": len(skipped),
            "libraries_passed": len(libraries),
            "executables_passed": len(executables),
            "warnings_total": warnings_total,
            "objects_audited": objects_total,
            "distinct_sce_imports_in_objects": len(distinct_sce_objects),
            "unresolved_symbols_total": unresolved_total,
        },
        "targets": target_results,
        "skipped": [
            {"target": t["target"], "module": t["module"], "note": t["note"]}
            for t in skipped
        ],
        "gaps": GAPS,
        "tool_errors": tool_errors,
        "artifact_checksums_present": artifact_checksums_present,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary_json, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )

    symbol_audit_json = {
        "overall": "pass" if overall_ok else "fail",
        "toolchain_root": str(toolchain),
        "openorbis": marker_info,
        "stub_libs": list(STUB_LIBS),
        "stub_export_counts": {lib: len(syms) for lib, syms in stub_exports.items()},
        "libraries": [
            t["symbol_audit"] | {"target": t["target"], "output": t["output"]}
            for t in libraries
        ],
        "executables": [
            t["symbol_audit"] | {"target": t["target"], "output": t["output"]}
            for t in executables
        ],
        "totals": {
            "libraries_audited": len(libraries),
            "executables_audited": len(executables),
            "objects_audited": objects_total,
            "distinct_sce_imports_in_objects": len(distinct_sce_objects),
            "unresolved_symbols_total": unresolved_total,
            "tool_errors": tool_errors,
        },
    }
    (out_dir / "symbol-audit.json").write_text(
        json.dumps(symbol_audit_json, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )

    # ------------------------------------------------------------- text audit
    lines: list[str] = []
    lines.append("PS4 cross-compile symbol/import audit")
    lines.append(f"overall={'pass' if overall_ok else 'fail'}")
    lines.append(f"openorbis_version={toolchain_version}")
    lines.append(f"openorbis_sha256={toolchain_sha}")
    lines.append(f"toolchain_root={toolchain}")
    lines.append(
        "stub_export_counts="
        + ",".join(f"{lib}:{len(stub_exports[lib])}" for lib in STUB_LIBS)
    )
    lines.append("")
    lines.append("== Static libraries (objects: ELF64 x86-64 REL, sce* imports resolved) ==")
    for t in libraries:
        sa = t["symbol_audit"]
        verdict = "PASS" if t["audit_ok"] else "FAIL"
        lines.append(
            f"{verdict} {t['target']} output=lib/{t['output']} bytes={t['bytes']} "
            f"objects={sa.get('objects_audited', 0)} "
            f"undef={sa.get('undefined_symbols', 0)} "
            f"sce_imports={len(sa.get('sce_imports') or [])} "
            f"unresolved_sce={len(sa.get('unresolved_sce') or [])}"
        )
        if t["audit_errors"]:
            for err in t["audit_errors"]:
                lines.append(f"  ERROR {err}")
    lines.append("")
    lines.append("== Executables (ELF64 x86-64 DYN/PIE, imports resolved via DT_NEEDED) ==")
    for t in executables:
        sa = t["symbol_audit"]
        verdict = "PASS" if t["audit_ok"] else "FAIL"
        lines.append(
            f"{verdict} {t['target']} output=bin/{t['output']} bytes={t['bytes']} "
            f"needed=[{','.join(sa.get('needed') or [])}] "
            f"undef={sa.get('undefined_symbols', 0)} "
            f"sce_imports={len(sa.get('sce_imports') or [])} "
            f"unresolved={len(sa.get('unresolved_symbols') or [])}"
        )
        if t["audit_errors"]:
            for err in t["audit_errors"]:
                lines.append(f"  ERROR {err}")
    lines.append("")
    for t in target_results:
        if t["status"] == "skipped":
            lines.append(f"SKIPPED {t['target']} ({t['module']}): {t['note']}")
        elif t["status"] != "pass":
            lines.append(f"FAILED {t['target']} ({t['module']}): build exit {t['rc']}")
    lines.append("")
    lines.append(
        f"TOTAL libraries={len(libraries)} executables={len(executables)} "
        f"objects={objects_total} distinct_sce_imports={len(distinct_sce_objects)} "
        f"unresolved_symbols={unresolved_total} warnings={warnings_total} "
        f"failed_targets={len(failed)} skipped={len(skipped)}"
    )
    (out_dir / "symbol-audit.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ----------------------------------------------------------- summary.md
    md: list[str] = []
    md.append("# PS4 cross-compile matrix and symbol/import audit")
    md.append("")
    md.append(
        f"- **Overall:** {'PASS' if overall_ok else 'FAIL'} "
        f"({len(passed)} passed, {len(failed)} failed, {len(skipped)} skipped, "
        f"{warnings_total} warnings)"
    )
    md.append(
        f"- **OpenOrbis:** `{toolchain_version}` (sha256 `{toolchain_sha}`) at "
        f"`{toolchain}`"
    )
    md.append(f"- **Host:** `{args.host}` (host tools: `{args.platform_tools}`)")
    md.append(f"- **Compiler:** `{args.compiler}`")
    md.append(f"- **Linker:** `{args.linker}`")
    md.append(f"- **CMake:** `{args.cmake}` (generator: `{args.generator}`)")
    md.append(
        "- **CMake options:** `CMAKE_TOOLCHAIN_FILE=cmake/toolchains/ps4.cmake`, "
        f"`CMAKE_BUILD_TYPE=Release`, `DG_BUILD_TESTS=OFF`, "
        f"`DG_RENDER_PS4_GNM={args.render_gnm}`, "
        f"`DG_VIDEO_PS4_ORBIS={args.video_orbis}`, "
        f"`DG_OPENORBIS_INCLUDE_DIR=<toolchain>/include`"
    )
    md.append(
        f"- **Symbol/import audit:** {len(libraries)} libraries, {len(executables)} "
        f"executables, {objects_total} objects, {len(distinct_sce_objects)} distinct "
        f"`sce*` imports in objects, {unresolved_total} unresolved symbols"
    )
    if tool_errors:
        md.append("")
        md.append("**Tool errors:**")
        for err in tool_errors:
            md.append(f"- {err}")
    if failed:
        md.append("")
        md.append("**Failed targets:**")
        for t in failed:
            reasons = t["audit_errors"] or [f"build exit {t['rc']}"]
            md.append(f"- `{t['target']}` ({t['module']}): " + "; ".join(reasons))
    md.append("")
    md.append("## Target matrix")
    md.append("")
    md.append(
        "| Target | Module | Kind | Result | Warnings | Objects | Artifact | Bytes | Audit | Notes |"
    )
    md.append("|---|---|---|---|---:|---:|---|---:|---|---|")
    for t in target_results:
        status_label = t["status"].upper()
        if t["status"] == "pass":
            status_label = "PASS" if t["audit_ok"] else "FAIL (audit)"
        if t["status"] == "skipped":
            artifact = "-"
        else:
            artifact = (
                f"bin/{t['output']}"
                if t["kind"] == "executable"
                else f"lib/{t['output']}"
            )
        audit_label = "-"
        if t["status"] == "pass":
            audit_label = "PASS" if t["audit_ok"] else "FAIL"
        elif t["status"] == "fail":
            audit_label = "-"
        md.append(
            f"| `{t['target']}` | {t['module']} | {t['kind']} | {status_label} | "
            f"{t['warnings']} | {t['objects']} | `{artifact}` | {t['bytes']} | "
            f"{audit_label} | {t['note']} |"
        )
    md.append("")
    md.append("## Symbol and import audit")
    md.append("")
    md.append("### Executables")
    md.append("")
    md.append(
        "| ELF | Result | DT_NEEDED | Undefined | `sce*` imports | Unresolved |"
    )
    md.append("|---|---|---|---:|---:|---:|")
    for t in executables:
        sa = t["symbol_audit"]
        needed = ", ".join(sa.get("needed") or []) or "-"
        md.append(
            f"| `bin/{t['output']}` | {'PASS' if t['audit_ok'] else 'FAIL'} | "
            f"{needed} | {sa.get('undefined_symbols', 0)} | "
            f"{len(sa.get('sce_imports') or [])} | "
            f"{len(sa.get('unresolved_symbols') or [])} |"
        )
    md.append("")
    md.append("### Static libraries (PS4 backend imports in compiled objects)")
    md.append("")
    md.append("| Target | Result | Objects | Undefined syms | `sce*` imports | Unresolved `sce*` | Required backend markers |")
    md.append("|---|---|---:|---:|---:|---:|---|")
    for t in libraries:
        sa = t["symbol_audit"]
        required = sa.get("required_imports") or []
        if required:
            missing = sa.get("missing_required_imports") or []
            marker_text = (
                "all " + str(len(required)) + " present"
                if not missing
                else "missing: " + ", ".join(missing)
            )
        else:
            marker_text = "-"
        md.append(
            f"| `{t['target']}` | {'PASS' if t['audit_ok'] else 'FAIL'} | "
            f"{sa.get('objects_audited', 0)} | {sa.get('undefined_symbols', 0)} | "
            f"{len(sa.get('sce_imports') or [])} | "
            f"{len(sa.get('unresolved_sce') or [])} | {marker_text} |"
        )
    md.append("")
    md.append("## Toolchain gaps / skipped targets")
    md.append("")
    for gap in GAPS:
        md.append(f"- **{gap['target']}** — `{gap['status']}`: {gap['reason']}")
        md.append(f"  - Unblock: {gap['unblock']}")
    md.append(
        "- **Host unit tests** — not built here: `cmake/toolchains/ps4.cmake` forces "
        "`DG_BUILD_TESTS=OFF`; host CTest runs in `.github/workflows/build-host.yml` "
        "(Linux GCC C++17/20, Windows MSVC)."
    )
    md.append("")
    md.append("## Artifacts")
    md.append("")
    md.append("- `lib/` static libraries, `bin/` PS4 ELF executables")
    md.append("- `objects/<target>/` compiled ELF64 x86-64 objects per target")
    md.append("- `logs/configure.log`, `logs/target-<target>.log` build logs")
    md.append(
        "- `summary.md`, `summary.json`, `symbol-audit.txt`, `symbol-audit.json`, "
        "`build-info.txt`, `SHA256SUMS.txt`"
    )
    md.append("")
    (out_dir / "summary.md").write_text("\n".join(md), encoding="utf-8")

    # ----------------------------------------------------------- build-info
    info_lines = [
        f"openorbis_version={toolchain_version}",
        f"openorbis_sha256={toolchain_sha}",
        f"toolchain_root={toolchain}",
        f"host={args.host}",
        f"platform_tools={args.platform_tools}",
        f"compiler={args.compiler}",
        f"linker={args.linker}",
        f"cmake={args.cmake}",
        f"cmake_generator={args.generator}",
        "cmake_toolchain_file=cmake/toolchains/ps4.cmake",
        "cmake_build_type=Release",
        "dg_build_tests=OFF",
        f"dg_render_ps4_gnm={args.render_gnm}",
        f"dg_video_ps4_orbis={args.video_orbis}",
        f"dg_openorbis_include_dir={toolchain}/include",
        f"targets_total={len(target_results)}",
        f"targets_passed={len(passed)}",
        f"targets_failed={len(failed)}",
        f"targets_skipped={len(skipped)}",
        f"libraries_passed={len(libraries)}",
        f"executables_passed={len(executables)}",
        f"objects_audited={objects_total}",
        f"warnings_total={warnings_total}",
        f"distinct_sce_imports_in_objects={len(distinct_sce_objects)}",
        f"unresolved_symbols_total={unresolved_total}",
        f"symbol_audit={'pass' if overall_ok else 'fail'}",
    ]
    (out_dir / "build-info.txt").write_text("\n".join(info_lines) + "\n", encoding="utf-8")

    print(
        f"[ps4-cross-audit] overall={'PASS' if overall_ok else 'FAIL'} "
        f"passed={len(passed)} failed={len(failed)} skipped={len(skipped)} "
        f"libraries={len(libraries)} executables={len(executables)} "
        f"objects={objects_total} warnings={warnings_total} "
        f"distinct_sce_imports={len(distinct_sce_objects)} "
        f"unresolved={unresolved_total}"
    )
    if not overall_ok:
        for t in failed:
            for err in t["audit_errors"] or [f"{t['target']}: build exit {t['rc']}"]:
                print(f"[ps4-cross-audit] ERROR: {err}", file=sys.stderr)
        for err in tool_errors:
            print(f"[ps4-cross-audit] ERROR: {err}", file=sys.stderr)
        if failed:
            print(
                f"[ps4-cross-audit] ERROR: {len(failed)} target(s) failed; "
                "see summary.md and logs/",
                file=sys.stderr,
            )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
