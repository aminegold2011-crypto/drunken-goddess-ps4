#!/usr/bin/env python3
"""Unit tests for the independent p28 reviewer audit (agent-2).

Synthetic trees, ELF64 images, telemetry logs and git repositories; no
toolchain, no network, stdlib only.  Run:
    python tools/ps4/p28/agent2/test_audit_p28_runtime.py
"""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_p28_runtime as audit  # noqa: E402


STATES = ["Boot", "Title", "Menu", "Bar", "Search", "Result", "Pause", "Settings", "SaveLoad"]
RECORDS = ["boot", "title", "menu", "bar", "search", "result", "pause", "settings", "save_load"]


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def make_good_tree(root: Path) -> None:
    # Entry: wires RuntimeEngine + state telemetry + finish, no facade.run.
    write(
        root / "src/ps4_app/ps4_entry.cpp",
        """#include "ps4_app/runtime_engine.h"
#include "ps4_app/runtime_state_telemetry.h"
#include "ps4_app/ps4_runtime_ports.h"
int main() {
  dg::ps4app::RuntimeStateTelemetry state_telemetry(&telemetry);
  dg::ps4app::RuntimeEngine engine(ports);
  ports.attachTelemetry(&state_telemetry);
  bool ok = engine.start();
  if (ok) { engine.tick(0.016); }
  state_telemetry.finish();
  return ok ? 0 : 1;
}
""",
    )
    # Engine: drivers + all nine states + subsystem tokens + advance + placeholder-free.
    enters = "\n".join(
        f"    case {i}: state_telemetry_->enter(RuntimeFlowState::{st}, \"trigger\", \"detail\", frame_); break;"
        for i, st in enumerate(STATES)
    )
    write(
        root / "src/ps4_app/runtime_engine.h",
        """#pragma once
namespace dg::ps4app {
class RuntimeEngine {
 public:
  bool start();
  void tick(double dt);
 private:
  void enterForState(int s);
};
}
""",
    )
    write(
        root / "src/ps4_app/runtime_engine.cpp",
        f"""#include "ps4_app/runtime_engine.h"
#include "ps4_app/runtime_state_telemetry.h"
#include "runtime/runtime_app.h"
#include "bootslice/boot_slice.h"
#include "gameplay/main_game_session.h"
#include "gameplay/search_runtime.h"
#include "ui/flow/ui_flow_runtime.h"
#include "ui/runtime/ui_catalog.h"
#include "event_runtime/event_runtime.h"
#include "render/renderer.h"
#include "audio/ps4_audio_runtime.hpp"
#include "input/runtime_input.hpp"
#include "runtime/video_service.h"
#include "persistence/service.hpp"
#include "assets/asset_registry.h"

namespace dg::ps4app {{
void RuntimeEngine::enterForState(int s) {{
  switch (s) {{
{enters}
  }}
}}
bool RuntimeEngine::start() {{
  dg::app::run_runtime_session(options_);
  BootFlow boot_flow_;
  boot_flow_.start();
  return true;
}}
void RuntimeEngine::tick(double dt) {{
  dt_ += dt;
  MainGameSession main_game_session_;
  SearchRuntime search_;
  UiFlowRuntime ui_flow_;
  RealScreenRenderer renderer_;
  EventRuntime events_;
  VideoService video_;
  main_game_session_.update(dt);
  ui_flow_.tick(dt);
  renderer_.render();
  events_.poll();
  video_.update(dt);
}}
}}
""",
    )
    write(
        root / "src/ps4_app/ps4_runtime_ports.cpp",
        """#include "ps4_app/runtime_engine.h"
void attach() { overlay_callback = [](){ renderUi(); }; }
void drive() { engine.tick(0.016); }
// previously submitted Color::black() only
""",
    )
    write(
        root / "docs/ps4/runtime_entry_v2.md",
        """# p28 runtime entry v2

ps4_entry drives the real runtime through all nine states:
boot, title, menu, bar, search, result, pause, settings, save_load.

Build: the ELF is built with GNM enabled and GNM 2D/3D renderer.
Host tests cover boot and save/load flow.
Hardware console run remains PENDING (no console available).
""" + ("detailed evidence paragraph. " * 80),
    )
    write(
        root / "tests/ps4_app/test_runtime_engine.cpp",
        """#include "ps4_app/runtime_engine.h"
#include "ps4_app/runtime_state_telemetry.h"
using dg::ps4app::RuntimeFlowState;
int states() {
  return (int)RuntimeFlowState::Boot + (int)RuntimeFlowState::Title +
         (int)RuntimeFlowState::Menu + (int)RuntimeFlowState::Bar +
         (int)RuntimeFlowState::Search + (int)RuntimeFlowState::Result +
         (int)RuntimeFlowState::Pause + (int)RuntimeFlowState::Settings +
         (int)RuntimeFlowState::SaveLoad;
}
int main() { dg::ps4app::RuntimeEngine engine; return states(); }
""",
    )
    write(
        root / "tests/ps4_app/CMakeLists.txt",
        """add_executable(dg_ps4_runtime_engine_tests test_runtime_engine.cpp)
add_test(NAME dg_ps4_runtime_engine_tests COMMAND dg_ps4_runtime_engine_tests)
add_executable(dg_ps4_runtime_real_flow_tests test_runtime_real_flow.cpp)
add_test(NAME dg_ps4_runtime_real_flow_tests COMMAND dg_ps4_runtime_real_flow_tests)
""",
    )
    write(
        root / "tests/ps4_app/test_runtime_real_flow.cpp",
        """#include "gameplay/main_game_session.h"
int main() { return 0; }
""",
    )
    write(
        root / "reports/tasks/p28.md",
        "# p28\n## Summary\n" + ("summary text. " * 80) + "\n## Findings\nfindings\n## Changes\nchanges\n"
        "## Verification\nverification\n## Handoff / Next steps\nhandoff\n",
    )


def make_shell_tree(root: Path) -> None:
    write(
        root / "src/ps4_app/ps4_entry.cpp",
        """#include "ps4_app/runtime_facade.h"
int main() { facade.run(options, ports, &error); return 0; }
""",
    )
    write(
        root / "src/ps4_app/ps4_runtime_ports.cpp",
        """void step() { renderer.beginFrame(dg::render::Color::black(), &e); renderer.endFrame(&e); }
""",
    )
    write(root / "tests/ps4_app/CMakeLists.txt", "add_executable(dg_ps4_app_tests test_runtime_facade.cpp)\n")
    write(root / "tests/ps4_app/test_runtime_facade.cpp", "int main() { return 0; }\n")


def set_checks(report: audit.AuditReport) -> dict[str, bool]:
    return {c.id: c.ok for c in report.checks}


def build_elf(
    defined_funcs: dict[str, int] | None = None,
    undefined: list[str] | None = None,
    needed: list[str] | None = None,
    e_type: int = 3,
    e_machine: int = 62,
    entry: int = 0x1000,
) -> bytes:
    """Builds a minimal valid little-endian ELF64 with symtab/dynsym/dynamic."""
    defined_funcs = defined_funcs if defined_funcs is not None else {"main": 0x1000}
    undefined = undefined if undefined is not None else []
    needed = needed if needed is not None else []

    def cstr_table(items: list[str]) -> tuple[bytes, dict[str, int]]:
        blob = bytearray(b"\x00")
        offs: dict[str, int] = {}
        for item in items:
            if item not in offs:
                offs[item] = len(blob)
                blob.extend(item.encode() + b"\x00")
        return bytes(blob), offs

    def symtab_bytes(symbols: list[tuple[str, int, int, int]]) -> tuple[bytes, bytes]:
        # symbols: (name, info, shndx, value)
        names = [s[0] for s in symbols if s[0]]
        strtab, offs = cstr_table(names)
        out = bytearray()
        out.extend(struct.pack("<IBBHQQ", 0, 0, 0, 0, 0, 0))
        for name, info, shndx, value in symbols:
            out.extend(struct.pack("<IBBHQQ", offs.get(name, 0), info, 0, shndx, value, 16))
        return bytes(out), strtab

    funcs = [("", 0, 0, 0)] + [(n, (1 << 4) | 2, 1, v) for n, v in defined_funcs.items()]
    undefs = [("", 0, 0, 0)] + [(n, (1 << 4) | 2, 0, 0) for n in undefined]
    symtab, strtab = symtab_bytes(funcs)
    dynsym, dynstr = symtab_bytes(undefs)
    dynstr_names = [n for n in needed]
    needed_blob, needed_offs = cstr_table(dynstr_names)
    # Rebuild dynsym against a combined dynstr (symbols first + needed names).
    all_dyn_names = [n for n in undefined if n] + [n for n in needed if n not in undefined]
    combined_dynstr, comb_offs = cstr_table(all_dyn_names)
    dynsym = bytearray(struct.pack("<IBBHQQ", 0, 0, 0, 0, 0, 0))
    for n in undefined:
        dynsym.extend(struct.pack("<IBBHQQ", comb_offs[n], (1 << 4) | 2, 0, 0, 0, 16))
    dynsym = bytes(dynsym)
    dyn = bytearray()
    for n in needed:
        dyn.extend(struct.pack("<qQ", 1, comb_offs[n]))  # DT_NEEDED
    dyn.extend(struct.pack("<qQ", 0, 0))  # DT_NULL

    shstr_names = ["", ".dynstr", ".dynsym", ".dynamic", ".symtab", ".strtab", ".text"]
    shstr, shstr_offs = cstr_table(shstr_names)

    sections = [
        # (name, type, flags, addr, data, link, info, align, entsize)
        ("", 0, 0, 0, b"", 0, 0, 0, 0),
        (".dynstr", 3, 0, 0, combined_dynstr, 0, 0, 1, 0),
        (".dynsym", 11, 0, 0, dynsym, 1, 1, 8, 24),
        (".dynamic", 6, 0, 0, bytes(dyn), 1, 0, 8, 16),
        (".symtab", 2, 0, 0, symtab, 5, 1, 8, 24),
        (".strtab", 3, 0, 0, strtab, 0, 0, 1, 0),
        (".text", 1, 6, 0x1000, b"\x90" * 16, 0, 0, 16, 0),
        (".shstrtab", 3, 0, 0, shstr, 0, 0, 1, 0),
    ]
    shstrtab_index = len(sections) - 1
    # Header 64 bytes, then section data aligned to 8, then section headers.
    blob = bytearray(64)
    offsets: list[int] = []
    for idx, (name, stype, flags, addr, data, link, info, align, entsize) in enumerate(sections):
        if idx == 0:
            offsets.append(0)
            continue
        while len(blob) % (align or 1):
            blob.append(0)
        offsets.append(len(blob))
        blob.extend(data)
    while len(blob) % 8:
        blob.append(0)
    shoff = len(blob)
    for idx, (name, stype, flags, addr, data, link, info, align, entsize) in enumerate(sections):
        name_off = shstr_offs.get(name, 0)
        blob.extend(
            struct.pack(
                "<IIQQQQIIQQ", name_off, stype, flags, addr, offsets[idx], len(data),
                link, info, align or 1, entsize,
            )
        )
    # ELF header
    e_ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
    struct.pack_into(
        "<16sHHIQQQIHHHHHH", blob, 0,
        e_ident, e_type, e_machine, 1, entry, 0, shoff, 0, 64, 0, 0, 64, len(sections), shstrtab_index,
    )
    return bytes(blob)


GOOD_FUNCS = {
    "main": 0x1000,
    "createPs4GcmBackend": 0x1100,
    "_ZN2dg6render10Ps4GnmBackend4initEv": 0x1200,
    "_ZN2dg6render11Ps4GnmDevice4initEv": 0x1210,
    "_ZN2dg3app13MainGameSession6updateEd": 0x1300,
    "_ZN2dg3app13SearchRuntime5startEv": 0x1310,
    "_ZN2dg6ps4app13RuntimeEngine4tickEd": 0x1320,
    "_ZN2dg6ps4app21RuntimeStateTelemetry5enterENS0_16RuntimeFlowStateE": 0x1330,
    "_ZN2dg6riv11BootFlowRunEv": 0x1340,
    "_ZN2dg3app15UiFlowRuntime4tickEd": 0x1350,
    "_ZN2dg3app18RealScreenRenderer6renderEv": 0x1360,
    "_ZN2dg6events12EventRuntime4pollEv": 0x1370,
    "_ZN2dg11persistence16PersistenceService4loadEv": 0x1380,
    "_ZN2dg6render10VideoService6updateEd": 0x1390,
    "_ZN2dg5audio16Ps4AudioRuntime5startEv": 0x13a0,
    "_ZN2dg5input12RuntimeInput4pollEv": 0x13b0,
    "_ZN2dg6assets13AssetRegistry5mountEv": 0x13c0,
    "_ZN2dg5video16Ps4VideoPresenter7presentEv": 0x13d0,
    "_ZN2dg5video20Ps4VideoPresentation4tickEd": 0x13e0,
}
GOOD_UNDEF = [
    "sceGnmSubmitAndFlipCommandBuffers",
    "sceGnmSubmitDone",
    "sceGnmFlushGarlic",
    "sceGnmDrawIndex",
    "sceAudioOutOutput",
    "scePadReadState",
    "sceUserServiceGetInitialUser",
    "sceVideoOutSubmitFlip",
]


def make_good_elf() -> bytes:
    return build_elf(GOOD_FUNCS, GOOD_UNDEF, list(audit.PS4_NEEDED))


def make_state_log(order: list[str] | None = None, summary_override: str | None = None) -> str:
    order = order if order is not None else RECORDS
    lines: list[str] = []
    prev = "none"
    for i, name in enumerate(order, start=1):
        frame = (i - 1) * 10
        elapsed = (i - 1) * 100
        dwell = 0 if i == 1 else 100
        lines.append(
            f"2026-12-30T00:00:{i:02d}Z [INFO] telemetry: STATE seq={i} name={name} prev={prev} "
            f"trigger=unit detail=agent2 frame={frame} elapsed_ms={elapsed} dwell_ms={dwell} "
            f"visits=1 coverage={i}/9"
        )
        prev = name
    lines.append(
        "2026-12-30T00:00:20Z [INFO] telemetry: STATE_SUMMARY transitions=9 coverage=9/9 "
        "missing=none current=save_load elapsed_ms=900 "
        "visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,pause:1,settings:1,save_load:1"
    )
    if summary_override is not None:
        lines[-1] = summary_override
    return "\n".join(lines) + "\n"


class SourceAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="p28_audit_src_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_good_tree_passes_all_checks(self) -> None:
        make_good_tree(self.tmp)
        report = audit.audit_source(self.tmp)
        checks = set_checks(report)
        failed = [c.id for c in report.checks if not c.ok]
        self.assertTrue(report.ok, f"failed: {failed}")
        self.assertEqual(len(report.checks), 14)
        self.assertTrue(checks["no_black_frame_shell"])
        # no Color::black marker at all -> passes; explicit marker tests below

    def test_shell_tree_fails_entry_flow_docs_tests(self) -> None:
        make_shell_tree(self.tmp)
        report = audit.audit_source(self.tmp)
        checks = set_checks(report)
        self.assertFalse(checks["entry_real_engine_hook"])
        self.assertFalse(checks["engine_driver_present"])
        self.assertFalse(checks["flow_states_entered_in_flow_code"])
        self.assertFalse(checks["all_subsystems_wired"])
        self.assertFalse(checks["overlay_ui_rendered"])
        self.assertFalse(checks["engine_frame_advance"])
        self.assertFalse(checks["runtime_engine_files"])
        self.assertFalse(checks["runtime_entry_v2_doc"])
        self.assertFalse(checks["host_flow_tests"])
        self.assertFalse(checks["owner_report_present"])
        self.assertFalse(checks["no_black_frame_shell"])  # black frame without real drive
        # Telemetry finish absent in entry shell
        self.assertFalse(checks["telemetry_finished_before_shutdown"])

    def test_placeholder_marker_in_engine_fails(self) -> None:
        make_good_tree(self.tmp)
        p = self.tmp / "src/ps4_app/runtime_engine.cpp"
        p.write_text(p.read_text(encoding="utf-8") + "\nint placeholder_counter() { return 0; }\n", encoding="utf-8")
        report = audit.audit_source(self.tmp)
        self.assertFalse(set_checks(report)["no_placeholder_markers"])

    def test_placeholder_only_in_comment_is_ignored(self) -> None:
        make_good_tree(self.tmp)
        p = self.tmp / "src/ps4_app/runtime_engine.cpp"
        p.write_text(p.read_text(encoding="utf-8") + "\n// TODO future work, placeholder note only\n", encoding="utf-8")
        report = audit.audit_source(self.tmp)
        self.assertTrue(set_checks(report)["no_placeholder_markers"])

    def test_black_frame_shell_marker_without_engine_drive_fails(self) -> None:
        make_good_tree(self.tmp)
        write(
            self.tmp / "src/ps4_app/ps4_runtime_ports.cpp",
            "void step(){ renderer.beginFrame(dg::render::Color::black(), &e); renderer.endFrame(&e); }\n",
        )
        report = audit.audit_source(self.tmp)
        self.assertFalse(set_checks(report)["no_black_frame_shell"])

    def test_black_frame_clear_with_engine_drive_passes(self) -> None:
        make_good_tree(self.tmp)
        write(
            self.tmp / "src/ps4_app/ps4_runtime_ports.cpp",
            "void step(){ renderer.beginFrame(dg::render::Color::black(), &e); overlay_callback(); engine.tick(dt); renderer.endFrame(&e); }\n",
        )
        report = audit.audit_source(self.tmp)
        self.assertTrue(set_checks(report)["no_black_frame_shell"])

    def test_missing_one_state_fails(self) -> None:
        make_good_tree(self.tmp)
        p = self.tmp / "src/ps4_app/runtime_engine.cpp"
        p.write_text(p.read_text(encoding="utf-8").replace("RuntimeFlowState::Settings", "RuntimeFlowState::Paused", 1), encoding="utf-8")
        report = audit.audit_source(self.tmp)
        self.assertFalse(set_checks(report)["flow_states_entered_in_flow_code"])

    def test_strip_cpp_comments_preserves_strings(self) -> None:
        src = 'const char* x = "http://a//b"; // comment\n/* block */ int y = 1;'
        out = audit.strip_cpp_comments(src)
        self.assertIn('"http://a//b"', out)
        self.assertNotIn("comment", out)
        self.assertNotIn("block", out)
        self.assertIn("int y = 1;", out)


class ElfAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="p28_audit_elf_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_good_elf_passes_all(self) -> None:
        p = self.tmp / "good.elf"
        p.write_bytes(make_good_elf())
        report = audit.audit_elf(p)
        self.assertTrue(report.ok, [c for c in report.checks if not c.ok])
        self.assertEqual(len(report.checks), 7)

    def test_missing_gnm_lib_fails_needed(self) -> None:
        p = self.tmp / "bad.elf"
        needed = [n for n in audit.PS4_NEEDED if n != "libSceGnmDriver.so"] + ["libc.so.6"]
        p.write_bytes(build_elf(GOOD_FUNCS, GOOD_UNDEF, needed))
        report = audit.audit_elf(p)
        self.assertFalse(set_checks(report)["ps4_dt_needed"])

    def test_missing_real_flow_symbols_fails(self) -> None:
        p = self.tmp / "shell.elf"
        funcs = {k: v for k, v in GOOD_FUNCS.items() if "BootFlow" not in k and "MainGameSession" not in k}
        p.write_bytes(build_elf(funcs, GOOD_UNDEF, list(audit.PS4_NEEDED)))
        report = audit.audit_elf(p)
        self.assertFalse(set_checks(report)["real_flow_symbols"])

    def test_missing_main_and_gnm_imports_fail(self) -> None:
        p = self.tmp / "nom.elf"
        funcs = {k: v for k, v in GOOD_FUNCS.items() if k != "main"}
        p.write_bytes(build_elf(funcs, ["sceAudioOutOutput"], list(audit.PS4_NEEDED)))
        report = audit.audit_elf(p)
        checks = set_checks(report)
        self.assertFalse(checks["main_defined"])
        self.assertFalse(checks["ps4_service_imports"])

    def test_not_an_elf_is_reported(self) -> None:
        p = self.tmp / "junk.bin"
        p.write_bytes(b"nope")
        report = audit.audit_elf(p)
        self.assertFalse(report.ok)
        self.assertFalse(set_checks(report)["elf_parse"])


class StateAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="p28_audit_state_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _audit(self, text: str) -> audit.AuditReport:
        p = self.tmp / "telemetry.log"
        p.write_text(text, encoding="utf-8")
        return audit.audit_state_log(p)

    def test_good_log_passes_all(self) -> None:
        report = self._audit(make_state_log())
        self.assertTrue(report.ok, [c for c in report.checks if not c.ok])
        self.assertEqual(len(report.checks), 5)

    def test_out_of_order_fails(self) -> None:
        order = list(RECORDS)
        order[1], order[2] = order[2], order[1]
        report = self._audit(make_state_log(order=order))
        self.assertFalse(set_checks(report)["state_order_boot_title_first"])

    def test_missing_state_fails_coverage(self) -> None:
        report = self._audit(make_state_log(order=RECORDS[:-1]))
        self.assertFalse(set_checks(report)["state_coverage_9_of_9"])

    def test_bad_summary_fails(self) -> None:
        bad = (
            "2026-12-30T00:00:20Z [INFO] telemetry: STATE_SUMMARY transitions=9 coverage=8/9 "
            "missing=settings current=save_load elapsed_ms=900 visits=x"
        )
        report = self._audit(make_state_log(summary_override=bad))
        self.assertFalse(set_checks(report)["state_summary_consistent"])

    def test_duplicate_state_fails_sequence(self) -> None:
        order = list(RECORDS)
        order.append("bar")
        report = self._audit(make_state_log(order=order))
        self.assertFalse(set_checks(report)["state_sequence_consistent"])


class ClaimsAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="p28_audit_git_"))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self._git("init", "-q")
        self._git("config", "user.email", "agent2@test.local")
        self._git("config", "user.name", "agent2")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _git(self, *args: str) -> str:
        proc = subprocess.run(
            ["git", "-C", str(self.repo), *args], capture_output=True, text=True, check=True
        )
        return proc.stdout.strip()

    def _commit_all(self, msg: str) -> str:
        self._git("add", "-A")
        self._git("commit", "-q", "-m", msg)
        return self._git("rev-parse", "HEAD")

    def test_p85_claims_hold_on_wip_then_resolve(self) -> None:
        write(self.repo / "src/ps4_app/ps4_entry.cpp", "int main(){ facade.run(); }\n")
        base = self._commit_all("wip")
        claims = audit.audit_claims(str(self.repo), base, base)
        detail = {c.id: c for c in claims.checks}
        # On the WIP tree every p85 blocker claim holds -> every *claim* check passes.
        self.assertTrue(detail["p85_claim_report_missing"].ok)
        self.assertTrue(detail["p85_claim_entry_wires_engine"].ok)
        self.assertTrue(detail["p85_claim_no_runtime_engine"].ok)
        self.assertTrue(detail["p85_claim_no_runtime_entry_v2_doc"].ok)
        self.assertTrue(detail["p85_claim_a9_not_integrated"].ok)
        self.assertTrue(detail["p85_claim_modules_absent_from_candidate"].ok)

        # Now create the fixed tree.
        make_good_tree(self.repo)
        fixed = self._commit_all("fix p28")
        claims2 = audit.audit_claims(str(self.repo), fixed, base)
        d2 = {c.id: c for c in claims2.checks}
        self.assertFalse(d2["p85_claim_report_missing"].ok)
        self.assertFalse(d2["p85_claim_entry_wires_engine"].ok)
        self.assertFalse(d2["p85_claim_no_runtime_engine"].ok)
        self.assertFalse(d2["p85_claim_no_runtime_entry_v2_doc"].ok)
        # candidate is still the old WIP base -> modules absent holds
        self.assertTrue(d2["p85_claim_modules_absent_from_candidate"].ok)

    def test_cli_exit_codes_and_json(self) -> None:
        make_good_tree(self.repo)
        self._commit_all("good")
        out = self.tmp / "out.json"
        tool = HERE / "audit_p28_runtime.py"
        proc = subprocess.run(
            [sys.executable, str(tool), "source", "--repo-root", str(self.repo), "--out", str(out)],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], audit.SCHEMA)
        self.assertEqual(payload["status"], "PASS")
        self.assertEqual(payload["total"], 14)

        bad = self.tmp / "bad"
        make_shell_tree(bad)
        proc = subprocess.run(
            [sys.executable, str(tool), "source", "--repo-root", str(bad), "--out", str(out)],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)
