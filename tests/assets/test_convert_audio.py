#!/usr/bin/env python3
"""Synthetic unit/integration tests for tools/assets/convert_audio.py (task x02).

Run from the repository root:

  python tests/assets/test_convert_audio.py -v
  python -m unittest discover -s tests/assets -p "test_convert_audio.py" -v

Everything here is synthetic: tiny generated WAVs/manifests in temporary
directories.  No original game content is read or produced.  One integration
test converts the synthetic tree and validates the resulting fragment through
tools/assets/build_manifest.py --verify on real (synthetic) PCM payloads.
"""
from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
for _p in (str(TOOLS_ASSETS),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import convert_audio as ca  # noqa: E402

CONVERT_TOOL = TOOLS_ASSETS / "convert_audio.py"
BUILD_TOOL = TOOLS_ASSETS / "build_manifest.py"
FIXED_UTC = "2026-12-29T00:00:00Z"


# ---------------------------------------------------------------------------
# Synthetic WAV / manifest helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def pcm_bytes(frames: int, channels: int, seed: int) -> bytes:
    """Deterministic pseudo-random s16le PCM bytes (fast C-level repeat)."""
    block_align = channels * 2
    period = 64
    block = bytes(((i * 37 + seed * 11 + 5) & 0xFF) for i in range(period * block_align))
    return (block * (frames // period + 1))[: frames * block_align]


def make_wav(pcm: bytes, sample_rate: int, channels: int) -> bytes:
    """Build a canonical 44-byte RIFF/WAVE PCM s16le file."""
    block_align = channels * 2
    if len(pcm) % block_align:
        raise ValueError("pcm size must be a multiple of block_align")
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm),
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sample_rate,
        sample_rate * block_align,
        block_align,
        16,
        b"data",
        len(pcm),
    )
    assert len(header) == 44
    return header + pcm


# Asset specifications for the synthetic tree:
# (asset_id, decoded rel path, category, frames, sample_rate, channels,
#  priority, loop, in_game_audio)
ASSET_SPECS = [
    ("bgm/bgm010", "BGM/bgm010.wav", "BGM", 2400, 48000, 2, "P0", True, True),
    ("bgm/bgm020-1", "BGM/bgm020-1.wav", "BGM", 1200, 48000, 2, "P1", True, True),
    ("se/ClickButton", "SE/ClickButton.wav", "SE", 480, 48000, 2, "P0", False, True),
    ("se/ExpGauge_Loop", "SE/ExpGauge_Loop.wav", "SE", 960, 48000, 2, "P1", True, True),
    ("se/YourMemoOpen", "SE/YourMemoOpen.wav", "SE", 23800, 44100, 2, "P2", False, True),
    (
        "se/Footstep_Bar_L",
        "SE/Footstep/Footstep_Bar_L.wav",
        "SE",
        1200,
        48000,
        2,
        "P2",
        False,
        True,
    ),
    (
        "se/BATTLE_TRICK_PUKEYKISS_000",
        "SE/BATTLE_TRICK_PUKEYKISS_000.wav",
        "SE",
        2400,
        48000,
        2,
        "P3",
        False,
        True,
    ),
    ("voice/Short_000", "Voice/Short_000.wav", "Voice", 48000, 48000, 1, "P2", False, True),
    (
        "voice/ExactTen_000",
        "Voice/ExactTen_000.wav",
        "Voice",
        480000,
        48000,
        1,
        "P2",
        False,
        True,
    ),
    (
        "voice/LongDuration_000",
        "Voice/LongDuration_000.wav",
        "Voice",
        504000,
        48000,
        1,
        "P1",
        False,
        True,
    ),
    (
        "voice/LongStereo_000",
        "Voice/LongStereo_000.wav",
        "Voice",
        408000,
        48000,
        2,
        "P1",
        False,
        True,
    ),
    (
        "voice/BATTLE_TRICK_PUKEYKISS_000",
        "Voice/BATTLE_TRICK_PUKEYKISS_000.wav",
        "Voice",
        960,
        48000,
        1,
        "P2",
        False,
        True,
    ),
    ("me/me001", "ME/me001.wav", "ME", 960, 48000, 2, "P2", False, True),
    ("editorui/Click", "EditorUI/Click.wav", "EditorUI", 480, 48000, 2, None, False, False),
]


def expected_logical_path(asset_id: str) -> str:
    cat, name = asset_id.split("/", 1)
    return f"audio/{cat.lower()}/{name.lower()}"


def build_synthetic_tree(root: Path) -> dict:
    """Create decoded WAVs + e03/g05/b12 manifest inputs under root."""
    decoded = root / "decoded"
    assets_manifest = []
    g05_assets = {}
    b12_assets = []
    expected = {}

    for idx, spec in enumerate(ASSET_SPECS):
        (asset_id, rel, category, frames, rate, channels, prio, loop, in_game) = spec
        pcm = pcm_bytes(frames, channels, seed=idx + 1)
        wav = make_wav(pcm, rate, channels)
        wav_path = decoded.joinpath(*rel.split("/"))
        wav_path.parent.mkdir(parents=True, exist_ok=True)
        wav_path.write_bytes(wav)
        assets_manifest.append(
            {
                "path": rel,
                "category": category,
                "kind": "sound_wave",
                "in_game_audio": in_game,
                "output_name": rel.rsplit("/", 1)[-1],
                "frames": frames,
                "sample_rate": rate,
                "channels": channels,
                "duration": frames / rate,
                "bytes": len(wav),
                "sha256": sha256_bytes(wav),
                "source_asset": f"/Game/Bacchus/Audio/{rel[:-4]}",
            }
        )
        name = rel.rsplit("/", 1)[-1][:-4]
        if in_game:
            assert prio is not None
            g05_assets[asset_id] = {
                "cat": category.lower(),
                "fam": "synthetic",
                "prio": prio,
                "conf": "high",
                "flags": ["loop"] if loop else [],
            }
            b12_assets.append(
                {
                    "kind": "sound_wave",
                    "category": category.lower(),
                    "name": name,
                    "extraction_priority": prio,
                }
            )
            expected[asset_id] = {
                "path": expected_logical_path(asset_id),
                "payload_rel": expected_logical_path(asset_id) + ".pcm",
                "pcm": pcm,
                "wav": wav,
                "frames": frames,
                "sample_rate": rate,
                "channels": channels,
                "raw_size": len(pcm),
                "duration_ms": (frames * 1000 + rate // 2) // rate,
                "priority": ca.PRIORITY_MAP[prio],
                "priority_tier": prio,
                "loop": loop,
                "category": category.lower(),
                "asset_id": asset_id,
            }

    # b12 raw audio_cues.json also carries non-wave entries that must be ignored.
    b12_assets.extend(
        [
            {"kind": "sound_cue", "name": "SC_bgm010_Once", "category": "bgm"},
            {"kind": "control", "name": "SC_Master", "category": "master"},
        ]
    )

    extracted = {
        "schema": "dgps4.audio-extraction.v1",
        "task": "e03",
        "assets": assets_manifest,
        "metadata_only_assets": [
            {"source_asset": "/Game/Bacchus/Audio/SC_Master", "reason": "not_audio"},
            {"source_asset": "/Game/Bacchus/Audio/SC_BGM", "reason": "not_audio"},
        ],
    }
    g05 = {
        "schema": "dgps4.audio_cue_manifest/v1",
        "task": "g05",
        "assets": g05_assets,
        "cues": {},
    }
    b12 = {
        "schema": "dgps4.audio_cues/v1",
        "task": "b12",
        "assets": b12_assets,
    }

    paths = {
        "root": root,
        "decoded": decoded,
        "out": root / "runtime",
        "extracted": root / "extracted_manifest.json",
        "g05": root / "audio_cue_manifest.json",
        "b12": root / "audio_cues.json",
        "fragment": root / "audio_fragment.json",
    }
    paths["extracted"].write_text(json.dumps(extracted), encoding="utf-8")
    paths["g05"].write_text(json.dumps(g05), encoding="utf-8")
    paths["b12"].write_text(json.dumps(b12), encoding="utf-8")
    paths["expected"] = expected
    return paths


def convert_kwargs(paths: dict, **overrides) -> dict:
    kwargs = dict(
        decoded_dir=paths["decoded"],
        out_dir=paths["out"],
        extracted_manifest_path=paths["extracted"],
        cue_manifest_path=paths["g05"],
        fragment_path=paths["fragment"],
    )
    kwargs.update(overrides)
    return kwargs


def run_cli(argv: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *[str(a) for a in argv]],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


# ---------------------------------------------------------------------------
# Unit tests: WAV parsing
# ---------------------------------------------------------------------------


class WavParsingTests(unittest.TestCase):
    def test_canonical_header(self):
        pcm = pcm_bytes(100, 2, seed=3)
        wav = make_wav(pcm, 48000, 2)
        parsed = ca.parse_wav_pcm16(wav)
        self.assertEqual(parsed.pcm, pcm)
        self.assertEqual(parsed.sample_rate, 48000)
        self.assertEqual(parsed.channels, 2)
        self.assertEqual(parsed.frames, 100)

    def test_44100_stereo_preserved(self):
        pcm = pcm_bytes(23800, 2, seed=9)
        wav = make_wav(pcm, 44100, 2)
        parsed = ca.parse_wav_pcm16(wav)
        self.assertEqual(parsed.sample_rate, 44100)
        self.assertEqual(parsed.channels, 2)
        self.assertEqual(parsed.frames, 23800)
        self.assertEqual(len(parsed.pcm), 95200)

    def test_skips_unknown_chunks_and_odd_padding(self):
        pcm = pcm_bytes(10, 1, seed=1)
        fmt = struct.pack("<HHIIHH", 1, 1, 48000, 96000, 2, 16)
        chunks = (
            b"JUNK" + struct.pack("<I", 3) + b"abc" + b"\x00"  # odd chunk + pad
            + b"LIST" + struct.pack("<I", 4) + b"INFO"
            + b"fmt " + struct.pack("<I", len(fmt)) + fmt
            + b"data" + struct.pack("<I", len(pcm)) + pcm
        )
        blob = b"RIFF" + struct.pack("<I", 4 + len(chunks)) + b"WAVE" + chunks
        parsed = ca.parse_wav_pcm16(blob)
        self.assertEqual(parsed.pcm, pcm)
        self.assertEqual(parsed.sample_rate, 48000)
        self.assertEqual(parsed.channels, 1)
        self.assertEqual(parsed.frames, 10)

    def test_rejections(self):
        good_pcm = pcm_bytes(8, 1, seed=2)
        good = make_wav(good_pcm, 48000, 1)
        cases = {
            "short": b"RIFF",
            "not_wave": b"RIFF" + struct.pack("<I", 4) + b"AVI ",
            "size_mismatch": good[:-1],
        }
        for name, blob in cases.items():
            with self.subTest(name=name):
                with self.assertRaises(ca.ConversionError):
                    ca.parse_wav_pcm16(blob)

        def with_fmt(**over):
            fmt = dict(
                tag=1,
                channels=1,
                rate=48000,
                byte_rate=96000,
                align=2,
                bits=16,
            )
            fmt.update(over)
            chunk = struct.pack(
                "<HHIIHH",
                fmt["tag"],
                fmt["channels"],
                fmt["rate"],
                fmt["byte_rate"],
                fmt["align"],
                fmt["bits"],
            )
            body = (
                b"fmt "
                + struct.pack("<I", len(chunk))
                + chunk
                + b"data"
                + struct.pack("<I", len(good_pcm))
                + good_pcm
            )
            return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WAVE" + body

        bad_headers = {
            "float_tag": with_fmt(tag=3),
            "8bit": with_fmt(bits=8),
            "bad_align": with_fmt(align=4),
            "bad_byte_rate": with_fmt(byte_rate=44100),
            "zero_channels": with_fmt(channels=0, align=0, byte_rate=0),
            "rate_too_low": with_fmt(rate=4000, byte_rate=8000),
            "rate_too_high": with_fmt(rate=384000, byte_rate=768000),
        }
        for name, blob in bad_headers.items():
            with self.subTest(name=name):
                with self.assertRaises(ca.ConversionError):
                    ca.parse_wav_pcm16(blob)

        fmt = struct.pack("<HHIIHH", 1, 1, 48000, 96000, 2, 16)
        dup_fmt = (
            b"RIFF"
            + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(fmt) + 8 + len(good_pcm))
            + b"WAVE"
            + b"fmt " + struct.pack("<I", len(fmt)) + fmt
            + b"fmt " + struct.pack("<I", len(fmt)) + fmt
            + b"data" + struct.pack("<I", len(good_pcm)) + good_pcm
        )
        dup_data = (
            b"RIFF"
            + struct.pack("<I", 4 + 8 + len(fmt) + 8 + len(good_pcm) + 8 + len(good_pcm))
            + b"WAVE"
            + b"fmt " + struct.pack("<I", len(fmt)) + fmt
            + b"data" + struct.pack("<I", len(good_pcm)) + good_pcm
            + b"data" + struct.pack("<I", len(good_pcm)) + good_pcm
        )
        missing_fmt = (
            b"RIFF" + struct.pack("<I", 4 + 8 + len(good_pcm)) + b"WAVE"
            + b"data" + struct.pack("<I", len(good_pcm)) + good_pcm
        )
        missing_data = (
            b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt)) + b"WAVE"
            + b"fmt " + struct.pack("<I", len(fmt)) + fmt
        )
        odd_data_size = (
            b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt) + 8 + 3) + b"WAVE"
            + b"fmt " + struct.pack("<I", len(fmt)) + fmt
            + b"data" + struct.pack("<I", 3) + b"abc"
        )
        zero_data = (
            b"RIFF" + struct.pack("<I", 4 + 8 + len(fmt) + 8) + b"WAVE"
            + b"fmt " + struct.pack("<I", len(fmt)) + fmt
            + b"data" + struct.pack("<I", 0)
        )
        for name, blob in {
            "duplicate_fmt": dup_fmt,
            "duplicate_data": dup_data,
            "missing_fmt": missing_fmt,
            "missing_data": missing_data,
            "odd_data_not_block_multiple": odd_data_size,
            "empty_data": zero_data,
        }.items():
            with self.subTest(name=name):
                with self.assertRaises(ca.ConversionError):
                    ca.parse_wav_pcm16(blob)


# ---------------------------------------------------------------------------
# Unit tests: policy helpers
# ---------------------------------------------------------------------------


class PolicyTests(unittest.TestCase):
    def test_logical_paths(self):
        self.assertEqual(ca.logical_path_for_asset_id("bgm/bgm010"), "audio/bgm/bgm010")
        self.assertEqual(
            ca.logical_path_for_asset_id("se/ExpGauge_Loop"), "audio/se/expgauge_loop"
        )
        self.assertEqual(
            ca.logical_path_for_asset_id("se/BATTLE_TRICK_PUKEYKISS_000"),
            "audio/se/battle_trick_pukeykiss_000",
        )
        self.assertEqual(
            ca.logical_path_for_asset_id("voice/BATTLE_TRICK_PUKEYKISS_000"),
            "audio/voice/battle_trick_pukeykiss_000",
        )
        for bad in ("bgm010", "sfx/Foo", "se/", "se/a/b", "se/Foo Bar", "se/con"):
            with self.subTest(bad=bad):
                with self.assertRaises(ca.ConversionError):
                    ca.logical_path_for_asset_id(bad)

    def test_priority_mapping(self):
        self.assertEqual(ca.priority_for("P0"), 16)
        self.assertEqual(ca.priority_for("P1"), 64)
        self.assertEqual(ca.priority_for("P2"), 160)
        self.assertEqual(ca.priority_for("P3"), 224)
        for bad in ("P4", "p0", "", None):
            with self.subTest(bad=bad):
                with self.assertRaises(ca.ConversionError):
                    ca.priority_for(bad)

    def test_duration_ms_rounding(self):
        self.assertEqual(ca.duration_ms_for(480, 48000), 10)
        self.assertEqual(ca.duration_ms_for(23800, 44100), 540)
        self.assertEqual(ca.duration_ms_for(120, 48000), 3)  # 2.5 ms half-up
        self.assertEqual(ca.duration_ms_for(1, 48000), 1)  # clamped to >= 1
        self.assertEqual(ca.duration_ms_for(480000, 48000), 10000)
        for frames, rate in ((0, 48000), (480, 0)):
            with self.assertRaises(ca.ConversionError):
                ca.duration_ms_for(frames, rate)

    def test_residency_policy(self):
        # BGM always streams.
        self.assertEqual(ca.residency_for("bgm", 10, 48000, 40), "stream")
        # SE and ME ondemand regardless of size in the game inventory.
        self.assertEqual(ca.residency_for("se", 10, 48000, 40), "ondemand")
        self.assertEqual(ca.residency_for("me", 10, 48000, 40), "ondemand")
        # Voice: exactly 10 s and <= 1.5 MiB stays ondemand; either rule
        # exceeding switches to stream.
        exact_ten = 48000 * 10
        self.assertEqual(ca.residency_for("voice", exact_ten, 48000, exact_ten * 2), "ondemand")
        self.assertEqual(
            ca.residency_for("voice", exact_ten + 1, 48000, (exact_ten + 1) * 2), "stream"
        )
        # 8.5 s stereo = 1,632,000 bytes > 1.5 MiB (1,572,864) -> stream by bytes.
        stereo_frames = int(48000 * 8.5)
        self.assertGreater(stereo_frames * 2 * 2, ca.VOICE_STREAM_MIN_BYTES)
        self.assertEqual(
            ca.residency_for("voice", stereo_frames, 48000, stereo_frames * 4), "stream"
        )
        # Exactly 1.5 MiB is not above the threshold.
        self.assertEqual(
            ca.residency_for(
                "voice", 100, 48000, ca.VOICE_STREAM_MIN_BYTES
            ),
            "ondemand",
        )
        # Custom thresholds are honoured.
        self.assertEqual(
            ca.residency_for("voice", 100, 48000, 1000, voice_stream_min_seconds=100, voice_stream_min_bytes=500),
            "stream",
        )
        with self.assertRaises(ca.ConversionError):
            ca.residency_for("sfx", 1, 48000, 4)

    def test_cue_docs_equivalent(self):
        import tempfile

        g05 = {
            "schema": "dgps4.audio_cue_manifest/v1",
            "assets": {
                "bgm/bgm010": {"cat": "bgm", "prio": "P0", "flags": ["loop"]},
                "se/ExpGauge_Loop": {"cat": "se", "prio": "P1", "flags": ["loop"]},
                "se/ClickButton": {"cat": "se", "prio": "P2"},
                "voice/SYS_STARTUP_000": {"cat": "voice", "prio": "P2", "flags": []},
            },
        }
        b12 = {
            "schema": "dgps4.audio_cues/v1",
            "assets": [
                {"kind": "sound_wave", "category": "bgm", "name": "bgm010", "extraction_priority": "P0"},
                {"kind": "sound_wave", "category": "se", "name": "ExpGauge_Loop", "extraction_priority": "P1"},
                {"kind": "sound_wave", "category": "se", "name": "ClickButton", "extraction_priority": "P2"},
                {"kind": "sound_wave", "category": "voice", "name": "SYS_STARTUP_000", "extraction_priority": "P2"},
                {"kind": "sound_cue", "category": "bgm", "name": "SC_bgm010_Once"},
                {"kind": "control", "category": "master", "name": "SC_Master"},
            ],
        }
        self.assertEqual(
            ca._load_cue_assets(g05, Path("g05.json")),
            ca._load_cue_assets(b12, Path("b12.json")),
        )
        with self.assertRaises(ca.ConversionError):
            ca._load_cue_assets({"schema": "other/v1", "assets": {}}, Path("x.json"))


# ---------------------------------------------------------------------------
# End-to-end conversion tests (synthetic tree)
# ---------------------------------------------------------------------------


class SyntheticConversionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="dg_x02_test_")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.paths = build_synthetic_tree(self.root)
        self.expected = self.paths["expected"]

    def test_full_conversion_fragment_and_payloads(self):
        summary = ca.convert_audio(**convert_kwargs(self.paths))
        self.assertEqual(summary["entries"], 13)
        self.assertEqual(summary["excluded_entries"], 1)
        self.assertEqual(summary["excluded"]["editorui"]["entries"], 1)
        editor_wav_size = len((self.paths["decoded"] / "EditorUI" / "Click.wav").read_bytes())
        self.assertEqual(summary["excluded"]["editorui"]["wav_bytes"], editor_wav_size)
        self.assertEqual(summary["metadata_only_assets"], 2)
        self.assertEqual(summary["loop_entries"], 3)
        self.assertEqual(summary["format"], "pcm_s16le")
        self.assertEqual(summary["sample_format"], "s16le")
        expected_stream_ids = {
            "bgm/bgm010",
            "bgm/bgm020-1",
            "voice/LongDuration_000",
            "voice/LongStereo_000",
        }
        expected_stream_bytes = sum(
            e["raw_size"]
            for e in self.expected.values()
            if e["asset_id"] in expected_stream_ids
        )
        self.assertEqual(
            summary["by_residency"]["stream"],
            {"entries": 4, "raw_bytes": expected_stream_bytes},
        )

        total_raw = sum(e["raw_size"] for e in self.expected.values())
        total_wav = sum(len(e["wav"]) for e in self.expected.values())
        self.assertEqual(summary["raw_bytes"], total_raw)
        self.assertEqual(summary["wav_bytes"], total_wav)
        self.assertEqual(summary["wav_bytes"] - summary["raw_bytes"], 13 * 44)
        self.assertEqual(
            summary["by_residency"]["ondemand"]["entries"], 9
        )
        self.assertEqual(
            summary["by_residency"]["ondemand"]["raw_bytes"] + summary["by_residency"]["stream"]["raw_bytes"],
            total_raw,
        )
        self.assertEqual(summary["fragment_bytes"], self.paths["fragment"].stat().st_size)
        self.assertEqual(summary["fragment_sha256"], sha256_bytes(self.paths["fragment"].read_bytes()))
        self.assertEqual(summary["stale_pcm_files"], [])

        frag = json.loads(self.paths["fragment"].read_text(encoding="utf-8"))
        self.assertEqual(
            list(frag.keys()),
            ["schema", "producer", "source_root", "notes", "entries"],
        )
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(frag["producer"], ca.PRODUCER)
        self.assertEqual(frag["source_root"], self.paths["out"].resolve().as_posix())
        self.assertNotIn("generated_utc", frag)
        entries = frag["entries"]
        self.assertEqual(len(entries), 13)
        self.assertEqual([e["path"] for e in entries], sorted(e["path"] for e in entries))

        by_path = {e["path"]: e for e in entries}
        for asset_id, exp in self.expected.items():
            entry = by_path[exp["path"]]
            is_stream = asset_id in (
                "bgm/bgm010",
                "bgm/bgm020-1",
                "voice/LongDuration_000",
                "voice/LongStereo_000",
            )
            with self.subTest(asset_id=asset_id):
                expected_keys = {
                    "path",
                    "type",
                    "format",
                    "source",
                    "residency",
                    "priority",
                    "codec",
                    "sha256",
                    "raw_size",
                    "meta",
                    "note",
                }
                if is_stream:
                    expected_keys.add("chunk_size")
                self.assertEqual(set(entry.keys()), expected_keys)
                self.assertEqual(entry["type"], "audio")
                self.assertEqual(entry["format"], "pcm_s16le")
                self.assertEqual(entry["source"], exp["payload_rel"])
                self.assertEqual(entry["priority"], exp["priority"])
                self.assertEqual(entry["codec"], "none")
                self.assertEqual(entry["raw_size"], exp["raw_size"])
                self.assertEqual(entry["sha256"], sha256_bytes(exp["pcm"]))
                self.assertEqual(entry["note"], f"asset_id={asset_id}")
                self.assertEqual(
                    entry["meta"],
                    {
                        "sample_rate": exp["sample_rate"],
                        "channels": exp["channels"],
                        "sample_format": "s16le",
                        "duration_ms": exp["duration_ms"],
                        "loop": exp["loop"],
                    },
                )
                # Residency policy expectations for this fixture.
                is_stream = asset_id in (
                    "bgm/bgm010",
                    "bgm/bgm020-1",
                    "voice/LongDuration_000",
                    "voice/LongStereo_000",
                )
                self.assertEqual(entry["residency"], "stream" if is_stream else "ondemand")
                if is_stream:
                    self.assertEqual(entry["chunk_size"], ca.STREAM_CHUNK_SIZE)
                else:
                    self.assertNotIn("chunk_size", entry)

                payload = self.paths["out"] / exp["payload_rel"]
                self.assertTrue(payload.is_file(), payload)
                self.assertEqual(payload.read_bytes(), exp["pcm"])
                # The WAV header was stripped, not copied.
                self.assertFalse(payload.read_bytes().startswith(b"RIFF"))

        # 44.1 kHz stereo asset preserves native rate/channels.
        memo = by_path["audio/se/yourmemoopen"]
        self.assertEqual(memo["residency"], "ondemand")
        self.assertEqual(memo["meta"]["sample_rate"], 44100)
        self.assertEqual(memo["meta"]["channels"], 2)
        self.assertEqual(memo["meta"]["duration_ms"], 540)
        self.assertEqual(memo["raw_size"], 95200)

        # Nested decoded path SE/Footstep/... used manifest path, not output_name.
        self.assertTrue((self.paths["out"] / "audio/se/footstep_bar_l.pcm").is_file())
        # Category-qualified collision resolved across se/ and voice/.
        self.assertIn("audio/se/battle_trick_pukeykiss_000", by_path)
        self.assertIn("audio/voice/battle_trick_pukeykiss_000", by_path)
        self.assertNotIn("audio/editorui/click", by_path)
        self.assertFalse((self.paths["out"] / "audio/editorui").exists())

        # Loop flags: 31->fixture 2 BGM + ExpGauge_Loop only.
        loops = {e["path"] for e in entries if e["meta"]["loop"]}
        self.assertEqual(
            loops,
            {"audio/bgm/bgm010", "audio/bgm/bgm020-1", "audio/se/expgauge_loop"},
        )

        # Pack-group estimate matches the builder's classification.
        groups = summary["pack_groups_estimate"]
        self.assertEqual(set(groups), {"audio", "audio_bgm", "audio_se", "audio_voice"})
        self.assertEqual(groups["audio"]["entries"], 1)
        self.assertEqual(groups["audio_bgm"]["entries"], 2)
        self.assertEqual(groups["audio_se"]["entries"], 5)
        self.assertEqual(groups["audio_voice"]["entries"], 5)
        self.assertFalse(any(g["needs_split"] for g in groups.values()))

    def test_b12_cue_input_and_source_root_are_equivalent(self):
        summary_a = ca.convert_audio(**convert_kwargs(self.paths))
        out_b = self.root / "runtime_b12"
        frag_b = self.root / "fragment_b12.json"
        summary_b = ca.convert_audio(
            **convert_kwargs(
                self.paths,
                out_dir=out_b,
                cue_manifest_path=self.paths["b12"],
                fragment_path=frag_b,
                source_root="C:/dgps4-cache/analysis/audio/runtime",
            )
        )
        self.assertEqual(summary_a["entries"], summary_b["entries"])
        self.assertEqual(summary_a["raw_bytes"], summary_b["raw_bytes"])
        frag_a = json.loads(self.paths["fragment"].read_text(encoding="utf-8"))
        frag_b_doc = json.loads(frag_b.read_text(encoding="utf-8"))
        self.assertEqual(frag_a["entries"], frag_b_doc["entries"])
        self.assertEqual(frag_a["notes"], frag_b_doc["notes"])
        self.assertEqual(
            frag_b_doc["source_root"], "C:/dgps4-cache/analysis/audio/runtime"
        )
        self.assertEqual(summary_b["source_root"], "C:/dgps4-cache/analysis/audio/runtime")

    def test_deterministic_rerun(self):
        s1 = ca.convert_audio(**convert_kwargs(self.paths))
        frag1 = self.paths["fragment"].read_bytes()
        payload_hashes_1 = {
            p.relative_to(self.paths["out"]).as_posix(): sha256_bytes(p.read_bytes())
            for p in sorted(self.paths["out"].rglob("*.pcm"))
        }
        s2 = ca.convert_audio(**convert_kwargs(self.paths))
        frag2 = self.paths["fragment"].read_bytes()
        payload_hashes_2 = {
            p.relative_to(self.paths["out"]).as_posix(): sha256_bytes(p.read_bytes())
            for p in sorted(self.paths["out"].rglob("*.pcm"))
        }
        self.assertEqual(frag1, frag2)
        self.assertEqual(s1["fragment_sha256"], s2["fragment_sha256"])
        self.assertEqual(payload_hashes_1, payload_hashes_2)
        self.assertEqual(s1["stale_pcm_files"], [])

    def test_stale_pcm_detection_and_clean(self):
        ca.convert_audio(**convert_kwargs(self.paths))
        stale = self.paths["out"] / "audio" / "se" / "stale_clip.pcm"
        stale.write_bytes(b"\x00\x01\x02\x03")
        # Without --clean the stale file is reported and left alone.
        summary = ca.convert_audio(**convert_kwargs(self.paths))
        self.assertEqual(summary["stale_pcm_files"], ["audio/se/stale_clip.pcm"])
        self.assertTrue(stale.is_file())
        # With --clean it is removed and empty directories pruned.
        summary2 = ca.convert_audio(**convert_kwargs(self.paths, clean=True))
        self.assertEqual(summary2["stale_pcm_removed"], ["audio/se/stale_clip.pcm"])
        self.assertEqual(summary2["stale_pcm_files"], [])
        self.assertFalse(stale.exists())

    def test_budget_rejection(self):
        frag_path = self.root / "budget_fragment.json"
        with self.assertRaisesRegex(ca.ConversionError, "exceeds budget"):
            ca.convert_audio(
                **convert_kwargs(
                    self.paths,
                    out_dir=self.root / "budget_out",
                    fragment_path=frag_path,
                    total_budget_bytes=1024,
                )
            )
        self.assertFalse(frag_path.exists())

    def test_generated_utc_is_optional_and_validated(self):
        ca.convert_audio(
            **convert_kwargs(self.paths, generated_utc=FIXED_UTC)
        )
        frag = json.loads(self.paths["fragment"].read_text(encoding="utf-8"))
        self.assertEqual(frag["generated_utc"], FIXED_UTC)
        with self.assertRaises(ca.ConversionError):
            ca.convert_audio(**convert_kwargs(self.paths, generated_utc="  "))

    def test_failures_on_bad_manifest_wav_and_cues(self):
        # 1. Tampered decoded WAV -> sha256 mismatch.
        target = self.paths["decoded"] / "SE" / "ClickButton.wav"
        original = target.read_bytes()
        target.write_bytes(original[:-1] + bytes([original[-1] ^ 0x01]))
        with self.assertRaisesRegex(ca.ConversionError, "sha256"):
            ca.convert_audio(**convert_kwargs(self.paths, out_dir=self.root / "bad1"))
        target.write_bytes(original)

        # 2. Missing decoded WAV.
        target.unlink()
        with self.assertRaisesRegex(ca.ConversionError, "cannot read decoded WAV"):
            ca.convert_audio(**convert_kwargs(self.paths, out_dir=self.root / "bad2"))
        target.write_bytes(original)

        # 3. Missing cue entry.
        extracted = json.loads(self.paths["extracted"].read_text(encoding="utf-8"))
        cue = json.loads(self.paths["g05"].read_text(encoding="utf-8"))
        saved = cue["assets"].pop("se/ClickButton")
        self.paths["g05"].write_text(json.dumps(cue), encoding="utf-8")
        with self.assertRaisesRegex(ca.ConversionError, "no playable asset"):
            ca.convert_audio(**convert_kwargs(self.paths, out_dir=self.root / "bad3"))
        cue["assets"]["se/ClickButton"] = saved
        # 4. Extra cue entry not in extracted manifest.
        cue["assets"]["se/NotInGame"] = {"cat": "se", "prio": "P2", "flags": []}
        self.paths["g05"].write_text(json.dumps(cue), encoding="utf-8")
        with self.assertRaisesRegex(ca.ConversionError, "no in-game WAV"):
            ca.convert_audio(**convert_kwargs(self.paths, out_dir=self.root / "bad4"))
        del cue["assets"]["se/NotInGame"]
        self.paths["g05"].write_text(json.dumps(cue), encoding="utf-8")

        # 5. Manifest with correct hash but malformed WAV header.
        bad_pcm = pcm_bytes(8, 1, seed=5)
        bad_wav = b"RIFF" + struct.pack("<I", 36 + len(bad_pcm)) + b"WAVE" + b"\x00" * 36 + bad_pcm
        bad_rel = "SE/BadHeader.wav"
        (self.paths["decoded"] / bad_rel).write_bytes(bad_wav)
        extracted["assets"].append(
            {
                "path": bad_rel,
                "category": "SE",
                "in_game_audio": True,
                "output_name": "BadHeader.wav",
                "frames": 8,
                "sample_rate": 48000,
                "channels": 1,
                "duration": 8 / 48000,
                "bytes": len(bad_wav),
                "sha256": sha256_bytes(bad_wav),
            }
        )
        cue["assets"]["se/BadHeader"] = {"cat": "se", "prio": "P2", "flags": []}
        self.paths["extracted"].write_text(json.dumps(extracted), encoding="utf-8")
        self.paths["g05"].write_text(json.dumps(cue), encoding="utf-8")
        with self.assertRaisesRegex(ca.ConversionError, "invalid WAV"):
            ca.convert_audio(**convert_kwargs(self.paths, out_dir=self.root / "bad5"))

        # 6. Unsupported extracted schema.
        extracted["schema"] = "bogus/v9"
        self.paths["extracted"].write_text(json.dumps(extracted), encoding="utf-8")
        with self.assertRaisesRegex(ca.ConversionError, "unsupported schema"):
            ca.convert_audio(**convert_kwargs(self.paths, out_dir=self.root / "bad6"))

    def test_case_insensitive_collision_rejected(self):
        # Two assets differing only by case in the same category collide on
        # the lowercase canonical logical path.
        extracted = json.loads(self.paths["extracted"].read_text(encoding="utf-8"))
        cue = json.loads(self.paths["g05"].read_text(encoding="utf-8"))
        for name in ("CaseTest", "casetest"):
            rel = f"SE/{name}.wav"
            pcm = pcm_bytes(48, 2, seed=7)
            wav = make_wav(pcm, 48000, 2)
            (self.paths["decoded"] / rel).write_bytes(wav)
            extracted["assets"].append(
                {
                    "path": rel,
                    "category": "SE",
                    "in_game_audio": True,
                    "output_name": f"{name}.wav",
                    "frames": 48,
                    "sample_rate": 48000,
                    "channels": 2,
                    "duration": 48 / 48000,
                    "bytes": len(wav),
                    "sha256": sha256_bytes(wav),
                }
            )
            cue["assets"][f"se/{name}"] = {"cat": "se", "prio": "P2", "flags": []}
        self.paths["extracted"].write_text(json.dumps(extracted), encoding="utf-8")
        self.paths["g05"].write_text(json.dumps(cue), encoding="utf-8")
        with self.assertRaisesRegex(ca.ConversionError, "collision"):
            ca.convert_audio(**convert_kwargs(self.paths, out_dir=self.root / "collide"))

    def test_cli_json_and_error_exit(self):
        proc = run_cli(
            [
                CONVERT_TOOL,
                "--decoded-dir", self.paths["decoded"],
                "--manifest", self.paths["extracted"],
                "--cue-manifest", self.paths["g05"],
                "--out-dir", self.paths["out"],
                "--fragment", self.paths["fragment"],
                "--json",
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertEqual(summary["entries"], 13)
        self.assertEqual(summary["excluded_entries"], 1)

        # --cues alias accepts b12 raw audio_cues.json.
        frag_b = self.root / "cli_b12_fragment.json"
        out_b = self.root / "cli_b12_out"
        proc2 = run_cli(
            [
                CONVERT_TOOL,
                "--decoded-dir", self.paths["decoded"],
                "--manifest", self.paths["extracted"],
                "--cues", self.paths["b12"],
                "--out-dir", out_b,
                "--fragment", frag_b,
                "--json",
            ]
        )
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertEqual(json.loads(proc2.stdout)["entries"], 13)
        frag_a = json.loads(self.paths["fragment"].read_text(encoding="utf-8"))
        frag_b_doc = json.loads(frag_b.read_text(encoding="utf-8"))
        self.assertEqual(frag_a["entries"], frag_b_doc["entries"])

        # Missing manifest -> exit 1 with ERROR on stderr, no fragment written.
        bad_frag = self.root / "never_written.json"
        proc3 = run_cli(
            [
                CONVERT_TOOL,
                "--decoded-dir", self.paths["decoded"],
                "--manifest", self.root / "missing_manifest.json",
                "--out-dir", self.root / "cli_out_missing",
                "--fragment", bad_frag,
            ]
        )
        self.assertEqual(proc3.returncode, 1)
        self.assertIn("ERROR:", proc3.stderr)
        self.assertFalse(bad_frag.exists())


# ---------------------------------------------------------------------------
# Integration: validate the generated fragment with build_manifest.py --verify
# ---------------------------------------------------------------------------


class BuildManifestIntegrationTests(unittest.TestCase):
    def test_fragment_builds_and_verifies_through_build_manifest(self):
        with tempfile.TemporaryDirectory(prefix="dg_x02_build_") as tmp:
            root = Path(tmp)
            paths = build_synthetic_tree(root)
            summary = ca.convert_audio(**convert_kwargs(paths))
            self.assertEqual(summary["entries"], 13)

            dest = root / "assets"
            manifest_path = dest / "manifest.json"
            proc = run_cli(
                [
                    BUILD_TOOL,
                    "--fragment", paths["fragment"],
                    "--out", manifest_path,
                    "--build-id", "x02-test",
                    "--generated-utc", FIXED_UTC,
                    "--verify",
                    "--json",
                ]
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"builder failed:\nstdout={proc.stdout}\nstderr={proc.stderr}",
            )
            build = json.loads(proc.stdout)
            self.assertTrue(build["verified"])
            self.assertEqual(build["entries"], 13)
            pack_ids = [p["id"] for p in build["packs"]]
            self.assertEqual(pack_ids, ["audio", "audio_bgm", "audio_se", "audio_voice"])

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["schema"], "dg.asset-manifest/1")
            self.assertTrue(manifest_path.is_file())
            by_path = {e["path"]: e for e in manifest["entries"]}
            self.assertEqual(len(by_path), 13)
            self.assertNotIn("audio/editorui/click", by_path)

            bgm = by_path["audio/bgm/bgm010"]
            self.assertEqual(bgm["type"], "audio")
            self.assertEqual(bgm["format"], "pcm_s16le")
            self.assertEqual(bgm["residency"], "stream")
            self.assertEqual(bgm["chunk_size"], ca.STREAM_CHUNK_SIZE)
            self.assertEqual(bgm["align"], 4096)
            self.assertEqual(bgm["codec"], "none")
            self.assertEqual(bgm["priority"], 16)
            self.assertEqual(
                bgm["meta"],
                {
                    "sample_rate": 48000,
                    "channels": 2,
                    "sample_format": "s16le",
                    "duration_ms": 50,
                    "loop": True,
                },
            )

            memo = by_path["audio/se/yourmemoopen"]
            self.assertEqual(memo["residency"], "ondemand")
            self.assertEqual(memo["align"], 256)
            self.assertEqual(memo["meta"]["sample_rate"], 44100)
            self.assertEqual(memo["meta"]["channels"], 2)
            self.assertEqual(memo["meta"]["duration_ms"], 540)
            self.assertEqual(memo["meta"]["loop"], False)

            voice_long = by_path["audio/voice/longduration_000"]
            self.assertEqual(voice_long["residency"], "stream")
            self.assertEqual(voice_long["chunk_size"], ca.STREAM_CHUNK_SIZE)
            voice_short = by_path["audio/voice/exactten_000"]
            self.assertEqual(voice_short["residency"], "ondemand")
            self.assertNotIn("chunk_size", voice_short)

            packs = {p["id"]: p for p in build["packs"]}
            self.assertEqual(packs["audio_bgm"]["alignment"], 4096)
            self.assertEqual(packs["audio_voice"]["alignment"], 4096)
            self.assertEqual(packs["audio_se"]["alignment"], 256)
            self.assertEqual(packs["audio"]["alignment"], 256)
            for p in packs.values():
                self.assertTrue((dest / p["path"]).is_file())
                self.assertEqual(sha256_bytes((dest / p["path"]).read_bytes()), p["sha256"])

            # Re-verify the existing tree through builder verify mode.
            vproc = run_cli([BUILD_TOOL, "--manifest", manifest_path, "--verify", "--json"])
            self.assertEqual(vproc.returncode, 0, vproc.stderr)
            vdoc = json.loads(vproc.stdout)
            self.assertTrue(vdoc["ok"])
            self.assertEqual(vdoc["entries"], 13)


if __name__ == "__main__":
    unittest.main(verbosity=2)
