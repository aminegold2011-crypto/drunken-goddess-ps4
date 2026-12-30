#!/usr/bin/env python3
"""Tests for tools/ps4/texture_upload_validate.py (task p62).

Run from the repository root:

  python tests/ps4/test_texture_upload_validate.py -v
  python -m unittest discover -s tests/ps4 -p "test_texture_upload_validate.py" -v

Coverage:
  * converted-format -> GNM data format mapping + descriptors;
  * pure-Python OpenGNM geometry planner against the committed native golden
    vectors (203 unique shapes x THIN_1D_THIN/THIN_2D_THIN = 406 plans);
  * full manifest corpus validation (1,178 converted texture entries, 2,356
    plans) with exact spec-table / memory-accounting totals;
  * metadata rejection paths (unknown/helper-only formats, bad pitch, bad
    sizes, unsupported codec/tilemode, invalid GNM inputs);
  * synthetic .dgpack payload verification (none + zlib, corruption detection);
  * optional real-bundle sample checks when DGPS4_BUNDLE_DIR is set;
  * optional native patched-OpenGNM probe / tile-detile round-trip checks when
    DGPS4_GNM_PROBE_DLL (and DGPS4_BUNDLE_DIR) are set.

No game payloads are committed; synthetic tests generate their own bytes.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_PS4 = REPO_ROOT / "tools" / "ps4"
if str(TOOLS_PS4) not in sys.path:
    sys.path.insert(0, str(TOOLS_PS4))

import texture_upload_validate as tuv  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "analysis" / "bundle" / "manifest.json"
FRAGMENT_PATH = REPO_ROOT / "analysis" / "textures" / "texture_fragment.json"
GOLDEN_PATH = TOOLS_PS4 / "texture_upload_golden.json"
MANIFEST_SHA256 = "2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8"

# Exact corpus statistics for analysis/bundle/manifest.json (bundle-uniform720-v1).
EXPECTED_FORMAT_STATS = {
    # fmt: (entries, srgb, stored_bytes, tight_bytes, thin1d_bytes, thin2d_bytes)
    "bc1": (169, 152, 131222752, 131222752, 136236032, 149081088),
    "bc3": (290, 290, 385184928, 385184928, 390763520, 446408704),
    "bc5": (75, 0, 99726976, 99726976, 100080640, 100199424),
    "bc7": (509, 507, 405956512, 405956512, 421361664, 505626624),
    "bgra8": (54, 45, 36560540, 36560540, 37063168, 43484160),
    "r8": (4, 0, 1180222, 1180222, 1195776, 1384704),
    "rgba8": (77, 77, 78346199, 1495966620, 1498966272, 1569095680),
}


def make_entry(path="textures/test/synthetic", fmt="bc7", srgb=True, w=8, h=8, mips=1,
               codec="none", offset=0, pack="textures", raw=None, pitch=None,
               sha256=None, **overrides):
    """Build a synthetic manifest texture entry with a real tight payload.

    ``pitch`` is the GnmTextureCreateInfo pitch in texels for linear formats;
    the manifest's ``meta.pitch_bytes`` is derived as pitch * bytes_per_element.
    """
    spec = tuv.FORMAT_TABLE.get(fmt)
    if spec is None:
        raise KeyError(fmt)
    tight = sum(tuv.tight_mip_bytes(fmt, max(w >> i, 1), max(h >> i, 1)) for i in range(mips))
    if raw is None:
        raw = bytes(((i * 37 + 11) & 0xFF) for i in range(tight))
    stored = zlib.compress(raw) if codec == "zlib" else raw
    entry = {
        "path": path,
        "type": "texture",
        "format": fmt,
        "storage": "pack",
        "pack": pack,
        "offset": offset,
        "size": len(stored),
        "raw_size": len(raw),
        "codec": codec,
        "align": 256,
        "residency": "ondemand",
        "priority": 64,
        "gpu_direct": True,
        "sha256": hashlib.sha256(raw).hexdigest() if sha256 is None else sha256,
        "meta": {
            "height": h,
            "mip_count": mips,
            "pixel_format": fmt,
            "srgb": srgb,
            "width": w,
        },
    }
    overrides = dict(overrides)
    if spec["texels_per_element"] == 1:
        entry["meta"]["pitch_bytes"] = (w if pitch is None else pitch) * spec["bytes_per_element"]
    elif pitch is not None:
        entry["meta"]["pitch_bytes"] = pitch
    entry.update(overrides)
    return entry, raw, stored


def build_synthetic_bundle(root: Path, specs):
    """Write textures.dgpack/ui.dgpack + manifest for synthetic entries.

    ``specs`` is a list of (entry, raw, stored).  Offsets are assigned per pack
    with 256-byte alignment; payloads are never larger than a few KB here.
    """
    packs = {}
    for entry, _raw, stored in specs:
        packs.setdefault(entry["pack"], []).append((entry, stored))
    manifest_packs = []
    for pack_id, items in sorted(packs.items()):
        blob = bytearray()
        for entry, stored in items:
            while len(blob) % 256:
                blob.append(0)
            entry["offset"] = len(blob)
            entry["size"] = len(stored)
            blob += stored
        while len(blob) % 4096:
            blob.append(0)
        p = root / ("%s.dgpack" % pack_id)
        p.write_bytes(bytes(blob))
        manifest_packs.append({
            "id": pack_id,
            "path": "packs/%s.dgpack" % pack_id,
            "kind": pack_id,
            "bytes": len(blob),
            "sha256": hashlib.sha256(bytes(blob)).hexdigest(),
        })
    entries = [e for e, _r, _s in specs]
    manifest = {
        "schema": "dg.asset-manifest/1",
        "packs": manifest_packs,
        "entries": entries,
    }
    return manifest


class FormatMappingTests(unittest.TestCase):
    def test_shipped_formats_and_table(self):
        shipped = sorted(k for k, v in tuv.FORMAT_TABLE.items() if v["shipped"])
        self.assertEqual(shipped, ["bc1", "bc3", "bc5", "bc7", "bgra8", "r8", "rgba8"])
        self.assertFalse(tuv.FORMAT_TABLE["bc4"]["shipped"])
        self.assertEqual(tuv.FORMAT_TABLE["bc4"]["note"].split(";")[0],
                         "helper-only single-channel BCn")

    def test_gnm_dataformat_asuint(self):
        # Values observed from the native patched-OpenGNM probe / GNM_FMT_* macros.
        cases = [
            ("bc1", True, 0x00FAC923),
            ("bc1", False, 0x00FAC023),
            ("bc3", True, 0x00FAC925),
            ("bc3", False, 0x00FAC025),
            ("bc4", False, 0x00204026),
            ("bc5", False, 0x0022C027),
            ("bc7", True, 0x00FAC929),
            ("bc7", False, 0x00FAC029),
            ("rgba8", True, 0x00FAC90A),
            ("rgba8", False, 0x00FAC00A),
            ("bgra8", True, 0x00F2E90A),
            ("bgra8", False, 0x00F2E00A),
            ("r8", False, 0x00204001),
        ]
        for fmt, srgb, expected in cases:
            fi = tuv.format_info(fmt, srgb)
            self.assertEqual(fi["asuint"], expected, (fmt, srgb, hex(fi["asuint"])))
            self.assertEqual(fi["asuint"],
                             tuv.mk_asuint(fi["surfacefmt"], fi["chantype"], fi["chanx"],
                                           fi["chany"], fi["chanz"], fi["chanw"]))

    def test_format_layout_properties(self):
        for fmt, (total_bits, texels, bytes_per_elem, block) in {
            "bc1": (64, 16, 8, 4), "bc3": (128, 16, 16, 4), "bc4": (64, 16, 8, 4),
            "bc5": (128, 16, 16, 4), "bc7": (128, 16, 16, 4),
            "rgba8": (32, 1, 4, 1), "bgra8": (32, 1, 4, 1), "r8": (8, 1, 1, 1),
        }.items():
            fi = tuv.format_info(fmt, fmt in ("bc1", "bc3", "bc7", "rgba8", "bgra8"))
            self.assertEqual(fi["bits_per_element"], total_bits, fmt)
            self.assertEqual(fi["texels_per_element"], texels, fmt)
            self.assertEqual(fi["bitsperfrag"], total_bits // texels, fmt)
            self.assertEqual(fi["bytesperelem"], bytes_per_elem, fmt)
            self.assertEqual(fi["blockw"], block, fmt)
            self.assertEqual(fi["blockh"], block, fmt)
            self.assertEqual(fi["is_block_compressed"], texels > 1, fmt)

    def test_srgb_rejected_for_unorm_only_formats(self):
        for fmt in ("bc4", "bc5", "r8"):
            with self.assertRaises(tuv.ValidationError):
                tuv.format_info(fmt, True)
            # UNORM is accepted
            self.assertEqual(tuv.format_info(fmt, False)["chantype"],
                             tuv.GNM_IMG_NUM_FORMAT_UNORM)

    def test_unknown_format_rejected(self):
        for fmt in ("bc2", "bc6h", "dxt1", "astc4x4", ""):
            with self.assertRaises(tuv.ValidationError):
                tuv.format_info(fmt, False)
            with self.assertRaises(tuv.ValidationError):
                tuv.tight_mip_bytes(fmt, 4, 4)

    def test_tight_mip_bytes_block_and_linear(self):
        self.assertEqual(tuv.tight_mip_bytes("bc1", 4, 4), 8)
        self.assertEqual(tuv.tight_mip_bytes("bc1", 5, 5), 32)   # 2x2 blocks
        self.assertEqual(tuv.tight_mip_bytes("bc3", 500, 500), 250000)
        self.assertEqual(tuv.tight_mip_bytes("bc7", 940, 164), 154160)
        self.assertEqual(tuv.tight_mip_bytes("bc5", 1024, 1024), 1048576)
        self.assertEqual(tuv.tight_mip_bytes("rgba8", 496, 1000), 1984000)
        self.assertEqual(tuv.tight_mip_bytes("bgra8", 1450, 427), 2476600)
        self.assertEqual(tuv.tight_mip_bytes("r8", 1, 1), 1)


class PlanGeometryTests(unittest.TestCase):
    def test_bc7_940x164_descriptor_and_geometry(self):
        expected = {
            13: dict(size=184320, align=256, pitch=960, tiling=13,
                     mip_pitch=960, mip_h=192, mip_size=184320, am=2, banks=0,
                     desc=[0x00100000, 0x26900000, 0x7028C3AB, 0x94D00FAC,
                           0x0077E000, 0x00002000, 0, 0],
                     hex="0000100000009026abc32870ac0fd09400e07700002000000000000000000000"),
            14: dict(size=262144, align=65536, pitch=1024, tiling=14,
                     mip_pitch=1024, mip_h=256, mip_size=262144, am=4, banks=2,
                     desc=[0x00100000, 0x26900000, 0x7028C3AB, 0x94E00FAC,
                           0x007FE000, 0x00002000, 0, 0],
                     hex="0000100000009026abc32870ac0fe09400e07f00002000000000000000000000"),
        }
        for tm, e in expected.items():
            p = tuv.plan_texture("bc7", True, 940, 164, 1, tm)
            self.assertEqual(p["size"], e["size"])
            self.assertEqual(p["align"], e["align"])
            self.assertEqual(p["pitch"], e["pitch"])
            self.assertEqual(p["tilingindex"], e["tiling"])
            self.assertEqual(p["format_asuint"], 0x00FAC929)
            self.assertEqual(p["desc"], e["desc"])
            self.assertEqual(p["descriptor_hex"], e["hex"])
            self.assertEqual(len(p["mip"]), 1)
            m = p["mip"][0]
            self.assertEqual((m["pitch"], m["height"], m["surfacesize"], m["arraymode"],
                              m["banks"], m["offset"], m["size_off"]),
                             (e["mip_pitch"], e["mip_h"], e["mip_size"], e["am"],
                              e["banks"], 0, e["mip_size"]))
            self.assertEqual(p["tight_size"], 154160)
            self.assertEqual(p["pow2pad"], 0)

    def test_bc7_1024_pow2_11_mips_downgrade_and_padding(self):
        p13 = tuv.plan_texture("bc7", True, 1024, 1024, 11, 13)
        p14 = tuv.plan_texture("bc7", True, 1024, 1024, 11, 14)
        self.assertEqual(p13["size"], 1402880)
        self.assertEqual(p14["size"], 1402880)
        self.assertEqual(p13["align"], 256)
        self.assertEqual(p14["align"], 65536)
        self.assertEqual(p13["pow2pad"], 1)
        self.assertEqual(p14["pow2pad"], 1)
        self.assertEqual(p13["desc"], [0x00100000, 0x26900000, 0x70FFC3FF, 0x96DA0FAC,
                                       0x007FE000, 0x00002000, 0, 0])
        self.assertEqual(p14["desc"], [0x00100000, 0x26900000, 0x70FFC3FF, 0x96EA0FAC,
                                       0x007FE000, 0x00002000, 0, 0])
        self.assertEqual(len(p14["mip"]), 11)
        # Mip0..2 stay macro-tiled THIN_2D (14); mip3..10 downgrade to micro THIN_1D (13).
        self.assertEqual([m["tilemode"] for m in p14["mip"]],
                         [14, 14, 14] + [13] * 8)
        self.assertEqual([m["sitilemode"] for m in p14["mip"]], [14, 14, 14] + [13] * 8)
        self.assertEqual([m["arraymode"] for m in p14["mip"]], [4, 4, 4] + [2] * 8)
        self.assertEqual([m["surfacesize"] for m in p14["mip"]],
                         [1048576, 262144, 65536, 16384, 4096] + [1024] * 6)
        # Offsets are contiguous and sum to the total size reported by CalcByteSize.
        off = 0
        for m in p14["mip"]:
            self.assertEqual(m["offset"], off)
            off += m["surfacesize"]
        self.assertEqual(off, p14["size"])

    def test_bc3_500x500_1x1_bounds(self):
        p14 = tuv.plan_texture("bc3", True, 500, 500, 1, 14)
        self.assertEqual((p14["size"], p14["align"], p14["pitch"]), (262144, 65536, 512))
        self.assertEqual(p14["desc"][:6],
                         [0x00100000, 0x26500000, 0x707CC1F3, 0x94E00FAC, 0x003FE000, 0x00002000])
        # 1x1 BC3 still occupies a full padded 32x32-texel micro tile (4x4 blocks -> 8x8 -> 32x32).
        p1 = tuv.plan_texture("bc3", True, 1, 1, 1, 13)
        self.assertEqual((p1["size"], p1["pitch"], p1["mip"][0]["height"], p1["align"]),
                         (1024, 32, 32, 256))
        self.assertEqual(p1["tight_size"], 16)

    def test_r8_and_bc4_descriptors(self):
        p = tuv.plan_texture("r8", False, 64, 64, 5, 14)
        self.assertEqual((p["size"], p["align"], p["pitch"], p["pow2pad"]), (38272, 32768, 256, 1))
        self.assertEqual(p["desc"], [0x00100000, 0x00100000, 0x700FC03F, 0x96E40204,
                                     0x001FE000, 0x00002000, 0, 0])
        # Helper-only BC4 has a valid mapping/plan but no shipped payload.
        b13 = tuv.plan_texture("bc4", False, 37, 21, 1, 13)
        b14 = tuv.plan_texture("bc4", False, 37, 21, 1, 14)
        self.assertEqual((b13["format_asuint"], b13["size"], b13["align"]),
                         (0x00204026, 1024, 256))
        self.assertEqual((b14["format_asuint"], b14["size"], b14["align"]),
                         (0x00204026, 65536, 65536))
        self.assertEqual(b13["desc"][:6],
                         [0x00100000, 0x02600000, 0x70050024, 0x94D00204, 0x0007E000, 0x00002000])
        self.assertEqual(b14["desc"][3], 0x94E00204)

    def test_linear_formats_honor_pitch(self):
        p = tuv.plan_texture("rgba8", True, 496, 1000, 1, 13, pitch_in=496)
        self.assertEqual((p["size"], p["align"], p["pitch"]), (1984000, 256, 496))
        self.assertEqual(p["desc"][2], 0x70F9C1EF)
        self.assertEqual(p["desc"][4], 0x003DE000)
        q = tuv.plan_texture("bgra8", True, 1450, 427, 1, 14, pitch_in=1450)
        self.assertEqual(q["format_asuint"], 0x00F2E90A)
        self.assertEqual(q["pitch"], 1536)
        self.assertEqual(q["size"], 2752512)
        self.assertEqual(q["tight_size"], 2476600)

    def test_plan_texture_rejects_invalid_inputs(self):
        bad_calls = [
            dict(fmt_name="bc7", srgb=True, width=0, height=4, mips=1, tilemode=13),
            dict(fmt_name="bc7", srgb=True, width=4, height=4, mips=0, tilemode=13),
            dict(fmt_name="bc7", srgb=True, width=4, height=4, mips=17, tilemode=13),
            dict(fmt_name="bc7", srgb=True, width=16385, height=4, mips=1, tilemode=13),
            dict(fmt_name="bc7", srgb=True, width=4, height=4, mips=1, tilemode=0x1F),
            dict(fmt_name="bc7", srgb=True, width=4, height=4, mips=1, tilemode=0x8),
            dict(fmt_name="bc7", srgb=True, width=4, height=4, mips=1, tilemode=13,
                 numfragments=1),
            dict(fmt_name="bc7", srgb=True, width=4, height=4, mips=1, tilemode=13,
                 base_address=0x10000080),
            dict(fmt_name="bc5", srgb=True, width=4, height=4, mips=1, tilemode=13),
            dict(fmt_name="bc2", srgb=False, width=4, height=4, mips=1, tilemode=13),
        ]
        for kw in bad_calls:
            with self.subTest(kw=kw), self.assertRaises(tuv.ValidationError):
                tuv.plan_texture(**kw)


class GoldenVectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        cls.manifest_bytes = MANIFEST_PATH.read_bytes()
        cls.manifest = json.loads(cls.manifest_bytes.decode("utf-8"))
        cls.manifest_sha = hashlib.sha256(cls.manifest_bytes).hexdigest()

    def test_golden_header_and_totals(self):
        g = self.golden
        self.assertEqual(g["schema"], "dgps4.texture_upload_golden/1")
        self.assertEqual(g["source_manifest_sha256"], MANIFEST_SHA256)
        self.assertEqual(g["source_manifest_sha256"], self.manifest_sha)
        self.assertEqual(g["shape_count"], 203)
        self.assertEqual(g["entry_count"], 1178)
        self.assertEqual(len(g["shapes"]), 203)
        self.assertEqual(g["reference"]["open_gnm_pin"],
                         "4b295ca54c82c83acf308d1c646a2dfa9ae57350")
        self.assertEqual(len(g["reference"]["open_gnm_patches"]), 5)
        self.assertEqual(g["reference"]["create_info_numfragments"], 0)
        self.assertEqual(g["totals"], {
            "tight": 2555798550,
            "thin1d": 2585667072,
            "thin2d": 2815280384,
        })

    def test_python_planner_matches_all_golden_shapes(self):
        checked = 0
        for sh in self.golden["shapes"]:
            key = tuv.shape_key_of(sh)
            fmt, srgb, w, h, mips, pitch_in = key
            for tm_name in ("thin1d", "thin2d"):
                tm = tuv.TILEMODE_NAMES[tm_name]
                native = sh["plans"][tm_name]
                py_plan = tuv.plan_texture(fmt, srgb, w, h, mips, tm, pitch_in)
                diffs = tuv.diff_probe_dicts(native, tuv.probe_plan_dict(py_plan))
                self.assertEqual(diffs, [], "%s %s: %s" % (tuv.shape_label(key), tm_name, diffs[:3]))
                checked += 1
        self.assertEqual(checked, 406)

    def test_validate_corpus_with_golden(self):
        report = tuv.validate_corpus(self.manifest, self.golden, self.manifest_sha)
        self.assertEqual(report["errors"], [])
        self.assertTrue(report["ok"])
        self.assertEqual(report["schema"], "dgps4.texture_upload_validation/1")
        self.assertTrue(report["golden_checked"])
        self.assertEqual(report["golden_shape_count"], 203)
        c = report["counts"]
        self.assertEqual(c["manifest_entries"], 2633)
        self.assertEqual(c["texture_entries"], 1178)
        self.assertEqual(c["unique_shapes"], 203)
        self.assertEqual(c["plans_checked"], 2356)
        self.assertEqual(c["packs"], {"textures": 1047, "ui": 131})
        self.assertEqual(c["codecs"], {"none": 1101, "zlib": 77})
        self.assertEqual(c["residency"], {"ondemand": 1060, "preload": 118})
        self.assertEqual(c["mip_distribution"], {
            "1": 895, "5": 1, "8": 2, "9": 4, "10": 56, "11": 218, "12": 2})

        self.assertEqual(sorted(report["formats"]), sorted(EXPECTED_FORMAT_STATS))
        for fmt, exp in EXPECTED_FORMAT_STATS.items():
            got = report["formats"][fmt]
            self.assertEqual(
                (got["entries"], got["srgb"], got["stored_bytes"], got["tight_bytes"],
                 got["thin1d_bytes"], got["thin2d_bytes"]),
                exp, fmt)
            self.assertEqual(got["unorm"], got["entries"] - got["srgb"], fmt)
            self.assertEqual(got["entries"], got["zlib_entries"] + got["none_entries"], fmt)
            if fmt == "rgba8":
                self.assertEqual(got["zlib_entries"], 77)
            else:
                self.assertEqual(got["none_entries"], got["entries"])

        t = report["totals"]
        self.assertEqual(t["stored_bytes"], 1138178129)
        self.assertEqual(t["raw_bytes"], 2555798550)
        self.assertEqual(t["tight_bytes"], 2555798550)
        self.assertEqual(t["thin1d_bytes"], 2585667072)
        self.assertEqual(t["thin2d_bytes"], 2815280384)
        self.assertEqual(t["thin1d_delta_pct"], 1.17)
        self.assertEqual(t["thin2d_delta_pct"], 10.15)
        self.assertEqual(t["mib"], {
            "stored": 1085.45, "raw": 2437.4, "tight": 2437.4,
            "thin1d": 2465.88, "thin2d": 2684.86})

        nz = report["nonzlib"]
        self.assertEqual(nz["tight_bytes"], 1059831930)
        self.assertEqual(nz["thin1d_bytes"], 1086700800)
        self.assertEqual(nz["thin2d_bytes"], 1246184704)
        self.assertEqual(nz["thin1d_delta_pct"], 2.54)
        self.assertEqual(nz["thin2d_delta_pct"], 17.58)
        self.assertEqual(nz["mib"], {"tight": 1010.73, "thin1d": 1036.36, "thin2d": 1188.45})

        zl = report["zlib_rgba8"]
        self.assertEqual(zl["entities"], 77)
        self.assertEqual(zl["stored_bytes"], 78346199)
        self.assertEqual(zl["tight_bytes"], 1495966620)
        self.assertEqual(zl["thin1d_bytes"], 1498966272)
        self.assertEqual(zl["thin2d_bytes"], 1569095680)
        self.assertEqual(zl["thin1d_delta_pct"], 0.2)
        self.assertEqual(zl["thin2d_delta_pct"], 4.89)
        self.assertEqual(zl["mib"], {"stored": 74.72, "tight": 1426.66,
                                     "thin1d": 1429.53, "thin2d": 1496.41})

        lim = report["limits"]
        self.assertEqual(lim["max_dimension"], 16384)
        self.assertEqual(lim["max_pitch"], 16384)
        self.assertEqual(lim["max_mips"], 16)
        self.assertEqual(lim["base_address_alignment_bytes"], 256)
        self.assertIn("PENDING", lim["console_status"])
        self.assertEqual(lim["open_gnm_pin"], "4b295ca54c82c83acf308d1c646a2dfa9ae57350")

    def test_unsupported_paths_are_explicit(self):
        report = tuv.validate_corpus(self.manifest, None, self.manifest_sha)
        self.assertTrue(report["ok"])
        by_id = {u["id"]: u for u in report["unsupported_paths"]}
        for uid in ("bc2", "bc6h", "bc4", "rgba8-codec-none", "unknown-codec",
                    "non-2d-msaa", "tilemode-other"):
            self.assertIn(uid, by_id)
            self.assertGreater(len(by_id[uid]["evidence"]), 20, uid)
            self.assertGreater(len(by_id[uid]["plan"]), 20, uid)
        self.assertEqual(by_id["bc4"]["status"], "helper-only-no-shipped-payload")
        self.assertIn("0 of 1,178", by_id["bc4"]["evidence"])

    def test_golden_mismatch_and_missing_shape_detected(self):
        bad = json.loads(json.dumps(self.golden))
        bad["shapes"][0]["plans"]["thin1d"]["size"] += 1
        report = tuv.validate_corpus(self.manifest, bad, self.manifest_sha)
        self.assertFalse(report["ok"])
        self.assertTrue(any("golden mismatch" in e for e in report["errors"]))

        missing = json.loads(json.dumps(self.golden))
        missing["shapes"] = missing["shapes"][1:]
        report2 = tuv.validate_corpus(self.manifest, missing, self.manifest_sha)
        self.assertFalse(report2["ok"])
        self.assertTrue(any("missing from golden" in e for e in report2["errors"]))

        wrong_sha = dict(self.golden, source_manifest_sha256="0" * 64)
        with self.assertRaises(tuv.ValidationError):
            tuv.validate_corpus(self.manifest, wrong_sha, self.manifest_sha)

    def test_texture_fragment_crosscheck(self):
        frag = json.loads(FRAGMENT_PATH.read_text(encoding="utf-8"))
        res = tuv.crosscheck_texture_fragment(self.manifest, frag)
        self.assertEqual(res["entries"], 1101)
        self.assertEqual(res["manifest_non_zlib_entries"], 1101)
        self.assertEqual(res["missing_or_mismatched"], 0)
        self.assertEqual(res["extra_fragment_entries"], 0)
        self.assertEqual(res["metadata_mismatches"], 0)
        # Tamper detection: wrong width and an extra entry are both reported.
        tampered = json.loads(json.dumps(frag))
        tampered["entries"][0]["meta"]["width"] += 1
        tampered["entries"].append({"path": "textures/extra", "meta": {}})
        res2 = tuv.crosscheck_texture_fragment(self.manifest, tampered)
        self.assertEqual(res2["missing_or_mismatched"], 1)
        self.assertEqual(res2["extra_fragment_entries"], 1)
        self.assertEqual(res2["metadata_mismatches"], 2)


class EntryMetadataTests(unittest.TestCase):
    def test_accepts_every_shipped_format(self):
        cases = [
            ("bc1", True, 16, 16, 1, None),
            ("bc3", True, 20, 20, 1, None),
            ("bc5", False, 32, 32, 5, None),
            ("bc7", True, 940, 164, 1, None),
            ("rgba8", True, 496, 1000, 1, 496),
            ("bgra8", False, 64, 32, 2, 64),
            ("r8", False, 512, 1, 10, 512),
        ]
        for fmt, srgb, w, h, mips, pitch in cases:
            entry, raw, _stored = make_entry(fmt=fmt, srgb=srgb, w=w, h=h, mips=mips,
                                             pitch=pitch)
            key, tight = tuv.validate_entry_metadata(entry)
            expected_pitch = (pitch if pitch is not None else w) if tuv.FORMAT_TABLE[fmt]["texels_per_element"] == 1 else 0
            self.assertEqual(key, (fmt, srgb, w, h, mips, expected_pitch))
            self.assertEqual(tight, len(raw))

    def test_accepts_zlib_rgba8(self):
        entry, raw, stored = make_entry(fmt="rgba8", srgb=True, w=32, h=16, mips=1,
                                        codec="zlib", pitch=32)
        self.assertLess(len(stored), len(raw))
        key, tight = tuv.validate_entry_metadata(entry)
        self.assertEqual(key, ("rgba8", True, 32, 16, 1, 32))
        self.assertEqual(tight, len(raw))

    def test_rejects_bad_metadata(self):
        good, _raw, _stored = make_entry(fmt="bc7", srgb=True, w=8, h=8, mips=1)

        def mutated(**kw):
            e = json.loads(json.dumps(good))
            for k, v in kw.items():
                if k == "meta":
                    e["meta"].update(v)
                else:
                    e[k] = v
            return e

        cases = {
            "top-level format mismatch": mutated(format="bc3"),
            "unknown pixel_format": mutated(format="bc2", meta={"pixel_format": "bc2"}),
            "helper-only bc4": mutated(format="bc4", meta={"pixel_format": "bc4",
                                                           "srgb": False}),
            "bc6h unsupported": mutated(format="bc6h", meta={"pixel_format": "bc6h"}),
            "srgb non-bool": mutated(meta={"srgb": 1}),
            "zero width": mutated(meta={"width": 0}),
            "negative height": mutated(meta={"height": -4}),
            "mip_count zero": mutated(meta={"mip_count": 0}),
            "mip_count 17": mutated(meta={"mip_count": 17}),
            "width >16384": mutated(meta={"width": 16385}),
            "height >16384": mutated(meta={"height": 20000}),
            "storage loose": mutated(storage="loose"),
            "pack other": mutated(pack="audio"),
            "codec lz4": mutated(codec="lz4"),
            "codec none size mismatch": mutated(size=good["size"] + 4),
            "offset unaligned 8": mutated(offset=8),
            "bad sha": mutated(sha256="xyz"),
            "sha length 63": mutated(sha256="a" * 63),
            "raw_size != tight": mutated(raw_size=good["raw_size"] + 8),
            "block with pitch": mutated(meta={"pitch_bytes": 8}),
            "not texture type": mutated(type="mesh"),
        }
        for name, entry in cases.items():
            with self.subTest(case=name), self.assertRaises(tuv.ValidationError):
                tuv.validate_entry_metadata(entry)

        # UNORM-only formats reject srgb=true but accept srgb=false.
        for fmt in ("bc5", "r8"):
            e, _r, _s = make_entry(fmt=fmt, srgb=False, w=8, h=8, mips=1)
            tuv.validate_entry_metadata(e)
            bad = json.loads(json.dumps(e))
            bad["meta"]["srgb"] = True
            with self.assertRaises(tuv.ValidationError):
                tuv.validate_entry_metadata(bad)

        # Linear format missing pitch_bytes or with non-tight pitch.
        lin, _r, _s = make_entry(fmt="rgba8", srgb=True, w=8, h=8, mips=1, pitch=8)
        e = json.loads(json.dumps(lin))
        del e["meta"]["pitch_bytes"]
        with self.assertRaises(tuv.ValidationError):
            tuv.validate_entry_metadata(e)
        e2 = json.loads(json.dumps(lin))
        e2["meta"]["pitch_bytes"] = 12
        with self.assertRaises(tuv.ValidationError):
            tuv.validate_entry_metadata(e2)
        e3 = json.loads(json.dumps(lin))
        e3["meta"]["pitch_bytes"] = 7  # not divisible by 4
        with self.assertRaises(tuv.ValidationError):
            tuv.validate_entry_metadata(e3)

    def test_offset_alignment_accepts_16(self):
        e, _r, _s = make_entry(fmt="bc7", srgb=True, w=8, h=8, mips=1, offset=16)
        tuv.validate_entry_metadata(e)


class PayloadVerificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="p62_payload_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _synth_specs(self):
        bc7, raw_bc7, stored_bc7 = make_entry(
            path="textures/synth/bc7", fmt="bc7", srgb=True, w=8, h=8, mips=1)
        rgba, raw_rgba, stored_rgba = make_entry(
            path="textures/ui/synth/rgba8_zlib", fmt="rgba8", srgb=True, w=8, h=4, mips=1,
            codec="zlib", pack="ui", pitch=8)
        r8, raw_r8, stored_r8 = make_entry(
            path="textures/synth/r8", fmt="r8", srgb=False, w=16, h=2, mips=1, pack="textures",
            pitch=16)
        return [(bc7, raw_bc7, stored_bc7), (rgba, raw_rgba, stored_rgba),
                (r8, raw_r8, stored_r8)]

    def test_verify_payloads_synthetic_ok(self):
        specs = self._synth_specs()
        manifest = build_synthetic_bundle(self.tmp, specs)
        stats = tuv.verify_payloads(manifest, self.tmp, {})
        self.assertEqual(stats["entries"], 3)
        self.assertEqual(stats["zlib_entries"], 1)
        self.assertEqual(stats["sha256_ok"], 3)
        self.assertEqual(stats["raw_size_ok"], 3)
        self.assertEqual(stats["stored_bytes"], sum(e["size"] for e, _r, _s in specs))
        self.assertEqual(stats["raw_bytes"], sum(e["raw_size"] for e, _r, _s in specs))
        self.assertEqual(stats["zlib_stored_bytes"], specs[1][0]["size"])
        self.assertEqual(stats["zlib_raw_bytes"], specs[1][0]["raw_size"])
        self.assertEqual(sorted(stats["packs"]), ["textures", "ui"])
        self.assertEqual(stats["packs"]["textures"]["entries"], 2)
        self.assertEqual(stats["packs"]["ui"]["entries"], 1)
        self.assertEqual(stats["packs"]["ui"]["zlib_entries"], 1)
        self.assertTrue(all(p["sha256_verified"] for p in stats["packs"].values()))

    def test_entry_raw_payload_synthetic(self):
        specs = self._synth_specs()
        manifest = build_synthetic_bundle(self.tmp, specs)
        for entry, raw, _stored in specs:
            got = tuv.entry_raw_payload(manifest, entry, self.tmp, {})
            self.assertEqual(got, raw)
        # tampered manifest sha is rejected
        bad = json.loads(json.dumps(specs[1][0]))
        bad["sha256"] = "0" * 64
        with self.assertRaises(tuv.ValidationError):
            tuv.entry_raw_payload(manifest, bad, self.tmp, {})

    def test_verify_payloads_detects_corruption(self):
        specs = self._synth_specs()
        manifest = build_synthetic_bundle(self.tmp, specs)
        pack_file = self.tmp / "textures.dgpack"
        original = pack_file.read_bytes()

        # 1. Flip one payload byte but fix pack sha256 so only entry sha catches it.
        data = bytearray(original)
        bc7 = specs[0][0]
        data[bc7["offset"] + 3] ^= 0xFF
        pack_file.write_bytes(bytes(data))
        m = json.loads(json.dumps(manifest))
        for p in m["packs"]:
            if p["id"] == "textures":
                p["sha256"] = hashlib.sha256(bytes(data)).hexdigest()
        with self.assertRaises(tuv.ValidationError):
            tuv.verify_payloads(m, self.tmp, {})
        pack_file.write_bytes(original)
        for p in manifest["packs"]:
            if p["id"] == "textures":
                p["sha256"] = hashlib.sha256(original).hexdigest()

        # 2. Wrong pack sha256.
        m = json.loads(json.dumps(manifest))
        for p in m["packs"]:
            if p["id"] == "textures":
                p["sha256"] = "1" * 64
        with self.assertRaises(tuv.ValidationError):
            tuv.verify_payloads(m, self.tmp, {})

        # 3. Wrong pack size.
        m = json.loads(json.dumps(manifest))
        for p in m["packs"]:
            if p["id"] == "textures":
                p["bytes"] += 1
        with self.assertRaises(tuv.ValidationError):
            tuv.verify_payloads(m, self.tmp, {})

        # 4. Corrupt zlib stream.
        ui_file = self.tmp / "ui.dgpack"
        ui_orig = ui_file.read_bytes()
        data = bytearray(ui_orig)
        rgba = specs[1][0]
        data[rgba["offset"] + 1] ^= 0x55
        ui_file.write_bytes(bytes(data))
        m = json.loads(json.dumps(manifest))
        for p in m["packs"]:
            if p["id"] == "ui":
                p["sha256"] = hashlib.sha256(bytes(data)).hexdigest()
        with self.assertRaises(tuv.ValidationError):
            tuv.verify_payloads(m, self.tmp, {})
        ui_file.write_bytes(ui_orig)

        # 5. Missing pack file.
        pack_file.unlink()
        with self.assertRaises(tuv.ValidationError):
            tuv.verify_payloads(manifest, self.tmp, {})

    def test_real_bundle_samples(self):
        bundle_dir = os.environ.get("DGPS4_BUNDLE_DIR")
        if not bundle_dir and Path(r"C:\dgps4-cache\bundle-uniform720-v1").is_dir():
            bundle_dir = r"C:\dgps4-cache\bundle-uniform720-v1"
        if not bundle_dir or not (Path(bundle_dir) / "manifest.json").is_file():
            self.skipTest("DGPS4_BUNDLE_DIR not set and default cache absent")
        bundle_dir = Path(bundle_dir)
        manifest_bytes = (bundle_dir / "manifest.json").read_bytes()
        self.assertEqual(hashlib.sha256(manifest_bytes).hexdigest(), MANIFEST_SHA256)
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        by_path = {e["path"]: e for e in tuv.manifest_textures(manifest)}
        samples = {
            "textures/ui/common/texture/base_button_normal_": (
                154160, "6b96aebe6c6a09d91c8738568bd54cf85edeb36f2f21ec2d03645b5964129946"),
            "textures/ui/common/texture/help_icon": (
                250000, "028f00d1db2ba29b859461a33ac6387a7e10fbed949e77b7a42c29a8c577a578"),
            "textures/ui/anim/pf_ghost_a_00_goldkey_menu/p0": (
                1984000, "41087895bf1e5a0c4d10411ee1a029458593ef603249b73e95f02e52ce21f3b3"),
        }
        pc = {}
        for path, (size, sha) in samples.items():
            raw = tuv.entry_raw_payload(manifest, by_path[path], bundle_dir, pc)
            self.assertEqual(len(raw), size, path)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), sha, path)


class NativeProbeTests(unittest.TestCase):
    def _dll(self):
        return os.environ.get("DGPS4_GNM_PROBE_DLL")

    def _bundle(self):
        b = os.environ.get("DGPS4_BUNDLE_DIR")
        if not b and Path(r"C:\dgps4-cache\bundle-uniform720-v1").is_dir():
            b = r"C:\dgps4-cache\bundle-uniform720-v1"
        return b

    def test_native_probe_matches_python_plan(self):
        dll = self._dll()
        if not dll or not Path(dll).is_file():
            self.skipTest("DGPS4_GNM_PROBE_DLL not set")
        probe = tuv.NativeProbe(dll)
        cases = [
            ("bc7", True, 940, 164, 1, 13, 0),
            ("bc7", True, 1024, 1024, 11, 14, 0),
            ("bc3", True, 500, 500, 1, 14, 0),
            ("bc5", False, 1024, 1024, 11, 13, 0),
            ("bc1", True, 512, 2048, 12, 14, 0),
            ("rgba8", True, 496, 1000, 1, 13, 496),
            ("bgra8", True, 1450, 427, 1, 14, 1450),
            ("r8", False, 64, 64, 5, 14, 64),
            ("bc4", False, 37, 21, 1, 14, 0),
        ]
        for fmt, srgb, w, h, mips, tm, pitch in cases:
            native = probe.probe(fmt, srgb, w, h, mips, tm, 0, pitch)
            py = tuv.plan_texture(fmt, srgb, w, h, mips, tm, pitch)
            diffs = tuv.diff_probe_dicts(native, tuv.probe_plan_dict(py))
            self.assertEqual(diffs, [], (fmt, w, h, mips, tm, diffs[:3]))

    def test_stage_real_payloads_roundtrip(self):
        dll = self._dll()
        bundle = self._bundle()
        if not dll or not Path(dll).is_file() or not bundle or not Path(bundle).is_dir():
            self.skipTest("DGPS4_GNM_PROBE_DLL / DGPS4_BUNDLE_DIR not set")
        manifest_bytes = MANIFEST_PATH.read_bytes()
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        msha = hashlib.sha256(manifest_bytes).hexdigest()
        golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
        by_path = {e["path"]: e for e in tuv.manifest_textures(manifest)}
        tmp = Path(tempfile.mkdtemp(prefix="p62_stage_test_"))
        try:
            # BC7 940x164 span: p60 base_button_normal_ real UI payload.
            r1 = tuv.stage_entry(
                manifest, golden, msha, by_path["textures/ui/common/texture/base_button_normal_"],
                Path(bundle), dll, tmp, ["thin1d", "thin2d"], {})
            s1_13 = r1["plans"]["thin1d"]
            s1_14 = r1["plans"]["thin2d"]
            self.assertTrue(s1_13["roundtrip_exact"])
            self.assertTrue(s1_14["roundtrip_exact"])
            self.assertEqual(s1_13["tiled_buffer_bytes"], 184320)
            self.assertEqual(s1_14["tiled_buffer_bytes"], 262144)
            self.assertEqual(s1_13["tiled_sha256"],
                             "2ff89c2fa930b3a24fb20d0a44c08406c86ef5d7816e185da0c8889e48e30cc0")
            self.assertEqual(s1_14["tiled_sha256"],
                             "b54f73f962684d3822ab69b85acaf8f5237ddd9b4756f35ef6ac3653455da631")
            self.assertEqual(s1_13["descriptor_hex"],
                             "0000100000009026abc32870ac0fd09400e07700002000000000000000000000")
            self.assertEqual(s1_14["descriptor_hex"],
                             "0000100000009026abc32870ac0fe09400e07f00002000000000000000000000")
            self.assertEqual((tmp / s1_13["tiled_buffer_file"]).stat().st_size, 184320)
            self.assertEqual((tmp / s1_13["descriptor_file"]).stat().st_size, 32)

            # zlib RGBA8 flipbook page: decompresses then tiles/detiles to raw.
            r2 = tuv.stage_entry(
                manifest, golden, msha,
                by_path["textures/ui/anim/pf_ghost_a_00_goldkey_menu/p0"],
                Path(bundle), dll, tmp, ["thin1d", "thin2d"], {})
            self.assertEqual(r2["raw_sha256"],
                             "41087895bf1e5a0c4d10411ee1a029458593ef603249b73e95f02e52ce21f3b3")
            s2_13 = r2["plans"]["thin1d"]
            s2_14 = r2["plans"]["thin2d"]
            self.assertTrue(s2_13["roundtrip_exact"])
            self.assertTrue(s2_14["roundtrip_exact"])
            self.assertEqual(s2_13["tiled_buffer_bytes"], 1984000)
            self.assertEqual(s2_14["tiled_buffer_bytes"], 2097152)
            self.assertEqual(s2_13["tiled_sha256"],
                             "153c8ef521dbd934a546bb0c96e898ba5a84e34f3e8430790f67259d5a2b8db2")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class CliTests(unittest.TestCase):
    def test_cli_plan_and_json_report_synthetic(self):
        tmp = Path(tempfile.mkdtemp(prefix="p62_cli_"))
        try:
            specs = [make_entry(path="textures/synth/bc7", fmt="bc7", srgb=True,
                                w=8, h=8, mips=1)]
            manifest = build_synthetic_bundle(tmp, specs)
            mpath = tmp / "manifest.json"
            mpath.write_text(json.dumps(manifest), encoding="utf-8")
            out_json = tmp / "report.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = tuv.main(["--manifest", str(mpath), "--no-golden", "--no-fragment",
                               "--json-out", str(out_json)])
            self.assertEqual(rc, 0)
            self.assertIn("PASS: texture upload validation OK", buf.getvalue())
            report = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertTrue(report["ok"])
            self.assertEqual(report["counts"]["texture_entries"], 1)
            self.assertEqual(report["counts"]["plans_checked"], 2)
            self.assertEqual(report["formats"]["bc7"]["thin1d_bytes"], 1024)

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = tuv.main(["--manifest", str(mpath), "--no-golden", "--no-fragment",
                               "--plan", "textures/synth/bc7", "--tilemode", "thin2d"])
            self.assertEqual(rc, 0)
            plan = json.loads(buf.getvalue())
            self.assertEqual(plan["size"], 65536)  # 8x8 BC7 -> 64x64-block macro tile
            self.assertEqual(plan["align"], 65536)
            self.assertEqual(plan["tilemode"], "thin2d")
            self.assertEqual(plan["entry"]["path"], "textures/synth/bc7")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
