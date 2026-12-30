#!/usr/bin/env python3
"""Independent acceptance verifier for p28 RuntimeEngine (helper agent-55).

This tool is deliberately standalone (Python stdlib only) and re-derives the
p28 RuntimeEngine acceptance evidence from the repository sources, the real
telemetry log written by ``dg::core::Telemetry`` and the CTest log:

  source-audit  RuntimeEngine files + sha256 pins, public API surface, real
                recovered module includes/calls for all ten subsystem groups,
                nine canonical ``state_telemetry.enter(RuntimeFlowState::X)``
                calls, telemetry lifecycle, overlay seam + explicit no-asset
                failure (no fallback drawing), placeholder scan, CMake wiring,
                host real-flow test wiring, no PS4 SDK headers in the engine.
                The p91 entry wiring is reported as an optional (non-required)
                check because p91 owns ``ps4_entry.cpp`` / the v2 doc.
  state-audit   strict validation of real ``STATE`` / ``STATE_SUMMARY`` lines
                emitted through ``dg::core::Telemetry`` (9/9 canonical flow).
  ctest-log     validates a full CTest log: summary green, required runtime
                tests present and passed, total count matches.

Exit codes: 0 all required checks passed, 2 at least one required check failed,
1 usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable

CANONICAL_STATES = (
    "Boot",
    "Title",
    "Menu",
    "Bar",
    "Search",
    "Result",
    "Pause",
    "Settings",
    "SaveLoad",
)

# runtimeFlowStateName() spellings emitted in STATE / STATE_SUMMARY records.
RUNTIME_STATE_NAMES = {
    "Boot": "boot",
    "Title": "title",
    "Menu": "menu",
    "Bar": "bar",
    "Search": "search",
    "Result": "result",
    "Pause": "pause",
    "Settings": "settings",
    "SaveLoad": "save_load",
}

# Exact owner (agent-13/p28 @ 764da22b) engine file hashes. Integrators must
# keep the engine byte-identical to the owner slice; pass --allow-engine-drift
# only when a deliberate, reviewed change is being verified.
OWNER_ENGINE_SHA256 = {
    "src/ps4_app/runtime_engine.h": "2723233202051927393fcca95cb58bdb98b37b25dcb810ed6d249e05d8357f29",
    "src/ps4_app/runtime_engine.cpp": "fa426480a5fa03e60aab9fb99cf73d04aa38ed74088a472c8126e6b2fe0b5b37",
}

REAL_MODULE_GROUPS: dict[str, dict[str, tuple[str, ...]]] = {
    "boot": {
        "includes": ("bootslice/boot_slice.h",),
        "tokens": ("run_boot_slice(",),
    },
    "ui_flow": {
        "includes": ("ui/flow/ui_flow_runtime.h",),
        "tokens": ("WidgetCatalog", "UiFlowRuntime"),
    },
    "overlay_renderer": {
        "includes": (
            "ui/real/real_screen_renderer.h",
            "ui/real/dg_texture_library.h",
            "ui/real/font_atlas_runtime.h",
        ),
        "tokens": ("RealScreenRenderer", "DgTextureLibrary", "FontAtlasRuntime"),
    },
    "story_event": {
        "includes": (
            "dg/story/script.hpp",
            "dg/story/vm.hpp",
            "dg/event_runtime/runtime_adapter.hpp",
            "dg/event_runtime/event_router.hpp",
        ),
        "tokens": ("ScriptLibrary", "ScriptVm", "RuntimeAdapter", "EventRouter"),
    },
    "gameplay_session": {
        "includes": ("gameplay/main_game_session.h", "gameplay/search_runtime.h"),
        "tokens": ("run_full_round_scenario(", "SearchRuntime"),
    },
    "persistence": {
        "includes": ("dg/persistence/service.hpp",),
        "tokens": ("PersistenceService", "save_profile(", "load_profile("),
    },
    "assets": {
        "includes": ("assets/asset_registry.h",),
        "tokens": ("AssetRegistry::mount(", "verify_pack_sha256"),
    },
    "audio": {
        "includes": ("dg/audio/cue_controller.hpp", "dg/audio/cue_manifest.hpp"),
        "tokens": ("CueController", "CueManifest"),
    },
    "video": {
        "includes": ("runtime/video_service.h",),
        "tokens": ("VideoService", "loadManifest("),
    },
    "input": {
        "includes": ("input/input_manager.hpp",),
        "tokens": ("InputManager",),
    },
}

REQUIRED_CMAKE_LINK_TARGETS = (
    "dg_core",
    "dg_input",
    "dg_replay",
    "dg_ui",
    "dg_boot_slice",
    "dg_gameplay_session",
    "dg_search_runtime",
    "dg_event_runtime",
    "dg_story",
    "dg_persistence",
    "dg_audio",
    "dg_render",
    "dg_video_runtime",
    "dgpack",
    "dg_platform",
)

REQUIRED_API_METHODS = (
    "initialize(",
    "start(",
    "tick(",
    "shutdown(",
    "runBootToTitle(",
    "beginNewGame(",
    "launchGameplay(",
    "openSearch(",
    "completeSearch(",
    "pauseGame(",
    "openSettings(",
    "openSaveLoad(",
    "runFullFlow(",
    "runStoryScript(",
    "renderOverlay(",
    "enter(",
    "attachTelemetry(",
    "finishStateTelemetry(",
    "stateTelemetry(",
    "currentState(",
    "config(",
    "status(",
)

REQUIRED_API_CONFIG_FIELDS = (
    "repo_root",
    "save_root",
    "cache_root",
    "asset_root",
    "viewport_width",
    "viewport_height",
    "language",
    "system_language",
    "skip_splash",
    "telemetry",
    "state_clock",
    "enable_boot_slice",
    "enable_ui",
    "enable_story",
    "enable_gameplay",
    "enable_persistence",
    "enable_assets",
    "enable_audio",
    "enable_input",
    "enable_video",
    "enable_overlay_render",
    "allow_missing_assets",
    "overlay_callback",
)

PLACEHOLDER_RE = re.compile(
    r"\b(TODO|FIXME|XXX|HACK|stub|stubbed|placeholder|placeholders|dummy|mock|"
    r"unimplemented|not implemented|for now|synthetic|fake runtime)\b",
    re.IGNORECASE,
)
NEGATED_FALLBACK_PHRASE = "never falls back to synthetic drawing or fake data"

STATE_RE = re.compile(
    r"\bSTATE seq=(?P<seq>\d+) name=(?P<name>[A-Za-z_]+) prev=(?P<prev>[A-Za-z_]+) "
    r"trigger=(?P<trigger>\S+) detail=(?P<detail>\S+) frame=(?P<frame>\d+) "
    r"elapsed_ms=(?P<elapsed_ms>\d+) dwell_ms=(?P<dwell_ms>\d+) "
    r"visits=(?P<visits>\d+) coverage=(?P<coverage>\d+)/(?P<coverage_total>\d+)"
)
SUMMARY_RE = re.compile(
    r"\bSTATE_SUMMARY transitions=(?P<transitions>\d+) "
    r"coverage=(?P<coverage>\d+)/(?P<coverage_total>\d+) "
    r"missing=(?P<missing>\S+) current=(?P<current>[A-Za-z_]+) "
    r"frame=(?P<frame>\d+) elapsed_ms=(?P<elapsed_ms>\d+) visits=(?P<visits>\S+)"
)
CTEST_TEST_RE = re.compile(
    r"Test\s+#(?P<num>\d+):\s+(?P<name>\S+)\s+\.+\s*"
    r"(?P<status>Passed|\*\*\*Failed|Failed|\*\*\*Timeout|Timeout|"
    r"\*\*\*Exception|Exception|Not Run)\b"
)
CTEST_SUMMARY_RE = re.compile(
    r"(?P<percent>\d+)%\s+tests\s+passed,\s+(?P<failed>\d+)\s+tests\s+failed\s+out\s+of\s+(?P<total>\d+)"
)
CTEST_TOTAL_RE = re.compile(r"Total\s+Tests:\s*(?P<total>\d+)")


class VerifyError(RuntimeError):
    """Usage / IO error (exit code 1)."""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_text(path: Path, label: str) -> str:
    if not path.is_file():
        raise VerifyError(f"missing {label}: {path}")
    return path.read_text(encoding="utf-8", errors="replace")


def add_check(
    checks: list[dict[str, Any]],
    name: str,
    ok: bool,
    detail: str,
    *,
    required: bool = True,
) -> bool:
    checks.append(
        {"name": name, "ok": bool(ok), "required": bool(required), "detail": detail}
    )
    return bool(ok)


def result_passed(checks: Iterable[dict[str, Any]]) -> bool:
    return all(c["ok"] for c in checks if c.get("required", True))


# ---------------------------------------------------------------------------
# Pure helpers (unit tested)
# ---------------------------------------------------------------------------


def scan_placeholder_markers(name: str, text: str) -> list[str]:
    """Return file:line hits for placeholder/stub wording in runtime code.

    The single negated comment that states the engine "never falls back to
    synthetic drawing or fake data" is not a placeholder marker.
    """
    hits: list[str] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if NEGATED_FALLBACK_PHRASE in line.lower():
            continue
        for match in PLACEHOLDER_RE.finditer(line):
            hits.append(f"{name}:{lineno}:{match.group(0)}")
    return hits


def extract_includes(text: str) -> set[str]:
    includes: set[str] = set()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("#include"):
            continue
        m = re.search(r'#include\s*[<"]([^>"]+)[>"]', stripped)
        if m:
            includes.add(m.group(1))
    return includes


def parse_state_events(text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for m in STATE_RE.finditer(text):
        events.append(
            {
                "seq": int(m.group("seq")),
                "name": m.group("name"),
                "prev": m.group("prev"),
                "trigger": m.group("trigger"),
                "detail": m.group("detail"),
                "frame": int(m.group("frame")),
                "elapsed_ms": int(m.group("elapsed_ms")),
                "dwell_ms": int(m.group("dwell_ms")),
                "visits": int(m.group("visits")),
                "coverage": int(m.group("coverage")),
                "coverage_total": int(m.group("coverage_total")),
            }
        )
    return events


def parse_state_summaries(text: str) -> list[dict[str, Any]]:
    summaries: list[dict[str, Any]] = []
    for m in SUMMARY_RE.finditer(text):
        visits: dict[str, int] = {}
        for item in m.group("visits").split(","):
            if ":" not in item:
                continue
            state, count = item.split(":", 1)
            try:
                visits[state] = int(count)
            except ValueError:
                visits[state] = -1
        summaries.append(
            {
                "transitions": int(m.group("transitions")),
                "coverage": int(m.group("coverage")),
                "coverage_total": int(m.group("coverage_total")),
                "missing": m.group("missing"),
                "current": m.group("current"),
                "frame": int(m.group("frame")),
                "elapsed_ms": int(m.group("elapsed_ms")),
                "visits": visits,
                "visits_raw": m.group("visits"),
            }
        )
    return summaries


def audit_state_log(text: str) -> list[dict[str, Any]]:
    """Strictly validate STATE / STATE_SUMMARY records for a 9-state flow."""
    checks: list[dict[str, Any]] = []
    events = parse_state_events(text)
    summaries = parse_state_summaries(text)
    # RuntimeStateTelemetry emits lowercase flow-state names; normalize to the
    # canonical C++ enum spellings for coverage checks.
    lower_to_canonical = {name: state for state, name in RUNTIME_STATE_NAMES.items()}
    lower_to_canonical.update({state.lower(): state for state in CANONICAL_STATES})
    for event in events:
        event["name"] = lower_to_canonical.get(event["name"].lower(), event["name"])
        event["prev"] = (
            "None" if event["prev"].lower() == "none" else lower_to_canonical.get(event["prev"].lower(), event["prev"])
        )

    add_check(
        checks,
        "state_records_present",
        len(events) >= len(CANONICAL_STATES),
        f"STATE records={len(events)}",
    )
    names = [e["name"] for e in events]
    missing = [s for s in CANONICAL_STATES if s not in names]
    unknown = sorted({n for n in names if n not in CANONICAL_STATES})
    add_check(
        checks,
        "all_nine_states_covered",
        not missing and not unknown and len(set(names)) >= len(CANONICAL_STATES),
        f"distinct={len(set(names))} missing={','.join(missing) or 'none'} "
        f"unknown={','.join(unknown) or 'none'}",
    )

    order_ok = bool(events)
    prev_expected = "None"
    for index, event in enumerate(events):
        if event["seq"] != index + 1 or event["prev"] != prev_expected:
            order_ok = False
            break
        prev_expected = event["name"]
    add_check(
        checks,
        "state_sequence_ordered",
        order_ok,
        f"seq 1..{len(events)} with prev chain starting None"
        if order_ok
        else "seq/prev chain broken",
    )

    progress_ok = bool(events)
    seen: set[str] = set()
    for index, event in enumerate(events):
        seen.add(event["name"])
        expected_coverage = min(len(seen), len(CANONICAL_STATES))
        if (
            event["coverage_total"] != len(CANONICAL_STATES)
            or event["coverage"] != expected_coverage
            or event["visits"] < 1
            or not event["trigger"]
            or not event["detail"]
        ):
            progress_ok = False
            break
    add_check(
        checks,
        "state_coverage_progression",
        progress_ok and bool(events) and events[-1]["coverage"] == 9,
        f"final coverage={events[-1]['coverage']}/{events[-1]['coverage_total']}"
        if events
        else "no STATE records",
    )

    add_check(
        checks,
        "summary_present_once",
        len(summaries) == 1,
        f"STATE_SUMMARY records={len(summaries)}",
    )

    summary_ok = False
    detail = "no summary"
    if len(summaries) == 1:
        summary = summaries[0]
        expected_current = (
            RUNTIME_STATE_NAMES.get(events[-1]["name"], events[-1]["name"].lower())
            if events
            else ""
        )
        missing_summary_states = [
            RUNTIME_STATE_NAMES[s]
            for s in CANONICAL_STATES
            if summary["visits"].get(RUNTIME_STATE_NAMES[s], 0) < 1
        ]
        summary_ok = (
            summary["transitions"] == len(events)
            and summary["coverage"] == 9
            and summary["coverage_total"] == 9
            and summary["missing"] == "none"
            and summary["current"] == expected_current
            and not missing_summary_states
        )
        detail = (
            f"transitions={summary['transitions']} (events={len(events)}) "
            f"coverage={summary['coverage']}/{summary['coverage_total']} "
            f"missing={summary['missing']} current={summary['current']} "
            f"visits_missing={','.join(missing_summary_states) or 'none'}"
        )
    add_check(checks, "summary_contract", summary_ok, detail)
    return checks


def parse_ctest_tests(text: str) -> list[dict[str, Any]]:
    tests: list[dict[str, Any]] = []
    for m in CTEST_TEST_RE.finditer(text):
        tests.append(
            {
                "num": int(m.group("num")),
                "name": m.group("name"),
                "status": m.group("status"),
            }
        )
    return tests


def parse_ctest_summary(text: str) -> dict[str, Any] | None:
    matches = list(CTEST_SUMMARY_RE.finditer(text))
    if not matches:
        return None
    m = matches[-1]
    return {
        "percent": int(m.group("percent")),
        "failed": int(m.group("failed")),
        "total": int(m.group("total")),
    }


def audit_ctest_log(
    text: str,
    required_tests: Iterable[str],
    min_tests: int = 164,
) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    tests = parse_ctest_tests(text)
    summary = parse_ctest_summary(text)
    required = list(required_tests)
    by_name: dict[str, list[str]] = {}
    for t in tests:
        by_name.setdefault(t["name"], []).append(t["status"])

    add_check(
        checks,
        "ctest_summary_green",
        summary is not None and summary["failed"] == 0 and summary["percent"] == 100,
        f"summary={summary}",
    )
    add_check(
        checks,
        "ctest_total_matches",
        summary is not None and len(tests) == summary["total"] and summary["total"] >= min_tests,
        f"parsed_tests={len(tests)} summary_total={summary['total'] if summary else None} "
        f"min_required={min_tests}",
    )
    failed = [t for t in tests if t["status"] != "Passed"]
    add_check(
        checks,
        "ctest_no_failed_tests",
        not failed,
        "none" if not failed else ", ".join(f"{t['name']}={t['status']}" for t in failed),
    )
    required_details: list[str] = []
    required_ok = True
    for name in required:
        statuses = by_name.get(name)
        if not statuses or any(s != "Passed" for s in statuses):
            required_ok = False
            required_details.append(f"{name}={statuses or 'MISSING'}")
        else:
            required_details.append(f"{name}=Passed")
    add_check(
        checks,
        "ctest_required_tests_passed",
        required_ok,
        "; ".join(required_details),
    )
    return checks


# ---------------------------------------------------------------------------
# Source audit
# ---------------------------------------------------------------------------


def audit_source(
    repo_root: Path,
    *,
    allow_engine_drift: bool = False,
    expected_header_sha256: str | None = None,
    expected_cpp_sha256: str | None = None,
) -> dict[str, Any]:
    repo = Path(repo_root).resolve()
    checks: list[dict[str, Any]] = []
    details: dict[str, Any] = {"repo_root": str(repo)}

    engine_h_path = repo / "src/ps4_app/runtime_engine.h"
    engine_cpp_path = repo / "src/ps4_app/runtime_engine.cpp"
    app_cmake_path = repo / "src/ps4_app/CMakeLists.txt"
    tests_cmake_path = repo / "tests/ps4_app/CMakeLists.txt"
    telemetry_cpp_path = repo / "src/ps4_app/runtime_state_telemetry.cpp"

    engine_h = engine_h_path.read_text(encoding="utf-8", errors="replace") if engine_h_path.is_file() else ""
    engine_cpp = engine_cpp_path.read_text(encoding="utf-8", errors="replace") if engine_cpp_path.is_file() else ""
    app_cmake = app_cmake_path.read_text(encoding="utf-8", errors="replace") if app_cmake_path.is_file() else ""
    tests_cmake = tests_cmake_path.read_text(encoding="utf-8", errors="replace") if tests_cmake_path.is_file() else ""
    telemetry_cpp = telemetry_cpp_path.read_text(encoding="utf-8", errors="replace") if telemetry_cpp_path.is_file() else ""

    # 1. Engine files present and substantial.
    present = (
        engine_h_path.is_file()
        and engine_cpp_path.is_file()
        and len(engine_h) > 1000
        and len(engine_cpp) > 5000
    )
    add_check(
        checks,
        "engine_files_present",
        present,
        f"runtime_engine.h={len(engine_h)}B runtime_engine.cpp={len(engine_cpp)}B",
    )

    # 2. sha256 pins (owner slice must remain byte-identical unless overridden).
    header_sha = sha256_text(engine_h) if engine_h_path.is_file() else ""
    cpp_sha = sha256_text(engine_cpp) if engine_cpp_path.is_file() else ""
    details["engine_sha256"] = {
        "src/ps4_app/runtime_engine.h": header_sha,
        "src/ps4_app/runtime_engine.cpp": cpp_sha,
    }
    exp_h = expected_header_sha256 or OWNER_ENGINE_SHA256["src/ps4_app/runtime_engine.h"]
    exp_cpp = expected_cpp_sha256 or OWNER_ENGINE_SHA256["src/ps4_app/runtime_engine.cpp"]
    pin_ok = (
        present
        and (allow_engine_drift or (header_sha == exp_h and cpp_sha == exp_cpp))
    )
    add_check(
        checks,
        "engine_sha256_pinned",
        pin_ok,
        "drift allowed by flag" if allow_engine_drift else f"header={header_sha} cpp={cpp_sha}",
    )

    # 3. Public API surface used by p91/p92/tests.
    api_missing: list[str] = []
    for token in ("struct RuntimeEngineStatus", "struct RuntimeEngineConfig", "class RuntimeEngine"):
        if token not in engine_h:
            api_missing.append(token)
    for field in REQUIRED_API_CONFIG_FIELDS:
        if not re.search(rf"\b{re.escape(field)}\b", engine_h):
            api_missing.append(f"config.{field}")
    for method in REQUIRED_API_METHODS:
        if method not in engine_h:
            api_missing.append(method)
    add_check(
        checks,
        "api_surface",
        present and not api_missing,
        "all required types/fields/methods declared"
        if not api_missing
        else "missing: " + ", ".join(api_missing),
    )

    # 4. Real recovered module includes + call tokens per subsystem group.
    includes = extract_includes(engine_cpp)
    group_detail: dict[str, Any] = {}
    missing_groups: list[str] = []
    for group, spec in REAL_MODULE_GROUPS.items():
        missing_includes = [inc for inc in spec["includes"] if inc not in includes]
        missing_tokens = [tok for tok in spec["tokens"] if tok not in engine_cpp]
        ok = not missing_includes and not missing_tokens
        group_detail[group] = {
            "ok": ok,
            "missing_includes": missing_includes,
            "missing_tokens": missing_tokens,
        }
        if not ok:
            missing_groups.append(group)
    details["real_module_groups"] = group_detail
    add_check(
        checks,
        "real_module_groups_wired",
        present and not missing_groups,
        f"{len(REAL_MODULE_GROUPS) - len(missing_groups)}/{len(REAL_MODULE_GROUPS)} groups wired"
        + ("" if not missing_groups else "; missing=" + ",".join(missing_groups)),
    )

    # 5. All nine canonical state transitions are literal enter() calls.
    enter_calls = re.findall(
        r"state_telemetry\.enter\(\s*RuntimeFlowState::(\w+)", engine_cpp
    )
    enter_set = set(enter_calls)
    enter_ok = (
        len(enter_calls) == len(CANONICAL_STATES)
        and enter_set == set(CANONICAL_STATES)
    )
    details["state_enter_calls"] = enter_calls
    add_check(
        checks,
        "nine_state_enter_calls",
        enter_ok,
        f"calls={len(enter_calls)} states={','.join(sorted(enter_set)) or 'none'}",
    )

    # 6. Telemetry lifecycle: bind in initialize, finish in shutdown, real
    #    RuntimeStateTelemetry emits STATE / STATE_SUMMARY through Telemetry.
    telemetry_ok = (
        "state_telemetry.bindTelemetry(" in engine_cpp
        and "state_telemetry.finish(" in engine_cpp
        and "attachTelemetry(" in engine_h
        and "finishStateTelemetry(" in engine_h
        and "bindTelemetry(" in engine_cpp
        and '"STATE seq="' in telemetry_cpp
        and '"STATE_SUMMARY transitions="' in telemetry_cpp
        and "telemetry_->log(" in telemetry_cpp
    )
    add_check(
        checks,
        "telemetry_lifecycle",
        telemetry_ok,
        "bindTelemetry in initialize + finish(frame) + real observer STATE/STATE_SUMMARY log",
    )

    # 7. Overlay seam: callback invoked from tick; renderOverlay draws through
    #    RealScreenRenderer over real fonts/textures; explicit failure when
    #    real assets are absent; host SoftwareQuadSink is never a fallback.
    callback_guard = False
    cb_match = re.search(
        r"config\.overlay_callback\s*=\s*\[this\].*?\n\s*\};\n", engine_cpp, re.DOTALL
    )
    if cb_match:
        block = cb_match.group(0)
        guard_pos = block.find("status.overlay_real_assets")
        sink_pos = block.find("SoftwareQuadSink")
        callback_guard = guard_pos != -1 and (sink_pos == -1 or guard_pos < sink_pos)
    render_fn_match = re.search(
        r"bool RuntimeEngine::Impl::render_overlay\([^)]*\)\s*\{.*?\n\}\n", engine_cpp, re.DOTALL
    )
    render_body = render_fn_match.group(0) if render_fn_match else ""
    overlay_ok = (
        "overlay_callback" in engine_h
        and "++status.overlay_callback_frames" in engine_cpp
        and re.search(r"config\.overlay_callback\(\s*delta_seconds", engine_cpp) is not None
        and "RealScreenRenderer renderer(sink, *textures, *fonts)" in engine_cpp
        and '"overlay render unavailable: "' in engine_cpp
        and callback_guard
        and "SoftwareQuadSink" not in render_body
        and "status.overlay_callback_frames" in engine_cpp
    )
    add_check(
        checks,
        "overlay_seam_no_fallback",
        overlay_ok,
        "tick invokes overlay_callback; RealScreenRenderer(textures,fonts); explicit "
        "no-asset error; host sink gated on overlay_real_assets; no sink in render_overlay",
    )

    # 8. No placeholder/stub markers in engine sources.
    marker_hits = scan_placeholder_markers("runtime_engine.h", engine_h) + scan_placeholder_markers(
        "runtime_engine.cpp", engine_cpp
    )
    add_check(
        checks,
        "no_placeholder_markers",
        present and not marker_hits,
        "none" if not marker_hits else ", ".join(marker_hits[:12]),
    )

    # 9. No PS4 SDK headers in the engine (host+PS4 portable core).
    sdk_pattern = re.compile(
        r"^#include\s*[<\"].*(gnm|libsce|sce_|kernel\.h|videoout|pad\.h|audioout|orbis|ps4_runtime_ports)",
        re.IGNORECASE | re.MULTILINE,
    )
    sdk_hits = sdk_pattern.findall(engine_h + "\n" + engine_cpp)
    add_check(
        checks,
        "no_ps4_sdk_headers",
        present and not sdk_hits,
        "none" if not sdk_hits else f"hits={sdk_hits}",
    )

    # 10. CMake wiring: runtime_engine.cpp in dg_ps4_app + recovered targets.
    lib_match = re.search(r"add_library\(dg_ps4_app\s+STATIC(?P<body>.*?)\)", app_cmake, re.DOTALL)
    lib_body = lib_match.group("body") if lib_match else ""
    link_targets: set[str] = set()
    for m in re.finditer(r"target_link_libraries\(dg_ps4_app(?P<body>.*?)\)", app_cmake, re.DOTALL):
        link_targets.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", m.group("body")))
    missing_link = [t for t in REQUIRED_CMAKE_LINK_TARGETS if t not in link_targets]
    cmake_ok = (
        "runtime_engine.cpp" in lib_body
        and not missing_link
        and "dg_runtime_app" not in link_targets
    )
    details["cmake_link_targets"] = sorted(link_targets)
    add_check(
        checks,
        "cmake_engine_wiring",
        cmake_ok,
        f"runtime_engine.cpp_in_app={'runtime_engine.cpp' in lib_body} "
        f"missing_links={','.join(missing_link) or 'none'} "
        f"dg_runtime_app_linked={'dg_runtime_app' in link_targets}",
    )

    # 11. Host test targets registered; real-flow test is host-only guarded.
    def has_target(target: str, source: str) -> bool:
        return (
            re.search(rf"add_executable\(\s*{re.escape(target)}\s+{re.escape(source)}\s*\)", tests_cmake)
            is not None
            and re.search(rf"add_test\(\s*NAME\s+{re.escape(target)}\b", tests_cmake) is not None
        )

    real_flow_exec = tests_cmake.find("add_executable(dg_ps4_runtime_real_flow_tests")
    real_flow_guard = False
    if real_flow_exec != -1:
        window = tests_cmake[max(0, real_flow_exec - 600) : real_flow_exec]
        real_flow_guard = "if(NOT DG_TARGET_PS4" in window
    engine_test_ok = has_target("dg_ps4_runtime_engine_tests", "test_runtime_engine.cpp")
    real_flow_test_ok = has_target(
        "dg_ps4_runtime_real_flow_tests", "test_runtime_real_flow.cpp"
    ) and real_flow_guard
    add_check(
        checks,
        "cmake_host_test_targets",
        engine_test_ok and real_flow_test_ok,
        f"engine_test={engine_test_ok} real_flow_test={real_flow_test_ok} "
        f"real_flow_host_guarded={real_flow_guard}",
    )

    # 12. Host tests exercise the real flow contract.
    engine_test_path = repo / "tests/ps4_app/test_runtime_engine.cpp"
    real_flow_path = repo / "tests/ps4_app/test_runtime_real_flow.cpp"
    engine_test = engine_test_path.read_text(encoding="utf-8", errors="replace") if engine_test_path.is_file() else ""
    real_flow_test = real_flow_path.read_text(encoding="utf-8", errors="replace") if real_flow_path.is_file() else ""
    engine_test_states = [s for s in CANONICAL_STATES if f"RuntimeFlowState::{s}" in engine_test]
    real_flow_states = [s for s in CANONICAL_STATES if f"RuntimeFlowState::{s}" in real_flow_test]
    real_flow_modules = [
        tok
        for tok in (
            "run_runtime_session",
            "UiFlowRuntime",
            "run_full_round_scenario",
            "SearchRuntime",
            "RuntimeStateTelemetry",
        )
        if tok in real_flow_test
    ]
    tests_ok = (
        engine_test_path.is_file()
        and "RuntimeEngine" in engine_test
        and len(engine_test_states) == 9
        and real_flow_path.is_file()
        and len(real_flow_states) == 9
        and len(real_flow_modules) >= 4
        and "STATE_SUMMARY" in real_flow_test
    )
    add_check(
        checks,
        "host_flow_tests_cover_contract",
        tests_ok,
        f"engine_test_states={len(engine_test_states)}/9 "
        f"real_flow_states={len(real_flow_states)}/9 "
        f"real_flow_modules={','.join(real_flow_modules) or 'none'}",
    )

    # 13. Additive helper tests (a17 host test, a43 story-flow test) when present
    #     must be wired in tests/ps4_app/CMakeLists.txt.
    additive = {
        "host_test_a17": (
            repo / "tests/ps4_app/test_runtime_engine_host.cpp",
            "dg_ps4_runtime_engine_host_tests",
            "test_runtime_engine_host.cpp",
        ),
        "story_test_a43": (
            repo / "tests/ps4_app/test_runtime_story_flow.cpp",
            "dg_ps4_runtime_story_flow_tests",
            "test_runtime_story_flow.cpp",
        ),
    }
    additive_detail: dict[str, str] = {}
    additive_ok = True
    for key, (path, target, source) in additive.items():
        if not path.is_file():
            additive_detail[key] = "absent (optional)"
            continue
        wired = (
            re.search(
                rf"add_executable\(\s*{re.escape(target)}\s+{re.escape(source)}\s*\)", tests_cmake
            )
            is not None
            and re.search(rf"add_test\(\s*NAME\s+{re.escape(target)}\b", tests_cmake) is not None
        )
        additive_detail[key] = "present+wired" if wired else "present+NOT-WIRED"
        additive_ok = additive_ok and wired
    add_check(
        checks,
        "additive_helper_tests_wired",
        additive_ok,
        "; ".join(f"{k}={v}" for k, v in additive_detail.items()),
    )

    # 14. Optional p91 entry wiring status (p91-owned, non-required on p28).
    entry_path = repo / "src/ps4_app/ps4_entry.cpp"
    entry_text = entry_path.read_text(encoding="utf-8", errors="replace") if entry_path.is_file() else ""
    entry_wired = (
        "runtime_engine.h" in entry_text
        and "RuntimeEngine" in entry_text
        and ("attachTelemetry" in entry_text or "stateTelemetry" in entry_text)
        and "finishStateTelemetry" in entry_text
    )
    add_check(
        checks,
        "p91_entry_wired_optional",
        entry_wired,
        "ps4_entry.cpp references RuntimeEngine + state telemetry"
        if entry_wired
        else "p91-owned ps4_entry.cpp not yet wired on this branch",
        required=False,
    )

    details["additive_tests"] = additive_detail
    details["p91_entry_wired"] = entry_wired
    return {
        "command": "source-audit",
        "passed": result_passed(checks),
        "checks": checks,
        "details": details,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def emit(result: dict[str, Any], out_path: str | None, quiet: bool) -> None:
    text = json.dumps(result, indent=2, sort_keys=True)
    if out_path:
        out_file = Path(out_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(text + "\n", encoding="utf-8")
    if not quiet:
        print(f"== {result.get('command', 'verify')}: {'PASS' if result['passed'] else 'FAIL'}")
        for check in result["checks"]:
            tag = "PASS" if check["ok"] else ("FAIL" if check.get("required", True) else "INFO")
            print(f"  [{tag}] {check['name']}: {check['detail']}")
    print(f"{result.get('command', 'verify')}: {'PASS' if result['passed'] else 'FAIL'}")


def cmd_source_audit(args: argparse.Namespace) -> int:
    result = audit_source(
        Path(args.repo_root),
        allow_engine_drift=args.allow_engine_drift,
        expected_header_sha256=args.expected_header_sha256,
        expected_cpp_sha256=args.expected_cpp_sha256,
    )
    emit(result, args.out, args.quiet)
    return 0 if result["passed"] else 2


def cmd_state_audit(args: argparse.Namespace) -> int:
    text = read_text(Path(args.log), "telemetry log")
    checks = audit_state_log(text)
    result = {"command": "state-audit", "passed": result_passed(checks), "checks": checks}
    emit(result, args.out, args.quiet)
    return 0 if result["passed"] else 2


def cmd_ctest_log(args: argparse.Namespace) -> int:
    text = read_text(Path(args.ctest_log), "ctest log")
    required = list(args.require_test or [])
    if not required:
        required = ["dg_ps4_runtime_engine_tests", "dg_ps4_runtime_real_flow_tests"]
    checks = audit_ctest_log(text, required, min_tests=args.min_tests)
    result = {
        "command": "ctest-log",
        "passed": result_passed(checks),
        "checks": checks,
        "details": {"required_tests": required, "min_tests": args.min_tests},
    }
    emit(result, args.out, args.quiet)
    return 0 if result["passed"] else 2


def cmd_all(args: argparse.Namespace) -> int:
    sections: dict[str, Any] = {}
    sections["source-audit"] = audit_source(
        Path(args.repo_root),
        allow_engine_drift=args.allow_engine_drift,
    )
    if args.telemetry_log:
        checks = audit_state_log(read_text(Path(args.telemetry_log), "telemetry log"))
        sections["state-audit"] = {
            "command": "state-audit",
            "passed": result_passed(checks),
            "checks": checks,
        }
    if args.ctest_log:
        required = list(args.require_test or []) or [
            "dg_ps4_runtime_engine_tests",
            "dg_ps4_runtime_real_flow_tests",
        ]
        checks = audit_ctest_log(
            read_text(Path(args.ctest_log), "ctest log"), required, min_tests=args.min_tests
        )
        sections["ctest-log"] = {
            "command": "ctest-log",
            "passed": result_passed(checks),
            "checks": checks,
        }
    passed = all(section["passed"] for section in sections.values())
    result = {
        "command": "all",
        "passed": passed,
        "sections": sections,
        "checks": [
            {"name": f"{key}:{c['name']}", "ok": c["ok"], "required": c.get("required", True), "detail": c["detail"]}
            for key, section in sections.items()
            for c in section["checks"]
        ],
    }
    emit(result, args.out, args.quiet)
    return 0 if passed else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Independent p28 RuntimeEngine acceptance verifier (agent-55)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sp = sub.add_parser("source-audit", help="audit RuntimeEngine sources and wiring")
    sp.add_argument("--repo-root", default=".")
    sp.add_argument("--out", default="")
    sp.add_argument("--quiet", action="store_true")
    sp.add_argument("--allow-engine-drift", action="store_true")
    sp.add_argument("--expected-header-sha256", default=None)
    sp.add_argument("--expected-cpp-sha256", default=None)
    sp.set_defaults(fn=cmd_source_audit)

    sp = sub.add_parser("state-audit", help="validate STATE / STATE_SUMMARY telemetry lines")
    sp.add_argument("--log", required=True)
    sp.add_argument("--out", default="")
    sp.add_argument("--quiet", action="store_true")
    sp.set_defaults(fn=cmd_state_audit)

    sp = sub.add_parser("ctest-log", help="validate a CTest log")
    sp.add_argument("--ctest-log", required=True)
    sp.add_argument("--require-test", action="append", default=[])
    sp.add_argument("--min-tests", type=int, default=164)
    sp.add_argument("--out", default="")
    sp.add_argument("--quiet", action="store_true")
    sp.set_defaults(fn=cmd_ctest_log)

    sp = sub.add_parser("all", help="run source + optional state/ctest audits")
    sp.add_argument("--repo-root", default=".")
    sp.add_argument("--telemetry-log", default="")
    sp.add_argument("--ctest-log", default="")
    sp.add_argument("--require-test", action="append", default=[])
    sp.add_argument("--min-tests", type=int, default=164)
    sp.add_argument("--allow-engine-drift", action="store_true")
    sp.add_argument("--out", default="")
    sp.add_argument("--quiet", action="store_true")
    sp.set_defaults(fn=cmd_all)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.fn(args))
    except VerifyError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
