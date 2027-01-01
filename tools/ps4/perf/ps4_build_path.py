#!/usr/bin/env python3
"""Build the PS4 build-path performance harness sample and record ELF evidence.

Configures the repository with cmake/toolchains/ps4.cmake against an extracted
OpenOrbis PS4 toolchain (v0.5.4 / toolchain-llvm-18.tar.gz), builds:

  * dg_perf              static library (host + PS4 shared source)
  * dg_perf_ps4_sample   PS4 ELF linking dg_perf + dg_core + dg_platform

and writes analysis/perf/ps4_build_path.{json,md} with the exact commands, tool
versions, artifact hashes/sizes and parsed ELF headers/sections.

The build uses -DDG_RENDER_PS4_GNM=OFF because the OpenGNM/ps4-kit GNM add-on
library is not installed in this toolchain tree; the PS4 render target then
keeps the nullptr GCM hook stub. That does not affect the perf module, which
links only dg_core + dg_platform.

This script performs NO console execution: real PS4 runtime metrics remain
PENDING PS4 hardware. Exit codes: 0 built + evidence written; 1 build/check
failure; 2 missing toolchain/tools.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dg.perf.ps4_build/1"
PINNED_VERSION = "v0.5.4"
PINNED_ARCHIVE = "toolchain-llvm-18.tar.gz"
PINNED_SHA256 = "3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526"

ELF_TYPES = {0: "NONE", 1: "REL", 2: "EXEC", 3: "DYN", 4: "CORE"}
ELF_MACHINES = {62: "X86-64", 3: "Intel 80386", 40: "ARM", 183: "AArch64"}


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_tool(name: str, hints: list[Path] | None = None) -> str | None:
    suffixes = [".exe", ""] if os.name == "nt" else [""]
    for directory in hints or []:
        for suffix in suffixes:
            candidate = directory / (name + suffix)
            if candidate.is_file():
                return str(candidate)
    for suffix in suffixes:
        found = shutil.which(name + suffix)
        if found:
            return found
    return None


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 900) -> dict[str, Any]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    output = ((proc.stdout or "") + (proc.stderr or "")).splitlines()
    return {
        "command": cmd,
        "returncode": proc.returncode,
        "tail": output[-40:],
        "stdout": proc.stdout or "",
    }


def tool_version(tool: str | None, flag: str = "--version") -> str | None:
    if not tool:
        return None
    try:
        proc = subprocess.run([tool, flag], capture_output=True, text=True, timeout=30)
        lines = ((proc.stdout or "") + (proc.stderr or "")).splitlines()
        return lines[0].strip() if lines else None
    except Exception:
        return None


def parse_elf(path: Path) -> dict[str, Any] | None:
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF":
        return None
    ei_class = data[4]
    ei_data = data[5]
    ei_osabi = data[7]
    endian = "<" if ei_data == 1 else ">"
    if ei_class != 2 or ei_data != 1:
        return {"error": f"unsupported ELF class/data ({ei_class}/{ei_data})"}
    e_type, e_machine = struct.unpack_from(endian + "HH", data, 16)
    e_version, e_entry, e_phoff, e_shoff = struct.unpack_from(endian + "IQQQ", data, 20)
    e_flags, e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = struct.unpack_from(
        endian + "IHHHHHH", data, 48
    )
    result: dict[str, Any] = {
        "class": "ELF64",
        "data": "little-endian",
        "osabi": ei_osabi,
        "osabi_name": {0: "System V", 9: "FreeBSD"}.get(ei_osabi, f"ABI {ei_osabi}"),
        "type": e_type,
        "type_name": ELF_TYPES.get(e_type, f"type {e_type}"),
        "machine": e_machine,
        "machine_name": ELF_MACHINES.get(e_machine, f"machine {e_machine}"),
        "entry": hex(e_entry),
        "entry_nonzero": e_entry != 0,
        "program_header_count": e_phnum,
        "section_header_count": e_shnum,
        "section_names": [],
        "sections": {},
        "load_segments": [],
    }
    sections: list[dict[str, Any]] = []
    if e_shoff and e_shnum and e_shentsize >= 64:
        for index in range(e_shnum):
            offset = e_shoff + index * e_shentsize
            if offset + 64 > len(data):
                break
            (
                sh_name,
                sh_type,
                sh_flags,
                sh_addr,
                sh_offset,
                sh_size,
                sh_link,
                sh_info,
                sh_addralign,
                sh_entsize,
            ) = struct.unpack_from(endian + "IIQQQQIIQQ", data, offset)
            sections.append(
                {
                    "name_off": sh_name,
                    "type": sh_type,
                    "flags": sh_flags,
                    "addr": sh_addr,
                    "offset": sh_offset,
                    "size": sh_size,
                }
            )
        strtab_off = None
        if e_shstrndx < len(sections):
            strtab_off = sections[e_shstrndx]["offset"]
        for section in sections:
            name = ""
            if strtab_off is not None:
                start = strtab_off + section["name_off"]
                end = data.find(b"\x00", start)
                if end != -1:
                    name = data[start:end].decode("utf-8", errors="replace")
            section["name"] = name
            result["section_names"].append(name)
            if name in (
                ".text",
                ".rodata",
                ".data",
                ".bss",
                ".text.unlikely",
                ".init_array",
                ".fini_array",
                ".dynsym",
                ".dynstr",
                ".dynamic",
                ".rela.dyn",
                ".rela.plt",
                ".comment",
                ".eh_frame",
                ".got",
                ".plt",
            ):
                result["sections"][name] = {
                    "size": section["size"],
                    "addr": hex(section["addr"]),
                    "flags": hex(section["flags"]),
                    "type": section["type"],
                }
    if e_phoff and e_phnum and e_phentsize >= 56:
        for index in range(e_phnum):
            offset = e_phoff + index * e_phentsize
            if offset + 56 > len(data):
                break
            p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from(
                endian + "IIQQQQQQ", data, offset
            )
            if p_type == 1:  # PT_LOAD
                result["load_segments"].append(
                    {
                        "flags": p_flags,
                        "offset": p_offset,
                        "vaddr": hex(p_vaddr),
                        "filesz": p_filesz,
                        "memsz": p_memsz,
                        "align": p_align,
                    }
                )
    result["load_filesz_total"] = sum(seg["filesz"] for seg in result["load_segments"])
    result["load_memsz_total"] = sum(seg["memsz"] for seg in result["load_segments"])
    return result


def artifact_info(repo_root: Path, path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": str(path),
        "relative_path": (
            str(path.relative_to(repo_root)).replace("\\", "/")
            if path.is_relative_to(repo_root)
            else str(path).replace("\\", "/")
        ),
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
        "kind": "data",
    }
    header = path.read_bytes()[:16]
    if header.startswith(b"\x7fELF"):
        info["kind"] = "elf"
        info["elf"] = parse_elf(path)
    elif header.startswith(b"!<arch>\n"):
        info["kind"] = "ar_archive"
        info["ar_magic"] = "!<arch>"
    return info


def render_markdown(evidence: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# PS4 build-path evidence for the p81 performance harness")
    lines.append("")
    lines.append("> **Build-path evidence only.** The harness compiles and links as a real")
    lines.append("> PS4 ELF with the pinned OpenOrbis toolchain; it was NOT executed on PS4")
    lines.append("> hardware. Console frame/memory baselines remain PENDING hardware.")
    lines.append("")
    lines.append(f"- generated (UTC): `{evidence['generated_utc']}`")
    lines.append(f"- status: **{'PASS' if evidence['ok'] else 'FAIL'}**")
    lines.append(f"- toolchain: {evidence['toolchain']['name']} `{evidence['toolchain']['version']}`")
    lines.append(f"- toolchain root: `{evidence['toolchain']['root']}`")
    lines.append(
        f"- pinned archive: `{evidence['toolchain']['archive']}` sha256 "
        f"`{evidence['toolchain']['archive_sha256']}` (matches scripts/ps4/ci/install-openorbis-ci.sh)"
    )
    lines.append("")
    lines.append("## Tools")
    lines.append("")
    lines.append("| tool | version | path |")
    lines.append("|---|---|---|")
    for name, item in evidence["tools"].items():
        lines.append(f"| {name} | {item.get('version') or '-'} | `{item.get('path') or '-'}` |")
    lines.append("")
    lines.append("## Configure")
    lines.append("")
    lines.append(f"- returncode: {evidence['configure']['returncode']}")
    lines.append(f"- command: `{' '.join(evidence['configure']['command'])}`")
    if evidence["configure"]["returncode"] != 0:
        lines.append("")
        lines.append("```")
        lines.extend(evidence["configure"]["tail"])
        lines.append("```")
    lines.append("")
    lines.append("## Build")
    lines.append("")
    lines.append(f"- returncode: {evidence['build']['returncode']}")
    lines.append(f"- command: `{' '.join(evidence['build']['command'])}`")
    lines.append("")
    lines.append("```")
    lines.extend(evidence["build"]["tail"])
    lines.append("```")
    lines.append("")
    lines.append("## Artifacts")
    lines.append("")
    lines.append("| artifact | kind | bytes | sha256 |")
    lines.append("|---|---|---:|---|")
    for item in evidence["artifacts"].values():
        lines.append(
            f"| `{item['relative_path']}` | {item['kind']} | {item['bytes']} | `{item['sha256']}` |"
        )
    lines.append("")
    for name, item in evidence["artifacts"].items():
        elf = item.get("elf")
        if not elf:
            continue
        lines.append(f"### {name} ELF header")
        lines.append("")
        lines.append(
            f"- class={elf['class']} data={elf['data']} osabi={elf['osabi_name']} "
            f"type={elf['type_name']} machine={elf['machine_name']} entry={elf['entry']} "
            f"phnum={elf['program_header_count']} shnum={elf['section_header_count']}"
        )
        if elf.get("load_segments"):
            lines.append(
                f"- PT_LOAD segments: {len(elf['load_segments'])}, filesz total "
                f"{elf['load_filesz_total']} B, memsz total {elf['load_memsz_total']} B"
            )
        if elf.get("sections"):
            lines.append("")
            lines.append("| section | size (B) | flags |")
            lines.append("|---|---:|---|")
            for sec_name, sec in elf["sections"].items():
                lines.append(f"| `{sec_name}` | {sec['size']} | {sec['flags']} |")
        lines.append("")
    lines.append("## Compile commands (from compile_commands.json)")
    lines.append("")
    for entry in evidence["compile_commands"]:
        lines.append(f"- `{entry['file']}`")
        lines.append("")
        lines.append("```")
        lines.append(entry["command"])
        lines.append("```")
        lines.append("")
    lines.append("## Checks")
    lines.append("")
    lines.append("| check | ok | detail |")
    lines.append("|---|---|---|")
    for check in evidence["checks"]:
        lines.append(f"| `{check['name']}` | {check['ok']} | {check['detail']} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description="Build the PS4 perf harness sample and record ELF evidence.")
    parser.add_argument("--repo-root", default=str(repo_root))
    parser.add_argument(
        "--build-dir",
        default=str(repo_root.parent / "build-p81-ps4"),
        help="PS4 CMake build directory (default: sibling build-p81-ps4 next to the repo)",
    )
    parser.add_argument("--out-dir", default=str(repo_root / "analysis" / "perf"))
    parser.add_argument(
        "--toolchain",
        default=os.environ.get("OO_PS4_TOOLCHAIN") or os.environ.get("OPENORBIS_ROOT") or "",
        help="OpenOrbis PS4Toolchain root (or OO_PS4_TOOLCHAIN / OPENORBIS_ROOT)",
    )
    parser.add_argument(
        "--clang-dir",
        default=os.environ.get("PS4_LLVM_BIN", ""),
        help="directory containing clang/clang++/ld.lld/llvm-ar (default: PATH)",
    )
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    build_dir = Path(args.build_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    if not args.toolchain:
        print(
            "ps4_build_path: no toolchain root (pass --toolchain or set OO_PS4_TOOLCHAIN); "
            "install with scripts/ps4/ci/install-openorbis-ci.sh or extract "
            f"{PINNED_ARCHIVE} (sha256 {PINNED_SHA256})",
            file=sys.stderr,
        )
        return 2
    toolchain = Path(args.toolchain).resolve()
    for required in ("include/orbis/libkernel.h", "lib/crt1.o", "lib/libc.a", "lib/libc++.a", "lib/libkernel.so", "link.x"):
        if not (toolchain / required).exists():
            print(
                f"ps4_build_path: toolchain {toolchain} is missing {required}; not an OpenOrbis tree",
                file=sys.stderr,
            )
            return 2

    hints = [Path(args.clang_dir)] if args.clang_dir else []
    cmake = find_tool("cmake", hints)
    ninja = find_tool("ninja", hints)
    tools = {
        "clang": find_tool("clang", hints),
        "clang++": find_tool("clang++", hints),
        "ld.lld": find_tool("ld.lld", hints),
        "llvm-ar": find_tool("llvm-ar", hints),
        "llvm-objdump": find_tool("llvm-objdump", hints),
    }
    missing = [name for name, value in tools.items() if name in ("clang", "clang++", "ld.lld", "llvm-ar") and not value]
    if not cmake or not ninja or missing:
        print(
            f"ps4_build_path: missing tools (cmake={cmake}, ninja={ninja}, missing={missing}); "
            "install LLVM/CMake/Ninja or pass --clang-dir",
            file=sys.stderr,
        )
        return 2

    toolchain_file = repo_root / "cmake" / "toolchains" / "ps4.cmake"
    configure_cmd = [
        cmake,
        "-S",
        str(repo_root),
        "-B",
        str(build_dir),
        "-G",
        "Ninja",
        f"-DCMAKE_TOOLCHAIN_FILE={toolchain_file}",
        f"-DPS4_TOOLCHAIN={toolchain}",
        f"-DPS4_CLANG={tools['clang']}",
        f"-DPS4_CLANGXX={tools['clang++']}",
        f"-DPS4_LD={tools['ld.lld']}",
        f"-DPS4_AR={tools['llvm-ar']}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DDG_RENDER_PS4_GNM=OFF",
        "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
    ]
    configure = run(configure_cmd, cwd=repo_root)
    build_cmd = [
        cmake,
        "--build",
        str(build_dir),
        "--target",
        "dg_perf",
        "dg_perf_ps4_sample",
        "-j",
        "4",
    ]
    build: dict[str, Any] = {"command": build_cmd, "returncode": -1, "tail": []}
    if configure["returncode"] == 0:
        build = run(build_cmd, cwd=repo_root)

    evidence: dict[str, Any] = {
        "schema": SCHEMA,
        "generated_utc": utc_now(),
        "scope": "PS4 build-path (cross-compile + link) evidence; no console execution",
        "console_runtime_metrics": (
            "PENDING: no PS4 hardware attached; run dg_perf_ps4_sample and the "
            "dg_perf_harness workloads on console to capture real PS4 baselines"
        ),
        "toolchain": {
            "name": "OpenOrbis PS4Toolchain",
            "version": PINNED_VERSION,
            "root": str(toolchain),
            "archive": PINNED_ARCHIVE,
            "archive_sha256": PINNED_SHA256,
            "version_source": (
                "scripts/ps4/ci/install-openorbis-ci.sh pins v0.5.4 + "
                "toolchain-llvm-18.tar.gz sha256 3c7cd5bb...ab4526; local extracted tree "
                "CHANGELOG.md top entry is v0.5.2 (upstream changelog not updated for release)"
            ),
            "cmake_toolchain": "cmake/toolchains/ps4.cmake",
            "gnm_backend": "OFF (DG_RENDER_PS4_GNM=OFF: OpenGNM library not present in toolchain tree; nullptr GCM stub)",
        },
        "tools": {},
        "configure": {"command": configure_cmd, "returncode": configure["returncode"], "tail": configure["tail"]},
        "build": {"command": build_cmd, "returncode": build["returncode"], "tail": build["tail"]},
        "compile_commands": [],
        "artifacts": {},
        "checks": [],
        "ok": False,
    }
    for name, path in tools.items():
        evidence["tools"][name] = {"path": path, "version": tool_version(path)}
    evidence["tools"]["cmake"] = {"path": cmake, "version": tool_version(cmake)}
    evidence["tools"]["ninja"] = {"path": ninja, "version": tool_version(ninja)}

    succeeded = configure["returncode"] == 0 and build["returncode"] == 0
    if succeeded:
        entries = []
        compile_db = build_dir / "compile_commands.json"
        if compile_db.is_file():
            try:
                for entry in json.loads(compile_db.read_text(encoding="utf-8")):
                    file_name = str(entry.get("file", "")).replace("\\", "/")
                    if file_name.endswith("src/perf/perf_harness.cpp") or file_name.endswith(
                        "src/perf/ps4_perf_link_sample.cpp"
                    ):
                        entries.append(
                            {
                                "file": file_name.replace(str(repo_root).replace("\\", "/") + "/", ""),
                                "directory": entry.get("directory"),
                                "command": entry.get("command", ""),
                            }
                        )
            except Exception as exc:  # pragma: no cover
                evidence["compile_commands_error"] = str(exc)
        evidence["compile_commands"] = entries

        sample = build_dir / "bin" / "dg_perf_ps4_sample"
        if not sample.is_file():
            sample = build_dir / "bin" / "dg_perf_ps4_sample.exe"
        artifact_paths = {
            "ps4_sample_elf": sample,
            "dg_perf_archive": build_dir / "lib" / "libdg_perf.a",
            "dg_perf_object": build_dir / "src" / "perf" / "CMakeFiles" / "dg_perf.dir" / "perf_harness.cpp.obj",
            "ps4_sample_object": build_dir / "src" / "perf" / "CMakeFiles" / "dg_perf_ps4_sample.dir" / "ps4_perf_link_sample.cpp.obj",
        }
        for name, path in artifact_paths.items():
            if path.is_file():
                evidence["artifacts"][name] = artifact_info(repo_root, path)

    sample_art = evidence["artifacts"].get("ps4_sample_elf")
    sample_elf = sample_art.get("elf") if sample_art else None
    obj_art = evidence["artifacts"].get("dg_perf_object")
    obj_elf = obj_art.get("elf") if obj_art else None
    archive = evidence["artifacts"].get("dg_perf_archive")
    compile_ps4 = any(
        "--target=x86_64-pc-freebsd12-elf" in e["command"] and "-D__ORBIS__" in e["command"]
        for e in evidence["compile_commands"]
    )
    checks = [
        {
            "name": "configure_ok",
            "ok": configure["returncode"] == 0,
            "detail": f"returncode={configure['returncode']}",
        },
        {
            "name": "build_ok",
            "ok": build["returncode"] == 0,
            "detail": f"returncode={build['returncode']}",
        },
        {
            "name": "dg_perf_ps4_sample_is_elf64_x86_64",
            "ok": bool(sample_elf)
            and sample_elf.get("class") == "ELF64"
            and sample_elf.get("machine") == 62,
            "detail": (
                f"osabi={sample_elf.get('osabi_name')} type={sample_elf.get('type_name')} "
                f"machine={sample_elf.get('machine_name')} entry={sample_elf.get('entry')}"
                if sample_elf
                else "missing ELF artifact"
            ),
        },
        {
            "name": "dg_perf_ps4_sample_is_executable_or_pie",
            "ok": bool(sample_elf) and sample_elf.get("type") in (2, 3),
            "detail": f"ELF type={sample_elf.get('type_name') if sample_elf else 'n/a'}",
        },
        {
            "name": "dg_perf_object_is_relocatable_elf",
            "ok": bool(obj_elf) and obj_elf.get("type") == 1 and obj_elf.get("machine") == 62,
            "detail": (
                f"type={obj_elf.get('type_name')} machine={obj_elf.get('machine_name')} "
                f"machine={obj_elf.get('machine')} size={obj_art['bytes']} B"
                if obj_elf and obj_art
                else "missing object artifact"
            ),
        },
        {
            "name": "dg_perf_archive_present",
            "ok": bool(archive) and archive.get("kind") == "ar_archive",
            "detail": f"{archive['bytes']} B sha256={archive['sha256']}" if archive else "missing archive",
        },
        {
            "name": "compile_commands_record_ps4_target",
            "ok": compile_ps4,
            "detail": (
                "compile_commands.json contains --target=x86_64-pc-freebsd12-elf -D__ORBIS__ "
                "for src/perf sources"
            ),
        },
    ]
    evidence["checks"] = checks
    evidence["ok"] = all(c["ok"] for c in checks)

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "ps4_build_path.json"
    md_path = out_dir / "ps4_build_path.md"
    json_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(render_markdown(evidence), encoding="utf-8", newline="\n")
    print(
        f"ps4_build_path: wrote {json_path} ({json_path.stat().st_size} B) and "
        f"{md_path} ({md_path.stat().st_size} B); ok={evidence['ok']} "
        f"artifacts={len(evidence['artifacts'])}",
        file=sys.stderr,
    )
    for check in checks:
        print(f"  [{'OK' if check['ok'] else 'FAIL'}] {check['name']}: {check['detail']}", file=sys.stderr)
    return 0 if evidence["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
