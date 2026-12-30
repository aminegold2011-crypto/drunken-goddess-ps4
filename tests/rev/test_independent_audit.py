#!/usr/bin/env python3
"""Self-tests for tools/rev/capture/independent_audit.py (agent-42, p49 helper).

Pure stdlib (unittest + zlib PNG synthesis). Builds synthetic runs/bundles in
a temporary directory so it never needs the original game or a live VM.

Run: python -m unittest tests.rev.test_independent_audit -v
 or: python tests/rev/test_independent_audit.py
"""
from __future__ import annotations

import base64
import hashlib
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "rev" / "capture"))
import independent_audit as ia  # noqa: E402

EXE_SHA = ia.EXPECTED_EXE_SHA


def make_png(width: int, height: int, rgb: bytes, color_type: int = 2,
             with_alpha: bool = False, filter_type: int = 0) -> bytes:
    """Encode an 8-bit PNG with one IDAT chunk (filter 0 or Sub=1)."""
    if color_type == 2:
        ch = 3
        raw_px = rgb
    elif color_type == 6:
        ch = 4
        raw_px = bytearray()
        for i in range(0, len(rgb), 3):
            raw_px += rgb[i:i + 3] + b"\xff"
        raw_px = bytes(raw_px)
    else:
        raise ValueError(color_type)
    stride = width * ch
    bpp = ch
    rows = bytearray()
    prev = bytearray(stride)
    for y in range(height):
        line = bytearray(raw_px[y * stride:(y + 1) * stride])
        if filter_type == 0:
            rows += b"\x00" + line
        elif filter_type == 1:
            enc = bytearray(line)
            for i in range(stride - 1, bpp - 1, -1):
                enc[i] = (line[i] - line[i - bpp]) & 0xFF
            rows += b"\x01" + enc
        elif filter_type == 2:
            enc = bytearray((line[i] - prev[i]) & 0xFF for i in range(stride))
            rows += b"\x02" + enc
        else:
            raise ValueError(filter_type)
        prev = line

    def chunk(typ: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(typ + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + typ + body + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


def solid(width: int, height: int, r: int, g: int, b: int) -> bytes:
    return bytes((r, g, b)) * (width * height)


def gradient(width: int, height: int, seed: int = 0) -> bytes:
    out = bytearray()
    for y in range(height):
        for x in range(width):
            out += bytes(((x * 7 + seed) & 0xFF, (y * 5 + seed * 3) & 0xFF,
                          ((x + y) * 3 + seed * 11) & 0xFF))
    return bytes(out)


class TestPngDecode(unittest.TestCase):
    def test_rgb_matches_input_all_filters(self):
        w, h = 13, 7
        rgb = gradient(w, h, 5)
        for ft in (0, 1, 2):
            dec = ia.decode_png(make_png(w, h, rgb, 2, filter_type=ft))
            self.assertEqual((dec["width"], dec["height"]), (w, h))
            self.assertEqual(dec["rgb"], rgb, f"filter {ft}")

    def test_rgba_strips_alpha(self):
        w, h = 9, 4
        rgb = gradient(w, h, 1)
        dec = ia.decode_png(make_png(w, h, rgb, 6))
        self.assertEqual(dec["rgb"], rgb)

    def test_bad_crc_rejected(self):
        png = bytearray(make_png(4, 4, solid(4, 4, 10, 20, 30)))
        png[-5] ^= 0xFF  # inside IEND CRC
        with self.assertRaises(ValueError):
            ia.decode_png(bytes(png))

    def test_truncated_rejected(self):
        png = make_png(4, 4, solid(4, 4, 10, 20, 30))
        with self.assertRaises(ValueError):
            ia.decode_png(png[:-12])

    def test_pixel_digest_definition(self):
        rgb = solid(3, 2, 1, 2, 3)
        png = make_png(3, 2, rgb)
        dec = ia.decode_png(png)
        want = hashlib.sha256(b"3x2:rgb8\n" + rgb).hexdigest()
        self.assertEqual(ia.canonical_pixel_sha256(3, 2, dec["rgb"]), want)


class TestMetrics(unittest.TestCase):
    def test_worker_metrics_match_csharp_formula(self):
        # 8x8: stride-4 samples pixels (0,0),(4,0),(0,4),(4,4)
        w = h = 8
        rgb = bytearray(w * h * 3)
        samples = {
            (0, 0): (100, 150, 200),
            (4, 0): (0, 0, 0),
            (0, 4): (20, 20, 20),
            (4, 4): (255, 255, 255),
        }
        for (x, y), (r, g, b) in samples.items():
            i = (y * w + x) * 3
            rgb[i:i + 3] = bytes((r, g, b))
        m = ia.worker_frame_metrics(bytes(rgb), w, h)
        lumas = [0.299 * r + 0.587 * g + 0.114 * b for r, g, b in samples.values()]
        self.assertAlmostEqual(m["trace_mean_luma"], round(sum(lumas) / 4, 4), places=4)
        nonblack = sum(1 for lo in lumas if lo > 12.0)
        self.assertAlmostEqual(m["trace_nonblack_pct"], round(100.0 * nonblack / 4, 4), places=4)
        buckets = {((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4) for r, g, b in samples.values()}
        self.assertEqual(m["trace_color_classes"], len(buckets))

    def test_sig_grid_round_trips_with_sig_file(self):
        w, h = 160, 90
        rgb = gradient(w, h, 2)
        g = ia.sig_grid(rgb, w, h)
        self.assertEqual(len(g), 144)
        self.assertTrue(all(isinstance(v, int) and 0 <= v <= 255 for v in g))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.sig"
            p.write_text(f"{ia.GRID_W} {ia.GRID_H}\n" + " ".join(str(v) for v in g) + "\n")
            self.assertEqual(ia.load_sig(p), g)


class TestAuditAndLabels(unittest.TestCase):
    def _make_run(self, root: Path, n_screens: int = 3):
        w, h = 32, 18
        screens = {}
        events = []
        seq = 0

        def add(ev):
            nonlocal seq
            seq += 1
            ev = dict(ev)
            ev["seq"] = seq
            ev["t_ms"] = seq * 10
            ev["schema"] = ia.TRACE_SCHEMA
            events.append(ev)

        add({"event": "env", "exe_sha256": EXE_SHA})
        add({"event": "launch", "exe_sha256": EXE_SHA,
             "args": "-d3d11 -AllowSoftwareRendering -windowed -ResX=32 -ResY=18"})
        (root / "screens").mkdir(parents=True, exist_ok=True)
        for i in range(n_screens):
            rgb = gradient(w, h, i * 40)
            png = make_png(w, h, rgb)
            name = f"{i + 1:02d}_shot{i}"
            (root / "screens" / f"{name}.png").write_bytes(png)
            dec = ia.decode_png(png)
            m = ia.worker_frame_metrics(dec["rgb"], w, h)
            sha = hashlib.sha256(png).hexdigest()
            add({"event": "click", "x": 5, "y": 5, "ok": True})
            add({"event": "key", "key": "ENTER"})
            add({"event": "wait_screen", "ok": True, "sig": "x"})
            add({"event": "screenshot", "name": name, "sha256": sha, "bytes": len(png),
                 "width": w, "height": h, **m})
            screens[name] = {"png": png, "rgb": rgb, "sha": sha, "m": m}
        add({"event": "kill"})
        add({"event": "run_end", "status": "ok"})
        (root / "trace.jsonl").write_text("\n".join(json.dumps(e) for e in events) + "\n")
        result = {"schema": "dg.original.capture.result.v1", "status": "ok", "failures": 0,
                  "attach": False, "screens": list(screens),
                  "launch_args": "-d3d11 -AllowSoftwareRendering -windowed -ResX=32 -ResY=18"}
        (root / "result.json").write_text(json.dumps(result))
        return screens, events, result

    def _publish(self, root: Path, run: Path, screens, events, result):
        """Publish a run dir into a manifest bundle with wrapped base64."""
        root.mkdir(parents=True, exist_ok=True)
        trace_b = (run / "trace.jsonl").read_bytes()
        scenario = "set args -d3d11 -AllowSoftwareRendering -windowed\nlaunch\n"
        # Write bytes deliberately: text-mode write_text() on Windows rewrites
        # LF to CRLF, which would invalidate the hashes recorded below (the
        # same newline-normalisation defect found on the owner's pre_run.json).
        (root / "scenario.dsl").write_bytes(scenario.encode("utf-8"))
        (root / "trace.jsonl").write_bytes(trace_b)
        pre_run = '{\n  "userdata_dir": "x"\n}\n'
        (root / "pre_run.json").write_bytes(pre_run.encode("utf-8"))
        (root / "result.json").write_text(json.dumps(result))
        m_screens = []
        for name, sc in screens.items():
            b64 = base64.b64encode(sc["png"]).decode("ascii")
            wrapped = "\n".join(b64[i:i + 60] for i in range(0, len(b64), 60)) + "\n"
            (root / f"{name}.png.b64").write_text(wrapped)
            (root / f"{name}.png.sha256").write_text(f"{sc['sha']}  {name}.png\n")
            dec = ia.decode_png(sc["png"])
            m_screens.append({
                "name": name, "png": f"{name}.png", "stored_as": f"{name}.png.b64",
                "sha256": sc["sha"], "bytes": len(sc["png"]), "width": 32, "height": 18,
                "raw_sha256": sc["sha"], "raw_bytes": len(sc["png"]),
                "pixel_sha256": ia.canonical_pixel_sha256(32, 18, dec["rgb"]),
                "lossless_repack": False,
            })
        manifest = {
            "schema": ia.MANIFEST_SCHEMA,
            "trace_sha256": hashlib.sha256(trace_b).hexdigest(),
            "scenario_sha256": hashlib.sha256(scenario.encode()).hexdigest(),
            "scenario": scenario,
            "pre_run_sha256": hashlib.sha256(pre_run.encode()).hexdigest(),
            "result": result,
            "run_screens_total": len(m_screens),
            "partial": False,
            "omitted_screens": [],
            "screens": m_screens,
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2))
        return root

    def test_run_and_bundle_audit_pass(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            run = td / "run"
            screens, events, result = self._make_run(run)
            rc, rep = ia.audit(run)
            self.assertEqual(rc, 0, rep["errors"])
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["screens"], 3)
            self.assertEqual(rep["distinct_pixel_digests"], 3)
            bundle = self._publish(td / "bundle", run, screens, events, result)
            rc, rep = ia.audit(bundle)
            self.assertEqual(rc, 0, rep["errors"])

    def test_bundle_detects_tampering(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            run = td / "run"
            screens, events, result = self._make_run(run)
            bundle = self._publish(td / "bundle", run, screens, events, result)
            # 1) pre_run_sha256 mismatch (the exact defect seen on agent-37's bundle)
            (bundle / "pre_run.json").write_bytes(b'{"userdata_dir":"x"}\n')
            rc, rep = ia.audit(bundle)
            self.assertEqual(rc, 1)
            self.assertTrue(any("pre_run_sha256" in e for e in rep["errors"]))
            # restore and flip a base64 payload byte
            self._publish(bundle, run, screens, events, result)
            first = sorted(bundle.glob("*.png.b64"))[0]
            txt = first.read_text()
            flipped = txt[:10] + ("A" if txt[10] != "A" else "B") + txt[11:]
            first.write_text(flipped)
            rc, rep = ia.audit(bundle)
            self.assertEqual(rc, 1)
            self.assertTrue(any("sha256" in e or "decode" in e for e in rep["errors"]))

    def test_compare_and_labels(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            a, b = td / "a", td / "b"
            sa, _, _ = self._make_run(a)
            sb, _, _ = self._make_run(b)
            rc, rep = ia.compare(a, b)
            self.assertEqual(rc, 0, rep["errors"])
            self.assertEqual(rep["exact_rgb_equal_screens"], 3)
            self.assertEqual(rep["max_luma_mad"], 0)
            # labels: build sigs from the same gradients under different names
            sigs = td / "sigs"
            sigs.mkdir()
            names = sorted(sa)
            for name, sc in sa.items():
                dec = ia.decode_png(sc["png"])
                g = ia.sig_grid(dec["rgb"], dec["width"], dec["height"])
                (sigs / f"{name[3:]}.sig").write_text(
                    f"{ia.GRID_W} {ia.GRID_H}\n" + " ".join(str(v) for v in g) + "\n")
            rc, rep = ia.labels(a, sigs, {}, 0.0, ref_shot=names[0])
            self.assertEqual(rc, 0, rep["errors"])
            self.assertEqual(rep["labels_ok"], 3)
            self.assertEqual(rep["rows"][0]["mad_vs_ref"], 0.0)
            # force a wrong mapping -> mismatch with exit code 1
            rc, rep = ia.labels(a, sigs, {names[0]: names[1][3:]}, 1.0)
            self.assertEqual(rc, 1)
            self.assertEqual(rep["labels_failed"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
