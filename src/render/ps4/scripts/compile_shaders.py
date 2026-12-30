#!/usr/bin/env python3
"""Deterministic shader build for the DG PS4 renderer prototype.

Stages
------
1. GLSL 450 -> SPIR-V for every shader in ``shaders/`` using
   ``glslangValidator -V`` (or ``glslc`` if only that is installed).
2. SPIR-V -> PS4 GNM ``.sb`` shader binary for the GNM set using
   ``opengnm-psbc`` (``psbc -s vertex|fragment -f in.spv -o out.sb -4``).
   PSBC defaults to PS5 (GFX10.3), so ``-4`` (PS4 base, GFX7) or ``-n``
   (PS4 Pro, GFX8) is required; select with ``--ps4-target base|neo``.

GNM set (needs PSBC):   clear.frag, dg_2d.vert, dg_2d.frag,
                        tri_static.vert, tri_static.frag,
                        dg_ui.vert/frag, dg_text.vert/frag,
                        dg_flipbook.vert/frag, dg_postprocess.vert/frag,
                        and the 12 dg_mesh material permutations:
                        dg_mesh_{static,skinned}_{lit,masked,unlit,
                        translucent_lit,translucent_unlit,additive}.{vert,frag}
                        (37 GNM .sb binaries in total; see
                        docs/ps4/gnm_shader_bank.md for the ABI)
Vulkan/RADV set only:   triangle.vert, triangle.frag, ui.vert, ui.frag

Tool lookup order
-----------------
* glslang: ``--glslang``, ``$GLSLANG_VALIDATOR``, ``glslangValidator`` /
  ``glslang`` on PATH, or ``glslc`` on PATH.
* psbc:    ``--psbc``, ``$PSBC``, ``psbc`` on PATH. Optional unless
  ``--require-psbc`` is passed.

Exit codes: 0 success, 1 tool/compile failure, 2 missing tool (use
``--print-only`` to emit the exact commands without running them).
"""

import argparse
import os
import shlex
import shutil
import subprocess
import sys

# (source stem, output stem, glslang -S stage, psbc -s stage, is_gnm, defines)
# ``defines`` is a tuple of (NAME, VALUE) preprocessor macros passed with -D.
SHADERS = [
    ("triangle.vert", "triangle.vert", "vert", "vertex", False, ()),
    ("triangle.frag", "triangle.frag", "frag", "fragment", False, ()),
    ("ui.vert", "ui.vert", "vert", "vertex", False, ()),
    ("ui.frag", "ui.frag", "frag", "fragment", False, ()),
    ("clear.frag", "clear.frag", "frag", "fragment", True, ()),
    ("dg_2d.vert", "dg_2d.vert", "vert", "vertex", True, ()),
    ("dg_2d.frag", "dg_2d.frag", "frag", "fragment", True, ()),
    ("tri_static.vert", "tri_static.vert", "vert", "vertex", True, ()),
    ("tri_static.frag", "tri_static.frag", "frag", "fragment", True, ()),
    ("dg_ui.vert", "dg_ui.vert", "vert", "vertex", True, ()),
    ("dg_ui.frag", "dg_ui.frag", "frag", "fragment", True, ()),
    ("dg_text.vert", "dg_text.vert", "vert", "vertex", True, ()),
    ("dg_text.frag", "dg_text.frag", "frag", "fragment", True, ()),
    ("dg_flipbook.vert", "dg_flipbook.vert", "vert", "vertex", True, ()),
    ("dg_flipbook.frag", "dg_flipbook.frag", "frag", "fragment", True, ()),
    ("dg_postprocess.vert", "dg_postprocess.vert", "vert", "vertex", True, ()),
    ("dg_postprocess.frag", "dg_postprocess.frag", "frag", "fragment", True, ()),
]

# Mesh material permutations: (material family, fragment defines).
# The vertex stage differs only in DG_SKINNED; the fragment stage carries the
# lighting and alpha-output policy. DG_TRANSLUCENT selects premultiplied-alpha
# output (pair with pipeline blend ONE / ONE_MINUS_SRC_ALPHA); DG_ADDITIVE
# selects premultiplied additive output with alpha 0 (pair with blend ONE / ONE).
# Opaque lit/unlit/masked emit straight alpha with blend NONE / ONE.
MESH_MATERIALS = [
    ("lit", (("DG_LIT", "1"), ("DG_ALPHA_CLIP", "0"),
             ("DG_TRANSLUCENT", "0"), ("DG_ADDITIVE", "0"))),
    ("masked", (("DG_LIT", "1"), ("DG_ALPHA_CLIP", "1"),
                ("DG_TRANSLUCENT", "0"), ("DG_ADDITIVE", "0"))),
    ("unlit", (("DG_LIT", "0"), ("DG_ALPHA_CLIP", "0"),
               ("DG_TRANSLUCENT", "0"), ("DG_ADDITIVE", "0"))),
    ("translucent_lit", (("DG_LIT", "1"), ("DG_ALPHA_CLIP", "0"),
                         ("DG_TRANSLUCENT", "1"), ("DG_ADDITIVE", "0"))),
    ("translucent_unlit", (("DG_LIT", "0"), ("DG_ALPHA_CLIP", "0"),
                           ("DG_TRANSLUCENT", "1"), ("DG_ADDITIVE", "0"))),
    ("additive", (("DG_LIT", "0"), ("DG_ALPHA_CLIP", "0"),
                  ("DG_TRANSLUCENT", "0"), ("DG_ADDITIVE", "1"))),
]

for _skin_name, _skin_value in (("static", "0"), ("skinned", "1")):
    for _mat_name, _mat_defines in MESH_MATERIALS:
        _out = f"dg_mesh_{_skin_name}_{_mat_name}"
        _common = _mat_defines + (("DG_SKINNED", _skin_value),)
        SHADERS.append(
            ("dg_mesh.vert", _out + ".vert", "vert", "vertex", True, _common)
        )
        SHADERS.append(
            ("dg_mesh.frag", _out + ".frag", "frag", "fragment", True, _mat_defines)
        )

GNM_SHADER_OUTPUTS = tuple(entry[1] + ".sb" for entry in SHADERS if entry[4])


def find_tool(explicit, env_var, names):
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    env = os.environ.get(env_var)
    if env:
        return env if os.path.isfile(env) else None
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def run_command(cmd, print_only):
    pretty = " ".join(shlex.quote(part) for part in cmd)
    print(f"+ {pretty}")
    if print_only:
        return True
    try:
        result = subprocess.run(cmd, check=False)
    except OSError as exc:
        print(f"error: failed to run {cmd[0]}: {exc}", file=sys.stderr)
        return False
    if result.returncode != 0:
        print(f"error: command failed with exit code {result.returncode}", file=sys.stderr)
        return False
    return True


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    proto_dir = os.path.dirname(script_dir)

    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shader-dir", default=os.path.join(proto_dir, "shaders"))
    parser.add_argument("--spirv-out", default=os.path.join(proto_dir, "build", "spv"))
    parser.add_argument("--sb-out", default=os.path.join(proto_dir, "build", "sb"))
    parser.add_argument("--glslang", default=None, help="path to glslangValidator")
    parser.add_argument("--psbc", default=None, help="path to opengnm-psbc 'psbc' binary")
    parser.add_argument("--require-psbc", action="store_true",
                        help="fail if psbc is missing instead of skipping .sb generation")
    parser.add_argument("--ps4-target", choices=("base", "neo"), default="base",
                        help="PSBC GCN target: base = PS4 GFX7 (-4, default), neo = PS4 Pro GFX8 (-n)")
    parser.add_argument("--print-only", action="store_true",
                        help="print the commands that would run and exit 0")
    args = parser.parse_args()

    glslang = find_tool(args.glslang, "GLSLANG_VALIDATOR",
                        ["glslangValidator", "glslangValidator.exe", "glslang", "glslang.exe"])
    glslc = None
    if not glslang:
        glslc = find_tool(None, "GLSLC", ["glslc", "glslc.exe"])
    psbc = find_tool(args.psbc, "PSBC", ["psbc", "psbc.exe", "psbc-linux-x64"])

    if args.print_only:
        # Print-only never executes anything, so placeholder tool names are
        # fine when no local toolchain is installed.
        if not glslang and not glslc:
            glslang = args.glslang or os.environ.get("GLSLANG_VALIDATOR") or "glslangValidator"
        if not psbc:
            psbc = args.psbc or os.environ.get("PSBC") or "psbc"

    if not glslang and not glslc:
        print("error: neither glslangValidator nor glslc found (set GLSLANG_VALIDATOR or "
              "--glslang). Use --print-only to print commands.", file=sys.stderr)
        return 2
    if not psbc and args.require_psbc:
        print("error: psbc (opengnm-psbc) not found (set PSBC or --psbc).", file=sys.stderr)
        return 2

    if args.print_only:
        print(f"shader bank: {len(SHADERS)} GLSL builds, "
              f"{len(GNM_SHADER_OUTPUTS)} GNM .sb outputs")
    else:
        os.makedirs(args.spirv_out, exist_ok=True)
        os.makedirs(args.sb_out, exist_ok=True)

    ok = True
    spv_files = {}
    for src_stem, out_stem, glslang_stage, _psbc_stage, _is_gnm, defines in SHADERS:
        src = os.path.join(args.shader_dir, src_stem + ".glsl")
        spv = os.path.join(args.spirv_out, out_stem + ".spv")
        if not os.path.isfile(src):
            print(f"error: missing shader source {src}", file=sys.stderr)
            ok = False
            continue
        macro_flags = [f"-D{name}={value}" for name, value in defines]
        if glslang:
            cmd = [glslang, "-V", "--quiet", "-S", glslang_stage,
                   *macro_flags, "-o", spv, src]
        else:
            stage_name = "vertex" if glslang_stage == "vert" else "fragment"
            cmd = [glslc, f"-fshader-stage={stage_name}", *macro_flags,
                   "-o", spv, src]
        ok = run_command(cmd, args.print_only) and ok
        spv_files[out_stem] = spv

    if psbc:
        for _src_stem, out_stem, _glslang_stage, psbc_stage, is_gnm, _defines in SHADERS:
            if not is_gnm:
                continue
            spv = spv_files.get(out_stem)
            if not spv:
                continue
            sb = os.path.join(args.sb_out, out_stem + ".sb")
            target_flag = "-4" if args.ps4_target == "base" else "-n"
            cmd = [psbc, "-s", psbc_stage, "-f", spv, "-o", sb, target_flag]
            ok = run_command(cmd, args.print_only) and ok
    else:
        print("note: psbc not found; skipping GNM .sb generation "
              f"({len(GNM_SHADER_OUTPUTS)} GNM shader binaries required: "
              + ", ".join(GNM_SHADER_OUTPUTS) +
              "; build opengnm-psbc with "
              "scripts/ps4/opengnm/build_psbc.py)")

    if not ok:
        return 1
    if args.print_only:
        print("print-only: no commands executed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
