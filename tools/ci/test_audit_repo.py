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
        self.assertEqual(len(current), 28)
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
        tree = payload["tree"]
        board = json.loads(
            (REPO_ROOT / "board/tasks.json").read_text(encoding="utf-8")
        )
        self.assertEqual(tree["board_tasks"], len(board["tasks"]))
        self.assertGreaterEqual(tree["board_tasks"], 247)
        taming_ids = [t["id"] for t in board["tasks"] if t.get("area") == "taming"]
        self.assertGreaterEqual(len(taming_ids), 11)
        self.assertTrue(all(tid.startswith("tam") for tid in taming_ids))
        self.assertGreaterEqual(tree["task_reports_checked"], 82)
        self.assertGreaterEqual(tree["report_attachments_checked"], 1)
        self.assertGreater(tree["ios_references_checked"], 900)
        for prefix in ar.WAVE3_COVERAGE_PREFIXES:
            self.assertGreater(
                tree["wave3_coverage"].get(prefix, 0),
                0,
                msg=f"expected wave3 directory covered: {prefix}",
            )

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


class IosAndPolicyUnitTests(unittest.TestCase):
    def test_ios_port_paths_classified(self):
        positives = [
            "src/ios-port/Game.swift",
            "tools/ios_port/probe.m",
            "client/App.xcodeproj/project.pbxproj",
            "client/App.xcworkspace/contents.xcworkspacedata",
            "client/Podfile",
            "client/Info.plist",
            "client/Story.storyboard",
            "client/Assets.xcassets/icon.json",
            "mobile/game.ipa",
            "mobile/profile.mobileprovision",
            "tools/objective-c/probe.mm",
        ]
        for path in positives:
            self.assertIsNotNone(ar.classify_ios_port_path(path), msg=path)
        negatives = [
            "src/assets/dgpack.cpp",
            "src/gameplay/boot_sequence.cpp",
            "src/story/script.cpp",
            "analysis/iostore/toc_summary.json",
            "analysis/metadata/engine.json",
            "tools/ci/audit_repo.py",
            "scripts/ps4/setup-ps4-kit.sh",
        ]
        for path in negatives:
            self.assertIsNone(ar.classify_ios_port_path(path), msg=path)

    def test_ios_reference_scanner_flags_actionable_hits(self):
        cases = [
            ("src/app/main.swift", "import UIKit\n", "ios-code-marker"),
            ("src/app/main.m", "#import <UIKit/UIKit.h>\n", "ios-code-marker"),
            (
                "project/notes.txt",
                "Generated from Info.plist for the mobile target\n",
                "ios-code-marker",
            ),
            ("tools/build.sh", "xcodebuild -scheme Game build\n", "ios-code-marker"),
            ("src/app/loader.cpp", "// adapted from ios-port module\n", "ios-port-reference"),
            ("src/app/plugin.mm", "Targets iOS only.\n", "ios-platform-reference"),
        ]
        for path, text, expected_rule in cases:
            hits = ar.scan_ios_references(path, text)
            self.assertIn(expected_rule, {r for r, _ in hits}, msg=(path, text, hits))

    def test_ios_reference_scanner_allows_clean_room_and_false_positives(self):
        cases = [
            ("src/assets/dgpack.cpp", "std::ifstream f(path, std::ios::binary);\n"),
            ("src/app/main.cpp", "std::ios::beg\n"),
            ("CMakeLists.txt", "# (Visual Studio, Xcode, Ninja Multi-Config) ignore it.\n"),
            ("analysis/metadata/engine.json", '  "IOS",\n'),
            ("analysis/gameplay/state_machine.json", '  "ios_port_used": false,\n'),
            ("third_party/stb/stb_truetype.h", "// Mac/iOS has these\n"),
            ("README.md", "- Never copy from or access the iOS port repository/artifacts.\n"),
            ("docs/guide.md", "No iOS-port code, reports, assets or memory may be used.\n"),
            (
                "tools/probe.py",
                '"""Deterministic probe.\n\nNever the\niOS port.\n"""\n',
            ),
            ("docs/guide.md", "This is a clean-room PS4 port; no iOS-port artifacts.\n"),
            ("analysis/iostore/toc.json", '{"description": "IoStore packages"}\n'),
        ]
        for path, text in cases:
            self.assertEqual(ar.scan_ios_references(path, text), [], msg=(path, text))

    def test_ios_reference_scanner_taming_scope_and_self_rule_names(self):
        allowed = [
            (
                "docs/taming/RDP_RECOMPILE.md",
                "# Taming Massage Parlor \u2013 iOS Unity recompile on fleet RDP agents\n",
            ),
            (
                "docs/taming/RDP_RECOMPILE.md",
                "`git clone https://github.com/example/Game-Unity-iOS.git`\n",
            ),
            (
                "taming/ci/iOSBuild.cs",
                'var target = BuildTarget.iOS;\n'
                'Run("xcodebuild -project Unity-iPhone.xcodeproj/project.pbxproj");\n'
                'SetPlist("Info.plist");\n',
            ),
            (
                "reports/taming/tam06.md",
                "Taming iOS recompile validation: unsigned IPA via xcodebuild.\n",
            ),
            (
                "reports/helpers/tam06-agent-26.md",
                "tam06 helper: xcodebuild + Info.plist + iOS build validation.\n",
            ),
            ("reports/ci_audit_notes.md", "Rule ios-reference reported 0 findings.\n"),
            (
                "reports/ci_audit_notes.md",
                "Rule names: ios-port-reference ios-code-marker ios-platform-reference.\n",
            ),
            (
                "reports/ci_audit_notes.md",
                "Rule names: ios_port_reference ios_code_marker; counter ios_references_checked.\n",
            ),
        ]
        for path, text in allowed:
            self.assertEqual(ar.scan_ios_references(path, text), [], msg=(path, text))

        flagged = [
            (
                "docs/taming/notes.md",
                "import UIKit\n",
                "ios-code-marker",
            ),
            (
                "taming/ci/notes.cs",
                "// adapted from ios-port module\n",
                "ios-port-reference",
            ),
            (
                "reports/ci_audit_notes.md",
                "Copied from ios-port repository.\n",
                "ios-port-reference",
            ),
            (
                "src/app/notes.txt",
                "Target platform: iOS.\n",
                "ios-platform-reference",
            ),
        ]
        for path, text, expected_rule in flagged:
            hits = ar.scan_ios_references(path, text)
            self.assertIn(expected_rule, {r for r, _ in hits}, msg=(path, text, hits))

    def test_ios_reference_scanner_board_taming_task_scope(self):
        board_text = json.dumps(
            {
                "schema": "dgps4.task-board.v1",
                "generated": "2026-12-30",
                "wave": "wave5",
                "description": "test board",
                "tasks": [
                    {
                        "id": "tam06",
                        "title": "Taming: unsigned iOS IPA validation",
                        "area": "taming",
                        "priority": 52,
                        "deps": [],
                        "mode": "build",
                        "report": "reports/taming/tam06.md",
                        "brief": "Taming iOS recompile using xcodebuild and Info.plist",
                        "acceptance": "iOS build checklist",
                    },
                    {
                        "id": "x01",
                        "title": "Target iOS platform notes",
                        "area": "core",
                        "priority": 1,
                        "deps": [],
                        "mode": "build",
                        "report": "reports/tasks/x01.md",
                        "brief": "brief",
                        "acceptance": "accept",
                    },
                    {
                        "id": "x02",
                        "title": "Legacy iOS port notes",
                        "area": "core",
                        "priority": 1,
                        "deps": [],
                        "mode": "build",
                        "report": "reports/tasks/x02.md",
                        "brief": "brief",
                        "acceptance": "accept",
                    },
                ],
            },
            indent=2,
        )
        hits = ar.scan_ios_references("board/tasks.json", board_text)
        self.assertEqual(
            hits,
            [("ios-platform-reference", 20), ("ios-port-reference", 31)],
            msg=hits,
        )
        bad_board = board_text.replace(
            '"acceptance": "iOS build checklist"',
            '"acceptance": "UIKit acceptance"',
        )
        hits2 = ar.scan_ios_references("board/tasks.json", bad_board)
        self.assertIn(("ios-code-marker", 16), hits2, msg=hits2)
        self.assertIn(("ios-port-reference", 31), hits2, msg=hits2)

    def test_gitattributes_policy_and_line_endings(self):
        text = (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8")
        rules = ar.parse_gitattributes(text)
        self.assertFalse(ar.gitattr_is_text("tests/fixtures/dgpack/manifest.json", rules))
        self.assertFalse(ar.gitattr_is_text("tests/fixtures/manifest_builder/source/fonts/glyph_atlas.bin", rules))
        self.assertFalse(ar.gitattr_is_text("docs/artifacts/d05_sample_text.ppm", rules))
        self.assertTrue(ar.gitattr_is_text("src/story/script.cpp", rules))
        self.assertTrue(ar.gitattr_is_text("analysis/extraction/manifest.part-000.jsonl", rules))

    def test_generated_artifact_classifier(self):
        positives = [
            "src/story/__pycache__/x.cpython-312.pyc",
            ".pytest_cache/v/cache/lastfailed",
            "tools/rendering/probe/obj/project.assets.json",
            "tools/rendering/probe/bin/Release/Probe.dll",
            "src/gameplay/debug.log",
            "src/gameplay/scratch.tmp",
            "tests/TestResults/run.trx",
            "build/CMakeCache.txt",
            ".DS_Store",
            "src/story/backup.cpp~",
        ]
        for path in positives:
            self.assertIsNotNone(ar.classify_generated_artifact_path(path), msg=path)
        negatives = [
            "src/story/script.cpp",
            "src/gameplay/boot_sequence.cpp",
            "tools/ci/audit_repo.py",
            "agent-kit/bin/fleet-board.py",
            "docs/architecture/overview.md",
        ]
        for path in negatives:
            self.assertIsNone(ar.classify_generated_artifact_path(path), msg=path)

    def test_historical_oversize_exemption_is_pinned(self):
        sha = "c9ebaa597406bb802859507b53ec7e88be932c0b"
        path = "analysis/extraction/manifest.jsonl"
        self.assertTrue(ar.is_oversize_exemption(sha, 10406847, path))
        self.assertFalse(ar.is_oversize_exemption(sha, 10406848, path))
        self.assertFalse(ar.is_oversize_exemption(sha, 10406847, "other/path.jsonl"))
        self.assertFalse(ar.is_oversize_exemption("0" * 40, 10406847, path))


class InjectedPolicyIntegrationTests(unittest.TestCase):
    def _write_base(self, root: Path) -> None:
        (root / ".gitignore").write_bytes((REPO_ROOT / ".gitignore").read_bytes())
        (root / ".gitattributes").write_bytes((REPO_ROOT / ".gitattributes").read_bytes())

    def test_cli_detects_ios_generated_and_line_ending_issues(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._write_base(root)
            (root / "src/story").mkdir(parents=True)
            (root / "src/story/main.swift").write_bytes(b"import UIKit\n")
            (root / "src/gameplay").mkdir(parents=True)
            (root / "src/gameplay/leak.cpp").write_bytes(
                b"// adapted from ios-port module\n"
            )
            (root / "src/story/__pycache__").mkdir(parents=True)
            (root / "src/story/__pycache__/x.pyc").write_bytes(b"\x00pyc")
            (root / "docs").mkdir(parents=True)
            (root / "docs/crlf.md").write_bytes(b"line one\r\nline two\r\n")
            (root / "tests/fixtures").mkdir(parents=True)
            (root / "tests/fixtures/crlf_fixture.txt").write_bytes(b"a\r\nb\r\n")
            code, out = run_cli(
                ["--root", str(root), "--skip-history", "--json"]
            )
            self.assertEqual(code, 1)
            payload = json.loads(out)
            violations = payload["violations"]
            kinds = {v["kind"] for v in violations}
            self.assertIn("ios-reference", kinds)
            self.assertIn("generated-artifact", kinds)
            self.assertIn("line-ending", kinds)
            ie_paths = {v["path"] for v in violations if v["kind"] == "ios-reference"}
            self.assertIn("src/story/main.swift", ie_paths)
            self.assertIn("src/gameplay/leak.cpp", ie_paths)
            self.assertNotIn("tests/fixtures/crlf_fixture.txt", ie_paths)
            le_paths = {v["path"] for v in violations if v["kind"] == "line-ending"}
            self.assertIn("docs/crlf.md", le_paths)
            self.assertNotIn("tests/fixtures/crlf_fixture.txt", le_paths)

    def test_board_and_report_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._write_base(root)
            board = {
                "schema": "dgps4.task-board.v1",
                "generated": "2026-12-29",
                "wave": "test",
                "description": "injected board",
                "tasks": [
                    {
                        "id": "x01",
                        "title": "short report",
                        "area": "core",
                        "priority": 1,
                        "deps": ["missing-task"],
                        "mode": "build",
                        "report": "reports/tasks/wrong.md",
                        "brief": "brief",
                        "acceptance": "accept",
                    },
                    {
                        "id": "x01",
                        "title": "duplicate id",
                        "area": "invalid-area",
                        "priority": "high",
                        "deps": ["x01"],
                        "mode": "build",
                        "report": "reports/tasks/x01.md",
                        "brief": "brief",
                        "acceptance": "accept",
                    },
                ],
            }
            (root / "board").mkdir()
            with (root / "board/tasks.json").open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps(board))
            (root / "reports/tasks").mkdir(parents=True)
            (root / "reports/tasks/x01.md").write_bytes(
                b"# x01\n\n## Summary\n\nToo short and unchecked:\n\n- [ ] do work\n"
            )
            (root / "reports/tasks/orphan.txt").write_bytes(b"uncited attachment\n")
            code, out = run_cli(
                ["--root", str(root), "--skip-history", "--json"]
            )
            self.assertEqual(code, 1)
            payload = json.loads(out)
            violations = payload["violations"]
            board_msgs = [v["message"] for v in violations if v["kind"] == "board"]
            report_msgs = [v["message"] for v in violations if v["kind"] == "report"]
            self.assertTrue(any("duplicate task id" in m for m in board_msgs), board_msgs)
            self.assertTrue(any("unknown dependency" in m for m in board_msgs), board_msgs)
            self.assertTrue(any("report path" in m for m in board_msgs), board_msgs)
            self.assertTrue(any("unknown area" in m for m in board_msgs), board_msgs)
            self.assertTrue(any("too short" in m for m in report_msgs), report_msgs)
            self.assertTrue(any("unchecked" in m for m in report_msgs), report_msgs)
            self.assertTrue(
                any("unreferenced non-Markdown report attachment" in m for m in report_msgs),
                report_msgs,
            )


class TamingBoardReportIntegrationTests(unittest.TestCase):
    @staticmethod
    def _write_base(root: Path) -> None:
        (root / ".gitignore").write_bytes((REPO_ROOT / ".gitignore").read_bytes())
        (root / ".gitattributes").write_bytes((REPO_ROOT / ".gitattributes").read_bytes())

    @staticmethod
    def _task(tid: str, area: str, title: str) -> dict:
        sub = "taming" if area == "taming" else "tasks"
        return {
            "id": tid,
            "title": title,
            "area": area,
            "priority": 1,
            "deps": [],
            "mode": "build",
            "report": f"reports/{sub}/{tid}.md",
            "brief": "brief",
            "acceptance": "accept",
        }

    @staticmethod
    def _report(tid: str) -> bytes:
        return (
            f"# {tid}\n\n## Summary\n\n"
            + "synthetic report body. " * 60
            + "\n\n## Findings\n\nok\n\n## Changes\n\nok\n\n"
            "## Verification\n\nok\n\n## Handoff / Next steps\n\nok\n"
        ).encode("utf-8")

    @staticmethod
    def _write_board(root: Path, tasks) -> None:
        (root / "board").mkdir(exist_ok=True)
        board = {
            "schema": "dgps4.task-board.v1",
            "generated": "2026-12-30",
            "wave": "test",
            "description": "injected taming board",
            "tasks": tasks,
        }
        (root / "board/tasks.json").write_bytes(
            json.dumps(board, indent=2).encode("utf-8")
        )

    def test_cli_accepts_taming_schema_and_scope(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._write_base(root)
            self._write_board(
                root,
                [
                    self._task("tam06", "taming", "Taming: unsigned iOS IPA validation"),
                    self._task("x01", "core", "Core task"),
                ],
            )
            (root / "reports/taming").mkdir(parents=True)
            (root / "reports/tasks").mkdir(parents=True)
            (root / "reports/taming/tam06.md").write_bytes(self._report("tam06"))
            (root / "reports/tasks/x01.md").write_bytes(self._report("x01"))
            (root / "docs/taming").mkdir(parents=True)
            (root / "docs/taming/RDP_RECOMPILE.md").write_bytes(
                b"# Taming iOS Unity recompile\n\nClone the public Game-Unity-iOS repo.\n"
            )
            (root / "taming/ci").mkdir(parents=True)
            (root / "taming/ci/iOSBuild.cs").write_bytes(
                b'var t = BuildTarget.iOS; Run("xcodebuild -project Unity-iPhone.xcodeproj");\n'
            )
            code, out = run_cli(["--root", str(root), "--skip-history", "--json"])
            self.assertEqual(code, 0, msg=out)
            payload = json.loads(out)
            self.assertTrue(payload["passed"], msg=payload["violations"])
            self.assertEqual(payload["tree"]["board_tasks"], 2)
            self.assertEqual(payload["tree"]["task_reports_checked"], 2)

    def test_cli_flags_taming_report_gate_and_non_taming_ios_refs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._write_base(root)
            self._write_board(
                root,
                [
                    self._task("tam07", "taming", "Taming task"),
                    self._task("x01", "core", "Legacy iOS port notes"),
                ],
            )
            (root / "reports/taming").mkdir(parents=True)
            (root / "reports/tasks").mkdir(parents=True)
            (root / "reports/taming/tam07.md").write_bytes(
                b"# tam07\n\n## Summary\n\n- [ ] unfinished\n"
            )
            (root / "reports/tasks/x01.md").write_bytes(self._report("x01"))
            (root / "docs/taming").mkdir(parents=True)
            (root / "docs/taming/bad.md").write_bytes(b"import UIKit\n")
            code, out = run_cli(["--root", str(root), "--skip-history", "--json"])
            self.assertEqual(code, 1, msg=out)
            payload = json.loads(out)
            report_msgs = [
                v["message"] for v in payload["violations"] if v["kind"] == "report"
            ]
            self.assertTrue(
                any(
                    "reports/taming/tam07.md" in m and "too short" in m
                    for m in report_msgs
                ),
                msg=report_msgs,
            )
            self.assertTrue(
                any(
                    "reports/taming/tam07.md" in m and "unchecked" in m
                    for m in report_msgs
                ),
                msg=report_msgs,
            )
            ios = [v for v in payload["violations"] if v["kind"] == "ios-reference"]
            self.assertEqual(
                sorted((v["path"], v["rule"]) for v in ios),
                [
                    ("board/tasks.json", "ios-port-reference"),
                    ("docs/taming/bad.md", "ios-code-marker"),
                ],
                msg=ios,
            )

    def test_cli_flags_taming_report_without_board_task(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._write_base(root)
            self._write_board(root, [self._task("x01", "core", "Core task")])
            (root / "reports/tasks").mkdir(parents=True)
            (root / "reports/tasks/x01.md").write_bytes(self._report("x01"))
            (root / "reports/taming").mkdir(parents=True)
            (root / "reports/taming/tam99.md").write_bytes(self._report("tam99"))
            code, out = run_cli(["--root", str(root), "--skip-history", "--json"])
            self.assertEqual(code, 1, msg=out)
            payload = json.loads(out)
            report_hits = [
                (v["path"], v["message"])
                for v in payload["violations"]
                if v["kind"] == "report"
            ]
            self.assertTrue(
                any(
                    path == "reports/taming/tam99.md"
                    and "no matching board task id" in msg
                    for path, msg in report_hits
                ),
                msg=report_hits,
            )


if __name__ == "__main__":
    unittest.main()
