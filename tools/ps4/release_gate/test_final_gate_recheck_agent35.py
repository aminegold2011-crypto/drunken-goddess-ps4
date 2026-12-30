#!/usr/bin/env python3
"""Unit tests for final_gate_recheck_agent35.py (stdlib only)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "final_gate_recheck_agent35.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("final_gate_recheck_agent35", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load_tool()


class PureHelperTests(unittest.TestCase):
    def test_sha256_file_known_vector(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "a.txt"
            p.write_bytes(b"abc")
            self.assertEqual(
                mod.sha256_file(p),
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            )

    def test_git_blob_sha1_matches_git_hashes(self):
        with tempfile.TemporaryDirectory() as td:
            empty = Path(td) / "empty"
            empty.write_bytes(b"")
            hello = Path(td) / "hello"
            hello.write_bytes(b"hello\n")
            self.assertEqual(
                mod.git_blob_sha1(empty),
                "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
            )
            self.assertEqual(
                mod.git_blob_sha1(hello),
                "ce013625030ba8dba906f756967f9e9ca394464a",
            )

    def test_safe_relative_rejects_escape_and_absolute(self):
        self.assertTrue(mod.safe_relative("a/b.json"))
        self.assertTrue(mod.safe_relative("file.txt"))
        for bad in ("", "../a", "a/../../b", "/etc/passwd", "\\windows\\x",
                    "C:\\x", "C:x", "./a", "a/./b", "a//b", "a/", None, 7):
            self.assertFalse(mod.safe_relative(bad), bad)

    def test_flatten_diff_and_normalize_verdict(self):
        left = {
            "generated_utc": "t1",
            "tree": {"head": "aaa", "branch": "HEAD", "dirty": False},
            "verdict": {"status": "BLOCKED", "blockers": ["x"]},
            "components": [{"id": "a", "status": "PASS"}],
        }
        right = {
            "generated_utc": "t2",
            "tree": {"head": "bbb", "branch": "agent-2/p85", "dirty": False},
            "verdict": {"status": "BLOCKED", "blockers": ["x"]},
            "components": [{"id": "a", "status": "PASS"}],
        }
        diffs = mod.flatten_diff(left, right)
        self.assertEqual(sorted(diffs), ["/generated_utc", "/tree/branch", "/tree/head"])
        self.assertEqual(mod.normalize_verdict(left), mod.normalize_verdict(right))
        right["verdict"]["status"] = "RELEASE_READY"
        self.assertNotEqual(mod.normalize_verdict(left), mod.normalize_verdict(right))
        self.assertIn("/verdict/status", mod.flatten_diff(left, right))

    def test_parse_signoff_table(self):
        lines = [
            "| # | Gate | Status | Required evidence | Verified run |",
            "| --- | --- | --- | --- | --- |",
            "| 1 | Boot (`boot`) | PENDING | logs | - |",
        ]
        for n in range(2, 13):
            lines.append(f"| {n} | Gate {n} | PENDING | req | - |")
        lines.append("| Item | Snapshot | Evidence |")
        lines.append("| --- | --- | --- |")
        rows = mod.parse_signoff_table("\n".join(lines))
        self.assertEqual([r["number"] for r in rows], list(range(1, 13)))
        self.assertTrue(all(r["status"] == "PENDING" for r in rows))
        # A PASS status in a numbered row is parsed as PASS (not normalized).
        rows2 = mod.parse_signoff_table("| 3 | UI | PASS | x | - |\n")
        self.assertEqual(rows2[0]["status"], "PASS")

    def test_verify_manifest_dir_good_and_tampered(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "a.json").write_bytes(b'{"a":1}\n')
            (d / "b.txt").write_bytes(b"hello")
            manifest = {
                "schema": "dgps4.p85.evidence-manifest.v1",
                "file_count": 2,
                "files": [
                    {
                        "path": "a.json",
                        "bytes": 8,
                        "sha256": hashlib.sha256(b'{"a":1}\n').hexdigest(),
                    },
                    {
                        "path": "b.txt",
                        "bytes": 5,
                        "sha256": hashlib.sha256(b"hello").hexdigest(),
                    },
                ],
            }
            checked, total, problems = mod.verify_manifest_dir(d, manifest)
            self.assertEqual((checked, total, problems), (2, 13, []))
            (d / "b.txt").write_bytes(b"HELLOX")
            _, _, problems = mod.verify_manifest_dir(d, manifest)
            self.assertIn("sha256 mismatch: b.txt", problems)
            self.assertIn("bytes mismatch: b.txt", problems)
            manifest["file_count"] = 9
            manifest["files"].append({"path": "../escape", "bytes": 0, "sha256": "x"})
            _, _, problems = mod.verify_manifest_dir(d, manifest)
            self.assertTrue(any("unsafe path" in p for p in problems))
            self.assertTrue(any("file_count" in p for p in problems))
            manifest["files"].append(dict(manifest["files"][0]))
            _, _, problems = mod.verify_manifest_dir(d, manifest)
            self.assertTrue(any("duplicate path" in p for p in problems))

    def test_audit_collector_counts(self):
        a = mod.Audit()
        a.eq("ok", 1, 1)
        a.add("bad", 0 == 1, "zero ne one")
        self.assertEqual(len(a.checks), 2)
        self.assertEqual(a.passed, 1)
        self.assertEqual([c["id"] for c in a.failed], ["bad"])


class CliFailClosedTests(unittest.TestCase):
    def test_empty_root_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TOOL),
                    "--root",
                    td,
                    "--skip-dynamic",
                    "--json-out",
                    str(out),
                    "--quiet",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["verdict"], "RECHECK_FAILED")
            self.assertFalse(data["summary"]["truthful_blocked"])
            self.assertGreater(data["summary"]["checks_failed"], 0)
            self.assertEqual(data["summary"]["release_ready"], False)
            self.assertEqual(data["summary"]["hardware_console_gates_pending"], 12)

    def test_candidate_tree_optional(self):
        root = os.environ.get("DG_P85_CANDIDATE_ROOT", "")
        if not root or not Path(root).is_dir():
            self.skipTest("set DG_P85_CANDIDATE_ROOT to a candidate worktree for full audit")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(TOOL),
                    "--root",
                    root,
                    "--skip-dynamic",
                    "--json-out",
                    str(out),
                    "--quiet",
                ],
                capture_output=True,
                text=True,
                timeout=300,
            )
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(proc.returncode, 0, json.dumps(data["summary"], indent=2))
            self.assertEqual(data["summary"]["verdict"], "TRUTHFUL_BLOCKED")
            self.assertEqual(data["summary"]["hardware_console_gates_pass"], 0)
            self.assertEqual(data["summary"]["hardware_console_gates_pending"], 12)


if __name__ == "__main__":
    unittest.main()
