#!/usr/bin/env python3
"""p06 helper (agent-13): independent verification of the original
T_SRS_G_NoGradient cooked texture and its material bindings.

Resolves the "missing T_SRS_G_NoGradient" gap item from evidence in the
original cooked IoStore package, decoded texture bytes, material inventories
and the shipping exe.  Only derived facts/hashes are emitted; no game image or
binary content is written into the repo.

Usage:
  python tools/rev/p06_agent13_nogradient_check.py --check
  python tools/rev/p06_agent13_nogradient_check.py --emit --out analysis/rev/p06_agent13_nogradient.json
  python tools/rev/p06_agent13_nogradient_check.py --png C:/path/T_SRS_G_NoGradient.png --check

Without --png the script runs the existing deterministic extractor:
  tools/textures/extract_textures.py --filter T_SRS_G_NoGradient ...
into a temporary directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

SCHEMA = "dgps4.rev.p06_agent13_nogradient/1"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = REPO_ROOT / "analysis" / "rev" / "p06_agent13_nogradient.json"
DEFAULT_EXE = Path(
    r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64"
    r"\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
)
TEXTURE_NAME = "T_SRS_G_NoGradient"
ASSET_PATH = "/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient"
PACKAGE_PATH = (
    "PUKEY_GODDESS_SHOT_TRICK/Content/_Fab/StylizedRenderingSystem/Textures/"
    "Gradients/T_SRS_G_NoGradient.uasset"
)
EXPECTED_EXE_SHA256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
EXPECTED_PNG_SHA256 = "11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e"
EXPECTED_PNG_BYTES = 99
EXPECTED_WIDTH, EXPECTED_HEIGHT = 512, 1
EXPECTED_UASSET_SHA256 = "6941dab1e6bea17940c1d95e6aa17bd7ce5e6ca612519d583a15a49057728bc0"
EXPECTED_UBULK_SHA256 = "92feb2e31d43ffb2ce5935a4a58559c35aa422cf7e6f829ddaa5aef1a69190c9"
EXPECTED_PACKAGE_ID = "ac42cb88106d1c54"
EXPECTED_MATERIALS = ("MI_PP_SRSOutline", "MI_PP_SRSOutline_Search")
EXPECTED_BINDING_NAMES = [
    "H Gradient", "HB Gradient", "MH Gradient", "MHB Gradient",
    "MR Gradient", "MRB Gradient", "MS Gradient", "MSB Gradient",
    "PM_SpecularMasks", "R Gradient", "RB Gradient", "RS Gradient",
    "RSB Gradient", "S Gradient", "SB Gradient", "T_SRS_G_NoGradient",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_or_extract_png(explicit: Path | None, temp_holder: list[Path]) -> Path:
    if explicit is not None:
        if explicit.is_file():
            return explicit
        if explicit.is_dir():
            matches = list(explicit.rglob(f"{TEXTURE_NAME}.png"))
            if matches:
                return matches[0]
        raise FileNotFoundError(f"PNG not found: {explicit}")
    tmp = Path(tempfile.mkdtemp(prefix="p06a13_tex_"))
    temp_holder.append(tmp)
    cmd = [
        sys.executable,
        str(REPO_ROOT / "tools" / "textures" / "extract_textures.py"),
        "--filter", TEXTURE_NAME,
        "--out", str(tmp),
        "--no-sync-inventory",
    ]
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"extract_textures.py failed rc={proc.returncode}\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}"
        )
    matches = list(tmp.rglob(f"{TEXTURE_NAME}.png"))
    if not matches:
        raise RuntimeError(f"extractor produced no {TEXTURE_NAME}.png under {tmp}")
    return matches[0]


def parse_png(path: Path) -> dict:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("bad PNG signature")
    pos = 8
    chunks = []
    ihdr = None
    sbit = None
    idat = bytearray()
    crc_failures = []
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        crc_stored = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])[0]
        crc_calc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if crc_stored != crc_calc:
            crc_failures.append({"chunk": ctype.decode("latin1"), "stored": crc_stored, "calc": crc_calc})
        chunks.append({"type": ctype.decode("latin1"), "length": length})
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", payload)
        elif ctype == b"sBIT":
            sbit = list(payload)
        elif ctype == b"IDAT":
            idat.extend(payload)
        pos += 12 + length
    if ihdr is None:
        raise ValueError("missing IHDR")
    width, height, bit_depth, color_type, comp, filt, interlace = ihdr
    raw = zlib.decompress(bytes(idat))
    # bit_depth=8, color_type=6 -> 4 bytes/pixel (RGBA), filters per scanline.
    bpp = 4
    stride = width * bpp
    if height != 1:
        raise ValueError("this verifier expects the 512x1 original texture shape")
    filter_type = raw[0]
    row = bytearray(raw[1:1 + stride])
    if filter_type == 1:  # Sub filter
        for i in range(bpp, stride):
            row[i] = (row[i] + row[i - bpp]) & 0xFF
    elif filter_type == 0:
        pass
    else:
        raise ValueError(f"unsupported filter type {filter_type} for independent decode")
    all_white = all(b == 0xFF for b in row)
    distinct = sorted({tuple(row[i:i + 4]) for i in range(0, stride, 4)})
    return {
        "file": {"name": path.name, "bytes": len(data), "sha256": sha256_bytes(data)},
        "chunks": chunks,
        "crc_failures": crc_failures,
        "ihdr": {
            "width": width, "height": height, "bit_depth": bit_depth,
            "color_type": color_type, "color_type_name": "RGBA" if color_type == 6 else "other",
            "compression": comp, "filter": filt, "interlace": interlace,
        },
        "sbit": sbit,
        "sbit_rgba_bits": sbit,
        "idat_compressed_bytes": len(idat),
        "idat_decompressed_bytes": len(raw),
        "idat_sha256": sha256_bytes(bytes(idat)),
        "scanline_filter_types": [filter_type],
        "pixel_bytes": width * height * 4,
        "decoded_rgba_sha256": sha256_bytes(bytes(row)),
        "opaque_white_all_pixels": all_white,
        "pixel_count": width * height,
        "distinct_rgba_values": [list(v) for v in distinct],
    }


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_inventory() -> dict:
    inv = load_json(REPO_ROOT / "analysis" / "textures" / "texture_inventory.json")
    entries = [t for t in inv["textures"] if t.get("export_name") == TEXTURE_NAME]
    assert len(entries) == 1, f"expected 1 inventory entry, got {len(entries)}"
    e = entries[0]
    sem = load_json(REPO_ROOT / "analysis" / "textures" / "texture_semantics.json")
    s = (sem.get("entries") or sem).get(ASSET_PATH)
    assert s is not None, "texture_semantics entry missing"
    assert e["sha256"] == EXPECTED_PNG_SHA256 and e["converted_bytes"] == EXPECTED_PNG_BYTES
    assert e["width"] == EXPECTED_WIDTH and e["height"] == EXPECTED_HEIGHT
    assert e["mip_count"] == 10 and e["converted_filename"].endswith(f"{TEXTURE_NAME}.png")
    assert e["status"] == "extracted" and e["in_asset_registry"] is True
    assert s["pixel_format"] == "PF_B8G8R8A8" and s["mip_count"] == 10
    assert s["srgb"] is True and s["srgb_explicit"] is False and s["class"] == "Texture2D"
    return {
        "inventory_entry": {
            "asset_path": e["asset_path"],
            "package_path": e["package_path"],
            "export_class": e["export_class"],
            "width": e["width"], "height": e["height"],
            "container_format": e["container_format"],
            "decoded_pixel_format": e["decoded_pixel_format"],
            "mip_count": e["mip_count"],
            "virtual_texture": e["virtual_texture"],
            "in_asset_registry": e["in_asset_registry"],
            "status": e["status"],
            "converted_filename": e["converted_filename"],
            "converted_bytes": e["converted_bytes"],
            "sha256": e["sha256"],
        },
        "semantics_entry": {
            "asset_path": ASSET_PATH,
            "srgb": s["srgb"], "srgb_explicit": s["srgb_explicit"],
            "compression": s["compression"], "pixel_format": s["pixel_format"],
            "mip_count": s["mip_count"], "virtual_texture": s["virtual_texture"],
            "class": s["class"],
        },
    }


def check_packages_and_manifest() -> dict:
    pkg_record = None
    with (REPO_ROOT / "analysis" / "iostore" / "packages.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            if ASSET_PATH in line:
                pkg_record = json.loads(line)
                break
    assert pkg_record is not None, "T_SRS_G_NoGradient not in packages.jsonl"
    assert pkg_record["package_id"] == EXPECTED_PACKAGE_ID
    chunks = pkg_record["chunks"]
    assert [(c["type"], c["length"], c["compressed"]) for c in chunks] == [
        ("ExportBundleData", 1490, True), ("BulkData", 3584, True)]
    out_pkg = {k: pkg_record[k] for k in (
        "package_path", "package_id", "package_type", "pak_path", "container_file",
        "container_id")}
    out_pkg["chunks"] = [
        {k: c[k] for k in ("id", "type", "type_id", "chunk_index", "toc_index",
                           "length", "compressed")}
        for c in chunks
    ]
    manifest_entries = []
    for mf in sorted((REPO_ROOT / "analysis" / "extraction").glob("manifest.part-*.jsonl")):
        with mf.open(encoding="utf-8") as fh:
            for line in fh:
                if TEXTURE_NAME in line and '"container":"iostore"' in line:
                    rec = json.loads(line)
                    if rec.get("path", "").endswith((f"{TEXTURE_NAME}.uasset", f"{TEXTURE_NAME}.ubulk")):
                        manifest_entries.append((mf.name, rec))
    assert len(manifest_entries) == 2, (TEXTURE_NAME, [x[1].get("path") for x in manifest_entries])
    by_ext = {}
    for mf_name, rec in manifest_entries:
        ext = rec["path"].rsplit(".", 1)[-1]
        by_ext[ext] = {
            "manifest": mf_name, "path": rec["path"], "output_path": rec["output_path"],
            "size": rec["size"], "sha256": rec["sha256"], "blake3": rec["blake3"],
            "verification_ok": rec.get("verification", {}).get("ok"),
            "chunk_id": rec["source"]["chunk_id"],
            "compressed_length": rec["source"]["length"],
        }
    assert by_ext["uasset"]["size"] == 1490 and by_ext["uasset"]["sha256"] == EXPECTED_UASSET_SHA256
    assert by_ext["ubulk"]["size"] == 3584 and by_ext["ubulk"]["sha256"] == EXPECTED_UBULK_SHA256
    assert by_ext["uasset"]["verification_ok"] is True and by_ext["ubulk"]["verification_ok"] is True
    assert by_ext["uasset"]["chunk_id"] == "541c6d1088cb42ac00000001"
    assert by_ext["ubulk"]["chunk_id"] == "541c6d1088cb42ac00000002"
    return {"iostore_package": out_pkg, "extracted_manifest": by_ext}


def check_materials() -> dict:
    inv = load_json(REPO_ROOT / "analysis" / "models" / "model_inventory.json")
    bindings = {}
    for mat in inv["assets"]["materials"]:
        tex = (mat.get("params") or {}).get("Textures") or {}
        bound = {k: v for k, v in tex.items()
                 if (v or {}).get("ObjectName", "").find(TEXTURE_NAME) >= 0}
        if not bound:
            continue
        names = sorted(bound.keys())
        for k, v in bound.items():
            assert v["ObjectPath"] == ASSET_PATH + ".0", (mat["name"], k, v)
        bindings[mat["name"]] = {
            "class": mat.get("class"),
            "assetPath": mat["assetPath"],
            "texture_binding_count": len(bound),
            "binding_names": names,
            "all_target_nogradient": True,
            "target_object_path": ASSET_PATH + ".0",
        }
        if mat["name"] in EXPECTED_MATERIALS:
            assert names == sorted(EXPECTED_BINDING_NAMES), (mat["name"], names)
    for m in EXPECTED_MATERIALS:
        assert m in bindings
    # Parent materials also reference NoGradient in a single explicit texture
    # parameter; record them as well rather than treating the MI overrides as
    # the only references.
    for m in ("M_PP_SRSCelOutline", "M_SRS_BASE_Translucent", "M_SRS_BASE_CelShader"):
        assert m in bindings, m
    return {
        "materials_binding_nogradient": sorted(bindings.keys()),
        "bindings": bindings,
        "total_texture_bindings": sum(v["texture_binding_count"] for v in bindings.values()),
        "mi_texture_bindings_each": {
            m: bindings[m]["texture_binding_count"] for m in EXPECTED_MATERIALS},
        "parent_material_reference_count": sum(
            bindings[m]["texture_binding_count"]
            for m in ("M_PP_SRSCelOutline", "M_SRS_BASE_Translucent", "M_SRS_BASE_CelShader")),
    }


def count_occurrences(haystack: bytes, needle: bytes) -> int:
    count = 0
    start = 0
    while True:
        idx = haystack.find(needle, start)
        if idx < 0:
            return count
        count += 1
        start = idx + 1


def check_exe_strings(exe_path: Path) -> dict:
    if not exe_path.is_file():
        raise FileNotFoundError(f"shipping exe not found: {exe_path}")
    data = exe_path.read_bytes()
    exe_sha = sha256_bytes(data)
    assert exe_sha == EXPECTED_EXE_SHA256 and len(data) == 151393064
    checks = {}
    for label, needle in (
        ("ascii_T_SRS_G_NoGradient", TEXTURE_NAME.encode("ascii")),
        ("utf16le_T_SRS_G_NoGradient", TEXTURE_NAME.encode("utf-16le")),
        ("ascii_NoGradient", b"NoGradient"),
        ("utf16le_NoGradient", "NoGradient".encode("utf-16le")),
        ("ascii_StylizedRenderingSystem", b"StylizedRenderingSystem"),
        ("utf16le_StylizedRenderingSystem", "StylizedRenderingSystem".encode("utf-16le")),
    ):
        checks[label] = count_occurrences(data, needle)
    assert all(v == 0 for v in checks.values()), checks
    return {
        "path": str(exe_path), "bytes": len(data), "sha256": exe_sha,
        "needle_occurrence_counts": checks,
        "note": "Zero name matches: cooked object references are resolved through "
                "package/import tables, not runtime exe strings.",
    }


def check_search_mode_claim() -> dict:
    sm = load_json(REPO_ROOT / "analysis" / "gameplay" / "search_mode.json")
    ref = None
    # Locate the asset_reference_check block wherever it sits in the document.
    def walk(node):
        nonlocal ref
        if isinstance(node, dict):
            if "missing_packages" in node and "present_packages" in node:
                ref = node
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(sm)
    assert ref is not None
    missing = ref.get("missing_packages", [])
    listed = any(m.get("package") == ASSET_PATH for m in missing)
    counts = sm.get("counts", {})
    return {
        "search_mode_json_lists_nogradient_missing": listed,
        "search_mode_json_counts": {
            "export_packages_indexed": counts.get("export_packages_indexed"),
            "referenced_packages": counts.get("referenced_packages"),
            "present_packages": counts.get("referenced_packages_present"),
            "missing_packages": counts.get("referenced_packages_missing"),
            "asset_reference_check_present": ref.get("present_package_count"),
            "asset_reference_check_missing": ref.get("missing_package_count"),
        },
        "explanation": "tools/gameplay/extract_search_mode.py builds pkg_files only from "
                       "exported *.uasset.json/*.umap.json snapshots; the /Game/_Fab package "
                       "exists in the cooked IoStore (.utoc/.ucas) and is present in "
                       "analysis/iostore/packages.jsonl, analysis/extraction manifest, and "
                       "texture_inventory.json. The b10 'missing' list is a snapshot-index "
                       "artifact, not missing original content.",
    }


def full_check(png_arg: Path | None, exe_path: Path) -> dict:
    tmp_holder: list[Path] = []
    try:
        png_path = find_or_extract_png(png_arg, tmp_holder)
        png = parse_png(png_path)
    finally:
        for d in tmp_holder:
            shutil.rmtree(d, ignore_errors=True)
    assert png["file"]["bytes"] == EXPECTED_PNG_BYTES
    assert png["file"]["sha256"] == EXPECTED_PNG_SHA256
    assert png["crc_failures"] == []
    assert png["ihdr"]["width"] == EXPECTED_WIDTH and png["ihdr"]["height"] == EXPECTED_HEIGHT
    assert png["ihdr"]["bit_depth"] == 8 and png["ihdr"]["color_type"] == 6
    assert png["ihdr"]["interlace"] == 0
    assert png["sbit"] == [8, 8, 8, 8]
    assert [c["type"] for c in png["chunks"]] == ["IHDR", "sBIT", "IDAT", "IEND"]
    assert png["idat_compressed_bytes"] == 26
    assert png["idat_decompressed_bytes"] == 2049
    assert png["scanline_filter_types"] == [1]
    assert png["opaque_white_all_pixels"] is True
    assert png["distinct_rgba_values"] == [[255, 255, 255, 255]]
    inventory = check_inventory()
    package = check_packages_and_manifest()
    materials = check_materials()
    exe = check_exe_strings(exe_path)
    search_claim = check_search_mode_claim()
    return {
        "schema": SCHEMA,
        "task": "p06", "agent": "agent-13 (helper)",
        "generated_by": "tools/rev/p06_agent13_nogradient_check.py",
        "asset": {
            "name": TEXTURE_NAME, "asset_path": ASSET_PATH,
            "package_path": PACKAGE_PATH,
        },
        "png_decode": png,
        "texture_inventory": inventory,
        "cooked_package": package,
        "material_bindings": materials,
        "exe_string_scan": exe,
        "missing_gap_audit": search_claim,
        "conclusion": {
            "original_asset_present_in_cooked_data": True,
            "status": "RESOLVED: not missing; cooked package present and decoded",
            "asset_facts_confirmed": [
                "512x1 RGBA8 PNG (99 bytes, sha256 11d671d5...) decodes to 512 opaque white RGBA pixels",
                "PF_B8G8R8A8, sRGB, 10 mips, virtual_texture false, Texture2D",
                "cooked as T_SRS_G_NoGradient.uasset (1490 B) + .ubulk (3584 B) in IoStore package ac42cb88106d1c54",
                "16 texture parameter slots in each of MI_PP_SRSOutline and MI_PP_SRSOutline_Search bind to it",
                "no ASCII/UTF-16 name reference in the shipping exe"
            ],
            "shader_semantics_high_confidence": (
                "An all-opaque-white 512x1 gradient texture acts as the neutral 'no gradient' "
                "map: every gradient lookup along U returns 1.0 (white), i.e. no falloff/modulation, "
                "while alpha stays 1.0. The 16 bound slots include each outline/rim gradient "
                "(H/R/S/RB/HB/RS/RSB/MR/MRB/MS/MSB/MH/MHB), SB Gradient, PM_SpecularMasks and the "
                "explicit T_SRS_G_NoGradient slot. Exact shader arithmetic is a high-confidence "
                "hypothesis from the texture content and slot names; it is NOT asserted as "
                "recovered material graph code."
            ),
            "port_action": (
                "Use the extracted original PNG bytes directly as the gradient/neutral-white "
                "texture for MI_PP_SRSOutline and MI_PP_SRSOutline_Search; do not substitute a "
                "procedural placeholder or report it as missing. The PNG is 99 bytes and can be "
                "regenerated deterministically from cooked data by tools/textures/extract_textures.py."
            ),
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", type=Path, default=None,
                    help="existing T_SRS_G_NoGradient.png or directory; omit to re-extract")
    ap.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    if not (args.check or args.emit):
        args.check = True
    result = full_check(args.png, args.exe)
    p = result["png_decode"]
    print(f"PNG bytes={p['file']['bytes']} sha256={p['file']['sha256']}")
    print(f"IHDR {p['ihdr']['width']}x{p['ihdr']['height']} bit_depth={p['ihdr']['bit_depth']} "
          f"color_type={p['ihdr']['color_type']} sBIT={p['sbit']} filter={p['scanline_filter_types']}")
    print(f"IDAT compressed={p['idat_compressed_bytes']} decompressed={p['idat_decompressed_bytes']} "
          f"all_white={p['opaque_white_all_pixels']} distinct={p['distinct_rgba_values']}")
    print(f"package_id={result['cooked_package']['iostore_package']['package_id']} "
          f"manifest_verified={[v['verification_ok'] for v in result['cooked_package']['extracted_manifest'].values()]}")
    print(f"materials_binding={result['material_bindings']['materials_binding_nogradient']} "
          f"mi_bindings_each={result['material_bindings']['mi_texture_bindings_each']} "
          f"parent_refs={result['material_bindings']['parent_material_reference_count']}")
    print(f"exe_name_occurrences={result['exe_string_scan']['needle_occurrence_counts']}")
    print(f"search_mode_claims_missing={result['missing_gap_audit']['search_mode_json_lists_nogradient_missing']}")
    print(f"status: {result['conclusion']['status']}")
    if args.emit:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
