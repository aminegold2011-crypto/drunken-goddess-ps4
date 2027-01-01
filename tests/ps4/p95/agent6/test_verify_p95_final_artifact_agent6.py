"""Tests for agent-6 p95 final-artifact crash-fix closure verifier."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
TOOL_PATH = (REPO_ROOT / "tools" / "ps4" / "p95" / "agent6"
             / "verify_p95_final_artifact_agent6.py")


def load_tool():
    spec = importlib.util.spec_from_file_location("verify_p95_agent6", TOOL_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


class PinNormalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()

    def test_strip_source_removes_only_top_level_source(self):
        a = {"counts": {"x": 1}, "source": {"censusSha256": "old"}, "data": {"source": "keep"}}
        b = {"counts": {"x": 1}, "source": {"censusSha256": "new"}, "data": {"source": "keep"}}
        self.assertEqual(self.tool.strip_source(a), self.tool.strip_source(b))
        self.assertEqual(self.tool.strip_source(a)["data"]["source"], "keep")

    def test_strip_derived_pins_index_drops_dataset_sha_but_not_content(self):
        a = {"source": {"x": 1},
             "datasets": [{"name": "d", "sha256": "a" * 64, "bytes": 10}]}
        b = {"source": {"x": 2},
             "datasets": [{"name": "d", "sha256": "b" * 64, "bytes": 10}]}
        c = {"source": {"x": 2},
             "datasets": [{"name": "d", "sha256": "b" * 64, "bytes": 11}]}
        A = self.tool.strip_derived_pins("data/gameplay/index.json", a)
        B = self.tool.strip_derived_pins("data/gameplay/index.json", b)
        C = self.tool.strip_derived_pins("data/gameplay/index.json", c)
        self.assertEqual(A, B)
        self.assertNotEqual(A, C)
        self.assertNotIn("sha256", A["datasets"][0])
        self.assertNotIn("source", A)

    def test_strip_derived_pins_diagnostics_drops_census_and_e08_only(self):
        rel = "data/gameplay/diagnostics.json"
        a = {"data": {"census": {"bytes": 1}, "e08Index": {"sha": "a"}, "other": [1, 2]}}
        b = {"data": {"census": {"bytes": 2}, "e08Index": {"sha": "b"}, "other": [1, 2]}}
        c = {"data": {"census": {"bytes": 2}, "e08Index": {"sha": "b"}, "other": [1, 3]}}
        self.assertEqual(self.tool.strip_derived_pins(rel, a), self.tool.strip_derived_pins(rel, b))
        self.assertNotEqual(self.tool.strip_derived_pins(rel, a), self.tool.strip_derived_pins(rel, c))
        out = self.tool.strip_derived_pins(rel, b)
        self.assertNotIn("census", out["data"])
        self.assertNotIn("e08Index", out["data"])

    def test_strip_derived_pins_leaves_other_files_untouched(self):
        obj = {"source": {"s": 1}, "datasets": [{"sha256": "x"}]}
        out = self.tool.strip_derived_pins("data/gameplay/scoring.json", obj)
        self.assertEqual(out, {"datasets": [{"sha256": "x"}]})


class FailClosedCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()

    def test_empty_extract_and_bad_inputs_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            extract = tmp / "uroot"
            extract.mkdir()
            delivery = tmp / "delivery.json"
            delivery.write_text(json.dumps({
                "verdict": "DELIVERY_DOWNLOAD_FAIL",
                "summary": {"total": 2, "passed": 1, "failed": 1},
                "checks": [],
                "download": {},
                "source": {"url": "https://example.invalid/x"},
            }), encoding="utf-8")
            elf = tmp / "elf"
            elf.write_bytes(b"\x7fELF-not-canonical")
            out = tmp / "out.json"
            with contextlib.redirect_stdout(io.StringIO()):
                rc = self.tool.main([
                    "--extract-root", str(extract),
                    "--delivery-json", str(delivery),
                    "--elf", str(elf),
                    "--bad-elf", str(elf),
                    "--git-repo", str(REPO_ROOT),
                    "--out", str(out),
                ])
            self.assertEqual(rc, 1)
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["verdict"], "FAIL")
            self.assertGreater(report["summary"]["failed"], 0)
            failed = {f"{c['group']}.{c['name']}" for c in report["checks"] if not c["ok"]}
            self.assertIn("extract.total_files", failed)
            self.assertIn("extract.boot_pin.analysis/gameplay/blueprint_probe.json", failed)
            self.assertIn("delivery.delivery.json.verdict", failed)
            self.assertIn("elf.canonical_sha256", failed)
            self.assertIn("provenance.payload_data_gameplay_files_present", failed)

    def test_missing_inputs_return_usage_error(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            rc = self.tool.main([
                "--extract-root", str(Path(tempfile.gettempdir()) / "does-not-exist-a6"),
                "--delivery-json", "x.json", "--elf", "x", "--bad-elf", "y",
                "--git-repo", str(REPO_ROOT),
            ])
        self.assertEqual(rc, 2)
        self.assertIn("extract root not found", err.getvalue())


if __name__ == "__main__":
    unittest.main()
