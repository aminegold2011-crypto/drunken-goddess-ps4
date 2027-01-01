#!/usr/bin/env python3
"""Unit and CLI tests for tools/ci/check_wave5_no_placeholders.py."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
TOOL = HERE / "check_wave5_no_placeholders.py"
sys.path.insert(0, str(HERE))

import check_wave5_no_placeholders as gate  # noqa: E402


CLEAN_VIDEO_CMAKE = """\
option(DG_VIDEO_ENABLE_FFMPEG
       "Compile the FFmpeg software video decode hook" ON)
"""
CLEAN_PORTS = """\
// clean fixture
renderer_config.backend = dg::render::BackendKind::Ps4Gcm;
"""


def write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    return path


def make_clean_tree(root: Path) -> None:
    write(root, "src/main.cpp", "int main() { return 0; }\n")
    write(root, "src/ps4_app/ps4_runtime_ports.cpp", CLEAN_PORTS)
    write(root, "src/video/CMakeLists.txt", CLEAN_VIDEO_CMAKE)
    write(root, "src/platform/window_ps4.cpp", "// clean\n")
    write(root, "src/ui/runtime/renderer.cpp", "// clean ui\n")


def run_cli(root: Path, *extra: str) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(TOOL), "--root", str(root), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)


class Wave5NoPlaceholderGateTests(unittest.TestCase):
    def test_clean_tree_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            result = gate.scan(root)
            report = gate.build_report(result)
            self.assertEqual(report["summary"]["status"], "PASS")
            self.assertEqual(report["summary"]["blockers"], 0)
            self.assertEqual(report["summary"]["warnings"], 0)
            proc = run_cli(root)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("RESULT: PASS", proc.stdout)

    def test_ui_placeholder_blocks_and_5x7_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            write(
                root,
                "src/ui/runtime/ui_screen_renderer.cpp",
                "void f() {\n"
                "  Color c = placeholder_color(res_key);\n"
                "  ++stats_->placeholder_quads;\n"
                "}\n",
            )
            write(
                root,
                "src/ui/text_renderer.cpp",
                "int n = metrics.bitmap_fallback_count;\n",
            )
            write(root, "src/ui/bitmap_fallback_font.h", "// font table\n")
            result = gate.scan(root)
            report = gate.build_report(result)
            ui_blocks = [f for f in report["findings"] if f["rule"] == "W5-UI-PLACEHOLDER-BLOCKS"]
            ui_5x7 = [f for f in report["findings"] if f["rule"] == "W5-UI-5X7-FALLBACK"]
            self.assertGreaterEqual(len(ui_blocks), 2)
            self.assertEqual(ui_blocks[0]["line"], 2)
            self.assertIn("placeholder_color", ui_blocks[0]["excerpt"])
            self.assertEqual(ui_blocks[0]["path"], "src/ui/runtime/ui_screen_renderer.cpp")
            self.assertTrue(any(f["path"] == "src/ui/bitmap_fallback_font.h" for f in ui_5x7))
            self.assertTrue(any(f["path"] == "src/ui/text_renderer.cpp" for f in ui_5x7))
            self.assertEqual(report["summary"]["status"], "FAIL")
            proc = run_cli(root, "--json")
            self.assertEqual(proc.returncode, 1)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["schema"], gate.SCHEMA)

    def test_tests_and_demo_are_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            write(root, "src/ui/tests/test_ui.cpp", "placeholder_quads(); bitmap_fallback_font();\n")
            write(root, "src/ui/demo/text_demo.cpp", "placeholder_color(); 5x7 fallback;\n")
            write(root, "src/ui/runtime/test_helpers.cpp", "placeholder_quads();\n")
            report = gate.build_report(gate.scan(root))
            ui_findings = [
                f
                for f in report["findings"]
                if f["rule"] in ("W5-UI-PLACEHOLDER-BLOCKS", "W5-UI-5X7-FALLBACK")
            ]
            self.assertEqual(ui_findings, [])
            self.assertEqual(report["summary"]["status"], "PASS")

    def test_video_ffmpeg_default_off_multiline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            write(
                root,
                "src/video/CMakeLists.txt",
                'option(DG_VIDEO_ENABLE_FFMPEG\n'
                '       "Compile the FFmpeg software video decode hook" OFF)\n',
            )
            report = gate.build_report(gate.scan(root))
            hits = [f for f in report["findings"] if f["rule"] == "W5-VIDEO-FFMPEG-DEFAULT-OFF"]
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["path"], "src/video/CMakeLists.txt")
            self.assertEqual(hits[0]["line"], 1)
            self.assertEqual(report["summary"]["status"], "FAIL")

    def test_blackframe_shell_and_required_gnm_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            write(
                root,
                "src/main.cpp",
                'log("runtime skeleton ready (no game content loaded)");\n',
            )
            write(
                root,
                "src/ps4_app/ps4_runtime_ports.cpp",
                "renderer_config.backend = dg::render::BackendKind::Software;\n"
                "impl_->renderer.beginFrame(dg::render::Color::black(), &err);\n",
            )
            report = gate.build_report(gate.scan(root))
            shell_hits = [f for f in report["findings"] if f["rule"] == "W5-PS4-BLACKFRAME-SHELL"]
            gnm_hits = [f for f in report["findings"] if f["rule"] == "W5-PS4-GNM-WIRED"]
            self.assertEqual(len(shell_hits), 2)
            self.assertEqual(len(gnm_hits), 1)
            self.assertIn("required wave-5 marker missing", gnm_hits[0]["excerpt"])

    def test_required_gnm_marker_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            (root / "src/ps4_app/ps4_runtime_ports.cpp").unlink()
            report = gate.build_report(gate.scan(root))
            gnm_hits = [f for f in report["findings"] if f["rule"] == "W5-PS4-GNM-WIRED"]
            self.assertEqual(len(gnm_hits), 1)
            self.assertEqual(gnm_hits[0]["path"], "src/ps4_app/ps4_runtime_ports.cpp")

    def test_warning_only_passes_unless_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            write(
                root,
                "src/platform/window_ps4.cpp",
                "// PS4 window backend (intentionally still a boundary stub after s03).\n",
            )
            proc = run_cli(root)
            self.assertEqual(proc.returncode, 0, proc.stdout)
            self.assertIn("RESULT: PASS", proc.stdout)
            self.assertIn("warnings=1", proc.stdout)
            strict = run_cli(root, "--strict")
            self.assertEqual(strict.returncode, 1, strict.stdout)
            self.assertIn("RESULT: FAIL", strict.stdout)
            report = gate.build_report(gate.scan(root), strict=True)
            self.assertEqual(report["summary"]["status"], "FAIL")

    def test_deterministic_json_report_and_json_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_clean_tree(root)
            write(root, "src/ui/bitmap_fallback_font.cpp", "bitmap_fallback_count = 1;\n")
            output = root / "out" / "report.json"
            a = run_cli(root, "--json")
            b = run_cli(root, "--json")
            self.assertEqual(a.returncode, 1)
            self.assertEqual(a.stdout, b.stdout)
            self.assertEqual(a.stdout, run_cli(root, "--json-out", str(output), "--json").stdout)
            self.assertTrue(output.exists())
            self.assertEqual(output.read_text(encoding="utf-8"), a.stdout)
            payload = json.loads(a.stdout)
            self.assertEqual(payload["schema"], gate.SCHEMA)
            self.assertEqual(payload["summary"]["rules"], len(gate.RULES))
            self.assertEqual(
                payload["summary"]["findings"], len(payload["findings"])
            )
            self.assertTrue(
                all(
                    {"rule", "severity", "path", "line", "excerpt", "pattern"}
                    <= set(f)
                    for f in payload["findings"]
                )
            )

    def test_list_rules(self):
        proc = subprocess.run(
            [sys.executable, str(TOOL), "--list-rules"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for rule in gate.RULES:
            self.assertIn(rule.id, proc.stdout)

    def test_real_repo_scan_is_deterministic_and_well_formed(self):
        first = gate.build_report(gate.scan(REPO_ROOT))
        second = gate.build_report(gate.scan(REPO_ROOT))
        self.assertEqual(first, second)
        self.assertEqual(first["schema"], gate.SCHEMA)
        rule_ids = {r["id"] for r in first["rules"]}
        self.assertEqual(rule_ids, {r.id for r in gate.RULES})
        self.assertGreater(first["summary"]["files_scanned"], 0)
        for finding in first["findings"]:
            self.assertIn(finding["rule"], rule_ids)
            self.assertIn(finding["severity"], ("blocker", "warning"))
            self.assertGreaterEqual(finding["line"], 1)
            self.assertFalse(finding["path"].startswith("/"))
            self.assertNotIn("\\", finding["path"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
