#!/usr/bin/env python3
"""Build the host ``opengnm-psbc`` shader compiler from pinned upstream sources.

The PS4 GNM renderer needs PS4 shader binaries (``.sb``) assembled by
``PS4-OpenGNM/opengnm-psbc``. That repository vendors Mesa's NIR/ACO compiler
but omits some of Mesa's generated sources from its Makefile. This script makes
the build deterministic and reproducible on Linux CI (clang-18) and on Windows
(Git Bash / MinGW-w64 gcc):

1. Fetches the four pinned repositories into ``--work-dir`` (directories named
   ``opengnm-psbc``, ``opengnm``, ``SPIRV-Headers``, ``Vulkan-Headers``) and
   verifies that each checkout is exactly at its pinned commit.
2. Applies the minimal host portability and DG shader-bank edits to the
   ``opengnm-psbc`` checkout only (never to a canonical clean clone):
   * opens the SPIR-V input / ``.sb`` output in binary mode (avoids Windows
     text-mode Ctrl-Z truncation);
   * patches ``libpsbc/psbc_compile.c`` with three DG_P67 fixes required for
     real vertex-buffer shaders (task p67, see
     ``docs/ps4/gnm_shader_bank.md``): emit the vertex prolog / fetch-shader
     path (``vs.has_prolog = true``), point the prepended ``s_swappc_b64``
     at the fetch-shader address pair instead of ``s[0:1]``, and index
     ``vs_inputs`` by GLSL location so sparse attribute sets (unlit mesh
     skipping normal/tangent) do not zero the remaining inputs;
   * generates the 17 Makefile codegen outputs plus the 11 Mesa meson.build
     outputs that the pinned Makefile omits (same recipe as
     ``scripts/ps4/opengnm/psbc_missing_codegen.sh``);
   * on Windows/MinGW writes ``mingw_compat.h``, excludes the unused
     ``src/util/cnd_monotonic.c`` object, disables futex (winpthreads fallback),
     selects the portable BLAKE3 implementation and links with
     ``-Wl,--no-insert-timestamp`` for a reproducible PE timestamp.
3. Writes ``config.mak`` for the detected platform and runs ``make`` to build
   ``opengnm-psbc`` (CLI) + ``libpsbc.a``.
4. Copies the CLI to ``--out-dir`` and writes ``psbc-build-info.txt`` with the
   pinned commits and the binary SHA-256.

Requirements: git, GNU make, a C11/C++17 compiler (clang-18 on Linux CI,
MinGW-w64 gcc on Windows), Python 3 with PyYAML and Mako (for Mesa codegen).

Usage:
    python3 scripts/ps4/opengnm/build_psbc.py \\
        --work-dir /path/to/psbc-work --out-dir /path/to/out --jobs 4

On Linux CI pass ``--cc clang-18 --cxx clang++-18`` to select the toolchain
installed by .github/workflows/build-ps4.yml.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Pinned upstream repositories (same commits as evaluate_opengnm.py and the
# s06 report).
REPO_PINS = (
    (
        "opengnm-psbc",
        "https://github.com/PS4-OpenGNM/opengnm-psbc.git",
        "28697f007862427ebec54388ec972ce6e3545912",
    ),
    (
        "opengnm",
        "https://github.com/PS4-OpenGNM/opengnm.git",
        "4b295ca54c82c83acf308d1c646a2dfa9ae57350",
    ),
    (
        "SPIRV-Headers",
        "https://github.com/KhronosGroup/SPIRV-Headers.git",
        "ce4f29cd5a7b810166292fcf2bb0f7fb9918c60e",
    ),
    (
        "Vulkan-Headers",
        "https://github.com/KhronosGroup/Vulkan-Headers.git",
        "b32b336a4e540ca06c830c48deee337b6f5bca20",
    ),
)

# The 11 generated files that the pinned Makefile's `generated` target omits
# (must match psbc_missing_codegen.sh / evaluate_opengnm.py).
EXTRA_CODEGEN_OUTPUTS = (
    "src/util/format/u_format_gen.h",
    "src/util/format/u_format_pack.h",
    "src/util/format/u_format_table.c",
    "src/util/format_srgb.c",
    "src/util/shader_stats.h",
    "src/compiler/builtin_types.h",
    "src/compiler/builtin_types.c",
    "src/amd/common/amd_cp_packets_gfx11.h",
    "src/amd/common/amd_cp_packets_gfx12.h",
    "src/amd/common/gfx10_format_table.c",
    "src/vulkan/util/vk_struct_type_cast.h",
)

MINGW_COMPAT_HEADER = """#ifndef PSBC_MINGW_COMPAT_H
#define PSBC_MINGW_COMPAT_H
/* Host-only compatibility shim for building opengnm-psbc with MinGW-w64
 * (winpthreads has no sigset_t; MinGW signal.h already defines pthread_sigmask). */
#if defined(_WIN32) && defined(HAVE_PTHREAD)
#include <signal.h>
#ifndef SIGSYS
#define SIGSYS 12
#endif
typedef int dg_psbc_sigset_t;
typedef dg_psbc_sigset_t sigset_t;
static inline int sigfillset(sigset_t *s) { (void)s; return 0; }
static inline int sigdelset(sigset_t *s, int sig) { (void)s; (void)sig; return 0; }
#endif
#endif
"""


def log(message: str) -> None:
    print(f"[build_psbc] {message}", flush=True)


def run(cmd, cwd=None, env=None, stdout=None, check=True):
    pretty = " ".join(str(part) for part in cmd)
    log(f"+ {pretty}" if len(pretty) < 180 else f"+ {cmd[0]} ... ({len(cmd)} args)")
    result = subprocess.run(
        [str(part) for part in cmd],
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        stdout=stdout,
        check=False,
    )
    if check and result.returncode != 0:
        raise SystemExit(f"build_psbc: command failed ({result.returncode}): {pretty}")
    return result


def git_output(args, cwd=None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd is not None else None,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"build_psbc: git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_repo(work_dir: Path, name: str, url: str, pin: str) -> Path:
    dest = work_dir / name
    if (dest / ".git").exists():
        head = git_output(["rev-parse", "HEAD"], cwd=dest)
        if head == pin:
            log(f"{name}: reusing checkout at pinned {pin}")
            return dest
        log(f"{name}: checkout at {head}, fetching pinned {pin}")
        result = run(["git", "-C", str(dest), "fetch", "--depth", "1", "origin", pin], check=False)
        if result.returncode == 0:
            run(["git", "-C", str(dest), "checkout", "--detach", "FETCH_HEAD"])
        else:
            run(["git", "-C", str(dest), "fetch", "origin"])
            run(["git", "-C", str(dest), "checkout", "--detach", pin])
    else:
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True, exist_ok=True)
        run(["git", "init", "-q", str(dest)])
        run(["git", "-C", str(dest), "remote", "add", "origin", url])
        result = run(
            ["git", "-C", str(dest), "fetch", "--depth", "1", "origin", pin],
            check=False,
        )
        if result.returncode == 0:
            run(["git", "-C", str(dest), "checkout", "--detach", "FETCH_HEAD"])
        else:
            log(f"{name}: shallow fetch by commit failed, falling back to full fetch")
            run(["git", "-C", str(dest), "fetch", "origin"])
            run(["git", "-C", str(dest), "checkout", "--detach", pin])
    head = git_output(["rev-parse", "HEAD"], cwd=dest)
    if head != pin:
        raise SystemExit(f"build_psbc: {name} is at {head}, expected pinned {pin}")
    log(f"{name}: pinned {pin}")
    return dest


def patch_binary_io(source_root: Path) -> None:
    main_c = source_root / "cmd" / "psbc" / "main.c"
    text = main_c.read_text(encoding="utf-8")
    patched = text
    patched = patched.replace(
        'FILE* inputhandle = fopen(opts.inputfile, "r");',
        'FILE* inputhandle = fopen(opts.inputfile, "rb");',
    )
    patched = patched.replace(
        'FILE* h = fopen(opts.outputfile, "w");',
        'FILE* h = fopen(opts.outputfile, "wb");',
    )
    if patched != text:
        main_c.write_text(patched, encoding="utf-8", newline="\n")
        log("patched cmd/psbc/main.c to open SPIR-V input and .sb output in binary mode")
    else:
        log("cmd/psbc/main.c binary-mode patch already present")


# DG_P67 fixes to libpsbc/psbc_compile.c. Each entry is (marker, upstream
# snippet, replacement). The snippets are copied verbatim from the pinned
# upstream commit 28697f007862427ebec54388ec972ce6e3545912 so a pin change
# fails loudly instead of silently mis-patching.
PSBC_COMPILE_PATCHES = (
    (
        "DG_P67_SWAPPC_TARGET",
        """        /* s_swappc_b64 s[0:1], s[0:1] */
        newcode[0] = 0xbe802100;
""",
        """        /* DG_P67_SWAPPC_TARGET: s_swappc_b64 s[0:1],
         * s[prolog_inputs.offset:prolog_inputs.offset+1].  The pinned word
         * 0xbe802100 jumped to s[0:1] (the return-address pair) instead of
         * the fetch-shader address pair described by SUBPTR_FETCHSHADER. */
        const unsigned prolog_sgpr =
            ctx->rargs->ac.args[ctx->rargs->prolog_inputs.arg_index]
                .offset;
        newcode[0] = 0xbe802100u | (prolog_sgpr & 0xffu);
""",
    ),
    (
        "DG_P67_VS_SEMANTIC_LOCATIONS",
        """        for (uint32_t i = 0;
             i < util_bitcount64(ctx->nir->info.inputs_read); i += 1) {
            const GnmVertexInputSemantic input = {
                .semantic = i,
                .vgpr =
                    ctx->rargs->ac
                        .args[ctx->rargs->vs_inputs[i].arg_index]
                        .offset,
                .sizeinelements =
                    ctx->rargs->ac
                        .args[ctx->rargs->vs_inputs[i].arg_index]
                        .size,
            };
            memcpy(buf + offset, &input, sizeof(input));
            offset += sizeof(input);
        }
""",
        """        /* DG_P67_VS_SEMANTIC_LOCATIONS: inputs_read may have gaps (e.g.
         * unlit mesh skipping normal/tangent); index vs_inputs by
         * location, not by sequential input count. */
        for (uint32_t location = 0, semantic = 0;
             location < sizeof(ctx->rargs->vs_inputs) /
                            sizeof(ctx->rargs->vs_inputs[0]);
             location += 1) {
            if (!(ctx->nir->info.inputs_read & (UINT64_C(1) << location)))
                continue;
            const GnmVertexInputSemantic input = {
                .semantic = semantic,
                .vgpr =
                    ctx->rargs->ac
                        .args[ctx->rargs->vs_inputs[location].arg_index]
                        .offset,
                .sizeinelements =
                    ctx->rargs->ac
                        .args[ctx->rargs->vs_inputs[location].arg_index]
                        .size,
            };
            memcpy(buf + offset, &input, sizeof(input));
            offset += sizeof(input);
            semantic += 1;
        }
""",
    ),
    (
        "DG_P67_VS_PROLOG",
        """    gfx_state.ps.has_epilog = false;

    radv_nir_shader_info_pass(
""",
        """    gfx_state.ps.has_epilog = false;
    /* DG_P67_VS_PROLOG: PS4 GNM vertex inputs are fetched by a runtime-built
     * fetch shader (slot SUBPTR_FETCHSHADER + PTR_VERTEXBUFFERTABLE).
     * Without has_prolog, radv_nir_lower_vs_inputs zeroes every attribute. */
    if (mesa_stage == MESA_SHADER_VERTEX)
        gfx_state.vs.has_prolog = true;

    radv_nir_shader_info_pass(
""",
    ),
)


def patch_psbc_compile(source_root: Path) -> None:
    """Apply the DG_P67 vertex-input fixes to libpsbc/psbc_compile.c.

    Idempotent: markers detect prior application; a missing upstream snippet
    aborts the build so a pin bump cannot silently drop a fix.
    """
    compile_c = source_root / "libpsbc" / "psbc_compile.c"
    text = compile_c.read_text(encoding="utf-8")
    markers = [marker for marker, _old, _new in PSBC_COMPILE_PATCHES]
    if all(marker in text for marker in markers):
        log("libpsbc/psbc_compile.c DG_P67 patches already present")
        return
    patched = text
    changed = []
    for marker, old, new in PSBC_COMPILE_PATCHES:
        if marker in patched:
            continue
        if patched.count(old) != 1:
            raise SystemExit(
                "build_psbc: libpsbc/psbc_compile.c does not match the pinned "
                f"snapshot for patch {marker} (anchor occurrences="
                f"{patched.count(old)}); re-check REPO_PINS['opengnm-psbc']"
            )
        patched = patched.replace(old, new, 1)
        changed.append(marker)
    missing = [marker for marker in markers if marker not in patched]
    if missing:
        raise SystemExit(
            "build_psbc: psbc_compile.c patch markers missing after apply: "
            + ", ".join(missing)
        )
    compile_c.write_text(patched, encoding="utf-8", newline="\n")
    log(
        "patched libpsbc/psbc_compile.c (DG_P67: "
        + ", ".join(changed)
        + ")"
    )


def patch_mingw_makefile(source_root: Path) -> None:
    makefile = source_root / "Makefile"
    text = makefile.read_text(encoding="utf-8")
    if "src/util/cnd_monotonic.c" in text:
        log("MinGW Makefile cnd_monotonic.c exclusion already present")
        return
    needle = "UTIL_SRCS = $(filter-out \\\n"
    if needle not in text:
        raise SystemExit("build_psbc: could not locate UTIL_SRCS filter-out block in Makefile")
    replacement = needle + "\tsrc/util/cnd_monotonic.c \\\n"
    makefile.write_text(text.replace(needle, replacement, 1), encoding="utf-8", newline="\n")
    log("patched Makefile to exclude src/util/cnd_monotonic.c on MinGW")


def write_mingw_compat(source_root: Path) -> None:
    compat = source_root / "mingw_compat.h"
    text = compat.read_text(encoding="utf-8") if compat.exists() else ""
    if text != MINGW_COMPAT_HEADER:
        compat.write_text(MINGW_COMPAT_HEADER, encoding="ascii", newline="\n")


def generate_stdout(cmd, cwd: Path, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as handle:
        run(cmd, cwd=cwd, stdout=handle)
    if not out_path.is_file() or out_path.stat().st_size == 0:
        raise SystemExit(f"build_psbc: generator produced empty/missing output {out_path}")


def generate_codegen(
    source_root: Path,
    work_dir: Path,
    python_exe: str,
    make_exe: str,
) -> None:
    check = subprocess.run(
        [python_exe, "-c", "import yaml, mako"],
        check=False,
        capture_output=True,
        text=True,
    )
    if check.returncode != 0:
        raise SystemExit(
            "build_psbc: Python needs PyYAML and Mako for Mesa codegen "
            "(pip install pyyaml mako / apt-get install python3-yaml python3-mako)"
        )

    env = os.environ.copy()
    if not env.get("OO_PS4_TOOLCHAIN"):
        # Makefile.orbis rejects an empty OO_PS4_TOOLCHAIN during parse, but the
        # `generated` target itself only runs the in-tree Python generators.
        env["OO_PS4_TOOLCHAIN"] = str(work_dir / "openorbis-dummy")

    # Make on Windows drives recipes through sh, which strips backslashes from
    # an absolute C:\... path; forward slashes work in both sh and Windows.
    make_python = python_exe.replace("\\", "/") if os.name == "nt" else python_exe
    log("running `make -f Makefile.orbis generated` (17 Mesa codegen outputs)")
    run(
        [make_exe, "-f", "Makefile.orbis", "generated", f"PYTHON={make_python}"],
        cwd=source_root,
        env=env,
    )

    log("running Mesa meson.build generators for the 11 omitted outputs")
    py = python_exe
    generate_stdout(
        [py, "u_format_table.py", "u_format.yaml", "--enums"],
        source_root / "src" / "util" / "format",
        source_root / "src" / "util" / "format" / "u_format_gen.h",
    )
    generate_stdout(
        [py, "u_format_table.py", "u_format.yaml", "--header"],
        source_root / "src" / "util" / "format",
        source_root / "src" / "util" / "format" / "u_format_pack.h",
    )
    generate_stdout(
        [py, "u_format_table.py", "u_format.yaml"],
        source_root / "src" / "util" / "format",
        source_root / "src" / "util" / "format" / "u_format_table.c",
    )
    generate_stdout(
        [py, "src/util/format_srgb.py"],
        source_root,
        source_root / "src" / "util" / "format_srgb.c",
    )
    generate_stdout(
        [py, "src/util/process_shader_stats.py", "src/util/shader_stats.rnc",
         "src/util/shader_stats.xml"],
        source_root,
        source_root / "src" / "util" / "shader_stats.h",
    )
    run([py, "builtin_types_h.py", "builtin_types.h"],
        cwd=source_root / "src" / "compiler")
    run([py, "builtin_types_c.py", "builtin_types.c"],
        cwd=source_root / "src" / "compiler")
    for gen in ("gfx11", "gfx12"):
        generate_stdout(
            [
                py,
                "src/amd/packets/parse_cp_pm4_table_data_json.py",
                "src/amd/packets/cp_pm4_table_data_gfx11.json",
                "src/amd/packets/pm4_it_opcodes_gfx11.h",
                "src/amd/packets/cp_pm4_table_data_gfx12.json",
                "src/amd/packets/pm4_it_opcodes_gfx12.h",
                gen,
                "packets_h",
            ],
            source_root,
            source_root / "src" / "amd" / "common" / f"amd_cp_packets_{gen}.h",
        )
    generate_stdout(
        [
            py,
            "src/amd/common/gfx10_format_table.py",
            "src/util/format/u_format.yaml",
            "src/amd/registers/gfx10-rsrc.json",
            "src/amd/registers/gfx11-rsrc.json",
        ],
        source_root,
        source_root / "src" / "amd" / "common" / "gfx10_format_table.c",
    )
    run(
        [
            py,
            "vk_struct_type_cast_gen.py",
            "--xml",
            str(work_dir / "Vulkan-Headers" / "registry" / "vk.xml"),
            "--out",
            "vk_struct_type_cast.h",
            "--beta",
            "false",
        ],
        cwd=source_root / "src" / "vulkan" / "util",
    )
    for rel in EXTRA_CODEGEN_OUTPUTS:
        out_path = source_root / rel
        if not out_path.is_file() or out_path.stat().st_size == 0:
            raise SystemExit(f"build_psbc: expected generated file missing/empty: {rel}")
    log(f"codegen complete ({len(EXTRA_CODEGEN_OUTPUTS)} extra outputs verified)")


def write_config_mak(
    source_root: Path,
    *,
    is_windows: bool,
    cc: str,
    cxx: str,
    ld: str,
    ar: str,
) -> None:
    shared_flags = [
        "-Iinclude/",
        "-Ilibpsbc/",
        "-I$(OPENGNM_INCLUDE)",
        "-I../Vulkan-Headers/include",
        "-Isrc/",
        "-Isrc/amd",
        "-Isrc/amd/common",
        "-Isrc/amd/common/nir",
        "-Isrc/amd/compiler",
        "-Isrc/amd/vulkan",
        "-Isrc/amd/vulkan/nir",
        "-Isrc/vulkan/runtime",
        "-Isrc/vulkan/runtime/bvh",
        "-Isrc/vulkan/util",
        "-Isrc/compiler",
        "-Isrc/compiler/nir",
        "-Isrc/compiler/spirv",
        "-Isrc/gallium/include",
        "-Isrc/mesa",
        "-Isrc/mesa/main",
        "-Isrc/util",
        "-Icmd/psbc",
        "-Iinclude/mesa",
        "-D_XOPEN_SOURCE=500",
        # glibc only exposes pthread_barrier_t / pthread_getcpuclockid with
        # POSIX.1-2001 or GNU feature macros; SUSv2 (_XOPEN_SOURCE=500) alone
        # is not enough (clang-18 + glibc 2.39 in CI fails on u_thread.h).
        *([] if is_windows else ["-D_GNU_SOURCE"]),
        "-DUTIL_ARCH_LITTLE_ENDIAN=1",
        "-DUTIL_ARCH_BIG_ENDIAN=0",
        "-DHAVE_STRUCT_TIMESPEC=1",
        "-DHAVE_PTHREAD=1",
        f"-DHAVE_SYSCONF={0 if is_windows else 1}",
        "-DBLAKE3_NO_SSE2=1",
        "-DBLAKE3_NO_SSE41=1",
        "-DBLAKE3_NO_AVX2=1",
        "-DBLAKE3_NO_AVX512=1",
    ]
    if is_windows:
        shared_flags.append("-DWINDOWS_NO_FUTEX=1")

    def wrap(prefix: str, suffix_lines: list[str], extra: list[str]) -> list[str]:
        out = [f"{prefix}=" + " ".join(extra) + " \\"]
        for item in shared_flags:
            out.append(f"\t{item} \\")
        out.extend(suffix_lines)
        return out

    # `-Dalloca=__builtin_alloca` is only needed on MinGW (c99_alloca.h maps
    # alloca to _alloca there); on glibc <alloca.h> already defines the macro
    # and redefining it would conflict.  `-include strings.h` declares
    # strcasecmp/strncasecmp for GCC 14's implicit-declaration errors.
    alloca_flag = ["\t-Dalloca=__builtin_alloca \\"] if is_windows else []
    cflags = wrap(
        "CFLAGS",
        [
            "\t-Wno-unused-function -Wno-unused-variable \\",
            "\t-Wno-incompatible-pointer-types -Wno-error=incompatible-pointer-types \\",
        ]
        + (["\t-include mingw_compat.h \\"] if is_windows else [])
        + alloca_flag
        + ["\t-include strings.h"],
        [
            "-std=gnu11 -Wall -O2 -g $(SHARED_FLAGS)",
            "-Wno-macro-redefined -Wno-typedef-redefinition",
        ],
    )
    cxxflags = wrap(
        "CXXFLAGS",
        ["\t-Wno-unused-function -Wno-unused-variable \\"]
        + (["\t-include mingw_compat.h \\"] if is_windows else [])
        + alloca_flag
        + ["\t-include strings.h"],
        [
            "-std=c++17 -Wall -O2 -g $(SHARED_FLAGS)",
            "-Wno-macro-redefined -Wno-typedef-redefinition",
        ],
    )
    lines = [
        "DESTDIR=/usr/local",
        "BINDIR=/bin",
        "OPENGNM_INCLUDE?=../opengnm/include",
        "SHARED_FLAGS=\\",
    ]
    for index, item in enumerate(shared_flags):
        is_last = index == len(shared_flags) - 1
        lines.append(f"\t{item}" if is_last else f"\t{item} \\")
    lines.extend(
        [
            f"CC={cc}",
            f"CXX={cxx}",
            f"LD={ld}",
            f"AR={ar}",
            "PYTHON=python3" if not is_windows else "PYTHON=python",
        ]
    )
    lines.extend(cflags)
    lines.extend(cxxflags)
    if is_windows:
        # Omit the PE timestamp so repeated MinGW builds keep the same hash.
        lines.append("LDFLAGS=-lm -lpthread -Wl,--no-insert-timestamp")
        # The Makefile defaults PSBC to 'opengnm-psbc', but MinGW links to
        # opengnm-psbc.exe; set it in config.mak (included before PSBC ?=).
        lines.append("PSBC=opengnm-psbc.exe")
    else:
        lines.append("LDFLAGS=-lm -lpthread")
    config_path = source_root / "config.mak"
    config_path.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    log(f"wrote {config_path} (windows={is_windows}, cc={cc}, cxx={cxx})")


def main() -> int:
    repo_root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--work-dir",
        default=str(repo_root / "build" / "psbc-work"),
        help="Directory for pinned repo checkouts and object files",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Directory to copy the built opengnm-psbc CLI into (default: <work-dir>/dist)",
    )
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--make", default=None, help="GNU make executable (default: make)")
    parser.add_argument("--cc", default=None, help="C compiler (default: clang on Linux if present, else gcc; gcc on Windows)")
    parser.add_argument("--cxx", default=None, help="C++ compiler (default: clang++/g++ matching --cc)")
    parser.add_argument("--ld", default=None, help="Linker driver (default: same as --cxx)")
    parser.add_argument("--ar", default=None, help="Archiver (default: ar)")
    args = parser.parse_args()

    work_dir = Path(args.work_dir).resolve()
    out_dir = Path(args.out_dir).resolve() if args.out_dir else work_dir / "dist"
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    is_windows = os.name == "nt"
    make_exe = args.make or shutil.which("make")
    if not make_exe:
        raise SystemExit("build_psbc: GNU make not found (pass --make or add it to PATH)")
    if shutil.which("git") is None:
        raise SystemExit("build_psbc: git not found on PATH")

    default_cc = "gcc"
    default_cxx = "g++"
    if not is_windows:
        if shutil.which("clang-18"):
            default_cc, default_cxx = "clang-18", "clang++-18"
        elif shutil.which("clang"):
            default_cc, default_cxx = "clang", "clang++"
    cc = args.cc or os.environ.get("DG_PSBC_CC") or default_cc
    cxx = args.cxx or os.environ.get("DG_PSBC_CXX") or (
        default_cxx if cc == default_cc else cc.replace("clang", "clang++").replace("gcc", "g++")
    )
    ld = args.ld or cxx
    ar = args.ar or "ar"

    repos = {}
    for name, url, pin in REPO_PINS:
        repos[name] = ensure_repo(work_dir, name, url, pin)

    source_root = repos["opengnm-psbc"]
    for required in (
        repos["opengnm"] / "include" / "gnmdriver.h",
        repos["SPIRV-Headers"] / "include" / "spirv" / "spir-v.xml",
        repos["Vulkan-Headers"] / "registry" / "vk.xml",
    ):
        if not required.is_file():
            raise SystemExit(f"build_psbc: required pinned input missing: {required}")

    patch_binary_io(source_root)
    patch_psbc_compile(source_root)
    if is_windows:
        write_mingw_compat(source_root)
        patch_mingw_makefile(source_root)
    write_config_mak(source_root, is_windows=is_windows, cc=cc, cxx=cxx, ld=ld, ar=ar)
    generate_codegen(source_root, work_dir, sys.executable, make_exe)

    log(f"building opengnm-psbc with -j{args.jobs}")
    run([make_exe, f"-j{args.jobs}"], cwd=source_root)

    built = source_root / ("opengnm-psbc.exe" if is_windows else "opengnm-psbc")
    if not built.is_file() or built.stat().st_size == 0:
        raise SystemExit(f"build_psbc: expected binary missing after make: {built}")
    out_binary = out_dir / built.name
    shutil.copy2(built, out_binary)

    digest = sha256_file(out_binary)
    info_lines = [
        "opengnm-psbc host CLI build (scripts/ps4/opengnm/build_psbc.py)",
        f"binary: {built.name}",
        f"size: {out_binary.stat().st_size}",
        f"sha256: {digest}",
        "patches: main.c binary_io; psbc_compile.c DG_P67 "
        "(vs_prolog_fetch_shader, swappc_target, vs_semantic_locations)",
    ]
    for name, url, pin in REPO_PINS:
        info_lines.append(f"{name}: {url} @ {pin}")
    info_path = out_dir / "psbc-build-info.txt"
    info_path.write_text("\n".join(info_lines) + "\n", encoding="utf-8", newline="\n")
    run([str(out_binary), "-h"], check=False)
    log(f"built {out_binary} ({out_binary.stat().st_size} bytes, sha256={digest})")
    log(f"build info: {info_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
