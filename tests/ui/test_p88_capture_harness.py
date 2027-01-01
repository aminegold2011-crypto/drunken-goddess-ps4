#!/usr/bin/env python3
"""Unit/integration tests for tools/ui/p88_capture_harness.py (p88 agent-19).

All synthetic capture bundles are generated under ``tempfile`` temporary
directories (tiny solid-colour PNGs, never game assets).  The real-repository
tests verify the committed original screenshot evidence and (when present) the
committed deterministic harness report without needing the out-of-repo asset
cache.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "ui"))
import p88_capture_harness as H  # noqa: E402

REAL_REPORT = REPO_ROOT / H.DEFAULT_REPORT
REAL_EVIDENCE = REPO_ROOT / H.DEFAULT_EVIDENCE


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_png(width: int, height: int, rgb: tuple = (16, 16, 40)) -> bytes:
    """Create a valid minimal RGB PNG (solid colour) for synthetic fixtures."""
    def chunk(kind: bytes, payload: bytes) -> bytes:
        body = kind + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    row = b"\x00" + bytes(rgb) * width
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(row * height, 9))
        + chunk(b"IEND", b"")
    )


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def make_p49_bundle(root: Path, rel: str, shots: list, exe_sha: str = H.EXPECTED_SHIPPING_EXE_SHA256) -> dict:
    """Write a synthetic p49 compact bundle for the given shot PNG bytes."""
    bundle = root / rel
    (bundle / "shots").mkdir(parents=True, exist_ok=True)
    manifest_shots = []
    for order, (tag, state, raw_name, png_bytes) in enumerate(shots, 1):
        b64_text = base64.b64encode(png_bytes).decode("ascii") + "\n"
        b64_name = raw_name + ".b64"
        sha_name = raw_name + ".sha256"
        (bundle / "shots" / b64_name).write_bytes(b64_text.encode("utf-8"))
        write_lf(bundle / "shots" / sha_name, "%s  %s\n" % (sha256_hex(png_bytes), raw_name))
        w, h = H.png_dimensions(png_bytes)
        manifest_shots.append({
            "tag": tag,
            "state": state,
            "note": "synthetic test shot %s" % tag,
            "raw_name": raw_name,
            "b64_file": "shots/" + b64_name,
            "sha256_file": "shots/" + sha_name,
            "png_bytes": len(png_bytes),
            "png_sha256": sha256_hex(png_bytes),
            "b64_bytes": len(b64_text.encode("utf-8")),
            "b64_sha256": sha256_hex(b64_text.encode("utf-8")),
            "width": w,
            "height": h,
            "source_width": w,
            "source_height": h,
            "capture_method": "synthetic-test-fixture",
        })
    manifest = {
        "schema": "dgps4.p49_bundle/1",
        "kind": "plan",
        "name": "synthetic_test_bundle",
        "exe_sha256": exe_sha,
        "shots": manifest_shots,
        "shot_count": len(manifest_shots),
    }
    write_lf(bundle / "manifest.json", json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return manifest


def make_p02_fixture(root: Path, shots: list, exe_sha: str = H.EXPECTED_SHIPPING_EXE_SHA256) -> list:
    shots_dir = root / "analysis/rev/captures/shots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    curated = []
    for order, (tag, file_name, png_bytes) in enumerate(shots, 1):
        (shots_dir / file_name).write_bytes(png_bytes)
        w, h = H.png_dimensions(png_bytes)
        curated.append({
            "order": order,
            "file": "shots/" + file_name,
            "segment": "synthetic",
            "description": "synthetic p02 fixture",
            "tag": tag,
            "width": w,
            "height": h,
            "bytes": len(png_bytes),
            "sha256": sha256_hex(png_bytes),
        })
    manifest = {
        "schema": "dgps4.golden_manifest/1",
        "task": "p02",
        "session": {"exe_sha256": exe_sha, "client_size": [960, 540]},
        "curated_screenshots": curated,
    }
    write_lf(root / "analysis/rev/captures/golden_manifest.json",
             json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    return curated


def make_synthetic_repo(root: Path) -> dict:
    """Build a tiny synthetic repo tree with 1 p49 shot + 1 p02 shot + mapping."""
    p49_png = make_png(960, 540)
    p02_png = make_png(960, 540, (60, 20, 20))
    p49_rel = "analysis/rev/captures/p49/boot_title"
    make_p49_bundle(root, p49_rel, [("01_x", "x_state", "001_x.png", p49_png)])
    make_p02_fixture(root, [("a_tag", "001_a.png", p02_png)])
    mapping = {
        "schema": "dgps4.p88_shot_mapping/1",
        "description": "synthetic mapping for p88 capture harness tests",
        "mapping_classes": {
            "aligned": "same screen family",
            "no_port_scenario": "no host scenario yet",
        },
        "reference_sets": {
            "p49_boot_title": {
                "manifest": p49_rel + "/manifest.json",
                "bundle": p49_rel,
                "originals_subdir": "p49_boot_title",
            },
            "p02_golden": {
                "manifest": "analysis/rev/captures/golden_manifest.json",
                "originals_subdir": None,
            },
        },
        "entries": [
            {
                "id": "p49_boot_01_x",
                "reference_set": "p49_boot_title",
                "reference_file": "001_x.png",
                "shot_tag": "01_x",
                "reference_state": "x_state",
                "port_scenario": "boot",
                "mapping": "aligned",
                "note": "synthetic fixture entry mapping p49 shot to boot",
            },
            {
                "id": "p02_001_a",
                "reference_set": "p02_golden",
                "reference_file": "001_a.png",
                "shot_tag": "001_a",
                "reference_state": "a",
                "port_scenario": None,
                "mapping": "no_port_scenario",
                "note": "synthetic fixture entry without a port scenario",
            },
        ],
    }
    write_lf(root / "analysis/ui/runtime/p88_shot_mapping.json",
             json.dumps(mapping, indent=1, sort_keys=True) + "\n")
    bindings = {"schema": "dgps4.p18_flow_bindings/1",
                "scenarios": [{"id": "boot", "description": "Boot screen"}]}
    write_lf(root / "analysis/ui/runtime/p18_flow_bindings.json",
             json.dumps(bindings, indent=1, sort_keys=True) + "\n")
    return {
        "p49_png": p49_png, "p02_png": p02_png, "p49_rel": p49_rel, "mapping": mapping,
    }


def make_fake_demo_runner(log: list | None = None):
    """Return a runner(cmd) that writes tiny output files and parses args."""
    def runner(cmd: list) -> subprocess.CompletedProcess:
        def arg(name: str) -> str | None:
            return cmd[cmd.index(name) + 1] if name in cmd else None

        scenario = arg("--scenario") or ""
        clear = arg("--clear") or ""
        out_png = Path(arg("--out") or "")
        out_json = arg("--json")
        if log is not None:
            log.append(list(cmd))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        out_png.write_bytes(make_png(8, 8))
        fnv = {"0x101018FF": "0xAAAAAAAAAAAAAAAA",
               "0x000000FF": "0xBBBBBBBBBBBBBBBB",
               "0xFFFFFFFF": "0xCCCCCCCCCCCCCCCC"}.get(clear, "0xDDDDDDDDDDDDDDDD")
        if out_json:
            sidecar = {
                "schema": "dg.ui-flow-capture/1",
                "scenario": scenario,
                "viewport": [960, 540],
                "fnv1a64": fnv,
            }
            Path(out_json).write_text(json.dumps(sidecar), encoding="utf-8")
        stdout = (
            "scenario=%s layers=1 stack=1 viewport=960x540\n"
            "resources placeholders=0 unresolved=0 upload_failures=0 "
            "glyph_page_failures=0 glyph_quads_skipped=0 text_missing_glyphs=0\n"
            "sink draw_calls=7 live_textures=2 fnv1a64=%s backend=quad\n"
            "wrote %s\n" % (scenario, fnv, out_png)
        )
        return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")
    return runner


class PureHelperTests(unittest.TestCase):
    def test_png_dimensions_valid(self) -> None:
        data = make_png(37, 19)
        self.assertEqual(H.png_dimensions(data), (37, 19))

    def test_png_dimensions_invalid(self) -> None:
        with self.assertRaises(ValueError):
            H.png_dimensions(b"not a png")
        data = bytearray(make_png(8, 8))
        data[0:4] = b"NOPE"
        with self.assertRaises(ValueError):
            H.png_dimensions(bytes(data))
        data = bytearray(make_png(8, 8))
        data[16:20] = struct.pack(">I", 0)
        with self.assertRaises(ValueError):
            H.png_dimensions(bytes(data))

    def test_parse_sha256_sidecar(self) -> None:
        digest = "ab" * 32
        self.assertEqual(H.parse_sha256_sidecar(digest + "  001_x.png\n"), (digest, "001_x.png"))
        self.assertEqual(H.parse_sha256_sidecar(digest + " *001_x.png\r\n"), (digest, "001_x.png"))
        for bad in ("", digest, digest + "\n" + digest + "  b\n", "zz" * 32 + "  x.png\n",
                    digest + "  dir/x.png\n", digest + "  ../x.png\n"):
            with self.assertRaises(ValueError):
                H.parse_sha256_sidecar(bad)

    def test_safe_relative(self) -> None:
        self.assertEqual(H._safe_relative("shots/001_x.png.b64"), "shots/001_x.png.b64")
        self.assertEqual(H._safe_relative("shots\\a.png"), "shots/a.png")
        for bad in ("", "../x", "/abs/x", "C:/x", "shots/../../x", None, 5):
            self.assertIsNone(H._safe_relative(bad))

    def test_parse_demo_stdout(self) -> None:
        stdout = (
            "resources placeholders=0 unresolved=0 upload_failures=0 "
            "glyph_page_failures=0 glyph_quads_skipped=0 text_missing_glyphs=2\n"
            "sink draw_calls=452 live_textures=14 fnv1a64=0xef1d4ae386a6a538 backend=quad\n"
        )
        parsed = H.parse_demo_stdout(stdout)
        self.assertEqual(parsed["fnv1a64"], "0xEF1D4AE386A6A538")
        self.assertEqual(parsed["draw_calls"], 452)
        self.assertEqual(parsed["text_missing_glyphs"], 2)
        empty = H.parse_demo_stdout("")
        self.assertEqual(empty, {"fnv1a64": None, "draw_calls": None, "text_missing_glyphs": None})

    def test_write_json_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sub" / "out.json"
            H.write_json_deterministic(path, {"b": 1, "a": [2, 3]})
            first = path.read_bytes()
            H.write_json_deterministic(path, {"a": [2, 3], "b": 1})
            self.assertEqual(first, path.read_bytes())
            self.assertTrue(first.endswith(b"\n"))
            self.assertNotIn(b"\r\n", first)
            self.assertLess(first.index(b'"a"'), first.index(b'"b"'))


class P49VerifyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.rel = "analysis/rev/captures/p49/boot_title"
        self.png = make_png(960, 540)
        self.manifest = make_p49_bundle(
            self.root, self.rel, [("01_x", "x", "001_x.png", self.png)])

    def tearDown(self) -> None:
        self._td.cleanup()

    def verify(self, exe_sha: str = H.EXPECTED_SHIPPING_EXE_SHA256):
        return H.verify_p49_bundle(
            "p49_boot_title", self.root / self.rel, self.rel,
            self.rel + "/manifest.json", exe_sha)

    def test_ok(self) -> None:
        report, decoded, errors = self.verify()
        self.assertEqual(errors, [])
        self.assertEqual(report["shot_count"], 1)
        self.assertEqual(report["total_png_bytes"], len(self.png))
        self.assertTrue(report["exe_sha256_matches_shipping"])
        self.assertEqual(decoded, {"001_x.png": self.png})
        self.assertEqual(report["shots"][0]["shot_tag"], "01_x")
        self.assertEqual(report["shots"][0]["source"], self.rel + "/shots/001_x.png.b64")

    def test_b64_tamper_detected(self) -> None:
        b64_path = self.root / self.rel / "shots/001_x.png.b64"
        text = b64_path.read_text(encoding="ascii")
        b64_path.write_text(text.replace(text[10], "A" if text[10] != "A" else "B", 1), encoding="ascii")
        _report, decoded, errors = self.verify()
        self.assertTrue(any("b64 sha256 mismatch" in e for e in errors), errors)
        self.assertEqual(decoded, {})

    def test_decoded_png_sha_tamper_detected(self) -> None:
        # Re-encode valid PNG bytes but corrupt the manifest's png_sha256.
        manifest_path = self.root / self.rel / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["shots"][0]["png_sha256"] = "00" * 32
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        _report, decoded, errors = self.verify()
        self.assertTrue(any("png sha256 mismatch" in e for e in errors), errors)
        self.assertEqual(decoded, {})

    def test_sidecar_tamper_detected(self) -> None:
        sidecar = self.root / self.rel / "shots/001_x.png.sha256"
        sidecar.write_text("00" * 32 + "  001_x.png\n", encoding="utf-8")
        _report, _decoded, errors = self.verify()
        self.assertTrue(any("sidecar sha256" in e for e in errors), errors)

    def test_wrong_exe_sha_detected(self) -> None:
        _report, _decoded, errors = self.verify(exe_sha="11" * 32)
        self.assertTrue(any("is not the shipping exe" in e for e in errors), errors)
        _report, _decoded, errors = self.verify()
        self.assertEqual(errors, [])

    def test_wrong_dimensions_detected(self) -> None:
        small = make_png(32, 16)
        shutil.rmtree(self.root / self.rel)
        make_p49_bundle(self.root, self.rel, [("01_x", "x", "001_x.png", small)])
        _report, decoded, errors = self.verify()
        self.assertTrue(any("are not the 960x540 parity frame size" in e for e in errors), errors)
        self.assertEqual(decoded, {})

    def test_manifest_dimension_mismatch_detected(self) -> None:
        manifest_path = self.root / self.rel / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["shots"][0]["width"] = 640
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        _report, _decoded, errors = self.verify()
        self.assertTrue(any("!= manifest 640x540" in e for e in errors), errors)

    def test_unsave_relative_and_bad_schema(self) -> None:
        manifest_path = self.root / self.rel / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["schema"] = "bogus"
        manifest["shots"][0]["b64_file"] = "../escape.b64"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        _report, _decoded, errors = self.verify()
        self.assertTrue(any("schema" in e for e in errors), errors)
        self.assertTrue(any("unsafe b64_file" in e for e in errors), errors)

    def test_missing_manifest(self) -> None:
        shutil.rmtree(self.root / self.rel)
        report, decoded, errors = self.verify()
        self.assertTrue(errors)
        self.assertEqual(report["shot_count"], 0)
        self.assertEqual(decoded, {})


class P02VerifyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.png = make_png(960, 540, (30, 30, 30))
        make_p02_fixture(self.root, [("a_tag", "001_a.png", self.png)])
        self.spec = {
            "manifest": "analysis/rev/captures/golden_manifest.json",
            "originals_subdir": None,
        }
        self.shots_dir = self.root / "analysis/rev/captures/shots"

    def tearDown(self) -> None:
        self._td.cleanup()

    def verify(self, exe_sha: str = H.EXPECTED_SHIPPING_EXE_SHA256):
        return H.verify_p02_set("p02_golden", self.spec, self.root, self.shots_dir, exe_sha)

    def test_ok(self) -> None:
        report, errors = self.verify()
        self.assertEqual(errors, [])
        self.assertEqual(report["shot_count"], 1)
        self.assertEqual(report["shots"][0]["shot_tag"], "001_a")
        self.assertEqual(report["shots"][0]["manifest_tag"], "a_tag")
        self.assertEqual(report["shots"][0]["reference_file"], "001_a.png")

    def test_sha_tamper(self) -> None:
        (self.shots_dir / "001_a.png").write_bytes(make_png(960, 540, (31, 30, 30)))
        _report, errors = self.verify()
        self.assertTrue(any("sha256 mismatch" in e for e in errors), errors)

    def test_missing_file_and_exe_sha(self) -> None:
        (self.shots_dir / "001_a.png").unlink()
        _report, errors = self.verify(exe_sha="22" * 32)
        self.assertTrue(any("cannot read 001_a.png" in e for e in errors), errors)
        self.assertTrue(any("is not the shipping exe" in e for e in errors), errors)

    def test_wrong_manifest_dims(self) -> None:
        manifest_path = self.root / "analysis/rev/captures/golden_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["curated_screenshots"][0]["width"] = 800
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        _report, errors = self.verify()
        self.assertTrue(any("!= manifest 800x540" in e for e in errors), errors)


class SyntheticRepoTests(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name) / "repo"
        self.root.mkdir()
        self.fx = make_synthetic_repo(self.root)
        self.cache = Path(self._td.name) / "cache"
        self.cache.mkdir()

    def tearDown(self) -> None:
        self._td.cleanup()

    def test_verify_originals_ok(self) -> None:
        report, decoded, errors = H.verify_originals(self.root)
        self.assertEqual(errors, [])
        self.assertTrue(report["ok"])
        self.assertEqual(report["totals"]["reference_sets"], 2)
        self.assertEqual(report["totals"]["shots"], 2)
        self.assertEqual(report["totals"]["mapping_entries"], 2)
        self.assertEqual(report["totals"]["mapping_entries_with_port_scenario"], 1)
        self.assertEqual(report["totals"]["mapping_entries_no_port_scenario"], 1)
        self.assertEqual(sorted(decoded), ["p49_boot_title"])
        self.assertEqual(decoded["p49_boot_title"], {"001_x.png": self.fx["p49_png"]})
        self.assertEqual(report["reference_sets"]["p02_golden"]["shots"][0]["shot_tag"], "001_a")
        # deterministic
        self.assertEqual(report, H.verify_originals(self.root)[0])

    def test_verify_originals_missing_shot_file(self) -> None:
        (self.root / "analysis/rev/captures/shots/001_a.png").unlink()
        report, _decoded, errors = H.verify_originals(self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(any("001_a.png" in e for e in errors), errors)

    def test_verify_originals_unmapped_and_unknown_scenario(self) -> None:
        mapping_path = self.root / "analysis/ui/runtime/p88_shot_mapping.json"
        mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        mapping["entries"][0]["port_scenario"] = "no_such_scenario"
        mapping["entries"].pop(1)
        write_lf(mapping_path, json.dumps(mapping))
        report, _decoded, errors = H.verify_originals(self.root)
        self.assertTrue(any("unknown p18 scenario" in e for e in errors), errors)
        self.assertTrue(any("p02_golden shot not mapped: 001_a.png" in e for e in errors), errors)
        self.assertFalse(report["ok"])

    def test_materialize_p49_originals_roundtrip(self) -> None:
        report, decoded, errors = H.verify_originals(self.root)
        self.assertEqual(errors, [])
        originals = self.cache / "originals"
        stats, mat_errors = H.materialize_p49_originals(
            decoded, report["reference_sets"], originals)
        self.assertEqual(mat_errors, [])
        self.assertEqual(stats[0]["written"], 1)
        target = originals / "p49_boot_title" / "001_x.png"
        self.assertEqual(target.read_bytes(), self.fx["p49_png"])
        # second run sees identical content
        stats2, err2 = H.materialize_p49_originals(decoded, report["reference_sets"], originals)
        self.assertEqual(err2, [])
        self.assertEqual(stats2[0]["already_present"], 1)
        self.assertEqual(stats2[0]["written"], 0)
        # conflicting existing file is refused unless forced
        target.write_bytes(b"tampered")
        stats3, err3 = H.materialize_p49_originals(decoded, report["reference_sets"], originals)
        self.assertEqual(stats3[0]["conflicts"], 1)
        self.assertTrue(any("differs from verified manifest" in e for e in err3), err3)
        stats4, err4 = H.materialize_p49_originals(
            decoded, report["reference_sets"], originals, force=True)
        self.assertEqual(err4, [])
        self.assertEqual(stats4[0]["overwritten"], 1)
        self.assertEqual(target.read_bytes(), self.fx["p49_png"])

    def test_prepare_originals_synthetic(self) -> None:
        originals = self.cache / "originals"
        report, errors = H.prepare_originals(self.root, H.DEFAULT_MAPPING, originals, None)
        self.assertEqual(errors, [])
        self.assertTrue(report["ok"])
        self.assertEqual(report["materialized"]["files"], 1)
        self.assertEqual(report["materialized"]["subdirs"], ["p49_boot_title"])
        mv = report["mapping_validation"]
        self.assertEqual(mv["entries"], 2)
        self.assertEqual(mv["errors"], [])
        self.assertTrue((originals / "p49_boot_title" / "001_x.png").is_file())

    def test_prepare_originals_reports_errors(self) -> None:
        (self.root / "analysis/rev/captures/shots/001_a.png").unlink()
        report, errors = H.prepare_originals(
            self.root, H.DEFAULT_MAPPING, self.cache / "originals", None)
        self.assertTrue(errors)
        self.assertFalse(report["ok"])
        self.assertFalse((self.cache / "originals" / "p49_boot_title" / "001_x.png").exists())


class RenderTests(unittest.TestCase):
    def test_build_demo_command_variants(self) -> None:
        exe = Path("C:/x/demo.exe")
        repo = Path("C:/r")
        default_png, default_json = H.frame_paths(Path("C:/out"), "title_default", "")
        self.assertEqual(default_png.name, "title_default.png")
        self.assertEqual(default_json.name, "title_default.json")
        black_png, black_json = H.frame_paths(Path("C:/out"), "title_default", "_black")
        self.assertEqual(black_png.name, "title_default_black.png")
        self.assertIsNone(black_json)
        cmd = H.build_demo_command(
            exe, repo, Path("C:/packs"), Path("C:/pages"), "title_default",
            H.CLEAR_DEFAULT, default_png, default_json)
        self.assertEqual(cmd[0], str(exe))
        self.assertEqual(cmd[cmd.index("--scenario") + 1], "title_default")
        self.assertEqual(cmd[cmd.index("--backend") + 1], "quad")
        self.assertEqual(cmd[cmd.index("--width") + 1], "960")
        self.assertEqual(cmd[cmd.index("--height") + 1], "540")
        self.assertEqual(cmd[cmd.index("--json") + 1], str(default_json))
        cmd_b = H.build_demo_command(
            exe, repo, Path("C:/packs"), Path("C:/pages"), "title_default",
            H.CLEAR_BLACK, black_png, None)
        self.assertNotIn("--json", cmd_b)
        self.assertEqual(cmd_b[cmd_b.index("--clear") + 1], H.CLEAR_BLACK)

    def test_render_scenario_frames_with_fake_runner(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "frames"
            calls: list = []
            results, expected, errors = H.render_scenario_frames(
                Path("C:/fake/demo.exe"), Path("C:/fake/repo"), Path("C:/packs"),
                Path("C:/pages"), out_dir, ["boot", "title_default"],
                jobs=2, runner=make_fake_demo_runner(calls))
            self.assertEqual(errors, [])
            self.assertEqual(expected, 6)
            self.assertEqual(len(calls), 6)
            for scenario in ("boot", "title_default"):
                for suffix in ("", "_black", "_white"):
                    self.assertTrue((out_dir / (scenario + suffix + ".png")).is_file())
                json_path = out_dir / (scenario + ".json")
                self.assertTrue(json_path.is_file())
                self.assertFalse((out_dir / (scenario + "_black.json")).exists())
            by_scenario = {r["scenario"]: r for r in results}
            self.assertEqual(by_scenario["boot"]["default_fnv1a64"], "0xAAAAAAAAAAAAAAAA")
            self.assertEqual(by_scenario["boot"]["black_fnv1a64"], "0xBBBBBBBBBBBBBBBB")
            self.assertEqual(by_scenario["boot"]["white_fnv1a64"], "0xCCCCCCCCCCCCCCCC")
            self.assertEqual(by_scenario["boot"]["draw_calls"], 7)
            self.assertEqual(by_scenario["boot"]["text_missing_glyphs"], 0)

    def test_render_reports_failure_and_sidecar_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td) / "frames"

            def failing(cmd):
                return subprocess.CompletedProcess(cmd, 3, stdout="", stderr="boom")

            results, expected, errors = H.render_scenario_frames(
                Path("C:/fake/demo.exe"), Path("C:/fake/repo"), Path("C:/packs"),
                Path("C:/pages"), out_dir, ["boot"], variants=(H.CLEAR_VARIANTS[0],),
                jobs=1, runner=failing)
            self.assertEqual(expected, 1)
            self.assertTrue(any("demo exit 3" in e for e in errors), errors)
            self.assertIsNone(results[0]["default_fnv1a64"])

            good = make_fake_demo_runner()

            def wrong_scenario(cmd):
                res = good(cmd)
                json_idx = cmd.index("--json")
                Path(cmd[json_idx + 1]).write_text(
                    json.dumps({"scenario": "other", "viewport": [1, 1], "fnv1a64": "0x0"}),
                    encoding="utf-8")
                return res

            results, expected, errors = H.render_scenario_frames(
                Path("C:/fake/demo.exe"), Path("C:/fake/repo"), Path("C:/packs"),
                Path("C:/pages"), out_dir, ["boot"], variants=(H.CLEAR_VARIANTS[0],),
                jobs=1, runner=wrong_scenario)
            self.assertTrue(any("sidecar scenario 'other' != 'boot'" in e for e in errors), errors)
            self.assertTrue(any("sidecar viewport [1, 1] != [960, 540]" in e for e in errors), errors)
            self.assertTrue(any("stdout fnv 0xAAAAAAAAAAAAAAAA != sidecar fnv 0x0" in e for e in errors), errors)

    def test_build_render_report(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            demo = root / "dg_ui_real_flow_demo.exe"
            demo.write_bytes(b"fake exe bytes")
            repo = root / "repo"
            write_lf(repo / H.SCENARIO_BINDINGS, json.dumps({"scenarios": [{"id": "boot"}]}))
            results = [{"scenario": "boot", "default_fnv1a64": "0xAAAAAAAAAAAAAAAA"}]
            report = H.build_render_report(demo, repo, ["boot"], results)
            self.assertEqual(report["demo"]["filename"], "dg_ui_real_flow_demo.exe")
            self.assertEqual(report["demo"]["sha256"], sha256_hex(b"fake exe bytes"))
            self.assertEqual(report["viewport"], [960, 540])
            self.assertEqual(report["clears"],
                             {"default": H.CLEAR_DEFAULT, "black": H.CLEAR_BLACK, "white": H.CLEAR_WHITE})
            self.assertEqual(report["scenarios_total"], 1)
            self.assertEqual(report["frames_expected"], 3)
            self.assertEqual(report["failures"], [])
            self.assertNotIn(str(root), json.dumps(report, sort_keys=True))

    def test_discover_demo_scenarios_parses_tsv(self) -> None:
        if not sys.platform.startswith("win"):
            self.skipTest("cmd wrapper fixture is Windows-only")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            script = root / "demo.py"
            script.write_text(
                "print('boot\\tBoot screen')\nprint('title_default\\tTitle')\n",
                encoding="utf-8")
            fake = root / "demo.cmd"
            fake.write_text('@echo off\r\n"%s" "%s" %%*\r\n' % (sys.executable, script),
                            encoding="utf-8")
            ids = H.discover_demo_scenarios(fake, root)
            self.assertEqual(ids, ["boot", "title_default"])


class PipelineHelperTests(unittest.TestCase):
    def test_build_parity_command(self) -> None:
        repo = Path("C:/repo")
        evidence = repo / "analysis/ui/runtime/p88_parity.json"
        cmd = H.build_parity_command(
            repo=repo, originals_dir=Path("C:/cache/originals"),
            frames_dir=Path("C:/cache/frames"), evidence_path=evidence,
            exe=Path("C:/build/demo.exe"), label="lbl",
            pairs_dir=Path("C:/cache/pairs"), work_dir=Path("C:/cache/work"),
            skip_full_frame=True)
        self.assertEqual(cmd[0], sys.executable)
        self.assertTrue(cmd[1].endswith("p88_parity.py"))
        self.assertEqual(cmd[2], "analyze")
        self.assertEqual(cmd[cmd.index("--evidence") + 1], "analysis/ui/runtime/p88_parity.json")
        self.assertEqual(cmd[cmd.index("--mapping") + 1], H.DEFAULT_MAPPING)
        self.assertEqual(cmd[cmd.index("--pairs-dir") + 1], "C:\\cache\\pairs"
                         if sys.platform.startswith("win") else "C:/cache/pairs")
        self.assertEqual(cmd[cmd.index("--work-dir") + 1], "C:\\cache\\work"
                         if sys.platform.startswith("win") else "C:/cache/work")
        self.assertIn("--skip-full-frame", cmd)
        outside = Path("C:/other/evidence.json")
        cmd2 = H.build_parity_command(
            repo=repo, originals_dir=Path("C:/cache/originals"),
            frames_dir=Path("C:/cache/frames"), evidence_path=outside,
            exe=Path("C:/build/demo.exe"), label="lbl")
        self.assertEqual(cmd2[cmd2.index("--evidence") + 1], str(outside))
        self.assertNotIn("--pairs-dir", cmd2)
        self.assertNotIn("--skip-full-frame", cmd2)

    def test_harness_report_error_detection(self) -> None:
        originals = {"ok": True, "errors": [], "mapping": {"sha256": "ab" * 32}}
        render = {"scenarios_total": 1, "frames_expected": 3, "failures": []}
        evidence = {
            "schema": "dgps4.p88_parity/1",
            "port_run": {"label": "lbl"},
            "summary": {
                "entries_total": 2, "entries_with_port_scenario": 1,
                "entries_no_port_scenario": 1, "entries_compared": 1,
                "entries_missing_port_frame": 0,
                "ui_near_match_entries": [], "ui_residual_entries": ["x"],
                "full_frame_pass_entries": [], "full_frame_fail_entries": ["x"],
                "matte_mode_counts": {"three_clear_matte": 1},
                "port_scenarios_referenced": ["boot"],
                "port_scenarios_rendered_in_dir": ["boot"],
                "manifest_sha_checks": {"mismatched_entries": []},
                "sidecar_checks": {"sidecar_fnv1a64_mismatches": []},
            },
        }
        report = H.build_harness_report(originals, render, evidence, b"{}", "ev.json", H.DEFAULT_MAPPING)
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["parity"]["evidence_sha256"], sha256_hex(b"{}"))
        self.assertEqual(report["parity"]["ui_residual_count"], 1)
        self.assertEqual(report["parity"]["full_frame_fail_count"], 1)
        # missing port frame is an error
        evidence["summary"]["entries_missing_port_frame"] = 1
        evidence["summary"]["manifest_sha_checks"]["mismatched_entries"] = ["y"]
        evidence["summary"]["sidecar_checks"]["sidecar_fnv1a64_mismatches"] = ["z"]
        bad = H.build_harness_report(originals, render, evidence, b"{}", "ev.json", H.DEFAULT_MAPPING)
        self.assertFalse(bad["ok"])
        self.assertEqual(len(bad["errors"]), 3)

    def test_run_pipeline_rejects_missing_demo_and_repo_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            report, errors = H.run_pipeline(
                repo=repo, demo=repo / "missing.exe", pack_dir=Path(td),
                pages_dir=Path(td), frames_dir=Path(td) / "frames",
                originals_dir=Path(td) / "originals", log=lambda _s: None)
            self.assertTrue(errors)
            self.assertEqual(report, {})
            demo = Path(td) / "demo.exe"
            demo.write_bytes(b"fake")
            report, errors = H.run_pipeline(
                repo=repo, demo=demo, pack_dir=Path(td), pages_dir=Path(td),
                frames_dir=repo / "frames_in_repo",
                originals_dir=Path(td) / "originals", log=lambda _s: None)
            self.assertEqual(len(errors), 1)
            self.assertTrue(any("--frames-dir must be outside" in e for e in errors))

            report, errors = H.run_pipeline(
                repo=repo, demo=demo, pack_dir=Path(td), pages_dir=Path(td),
                frames_dir=Path(td) / "frames",
                originals_dir=repo / "originals", log=lambda _s: None)
            self.assertEqual(len(errors), 1)
            self.assertTrue(any("--originals-dir must be outside" in e for e in errors), errors)


class RealRepoEvidenceTests(unittest.TestCase):
    def test_verify_cli_on_real_repo(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = H.main(["verify", "--repo", str(REPO_ROOT)])
        out = buf.getvalue()
        self.assertEqual(rc, 0, out)
        self.assertIn("3 reference sets, 66 shots, 31645947 bytes", out)
        self.assertIn("mapping 66 entries (57 mapped, 9 no_port_scenario), 0 errors", out)

    def test_verify_originals_fresh_report(self) -> None:
        report, decoded, errors = H.verify_originals(REPO_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(report["schema"], H.SCHEMA_VERIFY)
        self.assertEqual(report["totals"]["shots"], 66)
        self.assertEqual(report["totals"]["total_png_bytes"], 31645947)
        self.assertEqual(report["totals"]["mapping_entries"], 66)
        self.assertEqual(report["totals"]["mapping_entries_with_port_scenario"], 57)
        self.assertEqual(report["totals"]["mapping_entries_no_port_scenario"], 9)
        self.assertEqual(report["totals"]["mapping_unmapped_shots"], 0)
        for set_name, expected in (("p49_boot_title", 13), ("p49_late_flow", 21), ("p02_golden", 32)):
            self.assertEqual(report["reference_sets"][set_name]["shot_count"], expected, set_name)
            self.assertTrue(report["reference_sets"][set_name]["exe_sha256_matches_shipping"], set_name)
        self.assertEqual(len(decoded["p49_boot_title"]), 13)
        self.assertEqual(len(decoded["p49_late_flow"]), 21)
        self.assertEqual(set(report["reference_sets"]), {"p49_boot_title", "p49_late_flow", "p02_golden"})
        self.assertTrue(report["mapping"]["sha256"])

    def test_verify_tamper_detection_in_temp_copy(self) -> None:
        # Copy only the small evidence text files needed by verify into a
        # temporary synthetic repo, then tamper one shot to prove detection.
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "repo"
            for rel in ("analysis/ui/runtime/p88_shot_mapping.json",
                        "analysis/ui/runtime/p18_flow_bindings.json",
                        "analysis/rev/captures/golden_manifest.json"):
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(REPO_ROOT / rel, dst)
            shots_src = REPO_ROOT / "analysis/rev/captures/shots"
            (root / "analysis/rev/captures/shots").mkdir(parents=True)
            for item in json.loads((REPO_ROOT / "analysis/rev/captures/golden_manifest.json")
                                   .read_text(encoding="utf-8"))["curated_screenshots"]:
                name = str(item["file"]).split("/")[-1]
                shutil.copyfile(shots_src / name, root / "analysis/rev/captures/shots" / name)
            # p49 bundles: copy manifests + shots text files (no large binaries).
            for bundle in ("boot_title", "late_flow"):
                src = REPO_ROOT / "analysis/rev/captures/p49" / bundle
                dst = root / "analysis/rev/captures/p49" / bundle
                dst.mkdir(parents=True)
                shutil.copyfile(src / "manifest.json", dst / "manifest.json")
                for shot in json.loads((src / "manifest.json").read_text(encoding="utf-8"))["shots"]:
                    for key in ("b64_file", "sha256_file"):
                        target = dst / shot[key]
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(src / shot[key], target)
            report, _decoded, errors = H.verify_originals(root)
            self.assertEqual(errors, [], "copied repo subset should verify clean")
            self.assertEqual(report["totals"]["shots"], 66)
            # Tamper one p49 b64 payload and one p02 PNG.
            p49_shot = root / "analysis/rev/captures/p49/boot_title/shots/001_01_lang_select.png.b64"
            text = p49_shot.read_text(encoding="ascii")
            p49_shot.write_text(("A" if text[0] != "A" else "B") + text[1:], encoding="ascii")
            p02_png = root / "analysis/rev/captures/shots/001_probe_01.png"
            p02_png.write_bytes(p02_png.read_bytes() + b"\x00")
            report, _decoded, errors = H.verify_originals(root)
            self.assertFalse(report["ok"])
            self.assertTrue(any("b64 sha256 mismatch" in e for e in errors), errors)
            self.assertTrue(any("p02_golden/001_probe_01: sha256 mismatch" in e for e in errors), errors)

    def test_committed_harness_report(self) -> None:
        if not REAL_REPORT.is_file():
            self.skipTest("committed harness report not present yet")
        raw = REAL_REPORT.read_text(encoding="utf-8")
        doc = json.loads(raw)
        self.assertEqual(doc["schema"], H.SCHEMA_HARNESS)
        self.assertEqual(doc["generator"], H.GENERATOR)
        self.assertTrue(doc["ok"], doc.get("errors"))
        self.assertEqual(doc["errors"], [])
        for needle in ("C:/", "C:\\", "dgps4-a", "AppData", "Temp", "Users", "/home/"):
            self.assertNotIn(needle, raw, needle)
        self.assertEqual(doc["mapping"]["path"], H.DEFAULT_MAPPING)
        self.assertEqual(doc["originals"]["schema"], H.SCHEMA_VERIFY)
        self.assertTrue(doc["originals"]["ok"])
        self.assertEqual(doc["originals"]["totals"]["shots"], 66)
        self.assertEqual(doc["originals"]["totals"]["total_png_bytes"], 31645947)
        self.assertEqual(doc["originals"]["totals"]["mapping_entries"], 66)
        self.assertEqual(doc["originals"]["mapping_validation"]["errors"], [])
        self.assertEqual(doc["render"]["scenarios_total"], 28)
        self.assertEqual(doc["render"]["frames_expected"], 84)
        self.assertEqual(doc["render"]["viewport"], [960, 540])
        self.assertEqual(doc["render"]["clears"],
                         {"default": H.CLEAR_DEFAULT, "black": H.CLEAR_BLACK, "white": H.CLEAR_WHITE})
        self.assertEqual(len(doc["render"]["scenarios"]), 28)
        parity = doc["parity"]
        self.assertEqual(parity["evidence"], H.DEFAULT_EVIDENCE)
        self.assertEqual(parity["evidence_schema"], "dgps4.p88_parity/1")
        self.assertEqual(parity["entries_total"], 66)
        self.assertEqual(parity["entries_compared"], 57)
        self.assertEqual(parity["entries_missing_port_frame"], 0)
        self.assertEqual(parity["manifest_sha_mismatches"], [])
        self.assertEqual(parity["sidecar_fnv1a64_mismatches"], [])
        self.assertEqual(parity["matte_mode_counts"],
                         {"three_clear_matte": 57, "clear_diff_region_fallback": 0})
        self.assertEqual(len(parity["port_scenarios_rendered_in_dir"]), 28)
        if REAL_EVIDENCE.is_file():
            self.assertEqual(parity["evidence_sha256"], sha256_hex(REAL_EVIDENCE.read_bytes()))
        # Fresh verify must agree with the committed originals section.
        fresh, _decoded, errors = H.verify_originals(REPO_ROOT)
        self.assertEqual(errors, [])
        for key in ("mapping", "reference_sets", "totals", "expected_shipping_exe_sha256"):
            self.assertEqual(doc["originals"][key], fresh[key], key)
        self.assertEqual(doc["originals"]["errors"], [])


if __name__ == "__main__":
    unittest.main()
