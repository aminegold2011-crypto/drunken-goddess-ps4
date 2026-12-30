#!/usr/bin/env python3
"""Strict independent p28 acceptance audit (helper agent-16).

Agent-6's `tools/ps4/p28/verify_p28.py` is a useful baseline harness, but its
source/ELF checks pass on the old s12 service-shell tree because symbols and
enum names from `runtime_state_telemetry.*` and the service ports satisfy the
loose patterns.  This tool is intentionally stricter: it requires the real
runtime engine (boot/title/menu/bar/search/result/pause/settings/save-load) to
be driven from non-telemetry `src/ps4_app` code, the nine flow states to be
entered from that code, all subsystem groups to be referenced, the overlay UI
to be rendered, the entry to bind/finish state telemetry, docs + tests to be
present, and the linked PS4 ELF to actually contain the real runtime symbols.

Subcommands:
  source  --repo-root <dir> [--out file.json]
  elf     --elf <drunken_goddess.elf> [--out file.json]
  state   --log <telemetry.log> [--out file.json]
  verify  --repo-root <dir> --elf <elf> --log <log> [--out file.json]

Exit codes: 0 all checks passed, 2 at least one check failed, 1 usage/IO error.
Stdlib only (no third-party packages, no toolchain required).
"""

from __future__ import annotations

import argparse
import json
import re
import struct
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
FLOW_STATE_RECORD_NAMES = (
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

# Subsystem groups expected across non-telemetry src/ps4_app sources.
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

TELEMETRY_ONLY_FILES = {
    "runtime_state_telemetry.h",
    "runtime_state_telemetry.hpp",
    "runtime_state_telemetry.cpp",
}

# ELF symbol groups (Itanium-mangled C++ names still contain the class tokens).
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

PS4_REQUIRED_NEEDED = (
    "libkernel.so",
    "libSceAudioOut.so",
    "libScePad.so",
    "libSceUserService.so",
    "libSceVideoOut.so",
    "libSceGnmDriver.so",
)

PS4_REQUIRED_IMPORTS = (
    "sceGnmSubmitAndFlipCommandBuffers",
    "sceGnmSubmitDone",
    "sceGnmFlushGarlic",
)


class AuditError(Exception):
    """Raised for invalid inputs / IO problems (exit code 1)."""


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


# ---------------------------------------------------------------------------
# Source audit
# ---------------------------------------------------------------------------


def audit_source(repo_root: Path) -> dict:
    repo = repo_root.resolve()
    if not repo.is_dir():
        raise AuditError(f"repo root is not a directory: {repo}")
    app_dir = repo / "src" / "ps4_app"
    entry_path = app_dir / "ps4_entry.cpp"
    if not entry_path.is_file():
        raise AuditError(f"missing src/ps4_app/ps4_entry.cpp under {repo}")

    source_paths = sorted(
        p
        for p in app_dir.iterdir()
        if p.is_file() and p.suffix in (".cpp", ".cc", ".cxx", ".h", ".hpp")
    )
    raw: dict[str, str] = {}
    code: dict[str, str] = {}
    for path in source_paths:
        raw[path.name] = read_text(path)
        code[path.name] = strip_cpp_comments(raw[path.name])

    flow_file_names = sorted(n for n in code if n not in TELEMETRY_ONLY_FILES)
    flow_code = "\n".join(code[n] for n in flow_file_names)
    flow_raw = "\n".join(raw[n] for n in flow_file_names)
    entry_code = code.get("ps4_entry.cpp", "")
    entry_raw = raw.get("ps4_entry.cpp", "")

    checks: list[dict] = []
    details: dict = {
        "repo_root": str(repo),
        "ps4_app_files": [p.name for p in source_paths],
        "flow_files": flow_file_names,
    }

    # 1. Entry must hook a real engine / real-flow telemetry seam, not remain
    #    the s12 RuntimeFacade-only shell.
    entry_hooks = [t for t in ENTRY_HOOK_TOKENS if t in entry_code]
    if re.search(r"\b\w*Engine\w*\b", entry_code):
        entry_hooks.append("identifier:*Engine*")
    checks.append(
        make_check(
            "entry_real_engine_hook",
            len(entry_hooks) >= 1,
            f"hooks={','.join(sorted(set(entry_hooks))) or 'none (legacy RuntimeFacade shell)'}",
        )
    )
    details["entry_hooks"] = sorted(set(entry_hooks))

    # 2. Non-telemetry ps4_app code must contain a real runtime/flow driver.
    driver_tokens = [t for t in ENGINE_DRIVER_TOKENS if t in flow_code]
    flow_critical = [t for t in FLOW_CRITICAL_TOKENS if t in flow_code]
    if re.search(r"\b\w*Engine\w*\b", flow_code):
        driver_tokens.append("identifier:*Engine*")
    engine_ok = len(set(driver_tokens)) >= 3 and len(set(flow_critical)) >= 1
    checks.append(
        make_check(
            "engine_driver_present",
            engine_ok,
            f"tokens={','.join(sorted(set(driver_tokens))) or 'none'} "
            f"flow_critical={','.join(sorted(set(flow_critical))) or 'none'}",
        )
    )
    details["driver_tokens"] = sorted(set(driver_tokens))
    details["flow_critical_tokens"] = sorted(set(flow_critical))

    # 3. All nine canonical flow states must be entered from non-telemetry
    #    flow code (`enter(RuntimeFlowState::X ...)`), not merely declared in
    #    runtime_state_telemetry.* switch tables.
    entered_states: dict[str, int] = {}
    for state in FLOW_STATES:
        hits = re.findall(
            r"(?:\.|->|\b)enter\s*\(\s*RuntimeFlowState::" + state + r"\b",
            flow_code,
        )
        if hits:
            entered_states[state] = len(hits)
    missing_states = [s for s in FLOW_STATES if s not in entered_states]
    total_enter_calls = len(
        re.findall(r"(?:\.|->|\b)enter\s*\(\s*RuntimeFlowState::\w+", flow_code)
    )
    checks.append(
        make_check(
            "flow_states_entered_in_flow_code",
            not missing_states and total_enter_calls >= len(FLOW_STATES),
            f"states={len(entered_states)}/9 missing={','.join(missing_states) or 'none'} "
            f"enter_calls={total_enter_calls}",
        )
    )
    details["entered_states"] = entered_states
    details["missing_states"] = missing_states
    details["enter_calls"] = total_enter_calls

    # 4. All subsystem groups must be referenced by non-telemetry ps4_app code.
    subsystem_hits: dict[str, list[str]] = {}
    for group, patterns in SUBSYSTEM_PATTERNS.items():
        hits = [pat for pat in patterns if pat in flow_code]
        if hits:
            subsystem_hits[group] = hits
    missing_groups = sorted(g for g in SUBSYSTEM_PATTERNS if g not in subsystem_hits)
    checks.append(
        make_check(
            "all_subsystems_wired",
            not missing_groups,
            f"{len(subsystem_hits)}/{len(SUBSYSTEM_PATTERNS)} groups: "
            f"{','.join(sorted(subsystem_hits))} missing={','.join(missing_groups) or 'none'}",
        )
    )
    details["subsystem_hits"] = subsystem_hits
    details["missing_subsystems"] = missing_groups

    # 5. Entry must create AppTelemetry, bind it to the ports/engine state
    #    observer and finish it (STATE_SUMMARY) before shutdown.
    has_app_telemetry = "AppTelemetry" in entry_code
    has_bind = any(
        t in entry_code
        for t in ("attachTelemetry", "config.telemetry", "stateTelemetry(", "stateTelemetry()")
    )
    has_finish = any(
        t in entry_code
        for t in ("finishStateTelemetry", "stateTelemetry().finish", ".finish(")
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
    telemetry_ok = has_app_telemetry and has_bind and has_finish and has_state_symbol
    checks.append(
        make_check(
            "telemetry_bound_in_entry",
            telemetry_ok,
            f"app_telemetry={has_app_telemetry} bind={has_bind} finish={has_finish} "
            f"state_symbol={has_state_symbol}",
        )
    )

    # 6. Overlay UI must be rendered through the overlay_callback seam with a
    #    real UI renderer, not left null (black-frame shell).
    overlay_assigned = bool(
        re.search(r"overlay_callback\s*=", flow_code)
        or re.search(r"setOverlayCallback\s*\(", flow_code)
        or re.search(r"OverlayCallback\s*=", flow_code)
    )
    ui_renderer_tokens = [
        t
        for t in (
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
        if t in flow_code
    ]
    checks.append(
        make_check(
            "overlay_ui_rendered",
            overlay_assigned and len(ui_renderer_tokens) >= 1,
            f"overlay_assigned={overlay_assigned} ui_renderer={','.join(ui_renderer_tokens) or 'none'}",
        )
    )
    details["ui_renderer_tokens"] = ui_renderer_tokens
    details["overlay_assigned"] = overlay_assigned

    # 7. The engine/session must be advanced per frame (tick/update/step) from
    #    non-telemetry flow code.
    advance_hits = re.findall(
        r"\b\w*(?:engine|runtime|session|flow)\w*\s*(?:\.|->)\s*"
        r"(?:tick|update|step|advance|runFrame)\s*\(",
        flow_code,
        flags=re.IGNORECASE,
    )
    checks.append(
        make_check(
            "engine_frame_advance",
            len(advance_hits) >= 1,
            f"calls={len(advance_hits)}",
        )
    )
    details["frame_advance_calls"] = len(advance_hits)

    # 8. docs/ps4/runtime_entry_v2.md must exist and document the real flow,
    #    GNM build, tests and remaining hardware-PENDING items.
    doc_path = repo / "docs" / "ps4" / "runtime_entry_v2.md"
    doc_text = read_text(doc_path) if doc_path.is_file() else ""
    doc_lower = doc_text.lower()
    doc_missing_states = [
        s for s in FLOW_STATES if s.lower() not in doc_lower
    ]
    doc_keywords = {
        "ps4_entry": "ps4_entry" in doc_lower,
        "gnm": "gnm" in doc_lower,
        "build": "build" in doc_lower,
        "tests": "test" in doc_lower,
        "hardware_pending": any(
            k in doc_lower for k in ("pending", "unverified", "hardware")
        ),
    }
    doc_ok = (
        doc_path.is_file()
        and len(doc_text.encode("utf-8")) >= 1500
        and not doc_missing_states
        and all(doc_keywords.values())
    )
    checks.append(
        make_check(
            "runtime_entry_v2_doc",
            doc_ok,
            f"exists={doc_path.is_file()} bytes={len(doc_text.encode('utf-8'))} "
            f"missing_states={','.join(doc_missing_states) or 'none'} "
            f"keywords={doc_keywords}",
        )
    )
    details["doc_bytes"] = len(doc_text.encode("utf-8"))

    # 9. Host tests must exercise the real engine/flow, not only the telemetry
    #    observer or the s12 facade lifecycle.
    tests_dir = repo / "tests" / "ps4_app"
    test_cmakelists = read_text(tests_dir / "CMakeLists.txt") if (tests_dir / "CMakeLists.txt").is_file() else ""
    real_test_files: list[str] = []
    if tests_dir.is_dir():
        for test_path in sorted(tests_dir.glob("*.cpp")):
            if test_path.name == "test_runtime_state_telemetry.cpp":
                continue
            text = strip_cpp_comments(read_text(test_path))
            has_engine = any(t in text for t in ENGINE_DRIVER_TOKENS)
            enter_states = set(
                re.findall(r"enter\s*\(\s*RuntimeFlowState::(\w+)", text)
            )
            mentions_all = set(FLOW_STATES).issubset(
                set(re.findall(r"RuntimeFlowState::(\w+)", text))
            )
            if has_engine or len(enter_states) >= 3 or mentions_all:
                real_test_files.append(test_path.name)
    cmake_registered = [
        name for name in real_test_files if name in test_cmakelists
    ]
    checks.append(
        make_check(
            "host_flow_tests",
            len(real_test_files) >= 1 and len(cmake_registered) >= 1,
            f"real_test_sources={','.join(real_test_files) or 'none'} "
            f"registered={','.join(cmake_registered) or 'none'}",
        )
    )
    details["real_test_files"] = real_test_files

    # 10. No placeholder markers in non-comment flow code.
    placeholder_re = re.compile(
        r"\b(placeholder|TODO|FIXME|not implemented|unimplemented)\b",
        flags=re.IGNORECASE,
    )
    placeholder_hits: list[str] = []
    for name in flow_file_names:
        for lineno, line in enumerate(code[name].splitlines(), 1):
            if placeholder_re.search(line):
                placeholder_hits.append(f"{name}:{lineno}:{line.strip()[:100]}")
    checks.append(
        make_check(
            "no_placeholder_markers",
            not placeholder_hits,
            f"hits={len(placeholder_hits)}" + (f" first={placeholder_hits[0]}" if placeholder_hits else ""),
        )
    )
    details["placeholder_hits"] = placeholder_hits

    return make_result("source", checks, details)


# ---------------------------------------------------------------------------
# ELF audit (pure Python ELF64 parser)
# ---------------------------------------------------------------------------

ELF_MAGIC = b"\x7fELF"
SHT_SYMTAB = 2
SHT_STRTAB = 3
SHT_DYNAMIC = 6
SHT_DYNSYM = 11
DT_NEEDED = 1


class ElfInfo:
    def __init__(self) -> None:
        self.e_type = 0
        self.e_machine = 0
        self.e_entry = 0
        self.needed: list[str] = []
        self.defined_symbols: list[tuple[str, int, int, int]] = []  # name, bind, type, shndx
        self.undefined_symbols: list[str] = []
        self.symbol_count = 0


def parse_elf64(data: bytes) -> ElfInfo:
    if len(data) < 64 or data[:4] != ELF_MAGIC:
        raise AuditError("not an ELF file (bad magic)")
    ei_class = data[4]
    ei_data = data[5]
    if ei_class != 2:
        raise AuditError(f"not ELF64 (EI_CLASS={ei_class})")
    if ei_data != 1:
        raise AuditError(f"not little-endian ELF (EI_DATA={ei_data})")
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

    sections: list[dict] = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        (
            sh_name,
            sh_type,
            _sh_flags,
            sh_addr,
            sh_offset,
            sh_size,
            sh_link,
            sh_info,
            _sh_addralign,
            sh_entsize,
        ) = struct.unpack_from("<IIQQQQIIQQ", data, off)
        sections.append(
            {
                "name_off": sh_name,
                "type": sh_type,
                "addr": sh_addr,
                "offset": sh_offset,
                "size": sh_size,
                "link": sh_link,
                "info": sh_info,
                "entsize": sh_entsize,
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
                st_name, st_info, _st_other, st_shndx, _st_value, _st_size = (
                    struct.unpack_from("<IBBHQQ", blob, off)
                )
                name = cstr(strtab, st_name)
                if not name:
                    continue
                info.symbol_count += 1
                if st_shndx == 0:
                    if name not in info.undefined_symbols:
                        info.undefined_symbols.append(name)
                else:
                    info.defined_symbols.append(
                        (name, st_info >> 4, st_info & 0xF, st_shndx)
                    )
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
    defined = [s[0] for s in info.defined_symbols]
    defined_blob = "\n".join(defined)
    undefined_blob = "\n".join(info.undefined_symbols)
    checks: list[dict] = []

    checks.append(
        make_check(
            "elf_header",
            info.e_type == 3 and info.e_machine == 62 and info.e_entry != 0,
            f"e_type={info.e_type} e_machine={info.e_machine} entry={hex(info.e_entry)}",
        )
    )
    main_ok = any(
        name == "main" and bind == 1 and stype == 2
        for name, bind, stype, _shndx in info.defined_symbols
    )
    checks.append(make_check("main_defined", main_ok, f"main={'yes' if main_ok else 'no'}"))

    missing_needed = [lib for lib in PS4_REQUIRED_NEEDED if lib not in info.needed]
    foreign_needed = [
        lib
        for lib in info.needed
        if lib not in PS4_REQUIRED_NEEDED
        and not lib.startswith("libSce")
        and not lib.startswith("libkernel")
    ]
    checks.append(
        make_check(
            "ps4_dt_needed",
            not missing_needed and not foreign_needed,
            f"needed={','.join(sorted(info.needed))} missing={','.join(missing_needed) or 'none'} "
            f"foreign={','.join(foreign_needed) or 'none'}",
        )
    )

    undef_set = set(info.undefined_symbols)
    gnm_imports = sorted(s for s in undef_set if s.startswith("sceGnm"))
    required_imports = [
        s for s in PS4_REQUIRED_IMPORTS if s not in undef_set
    ]
    services = {
        "sceAudioOut": any(s.startswith("sceAudioOut") for s in undef_set),
        "scePad": any(s.startswith("scePad") for s in undef_set),
        "sceUserService": any(s.startswith("sceUserService") for s in undef_set),
        "sceVideoOut": "sceVideoOutOpen" in undef_set,
    }
    imports_ok = (
        not required_imports
        and len(gnm_imports) >= 4
        and all(services.values())
    )
    checks.append(
        make_check(
            "ps4_service_imports",
            imports_ok,
            f"gnm_imports={len(gnm_imports)} missing_required={','.join(required_imports) or 'none'} "
            f"services={services}",
        )
    )

    gnm_symbols = {
        marker: marker in defined_blob
        for marker in ("createPs4GcmBackend", "Ps4GnmBackend", "Ps4GnmDevice")
    }
    checks.append(
        make_check(
            "gnm_backend_symbols",
            all(gnm_symbols.values()),
            f"markers={gnm_symbols}",
        )
    )

    p28_symbols = {
        marker: marker in defined_blob
        for marker in ("Ps4VideoPresenter", "Ps4VideoPresentation", "RuntimeStateTelemetry")
    }
    checks.append(
        make_check(
            "p28_presenter_telemetry_symbols",
            all(p28_symbols.values()),
            f"markers={p28_symbols}",
        )
    )

    flow_groups: dict[str, list[str]] = {}
    for group, patterns in ELF_FLOW_GROUPS.items():
        hits = [p for p in patterns if p in defined_blob]
        if hits:
            flow_groups[group] = hits
    missing_critical = [g for g in ELF_FLOW_CRITICAL if g not in flow_groups]
    missing_groups = [g for g in ELF_FLOW_GROUPS if g not in flow_groups]
    flow_ok = (
        not missing_critical
        and len(flow_groups) >= len(ELF_FLOW_GROUPS) - 1
    )
    checks.append(
        make_check(
            "real_flow_symbols",
            flow_ok,
            f"{len(flow_groups)}/{len(ELF_FLOW_GROUPS)} groups: {','.join(sorted(flow_groups))} "
            f"missing_critical={','.join(missing_critical) or 'none'} "
            f"missing={','.join(missing_groups) or 'none'}",
        )
    )

    details = {
        "elf": str(elf_path),
        "bytes": len(data),
        "needed": sorted(info.needed),
        "defined_symbols": len(info.defined_symbols),
        "undefined_symbols": len(info.undefined_symbols),
        "gnm_imports": gnm_imports,
        "flow_groups": flow_groups,
        "missing_flow_groups": missing_groups,
    }
    return make_result("elf", checks, details)


# ---------------------------------------------------------------------------
# Telemetry STATE / STATE_SUMMARY audit
# ---------------------------------------------------------------------------


def parse_kv(rest: str) -> dict[str, str]:
    return {k: v for k, v in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=(\S+)", rest)}


def parse_coverage(value: str) -> tuple[int, int] | None:
    m = re.match(r"^(\d+)/(\d+)$", value.strip())
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


def parse_state_log(text: str) -> tuple[list[dict], list[dict]]:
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


def audit_state(log_path: Path) -> dict:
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
    checks.append(
        make_check(
            "state_records_present",
            len(states) >= len(FLOW_STATE_RECORD_NAMES) and not schema_errors,
            f"records={len(states)} schema_errors={len(schema_errors)}"
            + (f" first={schema_errors[0]}" if schema_errors else ""),
        )
    )

    # Sequence / prev-chain / visits / coverage / frame consistency.
    seq_errors: list[str] = []
    prev_name = "none"
    visits: dict[str, int] = {}
    first_seen: list[str] = []
    last_frame = -1
    last_elapsed = -1
    valid_names = set(FLOW_STATE_RECORD_NAMES)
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
            seq_errors.append(f"#{idx} elapsed_ms={elapsed} decreased from {last_elapsed}")
        if dwell < 0:
            seq_errors.append(f"#{idx} negative dwell_ms")
        last_frame, last_elapsed = frame, elapsed
        if name not in first_seen:
            first_seen.append(name)
        prev_name = name
    checks.append(
        make_check(
            "state_sequence_consistent",
            not seq_errors,
            f"errors={len(seq_errors)}" + (f" first={seq_errors[0]}" if seq_errors else ""),
        )
    )

    missing_states = [s for s in FLOW_STATE_RECORD_NAMES if s not in visits]
    checks.append(
        make_check(
            "state_coverage_9_of_9",
            not missing_states and len(visits) == 9,
            f"visited={len(visits)}/9 missing={','.join(missing_states) or 'none'} "
            f"order={'>'.join(first_seen)}",
        )
    )

    boot_first = bool(states) and states[0].get("name") == "boot"
    title_before_gameplay = True
    if "boot" in first_seen and "title" in first_seen:
        title_before_gameplay = first_seen.index("title") < min(
            first_seen.index(s)
            for s in ("menu", "bar", "search", "result")
            if s in first_seen
        )
    else:
        title_before_gameplay = False
    checks.append(
        make_check(
            "state_order_boot_title_first",
            boot_first and title_before_gameplay,
            f"first={states[0].get('name') if states else 'none'} "
            f"order={'>'.join(first_seen)}",
        )
    )

    summary_errors: list[str] = []
    summary_info: dict = {}
    if len(summaries) != 1:
        summary_errors.append(f"expected exactly 1 STATE_SUMMARY, found {len(summaries)}")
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
            summary_errors.append(
                f"missing={summary.get('missing')} expected=none"
            )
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
    checks.append(
        make_check(
            "state_summary_consistent",
            not summary_errors,
            f"summaries={len(summaries)} errors={len(summary_errors)}"
            + (f" first={summary_errors[0]}" if summary_errors else ""),
        )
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
    return make_result("state", checks, details)


# ---------------------------------------------------------------------------
# Combined verify
# ---------------------------------------------------------------------------


def audit_verify(repo_root: Path, elf_path: Path, log_path: Path) -> dict:
    parts = {
        "source": audit_source(repo_root),
        "elf": audit_elf(elf_path),
        "state": audit_state(log_path),
    }
    checks: list[dict] = []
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


def write_json(path: Path | None, result: dict) -> None:
    text = json.dumps(result, indent=2, sort_keys=False) + "\n"
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def print_result(result: dict) -> None:
    passed = result["checks_passed"]
    total = result["checks_total"]
    print(
        f"[{'PASS' if result['passed'] else 'FAIL'}] {result['command']}: "
        f"{passed}/{total} checks passed"
    )
    for c in result["checks"]:
        if not c["ok"]:
            print(f"  [FAIL] {c['name']} -- {c['detail']}")
    if result["passed"]:
        for c in result["checks"]:
            print(f"  [PASS] {c['name']} -- {c['detail']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Strict independent p28 runtime-entry acceptance audit."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_src = sub.add_parser("source", help="strict source/docs/tests audit")
    p_src.add_argument("--repo-root", required=True)
    p_src.add_argument("--out")
    p_elf = sub.add_parser("elf", help="strict PS4 ELF real-flow symbol audit")
    p_elf.add_argument("--elf", required=True)
    p_elf.add_argument("--out")
    p_st = sub.add_parser("state", help="STATE/STATE_SUMMARY telemetry audit")
    p_st.add_argument("--log", required=True)
    p_st.add_argument("--out")
    p_v = sub.add_parser("verify", help="source + elf + state combined")
    p_v.add_argument("--repo-root", required=True)
    p_v.add_argument("--elf", required=True)
    p_v.add_argument("--log", required=True)
    p_v.add_argument("--out")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1
    try:
        if args.command == "source":
            result = audit_source(Path(args.repo_root))
        elif args.command == "elf":
            result = audit_elf(Path(args.elf))
        elif args.command == "state":
            result = audit_state(Path(args.log))
        elif args.command == "verify":
            result = audit_verify(
                Path(args.repo_root), Path(args.elf), Path(args.log)
            )
        else:  # pragma: no cover - argparse enforces choices
            parser.error(f"unknown command: {args.command}")
            return 1
        out = Path(args.out) if getattr(args, "out", None) else None
        write_json(out, result)
        print_result(result)
        if out is not None:
            print(f"evidence: {out}")
        return 0 if result["passed"] else 2
    except AuditError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
