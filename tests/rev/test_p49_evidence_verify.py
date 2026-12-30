#!/usr/bin/env python3
"""Synthetic unit tests for tools/rev/capture/verify_p49_evidence.py.

Everything here is synthetic: small generated PNGs in temporary directories,
no original game content is read or produced.  The tests build a minimal but
complete published-bundle fixture (manifest.json, trace.jsonl, result.json,
pre_run.json, scenario.dsl, <shot>.png.b64 + .sha256), then verify it and
tamper with one invariant at a time to prove each independent check fails
closed.

Run from the repository root:
  python tests/rev/test_p49_evidence_verify.py -v
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOOL_DIR = REPO / "tools" / "rev" / "capture"
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))
import verify_p49_evidence as vpe  # noqa: E402

DEFAULT_EXE_SHA = vpe.DEFAULT_EXE_SHA256
PNG_SIG = b"\x89PNG\r\n\x1a\n"


# --------------------------------------------------------------------------
# Synthetic PNG encoder (supports all five scanline filters)
# --------------------------------------------------------------------------
def _chunk(typ: bytes, body: bytes) -> bytes:
    crc = zlib.crc32(body, zlib.crc32(typ)) & 0xFFFFFFFF
    return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", crc)


def _paeth(a: int, b: int, c: int) -> int:
    pa = abs(b - c)
    pb = abs(a - c)
    pc = abs(a + b - 2 * c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def encode_png(width: int, height: int, pixels: bytes, color_type: int = 2,
               filter_mode: int = 0, extra_chunks: list[tuple[bytes, bytes]] | None = None) -> bytes:
    """Encode 8-bit RGB/RGBA pixels with a fixed or per-row cycling filter."""
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    if len(pixels) != stride * height:
        raise ValueError("pixel buffer size mismatch")
    prev = bytes(stride)
    raw = bytearray()
    for y in range(height):
        row = pixels[y * stride:(y + 1) * stride]
        ft = (filter_mode + y) % 5 if filter_mode >= 5 else filter_mode
        if ft == 0:
            out = row
        elif ft == 1:
            out = bytes((row[i] - (row[i - bpp] if i >= bpp else 0)) & 0xFF for i in range(stride))
        elif ft == 2:
            out = bytes((row[i] - prev[i]) & 0xFF for i in range(stride))
        elif ft == 3:
            out = bytes((row[i] - (((row[i - bpp] if i >= bpp else 0) + prev[i]) >> 1)) & 0xFF
                        for i in range(stride))
        else:
            out = bytes((row[i] - _paeth(row[i - bpp] if i >= bpp else 0, prev[i],
                                         prev[i - bpp] if i >= bpp else 0)) & 0xFF
                        for i in range(stride))
        raw.append(ft)
        raw.extend(out)
        prev = row
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    out = bytearray(PNG_SIG)
    out.extend(_chunk(b"IHDR", ihdr))
    for typ, body in (extra_chunks or []):
        out.extend(_chunk(typ, body))
    out.extend(_chunk(b"IDAT", zlib.compress(bytes(raw), 6)))
    out.extend(_chunk(b"IEND", b""))
    return bytes(out)


def make_pixels(width: int, height: int, seed: int, bpp: int = 3) -> bytes:
    buf = bytearray(width * height * bpp)
    for y in range(height):
        for x in range(width):
            i = (y * width + x) * bpp
            buf[i] = (seed * 17 + x * 9 + y * 3) % 256
            buf[i + 1] = (seed * 31 + x * 5 + y * 11) % 256
            buf[i + 2] = (seed * 53 + x * 13 + y * 7) % 256
            if bpp == 4:
                buf[i + 3] = 255
    return bytes(buf)


def canonical_pixel_sha(width: int, height: int, rgb: bytes) -> str:
    return hashlib.sha256(f"{width}x{height}:rgb8\n".encode("ascii") + rgb).hexdigest()


def expected_stats(width: int, height: int, rgb: bytes) -> dict:
    total = 0.0
    n = 0
    nonblack = 0
    colors = set()
    for y in range(0, height, 4):
        for x in range(0, width, 4):
            i = (y * width + x) * 3
            r, g, b = rgb[i], rgb[i + 1], rgb[i + 2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            total += luma
            n += 1
            if luma > 12.0:
                nonblack += 1
            colors.add(((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4))
    return {"mean_luma": round(total / n, 4), "nonblack_pct": round(100.0 * nonblack / n, 4),
            "color_classes": len(colors)}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# Synthetic bundle fixture
# --------------------------------------------------------------------------
class SyntheticBundle:
    """Builds a valid synthetic p49 evidence bundle in a temp directory."""

    def __init__(self, root: Path, screens: int = 7, width: int = 40, height: int = 30,
                 rgba_index: int = -1):
        self.root = root
        self.width = width
        self.height = height
        self.names = [f"{i + 1:02d}_screen_{chr(ord('a') + i)}" for i in range(screens)]
        self.raw_pngs: dict[str, bytes] = {}
        self.pixels: dict[str, bytes] = {}
        self.bpp: dict[str, int] = {}
        root.mkdir(parents=True, exist_ok=True)
        for i, name in enumerate(self.names):
            bpp = 4 if i == rgba_index else 3
            px = make_pixels(width, height, seed=10 + i * 7, bpp=bpp)
            self.pixels[name] = px
            self.bpp[name] = bpp
            self.raw_pngs[name] = encode_png(width, height, px, color_type=2 if bpp == 3 else 6,
                                             filter_mode=(i % 5))
        self.scenario = "# synthetic p49 fixture\nset args -d3d11 -AllowSoftwareRendering\n"
        self.result = {
            "schema": "dg.original.capture.result.v1", "status": "ok", "message": "",
            "scenario": str(root / "scenario.dsl"),
            "exe": r"C:\synthetic\game.exe",
            "launch_args": "-d3d11 -AllowSoftwareRendering -windowed -ResX=40 -ResY=30 -WinX=0 -WinY=0",
            "attach": False, "steps": 40, "failures": 0, "last_error": "",
            "elapsed_ms": 12345, "screens": list(self.names),
        }
        self.pre_run = {"userdata_dir": "C:/synthetic/userdata", "backup_dir": str(root / "backup"),
                        "files": [], "removed": [], "pristine_before_run": True}
        self.write()

    def rgb(self, name: str) -> bytes:
        px = self.pixels[name]
        if self.bpp[name] == 3:
            return px
        out = bytearray(self.width * self.height * 3)
        out[0::3] = px[0::4]
        out[1::3] = px[1::4]
        out[2::3] = px[2::4]
        return bytes(out)

    def write_trace(self, events: list[dict]) -> None:
        for i, ev in enumerate(events, 1):
            ev["seq"] = i
            ev.setdefault("schema", "dg.original.capture.v1")
        text = "".join(json.dumps(ev, separators=(",", ":")) + "\n" for ev in events)
        (self.root / "trace.jsonl").write_bytes(text.encode("utf-8"))

    def write_manifest(self) -> None:
        manifest = {
            "schema": "dg.original.capture.manifest.v2",
            "run": self.root.name,
            "partial": False,
            "run_screens_total": len(self.names),
            "scenario": self.scenario,
            "result": self.result,
            "max_png_bytes": 1048576,
            "screens": [],
            "pre_run_sha256": sha256((self.root / "pre_run.json").read_bytes()),
            "fresh_userdata_reset": json.loads((self.root / "pre_run.json").read_text(encoding="utf-8")),
            "scenario_sha256": sha256((self.root / "scenario.dsl").read_bytes()),
            "trace_sha256": sha256((self.root / "trace.jsonl").read_bytes()),
        }
        screens_dir = self.root / "screens"
        for name in self.names:
            sidecar = (self.root / f"{name}.png.b64")
            if sidecar.exists():
                data = base64.b64decode("".join(sidecar.read_text(encoding="ascii").split()))
                raw = data
                repacked = False
            else:
                raw = self.raw_pngs[name]
                data = raw
                repacked = False
            rgb = self.rgb(name)
            manifest["screens"].append({
                "name": name,
                "png": f"{name}.png",
                "stored_as": f"{name}.png.b64",
                "width": self.width,
                "height": self.height,
                "bytes": len(data),
                "sha256": sha256(data),
                "raw_bytes": len(raw),
                "raw_sha256": sha256(raw),
                "pixel_sha256": canonical_pixel_sha(self.width, self.height, rgb),
                "lossless_repack": repacked,
            })
        (self.root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                 encoding="utf-8")

    def write(self) -> None:
        (self.root / "scenario.dsl").write_text(self.scenario, encoding="utf-8", newline="\n")
        (self.root / "pre_run.json").write_text(json.dumps(self.pre_run, indent=2) + "\n",
                                                encoding="utf-8")
        (self.root / "result.json").write_text(json.dumps(self.result, indent=2) + "\n",
                                               encoding="utf-8")
        for name in self.names:
            data = self.raw_pngs[name]
            (self.root / f"{name}.png.b64").write_text(base64.b64encode(data).decode("ascii") + "\n",
                                                       encoding="ascii")
            (self.root / f"{name}.png.sha256").write_text(f"{sha256(data)}  {name}.png\n",
                                                          encoding="ascii")
        trace = [{"t_ms": 100, "event": "env", "host": "synthetic-host", "user": "tester",
                  "session": 2, "exe": r"C:\synthetic\game.exe", "exe_sha256": DEFAULT_EXE_SHA,
                  "attach": False},
                 {"t_ms": 110, "event": "set", "key": "args", "value": "-d3d11"},
                 {"t_ms": 120, "event": "coords", "width": self.width, "height": self.height},
                 {"t_ms": 200, "event": "launch", "pid": 4242,
                  "args": "-d3d11 -AllowSoftwareRendering -windowed -ResX=40 -ResY=30 -WinX=0 -WinY=0",
                  "exe_sha256": DEFAULT_EXE_SHA},
                 {"t_ms": 300, "event": "window_found", "hwnd": 1, "pid": 4242},
                 {"t_ms": 400, "event": "hover", "x": 10, "y": 10},
                 {"t_ms": 500, "event": "wait_screen", "sig": "x", "max_mad": 6, "mad": 1.0,
                  "ok": True}]
        t = 600
        for i, name in enumerate(self.names):
            rgb = self.rgb(name)
            st = expected_stats(self.width, self.height, rgb)
            data = self.raw_pngs[name]
            t += 100
            trace.append({"t_ms": t, "event": "click", "x": 5 + i, "y": 6, "button": "left"})
            t += 50
            trace.append({"t_ms": t, "event": "screenshot", "name": name,
                          "file": f"screens/{name}.png", "sha256": sha256(data),
                          "bytes": len(data), "width": self.width, "height": self.height,
                          "mean_luma": st["mean_luma"], "nonblack_pct": st["nonblack_pct"],
                          "color_classes": st["color_classes"]})
            t += 20
            trace.append({"t_ms": t, "event": "marker", "text": f"marker-{name}"})
        trace.append({"t_ms": t + 100, "event": "wait_color", "x": 1, "y": 1, "ok": True})
        trace.append({"t_ms": t + 150, "event": "marker", "text": "final-marker"})
        trace.append({"t_ms": t + 200, "event": "key", "key": "ENTER", "vk": 13, "hold_ms": 70})
        trace.append({"t_ms": t + 300, "event": "run_end", "status": "ok", "steps": 40,
                      "failures": 0, "elapsed_ms": 12345})
        self.write_trace(trace)
        self.write_manifest()

    # -- helpers for tamper tests -----------------------------------------
    def rewrite_screen(self, name: str, data: bytes, *, update_manifest: bool = True,
                       update_trace_raw: bool = True, update_pixel_sha: bool = True,
                       update_trace_stats: bool = True, allow_invalid: bool = False) -> None:
        """Replace a stored PNG and optionally keep manifest/trace fields in sync."""
        (self.root / f"{name}.png.b64").write_text(base64.b64encode(data).decode("ascii") + "\n",
                                                   encoding="ascii")
        (self.root / f"{name}.png.sha256").write_text(f"{sha256(data)}  {name}.png\n",
                                                      encoding="ascii")
        dec = st = None
        try:
            dec = vpe.decode_png(data)
        except vpe.PngError:
            if not allow_invalid:
                raise
        if dec is not None:
            rgb = vpe.rgb_pixels(dec)
            st = expected_stats(dec["width"], dec["height"], rgb)
        manifest = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        trace = [json.loads(line) for line in
                 (self.root / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
        for s in manifest["screens"]:
            if s["name"] != name:
                continue
            if update_manifest:
                s.update({"bytes": len(data), "sha256": sha256(data),
                          "raw_bytes": len(data), "raw_sha256": sha256(data)})
                if dec is not None:
                    s.update({"width": dec["width"], "height": dec["height"]})
            if update_pixel_sha and dec is not None:
                s["pixel_sha256"] = canonical_pixel_sha(dec["width"], dec["height"], rgb)
        for ev in trace:
            if ev.get("event") == "screenshot" and ev.get("name") == name:
                if update_trace_raw:
                    ev.update({"sha256": sha256(data), "bytes": len(data)})
                    if dec is not None:
                        ev.update({"width": dec["width"], "height": dec["height"]})
                if update_trace_stats and st is not None:
                    ev.update({"mean_luma": st["mean_luma"], "nonblack_pct": st["nonblack_pct"],
                               "color_classes": st["color_classes"]})
        text = "".join(json.dumps(ev, separators=(",", ":")) + "\n" for ev in trace)
        (self.root / "trace.jsonl").write_bytes(text.encode("utf-8"))
        manifest["trace_sha256"] = sha256((self.root / "trace.jsonl").read_bytes())
        (self.root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                 encoding="utf-8")

    def refresh_trace_hash(self) -> None:
        manifest = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        manifest["trace_sha256"] = sha256((self.root / "trace.jsonl").read_bytes())
        (self.root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                 encoding="utf-8")


class VerifyBundleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="p49_verify_")
        self.root = Path(self._tmp.name) / "bundle"
        self.b = SyntheticBundle(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assertError(self, report: dict, substring: str) -> None:
        self.assertFalse(report["ok"])
        self.assertTrue(any(substring in e for e in report["errors"]),
                        f"expected error containing {substring!r}, got {report['errors']}")

    def test_valid_bundle_passes_and_cli_returns_zero(self) -> None:
        rep = vpe.verify_bundle(self.root, min_screens=6, require=["04_screen_d", "final-marker"],
                                expect_exe_sha256=DEFAULT_EXE_SHA)
        self.assertTrue(rep["ok"], rep["errors"])
        s = rep["summary"]
        self.assertEqual(s["screens"], 7)
        self.assertEqual(s["distinct_pixel_digests"], 7)
        self.assertEqual(s["stats_checked"], 7)
        self.assertEqual(s["stats_mismatch"], 0)
        self.assertEqual(s["input_events"], 9)  # hover + 7 clicks + final ENTER
        self.assertGreaterEqual(s["sync_events"], 2)
        self.assertEqual(rep["required"]["missing"], [])
        self.assertEqual(rep["required"]["matched_as_markers"], ["final-marker"])
        self.assertEqual(rep["required"]["matched_as_screens"], ["04_screen_d"])
        self.assertEqual(s["launch_events"], 1)
        self.assertEqual(s["attach_events"], 0)
        # All five scanline filter types are exercised across the fixture.
        seen = set()
        for row in rep["screens"]:
            self.assertTrue(row["ok"])
            seen.update(i for i, n in enumerate(row["filter_counts"]) if n)
        self.assertEqual(seen, {0, 1, 2, 3, 4})
        out = Path(self._tmp.name) / "report.json"
        buf = io.StringIO()
        old_stdout = sys.stdout
        try:
            sys.stdout = buf
            rc = vpe.main(["verify", str(self.root), "--require", "04_screen_d,final-marker",
                           "--json-out", str(out), "--quiet"])
        finally:
            sys.stdout = old_stdout
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertTrue(json.loads(out.read_text(encoding="utf-8"))["ok"])

    def test_rgba_alpha_is_ignored_in_pixel_digest(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="p49_rgba_")
        try:
            root = Path(tmp.name) / "bundle"
            b = SyntheticBundle(root, screens=6, rgba_index=2)
            rep = vpe.verify_bundle(root)
            self.assertTrue(rep["ok"], rep["errors"])
            self.assertEqual(rep["screens"][2]["bpp"], 4)
            self.assertTrue(vpe.verify_bundle(root, require=[], min_screens=6)["ok"])
        finally:
            tmp.cleanup()

    def test_tamper_pixel_without_pixel_sha_is_caught(self) -> None:
        name = self.b.names[0]
        px = bytearray(self.b.rgb(name))
        px[0] ^= 0xFF
        new_png = encode_png(self.b.width, self.b.height, bytes(px), color_type=2)
        self.b.rewrite_screen(name, new_png, update_pixel_sha=False, update_trace_stats=False)
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "recomputed pixel_sha256 != manifest.pixel_sha256")

    def test_tamper_pixels_and_pixel_sha_without_trace_stats_is_caught(self) -> None:
        name = self.b.names[0]
        px = bytearray(self.b.rgb(name))
        for i in range(0, len(px), 3):
            px[i] ^= 0xFF
            px[i + 1] ^= 0x7F
        new_png = encode_png(self.b.width, self.b.height, bytes(px), color_type=2)
        self.b.rewrite_screen(name, new_png, update_pixel_sha=True, update_trace_stats=False)
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "decoded mean_luma")

    def test_tamper_trace_content_is_caught(self) -> None:
        trace_path = self.root / "trace.jsonl"
        trace_path.write_text(trace_path.read_text(encoding="utf-8").replace("final-marker", "evil-marker"),
                              encoding="utf-8", newline="\n")
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "trace.jsonl sha256 != manifest.trace_sha256")

    def test_tamper_pre_run_hash_is_caught(self) -> None:
        pre = self.root / "pre_run.json"
        pre.write_text(pre.read_text(encoding="utf-8").replace("synthetic", "changed"), encoding="utf-8")
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "pre_run.json sha256 != manifest.pre_run_sha256")

    def test_tamper_scenario_hash_is_caught(self) -> None:
        scen = self.root / "scenario.dsl"
        scen.write_text(scen.read_text(encoding="utf-8") + "# extra\n", encoding="utf-8", newline="\n")
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "scenario.dsl sha256 != manifest.scenario_sha256")

    def test_attach_event_or_missing_launch_is_caught(self) -> None:
        trace_path = self.root / "trace.jsonl"
        events = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
        events[3]["event"] = "attach"
        self.b.write_trace(events)
        self.b.refresh_trace_hash()
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "expected exactly 1 launch event")
        self.assertError(rep, "attach event present")

    def test_missing_warp_flag_is_caught(self) -> None:
        trace_path = self.root / "trace.jsonl"
        events = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
        events[3]["args"] = "-windowed -ResX=40 -ResY=30"
        self.b.write_trace(events)
        self.b.refresh_trace_hash()
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "launch.args missing -d3d11")
        self.assertError(rep, "launch.args missing -AllowSoftwareRendering")

    def test_duplicate_pixel_digests_are_caught(self) -> None:
        a, b = self.b.names[0], self.b.names[1]
        png_a = self.b.raw_pngs[a]
        self.b.rewrite_screen(b, png_a)
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "duplicate pixel digest")

    def test_oversize_png_is_caught_even_when_hashes_match(self) -> None:
        name = self.b.names[0]
        raw = self.b.rgb(name)
        big = encode_png(self.b.width, self.b.height, raw, color_type=2,
                         extra_chunks=[(b"tEXt", b"pad\x00" + b"A" * (1024 * 1024 + 10))])
        self.b.rewrite_screen(name, big)
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "exceeds 1 MiB")

    def test_png_crc_corruption_and_trailing_bytes_are_caught(self) -> None:
        name = self.b.names[0]
        data = bytearray(self.b.raw_pngs[name])
        idat = data.find(b"IDAT")
        data[idat + 4] ^= 0xFF
        self.b.rewrite_screen(name, bytes(data), allow_invalid=True)
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "CRC mismatch")
        # Restore validity, then append trailing bytes after IEND.
        data = self.b.raw_pngs[name] + b"TRAILING"
        self.b.rewrite_screen(name, data, allow_invalid=True)
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "trailing bytes after IEND")

    def test_required_label_min_screens_and_bad_exe_sha_are_caught(self) -> None:
        rep = vpe.verify_bundle(self.root, require=["no-such-screen"])
        self.assertError(rep, "missing required screens/labels")
        rep = vpe.verify_bundle(self.root, min_screens=8)
        self.assertError(rep, "only 7 screens (< required 8)")
        rep = vpe.verify_bundle(self.root, expect_exe_sha256="0" * 64)
        self.assertError(rep, "env.exe_sha256")
        rep = vpe.verify_bundle(self.root, expect_exe_sha256="")
        self.assertTrue(rep["ok"], rep["errors"])

    def test_missing_b64_and_too_few_inputs_are_caught(self) -> None:
        (self.root / f"{self.b.names[0]}.png.b64").unlink()
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "missing")
        self.b.write()
        trace_path = self.root / "trace.jsonl"
        events = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines()]
        for ev in events:
            if ev.get("event") == "click":
                ev["event"] = "sleep"
        self.b.write_trace(events)
        self.b.refresh_trace_hash()
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "too few input events")

    def test_stray_b64_and_result_screens_order_are_caught(self) -> None:
        stray = self.root / "zz_stray.png.b64"
        stray.write_text(base64.b64encode(b"junk").decode("ascii") + "\n", encoding="ascii")
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "stray base64 file not listed in manifest: zz_stray.png.b64")
        stray.unlink()
        result_path = self.root / "result.json"
        result = json.loads(result_path.read_text(encoding="utf-8"))
        result["screens"] = list(reversed(result["screens"]))
        result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        manifest = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        manifest["result"] = result
        (self.root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        rep = vpe.verify_bundle(self.root)
        self.assertError(rep, "result.json screens")

    def test_partial_publish_omitted_ledger(self) -> None:
        manifest = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
        dropped = manifest["screens"].pop(2)
        (self.root / f"{dropped['name']}.png.b64").unlink()
        (self.root / f"{dropped['name']}.png.sha256").unlink()
        manifest["partial"] = True
        manifest["omitted_screens"] = [{"name": dropped["name"], "bytes": dropped["raw_bytes"],
                                        "sha256": dropped["raw_sha256"],
                                        "width": dropped["width"], "height": dropped["height"]}]
        (self.root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        rep = vpe.verify_bundle(self.root, min_screens=6)
        self.assertTrue(rep["ok"], rep["errors"])
        manifest["omitted_screens"][0]["sha256"] = "f" * 64
        (self.root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        rep = vpe.verify_bundle(self.root, min_screens=6)
        self.assertError(rep, "ledger sha256/bytes != trace screenshot event")

    def test_sig_check_pass_and_mislabel(self) -> None:
        sigs = Path(self._tmp.name) / "sigs"
        sigs.mkdir()
        loaded = vpe.load_screens(self.root)
        for name, sig_name in ((self.b.names[0], "ref_a"), (self.b.names[1], "ref_b")):
            scr = loaded[name]
            g = vpe.luma_grid(scr["width"], scr["height"], scr["rgb"])
            (sigs / f"{sig_name}.sig").write_text("16 9\n" + " ".join(map(str, g)) + "\n",
                                                  encoding="ascii")
        expect = {self.b.names[0]: ["ref_a"], self.b.names[1]: ["ref_b"]}
        rep = vpe.sig_check(self.root, sigs, expect=expect, max_mad=5.0)
        self.assertTrue(rep["ok"], rep["errors"])
        expect_bad = {self.b.names[0]: ["ref_b"]}
        rep = vpe.sig_check(self.root, sigs, expect=expect_bad, max_mad=5.0)
        self.assertFalse(rep["ok"])
        self.assertFalse(rep["screens"][0]["expect_pass"])
        self.assertIn("ref_b", rep["errors"][0])
        # Missing reference signature fails closed.
        rep = vpe.sig_check(self.root, sigs, expect={self.b.names[0]: ["no_such_sig"]})
        self.assertFalse(rep["ok"])
        self.assertIn("not found", rep["errors"][0])

    def test_compare_bundle_against_raw_run(self) -> None:
        raw = Path(self._tmp.name) / "rawrun"
        (raw / "screens").mkdir(parents=True)
        for name in self.b.names:
            (raw / "screens" / f"{name}.png").write_bytes(self.b.raw_pngs[name])
        rep = vpe.compare_sources(self.root, raw)
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertEqual(rep["common_screens"], 7)
        self.assertEqual(rep["pixel_identical"], 7)
        self.assertEqual(rep["summary"]["max_luma_grid_mad"], 0.0)
        self.assertEqual(rep["summary"]["min_identical_pixel_pct"], 100.0)
        # Mutate one raw screen: comparison still succeeds but reports the diff.
        px = bytearray(self.b.rgb(self.b.names[0]))
        for i in range(0, len(px), 3):
            px[i] = 255 - px[i]
        (raw / "screens" / f"{self.b.names[0]}.png").write_bytes(
            encode_png(self.b.width, self.b.height, bytes(px), color_type=2))
        rep = vpe.compare_sources(self.root, raw)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["pixel_identical"], 6)
        row = next(r for r in rep["screens"] if r["name"] == self.b.names[0])
        self.assertFalse(row["pixel_equal"])
        self.assertGreater(row["luma_grid_mad"], 0.0)
        self.assertGreater(row["mean_abs_diff"], 0.0)
        self.assertLess(row["identical_pixel_pct"], 100.0)
        # A missing screen and an excessive MAD threshold fail closed.
        (raw / "screens" / f"{self.b.names[-1]}.png").unlink()
        rep = vpe.compare_sources(self.root, raw)
        self.assertFalse(rep["ok"])
        self.assertTrue(any("screens only in A" in e for e in rep["errors"]))
        rep = vpe.compare_sources(self.root, raw, max_grid_mad=0.0)
        self.assertFalse(rep["ok"])


class PngDecoderTests(unittest.TestCase):
    def test_roundtrip_all_filters_and_stats(self) -> None:
        w, h = 21, 13
        px = make_pixels(w, h, seed=99)
        for mode in range(6):
            data = encode_png(w, h, px, color_type=2, filter_mode=mode)
            dec = vpe.decode_png(data)
            self.assertEqual((dec["width"], dec["height"], dec["bpp"]), (w, h, 3))
            self.assertEqual(dec["pixels"], px)
            self.assertEqual(vpe.pixel_sha256(w, h, dec["pixels"]),
                             canonical_pixel_sha(w, h, px))
        rgba = make_pixels(w, h, seed=5, bpp=4)
        dec = vpe.decode_png(encode_png(w, h, rgba, color_type=6, filter_mode=5))
        self.assertEqual(dec["bpp"], 4)
        expected_rgb = bytearray(w * h * 3)
        expected_rgb[0::3] = rgba[0::4]
        expected_rgb[1::3] = rgba[1::4]
        expected_rgb[2::3] = rgba[2::4]
        self.assertEqual(vpe.rgb_pixels(dec), bytes(expected_rgb))
        st = vpe.frame_stats(w, h, px)
        exp = expected_stats(w, h, px)
        self.assertEqual(round(st["mean_luma"], 4), exp["mean_luma"])
        self.assertEqual(round(st["nonblack_pct"], 4), exp["nonblack_pct"])
        self.assertEqual(st["color_classes"], exp["color_classes"])

    def test_decoder_rejects_bad_pngs(self) -> None:
        w, h = 8, 6
        px = make_pixels(w, h, seed=3)
        good = encode_png(w, h, px)
        bad_cases = [
            b"not a png at all",
            good[:20],  # truncated
            good + b"x",  # trailing byte
            b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 0) + b"IEND" + b"\x00\x00\x00\x00",  # no IHDR
        ]
        for data in bad_cases:
            with self.assertRaises(vpe.PngError):
                vpe.decode_png(data)
        # Wrong bit depth in IHDR (with valid CRC) is rejected.
        ihdr = struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0)
        bad = PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IEND", b"")
        with self.assertRaises(vpe.PngError):
            vpe.decode_png(bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
