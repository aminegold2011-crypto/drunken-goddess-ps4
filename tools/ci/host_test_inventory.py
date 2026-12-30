#!/usr/bin/env python3
"""Verify the root host CTest inventory and configured C++ standard.

The root CMake project is the single build that covers every wave2/wave3 C++
runtime module and its host tests. This helper is shared by
``tools/ci/validate_repo.py`` and ``.github/workflows/build-host.yml`` so each
Linux GCC / Windows MSVC job proves that every required module test is
registered before CTest runs it.

Usage:
  python tools/ci/host_test_inventory.py --build-dir build/host --cxx-standard 17

Exit status: 0 when the configured standard matches and every required test is
registered, 1 otherwise, 2 on a CTest invocation error.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

# Required CTest names grouped by runtime module / service. Keep in sync with
# tests/*/CMakeLists.txt; missing entries fail the inventory check.
REQUIRED_MODULE_TESTS: Dict[str, Tuple[str, ...]] = {
    "platform": (
        "dg_test_paths",
        "dg_test_file",
        "dg_test_timer",
        "dg_test_thread",
        "dg_test_library",
        "dg_test_window",
        "dg_test_platform",
    ),
    "assets": (
        "dgpack_cpp_probe_fixture",
        "dgpack_cpp_tests",
        "dgpack_python_tests",
        "dgpack_cli_verify_fixture",
        "dgpack_cli_list_fixture",
    ),
    "audio": (
        "dg_audio_tests",
        "dg_ps4_audio_out_tests",
        "dg_ps4_audio_runtime_tests",
        "dg_audio_cue_tests",
    ),
    "save": (
        "dg_save_tests",
        "dg_save_tests_ps4sim",
    ),
    "input": ("dg_input_tests",),
    "render": (
        "renderer_host",
        "ps4_gnm_backend_host",
        "ps4_video_presenter_host",
        "gnm_scene3d_host",
    ),
    "video": (
        "dg_video_tests",
        "dg_video_ps4_tests",
    ),
    "ui": (
        "dg_ui_tests",
        "dg_ui_render_sample",
        "dg_ui_sample_ppm_check",
        "dg_ui_render_sample_d04",
        "dg_ui_sample_d04_ppm_check",
    ),
    "text": ("text_runtime",),
    "core": (
        "version.format_and_parse",
        "version.build_metadata",
        "log.level_names_and_parsing",
        "log.timestamp_and_record_format",
        "log.logger_filtering_and_sinks",
        "log.stream_sink",
        "log.default_logger_roundtrip",
        "cli.defaults",
        "cli.actions",
        "cli.log_options",
        "cli.telemetry_options",
        "cli.errors_and_passthrough",
        "cli.usage_text",
        "selftest.builtin_checks_pass",
        "telemetry.milestone_names_and_budgets",
        "telemetry.milestone_clock_and_format",
        "telemetry.milestone_delta_matches_t_ms",
        "telemetry.frame_stats_and_percentiles",
        "telemetry.memory_counters_and_peaks",
        "telemetry.ring_buffer_rollover",
        "telemetry.log_file_crash_safe",
        "telemetry.logger_hook_and_echo",
        "telemetry.thread_safety",
        "telemetry.fatal_handler_and_flush",
        "telemetry.default_path_and_summary",
        "app_telemetry.initialize_attaches_logger_and_echo",
        "app_telemetry.disabled_is_noop",
        "app_telemetry.fatal_handler_conflict_and_crash_record",
        "app_telemetry.frame_memory_and_log_forwarders",
        "dg_tests.all",
        "executable.version",
        "executable.help",
        "executable.self_test",
        "executable.default_run",
        "executable.unknown_option",
        "executable.telemetry_demo",
        "executable.telemetry_verify",
        "executable.headless_telemetry_verify",
    ),
    "boot": (
        "dg_core_state_tests",
        "dg_boot_sequence_tests",
        "headless_loop.smoke",
    ),
    "story": (
        "story.script_library_parses_decoded_library",
        "story.control_flow_if_switch",
        "story.random_weighted_and_uniform_deterministic",
        "story.run_script_nested_and_missing",
        "story.jump_and_label",
        "story.waits_timer_and_advance",
        "story.choice_and_result_index",
        "story.wait_event_external",
        "story.conditions_core_and_chobi",
        "story.command_events_and_generic_dispatch",
        "story.all_decoded_classes_dispatch_coverage",
        "story.typed_command_catalog_and_descriptor_table",
        "story.typed_commands_synthetic_per_class",
        "story.typed_commands_replay_decoded_exports_per_class",
        "story.typed_command_waits_unknown_generic_and_real_wait_export",
        "story.decoded_library_smoke_executes_all_scripts",
        "story.determinism_same_seed",
        "story.bundle_verifies_packaged_scripts",
        "story.bundle_rejects_missing_and_malformed_scripts",
        "story_bundle_cli.default",
        "story_bundle_cli.json",
        "story_bundle_cli.script_id",
        "dg_story_tests.all",
    ),
    "gameplay": (
        "gameplay.json",
        "gameplay.loader",
        "gameplay.rules",
        "gameplay.session_controller",
        "gameplay.scoring",
        "gameplay.scoring_ui",
        "gameplay.search_runtime",
        "dg_bar_rules_tests",
        "dg_bar_runtime_tests",
        "dg_fam_runtime_tests",
        "dg_fam_integration_tests",
    ),
    "event_runtime": (
        "event_runtime.conditions",
        "event_runtime.router",
        "event_runtime.vm",
        "dg_event_runtime_tests.all",
    ),
    "replay": (
        "dg_replay_tests",
        "dg_replay_cli_e2e",
        "dg_regression_tests",
        "dg_regression_runner_verify",
        "dg_regression_cli_e2e",
    ),
    "avsync": ("dg_avsync_tests",),
    "probe": ("dg_ps4_probe_tests",),
    "settings_ui": ("dg_settings_ui_tests",),
    "ps4_app": (
        "dg_ps4_app_tests",
        "dg_replay_runtime_input_tests",
        "dg_ps4_paths_tests",
        "dg_ps4_window_fallback_tests",
    ),
    "runtime": (
        "dg_vertical_slice_tests",
        "vertical_slice_cli_golden",
        "vertical_slice_cli_null_backend",
        "vertical_slice_cli_null_audio",
        "dg_ps4_video_presentation_tests",
    ),
    "bootslice": (
        "dg_boot_slice_tests",
        "boot_slice_cli_golden",
    ),
    "runtime_app": (
        "dg_runtime_app_tests",
        "dg_runtime_cli_help",
        "dg_runtime_cli_version",
        "dg_runtime_cli_self_test",
        "dg_runtime_cli_replay_golden",
        "dg_runtime_cli_bad_flag",
    ),
}

REQUIRED_CTEST_TESTS: Tuple[str, ...] = tuple(
    name for names in REQUIRED_MODULE_TESTS.values() for name in names
)

_CTEST_TEST_RE = re.compile(r"^\s*Test\s+#\d+:\s+(\S+)")


def parse_ctest_names(output: str) -> List[str]:
    """Extract CTest test names from ``ctest -N`` output."""
    names: List[str] = []
    for line in output.splitlines():
        match = _CTEST_TEST_RE.match(line)
        if match:
            names.append(match.group(1))
    return names


def read_cmake_cache(build_dir: Path) -> Dict[str, str]:
    """Read simple KEY=VALUE entries from CMakeCache.txt."""
    cache_path = Path(build_dir) / "CMakeCache.txt"
    values: Dict[str, str] = {}
    if not cache_path.is_file():
        return values
    for raw in cache_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "//")) or "=" not in line:
            continue
        key_part, value = line.split("=", 1)
        key = key_part.split(":", 1)[0]
        values[key] = value
    return values


def missing_required_tests(registered: Sequence[str]) -> List[str]:
    """Return required test names not present in ``registered`` order-stable."""
    present = set(registered)
    return [name for name in REQUIRED_CTEST_TESTS if name not in present]


def collect_ctest_names(
    build_dir: Path,
    *,
    ctest: str = "ctest",
    config: str = "Release",
    timeout: int = 120,
) -> Tuple[int, str, List[str]]:
    """Run ``ctest -N`` and return (rc, raw output, parsed names)."""
    cmd = [ctest, "--test-dir", str(build_dir), "-C", config, "-N"]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, f"failed to run {' '.join(cmd)}: {exc}\n", []
    output = proc.stdout or ""
    return proc.returncode, output, parse_ctest_names(output)


def missing_modules(names: Sequence[str]) -> List[str]:
    present = set(names)
    return [
        module
        for module, required in REQUIRED_MODULE_TESTS.items()
        if any(name not in present for name in required)
    ]


def describe_inventory(
    names: Sequence[str],
    *,
    cxx_standard: Optional[str] = None,
) -> str:
    parts = [
        f"{len(REQUIRED_MODULE_TESTS)} modules",
        f"{len(REQUIRED_CTEST_TESTS)} required",
        f"{len(names)} registered",
    ]
    if cxx_standard is not None:
        parts.append(f"C++{cxx_standard}")
    return ", ".join(parts)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", required=True, help="configured root build directory")
    parser.add_argument(
        "--cxx-standard",
        required=True,
        choices=("17", "20"),
        help="expected DG_CXX_STANDARD value in CMakeCache.txt",
    )
    parser.add_argument("--ctest", default="ctest", help="ctest executable")
    args = parser.parse_args(argv)

    build_dir = Path(args.build_dir).resolve()
    cache = read_cmake_cache(build_dir)
    configured = cache.get("DG_CXX_STANDARD")
    if configured != args.cxx_standard:
        print(
            f"host-test-inventory: FAIL expected DG_CXX_STANDARD={args.cxx_standard}, "
            f"CMakeCache has {configured!r} in {build_dir}",
            file=sys.stderr,
        )
        return 1

    rc, output, names = collect_ctest_names(build_dir, ctest=args.ctest)
    if rc != 0:
        print(
            f"host-test-inventory: FAIL ctest -N exited {rc} for {build_dir}",
            file=sys.stderr,
        )
        print(output, file=sys.stderr)
        return 2

    missing = missing_required_tests(names)
    if missing:
        print(
            f"host-test-inventory: FAIL {len(missing)} required CTest(s) missing "
            f"from {build_dir}:",
            file=sys.stderr,
        )
        for name in missing:
            print(f"  - {name}", file=sys.stderr)
        print(f"missing modules: {', '.join(missing_modules(names))}", file=sys.stderr)
        return 1

    print(f"host-test-inventory: OK {describe_inventory(names, cxx_standard=configured)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
