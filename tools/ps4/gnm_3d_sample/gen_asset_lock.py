#!/usr/bin/env python3
"""Generate the runtime asset-lock header for the p61 PS4 GNM 3D sample.

Reads ``mesh.dat`` + ``mesh_manifest.json`` (produced by ``convert_asset.py``
from the real converted game GLB; never committed to git) and emits a small
C++ header with the exact byte length, FNV-1a 64 checksum, structural DGSM
metadata and per-primitive material/count/offset/checksum expectations.

The PS4 sample verifies ``/app0/assets/mesh.dat`` against this header at
runtime (bytes, FNV-1a 64, DGSM header + primitive records) before uploading
anything to the GPU, the same way the p60 2D sample verifies its textures.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

DGSM_HEADER = struct.Struct("<4sIIIIIII")
DGSM_PRIM = struct.Struct("<10I")


def fnv1a64(data: bytes) -> int:
    h = 0xCBF29CE484222325
    for byte in data:
        h ^= byte
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def c_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def build_header(mesh_dir: Path) -> tuple[str, dict]:
    mesh_path = mesh_dir / "mesh.dat"
    manifest_path = mesh_dir / "mesh_manifest.json"
    if not mesh_path.is_file():
        raise SystemExit(f"missing {mesh_path}")
    if not manifest_path.is_file():
        raise SystemExit(f"missing {manifest_path}")
    data = mesh_path.read_bytes()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    container = manifest["container"]
    sha = hashlib.sha256(data).hexdigest()
    if len(data) != container["bytes"]:
        raise SystemExit(f"mesh.dat bytes={len(data)} != manifest {container['bytes']}")
    if sha != container["sha256"]:
        raise SystemExit(f"mesh.dat sha256={sha} != manifest {container['sha256']}")

    magic, version, nprims, stride, nbones, header_size, r0, r1 = DGSM_HEADER.unpack_from(data, 0)
    if magic != b"DGSM" or version != 1 or stride != 64 or nbones != 8 or r0 != 0 or r1 != 0:
        raise SystemExit(f"unexpected DGSM header: {magic!r} v{version} stride={stride} bones={nbones}")
    if nprims != len(manifest["primitives"]) or nprims != container["num_primitives"]:
        raise SystemExit("primitive count mismatch between mesh.dat and manifest")
    if header_size != 32 + nprims * 40 or header_size != container["header_size"]:
        raise SystemExit(f"header_size={header_size} does not match manifest {container['header_size']}")

    prims = []
    total_vertices = 0
    total_indices = 0
    for i in range(nprims):
        rec = DGSM_PRIM.unpack_from(data, 32 + i * 40)
        vc, ic, tw, th, mat_idx, voff, ioff, toff, tbytes, reserved = rec
        mp = manifest["primitives"][i]
        if (vc, ic, tw, th, voff, ioff, toff) != (
            mp["vertex_count"],
            mp["index_count"],
            mp["texture_width"],
            mp["texture_height"],
            mp["vertex_offset"],
            mp["index_offset"],
            mp["texture_offset"],
        ):
            raise SystemExit(f"primitive {i} record disagrees with mesh_manifest.json")
        if tbytes != tw * th * 4 or reserved != 0:
            raise SystemExit(f"primitive {i} bad texture_bytes/reserved")
        if voff % 16 or ioff % 16 or toff % 16:
            raise SystemExit(f"primitive {i} offsets must be 16-byte aligned")
        tex = data[toff : toff + tbytes]
        tex_sha = hashlib.sha256(tex).hexdigest()
        if tex_sha != mp["texture_sha256"]:
            raise SystemExit(f"primitive {i} texture sha256 {tex_sha} != manifest {mp['texture_sha256']}")
        vs = set()
        for k in range(vc):
            off = voff + k * 64
            vals = struct.unpack_from("<16f", data, off)
            weight_sum = sum(vals[12:16])
            vs.add((round(weight_sum, 5), min(vals[8:12]), max(vals[8:12])))
        for k in range(ic):
            idx = struct.unpack_from("<I", data, ioff + k * 4)[0]
            if idx >= vc:
                raise SystemExit(f"primitive {i} index {k}={idx} out of range {vc}")
        prims.append(
            {
                "index": i,
                "material_name": mp["material_name"],
                "image_name": mp["image_name"],
                "vertex_count": vc,
                "index_count": ic,
                "tex_width": tw,
                "tex_height": th,
                "vertex_offset": voff,
                "index_offset": ioff,
                "texture_offset": toff,
                "texture_bytes": tbytes,
                "texture_fnv1a64": fnv1a64(tex),
                "weight_sum_min": min(v[0] for v in vs),
                "weight_sum_max": max(v[0] for v in vs),
                "joint_min": min(v[1] for v in vs),
                "joint_max": max(v[2] for v in vs),
            }
        )
        total_vertices += vc
        total_indices += ic

    stats = manifest["mesh_stats"]
    if total_vertices != stats["total_vertices"] or total_indices != stats["total_indices"]:
        raise SystemExit("total vertex/index counts disagree with mesh_manifest.json")

    mesh_fnv = fnv1a64(data)
    out = [
        "// Generated by tools/ps4/gnm_3d_sample/gen_asset_lock.py from mesh.dat +",
        "// mesh_manifest.json. Do not edit by hand; rebuilt by build.py.",
        "#pragma once",
        "#include <cstdint>",
        "",
        "namespace dg_3d_assets {",
        'constexpr const char* kMeshFile = "mesh.dat";',
        f"constexpr const char* kMeshName = \"{c_escape(manifest['source']['mesh_name'])}\";",
        f"constexpr const char* kSourceSha256 = \"{c_escape(manifest['source']['sha256'])}\";",
        f"constexpr std::uint32_t kMeshBytes = {len(data)}u;",
        f"constexpr std::uint64_t kMeshFnv1a64 = 0x{mesh_fnv:016x}ull;",
        f"constexpr const char* kMeshSha256 = \"{sha}\";",
        "constexpr std::uint32_t kVertexStride = 64u;",
        f"constexpr std::uint32_t kNumPrimitives = {nprims}u;",
        f"constexpr std::uint32_t kTotalVertices = {total_vertices}u;",
        f"constexpr std::uint32_t kTotalIndices = {total_indices}u;",
        f"constexpr std::uint32_t kTotalTriangles = {total_indices // 3}u;",
        "constexpr std::uint32_t kNumBones = 8u;",
        "",
        "struct PrimLock {",
        "  const char* material_name;",
        "  const char* image_name;",
        "  std::uint32_t vertex_count;",
        "  std::uint32_t index_count;",
        "  std::uint32_t tex_width;",
        "  std::uint32_t tex_height;",
        "  std::uint32_t vertex_offset;",
        "  std::uint32_t index_offset;",
        "  std::uint32_t texture_offset;",
        "  std::uint32_t texture_bytes;",
        "  std::uint64_t texture_fnv1a64;",
        "};",
        "",
        f"constexpr PrimLock kPrims[{nprims}] = {{",
    ]
    for p in prims:
        out.append(
            "    {\"%s\", \"%s\", %du, %du, %du, %du, %du, %du, %du, %du, 0x%016xull},"
            % (
                c_escape(p["material_name"]),
                c_escape(p["image_name"]),
                p["vertex_count"],
                p["index_count"],
                p["tex_width"],
                p["tex_height"],
                p["vertex_offset"],
                p["index_offset"],
                p["texture_offset"],
                p["texture_bytes"],
                p["texture_fnv1a64"],
            )
        )
    out += [
        "};",
        "static_assert(sizeof(kPrims) / sizeof(kPrims[0]) == kNumPrimitives, \"prim lock count\");",
        "}  // namespace dg_3d_assets",
        "",
    ]
    summary = {
        "header_bytes": len("\n".join(out).encode("utf-8")),
        "header_sha256": hashlib.sha256(("\n".join(out) + "\n").encode("utf-8")).hexdigest(),
        "mesh_bytes": len(data),
        "mesh_sha256": sha,
        "mesh_fnv1a64": f"0x{mesh_fnv:016x}",
        "source_sha256": manifest["source"]["sha256"],
        "mesh_name": manifest["source"]["mesh_name"],
        "num_primitives": nprims,
        "total_vertices": total_vertices,
        "total_indices": total_indices,
        "primitives": prims,
        "rig_synthetic": bool(manifest["rig"]["synthetic"]),
        "pose_synthetic": bool(manifest["pose"]["synthetic"]),
    }
    return "\n".join(out) + "\n", summary


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mesh-dir", type=Path, required=True, help="directory holding mesh.dat + mesh_manifest.json")
    ap.add_argument("--out", type=Path, required=True, help="output C++ header path")
    ap.add_argument("--json", action="store_true", help="print the generated summary as JSON")
    args = ap.parse_args(argv)
    text, summary = build_header(args.mesh_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"wrote {args.out} ({summary['header_bytes']} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
