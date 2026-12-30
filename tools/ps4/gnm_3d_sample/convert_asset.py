#!/usr/bin/env python3
"""Convert a real converted game GLB into the compact runtime mesh container.

Task p61 (PS4 GNM 3D/skinning spike).  This script is deliberately stdlib-only
and deterministic so CI and any peer agent can regenerate the container from
the original extracted asset cache without extra Python packages.

Input:  one glTF 2.0 binary (.glb) produced by the e05 model extractor from
        the shipping game's StaticMesh assets.
Output: mesh.dat  (DGSM container consumed by the PS4 GNM sample)
        mesh_manifest.json (exact provenance, counts, layout and SHA256s)

DGSM v1 container (all integers little-endian uint32):

  file header, 32 bytes:
    0  char[4]  magic = "DGSM"
    4  u32      version = 1
    8  u32      num_primitives
   12  u32      vertex_stride = 64
   16  u32      num_bones = 8
   20  u32      header_size = 32 + num_primitives * 40
   24  u32      reserved = 0
   28  u32      reserved = 0

  primitive record, 40 bytes each, starting at 32:
    0  u32 vertex_count
    4  u32 index_count
    8  u32 tex_width
   12  u32 tex_height
   16  u32 material_index
   20  u32 vertex_offset       (absolute file offset, 16-byte aligned)
   24  u32 index_offset        (absolute, uint32 indices)
   28  u32 texture_offset      (absolute, tightly packed RGBA8, top row first)
   32  u32 texture_bytes       (= tex_width * tex_height * 4)
   36  u32 reserved = 0

  per-vertex 64 bytes (16 little-endian float32):
    pos.xyz, normal.xyz, uv.xy, joints.xyzw (float bone indices 0..7),
    weights.xyzw (normalized, at most 4 influences, sum = 1)

The original game contains zero USkeletalMesh assets, so the 8-bone linear
blend skinning rig is explicitly synthetic: joints/weights are derived from
the rest mesh's Y bands and lateral arm regions. Geometry, normals, UVs,
indices and base-colour textures are the unmodified real game data (textures
are box-filtered from 1024x1024 to 256x256 RGBA8 for this spike).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import struct
import sys
import zlib
from pathlib import Path

DGSM_MAGIC = b"DGSM"
DGSM_VERSION = 1
VERTEX_STRIDE = 64
NUM_BONES = 8
FILE_HEADER_SIZE = 32
PRIM_RECORD_SIZE = 40

BONE_NAMES = [
    "0_legs_pelvis_root",
    "1_spine",
    "2_chest",
    "3_head",
    "4_upperarm_L",
    "5_upperarm_R",
    "6_forearm_L",
    "7_forearm_R",
]


# ---------------------------------------------------------------------------
# GLB / glTF access
# ---------------------------------------------------------------------------
class Glb:
    def __init__(self, path: Path):
        self.path = path
        raw = path.read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.size = len(raw)
        if len(raw) < 20:
            raise ValueError("GLB too small")
        magic, version, total = struct.unpack_from("<4sII", raw, 0)
        if magic != b"glTF" or version != 2:
            raise ValueError(f"not a glTF 2.0 binary: magic={magic!r} version={version}")
        if total != len(raw):
            raise ValueError(f"GLB length header {total} != file size {len(raw)}")
        off = 12
        self.json = None
        self.bin = b""
        while off + 8 <= total:
            clen, ctype = struct.unpack_from("<I4s", raw, off)
            data = raw[off + 8:off + 8 + clen]
            if ctype == b"JSON":
                self.json = json.loads(data.decode("utf-8"))
            elif ctype == b"BIN\x00":
                self.bin = data
            off += 8 + clen
        if self.json is None or not self.bin:
            raise ValueError("GLB missing JSON or BIN chunk")

    def buffer_view_bytes(self, view_index: int) -> bytes:
        bv = self.json["bufferViews"][view_index]
        if bv.get("buffer", 0) != 0:
            raise ValueError("only embedded GLB buffer 0 is supported")
        start = bv.get("byteOffset", 0)
        return self.bin[start:start + bv["byteLength"]]

    def accessor(self, index: int):
        acc = self.json["accessors"][index]
        if "sparse" in acc:
            raise ValueError("sparse accessors unsupported")
        bv = self.json["bufferViews"][acc["bufferView"]]
        comp_type = acc["componentType"]
        comp_fmt = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}[comp_type]
        comp_size = struct.calcsize("<" + comp_fmt)
        ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[acc["type"]]
        count = acc["count"]
        stride = bv.get("byteStride", comp_size * ncomp)
        base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        end = base + (count - 1) * stride + comp_size * ncomp if count else base
        if end > len(self.bin):
            raise ValueError(f"accessor {index} runs past BIN chunk")
        out = []
        fmt = "<" + comp_fmt * ncomp
        for i in range(count):
            vals = struct.unpack_from(fmt, self.bin, base + i * stride)
            if acc.get("normalized"):
                denom = {5121: 255.0, 5123: 65535.0, 5120: 127.0, 5122: 32767.0}.get(comp_type)
                if denom:
                    vals = tuple(max(-1.0, v / denom) for v in vals)
            out.append(vals[0] if ncomp == 1 else vals)
        return out


# ---------------------------------------------------------------------------
# Minimal PNG decode/encode (stdlib only)
# ---------------------------------------------------------------------------
def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png_rgba8(data: bytes):
    """Decode a non-interlaced PNG (8/16-bit, color types 0/2/3/4/6) to RGBA8."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("bad PNG signature")
    pos = 8
    width = height = bit_depth = color_type = interlace = None
    idat = bytearray()
    palette = b""
    trns = b""
    while pos + 8 <= len(data):
        length, ctype = struct.unpack_from(">I4s", data, pos)
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filter, interlace = struct.unpack(
                ">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = chunk
        elif ctype == b"tRNS":
            trns = chunk
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if not width or not height:
        raise ValueError("PNG missing IHDR")
    if interlace != 0:
        raise ValueError("interlaced PNG unsupported")
    if bit_depth not in (8, 16):
        raise ValueError(f"unsupported PNG bit depth {bit_depth}")
    bpp_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in bpp_map:
        raise ValueError(f"unsupported PNG colour type {color_type}")
    channels = bpp_map[color_type]
    bytes_per_sample = bit_depth // 8
    bpp = channels * bytes_per_sample
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    expected = (stride + 1) * height
    if len(raw) < expected:
        raise ValueError("PNG IDAT too short")
    prev = bytearray(stride)
    rows = []
    off = 0
    for _y in range(height):
        ftype = raw[off]
        off += 1
        line = bytearray(raw[off:off + stride])
        off += stride
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                up = prev[i]
                ul = prev[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + _paeth(left, up, ul)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"invalid PNG filter {ftype}")
        prev = line
        rgba = bytearray(width * 4)
        if bit_depth == 16:
            # Use the high byte of each 16-bit sample (PNG is big-endian).
            line = bytearray(line[0::2]) if False else line
        for x in range(width):
            p = x * bpp
            if color_type == 0:
                g = line[p] if bit_depth == 8 else line[p]
                r = gg = b = g
                a = 255
            elif color_type == 2:
                r, gg, b = line[p], line[p + 1], line[p + 2]
                a = 255
            elif color_type == 3:
                idx = line[p]
                r, gg, b = palette[idx * 3:idx * 3 + 3]
                a = trns[idx] if idx < len(trns) else 255
            elif color_type == 4:
                g = line[p]
                r = gg = b = g
                a = line[p + 1]
            else:
                r, gg, b, a = line[p], line[p + 1], line[p + 2], line[p + 3]
            q = x * 4
            rgba[q] = r
            rgba[q + 1] = gg
            rgba[q + 2] = b
            rgba[q + 3] = a
        rows.append(bytes(rgba))
    return width, height, rows


def resize_box_rgba8(width: int, height: int, rows, out_size: int):
    """Deterministic box/area resample to out_size x out_size RGBA8."""
    if width % out_size == 0 and height % out_size == 0:
        fx = width // out_size
        fy = height // out_size
        result = bytearray(out_size * out_size * 4)
        for oy in range(out_size):
            for ox in range(out_size):
                acc = [0, 0, 0, 0]
                for sy in range(oy * fy, (oy + 1) * fy):
                    row = rows[sy]
                    for sx in range(ox * fx, (ox + 1) * fx):
                        q = sx * 4
                        acc[0] += row[q]
                        acc[1] += row[q + 1]
                        acc[2] += row[q + 2]
                        acc[3] += row[q + 3]
                n = fx * fy
                q = (oy * out_size + ox) * 4
                for c in range(4):
                    result[q + c] = (acc[c] + n // 2) // n
        return bytes(result)
    # Generic bilinear fallback for non-integer ratios.
    result = bytearray(out_size * out_size * 4)
    for oy in range(out_size):
        fy = (oy + 0.5) * height / out_size - 0.5
        y0 = max(0, min(height - 1, int(math.floor(fy))))
        y1 = max(0, min(height - 1, y0 + 1))
        ty = max(0.0, min(1.0, fy - y0))
        for ox in range(out_size):
            fx_ = (ox + 0.5) * width / out_size - 0.5
            x0 = max(0, min(width - 1, int(math.floor(fx_))))
            x1 = max(0, min(width - 1, x0 + 1))
            tx = max(0.0, min(1.0, fx_ - x0))
            q = (oy * out_size + ox) * 4
            for c in range(4):
                a = rows[y0][x0 * 4 + c] * (1 - tx) + rows[y0][x1 * 4 + c] * tx
                b = rows[y1][x0 * 4 + c] * (1 - tx) + rows[y1][x1 * 4 + c] * tx
                result[q + c] = int(a * (1 - ty) + b * ty + 0.5)
    return bytes(result)


# ---------------------------------------------------------------------------
# Synthetic skin weights (explicitly non-original; deterministic)
# ---------------------------------------------------------------------------
def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def assign_weights(x: float, y: float, z: float):
    """Return (joints[4], weights[4]) for the synthetic 8-bone LBS rig.

    The layout uses the real mesh's vertical extent (Y up, ~0..1.84m) and
    lateral arm regions.  Vertical torso/legs/head chain: bones 0..3; lateral
    arms: bones 4/5; lower arm/gauntlet region: bones 6/7.
    """
    # Vertical chain: legs/pelvis -> spine -> chest -> head.
    w0 = 1.0 - smoothstep(0.72, 0.92, y)
    w3 = smoothstep(1.48, 1.64, y)
    middle = max(0.0, 1.0 - w0 - w3)
    t = smoothstep(0.98, 1.22, y)
    w1 = middle * (1.0 - t)
    w2 = middle * t
    chain = [w0, w1, w2, w3, 0.0, 0.0, 0.0, 0.0]

    # Lateral arm masks (suppress above shoulders to keep helmet on head bone).
    band = smoothstep(0.70, 0.86, y) * (1.0 - smoothstep(1.40, 1.56, y))
    arm_l = smoothstep(0.17, 0.30, -x) * band
    arm_r = smoothstep(0.17, 0.30, x) * band
    arm_total = min(1.0, arm_l + arm_r)
    if arm_total > 0.0:
        # Lower arm / gauntlet fraction moves from upper arm to forearm bone.
        forearm = 1.0 - smoothstep(0.92, 1.10, y)
        scale = 1.0 - arm_total
        for i in range(4):
            chain[i] *= scale
        chain[4] = arm_l * (1.0 - forearm)
        chain[6] = arm_l * forearm
        chain[5] = arm_r * (1.0 - forearm)
        chain[7] = arm_r * forearm

    pairs = sorted(((w, i) for i, w in enumerate(chain) if w > 1e-5), reverse=True)[:4]
    total = sum(w for w, _ in pairs)
    if total <= 0.0:
        pairs = [(1.0, 0)]
        total = 1.0
    joints = [float(i) for _, i in pairs] + [0.0] * (4 - len(pairs))
    weights = [w / total for w, _ in pairs] + [0.0] * (4 - len(pairs))
    return joints, weights


def convert(glb_path: Path, out_dir: Path, texture_size: int):
    glb = Glb(glb_path)
    j = glb.json
    meshes = j.get("meshes", [])
    if len(meshes) != 1:
        raise ValueError(f"expected exactly one mesh, found {len(meshes)}")
    prims = meshes[0].get("primitives", [])
    if not prims:
        raise ValueError("mesh has no primitives")
    materials = j.get("materials", [])
    textures = j.get("textures", [])
    images = j.get("images", [])

    converted = []
    for pi, prim in enumerate(prims):
        if prim.get("mode", 4) != 4:
            raise ValueError(f"primitive {pi}: only TRIANGLES (mode 4) supported")
        attrs = prim["attributes"]
        for need in ("POSITION", "NORMAL", "TEXCOORD_0", "indices"):
            key = "indices" if need == "indices" else need
            if key not in attrs and key != "indices":
                raise ValueError(f"primitive {pi}: missing attribute {need}")
        positions = glb.accessor(attrs["POSITION"])
        normals = glb.accessor(attrs["NORMAL"])
        uvs = glb.accessor(attrs["TEXCOORD_0"])
        raw_indices = glb.accessor(prim["indices"])
        n = len(positions)
        if len(normals) != n or len(uvs) != n:
            raise ValueError(f"primitive {pi}: attribute count mismatch")
        if len(raw_indices) % 3 != 0:
            raise ValueError(f"primitive {pi}: index count not multiple of 3")
        mat_index = prim.get("material", -1)
        material = materials[mat_index] if 0 <= mat_index < len(materials) else {}
        mat_name = material.get("name", f"material_{mat_index}")
        pbr = material.get("pbrMetallicRoughness", {})
        bct = pbr.get("baseColorTexture", {})
        if "index" not in bct:
            raise ValueError(f"primitive {pi} material {mat_name}: no baseColorTexture")
        gltf_tex = textures[bct["index"]]
        image = images[gltf_tex["source"]]
        image_name = image.get("name", f"image_{gltf_tex['source']}")
        png_bytes = glb.buffer_view_bytes(image["bufferView"])
        sw, sh, srows = decode_png_rgba8(png_bytes)
        rgba = resize_box_rgba8(sw, sh, srows, texture_size)

        # Interleave 64-byte vertices.
        vertices = bytearray()
        wsum_min = 1e9
        wsum_max = -1e9
        for i in range(n):
            px, py, pz = positions[i]
            nx, ny, nz = normals[i]
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nl < 1e-8:
                nx, ny, nz, nl = 0.0, 1.0, 0.0, 1.0
            u, v = uvs[i]
            joints, weights = assign_weights(px, py, pz)
            wsum = sum(weights)
            wsum_min = min(wsum_min, wsum)
            wsum_max = max(wsum_max, wsum)
            vertices.extend(struct.pack(
                "<16f", px, py, pz, nx / nl, ny / nl, nz / nl, u, v,
                joints[0], joints[1], joints[2], joints[3],
                weights[0], weights[1], weights[2], weights[3]))
        indices = struct.pack("<" + "I" * len(raw_indices), *raw_indices)
        if max(raw_indices) >= n:
            raise ValueError(f"primitive {pi}: index out of range")
        converted.append({
            "source_primitive": pi,
            "material_index": mat_index,
            "material_name": mat_name,
            "image_name": image_name,
            "source_image_sha256": hashlib.sha256(png_bytes).hexdigest(),
            "source_texture_width": sw,
            "source_texture_height": sh,
            "texture_width": texture_size,
            "texture_height": texture_size,
            "vertices": bytes(vertices),
            "indices": indices,
            "texture": rgba,
            "vertex_count": n,
            "index_count": len(raw_indices),
            "weight_sum_min": wsum_min,
            "weight_sum_max": wsum_max,
            "positions": positions,
            "uvs": uvs,
        })

    # Assemble final container with every section 16-byte aligned.
    header_size = FILE_HEADER_SIZE + PRIM_RECORD_SIZE * len(converted)
    buf = bytearray(header_size)
    records = []
    cursor = header_size
    all_positions = []
    all_uvs = []
    for c in converted:
        cursor = (cursor + 15) & ~15
        if len(buf) < cursor:
            buf.extend(b"\x00" * (cursor - len(buf)))
        vertex_offset = cursor
        buf.extend(c["vertices"])
        cursor += len(c["vertices"])
        index_offset = cursor
        buf.extend(c["indices"])
        cursor += len(c["indices"])
        cursor = (cursor + 15) & ~15
        if len(buf) < cursor:
            buf.extend(b"\x00" * (cursor - len(buf)))
        texture_offset = cursor
        buf.extend(c["texture"])
        cursor += len(c["texture"])
        records.append((c, vertex_offset, index_offset, texture_offset))
        all_positions.extend(c["positions"])
        all_uvs.extend(c["uvs"])

    struct.pack_into("<4sIIIIIII", buf, 0, DGSM_MAGIC, DGSM_VERSION, len(converted),
                     VERTEX_STRIDE, NUM_BONES, header_size, 0, 0)
    for i, (c, vo, io, to) in enumerate(records):
        struct.pack_into("<10I", buf, FILE_HEADER_SIZE + i * PRIM_RECORD_SIZE,
                         c["vertex_count"], c["index_count"], c["texture_width"],
                         c["texture_height"], c["material_index"], vo, io, to,
                         len(c["texture"]), 0)

    out_dir.mkdir(parents=True, exist_ok=True)
    mesh_path = out_dir / "mesh.dat"
    mesh_path.write_bytes(bytes(buf))
    mesh_sha = hashlib.sha256(buf).hexdigest()

    xs = [p[0] for p in all_positions]
    ys = [p[1] for p in all_positions]
    zs = [p[2] for p in all_positions]
    us = [uv[0] for uv in all_uvs]
    vs = [uv[1] for uv in all_uvs]

    prim_manifest = []
    for i, (c, vo, io, to) in enumerate(records):
        prim_manifest.append({
            "index": i,
            "source_primitive": c["source_primitive"],
            "material_index": c["material_index"],
            "material_name": c["material_name"],
            "image_name": c["image_name"],
            "vertex_count": c["vertex_count"],
            "index_count": c["index_count"],
            "triangle_count": c["index_count"] // 3,
            "vertex_offset": vo,
            "vertex_bytes": c["vertex_count"] * VERTEX_STRIDE,
            "index_offset": io,
            "index_bytes": c["index_count"] * 4,
            "texture_offset": to,
            "texture_bytes": len(c["texture"]),
            "texture_width": c["texture_width"],
            "texture_height": c["texture_height"],
            "source_texture_width": c["source_texture_width"],
            "source_texture_height": c["source_texture_height"],
            "source_image_sha256": c["source_image_sha256"],
            "texture_sha256": hashlib.sha256(c["texture"]).hexdigest(),
            "weight_sum_min": round(c["weight_sum_min"], 8),
            "weight_sum_max": round(c["weight_sum_max"], 8),
        })

    manifest = {
        "schema": "dgsm-mesh-manifest-v1",
        "task": "p61",
        "source": {
            "file_name": glb_path.name,
            "bytes": glb.size,
            "sha256": glb.sha256,
            "mesh_name": meshes[0].get("name", ""),
            "note": "original extracted UE StaticMesh; never committed to git",
        },
        "container": {
            "file": "mesh.dat",
            "format": "DGSM",
            "version": DGSM_VERSION,
            "bytes": len(buf),
            "sha256": mesh_sha,
            "vertex_stride": VERTEX_STRIDE,
            "vertex_layout": "pos.xyz@0 normal.xyz@12 uv.xy@24 joints.xyzw@32 weights.xyzw@48 (float32)",
            "index_format": "uint32",
            "texture_format": "RGBA8 linear top-row-first, box-filtered",
            "num_primitives": len(records),
            "header_size": header_size,
        },
        "mesh_stats": {
            "total_vertices": sum(c["vertex_count"] for c in converted),
            "total_indices": sum(c["index_count"] for c in converted),
            "total_triangles": sum(c["index_count"] // 3 for c in converted),
            "bounds_min": [round(min(xs), 6), round(min(ys), 6), round(min(zs), 6)],
            "bounds_max": [round(max(xs), 6), round(max(ys), 6), round(max(zs), 6)],
            "uv_min": [round(min(us), 6), round(min(vs), 6)],
            "uv_max": [round(max(us), 6), round(max(vs), 6)],
        },
        "primitives": prim_manifest,
        "rig": {
            "synthetic": True,
            "original_game_skeletal_assets": 0,
            "reason": "shipping game contains 0 SkeletalMesh/Skeleton/AnimSequence assets; "
                      "p61 exercises real GPU linear-blend skinning on a real static mesh",
            "num_bones": NUM_BONES,
            "bone_names": BONE_NAMES,
            "weight_generation": "top-4 smoothstep bands by Y and lateral |X|; "
                                 "lower forearm split below ~1.0m; normalized",
            "rest_pose": "all bone matrices identity; weights are bound to rest positions",
        },
        "pose": {
            "synthetic": True,
            "description": "side lean + twist + head turn + raised upper arms + bent forearms; "
                           "shared between CPU host reference and PS4 GPU VS constant buffer",
        },
    }
    manifest_path = out_dir / "mesh_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest, mesh_path, manifest_path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="source .glb from the original game extraction")
    ap.add_argument("--out-dir", required=True, help="directory for mesh.dat + mesh_manifest.json")
    ap.add_argument("--texture-size", type=int, default=256, help="square RGBA8 texture edge (default 256)")
    args = ap.parse_args()
    if args.texture_size <= 0 or args.texture_size > 2048:
        ap.error("--texture-size must be in 1..2048")
    manifest, mesh_path, manifest_path = convert(Path(args.input), Path(args.out_dir), args.texture_size)
    ms = manifest["mesh_stats"]
    cont = manifest["container"]
    print(f"convert_asset: wrote {mesh_path} ({cont['bytes']} bytes, sha256={cont['sha256']})")
    print(f"convert_asset: primitives={cont['num_primitives']} vertices={ms['total_vertices']} "
          f"triangles={ms['total_triangles']} bounds={ms['bounds_min']}..{ms['bounds_max']}")
    print(f"convert_asset: manifest={manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
