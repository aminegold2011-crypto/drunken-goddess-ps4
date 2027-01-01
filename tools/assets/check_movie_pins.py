#!/usr/bin/env python3
"""Deterministic repo-wide pin checker for the canonical movie/bundle metadata (task fix09).

Run from the repository root (or pass ``--repo-root``):

    python tools/assets/check_movie_pins.py
    python tools/assets/check_movie_pins.py --json

The checker is pure Python standard library, offline and deterministic (no
timestamps, no network, no payload cache needed).  It verifies:

1. Canonical prepared-movie manifest ``analysis/video/prepared_movies_manifest.json``:
   byte size/SHA-256 (pretty 2-space CRLF, pinned via ``.gitattributes -text``),
   ``uniform720`` policy, 85 transcodes, ``summary.escalated == 0``, per-output
   1280x720 High@L4.0 faststart/no-``ctts`` rules, byte totals, the recomputed
   ``pack_digest_sha256``, and the three opening logos.
2. Both committed video fragments (``video_fragment.json`` and
   ``video_fragment_uniform720.json``): byte-identical, 58,168 B /
   ``b6801f6b...``, 85 entries whose paths, hashes, raw sizes and ``videoMeta``
   equal the manifest outputs; single canonical ``/app0/movies`` layout note.
3. ``analysis/bundle/`` metadata: ``manifest.json`` (entries/loose/packs, video
   entries equal the manifest/fragment), ``bundle_lock.json`` (all 11 fragment
   records match the actual committed fragment files, lock manifest /
   sha256 index / SHA256SUMS pins, totals), ``budget_report.json`` (fragment
   records, totals, loose list, packs), ``budget_report.md`` (fragment table,
   totals), ``bundle_report.json`` (fragment records, artifacts and determinism
   artifacts, verification flags) and ``README.md`` (hash table).
4. ``scripts/ps4/package_full.py`` literal reference hashes/counts.
5. ``analysis/release_gaps.json`` artifacts, bundle snapshot arithmetic and
   video-variant fields, plus ``docs/RELEASE_GAPS.md`` artifact rows.
6. Documentation pins in ``docs/ps4/bundle_build.md``,
   ``docs/architecture/video_runtime.md``, ``docs/ps4/movie_preparation.md``,
   ``docs/ps4/asset_pipeline.md``.
7. Stale pre-fix09 tokens (old manifest/fragment/lock hashes and sizes, old
   action-variant byte projections) in the active metadata/doc files.

Exit status is 0 when every check passes and 1 otherwise.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

TOOL_NAME = "check_movie_pins"
TOOL_VERSION = "1.0"

MANIFEST_REL = "analysis/video/prepared_movies_manifest.json"
FRAGMENT_REL = "analysis/video/video_fragment.json"
FRAGMENT_ALT_REL = "analysis/video/video_fragment_uniform720.json"
SOURCE_MANIFEST_REL = "analysis/video/extracted_manifest.json"
BUNDLE_DIR = "analysis/bundle"
RELEASE_GAPS_REL = "analysis/release_gaps.json"
RELEASE_GAPS_DOC_REL = "docs/RELEASE_GAPS.md"
PACKAGE_FULL_REL = "scripts/ps4/package_full.py"

CANONICAL_MANIFEST_BYTES = 292017
CANONICAL_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
CANONICAL_FRAGMENT_BYTES = 58168
CANONICAL_FRAGMENT_SHA256 = "b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e"
CANONICAL_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
CANONICAL_SOURCE_MANIFEST_SHA256 = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
CANONICAL_CONFIG_FRAGMENT_BYTES = 2993
CANONICAL_CONFIG_FRAGMENT_SHA256 = "af8d1689d59af8ef4a7c9d955f0c138863e3d45219ae0236aa2e9bc1cb59ab3c"
CANONICAL_MANIFEST_ENTRY_BYTES = 1111625
CANONICAL_MANIFEST_ENTRY_SHA256 = "2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8"
CANONICAL_SHA256_INDEX_BYTES = 15061
CANONICAL_SHA256_INDEX_SHA256 = "7a8e888e32fcfda8e15de4906a3c4cee6f203943efa65d64083d2d8cb1f64d8a"
CANONICAL_SHA256SUMS_BYTES = 8165
CANONICAL_SHA256SUMS_SHA256 = "25e61b00f802a3c49f21b3b5e66f3f05cde853cdaff8b311952ac5df61a5271e"

CANONICAL_INPUT_BYTES = 484012981
CANONICAL_OUTPUT_BYTES = 118386369
CANONICAL_OUTPUT_RATIO = 0.244593
BUDGET_BYTES = 2684354560
TOTAL_PAYLOAD_BYTES = 2543275823
HEADROOM_BYTES = 141078737
PACK_BYTES = 2424889454
LOOSE_BYTES = 118386369
PACK_COUNT = 10
ENTRY_COUNT = 2633
PACKED_ENTRY_COUNT = 2548
LOOSE_ENTRY_COUNT = 85
MAX_PACK_BYTES_OBSERVED = 1064824576
MAX_PACK_BYTES = 2147483648

# Canonical opening (logo) outputs, indices 68-70.  They are 24 fps, 973 frames,
# 40.541667 s, audible AAC, and byte-pinned because x264 output can vary with
# CPU/SIMD implementation on other hosts.
CANONICAL_LOGOS = {
    68: {
        "filename": "T_PRERENDER_OP_EN.mp4",
        "bytes": 20567661,
        "sha256": "6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05",
    },
    69: {
        "filename": "T_PRERENDER_OP_JP.mp4",
        "bytes": 20693764,
        "sha256": "a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974",
    },
    70: {
        "filename": "T_PRERENDER_OP_SC.mp4",
        "bytes": 20171956,
        "sha256": "bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a",
    },
}
LOGOS_FRAMES = 973
LOGOS_DURATION = 40.541667
LOGOS_AUDIO_BIT_RATE = 126537

# analysis/bundle metadata artifacts whose bytes/SHA-256 are recorded in the
# bundle README/docs/reports and in package_full.REFERENCE_SHA256.
BUNDLE_METADATA = (
    "manifest.json",
    "sha256_index.json",
    "SHA256SUMS",
    "budget_report.json",
    "budget_report.md",
    "bundle_lock.json",
    "bundle_report.json",
)
PACKAGE_FULL_REFERENCE_FILES = (
    "manifest.json",
    "bundle_lock.json",
    "sha256_index.json",
    "SHA256SUMS",
)

# Files that must not carry pre-fix09 pins.  Historical task reports under
# reports/ are intentionally excluded (other agents' reports are not edited).
ACTIVE_FILES = (
    "analysis/bundle/README.md",
    "analysis/bundle/budget_report.json",
    "analysis/bundle/budget_report.md",
    "analysis/bundle/bundle_lock.json",
    "analysis/bundle/bundle_report.json",
    "analysis/release_gaps.json",
    "docs/RELEASE_GAPS.md",
    "docs/architecture/video_runtime.md",
    "docs/ps4/asset_pipeline.md",
    "docs/ps4/bundle_build.md",
    "scripts/ps4/package_full.py",
    "analysis/video/video_fragment.json",
    "analysis/video/video_fragment_uniform720.json",
)

# docs/ps4/movie_preparation.md deliberately preserves the pre-fix09
# action-policy run transcript (labelled as superseded historical output), so
# the negative stale-token scan skips it; its *current* claims (canonical
# manifest/fragment hashes, sizes, uniform720 policy, single layout) are
# checked positively in check_docs().
HISTORICAL_DOC_FILES = (
    "docs/ps4/movie_preparation.md",
)
STALE_SCAN_FILES = tuple(rel for rel in ACTIVE_FILES if rel not in HISTORICAL_DOC_FILES)

# (token, reason).  Pure numeric/comma tokens are matched with hex-digit
# lookarounds so a substring inside a SHA-256 digest does not false-positive.
STALE_TOKENS: tuple[tuple[str, str], ...] = (
    ("1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab", "old compact action-policy manifest SHA-256"),
    ("0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d", "old action-policy pack digest"),
    ("165,744", "old compact manifest size"),
    ("165744", "old compact manifest size"),
    ("7feb5f9410ec2d4902cef6bd00dc90c6f490ec56715912bfe8fc6ad6540f3f32", "stale x10 60,170 B fragment SHA-256"),
    ("60,170", "stale x10 lock fragment size"),
    ("60170", "stale x10 lock fragment size"),
    ("326d39c7ac0981c70796d58eaac8172d4ac6044018c3a246dbee39a222308972", "old LF x10 fragment SHA-256"),
    ("58,122", "old LF x10 fragment size"),
    ("58122", "old LF x10 fragment size"),
    ("5ffc4d594c910d855f9014a678ecad405349762e5778ad4d2dedfa93facdb92b", "old temp uniform720 manifest SHA-256"),
    ("180,483", "old temp uniform720 manifest size"),
    ("180483", "old temp uniform720 manifest size"),
    ("2c5655b46757bd0107a22dcd3c867b297e04267b0f2242be2577687bc7ca1772", "old action fragment SHA-256"),
    ("57,973", "old action fragment size"),
    ("57973", "old action fragment size"),
    ("cf1c14a5", "old uniform720 fragment SHA-256 prefix"),
    ("58,031", "old uniform720 fragment size"),
    ("58031", "old uniform720 fragment size"),
    ("b1655f489a84e6f487a9ac3ec8bd10e785208531e45eeff5046c1542a435d60b", "stale x11 config fragment SHA-256"),
    ("376766973", "old action variant raw video bytes"),
    ("376,766,973", "old action variant raw video bytes"),
    ("2,801,656,427", "old action variant projected bundle bytes"),
    ("2801656427", "old action variant projected bundle bytes"),
    ("117,301,867", "old action variant over-budget bytes"),
    ("117301867", "old action variant over-budget bytes"),
    ("21a572d85ce42754ca03328aee855e018250392806a11a723e7b18469e4a64a5", "stale bundle_lock.json SHA-256"),
    ("b520d69ac1b4f4e622a8611daf8829f16a5b446d0407f7e60cc3a0fb17ef5701", "stale budget_report.json SHA-256"),
    ("1d54afa8cd36f13a70783ec2f3b2e612288c587d2279a54f110a5d321525e2f0", "stale budget_report.md SHA-256"),
    ("079315377c7abcca139fb5e1a7700f047e9185d3baa7badc65d25bba9be1ca71", "stale bundle_report.json SHA-256"),
    ("compact single-line JSON", "old manifest encoding description"),
)

_NUMERIC_STALE_RE = re.compile(r"^[0-9,]+$")
_ACTIVE_TEXTS: dict[str, str] = {}


class Checker:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.errors: list[str] = []
        self.checks = 0

    def check(self, condition: bool, message: str) -> bool:
        self.checks += 1
        if not condition:
            self.errors.append(message)
            return False
        return True

    def fail(self, message: str) -> None:
        self.checks += 1
        self.errors.append(message)

    def path(self, rel: str) -> Path:
        return self.root / rel

    def raw(self, rel: str) -> bytes | None:
        p = self.path(rel)
        if not p.is_file():
            self.fail(f"{rel}: missing file")
            return None
        return p.read_bytes()

    def text(self, rel: str) -> str | None:
        cached = _ACTIVE_TEXTS.get(rel) if rel in ACTIVE_FILES else None
        if cached is not None:
            return cached
        raw = self.raw(rel)
        if raw is None:
            return None
        try:
            s = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            self.fail(f"{rel}: not UTF-8 ({exc})")
            return None
        if rel in ACTIVE_FILES:
            _ACTIVE_TEXTS[rel] = s
        return s

    def json_doc(self, rel: str) -> dict[str, Any] | None:
        raw = self.raw(rel)
        if raw is None:
            return None
        try:
            doc = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self.fail(f"{rel}: invalid JSON ({exc})")
            return None
        if not isinstance(doc, dict):
            self.fail(f"{rel}: top-level JSON value is not an object")
            return None
        return doc

    def actual_pin(self, rel: str) -> tuple[int, str] | None:
        raw = self.raw(rel)
        if raw is None:
            return None
        return len(raw), hashlib.sha256(raw).hexdigest()


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fps_value(value: Any) -> float:
    """Parse a manifest fps value ("24/1") or fragment fps number (24.0)."""
    if isinstance(value, str) and "/" in value:
        num, den = value.split("/", 1)
        return float(num) / float(den)
    return float(value)


def _check_pin(c: Checker, rel: str, expected_bytes: int, expected_sha: str, label: str) -> None:
    raw = c.raw(rel)
    if raw is None:
        return
    c.check(len(raw) == expected_bytes, f"{label}: {rel}: bytes {len(raw)} != {expected_bytes}")
    c.check(
        _sha256_hex(raw) == expected_sha,
        f"{label}: {rel}: sha256 {_sha256_hex(raw)} != {expected_sha}",
    )


def check_canonical_manifest(c: Checker) -> dict[str, Any] | None:
    _check_pin(c, MANIFEST_REL, CANONICAL_MANIFEST_BYTES, CANONICAL_MANIFEST_SHA256, "canonical manifest")
    raw = c.raw(MANIFEST_REL)
    if raw is not None:
        c.check(b"\r\n" in raw, "canonical manifest: expected CRLF line endings (pretty 2-space JSON)")
        c.check(
            raw.count(b"\r\n") == raw.count(b"\n"),
            "canonical manifest: mixed line endings (bare LF found)",
        )
        c.check(raw.endswith(b"\r\n"), "canonical manifest: missing trailing CRLF")
    doc = c.json_doc(MANIFEST_REL)
    if doc is None:
        return None

    c.check(doc.get("schema") == "dgps4.prepared-movies.v1", "canonical manifest: schema != dgps4.prepared-movies.v1")
    c.check(doc.get("policy") == "uniform720", "canonical manifest: policy != uniform720")
    c.check(doc.get("task") == "e10", "canonical manifest: task != e10")

    source = doc.get("source_manifest") or {}
    c.check(
        source.get("sha256") == CANONICAL_SOURCE_MANIFEST_SHA256,
        "canonical manifest: source_manifest.sha256 does not match e04 manifest pin",
    )
    c.check(source.get("videos") == 85, "canonical manifest: source_manifest.videos != 85")
    c.check(source.get("path") == SOURCE_MANIFEST_REL, "canonical manifest: source_manifest.path != " + SOURCE_MANIFEST_REL)
    if c.path(SOURCE_MANIFEST_REL).is_file():
        c.check(
            _sha256_hex(c.path(SOURCE_MANIFEST_REL).read_bytes()) == CANONICAL_SOURCE_MANIFEST_SHA256,
            f"{SOURCE_MANIFEST_REL}: sha256 does not match canonical manifest source_manifest.sha256",
        )
    else:
        c.fail(f"{SOURCE_MANIFEST_REL}: missing e04 extracted manifest")

    tools = doc.get("tools") or {}
    c.check(tools.get("x264_threads") == 1, "canonical manifest: tools.x264_threads != 1")
    c.check(
        tools.get("ffmpeg_sha256") == "ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07",
        "canonical manifest: tools.ffmpeg_sha256 != pinned gyan.dev 9.1 build",
    )
    c.check(
        tools.get("ffprobe_sha256") == "df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08",
        "canonical manifest: tools.ffprobe_sha256 != pinned gyan.dev 9.1 build",
    )

    recipe = doc.get("recipe") or {}
    c.check("uniform720_escalated_contract" in recipe, "canonical manifest: recipe.uniform720_escalated_contract missing")

    output = doc.get("output") or {}
    c.check(output.get("out_dir") == "C:/dgps4-cache/analysis/video_prepared_720", "canonical manifest: output.out_dir unexpected")
    c.check(output.get("movies_subdir") == "movies", "canonical manifest: output.movies_subdir != movies")
    c.check(output.get("app0_prefix") == "/app0/movies", "canonical manifest: output.app0_prefix != /app0/movies")
    c.check(output.get("payload_committed") is False, "canonical manifest: output.payload_committed must be false")

    summary = doc.get("summary") or {}
    c.check(summary.get("inputs") == 85, "canonical manifest: summary.inputs != 85")
    c.check(summary.get("outputs") == 85, "canonical manifest: summary.outputs != 85")
    c.check(summary.get("passed") == 85, "canonical manifest: summary.passed != 85")
    c.check(summary.get("failed") == 0, "canonical manifest: summary.failed != 0")
    c.check(summary.get("actions") == {"transcode": 85}, "canonical manifest: summary.actions != {transcode: 85}")
    c.check(summary.get("escalated") == 0, "canonical manifest: summary.escalated != 0")
    c.check(summary.get("input_audio_tracks") == 84, "canonical manifest: summary.input_audio_tracks != 84")
    c.check(summary.get("input_bytes") == CANONICAL_INPUT_BYTES, f"canonical manifest: summary.input_bytes != {CANONICAL_INPUT_BYTES}")
    c.check(summary.get("output_bytes") == CANONICAL_OUTPUT_BYTES, f"canonical manifest: summary.output_bytes != {CANONICAL_OUTPUT_BYTES}")
    c.check(summary.get("output_ratio") == CANONICAL_OUTPUT_RATIO, f"canonical manifest: summary.output_ratio != {CANONICAL_OUTPUT_RATIO}")
    c.check(
        summary.get("output_resolutions") == {"1280x720": 85},
        "canonical manifest: summary.output_resolutions != {1280x720: 85}",
    )
    c.check(
        summary.get("output_video_profiles") == {"High@L4.0": 85},
        "canonical manifest: summary.output_video_profiles != {High@L4.0: 85}",
    )
    expected_checks = {
        "probe_ok": 85,
        "faststart_ok": 85,
        "decode_ok": 85,
        "frames_ok": 85,
        "fps_ok": 85,
        "duration_ok": 85,
        "audio_ok": 85,
        "no_ctts_ok": 85,
    }
    c.check(summary.get("checks") == expected_checks, "canonical manifest: summary.checks != all-85 pass counts")
    c.check(
        summary.get("pack_digest_sha256") == CANONICAL_PACK_DIGEST,
        f"canonical manifest: summary.pack_digest_sha256 != {CANONICAL_PACK_DIGEST}",
    )
    c.check(
        isinstance(summary.get("wall_seconds"), (int, float)) and not isinstance(summary.get("wall_seconds"), bool) and summary["wall_seconds"] > 0,
        "canonical manifest: summary.wall_seconds must be a positive number",
    )

    videos = doc.get("videos")
    if not c.check(isinstance(videos, list) and len(videos) == 85, "canonical manifest: videos must have 85 entries"):
        return doc
    assert isinstance(videos, list)

    categories = {"Event": 0, "Fam": 0, "Logo": 0, "Player": 0}
    digest_lines: list[str] = []
    total_in = 0
    total_out = 0
    audio_count = 0
    for idx, video in enumerate(videos):
        vid = f"canonical manifest videos[{idx}]"
        if not c.check(isinstance(video, dict), f"{vid}: not an object"):
            continue
        c.check(video.get("index") == idx, f"{vid}: index != {idx}")
        c.check(video.get("ok") is True, f"{vid}: ok is not true")
        c.check(video.get("errors") == [], f"{vid}: errors must be empty")
        c.check(video.get("category") in categories, f"{vid}: unexpected category {video.get('category')!r}")
        if video.get("category") in categories:
            categories[video["category"]] += 1
        c.check(video.get("output_relpath") == f"movies/movie_{idx:02d}.mp4", f"{vid}: output_relpath mismatch")
        c.check(video.get("app0_path") == f"/app0/movies/movie_{idx:02d}.mp4", f"{vid}: app0_path mismatch")
        c.check(video.get("action") == "transcode", f"{vid}: action != transcode")
        inp = video.get("input") or {}
        out = video.get("output") or {}
        ver = video.get("verify") or {}
        c.check(_is_int(out.get("bytes")) and out["bytes"] > 0, f"{vid}: output.bytes invalid")
        c.check(_is_int(inp.get("bytes")) and inp["bytes"] > 0, f"{vid}: input.bytes invalid")
        if _is_int(out.get("bytes")):
            total_out += out["bytes"]
        if _is_int(inp.get("bytes")):
            total_in += inp["bytes"]
        for key, expected in (
            ("width", 1280),
            ("height", 720),
            ("video_codec", "h264"),
            ("profile", "High"),
            ("level", 40),
            ("pix_fmt", "yuv420p"),
            ("faststart", True),
            ("has_ctts", False),
        ):
            c.check(out.get(key) == expected, f"{vid}: output.{key} != {expected!r}")
        c.check(
            out.get("top_level_boxes") == ["ftyp", "moov", "free", "mdat"],
            f"{vid}: output.top_level_boxes unexpected",
        )
        for key in ("probe", "decode", "faststart", "no_ctts", "frames", "fps", "duration", "audio"):
            c.check(ver.get(key) is True, f"{vid}: verify.{key} is not true")
        c.check(ver.get("errors") == [], f"{vid}: verify.errors must be empty")
        c.check(ver.get("decode_errors") == [], f"{vid}: verify.decode_errors must be empty")
        c.check(
            isinstance(ver.get("duration_delta_ms"), (int, float)) and abs(ver["duration_delta_ms"]) <= 0.5,
            f"{vid}: verify.duration_delta_ms too large",
        )
        has_audio = bool(out.get("has_audio"))
        if has_audio:
            audio_count += 1
        c.check(has_audio == (idx != 51), f"{vid}: output.has_audio unexpected")
        if has_audio:
            c.check(out.get("audio_codec") == "aac", f"{vid}: output.audio_codec != aac")
            c.check(out.get("audio_profile") == "LC", f"{vid}: output.audio_profile != LC")
            c.check(out.get("audio_sample_rate") == 48000, f"{vid}: output.audio_sample_rate != 48000")
            c.check(out.get("audio_channels") == 2, f"{vid}: output.audio_channels != 2")
        digest_lines.append(
            f"{idx}\t{video.get('action')}\t{inp.get('sha256')}\t{out.get('sha256')}\t{out.get('bytes')}\n"
        )

    c.check(
        categories == {"Event": 14, "Fam": 54, "Logo": 3, "Player": 14},
        f"canonical manifest: category counts unexpected {categories}",
    )
    c.check(audio_count == 84, f"canonical manifest: output audio tracks {audio_count} != 84")
    c.check(total_in == CANONICAL_INPUT_BYTES, f"canonical manifest: sum input bytes {total_in} != {CANONICAL_INPUT_BYTES}")
    c.check(total_out == CANONICAL_OUTPUT_BYTES, f"canonical manifest: sum output bytes {total_out} != {CANONICAL_OUTPUT_BYTES}")
    recomputed_digest = _sha256_hex("".join(digest_lines).encode("ascii"))
    c.check(
        recomputed_digest == CANONICAL_PACK_DIGEST,
        f"canonical manifest: recomputed pack digest {recomputed_digest} != {CANONICAL_PACK_DIGEST}",
    )
    c.check(
        recomputed_digest == summary.get("pack_digest_sha256"),
        "canonical manifest: recomputed pack digest != summary.pack_digest_sha256",
    )

    # Index 0 (1320x600 letterboxed), 51 (video only), and the input envelope.
    if len(videos) == 85:
        v0, v51 = videos[0], videos[51]
        c.check(
            (v0["input"].get("width"), v0["input"].get("height")) == (1320, 600),
            "canonical manifest: index 0 input resolution != 1320x600",
        )
        c.check(
            (v0["input"].get("profile"), v0["input"].get("level")) == ("Main", 31),
            "canonical manifest: index 0 input profile/level != Main@3.1",
        )
        input_res: dict[tuple[Any, Any], int] = {}
        input_prof: dict[tuple[Any, Any], int] = {}
        for video in videos:
            inp = video["input"]
            key = (inp.get("width"), inp.get("height"))
            input_res[key] = input_res.get(key, 0) + 1
            pkey = (inp.get("profile"), inp.get("level"))
            input_prof[pkey] = input_prof.get(pkey, 0) + 1
        c.check(
            input_res == {(1320, 600): 1, (2560, 1440): 66, (1920, 1080): 18},
            f"canonical manifest: input resolution counts unexpected {input_res}",
        )
        c.check(
            input_prof == {("Main", 31): 1, ("Main", 50): 66, ("High", 42): 17, ("Main", 42): 1},
            f"canonical manifest: input profile/level counts unexpected {input_prof}",
        )
        c.check(
            v51["filename"] == "T_FAM_RULE_CUTIN.mp4",
            "canonical manifest: index 51 filename != T_FAM_RULE_CUTIN.mp4",
        )
        c.check(
            v51["input"].get("profile") == "Main" and v51["input"].get("level") == 42,
            "canonical manifest: index 51 input profile/level != Main@4.2",
        )
        c.check(v51["output"].get("has_audio") is False, "canonical manifest: index 51 must have no audio")

        fps_counts: dict[float, int] = {}
        for video in videos:
            fps = _fps_value(video["output"].get("fps", 0))
            fps_counts[fps] = fps_counts.get(fps, 0) + 1
        c.check(fps_counts == {24.0: 75, 30.0: 10}, f"canonical manifest: output fps counts unexpected {fps_counts}")

        for idx, expected in CANONICAL_LOGOS.items():
            v = videos[idx]
            out = v["output"]
            c.check(v["filename"] == expected["filename"], f"canonical manifest: logo {idx} filename mismatch")
            c.check(out.get("bytes") == expected["bytes"], f"canonical manifest: logo {idx} output bytes != {expected['bytes']}")
            c.check(out.get("sha256") == expected["sha256"], f"canonical manifest: logo {idx} output sha256 mismatch")
            c.check(out.get("nb_frames") == LOGOS_FRAMES, f"canonical manifest: logo {idx} nb_frames != {LOGOS_FRAMES}")
            c.check(
                isinstance(out.get("duration"), (int, float)) and abs(out["duration"] - LOGOS_DURATION) < 1e-6,
                f"canonical manifest: logo {idx} duration != {LOGOS_DURATION}",
            )
            c.check(
                out.get("audio_bit_rate") == LOGOS_AUDIO_BIT_RATE,
                f"canonical manifest: logo {idx} audio_bit_rate != {LOGOS_AUDIO_BIT_RATE}",
            )
            c.check(v.get("e04_action") == "copy", f"canonical manifest: logo {idx} e04_action != copy")
    return doc


def check_fragments(c: Checker, manifest: dict[str, Any] | None) -> list[dict[str, Any]]:
    raw_a = c.raw(FRAGMENT_REL)
    raw_b = c.raw(FRAGMENT_ALT_REL)
    if raw_a is not None:
        c.check(len(raw_a) == CANONICAL_FRAGMENT_BYTES, f"{FRAGMENT_REL}: bytes {len(raw_a)} != {CANONICAL_FRAGMENT_BYTES}")
        c.check(_sha256_hex(raw_a) == CANONICAL_FRAGMENT_SHA256, f"{FRAGMENT_REL}: sha256 mismatch")
    if raw_b is not None:
        c.check(len(raw_b) == CANONICAL_FRAGMENT_BYTES, f"{FRAGMENT_ALT_REL}: bytes {len(raw_b)} != {CANONICAL_FRAGMENT_BYTES}")
        c.check(_sha256_hex(raw_b) == CANONICAL_FRAGMENT_SHA256, f"{FRAGMENT_ALT_REL}: sha256 mismatch")
    if raw_a is not None and raw_b is not None:
        c.check(raw_a == raw_b, f"{FRAGMENT_REL} and {FRAGMENT_ALT_REL} are no longer byte-identical")
    if raw_b is not None:
        c.check(
            _sha256_hex(raw_b) == CANONICAL_FRAGMENT_SHA256,
            f"{FRAGMENT_ALT_REL}: sha256 {_sha256_hex(raw_b)} != {CANONICAL_FRAGMENT_SHA256}",
        )

    doc = c.json_doc(FRAGMENT_ALT_REL)
    if doc is None:
        return []
    c.check(doc.get("schema") == "dg.asset-fragment/1", "video fragment: schema != dg.asset-fragment/1")
    c.check(doc.get("producer") == "x10-video/1.0", "video fragment: producer != x10-video/1.0")
    c.check(
        doc.get("source_root") == "C:/dgps4-cache/analysis/video_prepared_720",
        "video fragment: source_root unexpected",
    )
    notes = doc.get("notes") or ""
    if c.check(isinstance(notes, str) and len(notes) > 0, "video fragment: notes missing"):
        c.check("/app0/movies/movie_XX.mp4" in notes, "video fragment: notes missing canonical /app0/movies mapping")
        c.check("no /app0/assets/video duplicate" in notes, "video fragment: notes must state the single canonical movie layout")
        c.check("uniform720" in notes, "video fragment: notes must describe the uniform720 policy")

    entries = doc.get("entries")
    if not c.check(isinstance(entries, list) and len(entries) == 85, "video fragment: entries must have 85 items"):
        return []
    assert isinstance(entries, list)

    videos = manifest.get("videos") if isinstance(manifest, dict) else None
    if not isinstance(videos, list) or len(videos) != 85:
        videos = None
    if videos is None:
        c.fail("video fragment: canonical manifest videos unavailable for cross-check")
    for i, entry in enumerate(entries):
        eid = f"video fragment entries[{i}]"
        if not c.check(isinstance(entry, dict), f"{eid}: not an object"):
            continue
        c.check(entry.get("path") == f"video/movie_{i:02d}.mp4", f"{eid}: path != video/movie_{i:02d}.mp4")
        c.check(entry.get("type") == "video", f"{eid}: type != video")
        c.check(entry.get("format") == "mp4", f"{eid}: format != mp4")
        c.check(entry.get("storage") == "loose", f"{eid}: storage != loose")
        c.check(entry.get("residency") == "ondemand", f"{eid}: residency != ondemand")
        c.check(entry.get("priority") == 128, f"{eid}: priority != 128")
        c.check(entry.get("align") == 4096, f"{eid}: align != 4096")
        c.check(entry.get("codec") == "none", f"{eid}: codec != none")
        c.check(entry.get("source") == f"movies/movie_{i:02d}.mp4", f"{eid}: source != movies/movie_{i:02d}.mp4")
        meta = entry.get("meta") or {}
        c.check(meta.get("container") == "mp4", f"{eid}: meta.container != mp4")
        c.check(meta.get("video_codec") == "h264", f"{eid}: meta.video_codec != h264")
        c.check(meta.get("width") == 1280 and meta.get("height") == 720, f"{eid}: meta resolution != 1280x720")
        if videos is not None:
            out = videos[i].get("output") or {}
            c.check(entry.get("sha256") == out.get("sha256"), f"{eid}: sha256 != manifest output.sha256")
            c.check(entry.get("raw_size") == out.get("bytes"), f"{eid}: raw_size != manifest output.bytes")
            expected_ms = max(1, round(float(out.get("duration", 0)) * 1000))
            c.check(meta.get("duration_ms") == expected_ms, f"{eid}: meta.duration_ms != {expected_ms}")
            c.check(abs(_fps_value(meta.get("fps", 0)) - _fps_value(out.get("fps", 0))) < 1e-6, f"{eid}: meta.fps != manifest output.fps")
            c.check(bool(meta.get("has_audio")) == bool(out.get("has_audio")), f"{eid}: meta.has_audio mismatch")
            if out.get("has_audio"):
                c.check(meta.get("audio_codec") == "aac", f"{eid}: meta.audio_codec != aac")
            else:
                c.check("audio_codec" not in meta, f"{eid}: audio_codec must be omitted when has_audio is false")
        c.check(
            isinstance(entry.get("note"), str) and f"index {i:02d}" in entry["note"] and "action=transcode" in entry["note"],
            f"{eid}: note must record index and action=transcode",
        )
    return entries


def _check_bundle_manifest(c: Checker, manifest: dict[str, Any] | None, frag_entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    rel = f"{BUNDLE_DIR}/manifest.json"
    _check_pin(c, rel, CANONICAL_MANIFEST_ENTRY_BYTES, CANONICAL_MANIFEST_ENTRY_SHA256, "bundle manifest")
    doc = c.json_doc(rel)
    if doc is None:
        return None
    c.check(doc.get("schema") == "dg.asset-manifest/1", "bundle manifest: schema != dg.asset-manifest/1")
    c.check(doc.get("build_id") == "game-bundle-v1", "bundle manifest: build_id != game-bundle-v1")
    packs = doc.get("packs") or []
    entries = doc.get("entries") or []
    c.check(isinstance(packs, list) and len(packs) == PACK_COUNT, f"bundle manifest: packs count != {PACK_COUNT}")
    c.check(isinstance(entries, list) and len(entries) == ENTRY_COUNT, f"bundle manifest: entries count != {ENTRY_COUNT}")
    if isinstance(entries, list):
        loose = [e for e in entries if isinstance(e, dict) and e.get("storage") == "loose"]
        packed = [e for e in entries if isinstance(e, dict) and e.get("storage") == "pack"]
        c.check(len(loose) == LOOSE_ENTRY_COUNT, f"bundle manifest: loose entries {len(loose)} != {LOOSE_ENTRY_COUNT}")
        c.check(len(packed) == PACKED_ENTRY_COUNT, f"bundle manifest: packed entries {len(packed)} != {PACKED_ENTRY_COUNT}")
        videos = [e for e in entries if isinstance(e, dict) and str(e.get("path", "")).startswith("video/")]
        c.check(len(videos) == 85, f"bundle manifest: video entries {len(videos)} != 85")
        if len(videos) == 85:
            total = 0
            audio = 0
            for i, entry in enumerate(videos):
                c.check(entry.get("path") == f"video/movie_{i:02d}.mp4", f"bundle manifest videos[{i}]: path mismatch")
                c.check(entry.get("type") == "video" and entry.get("format") == "mp4", f"bundle manifest videos[{i}]: type/format mismatch")
                c.check(entry.get("storage") == "loose", f"bundle manifest videos[{i}]: storage != loose")
                c.check(entry.get("codec") == "none", f"bundle manifest videos[{i}]: codec != none")
                c.check(_is_int(entry.get("raw_size")), f"bundle manifest videos[{i}]: raw_size invalid")
                c.check(entry.get("size") == entry.get("raw_size"), f"bundle manifest videos[{i}]: size != raw_size")
                if _is_int(entry.get("raw_size")):
                    total += entry["raw_size"]
                meta = entry.get("meta") or {}
                c.check(meta.get("width") == 1280 and meta.get("height") == 720, f"bundle manifest videos[{i}]: meta resolution != 1280x720")
                c.check(meta.get("video_codec") == "h264", f"bundle manifest videos[{i}]: video_codec != h264")
                if meta.get("has_audio"):
                    audio += 1
                if i < len(frag_entries):
                    fe = frag_entries[i]
                    c.check(entry.get("sha256") == fe.get("sha256"), f"bundle manifest videos[{i}]: sha256 != fragment entry")
                    c.check(entry.get("raw_size") == fe.get("raw_size"), f"bundle manifest videos[{i}]: raw_size != fragment entry")
                    c.check(meta == fe.get("meta"), f"bundle manifest videos[{i}]: meta != fragment entry meta")
                if manifest is not None and isinstance(manifest.get("videos"), list) and i < len(manifest["videos"]):
                    out = manifest["videos"][i].get("output") or {}
                    c.check(entry.get("sha256") == out.get("sha256"), f"bundle manifest videos[{i}]: sha256 != manifest output")
                    c.check(entry.get("raw_size") == out.get("bytes"), f"bundle manifest videos[{i}]: raw_size != manifest output")
            c.check(total == CANONICAL_OUTPUT_BYTES, f"bundle manifest: video raw_size sum {total} != {CANONICAL_OUTPUT_BYTES}")
            c.check(audio == 84, f"bundle manifest: video audio entries {audio} != 84")
    if isinstance(packs, list):
        pack_bytes = sum(p.get("bytes", 0) for p in packs if isinstance(p, dict) and _is_int(p.get("bytes")))
        c.check(pack_bytes == PACK_BYTES, f"bundle manifest: pack bytes sum {pack_bytes} != {PACK_BYTES}")
        c.check(
            all(isinstance(p, dict) and _is_int(p.get("bytes")) and 0 < p["bytes"] <= MAX_PACK_BYTES for p in packs),
            "bundle manifest: pack bytes exceed the 2 GiB per-pack cap",
        )
        c.check(
            max((p.get("bytes", 0) for p in packs if isinstance(p, dict)), default=0) == MAX_PACK_BYTES_OBSERVED,
            "bundle manifest: largest pack bytes != max pack observed",
        )
    return doc


def _check_bundle_metadata(c: Checker, manifest: dict[str, Any] | None) -> None:
    _check_pin(c, f"{BUNDLE_DIR}/sha256_index.json", CANONICAL_SHA256_INDEX_BYTES, CANONICAL_SHA256_INDEX_SHA256, "bundle metadata")
    _check_pin(c, f"{BUNDLE_DIR}/SHA256SUMS", CANONICAL_SHA256SUMS_BYTES, CANONICAL_SHA256SUMS_SHA256, "bundle metadata")

    lock = c.json_doc(f"{BUNDLE_DIR}/bundle_lock.json")
    budget = c.json_doc(f"{BUNDLE_DIR}/budget_report.json")
    report = c.json_doc(f"{BUNDLE_DIR}/bundle_report.json")
    if lock is None or budget is None or report is None:
        return

    # --- shared metadata pins ---
    actual_manifest = c.actual_pin(f"{BUNDLE_DIR}/manifest.json")
    actual_index = c.actual_pin(f"{BUNDLE_DIR}/sha256_index.json")
    actual_sums = c.actual_pin(f"{BUNDLE_DIR}/SHA256SUMS")
    for label, doc in (("bundle_lock.json", lock), ("bundle_report.json", report)):
        entry = doc.get("manifest") or {}
        if actual_manifest is not None:
            c.check(entry.get("bytes") == actual_manifest[0], f"{label}: manifest.bytes != actual manifest.json size")
            c.check(entry.get("sha256") == actual_manifest[1], f"{label}: manifest.sha256 != actual manifest.json hash")
        c.check(entry.get("entries") == ENTRY_COUNT, f"{label}: manifest.entries != {ENTRY_COUNT}")
        c.check(entry.get("packs") == PACK_COUNT, f"{label}: manifest.packs != {PACK_COUNT}")
        c.check(entry.get("loose") == LOOSE_ENTRY_COUNT, f"{label}: manifest.loose != {LOOSE_ENTRY_COUNT}")
        c.check(entry.get("path") == "manifest.json", f"{label}: manifest.path != manifest.json")

    if actual_index is not None and actual_sums is not None:
        for label, key, expected in (
            ("bundle_lock.json", "sha256_index", ("sha256_index.json", actual_index)),
            ("bundle_lock.json", "sha256sums", ("SHA256SUMS", actual_sums)),
        ):
            entry = lock.get(key) or {}
            c.check(entry.get("path") == expected[0], f"{label}: {key}.path != {expected[0]}")
            c.check(entry.get("bytes") == expected[1][0], f"{label}: {key}.bytes != actual file size")
            c.check(entry.get("sha256") == expected[1][1], f"{label}: {key}.sha256 != actual file hash")

    # --- fragments in all three metadata reports ---
    lock_frags = lock.get("fragments") or []
    bud_frags = budget.get("fragments") or []
    rep_frags = report.get("fragments") or []
    for label, frags in (("bundle_lock.json", lock_frags), ("budget_report.json", bud_frags), ("bundle_report.json", rep_frags)):
        c.check(isinstance(frags, list) and len(frags) == 11, f"{label}: expected 11 fragment records")
    if not (isinstance(lock_frags, list) and isinstance(bud_frags, list) and isinstance(rep_frags, list)):
        return
    if not (len(lock_frags) == len(bud_frags) == len(rep_frags) == 11):
        return

    lock_by_id = {f.get("id"): f for f in lock_frags if isinstance(f, dict)}
    actual_frag_pins: dict[str, tuple[int, str]] = {}
    for rec in lock_frags:
        if not c.check(isinstance(rec, dict), "bundle_lock.json: fragment record not an object"):
            continue
        fid = rec.get("id")
        rel = rec.get("fragment")
        if not c.check(isinstance(rel, str) and rel.startswith("analysis/") and rel.endswith(".json"), f"bundle_lock.json {fid}: invalid fragment path {rel!r}"):
            continue
        pin = c.actual_pin(rel)
        if pin is None:
            continue
        actual_frag_pins[fid] = pin
        c.check(rec.get("bytes") == pin[0], f"bundle_lock.json {fid}: bytes {rec.get('bytes')} != actual {pin[0]} ({rel})")
        c.check(rec.get("sha256") == pin[1], f"bundle_lock.json {fid}: sha256 {rec.get('sha256')} != actual {pin[1]} ({rel})")
        c.check(rec.get("entries_in_fragment") == rec.get("entries_included"), f"bundle_lock.json {fid}: entries_included != entries_in_fragment")
        frag_doc = c.json_doc(rel)
        if frag_doc is not None and isinstance(frag_doc.get("entries"), list):
            c.check(
                len(frag_doc["entries"]) == rec.get("entries_in_fragment"),
                f"bundle_lock.json {fid}: entries_in_fragment {rec.get('entries_in_fragment')} != actual {len(frag_doc['entries'])}",
            )

    x10 = lock_by_id.get("x10") or {}
    x11 = lock_by_id.get("x11") or {}
    c.check(x10.get("fragment") == FRAGMENT_ALT_REL, f"bundle_lock.json x10: fragment != {FRAGMENT_ALT_REL}")
    c.check(x10.get("bytes") == CANONICAL_FRAGMENT_BYTES, f"bundle_lock.json x10: bytes != {CANONICAL_FRAGMENT_BYTES}")
    c.check(x10.get("sha256") == CANONICAL_FRAGMENT_SHA256, "bundle_lock.json x10: sha256 != canonical fragment pin")
    c.check(x11.get("fragment") == "analysis/config/config_fragment.json", "bundle_lock.json x11: fragment != analysis/config/config_fragment.json")
    c.check(x11.get("bytes") == CANONICAL_CONFIG_FRAGMENT_BYTES, f"bundle_lock.json x11: bytes != {CANONICAL_CONFIG_FRAGMENT_BYTES}")
    c.check(x11.get("sha256") == CANONICAL_CONFIG_FRAGMENT_SHA256, "bundle_lock.json x11: sha256 != canonical config fragment pin")

    for rec in bud_frags:
        if not c.check(isinstance(rec, dict), "budget_report.json: fragment record not an object"):
            continue
        fid = rec.get("id")
        pin = actual_frag_pins.get(fid)
        lrec = lock_by_id.get(fid) or {}
        c.check(rec.get("fragment") == lrec.get("fragment"), f"budget_report.json {fid}: fragment path != bundle_lock")
        if pin is not None:
            c.check(rec.get("fragment_bytes") == pin[0], f"budget_report.json {fid}: fragment_bytes {rec.get('fragment_bytes')} != actual {pin[0]}")
            c.check(rec.get("fragment_sha256") == pin[1], f"budget_report.json {fid}: fragment_sha256 != actual {pin[1]}")
        c.check(rec.get("fragment_sha256") == lrec.get("sha256"), f"budget_report.json {fid}: fragment_sha256 != bundle_lock sha256")
        c.check(rec.get("fragment_bytes") == lrec.get("bytes"), f"budget_report.json {fid}: fragment_bytes != bundle_lock bytes")
        c.check(rec.get("resolution") in ("repo", "overlay"), f"budget_report.json {fid}: unexpected resolution {rec.get('resolution')!r}")
    for fid in ("x10", "x11"):
        brec = next((f for f in bud_frags if isinstance(f, dict) and f.get("id") == fid), {})
        c.check(brec.get("resolution") == "repo", f"budget_report.json {fid}: resolution != repo")

    for rec in rep_frags:
        if not c.check(isinstance(rec, dict), "bundle_report.json: fragment record not an object"):
            continue
        fid = rec.get("id")
        pin = actual_frag_pins.get(fid)
        lrec = lock_by_id.get(fid) or {}
        c.check(rec.get("fragment") == lrec.get("fragment"), f"bundle_report.json {fid}: fragment path != bundle_lock")
        if pin is not None:
            c.check(rec.get("fragment_bytes") == pin[0], f"bundle_report.json {fid}: fragment_bytes != actual {pin[0]}")
            c.check(rec.get("fragment_sha256") == pin[1], f"bundle_report.json {fid}: fragment_sha256 != actual {pin[1]}")
        c.check(rec.get("fragment_sha256") == lrec.get("sha256"), f"bundle_report.json {fid}: fragment_sha256 != bundle_lock sha256")
        c.check(rec.get("fragment_bytes") == lrec.get("bytes"), f"bundle_report.json {fid}: fragment_bytes != bundle_lock bytes")
        c.check(rec.get("present") is True, f"bundle_report.json {fid}: present is not true")

    # --- totals / packs / loose lists ---
    lock_totals = lock.get("totals") or {}
    bud_totals = budget.get("totals") or {}
    rep_totals = report.get("totals") or {}
    expected_totals = {
        "budget_bytes": BUDGET_BYTES,
        "budget_compliant": True,
        "entries_loose": LOOSE_ENTRY_COUNT,
        "entries_packed": PACKED_ENTRY_COUNT,
        "entries_total": ENTRY_COUNT,
        "headroom_bytes": HEADROOM_BYTES,
        "loose_bytes": LOOSE_BYTES,
        "pack_bytes": PACK_BYTES,
        "packs": PACK_COUNT,
        "total_bytes": TOTAL_PAYLOAD_BYTES,
    }
    for label, totals in (("bundle_lock.json", lock_totals), ("budget_report.json", bud_totals), ("bundle_report.json", rep_totals)):
        for key, expected in expected_totals.items():
            c.check(totals.get(key) == expected, f"{label}: totals.{key} {totals.get(key)!r} != {expected!r}")
    for label, totals in (("budget_report.json", bud_totals), ("bundle_report.json", rep_totals)):
        c.check(totals.get("all_packs_within_2gib") is True, f"{label}: totals.all_packs_within_2gib != true")
        c.check(totals.get("max_pack_bytes_observed") == MAX_PACK_BYTES_OBSERVED, f"{label}: totals.max_pack_bytes_observed != {MAX_PACK_BYTES_OBSERVED}")
    c.check(
        lock_totals.get("pack_bytes", 0) + lock_totals.get("loose_bytes", 0) == lock_totals.get("total_bytes"),
        "bundle_lock.json: pack_bytes + loose_bytes != total_bytes",
    )
    c.check(
        lock_totals.get("budget_bytes", 0) - lock_totals.get("total_bytes", 0) == lock_totals.get("headroom_bytes"),
        "bundle_lock.json: budget_bytes - total_bytes != headroom_bytes",
    )

    for key in ("build_id", "generated_utc", "complete"):
        c.check(lock.get(key) == budget.get(key), f"bundle_lock.json vs budget_report.json: {key} mismatch")
    c.check(lock.get("schema") == "dg.game-bundle-lock/1", "bundle_lock.json: schema != dg.game-bundle-lock/1")
    c.check(budget.get("schema") == "dg.game-bundle-budget/1", "budget_report.json: schema != dg.game-bundle-budget/1")
    c.check(lock.get("build_id") == "game-bundle-v1", "bundle_lock.json: build_id != game-bundle-v1")
    c.check(lock.get("complete") is True and budget.get("complete") is True, "bundle metadata: complete != true")

    budget_cfg = budget.get("budget") or {}
    c.check(budget_cfg.get("budget_bytes") == BUDGET_BYTES, "budget_report.json: budget.budget_bytes mismatch")
    c.check(budget_cfg.get("max_pack_bytes") == MAX_PACK_BYTES, "budget_report.json: budget.max_pack_bytes mismatch")
    c.check(budget_cfg.get("budget_gib") == 2.5, "budget_report.json: budget.budget_gib != 2.5")

    lock_gaps = lock.get("gaps") or {}
    c.check(lock_gaps.get("budget_overage_bytes") == 0, "bundle_lock.json: gaps.budget_overage_bytes != 0")
    c.check(lock_gaps.get("missing_fragments") == [], "bundle_lock.json: gaps.missing_fragments not empty")
    c.check(lock_gaps.get("missing_payloads") in ({}, []), "bundle_lock.json: gaps.missing_payloads not empty")
    bud_gaps = budget.get("gaps") or {}
    c.check(bud_gaps.get("complete") is True, "budget_report.json: gaps.complete != true")
    c.check(bud_gaps.get("budget_overage_bytes") == 0, "budget_report.json: gaps.budget_overage_bytes != 0")
    rep_gaps = report.get("gaps") or {}
    c.check(rep_gaps.get("complete") is True, "bundle_report.json: gaps.complete != true")
    c.check(rep_gaps.get("missing_payloads") == [], "bundle_report.json: gaps.missing_payloads not empty")

    lock_packs = lock.get("packs") or []
    bud_packs = budget.get("packs") or []
    rep_packs = report.get("packs") or []
    if c.check(isinstance(lock_packs, list) and len(lock_packs) == PACK_COUNT, "bundle_lock.json: packs count != 10"):
        c.check(sum(p.get("bytes", 0) for p in lock_packs) == PACK_BYTES, "bundle_lock.json: pack bytes sum mismatch")
        c.check(max((p.get("bytes", 0) for p in lock_packs), default=0) == MAX_PACK_BYTES_OBSERVED, "bundle_lock.json: max pack bytes mismatch")
        for p in lock_packs:
            c.check(_is_int(p.get("bytes")) and 0 < p["bytes"] <= MAX_PACK_BYTES, f"bundle_lock.json pack {p.get('id')}: exceeds 2 GiB cap")
            c.check(p.get("entries") == (p.get("stored_entries", 0) + p.get("zlib_entries", 0)), f"bundle_lock.json pack {p.get('id')}: entries != stored + zlib")
        c.check(
            all(len(x) == len(lock_packs) and all(lp.get(k) == xp.get(k) for k in lp if k in xp) for x in (bud_packs, rep_packs) for lp, xp in zip(lock_packs, x)),
            "budget_report/bundle_report packs diverge from bundle_lock packs",
        )
        c.check(all(p.get("within_2gib") is True for p in bud_packs), "budget_report.json: a pack has within_2gib != true")
        c.check(all(p.get("within_2gib") is True for p in rep_packs), "bundle_report.json: a pack has within_2gib != true")

    lock_loose = lock.get("loose") or []
    if c.check(isinstance(lock_loose, list) and len(lock_loose) == LOOSE_ENTRY_COUNT, "bundle_lock.json: loose count != 85"):
        c.check(lock_loose == budget.get("loose"), "budget_report.json loose list != bundle_lock loose list")
        c.check(lock_loose == report.get("loose"), "bundle_report.json loose list != bundle_lock loose list")
        c.check(sum(e.get("bytes", 0) for e in lock_loose) == LOOSE_BYTES, "bundle_lock.json: loose bytes sum mismatch")
        if manifest is not None and isinstance(manifest.get("videos"), list) and len(manifest["videos"]) == 85:
            for i, entry in enumerate(lock_loose):
                out = manifest["videos"][i].get("output") or {}
                c.check(entry.get("path") == f"video/movie_{i:02d}.mp4", f"bundle_lock.json loose[{i}]: path mismatch")
                c.check(entry.get("bytes") == out.get("bytes"), f"bundle_lock.json loose[{i}]: bytes != manifest output")
                c.check(entry.get("sha256") == out.get("sha256"), f"bundle_lock.json loose[{i}]: sha256 != manifest output")

    # --- bundle_report artifacts / verification ---
    c.check(report.get("schema") == "dg.game-bundle-report/1", "bundle_report.json: schema != dg.game-bundle-report/1")
    c.check(report.get("build_id") == "game-bundle-v1", "bundle_report.json: build_id != game-bundle-v1")
    c.check(report.get("complete") is True, "bundle_report.json: complete != true")
    c.check(report.get("budget_compliant") is True, "bundle_report.json: budget_compliant != true")
    c.check(report.get("verification_passed") is True, "bundle_report.json: verification_passed != true")
    artifacts = report.get("artifacts")
    determinism = report.get("verification", {}).get("determinism", {}) if isinstance(report.get("verification"), dict) else {}
    det_artifacts = determinism.get("artifacts")
    if c.check(isinstance(artifacts, list) and len(artifacts) == 101, "bundle_report.json: artifacts must have 101 entries"):
        assert isinstance(artifacts, list)
        c.check(artifacts == det_artifacts, "bundle_report.json: determinism.artifacts != artifacts")
        art_by_path = {a.get("path"): a for a in artifacts if isinstance(a, dict)}
        for name in BUNDLE_METADATA:
            if name == "bundle_report.json":
                continue
            a = art_by_path.get(name)
            if not c.check(isinstance(a, dict), f"bundle_report.json: artifacts missing {name}"):
                continue
            pin = c.actual_pin(f"{BUNDLE_DIR}/{name}")
            if pin is not None:
                c.check(a.get("bytes") == pin[0], f"bundle_report.json artifacts[{name}]: bytes {a.get('bytes')} != actual {pin[0]}")
                c.check(a.get("sha256") == pin[1], f"bundle_report.json artifacts[{name}]: sha256 != actual {pin[1]}")
        # Pack and loose artifact entries must agree with the lock pack/loose pins.
        for name, p in art_by_path.items():
            if not isinstance(name, str):
                continue
            if name.startswith("packs/"):
                pack = next((x for x in lock_packs if x.get("path") == name), None)
                if c.check(pack is not None, f"bundle_report.json: artifact pack {name} not in bundle_lock"):
                    c.check(p.get("bytes") == pack.get("bytes") and p.get("sha256") == pack.get("sha256"), f"bundle_report.json artifact {name}: != bundle_lock pack pin")
            elif name.startswith("video/"):
                entry = next((x for x in lock_loose if x.get("path") == name), None)
                if c.check(entry is not None, f"bundle_report.json: artifact video {name} not in bundle_lock loose list"):
                    c.check(p.get("bytes") == entry.get("bytes") and p.get("sha256") == entry.get("sha256"), f"bundle_report.json artifact {name}: != bundle_lock loose pin")

    ver = report.get("verification") or {}
    bm = ver.get("build_manifest") or {}
    c.check(bm.get("passed") is True, "bundle_report.json: verification.build_manifest.passed != true")
    c.check(bm.get("entries") == ENTRY_COUNT and bm.get("packs") == PACK_COUNT, "bundle_report.json: build_manifest entries/packs mismatch")
    cp = ver.get("cpp_probe") or {}
    c.check(cp.get("status") == "PASS", "bundle_report.json: cpp_probe.status != PASS")
    c.check(cp.get("entries_checked") == PACKED_ENTRY_COUNT, "bundle_report.json: cpp_probe.entries_checked != 2548")
    mv = ver.get("manifest_validator") or {}
    c.check(mv.get("passed") is True, "bundle_report.json: manifest_validator.passed != true")
    cli = ver.get("dgpack_cli_verify") or {}
    c.check(cli.get("passed") is True, "bundle_report.json: dgpack_cli_verify.passed != true")
    cli_packs = cli.get("packs") or []
    c.check(isinstance(cli_packs, list) and len(cli_packs) == PACK_COUNT, "bundle_report.json: dgpack_cli_verify packs count != 10")
    if isinstance(cli_packs, list):
        for p in cli_packs:
            c.check(p.get("passed") is True and p.get("exit_code") == 0, f"bundle_report.json: dgpack_cli_verify pack {p.get('id')} not passed")
            c.check(p.get("sha_match") is True and p.get("size_match") is True and p.get("entry_count_match") is True, f"bundle_report.json: dgpack_cli_verify pack {p.get('id')} match flags false")
    c.check(determinism.get("checked") is True, "bundle_report.json: determinism.checked != true")
    c.check(determinism.get("identical") is True, "bundle_report.json: determinism.identical != true")
    c.check(determinism.get("compared_files") == 101, "bundle_report.json: determinism.compared_files != 101")
    c.check(determinism.get("mismatches") == [], "bundle_report.json: determinism.mismatches not empty")

    # --- budget_report.md ---
    md = c.text(f"{BUNDLE_DIR}/budget_report.md")
    if md is not None:
        rows: dict[str, tuple[int, str]] = {}
        for line in md.splitlines():
            if not line.startswith("| x"):
                continue
            parts = [p.strip() for p in line.strip().strip("|").split("|")]
            if len(parts) != 9:
                continue
            fid, name, path_cell, kind, present, counts, skipped, bytes_cell, sha_cell = parts
            try:
                nbytes = int(bytes_cell)
            except ValueError:
                c.fail(f"budget_report.md: fragment row {fid}: invalid bytes {bytes_cell!r}")
                continue
            path = path_cell.strip("`")
            sha = sha_cell.strip("`")
            rows[fid] = (nbytes, sha)
            pin = actual_frag_pins.get(fid)
            c.check(path == (lock_by_id.get(fid) or {}).get("fragment"), f"budget_report.md {fid}: path != bundle_lock fragment path")
            c.check(present == "yes", f"budget_report.md {fid}: present != yes")
            if pin is not None:
                c.check(nbytes == pin[0], f"budget_report.md {fid}: bytes {nbytes} != actual {pin[0]}")
                c.check(sha == pin[1], f"budget_report.md {fid}: sha256 != actual {pin[1]}")
            c.check(name == (lock_by_id.get(fid) or {}).get("name"), f"budget_report.md {fid}: name != bundle_lock name")
        c.check(set(rows) == {f"x{i:02d}" for i in range(1, 12)}, f"budget_report.md: fragment rows {sorted(rows)} != x01..x11")
        for needle in (
            f"- Total payload: {TOTAL_PAYLOAD_BYTES} bytes",
            f"headroom {HEADROOM_BYTES} bytes",
            f"loose: {LOOSE_ENTRY_COUNT} ({LOOSE_BYTES} bytes), entries: {ENTRY_COUNT}",
            f"max observed {MAX_PACK_BYTES_OBSERVED} bytes",
        ):
            c.check(needle in md, f"budget_report.md: missing canonical summary text {needle!r}")

    # --- analysis/bundle/README.md ---
    readme = c.text(f"{BUNDLE_DIR}/README.md")
    if readme is not None:
        rows = {}
        for m in re.finditer(r"^\|\s*`([^`]+)`\s*\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{64})`\s*\|\s*$", readme, re.M):
            rows[m.group(1)] = (int(m.group(2).replace(",", "")), m.group(3))
        for name in BUNDLE_METADATA:
            pin = c.actual_pin(f"{BUNDLE_DIR}/{name}")
            if not c.check(name in rows, f"analysis/bundle/README.md: hash table missing {name}"):
                continue
            if pin is not None:
                c.check(rows[name] == pin, f"analysis/bundle/README.md: {name} row {rows[name]} != actual {pin}")

    # --- docs/ps4/bundle_build.md ---
    bb = c.text("docs/ps4/bundle_build.md")
    if bb is not None:
        rows = {}
        for m in re.finditer(r"^\|\s*`([^`]+)`\s*\|\s*`([0-9a-f]{64})`\s*\|\s*$", bb, re.M):
            rows[m.group(1)] = m.group(2)
        for name in BUNDLE_METADATA:
            pin = c.actual_pin(f"{BUNDLE_DIR}/{name}")
            if not c.check(name in rows, f"docs/ps4/bundle_build.md: reference hash table missing {name}"):
                continue
            if pin is not None:
                c.check(rows[name] == pin[1], f"docs/ps4/bundle_build.md: {name} hash != actual {pin[1]}")


def check_package_full(c: Checker) -> None:
    text = c.text(PACKAGE_FULL_REL)
    if text is None:
        return
    try:
        tree = ast.parse(text, filename=PACKAGE_FULL_REL)
    except SyntaxError as exc:
        c.fail(f"{PACKAGE_FULL_REL}: syntax error ({exc})")
        return
    wanted = {
        "REFERENCE_SHA256",
        "REFERENCE_TOTAL_BYTES",
        "REFERENCE_PACK_COUNT",
        "REFERENCE_ENTRY_COUNT",
        "REFERENCE_LOOSE_COUNT",
    }
    consts: dict[str, Any] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in wanted:
                try:
                    consts[name] = ast.literal_eval(node.value)
                except (ValueError, SyntaxError):
                    c.fail(f"{PACKAGE_FULL_REL}: {name} is not a literal constant")
    ref = consts.get("REFERENCE_SHA256")
    if c.check(isinstance(ref, dict), f"{PACKAGE_FULL_REL}: REFERENCE_SHA256 missing/not a dict"):
        assert isinstance(ref, dict)
        c.check(set(ref) == set(PACKAGE_FULL_REFERENCE_FILES), f"{PACKAGE_FULL_REL}: REFERENCE_SHA256 keys {sorted(ref)} unexpected")
        for name in PACKAGE_FULL_REFERENCE_FILES:
            pin = c.actual_pin(f"{BUNDLE_DIR}/{name}")
            if pin is not None:
                c.check(ref.get(name) == pin[1], f"{PACKAGE_FULL_REL}: REFERENCE_SHA256[{name!r}] != actual {pin[1]}")
    expected = {
        "REFERENCE_TOTAL_BYTES": TOTAL_PAYLOAD_BYTES,
        "REFERENCE_PACK_COUNT": PACK_COUNT,
        "REFERENCE_ENTRY_COUNT": ENTRY_COUNT,
        "REFERENCE_LOOSE_COUNT": LOOSE_ENTRY_COUNT,
    }
    for name, value in expected.items():
        c.check(consts.get(name) == value, f"{PACKAGE_FULL_REL}: {name} {consts.get(name)!r} != {value!r}")


def check_release_gaps(c: Checker, manifest: dict[str, Any] | None) -> None:
    doc = c.json_doc(RELEASE_GAPS_REL)
    if doc is None:
        return

    artifacts = doc.get("artifacts") or []
    if c.check(isinstance(artifacts, list) and len(artifacts) > 0, "release_gaps.json: artifacts list missing"):
        assert isinstance(artifacts, list)
        by_path = {a.get("path"): a for a in artifacts if isinstance(a, dict)}
        for rel in (
            "analysis/bundle/manifest.json",
            "analysis/bundle/bundle_lock.json",
            "analysis/bundle/sha256_index.json",
            "analysis/bundle/SHA256SUMS",
            "analysis/bundle/budget_report.json",
            FRAGMENT_ALT_REL,
            "analysis/config/config_fragment.json",
        ):
            if not c.check(rel in by_path, f"release_gaps.json: artifacts missing {rel}"):
                continue
            pin = c.actual_pin(rel)
            a = by_path[rel]
            if pin is not None:
                c.check(a.get("bytes") == pin[0], f"release_gaps.json artifact {rel}: bytes {a.get('bytes')} != actual {pin[0]}")
                c.check(a.get("sha256") == pin[1], f"release_gaps.json artifact {rel}: sha256 != actual {pin[1]}")
        for a in artifacts:
            if not isinstance(a, dict):
                continue
            rel = a.get("path")
            if not isinstance(rel, str) or not c.path(rel).is_file():
                c.fail(f"release_gaps.json artifact {rel!r}: file missing in repo")
                continue
            pin = c.actual_pin(rel)
            if pin is not None:
                c.check(a.get("bytes") == pin[0], f"release_gaps.json artifact {rel}: bytes != actual {pin[0]}")
                c.check(a.get("sha256") == pin[1], f"release_gaps.json artifact {rel}: sha256 {a.get('sha256')} != actual {pin[1]}")

    snap = doc.get("bundle_snapshot") or {}
    numeric = (
        "payload_bytes",
        "budget_bytes",
        "headroom_bytes",
        "pack_bytes",
        "loose_bytes",
        "entries_total",
        "packs",
        "loose_videos",
        "fragments_expected",
        "fragments_present",
        "uniform720_video_bytes",
    )
    for key in numeric:
        c.check(_is_int(snap.get(key)), f"release_gaps.json: bundle_snapshot.{key} must be an integer")
    c.check(snap.get("payload_bytes") == TOTAL_PAYLOAD_BYTES, f"release_gaps.json: bundle_snapshot.payload_bytes != {TOTAL_PAYLOAD_BYTES}")
    c.check(snap.get("budget_bytes") == BUDGET_BYTES, f"release_gaps.json: bundle_snapshot.budget_bytes != {BUDGET_BYTES}")
    c.check(snap.get("headroom_bytes") == HEADROOM_BYTES, f"release_gaps.json: bundle_snapshot.headroom_bytes != {HEADROOM_BYTES}")
    c.check(snap.get("pack_bytes") == PACK_BYTES, f"release_gaps.json: bundle_snapshot.pack_bytes != {PACK_BYTES}")
    c.check(snap.get("loose_bytes") == LOOSE_BYTES, f"release_gaps.json: bundle_snapshot.loose_bytes != {LOOSE_BYTES}")
    c.check(snap.get("uniform720_video_bytes") == CANONICAL_OUTPUT_BYTES, "release_gaps.json: bundle_snapshot.uniform720_video_bytes != canonical output bytes")
    c.check(snap.get("entries_total") == ENTRY_COUNT, "release_gaps.json: bundle_snapshot.entries_total != 2633")
    c.check(snap.get("packs") == PACK_COUNT, "release_gaps.json: bundle_snapshot.packs != 10")
    c.check(snap.get("loose_videos") == LOOSE_ENTRY_COUNT, "release_gaps.json: bundle_snapshot.loose_videos != 85")
    c.check(snap.get("fragments_expected") == 11 and snap.get("fragments_present") == 11, "release_gaps.json: bundle_snapshot fragment counts != 11/11")
    if all(_is_int(snap.get(k)) for k in ("pack_bytes", "loose_bytes", "payload_bytes")):
        c.check(snap["pack_bytes"] + snap["loose_bytes"] == snap["payload_bytes"], "release_gaps.json: pack_bytes + loose_bytes != payload_bytes")
    if all(_is_int(snap.get(k)) for k in ("budget_bytes", "payload_bytes", "headroom_bytes")):
        c.check(snap["budget_bytes"] - snap["payload_bytes"] == snap["headroom_bytes"], "release_gaps.json: budget_bytes - payload_bytes != headroom_bytes")
    largest = snap.get("largest_pack") or {}
    c.check(largest.get("bytes") == MAX_PACK_BYTES_OBSERVED, "release_gaps.json: bundle_snapshot.largest_pack.bytes != max pack bytes")

    action = snap.get("action_variant") or {}
    for key in ("raw_video_bytes", "projected_total_bytes", "over_budget_bytes"):
        c.check(_is_int(action.get(key)), f"release_gaps.json: bundle_snapshot.action_variant.{key} must be an integer")
    if all(_is_int(action.get(k)) for k in ("raw_video_bytes", "projected_total_bytes", "over_budget_bytes")):
        c.check(
            action["projected_total_bytes"] - snap.get("budget_bytes", 0) == action["over_budget_bytes"],
            "release_gaps.json: action_variant projected_total_bytes - budget_bytes != over_budget_bytes",
        )
        c.check(action["raw_video_bytes"] == CANONICAL_OUTPUT_BYTES, "release_gaps.json: action_variant.raw_video_bytes != canonical uniform720 output bytes")
        c.check(action["projected_total_bytes"] == TOTAL_PAYLOAD_BYTES, "release_gaps.json: action_variant.projected_total_bytes != total payload bytes")
        c.check(action["over_budget_bytes"] == -HEADROOM_BYTES, "release_gaps.json: action_variant.over_budget_bytes != -headroom (negative means under budget)")

    # PKG-02/PKG-03 placeholder records must carry current facts, not stale ones.
    found: dict[str, dict[str, Any]] = {}
    for subsystem in doc.get("subsystems") or []:
        if not isinstance(subsystem, dict):
            continue
        for item in subsystem.get("placeholders_unknowns") or []:
            if isinstance(item, dict) and item.get("id") in ("PKG-02", "PKG-03"):
                found[item["id"]] = item
    for pid in ("PKG-02", "PKG-03"):
        c.check(pid in found, f"release_gaps.json: placeholder {pid} missing")
    if "PKG-02" in found:
        text = json.dumps(found["PKG-02"])
        c.check("58,168" in text and "b6801f6b" in text, "release_gaps.json PKG-02: does not record refreshed x10 pin (58,168 / b6801f6b)")
        c.check("af8d1689" in text, "release_gaps.json PKG-02: does not record refreshed x11 pin (af8d1689)")
        c.check("overlay" in text, "release_gaps.json PKG-02: must retain the residual overlay-resolution caveat")
    if "PKG-03" in found:
        text = json.dumps(found["PKG-03"])
        c.check("118,386,369" in text, "release_gaps.json PKG-03: missing canonical 118,386,369 video bytes")
        c.check("2,543,275,823" in text and "141,078,737" in text, "release_gaps.json PKG-03: missing canonical payload/headroom numbers")
        c.check("byte-identical" in text, "release_gaps.json PKG-03: must state action/uniform720 fragments are byte-identical")

    # --- docs/RELEASE_GAPS.md rows and canonical numbers ---
    md = c.text(RELEASE_GAPS_DOC_REL)
    if md is not None:
        for rel in (
            "analysis/bundle/manifest.json",
            "analysis/bundle/bundle_lock.json",
            "analysis/bundle/sha256_index.json",
            "analysis/bundle/SHA256SUMS",
            "analysis/bundle/budget_report.json",
            FRAGMENT_ALT_REL,
        ):
            pin = c.actual_pin(rel)
            if pin is None:
                continue
            pattern = re.compile(
                r"^\|\s*\[`" + re.escape(rel) + r"`\]\([^)]*\)\s*\|\s*([\d,]+)\s*\|\s*`([0-9a-f]{64})`\s*\|",
                re.M,
            )
            matches = list(pattern.finditer(md))
            if not c.check(len(matches) >= 1, f"{RELEASE_GAPS_DOC_REL}: artifact row for {rel} missing"):
                continue
            for m in matches:
                c.check(
                    int(m.group(1).replace(",", "")) == pin[0] and m.group(2) == pin[1],
                    f"{RELEASE_GAPS_DOC_REL}: artifact row for {rel} stale ({m.group(1)} / {m.group(2)[:12]}...)",
                )
        for needle in (
            CANONICAL_MANIFEST_SHA256,
            CANONICAL_FRAGMENT_SHA256,
            f"| {CANONICAL_FRAGMENT_BYTES:,} |",
            "| `PKG-02` |",
            "| `PKG-03` |",
            "x10/x11",
        ):
            c.check(needle in md, f"{RELEASE_GAPS_DOC_REL}: missing canonical text {needle!r}")


def check_docs(c: Checker) -> None:
    vr = c.text("docs/architecture/video_runtime.md")
    if vr is not None:
        for needle in (
            CANONICAL_MANIFEST_SHA256,
            f"{CANONICAL_MANIFEST_BYTES:,} bytes",
            CANONICAL_PACK_DIGEST,
            "`transcode=85`",
            "`1280x720=85`",
            "`no_ctts_ok=85`",
            "`summary.escalated=0`",
            "uniform720",
            "/app0/movies/movie_XX.mp4",
        ):
            c.check(needle in vr, f"docs/architecture/video_runtime.md: missing canonical text {needle!r}")

    mp = c.text("docs/ps4/movie_preparation.md")
    if mp is not None:
        for needle in (
            CANONICAL_MANIFEST_SHA256,
            f"{CANONICAL_MANIFEST_BYTES:,}",
            CANONICAL_FRAGMENT_SHA256,
            f"{CANONICAL_FRAGMENT_BYTES:,}",
            CANONICAL_PACK_DIGEST,
            f"{CANONICAL_OUTPUT_BYTES:,}",
            "85 transcode",
            "`uniform720`",
            "/app0/movies/movie_XX.mp4",
            "/app0/movies/prepared_movies_manifest.json",
            "tools/assets/check_movie_pins.py",
        ):
            c.check(needle in mp, f"docs/ps4/movie_preparation.md: missing canonical text {needle!r}")
        c.check("2-space pretty JSON" in mp, "docs/ps4/movie_preparation.md: must document the pretty 2-space/CRLF manifest encoding")

    ap = c.text("docs/ps4/asset_pipeline.md")
    if ap is not None:
        c.check("/app0/movies/" in ap, "docs/ps4/asset_pipeline.md: missing canonical /app0/movies/ layout")
        c.check("/app0/movies/prepared_movies_manifest.json" in ap, "docs/ps4/asset_pipeline.md: missing staged prepared_movies_manifest path")
        c.check(
            "System/AvPlayer path from `/app0/assets/video/*.mp4`" not in ap,
            "docs/ps4/asset_pipeline.md: stale /app0/assets/video player path",
        )
        c.check(
            "loose-file access from `/app0/assets/video/`" not in ap,
            "docs/ps4/asset_pipeline.md: stale /app0/assets/video/ access row",
        )
        c.check(
            "`assets/video/*.mp4`" not in ap,
            "docs/ps4/asset_pipeline.md: stale assets/video/*.mp4 PKG layout",
        )


def check_stale_tokens(c: Checker) -> None:
    compiled: list[tuple[re.Pattern[str], str, str]] = []
    for token, reason in STALE_TOKENS:
        if _NUMERIC_STALE_RE.match(token):
            pat = re.compile(r"(?<![0-9a-fA-F])" + re.escape(token) + r"(?![0-9a-fA-F])")
        elif re.fullmatch(r"[0-9a-f]+", token) and len(token) <= 12:
            pat = re.compile(r"(?<![0-9a-fA-F])" + re.escape(token))
        else:
            pat = re.compile(re.escape(token))
        compiled.append((pat, token, reason))
    for rel in STALE_SCAN_FILES:
        text = c.text(rel)
        if text is None:
            continue
        for pat, token, reason in compiled:
            m = pat.search(text)
            if m:
                line = text.count("\n", 0, m.start()) + 1
                c.fail(f"{rel}:{line}: stale token {token!r} ({reason})")


def run_checks(root: Path) -> dict[str, Any]:
    _ACTIVE_TEXTS.clear()
    root = Path(root).resolve()
    c = Checker(root)
    manifest = check_canonical_manifest(c)
    frag_entries = check_fragments(c, manifest)
    _check_bundle_manifest(c, manifest, frag_entries)
    _check_bundle_metadata(c, manifest)
    check_package_full(c)
    check_release_gaps(c, manifest)
    check_docs(c)
    check_stale_tokens(c)
    return {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "repo_root": str(root),
        "checks": c.checks,
        "passed": not c.errors,
        "errors": c.errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=None, help="repository root (default: this script's repository)")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[2]
    result = run_checks(root)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for err in result["errors"]:
            print(f"FAIL: {err}")
        status = "PASS" if result["passed"] else "FAIL"
        print(
            f"[{status}] {TOOL_NAME} v{TOOL_VERSION}: checks={result['checks']} "
            f"errors={len(result['errors'])}"
        )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
