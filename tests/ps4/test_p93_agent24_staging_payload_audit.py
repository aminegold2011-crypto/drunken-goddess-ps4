#!/usr/bin/env python3
"""Unit + negative-control tests for p93 agent-24 staging/payload auditor.

Run directly:  python tests/ps4/test_p93_agent24_staging_payload_audit.py
or via pytest/unittest discovery.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
AUDIT_PATH = REPO_ROOT / "tools" / "ps4" / "p93" / "agent24" / "audit_staging_payload_agent24.py"
VALIDATE_SB = REPO_ROOT / "scripts" / "ps4" / "opengnm" / "validate_sb.py"
DEFAULT_CONTRACT = AUDIT_PATH.parent / "contract_default.json"
REAL_STALE_SHA = "1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab"
REAL_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
VERIFY_KEYS = ["probe", "decode", "faststart", "no_ctts", "frames", "fps", "duration", "audio"]
CHECK_KEYS = ["probe_ok", "faststart_ok", "decode_ok", "frames_ok", "fps_ok", "duration_ok", "audio_ok", "no_ctts_ok"]
MANIFEST_PATHS = [
    "analysis/video/prepared_movies_manifest.json",
    "assets/prepared_movies_manifest.json",
    "movies/prepared_movies_manifest.json",
]
BOOT_DEFS = [
    ("analysis/gameplay/blueprint_probe.json", b'{"synthetic": "blueprint_probe"}\n'),
    ("analysis/gameplay/extracted/event_scripts/title.json", b'{"synthetic": "title"}\n'),
    ("analysis/video/video_inventory.json", b'{"synthetic": "video_inventory"}\n'),
]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


AUDIT = _load_module("audit_staging_payload_agent24_tested", AUDIT_PATH)
VALIDATOR = AUDIT.load_validator(VALIDATE_SB)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def box(btype: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + btype + payload


def make_mp4(payload: bytes, width: int = 1280, height: int = 720) -> bytes:
    ftyp = box(b"ftyp", b"isom" + struct.pack(">I", 0x200) + b"isomiso2avc1mp41")
    tkhd_payload = bytearray(84)
    struct.pack_into(">II", tkhd_payload, 76, width << 16, height << 16)
    tkhd = box(b"tkhd", bytes(tkhd_payload))
    hdlr_payload = bytearray(32)
    hdlr_payload[8:12] = b"vide"
    hdlr = box(b"hdlr", bytes(hdlr_payload))
    mdia = box(b"mdia", hdlr)
    trak = box(b"trak", tkhd + mdia)
    moov = box(b"moov", trak)
    mdat = box(b"mdat", payload)
    return ftyp + moov + mdat


def make_sb(stage_type: int = 2, target: int = 1) -> bytes:
    """Smallest .sb binary accepted by scripts/ps4/opengnm/validate_sb.py."""
    pssl_header = 0x24
    gnm_header = 0x10
    binfo = 0x1C
    gcn_code_size = 0x1C
    code_start = pssl_header + gnm_header
    orb = code_start + gcn_code_size
    buf = bytearray(orb + binfo)
    buf[0] = 0
    buf[1] = 4
    buf[13] = 1
    struct.pack_into("<I", buf, 16, 0x40)  # pssl_codesize
    struct.pack_into("<I", buf, pssl_header, 0x72646853)  # Shdr
    buf[pssl_header + 8] = stage_type
    buf[pssl_header + 11] = target
    buf[code_start:orb] = b"\x90" * gcn_code_size
    buf[orb:orb + 7] = b"OrbShdr"
    struct.pack_into("<I", buf, orb + 8, gcn_code_size << 8)
    buf[orb + 12] = 0  # chunk_off
    buf[orb + 13] = 0  # num_slots
    struct.pack_into("<I", buf, orb + 16, 0x12345678)
    struct.pack_into("<I", buf, orb + 20, 0x9ABCDEF0)
    pad_len = (-gcn_code_size) & 7
    crc_region = bytes(buf[code_start:orb]) + bytes(pad_len) + bytes(buf[orb:orb + 24])
    crc = VALIDATOR.ps4_crc32(crc_region)
    struct.pack_into("<I", buf, orb + 24, crc)
    return bytes(buf)


def build_fixture(base: Path) -> dict:
    fx: dict = {}
    # Movies
    movie_payloads = [b"movie-zero-payload-" * 8, b"movie-one-payload-" * 11]
    movie_raw = [make_mp4(p) for p in movie_payloads]
    movie_pins = []
    for i, data in enumerate(movie_raw):
        movie_pins.append({"index": i, "name": f"movie_{i:02d}.mp4",
                           "bytes": len(data), "sha256": sha(data)})
    fx["movie_payloads"] = movie_payloads
    fx["movie_raw"] = movie_raw
    fx["movie_pins"] = movie_pins

    # Shader + regenerated shader manifest
    shader_bytes = make_sb(2, 1)
    tmp_dir = base / "_tmp_shader"
    tmp_dir.mkdir(exist_ok=True)
    tmp_sb = tmp_dir / "clear.frag.sb"
    tmp_sb.write_bytes(shader_bytes)
    entry = VALIDATOR.validate_shader(tmp_sb, VALIDATOR.REQUIRED_SHADERS["clear.frag.sb"], 1)
    tmp_sb.unlink()
    tmp_dir.rmdir()
    sh_manifest_obj = {"schema": 1, "target": "base", "gnm_target_mode": 1, "shaders": [entry]}
    lf_bytes = (json.dumps(sh_manifest_obj, indent=2) + "\n").encode("utf-8")
    crlf_bytes = lf_bytes.replace(b"\n", b"\r\n")
    fx["shader_bytes"] = shader_bytes
    fx["shader_pin"] = {"name": "clear.frag.sb", "path": "assets/shaders/clear.frag.sb",
                        "bytes": len(shader_bytes), "sha256": sha(shader_bytes)}
    fx["shader_manifest_lf_sha"] = sha(lf_bytes)
    fx["shader_manifest_sha"] = sha(crlf_bytes)

    # Boot files
    boot_files = []
    fx["boot_raw"] = {}
    for path, data in BOOT_DEFS:
        fx["boot_raw"][path] = data
        boot_files.append({"path": path, "bytes": len(data), "sha256": sha(data)})
    fx["boot_files"] = boot_files

    # Asset manifest + packs + bundle videos
    packs_raw = [("core", b"core-pack-bytes-" * 10), ("data", b"data-pack-bytes-" * 17)]
    pack_pins = [{"id": pid, "path": f"assets/packs/{pid}.dgpack",
                  "bytes": len(data), "sha256": sha(data)} for pid, data in packs_raw]
    fx["pack_raw"] = {f"assets/packs/{pid}.dgpack": data for pid, data in packs_raw}
    asset_manifest_obj = {
        "schema": "dg.asset-manifest/1",
        "manifest_version": 1,
        "game_id": "drunken-goddess-reflux",
        "build_id": "game-bundle-v2",
        "asset_root": "/app0/assets",
        "packs": [{"id": p["id"], "path": f"packs/{p['id']}.dgpack",
                   "bytes": p["bytes"], "sha256": p["sha256"]} for p in pack_pins],
        "entries": [{"path": "data/a"}, {"path": "data/b"}, {"path": "movies/movie_00"}],
    }
    asset_manifest_bytes = (json.dumps(asset_manifest_obj, indent=2) + "\n").encode("utf-8")
    fx["asset_manifest_bytes"] = asset_manifest_bytes
    fx["asset_manifest_obj"] = asset_manifest_obj
    fx["pack_pins"] = pack_pins

    # Uniform720 prepared movies manifest (2 synthetic movies)
    input_blobs = [b"source-input-zero", b"source-input-one"]
    videos = []
    digest_lines = []
    for i, pin in enumerate(movie_pins):
        in_sha = sha(input_blobs[i])
        videos.append({
            "index": i,
            "filename": f"T_{i}.mp4",
            "output_relpath": f"movies/{pin['name']}",
            "action": "transcode",
            "input": {"bytes": len(input_blobs[i]), "sha256": in_sha},
            "output": {
                "bytes": pin["bytes"], "sha256": pin["sha256"],
                "width": 1280, "height": 720,
                "video_codec": "h264", "profile": "High", "level": 40,
                "pix_fmt": "yuv420p", "faststart": True, "has_ctts": False,
            },
            "verify": {k: True for k in VERIFY_KEYS} | {"errors": [], "decode_errors": []},
            "ok": True,
            "errors": [],
        })
        digest_lines.append(f"{i}\ttranscode\t{in_sha}\t{pin['sha256']}\t{pin['bytes']}\n")
    pack_digest = sha("".join(digest_lines).encode("ascii"))
    summary = {
        "inputs": 2, "outputs": 2, "passed": 2, "failed": 0, "escalated": 0,
        "actions": {"transcode": 2},
        "input_audio_tracks": 1,
        "input_bytes": sum(len(b) for b in input_blobs),
        "output_bytes": sum(p["bytes"] for p in movie_pins),
        "output_resolutions": {"1280x720": 2},
        "output_video_profiles": {"High@L4.0": 2},
        "checks": {k: 2 for k in CHECK_KEYS},
        "pack_digest_sha256": pack_digest,
    }
    manifest_obj = {
        "schema": "dgps4.prepared-movies.v1",
        "task": "e10",
        "generated_utc": "2027-01-01T00:00:00Z",
        "generator": "tests",
        "policy": "uniform720",
        "source_manifest": {
            "schema": "dgps4.video-extraction.v1",
            "path": "analysis/video/extracted_manifest.json",
            "sha256": "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b",
            "videos": 2,
        },
        "tools": {}, "recipe": {}, "output": {},
        "summary": summary,
        "videos": videos,
    }
    manifest_lf = (json.dumps(manifest_obj, indent=2) + "\n").encode("utf-8")
    manifest_bytes = manifest_lf.replace(b"\n", b"\r\n")
    fx["manifest_obj"] = manifest_obj
    fx["manifest_bytes"] = manifest_bytes

    # Core app files
    fx["core_raw"] = {
        "eboot.bin": b"\x4f\x15\x3d\x1d" + b"EBOOT" * 8,
        "sce_sys/param.sfo": b"\x00PSF" + b"\x00" * 16,
        "sce_sys/icon0.png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 8,
        "sce_sys/about/right.sprx": b"SPRX" + b"\x00" * 12,
        "sce_module/libc.prx": b"SPRXlibc" + b"\x00" * 8,
        "sce_module/libSceFios2.prx": b"SPRXfios" + b"\x00" * 8,
    }
    staging_app = list(fx["core_raw"].keys())
    extract_required = [p for p in staging_app if p not in ("sce_sys/param.sfo", "sce_sys/icon0.png")]

    # Extras (3 boot + 3 manifests + shader + 2 loose movies = 9)
    extras_paths = set(MANIFEST_PATHS)
    extras_paths.update(fx["boot_raw"].keys())
    extras_paths.add("assets/shaders/clear.frag.sb")
    extras_paths.update(f"movies/{p['name']}" for p in movie_pins)
    extras_paths = sorted(extras_paths)
    assert len(extras_paths) == 9
    movie_pin_by_path = {f"movies/{p['name']}": p for p in movie_pins}
    shader_pin = fx["shader_pin"]
    boot_map = {b["path"]: b for b in boot_files}
    extras_files = []
    for path in extras_paths:
        if path in MANIFEST_PATHS:
            extras_files.append({"path": path, "bytes": len(manifest_bytes), "sha256": None,
                                 "dynamic_manifest_copy": True})
        elif path in movie_pin_by_path:
            p = movie_pin_by_path[path]
            extras_files.append({"path": path, "bytes": p["bytes"], "sha256": p["sha256"]})
        elif path == shader_pin["path"]:
            extras_files.append({"path": path, "bytes": shader_pin["bytes"],
                                 "sha256": shader_pin["sha256"]})
        else:
            b = boot_map[path]
            extras_files.append({"path": path, "bytes": b["bytes"], "sha256": b["sha256"]})
    prefix_counts = {}
    for path in extras_paths:
        k = path.split("/")[0]
        prefix_counts[k] = prefix_counts.get(k, 0) + 1

    total_pack_bytes = sum(p["bytes"] for p in pack_pins)
    total_movie_bytes = sum(p["bytes"] for p in movie_pins)
    contract = {
        "schema": AUDIT.CONTRACT_SCHEMA,
        "extras": {
            "count": len(extras_files),
            "prefix_counts": dict(sorted(prefix_counts.items())),
            "total_bytes": sum(e["bytes"] for e in extras_files),
            "files": extras_files,
        },
        "boot_files": boot_files,
        "movie_manifest": {
            "copies": list(MANIFEST_PATHS),
            "schema": "dgps4.prepared-movies.v1",
            "required_top_level_keys": ["schema", "task", "generated_utc", "generator", "policy",
                                        "source_manifest", "tools", "recipe", "output", "summary",
                                        "videos"],
            "policy": "uniform720",
            "expected_bytes": len(manifest_bytes),
            "movie_count": len(movie_pins),
            "dims": [1280, 720],
            "output_bytes": total_movie_bytes,
            "pack_digest_sha256": pack_digest,
            "source_manifest": dict(manifest_obj["source_manifest"]),
            "summary_expected": {
                "inputs": 2, "outputs": 2, "passed": 2, "failed": 0, "escalated": 0,
                "actions": {"transcode": 2},
                "input_audio_tracks": 1,
                "input_bytes": summary["input_bytes"],
                "output_bytes": total_movie_bytes,
                "output_resolutions": {"1280x720": 2},
                "output_video_profiles": {"High@L4.0": 2},
                "checks": {k: 2 for k in CHECK_KEYS},
            },
            "verify_keys_true": list(VERIFY_KEYS),
            "output_expected": {"video_codec": "h264", "profile": "High", "level": 40,
                                "pix_fmt": "yuv420p", "faststart": True, "has_ctts": False},
            "stale_action": {"sha256": REAL_STALE_SHA, "bytes": 165744, "policy": "action",
                             "output_bytes": 376766973},
        },
        "movies": {
            "count": len(movie_pins),
            "total_bytes": total_movie_bytes,
            "loose_dir": "movies",
            "bundle_dir": "assets/video",
            "dims": [1280, 720],
            "pins": movie_pins,
        },
        "shaders": {
            "dir": "assets/shaders",
            "manifest_sha256": fx["shader_manifest_sha"],
            "manifest_lf_sha256": fx["shader_manifest_lf_sha"],
            "manifest_target": "base",
            "manifest_gnm_target_mode": 1,
            "pins": [shader_pin],
        },
        "core_files": {
            "staging_app": staging_app,
            "staging_allowed_generated": ["pkg.gp4"],
            "extract_required": extract_required,
            "extract_allowed_generated": ["sce_sys/keystone"],
            "asset_manifest": {
                "path": "assets/manifest.json",
                "bytes": len(asset_manifest_bytes),
                "sha256": sha(asset_manifest_bytes),
                "schema": "dg.asset-manifest/1",
                "manifest_version": 1,
                "game_id": "drunken-goddess-reflux",
                "build_id": "game-bundle-v2",
                "asset_root": "/app0/assets",
                "packs_count": len(pack_pins),
                "entries_count": len(asset_manifest_obj["entries"]),
            },
            "packs": pack_pins,
            "packs_total_bytes": total_pack_bytes,
            "assets_total_bytes": total_pack_bytes + total_movie_bytes + len(asset_manifest_bytes),
        },
    }
    AUDIT.validate_contract(contract)
    fx["contract"] = contract
    return fx


def write_tree(base: Path, fx: dict, mode: str = "staged", include_keystone: bool = True) -> Path:
    root = base / f"{mode}_root_{'ks' if include_keystone else 'noks'}"
    if root.exists():
        import shutil
        shutil.rmtree(root)

    def put(rel: str, data: bytes) -> None:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    # Extras
    for path in [f["path"] for f in fx["contract"]["extras"]["files"]]:
        if path in MANIFEST_PATHS:
            put(path, fx["manifest_bytes"])
        elif path.startswith("movies/movie_"):
            idx = int(path.rsplit("movie_", 1)[1].split(".")[0])
            put(path, fx["movie_raw"][idx])
        elif path == "assets/shaders/clear.frag.sb":
            put(path, fx["shader_bytes"])
        else:
            put(path, fx["boot_raw"][path])
    # Asset core
    put("assets/manifest.json", fx["asset_manifest_bytes"])
    for rel, data in fx["pack_raw"].items():
        put(rel, data)
    for i, data in enumerate(fx["movie_raw"]):
        put(f"assets/video/movie_{i:02d}.mp4", data)
    # Core app files
    cf = fx["contract"]["core_files"]
    core_list = cf["staging_app"] if mode == "staged" else cf["extract_required"]
    for rel in core_list:
        put(rel, fx["core_raw"][rel])
    if mode == "extract" and include_keystone:
        put("sce_sys/keystone", b"SYNTHETIC-KEYSTONE")
    return root


def checks_by_id(report: dict) -> dict:
    return {c["id"]: c for c in report["checks"]}


class StagingPayloadAuditTests(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="p93_agent24_test_")
        self.addCleanup(self._td.cleanup)
        self.base = Path(self._td.name)
        self.fx = build_fixture(self.base)
        self.contract = copy.deepcopy(self.fx["contract"])

    def run_audit(self, root: Path, mode: str = "staged", contract=None, **kwargs):
        return AUDIT.audit_tree(root, mode, contract or self.contract, VALIDATE_SB, **kwargs)

    def write_scenario(self, mode: str = "staged", include_keystone: bool = True) -> Path:
        return write_tree(self.base, self.fx, mode=mode, include_keystone=include_keystone)

    # ---------------- positive controls ----------------
    def test_staged_pass(self):
        root = self.write_scenario("staged")
        report = self.run_audit(root, "staged")
        self.assertTrue(report["pass"], msg=json.dumps([c for c in report["checks"] if not c["ok"]], indent=2))
        cm = checks_by_id(report)
        self.assertEqual(report["summary"]["extras_present"], 9)
        self.assertEqual(report["summary"]["movies_loose_ok"], 2)
        self.assertEqual(report["summary"]["movies_bundle_ok"], 2)
        self.assertEqual(report["summary"]["boot_files_ok"], 3)
        self.assertEqual(report["summary"]["manifest_copies_identical"], True)
        self.assertEqual(report["summary"]["manifest_sha256"], sha(self.fx["manifest_bytes"]))
        self.assertEqual(report["summary"]["files_total"], 20)
        self.assertEqual(report["summary"]["checks_passed"], report["summary"]["checks_total"])
        self.assertTrue(cm["manifest.not_stale_action"]["ok"])
        self.assertTrue(cm["shaders.manifest"]["ok"])
        self.assertIn("matched=CRLF", cm["shaders.manifest"]["detail"])

    def test_extract_pass_with_and_without_keystone(self):
        root = self.write_scenario("extract", include_keystone=True)
        report = self.run_audit(root, "extract")
        self.assertTrue(report["pass"], msg=json.dumps([c for c in report["checks"] if not c["ok"]], indent=2))
        self.assertEqual(report["summary"]["files_total"], 19)
        self.assertEqual(report["summary"]["generated_allowed_present"], ["sce_sys/keystone"])
        root2 = self.write_scenario("extract", include_keystone=False)
        report2 = self.run_audit(root2, "extract")
        self.assertTrue(report2["pass"], msg=json.dumps([c for c in report2["checks"] if not c["ok"]], indent=2))
        self.assertEqual(report2["summary"]["files_total"], 18)
        self.assertEqual(report2["summary"]["generated_allowed_present"], [])

    def test_staged_allows_pkg_gp4_control_file(self):
        root = self.write_scenario("staged")
        gp4 = b'<?xml version="1.0"?><psproject><volume_type>pkg_ps4_app</volume_type></psproject>\n'
        (root / "pkg.gp4").write_bytes(gp4)
        report = self.run_audit(root, "staged")
        self.assertTrue(report["pass"], msg=json.dumps([c for c in report["checks"] if not c["ok"]], indent=2))
        self.assertEqual(report["summary"]["files_total"], 21)
        self.assertEqual(report["summary"]["generated_allowed_present"], ["pkg.gp4"])
        cm = checks_by_id(report)
        self.assertTrue(cm["inventory.total_files"]["ok"])
        self.assertEqual(cm["inventory.total_files"]["detail"],
                         "total files=21 expected=21 (required=20 + allowed_generated_present=1)")

    def test_staged_rejects_generated_keystone(self):
        root = self.write_scenario("staged")
        (root / "sce_sys" / "keystone").write_bytes(b"unexpected")
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        self.assertFalse(checks_by_id(report)["inventory.unexpected"]["ok"])
        self.assertIn("sce_sys/keystone", report["diffs"]["inventory.unexpected"])

    def test_expect_manifest_sha(self):
        root = self.write_scenario("staged")
        actual = sha(self.fx["manifest_bytes"])
        ok_report = self.run_audit(root, "staged", expect_manifest_sha=actual)
        self.assertTrue(ok_report["pass"])
        bad_report = self.run_audit(root, "staged", expect_manifest_sha="0" * 64)
        self.assertFalse(bad_report["pass"])
        self.assertFalse(checks_by_id(bad_report)["manifest.expect_sha"]["ok"])
        self.assertEqual(bad_report["diffs"]["manifest.expect_sha"]["actual"], actual)

    # ---------------- negative controls ----------------
    def test_missing_boot_file(self):
        root = self.write_scenario("staged")
        missing = "analysis/gameplay/blueprint_probe.json"
        (root / missing).unlink()
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["inventory.missing"]["ok"])
        self.assertIn(missing, report["diffs"]["inventory.missing"])
        self.assertFalse(cm["extras.boot_files"]["ok"])
        boot_diff = {r["path"]: r for r in report["diffs"]["extras.boot_files"]}
        self.assertEqual(boot_diff[missing]["reasons"], ["missing"])
        self.assertIn(missing, report["diffs"]["extras.inventory"]["missing_extras"])
        self.assertFalse(cm["extras.payloads"]["ok"])
        self.assertFalse(cm["extras.total_bytes"]["ok"])

    def test_wrong_boot_hash(self):
        root = self.write_scenario("staged")
        path = "analysis/gameplay/extracted/event_scripts/title.json"
        data = self.fx["boot_raw"][path]
        tampered = data[:-2] + b"X\n"
        self.assertEqual(len(tampered), len(data))
        (root / path).write_bytes(tampered)
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertTrue(cm["inventory.missing"]["ok"])
        self.assertFalse(cm["extras.boot_files"]["ok"])
        boot_diff = {r["path"]: r for r in report["diffs"]["extras.boot_files"]}
        self.assertEqual(boot_diff[path]["actual"]["sha256"], sha(tampered))
        self.assertEqual(boot_diff[path]["expected"]["sha256"], sha(data))
        self.assertTrue(any("sha256" in r for r in boot_diff[path]["reasons"]))
        extras_diff = {m["path"]: m for m in report["diffs"]["extras.payloads"]}
        self.assertIn(path, extras_diff)
        self.assertEqual(extras_diff[path]["actual"]["sha256"], sha(tampered))

    def test_stale_action_manifest_rejected(self):
        root = self.write_scenario("staged")
        stale = copy.deepcopy(self.fx["manifest_obj"])
        stale["policy"] = "action"
        stale["summary"]["output_bytes"] = 376766973
        stale["summary"]["output_resolutions"] = {"1320x600": 1, "1920x1080": 1}
        stale["summary"]["actions"] = {"copy": 1, "remux_faststart": 1}
        raw = (json.dumps(stale, indent=2) + "\n").replace("\n", "\r\n").encode("utf-8")
        for rel in MANIFEST_PATHS:
            (root / rel).write_bytes(raw)
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertTrue(cm["manifest.copies_identical"]["ok"])
        self.assertFalse(cm["manifest.not_stale_action"]["ok"])
        flags = report["diffs"]["manifest.not_stale_action"]["flags"]
        self.assertTrue(any("policy" in f for f in flags), flags)
        self.assertTrue(any("376766973" in f for f in flags), flags)
        self.assertFalse(cm["manifest.schema_policy"]["ok"])
        self.assertFalse(cm["manifest.summary"]["ok"])
        summary_fields = {m["field"] for m in report["diffs"]["manifest.summary"]}
        self.assertIn("summary.output_bytes", summary_fields)
        self.assertIn("summary.actions", summary_fields)

    def test_manifest_copy_mismatch(self):
        root = self.write_scenario("staged")
        victim = MANIFEST_PATHS[2]
        (root / victim).write_bytes(self.fx["manifest_bytes"] + b"\r\n")
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["manifest.copies_identical"]["ok"])
        copies = report["diffs"]["manifest.copies_identical"]
        self.assertEqual(copies[MANIFEST_PATHS[0]]["sha256"], sha(self.fx["manifest_bytes"]))
        self.assertNotEqual(copies[victim]["sha256"], copies[MANIFEST_PATHS[0]]["sha256"])
        extras_diff = {m["path"]: m for m in report["diffs"]["extras.payloads"]}
        self.assertIn(victim, extras_diff)
        self.assertTrue(any("sha256" in r for r in extras_diff[victim]["reasons"]))

    def test_movie_bytes_sha_mismatch_keeps_dims(self):
        root = self.write_scenario("staged")
        rel = "movies/movie_01.mp4"
        tampered = self.fx["movie_raw"][1] + box(b"free", b"junk")
        (root / rel).write_bytes(tampered)
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["movies.loose_payloads"]["ok"])
        self.assertTrue(cm["movies.bundle_payloads"]["ok"])
        mism = report["diffs"]["movies.loose_payloads"]
        self.assertEqual(len(mism), 1)
        m = mism[0]
        self.assertEqual(m["index"], 1)
        self.assertEqual(m["path"], rel)
        self.assertEqual(m["actual"]["bytes"], len(tampered))
        self.assertEqual(m["actual"]["dims"], [1280, 720])
        self.assertTrue(any(r.startswith("bytes expected=") for r in m["reasons"]), m["reasons"])
        self.assertTrue(any(r.startswith("sha256 expected=") for r in m["reasons"]), m["reasons"])
        self.assertFalse(any("dims" in r for r in m["reasons"]), m["reasons"])
        extras_diff = {x["path"]: x for x in report["diffs"]["extras.payloads"]}
        self.assertIn(rel, extras_diff)
        self.assertFalse(cm["movies.total_bytes"]["ok"])

    def test_movie_dims_mismatch(self):
        root = self.write_scenario("staged")
        wrong = make_mp4(self.fx["movie_payloads"][0], width=1920, height=1080)
        self.assertEqual(len(wrong), len(self.fx["movie_raw"][0]))
        for rel in ("movies/movie_00.mp4", "assets/video/movie_00.mp4"):
            (root / rel).write_bytes(wrong)
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["movies.loose_payloads"]["ok"])
        self.assertFalse(cm["movies.bundle_payloads"]["ok"])
        self.assertTrue(cm["manifest.videos_semantics"]["ok"])
        for key, section in (("movies.loose_payloads", "loose"), ("movies.bundle_payloads", "bundle")):
            mism = report["diffs"][key]
            self.assertEqual(len(mism), 1)
            m = mism[0]
            self.assertEqual(m["section"], section)
            self.assertEqual(m["actual"]["dims"], [1920, 1080])
            self.assertTrue(any("dims expected=1280x720 actual=1920x1080" in r for r in m["reasons"]), m["reasons"])
            self.assertTrue(any(r.startswith("sha256 expected=") for r in m["reasons"]), m["reasons"])
            self.assertFalse(any(r.startswith("bytes expected=") for r in m["reasons"]), m["reasons"])

    def test_unexpected_file(self):
        root = self.write_scenario("staged")
        (root / "movies" / "unexpected.bin").write_bytes(b"x")
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["inventory.unexpected"]["ok"])
        self.assertEqual(report["diffs"]["inventory.unexpected"], ["movies/unexpected.bin"])
        self.assertFalse(cm["inventory.total_files"]["ok"])

    def test_missing_bundle_video(self):
        root = self.write_scenario("staged")
        rel = "assets/video/movie_00.mp4"
        (root / rel).unlink()
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertIn(rel, report["diffs"]["inventory.missing"])
        self.assertFalse(cm["inventory.asset_core"]["ok"])
        self.assertFalse(cm["movies.bundle_payloads"]["ok"])
        mism = report["diffs"]["movies.bundle_payloads"]
        self.assertEqual(mism[0]["reasons"], ["missing"])
        self.assertFalse(cm["assets.total_bytes"]["ok"])

    def test_manifest_summary_non_uniform(self):
        root = self.write_scenario("staged")
        tampered = copy.deepcopy(self.fx["manifest_obj"])
        tampered["summary"]["output_video_profiles"] = {"Main@L3.1": 2}
        raw = (json.dumps(tampered, indent=2) + "\n").replace("\n", "\r\n").encode("utf-8")
        self.assertEqual(len(raw), len(self.fx["manifest_bytes"]))
        for rel in MANIFEST_PATHS:
            (root / rel).write_bytes(raw)
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertTrue(cm["manifest.copies_identical"]["ok"])
        self.assertTrue(cm["manifest.pack_digest"]["ok"])
        self.assertTrue(cm["manifest.videos_semantics"]["ok"])
        self.assertTrue(cm["extras.payloads"]["ok"])
        self.assertFalse(cm["manifest.summary"]["ok"])
        fields = {m["field"] for m in report["diffs"]["manifest.summary"]}
        self.assertEqual(fields, {"summary.output_video_profiles"})
        self.assertEqual(report["diffs"]["manifest.summary"][0]["actual"], {"Main@L3.1": 2})

    def test_manifest_pack_digest_tamper(self):
        root = self.write_scenario("staged")
        tampered = copy.deepcopy(self.fx["manifest_obj"])
        real_digest = tampered["summary"]["pack_digest_sha256"]
        tampered["summary"]["pack_digest_sha256"] = "0" * 64
        raw = (json.dumps(tampered, indent=2) + "\n").replace("\n", "\r\n").encode("utf-8")
        self.assertEqual(len(raw), len(self.fx["manifest_bytes"]))
        for rel in MANIFEST_PATHS:
            (root / rel).write_bytes(raw)
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["manifest.pack_digest"]["ok"])
        d = report["diffs"]["manifest.pack_digest"]
        self.assertEqual(d["recomputed_sha256"], real_digest)
        self.assertEqual(d["summary_pack_digest_sha256"], "0" * 64)
        self.assertEqual(d["expected_contract"], real_digest)
        self.assertTrue(cm["extras.payloads"]["ok"])
        self.assertTrue(cm["manifest.videos_semantics"]["ok"])
        self.assertTrue(cm["manifest.summary"]["ok"])

    def test_manifest_stale_sha_constant_hit(self):
        root = self.write_scenario("staged")
        stale_raw = b"stale action manifest bytes"
        for rel in MANIFEST_PATHS:
            (root / rel).write_bytes(stale_raw)
        contract = copy.deepcopy(self.contract)
        contract["movie_manifest"]["stale_action"]["sha256"] = sha(stale_raw)
        contract["movie_manifest"]["stale_action"]["bytes"] = len(stale_raw)
        report = self.run_audit(root, "staged", contract=contract)
        self.assertFalse(report["pass"])
        diff = report["diffs"]["manifest.not_stale_action"]
        self.assertEqual(sorted(diff["stale_hits"]), sorted(MANIFEST_PATHS))
        self.assertTrue(any("copy sha256 == stale" in f for f in diff["flags"]))
        self.assertFalse(checks_by_id(report)["manifest.parsed"]["ok"])

    def test_manifest_parse_error(self):
        root = self.write_scenario("staged")
        for rel in MANIFEST_PATHS:
            (root / rel).write_bytes(b"{not json")
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        for cid in ("manifest.parsed", "manifest.schema_policy", "manifest.source_manifest",
                    "manifest.summary", "manifest.videos_semantics", "manifest.pack_digest",
                    "manifest.payload_bytes"):
            self.assertFalse(cm[cid]["ok"], cid)

    def test_shader_tamper(self):
        root = self.write_scenario("staged")
        rel = "assets/shaders/clear.frag.sb"
        data = bytearray(self.fx["shader_bytes"])
        data[-1] ^= 0xFF
        (root / rel).write_bytes(bytes(data))
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["shaders.files"]["ok"])
        self.assertFalse(cm["shaders.validate_sb"]["ok"])
        self.assertFalse(cm["shaders.manifest"]["ok"])
        shader_diff = {r["name"]: r for r in report["diffs"]["shaders.files"]}
        self.assertEqual(shader_diff["clear.frag.sb"]["actual"]["sha256"], sha(bytes(data)))
        val_diff = report["diffs"]["shaders.validate_sb"]["errors"]
        self.assertTrue(any("clear.frag.sb" in e for e in val_diff), val_diff)
        extras_diff = {m["path"]: m for m in report["diffs"]["extras.payloads"]}
        self.assertIn(rel, extras_diff)

    def test_asset_pack_mismatch(self):
        root = self.write_scenario("staged")
        rel = "assets/packs/core.dgpack"
        (root / rel).write_bytes(self.fx["pack_raw"][rel] + b"X")
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["assets.packs"]["ok"])
        self.assertFalse(cm["assets.total_bytes"]["ok"])
        res = {r["id"]: r for r in report["diffs"]["assets.packs"]}
        self.assertEqual(res["core"]["actual"]["bytes"], len(self.fx["pack_raw"][rel]) + 1)
        self.assertTrue(any("bytes expected=" in r for r in res["core"]["reasons"]))
        self.assertTrue(any("sha256 expected=" in r for r in res["core"]["reasons"]))
        self.assertTrue(res["data"]["ok"])

    def test_asset_manifest_semantics_tamper(self):
        root = self.write_scenario("staged")
        obj = copy.deepcopy(self.fx["asset_manifest_obj"])
        obj["entries"] = obj["entries"][:2]
        raw = (json.dumps(obj, indent=2) + "\n").encode("utf-8")
        (root / "assets" / "manifest.json").write_bytes(raw)
        report = self.run_audit(root, "staged")
        self.assertFalse(report["pass"])
        cm = checks_by_id(report)
        self.assertFalse(cm["assets.manifest_file"]["ok"])
        self.assertFalse(cm["assets.manifest_semantics"]["ok"])
        fields = {m["field"]: m for m in report["diffs"]["assets.manifest_semantics"]}
        self.assertIn("len(entries)", fields)
        self.assertEqual(fields["len(entries)"]["expected"], 3)
        self.assertEqual(fields["len(entries)"]["actual"], 2)

    # ---------------- contract / CLI ----------------
    def test_default_real_contract_loads(self):
        contract = AUDIT.load_contract(DEFAULT_CONTRACT)
        self.assertEqual(contract["extras"]["count"], 321)
        self.assertEqual(len(contract["extras"]["files"]), 321)
        self.assertEqual(contract["extras"]["prefix_counts"],
                         {"analysis": 184, "assets": 8, "data": 43, "movies": 86})
        self.assertEqual(contract["extras"]["total_bytes"], 191388946)
        self.assertEqual(len(contract["boot_files"]), 3)
        self.assertEqual(contract["movies"]["count"], 85)
        self.assertEqual(contract["movies"]["total_bytes"], 118386369)
        self.assertEqual(len(contract["shaders"]["pins"]), 7)
        self.assertEqual(contract["shaders"]["manifest_sha256"],
                         "8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2")
        self.assertEqual(len(contract["core_files"]["packs"]), 10)
        self.assertEqual(contract["core_files"]["packs_total_bytes"], 2444803422)
        self.assertEqual(contract["core_files"]["assets_total_bytes"], 2564321471)
        self.assertEqual(contract["movie_manifest"]["stale_action"]["sha256"], REAL_STALE_SHA)
        self.assertEqual(contract["movie_manifest"]["pack_digest_sha256"], REAL_PACK_DIGEST)
        self.assertEqual(contract["movie_manifest"]["summary_expected"]["output_bytes"], 118386369)
        self.assertEqual(DEFAULT_CONTRACT.parent.joinpath("contract_default.json").is_file(), True)

    def test_contract_validation_rejects_tampered_contract(self):
        bad = copy.deepcopy(self.contract)
        bad["extras"]["count"] = 123
        with self.assertRaises(AUDIT.ContractError):
            AUDIT.validate_contract(bad)
        bad2 = copy.deepcopy(self.contract)
        bad2["movies"]["pins"][0]["sha256"] = "f" * 64
        with self.assertRaises(AUDIT.ContractError):
            AUDIT.validate_contract(bad2)

    def test_cli_exit_codes_and_report(self):
        root = self.write_scenario("staged")
        contract_path = self.base / "contract.json"
        contract_path.write_text(json.dumps(self.fx["contract"], indent=2) + "\n", encoding="utf-8")
        out_path = self.base / "audit_report.json"
        base_cmd = [sys.executable, str(AUDIT_PATH), "--contract", str(contract_path),
                    "--validate-sb", str(VALIDATE_SB)]
        proc = subprocess.run(base_cmd + ["--staged-root", str(root), "--out", str(out_path)],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS: staged tree", proc.stdout)
        report = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertTrue(report["pass"])
        self.assertEqual(report["mode"], "staged")

        # negative tree: wrong boot hash -> exit 1
        (root / "analysis" / "video" / "video_inventory.json").write_bytes(b'{"tampered": true}\n')
        proc_fail = subprocess.run(base_cmd + ["--staged-root", str(root), "--quiet"],
                                   capture_output=True, text=True)
        self.assertEqual(proc_fail.returncode, 1, proc_fail.stdout + proc_fail.stderr)
        self.assertIn("FAIL: staged tree", proc_fail.stdout)
        self.assertIn("extras.boot_files", proc_fail.stdout)

        # bad root -> exit 2
        proc_bad_root = subprocess.run(base_cmd + ["--staged-root", str(self.base / "nope")],
                                       capture_output=True, text=True)
        self.assertEqual(proc_bad_root.returncode, 2)
        self.assertIn("INPUT_ERROR", proc_bad_root.stderr)

        # bad contract JSON -> exit 2
        bad_contract = self.base / "bad_contract.json"
        bad_contract.write_text("{not json", encoding="utf-8")
        proc_bad_contract = subprocess.run(
            [sys.executable, str(AUDIT_PATH), "--contract", str(bad_contract),
             "--validate-sb", str(VALIDATE_SB), "--staged-root", str(root)],
            capture_output=True, text=True)
        self.assertEqual(proc_bad_contract.returncode, 2)
        self.assertIn("CONTRACT_ERROR", proc_bad_contract.stderr)

        # --expect-manifest-sha mismatch -> exit 1
        proc_expect = subprocess.run(
            base_cmd + ["--staged-root", str(root), "--expect-manifest-sha", "0" * 64, "--quiet"],
            capture_output=True, text=True)
        self.assertEqual(proc_expect.returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
