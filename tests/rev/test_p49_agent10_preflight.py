#!/usr/bin/env python3
"""Unit tests for tools/rev/capture/p49_agent10_preflight.py (p49 helper agent-10).

Synthetic fixtures only (no game files): signature grids, generated PNGs and
mini DSL scenarios.
"""
from __future__ import annotations

import base64
import contextlib
import importlib.util
import io
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

TOOL = (Path(__file__).resolve().parents[2] / "tools" / "rev" / "capture"
        / "p49_agent10_preflight.py")


def _load_tool():
    spec = importlib.util.spec_from_file_location("p49_agent10_preflight", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load_tool()


def make_sig(name: str, grid: list[int]) -> dict:
    return {"cols": 16, "rows": 9, "grid": list(grid), "path": name + ".sig"}


def png_chunk(ctype: bytes, body: bytes) -> bytes:
    crc = zlib.crc32(ctype + body) & 0xFFFFFFFF
    return struct.pack(">I", len(body)) + ctype + body + struct.pack(">I", crc)


def make_png(width: int, height: int, rows_rgb: list[bytes], color_type: int = 2,
             bit_depth: int = 8, filter_type: int = 0) -> bytes:
    """Build a non-interlaced 8-bit PNG. rows_rgb = raw scanline bytes (no
    filter byte). filter_type 0 = None."""
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    stride = width * ch
    raw = bytearray()
    for row in rows_rgb:
        assert len(row) == stride
        if filter_type == 0:
            raw.append(0)
            raw.extend(row)
        elif filter_type == 1:  # Sub: first pixel literal, rest delta
            raw.append(1)
            out = bytearray(stride)
            for i in range(stride):
                left = row[i - ch] if i >= ch else 0
                out[i] = (row[i] - left) & 0xFF
            raw.extend(out)
        else:
            raise ValueError(filter_type)
    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr)
            + png_chunk(b"IDAT", zlib.compress(bytes(raw)))
            + png_chunk(b"IEND", b""))


def png_from_grid(grid: list[int], color_type: int = 2) -> bytes:
    """16x9 PNG whose luma grid equals `grid` (one pixel per cell)."""
    rows = []
    for r in range(9):
        row = bytearray()
        for c in range(16):
            v = grid[r * 16 + c]
            if color_type == 2:
                row += bytes((v, v, v))
            elif color_type == 6:
                row += bytes((v, v, v, 255))
            elif color_type == 0:
                row.append(v)
            elif color_type == 4:
                row += bytes((v, 255))
        rows.append(bytes(row))
    return make_png(16, 9, rows, color_type=color_type)


BASE_SCENARIO = """\
set args -d3d11 -AllowSoftwareRendering -windowed -ResX=1024 -ResY=576 -WinX=0 -WinY=0
coords 1024 576
launch
wait-window 120000
"""


class TestSignatures(unittest.TestCase):
    def test_read_sig_and_mad(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "a.sig"
            vals = [10] * 144
            p.write_text("16 9\n" + " ".join(map(str, vals)) + "\n", encoding="ascii")
            sig = mod.read_sig(p)
            self.assertEqual(sig["cols"], 16)
            self.assertEqual(sig["rows"], 9)
            self.assertEqual(len(sig["grid"]), 144)
            self.assertEqual(mod.mad(vals, [12] * 144), 2.0)

    def test_read_sig_rejects_bad(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.sig"
            p.write_text("16 9\n1 2 3\n", encoding="ascii")
            with self.assertRaises(ValueError):
                mod.read_sig(p)
            p.write_text("8 9\n" + " ".join(["1"] * 72) + "\n", encoding="ascii")
            with self.assertRaises(ValueError):
                mod.read_sig(p)

    def test_audit_signatures_ambiguous_and_identical(self):
        sigs = {
            "a": make_sig("a", [100] * 144),
            "b": make_sig("b", [100] * 143 + [104]),  # MAD 4/144 = 0.0278
            "c": make_sig("c", [200] * 144),
            "d": make_sig("d", [60] * 144),
        }
        rep = mod.audit_signatures(sigs, ambiguity_mad=6.0)
        self.assertEqual(rep["sig_count"], 4)
        self.assertEqual(rep["ambiguous_pair_count"], 1)
        self.assertEqual(rep["ambiguous_pairs"][0]["a"], "a")
        self.assertEqual(rep["ambiguous_pairs"][0]["b"], "b")
        self.assertEqual(rep["identical_pairs"], [])
        self.assertTrue(rep["nearest_neighbors"]["c"]["below_ambiguity"] is False)

        sigs["e"] = make_sig("e", [100] * 144)
        rep2 = mod.audit_signatures(sigs, ambiguity_mad=6.0)
        self.assertEqual(len(rep2["identical_pairs"]), 1)
        self.assertEqual(set(rep2["identical_pairs"][0]), {"a", "e"})


class TestDslParser(unittest.TestCase):
    def test_tokenize_quotes(self):
        self.assertEqual(mod.tokenize('log "hello world" tail'), ["log", "hello world", "tail"])
        self.assertEqual(mod.tokenize("  wait-screen\tsigs/a.sig 100 5 optional "),
                         ["wait-screen", "sigs/a.sig", "100", "5", "optional"])

    def test_unknown_ops_and_arity(self):
        text = "set args -d3d11\nbogusop 1 2\nwait-screen\nshot\n"
        steps, errors = mod.parse_scenario(text)
        kinds = [e["kind"] for e in errors]
        self.assertEqual(kinds.count("unknown_op"), 1)
        self.assertEqual(kinds.count("bad_arity"), 2)  # wait-screen and shot need args
        self.assertEqual([s["op"] for s in steps], ["set"])

    def test_fragmented_file_detected(self):
        text = "\n".join("wait-screen sigs/a.sig 1000 5")  # one char per line
        steps, errors = mod.parse_scenario(text)
        self.assertEqual(steps, [])
        self.assertTrue(any(e["kind"] == "malformed_fragmented_dsl" for e in errors))
        self.assertGreater(errors[-1]["detail"].count("character"), 0)


class TestPreflightScenario(unittest.TestCase):
    def setUp(self):
        self.sigs = {
            "a": make_sig("a", [10] * 144),
            "b": make_sig("b", [120] * 144),
            "c": make_sig("c", [240] * 144),
        }

    def test_verdicts_and_open_loop(self):
        text = BASE_SCENARIO + """\
wait-screen sigs/a.sig 1000 5
shot 01_verified
sclick 10 10
shot 02_stale
wait-screen sigs/b.sig 1000 5 optional
shot 03_soft
sclick 20 20
sclick 30 30
wait-screen sigs/a.sig 1000 5
shot 04_verified_after_run
sclick 40 40
sclick 50 50
wait-screen sigs/c.sig 1000 5 optional
shot 05_soft_after_high_risk
kill
"""
        rep = mod.preflight_scenario(text, self.sigs)
        verdicts = {s["name"]: s["verdict"] for s in rep["shots"]}
        self.assertEqual(verdicts, {
            "01_verified": "VERIFIED",
            "02_stale": "STALE",
            "03_soft": "SOFT",
            "04_verified_after_run": "VERIFIED",
            "05_soft_after_high_risk": "SOFT",
        })
        self.assertEqual(rep["issue_count"], 0)
        self.assertEqual(rep["open_loop_runs_total"], 2)
        risks = sorted(r["risk"] for r in rep["open_loop_runs"])
        self.assertEqual(risks, ["high_unbounded", "medium_bounded"])
        self.assertEqual(rep["open_loop_high_risk_count"], 1)
        high = [r for r in rep["open_loop_runs"] if r["risk"] == "high_unbounded"][0]
        self.assertEqual(high["n_inputs"], 2)
        self.assertEqual(high["next_gate"]["optional"], True)
        self.assertEqual(high["next_gate"]["op"], "wait-screen")
        stale = [s for s in rep["shots"] if s["name"] == "02_stale"][0]
        self.assertEqual(len(stale["inputs_after_gate"]), 1)
        self.assertEqual(stale["gate"]["sigs"], ["a"])

    def test_ungated_shot(self):
        text = BASE_SCENARIO + "shot 01_blind\nkill\n"
        rep = mod.preflight_scenario(text, self.sigs)
        self.assertEqual(rep["shots"][0]["verdict"], "UNGATED")
        self.assertEqual(rep["blind_shot_count"], 1)
        self.assertEqual(rep["shots"][0]["expected_sigs"], [])

    def test_wait_color_is_weak_gate(self):
        text = BASE_SCENARIO + """\
wait-screen sigs/a.sig 1000 5
wait-color 1 2 3 4 5 6 2 1000
sleep 100
shot 01_color_after_screen
sclick 5 5
wait-color 1 2 3 4 5 6 2 1000
shot 02_color_after_input
kill
"""
        rep = mod.preflight_scenario(text, self.sigs)
        v = {s["name"]: s["verdict"] for s in rep["shots"]}
        self.assertEqual(v["01_color_after_screen"], "VERIFIED")
        self.assertEqual(v["02_color_after_input"], "STALE")
        self.assertEqual(rep["shots"][0]["weak_gate"]["kind"], "color")

    def test_click_until_not_screen_invalidates_prior_gate(self):
        text = BASE_SCENARIO + """\
wait-screen sigs/a.sig 1000 5
shot 01_a
click-until-not-screen 5 5 2 1000 sigs/a.sig 8
wait-not-screen sigs/a.sig 8 1000
shot 02_after_close
kill
"""
        rep = mod.preflight_scenario(text, self.sigs)
        v = {s["name"]: s["verdict"] for s in rep["shots"]}
        self.assertEqual(v["01_a"], "VERIFIED")
        self.assertEqual(v["02_after_close"], "UNGATED")
        self.assertEqual(rep["blind_shot_count"], 1)

    def test_structural_issues(self):
        text = """\
set args -windowed -ResX=1024 -ResY=576
coords 1024 576
launch
wait-window 1000
wait-screen sigs/missing.sig 100 5
wait-screen sigs/a.sig 100 5
shot 01_x
shot bad/name
shot 01_x
"""
        rep = mod.preflight_scenario(text, self.sigs)
        kinds = rep["issue_kinds"]
        self.assertIn("missing_sig", kinds)
        self.assertIn("launch_flag_missing", kinds)
        self.assertIn("invalid_shot_name", kinds)
        self.assertIn("duplicate_shot_name", kinds)
        flags = {it.get("flag") for it in rep["issues"] if it["kind"] == "launch_flag_missing"}
        self.assertEqual(flags, {"-d3d11", "-allowsoftwarerendering"})

    def test_gate_discrimination(self):
        sigs = {
            "a": make_sig("a", [100] * 144),
            "b": make_sig("b", [102] * 144),  # MAD 2 from a
            "c": make_sig("c", [200] * 144),
        }
        text = BASE_SCENARIO + """\
wait-screen sigs/a.sig 1000 5
shot 01_loose
wait-screen sigs/a.sig 1000 1
shot 02_tight
wait-screen sigs/c.sig 1000 20
shot 03_wide
kill
"""
        rep = mod.preflight_scenario(text, sigs)
        self.assertEqual(rep["gates_checked_for_discrimination"], 3)
        # loose gate (5) vs confusable b (MAD 2) -> nondiscriminating
        # tight gate (1) -> discriminating
        # c gate (20) vs a/b MAD 98 -> discriminating
        self.assertEqual(rep["nondiscriminating_gate_count"], 1)
        g = rep["nondiscriminating_gates"][0]
        self.assertEqual(g["line"], 5)
        self.assertEqual(g["confusable_sig"], "b")
        self.assertEqual(g["confusable_mad"], 2.0)
        self.assertFalse(g["optional"])

    def test_optional_flag_any_of_gate(self):
        text = BASE_SCENARIO + """\
wait-screen-any 1000 5 sigs/a.sig sigs/b.sig optional
shot 01_any
kill
"""
        rep = mod.preflight_scenario(text, self.sigs)
        s = rep["shots"][0]
        self.assertEqual(s["verdict"], "SOFT")
        self.assertEqual(s["expected_sigs"], ["a", "b"])


class TestPngAndLabels(unittest.TestCase):
    def _grid(self, v):
        return [v] * 144

    def test_png_luma_grid_rgb_and_filters(self):
        # 32x18: left half pure red, right half pure blue.
        red = bytes([255, 0, 0]) * 16
        blue = bytes([0, 0, 255]) * 16
        rows = [red + blue] * 18
        for filt in (0, 1):
            data = make_png(32, 18, rows, color_type=2, filter_type=filt)
            dec = mod.png_luma_grid(data)
            self.assertEqual((dec["width"], dec["height"]), (32, 18))
            self.assertEqual(dec["grid"][0], 76)   # round(0.299*255)
            self.assertEqual(dec["grid"][7], 76)
            self.assertEqual(dec["grid"][8], 29)   # round(0.114*255)
            self.assertEqual(dec["grid"][15], 29)
            self.assertEqual(dec["grid"][9 * 16 - 1], 29)
        # RGBA with Sub filter
        rows_rgba = [bytes([10, 20, 30, 255]) * 32 for _ in range(18)]
        data = make_png(32, 18, rows_rgba, color_type=6, filter_type=1)
        dec = mod.png_luma_grid(data)
        want = round(0.299 * 10 + 0.587 * 20 + 0.114 * 30)
        self.assertTrue(all(v == want for v in dec["grid"]))

    def test_png_rejects_bad_crc(self):
        data = bytearray(png_from_grid(self._grid(50)))
        data[-20] ^= 0xFF  # corrupt IDAT payload
        with self.assertRaises(ValueError):
            mod.png_luma_grid(bytes(data))

    def test_labels_bundle_pass_and_desync(self):
        sigs = {
            "a": make_sig("a", [20] * 144),
            "b": make_sig("b", [90] * 144),
            "c": make_sig("c", [200] * 144),
        }
        scenario = BASE_SCENARIO + """\
wait-screen sigs/a.sig 1000 5
shot 01_a
wait-screen sigs/b.sig 1000 5
shot 02_b
kill
"""
        with tempfile.TemporaryDirectory() as td:
            bundle = Path(td) / "bundle"
            bundle.mkdir()
            for name, grid in (("01_a", sigs["a"]["grid"]), ("02_b", sigs["b"]["grid"])):
                png = png_from_grid(grid)
                (bundle / f"{name}.png.b64").write_text(
                    base64.b64encode(png).decode("ascii"), encoding="ascii")
            manifest = {"schema": "dg.original.capture.manifest.v2", "screens": [
                {"name": "01_a", "stored_as": "01_a.png.b64"},
                {"name": "02_b", "stored_as": "02_b.png.b64"},
            ]}
            (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            (bundle / "scenario.dsl").write_text(scenario, encoding="utf-8")
            rep = mod.audit_labels(bundle, scenario, sigs, max_mad=8.0, verbose=False)
            self.assertEqual(rep["passed"], 2)
            self.assertEqual(rep["failed"], 0)
            self.assertEqual(rep["screens"][0]["nearest_sig"], "a")

            # Desync: second screen shows c instead of b.
            png_c = png_from_grid(sigs["c"]["grid"])
            (bundle / "02_b.png.b64").write_text(
                base64.b64encode(png_c).decode("ascii"), encoding="ascii")
            rep2 = mod.audit_labels(bundle, scenario, sigs, max_mad=8.0, verbose=False)
            self.assertEqual(rep2["passed"], 1)
            self.assertEqual(rep2["failed"], 1)
            self.assertEqual(rep2["failure_nearest_sig_counts"], {"c": 1})
            fail = rep2["failures"][0]
            self.assertEqual(fail["name"], "02_b")
            self.assertEqual(fail["nearest_sig"], "c")
            self.assertGreater(fail["expected_mads"]["b"], 8.0)

    def test_labels_raw_run_second_shot_under_same_gate(self):
        sigs = {"a": make_sig("a", [20] * 144), "b": make_sig("b", [90] * 144)}
        scenario = BASE_SCENARIO + """\
wait-screen sigs/a.sig 1000 5
shot 01_a
shot 02_also_expected_a
kill
"""
        with tempfile.TemporaryDirectory() as td:
            run = Path(td) / "run"
            (run / "screens").mkdir(parents=True)
            (run / "screens" / "01_a.png").write_bytes(png_from_grid(sigs["a"]["grid"]))
            (run / "screens" / "02_also_expected_a.png").write_bytes(
                png_from_grid(sigs["b"]["grid"]))
            rep = mod.audit_labels(run, scenario, sigs, max_mad=8.0, verbose=False)
            self.assertEqual(rep["meta"]["kind"], "raw_run")
            # No input between the gate and either shot, so the scenario
            # contract still expects `a` for both; shot 2's pixels are `b`
            # so the label check fails and flags the nearest sig.
            self.assertEqual(rep["screens"][0]["verdict"], "PASS")
            self.assertEqual(rep["screens"][1]["scenario_status"], "VERIFIED")
            self.assertEqual(rep["screens"][1]["verdict"], "FAIL")
            self.assertEqual(rep["failure_nearest_sig_counts"], {"b": 1})

    def test_sig_match_png_dir(self):
        sigs = {"a": make_sig("a", [20] * 144), "b": make_sig("b", [200] * 144)}
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "frame1.png").write_bytes(png_from_grid(sigs["a"]["grid"]))
            (d / "frame2.png").write_bytes(png_from_grid(sigs["b"]["grid"]))
            (d / "broken.png").write_bytes(b"not a png")
            rep = mod.audit_png_dir(d, sigs)
            self.assertEqual(rep["png_count"], 3)
            self.assertEqual(rep["decoded"], 2)
            by = {r["file"]: r for r in rep["results"]}
            self.assertEqual(by["frame1.png"]["top3"][0]["sig"], "a")
            self.assertEqual(by["frame2.png"]["top3"][0]["sig"], "b")
            self.assertIn("error", by["broken.png"])

    def test_labels_duplicate_screen_pairs(self):
        sigs = {"a": make_sig("a", [20] * 144), "b": make_sig("b", [200] * 144)}
        scenario = BASE_SCENARIO + """\
wait-screen sigs/a.sig 1000 5
shot 01_a
wait-screen sigs/b.sig 1000 5
shot 02_b
kill
"""
        with tempfile.TemporaryDirectory() as td:
            run = Path(td) / "run"
            (run / "screens").mkdir(parents=True)
            # stuck: both shots show `a`
            for n in ("01_a", "02_b"):
                (run / "screens" / f"{n}.png").write_bytes(png_from_grid(sigs["a"]["grid"]))
            rep = mod.audit_labels(run, scenario, sigs, max_mad=8.0, verbose=False,
                                   duplicate_mad=3.0)
            self.assertEqual(rep["duplicate_screen_pair_count"], 1)
            p = rep["duplicate_screen_pairs"][0]
            self.assertEqual((p["a"], p["b"], p["mad"]), ("01_a", "02_b", 0.0))
            self.assertEqual(rep["screens"][1]["verdict"], "FAIL")

    def test_labels_no_expected_sig(self):
        sigs = {"a": make_sig("a", [20] * 144)}
        scenario = BASE_SCENARIO + "shot 01_blind\nkill\n"
        with tempfile.TemporaryDirectory() as td:
            run = Path(td) / "run"
            (run / "screens").mkdir(parents=True)
            (run / "screens" / "01_blind.png").write_bytes(png_from_grid(sigs["a"]["grid"]))
            rep = mod.audit_labels(run, scenario, sigs, max_mad=8.0, verbose=False)
            self.assertEqual(rep["no_expected_sig"], 1)
            self.assertEqual(rep["screens"][0]["verdict"], "NO_EXPECTED_SIG")


class TestCli(unittest.TestCase):
    def _write_sigs(self, d: Path, sigs: dict):
        d.mkdir(parents=True, exist_ok=True)
        for name, s in sigs.items():
            (d / f"{name}.sig").write_text(
                "16 9\n" + " ".join(map(str, s["grid"])) + "\n", encoding="ascii")

    def test_cli_scenario_exit_codes(self):
        sigs = {"a": make_sig("a", [10] * 144), "b": make_sig("b", [200] * 144)}
        clean = BASE_SCENARIO + "wait-screen sigs/a.sig 1000 5\nshot 01_a\nkill\n"
        blind = BASE_SCENARIO + "wait-screen sigs/a.sig 1000 5\nsclick 1 1\nshot 01_stale\nkill\n"
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            self._write_sigs(td / "sigs", sigs)
            (td / "clean.dsl").write_text(clean, encoding="utf-8")
            (td / "blind.dsl").write_text(blind, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc0 = mod.main(["scenario", str(td / "clean.dsl"), "--sigs", str(td / "sigs"),
                                "--fail-on-blind", "--fail-on-soft",
                                "--fail-on-gate-ambiguity"])
                rc1 = mod.main(["scenario", str(td / "blind.dsl"), "--sigs", str(td / "sigs"),
                                "--fail-on-blind"])
                rc2 = mod.main(["scenario", str(td / "blind.dsl"), "--sigs", str(td / "sigs")])
                rc_sig = mod.main(["signatures", "--sigs", str(td / "sigs"),
                                   "--ambiguity-mad", "500", "--fail-on-ambiguous"])
            self.assertEqual(rc0, 0)
            self.assertEqual(rc1, 1)
            self.assertEqual(rc2, 0)
            self.assertEqual(rc_sig, 1)

    def test_cli_labels_exit_code(self):
        sigs = {"a": make_sig("a", [20] * 144), "b": make_sig("b", [200] * 144)}
        scenario = BASE_SCENARIO + "wait-screen sigs/a.sig 1000 5\nshot 01_a\nkill\n"
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            self._write_sigs(td / "sigs", sigs)
            (td / "scenario.dsl").write_text(scenario, encoding="utf-8")
            bundle = td / "bundle"
            bundle.mkdir()
            (bundle / "01_a.png.b64").write_text(
                base64.b64encode(png_from_grid(sigs["b"]["grid"])).decode("ascii"),
                encoding="ascii")
            (bundle / "manifest.json").write_text(json.dumps({"screens": [
                {"name": "01_a", "stored_as": "01_a.png.b64"}]}), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = mod.main(["labels", str(bundle), "--sigs", str(td / "sigs"),
                               "--scenario", str(td / "scenario.dsl"), "--quiet"])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
