"""Regression tests for compile_story.py --check schema EOL handling (p93 agent-8).

The committed story bundle pins the CRLF-byte SHA-256 of the command schema
(553d6405...) while the repository stores the schema blob LF-normalized
(d53eb1ef...).  --check must accept an alternate-EOL re-encoding of the schema
ONLY when the regenerated artifacts match the committed bytes, and must keep
failing on real semantic metadata drift or tampered artifacts.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "tools" / "assets" / "compile_story.py"
SCHEMA = REPO_ROOT / "analysis" / "gameplay" / "event_command_schema.json"
GAMEPLAY = REPO_ROOT / "analysis" / "gameplay"

COMMITTED_BUNDLE_SHA = (
    "07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70"
)
COMMITTED_INDEX_SHA = (
    "b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8"
)
CRLF_SCHEMA_SHA = (
    "553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad"
)
LF_SCHEMA_SHA = (
    "d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2"
)


class CompileStoryEolCheckTests(unittest.TestCase):
    def _run(self, *extra: str):
        cmd = [sys.executable, str(SCRIPT), "--check", "--json", *extra]
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        payload = None
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line.startswith("{"):
                payload = json.loads(line)
                break
        return proc.returncode, payload, proc.stderr

    def test_committed_repository_passes_check(self):
        schema_sha = hashlib.sha256(SCHEMA.read_bytes()).hexdigest()
        self.assertIn(schema_sha, {LF_SCHEMA_SHA, CRLF_SCHEMA_SHA})
        rc, payload, err = self._run()
        self.assertEqual(rc, 0, msg=f"stderr={err}")
        self.assertIsNotNone(payload)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["scripts"], 126)
        self.assertEqual(payload["bundle_sha256"], COMMITTED_BUNDLE_SHA)
        self.assertEqual(payload["index_sha256"], COMMITTED_INDEX_SHA)
        self.assertEqual(payload["schema_sha256_worktree"], schema_sha)
        self.assertEqual(payload["schema_sha256_used"], CRLF_SCHEMA_SHA)
        # LF worktrees need the EOL-equivalent retry; CRLF worktrees match raw.
        self.assertEqual(payload["schema_eol_equivalent"], schema_sha == LF_SCHEMA_SHA)
        if schema_sha == LF_SCHEMA_SHA:
            self.assertEqual(payload["schema_eol_variant"], "lf->crlf")
        self.assertEqual(payload["mismatches"], [])

    def test_explicit_lf_schema_is_accepted_byte_exact(self):
        with tempfile.TemporaryDirectory() as td:
            lf_schema = Path(td) / "event_command_schema.lf.json"
            text = SCHEMA.read_bytes().decode("utf-8").replace("\r\n", "\n")
            lf_schema.write_bytes(text.encode("utf-8"))
            self.assertEqual(
                hashlib.sha256(lf_schema.read_bytes()).hexdigest(), LF_SCHEMA_SHA
            )
            rc, payload, err = self._run("--schema", str(lf_schema))
            self.assertEqual(rc, 0, msg=f"stderr={err}")
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["schema_eol_equivalent"])
            self.assertEqual(payload["schema_eol_variant"], "lf->crlf")
            self.assertEqual(payload["schema_sha256_worktree"], LF_SCHEMA_SHA)
            self.assertEqual(payload["schema_sha256_used"], CRLF_SCHEMA_SHA)
            self.assertEqual(payload["bundle_sha256"], COMMITTED_BUNDLE_SHA)
            self.assertEqual(payload["index_sha256"], COMMITTED_INDEX_SHA)

    def test_semantic_schema_drift_still_fails(self):
        with tempfile.TemporaryDirectory() as td:
            schema = json.loads(SCHEMA.read_bytes().decode("utf-8"))
            schema["source"] = str(schema.get("source", "")) + " (semantic drift)"
            tampered = Path(td) / "event_command_schema.tampered.json"
            tampered.write_text(
                json.dumps(schema, indent=1) + "\n", encoding="utf-8", newline="\n"
            )
            rc, payload, _err = self._run("--schema", str(tampered))
            self.assertEqual(rc, 1)
            self.assertIsNotNone(payload)
            self.assertFalse(payload["ok"])
            self.assertFalse(payload["schema_eol_equivalent"])
            self.assertNotEqual(payload["bundle_sha256"], COMMITTED_BUNDLE_SHA)
            mismatches = payload["mismatches"]
            self.assertTrue(
                any("story_bundle.json" in item for item in mismatches), mismatches
            )
            self.assertTrue(
                any("schema lf->crlf retry" in item for item in mismatches), mismatches
            )

    def test_tampered_committed_bundle_fails(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            names = ("story_bundle.json", "story_index.json", "story_fragment.json")
            args = []
            for name in names:
                shutil.copyfile(GAMEPLAY / name, tmp / name)
            for flag, name in zip(("--bundle", "--index", "--fragment"), names):
                args.extend([flag, str(tmp / name)])
            rc, payload, err = self._run(*args)
            self.assertEqual(rc, 0, msg=f"copies should pass: stderr={err}")
            self.assertTrue(payload["ok"])
            bundle_path = tmp / "story_bundle.json"
            data = bytearray(bundle_path.read_bytes())
            data[-1] = ord(" ") if data[-1] != ord(" ") else ord("\n")
            bundle_path.write_bytes(bytes(data))
            rc, payload, _err = self._run(*args)
            self.assertEqual(rc, 1)
            self.assertFalse(payload["ok"])
            self.assertFalse(payload["schema_eol_equivalent"])
            self.assertTrue(
                any("story_bundle.json" in item for item in payload["mismatches"]),
                payload["mismatches"],
            )


if __name__ == "__main__":
    unittest.main()
