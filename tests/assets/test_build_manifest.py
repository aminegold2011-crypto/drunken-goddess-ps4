#!/usr/bin/env python3
"""Synthetic pipeline tests for tools/assets/build_manifest.py.

Run from the repository root:

  python tests/assets/test_build_manifest.py -v
  python -m unittest discover -s tests/assets -p "test_build_manifest.py" -v

Everything here is synthetic: tiny generated payloads in temporary directories
plus the committed synthetic fixtures under tests/fixtures/manifest_builder/.
No original game content is read or produced.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
TOOLS_PS4 = REPO_ROOT / "tools" / "ps4"
for _p in (str(TOOLS_ASSETS), str(TOOLS_PS4)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_manifest as bm  # noqa: E402
import dgpack as dgpack_mod  # noqa: E402

BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"
DGPACK_TOOL = TOOLS_ASSETS / "dgpack.py"
VALIDATOR_TOOL = TOOLS_PS4 / "validate_asset_manifest.py"
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "manifest_builder"
FRAGMENT_DIR = FIXTURE_DIR / "fragments"
SOURCE_DIR = FIXTURE_DIR / "source"

FIXED_UTC = "2026-12-29T00:00:00Z"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def repeating(n: int, seed: int = 0) -> bytes:
    """Highly compressible synthetic payload (letters only)."""
    block = bytes(((i * 37 + seed * 11 + 7) % 26) + 65 for i in range(24))
    return (block * (n // len(block) + 1))[:n]


def incompressible(n: int, seed: int = 1) -> bytes:
    """Deterministic pseudo-random (LCG) bytes that zlib cannot shrink >= 10%."""
    x = (0x12345678 + seed * 0x9E3779B9) & 0xFFFFFFFF
    out = bytearray()
    for _ in range(n):
        x = (1664525 * x + 1013904223) & 0xFFFFFFFF
        out.append((x >> 16) & 0xFF)
    return bytes(out)


def run_cli(argv: list, *, env: dict | None = None, cwd: Path = REPO_ROOT):
    return subprocess.run(
        [sys.executable, *[str(a) for a in argv]],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def run_builder_cli(*args, env: dict | None = None):
    return run_cli([BUILD_TOOL, *args], env=env)


def run_inproc(argv: list) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = bm.main([str(a) for a in argv])
    return rc, out.getvalue(), err.getvalue()


# --- synthetic fragment entry factories (valid by default) ----------------


def data_entry(path: str, source: str, **over) -> dict:
    entry = {
        "path": path,
        "type": "data",
        "format": "bin",
        "source": source,
        "residency": "ondemand",
        "priority": 100,
        "meta": {"dataset": "test_data", "encoding": "binary"},
    }
    entry.update(over)
    return entry


def texture_entry(path: str, source: str, **over) -> dict:
    entry = {
        "path": path,
        "type": "texture",
        "format": "rgba8",
        "source": source,
        "residency": "ondemand",
        "priority": 120,
        "meta": {
            "width": 8,
            "height": 8,
            "pixel_format": "rgba8",
            "srgb": True,
            "mip_count": 1,
        },
    }
    entry.update(over)
    return entry


def audio_entry(path: str, source: str, **over) -> dict:
    # 8000 Hz * 32 ms * 1 ch * 2 bytes = 512 bytes raw PCM (validator checks it).
    entry = {
        "path": path,
        "type": "audio",
        "format": "pcm_s16le",
        "source": source,
        "residency": "ondemand",
        "priority": 100,
        "meta": {
            "sample_rate": 8000,
            "channels": 1,
            "sample_format": "s16le",
            "duration_ms": 32,
        },
    }
    entry.update(over)
    return entry


def stream_audio_entry(path: str, source: str, **over) -> dict:
    entry = {
        "path": path,
        "type": "audio",
        "format": "ogg_vorbis",
        "source": source,
        "residency": "stream",
        "priority": 80,
        "chunk_size": 4096,
        "meta": {
            "sample_rate": 48000,
            "channels": 2,
            "sample_format": "vorbis",
            "duration_ms": 1000,
            "loop": True,
        },
    }
    entry.update(over)
    return entry


def video_entry(path: str, source: str, **over) -> dict:
    entry = {
        "path": path,
        "type": "video",
        "format": "mp4",
        "source": source,
        "storage": "loose",
        "residency": "ondemand",
        "priority": 30,
        "meta": {
            "container": "mp4",
            "video_codec": "h264",
            "width": 320,
            "height": 240,
            "duration_ms": 1000,
        },
    }
    entry.update(over)
    return entry


def font_entry(path: str, source: str, **over) -> dict:
    entry = {
        "path": path,
        "type": "font",
        "format": "ttf",
        "source": source,
        "residency": "preload",
        "priority": 40,
        "meta": {
            "family": "Test Sans",
            "style": "Regular",
            "glyph_count": 42,
            "kind": "truetype",
        },
    }
    entry.update(over)
    return entry


def shader_entry(path: str, source: str, **over) -> dict:
    entry = {
        "path": path,
        "type": "shader",
        "format": "gnm_fetch_bin",
        "source": source,
        "residency": "resident",
        "priority": 2,
        "meta": {"stage": "fetch", "dialect": "gnm-fetch-v1"},
    }
    entry.update(over)
    return entry


def raw_entry(path: str, source: str, **over) -> dict:
    entry = {
        "path": path,
        "type": "raw",
        "format": "bin",
        "source": source,
        "residency": "ondemand",
        "priority": 200,
        "meta": {"category": "probe"},
    }
    entry.update(over)
    return entry


def fragment_doc(entries: list, *, producer: str = "tests/1.0", **extra) -> dict:
    doc = {
        "schema": "dg.asset-fragment/1",
        "producer": producer,
        "entries": entries,
    }
    doc.update(extra)
    return doc


def fixture_fragment_paths(reverse: bool = False) -> list[Path]:
    paths = sorted(FRAGMENT_DIR.glob("*.json"))
    return list(reversed(paths)) if reverse else paths


def fixture_fragment_args(reverse: bool = False) -> list[str]:
    args: list[str] = []
    for p in fixture_fragment_paths(reverse):
        args += ["--fragment", str(p)]
    return args


def write_json(path: Path, doc) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Full fixture pipeline (subprocess end-to-end, determinism, tamper checks)
# ---------------------------------------------------------------------------


class FullPipelineTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="dg_bm_full_")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def build_fixture(
        self,
        dest: Path,
        *,
        reverse: bool = False,
        verify: bool = True,
        emit: bool = False,
        extra: list[str] | None = None,
        env: dict | None = None,
    ):
        args = [
            *fixture_fragment_args(reverse),
            "--out", dest / "manifest.json",
            "--build-id", "fixture-v1",
            "--generated-utc", FIXED_UTC,
            "--json",
        ]
        if emit:
            args += ["--emit-pack-manifests", dest / "pack_manifests"]
        if verify:
            args.append("--verify")
        if extra:
            args += extra
        proc = run_builder_cli(*args, env=env)
        self.assertEqual(
            proc.returncode, 0,
            f"builder failed:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        return proc, json.loads(proc.stdout)

    def test_fixture_build_verify_and_outputs(self):
        dest = self.tmp / "assets"
        proc, summary = self.build_fixture(dest, emit=True)

        # --- build summary -------------------------------------------------
        self.assertTrue(summary["verified"])
        self.assertEqual(summary["schema"], "dg.asset-manifest/1")
        self.assertEqual(summary["build_id"], "fixture-v1")
        self.assertEqual(summary["manifest_version"], 1)
        self.assertEqual(summary["generated_utc"], FIXED_UTC)
        self.assertEqual(summary["fragments"], 8)
        self.assertEqual(summary["fragment_entries"], 14)
        self.assertEqual(summary["duplicates_removed"], 1)
        self.assertEqual(summary["entries"], 13)
        self.assertEqual(summary["loose_entries"], 1)
        self.assertEqual(summary["loose_bytes"], 1500)
        self.assertEqual(summary["pack_manifests_dir"], str(dest / "pack_manifests"))

        expected_packs = [
            # id, kind, priority, alignment, stored, zlib
            ("core", "core", 0, 16, 3, 0),
            ("data", "data", 32, 16, 0, 2),
            ("fonts", "font", 32, 16, 0, 1),
            ("ui", "ui", 32, 256, 1, 0),
            ("audio_bgm", "audio", 96, 4096, 1, 0),
            ("audio_se", "audio", 96, 256, 1, 0),
            ("audio_voice", "audio", 96, 4096, 1, 0),
            ("textures", "texture", 128, 256, 1, 0),
            ("misc", "misc", 160, 16, 1, 0),
        ]
        got_packs = [
            (
                p["id"], p["kind"], p["priority"], p["alignment"],
                p["stored_entries"], p["zlib_entries"],
            )
            for p in summary["packs"]
        ]
        self.assertEqual(got_packs, expected_packs)
        self.assertEqual(len(summary["packs"]), 9)

        # --- manifest file is compact JSON with a trailing newline ---------
        manifest_path = dest / "manifest.json"
        manifest_bytes = manifest_path.read_bytes()
        self.assertEqual(len(manifest_bytes), summary["manifest_bytes"])
        self.assertEqual(sha256_bytes(manifest_bytes), summary["manifest_sha256"])
        self.assertTrue(manifest_bytes.startswith(b'{"schema":"dg.asset-manifest/1"'))
        self.assertTrue(manifest_bytes.endswith(b"\n"))
        self.assertEqual(manifest_bytes.count(b"\n"), 1)
        self.assertNotIn(b": ", manifest_bytes)  # compact separators

        manifest = json.loads(manifest_bytes)
        self.assertEqual(manifest["schema"], "dg.asset-manifest/1")
        self.assertEqual(manifest["game_id"], "drunken-goddess-reflux")
        self.assertEqual(manifest["asset_root"], "/app0/assets")
        self.assertEqual(manifest["byte_order"], "little")
        self.assertEqual(manifest["generator"], "tools/assets/build_manifest.py/1.0")
        self.assertEqual(
            manifest["alignment_policy"],
            {
                "min_entry_alignment": 16,
                "page_alignment": 4096,
                "direct_memory_alignment": 2097152,
            },
        )
        self.assertEqual(
            manifest["io_hints"],
            {"default_chunk_bytes": 262144, "worker_threads": 2, "max_open_fds": 32},
        )

        # --- packs on disk match summary and pass dgpack.py verify --------
        pack_bytes_total = 0
        for p in manifest["packs"]:
            self.assertEqual(p["path"], f"packs/{p['id']}.dgpack")
            pack_file = dest / p["path"]
            self.assertTrue(pack_file.is_file(), pack_file)
            self.assertEqual(pack_file.stat().st_size, p["bytes"])
            self.assertEqual(sha256_file(pack_file), p["sha256"])
            pack_bytes_total += p["bytes"]
            vproc = run_cli([DGPACK_TOOL, "verify", pack_file, "--json"])
            self.assertEqual(vproc.returncode, 0, vproc.stderr)
            vdoc = json.loads(vproc.stdout)
            self.assertEqual(vdoc["summary"]["sha256"], p["sha256"])
            self.assertEqual(vdoc["summary"]["total_size"], p["bytes"])
            # text-mode verify output as well
            vtext = run_cli([DGPACK_TOOL, "verify", pack_file])
            self.assertEqual(vtext.returncode, 0, vtext.stderr)
            self.assertTrue(vtext.stdout.startswith("OK "))
            self.assertIn(f"sha256={p['sha256']}", vtext.stdout)
        self.assertEqual(summary["pack_bytes"], pack_bytes_total)
        self.assertEqual(summary["total_bytes"], pack_bytes_total + 1500)

        # --- entries are deterministic and satisfy field expectations -----
        entries = manifest["entries"]
        self.assertEqual(len(entries), 13)
        self.assertEqual(len({e["path"] for e in entries}), 13)
        priorities = [e["priority"] for e in entries]
        self.assertEqual(priorities, sorted(priorities))
        self.assertEqual(
            [e["path"] for e in entries],
            [
                "data/boot_config",
                "shaders/gnm_fullscreen",
                "fonts/ui_regular",
                "fonts/glyph_atlas",
                "textures/ui/title_bg",
                "data/gameplay_tables",
                "video/intro.mp4",
                "data/loc/ui_strings",
                "audio/bgm/title_theme",
                "audio/se/click",
                "textures/chara/fam_albedo",
                "audio/voice/tutorial_01",
                "data/raw_probe",
            ],
        )
        by_path = {e["path"]: e for e in entries}

        boot = by_path["data/boot_config"]
        self.assertEqual((boot["pack"], boot["codec"], boot["size"]), ("core", "none", 109))
        self.assertEqual(boot["raw_size"], 109)
        self.assertEqual(boot["align"], 16)
        self.assertEqual(boot["offset"] % 16, 0)
        self.assertEqual(boot["meta"]["dataset"], "boot_config")

        shader = by_path["shaders/gnm_fullscreen"]
        self.assertEqual((shader["pack"], shader["codec"], shader["size"]), ("core", "none", 64))

        atlas = by_path["fonts/glyph_atlas"]
        self.assertEqual((atlas["pack"], atlas["codec"]), ("fonts", "zlib"))
        self.assertLess(atlas["size"], atlas["raw_size"])
        self.assertEqual(atlas["raw_size"], 627)

        ui_tex = by_path["textures/ui/title_bg"]
        self.assertEqual(ui_tex["pack"], "ui")
        self.assertIs(ui_tex["gpu_direct"], True)
        self.assertEqual(ui_tex["align"], 256)
        self.assertEqual(ui_tex["offset"] % 256, 0)
        self.assertEqual(ui_tex["codec"], "none")

        gameplay = by_path["data/gameplay_tables"]
        self.assertEqual((gameplay["pack"], gameplay["codec"], gameplay["residency"]),
                         ("data", "zlib", "preload"))

        loc = by_path["data/loc/ui_strings"]
        self.assertEqual((loc["pack"], loc["codec"], loc["residency"]),
                         ("data", "zlib", "ondemand"))

        video = by_path["video/intro.mp4"]
        self.assertEqual(video["storage"], "loose")
        self.assertEqual(video["codec"], "none")
        self.assertEqual(video["size"], 1500)
        self.assertEqual(video["raw_size"], 1500)
        self.assertEqual(video["align"], 4096)
        self.assertNotIn("pack", video)
        self.assertNotIn("offset", video)
        self.assertNotIn("blocks", video)
        staged_video = dest / "video/intro.mp4"
        self.assertTrue(staged_video.is_file())
        self.assertEqual(
            staged_video.read_bytes(),
            (SOURCE_DIR / "video/intro_synthetic.bin").read_bytes(),
        )

        bgm = by_path["audio/bgm/title_theme"]
        self.assertEqual((bgm["pack"], bgm["codec"], bgm["residency"]),
                         ("audio_bgm", "none", "stream"))
        self.assertEqual(bgm["align"], 4096)
        self.assertEqual(bgm["offset"] % 4096, 0)
        self.assertEqual(bgm["chunk_size"], 4096)

        voice = by_path["audio/voice/tutorial_01"]
        self.assertEqual((voice["pack"], voice["residency"]), ("audio_voice", "stream"))
        self.assertEqual(voice["offset"] % 4096, 0)

        se = by_path["audio/se/click"]
        self.assertEqual((se["pack"], se["codec"], se["size"]), ("audio_se", "none", 512))
        self.assertEqual(se["align"], 256)

        chara = by_path["textures/chara/fam_albedo"]
        self.assertEqual((chara["pack"], chara["residency"]), ("textures", "ondemand"))
        self.assertIs(chara["gpu_direct"], True)
        self.assertEqual(chara["align"], 256)
        self.assertEqual(chara["deps"], ["shaders/gnm_fullscreen"])

        raw = by_path["data/raw_probe"]
        self.assertEqual((raw["pack"], raw["codec"], raw["size"], raw["raw_size"]),
                         ("misc", "none", 300, 300))

        for e in entries:
            self.assertEqual(e["sha256"], sha256_file(SOURCE_DIR / {
                "data/boot_config": "data/boot_config.json",
                "shaders/gnm_fullscreen": "shaders/gnm_fullscreen.bin",
                "fonts/ui_regular": "fonts/ui_regular.bin",
                "fonts/glyph_atlas": "fonts/glyph_atlas.bin",
                "textures/ui/title_bg": "textures/ui_title_bg.bin",
                "data/gameplay_tables": "data/gameplay_tables.json",
                "video/intro.mp4": "video/intro_synthetic.bin",
                "data/loc/ui_strings": "data/loc_ui_strings.json",
                "audio/bgm/title_theme": "audio/bgm_title_theme.bin",
                "audio/se/click": "audio/se_click.bin",
                "textures/chara/fam_albedo": "textures/chara_fam_albedo.bin",
                "audio/voice/tutorial_01": "audio/voice_tutorial_01.bin",
                "data/raw_probe": "data/raw_probe.bin",
            }[e["path"]]))

        # --- emitted dgpack-manifest-v1 documents --------------------------
        pack_manifests = sorted((dest / "pack_manifests").glob("*.manifest.json"))
        self.assertEqual(len(pack_manifests), 9)
        for p in manifest["packs"]:
            pm_path = dest / "pack_manifests" / f"{p['id']}.manifest.json"
            self.assertTrue(pm_path.is_file(), pm_path)
            pm = json.loads(pm_path.read_text(encoding="utf-8"))
            self.assertEqual(list(pm.keys()),
                             ["format", "alignment", "zlib_level", "entries"])
            self.assertEqual(pm["format"], "dgpack-manifest-v1")
            self.assertEqual(pm["zlib_level"], 6)
            expected_align = next(x["alignment"] for x in summary["packs"]
                                  if x["id"] == p["id"])
            self.assertEqual(pm["alignment"], expected_align)
            pack_entry_paths = sorted(e["path"] for e in entries
                                      if e.get("pack") == p["id"])
            self.assertEqual([e["path"] for e in pm["entries"]], pack_entry_paths)
            for pe in pm["entries"]:
                self.assertIn(pe["compression"], ("stored", "zlib"))
                self.assertIn(pe["type"], ("texture", "audio", "video", "data",
                                           "font", "text", "other"))
                if pe["path"] in ("shaders/gnm_fullscreen", "data/raw_probe"):
                    self.assertEqual(pe["type"], "other")
        data_pm = json.loads(
            (dest / "pack_manifests/data.manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual({e["compression"] for e in data_pm["entries"]}, {"zlib"})
        core_pm = json.loads(
            (dest / "pack_manifests/core.manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual({e["compression"] for e in core_pm["entries"]}, {"stored"})

        # --- builder verify CLI (text + json) -----------------------------
        v = run_builder_cli("--manifest", manifest_path, "--verify", "--json")
        self.assertEqual(v.returncode, 0, v.stderr)
        vdoc = json.loads(v.stdout)
        self.assertTrue(vdoc["ok"])
        self.assertEqual(vdoc["entries"], 13)
        self.assertEqual(len(vdoc["packs"]), 9)
        self.assertEqual(v.stderr, "")

        vt = run_builder_cli("--manifest", manifest_path, "--verify")
        self.assertEqual(vt.returncode, 0, vt.stderr)
        self.assertIn("validator=passed dgpack_verify=passed", vt.stdout)
        self.assertIn("entries=13 packs=9", vt.stdout)

        # --- canonical validator CLI with payload verification ------------
        val = run_cli([
            VALIDATOR_TOOL, manifest_path,
            "--root", dest, "--verify-payloads",
        ])
        self.assertEqual(val.returncode, 0, val.stdout + val.stderr)
        self.assertIn("schema=dg.asset-manifest/1 packs=9 entries=13", val.stdout)
        self.assertIn("payloads=verified", val.stdout)

    def test_deterministic_rebuild_and_fragment_order(self):
        dirs = [self.tmp / "a", self.tmp / "b", self.tmp / "c_reversed"]
        manifests = []
        pack_hashes = []
        for i, dest in enumerate(dirs):
            _, summary = self.build_fixture(dest, reverse=(i == 2), verify=False)
            manifests.append((dest / "manifest.json").read_bytes())
            pack_hashes.append(
                [(p["id"], p["bytes"], p["sha256"]) for p in summary["packs"]]
            )
        self.assertEqual(manifests[0], manifests[1])
        self.assertEqual(manifests[0], manifests[2])
        self.assertEqual(pack_hashes[0], pack_hashes[1])
        self.assertEqual(pack_hashes[0], pack_hashes[2])
        self.assertEqual(sha256_file(dirs[0] / "manifest.json"),
                         sha256_file(dirs[1] / "manifest.json"))

    def test_source_date_epoch_gives_reproducible_timestamp(self):
        env = os.environ.copy()
        env["SOURCE_DATE_EPOCH"] = "1700000000"
        dirs = [self.tmp / "epoch_a", self.tmp / "epoch_b"]
        for dest in dirs:
            proc = run_builder_cli(
                *fixture_fragment_args(),
                "--out", dest / "manifest.json",
                "--quiet",
                env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
        a = json.loads((dirs[0] / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(a["generated_utc"], "2023-11-14T22:13:20Z")
        self.assertEqual(a["build_id"], "dev")
        self.assertEqual(
            (dirs[0] / "manifest.json").read_bytes(),
            (dirs[1] / "manifest.json").read_bytes(),
        )

    def test_assets_root_separate_and_source_root_override(self):
        work = self.tmp / "custom"
        payload_dir = work / "payloads"
        payload_dir.mkdir(parents=True)
        raw = repeating(900, seed=3)
        (payload_dir / "blob.bin").write_bytes(raw)
        frag = write_json(
            work / "fragments" / "custom.json",
            fragment_doc(
                [data_entry("data/custom_blob", "blob.bin", residency="preload")],
                producer="tests/custom",
            ),
        )
        out = work / "out" / "manifest.json"
        stage = work / "stage"
        proc = run_builder_cli(
            "--fragment", frag,
            "--source-root", payload_dir,
            "--out", out,
            "--assets-root", stage,
            "--build-id", "custom-src",
            "--generated-utc", FIXED_UTC,
            "--verify", "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertTrue(summary["verified"])
        self.assertTrue(out.is_file())
        self.assertFalse((out.parent / "packs").exists())
        self.assertTrue((stage / "packs" / "data.dgpack").is_file())
        manifest = json.loads(out.read_text(encoding="utf-8"))
        entry = manifest["entries"][0]
        self.assertEqual(entry["path"], "data/custom_blob")
        self.assertEqual(entry["codec"], "zlib")
        self.assertEqual(entry["sha256"], sha256_bytes(raw))
        # standalone verify needs --assets-root because packs are not next to the manifest
        bad = run_builder_cli("--manifest", out, "--verify", "--quiet")
        self.assertEqual(bad.returncode, 1)
        good = run_builder_cli("--manifest", out, "--assets-root", stage, "--verify", "--quiet")
        self.assertEqual(good.returncode, 0, good.stderr)

        # fragment-local relative source_root works without the CLI override
        work2 = self.tmp / "relroot"
        (work2 / "payloads" / "sub").mkdir(parents=True)
        (work2 / "payloads" / "sub" / "blob.bin").write_bytes(raw)
        frag2 = write_json(
            work2 / "frag" / "custom.json",
            fragment_doc(
                [data_entry("data/rel_blob", "sub/blob.bin")],
                producer="tests/relroot",
                source_root="../payloads",
            ),
        )
        proc2 = run_builder_cli(
            "--fragment", frag2,
            "--out", work2 / "assets" / "manifest.json",
            "--generated-utc", FIXED_UTC,
            "--quiet",
        )
        self.assertEqual(proc2.returncode, 0, proc2.stderr)

    def test_verify_tamper_detection(self):
        dest = self.tmp / "tamper_assets"
        self.build_fixture(dest, verify=True)
        manifest_path = dest / "manifest.json"
        manifest_bytes = manifest_path.read_bytes()
        manifest = json.loads(manifest_bytes)
        data_pack = dest / "packs" / "data.dgpack"
        data_manifest = manifest["packs"][1]
        self.assertEqual(data_manifest["id"], "data")

        # baseline
        ok = run_builder_cli("--manifest", manifest_path, "--verify", "--quiet")
        self.assertEqual(ok.returncode, 0, ok.stderr)

        # 1. corrupt a payload byte in data.dgpack
        pack_orig = data_pack.read_bytes()
        entry = next(e for e in manifest["entries"] if e["path"] == "data/gameplay_tables")
        corrupted = bytearray(pack_orig)
        corrupted[entry["offset"] + 5] ^= 0xFF
        data_pack.write_bytes(bytes(corrupted))
        bad = run_builder_cli("--manifest", manifest_path, "--verify")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("INVALID ", bad.stderr)
        self.assertIn("verification error", bad.stderr)
        self.assertTrue(
            ("decompress" in bad.stderr or "payload sha256" in bad.stderr
             or "sha256" in bad.stderr or "CRC" in bad.stderr or "crc" in bad.stderr),
            bad.stderr,
        )
        data_pack.write_bytes(pack_orig)
        self.assertEqual(
            run_builder_cli("--manifest", manifest_path, "--verify", "--quiet").returncode, 0
        )

        # 2. corrupt the pack header/index
        hdr_corrupt = bytearray(pack_orig)
        hdr_corrupt[70] ^= 0xFF
        data_pack.write_bytes(bytes(hdr_corrupt))
        bad = run_builder_cli("--manifest", manifest_path, "--verify")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("dgpack", bad.stderr)
        data_pack.write_bytes(pack_orig)

        # 3. tamper the manifest's declared pack sha256
        tampered = json.loads(manifest_bytes)
        orig_sha = tampered["packs"][1]["sha256"]
        tampered["packs"][1]["sha256"] = ("0" if orig_sha[0] != "0" else "1") + orig_sha[1:]
        tampered_bytes = (json.dumps(tampered, separators=(",", ":")) + "\n").encode("utf-8")
        manifest_path.write_bytes(tampered_bytes)
        bad = run_builder_cli("--manifest", manifest_path, "--verify")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("sha256", bad.stderr)
        manifest_path.write_bytes(manifest_bytes)

        # 4. delete a pack file
        backup = data_pack.read_bytes()
        data_pack.unlink()
        bad = run_builder_cli("--manifest", manifest_path, "--verify")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("data.dgpack", bad.stderr)
        data_pack.write_bytes(backup)

        # 5. tamper the loose video file
        loose = dest / "video" / "intro.mp4"
        loose_orig = loose.read_bytes()
        loose.write_bytes(loose_orig + b"X")
        bad = run_builder_cli("--manifest", manifest_path, "--verify")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("loose", bad.stderr)
        loose.write_bytes(loose_orig)

        # 6. verify mode on missing / invalid manifest
        missing = run_builder_cli("--manifest", dest / "nope.json", "--verify", "--quiet")
        self.assertEqual(missing.returncode, 1)
        broken = dest / "broken.json"
        broken.write_text("{not json", encoding="utf-8")
        bad = run_builder_cli("--manifest", broken, "--verify", "--quiet")
        self.assertEqual(bad.returncode, 1)

        # baseline still valid at the end
        self.assertEqual(
            run_builder_cli("--manifest", manifest_path, "--verify", "--quiet").returncode, 0
        )
        val = run_cli([VALIDATOR_TOOL, manifest_path, "--root", dest, "--verify-payloads"])
        self.assertEqual(val.returncode, 0, val.stdout)


# ---------------------------------------------------------------------------
# In-process tests for validation failures and feature edge cases
# ---------------------------------------------------------------------------


class BuilderTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="dg_bm_case_")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def expect_error(
        self,
        case: str,
        *,
        entries: list | None = None,
        doc: dict | None = None,
        raw: str | None = None,
        source_files: dict[str, bytes] | None = None,
        needle: str,
        extra_args: list | None = None,
        check_no_output: bool = False,
    ) -> tuple[Path, str]:
        work = self.tmp / case
        work.mkdir(parents=True, exist_ok=True)
        for rel, data in (source_files or {}).items():
            p = work / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        frag = work / "fragment.json"
        if raw is not None:
            frag.write_text(raw, encoding="utf-8")
        else:
            frag.write_text(
                json.dumps(doc if doc is not None else fragment_doc(entries or [])),
                encoding="utf-8",
            )
        out = work / "assets" / "manifest.json"
        argv = ["--fragment", str(frag), "--out", str(out)]
        if extra_args:
            argv += list(extra_args)
        rc, stdout, stderr = run_inproc(argv)
        self.assertEqual(
            rc, 1,
            f"{case}: expected rc=1, got rc={rc}\nstdout={stdout}\nstderr={stderr}",
        )
        self.assertIn(needle, stderr, f"{case}: stderr missing {needle!r}:\n{stderr}")
        if check_no_output:
            self.assertFalse(out.exists(), f"{case}: manifest should not be written")
            self.assertFalse(
                (work / "assets" / "packs").exists(),
                f"{case}: packs dir should not be created on fail-fast validation",
            )
        return work, stderr


class FragmentValidationTests(BuilderTestBase):
    def test_fragment_structure_errors(self):
        payload = repeating(128)
        src = {"payload.bin": payload}
        good = data_entry("data/good", "payload.bin")

        self.expect_error("bad_json", raw="{not json", needle="invalid JSON")
        self.expect_error("root_array", raw="[]", needle="fragment root must be a JSON object")
        self.expect_error(
            "wrong_schema",
            doc={"schema": "dg.asset-fragment/2", "producer": "t", "entries": []},
            needle="unsupported fragment schema",
        )
        self.expect_error(
            "missing_producer",
            doc={"schema": "dg.asset-fragment/1", "entries": []},
            needle="'producer' must be a non-empty string",
        )
        self.expect_error(
            "empty_producer",
            doc={"schema": "dg.asset-fragment/1", "producer": "  ", "entries": []},
            needle="'producer' must be a non-empty string",
        )
        self.expect_error(
            "entries_not_list",
            doc={"schema": "dg.asset-fragment/1", "producer": "t", "entries": {}},
            needle="'entries' must be a list",
        )
        self.expect_error(
            "unknown_top_field",
            doc=fragment_doc([], bogus=1),
            needle="unknown top-level field(s): bogus",
        )
        self.expect_error(
            "bad_source_root",
            doc={**fragment_doc([]), "source_root": 42},
            needle="'source_root' must be a non-empty string",
        )
        self.expect_error(
            "empty_entries",
            entries=[],
            needle="fragments contain no entries",
        )
        self.expect_error(
            "entry_not_object",
            entries=[42],
            needle="entry must be a JSON object",
            check_no_output=True,
        )
        self.expect_error(
            "unknown_entry_field",
            entries=[{**good, "bogus": True}],
            source_files=src,
            needle="unknown entry field(s): bogus",
        )
        self.expect_error(
            "note_not_string",
            entries=[{**good, "note": 7}],
            source_files=src,
            needle="note must be a string",
        )
        self.expect_error(
            "missing_path",
            entries=[{k: v for k, v in good.items() if k != "path"}],
            source_files=src,
            needle="missing/invalid 'path'",
        )
        self.expect_error(
            "missing_source",
            entries=[{k: v for k, v in good.items() if k != "source"}],
            needle="missing/invalid 'source'",
        )
        self.expect_error(
            "source_not_found",
            entries=[good],
            needle="source file not found",
        )
        self.expect_error(
            "empty_payload",
            entries=[good],
            source_files={"payload.bin": b""},
            needle="source payload is empty (0 bytes)",
        )
        self.expect_error(
            "bad_expected_sha_format",
            entries=[{**good, "sha256": "ABC"}],
            source_files=src,
            needle="invalid expected sha256",
        )
        self.expect_error(
            "expected_sha_mismatch",
            entries=[{**good, "sha256": "0" * 64}],
            source_files=src,
            needle="!= expected",
        )
        self.expect_error(
            "expected_raw_size_mismatch",
            entries=[{**good, "raw_size": 999}],
            source_files=src,
            needle="!= expected raw_size 999",
        )
        self.expect_error(
            "bad_expected_raw_size",
            entries=[{**good, "raw_size": 0}],
            source_files=src,
            needle="invalid expected raw_size",
        )
        # matching expected sha256/raw_size passes
        ok_entry = {**good, "sha256": sha256_bytes(payload), "raw_size": len(payload)}
        work = self.tmp / "expected_ok"
        work.mkdir()
        (work / "payload.bin").write_bytes(payload)
        frag = write_json(work / "f.json", fragment_doc([ok_entry]))
        rc, out, err = run_inproc([
            "--fragment", frag, "--out", work / "assets" / "manifest.json",
            "--generated-utc", FIXED_UTC, "--quiet",
        ])
        self.assertEqual(rc, 0, err)

    def test_path_validation_errors(self):
        src = {"payload.bin": repeating(64)}
        bad_paths = [
            ("uppercase", "Textures/Foo", "is not canonical"),
            ("double_slash", "textures//foo", "is not canonical"),
            ("dotdot", "textures/../foo", "is not canonical"),
            ("leading_slash", "/textures/foo", "is not canonical"),
            ("backslash", "textures\\foo", "is not canonical"),
            ("trailing_slash", "textures/", "is not canonical"),
            ("space", "textures/foo bar", "is not canonical"),
            ("leading_dot_segment", "textures/.hidden", "is not canonical"),
            ("trailing_dot", "textures/foo.", "ends with '.'"),
            ("dos_con", "textures/con", "reserved DOS device name"),
            ("dos_aux_ext", "textures/aux.bin", "reserved DOS device name"),
            ("dos_lpt1", "lpt1/data", "reserved DOS device name"),
            ("too_short", "ab", "shorter than 3 chars"),
            ("segment_too_long", "textures/" + "a" * 65, "longer than 64 chars"),
            ("path_too_long", "textures/" + "b" * 112, "longer than 120 chars"),
        ]
        for case, bad_path, needle in bad_paths:
            with self.subTest(case=case):
                self.expect_error(
                    f"path_{case}",
                    entries=[data_entry(bad_path, "payload.bin")],
                    source_files=src,
                    needle=needle,
                )

    def test_field_and_type_errors(self):
        src = {"payload.bin": repeating(128)}
        good = data_entry("data/good", "payload.bin")
        cases = [
            ("bad_type", {"type": "mesh"}, "invalid type"),
            ("bad_format_upper", {"format": "RGBA8"}, "invalid format"),
            ("bad_format_long", {"format": "a" * 33}, "invalid format"),
            ("bad_residency", {"residency": "lazy"}, "invalid residency"),
            ("priority_negative", {"priority": -1}, "priority must be an integer in [0, 255]"),
            ("priority_high", {"priority": 256}, "priority must be an integer in [0, 255]"),
            ("priority_bool", {"priority": True}, "priority must be an integer in [0, 255]"),
            ("priority_float", {"priority": 1.5}, "priority must be an integer in [0, 255]"),
            ("meta_list", {"meta": []}, "meta must be a JSON object"),
            ("gpu_direct_string", {"gpu_direct": "yes"}, "gpu_direct must be a boolean"),
            ("chunk_size_small", {"chunk_size": 2048}, "chunk_size must be an integer in [4096, 16777216]"),
            ("chunk_size_large", {"chunk_size": 16777217}, "chunk_size must be an integer in [4096, 16777216]"),
            ("chunk_size_bool", {"chunk_size": True}, "chunk_size must be an integer in [4096, 16777216]"),
            ("bad_codec", {"codec": "lz4"}, "invalid codec"),
            ("bad_storage", {"storage": "zip"}, "invalid storage"),
            ("deps_not_list", {"deps": "data/other"}, "deps must be an array of at most 64 paths"),
            ("deps_non_string", {"deps": [1]}, "deps entries must be strings"),
            ("deps_too_many", {"deps": [f"data/d{i:02d}" for i in range(65)]},
             "deps must be an array of at most 64 paths"),
            ("deps_self", {"deps": ["data/good"]}, "is on itself"),
            ("deps_duplicate", {"deps": ["data/x", "data/x"]}, "duplicate dependency"),
        ]
        for case, override, needle in cases:
            with self.subTest(case=case):
                self.expect_error(
                    f"field_{case}",
                    entries=[{**good, **override}],
                    source_files=src,
                    needle=needle,
                )
        missing_needles = {
            "type": "invalid type None",
            "format": "invalid format None",
            "residency": "invalid residency None",
            "priority": "priority must be an integer in [0, 255]",
            "meta": "meta must be a JSON object",
        }
        for needed, needle in missing_needles.items():
            with self.subTest(missing=needed):
                self.expect_error(
                    f"missing_{needed}",
                    entries=[{k: v for k, v in good.items() if k != needed}],
                    source_files=src,
                    needle=needle,
                )

    def test_fail_fast_type_meta_schema_errors(self):
        # Type-specific meta is validated against the manifest schema before any
        # pack is built; no manifest or packs directory should be created.
        src = {"payload.bin": repeating(128)}
        tex = texture_entry("textures/tex_bad", "payload.bin")
        bad_tex_meta = {**tex, "meta": {"width": 8, "height": 8, "srgb": True}}
        aud = audio_entry("audio/se/bad", "payload.bin")
        bad_aud_meta = {**aud, "meta": {"sample_rate": 100, "channels": 1,
                                        "sample_format": "s16le", "duration_ms": 32}}
        vid = video_entry("video/clip.mp4", "payload.bin")
        bad_vid_meta = {**vid, "meta": {**vid["meta"], "container": "mkv"}}
        dat = data_entry("data/bad_meta", "payload.bin")
        bad_dat_meta = {**dat, "meta": {"dataset": "Bad Name", "encoding": "binary"}}
        bad_extra_meta = {**dat, "meta": {"dataset": "ok", "encoding": "binary", "x": 1}}
        bad_font_meta = {**font_entry("fonts/f", "payload.bin"),
                         "meta": {"family": "F", "style": "R", "glyph_count": 1, "kind": "weird"}}
        cases = [
            ("tex_missing_mip", bad_tex_meta),
            ("audio_sample_rate", bad_aud_meta),
            ("video_container", bad_vid_meta),
            ("data_bad_dataset", bad_dat_meta),
            ("data_extra_key", bad_extra_meta),
            ("font_bad_kind", bad_font_meta),
        ]
        for case, entry in cases:
            with self.subTest(case=case):
                _, stderr = self.expect_error(
                    f"meta_{case}",
                    entries=[entry],
                    source_files=src,
                    needle="fragment manifest validation failed",
                    check_no_output=True,
                )
                self.assertIn("$", stderr)  # schema error path present

    def test_storage_codec_alignment_errors(self):
        src = {
            "payload.bin": repeating(512),
            "random.bin": incompressible(512),
            "aud.bin": repeating(512),
        }
        good_data = data_entry("data/good", "payload.bin")
        good_tex = texture_entry("textures/tex", "payload.bin")
        good_audio = audio_entry("audio/se/click", "aud.bin")
        good_stream = stream_audio_entry("audio/bgm/theme", "payload.bin")
        good_video = video_entry("video/intro.mp4", "payload.bin")
        cases = [
            ("loose_non_video", {**good_data, "storage": "loose"},
             "storage=loose is only allowed for type 'video'"),
            ("loose_video_preload", {**good_video, "residency": "preload"},
             "storage=loose requires residency='ondemand'"),
            ("loose_video_zlib", {**good_video, "codec": "zlib"},
             "storage=loose requires codec='none'"),
            ("stream_data", {**good_data, "residency": "stream", "chunk_size": 4096},
             "residency=stream is not allowed for type 'data'"),
            ("stream_data_zlib", {**good_data, "residency": "stream",
                                  "chunk_size": 4096, "codec": "zlib"},
             "residency=stream is not allowed for type 'data'"),
            ("stream_zlib", {**good_stream, "codec": "zlib"},
             "residency=stream requires codec=none"),
            ("stream_no_chunk", {k: v for k, v in good_stream.items() if k != "chunk_size"},
             "residency=stream requires chunk_size"),
            ("stream_chunk_small", {**good_stream, "chunk_size": 2048},
             "chunk_size must be an integer in [4096, 16777216]"),
            ("stream_align_small", {**good_stream, "align": 256},
             "align 256 is below required minimum 4096 for residency=stream"),
            ("gpu_direct_non_texture", {**good_data, "gpu_direct": True},
             "gpu_direct is only allowed for type 'texture'"),
            ("gpu_direct_align_small", {**good_tex, "gpu_direct": True, "align": 128},
             "align 128 is below required minimum 256 for gpu_direct textures"),
            ("align_not_pow2", {**good_tex, "align": 48},
             "align 48 must be a power of two in [16, 65536]"),
            ("align_too_large", {**good_tex, "align": 131072},
             "align 131072 must be a power of two in [16, 65536]"),
            ("align_bool", {**good_tex, "align": True},
             "must be a power of two in [16, 65536]"),
            ("align_below_policy", {**good_data, "align": 16},
             "align 16 is below alignment_policy.min_entry_alignment 64"),
            ("zlib_resident", {**good_data, "residency": "resident", "codec": "zlib"},
             "codec=zlib is not allowed"),
            ("zlib_audio", {**good_audio, "codec": "zlib"},
             "codec=zlib is not allowed"),
            ("zlib_stream_explicit", {**good_stream, "codec": "zlib"},
             "residency=stream requires codec=none"),
            ("zlib_incompressible", data_entry(
                "data/random", "random.bin", residency="preload", codec="zlib"),
             "does not save >= 10%"),
        ]
        for case, entry, needle in cases:
            with self.subTest(case=case):
                extra = ["--min-align", "64"] if case == "align_below_policy" else []
                self.expect_error(
                    f"storage_{case}",
                    entries=[entry],
                    source_files=src,
                    needle=needle,
                    extra_args=extra,
                )

    def test_dependency_merge_and_budget_errors(self):
        payload = repeating(200)
        src = {"payload.bin": payload, "payload2.bin": repeating(220, seed=5)}
        entry_a = data_entry("data/node_a", "payload.bin", deps=["data/node_b"])
        entry_b = data_entry("data/node_b", "payload2.bin", deps=["data/node_a"])

        self.expect_error(
            "missing_dep",
            entries=[data_entry("data/node_a", "payload.bin", deps=["data/nope"])],
            source_files=src,
            needle="dependency 'data/nope' is not in merged entries",
        )
        self.expect_error(
            "dep_cycle",
            entries=[entry_a, entry_b],
            source_files=src,
            needle="dependency cycle: data/node_a -> data/node_b -> data/node_a",
        )
        self.expect_error(
            "dep_cycle_three",
            entries=[
                data_entry("data/a1", "payload.bin", deps=["data/b1"]),
                data_entry("data/b1", "payload.bin", deps=["data/c1"]),
                data_entry("data/c1", "payload.bin", deps=["data/a1"]),
            ],
            source_files=src,
            needle="dependency cycle: data/a1 -> data/b1 -> data/c1 -> data/a1",
        )

        # conflicting duplicates (same logical path, different priority / content)
        w = self.tmp / "dup_conflict"
        w.mkdir()
        (w / "payload.bin").write_bytes(payload)
        (w / "payload2.bin").write_bytes(repeating(220, seed=5))
        frags = []
        for name, entry in (
            ("f1.json", data_entry("data/dup", "payload.bin", priority=10)),
            ("f2.json", data_entry("data/dup", "payload.bin", priority=11)),
        ):
            frags.append(write_json(
                w / name,
                fragment_doc([entry], producer=name.replace(".json", "")),
            ))
        rc, out, err = run_inproc([
            "--fragment", frags[0], "--fragment", frags[1],
            "--out", w / "assets" / "manifest.json",
        ])
        self.assertEqual(rc, 1)
        self.assertIn("conflicting duplicate entry 'data/dup'", err)
        self.assertIn("priority", err)

        # same path, same metadata, different payload bytes -> conflict (sha256/raw_size)
        frags2 = [
            write_json(w / "c1.json", fragment_doc(
                [data_entry("data/dup2", "payload.bin")], producer="p1")),
            write_json(w / "c2.json", fragment_doc(
                [data_entry("data/dup2", "payload2.bin")], producer="p2")),
        ]
        rc, out, err = run_inproc([
            "--fragment", frags2[0], "--fragment", frags2[1],
            "--out", w / "assets2" / "manifest.json",
        ])
        self.assertEqual(rc, 1)
        self.assertIn("conflicting duplicate entry 'data/dup2'", err)
        self.assertIn("sha256", err)

        # total budget exceeded before building (no packs dir created)
        budget_out = self.tmp / "budget" / "assets" / "manifest.json"
        rc, out, err = run_inproc([
            *fixture_fragment_args(),
            "--out", budget_out,
            "--total-budget-bytes", "100",
            "--generated-utc", FIXED_UTC,
        ])
        self.assertEqual(rc, 1)
        self.assertIn("exceeds --total-budget-bytes 100", err)
        self.assertFalse(budget_out.exists())
        self.assertFalse((budget_out.parent / "packs").exists())

        # 65 pack groups exceed the schema maxItems=64 for packs[]
        many = self.tmp / "many_packs"
        many.mkdir()
        entries = []
        sources = {}
        for i in range(65):
            fname = f"p{i:02d}.bin"
            sources[fname] = incompressible(16, seed=i + 1)
            entries.append(data_entry(f"data/item_{i:02d}", fname))
        for k, v in sources.items():
            (many / k).write_bytes(v)
        frag = write_json(many / "f.json", fragment_doc(entries))
        rc, out, err = run_inproc([
            "--fragment", frag, "--out", many / "assets" / "manifest.json",
            "--split-threshold", "1", "--generated-utc", FIXED_UTC,
        ])
        self.assertEqual(rc, 1)
        self.assertIn("pack count 65 exceeds schema maxItems 64", err)

        # invalid split threshold values rejected by CLI validation
        for bad in ("0", "2147483649"):
            rc, out, err = run_inproc([
                *fixture_fragment_args(),
                "--out", self.tmp / f"bad_split_{bad}" / "manifest.json",
                "--split-threshold", bad,
            ])
            self.assertEqual(rc, 1)
            self.assertIn("--split-threshold must be in [1, 2147483648]", err)

    def test_cli_usage_and_option_errors(self):
        work = self.tmp / "cli"
        work.mkdir()
        (work / "payload.bin").write_bytes(repeating(64))
        frag = write_json(work / "f.json", fragment_doc([data_entry("data/good", "payload.bin")]))
        out = work / "assets" / "manifest.json"

        base_ok = ["--fragment", frag, "--out", out, "--generated-utc", FIXED_UTC]
        cases = [
            ("no_args", [], "provide --fragment FILE (build) or --manifest FILE (verify)"),
            ("fragment_without_out", ["--fragment", frag], "build mode requires --out MANIFEST.json"),
            ("fragment_and_manifest", ["--fragment", frag, "--manifest", out],
             "--fragment and --manifest are mutually exclusive"),
            ("bad_build_id_leading", [*base_ok, "--build-id=-bad"], "invalid --build-id"),
            ("bad_build_id_space", [*base_ok, "--build-id", "has space"], "invalid --build-id"),
            ("bad_build_id_len", [*base_ok, "--build-id", "x" * 65], "invalid --build-id"),
            ("bad_manifest_version", [*base_ok, "--manifest-version", "0"],
             "--manifest-version must be >= 1"),
            ("empty_generator", [*base_ok, "--generator", ""], "--generator must be a non-empty string"),
            ("long_generator", [*base_ok, "--generator", "g" * 129],
             "--generator must be a non-empty string"),
            ("bad_direct_align", [*base_ok, "--direct-memory-align", "5000"],
             "--direct-memory-align must be a multiple of 4096"),
            ("huge_direct_align", [*base_ok, "--direct-memory-align", "4194304"],
             "--direct-memory-align must be a multiple of 4096"),
            ("bad_default_chunk", [*base_ok, "--default-chunk-bytes", "100"],
             "--default-chunk-bytes must be in [4096, 16777216]"),
            ("bad_threads", [*base_ok, "--worker-threads", "-1"],
             "--worker-threads must be in [0, 16]"),
            ("bad_fds", [*base_ok, "--max-open-fds", "0"],
             "--max-open-fds must be in [1, 1024]"),
            ("bad_zlib_level_low", [*base_ok, "--zlib-level", "0"],
             "--zlib-level must be in [1, 9]"),
            ("bad_zlib_level_high", [*base_ok, "--zlib-level", "10"],
             "--zlib-level must be in [1, 9]"),
            ("bad_total_budget", [*base_ok, "--total-budget-bytes", "0"],
             "--total-budget-bytes must be >= 1"),
            ("missing_fragment", ["--fragment", work / "nope.json", "--out", out],
             "cannot read fragment"),
            ("missing_schema", [*base_ok, "--schema", work / "nope_schema.json"],
             "manifest schema not found"),
            ("missing_dgpack", [*base_ok, "--dgpack-script", work / "nope_dgpack.py"],
             "dgpack script not found"),
            ("empty_generated_utc", ["--fragment", frag, "--out", out, "--generated-utc", ""],
             "--generated-utc must not be empty"),
        ]
        for case, argv, needle in cases:
            with self.subTest(case=case):
                rc, stdout, stderr = run_inproc(argv)
                self.assertEqual(rc, 1, f"{case}: stdout={stdout} stderr={stderr}")
                self.assertIn(needle, stderr, f"{case}: {stderr}")

        with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "not-an-int"}, clear=False):
            rc, stdout, stderr = run_inproc([*base_ok[:4], "--quiet"])
            self.assertEqual(rc, 1)
            self.assertIn("invalid SOURCE_DATE_EPOCH", stderr)


class PositiveFeatureTests(BuilderTestBase):
    def test_codec_policy_and_min_align(self):
        work = self.tmp / "codec"
        work.mkdir()
        compressible = repeating(900, seed=1)
        random_payload = incompressible(900, seed=2)
        files = {
            "compressible.bin": compressible,
            "random.bin": random_payload,
        }
        for name, data in files.items():
            (work / name).write_bytes(data)
        entries = [
            data_entry("data/auto_zlib", "compressible.bin", residency="preload"),
            data_entry("data/forced_none", "compressible.bin", residency="preload",
                       codec="none"),
            data_entry("data/forced_zlib", "compressible.bin", codec="zlib"),
            raw_entry("data/raw_auto", "random.bin"),
            texture_entry("textures/auto_tex", "compressible.bin", residency="preload",
                          gpu_direct=True),
            texture_entry("textures/forced_zlib_tex", "compressible.bin", residency="preload",
                          gpu_direct=True, codec="zlib", align=512),
            stream_audio_entry("audio/bgm/aligned", "compressible.bin", align=8192,
                               chunk_size=8192),
            data_entry("data/aligned_1024", "compressible.bin", align=1024),
        ]
        frag = write_json(work / "f.json", fragment_doc(entries))
        dest = work / "assets"
        rc, out, err = run_inproc([
            "--fragment", frag, "--out", dest / "manifest.json",
            "--min-align", "64", "--build-id", "codec-v1",
            "--generated-utc", FIXED_UTC, "--verify", "--json",
        ])
        self.assertEqual(rc, 0, err)
        summary = json.loads(out)
        self.assertTrue(summary["verified"])
        manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["alignment_policy"]["min_entry_alignment"], 64)
        by_path = {e["path"]: e for e in manifest["entries"]}

        auto = by_path["data/auto_zlib"]
        self.assertEqual(auto["codec"], "zlib")
        self.assertLess(auto["size"], auto["raw_size"])
        self.assertEqual(auto["align"], 64)

        none = by_path["data/forced_none"]
        self.assertEqual(none["codec"], "none")
        self.assertEqual(none["size"], none["raw_size"])

        forced = by_path["data/forced_zlib"]
        self.assertEqual(forced["codec"], "zlib")
        self.assertLess(forced["size"], forced["raw_size"])
        self.assertEqual(forced["align"], 64)

        raw = by_path["data/raw_auto"]
        self.assertEqual(raw["codec"], "none")
        self.assertEqual(raw["size"], raw["raw_size"])

        auto_tex = by_path["textures/auto_tex"]
        # auto policy reserves zlib for data-like payloads; textures default stored
        self.assertEqual(auto_tex["codec"], "none")
        self.assertIs(auto_tex["gpu_direct"], True)
        self.assertEqual(auto_tex["align"], 256)

        ztex = by_path["textures/forced_zlib_tex"]
        self.assertEqual(ztex["codec"], "zlib")
        self.assertEqual(ztex["align"], 512)
        self.assertEqual(ztex["offset"] % 512, 0)

        stream = by_path["audio/bgm/aligned"]
        self.assertEqual(stream["align"], 8192)
        self.assertEqual(stream["offset"] % 8192, 0)
        self.assertEqual(stream["chunk_size"], 8192)

        aligned = by_path["data/aligned_1024"]
        self.assertEqual(aligned["align"], 1024)
        self.assertEqual(aligned["offset"] % 1024, 0)

        for e in manifest["entries"]:
            self.assertGreaterEqual(e["align"], 64)
            if e["storage"] == "pack":
                self.assertEqual(e["offset"] % e["align"], 0)

        pack_align = {p["id"]: p["alignment"] for p in summary["packs"]}
        self.assertEqual(pack_align["data"], 1024)
        self.assertEqual(pack_align["textures"], 512)
        self.assertEqual(pack_align["audio_bgm"], 8192)

        val = run_cli([VALIDATOR_TOOL, dest / "manifest.json",
                       "--root", dest, "--verify-payloads"])
        self.assertEqual(val.returncode, 0, val.stdout + val.stderr)
        self.assertIn("payloads=verified", val.stdout)

    def test_exact_duplicate_across_sources_dedupes_and_is_order_independent(self):
        work = self.tmp / "dedup"
        work.mkdir()
        payload = repeating(777, seed=4)
        (work / "copy_a.bin").write_bytes(payload)
        (work / "copy_b.bin").write_bytes(payload)
        f1 = write_json(work / "f1.json", fragment_doc(
            [data_entry("data/shared", "copy_a.bin", residency="preload")],
            producer="producer-a/1.0",
        ))
        f2 = write_json(work / "f2.json", fragment_doc(
            [data_entry("data/shared", "copy_b.bin", residency="preload")],
            producer="producer-b/1.0",
        ))
        result_bytes = []
        for name, frags in (("ab", [f1, f2]), ("ba", [f2, f1])):
            dest = work / f"assets_{name}"
            rc, out, err = run_inproc([
                "--fragment", frags[0], "--fragment", frags[1],
                "--out", dest / "manifest.json",
                "--build-id", "dedup-v1", "--generated-utc", FIXED_UTC,
                "--verify", "--json",
            ])
            self.assertEqual(rc, 0, err)
            summary = json.loads(out)
            self.assertEqual(summary["fragment_entries"], 2)
            self.assertEqual(summary["entries"], 1)
            self.assertEqual(summary["duplicates_removed"], 1)
            self.assertTrue(summary["verified"])
            result_bytes.append((dest / "manifest.json").read_bytes())
        self.assertEqual(result_bytes[0], result_bytes[1])

    def test_split_pack_group_and_single_entry_pack(self):
        work = self.tmp / "split"
        work.mkdir()
        frags = [
            FRAGMENT_DIR / "gameplay.json",
            FRAGMENT_DIR / "localization.json",
        ]
        dest = work / "split_assets"
        rc, out, err = run_inproc([
            "--fragment", frags[0], "--fragment", frags[1],
            "--out", dest / "manifest.json",
            "--split-threshold", "500",
            "--build-id", "split-v1", "--generated-utc", FIXED_UTC,
            "--verify", "--json",
        ])
        self.assertEqual(rc, 0, err)
        summary = json.loads(out)
        ids = [p["id"] for p in summary["packs"]]
        self.assertEqual(ids, ["core", "data_0", "data_1", "misc"])
        expected_meta = {
            "core": ("core", 0),
            "data_0": ("data", 32),
            "data_1": ("data", 32),
            "misc": ("misc", 160),
        }
        for p in summary["packs"]:
            self.assertEqual((p["kind"], p["priority"]), expected_meta[p["id"]], p["id"])
            v = run_cli([DGPACK_TOOL, "verify", dest / p["path"], "--quiet"])
            self.assertEqual(v.returncode, 0, v.stderr)
        manifest = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
        by_path = {e["path"]: e for e in manifest["entries"]}
        # gameplay est 423 bytes, loc est 332 bytes: threshold 500 splits them.
        self.assertEqual(by_path["data/gameplay_tables"]["pack"], "data_0")
        self.assertEqual(by_path["data/loc/ui_strings"]["pack"], "data_1")
        self.assertEqual(by_path["data/raw_probe"]["pack"], "misc")

        # with the default threshold the data group stays a single pack
        dest2 = work / "unsplit_assets"
        rc, out, err = run_inproc([
            "--fragment", frags[0], "--fragment", frags[1],
            "--out", dest2 / "manifest.json",
            "--build-id", "split-v1", "--generated-utc", FIXED_UTC,
            "--verify", "--json",
        ])
        self.assertEqual(rc, 0, err)
        self.assertEqual([p["id"] for p in json.loads(out)["packs"]],
                         ["core", "data", "misc"])

        # a threshold smaller than a single entry yields one pack, not a loop
        dest3 = work / "tiny_threshold_assets"
        rc, out, err = run_inproc([
            "--fragment", FRAGMENT_DIR / "localization.json",
            "--out", dest3 / "manifest.json",
            "--split-threshold", "1",
            "--build-id", "split-v1", "--generated-utc", FIXED_UTC,
            "--verify", "--quiet",
        ])
        self.assertEqual(rc, 0, err)
        manifest3 = json.loads((dest3 / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual([p["id"] for p in manifest3["packs"]], ["data"])
        self.assertEqual(manifest3["entries"][0]["pack"], "data")

    def test_emit_pack_manifests_and_rebuild_overwrites_cleanly(self):
        work = self.tmp / "emit"
        work.mkdir()
        frag = FRAGMENT_DIR / "audio.json"
        dest = work / "assets"
        emit_dir = work / "pm"
        args = [
            "--fragment", frag,
            "--out", dest / "manifest.json",
            "--emit-pack-manifests", emit_dir,
            "--build-id", "emit-v1", "--generated-utc", FIXED_UTC,
            "--verify", "--quiet",
        ]
        rc, out, err = run_inproc(args)
        self.assertEqual(rc, 0, err)
        for pid in ("audio_se", "audio_bgm", "audio_voice"):
            pm_path = emit_dir / f"{pid}.manifest.json"
            self.assertTrue(pm_path.is_file(), pm_path)
            pm = json.loads(pm_path.read_text(encoding="utf-8"))
            self.assertEqual(pm["format"], "dgpack-manifest-v1")
        # rebuild into the same root with the same input: byte-identical manifest
        first = (dest / "manifest.json").read_bytes()
        rc, out, err = run_inproc(args)
        self.assertEqual(rc, 0, err)
        self.assertEqual((dest / "manifest.json").read_bytes(), first)

    def test_pack_hard_cap_enforced_after_build(self):
        # Lower the builder's 2 GiB cap in-process so a small built pack trips it.
        work = self.tmp / "cap"
        work.mkdir()
        dest = work / "assets"
        with mock.patch.object(bm, "MAX_PACK_BYTES", 300):
            rc, out, err = run_inproc([
                "--fragment", FRAGMENT_DIR / "localization.json",
                "--out", dest / "manifest.json",
                "--split-threshold", "250",
                "--build-id", "cap-v1", "--generated-utc", FIXED_UTC,
            ])
            self.assertEqual(rc, 1)
            self.assertIn("exceeds 2 GiB schema cap", err)
            self.assertIn("lower --split-threshold", err)
            self.assertFalse((dest / "manifest.json").exists())

    def test_loose_only_fragment_is_rejected_because_packs_is_required(self):
        work = self.tmp / "loose_only"
        work.mkdir()
        (work / "clip.bin").write_bytes(repeating(300))
        frag = write_json(work / "f.json", fragment_doc([
            video_entry("video/only_clip.mp4", "clip.bin"),
        ]))
        dest = work / "assets"
        rc, out, err = run_inproc([
            "--fragment", frag, "--out", dest / "manifest.json",
            "--generated-utc", FIXED_UTC,
        ])
        self.assertEqual(rc, 1)
        self.assertIn("fragment manifest validation failed", err)
        self.assertIn("packs", err)
        self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
