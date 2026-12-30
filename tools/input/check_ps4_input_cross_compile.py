#!/usr/bin/env python3
"""Deterministic PS4 cross-compile and import check for the input library.

Task r26 adds the OpenOrbis ``<orbis/UserService.h>`` wiring
(``src/input/ps4_user_service_sce.cpp``) and the PS4 runtime glue
(``src/input/ps4_runtime_input_sce.cpp``) on top of the s04 ``scePad`` backend.
This script compiles every ``src/input/*.cpp`` translation unit with the host
clang/LLVM tools against a pinned OpenOrbis v0.5.4 sysroot, archives them into
``libdg_input.a``, verifies the undefined ``scePad*`` / ``sceUserService*``
imports, then builds and links a small ELF smoke executable that drives the
isolated runtime hook (``make_ps4_runtime_input()``) with
``-lScePad -lSceUserService`` and checks ``DT_NEEDED`` + jump-slot imports.

No PS4 SDK is required on the host; point ``--toolchain-root`` (or
``OO_PS4_TOOLCHAIN`` / ``OPENORBIS_ROOT``) at an extracted OpenOrbis v0.5.4
directory containing ``include/orbis/UserService.h``, ``lib/libSceUserService.so``,
``link.x`` and the stub libraries. Nothing is written into the repository: the
work directory defaults to a temporary directory that is removed on success.

Usage:
  python tools/input/check_ps4_input_cross_compile.py --toolchain-root PATH
      [--work-dir DIR] [--keep] [--clangxx PATH] [--ar PATH] [--ld PATH]
      [--nm PATH] [--readobj PATH] [--json-out PATH]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SRC_DIR = REPO_ROOT / "src" / "input"

# OpenOrbis v0.5.4 stub/header hashes recorded in reports/tasks/r26.md; printed
# for provenance only (not enforced so a local rebuild with the same API still
# works).
PROVENANCE_FILES = (
    "include/orbis/Pad.h",
    "include/orbis/_types/pad.h",
    "include/orbis/UserService.h",
    "include/orbis/_types/user.h",
    "lib/libScePad.so",
    "lib/libSceUserService.so",
)

PAD_IMPORTS = (
    "scePadInit",
    "scePadOpen",
    "scePadRead",
    "scePadReadState",
    "scePadClose",
    "scePadGetControllerInformation",
)
USER_SERVICE_IMPORTS = (
    "sceUserServiceInitialize",
    "sceUserServiceGetInitialUser",
    "sceUserServiceGetForegroundUser",
    "sceUserServiceTerminate",
)
REQUIRED_IMPORTS = PAD_IMPORTS + USER_SERVICE_IMPORTS
REQUIRED_NEEDED = ("libScePad.so", "libSceUserService.so", "libkernel.so")

SMOKE_MAIN = """\
#include "input/ps4_runtime_input_sce.hpp"
#include "input/runtime_input.hpp"

int main() {
  auto hook = dg::input::make_ps4_runtime_input();
  if (!hook) {
    return 1;
  }
  if (!hook->start()) {
    hook->stop();
    return 2;
  }
  (void)hook->poll();
  hook->set_search_controls(true);
  (void)hook->action_held(dg::input::LogicalAction::Confirm);
  hook->stop();
  return 0;
}
"""

SCE_SYMBOL_RE = re.compile(r"\bsce[A-Za-z0-9_]+\b")
NEEDED_RE = re.compile(r"Shared library: \[([^\]]+)\]")


def parse_needed_libraries(text: str) -> list[str]:
    """Extract DT_NEEDED library names from readelf or llvm-readobj output."""
    return sorted(set(NEEDED_RE.findall(text)))


def parse_jump_slot_symbols(text: str) -> list[str]:
    """Extract sce* symbols from relocation lines carrying JUMP_SLOT.

    Covers both llvm-readobj (``0x7C018 R_X86_64_JUMP_SLOT scePadInit 0x0``)
    and GNU/Mingw readelf (``... R_X86_64_JUMP_SLOT ... scePadInit + 0``).
    """
    symbols: set[str] = set()
    for line in text.splitlines():
        if "JUMP_SLOT" not in line:
            continue
        symbols.update(SCE_SYMBOL_RE.findall(line))
    return sorted(symbols)


def parse_undefined_sce_symbols(text: str) -> list[str]:
    """Extract sce* symbols from ``nm -u`` output for an archive/objects."""
    return sorted(set(SCE_SYMBOL_RE.findall(text)))


def missing_symbols(available: list[str] | set[str], required: tuple[str, ...]) -> list[str]:
    present = set(available)
    return [symbol for symbol in required if symbol not in present]


def missing_libraries(needed: list[str] | set[str], required: tuple[str, ...]) -> list[str]:
    present = set(needed)
    return [lib for lib in required if lib not in present]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_tool(explicit: str | None, names: tuple[str, ...]) -> str | None:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    candidates.extend(names)
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            return str(path)
        found = shutil.which(candidate)
        if found:
            return found
    return None


def run_command(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )


def build_compile_command(
    clangxx: str,
    toolchain: Path,
    repo_root: Path,
    source: Path,
    obj: Path,
) -> list[str]:
    return [
        clangxx,
        "--target=x86_64-pc-freebsd12-elf",
        "-std=c++17",
        "-fPIC",
        "-funwind-tables",
        "-D_GNU_SOURCE",
        "-D__PS4__",
        "-D__ORBIS__",
        "-D__OPENORBIS__",
        "-isysroot",
        str(toolchain),
        "-isystem",
        str(toolchain / "include" / "c++" / "v1"),
        "-isystem",
        str(toolchain / "include"),
        "-I",
        str(repo_root / "src"),
        "-Wall",
        "-Wextra",
        "-Wpedantic",
        "-Werror",
        "-c",
        str(source),
        "-o",
        str(obj),
    ]


def build_link_command(
    ld: str,
    toolchain: Path,
    smoke_obj: Path,
    archive: Path,
    elf: Path,
) -> list[str]:
    return [
        ld,
        "-m",
        "elf_x86_64",
        "-pie",
        "--script",
        str(toolchain / "link.x"),
        "--eh-frame-hdr",
        f"-L{toolchain / 'lib'}",
        str(smoke_obj),
        str(archive),
        "-lScePad",
        "-lSceUserService",
        "-lc",
        "-lkernel",
        "-lc++",
        "-lc++abi",
        str(toolchain / "lib" / "crt1.o"),
        "-o",
        str(elf),
    ]


def check_toolchain(toolchain: Path) -> list[str]:
    required = (
        "include/orbis/Pad.h",
        "include/orbis/_types/pad.h",
        "include/orbis/UserService.h",
        "include/orbis/_types/user.h",
        "lib/libScePad.so",
        "lib/libSceUserService.so",
        "lib/libc++.a",
        "lib/libc.a",
        "lib/libkernel.so",
        "link.x",
        "lib/crt1.o",
    )
    missing: list[str] = []
    for rel in required:
        if not (toolchain / rel).is_file():
            missing.append(rel)
    return missing


def read_elf_text(readobj: str, elf: Path) -> dict[str, str]:
    is_llvm = Path(readobj).name.lower().startswith("llvm-readobj")
    if is_llvm:
        dyn = run_command([readobj, "--dynamic-table", str(elf)])
        rel = run_command([readobj, "--relocations", str(elf)])
        header = run_command([readobj, "--file-headers", str(elf)])
    else:
        dyn = run_command([readobj, "-dW", str(elf)])
        rel = run_command([readobj, "-rW", str(elf)])
        header = run_command([readobj, "-h", str(elf)])
    return {
        "dynamic": dyn.stdout + dyn.stderr,
        "relocations": rel.stdout + rel.stderr,
        "headers": header.stdout + header.stderr,
        "dynamic_rc": str(dyn.returncode),
        "relocations_rc": str(rel.returncode),
        "headers_rc": str(header.returncode),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--toolchain-root",
        default=(
            os.environ.get("OO_PS4_TOOLCHAIN")
            or os.environ.get("OPENORBIS_ROOT")
            or "/opt/pacbrew/ps4/openorbis"
        ),
        help="extracted OpenOrbis toolchain root (default: env OO_PS4_TOOLCHAIN / OPENORBIS_ROOT)",
    )
    parser.add_argument(
        "--work-dir",
        default=None,
        help="scratch directory (default: a new temp directory, removed unless --keep)",
    )
    parser.add_argument("--keep", action="store_true", help="keep the scratch directory")
    parser.add_argument("--clangxx", default=None)
    parser.add_argument("--ar", default=None)
    parser.add_argument("--ld", default=None)
    parser.add_argument("--nm", default=None)
    parser.add_argument("--readobj", default=None)
    parser.add_argument("--json-out", default=None, help="optional JSON summary path")
    args = parser.parse_args(argv)

    toolchain = Path(args.toolchain_root).resolve()
    if not toolchain.is_dir():
        print(f"FAIL: OpenOrbis toolchain root not found: {toolchain}", file=sys.stderr)
        return 2
    missing_tc = check_toolchain(toolchain)
    if missing_tc:
        print(
            "FAIL: toolchain is missing required files: " + ", ".join(missing_tc),
            file=sys.stderr,
        )
        return 2

    clangxx = resolve_tool(args.clangxx, ("clang++-18", "clang++"))
    ar = resolve_tool(args.ar, ("llvm-ar-18", "llvm-ar", "ar"))
    ld = resolve_tool(args.ld, ("ld.lld-18", "ld.lld"))
    nm = resolve_tool(args.nm, ("llvm-nm-18", "llvm-nm", "nm"))
    readobj = resolve_tool(
        args.readobj, ("llvm-readobj-18", "llvm-readobj", "readelf")
    )
    missing_tools = [
        name
        for name, tool in (
            ("clang++", clangxx),
            ("ar", ar),
            ("ld.lld", ld),
            ("nm", nm),
            ("readobj/readelf", readobj),
        )
        if not tool
    ]
    if missing_tools:
        print("FAIL: missing host tools: " + ", ".join(missing_tools), file=sys.stderr)
        return 2
    assert clangxx and ar and ld and nm and readobj

    sources = sorted(SRC_DIR.glob("*.cpp"))
    if not sources:
        print(f"FAIL: no sources under {SRC_DIR}", file=sys.stderr)
        return 2

    temp_ctx = None
    if args.work_dir:
        work_dir = Path(args.work_dir).resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
    else:
        temp_ctx = tempfile.TemporaryDirectory(prefix="dg-ps4-input-cross-")
        work_dir = Path(temp_ctx.name)

    summary: dict[str, object] = {
        "toolchain": str(toolchain),
        "sources": [p.name for p in sources],
        "tools": {
            "clangxx": clangxx,
            "ar": ar,
            "ld": ld,
            "nm": nm,
            "readobj": readobj,
        },
        "provenance": {
            rel: sha256_file(toolchain / rel) for rel in PROVENANCE_FILES
        },
    }

    try:
        objects: list[Path] = []
        failures: list[str] = []
        for source in sources:
            obj = work_dir / f"{source.stem}.o"
            proc = run_command(build_compile_command(clangxx, toolchain, REPO_ROOT, source, obj))
            if proc.returncode != 0:
                failures.append(f"compile {source.name} rc={proc.returncode}")
                print(proc.stdout, end="")
                print(proc.stderr, end="", file=sys.stderr)
                break
            objects.append(obj)
        if failures:
            summary["failures"] = failures
            print(f"FAIL: {failures[0]}", file=sys.stderr)
            return 1

        archive = work_dir / "libdg_input.a"
        ar_proc = run_command([ar, "rcs", str(archive), *[str(o) for o in objects]])
        if ar_proc.returncode != 0:
            print(f"FAIL: ar rc={ar_proc.returncode}: {ar_proc.stderr}", file=sys.stderr)
            return 1

        nm_proc = run_command([nm, "-u", str(archive)])
        if nm_proc.returncode != 0:
            print(f"FAIL: nm rc={nm_proc.returncode}: {nm_proc.stderr}", file=sys.stderr)
            return 1
        archive_imports = parse_undefined_sce_symbols(nm_proc.stdout + nm_proc.stderr)
        missing_imports = missing_symbols(archive_imports, REQUIRED_IMPORTS)
        summary["archive"] = {
            "path": str(archive),
            "bytes": archive.stat().st_size,
            "undefined_sce_symbols": archive_imports,
        }
        if missing_imports:
            failures.append("archive missing imports: " + ", ".join(missing_imports))

        smoke_src = work_dir / "smoke_runtime_input.cpp"
        smoke_src.write_text(SMOKE_MAIN, encoding="utf-8")
        smoke_obj = work_dir / "smoke_runtime_input.o"
        smoke_compile = run_command(
            build_compile_command(clangxx, toolchain, REPO_ROOT, smoke_src, smoke_obj)
        )
        if smoke_compile.returncode != 0:
            print(smoke_compile.stdout, end="")
            print(smoke_compile.stderr, end="", file=sys.stderr)
            print(f"FAIL: smoke compile rc={smoke_compile.returncode}", file=sys.stderr)
            return 1

        elf = work_dir / "smoke_runtime_input.elf"
        link_proc = run_command(
            build_link_command(ld, toolchain, smoke_obj, archive, elf)
        )
        if link_proc.returncode != 0:
            print(link_proc.stdout, end="")
            print(link_proc.stderr, end="", file=sys.stderr)
            print(f"FAIL: smoke link rc={link_proc.returncode}", file=sys.stderr)
            return 1

        texts = read_elf_text(readobj, elf)
        if (
            texts["dynamic_rc"] != "0"
            or texts["relocations_rc"] != "0"
            or texts["headers_rc"] != "0"
        ):
            print("FAIL: readobj/readelf returned non-zero", file=sys.stderr)
            return 1
        needed = parse_needed_libraries(texts["dynamic"])
        jump_slots = parse_jump_slot_symbols(texts["relocations"])
        missing_needed = missing_libraries(needed, REQUIRED_NEEDED)
        missing_slots = missing_symbols(jump_slots, REQUIRED_IMPORTS)
        if missing_needed:
            failures.append("ELF missing DT_NEEDED: " + ", ".join(missing_needed))
        if missing_slots:
            failures.append("ELF missing JUMP_SLOT imports: " + ", ".join(missing_slots))

        summary["elf"] = {
            "path": str(elf),
            "bytes": elf.stat().st_size,
            "needed": needed,
            "jump_slot_sce_symbols": jump_slots,
        }
        summary["failures"] = failures

        if failures:
            for failure in failures:
                print(f"FAIL: {failure}", file=sys.stderr)
            return 1

        print(
            "PASS: compiled {count}/{count} src/input/*.cpp for PS4 "
            "(x86_64-pc-freebsd12-elf, OpenOrbis sysroot)".format(count=len(sources))
        )
        print(
            "PASS: libdg_input.a imports {pad} scePad* + {user} sceUserService* symbols".format(
                pad=len(PAD_IMPORTS), user=len(USER_SERVICE_IMPORTS)
            )
        )
        print(
            "PASS: smoke ELF DT_NEEDED {needed}; JUMP_SLOT imports {slots}".format(
                needed=", ".join(needed), slots=", ".join(REQUIRED_IMPORTS)
            )
        )
        print(f"ELF: {elf.stat().st_size} bytes (temp link check only; not run on PS4)")
        for rel, digest in summary["provenance"].items():
            print(f"SHA256 {digest}  {rel}")

        if args.json_out:
            Path(args.json_out).write_text(
                json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
        return 0
    finally:
        if temp_ctx is not None and not args.keep:
            temp_ctx.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
