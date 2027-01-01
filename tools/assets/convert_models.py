#!/usr/bin/env python3
"""Convert e05 static mesh GLBs and material parameter JSON to runtime assets (task x08).

Inputs (derived cache, never committed):
  <cache-root>/extraction_manifest.json  e05 manifest (dgps4.model_extraction_manifest.v1)
  <cache-root>/meshes/gltf/**.glb        89 self-contained glTF 2.0 static meshes
  <cache-root>/materials/**.json         263 Material / MaterialInstanceConstant parameter JSONs

Committed inputs:
  analysis/models/model_inventory.json      e05 metadata inventory (mesh bounds/materials, material params)
  analysis/textures/texture_inventory.json  e01 texture inventory (texture reference resolution)

Outputs:
  <out-root>/models/static/<slug>.glb             raw GLB payloads (byte-identical to e05 outputs)
  <out-root>/data/models/catalog.json             mesh metadata catalog (dgps4.model_catalog.v1)
  <out-root>/data/models/materials/index.json     material index (dgps4.materials_index.v1)
  <out-root>/data/models/materials/<slug>.json    normalized material params (dgps4.material.v1)
  <fragment>                                      dg.asset-fragment/1 (committed, default analysis/models/model_fragment.json)

All outputs are deterministic: no timestamps, no machine-local paths inside payloads or the
fragment (except the declared fragment source_root), sorted JSON keys, sorted catalog arrays.
Payloads live in the derived cache and are never committed; only the fragment JSON is committed.

Runtime scope (see docs/architecture/renderer.md, reports/tasks/d04.md, reports/tasks/s06.md):
  d04/s06 expose a 2D-only RGBA8/RGB8 textured/tinted triangle pipeline (32-byte 2D vertices,
  no index buffers, no 3D transforms/depth, no PNG decode, BlendMode None/Alpha only).  The
  converted GLBs are therefore validated, indexed and staged as `raw` entries for a future 3D
  backend, and are NOT directly drawable by the current runtime.  Materials are normalized so
  opaque/translucent map conceptually onto d04 BlendMode None/Alpha; masked needs alpha-test and
  additive has no d04 blend mode.

Usage:
  python tools/assets/convert_models.py
  python tools/assets/convert_models.py --cache-root C:/dgps4-cache/analysis/models \
      --out-root C:/dgps4-cache/analysis/models/runtime
  python tests/assets/test_convert_models.py -v
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import struct
import sys
import zlib
from pathlib import Path
from typing import Any

PRODUCER = "x08-convert-models/1.0"
FRAGMENT_SCHEMA = "dg.asset-fragment/1"
MANIFEST_SCHEMA = "dgps4.model_extraction_manifest.v1"
MODEL_INVENTORY_SCHEMA = "dgps4.model_inventory.v1"
TEXTURE_INVENTORY_SCHEMA = "dgps4.textures.inventory.v1"
CATALOG_SCHEMA = "dgps4.model_catalog.v1"
MATERIAL_SCHEMA = "dgps4.material.v1"
MATERIAL_INDEX_SCHEMA = "dgps4.materials_index.v1"

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_ROOT = Path(r"C:\dgps4-cache\analysis\models") if os.name == "nt" else Path.home() / ".cache" / "dgps4" / "analysis" / "models"
DEFAULT_INVENTORY = REPO_ROOT / "analysis" / "models" / "model_inventory.json"
DEFAULT_TEXTURE_INVENTORY = REPO_ROOT / "analysis" / "textures" / "texture_inventory.json"
DEFAULT_FRAGMENT = REPO_ROOT / "analysis" / "models" / "model_fragment.json"

# Canonical logical path rules (same as tools/assets/build_manifest.py).
PATH_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
MAX_PATH_LEN = 120
MAX_SEGMENT_LEN = 64
RESERVED_DOS_NAMES = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

STATIC_MODEL_PREFIX = "models/static/"
MATERIAL_DATA_PREFIX = "data/models/materials/"
MATERIAL_INDEX_PATH = "data/models/materials/index"
CATALOG_PATH = "data/models/catalog"

GLB_MAGIC = b"glTF"
GLB_CHUNK_JSON = b"JSON"
GLB_CHUNK_BIN = b"BIN\x00"
PNG_SIG = b"\x89PNG\r\n\x1a\n"

COMPONENT_TYPES = {
    5120: ("b", 1),  # BYTE
    5121: ("B", 1),  # UNSIGNED_BYTE
    5122: ("h", 2),  # SHORT
    5123: ("H", 2),  # UNSIGNED_SHORT
    5125: ("I", 4),  # UNSIGNED_INT
    5126: ("f", 4),  # FLOAT
}
TYPE_COMPONENTS = {
    "SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4,
    "MAT2": 4, "MAT3": 9, "MAT4": 16,
}
INTEGER_COMPONENT_TYPES = {5121, 5123, 5125}
INDEX_COMPONENT_TYPES = {5121, 5123, 5125}
FLOAT_COMPONENT_TYPE = 5126

BLEND_MODES = {
    0: ("opaque", "BLEND_Opaque", "none", True),
    1: ("masked", "BLEND_Masked", None, False),
    2: ("translucent", "BLEND_Translucent", "alpha", True),
    3: ("additive", "BLEND_Additive", None, False),
}
SHADING_MODELS = {
    0: ("unlit", "MSM_Unlit", True),
}

TEXTURE_CLASSES = {
    "Texture2D", "MediaTexture", "Texture2DArray", "VolumeTexture", "TextureCube",
    "CurveLinearColorAtlas", "TextureRenderTarget2D", "TextureRenderTargetCube",
    "RuntimeVirtualTexture", "VirtualTexture2D", "TextureLightProfile",
}
NON_TEXTURE_CLASSES_HINT = {
    "PhysicalMaterial", "Material", "MaterialInstanceConstant", "MaterialFunction",
    "MaterialInterface", "Font", "DataAsset", "Object",
}

RUNTIME_SCOPE = {
    "renderer_api": "src/render/renderer.h (d04) + src/render/ps4/ps4_gnm_backend.* (s06)",
    "pipeline": "2D screen-space textured/tinted triangle list only",
    "vertex_format": "32-byte Vertex {x,y,u,v,r,g,b,a}; no 3D transform, normal, tangent or UV set >1",
    "topology": "TriangleList with expanded vertex arrays; drawTriangles takes no index buffer",
    "texture_formats": ["rgba8", "rgb8"],
    "blend_modes": ["none", "alpha"],
    "features": ["2D textured/tinted triangles and quads", "nearest/bilinear filtering", "clamp/repeat wrap",
                 "straight-alpha blending", "RGBA8/RGB8 CPU uploads"],
    "missing_for_glb_models": [
        "3D vertex layout (POSITION/NORMAL/TANGENT/TEXCOORD_0..7/_UE_COLOR_0)",
        "index-buffer draws and 3D transform/projection/depth buffer",
        "PNG/image decode or GPU compressed texture upload (GLB embeds 213 PNGs)",
        "alpha-test (masked) and additive blending",
        "material shader graph execution / lighting (material JSON is parameter metadata only)",
    ],
    "models_renderable_now": False,
    "materials_renderable_now": False,
    "scope_summary": (
        "Current d04/s06 runtime cannot draw the 89 converted 3D static meshes or execute the 263 "
        "material parameter sets: it only exposes a 2D RGBA8/RGB8 textured-triangle renderer with "
        "BlendMode None/Alpha. GLBs and normalized materials are bundled, validated and indexed as "
        "raw/data entries for a future 3D renderer; no skeletal assets exist (e05)."
    ),
}


class ConversionError(RuntimeError):
    """Fatal conversion / validation error with a human-readable message."""


class GlbValidationError(ValueError):
    """GLB validation failure."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_bytes(path: Path, what: str) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise ConversionError(f"cannot read {what} {path}: {exc}") from exc


def load_json_file(path: Path, what: str) -> tuple[Any, str, bytes]:
    raw = read_bytes(path, what)
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ConversionError(f"invalid JSON in {what} {path}: {exc}") from exc
    return doc, sha256_bytes(raw), raw


def canonical_json_bytes(obj: Any) -> bytes:
    """Deterministic compact UTF-8 JSON with sorted object keys and one trailing newline."""
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def write_if_changed(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        try:
            if path.read_bytes() == data:
                return
        except OSError:
            pass
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def path_problem(path: str) -> str | None:
    """Return a human reason when a logical path violates the manifest idpath rules."""
    if not isinstance(path, str) or not path:
        return "path must be a non-empty string"
    if len(path) < 3:
        return "path shorter than 3 chars (idpath minLength)"
    if len(path) > MAX_PATH_LEN:
        return f"path longer than {MAX_PATH_LEN} chars"
    if not PATH_RE.match(path):
        return "path must be lowercase ASCII [a-z0-9._-] segments separated by '/'"
    for seg in path.split("/"):
        if len(seg) > MAX_SEGMENT_LEN:
            return f"path segment {seg!r} longer than {MAX_SEGMENT_LEN} chars"
        if seg.endswith("."):
            return f"path segment {seg!r} ends with '.' (unsafe on FAT32/Windows)"
        stem = seg.split(".", 1)[0]
        if stem in RESERVED_DOS_NAMES:
            return f"path segment {seg!r} uses reserved DOS device name {stem!r}"
    return None


def slugify(name: str, used: set[str], *, fallback: str = "item") -> str:
    """Return a unique canonical path segment (<=64 chars, [a-z0-9._-], starts alnum)."""
    raw = str(name or "")
    base = re.sub(r"[^a-z0-9._-]+", "_", raw.lower())
    base = base.strip("._-")
    if not base:
        base = fallback
    if not base[0].isalnum():
        base = fallback + "_" + base
    candidate = base
    if len(candidate) > MAX_SEGMENT_LEN:
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
        candidate = candidate[: MAX_SEGMENT_LEN - 9].rstrip("._-") + "-" + digest
    if candidate.split(".", 1)[0] in RESERVED_DOS_NAMES:
        candidate = fallback + "_" + candidate
        if len(candidate) > MAX_SEGMENT_LEN:
            digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
            candidate = candidate[: MAX_SEGMENT_LEN - 9].rstrip("._-") + "-" + digest

    def unique(cand: str) -> str:
        if cand not in used:
            return cand
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
        stem = cand[: MAX_SEGMENT_LEN - 9].rstrip("._-")
        n = 1
        while True:
            suffix = f"-{digest}" if n == 1 else f"-{digest}-{n}"
            trial = stem + suffix
            if len(trial) > MAX_SEGMENT_LEN:
                trial = trial[:MAX_SEGMENT_LEN].rstrip("._-")
            if trial not in used:
                return trial
            n += 1

    candidate = unique(candidate)
    if candidate in used:  # pragma: no cover - defensive
        raise ConversionError(f"could not derive unique slug for {name!r}")
    used.add(candidate)
    return candidate


# ---------------------------------------------------------------------------
# PNG / GLB validation
# ---------------------------------------------------------------------------


def validate_png_bytes(raw: bytes, label: str) -> dict[str, Any]:
    """Validate PNG signature, chunk CRCs, IHDR and zlib scanline stream; return header info."""
    if len(raw) < 33 or raw[:8] != PNG_SIG:
        raise GlbValidationError(f"{label}: invalid PNG signature")
    pos = 8
    ihdr: dict[str, Any] | None = None
    idat_parts: list[bytes] = []
    seen_iend = False
    first = True
    while pos < len(raw):
        if pos + 8 > len(raw):
            raise GlbValidationError(f"{label}: truncated PNG chunk header at byte {pos}")
        clen, ctype = struct.unpack_from(">I4s", raw, pos)
        pos += 8
        if pos + clen + 4 > len(raw):
            raise GlbValidationError(f"{label}: truncated PNG chunk {ctype!r}")
        cdata = raw[pos:pos + clen]
        pos += clen
        crc = struct.unpack_from(">I", raw, pos)[0]
        pos += 4
        if zlib.crc32(ctype + cdata) & 0xFFFFFFFF != crc:
            raise GlbValidationError(f"{label}: PNG CRC mismatch in chunk {ctype!r}")
        if first:
            if ctype != b"IHDR":
                raise GlbValidationError(f"{label}: first PNG chunk is not IHDR")
            first = False
        if ctype == b"IHDR":
            if ihdr is not None or clen != 13:
                raise GlbValidationError(f"{label}: invalid PNG IHDR")
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", cdata)
            if width == 0 or height == 0 or width > 16384 or height > 16384:
                raise GlbValidationError(f"{label}: invalid PNG dimensions {width}x{height}")
            allowed_depth = {0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8}, 4: {8, 16}, 6: {8, 16}}.get(color_type)
            if allowed_depth is None or bit_depth not in allowed_depth:
                raise GlbValidationError(f"{label}: invalid PNG bit depth/color type {bit_depth}/{color_type}")
            if comp != 0 or filt != 0 or interlace not in (0, 1):
                raise GlbValidationError(f"{label}: invalid PNG compression/filter/interlace")
            ihdr = {"width": width, "height": height, "bit_depth": bit_depth, "color_type": color_type, "interlace": interlace}
        elif ctype == b"IDAT":
            idat_parts.append(cdata)
        elif ctype == b"IEND":
            if clen != 0:
                raise GlbValidationError(f"{label}: non-empty PNG IEND")
            seen_iend = True
            break
        if ctype == b"IDAT" and seen_iend:  # pragma: no cover
            break
    if ihdr is None:
        raise GlbValidationError(f"{label}: missing PNG IHDR")
    if not seen_iend:
        raise GlbValidationError(f"{label}: missing PNG IEND")
    if pos != len(raw):
        raise GlbValidationError(f"{label}: trailing {len(raw) - pos} bytes after PNG IEND")
    if not idat_parts:
        raise GlbValidationError(f"{label}: missing PNG IDAT")
    try:
        decompressed = zlib.decompress(b"".join(idat_parts))
    except zlib.error as exc:
        raise GlbValidationError(f"{label}: PNG IDAT zlib stream invalid: {exc}") from exc
    if ihdr["interlace"] == 0:
        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ihdr["color_type"]]
        stride = (ihdr["width"] * channels * ihdr["bit_depth"] + 7) // 8
        expected = ihdr["height"] * (1 + stride)
        if len(decompressed) != expected:
            raise GlbValidationError(
                f"{label}: PNG scanline length {len(decompressed)} != expected {expected} "
                f"for {ihdr['width']}x{ihdr['height']} color_type={ihdr['color_type']}"
            )
    return ihdr


def _validate_glb_structure(j: dict[str, Any], bin_data: bytes, label: str) -> None:
    if not isinstance(j.get("asset"), dict):
        raise GlbValidationError(f"{label}: missing asset object")
    if j["asset"].get("version") != "2.0":
        raise GlbValidationError(f"{label}: unsupported glTF version {j['asset'].get('version')!r}")
    buffers = j.get("buffers")
    if not isinstance(buffers, list) or len(buffers) != 1:
        raise GlbValidationError(f"{label}: expected exactly one GLB buffer, got {type(buffers).__name__}/{len(buffers) if isinstance(buffers, list) else '?'}")
    b0 = buffers[0]
    if not isinstance(b0, dict) or "uri" in b0:
        raise GlbValidationError(f"{label}: buffer must be embedded (no uri)")
    blen = b0.get("byteLength")
    if isinstance(blen, bool) or not isinstance(blen, int) or blen <= 0:
        raise GlbValidationError(f"{label}: invalid buffer byteLength {blen!r}")
    if blen > len(bin_data) or len(bin_data) - blen > 3:
        raise GlbValidationError(f"{label}: BIN chunk length {len(bin_data)} does not match buffer byteLength {blen}")
    bvs = j.get("bufferViews")
    if not isinstance(bvs, list) or not bvs:
        raise GlbValidationError(f"{label}: missing bufferViews")
    for i, bv in enumerate(bvs):
        if not isinstance(bv, dict):
            raise GlbValidationError(f"{label}: bufferView[{i}] is not an object")
        if bv.get("buffer") != 0:
            raise GlbValidationError(f"{label}: bufferView[{i}] references invalid buffer {bv.get('buffer')!r}")
        off = bv.get("byteOffset", 0)
        ln = bv.get("byteLength")
        if isinstance(off, bool) or not isinstance(off, int) or off < 0:
            raise GlbValidationError(f"{label}: bufferView[{i}] invalid byteOffset {off!r}")
        if isinstance(ln, bool) or not isinstance(ln, int) or ln <= 0:
            raise GlbValidationError(f"{label}: bufferView[{i}] invalid byteLength {ln!r}")
        if off + ln > blen:
            raise GlbValidationError(f"{label}: bufferView[{i}] range [{off},{off + ln}) exceeds buffer byteLength {blen}")
        stride = bv.get("byteStride")
        if stride is not None:
            if isinstance(stride, bool) or not isinstance(stride, int) or not (4 <= stride <= 252) or stride % 4 != 0:
                raise GlbValidationError(f"{label}: bufferView[{i}] invalid byteStride {stride!r}")
    accs = j.get("accessors")
    if not isinstance(accs, list) or not accs:
        raise GlbValidationError(f"{label}: missing accessors")
    for i, acc in enumerate(accs):
        if not isinstance(acc, dict):
            raise GlbValidationError(f"{label}: accessor[{i}] is not an object")
        ctype = acc.get("componentType")
        atype = acc.get("type")
        count = acc.get("count")
        if ctype not in COMPONENT_TYPES:
            raise GlbValidationError(f"{label}: accessor[{i}] invalid componentType {ctype!r}")
        if atype not in TYPE_COMPONENTS:
            raise GlbValidationError(f"{label}: accessor[{i}] invalid type {atype!r}")
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise GlbValidationError(f"{label}: accessor[{i}] invalid count {count!r}")
        if acc.get("sparse") is not None:
            raise GlbValidationError(f"{label}: accessor[{i}] sparse accessors are not supported")
        bvi = acc.get("bufferView")
        if isinstance(bvi, bool) or not isinstance(bvi, int) or not (0 <= bvi < len(bvs)):
            raise GlbValidationError(f"{label}: accessor[{i}] invalid bufferView {bvi!r}")
        bv = bvs[bvi]
        off = acc.get("byteOffset", 0)
        if isinstance(off, bool) or not isinstance(off, int) or off < 0:
            raise GlbValidationError(f"{label}: accessor[{i}] invalid byteOffset {off!r}")
        _fmt, csize = COMPONENT_TYPES[ctype]
        ncomp = TYPE_COMPONENTS[atype]
        elem = csize * ncomp
        stride = bv.get("byteStride") or elem
        if stride < elem:
            raise GlbValidationError(f"{label}: accessor[{i}] byteStride {stride} < element size {elem}")
        end = off + (count - 1) * stride + elem
        if end > bv["byteLength"]:
            raise GlbValidationError(
                f"{label}: accessor[{i}] reads [{off},{end}) beyond bufferView[{bvi}] length {bv['byteLength']}"
            )
        if bv.get("byteOffset", 0) + end > blen:
            raise GlbValidationError(f"{label}: accessor[{i}] reads beyond GLB buffer")


def _read_accessor(j: dict[str, Any], bin_data: bytes, index: int, label: str) -> list[tuple]:
    acc = j["accessors"][index]
    fmt, csize = COMPONENT_TYPES[acc["componentType"]]
    ncomp = TYPE_COMPONENTS[acc["type"]]
    count = acc["count"]
    bv = j["bufferViews"][acc["bufferView"]]
    elem = csize * ncomp
    stride = bv.get("byteStride") or elem
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    try:
        if stride == elem:
            chunk = bin_data[base:base + count * elem]
            return list(struct.iter_unpack("<" + fmt * ncomp, chunk))
        out = []
        for i in range(count):
            out.append(struct.unpack_from("<" + fmt * ncomp, bin_data, base + i * stride))
        return out
    except struct.error as exc:
        raise GlbValidationError(f"{label}: cannot decode accessor[{index}]: {exc}") from exc


def parse_glb_bytes(data: bytes, label: str = "<glb>") -> dict[str, Any]:
    """Parse, validate and summarize one GLB (glTF 2.0 binary).

    Validates GLB framing, buffer/bufferView/accessor bounds, triangle indices against
    POSITION counts, material references, texture/image references, embedded PNG integrity
    (signature, chunk CRCs, IHDR, zlib scanlines) and that there are no external URIs.
    """
    if len(data) < 20:
        raise GlbValidationError(f"{label}: file too small ({len(data)} bytes) for GLB")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != GLB_MAGIC:
        raise GlbValidationError(f"{label}: bad GLB magic {magic!r}")
    if version != 2:
        raise GlbValidationError(f"{label}: unsupported GLB version {version}")
    if length != len(data):
        raise GlbValidationError(f"{label}: GLB header length {length} != file size {len(data)}")
    chunks: list[tuple[bytes, bytes]] = []
    off = 12
    while off < length:
        if off + 8 > length:
            raise GlbValidationError(f"{label}: truncated chunk header at byte {off}")
        clen, ctype = struct.unpack_from("<I4s", data, off)
        off += 8
        if off + clen > length:
            raise GlbValidationError(f"{label}: chunk {ctype!r} length {clen} exceeds GLB length")
        chunks.append((ctype, data[off:off + clen]))
        off += clen
    if off != length:
        raise GlbValidationError(f"{label}: chunk framing ends at {off}, expected {length}")
    if len(chunks) < 2 or chunks[0][0] != GLB_CHUNK_JSON:
        raise GlbValidationError(f"{label}: first chunk must be JSON")
    if chunks[1][0] != GLB_CHUNK_BIN:
        raise GlbValidationError(f"{label}: second chunk must be BIN")
    if len(chunks) > 2:
        raise GlbValidationError(f"{label}: unexpected extra GLB chunk {chunks[2][0]!r}")
    try:
        j = json.loads(chunks[0][1].decode("utf-8").rstrip(" \t\r\n\x00"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GlbValidationError(f"{label}: invalid JSON chunk: {exc}") from exc
    if not isinstance(j, dict):
        raise GlbValidationError(f"{label}: JSON chunk root is not an object")
    bin_data = chunks[1][1]
    _validate_glb_structure(j, bin_data, label)

    # Images (embedded PNG bufferViews only; no external/data URIs).
    images_raw = j.get("images", [])
    if not isinstance(images_raw, list):
        raise GlbValidationError(f"{label}: images must be an array")
    images: list[dict[str, Any]] = []
    bvs = j["bufferViews"]
    for i, img in enumerate(images_raw):
        if not isinstance(img, dict):
            raise GlbValidationError(f"{label}: image[{i}] is not an object")
        if "uri" in img:
            raise GlbValidationError(f"{label}: image[{i}] uses external/data uri; embedded PNG required")
        if img.get("mimeType") != "image/png":
            raise GlbValidationError(f"{label}: image[{i}] mimeType {img.get('mimeType')!r} is not image/png")
        bvi = img.get("bufferView")
        if isinstance(bvi, bool) or not isinstance(bvi, int) or not (0 <= bvi < len(bvs)):
            raise GlbValidationError(f"{label}: image[{i}] invalid bufferView {bvi!r}")
        bv = bvs[bvi]
        start = bv.get("byteOffset", 0)
        raw = bin_data[start:start + bv["byteLength"]]
        if len(raw) != bv["byteLength"]:
            raise GlbValidationError(f"{label}: image[{i}] bufferView slice is out of BIN range")
        png = validate_png_bytes(raw, f"{label}:image[{i}]({img.get('name', '')})")
        images.append({
            "index": i,
            "name": img.get("name") or f"image_{i}",
            "mime_type": img["mimeType"],
            "width": png["width"],
            "height": png["height"],
            "bit_depth": png["bit_depth"],
            "color_type": png["color_type"],
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
        })

    # Textures / samplers.
    samplers = j.get("samplers", [])
    if not isinstance(samplers, list):
        raise GlbValidationError(f"{label}: samplers must be an array")
    textures_raw = j.get("textures", [])
    if not isinstance(textures_raw, list):
        raise GlbValidationError(f"{label}: textures must be an array")
    textures: list[dict[str, Any]] = []
    for i, tex in enumerate(textures_raw):
        if not isinstance(tex, dict):
            raise GlbValidationError(f"{label}: texture[{i}] is not an object")
        src = tex.get("source")
        if isinstance(src, bool) or not isinstance(src, int) or not (0 <= src < len(images)):
            raise GlbValidationError(f"{label}: texture[{i}] source {src!r} out of range ({len(images)} images)")
        sampler = tex.get("sampler")
        if sampler is not None and (isinstance(sampler, bool) or not isinstance(sampler, int) or not (0 <= sampler < len(samplers))):
            raise GlbValidationError(f"{label}: texture[{i}] sampler {sampler!r} out of range")
        textures.append({"index": i, "source": src, "image_name": images[src]["name"], "sampler": sampler})

    # Materials and all textureInfo references (including nested extensions).
    materials_raw = j.get("materials", [])
    if not isinstance(materials_raw, list):
        raise GlbValidationError(f"{label}: materials must be an array")

    def collect_texture_refs(node: Any, path: str, out: list[tuple[str, dict[str, Any]]]) -> None:
        if isinstance(node, dict):
            for key, val in node.items():
                if isinstance(val, dict) and key.lower().endswith("texture") and "index" in val:
                    out.append((f"{path}.{key}" if path else key, val))
                else:
                    collect_texture_refs(val, f"{path}.{key}" if path else key, out)
        elif isinstance(node, list):
            for idx, val in enumerate(node):
                collect_texture_refs(val, f"{path}[{idx}]", out)

    materials: list[dict[str, Any]] = []
    seen_materials: set[str] = set()
    for i, mat in enumerate(materials_raw):
        if not isinstance(mat, dict):
            raise GlbValidationError(f"{label}: material[{i}] is not an object")
        name = mat.get("name")
        if not isinstance(name, str) or not name:
            raise GlbValidationError(f"{label}: material[{i}] has no name")
        if name in seen_materials:
            raise GlbValidationError(f"{label}: duplicate material name {name!r}")
        seen_materials.add(name)
        refs: list[tuple[str, dict[str, Any]]] = []
        collect_texture_refs(mat, "", refs)
        norm_refs = []
        for slot, info in refs:
            ti = info.get("index")
            if isinstance(ti, bool) or not isinstance(ti, int) or not (0 <= ti < len(textures)):
                raise GlbValidationError(
                    f"{label}: material[{i}] {name!r} {slot} texture index {ti!r} out of range ({len(textures)} textures)"
                )
            tc = info.get("texCoord", 0)
            if isinstance(tc, bool) or not isinstance(tc, int) or tc < 0:
                raise GlbValidationError(f"{label}: material[{i}] {name!r} {slot} invalid texCoord {tc!r}")
            src = textures[ti]["source"]
            norm_refs.append({
                "slot": slot,
                "texture_index": ti,
                "image_index": src,
                "image_name": images[src]["name"],
            })
        materials.append({"index": i, "name": name, "textures": norm_refs})

    # Meshes / primitives / accessors / material references.
    meshes = j.get("meshes")
    if not isinstance(meshes, list) or not meshes:
        raise GlbValidationError(f"{label}: missing meshes")
    primitives: list[dict[str, Any]] = []
    bounds_min = [float("inf")] * 3
    bounds_max = [float("-inf")] * 3
    triangle_count = 0
    position_count = 0
    indexed_primitives = 0
    for mi, mesh in enumerate(meshes):
        if not isinstance(mesh, dict):
            raise GlbValidationError(f"{label}: mesh[{mi}] is not an object")
        prims = mesh.get("primitives")
        if not isinstance(prims, list) or not prims:
            raise GlbValidationError(f"{label}: mesh[{mi}] has no primitives")
        for pi, prim in enumerate(prims):
            plabel = f"{label}:mesh[{mi}].primitive[{pi}]"
            if not isinstance(prim, dict):
                raise GlbValidationError(f"{plabel} is not an object")
            mode = prim.get("mode", 4)
            if mode != 4:
                raise GlbValidationError(f"{plabel}: unsupported primitive mode {mode!r} (only TRIANGLES=4)")
            attrs = prim.get("attributes")
            if not isinstance(attrs, dict) or not attrs:
                raise GlbValidationError(f"{plabel}: missing attributes")
            if "POSITION" not in attrs:
                raise GlbValidationError(f"{plabel}: missing POSITION attribute")
            pos_idx = attrs["POSITION"]
            if isinstance(pos_idx, bool) or not isinstance(pos_idx, int) or not (0 <= pos_idx < len(j["accessors"])):
                raise GlbValidationError(f"{plabel}: invalid POSITION accessor {pos_idx!r}")
            pos_acc = j["accessors"][pos_idx]
            if pos_acc["type"] != "VEC3" or pos_acc["componentType"] != FLOAT_COMPONENT_TYPE:
                raise GlbValidationError(f"{plabel}: POSITION must be VEC3 FLOAT")
            pcnt = pos_acc["count"]
            # Every vertex attribute must reference a valid accessor with matching count/type.
            for aname, aidx in attrs.items():
                if isinstance(aidx, bool) or not isinstance(aidx, int) or not (0 <= aidx < len(j["accessors"])):
                    raise GlbValidationError(f"{plabel}: attribute {aname} has invalid accessor {aidx!r}")
                aacc = j["accessors"][aidx]
                if aacc["count"] != pcnt:
                    raise GlbValidationError(
                        f"{plabel}: attribute {aname} count {aacc['count']} != POSITION count {pcnt}"
                    )
                if aname == "NORMAL" and (aacc["type"] != "VEC3" or aacc["componentType"] != FLOAT_COMPONENT_TYPE):
                    raise GlbValidationError(f"{plabel}: NORMAL must be VEC3 FLOAT")
                if aname == "TANGENT" and (aacc["type"] != "VEC4" or aacc["componentType"] != FLOAT_COMPONENT_TYPE):
                    raise GlbValidationError(f"{plabel}: TANGENT must be VEC4 FLOAT")
                if aname.startswith("TEXCOORD_") and (
                    aacc["type"] != "VEC2" or aacc["componentType"] not in ({FLOAT_COMPONENT_TYPE} | INTEGER_COMPONENT_TYPES)
                ):
                    raise GlbValidationError(f"{plabel}: {aname} must be VEC2 float/uint")
                if aname in ("COLOR_0", "_UE_COLOR_0") and (
                    aacc["type"] not in ("VEC3", "VEC4")
                    or aacc["componentType"] not in ({FLOAT_COMPONENT_TYPE} | INTEGER_COMPONENT_TYPES)
                ):
                    raise GlbValidationError(f"{plabel}: {aname} must be VEC3/VEC4 float/uint")
            positions = _read_accessor(j, bin_data, pos_idx, label)
            for x, y, z in positions:
                if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
                    raise GlbValidationError(f"{plabel}: non-finite POSITION value")
                if x < bounds_min[0]:
                    bounds_min[0] = x
                if y < bounds_min[1]:
                    bounds_min[1] = y
                if z < bounds_min[2]:
                    bounds_min[2] = z
                if x > bounds_max[0]:
                    bounds_max[0] = x
                if y > bounds_max[1]:
                    bounds_max[1] = y
                if z > bounds_max[2]:
                    bounds_max[2] = z
            # glTF requires POSITION min/max; verify declared bounds agree with the binary data.
            decl_min = pos_acc.get("min")
            decl_max = pos_acc.get("max")
            if decl_min is not None or decl_max is not None:
                if (not isinstance(decl_min, list) or len(decl_min) != 3
                        or not isinstance(decl_max, list) or len(decl_max) != 3
                        or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in decl_min + decl_max)):
                    raise GlbValidationError(f"{plabel}: POSITION accessor min/max must be numeric arrays of 3")
                local_min = [min(v[k] for v in positions) for k in range(3)]
                local_max = [max(v[k] for v in positions) for k in range(3)]
                for k in range(3):
                    tol = 1e-4 * max(1.0, abs(local_min[k]), abs(local_max[k]))
                    if abs(decl_min[k] - local_min[k]) > tol or abs(decl_max[k] - local_max[k]) > tol:
                        raise GlbValidationError(
                            f"{plabel}: POSITION accessor min/max mismatch on axis {k} "
                            f"(declared {decl_min[k]},{decl_max[k]} vs actual {local_min[k]},{local_max[k]})"
                        )
            indexed = False
            if "indices" in prim:
                iidx = prim["indices"]
                if isinstance(iidx, bool) or not isinstance(iidx, int) or not (0 <= iidx < len(j["accessors"])):
                    raise GlbValidationError(f"{plabel}: invalid indices accessor {iidx!r}")
                iacc = j["accessors"][iidx]
                if iacc["type"] != "SCALAR" or iacc["componentType"] not in INDEX_COMPONENT_TYPES:
                    raise GlbValidationError(f"{plabel}: indices must be SCALAR uint8/uint16/uint32")
                icnt = iacc["count"]
                if icnt <= 0 or icnt % 3 != 0:
                    raise GlbValidationError(f"{plabel}: index count {icnt} is not a positive multiple of 3")
                idx_values = [v[0] for v in _read_accessor(j, bin_data, iidx, label)]
                imin, imax = min(idx_values), max(idx_values)
                if imin < 0 or imax >= pcnt:
                    raise GlbValidationError(f"{plabel}: index range [{imin},{imax}] outside POSITION count {pcnt}")
                tris = icnt // 3
                indexed = True
                indexed_primitives += 1
            else:
                if pcnt % 3 != 0:
                    raise GlbValidationError(f"{plabel}: non-indexed POSITION count {pcnt} is not a multiple of 3")
                tris = pcnt // 3
            mat_index = prim.get("material")
            if mat_index is not None:
                if isinstance(mat_index, bool) or not isinstance(mat_index, int) or not (0 <= mat_index < len(materials)):
                    raise GlbValidationError(f"{plabel}: material index {mat_index!r} out of range ({len(materials)} materials)")
                mat_name = materials[mat_index]["name"]
            else:
                mat_name = None
            primitives.append({
                "index": len(primitives),
                "mesh_index": mi,
                "primitive_index": pi,
                "material_index": mat_index,
                "material_name": mat_name,
                "vertex_count": pcnt,
                "triangle_count": tris,
                "index_count": (icnt if indexed else None),
                "indexed": indexed,
                "attributes": sorted(attrs.keys()),
            })
            position_count += pcnt
            triangle_count += tris

    # Basic node/scene reference validation (optional but catches dangling references).
    nodes = j.get("nodes", [])
    if not isinstance(nodes, list):
        raise GlbValidationError(f"{label}: nodes must be an array")
    for ni, node in enumerate(nodes):
        if not isinstance(node, dict):
            raise GlbValidationError(f"{label}: node[{ni}] is not an object")
        if "mesh" in node:
            m = node["mesh"]
            if isinstance(m, bool) or not isinstance(m, int) or not (0 <= m < len(meshes)):
                raise GlbValidationError(f"{label}: node[{ni}] invalid mesh {m!r}")
        for child in node.get("children", []) or []:
            if isinstance(child, bool) or not isinstance(child, int) or not (0 <= child < len(nodes)):
                raise GlbValidationError(f"{label}: node[{ni}] invalid child {child!r}")
    scenes = j.get("scenes", [])
    if not isinstance(scenes, list):
        raise GlbValidationError(f"{label}: scenes must be an array")
    for si, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            raise GlbValidationError(f"{label}: scene[{si}] is not an object")
        for ni in scene.get("nodes", []) or []:
            if isinstance(ni, bool) or not isinstance(ni, int) or not (0 <= ni < len(nodes)):
                raise GlbValidationError(f"{label}: scene[{si}] invalid node {ni!r}")
    if "scene" in j:
        sc = j["scene"]
        if isinstance(sc, bool) or not isinstance(sc, int) or not (0 <= sc < len(scenes)):
            raise GlbValidationError(f"{label}: invalid default scene {sc!r}")

    return {
        "generator": j["asset"].get("generator"),
        "version": j["asset"].get("version"),
        "mesh_count": len(meshes),
        "node_count": len(nodes),
        "scene_count": len(scenes),
        "primitive_count": len(primitives),
        "indexed_primitive_count": indexed_primitives,
        "triangle_count": triangle_count,
        "position_count": position_count,
        "bounds": {"min": bounds_min, "max": bounds_max},
        "primitives": primitives,
        "materials": materials,
        "material_names": [m["name"] for m in materials],
        "textures": textures,
        "texture_count": len(textures),
        "images": images,
        "image_count": len(images),
        "accessor_count": len(j["accessors"]),
        "buffer_view_count": len(bvs),
        "bin_bytes": len(bin_data),
        "material_texture_refs": sum(len(m["textures"]) for m in materials),
    }


# ---------------------------------------------------------------------------
# Material / texture reference normalization
# ---------------------------------------------------------------------------


def normalize_asset_path(object_path: str) -> str:
    """Strip the UE object suffix from an object path: /Game/X/Foo.0 -> /Game/X/Foo."""
    p = str(object_path).strip()
    if not p:
        return p
    head, sep, tail = p.rpartition("/")
    if "." in tail:
        tail = tail.split(".", 1)[0]
    return f"{head}/{tail}" if sep else tail


def parse_object_name(object_name: str) -> tuple[str | None, str]:
    m = re.match(r"^([A-Za-z0-9_]+)'(.*)'$", str(object_name))
    if m:
        return m.group(1), m.group(2)
    return None, str(object_name)


class TextureInventory:
    def __init__(self, doc: dict[str, Any], file_sha256: str):
        self.doc = doc
        self.sha256 = file_sha256
        textures = doc.get("textures")
        if not isinstance(textures, list):
            raise ConversionError("texture inventory: missing 'textures' array")
        self.by_asset_path: dict[str, dict[str, Any]] = {}
        self.by_export_name: dict[str, list[dict[str, Any]]] = {}
        for idx, entry in enumerate(textures):
            if not isinstance(entry, dict) or not isinstance(entry.get("asset_path"), str):
                raise ConversionError(f"texture inventory: textures[{idx}] missing asset_path")
            ap = entry["asset_path"]
            if ap in self.by_asset_path:
                raise ConversionError(f"texture inventory: duplicate asset_path {ap!r}")
            self.by_asset_path[ap] = entry
            name = entry.get("export_name")
            if isinstance(name, str):
                self.by_export_name.setdefault(name, []).append(entry)
        self.summary = doc.get("summary", {})

    @staticmethod
    def _inventory_summary(entry: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": entry.get("status"),
            "asset_class": entry.get("asset_class"),
            "export_class": entry.get("export_class"),
            "width": entry.get("width"),
            "height": entry.get("height"),
            "container_format": entry.get("container_format"),
            "decoded_pixel_format": entry.get("decoded_pixel_format"),
            "mip_count": entry.get("mip_count"),
            "converted_filename": entry.get("converted_filename"),
            "converted_bytes": entry.get("converted_bytes"),
            "size_category": entry.get("size_category"),
        }

    def resolve_reference(self, value: Any, context: str = "texture reference") -> dict[str, Any]:
        """Normalize one UE material texture reference to a uniform shape.

        Accepted real e05 shapes (263 converted materials):
          - ``null`` -> resolution ``null`` (534 references in real data)
          - ``{ObjectName: "Texture2D'T_Foo'", ObjectPath: "/Game/.../T_Foo.0"}``
          - ``{AssetPathName: "/Game/.../T_Foo.T_Foo", SubPathString: ""}`` (FSoftObjectPath)
        """
        if value is None:
            return {
                "reference_format": "null",
                "class": None,
                "name": None,
                "object_name": None,
                "object_path": None,
                "asset_path": None,
                "resolution": "null",
                "inventory": None,
            }
        if not isinstance(value, dict):
            raise ConversionError(f"{context}: reference must be null or an object, got {type(value).__name__}")
        if "ObjectName" in value and "ObjectPath" in value:
            object_name = value.get("ObjectName")
            object_path = value.get("ObjectPath")
            if not isinstance(object_name, str) or not isinstance(object_path, str):
                raise ConversionError(f"{context}: ObjectName/ObjectPath must be strings")
            cls, name = parse_object_name(object_name)
            asset_path = normalize_asset_path(object_path)
            entry = self.by_asset_path.get(asset_path)
            ref: dict[str, Any] = {
                "reference_format": "object_ref",
                "class": cls,
                "name": name,
                "object_name": object_name,
                "object_path": object_path,
                "asset_path": asset_path,
                "resolution": None,
                "inventory": None,
            }
            if entry is not None:
                if cls is None:
                    cls = entry.get("asset_class")
                    ref["class"] = cls
                if not name:
                    ref["name"] = entry.get("export_name")
                ref["resolution"] = "inventory"
                ref["inventory"] = self._inventory_summary(entry)
            elif cls in TEXTURE_CLASSES:
                ref["resolution"] = "missing"
            else:
                ref["resolution"] = "non_texture"
            return ref
        if "AssetPathName" in value:
            raw = value.get("AssetPathName")
            sub = value.get("SubPathString", "")
            if not isinstance(raw, str) or not raw or not isinstance(sub, str):
                raise ConversionError(f"{context}: AssetPathName must be a non-empty string and SubPathString a string")
            if sub:
                raise ConversionError(f"{context}: non-empty SubPathString {sub!r} is not supported")
            path_part = raw.split(":", 1)[0]
            last = path_part.rpartition("/")[2]
            short = last.split(".", 1)[1] if "." in last else ""
            derived_name = short if short and short != "0" else None
            asset_path = normalize_asset_path(path_part)
            entry = self.by_asset_path.get(asset_path)
            ref = {
                "reference_format": "soft_object_path",
                "class": entry.get("asset_class") if entry is not None else None,
                "name": (entry.get("export_name") if entry is not None else None) or derived_name,
                "object_name": raw,
                "object_path": raw,
                "asset_path": asset_path,
                "resolution": "inventory" if entry is not None else "missing",
                "inventory": self._inventory_summary(entry) if entry is not None else None,
            }
            return ref
        raise ConversionError(
            f"{context}: unrecognized reference shape keys={sorted(value.keys())}; "
            "expected null, ObjectName+ObjectPath, or AssetPathName+SubPathString"
        )

    def resolve_ref(self, object_name: str, object_path: str) -> dict[str, Any]:
        """Backward-compatible helper for ObjectName/ObjectPath references."""
        return self.resolve_reference({"ObjectName": object_name, "ObjectPath": object_path})

    def resolve_image_name(self, image_name: str) -> dict[str, Any] | None:
        candidates = self.by_export_name.get(image_name, [])
        if len(candidates) == 1:
            e = candidates[0]
            return {
                "texture_asset_path": e.get("asset_path"),
                "status": e.get("status"),
                "asset_class": e.get("asset_class"),
                "converted_filename": e.get("converted_filename"),
                "width": e.get("width"),
                "height": e.get("height"),
            }
        return None


def _empty_tex_summary() -> dict[str, int]:
    return {
        "slot_references": 0,
        "default_texture_references": 0,
        "total_references": 0,
        "resolved_inventory": 0,
        "extracted": 0,
        "skipped": 0,
        "failed": 0,
        "missing_from_inventory": 0,
        "non_texture_references": 0,
        "null_references": 0,
        "object_references": 0,
        "soft_object_path_references": 0,
    }


def _accumulate_tex_summary(summary: dict[str, int], ref: dict[str, Any], *, default: bool = False) -> None:
    summary["total_references"] += 1
    if default:
        summary["default_texture_references"] += 1
    else:
        summary["slot_references"] += 1
    ref_format = ref.get("reference_format")
    if ref_format == "object_ref":
        summary["object_references"] += 1
    elif ref_format == "soft_object_path":
        summary["soft_object_path_references"] += 1
    res = ref["resolution"]
    if res == "inventory":
        summary["resolved_inventory"] += 1
        st = (ref.get("inventory") or {}).get("status")
        if st == "extracted":
            summary["extracted"] += 1
        elif st == "skipped":
            summary["skipped"] += 1
        else:
            summary["failed"] += 1
    elif res == "missing":
        summary["missing_from_inventory"] += 1
    elif res == "null":
        summary["null_references"] += 1
    else:
        summary["non_texture_references"] += 1


def normalize_material(
    entry: dict[str, Any],
    raw_params: dict[str, Any],
    canonical_path: str,
    textures: TextureInventory,
) -> dict[str, Any]:
    if not isinstance(raw_params, dict):
        raise ConversionError(f"material {entry.get('name')}: params is not an object")
    required = ("BlendMode", "ShadingModel", "Textures", "Colors", "Scalars", "Switches", "Properties",
                "HasTopDiffuse", "HasTopNormals", "HasTopSpecularMasks", "HasTopEmissive",
                "IsTranslucent", "IsNull")
    missing = [k for k in required if k not in raw_params]
    if missing:
        raise ConversionError(f"material {entry.get('name')}: missing parameter key(s): {', '.join(missing)}")

    def req_int(key: str) -> int:
        v = raw_params[key]
        if isinstance(v, bool) or not isinstance(v, int):
            raise ConversionError(f"material {entry.get('name')}: {key} must be an integer, got {v!r}")
        return v

    def req_bool(key: str) -> bool:
        v = raw_params[key]
        if not isinstance(v, bool):
            raise ConversionError(f"material {entry.get('name')}: {key} must be a boolean, got {v!r}")
        return v

    blend_code = req_int("BlendMode")
    shading_code = req_int("ShadingModel")
    if blend_code in BLEND_MODES:
        blend_name, blend_ue, d04_blend, d04_blend_ok = BLEND_MODES[blend_code]
    else:
        blend_name, blend_ue, d04_blend, d04_blend_ok = f"unknown_{blend_code}", f"EBlendMode::{blend_code}", None, False
    if shading_code in SHADING_MODELS:
        shading_name, shading_ue, shading_ok = SHADING_MODELS[shading_code]
    else:
        shading_name, shading_ue, shading_ok = f"unknown_{shading_code}", f"EMaterialShadingModel::{shading_code}", False

    tex_raw = raw_params["Textures"]
    colors_raw = raw_params["Colors"]
    scalars_raw = raw_params["Scalars"]
    switches_raw = raw_params["Switches"]
    props_raw = raw_params["Properties"]
    for name, val in (("Textures", tex_raw), ("Colors", colors_raw), ("Scalars", scalars_raw),
                      ("Switches", switches_raw), ("Properties", props_raw)):
        if not isinstance(val, dict):
            raise ConversionError(f"material {entry.get('name')}: {name} must be an object")

    tex_summary = _empty_tex_summary()
    unique_paths: dict[str, str] = {}  # asset_path -> resolution (texture assets only)
    textures_out: dict[str, Any] = {}
    for slot in sorted(tex_raw.keys()):
        val = tex_raw[slot]
        ref = textures.resolve_reference(val, f"material {entry.get('name')}: Textures[{slot!r}]")
        textures_out[slot] = ref
        _accumulate_tex_summary(tex_summary, ref)
        if ref["resolution"] in ("inventory", "missing"):
            unique_paths[ref["asset_path"]] = ref["resolution"]

    # ReferencedDefaultTextures (Properties) use the same normalized references (nulls kept).
    default_refs_out: list[dict[str, Any]] = []
    if "ReferencedDefaultTextures" in props_raw:
        ref_defaults = props_raw["ReferencedDefaultTextures"]
        if not isinstance(ref_defaults, list):
            raise ConversionError(f"material {entry.get('name')}: ReferencedDefaultTextures must be an array")
        for idx, val in enumerate(ref_defaults):
            ref = textures.resolve_reference(val, f"material {entry.get('name')}: ReferencedDefaultTextures[{idx}]")
            default_refs_out.append(ref)
            _accumulate_tex_summary(tex_summary, ref, default=True)
            if ref["resolution"] in ("inventory", "missing"):
                unique_paths[ref["asset_path"]] = ref["resolution"]

    colors_out: dict[str, Any] = {}
    for cname in sorted(colors_raw.keys()):
        cval = colors_raw[cname]
        if not isinstance(cval, dict):
            raise ConversionError(f"material {entry.get('name')}: Colors[{cname!r}] must be an object")
        item: dict[str, Any] = {}
        for ck, outk in (("R", "r"), ("G", "g"), ("B", "b"), ("A", "a")):
            v = cval.get(ck)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
                raise ConversionError(f"material {entry.get('name')}: Colors[{cname!r}].{ck} is not a finite number")
            item[outk] = float(v)
        if isinstance(cval.get("Hex"), str):
            item["hex"] = cval["Hex"]
        colors_out[cname] = item

    scalars_out: dict[str, float] = {}
    for sname in sorted(scalars_raw.keys()):
        v = scalars_raw[sname]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
            raise ConversionError(f"material {entry.get('name')}: Scalars[{sname!r}] is not a finite number")
        scalars_out[sname] = float(v)

    switches_out: dict[str, bool] = {}
    for sname in sorted(switches_raw.keys()):
        v = switches_raw[sname]
        if not isinstance(v, bool):
            raise ConversionError(f"material {entry.get('name')}: Switches[{sname!r}] is not a boolean")
        switches_out[sname] = v

    def enum_tail(v: Any) -> Any:
        return v.split("::")[-1] if isinstance(v, str) and "::" in v else v

    property_summary: dict[str, Any] = {}
    bpo = props_raw.get("BasePropertyOverrides")
    if bpo is not None:
        if not isinstance(bpo, dict):
            raise ConversionError(f"material {entry.get('name')}: BasePropertyOverrides must be an object")
        bpo_out: dict[str, Any] = {}
        if "BlendMode" in bpo:
            bpo_out["blend_mode"] = enum_tail(bpo["BlendMode"])
        if "ShadingModel" in bpo:
            bpo_out["shading_model"] = enum_tail(bpo["ShadingModel"])
        if "OpacityMaskClipValue" in bpo and isinstance(bpo["OpacityMaskClipValue"], (int, float)) and not isinstance(bpo["OpacityMaskClipValue"], bool):
            bpo_out["opacity_mask_clip_value"] = float(bpo["OpacityMaskClipValue"])
        if "UsageFlags" in bpo and isinstance(bpo["UsageFlags"], int) and not isinstance(bpo["UsageFlags"], bool):
            bpo_out["usage_flags"] = bpo["UsageFlags"]
        property_summary["base_property_overrides"] = bpo_out
    for raw_key, out_key in (
        ("TwoSided", "two_sided"),
        ("MaterialDomain", "material_domain"),
        ("bDisableDepthTest", "disable_depth_test"),
        ("bUseMaterialAttributes", "use_material_attributes"),
        ("BlendableLocation", "blendable_location"),
        ("BlendablePriority", "blendable_priority"),
        ("bIsBlendable", "is_blendable"),
        ("bCanMaskedBeAssumedOpaque", "can_masked_be_assumed_opaque"),
    ):
        if raw_key in props_raw:
            property_summary[out_key] = props_raw[raw_key]

    unique_by_res = {"inventory": 0, "missing": 0}
    for res in unique_paths.values():
        unique_by_res[res] = unique_by_res.get(res, 0) + 1
    tex_summary["unique_texture_assets"] = len(unique_paths)
    tex_summary["unique_resolved_in_inventory"] = unique_by_res["inventory"]
    tex_summary["unique_missing_from_inventory"] = unique_by_res["missing"]

    flags = {
        "has_top_diffuse": req_bool("HasTopDiffuse"),
        "has_top_normals": req_bool("HasTopNormals"),
        "has_top_specular_masks": req_bool("HasTopSpecularMasks"),
        "has_top_emissive": req_bool("HasTopEmissive"),
        "is_translucent": req_bool("IsTranslucent"),
        "is_null": req_bool("IsNull"),
    }
    return {
        "schema": MATERIAL_SCHEMA,
        "name": entry["name"],
        "asset_path": entry["assetPath"],
        "package_path": entry["path"],
        "asset_class": entry["class"],
        "canonical_path": canonical_path,
        "blend_mode": {"code": blend_code, "name": blend_name, "ue_name": blend_ue},
        "shading_model": {"code": shading_code, "name": shading_name, "ue_name": shading_ue},
        "flags": flags,
        "textures": textures_out,
        "referenced_default_textures": default_refs_out,
        "colors": colors_out,
        "scalars": scalars_out,
        "switches": switches_out,
        "properties": props_raw,
        "property_summary": property_summary,
        "texture_summary": tex_summary,
        "runtime": {
            "d04_blend_equivalent": d04_blend,
            "d04_blend_mode_available": d04_blend_ok,
            "d04_shading_supported": shading_ok,
            "requires_alpha_test": blend_code == 1,
            "requires_additive_blend": blend_code == 3,
            "mesh_renderable_now": False,
            "scope_note": (
                "d04/s06 exposes a 2D RGBA8/RGB8 textured-triangle renderer only; no 3D mesh/material "
                "pipeline exists. Parameter metadata is normalized for a future renderer."
            ),
        },
    }


# ---------------------------------------------------------------------------
# Main conversion
# ---------------------------------------------------------------------------


def _manifest_map(manifest: dict[str, Any], key: str) -> dict[str, dict[str, Any]]:
    assets = manifest.get("assets")
    if not isinstance(assets, dict) or not isinstance(assets.get(key), list):
        raise ConversionError(f"extraction manifest: missing assets.{key}")
    out: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(assets[key]):
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("conversion"), dict):
            raise ConversionError(f"extraction manifest: invalid assets.{key}[{idx}]")
        p = item["path"]
        if p in out:
            raise ConversionError(f"extraction manifest: duplicate path {p!r} in assets.{key}")
        out[p] = item["conversion"]
    return out


def _verify_conversion_pair(entry: dict[str, Any], manifest_conv: dict[str, Any] | None, kind: str) -> dict[str, Any]:
    conv = entry.get("conversion")
    if not isinstance(conv, dict):
        raise ConversionError(f"{kind} {entry.get('path')}: inventory conversion missing")
    if manifest_conv is None:
        raise ConversionError(f"{kind} {entry.get('path')}: missing from extraction manifest")
    for field in ("status", "format", "output", "bytes", "sha256", "error"):
        if conv.get(field) != manifest_conv.get(field):
            raise ConversionError(
                f"{kind} {entry.get('path')}: inventory/manifest conversion mismatch for {field}: "
                f"{conv.get(field)!r} != {manifest_conv.get(field)!r}"
            )
    return conv


def _accumulate_resolution_totals(tex_summary: dict[str, int], mesh_summary: dict[str, int] | None = None, *,
                                   counts: dict[str, int]) -> None:
    for k in ("slot_references", "default_texture_references", "total_references", "resolved_inventory",
              "extracted", "skipped", "failed", "missing_from_inventory", "non_texture_references",
              "null_references", "object_references", "soft_object_path_references"):
        counts[k] = counts.get(k, 0) + int(tex_summary.get(k, 0))


def convert(
    cache_root: Path,
    inventory_path: Path,
    texture_inventory_path: Path,
    out_root: Path,
    fragment_path: Path,
    *,
    source_root: str | None = None,
) -> dict[str, Any]:
    cache_root = Path(cache_root).resolve()
    inventory_path = Path(inventory_path).resolve()
    texture_inventory_path = Path(texture_inventory_path).resolve()
    out_root = Path(out_root).resolve()
    fragment_path = Path(fragment_path).resolve()
    if source_root is None:
        source_root = out_root.as_posix()
    if not source_root or not isinstance(source_root, str):
        raise ConversionError("source_root must be a non-empty string")

    manifest_path = cache_root / "extraction_manifest.json"
    manifest, manifest_sha, _ = load_json_file(manifest_path, "e05 extraction manifest")
    if not isinstance(manifest, dict) or manifest.get("schema") != MANIFEST_SCHEMA:
        raise ConversionError(f"{manifest_path}: unexpected schema {manifest.get('schema') if isinstance(manifest, dict) else type(manifest).__name__!r} (expected {MANIFEST_SCHEMA})")
    inv, inv_sha, _ = load_json_file(inventory_path, "model inventory")
    if not isinstance(inv, dict) or inv.get("schema") != MODEL_INVENTORY_SCHEMA:
        raise ConversionError(f"{inventory_path}: unexpected schema {inv.get('schema') if isinstance(inv, dict) else type(inv).__name__!r} (expected {MODEL_INVENTORY_SCHEMA})")
    tex_doc, tex_sha, _ = load_json_file(texture_inventory_path, "texture inventory")
    if not isinstance(tex_doc, dict) or tex_doc.get("schema") != TEXTURE_INVENTORY_SCHEMA:
        raise ConversionError(f"{texture_inventory_path}: unexpected schema {tex_doc.get('schema') if isinstance(tex_doc, dict) else type(tex_doc).__name__!r} (expected {TEXTURE_INVENTORY_SCHEMA})")
    textures = TextureInventory(tex_doc, tex_sha)

    assets = inv.get("assets")
    if not isinstance(assets, dict) or not isinstance(assets.get("staticMeshes"), list) or not isinstance(assets.get("materials"), list):
        raise ConversionError(f"{inventory_path}: missing assets.staticMeshes/materials")
    mesh_entries = assets["staticMeshes"]
    all_material_entries = assets["materials"]
    manifest_meshes = _manifest_map(manifest, "staticMeshes")
    manifest_materials = _manifest_map(manifest, "materials")

    # Material entries with params (Material + MaterialInstanceConstant). MaterialFunction
    # entries have params=None / status=not_applicable and are counted but not emitted.
    material_entries = [m for m in all_material_entries if isinstance(m.get("params"), dict) and m.get("conversion", {}).get("status") == "converted"]
    not_applicable_materials = [m for m in all_material_entries if not (isinstance(m.get("params"), dict) and m.get("conversion", {}).get("status") == "converted")]
    for m in not_applicable_materials:
        if m.get("class") != "MaterialFunction" or m.get("conversion", {}).get("status") != "not_applicable":
            raise ConversionError(f"material {m.get('name')!r}: unexpected non-converted entry class={m.get('class')!r} status={m.get('conversion', {}).get('status')!r}")

    # Assign canonical slugs / logical paths.
    used_slugs: set[str] = set()
    material_slug: dict[str, str] = {}
    material_path_by_package: dict[str, str] = {}
    material_path_by_name: dict[str, str] = {}
    material_by_name: dict[str, dict[str, Any]] = {}
    for m in sorted(material_entries, key=lambda e: e["path"]):
        slug = slugify(m["name"], used_slugs)
        if slug == "index":
            used_slugs.discard(slug)
            slug = slugify(m["name"] + "-material", used_slugs)
        material_slug[m["path"]] = slug
        lpath = f"{MATERIAL_DATA_PREFIX}{slug}"
        if path_problem(lpath):
            raise ConversionError(f"material {m['name']}: generated non-canonical path {lpath!r}: {path_problem(lpath)}")
        material_path_by_package[m["assetPath"]] = lpath
        if m["name"] in material_path_by_name:
            raise ConversionError(f"duplicate material name {m['name']!r} in inventory")
        material_path_by_name[m["name"]] = lpath
        material_by_name[m["name"]] = m
    mesh_slug: dict[str, str] = {}
    used_mesh_slugs: set[str] = set()
    for m in sorted(mesh_entries, key=lambda e: e["path"]):
        slug = slugify(m["name"], used_mesh_slugs)
        mesh_slug[m["path"]] = slug

    # Material payloads.
    material_payloads: dict[str, bytes] = {}
    material_records_by_path: dict[str, dict[str, Any]] = {}
    material_summary = {
        "materials": 0,
        "asset_classes": {},
        "blend_modes": {},
        "shading_models": {},
        "flags": {},
        "runtime": {"d04_blend_modes": {}, "requires_alpha_test": 0, "requires_additive_blend": 0,
                    "d04_shading_supported": 0},
    }
    texture_totals = {
        "slot_references": 0, "default_texture_references": 0, "total_references": 0,
        "resolved_inventory": 0, "extracted": 0, "skipped": 0, "failed": 0,
        "missing_from_inventory": 0, "non_texture_references": 0, "null_references": 0,
        "object_references": 0, "soft_object_path_references": 0,
    }
    unique_tex_res: dict[str, set[str]] = {"inventory": set(), "missing": set()}
    unique_tex_by_status: dict[str, set[str]] = {"extracted": set(), "skipped": set(), "failed": set()}

    for m in sorted(material_entries, key=lambda e: e["path"]):
        lpath = material_path_by_package[m["assetPath"]]
        conv = _verify_conversion_pair(m, manifest_materials.get(m["path"]), "material")
        if conv.get("status") != "converted" or conv.get("format") != "material-params-json" or not isinstance(conv.get("output"), str):
            raise ConversionError(f"material {m['path']}: unexpected conversion record {conv!r}")
        src = cache_root / conv["output"]
        raw = read_bytes(src, f"material source {m['path']}")
        if len(raw) != conv.get("bytes"):
            raise ConversionError(f"material {m['path']}: file size {len(raw)} != manifest bytes {conv.get('bytes')}")
        if sha256_bytes(raw) != conv.get("sha256"):
            raise ConversionError(f"material {m['path']}: sha256 mismatch vs extraction manifest")
        try:
            params = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ConversionError(f"material {m['path']}: invalid params JSON: {exc}") from exc
        if params != m["params"]:
            raise ConversionError(f"material {m['path']}: cache params JSON differs from model_inventory.json params")
        normalized = normalize_material(m, params, lpath, textures)
        payload = canonical_json_bytes(normalized)
        rel = f"{lpath}.json"
        material_payloads[rel] = payload
        rec = {
            "name": normalized["name"],
            "asset_path": normalized["asset_path"],
            "package_path": normalized["package_path"],
            "asset_class": normalized["asset_class"],
            "path": lpath,
            "payload": rel,
            "bytes": len(payload),
            "sha256": sha256_bytes(payload),
            "blend_mode": normalized["blend_mode"],
            "shading_model": normalized["shading_model"],
            "flags": normalized["flags"],
            "texture_summary": normalized["texture_summary"],
            "runtime": normalized["runtime"],
        }
        material_records_by_path[lpath] = rec

        material_summary["materials"] += 1
        cls = normalized["asset_class"]
        material_summary["asset_classes"][cls] = material_summary["asset_classes"].get(cls, 0) + 1
        bn = normalized["blend_mode"]["name"]
        material_summary["blend_modes"][bn] = material_summary["blend_modes"].get(bn, 0) + 1
        sn = normalized["shading_model"]["name"]
        material_summary["shading_models"][sn] = material_summary["shading_models"].get(sn, 0) + 1
        for fk, fv in normalized["flags"].items():
            if fv:
                material_summary["flags"][fk] = material_summary["flags"].get(fk, 0) + 1
        d04b = normalized["runtime"]["d04_blend_equivalent"]
        key = d04b if d04b is not None else "unsupported"
        material_summary["runtime"]["d04_blend_modes"][key] = material_summary["runtime"]["d04_blend_modes"].get(key, 0) + 1
        if normalized["runtime"]["requires_alpha_test"]:
            material_summary["runtime"]["requires_alpha_test"] += 1
        if normalized["runtime"]["requires_additive_blend"]:
            material_summary["runtime"]["requires_additive_blend"] += 1
        if normalized["runtime"]["d04_shading_supported"]:
            material_summary["runtime"]["d04_shading_supported"] += 1
        _accumulate_resolution_totals(normalized["texture_summary"], counts=texture_totals)
        all_refs = list(normalized["textures"].values()) + list(normalized["referenced_default_textures"])
        for ref in all_refs:
            if ref["resolution"] == "inventory":
                ap = ref["asset_path"]
                unique_tex_res["inventory"].add(ap)
                st = (ref.get("inventory") or {}).get("status")
                if st in unique_tex_by_status:
                    unique_tex_by_status[st].add(ap)
            elif ref["resolution"] == "missing":
                unique_tex_res["missing"].add(ref["asset_path"])

    # Material index payload.
    material_index = {
        "schema": MATERIAL_INDEX_SCHEMA,
        "generator": PRODUCER,
        "source": {
            "model_inventory_sha256": inv_sha,
            "extraction_manifest_sha256": manifest_sha,
            "texture_inventory_sha256": tex_sha,
        },
        "summary": {
            **material_summary,
            "texture_references": {
                **texture_totals,
                "unique_inventory_assets": len(unique_tex_res["inventory"]),
                "unique_extracted_assets": len(unique_tex_by_status["extracted"]),
                "unique_skipped_assets": len(unique_tex_by_status["skipped"]),
                "unique_failed_assets": len(unique_tex_by_status["failed"]),
                "unique_missing_assets": len(unique_tex_res["missing"]),
                "unique_texture_assets": len(unique_tex_res["inventory"]) + len(unique_tex_res["missing"]),
            },
            "material_functions_not_applicable": len(not_applicable_materials),
        },
        "materials": [material_records_by_path[p] for p in sorted(material_records_by_path)],
        "by_name": {name: material_path_by_name[name] for name in sorted(material_path_by_name)},
        "by_asset_path": {material_by_name[name]["assetPath"]: material_path_by_name[name]
                          for name in sorted(material_by_name, key=lambda n: material_by_name[n]["assetPath"])},
    }
    material_index_bytes = canonical_json_bytes(material_index)
    material_index_rel = f"{MATERIAL_INDEX_PATH}.json"

    # Meshes.
    catalog_meshes: list[dict[str, Any]] = []
    mesh_entries_out: dict[str, dict[str, Any]] = {}
    mesh_totals = {
        "count": 0, "primitives": 0, "indexed_primitives": 0,
        "triangles": 0, "position_vertices": 0, "inventory_vertices": 0,
        "glb_bytes": 0, "embedded_images": 0, "embedded_image_bytes": 0,
        "unique_embedded_images": 0, "material_bindings": 0,
        "game_material_bindings": 0, "engine_default_bindings": 0, "null_slot_bindings": 0,
        "inventory_slots": 0, "inventory_game_slots": 0, "inventory_engine_slots": 0, "inventory_null_slots": 0,
        "unique_referenced_game_materials": 0, "bounds_match_inventory_raw_lod": 0,
        "inventory_multi_lod_meshes": 0, "inventory_vertex_count_diff_meshes": 0,
    }
    unique_embedded_image_names: set[str] = set()
    referenced_game_materials: set[str] = set()
    all_image_resolution = {"resolved": 0, "unresolved": 0, "ambiguous": 0, "dimension_mismatch": 0}
    all_gltf_material_names: set[str] = set()
    image_inventory_check: list[dict[str, Any]] = []

    for m in sorted(mesh_entries, key=lambda e: e["path"]):
        conv = _verify_conversion_pair(m, manifest_meshes.get(m["path"]), "staticMesh")
        if conv.get("status") != "converted" or conv.get("format") != "gltf2" or not isinstance(conv.get("output"), str):
            raise ConversionError(f"mesh {m['path']}: unexpected conversion record {conv!r}")
        src_path = cache_root / conv["output"]
        raw = read_bytes(src_path, f"mesh GLB {m['path']}")
        if len(raw) != conv.get("bytes"):
            raise ConversionError(f"mesh {m['path']}: GLB size {len(raw)} != manifest bytes {conv.get('bytes')}")
        glb_sha = sha256_bytes(raw)
        if glb_sha != conv.get("sha256"):
            raise ConversionError(f"mesh {m['path']}: GLB sha256 mismatch vs extraction manifest")
        try:
            info = parse_glb_bytes(raw, label=m["name"])
        except GlbValidationError as exc:
            raise ConversionError(f"mesh {m['path']}: GLB validation failed: {exc}") from exc
        if info["triangle_count"] != m.get("triangles"):
            raise ConversionError(
                f"mesh {m['path']}: GLB triangles {info['triangle_count']} != inventory triangles {m.get('triangles')}"
            )

        # Inventory slot resolution (125 slots: 109 game material, 14 WorldGridMaterial engine, 2 null).
        slots_out: list[dict[str, Any]] = []
        inv_slot_material_names: list[str | None] = []
        null_placeholder_names: list[str] = []
        for slot in m.get("materials", []):
            sname = slot.get("slot")
            mat_name = slot.get("material")
            pkg = slot.get("package")
            inv_slot_material_names.append(mat_name)
            if mat_name is None:
                slurp = {
                    "slot": sname, "material": None, "package": None, "class": None,
                    "resolution": "null_slot", "entry_path": None,
                }
                slots_out.append(slurp)
                mesh_totals["inventory_null_slots"] += 1
            elif pkg in material_path_by_package:
                slurp = {
                    "slot": sname, "material": mat_name, "package": pkg,
                    "class": material_by_name[mat_name]["class"] if mat_name in material_by_name else slot.get("class"),
                    "resolution": "game_material",
                    "entry_path": material_path_by_package[pkg],
                }
                slots_out.append(slurp)
                mesh_totals["inventory_game_slots"] += 1
                referenced_game_materials.add(pkg)
            elif isinstance(pkg, str) and pkg.startswith("/Engine/"):
                slurp = {
                    "slot": sname, "material": mat_name, "package": pkg,
                    "class": slot.get("class"), "resolution": "engine_default", "entry_path": None,
                }
                slots_out.append(slurp)
                mesh_totals["inventory_engine_slots"] += 1
            else:
                raise ConversionError(
                    f"mesh {m['path']}: material slot {sname!r} references unknown material package {pkg!r} ({mat_name!r})"
                )

        # Resolve GLB materials against game materials, engine defaults, or null-slot placeholders.
        glb_material_bindings: list[dict[str, Any]] = []
        game_material_paths_for_mesh: list[str] = []
        engine_names = {s["material"] for s in slots_out if s["resolution"] == "engine_default"}
        for mat_name in info["material_names"]:
            all_gltf_material_names.add(mat_name)
            if mat_name in material_by_name and material_by_name[mat_name]["assetPath"] in material_path_by_package:
                me = material_by_name[mat_name]
                entry_path = material_path_by_package[me["assetPath"]]
                binding = {
                    "name": mat_name, "resolution": "game_material",
                    "asset_path": me["assetPath"], "package_path": me["path"],
                    "class": me["class"], "entry_path": entry_path,
                }
                game_material_paths_for_mesh.append(entry_path)
                mesh_totals["game_material_bindings"] += 1
            elif mat_name in engine_names or (mat_name in {s["material"] for s in slots_out if s["resolution"] == "engine_default"}):
                binding = {
                    "name": mat_name, "resolution": "engine_default", "asset_path": None,
                    "package_path": None, "class": "Material", "entry_path": None,
                }
                mesh_totals["engine_default_bindings"] += 1
            else:
                # Two slots are serialized null in UE and exported as placeholder names lambert1/lambert3.
                if any(s["resolution"] == "null_slot" for s in slots_out) and mat_name not in material_by_name:
                    binding = {
                        "name": mat_name, "resolution": "null_slot", "asset_path": None,
                        "package_path": None, "class": None, "entry_path": None,
                    }
                    mesh_totals["null_slot_bindings"] += 1
                    null_placeholder_names.append(mat_name)
                else:
                    raise ConversionError(
                        f"mesh {m['path']}: GLB material {mat_name!r} does not resolve to a game material, "
                        f"engine default, or inventory null slot"
                    )
            glb_material_bindings.append(binding)
        # Consistency: every inventory slot resolution must be represented in GLB bindings/materials.
        # (Three meshes collapse duplicate material slots in GLB; null slots export placeholders.)
        extra_inventory_slots = []
        glb_names_set = set(info["material_names"])
        for s in slots_out:
            if s["resolution"] == "game_material" and s["material"] not in glb_names_set:
                extra_inventory_slots.append({"slot": s["slot"], "material": s["material"], "reason": "duplicate slot collapsed by exporter"})
            elif s["resolution"] == "engine_default" and s["material"] not in glb_names_set:
                extra_inventory_slots.append({"slot": s["slot"], "material": s["material"], "reason": "unused slot"})

        # Cross-check bounds against inventory (UEx,UEy,UEz cm -> glTF (x,z,y) m).
        inv_bounds = m.get("bounds") or {}
        bmin = inv_bounds.get("min")
        bmax = inv_bounds.get("max")
        bounds_match = None
        if isinstance(bmin, list) and len(bmin) == 3 and isinstance(bmax, list) and len(bmax) == 3:
            exp_min = [float(bmin[0]) * 0.01, float(bmin[2]) * 0.01, float(bmin[1]) * 0.01]
            exp_max = [float(bmax[0]) * 0.01, float(bmax[2]) * 0.01, float(bmax[1]) * 0.01]
            err = max(
                max(abs(info["bounds"]["min"][k] - exp_min[k]), abs(info["bounds"]["max"][k] - exp_max[k]))
                for k in range(3)
            )
            bounds_match = err <= 1e-4
            if bounds_match:
                mesh_totals["bounds_match_inventory_raw_lod"] += 1
            elif int(m.get("rawLods", 1)) > 1:
                # Multi-LOD meshes can export a lower LOD whose extents differ from raw LOD0.
                pass
            else:
                raise ConversionError(
                    f"mesh {m['path']}: GLB bounds do not match inventory bounds (max error {err:.6g})"
                )
        if int(m.get("rawLods", 1)) > 1:
            mesh_totals["inventory_multi_lod_meshes"] += 1
        if info["position_count"] != m.get("vertices"):
            mesh_totals["inventory_vertex_count_diff_meshes"] += 1

        # Embedded image resolution against e01 texture inventory (unique export_name).
        images_out: list[dict[str, Any]] = []
        for img in info["images"]:
            unique_embedded_image_names.add(img["name"])
            entry = textures.resolve_image_name(img["name"])
            if entry is not None:
                dim_match = (entry.get("width") == img["width"] and entry.get("height") == img["height"])
                all_image_resolution["resolved"] += 1
                if not dim_match:
                    all_image_resolution["dimension_mismatch"] += 1
                images_out.append({
                    **img,
                    "texture_asset_path": entry["texture_asset_path"],
                    "texture_inventory_status": entry["status"],
                    "texture_inventory_class": entry["asset_class"],
                    "texture_inventory_converted_filename": entry["converted_filename"],
                    "dimension_match": dim_match,
                })
                image_inventory_check.append({
                    "name": img["name"], "asset_path": entry["texture_asset_path"], "status": entry["status"],
                    "dimension_match": dim_match,
                })
            else:
                # Ambiguous vs truly unresolved.
                candidates = textures.by_export_name.get(img["name"], [])
                resolution = "ambiguous" if len(candidates) > 1 else "unresolved"
                all_image_resolution[resolution] += 1
                images_out.append({
                    **img, "texture_asset_path": None, "texture_inventory_status": None,
                    "texture_inventory_class": None, "texture_inventory_converted_filename": None,
                    "dimension_match": None,
                })

        slug = mesh_slug[m["path"]]
        lpath = f"{STATIC_MODEL_PREFIX}{slug}"
        if path_problem(lpath):
            raise ConversionError(f"mesh {m['name']}: generated non-canonical path {lpath!r}: {path_problem(lpath)}")
        rel = f"{lpath}.glb"
        deps = sorted(set(game_material_paths_for_mesh))
        # Payload is byte-identical to the e05 GLB.
        payload_dest = out_root / rel
        write_if_changed(payload_dest, raw)
        mesh_entries_out[lpath] = {
            "path": lpath,
            "type": "raw",
            "format": "glb",
            "source": rel,
            "residency": "ondemand",
            "priority": 160,
            "codec": "none",
            "raw_size": len(raw),
            "sha256": glb_sha,
            "deps": deps,
            "meta": {"category": "model_glb"},
        }
        mesh_record = {
            "name": m["name"],
            "asset_path": m["assetPath"],
            "package_path": m["path"],
            "path": lpath,
            "payload": rel,
            "format": "glb",
            "bytes": len(raw),
            "sha256": glb_sha,
            "gltf_generator": info["generator"],
            "gltf_version": info["version"],
            "primitive_count": info["primitive_count"],
            "triangle_count": info["triangle_count"],
            "position_count": info["position_count"],
            "inventory_vertex_count": m.get("vertices"),
            "inventory_triangles": m.get("triangles"),
            "inventory_raw_lods": m.get("rawLods"),
            "inventory_lod_triangles": m.get("lodTriangles"),
            "bounds": info["bounds"],
            "bounds_unit": "m",
            "bounds_up_axis": "+y",
            "inventory_bounds_ue_cm": inv_bounds,
            "bounds_match_inventory_raw_lod": bounds_match,
            "indexed": info["indexed_primitive_count"] == info["primitive_count"],
            "primitives": info["primitives"],
            "materials": glb_material_bindings,
            "slots": slots_out,
            "extra_inventory_slots": extra_inventory_slots,
            "images": images_out,
            "texture_count": info["texture_count"],
            "image_count": info["image_count"],
            "material_texture_refs": info["material_texture_refs"],
            "deps": deps,
        }
        catalog_meshes.append(mesh_record)
        mesh_totals["count"] += 1
        mesh_totals["primitives"] += info["primitive_count"]
        mesh_totals["indexed_primitives"] += info["indexed_primitive_count"]
        mesh_totals["triangles"] += info["triangle_count"]
        mesh_totals["position_vertices"] += info["position_count"]
        mesh_totals["glb_bytes"] += len(raw)
        mesh_totals["embedded_images"] += info["image_count"]
        mesh_totals["embedded_image_bytes"] += sum(im["bytes"] for im in info["images"])
        mesh_totals["material_bindings"] += len(glb_material_bindings)
        mesh_totals["inventory_slots"] += len(slots_out)

    mesh_totals["unique_embedded_images"] = len(unique_embedded_image_names)
    mesh_totals["unique_referenced_game_materials"] = len(referenced_game_materials)
    mesh_totals["inventory_vertices"] = sum(int(m.get("vertices", 0)) for m in mesh_entries)

    catalog = {
        "schema": CATALOG_SCHEMA,
        "generator": PRODUCER,
        "source": {
            "model_inventory_sha256": inv_sha,
            "extraction_manifest_sha256": manifest_sha,
            "texture_inventory_sha256": tex_sha,
        },
        "runtime_scope": RUNTIME_SCOPE,
        "summary": {
            "meshes": mesh_totals,
            "materials": {
                **material_summary,
                "material_functions_not_applicable": len(not_applicable_materials),
                "texture_references": {
                    **texture_totals,
                    "unique_inventory_assets": len(unique_tex_res["inventory"]),
                    "unique_extracted_assets": len(unique_tex_by_status["extracted"]),
                    "unique_skipped_assets": len(unique_tex_by_status["skipped"]),
                    "unique_failed_assets": len(unique_tex_by_status["failed"]),
                    "unique_missing_assets": len(unique_tex_res["missing"]),
                    "unique_texture_assets": len(unique_tex_res["inventory"]) + len(unique_tex_res["missing"]),
                },
            },
            "embedded_images": all_image_resolution,
            "gltf_material_names_seen": len(all_gltf_material_names),
        },
        "meshes": sorted(catalog_meshes, key=lambda r: r["path"]),
    }
    catalog_bytes = canonical_json_bytes(catalog)
    catalog_rel = f"{CATALOG_PATH}.json"

    # Write data payloads (material files, index, catalog).
    for rel, payload in material_payloads.items():
        write_if_changed(out_root / rel, payload)
    write_if_changed(out_root / material_index_rel, material_index_bytes)
    write_if_changed(out_root / catalog_rel, catalog_bytes)

    # Build fragment entries.
    entries: list[dict[str, Any]] = []
    entries.extend(mesh_entries_out.values())
    for lpath in sorted(material_records_by_path):
        rec = material_records_by_path[lpath]
        entries.append({
            "path": lpath,
            "type": "data",
            "format": "json",
            "source": rec["payload"],
            "residency": "ondemand",
            "priority": 180,
            "codec": "auto",
            "raw_size": rec["bytes"],
            "sha256": rec["sha256"],
            "meta": {"dataset": "model_material", "encoding": "utf-8", "schema": MATERIAL_SCHEMA},
        })
    entries.append({
        "path": MATERIAL_INDEX_PATH,
        "type": "data",
        "format": "json",
        "source": material_index_rel,
        "residency": "preload",
        "priority": 120,
        "codec": "auto",
        "raw_size": len(material_index_bytes),
        "sha256": sha256_bytes(material_index_bytes),
        "meta": {"dataset": "model_materials_index", "encoding": "utf-8", "schema": MATERIAL_INDEX_SCHEMA},
    })
    entries.append({
        "path": CATALOG_PATH,
        "type": "data",
        "format": "json",
        "source": catalog_rel,
        "residency": "preload",
        "priority": 110,
        "codec": "auto",
        "raw_size": len(catalog_bytes),
        "sha256": sha256_bytes(catalog_bytes),
        "meta": {"dataset": "model_catalog", "encoding": "utf-8", "schema": CATALOG_SCHEMA},
    })
    entries.sort(key=lambda e: e["path"])
    seen_paths: set[str] = set()
    for e in entries:
        prob = path_problem(e["path"])
        if prob:
            raise ConversionError(f"fragment entry {e['path']!r}: non-canonical path: {prob}")
        if e["path"] in seen_paths:
            raise ConversionError(f"fragment duplicate path {e['path']!r}")
        seen_paths.add(e["path"])
        for dep in e.get("deps", []):
            if dep not in seen_paths and dep not in {x["path"] for x in entries}:
                raise ConversionError(f"fragment entry {e['path']!r}: missing dependency {dep!r}")

    fragment = {
        "schema": FRAGMENT_SCHEMA,
        "producer": PRODUCER,
        "source_root": source_root,
        "notes": (
            "x08 static meshes/materials from e05 cache; current d04/s06 runtime is 2D-only, "
            "so GLBs are staged raw assets for a future 3D renderer (see catalog runtime_scope)"
        ),
        "entries": entries,
    }
    fragment_bytes = canonical_json_bytes(fragment)
    write_if_changed(fragment_path, fragment_bytes)

    # Prune stale payload files we own so reruns are exact.
    def prune(directory: Path, expected: set[str], suffixes: tuple[str, ...]) -> None:
        if not directory.is_dir():
            return
        for child in directory.iterdir():
            if child.is_file() and child.name not in expected and child.name.lower().endswith(suffixes):
                try:
                    child.unlink()
                except OSError:
                    pass

    prune(out_root / "models" / "static", {Path(r["payload"]).name for r in catalog_meshes}, (".glb",))
    prune(out_root / "data" / "models" / "materials",
          {Path(r["payload"]).name for r in material_records_by_path.values()} | {Path(material_index_rel).name},
          (".json",))

    mesh_payload_bytes = sum(e["raw_size"] for e in entries if e["type"] == "raw")
    data_payload_bytes = sum(e["raw_size"] for e in entries if e["type"] == "data")
    material_json_bytes = sum(r["bytes"] for r in material_records_by_path.values())
    summary = {
        "ok": True,
        "cache_root": str(cache_root),
        "out_root": str(out_root),
        "fragment": str(fragment_path),
        "fragment_source_root": source_root,
        "fragment_bytes": len(fragment_bytes),
        "fragment_sha256": sha256_bytes(fragment_bytes),
        "entries": {
            "total": len(entries),
            "raw": sum(1 for e in entries if e["type"] == "raw"),
            "data": sum(1 for e in entries if e["type"] == "data"),
            "by_type_format": {
                "raw/glb": sum(1 for e in entries if e["type"] == "raw" and e["format"] == "glb"),
                "data/json": sum(1 for e in entries if e["type"] == "data" and e["format"] == "json"),
            },
            "by_residency": {
                res: sum(1 for e in entries if e["residency"] == res)
                for res in sorted({e["residency"] for e in entries})
            },
            "mesh_payload_bytes": mesh_payload_bytes,
            "data_payload_bytes": data_payload_bytes,
            "total_payload_bytes": mesh_payload_bytes + data_payload_bytes,
        },
        "payloads": {
            "mesh_glbs": len(catalog_meshes),
            "mesh_glb_bytes": mesh_payload_bytes,
            "material_json_files": len(material_records_by_path),
            "material_json_bytes": material_json_bytes,
            "materials_index_bytes": len(material_index_bytes),
            "materials_index_sha256": sha256_bytes(material_index_bytes),
            "catalog_bytes": len(catalog_bytes),
            "catalog_sha256": sha256_bytes(catalog_bytes),
        },
        "meshes": mesh_totals,
        "materials": material_index["summary"],
        "embedded_images": all_image_resolution,
        "glb_validation": {
            "files": mesh_totals["count"],
            "primitives": mesh_totals["primitives"],
            "indexed_primitives": mesh_totals["indexed_primitives"],
            "triangles_verified": mesh_totals["triangles"],
            "embedded_pngs_verified": mesh_totals["embedded_images"],
            "embedded_png_bytes": mesh_totals["embedded_image_bytes"],
            "unique_embedded_pngs": mesh_totals["unique_embedded_images"],
            "external_uris": 0,
        },
        "runtime_scope": RUNTIME_SCOPE,
    }
    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Convert e05 mesh GLBs + material JSON into runtime assets (x08)")
    p.add_argument("--cache-root", default=str(DEFAULT_CACHE_ROOT),
                   help="e05 cache root containing extraction_manifest.json, meshes/, materials/")
    p.add_argument("--inventory", default=str(DEFAULT_INVENTORY), help="e05 model_inventory.json")
    p.add_argument("--texture-inventory", default=str(DEFAULT_TEXTURE_INVENTORY),
                   help="e01 texture_inventory.json for reference resolution")
    p.add_argument("--out-root", default=None,
                   help="runtime payload directory (default: <cache-root>/runtime)")
    p.add_argument("--fragment", default=str(DEFAULT_FRAGMENT), help="output dg.asset-fragment/1 JSON")
    p.add_argument("--source-root", default=None,
                   help="source_root recorded in the fragment (default: --out-root as POSIX path)")
    p.add_argument("--summary", default=None, help="optional path to write the JSON conversion summary")
    p.add_argument("--json", action="store_true", help="print machine-readable summary JSON")
    p.add_argument("--quiet", action="store_true", help="suppress the human-readable summary")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cache_root = Path(args.cache_root)
    out_root = Path(args.out_root) if args.out_root else cache_root / "runtime"
    try:
        summary = convert(
            cache_root=cache_root,
            inventory_path=Path(args.inventory),
            texture_inventory_path=Path(args.texture_inventory),
            out_root=out_root,
            fragment_path=Path(args.fragment),
            source_root=args.source_root,
        )
    except ConversionError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if args.summary:
        sp = Path(args.summary)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_bytes(canonical_json_bytes(summary))
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2))
    elif not args.quiet:
        print(f"x08 convert_models: {summary['meshes']['count']} meshes ({summary['meshes']['triangles']} tris), "
              f"{summary['materials']['materials']} materials, {summary['entries']['total']} fragment entries")
        print(f"  fragment: {summary['fragment']} ({summary['fragment_bytes']} bytes, sha256 {summary['fragment_sha256']})")
        print(f"  payloads: {summary['entries']['mesh_payload_bytes']} GLB bytes + "
              f"{summary['entries']['data_payload_bytes']} data bytes in {summary['out_root']}")
        tr = summary['materials']['texture_references']
        print(f"  textures: {tr['total_references']} refs ({tr['unique_texture_assets']} unique), "
              f"inventory={tr['unique_inventory_assets']}, extracted={tr['unique_extracted_assets']}, "
              f"skipped={tr['unique_skipped_assets']}, missing={tr['unique_missing_assets']}, "
              f"non_texture={tr['non_texture_references']}")
        print("  runtime scope: d04/s06 2D-only renderer; models_renderable_now=false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
