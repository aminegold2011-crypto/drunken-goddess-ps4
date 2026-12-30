#!/usr/bin/env python3
"""Validate the converted PS4 texture corpus and build GNM upload plans (task p62).

This tool is the host-side texture ingress gate for the faithful PS4 port:

  * consumes the committed bundle metadata (``analysis/bundle/manifest.json``)
    and the converted texture metadata it carries for every ``type=texture``
    entry;
  * validates every entry against the pinned OpenGNM (``4b295ca``) + the five
    documented block-compressed geometry fixes: tight mip-chain size,
    dimensions, mip counts, sRGB flag, pitch metadata, GNM data-format mapping,
    descriptor dwords, per-mip tilemode/geometry/alignment/offsets and total
    byte size for both production tiling hints (``GNM_TM_THIN_1D_THIN=13`` and
    ``GNM_TM_THIN_2D_THIN=14``);
  * cross-checks the pure-Python geometry planner field-by-field against golden
    vectors generated from the native patched OpenGNM probe
    (``tools/ps4/texture_upload_golden.json``);
  * optionally streams every real payload from the release ``.dgpack`` files,
    decompresses ``codec=zlib`` entries (all 77 RGBA8 flipbook pages), and
    verifies ``raw_size`` and SHA-256 against the manifest (the manifest hash is
    over the decompressed/raw payload);
  * can stage a real payload into a GNM-ready tiled upload buffer, write the
    32-byte ``GnmTexture`` descriptor and plan, and verify a tile -> detile
    round-trip byte-exact using the native OpenGNM probe DLL.

Nothing here ships game payloads or OpenGNM binaries.  The Python geometry
planner is an independent reimplementation of the published OpenGNM surface
rules; it is intended to be reusable by the PS4 runtime host tests.  Console
hardware execution remains PENDING (see ``docs/ps4/textures_upload_validation.md``).

Usage (from the repository root):

  python tools/ps4/texture_upload_validate.py
      # metadata + golden-vector validation for all 1,178 texture entries

  python tools/ps4/texture_upload_validate.py \
      --bundle-dir C:\\dgps4-cache\\bundle-uniform720-v1 --verify-payloads \
      --json-out build/texture_upload_report.json
      # additionally verify every payload in textures.dgpack / ui.dgpack

  python tools/ps4/texture_upload_validate.py --plan \
      textures/ui/common/texture/help_icon --tilemode both
      # print the GNM upload plan (descriptor hex, mip geometry, sizes)

  python tools/ps4/texture_upload_validate.py --stage \
      textures/ui/common/texture/help_icon \
      --bundle-dir C:\\dgps4-cache\\bundle-uniform720-v1 \
      --native-dll C:\\path\\to\\gnm_texture_probe.dll \
      --out-dir build/staged --tilemode both
      # write tiled upload buffer + descriptor + plan and verify round-trip

Standard library only for metadata/plan validation; ctypes is used only when
the native probe DLL is explicitly requested.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import struct
import sys
import time
import zlib
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = REPO_ROOT / "analysis" / "bundle" / "manifest.json"
DEFAULT_GOLDEN = Path(__file__).resolve().parent / "texture_upload_golden.json"
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "textures" / "texture_fragment.json"

OPEN_GNM_PIN = "4b295ca54c82c83acf308d1c646a2dfa9ae57350"
OPEN_GNM_PATCHES = [
    "uncomment block-compressed expansion (BCn 4/8 bpp -> 64/128 bits per block) in sceGpaComputeSurfaceInfo",
    "restore out->pitch *= expandX in ElemLib::RestoreSurfaceInfo after block-compressed expansion",
    "propagate expanded tpcopy.bitsperfrag + tpcopy.isblockcompressed=0 into the tpcopy used by surface subfunctions",
    "use surfinfo.tileinfo / surfinfo.tilemode in sceGpaInitSurfaceContext instead of recomputing with unexpanded bpp",
    "set pOut->tileinfo.arraymode = expTileMode in ComputeSurfaceInfoMicroTiled so downgraded mip tile info and tp.tilemode agree",
]

# ---------------------------------------------------------------------------
# GNM constants / enums (pinned OpenGNM headers: include/gnm_types.h,
# include/gnm_dataformat.h, include/pm4/gpuaddr_types.h)
# ---------------------------------------------------------------------------

ARRAY_LINEAR_GENERAL = 0x0
ARRAY_LINEAR_ALIGNED = 0x1
ARRAY_1D_TILED_THIN1 = 0x2
ARRAY_2D_TILED_THIN1 = 0x4
ARRAY_3D_TILED_THIN1 = 0xC
ARRAY_PRT_TILED_THIN1 = 0x5
ARRAY_PRT_2D_TILED_THIN1 = 0x6
ARRAY_PRT_3D_TILED_THIN1 = 0xB

TM_DISPLAY_LINEAR_GENERAL = 0x1F
TM_THIN_1D_THIN = 0xD
TM_THIN_2D_THIN = 0xE

TILEMODE_NAMES = {
    "thin1d": TM_THIN_1D_THIN,
    "thin2d": TM_THIN_2D_THIN,
}
TILEMODE_LABELS = {v: k for k, v in TILEMODE_NAMES.items()}

PIPE_P2 = 0x0
PIPE_P8_32x32_8x16 = 0xA
PIPE_P8_32x32_16x16 = 0xC
PIPE_P16_32x32_8x16 = 0x10

GNM_CHAN_CONSTANT0 = 0x0
GNM_CHAN_CONSTANT1 = 0x1
GNM_CHAN_X = 0x4
GNM_CHAN_Y = 0x5
GNM_CHAN_Z = 0x6
GNM_CHAN_W = 0x7

GNM_IMG_NUM_FORMAT_UNORM = 0x0
GNM_IMG_NUM_FORMAT_SRGB = 0x9

SURF_8 = 0x01
SURF_8_8_8_8 = 0x0A
SURF_BC1 = 0x23
SURF_BC2 = 0x24
SURF_BC3 = 0x25
SURF_BC4 = 0x26
SURF_BC5 = 0x27
SURF_BC6 = 0x28
SURF_BC7 = 0x29

TEX_2D = 0x9
GNM_TEX_PERFMOD_MAX = 7
GNM_GPU_BASE = 0
PROBE_BASE_ADDRESS = 0x10000000
POSTED_DESCRIPTOR_SIZE = 32

# GnmTexture 32-bit word limits (include/gnm_texture.h)
MAX_TEX_DIMENSION = 16384       # width/height fields are 14 bits (value-1)
MAX_TEX_PITCH = 16384           # pitch field is 14 bits (value-1)
MAX_TEX_MIPS = 16               # baselevel/lastlevel are 4 bits


class ValidationError(Exception):
    """Raised when manifest metadata, a plan, or a payload fails validation."""


# ---------------------------------------------------------------------------
# Format table: converted bundle pixel_format -> GNM data format + layout.
#
# Each entry:
#   surfacefmt/chantype/channels  -> GnmDataFormat.asuint
#   bits_per_element              -> sceGnmDfGetTotalBitsPerElement
#   texels_per_element            -> sceGnmDfGetTexelsPerElement (16 for BCn)
#   block                         -> 4 for BCn, 1 for linear formats
#   bytes_per_element             -> tight bytes per block/texel element
#   srgb_supported                -> whether bundle carries srgb=false variants
#   shipped                       -> present in bundle-uniform720-v1 manifest
# ---------------------------------------------------------------------------


def _fmt(surfacefmt, srgb_chantype, unorm_chantype, channels, bits_per_element,
         texels_per_element, shipped, note):
    return {
        "surfacefmt": surfacefmt,
        "srgb_chantype": srgb_chantype,
        "unorm_chantype": unorm_chantype,
        "channels": tuple(channels),
        "bits_per_element": bits_per_element,
        "texels_per_element": texels_per_element,
        "bits_per_texel": bits_per_element // texels_per_element,
        "bytes_per_element": bits_per_element // 8,
        "block": 4 if texels_per_element > 1 else 1,
        "shipped": shipped,
        "note": note,
    }


FORMAT_TABLE: Dict[str, Dict[str, Any]] = {
    "bc1": _fmt(
        SURF_BC1, GNM_IMG_NUM_FORMAT_SRGB, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W),
        64, 16, True,
        "GNM_FMT_BC1_SRGB 0x00fac923 / GNM_FMT_BC1_UNORM 0x00fac023"),
    "bc3": _fmt(
        SURF_BC3, GNM_IMG_NUM_FORMAT_SRGB, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W),
        128, 16, True,
        "no predefined GNM_FMT_BC3_SRGB macro; GNM_DATA_FORMAT_INIT(BC3,SRGB,X,Y,Z,W)"),
    "bc4": _fmt(
        SURF_BC4, GNM_IMG_NUM_FORMAT_UNORM, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_X, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT1),
        64, 16, False,
        "helper-only single-channel BCn; construct with GNM_DATA_FORMAT_INIT(BC4,UNORM,X,C0,C0,C1); no shipped payload"),
    "bc5": _fmt(
        SURF_BC5, GNM_IMG_NUM_FORMAT_UNORM, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT1),
        128, 16, True,
        "no predefined GNM_FMT_BC5 macro; GNM_DATA_FORMAT_INIT(BC5,UNORM,X,Y,C0,C1)"),
    "bc7": _fmt(
        SURF_BC7, GNM_IMG_NUM_FORMAT_SRGB, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W),
        128, 16, True,
        "GNM_FMT_BC7_SRGB 0x00fac929 / GNM_FMT_BC7_UNORM 0x00fac029"),
    "rgba8": _fmt(
        SURF_8_8_8_8, GNM_IMG_NUM_FORMAT_SRGB, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_X, GNM_CHAN_Y, GNM_CHAN_Z, GNM_CHAN_W),
        32, 1, True,
        "GNM_FMT_R8G8B8A8_SRGB / UNORM; all shipped entries are codec=zlib"),
    "bgra8": _fmt(
        SURF_8_8_8_8, GNM_IMG_NUM_FORMAT_SRGB, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_Z, GNM_CHAN_Y, GNM_CHAN_X, GNM_CHAN_W),
        32, 1, True,
        "GNM_FMT_B8G8R8A8_SRGB 0x00f2e90a / UNORM 0x00f2e00a (channel swizzle Z,Y,X,W)"),
    "r8": _fmt(
        SURF_8, GNM_IMG_NUM_FORMAT_UNORM, GNM_IMG_NUM_FORMAT_UNORM,
        (GNM_CHAN_X, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT0, GNM_CHAN_CONSTANT1),
        8, 1, True,
        "GNM_FMT_R8_UNORM (X,CONST0,CONST0,CONST1)"),
}

# Explicitly unsupported / unimplemented format and codec paths.  These are
# reported in the validation summary instead of being silently skipped.
UNSUPPORTED_PATHS = [
    {
        "id": "bc2",
        "kind": "pixel_format",
        "status": "unsupported-not-shipped",
        "evidence": "0 of 1,178 bundle texture entries use bc2; x01 converter emits only bc1/bc3/bc4/bc5/bc7/r8/bgra8/rgba8; pinned OpenGNM has no GNM_FMT_BC2_* macro",
        "plan": "Reject explicitly. If a future bundle ships BC2, add GNM_DATA_FORMAT_INIT(BC2=0x24, ..., X,Y,Z,W) mapping + golden vectors, and decode/convert path; do not silently treat as BC3.",
    },
    {
        "id": "bc6h",
        "kind": "pixel_format",
        "status": "unsupported-not-shipped",
        "evidence": "0 of 1,178 entries use bc6/bc6h; pinned gnm_dataformat.h defines BC6 surface format 0x28 but no GNM_FMT_BC6_* macro and no x01 converter path",
        "plan": "Reject explicitly. Add format mapping + native golden vectors + sRGB/UNORM decision when a converted payload exists.",
    },
    {
        "id": "bc4",
        "kind": "pixel_format",
        "status": "helper-only-no-shipped-payload",
        "evidence": "0 of 1,178 manifest entries and 0 of 1,101 texture_fragment.json entries use bc4; GNM_DATA_FORMAT_INIT(BC4=0x26,UNORM,X,C0,C0,C1) validates in the native probe (bc4 37x21 THIN_1D=1024B, THIN_2D=65536B) but there is no converted corpus payload/size distribution to gate",
        "plan": "Wire as a shipped format only when a converted bundle actually contains bc4 entries; then enable the corpus golden shapes and add bc4 to the x01 converter output gate. Keep helper-only tests now.",
    },
    {
        "id": "rgba8-codec-none",
        "kind": "codec",
        "status": "not-shipped",
        "evidence": "0 of 77 rgba8 entries use codec=none (all 77 are zlib, 78,346,199 B stored -> 1,495,966,620 B raw); validator accepts codec=none generically, but no shipped RGBA8-uncompressed metadata can be validated",
        "plan": "No action for v1 corpus; if bundle v2 adds uncompressed rgba8, payload validation already handles it and a golden shape will be required.",
    },
    {
        "id": "unknown-codec",
        "kind": "codec",
        "status": "unsupported",
        "evidence": "only codec=none (1,101) and codec=zlib (77) appear in the manifest",
        "plan": "Reject unknown codec with a clear error; add a verified decoder + raw_size/hash rule before accepting a new codec.",
    },
    {
        "id": "non-2d-msaa",
        "kind": "texture_type",
        "status": "out-of-scope",
        "evidence": "all 1,178 converted entries are 2D single-sample textures (mip_count 1..12, no arrays/cubemaps/3D/MSAA metadata in the manifest)",
        "plan": "Tiled planner rejects non-2D / MSAA inputs explicitly; extend only with OpenGNM golden vectors and manifest metadata fields.",
    },
    {
        "id": "tilemode-other",
        "kind": "tilemode",
        "status": "unsupported",
        "evidence": "planner covers production THIN_1D_THIN (0xd) and THIN_2D_THIN (0xe) plans; p60 display-linear (0x1f) is a spike reference path and is documented, not a production upload plan",
        "plan": "Reject other tilemodes; add golden vectors from patched OpenGNM before enabling another tilemode.",
    },
]


# ---------------------------------------------------------------------------
# Small integer helpers
# ---------------------------------------------------------------------------


def align_up(x: int, a: int) -> int:
    return (x + a - 1) & ~(a - 1)


def next_pow2(x: int) -> int:
    if x <= 1:
        return 1
    x -= 1
    for shift in (1, 2, 4, 8, 16):
        x |= x >> shift
    return x + 1


def ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def mk_asuint(surfacefmt: int, chantype: int, chanx: int, chany: int,
              chanz: int, chanw: int) -> int:
    return ((surfacefmt & 0xFF)
            | ((chantype & 0xF) << 8)
            | ((chanx & 0x7) << 12)
            | ((chany & 0x7) << 15)
            | ((chanz & 0x7) << 18)
            | ((chanw & 0x7) << 21))


def format_info(name: str, srgb: bool) -> Dict[str, Any]:
    if name not in FORMAT_TABLE:
        raise ValidationError(
            "unsupported pixel_format %r (supported shipped formats: %s; "
            "see unsupported matrix in summary/docs)"
            % (name, ", ".join(sorted(k for k, v in FORMAT_TABLE.items() if v["shipped"]))))
    spec = FORMAT_TABLE[name]
    if srgb and spec["srgb_chantype"] == spec["unorm_chantype"] == GNM_IMG_NUM_FORMAT_UNORM:
        # BC4/BC5/R8 are UNORM-only; sRGB flag would be dropped silently, so reject.
        raise ValidationError("pixel_format %s has no sRGB GNM data format (srgb=true requested)" % name)
    chantype = spec["srgb_chantype"] if srgb else spec["unorm_chantype"]
    x, y, z, w = spec["channels"]
    return {
        "name": name,
        "srgb": bool(srgb),
        "asuint": mk_asuint(spec["surfacefmt"], chantype, x, y, z, w),
        "surfacefmt": spec["surfacefmt"],
        "chantype": chantype,
        "chanx": x, "chany": y, "chanz": z, "chanw": w,
        "bits_per_element": spec["bits_per_element"],
        "texels_per_element": spec["texels_per_element"],
        "bitsperfrag": spec["bits_per_texel"],
        "bytesperelem": spec["bytes_per_element"],
        "blockw": spec["block"],
        "blockh": spec["block"],
        "is_block_compressed": spec["texels_per_element"] > 1,
        "channels_spec": list(spec["channels"]),
    }


def tight_mip_bytes(fmt_name: str, width: int, height: int) -> int:
    if fmt_name not in FORMAT_TABLE:
        raise ValidationError("unsupported pixel_format %r" % fmt_name)
    spec = FORMAT_TABLE[fmt_name]
    b = spec["block"]
    bw = ceil_div(width, b)
    bh = ceil_div(height, b)
    return bw * bh * spec["bytes_per_element"]


# ---------------------------------------------------------------------------
# OpenGNM tilemode tables (gpuaddr/tilemodes.c)
# ---------------------------------------------------------------------------


def array_mode(tm: int) -> int:
    """OpenGNM ``sceGpaGetArrayMode`` table (see gpuaddr/tilemodes.c)."""
    if tm in (0, 1, 2, 3, 4, 5):  # depth modes -> macro 2D/1D tiled array modes
        return {0: 4, 1: 4, 2: 4, 3: 4, 4: 4, 5: 2}[tm]
    if tm in (0x8, 0x9, 0xD):
        return ARRAY_1D_TILED_THIN1
    if tm in (0xA, 0xE):
        return ARRAY_2D_TILED_THIN1
    if tm in (0xB, 0x10):
        return ARRAY_PRT_TILED_THIN1
    if tm in (0xC, 0x11, 0x6, 0x7):
        return ARRAY_PRT_2D_TILED_THIN1
    if tm in (0xF, 0x12):
        return ARRAY_3D_TILED_THIN1
    if tm == 0x13:
        return 3
    if tm == 0x14:
        return 7
    if tm == 0x15:
        return 0xD
    if tm == 0x16:
        return 9
    if tm == 0x17:
        return 0xA
    if tm == 0x18:
        return 0xF
    if tm == 0x19:
        return 8
    if tm == 0x1A:
        return 0xE
    if tm == 0x1F:
        return ARRAY_LINEAR_GENERAL
    raise ValidationError("unsupported tilemode %#x (production plans: THIN_1D_THIN 0xd, THIN_2D_THIN 0xe)" % tm)


def pipe_config(tm: int) -> int:
    if tm in (TM_THIN_1D_THIN, TM_THIN_2D_THIN):
        return PIPE_P8_32x32_16x16
    if tm == TM_DISPLAY_LINEAR_GENERAL:
        return PIPE_P2
    raise ValidationError("unsupported tilemode %#x" % tm)


def pipe_count(pc: int) -> int:
    counts = {
        PIPE_P2: 2,
        PIPE_P8_32x32_8x16: 8,
        PIPE_P8_32x32_16x16: 8,
        PIPE_P16_32x32_8x16: 16,
    }
    if pc not in counts:
        raise ValidationError("unsupported pipe config %#x" % pc)
    return counts[pc]


def micro_tile_thickness(am: int) -> int:
    if am in (0, 1, 2, 4, 5, 6, 0xB, 0xC):
        return 1
    if am in (3, 7, 9, 0xA, 0xD, 0xF):
        return 4
    if am in (8, 0xE):
        return 8
    raise ValidationError("unsupported array mode %#x" % am)


def is_macro(am: int) -> bool:
    return am in (4, 5, 6, 7, 8, 9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF)


def gpa_get_tile_split(tm: int) -> int:
    # 13/14 -> GNM_SURF_TILE_SPLIT_64B (0)
    if tm in (TM_THIN_1D_THIN, TM_THIN_2D_THIN, TM_DISPLAY_LINEAR_GENERAL):
        return 0
    raise ValidationError("unsupported tilemode %#x" % tm)


def gpa_get_sample_split(tm: int) -> int:
    # GnmSampleSplit enum: 0 = SPLIT_1, 1 = SPLIT_2
    if tm == TM_THIN_1D_THIN:
        return 0
    if tm == TM_THIN_2D_THIN:
        return 1
    if tm == TM_DISPLAY_LINEAR_GENERAL:
        return 0
    raise ValidationError("unsupported tilemode %#x" % tm)


# GNM_MACROTILEMODE_* -> (banks enum, bankheight enum, macroaspect enum)
# bankwidth is always 0 for the GNM_GPU_BASE macro table in tilemodes.c.
MACRO_TABLE_BASE = {
    0x0: (3, 2, 2),  # 1x4_16
    0x1: (3, 1, 1),  # 1x2_16
    0x2: (3, 0, 1),  # 1x1_16
    0x3: (3, 0, 1),  # 1x1_16_DUP
    0x4: (2, 0, 0),  # 1x1_8
    0x5: (1, 0, 0),  # 1x1_4
    0x6: (0, 0, 0),  # 1x1_2
    0x7: (0, 0, 0),  # 1x1_2_DUP
    0x8: (3, 3, 2),  # 1x8_16
    0x9: (3, 2, 2),  # 1x4_16_DUP
    0xA: (3, 1, 1),  # 1x2_16_DUP
    0xB: (3, 0, 1),  # 1x1_16_DUP2
    0xC: (2, 0, 0),  # 1x1_8_DUP
    0xD: (1, 0, 0),  # 1x1_4_DUP
    0xE: (0, 0, 0),  # 1x1_2_DUP2
    0xF: (0, 0, 0),  # 1x1_2_DUP3
}


def calc_surface_macrotile_mode(tm: int, bpp: int, numfrags: int) -> Optional[int]:
    am = array_mode(tm)
    if not is_macro(am):
        return None
    thickness = micro_tile_thickness(am)
    tilebytes1x = (bpp * 64 * thickness) // 8
    samplesplit = 1 << gpa_get_sample_split(tm)
    colortilesplit = max(256, samplesplit * tilebytes1x)
    tilesplic = min(1024, colortilesplit)
    tilebytes = min(tilesplic, numfrags * tilebytes1x)
    return (tilebytes // 64).bit_length() - 1


def gpa_get_tile_info(tm: int, bpp: int, numfrags: int, gpumode: int = GNM_GPU_BASE) -> Dict[str, int]:
    am = array_mode(tm)
    banks = 0
    bankw = 0
    bankh = 0
    aspect = 0
    if is_macro(am):
        mtm = calc_surface_macrotile_mode(tm, bpp, numfrags)
        banks, bankh, aspect = MACRO_TABLE_BASE[mtm]
        bankw = 0
    return {
        "arraymode": am,
        "banks": banks,
        "bankwidth": bankw,
        "bankheight": bankh,
        "macroaspectratio": aspect,
        "tilesplit": gpa_get_tile_split(tm),
        "pipeconfig": pipe_config(tm),
    }


def gpa_adjust_tile_mode(old_tm: int, new_array_mode: int) -> int:
    old_array = array_mode(old_tm)
    if new_array_mode == old_array:
        return old_tm
    if old_tm in (TM_THIN_1D_THIN, TM_THIN_2D_THIN):
        mapping = {
            ARRAY_3D_TILED_THIN1: 0xF,
            ARRAY_2D_TILED_THIN1: TM_THIN_2D_THIN,
            ARRAY_1D_TILED_THIN1: TM_THIN_1D_THIN,
        }
        if new_array_mode in mapping:
            return mapping[new_array_mode]
    raise ValidationError("cannot adjust tilemode %#x to array mode %#x" % (old_tm, new_array_mode))


def get_tile_split_bytes(split: int, bpp: int, thickness: int) -> int:
    tile_bytes_1x = ceil_div(bpp * 64 * thickness, 8)
    sample_split = 64 << split
    return max(256, sample_split * tile_bytes_1x)


# ---------------------------------------------------------------------------
# Surface geometry (patched OpenGNM gpuaddr/surface.c + tiler.c)
# ---------------------------------------------------------------------------


def compute_surface_alignments_macro(tm: int, bpp: int, miplevel: int,
                                     num_samples: int, tileinfo: Dict[str, int]
                                     ) -> Tuple[int, int, int]:
    pipes = pipe_count(tileinfo["pipeconfig"])
    thickness = micro_tile_thickness(array_mode(tm))
    banks = 2 << tileinfo["banks"]
    bank_width = 1 << tileinfo["bankwidth"]
    bank_height = 1 << tileinfo["bankheight"]
    macro_aspect = 1 << tileinfo["macroaspectratio"]
    tile_split_bytes = get_tile_split_bytes(tileinfo["tilesplit"], bpp, thickness)
    tile_size = min(tile_split_bytes, (64 * thickness * bpp * num_samples) // 8)
    bank_height_align = max(1, 256 // (tile_size * bank_width))
    bank_height = align_up(bank_height, bank_height_align)
    if num_samples == 1:
        macro_aspect_align = max(1, 256 // (tile_size * pipes * bank_width))
        macro_aspect = align_up(macro_aspect, macro_aspect_align)
    # HwlReduceBankWidthHeight reducing path is not used by any of the nine
    # supported format/tilemode combinations on GNM_GPU_BASE (tile_size=128/256).
    if tile_size * bank_width * bank_height > 1024:
        raise ValidationError("HwlReduceBankWidthHeight reduction path not implemented")
    macro_w = 8 * bank_width * pipes * macro_aspect
    macro_h = 8 * bank_height * banks // macro_aspect
    basealign = pipes * bank_width * banks * bank_height * tile_size
    return macro_w, macro_h, basealign


def mip_level_tile_mode(base_tm: int, bpp: int, pitch: int, height: int,
                        num_slices: int, num_samples: int, pitch_align: int,
                        height_align: int, tileinfo: Dict[str, int]) -> int:
    exp = base_tm
    thickness = micro_tile_thickness(exp)
    bytes_per_tile = ceil_div(64 * thickness * next_pow2(bpp) * num_samples, 8)
    if num_slices < thickness:
        raise ValidationError("thick tile degrade not implemented")
    bank_width = 1 << tileinfo["bankwidth"]
    bank_height = 1 << tileinfo["bankheight"]
    macro_aspect = 1 << tileinfo["macroaspectratio"]
    tile_split_bytes = get_tile_split_bytes(tileinfo["tilesplit"], bpp, thickness)
    bytes_per_tile = min(bytes_per_tile, tile_split_bytes)
    threshold1 = bytes_per_tile * pipe_count(tileinfo["pipeconfig"]) * bank_width * macro_aspect
    threshold2 = bytes_per_tile * bank_width * bank_height
    interleave_size = 256
    if exp in (ARRAY_2D_TILED_THIN1, 0xC, 5, 6, 0xB):
        if (pitch < pitch_align or height < height_align
                or interleave_size > threshold1 or interleave_size > threshold2):
            exp = ARRAY_1D_TILED_THIN1
    else:
        raise ValidationError("thick/other macro array mode %#x not implemented" % exp)
    return exp


def _compute_surface_info_micro(tp: Dict[str, Any], pad_dims: int,
                                exp_tile_mode: int) -> Dict[str, Any]:
    bits = tp["bitsperfrag"]
    num_samples = tp["numfragsperpixel"]
    exp_pitch = tp["linearwidth"]
    exp_height = tp["linearheight"]
    exp_slices = tp["lineardepth"]
    thickness = micro_tile_thickness(exp_tile_mode)
    pitch_align = 8
    height_align = 8
    base_align = 256
    pd = 3 if pad_dims == 0 else pad_dims
    exp_pitch = align_up(exp_pitch, pitch_align)
    if pd > 1:
        exp_height = align_up(exp_height, height_align)
    slice_size = ceil_div(exp_pitch * exp_height * thickness * bits * num_samples, 8)
    out = {
        "pitch": exp_pitch,
        "height": exp_height,
        "depth": exp_slices,
        "surfacesize": slice_size * exp_slices,
        "basealign": base_align,
        "pitchalign": pitch_align,
        "heightalign": height_align,
        "depthalign": thickness,
        "tilemode": gpa_adjust_tile_mode(tp["tilemode"], exp_tile_mode),
        "tileinfo": dict(tp["tileinfo"]),
        "blockwidth": 0,
        "blockheight": 0,
    }
    out["tileinfo"]["arraymode"] = exp_tile_mode
    return out


def _compute_surface_info_macro(tp: Dict[str, Any], pad_dims: int,
                                exp_tile_mode: int) -> Dict[str, Any]:
    orig = exp_tile_mode
    bits = tp["bitsperfrag"]
    num_samples = tp["numfragsperpixel"]
    ti = dict(tp["tileinfo"])
    pitch_align, height_align, base_align = compute_surface_alignments_macro(
        exp_tile_mode, bits, tp["miplevel"], num_samples, ti)
    exp_pitch = tp["linearwidth"]
    exp_height = tp["linearheight"]
    exp_slices = tp["lineardepth"]
    thickness = micro_tile_thickness(exp_tile_mode)
    if tp["miplevel"] > 0:
        exp_tile_mode = mip_level_tile_mode(
            exp_tile_mode, bits, exp_pitch, exp_height, exp_slices,
            num_samples, pitch_align, height_align, ti)
        if not is_macro(exp_tile_mode):
            return _compute_surface_info_micro(tp, pad_dims, exp_tile_mode)
    if exp_tile_mode != orig:
        raise ValidationError("macro tilemode change not implemented")
    pd = 3 if pad_dims == 0 else pad_dims
    padded_pitch = align_up(exp_pitch, pitch_align)
    padded_height = align_up(exp_height, height_align) if pd > 1 else exp_height
    out = {
        "pitch": padded_pitch,
        "height": padded_height,
        "depth": exp_slices,
        "surfacesize": (padded_pitch * padded_height * next_pow2(bits) * num_samples) // 8 * exp_slices,
        "basealign": base_align,
        "pitchalign": pitch_align,
        "heightalign": height_align,
        "depthalign": thickness,
        "tilemode": gpa_adjust_tile_mode(tp["tilemode"], exp_tile_mode),
        "tileinfo": dict(ti),
        "blockwidth": pitch_align,
        "blockheight": height_align,
    }
    out["tileinfo"]["arraymode"] = exp_tile_mode
    return out


def compute_surface_info(params: Dict[str, Any]) -> Dict[str, Any]:
    """Patched OpenGNM ``sceGpaComputeSurfaceInfo`` geometry for 2D textures.

    Input keys: tilemode, linearwidth, linearheight, numfragsperpixel,
    basetiledpitch, miplevel, bitsperfrag, isblockcompressed, pow2pad.
    """
    tm = params["tilemode"]
    bits = params["bitsperfrag"]
    mip = params.get("miplevel", 0)
    lv = params["linearwidth"]
    lh = params["linearheight"]
    ld = params.get("lineardepth", 1)
    isbc = params.get("isblockcompressed", False)
    basetiledpitch = params.get("basetiledpitch", 0)
    pow2pad = params.get("pow2pad", False)
    mingpumode = params.get("mingpumode", GNM_GPU_BASE)
    numfrags = params.get("numfragsperpixel", 1)

    if numfrags != 1:
        raise ValidationError("single-sample 2D planning only (numfragsperpixel=%d)" % numfrags)
    if array_mode(tm) == ARRAY_LINEAR_GENERAL:
        raise ValidationError("display-linear (0x1f) is a p60 spike reference path, not a tiled upload plan")
    if ld != 1:
        raise ValidationError("only 2D textures (lineardepth=1) are supported")

    # ComputeMipLevel
    if isbc and mip == 0:
        lv = align_up(lv, 4)
        lh = align_up(lh, 4)
    if mip > 0 and basetiledpitch != 0:
        lv = max(1, basetiledpitch >> mip)

    base_pitch = basetiledpitch
    expand_x = 1
    expand_y = 1
    if isbc:
        if bits == 1:
            expand_x = 8
            bits = 8
            lv = ceil_div(lv, 8)
            base_pitch = ceil_div(base_pitch, 8)
        elif bits in (4, 8):
            expand_x = 4
            expand_y = 4
            bits *= 16
            lv = ceil_div(lv, 4)
            lh = ceil_div(lh, 4)
            base_pitch = ceil_div(base_pitch, 4)
        else:
            raise ValidationError("unsupported block-compressed bitsperfrag %d" % bits)

    if pow2pad:
        lv = next_pow2(lv)
        lh = next_pow2(lh)
        ld = next_pow2(ld)
    elif mip > 0:
        lv = next_pow2(lv)
        lh = next_pow2(lh)
        ld = next_pow2(ld)

    tp = {
        "tilemode": tm,
        "mingpumode": mingpumode,
        "linearwidth": lv,
        "linearheight": lh,
        "lineardepth": ld,
        "numfragsperpixel": numfrags,
        "basetiledpitch": base_pitch,
        "miplevel": mip,
        "arrayslice": 0,
        "surfaceflags": {"pow2pad": pow2pad, "cube": False, "volume": False},
        "bitsperfrag": bits,
        "isblockcompressed": False,
    }
    am = array_mode(tm)
    ti = gpa_get_tile_info(tm, bits, numfrags, mingpumode)
    ti["arraymode"] = am
    tp["tileinfo"] = ti
    if am == ARRAY_1D_TILED_THIN1:
        out = _compute_surface_info_micro(tp, 0, am)
    elif is_macro(am):
        out = _compute_surface_info_macro(tp, 0, am)
    else:
        raise ValidationError("unsupported array mode %#x" % am)

    # ElemLib::RestoreSurfaceInfo (with patch hunk 2 restoring pitch)
    out["pitch"] *= expand_x
    out["height"] *= expand_y
    out["pitchalign"] *= expand_x
    out["heightalign"] *= expand_y
    if pow2pad:
        out["pitch"] = next_pow2(out["pitch"])
        out["height"] = next_pow2(out["height"])
        out["depth"] = next_pow2(out["depth"])
    return out


PROBE_MIP_FIELDS = [
    "ok", "err", "tilemode", "sitilemode", "pitch", "height", "depth", "surfacesize",
    "basealign", "pitchalign", "heightalign", "blockwidth", "blockheight",
    "arraymode", "banks", "bankwidth", "bankheight", "macroaspect", "tilesplit",
    "pipecfg", "swizzle", "offset", "size_off",
]
PROBE_TEX_FIELDS = [
    "ok", "err_rc", "calc_rc", "format_asuint", "surfacefmt", "chantype", "chanx",
    "chany", "chanz", "chanw", "bitsperfrag", "bytesperelem", "blockw", "blockh",
    "width", "height", "depth", "mips", "numslices", "numfrags", "tilingindex",
    "pitch", "pow2pad", "type", "baselevel", "lastlevel", "size", "align",
]


def plan_texture(fmt_name: str, srgb: bool, width: int, height: int, mips: int,
                 tilemode: int, pitch_in: int = 0, numfragments: int = 0,
                 base_address: int = PROBE_BASE_ADDRESS,
                 min_gpu_mode: int = GNM_GPU_BASE) -> Dict[str, Any]:
    """Build the GNM upload plan for one 2D texture.

    Sequence mirrors the native probe exactly:
      sceGnmCreateTexture (mip0 surface info -> pitch/tilingindex/descriptor)
      -> sceGnmTexSetBaseAddress(base_address)
      -> sceGnmTexCalcByteSize (sums pow2-padded per-mip surface sizes)
      -> per-mip sceGpaTpInit + sceGpaComputeSurfaceInfo (reported geometry)
      -> per-mip sceGpaComputeSurfaceSizeOffset.
    """
    if width < 1 or height < 1:
        raise ValidationError("invalid texture dimensions %dx%d" % (width, height))
    if mips < 1:
        raise ValidationError("mip_count must be >= 1")
    if width > MAX_TEX_DIMENSION or height > MAX_TEX_DIMENSION:
        raise ValidationError(
            "texture %dx%d exceeds GNM descriptor 14-bit dimension limit %d"
            % (width, height, MAX_TEX_DIMENSION))
    if mips > MAX_TEX_MIPS:
        raise ValidationError("mip_count %d exceeds 4-bit base/last level range %d" % (mips, MAX_TEX_MIPS))
    if int(numfragments) != 0:
        # The tiled production plan is defined for ci.numfragments=0; the p60
        # display-linear spike used 1 and the OpenGNM create/calc paths disagree
        # for tiled MSAA counts.  Keep this explicit rather than guessing.
        raise ValidationError(
            "tiled upload plan requires numfragments=0 (OpenGNM computes "
            "numfragsperpixel = 1 << ci.numfragments while sceGnmTexGetNumFragments() "
            "returns 1 for non-MSAA 2D); got %r" % numfragments)
    if tilemode not in (TM_THIN_1D_THIN, TM_THIN_2D_THIN):
        raise ValidationError("unsupported tilemode %#x" % tilemode)
    if base_address & 0xFF:
        raise ValidationError("GNM texture base address must be 256-byte aligned")
    fi = format_info(fmt_name, bool(srgb))
    bits_per_frag = fi["bitsperfrag"]
    isbc = fi["is_block_compressed"]

    create_params = {
        "tilemode": tilemode,
        "mingpumode": min_gpu_mode,
        "linearwidth": width,
        "linearheight": height,
        "lineardepth": 1,
        "numfragsperpixel": 1 << int(numfragments),
        "basetiledpitch": pitch_in,
        "miplevel": 0,
        "bitsperfrag": bits_per_frag,
        "isblockcompressed": isbc,
        "pow2pad": mips > 1,
    }
    base_si = compute_surface_info(create_params)
    tex_pow2pad = 1 if mips > 1 else 0
    tex_pitch = base_si["pitch"]
    tex_tiling = base_si["tilemode"]
    if tex_pitch > MAX_TEX_PITCH:
        raise ValidationError(
            "tiled pitch %d exceeds GNM descriptor 14-bit pitch limit %d"
            % (tex_pitch, MAX_TEX_PITCH))
    baselevel = 0
    lastlevel = mips - 1

    swizzle = 0  # GNM_GPU_BASE, surfindex 0: sceGpaComputeBaseSwizzle returns 0
    baseaddress = (base_address >> 8) & 0xFFFFFFFF
    d0 = baseaddress & 0xFFFFFFFF
    d1 = ((fi["surfacefmt"] & 0x3F) << 20) | ((fi["chantype"] & 0xF) << 26)
    d2 = (((width - 1) & 0x3FFF)
          | (((height - 1) & 0x3FFF) << 14)
          | ((GNM_TEX_PERFMOD_MAX & 7) << 28))
    d3 = ((fi["chanx"] & 7)
          | ((fi["chany"] & 7) << 3)
          | ((fi["chanz"] & 7) << 6)
          | ((fi["chanw"] & 7) << 9)
          | ((baselevel & 0xF) << 12)
          | ((lastlevel & 0xF) << 16)
          | ((tex_tiling & 0x1F) << 20)
          | ((tex_pow2pad & 1) << 25)
          | (1 << 26)          # mtype2 = 1 set by sceGnmCreateTexture
          | (0 << 27)          # atc
          | ((TEX_2D & 0xF) << 28))
    d4 = (((tex_pitch - 1) & 0x3FFF) << 13)  # depth field = 0 (2D)
    d5 = (1 & 0x1FFF) << 13                  # lastarray = 1 (2D, numslices=1)
    d6 = 0  # alttilemode=0 (GNM_GPU_BASE)
    d7 = 0
    desc = [d0, d1, d2, d3, d4, d5, d6, d7]

    # sceGnmTexBuildInfo uses numfrags = sceGnmTexGetNumFragments(tex) = 1 for
    # 2D; sceGnmTexCalcByteSize calls sceGpaTpInit once at mip 0 and then reuses
    # tp (base tilemode) for all mips.
    tp_info = {
        "tilemode": tex_tiling,
        "mingpumode": min_gpu_mode,
        "linearwidth": width,
        "linearheight": height,
        "lineardepth": 1,
        "numfragsperpixel": 1,
        "basetiledpitch": tex_pitch,
        "miplevel": 0,
        "bitsperfrag": bits_per_frag,
        "isblockcompressed": isbc,
        "pow2pad": bool(tex_pow2pad),
    }
    compute_surface_info(tp_info)

    total_size = 0
    total_align = 0
    tight_offset = 0
    offset = 0
    mip_out: List[Dict[str, int]] = []
    tight_mips: List[Dict[str, int]] = []
    for i in range(mips):
        mw = max(width >> i, 1)
        mh = max(height >> i, 1)
        tight_size = tight_mip_bytes(fmt_name, mw, mh)
        p = dict(tp_info)
        p["linearwidth"] = mw
        p["linearheight"] = mh
        p["lineardepth"] = 1
        p["basetiledpitch"] = tex_pitch
        p["miplevel"] = i
        si1 = compute_surface_info(p)          # CalcByteSize / TpInit compute
        total_size += si1["surfacesize"]
        total_align = max(total_align, si1["basealign"])
        # Native probe sequence: sceGpaTpInit adjusts tp.tilemode from the mip's
        # surface info, then sceGpaComputeSurfaceInfo runs again with the
        # adjusted tilemode (so micro-tiled mips report micro tileinfo banks=0).
        tpi_tile = gpa_adjust_tile_mode(tex_tiling, si1["tileinfo"]["arraymode"])
        p2 = dict(p)
        p2["tilemode"] = tpi_tile
        si = compute_surface_info(p2)
        mi = {
            "ok": 1,
            "err": 0,
            "tilemode": tpi_tile,
            "sitilemode": si["tilemode"],
            "pitch": si["pitch"],
            "height": si["height"],
            "depth": si["depth"],
            "surfacesize": si["surfacesize"],
            "basealign": si["basealign"],
            "pitchalign": si["pitchalign"],
            "heightalign": si["heightalign"],
            "blockwidth": si["blockwidth"],
            "blockheight": si["blockheight"],
            "arraymode": si["tileinfo"]["arraymode"],
            "banks": si["tileinfo"]["banks"],
            "bankwidth": si["tileinfo"]["bankwidth"],
            "bankheight": si["tileinfo"]["bankheight"],
            "macroaspect": si["tileinfo"]["macroaspectratio"],
            "tilesplit": si["tileinfo"]["tilesplit"],
            "pipecfg": si["tileinfo"]["pipeconfig"],
            "swizzle": swizzle,
            "offset": offset,
            "size_off": si["surfacesize"],
        }
        offset += si["surfacesize"]
        mip_out.append(mi)
        tight_mips.append({
            "level": i,
            "width": mw,
            "height": mh,
            "tight_offset": tight_offset,
            "tight_size": tight_size,
        })
        tight_offset += tight_size
        if mw == 1 and mh == 1:
            break

    return {
        "ok": 1,
        "err_rc": 0,
        "calc_rc": 0,
        "format_asuint": fi["asuint"],
        "surfacefmt": fi["surfacefmt"],
        "chantype": fi["chantype"],
        "chanx": fi["chanx"],
        "chany": fi["chany"],
        "chanz": fi["chanz"],
        "chanw": fi["chanw"],
        "bitsperfrag": bits_per_frag,
        "bytesperelem": fi["bytesperelem"],
        "blockw": fi["blockw"],
        "blockh": fi["blockh"],
        "width": width,
        "height": height,
        "depth": 1,
        "mips": mips,
        "numslices": 1,
        "numfrags": 1,
        "tilingindex": tex_tiling,
        "pitch": tex_pitch,
        "pow2pad": tex_pow2pad,
        "type": TEX_2D,
        "baselevel": baselevel,
        "lastlevel": lastlevel,
        "size": total_size,
        "align": total_align,
        "desc": desc,
        "mip": mip_out,
        # Extra (non-probe) upload-plan fields:
        "tilemode_name": TILEMODE_LABELS.get(tilemode, "?"),
        "pitch_in": pitch_in,
        "tight_mips": tight_mips,
        "tight_size": tight_offset,
        "descriptor_hex": struct.pack("<8I", *desc).hex(),
        "base_address_reference": base_address,
        "format": fi,
    }


def probe_plan_dict(plan: Dict[str, Any]) -> Dict[str, Any]:
    """Project a plan onto the exact fields emitted by the native probe."""
    d = {k: plan[k] for k in PROBE_TEX_FIELDS}
    d["desc"] = list(plan["desc"])
    d["mip"] = [{k: m[k] for k in PROBE_MIP_FIELDS} for m in plan["mip"]]
    return d


def probe_to_dict(out: Any) -> Dict[str, Any]:
    """Convert a ctypes ProbeTexture struct into the golden-vector dict."""
    d = {}
    for k in PROBE_TEX_FIELDS:
        d[k] = int(getattr(out, k))
    d["desc"] = [int(x) for x in out.desc]
    d["mip"] = []
    for i in range(min(int(out.mips), 16)):
        m = out.mip[i]
        if not int(m.ok):
            break
        d["mip"].append({k: int(getattr(m, k)) for k in PROBE_MIP_FIELDS})
    return d


def diff_probe_dicts(native: Dict[str, Any], py: Dict[str, Any]) -> List[str]:
    diffs: List[str] = []
    for k in native:
        if k == "mip":
            continue
        if py.get(k) != native[k]:
            diffs.append("%s: native=%r python=%r" % (k, native[k], py.get(k)))
    nm, pm = native.get("mip", []), py.get("mip", [])
    if len(nm) != len(pm):
        diffs.append("mip count: native=%d python=%d" % (len(nm), len(pm)))
    for i, (a, b) in enumerate(zip(nm, pm)):
        for k in PROBE_MIP_FIELDS:
            if b.get(k) != a[k]:
                diffs.append("mip%d.%s: native=%r python=%r" % (i, k, a[k], b.get(k)))
    return diffs


# ---------------------------------------------------------------------------
# Native probe DLL wrapper (optional; used for golden generation and staging)
# ---------------------------------------------------------------------------


class ProbeMip(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint32) for n in (
        "ok err tilemode sitilemode pitch height depth surfacesize "
        "basealign pitchalign heightalign blockwidth blockheight "
        "arraymode banks bankwidth bankheight macroaspect tilesplit "
        "pipecfg swizzle").split()] + [
        ("offset", ctypes.c_uint64),
        ("size_off", ctypes.c_uint64),
    ]


class ProbeTexture(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint32) for n in (
        "ok err_rc calc_rc format_asuint surfacefmt chantype chanx chany "
        "chanz chanw bitsperfrag bytesperelem blockw blockh width height "
        "depth mips numslices numfrags tilingindex pitch pow2pad type "
        "baselevel lastlevel").split()] + [
        ("size", ctypes.c_uint64),
        ("align", ctypes.c_uint32),
        ("desc", ctypes.c_uint32 * 8),
        ("mip", ProbeMip * 16),
    ]


class NativeProbe:
    """ctypes wrapper around the patched-OpenGNM probe DLL."""

    def __init__(self, dll_path: str):
        self.dll_path = str(dll_path)
        self.dll = ctypes.CDLL(self.dll_path)
        self.dll.gnm_probe_texture2.argtypes = [
            ctypes.c_char_p, ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32,
            ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
            ctypes.POINTER(ProbeTexture),
        ]
        self.dll.gnm_probe_texture2.restype = ctypes.c_int
        tile_args = [
            ctypes.c_char_p, ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32,
            ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
            ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t,
        ]
        self.dll.gnm_tile_tight.argtypes = tile_args
        self.dll.gnm_tile_tight.restype = ctypes.c_int
        self.dll.gnm_detile_tight.argtypes = tile_args
        self.dll.gnm_detile_tight.restype = ctypes.c_int

    def probe(self, fmt: str, srgb: bool, width: int, height: int, mips: int,
              tilemode: int, numfragments: int = 0, pitch_in: int = 0) -> Dict[str, Any]:
        out = ProbeTexture()
        rc = self.dll.gnm_probe_texture2(
            fmt.encode("ascii"), 1 if srgb else 0, width, height, mips,
            tilemode, numfragments, pitch_in, ctypes.byref(out))
        if rc != 0:
            raise ValidationError("native probe failed rc=%d for %s %dx%d mips=%d tm=%d"
                                  % (rc, fmt, width, height, mips, tilemode))
        return probe_to_dict(out)

    def tile(self, fmt: str, srgb: bool, width: int, height: int, mips: int,
             tilemode: int, raw: bytes, total_size: int, pitch_in: int = 0,
             numfragments: int = 0) -> bytes:
        # ``raw`` is the tight linear mip chain (smaller than the tiled buffer
        # in general); the native probe validates the per-mip input lengths.
        out = ctypes.create_string_buffer(total_size)
        rc = self.dll.gnm_tile_tight(
            fmt.encode("ascii"), 1 if srgb else 0, width, height, mips,
            tilemode, numfragments, pitch_in, raw, len(raw), out, total_size)
        if rc != 0:
            raise ValidationError("native gnm_tile_tight failed rc=%d" % rc)
        return out.raw[:total_size]

    def detile(self, fmt: str, srgb: bool, width: int, height: int, mips: int,
               tilemode: int, tiled: bytes, tight_size: int, pitch_in: int = 0,
               numfragments: int = 0) -> bytes:
        out = ctypes.create_string_buffer(tight_size)
        rc = self.dll.gnm_detile_tight(
            fmt.encode("ascii"), 1 if srgb else 0, width, height, mips,
            tilemode, numfragments, pitch_in, tiled, len(tiled), out, tight_size)
        if rc != 0:
            raise ValidationError("native gnm_detile_tight failed rc=%d" % rc)
        return out.raw[:tight_size]


# ---------------------------------------------------------------------------
# Manifest / metadata loading
# ---------------------------------------------------------------------------


def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def sha256_file(path: Path, chunk: int = 4 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def manifest_textures(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [e for e in manifest.get("entries", []) if e.get("type") == "texture"]


def linear_pitch_texels(entry: Dict[str, Any]) -> int:
    """Return GnmTextureCreateInfo.pitch (texels) for an entry."""
    mt = entry["meta"]
    fmt = entry["meta"]["pixel_format"]
    spec = FORMAT_TABLE[fmt]
    if spec["texels_per_element"] > 1:
        return 0  # block-compressed: native probe uses ci.pitch=0 for tiled plans
    pitch_bytes = mt.get("pitch_bytes")
    if pitch_bytes is None:
        raise ValidationError("linear texture %s missing meta.pitch_bytes" % entry.get("path"))
    if not isinstance(pitch_bytes, int) or pitch_bytes <= 0:
        raise ValidationError("texture %s has invalid meta.pitch_bytes=%r" % (entry.get("path"), pitch_bytes))
    if pitch_bytes % spec["bytes_per_element"] != 0:
        raise ValidationError("texture %s pitch_bytes=%d not divisible by %d"
                              % (entry.get("path"), pitch_bytes, spec["bytes_per_element"]))
    return pitch_bytes // spec["bytes_per_element"]


def entry_shape(entry: Dict[str, Any]) -> Tuple[str, bool, int, int, int, int]:
    mt = entry["meta"]
    fmt = mt["pixel_format"]
    return (fmt, bool(mt["srgb"]), int(mt["width"]), int(mt["height"]),
            int(mt["mip_count"]), linear_pitch_texels(entry))


def shape_key_of(shape: Dict[str, Any]) -> Tuple[str, bool, int, int, int, int]:
    return (shape["fmt"], bool(shape["srgb"]), int(shape["width"]),
            int(shape["height"]), int(shape["mips"]), int(shape["pitch"]))


def shape_label(key: Tuple[str, bool, int, int, int, int]) -> str:
    fmt, srgb, w, h, mips, pitch = key
    return "%s %s%s %dx%d mips=%d pitch=%d" % (fmt, "srgb" if srgb else "unorm",
                                               "", w, h, mips, pitch)


def validate_entry_metadata(entry: Dict[str, Any]) -> Tuple[shape_key_of, int]:
    """Validate all metadata invariants for one texture entry.

    Returns (shape_key, tight_size) where tight_size is the full tight mip
    chain byte size (must equal entry['raw_size']).
    """
    path = entry.get("path", "<no-path>")
    if entry.get("type") != "texture":
        raise ValidationError("%s: not a texture entry" % path)
    fmt = entry.get("format")
    mt = entry.get("meta")
    if not isinstance(mt, dict):
        raise ValidationError("%s: missing meta object" % path)
    if fmt != mt.get("pixel_format"):
        raise ValidationError("%s: top-level format %r != meta.pixel_format %r"
                              % (path, fmt, mt.get("pixel_format")))
    if fmt not in FORMAT_TABLE:
        raise ValidationError(
            "%s: unsupported pixel_format %r (explicit unsupported list in docs; "
            "no placeholder format path)" % (path, fmt))
    if not FORMAT_TABLE[fmt]["shipped"]:
        raise ValidationError(
            "%s: format %r is helper-only and must not appear in the shipped bundle"
            % (path, fmt))
    width = mt.get("width")
    height = mt.get("height")
    mips = mt.get("mip_count")
    srgb = mt.get("srgb")
    if not isinstance(width, int) or not isinstance(height, int) or width < 1 or height < 1:
        raise ValidationError("%s: invalid dimensions %rx%r" % (path, width, height))
    if not isinstance(mips, int) or mips < 1 or mips > MAX_TEX_MIPS:
        raise ValidationError("%s: invalid mip_count %r (supported 1..%d)" % (path, mips, MAX_TEX_MIPS))
    if not isinstance(srgb, bool):
        raise ValidationError("%s: meta.srgb must be boolean, got %r" % (path, srgb))
    if width > MAX_TEX_DIMENSION or height > MAX_TEX_DIMENSION:
        raise ValidationError("%s: %dx%d exceeds GNM 14-bit dimension limit %d"
                              % (path, width, height, MAX_TEX_DIMENSION))
    spec = FORMAT_TABLE[fmt]
    if srgb and spec["srgb_chantype"] == spec["unorm_chantype"] == GNM_IMG_NUM_FORMAT_UNORM:
        raise ValidationError("%s: %s has no sRGB GNM format but srgb=true" % (path, fmt))
    if entry.get("storage") != "pack":
        raise ValidationError("%s: storage=%r not supported (only pack)" % (path, entry.get("storage")))
    pack = entry.get("pack")
    if not isinstance(pack, str) or not pack:
        raise ValidationError("%s: missing pack id" % path)
    codec = entry.get("codec")
    if codec not in ("none", "zlib"):
        raise ValidationError("%s: unsupported codec %r (only none/zlib)" % (path, codec))
    size = entry.get("size")
    raw_size = entry.get("raw_size")
    offset = entry.get("offset")
    for k, v in (("size", size), ("raw_size", raw_size), ("offset", offset)):
        if not isinstance(v, int) or v < 0:
            raise ValidationError("%s: invalid %s=%r" % (path, k, v))
    if offset % 256 != 0 and offset % 16 != 0:
        raise ValidationError("%s: pack offset %d is not 16-byte aligned" % (path, offset))
    if codec == "none" and size != raw_size:
        raise ValidationError("%s: codec=none but size %d != raw_size %d" % (path, size, raw_size))
    digest = entry.get("sha256")
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValidationError("%s: invalid sha256 %r" % (path, digest))
    if pack not in ("textures", "ui"):
        raise ValidationError("%s: unexpected texture pack %r" % (path, pack))

    if spec["texels_per_element"] > 1:
        if "pitch_bytes" in mt:
            raise ValidationError("%s: block-compressed %s metadata unexpectedly has pitch_bytes" % (path, fmt))
        pitch_in = 0
    else:
        pitch_in = linear_pitch_texels(entry)
        if mt["pitch_bytes"] != width * spec["bytes_per_element"]:
            raise ValidationError(
                "%s: pitch_bytes %d != width*bytes_per_element %d (tight linear layout expected)"
                % (path, mt["pitch_bytes"], width * spec["bytes_per_element"]))

    tight = 0
    for i in range(mips):
        mw = max(width >> i, 1)
        mh = max(height >> i, 1)
        tight += tight_mip_bytes(fmt, mw, mh)
    if tight != raw_size:
        raise ValidationError("%s: tight mip chain %d B != manifest raw_size %d B" % (path, tight, raw_size))
    key = (fmt, srgb, width, height, mips, pitch_in)
    return key, tight


# ---------------------------------------------------------------------------
# Payload verification (streaming from .dgpack files)
# ---------------------------------------------------------------------------


def resolve_pack_path(bundle_dir: Path, pack: Dict[str, Any]) -> Optional[Path]:
    candidates = [
        bundle_dir / ("%s.dgpack" % pack["id"]),
        bundle_dir / pack["path"],
        bundle_dir / Path(pack["path"]).name,
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def verify_payloads(manifest: Dict[str, Any], bundle_dir: Path,
                    pack_cache: Dict[str, Path], progress: bool = False) -> Dict[str, Any]:
    """Verify all texture payloads (bytes, raw_size, sha256, zlib expansion)."""
    bundle_dir = Path(bundle_dir)
    if not bundle_dir.is_dir():
        raise ValidationError("bundle directory not found: %s" % bundle_dir)
    pack_by_id = {p["id"]: p for p in manifest.get("packs", [])}
    textures = manifest_textures(manifest)

    # Verify each needed pack file header/size/sha256.
    used_packs = sorted(set(e["pack"] for e in textures))
    pack_stats: Dict[str, Dict[str, Any]] = {}
    handles: Dict[str, Any] = {}
    need_hash = {pid for pid in used_packs if pid not in pack_cache}
    try:
        for pid in used_packs:
            pack = pack_by_id.get(pid)
            if pack is None:
                raise ValidationError("manifest packs[] missing texture pack %r" % pid)
            if pid in pack_cache:
                p = pack_cache[pid]
            else:
                p = resolve_pack_path(bundle_dir, pack)
                if p is None:
                    raise ValidationError(
                        "pack %s not found in %s (looked for %s.dgpack, %s, %s)"
                        % (pid, bundle_dir, pid, pack["path"], Path(pack["path"]).name))
                pack_cache[pid] = p
            actual_size = p.stat().st_size
            if actual_size != pack["bytes"]:
                raise ValidationError("pack %s size %d != manifest %d" % (pid, actual_size, pack["bytes"]))
            actual_sha = sha256_file(p) if pid in need_hash else pack["sha256"]
            if actual_sha != pack["sha256"]:
                raise ValidationError("pack %s sha256 %s != manifest %s" % (pid, actual_sha, pack["sha256"]))
            handles[pid] = open(p, "rb")
            pack_stats[pid] = {
                "id": pid,
                "file": p.name,
                "bytes": actual_size,
                "sha256": actual_sha,
                "sha256_verified": True,
                "entries": 0,
                "stored_bytes": 0,
                "raw_bytes": 0,
                "zlib_entries": 0,
            }

        stats = {
            "bundle_dir": str(bundle_dir),
            "entries": len(textures),
            "stored_bytes": 0,
            "raw_bytes": 0,
            "zlib_entries": 0,
            "zlib_stored_bytes": 0,
            "zlib_raw_bytes": 0,
            "sha256_ok": 0,
            "raw_size_ok": 0,
            "packs": pack_stats,
        }
        for idx, e in enumerate(textures):
            path = e["path"]
            p = pack_cache[e["pack"]]
            fh = handles[e["pack"]]
            fh.seek(e["offset"])
            stored = fh.read(e["size"])
            if len(stored) != e["size"]:
                raise ValidationError("%s: short read from %s at offset %d (%d of %d B)"
                                      % (path, p.name, e["offset"], len(stored), e["size"]))
            if e["codec"] == "zlib":
                try:
                    raw = zlib.decompress(stored)
                except zlib.error as exc:
                    raise ValidationError("%s: zlib decompress failed: %s" % (path, exc))
                if len(raw) != e["raw_size"]:
                    raise ValidationError("%s: zlib raw length %d != manifest raw_size %d"
                                          % (path, len(raw), e["raw_size"]))
                h = hashlib.sha256(raw).hexdigest()
                if h != e["sha256"]:
                    raise ValidationError("%s: raw sha256 %s != manifest %s" % (path, h, e["sha256"]))
                stats["zlib_entries"] += 1
                stats["zlib_stored_bytes"] += e["size"]
                stats["zlib_raw_bytes"] += e["raw_size"]
                ps = pack_stats[e["pack"]]
                ps["zlib_entries"] += 1
            elif e["codec"] == "none":
                if len(stored) != e["raw_size"]:
                    raise ValidationError("%s: stored length %d != raw_size %d" % (path, len(stored), e["raw_size"]))
                h = hashlib.sha256(stored).hexdigest()
                if h != e["sha256"]:
                    raise ValidationError("%s: sha256 %s != manifest %s" % (path, h, e["sha256"]))
            else:
                raise ValidationError("%s: unsupported codec %r" % (path, e["codec"]))
            stats["stored_bytes"] += e["size"]
            stats["raw_bytes"] += e["raw_size"]
            stats["sha256_ok"] += 1
            stats["raw_size_ok"] += 1
            ps = pack_stats[e["pack"]]
            ps["entries"] += 1
            ps["stored_bytes"] += e["size"]
            ps["raw_bytes"] += e["raw_size"]
            if progress and (idx + 1) % 200 == 0:
                print("  verified %d/%d texture payloads" % (idx + 1, len(textures)), file=sys.stderr)
        return stats
    finally:
        for fh in handles.values():
            try:
                fh.close()
            except OSError:
                pass


def entry_raw_payload(manifest: Dict[str, Any], entry: Dict[str, Any],
                      bundle_dir: Path, pack_cache: Dict[str, Path]) -> bytes:
    """Read, decompress, and verify the raw tight payload of a single entry."""
    key, tight = validate_entry_metadata(entry)
    pack_by_id = {p["id"]: p for p in manifest.get("packs", [])}
    pid = entry["pack"]
    p = pack_cache.get(pid)
    if p is None:
        pack = pack_by_id[pid]
        p = resolve_pack_path(Path(bundle_dir), pack)
        if p is None:
            raise ValidationError("pack %s not found in %s" % (pid, bundle_dir))
        pack_cache[pid] = p
    with open(p, "rb") as fh:
        fh.seek(entry["offset"])
        stored = fh.read(entry["size"])
    if len(stored) != entry["size"]:
        raise ValidationError("%s: short read (%d of %d B)" % (entry["path"], len(stored), entry["size"]))
    raw = zlib.decompress(stored) if entry["codec"] == "zlib" else stored
    if len(raw) != entry["raw_size"] or len(raw) != tight:
        raise ValidationError("%s: raw length %d != raw_size %d / tight %d"
                              % (entry["path"], len(raw), entry["raw_size"], tight))
    h = hashlib.sha256(raw).hexdigest()
    if h != entry["sha256"]:
        raise ValidationError("%s: raw sha256 %s != manifest %s" % (entry["path"], h, entry["sha256"]))
    return raw


def crosscheck_texture_fragment(manifest: Dict[str, Any], frag: Dict[str, Any]) -> Dict[str, Any]:
    """Cross-check analysis/textures/texture_fragment.json against the manifest.

    The x01 fragment file carries the 1,101 non-zlib texture entries (bc1/bc3/
    bc4/bc5/bc7/bgra8/r8; the 77 zlib RGBA8 entries come from the separate
    flipbook path and are absent there).
    """
    fentries = {e.get("path"): e for e in frag.get("entries", [])}
    nz_entries = [e for e in manifest_textures(manifest) if e.get("codec") != "zlib"]
    nz_paths = set()
    mismatches: List[str] = []
    for e in nz_entries:
        p = e["path"]
        nz_paths.add(p)
        fe = fentries.get(p)
        if fe is None:
            mismatches.append("%s: missing from texture_fragment.json" % p)
            continue
        fmeta = fe.get("meta", {})
        for k, v in (("width", e["meta"]["width"]), ("height", e["meta"]["height"]),
                     ("mip_count", e["meta"]["mip_count"]),
                     ("pixel_format", e["meta"]["pixel_format"]),
                     ("srgb", e["meta"]["srgb"])):
            if fmeta.get(k) != v:
                mismatches.append("%s: meta.%s fragment=%r manifest=%r" % (p, k, fmeta.get(k), v))
                break
        else:
            for k in ("format", "raw_size", "sha256", "codec"):
                if fe.get(k) != e.get(k):
                    mismatches.append("%s: %s fragment=%r manifest=%r" % (p, k, fe.get(k), e.get(k)))
                    break
    extra = sorted(p for p in fentries if p not in nz_paths)
    return {
        "entries": len(fentries),
        "manifest_non_zlib_entries": len(nz_entries),
        "missing_or_mismatched": len(mismatches),
        "extra_fragment_entries": len(extra),
        "metadata_mismatches": len(mismatches) + len(extra),
        "mismatch_examples": mismatches[:5] + extra[:5],
    }


# ---------------------------------------------------------------------------
# Corpus validation + statistics
# ---------------------------------------------------------------------------


def validate_corpus(manifest: Dict[str, Any], golden: Optional[Dict[str, Any]] = None,
                    manifest_sha256: Optional[str] = None,
                    include_unsupported: bool = True) -> Dict[str, Any]:
    textures = manifest_textures(manifest)
    if not textures:
        raise ValidationError("manifest contains no texture entries")
    totals = {
        "stored_bytes": 0,
        "raw_bytes": 0,
        "tight_bytes": 0,
        "thin1d_bytes": 0,
        "thin2d_bytes": 0,
    }
    formats: Dict[str, Dict[str, Any]] = {}
    mip_dist_all: Dict[str, int] = {}
    codec_counts: Dict[str, int] = {}
    pack_counts: Dict[str, int] = {}
    residency_counts: Dict[str, int] = {}
    shapes: Dict[Tuple[str, bool, int, int, int, int], Dict[str, Any]] = {}
    errors: List[str] = []

    golden_by_key: Dict[Tuple[str, bool, int, int, int, int], Dict[str, Any]] = {}
    if golden is not None:
        if golden.get("schema") != "dgps4.texture_upload_golden/1":
            raise ValidationError("golden file schema mismatch: %r" % golden.get("schema"))
        if manifest_sha256 and golden.get("source_manifest_sha256") != manifest_sha256:
            raise ValidationError(
                "golden source_manifest_sha256 %r != manifest sha256 %r; regenerate "
                "golden vectors with tools/ps4/texture_probe/gen_golden.py for this manifest"
                % (golden.get("source_manifest_sha256"), manifest_sha256))
        for sh in golden.get("shapes", []):
            golden_by_key[shape_key_of(sh)] = sh

    seen_shapes = set()
    plans_checked = 0
    for entry in textures:
        path = entry.get("path", "<no-path>")
        try:
            key, tight = validate_entry_metadata(entry)
        except ValidationError as exc:
            errors.append(str(exc))
            continue
        mt = entry["meta"]
        fmt, srgb, w, h, mips, pitch_in = key
        fs = formats.setdefault(fmt, {
            "entries": 0,
            "srgb": 0,
            "unorm": 0,
            "zlib_entries": 0,
            "none_entries": 0,
            "min_width": w,
            "max_width": w,
            "min_height": h,
            "max_height": h,
            "min_mip_count": mips,
            "max_mip_count": mips,
            "mip_distribution": {},
            "stored_bytes": 0,
            "tight_bytes": 0,
            "thin1d_bytes": 0,
            "thin2d_bytes": 0,
        })
        fs["entries"] += 1
        fs["srgb" if srgb else "unorm"] += 1
        fs["zlib_entries" if entry["codec"] == "zlib" else "none_entries"] += 1
        fs["min_width"] = min(fs["min_width"], w)
        fs["max_width"] = max(fs["max_width"], w)
        fs["min_height"] = min(fs["min_height"], h)
        fs["max_height"] = max(fs["max_height"], h)
        fs["min_mip_count"] = min(fs["min_mip_count"], mips)
        fs["max_mip_count"] = max(fs["max_mip_count"], mips)
        fs["mip_distribution"][str(mips)] = fs["mip_distribution"].get(str(mips), 0) + 1
        fs["stored_bytes"] += entry["size"]
        fs["tight_bytes"] += tight

        # Plans for both production tiling hints.
        plan = {}
        try:
            p1 = plan_texture(fmt, srgb, w, h, mips, TM_THIN_1D_THIN, pitch_in)
            p2 = plan_texture(fmt, srgb, w, h, mips, TM_THIN_2D_THIN, pitch_in)
        except ValidationError as exc:
            errors.append("%s: plan failed: %s" % (path, exc))
            continue
        plan["thin1d"] = p1
        plan["thin2d"] = p2
        fs["thin1d_bytes"] += p1["size"]
        fs["thin2d_bytes"] += p2["size"]
        plans_checked += 2

        if key not in seen_shapes:
            seen_shapes.add(key)
            shapes[key] = {"shape": key, "example": path, "count": 0, "plan": plan}
            if golden is not None:
                gsh = golden_by_key.get(key)
                if gsh is None:
                    errors.append(
                        "%s: shape %s missing from golden vectors; regenerate golden with "
                        "tools/ps4/texture_probe/gen_golden.py" % (path, shape_label(key)))
                else:
                    for tm_name in ("thin1d", "thin2d"):
                        nat = gsh.get("plans", {}).get(tm_name)
                        py = probe_plan_dict(plan[tm_name])
                        if nat is None:
                            errors.append("golden shape %s missing plan %s"
                                          % (shape_label(key), tm_name))
                            continue
                        diffs = diff_probe_dicts(nat, py)
                        if diffs:
                            errors.append(
                                "golden mismatch %s %s: %s"
                                % (shape_label(key), tm_name, "; ".join(diffs[:4])))
        shapes[key]["count"] += 1

        totals["stored_bytes"] += entry["size"]
        totals["raw_bytes"] += entry["raw_size"]
        totals["tight_bytes"] += tight
        totals["thin1d_bytes"] += p1["size"]
        totals["thin2d_bytes"] += p2["size"]
        mip_dist_all[str(mips)] = mip_dist_all.get(str(mips), 0) + 1
        codec_counts[entry["codec"]] = codec_counts.get(entry["codec"], 0) + 1
        pack_counts[entry["pack"]] = pack_counts.get(entry["pack"], 0) + 1
        residency_counts[entry.get("residency", "?")] = residency_counts.get(entry.get("residency", "?"), 0) + 1

    extra_golden = []
    if golden is not None:
        extra_golden = [shape_label(k) for k in golden_by_key if k not in seen_shapes]
        if extra_golden:
            errors.append("golden vectors contain %d unused shapes: %s"
                          % (len(extra_golden), "; ".join(extra_golden[:3])))

    # Memory accounting derived views.
    rgba8 = formats.get("rgba8", {})
    nonzlib = {
        "tight_bytes": totals["tight_bytes"] - rgba8.get("tight_bytes", 0),
        "thin1d_bytes": totals["thin1d_bytes"] - rgba8.get("thin1d_bytes", 0),
        "thin2d_bytes": totals["thin2d_bytes"] - rgba8.get("thin2d_bytes", 0),
    }
    zlib_rgba8 = {
        "entities": rgba8.get("entries", 0),
        "stored_bytes": rgba8.get("stored_bytes", 0),
        "tight_bytes": rgba8.get("tight_bytes", 0),
        "thin1d_bytes": rgba8.get("thin1d_bytes", 0),
        "thin2d_bytes": rgba8.get("thin2d_bytes", 0),
    }

    def pct_delta(new: int, base: int) -> float:
        return round((new - base) * 100.0 / base, 2) if base else 0.0

    for fs in formats.values():
        fs["mip_distribution"] = dict(sorted(fs["mip_distribution"].items(), key=lambda kv: int(kv[0])))
    totals["thin1d_delta_bytes"] = totals["thin1d_bytes"] - totals["tight_bytes"]
    totals["thin1d_delta_pct"] = pct_delta(totals["thin1d_bytes"], totals["tight_bytes"])
    totals["thin2d_delta_bytes"] = totals["thin2d_bytes"] - totals["tight_bytes"]
    totals["thin2d_delta_pct"] = pct_delta(totals["thin2d_bytes"], totals["tight_bytes"])
    totals["mib"] = {
        "stored": round(totals["stored_bytes"] / 1048576.0, 2),
        "raw": round(totals["raw_bytes"] / 1048576.0, 2),
        "tight": round(totals["tight_bytes"] / 1048576.0, 2),
        "thin1d": round(totals["thin1d_bytes"] / 1048576.0, 2),
        "thin2d": round(totals["thin2d_bytes"] / 1048576.0, 2),
    }
    nonzlib["mib"] = {k.replace("_bytes", ""): round(v / 1048576.0, 2) for k, v in nonzlib.items()}
    nonzlib_pct13 = pct_delta(nonzlib["thin1d_bytes"], nonzlib["tight_bytes"])
    nonzlib_pct14 = pct_delta(nonzlib["thin2d_bytes"], nonzlib["tight_bytes"])
    zlib_rgba8["mib"] = {k.replace("_bytes", ""): round(v / 1048576.0, 2)
                         for k, v in zlib_rgba8.items() if k.endswith("_bytes")}

    report: Dict[str, Any] = {
        "schema": "dgps4.texture_upload_validation/1",
        "ok": not errors,
        "errors": errors,
        "manifest_sha256": manifest_sha256,
        "golden_checked": golden is not None,
        "golden_shape_count": len(golden_by_key) if golden is not None else 0,
        "counts": {
            "manifest_entries": len(manifest.get("entries", [])),
            "texture_entries": len(textures),
            "unique_shapes": len(shapes),
            "plans_checked": plans_checked,
            "packs": dict(sorted(pack_counts.items())),
            "codecs": dict(sorted(codec_counts.items())),
            "residency": dict(sorted(residency_counts.items())),
            "mip_distribution": dict(sorted(mip_dist_all.items(), key=lambda kv: int(kv[0]))),
        },
        "formats": dict(sorted(formats.items())),
        "totals": totals,
        "nonzlib": dict(nonzlib, thin1d_delta_pct=nonzlib_pct13, thin2d_delta_pct=nonzlib_pct14),
        "zlib_rgba8": dict(zlib_rgba8,
                           thin1d_delta_pct=pct_delta(zlib_rgba8["thin1d_bytes"], zlib_rgba8["tight_bytes"]),
                           thin2d_delta_pct=pct_delta(zlib_rgba8["thin2d_bytes"], zlib_rgba8["tight_bytes"])),
        "limits": {
            "max_dimension": MAX_TEX_DIMENSION,
            "max_pitch": MAX_TEX_PITCH,
            "max_mips": MAX_TEX_MIPS,
            "base_address_alignment_bytes": 256,
            "open_gnm_pin": OPEN_GNM_PIN,
            "open_gnm_patches": OPEN_GNM_PATCHES,
            "open_gnm_numfragments_note": (
                "plans use GnmTextureCreateInfo.numfragments=0 (create: 1<<0=1 sample; "
                "sceGnmTexGetNumFragments()=1 for non-MSAA 2D; consistent with "
                "sceGnmTexCalcByteSize/sceGnmTexBuildInfo). p60 display-linear spike used "
                "numfragments=1; do not reuse that value for tiled plans."),
            "console_status": "PS4 hardware/console upload remains PENDING (host OpenGNM reference only)",
        },
    }
    if include_unsupported:
        report["unsupported_paths"] = UNSUPPORTED_PATHS
    return report


# ---------------------------------------------------------------------------
# Plan printing and staging
# ---------------------------------------------------------------------------


def _public_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    """Strip the raw per-format object for clean JSON output."""
    out = {k: v for k, v in plan.items() if k != "format"}
    out["gnm_format"] = {
        "asuint": plan["format"]["asuint"],
        "surfacefmt": plan["format"]["surfacefmt"],
        "chantype": plan["format"]["chantype"],
        "channels": plan["format"]["channels_spec"],
    }
    return out


def plan_for_entry(entry: Dict[str, Any], tilemode: int) -> Dict[str, Any]:
    mt = entry["meta"]
    key, tight = validate_entry_metadata(entry)
    fmt, srgb, w, h, mips, pitch_in = key
    plan = plan_texture(fmt, srgb, w, h, mips, tilemode, pitch_in)
    if plan["tight_size"] != tight:
        raise ValidationError("%s: planner tight size %d != metadata tight size %d"
                              % (entry["path"], plan["tight_size"], tight))
    pub = _public_plan(plan)
    pub["entry"] = {
        "path": entry["path"],
        "pack": entry["pack"],
        "offset": entry["offset"],
        "stored_size": entry["size"],
        "raw_size": entry["raw_size"],
        "codec": entry["codec"],
        "sha256": entry["sha256"],
        "residency": entry.get("residency"),
        "manifest_align": entry.get("align"),
        "gpu_direct": entry.get("gpu_direct"),
    }
    pub["tilemode"] = TILEMODE_LABELS[tilemode]
    pub["tilemode_value"] = tilemode
    return pub


def stage_entry(manifest: Dict[str, Any], golden: Optional[Dict[str, Any]],
                manifest_sha: Optional[str], entry: Dict[str, Any], bundle_dir: Path,
                native_dll: str, out_dir: Path, tilemodes: List[str],
                pack_cache: Dict[str, Path]) -> Dict[str, Any]:
    # Validate full corpus first (metadata/golden) so we never stage an invalid entry.
    report = validate_corpus(manifest, golden, manifest_sha)
    if not report["ok"]:
        raise ValidationError("corpus validation failed: %s" % "; ".join(report["errors"][:3]))
    key, tight = validate_entry_metadata(entry)
    fmt, srgb, w, h, mips, pitch_in = key
    raw = entry_raw_payload(manifest, entry, bundle_dir, pack_cache)
    probe = NativeProbe(native_dll)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in entry["path"])
    result: Dict[str, Any] = {
        "schema": "dgps4.texture_upload_stage/1",
        "entry": {
            "path": entry["path"],
            "pack": entry["pack"],
            "offset": entry["offset"],
            "stored_size": entry["size"],
            "raw_size": entry["raw_size"],
            "codec": entry["codec"],
            "sha256": entry["sha256"],
            "format": fmt,
            "srgb": srgb,
            "width": w,
            "height": h,
            "mips": mips,
            "pitch_in": pitch_in,
        },
        "raw_size": len(raw),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "out_dir": str(out_dir),
        "plans": {},
    }
    for name in tilemodes:
        tm = TILEMODE_NAMES[name]
        plan = plan_texture(fmt, srgb, w, h, mips, tm, pitch_in)
        if plan["tight_size"] != len(raw):
            raise ValidationError("tight size mismatch while staging %s" % entry["path"])
        native_plan = probe.probe(fmt, srgb, w, h, mips, tm, 0, pitch_in)
        diffs = diff_probe_dicts(native_plan, probe_plan_dict(plan))
        if diffs:
            raise ValidationError("native probe disagrees with Python plan: %s" % "; ".join(diffs[:3]))
        tiled = probe.tile(fmt, srgb, w, h, mips, tm, raw, plan["size"], pitch_in)
        detiled = probe.detile(fmt, srgb, w, h, mips, tm, tiled, plan["tight_size"], pitch_in)
        roundtrip_exact = detiled == raw
        if not roundtrip_exact:
            raise ValidationError("tile->detile round-trip mismatch for %s %s" % (entry["path"], name))
        base = "%s.%s" % (safe, name)
        tiled_path = out_dir / (base + ".tiled.bin")
        desc_path = out_dir / (base + ".descriptor.bin")
        plan_path = out_dir / (base + ".plan.json")
        tiled_path.write_bytes(tiled)
        desc_path.write_bytes(struct.pack("<8I", *plan["desc"]))
        pub = _public_plan(plan)
        pub["entry"] = result["entry"]
        pub["stage"] = {
            "raw_sha256": result["raw_sha256"],
            "tiled_sha256": hashlib.sha256(tiled).hexdigest(),
            "descriptor_hex": plan["descriptor_hex"],
            "tiled_buffer_bytes": len(tiled),
            "tiled_buffer_file": tiled_path.name,
            "descriptor_file": desc_path.name,
            "roundtrip_exact": roundtrip_exact,
            "native_probe_dll": str(native_dll),
            "base_address_reference": PROBE_BASE_ADDRESS,
        }
        plan_path.write_text(json.dumps(pub, indent=2) + "\n", encoding="utf-8", newline="\n")
        result["plans"][name] = pub["stage"]
        result["plans"][name]["plan_file"] = plan_path.name
    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _fmt_table(report: Dict[str, Any]) -> str:
    lines = []
    lines.append("PS4 texture upload validation (OpenGNM pin 4b295ca + 5 BCn fixes)")
    lines.append("texture entries: %d  unique shapes: %d  plans checked: %d  golden: %s" % (
        report["counts"]["texture_entries"], report["counts"]["unique_shapes"],
        report["counts"]["plans_checked"],
        "%d shapes" % report["golden_shape_count"] if report["golden_checked"] else "disabled"))
    lines.append("%-6s %5s %6s %12s %12s %12s %12s" % (
        "fmt", "n", "srgb", "stored B", "tight B", "THIN_1D B", "THIN_2D B"))
    for fmt, fs in report["formats"].items():
        lines.append("%-6s %5d %6d %12d %12d %12d %12d" % (
            fmt, fs["entries"], fs["srgb"], fs["stored_bytes"], fs["tight_bytes"],
            fs["thin1d_bytes"], fs["thin2d_bytes"]))
    t = report["totals"]
    lines.append("TOTAL  %5d %6s %12d %12d %12d %12d" % (
        report["counts"]["texture_entries"], "-", t["stored_bytes"], t["tight_bytes"],
        t["thin1d_bytes"], t["thin2d_bytes"]))
    lines.append("totals MiB: stored=%.2f raw/tight=%.2f THIN_1D=%.2f (+%.2f%%) THIN_2D=%.2f (+%.2f%%)" % (
        t["mib"]["stored"], t["mib"]["tight"], t["mib"]["thin1d"], t["thin1d_delta_pct"],
        t["mib"]["thin2d"], t["thin2d_delta_pct"]))
    nz = report["nonzlib"]
    zl = report["zlib_rgba8"]
    lines.append("non-zlib (1101): tight=%.2f MiB THIN_1D=%.2f MiB (+%.2f%%) THIN_2D=%.2f MiB (+%.2f%%)" % (
        nz["mib"]["tight"], nz["mib"]["thin1d"], nz["thin1d_delta_pct"],
        nz["mib"]["thin2d"], nz["thin2d_delta_pct"]))
    lines.append("zlib rgba8 (77): stored=%d B raw=%.2f MiB THIN_1D=%.2f MiB THIN_2D=%.2f MiB" % (
        zl["stored_bytes"], zl["mib"]["tight"], zl["mib"]["thin1d"], zl["mib"]["thin2d"]))
    if "payload" in report:
        p = report["payload"]
        lines.append("payloads verified: entries=%d stored=%d B raw=%d B zlib=%d sha256_ok=%d packs=%s" % (
            p["entries"], p["stored_bytes"], p["raw_bytes"], p["zlib_entries"],
            p["sha256_ok"], ",".join(sorted(p["packs"]))))
    lines.append("console status: %s" % report["limits"]["console_status"])
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST), help="bundle manifest.json path")
    ap.add_argument("--golden", default=str(DEFAULT_GOLDEN), help="golden vectors JSON path")
    ap.add_argument("--fragment", default=str(DEFAULT_FRAGMENT),
                    help="optional analysis/textures/texture_fragment.json to cross-check non-zlib metadata")
    ap.add_argument("--no-golden", action="store_true", help="skip golden vector cross-check")
    ap.add_argument("--no-fragment", action="store_true", help="skip texture_fragment cross-check")
    ap.add_argument("--bundle-dir", help="release bundle directory containing textures.dgpack/ui.dgpack")
    ap.add_argument("--verify-payloads", action="store_true",
                    help="stream and verify all payloads from --bundle-dir (requires --bundle-dir)")
    ap.add_argument("--json-out", help="write full JSON report to this path")
    ap.add_argument("--text", action="store_true", help="print human-readable table (default when no --plan/--stage)")
    ap.add_argument("--plan", metavar="TEXTURE_PATH", help="print GNM upload plan JSON for one manifest texture")
    ap.add_argument("--tilemode", choices=("thin1d", "thin2d", "both"), default="both")
    ap.add_argument("--stage", metavar="TEXTURE_PATH",
                    help="stage a real payload to tiled buffer + descriptor + plan and verify round-trip")
    ap.add_argument("--stage-out-dir", "--out-dir", dest="out_dir",
                    help="output directory for --stage (default build/texture_stage)")
    ap.add_argument("--native-dll", default=os.environ.get("DGPS4_GNM_PROBE_DLL"),
                    help="path to patched-OpenGNM probe DLL (or DGPS4_GNM_PROBE_DLL)")
    args = ap.parse_args(argv)

    manifest_path = Path(args.manifest)
    if not manifest_path.is_file():
        print("ERROR: manifest not found: %s" % manifest_path, file=sys.stderr)
        return 2
    manifest = load_json(manifest_path)
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    golden = None
    if not args.no_golden:
        if not Path(args.golden).is_file():
            print("ERROR: golden vectors not found: %s" % args.golden, file=sys.stderr)
            return 2
        golden = load_json(Path(args.golden))

    report = validate_corpus(manifest, golden, manifest_sha)
    if not report["ok"]:
        print("FAIL: %d validation error(s):" % len(report["errors"]), file=sys.stderr)
        for err in report["errors"][:20]:
            print("  - %s" % err, file=sys.stderr)
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        return 1

    # Cross-check texture_fragment.json (x01 non-zlib fragment) counts/fields.
    if not args.no_fragment:
        frag_path = Path(args.fragment)
        if frag_path.is_file():
            frag_check = crosscheck_texture_fragment(manifest, load_json(frag_path))
            frag_check["path"] = str(frag_path)
            report["texture_fragment"] = frag_check
            if frag_check["metadata_mismatches"]:
                report["ok"] = False
                report["errors"].append(
                    "texture_fragment mismatch on %d entries" % frag_check["metadata_mismatches"])
                print("FAIL: texture_fragment metadata mismatches: %d (%s)"
                      % (frag_check["metadata_mismatches"],
                         "; ".join(frag_check["mismatch_examples"][:3])), file=sys.stderr)
                return 1

    pack_cache: Dict[str, Path] = {}
    if args.verify_payloads or (args.stage and not args.bundle_dir):
        if not args.bundle_dir:
            print("ERROR: --verify-payloads/--stage requires --bundle-dir", file=sys.stderr)
            return 2
    if args.verify_payloads:
        try:
            report["payload"] = verify_payloads(
                manifest, Path(args.bundle_dir), pack_cache, progress=True)
        except ValidationError as exc:
            print("FAIL: payload verification: %s" % exc, file=sys.stderr)
            return 1

    if args.plan:
        entry = next((e for e in manifest_textures(manifest) if e.get("path") == args.plan), None)
        if entry is None:
            print("ERROR: texture entry not found in manifest: %s" % args.plan, file=sys.stderr)
            return 2
        names = ["thin1d", "thin2d"] if args.tilemode == "both" else [args.tilemode]
        if len(names) == 1:
            print(json.dumps(plan_for_entry(entry, TILEMODE_NAMES[names[0]]), indent=2))
        else:
            print(json.dumps({n: plan_for_entry(entry, TILEMODE_NAMES[n]) for n in names}, indent=2))
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        return 0

    if args.stage:
        if not args.native_dll:
            print("ERROR: --stage requires --native-dll (patched OpenGNM probe DLL; see "
                  "tools/ps4/texture_probe/README.md)", file=sys.stderr)
            return 2
        entry = next((e for e in manifest_textures(manifest) if e.get("path") == args.stage), None)
        if entry is None:
            print("ERROR: texture entry not found in manifest: %s" % args.stage, file=sys.stderr)
            return 2
        names = ["thin1d", "thin2d"] if args.tilemode == "both" else [args.tilemode]
        out_dir = Path(args.out_dir) if args.out_dir else (REPO_ROOT / "build" / "texture_stage")
        try:
            result = stage_entry(manifest, golden, manifest_sha, entry, Path(args.bundle_dir),
                                 args.native_dll, out_dir, names, pack_cache)
        except ValidationError as exc:
            print("FAIL: %s" % exc, file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2))
        return 0

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    if args.text or not args.json_out:
        print(_fmt_table(report))
    print("PASS: texture upload validation OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
