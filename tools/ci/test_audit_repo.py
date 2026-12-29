#!/usr/bin/env python3
"""Unit tests for tools/ci/audit_repo.py (standard library only)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import audit_repo as ar  # noqa: E402


def run_cli(args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
        code = ar.main(args)
    return code, buf.getvalue()


class SecretRuleTests(unittest.TestCase):
    def test_known_token_prefixes_detected(self):
        samples = {
            "github-token": "ghp_" + "A" * 36,
            "github-fine-grained-pat": "github_pat_" + "B" * 30,
            "aws-access-key-id": "AKIA" + "C" * 16,
            "private-key-block": "-----BEGIN " + "RSA PRIVATE KEY-----",
            "slack-token": "xoxb-" + "1" * 16,
            "google-api-key": "AIza" + "D" * 35,
            "anthropic-key": "sk-ant-" + "E" * 24,
            "openai-key": "sk-" + "F" * 24,
            "tailscale-key": "tskey-auth-" + "G" * 16,
            "stripe-key": "sk_live_" + "H" * 24,
            "jwt": "eyJ" + "a" * 12 + ".eyJ" + "b" * 12 + "." + "c" * 12,
            "npm-token": "npm_" + "I" * 36,
            "pypi-token": "pypi-" + "J" * 40,
            "gitlab-token": "glpat-" + "K" * 24,
            "docker-pat": "dckr_pat_" + "L" * 24,
            "url-embedded-credentials": (
                "https://" + "user" + ":" + "syntheticpass" + "@" + "example.invalid/path"
            ),
            "bearer-literal": "Authorization: Bearer " + "M" * 24,
            "literal-credential-assignment": "pass" + 'word = "SyntheticValue!42"',
        }
        for rule, line in samples.items():
            hits = ar.scan_text_secrets(line)
            self.assertIn(rule, {h.rule for h in hits}, msg=f"{rule} not detected in {line!r}")

    def test_yaml_credential_default_detected(self):
        text = (
            "      password:\n"
            "        description: Synthetic test input\n"
            "        required: false\n"
            '        default: "SyntheticDefault!42"\n'
        )
        hits = ar.scan_text_secrets(text)
        self.assertEqual([(h.rule, h.line) for h in hits], [("yaml-credential-default", 4)])

    def test_placeholders_not_flagged(self):
        for line in (
            'password = "placeholder-value"',
            'password = "$PROJECT_TOKEN"',
            'secret = "<redacted>"',
            "password = os.environ['DG_PASSWORD']",
        ):
            self.assertEqual(ar.scan_text_secrets(line), [], msg=line)

    def test_clean_text_no_hits(self):
        self.assertEqual(ar.scan_text_secrets("normal code and documentation\n"), [])

    def test_binary_skipped(self):
        self.assertEqual(ar.scan_bytes_secrets(b"\x00\x01ghp_" + b"A" * 36), [])


class ClassifyTests(unittest.TestCase):
    def test_forbidden_extensions_and_paths(self):
        cases = [
            "game.exe",
            "Binaries/game.dll",
            "Content/game.uasset",
            "Content/game.pak",
            "audio/voice.wem",
            "screenshot.png",
            "font.ttf",
            "tests/fixtures/dgpack/sample.dgpack",
            "tests/fixtures/dgpack/source/misc/empty.bin",
            "original/readme.txt",
            "dgps4-cache/notes.txt",
            ".agent/state.json",
            ".env",
            ".env.local",
            "certs/server.pem",
            "tools/ci/audit_repo.py",  # not forbidden; checked below
        ]
        for path in cases[:-1]:
            self.assertIsNotNone(ar.classify_forbidden_path(path), msg=path)
        self.assertIsNone(ar.classify_forbidden_path(cases[-1]))


class RepoIntegrationTests(unittest.TestCase):
    def test_allowlisted_fixtures_hash_and_size(self):
        current = [
            (p, e) for p, e in ar.ALLOWED_FIXTURES.items() if bool(e["current"])
        ]
        self.assertEqual(len(current), 15)
        for rel, entry in current:
            full = REPO_ROOT / rel
            self.assertTrue(full.is_file(), msg=rel)
            data = full.read_bytes()
            self.assertLessEqual(len(data), int(entry["max_bytes"]), msg=rel)
            self.assertEqual(
                hashlib.sha256(data).hexdigest(), str(entry["sha256"]), msg=rel
            )

    def test_gitignore_covers_required_samples(self):
        rules = ar.collect_ignore_rules(
            {"": (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")}
        )
        missing = [
            (sample, label)
            for sample, label in ar.REQUIRED_IGNORE_SAMPLES
            if not ar.is_ignored(sample, rules)
        ]
        self.assertEqual(missing, [])

    def test_cli_working_tree_clean(self):
        code, out = run_cli(
            ["--root", str(REPO_ROOT), "--skip-history", "--json"]
        )
        self.assertEqual(code, 0, msg=out)
        payload = json.loads(out)
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["violations"], [])

    def test_cli_detects_injected_violations(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(
                "*.exe\n*.png\n.env\n", encoding="utf-8"
            )
            (root / "bad.exe").write_bytes(b"MZ" + b"\x00" * 16)
            (root / "leak.txt").write_text(
                "token = ghp_" + "A" * 36 + "\n", encoding="utf-8"
            )
            (root / "large.txt").write_text("x" * 200, encoding="utf-8")
            code, out = run_cli(
                [
                    "--root",
                    str(root),
                    "--skip-history",
                    "--max-file-bytes",
                    "100",
                    "--json",
                ]
            )
            self.assertEqual(code, 1)
            payload = json.loads(out)
            kinds = {v["kind"] for v in payload["violations"]}
            self.assertIn("forbidden-artifact", kinds)
            self.assertIn("secret", kinds)
            self.assertIn("oversized", kinds)
            self.assertIn("gitignore", kinds)  # intentionally incomplete .gitignore
            self.assertNotIn("ghp_", out)  # secret values stay redacted

    def test_cli_detects_allowlist_hash_tampering(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gi = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
            (root / ".gitignore").write_text(gi, encoding="utf-8")
            fixture = root / "tests/fixtures/dgpack/sample.dgpack"
            fixture.parent.mkdir(parents=True)
            fixture.write_bytes(b"not the synthetic pack")
            code, out = run_cli(
                ["--root", str(root), "--skip-history", "--json"]
            )
            self.assertEqual(code, 1)
            payload = json.loads(out)
            self.assertIn("allowlist", {v["kind"] for v in payload["violations"]})


if __name__ == "__main__":
    unittest.main()
