#!/usr/bin/env python3
"""Independent p91 acceptance verifier (PS4 entry real-flow wiring).

Task p91 replaces the s12 RuntimeFacade service shell / black-frame loop in
src/ps4_app/ps4_entry.cpp + ps4_runtime_ports.* with the real recovered runtime
flow (RuntimeEngine from p28) and real STATE/STATE_SUMMARY telemetry, removes
placeholder/fallback paths, adds host flow tests and writes
docs/ps4/runtime_entry_v2.md.

This tool is a standalone, stdlib-only audit intended for p91 help/verification
and for p92/p95 re-runs. It is complementary to (and aligned with) the strict
agent-16 audit (tools/ps4/p28/agent16/entry_audit.py) and adds p91-specific
negative checks:

  wiring     ps4_app code wiring contract:
               - a flow-driver module exists (runtime_engine.{h,cpp} or owner
                 equivalent e.g. ps4_real_flow.{h,cpp}), declares a class
                 *Engine + frame advance method, is compiled into dg_ps4_app,
                 and has no placeholder markers;
               - ps4_entry.cpp includes/hooks RuntimeEngine and advances it;
               - all nine canonical flow states are entered from non-telemetry
                 ps4_app flow code (`enter(RuntimeFlowState::X`);
               - all ten subsystem groups are referenced by non-telemetry code;
               - entry binds AppTelemetry to the state observer and finishes it;
               - overlay_callback is assigned with a real UI renderer token;
               - ps4_runtime_ports.cpp is not a black-frame-only shell;
               - fallback/continue paths (`continuing without`, `continue
                 without`, `fall back to`) are removed from ps4_app flow code;
               - no placeholder/TODO/FIXME/unimplemented markers;
               - docs/ps4/runtime_entry_v2.md contract;
               - host flow test exists in tests/ps4_app and is registered.
  telemetry  STATE / STATE_SUMMARY log grammar, sequence, prev-chain, visits,
             coverage 9/9, order (boot first, title before gameplay), summary.
  elf        optional PS4 ELF real-flow symbol groups (pure Python ELF64).
  p95        preservation contract for the p95 integration base (44401792):
             p29 device_markers module/wiring/tests, console-commands-check,
             simulate-fatal, executable memory telemetry hooks, p28
             runtime_state_telemetry/replay_runtime_input modules + tests.

Exit codes: 0 all checks passed, 2 at least one check failed, 1 usage/IO
error. No PS4 hardware/toolchain is required.

Usage:
  python tools/ps4/p91/verify_p91_entry.py wiring --repo-root .
  python tools/ps4/p91/verify_p91_entry.py telemetry --log telemetry.log
  python tools/ps4/p91/verify_p91_entry.py verify --repo-root . \
      [--elf drunken_goddess.elf] [--log telemetry.log] [--out evidence.json] \
      [--strict-script tools/ps4/p28/agent16/entry_audit.py \
       --strict-out evidence/agent16.json]

Unit tests: python tools/ps4/p91/test_verify_p91_entry.py
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

FLOW_STATES = (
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
FLOW_RECORD_NAMES = (
    "boot",
    "title",
    "menu",
    "bar",
    "search",
    "result",
    "pause",
    "settings",
    "save_load",
)

TELEMETRY_ONLY_FILES = {
    "runtime_state_telemetry.h",
    "runtime_state_telemetry.hpp",
    "runtime_state_telemetry.cpp",
}

# Subsystem groups that non-telemetry src/ps4_app flow code must reference
# (same groups as the agent-16 strict entry audit).
SUBSYSTEM_PATTERNS = {
    "runtime_boot": (
        "BootFlow",
        "BootSlice",
        "boot_slice",
        "run_runtime_session",
        "run_runtime_app",
        "RuntimeEngine",
        "RealRuntimeEngine",
        "RuntimeSession",
        "runtime_app.h",
        "runtime_engine",
    ),
    "story_event": (
        "story/",
        "event_runtime",
        "EventRuntime",
        "EventScript",
        "ScriptVm",
        "ScriptRunner",
        "event_script",
    ),
    "gameplay": (
        "MainGameSession",
        "main_game_session",
        "BarRuntime",
        "bar_runtime",
        "SearchRuntime",
        "search_runtime",
        "GameSession",
        "gameplay/",
    ),
    "ui": (
        "UiFlowRuntime",
        "ui_flow",
        "RealScreenRenderer",
        "UiRenderer",
        "UiScreen",
        "ui/",
    ),
    "render": (
        "render/renderer.h",
        "Ps4VideoPresenter",
        "Renderer",
        "overlay_callback",
        "DgTextureLibrary",
    ),
    "audio": (
        "audio/",
        "Ps4AudioRuntime",
        "Mixer",
        "CueController",
        "audio::",
    ),
    "input": (
        "input/",
        "RuntimeInput",
        "InputManager",
        "InputRouter",
        "Input",
    ),
    "video": (
        "video/",
        "VideoService",
        "Ps4VideoPresentation",
        "video_service",
    ),
    "persistence": (
        "persistence/",
        "PersistenceService",
        "SaveSlot",
        "save::",
        "Bcs",
    ),
    "assets": (
        "assets/",
        "AssetRegistry",
    ),
}

ENGINE_DRIVER_TOKENS = (
    "RuntimeEngine",
    "RealRuntimeEngine",
    "RuntimeSession",
    "run_runtime_session",
    "run_runtime_app",
    "MainGameSession",
    "main_game_session",
    "SearchRuntime",
    "search_runtime",
    "BarRuntime",
    "bar_runtime",
    "BootFlow",
    "UiFlowRuntime",
    "RealScreenRenderer",
    "EventRuntime",
    "EventScript",
    "ScriptVm",
)

FLOW_CRITICAL_TOKENS = (
    "RuntimeEngine",
    "RealRuntimeEngine",
    "RuntimeSession",
    "run_runtime_session",
    "MainGameSession",
    "main_game_session",
    "SearchRuntime",
    "search_runtime",
    "BootFlow",
    "UiFlowRuntime",
    "RealScreenRenderer",
    "EventRuntime",
    "ScriptVm",
)

ENTRY_HOOK_TOKENS = (
    "RuntimeEngine",
    "RealRuntimeEngine",
    "RuntimeSession",
    "run_runtime_session",
    "run_runtime_app",
    "MainGameSession",
    "BootFlow",
    "UiFlowRuntime",
    "stateTelemetry",
    "attachTelemetry",
    "finishStateTelemetry",
    "RuntimeFlowState",
    "overlay_callback",
    "runtime_engine",
)

UI_RENDERER_TOKENS = (
    "RealScreenRenderer",
    "real_screen_renderer",
    "UiFlowRuntime",
    "ui_flow",
    "UiRenderer",
    "UiScreen",
    "ui_screen",
    "renderOverlay",
    "render_overlay",
    "draw_overlay",
    "overlay_renderer",
    "UIRender",
)

# Fallback/continue wording that the p91 brief requires removing from the
# PS4 runtime ports/entry ("remove placeholder/fallback paths").
FALLBACK_PATTERNS = (
    "continuing without",
    "continue without",
    "fall back to",
    "fallback to",
    "continuing with reduced",
    "proceeding without",
)

PLACEHOLDER_RE = re.compile(
    r"\b(placeholder|TODO|FIXME|not implemented|unimplemented)\b",
    flags=re.IGNORECASE,
)

ELF_FLOW_GROUPS = {
    "boot": ("BootFlow", "BootSlice", "boot_slice"),
    "gameplay": (
        "MainGameSession",
        "BarRuntime",
        "bar_runtime",
        "SearchRuntime",
        "search_runtime",
    ),
    "ui": ("UiFlowRuntime", "RealScreenRenderer", "UiRenderer", "UiFlow"),
    "story_event": ("EventRuntime", "EventScript", "ScriptVm", "ScriptRunner"),
    "persistence": ("PersistenceService", "Bcs", "SaveSlot"),
    "video": ("VideoService", "Ps4VideoPresentation"),
    "audio": ("Ps4AudioRuntime", "Mixer", "CueController"),
    "input": ("RuntimeInput", "InputManager", "InputRouter", "ReplayRuntimeInput"),
    "render": ("Renderer", "Ps4VideoPresenter"),
    "assets": ("AssetRegistry",),
}
ELF_FLOW_CRITICAL = ("boot", "gameplay", "ui", "story_event")

ADVANCE_RE = re.compile(
    r"\b\w*(?:engine|runtime|session|flow)\w*\s*(?:\.|->)\s*"
    r"(?:tick|update|step|advance|runFrame)\s*\(",
    flags=re.IGNORECASE,
)


class AuditError(Exception):
    """Invalid input / IO failure (exit code 1)."""


def strip_cpp_comments(text: str) -> str:
    """Remove // and /* */ comments while preserving string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i = min(n, i + 2)
            continue
        if c in ('"', "'"):
            quote = c
            out.append(c)
            i += 1
            while i < n:
                ch = text[i]
                out.append(ch)
                i += 1
                if ch == "\\" and i < n:
                    out.append(text[i])
                    i += 1
                elif ch == quote:
                    break
            continue
        out.append(c)
        i += 1
    return "".join(out)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def make_check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def make_result(command: str, checks: list[dict], details: dict) -> dict:
    passed = sum(1 for c in checks if c["ok"])
    return {
        "command": command,
        "passed": all(c["ok"] for c in checks),
        "checks_passed": passed,
        "checks_total": len(checks),
        "checks": checks,
        "details": details,
    }


def append_check(checks: list[dict], name: str, ok: bool, detail: str) -> None:
    checks.append(make_check(name, ok, detail))


# ---------------------------------------------------------------------------
# Wiring / source audit
# ---------------------------------------------------------------------------


def load_ps4_app_sources(repo: Path):
    app_dir = repo / "src" / "ps4_app"
    if not app_dir.is_dir():
        raise AuditError(f"missing src/ps4_app under {repo}")
    sources = sorted(
        p
        for p in app_dir.iterdir()
        if p.is_file() and p.suffix in (".cpp", ".cc", ".cxx", ".h", ".hpp")
    )
    raw = {p.name: read_text(p) for p in sources}
    code = {p.name: strip_cpp_comments(raw[p.name]) for p in sources}
    return app_dir, sources, raw, code


def audit_doc(repo: Path, checks: list[dict], details: dict) -> None:
    doc_path = repo / "docs" / "ps4" / "runtime_entry_v2.md"
    text = read_text(doc_path) if doc_path.is_file() else ""
    lower = text.lower()
    missing_states = [s for s in FLOW_STATES if s.lower() not in lower]
    keywords = {
        "ps4_entry": "ps4_entry" in lower,
        "gnm": "gnm" in lower,
        "build": "build" in lower,
        "tests": "test" in lower,
        "hardware_pending": any(
            k in lower for k in ("pending", "unverified", "hardware")
        ),
    }
    size_bytes = len(text.encode("utf-8"))
    ok = (
        doc_path.is_file()
        and size_bytes >= 1500
        and not missing_states
        and all(keywords.values())
    )
    details["doc"] = {
        "path": "docs/ps4/runtime_entry_v2.md",
        "exists": doc_path.is_file(),
        "bytes": size_bytes,
        "missing_states": missing_states,
        "keywords": keywords,
    }
    append_check(
        checks,
        "runtime_entry_v2_doc",
        ok,
        f"exists={doc_path.is_file()} bytes={size_bytes} "
        f"missing_states={','.join(missing_states) or 'none'} keywords={keywords}",
    )


def audit_host_flow_tests(repo: Path, checks: list[dict], details: dict) -> None:
    tests_dir = repo / "tests" / "ps4_app"
    cmake_path = tests_dir / "CMakeLists.txt"
    cmake_text = strip_cpp_comments(read_text(cmake_path)) if cmake_path.is_file() else ""
    real_tests: list[str] = []
    if tests_dir.is_dir():
        for test_path in sorted(tests_dir.glob("*.cpp")):
            if test_path.name == "test_runtime_state_telemetry.cpp":
                continue
            text = strip_cpp_comments(read_text(test_path))
            has_engine = any(t in text for t in ENGINE_DRIVER_TOKENS)
            has_engine_word = bool(re.search(r"\b\w*Engine\w*\b", text))
            enter_states = set(
                re.findall(r"enter\s*\(\s*RuntimeFlowState::(\w+)", text)
            )
            mentions_all = set(FLOW_STATES).issubset(
                set(re.findall(r"RuntimeFlowState::(\w+)", text))
            )
            if has_engine or has_engine_word or len(enter_states) >= 3 or mentions_all:
                real_tests.append(test_path.name)
    registered = [name for name in real_tests if name in cmake_text]
    details["host_flow_tests"] = {
        "real_test_sources": real_tests,
        "registered": registered,
    }
    append_check(
        checks,
        "host_flow_test_registered",
        len(real_tests) >= 1 and len(registered) >= 1,
        f"real_test_sources={','.join(real_tests) or 'none'} "
        f"registered={','.join(registered) or 'none'}",
    )


def audit_wiring(repo_root: Path) -> dict:
    repo = repo_root.resolve()
    if not repo.is_dir():
        raise AuditError(f"repo root is not a directory: {repo}")

    app_dir, sources, raw, code = load_ps4_app_sources(repo)
    if "ps4_entry.cpp" not in code:
        raise AuditError(f"missing src/ps4_app/ps4_entry.cpp under {repo}")

    checks: list[dict] = []
    details: dict = {
        "repo_root": str(repo),
        "ps4_app_files": [p.name for p in sources],
    }

    flow_names = sorted(n for n in code if n not in TELEMETRY_ONLY_FILES)
    flow_code = "\n".join(code[n] for n in flow_names)
    entry_code = code["ps4_entry.cpp"]
    ports_code = code.get("ps4_runtime_ports.cpp", "")
    details["flow_files"] = flow_names

    # 1. A dedicated flow-driver module exists (p28 runtime_engine.{h,cpp} or
    #    the p91 owner's equivalent e.g. ps4_real_flow.{h,cpp}), declares an
    #    engine type + frame advance API, is compiled into dg_ps4_app and has
    #    no placeholder markers.
    ps4_cmake = strip_cpp_comments(read_text(app_dir / "CMakeLists.txt")) if (app_dir / "CMakeLists.txt").is_file() else ""
    engine_candidates: list[dict] = []
    declared_types: list[str] = []
    preferred = ("runtime_engine", "ps4_real_flow", "runtime_flow", "real_flow_engine")
    stems = [
        p.stem
        for p in sorted(app_dir.glob("*.h"))
        if p.stem in preferred
    ]
    for h_path in sorted(app_dir.glob("*.h")):
        if h_path.stem in stems:
            continue
        h_code = strip_cpp_comments(read_text(h_path))
        if re.search(r"\b(?:class|struct)\s+\w*Engine\b", h_code):
            stems.append(h_path.stem)
    for stem in stems:
        h_path = app_dir / f"{stem}.h"
        cpp_path = app_dir / f"{stem}.cpp"
        h_code = strip_cpp_comments(read_text(h_path)) if h_path.is_file() else ""
        cpp_code = strip_cpp_comments(read_text(cpp_path)) if cpp_path.is_file() else ""
        type_match = re.search(r"\b(?:class|struct)\s+(\w*Engine)\b", h_code)
        advance_decl = re.search(
            r"\b(?:tick|update|step|advance|runFrame|onFrame)\s*\(", h_code
        )
        in_cmake = f"{stem}.cpp" in ps4_cmake
        ph_hits = [
            f"{name}:{lineno}"
            for name, blob in ((f"{stem}.h", h_code), (f"{stem}.cpp", cpp_code))
            for lineno, line in enumerate(blob.splitlines(), 1)
            if PLACEHOLDER_RE.search(line)
        ]
        ok = (
            h_path.is_file()
            and cpp_path.is_file()
            and type_match is not None
            and advance_decl is not None
            and in_cmake
            and not ph_hits
        )
        if type_match:
            declared_types.append(type_match.group(1))
        engine_candidates.append(
            {
                "stem": stem,
                "header_exists": h_path.is_file(),
                "source_exists": cpp_path.is_file(),
                "type": type_match.group(1) if type_match else None,
                "advance_declared": bool(advance_decl),
                "compiled_in_cmake": in_cmake,
                "placeholder_hits": ph_hits,
                "ok": ok,
            }
        )
    chosen_engine = next((c for c in engine_candidates if c["ok"]), None)
    if chosen_engine is None and engine_candidates:
        chosen_engine = engine_candidates[0]
    engine_ok = chosen_engine is not None and bool(chosen_engine["ok"])
    details["runtime_engine"] = {
        "candidates": [
            {k: v for k, v in c.items() if k != "ok"} for c in engine_candidates
        ],
        "chosen": chosen_engine["stem"] if chosen_engine else None,
        "ok": engine_ok,
    }
    if chosen_engine:
        append_check(
            checks,
            "runtime_engine_module",
            engine_ok,
            f"module={chosen_engine['stem']} "
            f"header={chosen_engine['header_exists']} "
            f"source={chosen_engine['source_exists']} "
            f"type={chosen_engine['type'] or 'none'} "
            f"advance_decl={chosen_engine['advance_declared']} "
            f"cmake={chosen_engine['compiled_in_cmake']} "
            f"placeholder_hits={len(chosen_engine['placeholder_hits'])}",
        )
    else:
        append_check(
            checks,
            "runtime_engine_module",
            False,
            "no engine module found (expected runtime_engine.{h,cpp} or a "
            "ps4_app header declaring class *Engine + tick/update/step/advance)",
        )

    # 2. ps4_entry.cpp hooks the real engine (include + constructor + tick).
    engine_type_names = list(dict.fromkeys(declared_types + [
        "RuntimeEngine", "RealRuntimeEngine", "RuntimeSession", "RealFlowEngine",
    ]))
    type_alt = "|".join(re.escape(n) for n in engine_type_names)
    entry_includes_engine = bool(
        re.search(
            r'#\s*include\s*["<][^">]*(?:runtime_engine|ps4_real_flow|runtime_flow|engine)\.h[">]',
            entry_code,
        )
        or re.search(r"\b(?:" + type_alt + r")\b", entry_code)
    )
    entry_constructs_engine = bool(
        re.search(
            r"\b(?:" + type_alt + r")\b\s*[A-Za-z_]\w*\s*[;({]", entry_code
        )
        or re.search(
            r"\b(?:make_unique|make_shared|create)\s*<\s*(?:"
            + type_alt
            + r")\s*>",
            entry_code,
        )
        or re.search(
            r"\b(?:" + type_alt + r")\s+[A-Za-z_]\w*\s*\(", entry_code
        )
    )
    entry_hooks = sorted(
        {t for t in ENTRY_HOOK_TOKENS if t in entry_code}
        | ({"identifier:*Engine*"} if re.search(r"\b\w*Engine\w*\b", entry_code) else set())
    )
    entry_ok = entry_includes_engine and entry_constructs_engine and len(entry_hooks) >= 1
    details["entry"] = {
        "hooks": entry_hooks,
        "includes_engine": entry_includes_engine,
        "constructs_engine": entry_constructs_engine,
    }
    append_check(
        checks,
        "entry_wires_runtime_engine",
        entry_ok,
        f"hooks={','.join(entry_hooks) or 'none'} "
        f"includes_engine={entry_includes_engine} constructs_engine={entry_constructs_engine}",
    )

    # 3. Engine/session frame advance call exists in non-telemetry flow code.
    advance_hits = ADVANCE_RE.findall(flow_code)
    engine_advance_calls = re.findall(
        r"\b\w*(?:engine|runtime|session|flow)\w*\s*(?:\.|->)\s*"
        r"(?:tick|update|step|advance|runFrame)\s*\(",
        flow_code,
        flags=re.IGNORECASE,
    )
    details["frame_advance"] = {
        "calls": len(advance_hits),
        "engine_advance_calls": len(engine_advance_calls),
    }
    append_check(
        checks,
        "engine_frame_advance",
        len(advance_hits) >= 1 and len(engine_advance_calls) >= 1,
        f"calls={len(advance_hits)} engine_advance_calls={len(engine_advance_calls)}",
    )

    # 4. Nine canonical flow states entered from non-telemetry flow code.
    entered: dict[str, int] = {}
    for state in FLOW_STATES:
        hits = re.findall(
            r"(?:\.|->|\b)enter\s*\(\s*RuntimeFlowState::" + state + r"\b",
            flow_code,
        )
        if hits:
            entered[state] = len(hits)
    missing_states = [s for s in FLOW_STATES if s not in entered]
    total_enter = len(
        re.findall(r"(?:\.|->|\b)enter\s*\(\s*RuntimeFlowState::\w+", flow_code)
    )
    details["flow_states"] = {
        "entered": entered,
        "missing": missing_states,
        "enter_calls": total_enter,
    }
    append_check(
        checks,
        "flow_states_entered_in_flow_code",
        not missing_states and total_enter >= len(FLOW_STATES),
        f"states={len(entered)}/9 missing={','.join(missing_states) or 'none'} "
        f"enter_calls={total_enter}",
    )

    # 5. All subsystem groups referenced by non-telemetry code.
    subsystem_hits: dict[str, list[str]] = {}
    for group, patterns in SUBSYSTEM_PATTERNS.items():
        hits = [pat for pat in patterns if pat in flow_code]
        if hits:
            subsystem_hits[group] = hits
    missing_groups = sorted(g for g in SUBSYSTEM_PATTERNS if g not in subsystem_hits)
    details["subsystems"] = {
        "groups": sorted(subsystem_hits),
        "missing": missing_groups,
    }
    append_check(
        checks,
        "all_subsystems_wired",
        not missing_groups,
        f"{len(subsystem_hits)}/{len(SUBSYSTEM_PATTERNS)} groups: "
        f"{','.join(sorted(subsystem_hits))} "
        f"missing={','.join(missing_groups) or 'none'}",
    )

    # 6. Telemetry bound + finished inside ps4_entry.cpp.
    has_app_telemetry = "AppTelemetry" in entry_code
    has_bind = "attachTelemetry" in entry_code or "config.telemetry" in entry_code
    has_state_bind = "attachTelemetry" in entry_code or "stateTelemetry(" in entry_code
    has_finish = (
        "finishStateTelemetry" in entry_code
        or "stateTelemetry().finish" in entry_code
        or ".finish(" in entry_code
    )
    has_state_symbol = any(
        t in entry_code
        for t in (
            "RuntimeStateTelemetry",
            "RuntimeFlowState",
            "stateTelemetry",
            "attachTelemetry",
            "finishStateTelemetry",
        )
    )
    details["entry_telemetry"] = {
        "app_telemetry": has_app_telemetry,
        "bind": has_bind,
        "state_bind": has_state_bind,
        "finish": has_finish,
        "state_symbol": has_state_symbol,
    }
    append_check(
        checks,
        "telemetry_bound_and_finished_in_entry",
        has_app_telemetry and has_state_bind and has_finish and has_state_symbol,
        f"app_telemetry={has_app_telemetry} state_bind={has_state_bind} "
        f"finish={has_finish} state_symbol={has_state_symbol}",
    )

    # 7. Overlay UI rendered through overlay_callback with a real UI renderer.
    overlay_assigned = bool(
        re.search(r"overlay_callback\s*=", flow_code)
        or re.search(r"setOverlayCallback\s*\(", flow_code)
        or re.search(r"OverlayCallback\s*=", flow_code)
    )
    ui_tokens = [t for t in UI_RENDERER_TOKENS if t in flow_code]
    details["overlay"] = {
        "assigned": overlay_assigned,
        "ui_renderer_tokens": ui_tokens,
    }
    append_check(
        checks,
        "overlay_ui_rendered",
        overlay_assigned and len(ui_tokens) >= 1,
        f"overlay_assigned={overlay_assigned} "
        f"ui_renderer={','.join(ui_tokens) or 'none'}",
    )

    # 8. ps4_runtime_ports.cpp is not a black-frame-only shell.
    ports_has_present_path = bool(
        "presenter" in ports_code
        or "presentation" in ports_code
        or "overlay_callback" in ports_code
    )
    ports_black_clear_only = bool(
        re.search(r"beginFrame\s*\(\s*(?:dg::render::)?Color::black\s*\(\s*\)", ports_code)
    ) and not ports_has_present_path
    ports_engine_driven = bool(
        re.search(r"\b\w*(?:engine|session|flow)\w*\s*(?:\.|->)\s*(?:tick|update|step|advance|runFrame)\s*\(", ports_code, flags=re.IGNORECASE)
        or "overlay_callback" in ports_code
        or "presentation" in ports_code
        or "presenter" in ports_code
    )
    details["ports"] = {
        "real_present_path": ports_has_present_path,
        "black_clear_only": ports_black_clear_only,
        "engine_driven": ports_engine_driven,
        "has_overlay_callback": "overlay_callback" in ports_code,
    }
    append_check(
        checks,
        "ports_no_black_frame_shell",
        ports_engine_driven and not ports_black_clear_only,
        f"real_present_path={ports_has_present_path} "
        f"black_clear_only={ports_black_clear_only} "
        f"engine_driven={ports_engine_driven}",
    )

    # 9. Fallback/continue paths removed from non-telemetry ps4_app flow code.
    fallback_hits: list[str] = []
    for name in flow_names:
        for lineno, line in enumerate(code[name].splitlines(), 1):
            lowered = line.lower()
            for pattern in FALLBACK_PATTERNS:
                if pattern in lowered:
                    fallback_hits.append(f"{name}:{lineno}:{pattern}")
                    break
    details["fallback_hits"] = fallback_hits
    append_check(
        checks,
        "fallback_paths_removed",
        not fallback_hits,
        f"hits={len(fallback_hits)}" + (f" first={fallback_hits[0]}" if fallback_hits else ""),
    )

    # 10. No placeholder markers in non-comment flow code (telemetry-only files
    #     excluded so enum tables cannot mask flow code).
    placeholder_hits: list[str] = []
    for name in flow_names:
        for lineno, line in enumerate(code[name].splitlines(), 1):
            if PLACEHOLDER_RE.search(line):
                placeholder_hits.append(f"{name}:{lineno}:{line.strip()[:80]}")
    details["placeholder_hits"] = placeholder_hits
    append_check(
        checks,
        "no_placeholder_markers",
        not placeholder_hits,
        f"hits={len(placeholder_hits)}" + (f" first={placeholder_hits[0]}" if placeholder_hits else ""),
    )

    # 11. docs/ps4/runtime_entry_v2.md contract.
    audit_doc(repo, checks, details)

    # 12. Host flow test present and registered.
    audit_host_flow_tests(repo, checks, details)

    return make_result("wiring", checks, details)


# ---------------------------------------------------------------------------
# p95 base preservation audit (p28+p91 integrated onto p95 44401792)
# ---------------------------------------------------------------------------

P95_MARKER_FORMATTERS = (
    "format_audio_marker",
    "format_pad_marker",
    "format_video_marker",
    "format_saves_marker",
    "format_cleanup_marker",
)


def audit_p95_preservation(repo_root: Path) -> dict:
    """Checks that p91 wiring on the p95 base does not drop p29/p28 pieces.

    The p95 candidate (agent-4/help-p95 @ 44401792) adds the p29 device_marker
    module, its entry/ports hooks and host tests; p28 adds the state telemetry
    and replay-input modules. Integrating p28 ps4_app files wholesale (p28 was
    forked before p29) silently drops them, so this audit pins each piece.
    """
    repo = repo_root.resolve()
    if not repo.is_dir():
        raise AuditError(f"repo root is not a directory: {repo}")
    app_dir = repo / "src" / "ps4_app"
    tests_dir = repo / "tests" / "ps4_app"
    if not app_dir.is_dir():
        raise AuditError(f"missing src/ps4_app under {repo}")

    def code_of(path: Path) -> str:
        return strip_cpp_comments(read_text(path)) if path.is_file() else ""

    ps4_cmake = code_of(app_dir / "CMakeLists.txt")
    tests_cmake = code_of(tests_dir / "CMakeLists.txt")
    entry_code = code_of(app_dir / "ps4_entry.cpp")
    ports_code = code_of(app_dir / "ps4_runtime_ports.cpp")
    markers_h = code_of(app_dir / "device_markers.h")
    markers_cpp = code_of(app_dir / "device_markers.cpp")

    checks: list[dict] = []
    details: dict = {"repo_root": str(repo)}

    # 1. p29 device_markers module present and compiled into dg_ps4_app.
    markers_module_ok = (
        (app_dir / "device_markers.h").is_file()
        and (app_dir / "device_markers.cpp").is_file()
        and "device_markers.cpp" in ps4_cmake
        and "format_audio_marker" in markers_h
        and "format_cleanup_marker" in markers_h
        and "sanitize_marker_reason" in markers_cpp
    )
    details["device_markers_module"] = {
        "header": (app_dir / "device_markers.h").is_file(),
        "source": (app_dir / "device_markers.cpp").is_file(),
        "in_cmake": "device_markers.cpp" in ps4_cmake,
    }
    append_check(
        checks,
        "device_markers_module",
        markers_module_ok,
        f"header={(app_dir / 'device_markers.h').is_file()} "
        f"source={(app_dir / 'device_markers.cpp').is_file()} "
        f"in_cmake={'device_markers.cpp' in ps4_cmake}",
    )

    # 2. Entry + ports still include device_markers.h; ports emits every
    #    canonical marker through its formatter.
    entry_includes = "ps4_app/device_markers.h" in entry_code
    ports_includes = "ps4_app/device_markers.h" in ports_code
    formatters_used = [f for f in P95_MARKER_FORMATTERS if f in ports_code]
    markers_wired_ok = (
        entry_includes and ports_includes and len(formatters_used) == len(P95_MARKER_FORMATTERS)
    )
    details["device_markers_wiring"] = {
        "entry_includes": entry_includes,
        "ports_includes": ports_includes,
        "formatters_used": formatters_used,
    }
    append_check(
        checks,
        "device_markers_in_entry_and_ports",
        markers_wired_ok,
        f"entry_includes={entry_includes} ports_includes={ports_includes} "
        f"formatters={len(formatters_used)}/{len(P95_MARKER_FORMATTERS)}",
    )

    # 3. p29 device marker host tests kept and registered.
    dm_test = tests_dir / "test_device_markers.cpp"
    dm_registered = "test_device_markers.cpp" in tests_cmake
    append_check(
        checks,
        "device_markers_tests_registered",
        dm_test.is_file() and dm_registered,
        f"source={dm_test.is_file()} registered={dm_registered}",
    )

    # 4. p29 gate 9 console-commands-check hook kept in ps4_entry.cpp.
    console_ok = (
        "console_commands_check" in entry_code
        and "run_console_commands_check_cli" in entry_code
    )
    append_check(
        checks,
        "p29_console_commands_hook",
        console_ok,
        f"flag={'console_commands_check' in entry_code} "
        f"checker={'run_console_commands_check_cli' in entry_code}",
    )

    # 5. p29 gate 8 simulate-fatal hook kept in ps4_entry.cpp.
    fatal_ok = (
        "simulate_fatal" in entry_code
        and "fatalError" in entry_code
        and "kSimulatedFatalMessage" in entry_code
    )
    append_check(
        checks,
        "p29_simulate_fatal_hook",
        fatal_ok,
        f"flag={'simulate_fatal' in entry_code} fatalError={'fatalError' in entry_code} "
        f"message={'kSimulatedFatalMessage' in entry_code}",
    )

    # 6. p29 executable memory telemetry hooks kept in ps4_entry.cpp.
    memory_tokens = {
        "measure_file_bytes": "measure_file_bytes" in entry_code,
        "executablePath": "executablePath" in entry_code,
        "set_memory_usage": "set_memory_usage" in entry_code,
        "log_memory_snapshot": "log_memory_snapshot" in entry_code,
    }
    append_check(
        checks,
        "p29_memory_telemetry_hooks",
        all(memory_tokens.values()),
        " ".join(f"{k}={v}" for k, v in memory_tokens.items()),
    )

    # 7. p28 state-telemetry + replay-input modules present and compiled.
    telemetry_mod = (
        (app_dir / "runtime_state_telemetry.h").is_file()
        and (app_dir / "runtime_state_telemetry.cpp").is_file()
        and "runtime_state_telemetry.cpp" in ps4_cmake
    )
    replay_mod = (
        (app_dir / "replay_runtime_input.hpp").is_file()
        and (app_dir / "replay_runtime_input.cpp").is_file()
        and "replay_runtime_input.cpp" in ps4_cmake
    )
    append_check(
        checks,
        "p28_telemetry_replay_modules",
        telemetry_mod and replay_mod,
        f"runtime_state_telemetry={telemetry_mod} replay_runtime_input={replay_mod}",
    )

    # 8. p28 telemetry/replay/engine/real-flow host tests kept and registered.
    p28_tests = (
        "test_runtime_state_telemetry.cpp",
        "test_replay_runtime_input.cpp",
        "test_runtime_engine.cpp",
        "test_runtime_real_flow.cpp",
    )
    present = [n for n in p28_tests if (tests_dir / n).is_file()]
    registered = [n for n in p28_tests if n in tests_cmake]
    missing = [
        n
        for n in p28_tests
        if not (tests_dir / n).is_file() or n not in tests_cmake
    ]
    append_check(
        checks,
        "p28_platform_tests_registered",
        not missing,
        f"present={len(present)}/{len(p28_tests)} "
        f"registered={len(registered)}/{len(p28_tests)} "
        f"missing={','.join(missing) or 'none'}",
    )

    return make_result("p95", checks, details)


# ---------------------------------------------------------------------------
# Telemetry STATE / STATE_SUMMARY audit
# ---------------------------------------------------------------------------


def parse_kv(rest: str) -> dict[str, str]:
    return {k: v for k, v in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=(\S+)", rest)}


def parse_coverage(value: str):
    m = re.match(r"^(\d+)/(\d+)$", value.strip()) if value else None
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def parse_state_log(text: str):
    states: list[dict] = []
    summaries: list[dict] = []
    for line in text.splitlines():
        m = re.search(r"\bSTATE_SUMMARY\s+(.*)$", line)
        if m:
            summaries.append({"raw": line.strip(), **parse_kv(m.group(1))})
            continue
        m = re.search(r"\bSTATE\s+(.*)$", line)
        if m:
            states.append({"raw": line.strip(), **parse_kv(m.group(1))})
    return states, summaries


def audit_telemetry_log(log_path: Path) -> dict:
    if not log_path.is_file():
        raise AuditError(f"telemetry log not found: {log_path}")
    text = read_text(log_path)
    states, summaries = parse_state_log(text)
    checks: list[dict] = []

    required_fields = (
        "seq",
        "name",
        "prev",
        "trigger",
        "detail",
        "frame",
        "elapsed_ms",
        "dwell_ms",
        "visits",
        "coverage",
    )
    schema_errors: list[str] = []
    for idx, rec in enumerate(states, 1):
        missing = [f for f in required_fields if f not in rec]
        if missing:
            schema_errors.append(f"STATE#{idx} missing {','.join(missing)}")
    append_check(
        checks,
        "state_records_present",
        len(states) >= len(FLOW_RECORD_NAMES) and not schema_errors,
        f"records={len(states)} schema_errors={len(schema_errors)}"
        + (f" first={schema_errors[0]}" if schema_errors else ""),
    )

    seq_errors: list[str] = []
    prev_name = "none"
    visits: dict[str, int] = {}
    first_seen: list[str] = []
    last_frame = -1
    last_elapsed = -1
    valid_names = set(FLOW_RECORD_NAMES)
    for idx, rec in enumerate(states, 1):
        try:
            seq = int(rec.get("seq", "-1"))
            frame = int(rec.get("frame", "-1"))
            elapsed = int(rec.get("elapsed_ms", "-1"))
            dwell = int(rec.get("dwell_ms", "-1"))
            rec_visits = int(rec.get("visits", "-1"))
        except ValueError:
            seq_errors.append(f"#{idx} non-integer numeric field")
            continue
        name = rec.get("name", "")
        prev = rec.get("prev", "")
        if seq != idx:
            seq_errors.append(f"#{idx} seq={seq} expected={idx}")
        if name not in valid_names:
            seq_errors.append(f"#{idx} bad name={name}")
            continue
        if prev != prev_name:
            seq_errors.append(f"#{idx} prev={prev} expected={prev_name}")
        if name == prev:
            seq_errors.append(f"#{idx} repeated state {name}")
        visits[name] = visits.get(name, 0) + 1
        if rec_visits != visits[name]:
            seq_errors.append(
                f"#{idx} visits={rec_visits} expected={visits[name]} for {name}"
            )
        coverage = parse_coverage(rec.get("coverage", ""))
        if coverage is None or coverage != (len(visits), 9):
            seq_errors.append(
                f"#{idx} coverage={rec.get('coverage')} expected={len(visits)}/9"
            )
        if frame < last_frame:
            seq_errors.append(f"#{idx} frame={frame} decreased from {last_frame}")
        if elapsed < last_elapsed:
            seq_errors.append(
                f"#{idx} elapsed_ms={elapsed} decreased from {last_elapsed}"
            )
        if dwell < 0:
            seq_errors.append(f"#{idx} negative dwell_ms")
        last_frame, last_elapsed = frame, elapsed
        if name not in first_seen:
            first_seen.append(name)
        prev_name = name
    append_check(
        checks,
        "state_sequence_consistent",
        not seq_errors,
        f"errors={len(seq_errors)}"
        + (f" first={seq_errors[0]}" if seq_errors else ""),
    )

    missing_states = [s for s in FLOW_RECORD_NAMES if s not in visits]
    append_check(
        checks,
        "state_coverage_9_of_9",
        not missing_states and len(visits) == 9,
        f"visited={len(visits)}/9 missing={','.join(missing_states) or 'none'} "
        f"order={'>'.join(first_seen)}",
    )

    boot_first = bool(states) and states[0].get("name") == "boot"
    title_before_gameplay = False
    if "boot" in first_seen and "title" in first_seen:
        gameplay = [
            first_seen.index(s)
            for s in ("menu", "bar", "search", "result")
            if s in first_seen
        ]
        title_before_gameplay = bool(gameplay) and (
            first_seen.index("title") < min(gameplay)
        )
    append_check(
        checks,
        "state_order_boot_title_first",
        boot_first and title_before_gameplay,
        f"first={states[0].get('name') if states else 'none'} "
        f"order={'>'.join(first_seen)}",
    )

    summary_errors: list[str] = []
    summary_info: dict = {}
    if len(summaries) != 1:
        summary_errors.append(
            f"expected exactly 1 STATE_SUMMARY, found {len(summaries)}"
        )
    else:
        summary = summaries[0]
        try:
            transitions = int(summary.get("transitions", "-1"))
        except ValueError:
            transitions = -1
        coverage = parse_coverage(summary.get("coverage", ""))
        if transitions != len(states):
            summary_errors.append(
                f"transitions={transitions} expected={len(states)}"
            )
        if coverage != (len(visits), 9):
            summary_errors.append(
                f"coverage={summary.get('coverage')} expected={len(visits)}/9"
            )
        if summary.get("missing") != "none" or missing_states:
            summary_errors.append(f"missing={summary.get('missing')} expected=none")
        last_state = states[-1].get("name") if states else "none"
        if summary.get("current") != last_state:
            summary_errors.append(
                f"current={summary.get('current')} expected={last_state}"
            )
        summary_info = {
            "transitions": transitions,
            "coverage": summary.get("coverage"),
            "current": summary.get("current"),
            "missing": summary.get("missing"),
        }
    append_check(
        checks,
        "state_summary_consistent",
        not summary_errors,
        f"summaries={len(summaries)} errors={len(summary_errors)}"
        + (f" first={summary_errors[0]}" if summary_errors else ""),
    )

    details = {
        "log": str(log_path),
        "state_records": len(states),
        "summary_records": len(summaries),
        "visits": visits,
        "first_seen_order": first_seen,
        "missing_states": missing_states,
        "summary": summary_info,
    }
    return make_result("telemetry", checks, details)


# ---------------------------------------------------------------------------
# ELF64 real-flow symbol audit (pure Python)
# ---------------------------------------------------------------------------

ELF_MAGIC = b"\x7fELF"
SHT_SYMTAB = 2
SHT_STRTAB = 3
SHT_DYNAMIC = 6
SHT_DYNSYM = 11
SHT_NOBITS = 8
DT_NEEDED = 1


class ElfInfo:
    def __init__(self) -> None:
        self.e_type = 0
        self.e_machine = 0
        self.e_entry = 0
        self.needed: list[str] = []
        self.defined_symbols: list[str] = []
        self.symbol_count = 0


def parse_elf64(data: bytes) -> ElfInfo:
    if len(data) < 64 or data[:4] != ELF_MAGIC:
        raise AuditError("not an ELF file (bad magic)")
    if data[4] != 2 or data[5] != 1:
        raise AuditError("not a little-endian ELF64 file")
    info = ElfInfo()
    (
        info.e_type,
        info.e_machine,
        _e_version,
        info.e_entry,
        _e_phoff,
        e_shoff,
        _e_flags,
        _e_ehsize,
        _e_phentsize,
        _e_phnum,
        e_shentsize,
        e_shnum,
        e_shstrndx,
    ) = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
    if e_shoff == 0 or e_shnum == 0 or e_shentsize < 64:
        raise AuditError("ELF has no section header table")
    if e_shoff + e_shnum * e_shentsize > len(data):
        raise AuditError("ELF section header table out of bounds")
    sections = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (
            sh_name,
            sh_type,
            _sh_flags,
            _sh_addr,
            sh_offset,
            sh_size,
            sh_link,
            _sh_info,
            _sh_addralign,
            sh_entsize,
        ) = struct.unpack_from("<IIQQQQIIQQ", data, off)
        sections.append(
            {
                "name_off": sh_name,
                "type": sh_type,
                "offset": sh_offset,
                "size": sh_size,
                "link": sh_link,
                "entsize": sh_entsize,
                "name": "",
            }
        )

    def section_bytes(sec: dict) -> bytes:
        start = sec["offset"]
        end = start + sec["size"]
        if end > len(data):
            raise AuditError("ELF section extends past end of file")
        return data[start:end]

    shstr = b""
    if 0 <= e_shstrndx < len(sections):
        shstr = section_bytes(sections[e_shstrndx])

    def cstr(blob: bytes, offset: int) -> str:
        if offset < 0 or offset >= len(blob):
            return ""
        end = blob.find(b"\x00", offset)
        if end < 0:
            end = len(blob)
        return blob[offset:end].decode("utf-8", errors="replace")

    for sec in sections:
        sec["name"] = cstr(shstr, sec["name_off"])

    for sec in sections:
        if sec["type"] in (SHT_SYMTAB, SHT_DYNSYM):
            if sec["entsize"] < 24:
                continue
            strtab = b""
            if 0 <= sec["link"] < len(sections):
                strtab = section_bytes(sections[sec["link"]])
            blob = section_bytes(sec)
            count = len(blob) // sec["entsize"]
            for i in range(count):
                off = i * sec["entsize"]
                st_name, _st_info, _st_other, st_shndx, _st_value, _st_size = (
                    struct.unpack_from("<IBBHQQ", blob, off)
                )
                name = cstr(strtab, st_name)
                if not name:
                    continue
                info.symbol_count += 1
                if st_shndx != 0:
                    info.defined_symbols.append(name)
        elif sec["type"] == SHT_DYNAMIC:
            strtab = b""
            if 0 <= sec["link"] < len(sections):
                strtab = section_bytes(sections[sec["link"]])
            blob = section_bytes(sec)
            for off in range(0, len(blob) - 15, 16):
                d_tag, d_val = struct.unpack_from("<qQ", blob, off)
                if d_tag == 0:
                    break
                if d_tag == DT_NEEDED:
                    needed = cstr(strtab, d_val)
                    if needed and needed not in info.needed:
                        info.needed.append(needed)
    return info


def audit_elf(elf_path: Path) -> dict:
    if not elf_path.is_file():
        raise AuditError(f"ELF not found: {elf_path}")
    data = elf_path.read_bytes()
    info = parse_elf64(data)
    defined_blob = "\n".join(info.defined_symbols)
    checks: list[dict] = []

    append_check(
        checks,
        "elf_header",
        info.e_type == 3 and info.e_machine == 62 and info.e_entry != 0,
        f"e_type={info.e_type} e_machine={info.e_machine} entry={hex(info.e_entry)}",
    )

    flow_groups: dict[str, list[str]] = {}
    for group, patterns in ELF_FLOW_GROUPS.items():
        hits = [p for p in patterns if p in defined_blob]
        if hits:
            flow_groups[group] = hits
    missing_critical = [g for g in ELF_FLOW_CRITICAL if g not in flow_groups]
    missing_groups = [g for g in ELF_FLOW_GROUPS if g not in flow_groups]
    flow_ok = (
        not missing_critical and len(flow_groups) >= len(ELF_FLOW_GROUPS) - 1
    )
    append_check(
        checks,
        "elf_real_flow_symbols",
        flow_ok,
        f"{len(flow_groups)}/{len(ELF_FLOW_GROUPS)} groups: "
        f"{','.join(sorted(flow_groups))} "
        f"missing_critical={','.join(missing_critical) or 'none'} "
        f"missing={','.join(missing_groups) or 'none'}",
    )

    details = {
        "elf": str(elf_path),
        "bytes": len(data),
        "needed": sorted(info.needed),
        "defined_symbols": len(info.defined_symbols),
        "flow_groups": flow_groups,
        "missing_flow_groups": missing_groups,
    }
    return make_result("elf", checks, details)


# ---------------------------------------------------------------------------
# Combined commands / CLI
# ---------------------------------------------------------------------------


def run_strict_agent16(
    script: Path, repo_root: Path, elf: str | None, log: str | None, out: Path | None
) -> dict:
    """Delegate to the strict agent-16 entry audit and normalize its JSON."""
    if not script.is_file():
        raise AuditError(f"strict audit script not found: {script}")
    if elf and log:
        cmd = [sys.executable, str(script), "verify", "--repo-root", str(repo_root)]
        cmd += ["--elf", elf, "--log", log]
    elif elf:
        cmd = [sys.executable, str(script), "elf", "--elf", elf]
    elif log:
        cmd = [sys.executable, str(script), "state", "--log", log]
    else:
        cmd = [sys.executable, str(script), "source", "--repo-root", str(repo_root)]
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd += ["--out", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    target = out
    if target is None:
        # Temporary output next to this script is undesirable; parse stdout if
        # the audit did not write JSON. The agent-16 script only writes JSON
        # with --out, so require an explicit output path in that case.
        raise AuditError("--strict-out is required together with --strict-script")
    if not target.is_file():
        raise AuditError(
            f"strict audit produced no JSON (rc={proc.returncode}): "
            f"{proc.stderr.strip()[:200]}"
        )
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "passed" not in data:
        raise AuditError("strict audit JSON missing 'passed' field")
    checks = [
        {
            "name": str(c.get("name", "?")),
            "ok": bool(c.get("ok")),
            "detail": str(c.get("detail", "")),
        }
        for c in data.get("checks", [])
    ]
    if not checks:
        checks.append(
            {
                "name": "result",
                "ok": bool(data.get("passed")),
                "detail": f"checks_total={data.get('checks_total', 0)}",
            }
        )
    return make_result(
        "verify",
        checks,
        {
            "script": str(script),
            "returncode": proc.returncode,
            "passed": bool(data.get("passed")),
            "checks_passed": data.get("checks_passed"),
            "checks_total": data.get("checks_total"),
        },
    )


def combine(parts: dict[str, dict]) -> dict:
    checks = []
    for part_name, result in parts.items():
        for c in result["checks"]:
            checks.append(
                {
                    "name": f"{part_name}:{c['name']}",
                    "ok": c["ok"],
                    "detail": c["detail"],
                }
            )
    details = {k: v["details"] for k, v in parts.items()}
    return make_result("verify", checks, details)


def write_json(path, result: dict) -> None:
    if not path:
        return
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


def print_result(result: dict) -> None:
    print(
        f"[{'PASS' if result['passed'] else 'FAIL'}] {result['command']}: "
        f"{result['checks_passed']}/{result['checks_total']} checks passed"
    )
    for c in result["checks"]:
        if not c["ok"]:
            print(f"  [FAIL] {c['name']} -- {c['detail']}")
    for c in result["checks"]:
        if c["ok"]:
            print(f"  [PASS] {c['name']} -- {c['detail']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Independent p91 PS4 entry real-flow wiring verifier."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_w = sub.add_parser("wiring", help="ps4_app wiring/docs/tests audit")
    p_w.add_argument("--repo-root", required=True)
    p_w.add_argument("--out")

    p_t = sub.add_parser("telemetry", help="STATE/STATE_SUMMARY log audit")
    p_t.add_argument("--log", required=True)
    p_t.add_argument("--out")

    p_e = sub.add_parser("elf", help="ELF real-flow symbol audit")
    p_e.add_argument("--elf", required=True)
    p_e.add_argument("--out")

    p_p = sub.add_parser(
        "p95", help="p95 integration-base preservation audit (p29 markers + p28 modules)"
    )
    p_p.add_argument("--repo-root", required=True)
    p_p.add_argument("--out")

    p_v = sub.add_parser("verify", help="wiring + optional telemetry + elf + p95")
    p_v.add_argument("--repo-root", required=True)
    p_v.add_argument("--log")
    p_v.add_argument("--elf")
    p_v.add_argument("--out")
    p_v.add_argument(
        "--p95",
        action="store_true",
        help="also run the p95 base preservation audit (device_markers/p29 hooks/p28 modules)",
    )
    p_v.add_argument(
        "--strict-script",
        help="optional path to agent-16 tools/ps4/p28/agent16/entry_audit.py",
    )
    p_v.add_argument(
        "--strict-out",
        help="output JSON path for the delegated strict audit (required with --strict-script)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1
    try:
        if args.command == "wiring":
            result = audit_wiring(Path(args.repo_root))
        elif args.command == "telemetry":
            result = audit_telemetry_log(Path(args.log))
        elif args.command == "elf":
            result = audit_elf(Path(args.elf))
        elif args.command == "p95":
            result = audit_p95_preservation(Path(args.repo_root))
        else:
            parts = {"wiring": audit_wiring(Path(args.repo_root))}
            if args.log:
                parts["telemetry"] = audit_telemetry_log(Path(args.log))
            if args.elf:
                parts["elf"] = audit_elf(Path(args.elf))
            if args.p95:
                parts["p95"] = audit_p95_preservation(Path(args.repo_root))
            if args.strict_script:
                parts["agent16"] = run_strict_agent16(
                    Path(args.strict_script),
                    Path(args.repo_root),
                    args.elf,
                    args.log,
                    Path(args.strict_out) if args.strict_out else None,
                )
            result = combine(parts)
        write_json(getattr(args, "out", None), result)
        print_result(result)
        return 0 if result["passed"] else 2
    except AuditError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
