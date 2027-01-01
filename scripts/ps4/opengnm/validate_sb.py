#!/usr/bin/env python3
"""Validate PS4 GNM shader binaries (``.sb``) produced by ``opengnm-psbc``.

The PS4 GNM driver expects a specific container layout around the GCN shader
code. Compiling successfully is not enough: CI must prove the emitted ``.sb``
files carry the right PSSL/GNM headers, GPU target, stage type, non-zero
shader hash and the PS4-specific CRC32 that ``sceGnmSet*Shader`` validates.

This validator is self-contained (stdlib only) and checks:

* PSSL header at offset 0x00: version 0.4, stage shader type matching the
  GNM stage (VS=0, FS=1, CS=2), code type 1 (ISA), ``codesize`` covering the
  file minus ``PsslBinaryHeader`` and the trailing ``PsslBinaryParamInfo``,
  and zero stage/system attributes for vertex/pixel shaders (layout from
  ``opengnm-psbc/include/pssl_types.h``);
* GNM shader file header at offset 0x24: ``Shdr`` magic, version 7.2, stage
  type (1 = vertex, 2 = pixel/fragment), target GPU mode (1 = PS4 base GFX7,
  2 = PS4 Pro NEO GFX8), zero auxdata/padding;
* ``OrbShdr`` binary info immediately before the trailing param block
  (version 7, ``ispsslcg`` set, binary type matching the stage), non-zero
  shader hash, and consistent GCN code length;
* the PS4 CRC32 over ``GCN code + zero padding to 8 bytes + first 24 bytes of
  GnmShaderBinaryInfo`` (same algorithm as ``opengnm-psbc/cmd/psbc/crc32_sb.c``
  and its ``tests/verify_sb.py``).

The emitted shader manifest is byte-deterministic across Windows and Linux:
it is written with explicit CRLF line endings, matching the pinned canonical
sha256 ``8cfd506e...`` recorded in the p92/p93/p95 evidence bundles.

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
PSSL_PARAM_INFO_SIZE = 0x1C  # trailing PsslBinaryParamInfo
GNM_FILE_HEADER_VERSION_MAJOR = 7
GNM_FILE_HEADER_VERSION_MINOR = 2
GNM_BINARY_INFO_VERSION = 7

# PsslShaderType values emitted by opengnm-psbc (include/pssl_types.h):
# VS=0 (also used for geometry/hull/DS outputs), FS=1, CS=2.
PSSL_SHADER_VS = 0x0
PSSL_SHADER_FS = 0x1
PSSL_SHADER_CS = 0x2

# GnmShaderBinaryType values (gnm_shaderbinary.h).
GNM_SHB_PS = 0x0
GNM_SHB_VS_VS = 0x1
GNM_SHB_VS_ES = 0x2
GNM_SHB_CS = 0x4
GNM_SHB_GS = 0x5
GNM_SHB_HS = 0x7

TARGET_GPU_MODES = {
    "base": 0x1,  # PS4 base, GFX7 (psbc -4)
    "neo": 0x2,   # PS4 Pro NEO, GFX8 (psbc -n)
}

PSSL_TYPE_BY_GNM_STAGE = {
    GNM_SHADER_VERTEX: PSSL_SHADER_VS,
    GNM_SHADER_PIXEL: PSSL_SHADER_FS,
    GNM_SHADER_GEOMETRY: PSSL_SHADER_VS,
    GNM_SHADER_HULL: PSSL_SHADER_VS,
    GNM_SHADER_COMPUTE: PSSL_SHADER_CS,
}

BINARY_TYPE_BY_GNM_STAGE = {
    GNM_SHADER_VERTEX: GNM_SHB_VS_VS,
    GNM_SHADER_PIXEL: GNM_SHB_PS,
    GNM_SHADER_GEOMETRY: GNM_SHB_GS,
    GNM_SHADER_HULL: GNM_SHB_HS,
    GNM_SHADER_COMPUTE: GNM_SHB_CS,
}

# Canonical seven-shader GNM set required by the PS4 renderer
# (src/render/ps4/shaders/ + compile_shaders.py SHADERS). Keep in sync with
# compile_shaders.py and scripts/ps4/ci/gnm_prepare.sh GNM_SHADER_SET; the
# stale pre-p23 five-shader set (no dg_scene3d pair) must be rejected.
REQUIRED_SHADERS = {
    "clear.frag.sb": GNM_SHADER_PIXEL,
    "dg_2d.vert.sb": GNM_SHADER_VERTEX,
    "dg_2d.frag.sb": GNM_SHADER_PIXEL,
    "tri_static.vert.sb": GNM_SHADER_VERTEX,
    "tri_static.frag.sb": GNM_SHADER_PIXEL,
    "dg_scene3d.vert.sb": GNM_SHADER_VERTEX,
    "dg_scene3d.frag.sb": GNM_SHADER_PIXEL,
}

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
    pssl_type = data[12]
    pssl_codesize = read_u32(data, 16)
    if vermajor != 0 or verminor != 4:
        raise ValidationError(
            f"{path.name}: PSSL version {vermajor}.{verminor} != 0.4"
        )
    expected_pssl_type = PSSL_TYPE_BY_GNM_STAGE.get(expected_type)
    if expected_pssl_type is not None and pssl_type != expected_pssl_type:
        raise ValidationError(
            f"{path.name}: PSSL shader type {pssl_type} != expected "
            f"{expected_pssl_type} for GNM stage {expected_type}"
        )
    if data[13] != 1:
        raise ValidationError(f"{path.name}: PSSL code type {data[13]} != 1 (ISA)")
    expected_pssl_codesize = size - PSSL_HEADER_SIZE - PSSL_PARAM_INFO_SIZE
    if pssl_codesize != expected_pssl_codesize:
        raise ValidationError(
            f"{path.name}: PSSL codesize {pssl_codesize} != expected "
            f"{expected_pssl_codesize} (file {size} - PSSL header - param block)"
        )
    # opengnm-psbc zero-initializes stageinfo/system attributes; VS and PS
    # shaders carry no compute/geometry/tess system attributes.
    if expected_type in (GNM_SHADER_VERTEX, GNM_SHADER_PIXEL):
        attr_bytes = data[20:PSSL_HEADER_SIZE]
        if any(attr_bytes):
            raise ValidationError(
                f"{path.name}: PSSL stage/system attributes must be zero for "
                f"stage {expected_type} (bytes 0x14..0x23: {attr_bytes.hex()})"
            )

    gnm_off = PSSL_HEADER_SIZE
    magic = read_u32(data, gnm_off)
    if magic != GNM_SHADER_FILE_HEADER_ID:
        raise ValidationError(
            f"{path.name}: GNM magic 0x{magic:08x} != 0x{GNM_SHADER_FILE_HEADER_ID:08x}"
        )
    gnm_ver_major = read_u16(data, gnm_off + 4)
    gnm_ver_minor = read_u16(data, gnm_off + 6)
    if (
        gnm_ver_major != GNM_FILE_HEADER_VERSION_MAJOR
        or gnm_ver_minor != GNM_FILE_HEADER_VERSION_MINOR
    ):
        raise ValidationError(
            f"{path.name}: GNM shader file header version "
            f"{gnm_ver_major}.{gnm_ver_minor} != "
            f"{GNM_FILE_HEADER_VERSION_MAJOR}.{GNM_FILE_HEADER_VERSION_MINOR}"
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
    if data[gnm_off + 10] != 0 or read_u32(data, gnm_off + 12) != 0:
        raise ValidationError(
            f"{path.name}: GNM shader file header auxdata/unused fields are non-zero"
        )

    # Locate the GnmShaderBinaryInfo ("OrbShdr" signature) at its fixed
    # position immediately before the trailing PsslBinaryParamInfo block.
    orbshdr_off = data.find(GNM_SHADER_BINARY_INFO_MAGIC)
    if orbshdr_off < 0:
        raise ValidationError(f"{path.name}: 'OrbShdr' binary info signature not found")
    if orbshdr_off < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE:
        raise ValidationError(f"{path.name}: 'OrbShdr' overlaps shader headers")
    expected_orbshdr_off = size - GNM_BINARY_INFO_SIZE - PSSL_PARAM_INFO_SIZE
    if orbshdr_off != expected_orbshdr_off:
        raise ValidationError(
            f"{path.name}: 'OrbShdr' at 0x{orbshdr_off:x}, expected "
            f"0x{expected_orbshdr_off:x} before trailing param block"
        )

    if data[orbshdr_off + 7] != GNM_BINARY_INFO_VERSION:
        raise ValidationError(
            f"{path.name}: OrbShdr version {data[orbshdr_off + 7]} != "
            f"{GNM_BINARY_INFO_VERSION}"
        )
    length_field = read_u32(data, orbshdr_off + 8)
    if not (length_field & 0x1):
        raise ValidationError(f"{path.name}: OrbShdr ispsslcg flag is not set")
    binary_type = (length_field >> 2) & 0xF
    expected_binary_type = BINARY_TYPE_BY_GNM_STAGE.get(expected_type)
    if expected_binary_type is not None and binary_type != expected_binary_type:
        raise ValidationError(
            f"{path.name}: OrbShdr binary type {binary_type} != expected "
            f"{expected_binary_type} for GNM stage {expected_type}"
        )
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
    if num_slots > 0:
        if chunk_off == 0:
            raise ValidationError(
                f"{path.name}: numinputusageslots={num_slots} but chunk offset is 0"
            )
        slot_off = orbshdr_off - chunk_off * 4
        if slot_off < PSSL_HEADER_SIZE + GNM_FILE_HEADER_SIZE:
            raise ValidationError(
                f"{path.name}: input usage slots precede shader headers"
            )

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
        help="Only validate .sb files present (do not require the 7 renderer shaders)",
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
    # Reject stale/unexpected .sb files (for example an old build's shader
    # left in a reused directory): the build stages every *.sb and the
    # manifest records every validated file, so an extra blob would otherwise
    # ship silently.
    unexpected = sorted(names - set(REQUIRED_SHADERS))
    if unexpected:
        print(
            "validate_sb: unexpected shader(s) not in the canonical "
            "seven-shader set: " + ", ".join(unexpected),
            file=sys.stderr,
        )
        return 1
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
        # The declared build pin for the canonical seven-shader manifest is
        # sha256 8cfd506e... (3,059 bytes), which is the CRLF encoding written
        # by the Windows build host (Path.write_text translated "\n" on
        # Windows only; Linux CI produced a different LF hash 456d857f...).
        # Emit CRLF bytes explicitly so every host reproduces the pinned hash.
        manifest_text = (
            json.dumps(
                {
                    "schema": 1,
                    "target": args.target,
                    "gnm_target_mode": expected_target,
                    "shaders": entries,
                },
                indent=2,
            )
            + "\n"
        )
        manifest_path.write_bytes(manifest_text.replace("\n", "\r\n").encode("utf-8"))
        print(f"validate_sb: wrote manifest {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
