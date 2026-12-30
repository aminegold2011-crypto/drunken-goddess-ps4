#!/usr/bin/env python3
"""Validate PS4 GNM shader binaries (``.sb``) produced by ``opengnm-psbc``.

The PS4 GNM driver expects a specific container layout around the GCN shader
code. Compiling successfully is not enough: CI must prove the emitted ``.sb``
files carry the right PSSL/GNM headers, GPU target, stage type, non-zero
shader hash and the PS4-specific CRC32 that ``sceGnmSet*Shader`` validates.

This validator is self-contained (stdlib only) and checks:

* PSSL header at offset 0x00: version minor 4 and code type 1 (ISA);
* GNM shader file header at offset 0x24: ``Shdr`` magic, stage type
  (1 = vertex, 2 = pixel/fragment), target GPU mode (1 = PS4 base GFX7,
  2 = PS4 Pro NEO GFX8);
* ``OrbShdr`` binary info before the end of the file, non-zero shader hash,
  and consistent GCN code length;
* the PS4 CRC32 over ``GCN code + zero padding to 8 bytes + first 24 bytes of
  GnmShaderBinaryInfo`` (same algorithm as ``opengnm-psbc/cmd/psbc/crc32_sb.c``
  and its ``tests/verify_sb.py``).

Usage:
    python3 scripts/ps4/opengnm/validate_sb.py --sb-dir build/shaders/sb
    python3 scripts/ps4/opengnm/validate_sb.py --sb-dir out/sb --target neo \
        --manifest build/shaders/shader-manifest.json

Exit code 0 when every required shader validates, 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

GNM_SHADER_FILE_HEADER_ID = 0x72646853  # "Shdr"
GNM_SHADER_BINARY_INFO_MAGIC = b"OrbShdr"
GNM_SHADER_VERTEX = 0x1
GNM_SHADER_PIXEL = 0x2
GNM_SHADER_COMPUTE = 0x4
GNM_SHADER_GEOMETRY = 0x3
GNM_SHADER_HULL = 0x7

PSSL_HEADER_SIZE = 0x24
GNM_FILE_HEADER_SIZE = 0x10
GNM_BINARY_INFO_SIZE = 0x1C  # GnmShaderBinaryInfo

TARGET_GPU_MODES = {
    "base": 0x1,  # PS4 base, GFX7 (psbc -4)
    "neo": 0x2,   # PS4 Pro NEO, GFX8 (psbc -n)
}

# Shaders required by the PS4 GNM renderer shader bank (task p67,
# src/render/ps4/shaders/, docs/ps4/gnm_shader_bank.md).
REQUIRED_SHADERS = {
    "clear.frag.sb": GNM_SHADER_PIXEL,
    "dg_2d.vert.sb": GNM_SHADER_VERTEX,
    "dg_2d.frag.sb": GNM_SHADER_PIXEL,
    "tri_static.vert.sb": GNM_SHADER_VERTEX,
    "tri_static.frag.sb": GNM_SHADER_PIXEL,
    "dg_ui.vert.sb": GNM_SHADER_VERTEX,
    "dg_ui.frag.sb": GNM_SHADER_PIXEL,
    "dg_text.vert.sb": GNM_SHADER_VERTEX,
    "dg_text.frag.sb": GNM_SHADER_PIXEL,
    "dg_flipbook.vert.sb": GNM_SHADER_VERTEX,
    "dg_flipbook.frag.sb": GNM_SHADER_PIXEL,
    "dg_postprocess.vert.sb": GNM_SHADER_VERTEX,
    "dg_postprocess.frag.sb": GNM_SHADER_PIXEL,
}

_MESH_MATERIALS = (
    "lit",
    "masked",
    "unlit",
    "translucent_lit",
    "translucent_unlit",
    "additive",
)
for _skin in ("static", "skinned"):
    for _material in _MESH_MATERIALS:
        _stem = f"dg_mesh_{_skin}_{_material}"
        REQUIRED_SHADERS[f"{_stem}.vert.sb"] = GNM_SHADER_VERTEX
        REQUIRED_SHADERS[f"{_stem}.frag.sb"] = GNM_SHADER_PIXEL

# GNM input usage enum values from OpenGNM gnm_shader.h (only the usages the
# PSBC shader bank emits on PS4 base are named here).
INPUT_USAGE_NAMES = {
    0x12: "SUBPTR_FETCHSHADER",
    0x17: "PTR_VERTEXBUFFERTABLE",
    0x1C: "PTR_INDIRECTRESOURCETABLE",
}
INPUT_USAGE_FETCH = 0x12
INPUT_USAGE_VERTEXBUFFER = 0x17
INPUT_USAGE_DESCTABLE = 0x1C

STAGE_HEADER_SIZES = {
    GNM_SHADER_VERTEX: 0x28,
    GNM_SHADER_PIXEL: 0x3C,
}

# Descriptor set 0 layouts produced by PSBC (binding N at byte offset N*64;
# uniform buffer = 16-byte V#, combined image sampler = 32-byte T# + 16-byte
# S# = 48 bytes). The .sb file does not embed the layout, so it is recorded
# here as the validated ABI (matched against PSBC's compile stderr in docs).
_LAYOUT_UI = {
    "set_size_bytes": 112,
    "bindings": [
        {"binding": 0, "type": "uniform_buffer", "array_size": 1,
         "offset": 0, "descriptor_bytes": 16},
        {"binding": 1, "type": "combined_image_sampler", "array_size": 1,
         "offset": 64, "descriptor_bytes": 48},
    ],
}
_LAYOUT_CLEAR = {
    "set_size_bytes": 16,
    "bindings": [
        {"binding": 0, "type": "uniform_buffer", "array_size": 1,
         "offset": 0, "descriptor_bytes": 16},
    ],
}
_LAYOUT_SAMPLER_ONLY = {
    "set_size_bytes": 48,
    "bindings": [
        {"binding": 0, "type": "combined_image_sampler", "array_size": 1,
         "offset": 0, "descriptor_bytes": 48},
    ],
}
_LAYOUT_VS_GLOBALS = {
    "set_size_bytes": 16,
    "bindings": [
        {"binding": 0, "type": "uniform_buffer", "array_size": 1,
         "offset": 0, "descriptor_bytes": 16},
    ],
}
_LAYOUT_VS_GLOBALS_PALETTE = {
    "set_size_bytes": 144,
    "bindings": [
        {"binding": 0, "type": "uniform_buffer", "array_size": 1,
         "offset": 0, "descriptor_bytes": 16},
        {"binding": 2, "type": "uniform_buffer", "array_size": 1,
         "offset": 128, "descriptor_bytes": 16},
    ],
}
_LAYOUT_MESH_PS = {
    "set_size_bytes": 240,
    "bindings": [
        {"binding": 0, "type": "uniform_buffer", "array_size": 1,
         "offset": 0, "descriptor_bytes": 16},
        {"binding": 1, "type": "uniform_buffer", "array_size": 1,
         "offset": 64, "descriptor_bytes": 16},
        {"binding": 3, "type": "combined_image_sampler", "array_size": 1,
         "offset": 192, "descriptor_bytes": 48},
    ],
}
_LAYOUT_POSTPROCESS = {
    "set_size_bytes": 1408,
    "bindings": [
        {"binding": 0, "type": "uniform_buffer", "array_size": 1,
         "offset": 0, "descriptor_bytes": 16},
        {"binding": 1, "type": "combined_image_sampler", "array_size": 1,
         "offset": 64, "descriptor_bytes": 48},
        {"binding": 2, "type": "combined_image_sampler", "array_size": 1,
         "offset": 128, "descriptor_bytes": 48},
        {"binding": 3, "type": "combined_image_sampler", "array_size": 1,
         "offset": 192, "descriptor_bytes": 48},
        {"binding": 4, "type": "combined_image_sampler", "array_size": 24,
         "offset": 256, "descriptor_bytes": 48},
    ],
}

DESCRIPTOR_LAYOUTS = {
    "clear.frag.sb": _LAYOUT_CLEAR,
    "dg_2d.frag.sb": _LAYOUT_SAMPLER_ONLY,
    "dg_ui.frag.sb": _LAYOUT_UI,
    "dg_text.frag.sb": _LAYOUT_UI,
    "dg_flipbook.frag.sb": _LAYOUT_UI,
    "dg_flipbook.vert.sb": _LAYOUT_VS_GLOBALS,
    "dg_postprocess.frag.sb": _LAYOUT_POSTPROCESS,
}
for _skin in ("static", "skinned"):
    _vs_layout = (
        _LAYOUT_VS_GLOBALS if _skin == "static" else _LAYOUT_VS_GLOBALS_PALETTE
    )
    for _material in _MESH_MATERIALS:
        _stem = f"dg_mesh_{_skin}_{_material}"
        DESCRIPTOR_LAYOUTS[f"{_stem}.vert.sb"] = _vs_layout
        DESCRIPTOR_LAYOUTS[f"{_stem}.frag.sb"] = _LAYOUT_MESH_PS

# Vertex shaders that consume fetched vertex attributes (SUBPTR_FETCHSHADER +
# PTR_VERTEXBUFFERTABLE). tri_static.vert and dg_postprocess.vert are
# attribute-less fullscreen shaders.
VS_ATTRIBUTE_SHADERS = {
    "dg_2d.vert.sb",
    "dg_ui.vert.sb",
    "dg_text.vert.sb",
    "dg_flipbook.vert.sb",
}
for _skin in ("static", "skinned"):
    for _material in _MESH_MATERIALS:
        VS_ATTRIBUTE_SHADERS.add(f"dg_mesh_{_skin}_{_material}.vert.sb")


def expected_slots(name: str, stage_type: int):
    """Returns [(usagetype, startregister), ...] for a bank shader, or None."""
    if name not in REQUIRED_SHADERS:
        return None
    slots = []
    layout = DESCRIPTOR_LAYOUTS.get(name)
    if stage_type == GNM_SHADER_VERTEX:
        if name in VS_ATTRIBUTE_SHADERS:
            slots.append((INPUT_USAGE_FETCH, 2))
            slots.append((INPUT_USAGE_VERTEXBUFFER, 4))
        if layout is not None:
            slots.append((INPUT_USAGE_DESCTABLE, 8))
    elif stage_type == GNM_SHADER_PIXEL:
        if layout is not None:
            slots.append((INPUT_USAGE_DESCTABLE, 2))
    return slots

STAGE_BY_SUFFIX = {
    ".vert.sb": GNM_SHADER_VERTEX,
    ".frag.sb": GNM_SHADER_PIXEL,
    ".geom.sb": GNM_SHADER_GEOMETRY,
    ".comp.sb": GNM_SHADER_COMPUTE,
    ".tesc.sb": GNM_SHADER_HULL,
}

# Standard IEEE CRC32 table, as embedded in crc32_sb.c.
CRC32_TABLE = []
for _index in range(256):
    _crc = _index
    for _bit in range(8):
        _crc = (_crc >> 1) ^ (0xEDB88320 if (_crc & 1) else 0)
    CRC32_TABLE.append(_crc)


def ps4_crc32(data: bytes, start_crc: int = 0xFFFFFFFF) -> int:
    """PS4-specific CRC32 matching crc32_sb.c (quirky table index fold)."""
    crc = start_crc
    for byte in data:
        index = (byte ^ crc) & 0xFF
        if index < 0xE0:
            index = index + ((((index - index // 7) >> 1) + index // 7) >> 2) * -6
        else:
            index = 0
        crc = CRC32_TABLE[index] ^ (crc >> 8)
    return (~crc) & 0xFFFFFFFF


def read_u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def read_u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


class ValidationError(Exception):
    pass


def validate_shader(path: Path, expected_type: int, expected_target: int) -> dict:
    data = path.read_bytes()
    size = len(data)
    if size < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE + GNM_BINARY_INFO_SIZE:
        raise ValidationError(f"{path.name}: too small ({size} bytes)")

    vermajor = data[0]
    verminor = data[1]
    pssl_codesize = read_u32(data, 16)
    if verminor != 4:
        raise ValidationError(f"{path.name}: PSSL version minor {verminor} != 4")
    if data[13] != 1:
        raise ValidationError(f"{path.name}: PSSL code type {data[13]} != 1 (ISA)")

    gnm_off = PSSL_HEADER_SIZE
    magic = read_u32(data, gnm_off)
    if magic != GNM_SHADER_FILE_HEADER_ID:
        raise ValidationError(
            f"{path.name}: GNM magic 0x{magic:08x} != 0x{GNM_SHADER_FILE_HEADER_ID:08x}"
        )
    gnm_type = data[gnm_off + 8]
    if gnm_type != expected_type:
        raise ValidationError(
            f"{path.name}: GNM stage type {gnm_type} != expected {expected_type}"
        )
    target = data[gnm_off + 11]
    if target != expected_target:
        raise ValidationError(
            f"{path.name}: GNM target GPU mode {target} != expected {expected_target}"
        )

    # Locate the GnmShaderBinaryInfo ("OrbShdr" signature) near the file end.
    orbshdr_off = data.find(GNM_SHADER_BINARY_INFO_MAGIC)
    if orbshdr_off < 0:
        raise ValidationError(f"{path.name}: 'OrbShdr' binary info signature not found")
    if orbshdr_off < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE:
        raise ValidationError(f"{path.name}: 'OrbShdr' overlaps shader headers")
    if orbshdr_off + GNM_BINARY_INFO_SIZE > size:
        raise ValidationError(
            f"{path.name}: truncated GnmShaderBinaryInfo at 0x{orbshdr_off:x}"
        )

    length_field = read_u32(data, orbshdr_off + 8)
    gcn_code_size = (length_field >> 8) & 0xFFFFFF
    num_slots = data[orbshdr_off + 13]
    chunk_off = data[orbshdr_off + 12]
    hash0 = read_u32(data, orbshdr_off + 16)
    hash1 = read_u32(data, orbshdr_off + 20)
    stored_crc = read_u32(data, orbshdr_off + 24)

    if hash0 == 0 and hash1 == 0:
        raise ValidationError(f"{path.name}: shader hash is zero")
    if gcn_code_size == 0:
        raise ValidationError(f"{path.name}: GCN code size is zero")
    if gcn_code_size > orbshdr_off - (PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE):
        raise ValidationError(
            f"{path.name}: GCN code size {gcn_code_size} does not fit before OrbShdr "
            f"(offset 0x{orbshdr_off:x})"
        )
    stage_off = PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE
    common_word = read_u32(data, stage_off)
    common_num_slots = (common_word >> 24) & 0xFF
    if common_num_slots != num_slots:
        raise ValidationError(
            f"{path.name}: GnmShaderCommonData numinputusageslots="
            f"{common_num_slots} != OrbShdr numinputusageslots={num_slots}"
        )

    input_usage_slots = []
    slot_off = None
    stage_header_size = STAGE_HEADER_SIZES.get(expected_type)
    if stage_header_size is not None:
        # The input usage slot table is contiguous after the fixed-size
        # GnmVsShader / GnmPsShader header; OpenGNM's metadata reader
        # (sceGnmShaderBinaryGetMetadata) uses this layout, not the OrbShdr
        # chunk offset. Note: PSBC truncates chunkusagebaseoffsetdwords to
        # 8 bits (stored modulo 256), which overflows for the skinned mesh VS
        # (304 -> 48), so the OrbShdr field must not be used to locate slots.
        if num_slots > 0:
            slot_off = stage_off + stage_header_size
        expected_distance_dwords = (
            (orbshdr_off - slot_off) // 4 if slot_off is not None else 0
        )
        if chunk_off != (expected_distance_dwords & 0xFF):
            raise ValidationError(
                f"{path.name}: OrbShdr chunkusagebaseoffsetdwords={chunk_off} "
                f"does not match slot distance {expected_distance_dwords} "
                f"(mod 256 = {expected_distance_dwords & 0xFF})"
            )
    elif num_slots > 0:
        if chunk_off == 0:
            raise ValidationError(
                f"{path.name}: numinputusageslots={num_slots} but chunk offset is 0"
            )
        slot_off = orbshdr_off - chunk_off * 4
        if slot_off < stage_off:
            raise ValidationError(
                f"{path.name}: input usage slots precede shader headers"
            )

    if num_slots > 0:
        if slot_off is None:
            slot_off = orbshdr_off - chunk_off * 4
        if slot_off + num_slots * 4 > orbshdr_off:
            raise ValidationError(
                f"{path.name}: input usage slot table overlaps OrbShdr"
            )
        for index in range(num_slots):
            usagetype, apislot, startreg, flags = data[
                slot_off + index * 4 : slot_off + index * 4 + 4
            ]
            input_usage_slots.append(
                {
                    "index": index,
                    "usagetype": f"0x{usagetype:02x}",
                    "usage": INPUT_USAGE_NAMES.get(
                        usagetype, f"0x{usagetype:02x}"
                    ),
                    "apislot": apislot,
                    "startregister": startreg,
                    "flags": f"0x{flags:02x}",
                    "_usagetype": usagetype,
                }
            )
    elif chunk_off != 0:
        raise ValidationError(
            f"{path.name}: numinputusageslots=0 but chunk offset is {chunk_off}"
        )

    num_input_semantics = 0
    num_export_semantics = 0
    if stage_header_size is not None:
        # numinputsemantics is the last byte pair area of GnmVsShader /
        # GnmPsShader (VS also has numexportsemantics one byte after).
        num_input_semantics = data[stage_off + stage_header_size - 4]
        if expected_type == GNM_SHADER_VERTEX:
            num_export_semantics = data[stage_off + stage_header_size - 3]

    expected = expected_slots(path.name, expected_type)
    if expected is not None:
        actual_pairs = [(s["_usagetype"], s["startregister"]) for s in input_usage_slots]
        if actual_pairs != expected:
            raise ValidationError(
                f"{path.name}: input usage slots "
                f"{[(hex(t), r) for t, r in actual_pairs]} != expected "
                f"{[(hex(t), r) for t, r in expected]}"
            )
    for slot in input_usage_slots:
        slot.pop("_usagetype", None)

    code_start = orbshdr_off - gcn_code_size
    pad_len = (-gcn_code_size) & 0x7
    crc_region = (
        data[code_start:orbshdr_off]
        + bytes(pad_len)
        + data[orbshdr_off:orbshdr_off + 24]
    )
    computed_crc = ps4_crc32(crc_region)
    if computed_crc != stored_crc:
        raise ValidationError(
            f"{path.name}: PS4 CRC32 mismatch (stored 0x{stored_crc:08x}, "
            f"computed 0x{computed_crc:08x})"
        )

    digest = hashlib.sha256(data).hexdigest()
    layout = DESCRIPTOR_LAYOUTS.get(path.name)
    return {
        "file": path.name,
        "size": size,
        "sha256": digest,
        "pssl_version": f"{vermajor}.{verminor}",
        "pssl_codesize": pssl_codesize,
        "gnm_type": gnm_type,
        "gnm_target": target,
        "gcn_code_size": gcn_code_size,
        "orbshdr_offset": orbshdr_off,
        "num_input_usage_slots": num_slots,
        "input_usage_slot_offset": slot_off,
        "orbshdr_chunk_offset_dwords": chunk_off,
        "input_usage_slots": input_usage_slots,
        "num_input_semantics": num_input_semantics,
        "num_export_semantics": num_export_semantics,
        "descriptor_set0": layout,
        "shader_hash": f"{hash1:08x}{hash0:08x}",
        "crc32": f"0x{stored_crc:08x}",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--sb-dir", required=True, help="Directory containing compiled .sb shaders"
    )
    parser.add_argument(
        "--target",
        choices=sorted(TARGET_GPU_MODES),
        default="base",
        help="Expected PS4 GPU target (base GFX7 or neo GFX8; default: base)",
    )
    parser.add_argument(
        "--manifest",
        default=None,
        help="Optional path to write a JSON manifest of validated shader binaries",
    )
    parser.add_argument(
        "--allow-missing-required",
        action="store_true",
        help="Only validate .sb files present (do not require all 37 bank shaders)",
    )
    args = parser.parse_args(argv)

    sb_dir = Path(args.sb_dir)
    if not sb_dir.is_dir():
        print(f"validate_sb: not a directory: {sb_dir}", file=sys.stderr)
        return 1

    expected_target = TARGET_GPU_MODES[args.target]
    files = sorted(sb_dir.glob("*.sb"))
    if not files:
        print(f"validate_sb: no .sb files found in {sb_dir}", file=sys.stderr)
        return 1

    names = {path.name for path in files}
    missing = []
    if not args.allow_missing_required:
        missing = sorted(set(REQUIRED_SHADERS) - names)
    if missing:
        print(
            "validate_sb: missing required shader(s): " + ", ".join(missing),
            file=sys.stderr,
        )
        return 1

    entries = []
    errors = []
    for path in files:
        name = path.name
        if name in REQUIRED_SHADERS:
            expected_type = REQUIRED_SHADERS[name]
        else:
            suffix = next((s for s in STAGE_BY_SUFFIX if name.endswith(s)), None)
            if suffix is None:
                print(f"validate_sb: skipping {name} (unknown stage suffix)")
                continue
            expected_type = STAGE_BY_SUFFIX[suffix]
        try:
            entry = validate_shader(path, expected_type, expected_target)
        except ValidationError as exc:
            errors.append(str(exc))
            continue
        entries.append(entry)
        print(
            f"OK {entry['file']}: {entry['size']} bytes sha256={entry['sha256']} "
            f"stage={entry['gnm_type']} target={entry['gnm_target']} "
            f"gcn={entry['gcn_code_size']}B crc={entry['crc32']}"
        )

    if errors:
        print(f"validate_sb: {len(errors)} failure(s)", file=sys.stderr)
        for error in errors:
            print(f"  FAIL {error}", file=sys.stderr)
        return 1

    print(
        f"validate_sb: {len(entries)} shader binary(ies) valid "
        f"for PS4 target={args.target} (GNM target mode {expected_target})"
    )
    if args.manifest:
        manifest_path = Path(args.manifest)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(
                {
                    "schema": 1,
                    "target": args.target,
                    "gnm_target_mode": expected_target,
                    "shaders": entries,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"validate_sb: wrote manifest {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
