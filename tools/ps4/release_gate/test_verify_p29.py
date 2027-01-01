#!/usr/bin/env python3
"""Unit tests for tools/ps4/release_gate/verify_p29.py (p85 S6, agent-19).

Run: python tools/ps4/release_gate/test_verify_p29.py
Standard library only.  Positive fixture builds a minimal tree containing every
p29 property (canonical emitters, memory/fatal wiring, stale-doc sweep, 12-row
PENDING signoff) to prove the verifier does not produce false failures, then
mutates one property per test to prove each check can fail.
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL_REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))

import verify_p29 as v  # noqa: E402


SIGNOFF_TEMPLATE = """# PS4 release sign-off - wave 5 real faithful port

| # | Gate | Status | Evidence |
| --- | --- | --- | --- |
| 1 | boot | PENDING | - |
| 2 | gnm first-light | PENDING | - |
| 3 | ui 2d | PENDING | - |
| 4 | audio | PENDING | - |
| 5 | video | PENDING | - |
| 6 | pad | PENDING | - |
| 7 | saves | PENDING | - |
| 8 | telemetry and fatal | PENDING | - |
| 9 | console commands | PENDING | - |
| 10 | cleanup | PENDING | - |
| 11 | evidence manifest | PENDING | - |
| 12 | workflow evaluation | PENDING | - |

## Hardware release sign-off record

- run id: `<run-id>`
- telemetry sha256: `<64 hex>`
"""


REPORT_OK = """# p29 - Device markers, telemetry and 12-gate signoff wiring

## Summary
Wired canonical device markers: ui_2d, video, saves, console_commands, cleanup, pad,
audio keys, MEMORY_TOTAL snapshots and the PS4 ELF fatal injection path.
Offline selftest and evaluator commands were run and recorded.

## Findings
All 12 gates wired; on-console runs remain PENDING until hardware evidence exists.

## Changes
Updated src/ps4_app, src/ui/ps4, src/render/ps4, docs and scripts/ps4/device.

## Verification
Selftest counts and evaluator exit codes recorded. No hardware evidence claimed.

## Handoff / Next steps
Console run pending; collect telemetry.log and captures then run signoff --strict.
The frozen evaluator contract was not modified; all canonical marker names are emitted by the
PS4-reachable sources and the docs no longer describe the wave 1-4 clean-room skeleton. The
remaining hardware gates stay PENDING until a real console run produces telemetry.log,
evidence_manifest.json and PNG captures; synthetic fixtures are never accepted as sign-off.
"""


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_positive_tree(root: Path) -> None:
    # --- src emitters -----------------------------------------------------
    write(
        root,
        "src/ps4_app/runtime_facade.cpp",
        "\n".join(
            [
                "// RuntimeFacade",
                "emit(StartupMilestone::PlatformReady);",
                "emit(StartupMilestone::PackageReady);",
                "emit(StartupMilestone::TitleReady);",
                "emit(StartupMilestone::InteractiveReady);",
                "emit(StartupMilestone::StartupComplete);",
            ]
        ) + "\n",
    )
    write(
        root,
        "src/ps4_app/ps4_entry.cpp",
        "\n".join(
            [
                "// PS4 entry",
                "telemetry.milestone(StartupMilestone::ProcessStart);",
                "facade.setMilestoneSink([&](StartupMilestone m) { telemetry.milestone(m); });",
                "const bool fatal = args.fatal_inject;",
                "if (fatal) telemetry.install_fatal_handler(&err);",
                "telemetry.log_memory_snapshot();",
            ]
        ) + "\n",
    )
    write(
        root,
        "src/render/ps4/ps4_firstlight_main.cpp",
        "\n".join(
            [
                'std::printf("first-light: frame %d presented (frame_index=%llu rejected=0)\\n", f, i);',
                'std::printf("first-light: RESULT PASS\\n");',
                'std::printf("first-light: RESULT FAIL\\n");',
            ]
        ) + "\n",
    )
    write(
        root,
        "src/ui/ps4/ps4_ui2d_main.cpp",
        'std::printf("ui_2d: RESULT %s\\n", ok ? "PASS" : "failed");\n',
    )
    write(
        root,
        "src/render/ps4/ps4_video_smoke_main.cpp",
        'std::printf("video: RESULT PASS\\n");\nstd::printf("video: RESULT FAIL\\n");\n',
    )
    write(
        root,
        "src/probe/ps4_probe_core.cpp",
        "\n".join(
            [
                'std::printf("pad: RESULT PASS\\n");',
                'std::printf("pad: RESULT FAIL\\n");',
                'std::printf("saves: RESULT PASS\\n");',
                'std::printf("saves: RESULT FAIL\\n");',
                'std::printf("console_commands: RESULT PASS\\n");',
                'std::printf("console_commands: RESULT FAIL\\n");',
                'std::printf("cleanup: RESULT PASS\\n");',
                'std::printf("cleanup: RESULT FAIL\\n");',
                'std::printf("audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0\\n");',
            ]
        ) + "\n",
    )

    # --- evaluator contract literals -------------------------------------
    # Emit every frozen pattern as a literal substring (no Python repr escaping)
    # exactly as it appears in the real device_run.py regex lists.
    device_run = "# frozen evaluator contract fixture\n" + "\n".join(
        "# pattern: " + literal for literal in v.EVALUATOR_CONTRACT_LITERALS
    ) + "\n"
    write(root, "scripts/ps4/device/device_run.py", device_run)
    write(
        root,
        "analysis/ps4/device_markers.json",
        json.dumps({"schema": "dgps4.device_markers.v1", "gates": [{}] * 12, "markers": [{}] * 30}) + "\n",
    )

    # --- stale-free docs --------------------------------------------------
    write(
        root,
        "docs/ps4/device_testing.md",
        "# Device testing\nPS4 ELF emits six milestones; host main.cpp is a 3-milestone skeleton.\n"
        "ui_2d: RESULT PASS with capture; video: RESULT PASS with capture; saves: RESULT PASS; "
        "console_commands: RESULT PASS; PS4 ELF fatal injection with logs/fatal_injection.log.\n"
        "Full-profile runs use --full-startup; caps remain [ASSUMED] pending console timing.\n",
    )
    write(
        root,
        "docs/architecture/telemetry.md",
        "# Telemetry\nHost skeleton src/main.cpp emits three milestones; PS4 entry emits all six.\n",
    )
    write(root, "docs/ps4/device_run_checklist.md", "# Checklist\nSave root `/data/DrunkenGoddessReflux`.\n")
    write(root, "docs/ps4/release_signoff.md", SIGNOFF_TEMPLATE)
    write(root, "docs/ps4/runtime_entry.md", "# Runtime entry\nReal GNM runtime flow.\n")
    write(root, "docs/ps4/runtime_constraints.md", "# Constraints\nTarget: original UE 5.8 shipping build.\n")
    write(root, "reports/tasks/p29.md", REPORT_OK)


class VerifyP29UnitTests(unittest.TestCase):
    def test_dynamic_marker_ignores_cpp_scope_and_substrings(self) -> None:
        sources = [
            {
                "rel": "src/persistence/src/service.cpp",
                "text": "",
                "code_lines": [
                    (1, "return dg::save::canonical_culture_name(value);"),
                    (2, 'out.detail = "refusing to overwrite newer system save: failed";'),
                    (3, 'std::printf("video-smoke: RESULT PASS\\n");'),
                ],
            }
        ]
        for namespace, pattern in (
            ("save", r"(?<![A-Za-z0-9_])saves?"),
            ("video", r"(?<![A-Za-z0-9_-])video"),
        ):
            pass_hits, fail_hits = v._dynamic_marker_hits(sources, pattern)
            self.assertEqual(pass_hits, [], namespace)
            self.assertEqual(fail_hits, [], namespace)

    def test_dynamic_marker_detects_ternary_and_multiline(self) -> None:
        sources = [
            {
                "rel": "src/ui/ps4/ps4_ui2d_main.cpp",
                "text": "",
                "code_lines": [
                    (1, 'std::printf("ui_2d: RESULT %s\\n", ok ? "PASS" : "failed");'),
                ],
            },
            {
                "rel": "src/ps4_app/console.cpp",
                "text": "",
                "code_lines": [
                    (1, 'std::cout << "console_commands: RESULT "'),
                    (2, '          << (ok ? "PASS" : "FAIL") << "\\n";'),
                ],
            },
        ]
        ui_pass, ui_fail = v._dynamic_marker_hits(sources, r"(?<![A-Za-z0-9_])ui_2d")
        self.assertEqual([(h["file"], h["line"]) for h in ui_pass], [("src/ui/ps4/ps4_ui2d_main.cpp", 1)])
        self.assertEqual([(h["file"], h["line"]) for h in ui_fail], [("src/ui/ps4/ps4_ui2d_main.cpp", 1)])
        cc_pass, cc_fail = v._dynamic_marker_hits(sources, r"(?<![A-Za-z0-9_])console_commands")
        self.assertEqual([(h["file"], h["line"]) for h in cc_pass], [("src/ps4_app/console.cpp", 1)])
        self.assertEqual([(h["file"], h["line"]) for h in cc_fail], [("src/ps4_app/console.cpp", 1)])

    def test_dynamic_marker_requires_result_for_pass(self) -> None:
        sources = [
            {
                "rel": "src/x.cpp",
                "text": "",
                "code_lines": [(1, 'std::printf("saves: PASS (not canonical)\\n");')],
            }
        ]
        pass_hits, _ = v._dynamic_marker_hits(sources, r"(?<![A-Za-z0-9_])saves?")
        self.assertEqual(pass_hits, [])

    def test_report_check_states(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            res = v.check_p29_report(root)
            self.assertEqual(res["status"], "BLOCKED")

            write(root, v.REPORT_REL, REPORT_OK)
            res = v.check_p29_report(root)
            self.assertEqual(res["status"], "PASS", res)

            write(root, v.REPORT_REL, REPORT_OK + "\n- [ ] claim without evidence\n")
            res = v.check_p29_report(root)
            self.assertEqual(res["status"], "FAIL")
            self.assertTrue(any("unchecked" in p for p in res["problems"]))

            write(root, v.REPORT_REL, "# p29\n## Summary\nshort\n")
            res = v.check_p29_report(root)
            self.assertEqual(res["status"], "FAIL")
            self.assertTrue(any("too small" in p for p in res["problems"]))
            self.assertTrue(any("missing required headings" in p for p in res["problems"]))

    def test_positive_tree_passes_all_static_checks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_positive_tree(root)
            self.assertEqual(v.check_p29_report(root)["status"], "PASS")
            emitters = v.check_emitters(root)
            self.assertEqual(emitters["status"], "PASS", json.dumps([r for r in emitters["requirements"] if r["status"] != "PASS"], indent=2))
            self.assertEqual(emitters["failed"], 0)
            stale = v.check_stale_docs(root)
            self.assertEqual(stale["status"], "PASS", json.dumps([i for i in stale["items"] if i["status"] != "PASS"], indent=2))
            signoff = v.check_signoff_truth(root)
            self.assertEqual(signoff["status"], "PASS", signoff)
            result = v.verify_tree(root, run_selftests=False, run_evaluator=False, git_meta={"available": False})
            self.assertEqual(result["overall"], "PASS", result)
            self.assertEqual(result["exit_code"], 0)

    def test_tree_without_report_is_blocked_not_failed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_positive_tree(root)
            (root / v.REPORT_REL).unlink()
            result = v.verify_tree(root, run_selftests=False, run_evaluator=False, git_meta={"available": False})
            self.assertEqual(result["overall"], "BLOCKED")
            self.assertEqual(result["exit_code"], 3)
            # Detailed checks still record the real baseline gaps honestly.
            self.assertEqual(result["checks"][0]["id"], "p29_report")
            self.assertEqual(result["checks"][0]["status"], "BLOCKED")

    def test_legacy_ui2d_only_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_positive_tree(root)
            write(root, "src/ui/ps4/ps4_ui2d_main.cpp", 'std::printf("ui2d: RESULT PASS\\n");\n')
            emitters = v.check_emitters(root)
            self.assertEqual(emitters["status"], "FAIL")
            req = {r["id"]: r for r in emitters["requirements"]}["ui_2d_canonical_markers"]
            self.assertEqual(req["status"], "FAIL")

    def test_missing_memory_or_fatal_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_positive_tree(root)
            write(
                root,
                "src/ps4_app/ps4_entry.cpp",
                "telemetry.milestone(StartupMilestone::ProcessStart);\n"
                "facade.setMilestoneSink([&](StartupMilestone m) { telemetry.milestone(m); });\n",
            )
            reqs = {r["id"]: r for r in v.check_emitters(root)["requirements"]}
            self.assertEqual(reqs["telemetry_memory_scheduled"]["status"], "FAIL")
            self.assertEqual(reqs["telemetry_fatal_ps4_elf_path"]["status"], "FAIL")

    def test_stale_doc_fails_and_shared_owner_is_pending(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_positive_tree(root)
            write(
                root,
                "docs/ps4/device_testing.md",
                "`drunken_goddess` emits 3 milestones; **PENDING**: device UI harness/wiring + marker/capture\n"
                "Proposed fallback save roots `/data/DGR-PS4` and `/data/drunken-goddess-reflux`.\n",
            )
            write(
                root,
                "docs/ps4/runtime_entry.md",
                "# Runtime entry\n(`Software` 1280x720 default) shell flow.\n",
            )
            with (root / "scripts/ps4/device/device_run.py").open("a", encoding="utf-8") as handle:
                handle.write('DEFAULT_TITLE_ID = "DGOD00001"\n')
            stale = v.check_stale_docs(root)
            self.assertEqual(stale["status"], "FAIL")
            statuses = {i["id"]: i["status"] for i in stale["items"]}
            self.assertEqual(statuses["STALE-01"], "FAIL")
            self.assertEqual(statuses["STALE-03"], "FAIL")
            # Shared-owner items never count as p29 failures.
            self.assertEqual(stale["shared_pending"], 3)
            self.assertTrue(all(statuses[f"STALE-{n:02d}"] == "PENDING" for n in (6, 12, 16)))

    def test_signoff_truth_rejects_premature_pass_and_filled_record(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_positive_tree(root)
            bad = SIGNOFF_TEMPLATE.replace("| 3 | ui 2d | PENDING | - |", "| 3 | ui 2d | PASS | screenshot |")
            write(root, "docs/ps4/release_signoff.md", bad)
            self.assertEqual(v.check_signoff_truth(root)["status"], "FAIL")

            filled = SIGNOFF_TEMPLATE.replace("<run-id>", "run-2026").replace("<64 hex>", "a" * 64)
            write(root, "docs/ps4/release_signoff.md", filled)
            self.assertEqual(v.check_signoff_truth(root)["status"], "FAIL")

            write(root, "docs/ps4/release_signoff.md", "# empty\n")
            self.assertEqual(v.check_signoff_truth(root)["status"], "FAIL")

    def test_missing_ref_is_blocked_exit3(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = v.main([
                    "--repo", str(REAL_REPO),
                    "--ref", "refs/heads/agent-19-does-not-exist-p29",
                    "--out", str(out),
                ])
            self.assertEqual(rc, 3)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["overall"], "BLOCKED")
            self.assertEqual(data["checks"][0]["status"], "BLOCKED")

    def test_selftests_and_evaluator_truth_on_real_repo(self) -> None:
        selftests = v.check_selftests(REAL_REPO)
        self.assertEqual(selftests["status"], "PASS", json.dumps(selftests, indent=2))
        device_entry = next(e for e in selftests["entries"] if e["id"] == "device_selftest")
        self.assertEqual(device_entry["status"], "PASS")
        self.assertGreaterEqual(device_entry["passed"], 90)
        evaluator = v.check_evaluator_truth(REAL_REPO)
        self.assertEqual(evaluator["status"], "PASS", json.dumps(evaluator, indent=2))
        base = {c["id"]: c for c in evaluator["cases"]}
        for cid in (
            "empty_run_is_pending_exit3",
            "require_manifest_missing_fails_exit2",
            "signoff_strict_pending_exit3",
            "evidence_manifest_roundtrip_and_tamper",
        ):
            self.assertEqual(base[cid]["status"], "PASS", base[cid])


if __name__ == "__main__":
    unittest.main(verbosity=2)
