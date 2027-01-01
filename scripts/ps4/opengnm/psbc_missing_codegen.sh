#!/usr/bin/env bash
# Generate the 11 ignored Mesa outputs that opengnm-psbc's Makefile omits.
#
# Run this ONLY inside a scratch work copy of opengnm-psbc, never in the
# canonical clone. The script runs `make -f Makefile.orbis generated` first
# (17 outputs), then invokes the in-tree Python generators documented by Mesa's
# meson.build files for the remaining 11 outputs. This is a build workaround
# for upstream 28697f007862427ebec54388ec972ce6e3545912, not an upstream fix.
#
# Requirements:
#   - OO_PS4_TOOLCHAIN set to an extracted OpenOrbis SDK (Makefile.orbis errors
#     without it even for the `generated` target)
#   - Python 3 with PyYAML and Mako (`python -m pip install pyyaml mako`)
#   - sibling checkouts: ../opengnm, ../SPIRV-Headers, ../Vulkan-Headers
#
# Usage:
#   OO_PS4_TOOLCHAIN=/path/to/sdk \
#     bash scripts/ps4/opengnm/psbc_missing_codegen.sh /tmp/work/opengnm-psbc \
#       [/path/to/Vulkan-Headers]
set -euo pipefail

if [ "$#" -lt 1 ]; then
    echo "usage: $0 <opengnm-psbc-work-tree> [vulkan-headers-dir]" >&2
    exit 2
fi

REPO=$(cd "$1" && pwd)
PYTHON=${PYTHON:-python3}
if ! command -v "$PYTHON" >/dev/null 2>&1; then
    PYTHON=python
fi
if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "error: no python3/python on PATH (set PYTHON=...)" >&2
    exit 2
fi
if ! "$PYTHON" -c "import yaml, mako" >/dev/null 2>&1; then
    echo "error: Python needs PyYAML and Mako (pip install pyyaml mako)" >&2
    exit 2
fi
if [ -z "${OO_PS4_TOOLCHAIN:-}" ]; then
    echo "error: OO_PS4_TOOLCHAIN must point at an extracted OpenOrbis SDK" >&2
    exit 2
fi

VULKAN_HEADERS=${2:-$(cd "$REPO/.." && pwd)/Vulkan-Headers}
if [ ! -f "$VULKAN_HEADERS/registry/vk.xml" ]; then
    echo "error: $VULKAN_HEADERS/registry/vk.xml not found; pass Vulkan-Headers path as arg 2" >&2
    exit 2
fi
for required in \
    "$REPO/../opengnm/include/gnmdriver.h" \
    "$REPO/../SPIRV-Headers/include/spirv/spir-v.xml"; do
    if [ ! -f "$required" ]; then
        echo "error: required sibling file missing: $required" >&2
        exit 2
    fi
done

cd "$REPO"

echo "[1/2] Makefile.orbis generated (17 files)..."
make -f Makefile.orbis generated

echo "[2/2] Mesa meson.build recipe outputs (11 files)..."
(
    cd src/util/format
    "$PYTHON" u_format_table.py u_format.yaml --enums > u_format_gen.h
    "$PYTHON" u_format_table.py u_format.yaml --header > u_format_pack.h
    "$PYTHON" u_format_table.py u_format.yaml > u_format_table.c
)
"$PYTHON" src/util/format_srgb.py > src/util/format_srgb.c
"$PYTHON" src/util/process_shader_stats.py \
    src/util/shader_stats.rnc src/util/shader_stats.xml > src/util/shader_stats.h
(
    cd src/compiler
    "$PYTHON" builtin_types_h.py builtin_types.h
    "$PYTHON" builtin_types_c.py builtin_types.c
)
"$PYTHON" src/amd/packets/parse_cp_pm4_table_data_json.py \
    src/amd/packets/cp_pm4_table_data_gfx11.json \
    src/amd/packets/pm4_it_opcodes_gfx11.h \
    src/amd/packets/cp_pm4_table_data_gfx12.json \
    src/amd/packets/pm4_it_opcodes_gfx12.h \
    gfx11 packets_h > src/amd/common/amd_cp_packets_gfx11.h
"$PYTHON" src/amd/packets/parse_cp_pm4_table_data_json.py \
    src/amd/packets/cp_pm4_table_data_gfx11.json \
    src/amd/packets/pm4_it_opcodes_gfx11.h \
    src/amd/packets/cp_pm4_table_data_gfx12.json \
    src/amd/packets/pm4_it_opcodes_gfx12.h \
    gfx12 packets_h > src/amd/common/amd_cp_packets_gfx12.h
"$PYTHON" src/amd/common/gfx10_format_table.py \
    src/util/format/u_format.yaml \
    src/amd/registers/gfx10-rsrc.json \
    src/amd/registers/gfx11-rsrc.json > src/amd/common/gfx10_format_table.c
(
    cd src/vulkan/util
    "$PYTHON" vk_struct_type_cast_gen.py \
        --xml "$VULKAN_HEADERS/registry/vk.xml" \
        --out vk_struct_type_cast.h --beta false
)

echo "Generated files:"
for f in \
    src/util/format/u_format_gen.h \
    src/util/format/u_format_pack.h \
    src/util/format/u_format_table.c \
    src/util/format_srgb.c \
    src/util/shader_stats.h \
    src/compiler/builtin_types.h \
    src/compiler/builtin_types.c \
    src/amd/common/amd_cp_packets_gfx11.h \
    src/amd/common/amd_cp_packets_gfx12.h \
    src/amd/common/gfx10_format_table.c \
    src/vulkan/util/vk_struct_type_cast.h; do
    if [ ! -s "$REPO/$f" ]; then
        echo "error: expected generated file is empty or missing: $f" >&2
        exit 1
    fi
    printf '  %8s  %s\n' "$(wc -c < "$REPO/$f")" "$f"
done
echo "Done. Now run: make -f Makefile.orbis -j$(nproc 2>/dev/null || echo 4)"
