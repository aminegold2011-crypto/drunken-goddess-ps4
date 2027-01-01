"""Unit tests for p95_reaudit_gaps_agent29.py (stdlib unittest)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "tools/ps4/release_gate/p95_reaudit_gaps_agent29.py"
spec = importlib.util.spec_from_file_location("p95_reaudit_gaps_agent29", TOOL)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class BootInputTests(unittest.TestCase):
    def test_all_three_pinned_files_present(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            for rel, pin in mod.BOOT_INPUTS.items():
                p = wt / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"x")
            # patch expected hashes to the actual ones for this fixture
            orig = dict(mod.BOOT_INPUTS)
            try:
                for rel in list(mod.BOOT_INPUTS):
                    mod.BOOT_INPUTS[rel] = _sha(b"x")
                res = mod.check_boot_inputs(wt)
                self.assertTrue(res["ok"])
                self.assertEqual(len(res["files"]), 3)
            finally:
                mod.BOOT_INPUTS.clear()
                mod.BOOT_INPUTS.update(orig)

    def test_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as td:
            res = mod.check_boot_inputs(Path(td))
            self.assertFalse(res["ok"])
            self.assertFalse(any(r["present"] for r in res["files"]))

    def test_hash_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            for rel in mod.BOOT_INPUTS:
                p = wt / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"wrong")
            res = mod.check_boot_inputs(wt)
            self.assertFalse(res["ok"])


class P93ArtifactTests(unittest.TestCase):
    def _write(self, wt: Path, art: dict, elf: dict | None = None):
        d = wt / "reports/evidence/p93"
        d.mkdir(parents=True, exist_ok=True)
        (d / "verify_p30_release_v21_artifact.json").write_text(json.dumps(art), encoding="utf-8")
        if elf is not None:
            (d / "final_elf_build_info.json").write_text(json.dumps(elf), encoding="utf-8")

    def test_split_artifact_without_boot_inputs_is_gap(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            self._write(wt, {"verdict": "PASS", "ok": True, "counts": {"passed": 161},
                             "summary": {"package": {"sha256": "a" * 64, "bytes": 1},
                                         "build_info": {"split_release": 1, "elf_sha256": "b" * 64},
                                         "split": {"part_count": 2}}})
            res = mod.check_p93_artifact(wt)
            self.assertFalse(res["single_file"])
            self.assertFalse(res["references_any_boot_input"])
            self.assertFalse(res["ok"])

    def test_single_file_with_three_boot_inputs_passes(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            art = {"verdict": "PASS", "ok": True,
                   "note": " ".join(mod.BOOT_INPUTS.keys()),
                   "summary": {
                       "package": {"sha256": "a" * 64, "bytes": 2},
                       "build_info": {"split_release": 0, "elf_sha256": "b" * 64},
                       "split": {"part_count": 1}}}
            d = wt / "reports/evidence/p93"
            d.mkdir(parents=True, exist_ok=True)
            (d / "verify_p30_release_v21_artifact.json").write_text(
                json.dumps(art), encoding="utf-8")
            res = mod.check_p93_artifact(wt)
            self.assertTrue(res["single_file"])
            self.assertTrue(all(res["references_boot_inputs"].values()))
            self.assertTrue(res["ok"])

    def test_missing_artifact(self):
        with tempfile.TemporaryDirectory() as td:
            res = mod.check_p93_artifact(Path(td))
            self.assertFalse(res["ok"])
            self.assertFalse(res["artifact_present"])


class P20GoldenTests(unittest.TestCase):
    def test_committed_matches_golden_without_fresh(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            d = wt / "analysis/parity"
            d.mkdir(parents=True)
            trace = b'{"a":1}\n'
            (d / "p20_full_playthrough.trace.jsonl").write_bytes(trace)
            (d / "p20_trace_golden.json").write_text(
                json.dumps({"trace_sha256": _sha(trace)}), encoding="utf-8")
            res = mod.check_p20_golden(wt, None)
            self.assertTrue(res["ok"])
            self.assertTrue(res["committed_matches_golden"])

    def test_fresh_trace_mismatch_against_golden(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            d = wt / "analysis/parity"
            d.mkdir(parents=True)
            (d / "p20_full_playthrough.trace.jsonl").write_bytes(b"line1\nline2\n")
            (d / "p20_trace_golden.json").write_text(
                json.dumps({"trace_sha256": _sha(b"line1\nline2\n")}), encoding="utf-8")
            (wt / "tools/parity").mkdir(parents=True)
            (wt / "tools/parity/p20_trace_tool.py").write_text(
                "import sys\nprint('ERROR trace_sha256: golden=x actual=y')\nsys.exit(1)\n",
                encoding="utf-8")
            fresh = wt / "fresh.jsonl"
            fresh.write_bytes(b"line1\nline3\n")
            res = mod.check_p20_golden(wt, str(fresh))
            self.assertFalse(res["ok"])
            self.assertEqual(res["check_golden_rc"], 1)
            self.assertEqual(res["diff_line_numbers"], [2])


class P87AndReportsTests(unittest.TestCase):
    def test_p87_missing_paths_fail(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            repo = Path(td) / "gitrepo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            res = mod.check_p87(wt, repo, "nosuchref", "nosuchref")
            self.assertFalse(res["ok"])
            self.assertEqual(res["present_in_candidate"], 0)

    def test_required_reports(self):
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            res = mod.check_reports(wt)
            self.assertFalse(res["ok"])
            for rel in mod.REQUIRED_REPORTS:
                p = wt / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("# r\n", encoding="utf-8")
            res = mod.check_reports(wt)
            self.assertTrue(res["ok"])


if __name__ == "__main__":
    unittest.main()
