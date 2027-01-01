#!/usr/bin/env python3
"""Tests for tools/ps4/build_movie_pack.py (task x10).

Run from the repository root:

  python tests/assets/test_build_movie_pack.py -v

Most tests are pure-Python and need no game payloads or host ffmpeg: they check
the committed compact manifest / video fragment for internal consistency,
canonical path rules, the pure-Python ISO-BMFF box scanner, negative fragment
mutations, and prepared-manifest digest validation.

One optional integration test generates a tiny synthetic 1280x720 H.264/AAC
clip with the host ffmpeg (discovered from PATH/cache) and exercises the full
independent per-output verifier (`verify_one`) and strict decode. It skips
cleanly when ffmpeg/ffprobe are unavailable. Another optional test re-hashes the
prepared movie payloads only when the cache directory exists.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOLS_PS4 = REPO_ROOT / "tools" / "ps4"
TOOLS_ASSETS = REPO_ROOT / "tools" / "assets"
for _p in (str(TOOLS_PS4), str(TOOLS_ASSETS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_movie_pack as bmp  # noqa: E402
import prepare_movies as pm  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "analysis" / "video" / "prepared_movies_manifest.json"
FRAGMENT_PATH = REPO_ROOT / "analysis" / "video" / "video_fragment.json"
SOURCE_MANIFEST_PATH = REPO_ROOT / "analysis" / "video" / "extracted_manifest.json"

PINNED_PACK_DIGEST = "a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa"
PINNED_MANIFEST_SHA256 = "370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f"
PINNED_MANIFEST_BYTES = 292017
PINNED_MANIFEST_CRLF_LINES = 10923
PINNED_FRAGMENT_SHA256 = "b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e"
PINNED_SOURCE_MANIFEST_SHA256 = "5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b"
PINNED_FRAGMENT_ENTRY_PATH_PREFIX = "video/movie_"
PINNED_FRAGMENT_SOURCE_ROOT = "C:/dgps4-cache/analysis/video_prepared_720"
PINNED_TOTAL_OUTPUT_BYTES = 118386369


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_committed() -> tuple[dict, dict]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    fragment = json.loads(FRAGMENT_PATH.read_text(encoding="utf-8"))
    return manifest, fragment


def box(typ: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), typ) + payload


def trak_box(handler: bytes, *, ctts: bool = False, sync_count: int = 0) -> bytes:
    assert len(handler) == 4
    hdlr = box(b"hdlr", b"\x00" * 8 + handler + b"\x00" * 12)
    stts = box(b"stts", struct.pack(">IIII", 0, 1, 1, 1000))
    stbl_payload = stts
    if ctts:
        stbl_payload += box(b"ctts", struct.pack(">IIII", 0, 1, 1, 0))
    if sync_count:
        # stss: version/flags (4) + entry_count (4, read by scan_mp4_layout as
        # video_sync_samples) + entries.
        stbl_payload += box(
            b"stss", struct.pack(">II", 0, sync_count) + struct.pack(">I", 1)
        )
    stbl = box(b"stbl", stbl_payload)
    minf = box(b"minf", stbl)
    mdia = box(b"mdia", hdlr + minf)
    return box(b"trak", mdia)


class CommittedArtifactsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.fragment = load_committed()

    def test_pinned_hashes_and_source_manifest(self):
        self.assertEqual(sha256_file(MANIFEST_PATH), PINNED_MANIFEST_SHA256)
        self.assertEqual(MANIFEST_PATH.stat().st_size, PINNED_MANIFEST_BYTES)
        raw = MANIFEST_PATH.read_bytes()
        # Canonical contract: 2-space pretty JSON with CRLF line endings pinned
        # via .gitattributes (-text -eol) so checkouts hash identically.
        self.assertEqual(raw.count(b"\r\n"), PINNED_MANIFEST_CRLF_LINES)
        self.assertEqual(raw.count(b"\n"), PINNED_MANIFEST_CRLF_LINES)
        self.assertTrue(raw.endswith(b"\r\n"))
        self.assertEqual(sha256_file(SOURCE_MANIFEST_PATH), PINNED_SOURCE_MANIFEST_SHA256)
        self.assertEqual(sha256_file(FRAGMENT_PATH), PINNED_FRAGMENT_SHA256)
        src = self.manifest["source_manifest"]
        self.assertEqual(src["schema"], bmp.SOURCE_SCHEMA)
        self.assertEqual(src["sha256"], PINNED_SOURCE_MANIFEST_SHA256)
        self.assertEqual(src["videos"], 85)

    def test_manifest_summary_and_digest(self):
        m = self.manifest
        self.assertEqual(m["schema"], bmp.PREPARED_SCHEMA)
        self.assertEqual(m["policy"], "uniform720")
        self.assertEqual(m["tools"]["x264_threads"], 1)
        self.assertEqual(m["output"]["out_dir"], PINNED_FRAGMENT_SOURCE_ROOT)
        self.assertEqual(m["output"]["app0_prefix"], "/app0/movies")
        self.assertEqual(m["summary"]["escalated"], 0)
        for key in ("uniform720_escalated_contract", "regenerated_from"):
            self.assertTrue(m["recipe"].get(key), key)
        videos = m["videos"]
        self.assertEqual(len(videos), 85)
        self.assertEqual([v["index"] for v in videos], list(range(85)))
        self.assertEqual(bmp.compute_pack_digest(videos), PINNED_PACK_DIGEST)
        self.assertEqual(m["summary"]["pack_digest_sha256"], PINNED_PACK_DIGEST)
        self.assertEqual(m["summary"]["actions"], {"transcode": 85})
        self.assertEqual(m["summary"]["output_bytes"], PINNED_TOTAL_OUTPUT_BYTES)
        self.assertEqual(m["summary"]["input_bytes"], 484012981)
        self.assertEqual(m["summary"]["output_resolutions"], {"1280x720": 85})
        self.assertEqual(m["summary"]["output_video_profiles"], {"High@L4.0": 85})
        for key in ("probe_ok", "faststart_ok", "decode_ok", "frames_ok",
                    "fps_ok", "duration_ok", "audio_ok", "no_ctts_ok"):
            self.assertEqual(m["summary"]["checks"][key], 85, key)
        totals = sum(v["output"]["bytes"] for v in videos)
        self.assertEqual(totals, PINNED_TOTAL_OUTPUT_BYTES)
        for rec in videos:
            out = rec["output"]
            self.assertEqual(rec["output_relpath"], f"movies/movie_{rec['index']:02d}.mp4")
            self.assertEqual(rec["app0_path"], f"/app0/movies/movie_{rec['index']:02d}.mp4")
            self.assertTrue(rec["ok"])
            self.assertEqual(rec["errors"], [])
            self.assertEqual(rec["action"], "transcode")
            self.assertEqual((out["width"], out["height"]), (1280, 720))
            self.assertEqual(out["profile"], "High")
            self.assertEqual(out["level"], 40)
            self.assertFalse(out["has_ctts"])
        # Canonical EN/JP/SC boot logo records (indices 68/69/70) keep original
        # timing metadata while truthfully recording the 720p transcode.
        logos = {v["index"]: v for v in videos if v["index"] in (68, 69, 70)}
        self.assertEqual(sorted(logos), [68, 69, 70])
        expected_logo_bytes = {68: 20567661, 69: 20693764, 70: 20171956}
        expected_logo_sha = {
            68: "6badd1bab26d38f4eab30940a8072e08a762934caefb61b3c0c20e00cfbfce05",
            69: "a72717add20866128a0219047f292f5e34e5db8504f56dc6d4716647060aa974",
            70: "bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a",
        }
        for idx, rec in logos.items():
            out = rec["output"]
            inp = rec["input"]
            self.assertEqual(out["bytes"], expected_logo_bytes[idx])
            self.assertEqual(out["sha256"], expected_logo_sha[idx])
            self.assertEqual((inp["width"], inp["height"]), (1920, 1080))
            self.assertEqual(out["fps"], "24/1")
            self.assertEqual(inp["fps"], "24/1")
            self.assertEqual(out["nb_frames"], 973)
            self.assertEqual(inp["nb_frames"], 973)
            self.assertAlmostEqual(out["duration"], 40.541667, places=6)
            self.assertAlmostEqual(inp["duration"], 40.541667, places=6)
            self.assertEqual(out["audio_codec"], "aac")
            self.assertEqual(out["audio_sample_rate"], 48000)
            self.assertEqual(out["audio_channels"], 2)

    def test_fragment_validates_against_manifest(self):
        frag = self.fragment
        self.assertEqual(frag["schema"], "dg.asset-fragment/1")
        self.assertEqual(frag["producer"], "x10-video/1.0")
        self.assertTrue(frag["source_root"])
        self.assertEqual(len(frag["entries"]), 85)
        self.assertEqual(bmp.validate_fragment_doc(frag, self.manifest), [])
        paths = [e["path"] for e in frag["entries"]]
        self.assertEqual(
            paths, [f"{PINNED_FRAGMENT_ENTRY_PATH_PREFIX}{i:02d}.mp4" for i in range(85)]
        )
        self.assertEqual(len(set(paths)), 85)
        self.assertEqual({e["type"] for e in frag["entries"]}, {"video"})
        self.assertEqual({e["format"] for e in frag["entries"]}, {"mp4"})
        self.assertEqual({e["storage"] for e in frag["entries"]}, {"loose"})
        self.assertEqual({e["residency"] for e in frag["entries"]}, {"ondemand"})
        self.assertEqual({e["align"] for e in frag["entries"]}, {4096})
        self.assertEqual({e["codec"] for e in frag["entries"]}, {"none"})
        media = {e["index"]: e for e in self.manifest["videos"]}
        for i, entry in enumerate(frag["entries"]):
            rec = media[i]
            out = rec["output"]
            self.assertEqual(entry["source"], f"movies/movie_{i:02d}.mp4")
            self.assertEqual(entry["priority"], 128)
            self.assertEqual(entry["sha256"], out["sha256"])
            self.assertEqual(entry["raw_size"], out["bytes"])
            meta = entry["meta"]
            self.assertEqual(meta["container"], "mp4")
            self.assertEqual(meta["video_codec"], "h264")
            self.assertEqual(meta["width"], out["width"])
            self.assertEqual(meta["height"], out["height"])
            self.assertEqual(meta["duration_ms"], max(1, round(out["duration"] * 1000)))
            self.assertEqual(meta["fps"], bmp.fps_number(out["fps"]))
            self.assertEqual(meta["has_audio"], out["has_audio"])
            if out["has_audio"]:
                self.assertEqual(meta["audio_codec"], out["audio_codec"])
                self.assertEqual(meta["audio_codec"], "aac")
            else:
                self.assertNotIn("audio_codec", meta)
        self.assertEqual(
            [e["path"] for e in frag["entries"] if e["meta"]["has_audio"] is False],
            ["video/movie_51.mp4"],
        )

    def test_prepared_manifest_validator_with_synthetic_binaries(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ffmpeg = tmp / "ffmpeg.bin"
            ffprobe = tmp / "ffprobe.bin"
            ffmpeg.write_bytes(b"synthetic ffmpeg placeholder")
            ffprobe.write_bytes(b"synthetic ffprobe placeholder")
            out_dir = tmp / "out"
            (out_dir / "movies").mkdir(parents=True)
            doc = copy.deepcopy(self.manifest)
            doc["tools"]["ffmpeg_sha256"] = sha256_file(ffmpeg)
            doc["tools"]["ffprobe_sha256"] = sha256_file(ffprobe)
            errs = bmp.validate_prepared_manifest(
                doc, SOURCE_MANIFEST_PATH, "uniform720", str(ffmpeg), str(ffprobe), out_dir
            )
            self.assertEqual(errs, [])

            # Digest tampering is detected.
            bad = copy.deepcopy(doc)
            bad["summary"]["pack_digest_sha256"] = "0" * 64
            errs = bmp.validate_prepared_manifest(
                bad, SOURCE_MANIFEST_PATH, "uniform720", str(ffmpeg), str(ffprobe), out_dir
            )
            self.assertTrue(any("pack_digest_sha256" in e for e in errs), errs)

            # Wrong policy / stale source manifest / wrong binary hash detected.
            errs = bmp.validate_prepared_manifest(
                doc, SOURCE_MANIFEST_PATH, "action", str(ffmpeg), str(ffprobe), out_dir
            )
            self.assertTrue(any("policy" in e for e in errs), errs)

            bad_tool = copy.deepcopy(doc)
            bad_tool["tools"]["ffmpeg_sha256"] = "f" * 64
            errs = bmp.validate_prepared_manifest(
                bad_tool, SOURCE_MANIFEST_PATH, "uniform720", str(ffmpeg), str(ffprobe), out_dir
            )
            self.assertTrue(any("ffmpeg_sha256" in e for e in errs), errs)

            # Stray file in movies/ is rejected.
            (out_dir / "movies" / "stray.mp4").write_bytes(b"x")
            errs = bmp.validate_prepared_manifest(
                doc, SOURCE_MANIFEST_PATH, "uniform720", str(ffmpeg), str(ffprobe), out_dir
            )
            self.assertTrue(any("unexpected files" in e for e in errs), errs)


class Uniform720ContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        tmp = Path(tempfile.mkdtemp(prefix="dg_movie_pack_u720_"))
        cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
        cls.tmp = tmp
        cls.ffmpeg = tmp / "ffmpeg.bin"
        cls.ffprobe = tmp / "ffprobe.bin"
        cls.ffmpeg.write_bytes(b"uniform720 ffmpeg bin")
        cls.ffprobe.write_bytes(b"uniform720 ffprobe bin")
        cls.out_dir = tmp / "out"
        (cls.out_dir / "movies").mkdir(parents=True)
        cls.base = copy.deepcopy(cls.manifest)
        cls.base["tools"]["ffmpeg_sha256"] = sha256_file(cls.ffmpeg)
        cls.base["tools"]["ffprobe_sha256"] = sha256_file(cls.ffprobe)

    def _validate(self, doc):
        return bmp.validate_prepared_manifest(
            doc, SOURCE_MANIFEST_PATH, "uniform720", str(self.ffmpeg),
            str(self.ffprobe), self.out_dir,
        )

    def test_uniform720_contract_negatives(self):
        self.assertEqual(self._validate(self.base), [])
        cases = []
        d = copy.deepcopy(self.base)
        d["summary"]["escalated"] = 1
        cases.append(("escalated", d, "escalated"))
        d = copy.deepcopy(self.base)
        d["recipe"].pop("uniform720_escalated_contract")
        cases.append(("recipe_contract", d, "uniform720_escalated_contract"))
        d = copy.deepcopy(self.base)
        d["recipe"].pop("regenerated_from")
        cases.append(("recipe_regenerated", d, "regenerated_from"))
        d = copy.deepcopy(self.base)
        d["videos"][0]["action"] = "copy"
        cases.append(("action_copy", d, "action"))
        d = copy.deepcopy(self.base)
        d["videos"][0]["output"]["width"] = 1920
        d["videos"][0]["output"]["height"] = 1080
        cases.append(("resolution", d, "resolution"))
        d = copy.deepcopy(self.base)
        d["videos"][0]["output"]["level"] = 42
        cases.append(("profile", d, "profile"))
        d = copy.deepcopy(self.base)
        d["output"]["out_dir"] = "C:\\dgps4-cache\\analysis\\video_prepared_720"
        cases.append(("out_dir", d, "out_dir"))
        d = copy.deepcopy(self.base)
        d["summary"]["actions"] = {"copy": 18, "remux_faststart": 1, "transcode": 66}
        cases.append(("actions", d, "actions"))
        d = copy.deepcopy(self.base)
        d["summary"]["checks"]["no_ctts_ok"] = 66
        cases.append(("no_ctts", d, "no_ctts_ok"))
        d = copy.deepcopy(self.base)
        d["summary"]["output_resolutions"] = {"1280x720": 66, "1920x1080": 19}
        cases.append(("summary_resolution", d, "resolutions"))
        d = copy.deepcopy(self.base)
        d["summary"]["output_video_profiles"] = {"High@L4.0": 66, "High@L4.2": 19}
        cases.append(("summary_profile", d, "profiles"))
        for name, doc, needle in cases:
            with self.subTest(name=name):
                errs = self._validate(doc)
                self.assertTrue(
                    any(needle in e for e in errs),
                    f"{name}: no error containing {needle!r}: {errs}",
                )

    def test_uniform720_serializer_contract(self):
        raw = MANIFEST_PATH.read_bytes()
        self.assertEqual(raw, pm.serialize_manifest_bytes(self.manifest))
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINNED_MANIFEST_SHA256)
        self.assertIn(b'\r\n  "schema"', raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))

    def test_uniform720_build_manifest_escalated_zero_and_recipe(self):
        def rec(index, e04_action, action):
            return {
                "index": index,
                "filename": f"T_{index}.mp4",
                "category": "Event",
                "source_relpath": f"Event/T_{index}.mp4",
                "output_relpath": f"movies/movie_{index:02d}.mp4",
                "app0_path": f"/app0/movies/movie_{index:02d}.mp4",
                "e04_action": e04_action,
                "action": action,
                "input": {
                    "bytes": 1000, "sha256": "a" * 64, "width": 1920, "height": 1080,
                    "duration": 1.0, "fps": "24/1", "has_audio": True,
                },
                "output": {
                    "bytes": 500, "sha256": "b" * 64, "width": 1280, "height": 720,
                    "profile": "High", "level": 40, "duration": 1.0, "fps": "24/1",
                    "has_audio": True,
                },
                "verify": {
                    "probe": True, "decode": True, "faststart": True, "no_ctts": True,
                    "frames": True, "fps": True, "duration": True, "audio": True,
                },
                "ok": True,
                "errors": [],
            }

        doc = pm.build_manifest(
            SOURCE_MANIFEST_PATH, PINNED_SOURCE_MANIFEST_SHA256, {},
            "uniform720", Path("C:/dgps4-cache/analysis/video_prepared_720"),
            str(self.ffmpeg), str(self.ffprobe), 1,
            [rec(0, "copy", "transcode"), rec(1, "remux_faststart", "transcode")],
            1.5, "2026-12-31T23:57:58Z",
        )
        self.assertEqual(doc["policy"], "uniform720")
        self.assertEqual(doc["summary"]["escalated"], 0)
        self.assertEqual(doc["summary"]["actions"], {"transcode": 2})
        self.assertEqual(doc["output"]["out_dir"], "C:/dgps4-cache/analysis/video_prepared_720")
        self.assertTrue(doc["recipe"]["uniform720_escalated_contract"])
        self.assertTrue(doc["recipe"]["regenerated_from"])
        raw = pm.serialize_manifest_bytes(doc)
        self.assertTrue(raw.endswith(b"\r\n"))
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))
        self.assertEqual(json.loads(raw.decode("utf-8")), doc)

        action_doc = pm.build_manifest(
            SOURCE_MANIFEST_PATH, PINNED_SOURCE_MANIFEST_SHA256, {},
            "action", Path("C:/dgps4-cache/analysis/video_prepared"),
            str(self.ffmpeg), str(self.ffprobe), 1, [rec(0, "copy", "transcode")],
            1.0, "2026-12-31T23:57:58Z",
        )
        # Policy "action" still reports intentional overrides as escalated and
        # does not add uniform720-only recipe keys.
        self.assertEqual(action_doc["summary"]["escalated"], 1)
        self.assertNotIn("uniform720_escalated_contract", action_doc["recipe"])
        self.assertNotIn("regenerated_from", action_doc["recipe"])


class PrepareMoviesCliPinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_wall_seconds_flag_pins_manifest_summary_value(self):
        args = pm.parse_args([
            "--policy", "uniform720",
            "--out-dir", "C:/dgps4-cache/analysis/video_prepared_720",
            "--generated-utc", "2026-12-31T23:57:58Z",
            "--wall-seconds", "14.341",
        ])
        self.assertEqual(args.wall_seconds, 14.341)
        self.assertEqual(args.generated_utc, "2026-12-31T23:57:58Z")
        self.assertEqual(args.policy, "uniform720")
        self.assertEqual(args.out_dir, "C:/dgps4-cache/analysis/video_prepared_720")
        self.assertIsNone(pm.parse_args([]).wall_seconds)

    def test_defaults_match_canonical_policy_and_protect_committed_manifest(self):
        args = pm.parse_args([])
        self.assertEqual(args.policy, "uniform720")
        self.assertTrue(
            Path(args.out_dir).as_posix().endswith("analysis/video_prepared_720")
        )
        self.assertEqual(
            Path(args.output_manifest).resolve(),
            (Path(args.out_dir) / "prepared_movies_manifest.json").resolve(),
        )
        self.assertNotEqual(
            Path(args.output_manifest).resolve(),
            (REPO_ROOT / "analysis" / "video" / "prepared_movies_manifest.json").resolve(),
        )
        self.assertIsNone(args.generated_utc)

    def test_wall_seconds_flag_rejects_negative_and_nan(self):
        for bad in ("-1", "nan", "inf"):
            with self.assertRaises(SystemExit) as ctx:
                pm.parse_args(["--wall-seconds", bad])
            self.assertEqual(ctx.exception.code, 2)

    def test_canonical_manifest_contains_pinned_wall_seconds(self):
        self.assertEqual(self.manifest["summary"]["wall_seconds"], 14.341)
        self.assertEqual(
            self.manifest["generated_utc"], "2026-12-31T23:57:58Z"
        )
        self.assertEqual(
            self.manifest["output"]["out_dir"],
            "C:/dgps4-cache/analysis/video_prepared_720",
        )


class PathAndMetaRulesTest(unittest.TestCase):
    def test_path_problem_rules(self):
        good = ["video/movie_00.mp4", "a/b/c", "video/movie_84.mp4"]
        for p in good:
            self.assertIsNone(bmp.path_problem(p), p)
        bad = [
            "Video/movie_00.mp4",
            "video/Movie_00.mp4",
            "/video/movie_00.mp4",
            "video//movie_00.mp4",
            "video/movie_00.mp4/",
            "video/./movie_00.mp4",
            "video/../movie_00.mp4",
            "video\\movie_00.mp4",
            "video/movie 00.mp4",
            "video/movie_00.",
            "video/con.mp4",
            "video/com1.mp4",
            "video/" + ("a" * 65) + ".mp4",
            "video/" + "/".join(["seg"] * 40),
            "ab",
            "",
        ]
        for p in bad:
            self.assertIsNotNone(bmp.path_problem(p), p)

    def test_build_fragment_entry_meta_shapes(self):
        base = {
            "index": 7,
            "category": "Event",
            "filename": "T_X.mp4",
            "action": "transcode",
            "output": {
                "bytes": 12345,
                "sha256": "a" * 64,
                "video_codec": "h264",
                "width": 1280,
                "height": 720,
                "duration": 1.5,
                "fps": "24/1",
                "has_audio": True,
                "audio_codec": "aac",
            },
        }
        e = bmp.build_fragment_entry(base)
        self.assertEqual(e["path"], "video/movie_07.mp4")
        self.assertEqual(e["meta"]["duration_ms"], 1500)
        self.assertEqual(e["meta"]["fps"], 24.0)
        self.assertEqual(e["meta"]["audio_codec"], "aac")
        self.assertEqual(e["raw_size"], 12345)

        no_audio = copy.deepcopy(base)
        no_audio["output"]["has_audio"] = False
        no_audio["output"].pop("audio_codec")
        no_audio["output"]["duration"] = 0.0001  # clamps duration_ms to >= 1
        e2 = bmp.build_fragment_entry(no_audio)
        self.assertEqual(e2["meta"]["duration_ms"], 1)
        self.assertFalse(e2["meta"]["has_audio"])
        self.assertNotIn("audio_codec", e2["meta"])

        bad_codec = copy.deepcopy(base)
        bad_codec["output"]["video_codec"] = "vp9"
        with self.assertRaises(ValueError):
            bmp.build_fragment_entry(bad_codec)

    def test_fps_number(self):
        self.assertEqual(bmp.fps_number("24/1"), 24.0)
        self.assertEqual(bmp.fps_number("30/1"), 30.0)
        self.assertEqual(bmp.fps_number("30000/1001"), 29.97003)
        for bad in ("0/1", "abc", None):
            with self.assertRaises(ValueError):
                bmp.fps_number(bad)


class BoxScanTest(unittest.TestCase):
    def _scan_bytes(self, data: bytes) -> dict:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "clip.mp4"
            p.write_bytes(data)
            return bmp.scan_mp4_layout(p)

    def test_faststart_and_ctts_detection(self):
        ftyp = box(b"ftyp", b"mp42" + struct.pack(">I", 0) + b"mp42mp41")
        moov = box(
            b"moov",
            trak_box(b"vide", ctts=True, sync_count=3) + trak_box(b"soun"),
        )
        mdat = box(b"mdat", b"\x00" * 64)
        fast = self._scan_bytes(ftyp + moov + mdat)
        self.assertIsNone(fast["error"])
        self.assertTrue(fast["faststart"])
        self.assertEqual(fast["top_level_boxes"], ["ftyp", "moov", "mdat"])
        self.assertTrue(fast["has_ctts"])
        self.assertTrue(fast["video_has_ctts"])
        self.assertEqual(fast["video_tracks"], 1)
        self.assertEqual(fast["audio_tracks"], 1)
        self.assertEqual(fast["video_sync_samples"], 3)

        slow = self._scan_bytes(ftyp + mdat + moov)
        self.assertIsNone(slow["error"])
        self.assertFalse(slow["faststart"])
        self.assertEqual(slow["top_level_boxes"], ["ftyp", "mdat", "moov"])

        clean = self._scan_bytes(
            ftyp + box(b"moov", trak_box(b"vide", ctts=False, sync_count=2)) + mdat
        )
        self.assertIsNone(clean["error"])
        self.assertTrue(clean["faststart"])
        self.assertFalse(clean["has_ctts"])
        self.assertFalse(clean["video_has_ctts"])
        self.assertEqual(clean["audio_tracks"], 0)
        self.assertEqual(clean["video_sync_samples"], 2)

    def test_truncated_and_invalid_boxes_report_error(self):
        ftyp = box(b"ftyp", b"mp42" + struct.pack(">I", 0) + b"mp42")
        trunc = self._scan_bytes(ftyp + b"\x00\x00\x00\x20mdat" + b"x")
        self.assertIsNotNone(trunc["error"])
        bad = self._scan_bytes(ftyp + struct.pack(">I4s", 4, b"mdat"))
        self.assertIsNotNone(bad["error"])

        trailing = self._scan_bytes(ftyp + b"\x01\x02\x03")
        self.assertIsNotNone(trailing["error"])


class FragmentNegativeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.fragment = load_committed()

    def _errs(self, mutate) -> list[str]:
        doc = copy.deepcopy(self.fragment)
        mutate(doc)
        return bmp.validate_fragment_doc(doc, self.manifest)

    def test_negative_cases_fail_validation(self):
        cases = [
            ("schema", lambda d: d.update(schema="dg.asset-fragment/2")),
            ("unknown_top", lambda d: d.update(extra=1)),
            ("entry_count", lambda d: d["entries"].pop()),
            ("duplicate_path", lambda d: d["entries"][1].update(path=d["entries"][0]["path"])),
            ("wrong_type", lambda d: d["entries"][0].update(type="audio")),
            ("wrong_storage", lambda d: d["entries"][0].update(storage="pack")),
            ("wrong_residency", lambda d: d["entries"][0].update(residency="preload")),
            ("wrong_format", lambda d: d["entries"][0].update(format="mkv")),
            ("bad_priority", lambda d: d["entries"][0].update(priority=999)),
            ("unknown_entry_field", lambda d: d["entries"][0].update(extra=1)),
            ("bad_sha", lambda d: d["entries"][0].update(sha256="0" * 64)),
            ("bad_size", lambda d: d["entries"][0].update(raw_size=1)),
            ("missing_meta_field", lambda d: d["entries"][0]["meta"].pop("duration_ms")),
            ("extra_meta_field", lambda d: d["entries"][0]["meta"].update(extra=1)),
            ("bad_container", lambda d: d["entries"][0]["meta"].update(container="mkv")),
            ("bad_video_codec", lambda d: d["entries"][0]["meta"].update(video_codec="vp9")),
            ("bad_width", lambda d: d["entries"][0]["meta"].update(width=0)),
            ("bad_duration", lambda d: d["entries"][0]["meta"].update(duration_ms=0)),
            ("bad_fps", lambda d: d["entries"][0]["meta"].update(fps=0)),
            ("audio_codec_on_silent", lambda d: d["entries"][51]["meta"].update(audio_codec="aac")),
            ("reordered", lambda d: d["entries"].reverse()),
            ("bad_source_scheme", lambda d: d["entries"][0].update(source="C:/abs/movie_00.mp4")),
        ]
        for name, mutate in cases:
            with self.subTest(name=name):
                errs = self._errs(mutate)
                self.assertTrue(errs, f"{name} unexpectedly validated")


class RealPayloadsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest, cls.fragment = load_committed()
        cls.out_dir = Path(cls.fragment["source_root"])
        if not (cls.out_dir / "movies").is_dir():
            raise unittest.SkipTest(f"prepared payload cache not present: {cls.out_dir}")

    def test_payload_hashes_and_sizes_match(self):
        errs = bmp.validate_fragment_doc(
            self.fragment, self.manifest, self.out_dir, check_payloads=True
        )
        self.assertEqual(errs, [])
        total = 0
        for entry in self.fragment["entries"]:
            path = self.out_dir / entry["source"]
            self.assertTrue(path.is_file(), path)
            self.assertEqual(path.stat().st_size, entry["raw_size"])
            self.assertEqual(sha256_file(path), entry["sha256"])
            total += entry["raw_size"]
        self.assertEqual(total, PINNED_TOTAL_OUTPUT_BYTES)


class FfmpegSyntheticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ffmpeg = bmp.discover_tool(
            None, ("DGPS4_FFMPEG", "FFMPEG_PATH"), ("ffmpeg.exe", "ffmpeg"),
            bmp.DEFAULT_CACHE,
        )
        cls.ffprobe = bmp.discover_tool(
            None, ("DGPS4_FFPROBE", "FFPROBE_PATH"), ("ffprobe.exe", "ffprobe"),
            bmp.DEFAULT_CACHE,
        )
        if not cls.ffmpeg or not cls.ffprobe:
            raise unittest.SkipTest("host ffmpeg/ffprobe not available")

    def _make_clip(self, tmp: Path) -> Path:
        out = tmp / "clip.mp4"
        cmd = [
            self.ffmpeg, "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=0.5",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=0.5",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "35",
            "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuv420p",
            "-g", "48", "-bf", "0",
            "-c:a", "aac", "-b:a", "64k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(out),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            self.skipTest(f"ffmpeg cannot generate synthetic clip: {proc.stderr[:300]}")
        return out

    def test_verify_one_accepts_valid_and_rejects_tampered_clip(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            source_dir = tmp / "src"
            out_dir = tmp / "out"
            (source_dir / "Event").mkdir(parents=True)
            (out_dir / "movies").mkdir(parents=True)
            clip = self._make_clip(tmp)
            src = source_dir / "Event" / "T_SYNTH.mp4"
            dst = out_dir / "movies" / "movie_00.mp4"
            src.write_bytes(clip.read_bytes())
            dst.write_bytes(clip.read_bytes())

            summary = bmp.summarize_probe(bmp.ffprobe_raw(self.ffprobe, dst))
            boxes = bmp.scan_mp4_layout(dst)
            v = summary["video"]
            a = summary["audio"]
            common = {
                "bytes": dst.stat().st_size,
                "sha256": sha256_file(dst),
                "width": v["width"],
                "height": v["height"],
                "video_codec": v["codec"],
                "profile": v["profile"],
                "level": v["level"],
                "pix_fmt": v["pix_fmt"],
                "fps": v["fps"],
                "nb_frames": v["nb_frames"],
                "duration": v["duration"],
                "faststart": boxes["faststart"],
                "has_ctts": boxes["has_ctts"],
                "has_audio": True,
                "audio_codec": a["codec"],
                "audio_profile": a["profile"],
                "audio_sample_rate": a["sample_rate"],
                "audio_channels": a["channels"],
                "audio_duration": a["duration"],
            }
            self.assertEqual(common["width"], 1280)
            self.assertEqual(common["height"], 720)
            self.assertEqual(common["video_codec"], "h264")
            self.assertEqual(common["profile"], "High")
            self.assertEqual(common["level"], 40)
            self.assertFalse(common["has_ctts"])
            self.assertEqual(common["fps"], "24/1")
            self.assertEqual(common["audio_codec"], "aac")
            self.assertEqual(common["audio_profile"], "LC")

            record = {
                "index": 0,
                "category": "Event",
                "filename": "T_SYNTH.mp4",
                "source_relpath": "Event/T_SYNTH.mp4",
                "output_relpath": "movies/movie_00.mp4",
                "action": "transcode",
                "input": dict(common),
                "output": {
                    **common,
                    "video_bit_rate": v["bit_rate"],
                    "audio_bit_rate": a["bit_rate"],
                },
            }
            errs, facts = bmp.verify_one(
                record, source_dir, out_dir, self.ffmpeg, self.ffprobe,
                check_decode=True, check_input=True,
            )
            self.assertEqual(errs, [])
            self.assertTrue(all(facts["checks"].values()), facts["checks"])
            self.assertEqual(facts["bytes"], common["bytes"])
            self.assertEqual(facts["sha256"], common["sha256"])

            ok, rc, err = bmp.decode_strict(self.ffmpeg, dst)
            self.assertTrue(ok, f"rc={rc} err={err}")

            # Recorded hash mismatch is detected.
            bad_rec = copy.deepcopy(record)
            bad_rec["output"]["sha256"] = "0" * 64
            errs, _ = bmp.verify_one(
                bad_rec, source_dir, out_dir, self.ffmpeg, self.ffprobe,
                check_decode=False, check_input=False,
            )
            self.assertTrue(any("sha256" in e for e in errs), errs)

            # Truncated payload fails box scan/hash/decode checks.
            data = dst.read_bytes()
            dst.write_bytes(data[: max(64, len(data) // 2)])
            ok, _, _ = bmp.decode_strict(self.ffmpeg, dst)
            self.assertFalse(ok)
            errs, facts = bmp.verify_one(
                record, source_dir, out_dir, self.ffmpeg, self.ffprobe,
                check_decode=True, check_input=False,
            )
            self.assertTrue(errs)
            self.assertFalse(facts["checks"]["decode"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
