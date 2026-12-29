#!/usr/bin/env python3
"""Tests for tools/assets/build_game_bundle.py (task x12).

Synthetic tests use the tiny committed fixtures in
tests/fixtures/manifest_builder/ (all 7 asset types are covered across the
x01-x11 fragments plus an extra shader fragment). No game payloads required.

Run: python tests/assets/test_build_game_bundle.py -v
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = REPO_ROOT / "tools" / "assets" / "build_game_bundle.py"
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "manifest_builder"
FIXTURE_SOURCE = FIXTURE_DIR / "source"
FIXTURE_FRAGMENTS = FIXTURE_DIR / "fragments"

REGISTRY_PATHS = {
    "x01": "analysis/textures/texture_fragment.json",
    "x02": "analysis/audio/audio_fragment.json",
    "x03": "analysis/fonts/font_fragment.json",
    "x04": "analysis/localization/localization_fragment.json",
    "x05": "analysis/gameplay/gameplay_fragment.json",
    "x06": "analysis/gameplay/story_fragment.json",
    "x07": "analysis/ui/ui_fragment.json",
    "x08": "analysis/models/model_fragment.json",
    "x09": "analysis/flipbooks/flipbook_fragment.json",
    "x10": "analysis/video/video_fragment.json",
    "x11": "analysis/config/config_fragment.json",
}
VIDEO_720_PATH = "analysis/video/video_fragment_uniform720.json"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rel_source(path: Path) -> str:
    """Convert the fixture doc's ../source/... source into a source-root relative path."""
    text = path.as_posix()
    prefix = "../source/"
    if not text.startswith(prefix):
        raise AssertionError(f"unexpected fixture source {text}")
    return text[len(prefix):]


def _fixture_fragment(name: str, source_root: Path, producer: str) -> dict:
    doc = json.loads((FIXTURE_FRAGMENTS / name).read_text(encoding="utf-8"))
    doc["producer"] = producer
    doc["source_root"] = str(source_root)
    entries = []
    for entry in doc["entries"]:
        entry = json.loads(json.dumps(entry))
        entry.pop("deps", None)
        entry["source"] = _rel_source(Path(entry["source"]))
        entries.append(entry)
    doc["entries"] = entries
    return doc


def _data_fragment(source_root: Path, producer: str, path: str, dataset: str, source: str) -> dict:
    return {
        "schema": "dg.asset-fragment/1",
        "producer": producer,
        "source_root": str(source_root),
        "entries": [
            {
                "path": path,
                "type": "data",
                "format": "json",
                "source": source,
                "residency": "preload",
                "priority": 20,
                "meta": {"dataset": dataset, "encoding": "utf-8", "schema": "test.v1"},
            }
        ],
    }


def _registry_docs(source_root: Path) -> dict[str, dict]:
    """Tiny valid fragments for all 11 registry slots covering all asset types."""
    docs: dict[str, dict] = {}
    docs["x01"] = _fixture_fragment("textures.json", source_root, "x01-convert-textures/1.0")
    docs["x02"] = _fixture_fragment("audio.json", source_root, "x02-convert-audio/1.0")
    docs["x03"] = _fixture_fragment("fonts.json", source_root, "x03-convert-fonts/1.0")
    docs["x04"] = _fixture_fragment("localization.json", source_root, "x04-localization/1.0")
    docs["x05"] = _fixture_fragment("gameplay.json", source_root, "x05-gameplay-data/1.0")
    docs["x06"] = _data_fragment(
        source_root, "x06-story/1.0", "data/story/bundle", "story_bundle",
        "data/loc_ui_strings.json",
    )
    docs["x07"] = _data_fragment(
        source_root, "x07-ui-layouts/1.0", "data/ui/layouts", "ui_layouts",
        "data/boot_config.json",
    )
    raw_entry = {
        "path": "raw/models/probe",
        "type": "raw",
        "format": "bin",
        "source": "data/raw_probe.bin",
        "residency": "ondemand",
        "priority": 210,
        "meta": {"category": "model"},
    }
    docs["x08"] = {
        "schema": "dg.asset-fragment/1",
        "producer": "x08-convert-models/1.0",
        "source_root": str(source_root),
        "entries": [raw_entry],
    }
    flipbook_tex = {
        "path": "textures/anim/fp_test",
        "type": "texture",
        "format": "rgba8",
        "source": "textures/ui_title_bg.bin",
        "residency": "ondemand",
        "priority": 150,
        "gpu_direct": True,
        "meta": {
            "width": 16, "height": 16, "pixel_format": "rgba8",
            "srgb": True, "mip_count": 1,
        },
    }
    docs["x09"] = {
        "schema": "dg.asset-fragment/1",
        "producer": "x09-flipbooks/1.0",
        "source_root": str(source_root),
        "entries": [flipbook_tex],
    }
    docs["x10"] = _fixture_fragment("video.json", source_root, "x10-video/1.0")
    docs["x11"] = _data_fragment(
        source_root, "x11-config/1.0", "data/config/config", "config",
        "data/boot_config.json",
    )
    return docs


def _write_fragment_tree(root: Path, docs: dict[str, dict], variant_doc: dict | None = None) -> None:
    for fid, doc in docs.items():
        path = root / REGISTRY_PATHS[fid]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    if variant_doc is not None:
        path = root / VIDEO_720_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(variant_doc, indent=2) + "\n", encoding="utf-8")


def _make_tree(
    tmp: Path,
    *,
    include_variant: bool = True,
    with_shader: bool = True,
) -> tuple[Path, Path, Path]:
    """Create source copy + synthetic fragment root under tmp.

    Returns (fragment_root, source_root, extra_shader_fragment_path).
    """
    source_root = tmp / "source"
    shutil.copytree(FIXTURE_SOURCE, source_root)
    docs = _registry_docs(source_root)

    variant_doc = None
    if include_variant:
        video_720_src = source_root / "video" / "intro_synthetic_720.bin"
        video_720_src.write_bytes((source_root / "video" / "intro_synthetic.bin").read_bytes() + b"720")
        variant_doc = _fixture_fragment("video.json", source_root, "x10-video/1.0")
        entry = variant_doc["entries"][0]
        entry["source"] = "video/intro_synthetic_720.bin"
        entry["meta"]["width"] = 1280
        entry["meta"]["height"] = 720
        entry["note"] = "uniform720 variant"

    fragment_root = tmp / "fragroot"
    _write_fragment_tree(fragment_root, docs, variant_doc)

    extra = None
    if with_shader:
        extra_dir = tmp / "extra"
        extra_dir.mkdir(parents=True, exist_ok=True)
        shader_doc = json.loads((FIXTURE_FRAGMENTS / "core.json").read_text(encoding="utf-8"))
        shader_doc["source_root"] = str(source_root)
        shader_doc["entries"][0]["source"] = "shaders/gnm_fullscreen.bin"
        extra = extra_dir / "shader_fragment.json"
        extra.write_text(json.dumps(shader_doc, indent=2) + "\n", encoding="utf-8")
    return fragment_root, source_root, extra


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(REPO_ROOT),
    )


def _artifact_map(out_dir: Path, exclude: set[str] | None = None) -> dict[str, bytes]:
    exclude = exclude or set()
    result: dict[str, bytes] = {}
    for path in sorted(out_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(out_dir).as_posix()
        if rel in exclude:
            continue
        result[rel] = path.read_bytes()
    return result


class BuildGameBundleTests(unittest.TestCase):
    def test_complete_bundle_build_verify_determinism_and_index(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            root, source_root, extra = _make_tree(tmp)
            out1 = tmp / "out1"
            args = [
                "--fragment-dir", str(root),
                "--extra-fragment", str(extra),
                "--out", str(out1),
                "--build-id", "test-v1",
                "--generated-utc", "2026-01-01T00:00:00Z",
                "--no-cpp",
                "--check-determinism",
                "--json",
            ]
            proc = _run(args)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
            summary = json.loads(proc.stdout)
            self.assertTrue(summary["ok"])
            self.assertTrue(summary["complete"])
            self.assertTrue(summary["budget_compliant"])
            self.assertEqual(summary["gaps"]["missing_fragments"], [])
            self.assertEqual(summary["gaps"]["missing_payloads"], {})
            self.assertEqual(summary["verification"]["manifest_validator"], True)
            self.assertEqual(summary["verification"]["dgpack_cli_verify"], True)
            self.assertEqual(summary["verification"]["cpp_probe"], "SKIP")
            self.assertEqual(summary["verification"]["determinism"], True)
            self.assertEqual(summary["verification"]["errors"], [])

            manifest = json.loads((out1 / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], "dg.asset-manifest/1")
            self.assertEqual(manifest["build_id"], "test-v1")
            self.assertEqual(manifest["generated_utc"], "2026-01-01T00:00:00Z")
            types = {e["type"] for e in manifest["entries"]}
            self.assertEqual(types, {"texture", "audio", "font", "data", "raw", "video", "shader"})
            self.assertEqual(len(summary["packs"]), len(manifest["packs"]))

            # Packs exist and match manifest bytes/sha256.
            for pack in manifest["packs"]:
                pack_path = out1 / pack["path"]
                self.assertTrue(pack_path.is_file(), pack["path"])
                self.assertEqual(pack_path.stat().st_size, pack["bytes"])
                self.assertEqual(_sha256_file(pack_path), pack["sha256"])

            # Loose video staged under the bundle root and matches source.
            video_out = out1 / "video/intro.mp4"
            self.assertTrue(video_out.is_file())
            self.assertEqual(
                _sha256_file(video_out),
                _sha256_file(source_root / "video/intro_synthetic.bin"),
            )

            # sha256 index + SHA256SUMS cover manifest, every pack and loose video.
            index = json.loads((out1 / "sha256_index.json").read_text(encoding="utf-8"))
            indexed_paths = [f["path"] for f in index["files"]]
            self.assertIn("manifest.json", indexed_paths)
            self.assertIn("video/intro.mp4", indexed_paths)
            for pack in manifest["packs"]:
                self.assertIn(pack["path"], indexed_paths)
            self.assertEqual(indexed_paths, sorted(indexed_paths))
            for item in index["files"]:
                self.assertEqual((out1 / item["path"]).stat().st_size, item["bytes"])
                self.assertEqual(_sha256_file(out1 / item["path"]), item["sha256"])
            self.assertEqual(index["totals"]["files"], len(index["files"]))
            self.assertEqual(
                index["totals"]["bytes"],
                sum((out1 / item["path"]).stat().st_size for item in index["files"]),
            )
            sums_lines = (out1 / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
            self.assertEqual(
                sums_lines,
                [f"{item['sha256']}  {item['path']}" for item in index["files"]],
            )

            # Budget report + markdown + lock.
            budget = json.loads((out1 / "budget_report.json").read_text(encoding="utf-8"))
            self.assertTrue(budget["complete"])
            self.assertTrue(budget["totals"]["budget_compliant"])
            self.assertEqual(budget["totals"]["pack_bytes"], summary["pack_bytes"])
            self.assertEqual(budget["totals"]["loose_bytes"], summary["loose_bytes"])
            self.assertEqual(
                budget["totals"]["total_bytes"],
                budget["totals"]["pack_bytes"] + budget["totals"]["loose_bytes"],
            )
            self.assertEqual(summary["total_bytes"], budget["totals"]["total_bytes"])
            self.assertEqual(
                [p["id"] for p in budget["packs"]],
                [p["id"] for p in manifest["packs"]],
            )
            self.assertIn("# Game asset bundle budget report", (out1 / "budget_report.md").read_text(encoding="utf-8"))

            lock = json.loads((out1 / "bundle_lock.json").read_text(encoding="utf-8"))
            self.assertEqual(lock["schema"], "dg.game-bundle-lock/1")
            registry_ids = [f["id"] for f in lock["fragments"] if f["kind"] == "registry"]
            self.assertEqual(registry_ids, list(REGISTRY_PATHS))
            self.assertTrue(all(f["sha256"] for f in lock["fragments"] if f["kind"] == "registry"))
            self.assertEqual(lock["manifest"]["sha256"], _sha256_file(out1 / "manifest.json"))

            report = json.loads((out1 / "bundle_report.json").read_text(encoding="utf-8"))
            det = report["verification"]["determinism"]
            self.assertTrue(det["checked"])
            self.assertTrue(det["identical"])
            self.assertEqual(det["mismatches"], [])
            self.assertEqual(det["compared_files"], len(det["artifacts"]))
            compared = {a["path"] for a in det["artifacts"]}
            self.assertIn("manifest.json", compared)
            self.assertIn("budget_report.md", compared)
            self.assertIn("bundle_lock.json", compared)
            self.assertNotIn("bundle_report.json", compared)

            # Independent second run (separate output dir) must be byte-identical
            # for every deterministic artifact.
            out2 = tmp / "out2"
            proc2 = _run([
                "--fragment-dir", str(root),
                "--extra-fragment", str(extra),
                "--out", str(out2),
                "--build-id", "test-v1",
                "--generated-utc", "2026-01-01T00:00:00Z",
                "--no-cpp",
                "--json",
            ])
            self.assertEqual(proc2.returncode, 0, msg=proc2.stderr + proc2.stdout)
            files1 = _artifact_map(out1, {"bundle_report.json"})
            files2 = _artifact_map(out2, {"bundle_report.json"})
            self.assertEqual(sorted(files1), sorted(files2))
            for rel in files1:
                self.assertEqual(files1[rel], files2[rel], f"artifact {rel} differs between runs")

    def test_strict_missing_fragment_fails_with_listing(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            root, _source_root, _extra = _make_tree(tmp, include_variant=False, with_shader=False)
            for fid in REGISTRY_PATHS:
                if fid != "x01":
                    (root / REGISTRY_PATHS[fid]).unlink()
            out = tmp / "out"
            proc = _run(["--fragment-dir", str(root), "--out", str(out), "--no-cpp"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("missing 10 of 11 registry fragments", proc.stderr)
            self.assertIn("x02", proc.stderr)
            self.assertFalse((out / "manifest.json").exists())

    def test_allow_missing_records_gaps_and_clean_behavior(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            root, _source_root, _extra = _make_tree(tmp, include_variant=False, with_shader=False)
            for fid in REGISTRY_PATHS:
                if fid not in ("x01", "x11"):
                    (root / REGISTRY_PATHS[fid]).unlink()
            out = tmp / "out"
            args = [
                "--fragment-dir", str(root),
                "--out", str(out),
                "--allow-missing",
                "--no-cpp",
                "--json",
            ]
            proc = _run(args)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
            summary = json.loads(proc.stdout)
            self.assertFalse(summary["complete"])
            self.assertTrue(summary["ok"])
            self.assertEqual(
                summary["gaps"]["missing_fragments"],
                ["x02", "x03", "x04", "x05", "x06", "x07", "x08", "x09", "x10"],
            )
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                sorted(e["path"] for e in manifest["entries"]),
                ["data/config/config", "textures/chara/fam_albedo", "textures/ui/title_bg"],
            )
            budget = json.loads((out / "budget_report.json").read_text(encoding="utf-8"))
            self.assertFalse(budget["complete"])
            self.assertEqual(len(budget["gaps"]["missing_fragments"]), 9)
            self.assertIn("Missing fragments (9)", (out / "budget_report.md").read_text(encoding="utf-8"))
            self.assertIn("partial bundle", proc.stderr)

            # Re-running into the same non-empty directory requires --clean.
            proc_same = _run(args)
            self.assertEqual(proc_same.returncode, 1)
            self.assertIn("not empty", proc_same.stderr)
            proc_clean = _run([*args, "--clean"])
            self.assertEqual(proc_clean.returncode, 0, msg=proc_clean.stderr + proc_clean.stdout)

    def test_missing_payloads_strict_and_allow(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            root, source_root, _extra = _make_tree(tmp, include_variant=False, with_shader=False)
            (source_root / "textures" / "chara_fam_albedo.bin").unlink()
            out1 = tmp / "out1"
            proc = _run(["--fragment-dir", str(root), "--out", str(out1), "--no-cpp"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("missing payload files", proc.stderr)
            self.assertIn("x01", proc.stderr)
            self.assertIn("--allow-missing-payloads", proc.stderr)

            out2 = tmp / "out2"
            proc2 = _run([
                "--fragment-dir", str(root),
                "--out", str(out2),
                "--allow-missing-payloads",
                "--no-cpp",
                "--json",
            ])
            self.assertEqual(proc2.returncode, 0, msg=proc2.stderr + proc2.stdout)
            summary = json.loads(proc2.stdout)
            self.assertFalse(summary["complete"])
            self.assertEqual(summary["gaps"]["missing_payloads"], {"x01": 1})
            manifest = json.loads((out2 / "manifest.json").read_text(encoding="utf-8"))
            self.assertNotIn("textures/chara/fam_albedo", [e["path"] for e in manifest["entries"]])
            self.assertIn("textures/ui/title_bg", [e["path"] for e in manifest["entries"]])
            budget = json.loads((out2 / "budget_report.json").read_text(encoding="utf-8"))
            self.assertEqual(budget["gaps"]["missing_payloads"][0]["id"], "x01")
            self.assertEqual(
                budget["gaps"]["missing_payloads"][0]["skipped_paths"],
                ["textures/chara/fam_albedo"],
            )

    def test_over_budget_fails_and_allow_over_budget_reports_overage(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            root, _source_root, _extra = _make_tree(tmp, include_variant=False, with_shader=False)
            out1 = tmp / "out1"
            proc = _run([
                "--fragment-dir", str(root),
                "--out", str(out1),
                "--budget-bytes", "100",
                "--no-cpp",
            ])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("exceeds", proc.stderr)
            self.assertIn("--total-budget-bytes", proc.stderr)
            self.assertIn("--video-variant uniform720", proc.stderr)

            out2 = tmp / "out2"
            proc2 = _run([
                "--fragment-dir", str(root),
                "--out", str(out2),
                "--budget-bytes", "100",
                "--allow-over-budget",
                "--no-cpp",
                "--json",
            ])
            self.assertEqual(proc2.returncode, 0, msg=proc2.stderr + proc2.stdout)
            summary = json.loads(proc2.stdout)
            self.assertTrue(summary["ok"])
            self.assertFalse(summary["budget_compliant"])
            self.assertGreater(summary["gaps"]["budget_overage_bytes"], 0)
            self.assertEqual(
                summary["gaps"]["budget_overage_bytes"], summary["total_bytes"] - 100
            )
            report = json.loads((out2 / "bundle_report.json").read_text(encoding="utf-8"))
            self.assertFalse(report["budget_compliant"])
            self.assertIn("Over budget by", (out2 / "budget_report.md").read_text(encoding="utf-8"))
            self.assertIn("over budget", proc2.stderr.lower())

    def test_uniform720_video_variant_selection(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            root, source_root, _extra = _make_tree(tmp, include_variant=True, with_shader=False)
            # Break the action-policy source so only the uniform720 variant can build.
            action_doc = json.loads((root / REGISTRY_PATHS["x10"]).read_text(encoding="utf-8"))
            action_doc["entries"][0]["source"] = "video/missing_action.bin"
            (root / REGISTRY_PATHS["x10"]).write_text(json.dumps(action_doc, indent=2), encoding="utf-8")

            out1 = tmp / "out1"
            proc = _run(["--fragment-dir", str(root), "--out", str(out1), "--no-cpp"])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("x10", proc.stderr)

            out2 = tmp / "out2"
            proc2 = _run([
                "--fragment-dir", str(root),
                "--out", str(out2),
                "--video-variant", "uniform720",
                "--no-cpp",
                "--json",
            ])
            self.assertEqual(proc2.returncode, 0, msg=proc2.stderr + proc2.stdout)
            summary = json.loads(proc2.stdout)
            self.assertTrue(summary["complete"])
            manifest = json.loads((out2 / "manifest.json").read_text(encoding="utf-8"))
            video_entries = [e for e in manifest["entries"] if e["type"] == "video"]
            self.assertEqual(len(video_entries), 1)
            expected_sha = _sha256_file(source_root / "video" / "intro_synthetic_720.bin")
            self.assertEqual(video_entries[0]["sha256"], expected_sha)
            self.assertEqual((out2 / "video/intro.mp4").stat().st_size, 1503)

    def test_cache_root_mapping_payload_root_override_and_overlay(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            source_root = tmp / "source"
            shutil.copytree(FIXTURE_SOURCE, source_root)
            docs = _registry_docs(source_root)
            # Only x01 in an overlay root; declared source_root is a cache path.
            x01_doc = docs["x01"]
            x01_doc["source_root"] = "C:/dgps4-cache/analysis/textures/runtime"
            overlay = tmp / "overlay"
            overlay_frag = overlay / REGISTRY_PATHS["x01"]
            overlay_frag.parent.mkdir(parents=True, exist_ok=True)
            overlay_frag.write_text(json.dumps(x01_doc, indent=2), encoding="utf-8")
            # Payloads copied to <cache>/analysis/textures/runtime.
            cache = tmp / "cache"
            cache_payload = cache / "analysis" / "textures" / "runtime"
            shutil.copytree(source_root / "textures", cache_payload / "textures")
            empty_repo = tmp / "repo_no_fragments"
            empty_repo.mkdir()

            out1 = tmp / "out1"
            proc = _run([
                "--fragment-dir", str(empty_repo),
                "--fragment-overlay", str(overlay),
                "--cache-root", str(cache),
                "--out", str(out1),
                "--allow-missing",
                "--no-cpp",
                "--json",
            ])
            self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
            summary = json.loads(proc.stdout)
            self.assertEqual(
                summary["gaps"]["missing_fragments"],
                ["x02", "x03", "x04", "x05", "x06", "x07", "x08", "x09", "x10", "x11"],
            )
            manifest = json.loads((out1 / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                sorted(e["path"] for e in manifest["entries"]),
                ["textures/chara/fam_albedo", "textures/ui/title_bg"],
            )

            # Move payloads elsewhere and use --payload-root override.
            elsewhere = tmp / "elsewhere"
            elsewhere.mkdir()
            shutil.move(str(cache_payload / "textures"), str(elsewhere / "textures"))
            out2 = tmp / "out2"
            proc2 = _run([
                "--fragment-dir", str(empty_repo),
                "--fragment-overlay", str(overlay),
                "--cache-root", str(cache),
                "--payload-root", f"x01={elsewhere}",
                "--out", str(out2),
                "--allow-missing",
                "--no-cpp",
                "--json",
            ])
            self.assertEqual(proc2.returncode, 0, msg=proc2.stderr + proc2.stdout)
            summary2 = json.loads(proc2.stdout)
            self.assertTrue(summary2["ok"])
            self.assertEqual(summary2["entries"], 2)

    def test_fragment_override_unknown_id_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="dg_x12_test_") as td:
            tmp = Path(td)
            proc = _run([
                "--fragment", "x99=does_not_matter.json",
                "--out", str(tmp / "out"),
            ])
            self.assertEqual(proc.returncode, 2)
            self.assertIn("unknown fragment id", proc.stderr)


if __name__ == "__main__":
    unittest.main()
