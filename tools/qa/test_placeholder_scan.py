#!/usr/bin/env python3
"""Unit and CLI tests for tools/qa/placeholder_scan.py (standard library only)."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import placeholder_scan as ps  # noqa: E402


def run_cli(args):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = ps.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


def write_source(path, content):
    """Write fixture text with LF newlines (compatible with Python 3.8+)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


class FixtureMixin:
    def make_tree(self, files):
        tmp = tempfile.mkdtemp(prefix="p77_scan_")
        self.addCleanup(shutil.rmtree, tmp, True)
        root = Path(tmp)
        for rel, content in files.items():
            write_source(root / rel, content)
        return root

    def scan(self, files):
        root = self.make_tree(files)
        return root, ps.scan_repository(root)


class RuleDetectionTests(FixtureMixin, unittest.TestCase):
    """Each rule id must detect its canonical placeholder pattern."""

    CASES = {
        "PH-HASHED-BLOCK": (
            "src/ui/runtime/ui_screen_renderer.cpp",
            "brush.color = placeholder_color(hash);\n",
        ),
        "PH-5X7-FALLBACK-GLYPH": (
            "src/ui/font_stack.cpp",
            "if (bitmap_font::has_glyph(cp)) { out.via_bitmap = true; }\n",
        ),
        "PH-PLACEHOLDER-STATE": (
            "src/core/placeholder_states.cpp",
            "namespace dg::core::placeholder {\n",
        ),
        "PH-GENERIC-PLACEHOLDER": (
            "src/misc/unrelated_runtime.cpp",
            "// placeholder value pending real asset\n",
        ),
        "STUB-DECODE-HOOK": (
            "src/video/ps4_decode_hook.cpp",
            'return "ps4-decode-hook-stub";\n',
        ),
        "STUB-VIDEO-FFMPEG-DEFAULT-OFF": (
            "src/video/CMakeLists.txt",
            'option(DG_VIDEO_ENABLE_FFMPEG "FFmpeg software video decode hook" OFF)\n',
        ),
        "STUB-RENDER-BACKEND": (
            "src/render/ps4/vulkan_backend.cpp",
            'caps_.backend_name = "ps4-vulkan-radv (not implemented, milestone M3)";\n',
        ),
        "STUB-TODO-MARKER": (
            "src/platform/window_ps4.cpp",
            "// TODO(c06/d04): register with the video output backend\n",
        ),
        "STUB-BLACK-FRAME-SHELL": (
            "src/ps4_app/ps4_runtime_ports.cpp",
            "renderer.beginFrame(dg::render::Color::black(), w, h);\n",
        ),
        "STUB-PS4-BUILD-GNM-OFF": (
            "scripts/ps4/ci/build-ps4-runtime.sh",
            '"-DDG_RENDER_PS4_GNM=OFF" \\\n',
        ),
        "GAME-RULEHOOK": (
            "src/gameplay/bar_rules.cpp",
            "struct RuleHooks { int strong_or_weak = 0; };\n",
        ),
        "GAME-HYPOTHESIS": (
            "src/gameplay/scoring.cpp",
            "auto c = Confidence::Low; // [hypothesis: coin reward]\n",
        ),
        "GAME-CLEANROOM-MARKER": (
            "src/gameplay/scoring.cpp",
            "// clean-room reimplementation of scoring\n",
        ),
        "GAME-DIAGNOSTIC-CONTINUE": (
            "src/story/src/vm.cpp",
            'add_diagnostic("missing export reference " + id); continue;\n',
        ),
        "CLAIM-UNVERIFIED": (
            "src/core/telemetry.h",
            "// [ASSUMED] phase budgets from runtime_constraints.md\n",
        ),
    }

    def test_every_rule_has_a_detection_case(self):
        self.assertEqual(
            sorted(self.CASES), sorted(r.id for r in ps.build_rules())
        )

    def test_rule_cases_detect_expected_rule(self):
        for rule_id, (rel, line) in self.CASES.items():
            with self.subTest(rule=rule_id):
                _, report = self.scan({rel: line})
                rules = [f["rule"] for f in report["findings"]]
                self.assertIn(rule_id, rules)
                self.assertEqual(report["summary"]["findings"], len(report["findings"]))

    def test_catch_all_does_not_double_report_specific_rule(self):
        _, report = self.scan(
            {
                "src/core/placeholder_states.cpp": (
                    "namespace dg::core::placeholder { // placeholder namespace\n"
                )
            }
        )
        self.assertEqual(
            [f["rule"] for f in report["findings"]], ["PH-PLACEHOLDER-STATE"]
        )

    def test_specific_rule_does_not_hide_other_specific_rule_on_same_line(self):
        _, report = self.scan(
            {
                "src/gameplay/scoring.cpp": (
                    "// clean-room hypothesis [hypothesis: U09] // [ASSUMED]\n"
                )
            }
        )
        rules = sorted(f["rule"] for f in report["findings"])
        self.assertEqual(
            rules, ["CLAIM-UNVERIFIED", "GAME-CLEANROOM-MARKER", "GAME-HYPOTHESIS"]
        )

    def test_multiple_variants_per_rule(self):
        variants = {
            "PH-HASHED-BLOCK": [
                "placeholder_min = 0.25f;",
                "placeholder_quads = 0;",
                "hash-derived placeholder colors",
            ],
            "PH-5X7-FALLBACK-GLYPH": [
                "// embedded 5x7 bitmap fallback",
                "bool via_bitmap = false;",
                "sum.bitmap_fallback_count++;",
            ],
            "PH-PLACEHOLDER-STATE": [
                "default_placeholder_script()",
                "placeholder::kBootStateName",
                "record_placeholder_demo();",
            ],
            "STUB-DECODE-HOOK": [
                "class Ps4DecodeHookStub final {};",
                'return "ps4-decode-hook-unavailable";',
            ],
            "STUB-RENDER-BACKEND": [
                "class GnmStubRenderer {};",
                "// TODO(ps4-gcm): return real backend",
            ],
            "STUB-PS4-BUILD-GNM-OFF": [
                'RENDER_GNM="${PS4_RENDER_PS4_GNM:-OFF}"',
                "keep the nullptr GCM hook stub",
            ],
            "GAME-RULEHOOK": [
                "const ScoringHooks& hooks",
                "std::vector<UnresolvedMechanic> unresolved_mechanics;",
                "auto p = SessionPolicies{};",
            ],
            "GAME-HYPOTHESIS": [
                "TransitionConfidence::Hypothesized",
                "Confidence::Blocked",
            ],
            "GAME-DIAGNOSTIC-CONTINUE": [
                '{"command", "unknown"}',
                "++stats_.unrouted_events;",
                "return handle_generic(export_value);",
            ],
            "CLAIM-UNVERIFIED": [
                "// [unverified] hardware double-init behavior",
                "hardware sceVideodec2 unavailable/unproven",
                "the gauge reset is assumed",
            ],
        }
        rule_paths = {
            "PH-HASHED-BLOCK": "src/ui/runtime/ui_screen_renderer.cpp",
            "PH-5X7-FALLBACK-GLYPH": "src/ui/font_stack.cpp",
            "PH-PLACEHOLDER-STATE": "src/core/placeholder_states.h",
            "STUB-DECODE-HOOK": "src/video/ps4_decode_hook.cpp",
            "STUB-RENDER-BACKEND": "src/render/ps4/gnm_backend.cpp",
            "STUB-PS4-BUILD-GNM-OFF": "scripts/ps4/ci/build-ps4-full-package.sh",
            "GAME-RULEHOOK": "src/gameplay/search_collection.h",
            "GAME-HYPOTHESIS": "src/gameplay/main_game_session.cpp",
            "GAME-DIAGNOSTIC-CONTINUE": "src/event_runtime/src/event_router.cpp",
            "CLAIM-UNVERIFIED": "src/video/ps4_video_decoder_selection.cpp",
        }
        for rule_id, lines in variants.items():
            with self.subTest(rule=rule_id):
                _, report = self.scan({rule_paths[rule_id]: "\n".join(lines) + "\n"})
                got = [
                    f for f in report["findings"] if f["rule"] == rule_id
                ]
                self.assertEqual(len(got), len(lines))
                self.assertEqual(sorted(f["line"] for f in got), list(range(1, len(lines) + 1)))

    def test_negated_unverified_claim_is_not_flagged(self):
        _, report = self.scan(
            {"src/gameplay/scoring.cpp": "// defaults are never assumed zero (U07).\n"}
        )
        self.assertEqual(report["findings"], [])

    def test_decode_hook_not_open_error_is_not_a_stub(self):
        _, report = self.scan(
            {"src/video/ps4_ffmpeg_hook.cpp": 'setError(error, "FFmpeg decode hook is not open");\n'}
        )
        self.assertEqual(report["findings"], [])


class ScopeAndAllowlistTests(FixtureMixin, unittest.TestCase):
    def test_tests_and_third_party_directories_excluded(self):
        _, report = self.scan(
            {
                "src/ui/tests/test_screen.cpp": "placeholder_color(); 5x7 bitmap_fallback\n",
                "src/ui/third_party/vendor.cpp": "placeholder_states.cpp\n",
                "src/third_party/lib/x.cpp": "class Ps4DecodeHookStub {};\n",
                "src/ui/test_font.cpp": "bitmap_font::glyph_rows();\n",
                "scripts/ps4/tests/fixture.sh": '"-DDG_RENDER_PS4_GNM=OFF"\n',
            }
        )
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["summary"]["files_scanned"], 0)

    def test_non_source_files_excluded(self):
        _, report = self.scan(
            {
                "src/README.md": "placeholder_states placeholder_color 5x7\n",
                "docs/note.txt": "RuleHooks ScoringHooks\n",
                "src/icon0.png": "placeholder\n",
            }
        )
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["summary"]["files_scanned"], 0)

    def test_loc_formatter_placeholder_syntax_is_benign(self):
        _, report = self.scan(
            {
                "src/text/loc_formatter.cpp": (
                    "// Parse {0} and {name} placeholder tokens.\n"
                    "// Placeholder {0} without a translation keeps the key.\n"
                )
            }
        )
        self.assertEqual(report["findings"], [])
        self.assertEqual(report["summary"]["suppressed_benign"], 2)
        self.assertEqual(
            [s["allowlist"] for s in report["suppressed"]], ["AL-01", "AL-01"]
        )
        self.assertTrue(all(s["reason"] for s in report["suppressed"]))

    def test_wav_header_and_video_manifest_placeholders_are_benign(self):
        _, report = self.scan(
            {
                "src/audio/include/dg/audio/wav_io.hpp": (
                    "// The header is written on open() with placeholder sizes and patched on finish().\n"
                ),
                "src/runtime/video_manifest.cpp": (
                    '// placeholder (e.g. "movie_{index:02d}.mp4").\n'
                ),
            }
        )
        self.assertEqual(report["findings"], [])
        self.assertEqual(
            sorted(s["allowlist"] for s in report["suppressed"]), ["AL-02", "AL-03"]
        )

    def test_allowlist_is_path_scoped(self):
        _, report = self.scan(
            {
                "src/text/loc_formatter.cpp": "// placeholder {0}\n",
                "src/other/parser.cpp": "// placeholder {0}\n",
            }
        )
        self.assertEqual(
            [(f["rule"], f["path"]) for f in report["findings"]],
            [("PH-GENERIC-PLACEHOLDER", "src/other/parser.cpp")],
        )
        self.assertEqual(
            [(s["allowlist"], s["path"]) for s in report["suppressed"]],
            [("AL-01", "src/text/loc_formatter.cpp")],
        )

    def test_allowlist_is_rule_scoped(self):
        _, report = self.scan(
            {
                "src/platform/paths_ps4.cpp": (
                    "// getcwd() is an ENOSYS stub in OpenOrbis; placeholder asset\n"
                )
            }
        )
        # The specific STUB-RENDER-BACKEND hit is allowlisted (AL-07); the
        # catch-all is not evaluated on a line already classified by a
        # specific rule, so the line is suppressed rather than double-reported.
        self.assertEqual(report["findings"], [])
        self.assertEqual(
            [s["allowlist"] for s in report["suppressed"]], ["AL-07"]
        )

        # AL-07 only applies to STUB-RENDER-BACKEND; a generic placeholder
        # marker on the same allowlisted path is still reported.
        _, report2 = self.scan(
            {"src/platform/paths_ps4.cpp": "// placeholder asset path\n"}
        )
        self.assertEqual(
            [f["rule"] for f in report2["findings"]], ["PH-GENERIC-PLACEHOLDER"]
        )
        self.assertEqual(report2["suppressed"], [])


class ReportShapeTests(FixtureMixin, unittest.TestCase):
    def test_report_schema_and_fields(self):
        _, report = self.scan(
            {
                "src/ui/runtime/ui_screen_renderer.cpp": (
                    "brush.color = placeholder_color(hash);\n"
                    "brush.alpha = placeholder_alpha;\n"
                ),
                "src/text/loc_formatter.cpp": "// {0} placeholder\n",
            }
        )
        self.assertEqual(report["schema"], "dgps4.placeholder-scan.v1")
        self.assertEqual(report["tool"], "tools/qa/placeholder_scan.py")
        self.assertEqual(report["scanner_version"], ps.SCANNER_VERSION)
        self.assertRegex(report["config_sha256"], r"^[0-9a-f]{64}$")
        summary = report["summary"]
        self.assertEqual(summary["files_scanned"], 2)
        self.assertEqual(summary["rules"], len(ps.build_rules()))
        self.assertEqual(summary["allowlist_entries"], len(ps.build_allowlist()))
        self.assertEqual(summary["findings"], 2)
        self.assertEqual(summary["suppressed_benign"], 1)
        self.assertEqual(summary["by_rule"], {"PH-HASHED-BLOCK": 2})
        self.assertEqual(summary["by_severity"], {"high": 2})
        self.assertEqual(summary["suppressed_by_allowlist"], {"AL-01": 1})
        for f in report["findings"]:
            for key in (
                "rule",
                "category",
                "severity",
                "path",
                "line",
                "match",
                "text",
                "line_hash",
                "gaps",
            ):
                self.assertIn(key, f)
            self.assertGreaterEqual(f["line"], 1)
            self.assertRegex(f["line_hash"], r"^[0-9a-f]{16}$")
            self.assertIsInstance(f["gaps"], list)
            self.assertLessEqual(len(f["text"]), ps.MAX_TEXT_LEN)
        self.assertEqual(
            [(f["path"], f["line"]) for f in report["findings"]],
            [
                ("src/ui/runtime/ui_screen_renderer.cpp", 1),
                ("src/ui/runtime/ui_screen_renderer.cpp", 2),
            ],
        )

    def test_report_is_deterministic(self):
        files = {
            "src/ui/runtime/ui_screen_renderer.cpp": "placeholder_color();\n",
            "src/ui/font_stack.cpp": "via_bitmap = true;\n",
            "src/gameplay/bar_rules.cpp": "RuleHooks hooks;\n",
            "src/text/loc_formatter.cpp": "// placeholder {0}\n",
        }
        root = self.make_tree(files)
        first = json.dumps(ps.scan_repository(root), sort_keys=True)
        second = json.dumps(ps.scan_repository(root), sort_keys=True)
        self.assertEqual(first, second)

    def test_findings_are_sorted(self):
        _, report = self.scan(
            {
                "src/ui/font_stack.cpp": "via_bitmap = true;\n",
                "src/ui/runtime/ui_screen_renderer.cpp": (
                    "placeholder_color();\nplaceholder_alpha();\n"
                ),
                "src/gameplay/bar_rules.cpp": "RuleHooks hooks;\n",
            }
        )
        keys = [
            (f["path"], f["line"], f["rule"]) for f in report["findings"]
        ]
        self.assertEqual(keys, sorted(keys))

    def test_line_fingerprint_is_stable_across_whitespace_changes(self):
        root1 = self.make_tree(
            {"src/ui/font_stack.cpp": "    via_bitmap = true;   // note\n"}
        )
        root2 = self.make_tree(
            {"src/ui/font_stack.cpp": "via_bitmap = true; // note\n"}
        )
        f1 = ps.scan_repository(root1)["findings"][0]
        f2 = ps.scan_repository(root2)["findings"][0]
        self.assertEqual(f1["line_hash"], f2["line_hash"])

    def test_benign_allowlist_entries_are_unique_and_documented(self):
        ids = [a.id for a in ps.build_allowlist()]
        self.assertEqual(len(ids), len(set(ids)))
        for entry in ps.build_allowlist():
            self.assertTrue(entry.reason.strip())
            self.assertTrue(entry.path)
            self.assertTrue(entry.pattern)
        rule_ids = {r.id for r in ps.build_rules()}
        for entry in ps.build_allowlist():
            self.assertTrue(entry.rule == "*" or entry.rule in rule_ids)

    def test_all_rule_gap_ids_exist_in_release_gaps_when_available(self):
        gaps_path = REPO_ROOT / "analysis" / "release_gaps.json"
        if not gaps_path.is_file():
            self.skipTest("analysis/release_gaps.json not present")
        payload = json.loads(gaps_path.read_text(encoding="utf-8"))
        known = set()

        def walk(node):
            if isinstance(node, dict):
                gid = node.get("id")
                if isinstance(gid, str):
                    known.add(gid)
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for item in node:
                    walk(item)

        walk(payload)
        for rule in ps.build_rules():
            for gap in rule.gaps:
                with self.subTest(rule=rule.id, gap=gap):
                    self.assertIn(gap, known)


class GateTests(FixtureMixin, unittest.TestCase):
    def _baseline(self, root, findings_files):
        for rel, content in findings_files.items():
            write_source(root / rel, content)
        baseline = root / "analysis" / "placeholder_scan.json"
        code, out, err = run_cli(["--root", root, "--write-baseline", "analysis/placeholder_scan.json"])
        self.assertEqual(code, 0, err)
        self.assertIn("placeholder baseline written", out)
        self.assertTrue(baseline.is_file())
        return baseline

    def test_gate_passes_when_tree_matches_baseline(self):
        root = self.make_tree({})
        self._baseline(root, {"src/ui/font_stack.cpp": "via_bitmap = true;\n"})
        code, out, err = run_cli(["--root", root, "--gate"])
        self.assertEqual(code, 0, out + err)
        self.assertIn("placeholder gate: PASS", out)
        self.assertIn("new:      0", out)
        self.assertIn("stale:    0", out)

    def test_gate_fails_on_new_finding(self):
        root = self.make_tree({})
        self._baseline(root, {"src/ui/font_stack.cpp": "via_bitmap = true;\n"})
        extra = root / "src" / "gameplay" / "bar_rules.cpp"
        write_source(extra, "struct RuleHooks {};\n")
        code, out, err = run_cli(
            ["--root", root, "--gate", "--json-out", "build/gate.json"]
        )
        self.assertEqual(code, 1, out + err)
        self.assertIn("placeholder gate: FAIL", out)
        self.assertIn("NEW [GAME-RULEHOOK]", out)
        payload = json.loads((root / "build" / "gate.json").read_text(encoding="utf-8"))
        gate = payload["gate"]
        self.assertFalse(gate["passed"])
        self.assertEqual(gate["new_count"], 1)
        self.assertEqual(gate["stale_count"], 0)
        self.assertEqual(gate["new"][0]["path"], "src/gameplay/bar_rules.cpp")
        self.assertTrue(gate["config_match"])

    def test_gate_fails_on_new_rule_on_existing_line(self):
        root = self.make_tree({})
        self._baseline(root, {"src/gameplay/scoring.cpp": "// clean-room scoring\n"})
        path = root / "src" / "gameplay" / "scoring.cpp"
        write_source(path, "// clean-room scoring hypothesis\n")
        code, out, _ = run_cli(["--root", root, "--gate"])
        self.assertEqual(code, 1)
        self.assertIn("NEW [GAME-HYPOTHESIS]", out)

    def test_stale_warns_by_default_and_fails_with_strict_stale(self):
        root = self.make_tree({})
        self._baseline(
            root,
            {
                "src/ui/font_stack.cpp": "via_bitmap = true;\n",
                "src/gameplay/bar_rules.cpp": "RuleHooks hooks;\n",
            },
        )
        (root / "src" / "gameplay" / "bar_rules.cpp").unlink()
        code, out, _ = run_cli(["--root", root, "--gate"])
        self.assertEqual(code, 0)
        self.assertIn("placeholder gate: PASS", out)
        self.assertIn("stale:    1", out)
        self.assertIn("STALE [GAME-RULEHOOK]", out)
        self.assertIn("note: run --write-baseline", out)

        code, out, _ = run_cli(["--root", root, "--gate", "--strict-stale"])
        self.assertEqual(code, 1)
        self.assertIn("placeholder gate: FAIL", out)
        self.assertIn("--strict-stale is set", out)

    def test_config_mismatch_fails_gate(self):
        root = self.make_tree({})
        baseline = self._baseline(root, {"src/ui/font_stack.cpp": "via_bitmap = true;\n"})
        payload = json.loads(baseline.read_text(encoding="utf-8"))
        payload["config_sha256"] = "0" * 64
        baseline.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        code, out, _ = run_cli(["--root", root, "--gate"])
        self.assertEqual(code, 1)
        self.assertIn("MISMATCH", out)
        self.assertIn("config_sha256 does not match", out)

    def test_fail_on_any_fails_even_with_matching_baseline(self):
        root = self.make_tree({})
        self._baseline(root, {"src/ui/font_stack.cpp": "via_bitmap = true;\n"})
        code, _, _ = run_cli(["--root", root, "--gate"])
        self.assertEqual(code, 0)
        code, out, _ = run_cli(["--root", root, "--gate", "--fail-on-any"])
        self.assertEqual(code, 1)
        self.assertIn("--fail-on-any is set", out)

    def test_missing_or_invalid_baseline_returns_usage_error(self):
        root = self.make_tree({"src/ui/font_stack.cpp": "via_bitmap = true;\n"})
        code, _, err = run_cli(["--root", root, "--gate"])
        self.assertEqual(code, 2)
        self.assertIn("baseline not found", err)

        bad = root / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        code, _, err = run_cli(["--root", root, "--gate", "--baseline", bad])
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

        wrong_schema = root / "wrong.json"
        wrong_schema.write_text(
            json.dumps({"schema": "other", "findings": []}), encoding="utf-8"
        )
        code, _, err = run_cli(["--root", root, "--gate", "--baseline", wrong_schema])
        self.assertEqual(code, 2)
        self.assertIn("unsupported baseline schema", err)

        missing_findings = root / "nofindings.json"
        missing_findings.write_text(
            json.dumps({"schema": ps.SCHEMA}), encoding="utf-8"
        )
        code, _, err = run_cli(
            ["--root", root, "--gate", "--baseline", missing_findings]
        )
        self.assertEqual(code, 2)
        self.assertIn("no findings array", err)

    def test_gate_accepts_explicit_relative_baseline(self):
        root = self.make_tree({})
        for rel, content in {"src/ui/font_stack.cpp": "via_bitmap = true;\n"}.items():
            write_source(root / rel, content)
        baseline = root / "custom" / "base.json"
        code, _, err = run_cli(
            ["--root", root, "--write-baseline", "custom/base.json"]
        )
        self.assertEqual(code, 0, err)
        code, out, err = run_cli(
            ["--root", root, "--gate", "--baseline", "custom/base.json"]
        )
        self.assertEqual(code, 0, out + err)
        self.assertIn("custom/base.json", out)
        self.assertTrue(baseline.is_file())

    def test_baseline_contains_no_absolute_root_path(self):
        root = self.make_tree({})
        _ = self._baseline(root, {"src/ui/font_stack.cpp": "via_bitmap = true;\n"})
        text = (root / "analysis" / "placeholder_scan.json").read_text(encoding="utf-8")
        self.assertNotIn(str(root).replace("\\", "\\\\"), text)
        self.assertNotIn(str(root), text)

    def test_gate_with_json_emits_combined_payload_only(self):
        root = self.make_tree({})
        self._baseline(root, {"src/ui/font_stack.cpp": "via_bitmap = true;\n"})
        code, out, err = run_cli(["--root", root, "--gate", "--json"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["schema"], ps.SCHEMA)
        self.assertTrue(payload["gate"]["passed"])
        self.assertEqual(payload["summary"]["findings"], 1)


class CliTests(FixtureMixin, unittest.TestCase):
    def test_json_output_is_valid_and_matches_scan(self):
        root = self.make_tree(
            {"src/ui/font_stack.cpp": "via_bitmap = true;\n"}
        )
        code, out, err = run_cli(["--root", root, "--json"])
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload, ps.scan_repository(root))

    def test_json_out_writes_report(self):
        root = self.make_tree(
            {"src/ui/font_stack.cpp": "via_bitmap = true;\n"}
        )
        code, out, err = run_cli(["--root", root, "--json-out", "build/scan.json", "--summary-only"])
        self.assertEqual(code, 0, err)
        payload = json.loads((root / "build" / "scan.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["summary"]["findings"], 1)
        self.assertIn("placeholder scan:", out)

    def test_text_output_lists_each_finding_with_file_line(self):
        root = self.make_tree(
            {
                "src/ui/font_stack.cpp": "via_bitmap = true;\n",
                "src/ui/runtime/ui_screen_renderer.cpp": "placeholder_color();\n",
            }
        )
        code, out, err = run_cli(["--root", root])
        self.assertEqual(code, 0, err)
        self.assertIn("src/ui/font_stack.cpp:1", out)
        self.assertIn("PH-5X7-FALLBACK-GLYPH", out)
        self.assertIn("src/ui/runtime/ui_screen_renderer.cpp:1", out)
        self.assertIn("PH-HASHED-BLOCK", out)

    def test_show_suppressed_lists_allowlisted_lines(self):
        root = self.make_tree(
            {"src/text/loc_formatter.cpp": "// placeholder {0}\n"}
        )
        code, out, _ = run_cli(["--root", root, "--show-suppressed"])
        self.assertEqual(code, 0)
        self.assertIn("AL-01", out)
        self.assertIn("src/text/loc_formatter.cpp:1", out)

    def test_list_rules_prints_catalog_and_allowlist(self):
        code, out, err = run_cli(["--list-rules"])
        self.assertEqual(code, 0, err)
        for rule in ps.build_rules():
            self.assertIn(rule.id, out)
        for entry in ps.build_allowlist():
            self.assertIn(entry.id, out)
        self.assertIn("Allowlist", out)

    def test_missing_root_returns_usage_error(self):
        code, _, err = run_cli(["--root", "Z:/definitely/missing/path/xyz"])
        self.assertEqual(code, 2)
        self.assertIn("root directory not found", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
