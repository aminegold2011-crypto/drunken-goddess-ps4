#!/usr/bin/env python3
"""Host unit tests for tools/ps4/p28/verify_p28.py (stdlib unittest only).

Run: python tools/ps4/p28/test_verify_p28.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import verify_p28 as v  # noqa: E402


def _state_line(seq, name, prev, visits, coverage, *, frame=0, elapsed=0, dwell=0):
    return (
        f"2026-12-30T00:00:00Z [INFO ] telemetry: STATE seq={seq} name={name} "
        f"prev={prev} trigger=test_trigger detail=- frame={frame} "
        f"elapsed_ms={elapsed} dwell_ms={dwell} visits={visits} "
        f"coverage={coverage}/9"
    )


def _full_flow_log() -> str:
    lines = []
    prev = "none"
    for index, name in enumerate(v.FLOW_STATES, start=1):
        lines.append(
            _state_line(
                1 if index == 1 else index,
                name,
                prev,
                1,
                index,
                frame=index * 60,
                elapsed=index * 10,
                dwell=10,
            )
        )
        prev = name
    lines.append(
        "2026-12-30T00:00:00Z [INFO ] telemetry: STATE_SUMMARY transitions=9 "
        "coverage=9/9 missing=none current=save_load frame=600 elapsed_ms=100 "
        "visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,"
        "settings:1,save_load:1"
    )
    return "\n".join(lines) + "\n"


class ReadelfParsingTests(unittest.TestCase):
    def test_parse_needed(self):
        text = (
            " 0x0000000000000001 (NEEDED)             Shared library: [libkernel.so]\n"
            " 0x0000000000000001 (NEEDED)             Shared library: [libSceGnmDriver.so]\n"
            " 0x0000000000000001 (NEEDED)             Shared library: [libkernel.so]\n"
            " 0x0000000000000000 (SONAME)             Library soname: [drunken_goddess]\n"
        )
        self.assertEqual(v.parse_needed(text), ["libSceGnmDriver.so", "libkernel.so"])

    def test_parse_readelf_symbols_defined_undefined_main(self):
        text = "\n".join(
            [
                "Symbol table '.dynsym' contains 3 entries:",
                "   Num:    Value          Size Type    Bind   Vis      Ndx Name",
                "     1: 0000000000000000     0 FUNC    GLOBAL DEFAULT  UND sceGnmSubmitDone@LIBSceGnmDriver",
                "     2: 0000000000000000     0 FUNC    GLOBAL DEFAULT    1 main",
                "Symtab '.symtab' contains 2 entries:",
                "   7907: 0000000000000020  6816 FUNC    GLOBAL DEFAULT    1 main",
                "  12345: 00000000000bd820  1234 FUNC    GLOBAL DEFAULT   15 _ZN2dg7ps4app21RuntimeStateTelemetry5enterENS0_16RuntimeFlowStateE",
                "  12346: 00000000000be3d0   456 FUNC    GLOBAL DEFAULT   15 _ZN2dg7ps4app21RuntimeStateTelemetry6finishEm",
            ]
        )
        parsed = v.parse_readelf_symbols(text)
        defined = {s["name"]: s for s in parsed["defined"]}
        self.assertIn("main", defined)
        self.assertEqual(defined["main"]["bind"], "GLOBAL")
        self.assertIn(
            "_ZN2dg7ps4app21RuntimeStateTelemetry5enterENS0_16RuntimeFlowStateE",
            defined,
        )
        self.assertEqual(
            [s["name"] for s in parsed["undefined"]],
            ["sceGnmSubmitDone@LIBSceGnmDriver"],
        )

    def test_parse_nm_defined(self):
        text = "\n".join(
            [
                "0000000000000020 T main",
                "00000000000bd820 T dg::ps4app::RuntimeStateTelemetry::enter(dg::ps4app::RuntimeFlowState)",
                "00000000000be3d0 T dg::ps4app::RuntimeStateTelemetry::finish(unsigned long)",
                "                 U sceGnmSubmitDone",
            ]
        )
        names = v.parse_nm_defined(text)
        self.assertEqual(len(names), 3)
        self.assertIn("main", names)
        self.assertTrue(any("RuntimeStateTelemetry::enter" in n for n in names))


class StateTelemetryTests(unittest.TestCase):
    def test_full_flow_passes(self):
        result = v.analyze_state_telemetry(_full_flow_log())
        self.assertTrue(result["passed"], result["failed_checks"])
        self.assertEqual(result["details"]["state_order"], list(v.FLOW_STATES))
        self.assertEqual(result["details"]["missing_states"], [])
        self.assertEqual(result["details"]["summary"]["coverage"], "9/9")
        self.assertEqual(
            result["details"]["state_counts"],
            {state: 1 for state in v.FLOW_STATES},
        )

    def test_missing_summary_fails(self):
        log = "\n".join(_full_flow_log().splitlines()[:-1])
        result = v.analyze_state_telemetry(log)
        self.assertFalse(result["passed"])
        self.assertTrue(any("STATE_SUMMARY" in e for e in result["details"]["errors"]))

    def test_partial_flow_fails_full_flow_but_passes_when_allowed(self):
        log = "\n".join(
            [
                _state_line(1, "boot", "none", 1, 1),
                _state_line(2, "title", "boot", 1, 2),
                "2026-12-30T00:00:00Z [INFO ] telemetry: STATE_SUMMARY "
                "transitions=2 coverage=2/9 missing=menu,bar,search,result,pause,"
                "settings,save_load current=title frame=0 elapsed_ms=20 "
                "visits=boot:1,title:1",
            ]
        )
        strict = v.analyze_state_telemetry(log)
        self.assertFalse(strict["passed"])
        relaxed = v.analyze_state_telemetry(log, require_full_flow=False)
        self.assertTrue(relaxed["passed"], relaxed["failed_checks"])

    def test_bad_sequence_prev_and_visits_fail(self):
        log = "\n".join(
            [
                _state_line(1, "boot", "none", 1, 1),
                _state_line(3, "title", "boot", 1, 2),  # seq gap
                _state_line(3, "bar", "boot", 2, 3),  # prev mismatch + bad visits
                _state_line(4, "search", "bar", 1, 4),
            ]
        )
        result = v.analyze_state_telemetry(log, require_full_flow=False)
        errors = "\n".join(result["details"]["errors"])
        self.assertIn("seq=3 expected 2", errors)
        self.assertIn("prev=", errors)
        self.assertIn("visits=2 expected 1", errors)

    def test_repeated_consecutive_state_fails(self):
        log = "\n".join(
            [
                _state_line(1, "boot", "none", 1, 1),
                _state_line(2, "boot", "boot", 2, 1),
            ]
        )
        result = v.analyze_state_telemetry(log, require_full_flow=False)
        self.assertIn("repeated state", "\n".join(result["details"]["errors"]))

    def test_unknown_state_and_bad_coverage_fail(self):
        log = "\n".join(
            [
                _state_line(1, "boot", "none", 1, 1),
                _state_line(2, "nonsense", "boot", 1, 2),
                _state_line(2, "title", "boot", 1, 3),
            ]
        )
        result = v.analyze_state_telemetry(log, require_full_flow=False)
        errors = "\n".join(result["details"]["errors"])
        self.assertIn("unknown state name", errors)
        self.assertIn("coverage=3 expected 2", errors)

    def test_revisit_counts_and_summary_visits(self):
        log = "\n".join(
            [
                _state_line(1, "boot", "none", 1, 1),
                _state_line(2, "title", "boot", 1, 2),
                _state_line(3, "pause", "title", 1, 3),
                _state_line(4, "title", "pause", 2, 3),
                "2026-12-30T00:00:00Z [INFO ] telemetry: STATE_SUMMARY "
                "transitions=4 coverage=3/9 missing=menu,bar,search,result,"
                "settings,save_load current=title frame=3 elapsed_ms=4 "
                "visits=boot:1,title:2,pause:1",
            ]
        )
        result = v.analyze_state_telemetry(log, require_full_flow=False)
        self.assertTrue(result["passed"], result["failed_checks"])
        self.assertEqual(result["details"]["state_counts"]["title"], 2)

    def test_summary_visits_mismatch_fails(self):
        log = _full_flow_log().replace(
            "visits=boot:1,title:1,", "visits=boot:1,title:2,"
        )
        result = v.analyze_state_telemetry(log)
        self.assertFalse(result["passed"])
        self.assertIn("STATE_SUMMARY: visits=", "\n".join(result["details"]["errors"]))

    def test_empty_log_fails(self):
        result = v.analyze_state_telemetry("")
        self.assertFalse(result["passed"])
        errors = "\n".join(result["details"]["errors"])
        self.assertIn("no STATE records", errors)
        self.assertIn("missing STATE_SUMMARY", errors)


class HostDiscoveryTests(unittest.TestCase):
    def test_discovers_ps4_app_tests_and_defaults(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            tests_dir = repo / "tests/ps4_app"
            tests_dir.mkdir(parents=True)
            (tests_dir / "CMakeLists.txt").write_text(
                "add_executable(dg_ps4_app_tests test_runtime_facade.cpp)\n"
                "if(NOT DG_TARGET_PS4)\n"
                "  add_test(NAME dg_ps4_app_tests COMMAND dg_ps4_app_tests)\n"
                "endif()\n"
                "add_executable(dg_ps4_real_flow_tests test_real_flow.cpp)\n"
                "add_test(NAME dg_ps4_real_flow_tests COMMAND dg_ps4_real_flow_tests)\n",
                encoding="utf-8",
            )
            targets, regex = v.default_host_targets_and_regex(repo)
            self.assertEqual(
                targets,
                [
                    "dg_ps4_app_tests",
                    "dg_ps4_real_flow_tests",
                    "dg_ps4_state_telemetry_tests",
                    "dg_runtime",
                    "dg_runtime_app_tests",
                ],
            )
            self.assertRegex("dg_ps4_real_flow_tests", regex)
            self.assertRegex("dg_runtime_cli_replay_golden", regex)
            self.assertNotRegex("dg_ps4_audio_out_tests", regex)

    def test_missing_cmake_lists_falls_back_to_defaults(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            targets, regex = v.default_host_targets_and_regex(Path(tmp))
            self.assertIn("dg_ps4_app_tests", targets)
            self.assertEqual(regex, v.DEFAULT_CTEST_REGEX)


class SourceAuditTests(unittest.TestCase):
    def test_missing_files_fail(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            result = v.audit_source(Path(tmp))
            self.assertFalse(result["passed"])
            self.assertTrue(any(c["name"] == "file:entry" and not c["ok"] for c in result["checks"]))

    def test_fully_wired_entry_passes(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            app = repo / "src/ps4_app"
            app.mkdir(parents=True)
            (app / "ps4_entry.cpp").write_text(
                "#include \"ps4_app/runtime_facade.h\"\n"
                "#include \"runtime/runtime_app.h\"\n"
                "int main() {\n"
                "  dg::ps4app::RuntimeStateTelemetry telemetry;\n"
                "  telemetry.enter(dg::ps4app::RuntimeFlowState::Boot, \"boot\", \"-\", 0);\n"
                "  return dg::runtime::run_runtime_session();\n"
                "}\n",
                encoding="utf-8",
            )
            (app / "ps4_runtime_ports.cpp").write_text(
                "#include \"ps4_app/ps4_runtime_ports.h\"\n"
                "#include \"runtime/runtime_app.h\"\n"
                "#include \"story/event_runtime.h\"\n"
                "#include \"gameplay/bar_runtime.h\"\n"
                "#include \"ui/ui_screen.h\"\n"
                "#include \"render/ps4/ps4_video_presenter.h\"\n"
                "#include \"audio/mixer.h\"\n"
                "#include \"input/input.h\"\n"
                "#include \"video/video_service.h\"\n"
                "#include \"persistence/save_slot.h\"\n"
                "#include \"assets/asset_registry.h\"\n"
                "// RuntimeSession drives the real flow.\n"
                "void tick() {\n"
                "  RuntimeFlowState::Boot;\n"
                "  RuntimeFlowState::Title;\n"
                "  RuntimeFlowState::Menu;\n"
                "  RuntimeFlowState::Bar;\n"
                "  RuntimeFlowState::Search;\n"
                "  RuntimeFlowState::Result;\n"
                "  RuntimeFlowState::Pause;\n"
                "  RuntimeFlowState::Settings;\n"
                "  RuntimeFlowState::SaveLoad;\n"
                "  overlay_callback();\n"
                "}\n"
                "bool Ps4RuntimePorts::exitRequested() const { return impl_->exit; }\n",
                encoding="utf-8",
            )
            (app / "ps4_runtime_ports.h").write_text("#pragma once\n", encoding="utf-8")
            (app / "runtime_facade.h").write_text("#pragma once\n", encoding="utf-8")
            (app / "runtime_state_telemetry.h").write_text("#pragma once\n", encoding="utf-8")
            (app / "runtime_state_telemetry.cpp").write_text("", encoding="utf-8")
            result = v.audit_source(repo)
            failed = [c for c in result["checks"] if not c["ok"]]
            self.assertEqual(failed, [], result["details"])

    def test_legacy_service_shell_is_rejected(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            app = repo / "src/ps4_app"
            app.mkdir(parents=True)
            (app / "ps4_entry.cpp").write_text("#include \"ps4_app/runtime_facade.h\"\n", encoding="utf-8")
            (app / "ps4_runtime_ports.cpp").write_text(
                "void Ps4RuntimePorts::stepFrame(double) {}\n"
                "bool Ps4RuntimePorts::exitRequested() const { return false; }\n",
                encoding="utf-8",
            )
            (app / "ps4_runtime_ports.h").write_text("#pragma once\n", encoding="utf-8")
            (app / "runtime_facade.h").write_text("#pragma once\n", encoding="utf-8")
            result = v.audit_source(repo)
            failed = {c["name"] for c in result["checks"] if not c["ok"]}
            self.assertIn("legacy_exit_requested_removed", failed)
            self.assertIn("state_telemetry_wired", failed)
            self.assertIn("real_flow_driver_present", failed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
