#!/usr/bin/env python3
"""Independent reviewer audit for p28 (real runtime wired into the PS4 entry).

Task p28 replaces the s12 service-shell (RuntimeFacade + black frame) with the
real runtime flow:
  boot -> title -> menu -> bar -> search -> result -> pause/settings -> save/load

This tool is an *independent* reviewer implementation (agent-2, ex-p85 owner):
it does not import the helper harnesses from agent-6 or agent-16.  It checks
both the four p85 p28_runtime blockers (claims) and the real acceptance state
of a candidate tree / PS4 ELF / state telemetry log.

Subcommands
-----------
  claims  --repo REPO --ref REF [--candidate-ref REF] [--out JSON]
      Evaluate the p85 p28_runtime blockers against git refs (no checkout).
  source  --repo-root DIR [--out JSON]
      Strict source/documentation/host-test audit of a working tree.
  elf     --elf FILE [--out JSON]
      Pure-Python ELF64 audit: PS4 needed libs, imports, real-flow symbols.
  state   --log FILE [--out JSON]
      Audit STATE / STATE_SUMMARY records in a telemetry log.
  verify  --repo-root DIR --elf FILE --log FILE [--ref REF ...] [--out JSON]
      source + elf + state combined (plus optional git-integration checks).
  all     --repo REPO --ref REF [--candidate-ref REF] [--elf FILE] [--log FILE]
      claims + optional elf/state checks without a checkout.
  selftest
      Run the unit tests shipped next to this file.

Exit codes: 0 all checks passed, 2 one or more checks failed, 1 usage/IO error.
Stdlib only; Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

SCHEMA = "dgps4.p28.agent2-audit.v1"
TOOL = "tools/ps4/p28/agent2/audit_p28_runtime.py"

FLOW_STATES = [
    ("Boot", "boot"),
    ("Title", "title"),
    ("Menu", "menu"),
    ("Bar", "bar"),
    ("Search", "search"),
    ("Result", "result"),
    ("Pause", "pause"),
    ("Settings", "settings"),
    ("SaveLoad", "save_load"),
]

# Subsystem groups -> regex tokens looked up in non-telemetry src/ps4_app code.
SUBSYSTEM_TOKENS: dict[str, str] = {
    "runtime_boot": r"BootFlow|BootSlice|BootSystemData|BcsBootSaveStore|bcs_runtime|boot_sequence",
    "story_event": r"EventRuntime|EventRouter|EventVm|event_runtime|EventFlow",
    "gameplay": r"MainGameSession|BarRuntime|SearchRuntime|run_full_round_scenario|gameplay/",
    "ui": r"UiFlowRuntime|WidgetCatalog|ui/flow|ui/runtime|ui::",
    "render": r"Renderer|RealScreenRenderer|Ps4Gnm|Ps4Gcm|render/",
    "audio": r"Ps4AudioRuntime|Mixer|AudioRuntime|audio/",
    "input": r"RuntimeInput|make_ps4_runtime_input|input/",
    "video": r"VideoService|Ps4VideoPresenter|VideoPresentation|video/",
    "persistence": r"BcsBootSaveStore|BcsSettings|bcs_runtime|PersistenceService|persistence",
    "assets": r"AssetRegistry|AppAssets|assets/",
}

# Tokens that indicate a real recovered runtime driver (not telemetry switch tables).
DRIVER_TOKENS = [
    "RuntimeEngine",
    "RuntimeSession",
    "BootFlow",
    "UiFlowRuntime",
    "RealScreenRenderer",
    "MainGameSession",
    "SearchRuntime",
    "EventRuntime",
    "EventFlow",
    "run_runtime_session",
]

# Additional engine/module names used in ELF symbol audit.
ELF_SYMBOL_GROUPS: dict[str, tuple[str, ...]] = {
    "boot": ("BootFlow", "BootSlice", "bcs_runtime", "BcsBootSaveStore", "boot_sequence"),
    "gameplay": ("MainGameSession", "BarRuntime", "SearchRuntime", "run_full_round_scenario"),
    "ui": ("UiFlowRuntime", "RealScreenRenderer", "WidgetCatalog"),
    "story_event": ("EventRuntime", "EventRouter", "EventVm", "event_runtime"),
    "persistence": ("PersistenceService", "BcsBootSaveStore", "bcs_save", "BcsPaths"),
    "video": ("VideoService", "Ps4VideoPresenter", "VideoPresentation", "VideoPresenter"),
    "audio": ("Ps4AudioRuntime", "Mixer", "AudioRuntime", "AudioOut"),
    "input": ("make_ps4_runtime_input", "RuntimeInput", "Ps4Pad", "PadInput"),
    "render": ("createPs4GcmBackend", "Ps4GnmBackend", "Ps4GnmDevice", "Renderer", "RealScreenRenderer"),
    "assets": ("AssetRegistry", "AppAssets"),
}

PS4_NEEDED = [
    "libkernel.so",
    "libSceAudioOut.so",
    "libScePad.so",
    "libSceUserService.so",
    "libSceVideoOut.so",
    "libSceGnmDriver.so",
]
PS4_NEEDED_SET = set(PS4_NEEDED)

P28_SYMBOL_MARKERS = [
    "RuntimeStateTelemetry",
    "Ps4VideoPresenter",
    "Ps4VideoPresentation",
    "Ps4GnmBackend",
]

PLACEHOLDER_RE = re.compile(
    r"placeholder\w*|\bTODO\b|\bFIXME\b|\bnot\s+implemented\b|\bunimplemented\b",
    re.IGNORECASE,
)

DOC_KEYWORDS = {
    "ps4_entry": r"ps4_entry",
    "gnm": r"\bgnm\b",
    "build": r"\bbuild\b",
    "tests": r"\btests?\b",
    "hardware_pending": r"hardware[^\n]{0,40}pending|pending[^\n]{0,40}hardware|console[^\n]{0,40}pending",
}

REPORT_HEADINGS = ["## Summary", "## Findings", "## Changes", "## Verification", "## Handoff"]


# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------
@dataclass
class Check:
    id: str
    ok: bool
    detail: str
    group: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "ok": self.ok, "detail": self.detail, "group": self.group}


@dataclass
class AuditReport:
    mode: str
    inputs: dict[str, Any] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)

    def add(self, check_id: str, ok: bool, detail: str, group: str = "") -> None:
        self.checks.append(Check(check_id, bool(ok), detail, group))

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.checks)

    @property
    def passed(self) -> int:
        return sum(1 for c in self.checks if c.ok)

    @property
    def total(self) -> int:
        return len(self.checks)

    def failed(self) -> list[Check]:
        return [c for c in self.checks if not c.ok]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "tool": TOOL,
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "mode": self.mode,
            "inputs": self.inputs,
            "status": "PASS" if self.ok else "FAIL",
            "passed": sum(1 for c in self.checks if c.ok),
            "total": len(self.checks),
            "blockers": [
                {"id": c.id, "detail": c.detail} for c in self.failed()
            ],
            "checks": [c.to_dict() for c in self.checks],
            "data": self.data,
        }


def fail_exit(report: AuditReport) -> int:
    return 0 if report.ok else 2


def write_json(path: str | None, report: AuditReport, lines: list[str] | None = None) -> None:
    payload = report.to_dict()
    text = json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
    if path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    if lines is not None:
        for line in lines:
            print(line)
        print(f"evidence: {path}" if path else "evidence: (stdout only)")
    elif not lines:
        pass


# ---------------------------------------------------------------------------
# Source helpers
# ---------------------------------------------------------------------------
def strip_cpp_comments(source: str) -> str:
    """Remove // and /* */ comments while preserving string/char literals."""
    out: list[str] = []
    i = 0
    n = len(source)
    state = "code"
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line"
                out.append("  ")
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block"
                out.append("  ")
                i += 2
                continue
            if ch == '"':
                state = "string"
                out.append(ch)
                i += 1
                continue
            if ch == "'":
                state = "char"
                out.append(ch)
                i += 1
                continue
            out.append(ch)
            i += 1
        elif state == "line":
            if ch == "\n":
                out.append("\n")
                state = "code"
            else:
                out.append(" ")
            i += 1
        elif state == "block":
            if ch == "*" and nxt == "/":
                out.append("  ")
                state = "code"
                i += 2
                continue
            out.append("\n" if ch == "\n" else " ")
            i += 1
        elif state == "string":
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(source[i + 1])
                i += 2
                continue
            if ch == '"':
                state = "code"
            i += 1
        elif state == "char":
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(source[i + 1])
                i += 2
                continue
            if ch == "'":
                state = "code"
            i += 1
    return "".join(out)


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def is_telemetry_file(path: Path) -> bool:
    name = path.name.lower()
    return name.startswith("runtime_state_telemetry.") or name.startswith("test_runtime_state_telemetry.")


def collect_flow_sources(root: Path) -> dict[str, str]:
    """Non-telemetry ps4_app sources (comments stripped)."""
    ps4_dir = root / "src" / "ps4_app"
    files: dict[str, str] = {}
    if not ps4_dir.is_dir():
        return files
    for path in sorted(ps4_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".cpp", ".cc", ".cxx", ".h", ".hpp"}:
            continue
        if is_telemetry_file(path):
            continue
        rel = path.relative_to(root).as_posix()
        files[rel] = strip_cpp_comments(read_text(path))
    return files


def non_telemetry_flow_text(files: dict[str, str]) -> str:
    return "\n".join(files.values())


def files_matching(files: dict[str, str], pattern: str) -> dict[str, str]:
    rx = re.compile(pattern)
    return {name: text for name, text in files.items() if rx.search(text)}


# ---------------------------------------------------------------------------
# Source audit
# ---------------------------------------------------------------------------
def audit_source(root: Path) -> AuditReport:
    report = AuditReport(mode="source")
    report.inputs["repo_root"] = str(root.resolve()) if root.exists() else str(root)
    report.inputs["is_git"] = (root / ".git").exists() or (root / ".git").is_file()

    entry_path = root / "src" / "ps4_app" / "ps4_entry.cpp"
    entry_raw = read_text(entry_path)
    entry = strip_cpp_comments(entry_raw)
    files = collect_flow_sources(root)
    all_flow = non_telemetry_flow_text(files)
    report.data["flow_source_files"] = sorted(files.keys())

    # 1. Entry hooks a real engine/session + state telemetry observer.
    engine_hook_tokens = re.findall(
        r"RuntimeEngine|runtime_engine\.h|RuntimeSession|run_runtime_engine|attachEngine",
        entry,
    )
    telemetry_hook_tokens = re.findall(
        r"attachTelemetry|stateTelemetry|bindTelemetry|RuntimeStateTelemetry", entry
    )
    finish_tokens = re.findall(r"\.finish\s*\(|finishStateTelemetry|finishTelemetry", entry)
    report.add(
        "entry_real_engine_hook",
        bool(engine_hook_tokens) and bool(telemetry_hook_tokens),
        f"engine_hook={len(engine_hook_tokens)} telemetry_bind={len(telemetry_hook_tokens)} "
        f"finish={len(finish_tokens)}"
        + ("" if engine_hook_tokens else " (legacy RuntimeFacade shell)")
        + ("" if telemetry_hook_tokens else " (state telemetry not bound in entry)"),
        "source",
    )
    report.add(
        "telemetry_finished_before_shutdown",
        bool(finish_tokens),
        f"finish_tokens={len(finish_tokens)}",
        "source",
    )

    # 2. Engine driver code exists and is substantive (non-telemetry).
    engine_files = {
        name: text
        for name, text in files.items()
        if re.search(r"runtime_engine\.(h|hpp|cpp)$", name)
        or re.search(r"\bclass\s+RuntimeEngine\b|\bstruct\s+RuntimeEngine\b", text)
    }
    engine_bytes = sum(len(t) for t in engine_files.values())
    non_engine_flow = {k: v for k, v in files.items() if k not in engine_files}
    driver_tokens = [t for t in DRIVER_TOKENS if re.search(rf"\b{re.escape(t)}\b", all_flow)]
    critical_modules = [
        t
        for t in ("BootFlow", "UiFlowRuntime", "RealScreenRenderer", "MainGameSession", "SearchRuntime", "EventRuntime")
        if re.search(rf"\b{re.escape(t)}\b", all_flow)
    ]
    report.data["engine_files"] = sorted(engine_files.keys())
    report.data["engine_bytes"] = engine_bytes
    report.data["driver_tokens"] = driver_tokens
    report.data["critical_modules"] = critical_modules
    report.add(
        "engine_driver_present",
        bool(engine_files) and engine_bytes >= 1500 and len(critical_modules) >= 3,
        f"engine_files={len(engine_files)} bytes={engine_bytes} driver_tokens={len(driver_tokens)} "
        f"critical_modules={len(critical_modules)}",
        "source",
    )

    # 3. All nine flow states entered from non-telemetry flow code.
    missing_states: list[str] = []
    for enum_name, _record in FLOW_STATES:
        rx = rf"enter\s*\(\s*(?:dg::ps4app::)?RuntimeFlowState::{enum_name}\b"
        if not re.search(rx, all_flow):
            missing_states.append(enum_name)
    report.add(
        "flow_states_entered_in_flow_code",
        not missing_states,
        f"states={9 - len(missing_states)}/9 missing={','.join(missing_states) if missing_states else 'none'}",
        "source",
    )

    # 4. All ten subsystem groups referenced by non-telemetry flow code.
    subsystem_hits: dict[str, bool] = {}
    missing_groups: list[str] = []
    for group, pattern in SUBSYSTEM_TOKENS.items():
        hit = bool(re.search(pattern, all_flow))
        subsystem_hits[group] = hit
        if not hit:
            missing_groups.append(group)
    report.data["subsystem_hits"] = subsystem_hits
    report.add(
        "all_subsystems_wired",
        not missing_groups,
        f"{10 - len(missing_groups)}/10 groups"
        + (f" missing={','.join(missing_groups)}" if missing_groups else ""),
        "source",
    )

    # 5. Overlay UI callback + real UI renderer.
    overlay_assigned = bool(re.search(r"overlay_callback\s*=|setOverlay|overlay\s*=\s*\[", all_flow))
    ui_renderer = re.findall(
        r"RealScreenRenderer|UiFlowRuntime|renderUi|drawUi|renderScreen|overlay", all_flow
    )
    report.add(
        "overlay_ui_rendered",
        overlay_assigned and bool(re.search(r"RealScreenRenderer|UiFlowRuntime|renderUi|drawUi|renderScreen", all_flow)),
        f"overlay_assigned={overlay_assigned} ui_tokens={len(ui_renderer)}",
        "source",
    )

    # 6. Engine/frame advance call in non-telemetry ps4_app code (exclude facade).
    advance_files = {
        name: text
        for name, text in files.items()
        if "runtime_facade" not in name
        and re.search(r"\.(tick|update|step|advance|runFrame|pumpFrame)\s*\(", text)
    }
    report.add(
        "engine_frame_advance",
        bool(advance_files),
        f"files_with_advance={len(advance_files)}" + (f" ({','.join(sorted(advance_files))})" if advance_files else ""),
        "source",
    )

    # 7. No black-frame-only shell left in ports/entry.
    ports_path = root / "src" / "ps4_app" / "ps4_runtime_ports.cpp"
    ports = strip_cpp_comments(read_text(ports_path))
    black = "Color::black" in ports or "Color::black" in entry
    shell_drive = bool(re.search(r"RuntimeEngine|runtime_engine|overlay_callback|overlay_", ports))
    report.add(
        "no_black_frame_shell",
        not black or shell_drive,
        f"black_frame_marker={black} real_drive_in_ports={shell_drive}",
        "source",
    )

    # 8. Runtime engine header/cpp files exist.
    eng_h = root / "src" / "ps4_app" / "runtime_engine.h"
    eng_cpp = root / "src" / "ps4_app" / "runtime_engine.cpp"
    report.add(
        "runtime_engine_files",
        eng_h.is_file() and eng_cpp.is_file() and eng_cpp.stat().st_size >= 1500,
        f"runtime_engine.h={eng_h.is_file()} runtime_engine.cpp={eng_cpp.is_file()} "
        f"cpp_bytes={eng_cpp.stat().st_size if eng_cpp.is_file() else 0}",
        "source",
    )

    # 9. runtime_entry_v2.md exists and documents the real entry.
    doc_path = root / "docs" / "ps4" / "runtime_entry_v2.md"
    doc = read_text(doc_path)
    lower = doc.lower()
    missing_states_doc = []
    for enum_name, record_name in FLOW_STATES:
        if record_name not in lower and enum_name.lower() not in lower:
            missing_states_doc.append(enum_name)
    kw_missing = [
        key for key, pattern in DOC_KEYWORDS.items() if not re.search(pattern, lower, re.IGNORECASE)
    ]
    report.add(
        "runtime_entry_v2_doc",
        doc_path.is_file() and len(doc.encode("utf-8")) >= 1500 and not missing_states_doc and not kw_missing,
        f"exists={doc_path.is_file()} bytes={len(doc.encode('utf-8'))} "
        f"missing_states={','.join(missing_states_doc) if missing_states_doc else 'none'} "
        f"missing_keywords={','.join(kw_missing) if kw_missing else 'none'}",
        "source",
    )

    # 10. Host flow test present + registered in tests/ps4_app/CMakeLists.txt.
    tests_dir = root / "tests" / "ps4_app"
    cmake = read_text(tests_dir / "CMakeLists.txt")
    host_flow_tests: list[str] = []
    if tests_dir.is_dir():
        for path in sorted(tests_dir.glob("*.cpp")):
            if is_telemetry_file(path):
                continue
            code = strip_cpp_comments(read_text(path))
            if re.search(r"RuntimeEngine|run_runtime_engine|run_runtime_session|UiFlowRuntime|MainGameSession|SearchRuntime", code) and (
                len(re.findall(r"RuntimeFlowState::", code)) >= 3 or re.search(r"RuntimeEngine", code)
            ):
                if path.name in cmake:
                    host_flow_tests.append(path.name)
    report.add(
        "host_flow_tests",
        bool(host_flow_tests),
        f"registered_flow_tests={','.join(host_flow_tests) if host_flow_tests else 'none'}",
        "source",
    )

    # 11. agent-9 integration test explicitly present/registered.
    a9_test = tests_dir / "test_runtime_real_flow.cpp"
    a9_registered = a9_test.is_file() and "test_runtime_real_flow.cpp" in cmake
    report.add(
        "a9_real_flow_test_integrated",
        a9_registered,
        f"test_runtime_real_flow.cpp={a9_test.is_file()} registered_in_cmake={a9_registered}",
        "source",
    )

    # 12. Owner report present with required sections.
    rep_path = root / "reports" / "tasks" / "p28.md"
    rep = read_text(rep_path)
    missing_heads = [h for h in REPORT_HEADINGS if h not in rep]
    report.add(
        "owner_report_present",
        rep_path.is_file() and len(rep.encode("utf-8")) >= 900 and not missing_heads,
        f"exists={rep_path.is_file()} bytes={len(rep.encode('utf-8'))} "
        f"missing_headings={','.join(missing_heads) if missing_heads else 'none'}",
        "source",
    )

    # 13. No placeholder markers in non-telemetry ps4_app flow code.
    placeholders: list[str] = []
    for name, text in files.items():
        for m in PLACEHOLDER_RE.finditer(text):
            line_no = text.count("\n", 0, m.start()) + 1
            placeholders.append(f"{name}:{line_no}:{m.group(0)}")
    report.add(
        "no_placeholder_markers",
        not placeholders,
        f"findings={len(placeholders)}" + (f" first={placeholders[0]}" if placeholders else ""),
        "source",
    )
    report.data["placeholder_findings"] = placeholders[:50]

    # 14. Entry still calls legacy RuntimeFacade black-frame run()?
    legacy_pump = bool(re.search(r"facade\.run\s*\(", entry))
    report.data["entry_calls_facade_run"] = legacy_pump
    return report


# ---------------------------------------------------------------------------
# ELF64 parser + audit
# ---------------------------------------------------------------------------
class ElfError(Exception):
    pass


SHT_SYMTAB = 2
SHT_STRTAB = 3
SHT_DYNAMIC = 6
SHT_DYNSYM = 11
DT_NEEDED = 1
STT_FUNC = 2
SHN_UNDEF = 0


def parse_elf64(data: bytes) -> dict[str, Any]:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ElfError("not an ELF file")
    if data[4] != 2:
        raise ElfError("not ELF64")
    if data[5] != 1:
        raise ElfError("not little-endian")
    (e_type, e_machine) = struct.unpack_from("<HH", data, 16)
    e_entry = struct.unpack_from("<Q", data, 24)[0]
    e_shoff = struct.unpack_from("<Q", data, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 58)
    if e_shoff == 0 or e_shnum == 0 or e_shentsize < 64:
        raise ElfError("missing section headers")
    sections: list[dict[str, Any]] = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        if off + 64 > len(data):
            raise ElfError("section header out of range")
        (
            sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size,
            sh_link, sh_info, sh_addralign, sh_entsize,
        ) = struct.unpack_from("<IIQQQQIIQQ", data, off)
        sections.append(
            {
                "index": i, "name_off": sh_name, "type": sh_type, "flags": sh_flags,
                "addr": sh_addr, "offset": sh_offset, "size": sh_size, "link": sh_link,
                "info": sh_info, "entsize": sh_entsize, "name": "",
            }
        )
    if e_shstrndx >= len(sections):
        raise ElfError("bad shstrndx")
    shstr = sections[e_shstrndx]
    shstr_data = data[shstr["offset"]: shstr["offset"] + shstr["size"]]
    for sec in sections:
        name_off = sec["name_off"]
        if name_off < len(shstr_data):
            end = shstr_data.find(b"\x00", name_off)
            if end < 0:
                end = len(shstr_data)
            sec["name"] = shstr_data[name_off:end].decode("utf-8", "replace")

    def section_data(sec: dict[str, Any]) -> bytes:
        return data[sec["offset"]: sec["offset"] + sec["size"]]

    def read_cstr(blob: bytes, off: int) -> str:
        if off < 0 or off >= len(blob):
            return ""
        end = blob.find(b"\x00", off)
        if end < 0:
            end = len(blob)
        return blob[off:end].decode("utf-8", "replace")

    by_name = {s["name"]: s for s in sections if s["name"]}
    defined_funcs: dict[str, int] = {}
    undefined: set[str] = set()
    symtab_count = 0

    def parse_syms(sec: dict[str, Any]) -> None:
        nonlocal symtab_count
        strsec = sections[sec["link"]] if 0 <= sec["link"] < len(sections) else None
        strblob = section_data(strsec) if strsec else b""
        entsize = sec["entsize"] or 24
        count = sec["size"] // entsize
        symtab_count += count
        blob = section_data(sec)
        for i in range(count):
            off = i * entsize
            if off + 24 > len(blob):
                break
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", blob, off)
            name = read_cstr(strblob, st_name)
            if not name:
                continue
            bind = st_info >> 4
            stype = st_info & 0xF
            if st_shndx == SHN_UNDEF:
                undefined.add(name)
            elif stype == STT_FUNC and bind in (1, 2):  # GLOBAL / WEAK
                defined_funcs[name] = st_value

    for sec in sections:
        if sec["type"] in (SHT_SYMTAB, SHT_DYNSYM):
            parse_syms(sec)

    needed: list[str] = []
    dynsec = next((s for s in sections if s["type"] == SHT_DYNAMIC), None)
    if dynsec is not None:
        strsec = sections[dynsec["link"]] if 0 <= dynsec["link"] < len(sections) else None
        strblob = section_data(strsec) if strsec else b""
        blob = section_data(dynsec)
        ent = dynsec["entsize"] or 16
        for i in range(len(blob) // ent):
            d_tag, d_val = struct.unpack_from("<qQ", blob, i * ent)
            if d_tag == 0:
                break
            if d_tag == DT_NEEDED:
                needed.append(read_cstr(strblob, d_val))

    return {
        "e_type": e_type,
        "e_machine": e_machine,
        "e_entry": e_entry,
        "needed": needed,
        "defined_functions": defined_funcs,
        "undefined_symbols": sorted(undefined),
        "symbol_count": symtab_count,
        "section_names": [s["name"] for s in sections],
    }


def audit_elf(elf_path: Path) -> AuditReport:
    report = AuditReport(mode="elf")
    report.inputs["elf"] = str(elf_path)
    try:
        data = elf_path.read_bytes()
    except OSError as exc:
        report.add("elf_readable", False, f"cannot read: {exc}", "elf")
        return report
    report.inputs["size"] = len(data)
    try:
        elf = parse_elf64(data)
    except ElfError as exc:
        report.add("elf_parse", False, str(exc), "elf")
        return report

    report.add(
        "elf_header",
        elf["e_type"] == 3 and elf["e_machine"] == 62 and elf["e_entry"] != 0,
        f"type={elf['e_type']} machine={elf['e_machine']} entry=0x{elf['e_entry']:x}",
        "elf",
    )
    defined = elf["defined_functions"]
    undefined = set(elf["undefined_symbols"])
    report.add("main_defined", "main" in defined, f"main={'defined' if 'main' in defined else 'missing'}", "elf")

    needed = elf["needed"]
    missing_needed = [lib for lib in PS4_NEEDED if lib not in needed]
    foreign = [lib for lib in needed if lib not in PS4_NEEDED_SET]
    report.add(
        "ps4_dt_needed",
        not missing_needed and not foreign,
        f"needed={len(needed)} missing={','.join(missing_needed) if missing_needed else 'none'} "
        f"foreign={','.join(foreign) if foreign else 'none'}",
        "elf",
    )

    gnm_imports = sorted(s for s in undefined if "sceGnm" in s)
    required_imports = ["sceGnmSubmitAndFlipCommandBuffers", "sceGnmSubmitDone", "sceGnmFlushGarlic"]
    missing_imports = [s for s in required_imports if s not in undefined]
    other_imports = {
        "audio": any("sceAudioOut" in s for s in undefined),
        "pad": any("scePad" in s for s in undefined),
        "user": any("sceUserService" in s for s in undefined),
        "video": any("sceVideoOut" in s for s in undefined),
    }
    report.add(
        "ps4_service_imports",
        len(gnm_imports) >= 4 and not missing_imports and all(other_imports.values()),
        f"gnm_imports={len(gnm_imports)} missing_required={','.join(missing_imports) if missing_imports else 'none'} "
        f"other={other_imports}",
        "elf",
    )

    gnm_defs = [s for s in defined if s in ("createPs4GcmBackend",) or "Ps4GnmBackend" in s or "Ps4GnmDevice" in s]
    report.add(
        "gnm_backend_symbols",
        any("createPs4GcmBackend" in s for s in defined) and any("Ps4GnmBackend" in s for s in defined),
        f"gnm_defined={len(gnm_defs)}",
        "elf",
    )
    marker_hits = {m: any(m in s for s in defined) for m in P28_SYMBOL_MARKERS}
    report.data["p28_symbol_markers"] = marker_hits
    report.add(
        "p28_presenter_telemetry_symbols",
        all(marker_hits[m] for m in P28_SYMBOL_MARKERS[:3]),
        " ".join(f"{k}={v}" for k, v in marker_hits.items()),
        "elf",
    )

    group_hits: dict[str, list[str]] = {}
    for group, markers in ELF_SYMBOL_GROUPS.items():
        hits = [m for m in markers if any(m in s for s in defined)]
        group_hits[group] = hits
    missing_groups = [g for g, hits in group_hits.items() if not hits]
    critical_missing = [g for g in ("boot", "gameplay", "ui", "story_event") if not group_hits[g]]
    engine_symbols = [s for s in defined if "RuntimeEngine" in s]
    report.data["elf_symbol_groups"] = group_hits
    report.data["runtime_engine_symbol_count"] = len(engine_symbols)
    report.add(
        "real_flow_symbols",
        len(group_hits) - len(missing_groups) >= 9 and not critical_missing,
        f"groups={len(group_hits) - len(missing_groups)}/10 missing={','.join(missing_groups) if missing_groups else 'none'} "
        f"critical_missing={','.join(critical_missing) if critical_missing else 'none'} engine_symbols={len(engine_symbols)}",
        "elf",
    )
    report.data["defined_function_count"] = len(defined)
    report.data["undefined_symbol_count"] = len(undefined)
    report.data["needed"] = needed
    return report


# ---------------------------------------------------------------------------
# State telemetry log audit
# ---------------------------------------------------------------------------
STATE_FIELDS = ["seq", "name", "prev", "trigger", "detail", "frame", "elapsed_ms", "dwell_ms", "visits", "coverage"]
RECORD_NAMES = [record for _enum, record in FLOW_STATES]


def parse_kv(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for token in text.strip().split():
        if "=" in token:
            k, v = token.split("=", 1)
            out[k] = v
    return out


def extract_state_records(log_text: str) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    states: list[dict[str, str]] = []
    summaries: list[dict[str, str]] = []
    for raw in log_text.splitlines():
        line = raw.strip()
        idx = line.find("telemetry: STATE ")
        if idx >= 0:
            states.append(parse_kv(line[idx + len("telemetry: STATE "):]))
            continue
        idx = line.find("telemetry: STATE_SUMMARY ")
        if idx >= 0:
            summaries.append(parse_kv(line[idx + len("telemetry: STATE_SUMMARY "):]))
            continue
        if line.startswith("STATE "):
            states.append(parse_kv(line[len("STATE "):]))
        elif line.startswith("STATE_SUMMARY "):
            summaries.append(parse_kv(line[len("STATE_SUMMARY "):]))
    return states, summaries


def audit_state_log(log_path: Path) -> AuditReport:
    report = AuditReport(mode="state")
    report.inputs["log"] = str(log_path)
    text = read_text(log_path)
    states, summaries = extract_state_records(text)
    report.data["state_records"] = len(states)
    report.data["summary_records"] = len(summaries)

    complete_fields = bool(states) and all(all(f in s for f in STATE_FIELDS) for s in states)
    report.add(
        "state_records_present",
        len(states) >= 9 and complete_fields,
        f"STATE={len(states)} complete_fields={complete_fields}",
        "state",
    )

    problems: list[str] = []
    visits: dict[str, int] = {}
    prev_chain = "none"
    seen: list[str] = []
    last_frame = -1
    last_elapsed = -1
    for i, rec in enumerate(states, start=1):
        try:
            seq = int(rec.get("seq", "-1"))
            frame = int(rec.get("frame", "-1"))
            elapsed = int(rec.get("elapsed_ms", "-1"))
            dwell = int(rec.get("dwell_ms", "-1"))
            rec_visits = int(rec.get("visits", "-1"))
            coverage = int(rec.get("coverage", "-1").split("/", 1)[0])
        except ValueError:
            problems.append(f"seq{i}:non-integer")
            continue
        name = rec.get("name", "")
        if seq != i:
            problems.append(f"seq{i}:seq={seq}")
        if rec.get("prev") != prev_chain:
            problems.append(f"seq{i}:prev={rec.get('prev')}!={prev_chain}")
        if name in seen:
            problems.append(f"seq{i}:repeat={name}")
        seen.append(name)
        visits[name] = visits.get(name, 0) + 1
        if rec_visits != visits[name]:
            problems.append(f"seq{i}:visits={rec_visits}!={visits[name]}")
        distinct = len(set(seen))
        if coverage != distinct:
            problems.append(f"seq{i}:coverage={coverage}!={distinct}")
        if frame < last_frame:
            problems.append(f"seq{i}:frame_regress")
        if elapsed < last_elapsed:
            problems.append(f"seq{i}:elapsed_regress")
        if dwell < 0:
            problems.append(f"seq{i}:negative_dwell")
        last_frame = max(last_frame, frame)
        last_elapsed = max(last_elapsed, elapsed)
        prev_chain = name
    report.add(
        "state_sequence_consistent",
        bool(states) and not problems,
        f"problems={len(problems)}" + (f" first={problems[0]}" if problems else ""),
        "state",
    )

    missing = [n for n in RECORD_NAMES if n not in visits]
    report.add(
        "state_coverage_9_of_9",
        not missing and len(seen) == 9,
        f"visited={len(visits)}/9 missing={','.join(missing) if missing else 'none'}",
        "state",
    )
    order_ok = bool(seen) and seen[0] == "boot" and "title" in seen
    if order_ok:
        title_idx = seen.index("title")
        for later in ("menu", "bar", "search", "result"):
            if later in seen and seen.index(later) < title_idx:
                order_ok = False
    report.add(
        "state_order_boot_title_first",
        order_ok,
        f"order={','.join(seen)}",
        "state",
    )

    summary_ok = False
    summary_detail = "no summary"
    if len(summaries) == 1:
        s = summaries[0]
        try:
            transitions = int(s.get("transitions", "-1"))
            coverage = int(s.get("coverage", "-1").split("/", 1)[0])
        except ValueError:
            transitions = coverage = -1
        missing_field = s.get("missing", "")
        current = s.get("current", "")
        visits_total = sum(int(x) for x in visits.values()) if visits else 0
        # transitions counts unique transitions = len(states); visits total may differ only on revisits
        summary_ok = (
            transitions == len(states)
            and coverage == len(set(seen))
            and missing_field == "none"
            and current == (seen[-1] if seen else "")
            and len(states) >= 9
        )
        summary_detail = (
            f"transitions={transitions} records={len(states)} coverage={coverage} "
            f"missing={missing_field} current={current}"
        )
    elif len(summaries) > 1:
        summary_detail = f"multiple summaries={len(summaries)}"
    report.add("state_summary_consistent", summary_ok, summary_detail, "state")
    return report


# ---------------------------------------------------------------------------
# Git claims audit (no checkout needed)
# ---------------------------------------------------------------------------
def git(repo: str, *args: str, check: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", repo, *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=check,
    )


def git_ref_exists(repo: str, ref: str) -> bool:
    return git(repo, "rev-parse", "--verify", "--quiet", ref).returncode == 0


def git_rev(repo: str, ref: str) -> str | None:
    proc = git(repo, "rev-parse", "--verify", "--quiet", ref)
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def git_show(repo: str, ref: str, path: str) -> str | None:
    proc = git(repo, "show", f"{ref}:{path}")
    if proc.returncode != 0:
        return None
    return proc.stdout


def git_ls_paths(repo: str, ref: str, prefix: str) -> list[str]:
    proc = git(repo, "ls-tree", "-r", "--name-only", ref, "--", prefix)
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def git_is_ancestor(repo: str, ancestor: str, descendant: str) -> bool:
    return git(repo, "merge-base", "--is-ancestor", ancestor, descendant).returncode == 0


def audit_claims(repo: str, ref: str, candidate_ref: str | None) -> AuditReport:
    """Evaluate the p85 p28_runtime blockers against a git ref."""
    report = AuditReport(mode="claims")
    sha = git_rev(repo, ref)
    report.inputs["repo"] = str(Path(repo).resolve())
    report.inputs["ref"] = ref
    report.inputs["sha"] = sha
    if sha is None:
        report.add("ref_exists", False, f"cannot resolve ref {ref}", "claims")
        return report
    report.add("ref_exists", True, f"{ref} -> {sha}", "claims")

    # p85 blocker 1: WIP owner branch, no owner report.
    report_text = git_show(repo, ref, "reports/tasks/p28.md")
    report_present = report_text is not None and len(report_text.encode("utf-8")) >= 900
    report.add(
        "p85_claim_report_missing",
        not report_present,
        "CLAIM HOLDS: reports/tasks/p28.md absent or <900B" if not report_present
        else f"CLAIM RESOLVED: owner report present ({len(report_text.encode('utf-8'))}B)",
        "claims",
    )

    # p85 blocker 2: ps4_entry.cpp does not wire RuntimeEngine / real flow.
    entry_raw = git_show(repo, ref, "src/ps4_app/ps4_entry.cpp")
    entry = strip_cpp_comments(entry_raw or "")
    engine_hook = bool(re.search(r"RuntimeEngine|runtime_engine\.h|RuntimeSession|run_runtime_engine", entry))
    telemetry_hook = bool(re.search(r"attachTelemetry|stateTelemetry|bindTelemetry|RuntimeStateTelemetry", entry))
    finish_hook = bool(re.search(r"\.finish\s*\(|finishStateTelemetry", entry))
    entry_wired = engine_hook and telemetry_hook and finish_hook
    report.add(
        "p85_claim_entry_wires_engine",
        not entry_wired,
        ("CLAIM HOLDS: ps4_entry.cpp lacks RuntimeEngine/telemetry binding (legacy shell)"
         if not entry_wired else "CLAIM RESOLVED: ps4_entry.cpp wires RuntimeEngine + telemetry + finish"),
        "claims",
    )

    # p85 blocker 3: no runtime_engine.* and no docs/ps4/runtime_entry_v2.md.
    eng_h = git_show(repo, ref, "src/ps4_app/runtime_engine.h") is not None
    eng_cpp = git_show(repo, ref, "src/ps4_app/runtime_engine.cpp") is not None
    report.add(
        "p85_claim_no_runtime_engine",
        not (eng_h and eng_cpp),
        f"CLAIM {'HOLDS' if not (eng_h and eng_cpp) else 'RESOLVED'}: runtime_engine.h={eng_h} runtime_engine.cpp={eng_cpp}",
        "claims",
    )
    doc = git_show(repo, ref, "docs/ps4/runtime_entry_v2.md")
    report.add(
        "p85_claim_no_runtime_entry_v2_doc",
        doc is None or len(doc.encode("utf-8")) < 1500,
        f"CLAIM {'HOLDS' if doc is None or len(doc.encode('utf-8')) < 1500 else 'RESOLVED'}: "
        f"docs/ps4/runtime_entry_v2.md={'absent' if doc is None else str(len(doc.encode('utf-8'))) + 'B'}",
        "claims",
    )

    # p85 blocker 4: agent-9 host test exists only on helper branch / not integrated.
    a9_sha = git_rev(repo, "origin/agent-9/help-p28") or git_rev(repo, "agent-9/help-p28")
    a9_test_in_ref = git_show(repo, ref, "tests/ps4_app/test_runtime_real_flow.cpp") is not None
    a9_ancestor = bool(a9_sha) and git_is_ancestor(repo, a9_sha, ref)
    integrated = a9_test_in_ref or a9_ancestor
    report.add(
        "p85_claim_a9_not_integrated",
        not integrated,
        f"CLAIM {'HOLDS' if not integrated else 'RESOLVED'}: a9_test_file={a9_test_in_ref} "
        f"a9_tip={a9_sha[:10] if a9_sha else 'unresolved'} ancestor={a9_ancestor}",
        "claims",
    )

    # p85 note: owner-only modules absent from candidate (p85) tree.
    modules = [
        "src/ps4_app/runtime_state_telemetry.cpp",
        "src/ps4_app/runtime_state_telemetry.h",
        "src/runtime/bcs_runtime.cpp",
        "src/runtime/bcs_runtime.h",
        "src/ps4_app/replay_runtime_input.cpp",
        "src/ps4_app/replay_runtime_input.hpp",
    ]
    owner_has = [m for m in modules if git_show(repo, ref, m) is not None]
    report.data["owner_ref_modules_present"] = owner_has
    if candidate_ref:
        cand_sha = git_rev(repo, candidate_ref)
        report.inputs["candidate_ref"] = candidate_ref
        report.inputs["candidate_sha"] = cand_sha
        if cand_sha is None:
            report.add("candidate_ref_exists", False, f"cannot resolve candidate ref {candidate_ref}", "claims")
        else:
            report.add("candidate_ref_exists", True, f"{candidate_ref} -> {cand_sha}", "claims")
            cand_has = [m for m in modules if git_show(repo, candidate_ref, m) is not None]
            report.data["candidate_modules_present"] = cand_has
            report.add(
                "p85_claim_modules_absent_from_candidate",
                not cand_has,
                f"CLAIM {'HOLDS' if not cand_has else 'RESOLVED'}: candidate has {len(cand_has)}/{len(modules)} p28 modules",
                "claims",
            )
            # Explicit integration checks for helper branches when present.
            for helper in ("origin/agent-9/help-p28", "origin/agent-24/help-p28"):
                hsha = git_rev(repo, helper)
                if hsha:
                    report.data.setdefault("helper_ancestry", {})[helper] = git_is_ancestor(repo, hsha, candidate_ref)
    report.data["owner_tip"] = sha
    return report


def merge_reports(reports: Sequence[AuditReport], mode: str) -> AuditReport:
    merged = AuditReport(mode=mode)
    for rep in reports:
        merged.inputs.update(rep.inputs)
        merged.checks.extend(rep.checks)
        merged.data.update(rep.data)
    return merged


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def summary_lines(report: AuditReport) -> list[str]:
    status = "PASS" if report.ok else "FAIL"
    lines = [f"[{report.mode}] {status}: {report.passed}/{report.total} checks passed"]
    for c in report.checks:
        if not c.ok:
            lines.append(f"  [FAIL] {c.id} -- {c.detail}")
    return lines


def cmd_source(args: argparse.Namespace) -> int:
    report = audit_source(Path(args.repo_root))
    write_json(args.out, report, summary_lines(report))
    return fail_exit(report)


def cmd_elf(args: argparse.Namespace) -> int:
    report = audit_elf(Path(args.elf))
    write_json(args.out, report, summary_lines(report))
    return fail_exit(report)


def cmd_state(args: argparse.Namespace) -> int:
    report = audit_state_log(Path(args.log))
    write_json(args.out, report, summary_lines(report))
    return fail_exit(report)


def cmd_claims(args: argparse.Namespace) -> int:
    report = audit_claims(args.repo, args.ref, args.candidate_ref)
    write_json(args.out, report, summary_lines(report))
    return fail_exit(report)


def cmd_verify(args: argparse.Namespace) -> int:
    root = Path(args.repo_root)
    reports = [audit_source(root)]
    if args.elf:
        reports.append(audit_elf(Path(args.elf)))
    if args.log:
        reports.append(audit_state_log(Path(args.log)))
    if args.ref and args.repo:
        claims = audit_claims(args.repo, args.ref, args.candidate_ref)
        # In verify mode, claims are informational only: the pass/fail verdict
        # must come from the actual candidate tree, not from whether old p85
        # blockers still hold. Record them in data.
        reports[0].data["p85_claims"] = claims.to_dict()
    merged = merge_reports(reports, "verify")
    write_json(args.out, merged, summary_lines(merged))
    return fail_exit(merged)


def cmd_all(args: argparse.Namespace) -> int:
    reports = [audit_claims(args.repo, args.ref, args.candidate_ref)]
    if args.elf:
        reports.append(audit_elf(Path(args.elf)))
    if args.log:
        reports.append(audit_state_log(Path(args.log)))
    merged = merge_reports(reports, "all")
    write_json(args.out, merged, summary_lines(merged))
    return fail_exit(merged)


def cmd_selftest(_args: argparse.Namespace) -> int:
    test_path = Path(__file__).with_name("test_audit_p28_runtime.py")
    if not test_path.is_file():
        print(f"error: missing unit test {test_path}", file=sys.stderr)
        return 1
    proc = subprocess.run([sys.executable, str(test_path)], cwd=str(test_path.parent))
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Independent reviewer audit for p28 PS4 real-runtime entry",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("claims", help="evaluate p85 p28 blockers against git refs")
    p.add_argument("--repo", required=True)
    p.add_argument("--ref", required=True)
    p.add_argument("--candidate-ref", default=None)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_claims)

    p = sub.add_parser("source", help="source/docs/tests audit of a working tree")
    p.add_argument("--repo-root", required=True)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_source)

    p = sub.add_parser("elf", help="ELF64 audit of the PS4 ELF")
    p.add_argument("--elf", required=True)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_elf)

    p = sub.add_parser("state", help="STATE telemetry log audit")
    p.add_argument("--log", required=True)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_state)

    p = sub.add_parser("verify", help="source + elf + state verification")
    p.add_argument("--repo-root", required=True)
    p.add_argument("--elf", default=None)
    p.add_argument("--log", default=None)
    p.add_argument("--repo", default=None)
    p.add_argument("--ref", default=None)
    p.add_argument("--candidate-ref", default=None)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("all", help="claims + optional elf/state without checkout")
    p.add_argument("--repo", required=True)
    p.add_argument("--ref", required=True)
    p.add_argument("--candidate-ref", default=None)
    p.add_argument("--elf", default=None)
    p.add_argument("--log", default=None)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_all)

    p = sub.add_parser("selftest", help="run unit tests")
    p.set_defaults(func=cmd_selftest)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        return int(args.func(args))
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
