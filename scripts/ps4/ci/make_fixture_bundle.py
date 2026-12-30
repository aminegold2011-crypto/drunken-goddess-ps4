#!/usr/bin/env python3
"""Build a tiny synthetic x12 bundle for PS4 fixture-mode packaging.

This script uses only the committed synthetic fixtures under
``tests/fixtures/manifest_builder/`` (all 7 asset types, ~10 KB total) and the
real ``tools/assets/build_game_bundle.py`` orchestrator to produce a complete
``dg.asset-manifest/1`` bundle directory with the same output layout as the
x12 reference bundle:

    <out>/manifest.json
    <out>/packs/*.dgpack
    <out>/video/*.mp4
    <out>/sha256_index.json
    <out>/SHA256SUMS
    <out>/budget_report.{json,md}
    <out>/bundle_lock.json
    <out>/bundle_report.json

It is NOT the game bundle and must not be shipped; it exists so the full PS4
PKG/GP4/fSELF packaging pipeline and its validation checks can run in CI
before the real payloads (~2.5 GiB) or the full s12 app ELF are available.

Usage:
    python scripts/ps4/ci/make_fixture_bundle.py --out build/assets/fixture-bundle --json
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "manifest_builder"
FIXTURE_SOURCE = FIXTURE_DIR / "source"
FIXTURE_FRAGMENTS = FIXTURE_DIR / "fragments"
BUNDLE_TOOL = REPO_ROOT / "tools" / "assets" / "build_game_bundle.py"

DEFAULT_BUILD_ID = "ps4-fixture-bundle-v1"
DEFAULT_GENERATED_UTC = "2026-01-01T00:00:00Z"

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


class FixtureBundleError(RuntimeError):
    pass


def _rel_source(path: Path) -> str:
    text = path.as_posix()
    prefix = "../source/"
    if not text.startswith(prefix):
        raise FixtureBundleError(f"unexpected fixture source path: {text}")
    return text[len(prefix):]


def _fixture_fragment(
    name: str, source_root: Path, producer: str, fragments_dir: Path = FIXTURE_FRAGMENTS
) -> dict:
    doc = json.loads((fragments_dir / name).read_text(encoding="utf-8"))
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


def _data_fragment(
    source_root: Path, producer: str, path: str, dataset: str, source: str
) -> dict:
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


def _registry_docs(source_root: Path, fragments_dir: Path = FIXTURE_FRAGMENTS) -> dict[str, dict]:
    """Tiny valid fragments for all 11 registry slots covering all asset types.

    Mirrors the helper in tests/assets/test_build_game_bundle.py so the
    fixture mode exercises the same bundle layout as the x12 unit tests.
    """
    docs: dict[str, dict] = {}
    docs["x01"] = _fixture_fragment("textures.json", source_root, "x01-convert-textures/1.0", fragments_dir)
    docs["x02"] = _fixture_fragment("audio.json", source_root, "x02-convert-audio/1.0", fragments_dir)
    docs["x03"] = _fixture_fragment("fonts.json", source_root, "x03-convert-fonts/1.0", fragments_dir)
    docs["x04"] = _fixture_fragment("localization.json", source_root, "x04-localization/1.0", fragments_dir)
    docs["x05"] = _fixture_fragment("gameplay.json", source_root, "x05-gameplay-data/1.0", fragments_dir)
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
            "width": 16,
            "height": 16,
            "pixel_format": "rgba8",
            "srgb": True,
            "mip_count": 1,
        },
    }
    docs["x09"] = {
        "schema": "dg.asset-fragment/1",
        "producer": "x09-flipbooks/1.0",
        "source_root": str(source_root),
        "entries": [flipbook_tex],
    }
    docs["x10"] = _fixture_fragment("video.json", source_root, "x10-video/1.0", fragments_dir)
    docs["x11"] = _data_fragment(
        source_root, "x11-config/1.0", "data/config/config", "config",
        "data/boot_config.json",
    )
    return docs


def _write_fragment_tree(root: Path, docs: dict[str, dict], variant_doc: dict | None) -> None:
    for fid, doc in docs.items():
        path = root / REGISTRY_PATHS[fid]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    if variant_doc is not None:
        path = root / VIDEO_720_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(variant_doc, indent=2) + "\n", encoding="utf-8")


def build_fixture_bundle(
    out_dir: Path,
    *,
    build_id: str = DEFAULT_BUILD_ID,
    generated_utc: str = DEFAULT_GENERATED_UTC,
    check_determinism: bool = False,
    repo_root: Path = REPO_ROOT,
) -> dict:
    """Generate the synthetic bundle under ``out_dir`` and return the x12 summary."""
    fixture_dir = repo_root / "tests" / "fixtures" / "manifest_builder"
    fixture_source = fixture_dir / "source"
    fixture_fragments = fixture_dir / "fragments"
    bundle_tool = repo_root / "tools" / "assets" / "build_game_bundle.py"
    if not fixture_source.is_dir():
        raise FixtureBundleError(f"fixture source directory missing: {fixture_source}")
    if not bundle_tool.is_file():
        raise FixtureBundleError(f"bundle orchestrator missing: {bundle_tool}")

    out_dir = out_dir.resolve()
    out_dir.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="dg_ps4_fixture_bundle_") as td:
        tmp = Path(td)
        source_root = tmp / "source"
        shutil.copytree(fixture_source, source_root)

        docs = _registry_docs(source_root, fixture_fragments)

        video_720_src = source_root / "video" / "intro_synthetic_720.bin"
        video_720_src.write_bytes(
            (source_root / "video" / "intro_synthetic.bin").read_bytes() + b"720"
        )
        variant_doc = _fixture_fragment("video.json", source_root, "x10-video/1.0", fixture_fragments)
        entry = variant_doc["entries"][0]
        entry["source"] = "video/intro_synthetic_720.bin"
        entry["meta"]["width"] = 1280
        entry["meta"]["height"] = 720
        entry["note"] = "uniform720 variant (PS4 fixture bundle)"

        fragment_root = tmp / "fragroot"
        _write_fragment_tree(fragment_root, docs, variant_doc)

        extra_dir = tmp / "extra"
        extra_dir.mkdir(parents=True, exist_ok=True)
        shader_doc = json.loads((fixture_fragments / "core.json").read_text(encoding="utf-8"))
        shader_doc["source_root"] = str(source_root)
        shader_doc["entries"][0]["source"] = "shaders/gnm_fullscreen.bin"
        extra = extra_dir / "shader_fragment.json"
        extra.write_text(json.dumps(shader_doc, indent=2) + "\n", encoding="utf-8")

        args = [
            sys.executable,
            str(bundle_tool),
            "--fragment-dir", str(fragment_root),
            "--extra-fragment", str(extra),
            "--video-variant", "uniform720",
            "--out", str(out_dir),
            "--build-id", build_id,
            "--generated-utc", generated_utc,
            "--no-cpp",
            "--clean",
            "--json",
        ]
        if check_determinism:
            args.append("--check-determinism")
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(repo_root),
        )
        if proc.returncode != 0:
            raise FixtureBundleError(
                "build_game_bundle.py failed with exit code "
                f"{proc.returncode}: {(proc.stderr or proc.stdout).strip()}"
            )
        try:
            summary = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise FixtureBundleError(
                f"build_game_bundle.py did not emit JSON summary: {exc}: {proc.stdout[:400]!r}"
            ) from exc
        if not summary.get("ok") or not summary.get("complete"):
            raise FixtureBundleError(
                f"fixture bundle incomplete: {json.dumps(summary)[:600]}"
            )
        return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="output fixture bundle directory")
    parser.add_argument("--build-id", default=DEFAULT_BUILD_ID, help="manifest build_id")
    parser.add_argument(
        "--generated-utc", default=DEFAULT_GENERATED_UTC,
        help="deterministic manifest generated_utc",
    )
    parser.add_argument(
        "--check-determinism", action="store_true",
        help="run build_game_bundle.py --check-determinism (slower)",
    )
    parser.add_argument("--json", action="store_true", help="print the x12 summary JSON")
    args = parser.parse_args(argv)
    out_dir = Path(args.out).expanduser().resolve()
    try:
        summary = build_fixture_bundle(
            out_dir,
            build_id=args.build_id,
            generated_utc=args.generated_utc,
            check_determinism=args.check_determinism,
        )
    except FixtureBundleError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
        print(
            f"wrote fixture bundle {out_dir} "
            f"(packs={len(manifest.get('packs', []))}, entries={len(manifest.get('entries', []))})"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
