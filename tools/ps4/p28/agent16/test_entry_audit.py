#!/usr/bin/env python3
"""Unit tests for the strict agent-16 p28 entry acceptance audit.

Run: python tools/ps4/p28/agent16/test_entry_audit.py
Stdlib unittest only; builds synthetic source trees, telemetry logs and ELF64
files in a temporary directory (no toolchain/network required).
"""

from __future__ import annotations

import struct
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entry_audit as audit  # noqa: E402


# ---------------------------------------------------------------------------
# Synthetic fixtures
# ---------------------------------------------------------------------------


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text), encoding="utf-8")


GOOD_ENTRY = r"""
#include "ps4_app/runtime_engine.h"
#include "ps4_app/ps4_runtime_ports.h"
#include "core/app_telemetry.h"

int main(int argc, char** argv) {
  dg::core::AppTelemetry telemetry;
  dg::ps4app::Ps4RuntimeConfig config;
  config.overlay_callback = [&engine](dg::render::Renderer& renderer,
                                      const dg::render::ps4::Ps4VideoPresentContext& ctx,
                                      std::string* error) {
    return engine.renderOverlay(renderer, ctx, error);
  };
  dg::ps4app::Ps4RuntimePorts ports(std::move(config));
  ports.attachTelemetry(&telemetry);
  dg::ps4app::RuntimeEngine engine(ports);
  engine.start();
  while (!ports.exitRequested()) {
    const double dt = ports.beginFrame();
    engine.tick(dt);
    ports.stepFrame(dt);
  }
  ports.finishStateTelemetry(ports.framesStepped());
  telemetry.shutdown();
  return 0;
}
"""

GOOD_ENGINE = r"""
#include "ps4_app/runtime_engine.h"
#include "gameplay/boot_sequence.h"
#include "gameplay/main_game_session.h"
#include "gameplay/search_runtime.h"
#include "story/event_runtime.h"
#include "ui/ui_flow_runtime.h"
#include "ui/real_screen_renderer.h"
#include "persistence/service.h"
#include "assets/asset_registry.h"
#include "video/video_service.h"
#include "audio/ps4_audio_runtime.h"
#include "input/runtime_input.h"
#include "render/renderer.h"

namespace dg::ps4app {
void RuntimeEngine::start() {
  ports_.stateTelemetry().enter(RuntimeFlowState::Boot, "boot_start", "boot_slice", frame_);
}
void RuntimeEngine::tick(double dt) {
  boot_.update(dt);
  if (boot_.reachedTitle()) {
    ports_.stateTelemetry().enter(RuntimeFlowState::Title, "boot_done", "title", frame_);
  }
  if (titleAction_ == TitleAction::Start) {
    ports_.stateTelemetry().enter(RuntimeFlowState::Menu, "title_start", "menu", frame_);
  }
  if (menuAction_ == MenuAction::NewGame) {
    ports_.stateTelemetry().enter(RuntimeFlowState::Menu, "difficulty", "menu", frame_);
    ports_.stateTelemetry().enter(RuntimeFlowState::Bar, "game_start", "bar", frame_);
  }
  if (bar_.enteredSearch()) {
    ports_.stateTelemetry().enter(RuntimeFlowState::Search, "bar_search", "search", frame_);
  }
  if (search_.resultReady()) {
    ports_.stateTelemetry().enter(RuntimeFlowState::Result, "search_result", "result", frame_);
  }
  if (game_.paused()) {
    ports_.stateTelemetry().enter(RuntimeFlowState::Pause, "pause_open", "pause", frame_);
    ports_.stateTelemetry().enter(RuntimeFlowState::Settings, "pause_settings", "settings", frame_);
  }
  if (save_.requested()) {
    ports_.stateTelemetry().enter(RuntimeFlowState::SaveLoad, "save_slot", "save", frame_);
  }
  session_.update(dt);
  search_.tick(dt);
  event_runtime_.tick(dt);
  ui_.update(dt);
  video_.update(dt);
  audio_.mix(dt);
  input_.poll();
  renderer_.beginFrame(dg::render::Color::black(), nullptr);
}
bool RuntimeEngine::renderOverlay(dg::render::Renderer& renderer,
                                  const dg::render::ps4::Ps4VideoPresentContext& ctx,
                                  std::string* error) {
  ui_screen_.draw(renderer, ctx);
  return true;
}
}  // namespace dg::ps4app
"""

GOOD_TELEMETRY_H = r"""
#pragma once
namespace dg::ps4app {
enum class RuntimeFlowState { None = 0, Boot, Title, Menu, Bar, Search, Result, Pause, Settings, SaveLoad, Count };
class RuntimeStateTelemetry { public: bool enter(RuntimeFlowState, const char*, const char*, unsigned long long); };
}
"""


def make_good_tree(root: Path) -> None:
    write(root / "src/ps4_app/ps4_entry.cpp", GOOD_ENTRY)
    write(root / "src/ps4_app/runtime_engine.cpp", GOOD_ENGINE)
    write(root / "src/ps4_app/runtime_engine.h", "#pragma once\nnamespace dg::ps4app { class RuntimeEngine {}; }\n")
    write(root / "src/ps4_app/runtime_state_telemetry.h", GOOD_TELEMETRY_H)
    write(
        root / "src/ps4_app/runtime_state_telemetry.cpp",
        "// telemetry-only switch table; must NOT satisfy flow-code checks by itself\n"
        "const char* name(int s) { switch (s) {\n"
        "case 1: return \"RuntimeFlowState::Boot\"; case 2: return \"RuntimeFlowState::Title\";\n"
        "case 3: return \"RuntimeFlowState::Menu\"; case 4: return \"RuntimeFlowState::Bar\";\n"
        "case 5: return \"RuntimeFlowState::Search\"; case 6: return \"RuntimeFlowState::Result\";\n"
        "case 7: return \"RuntimeFlowState::Pause\"; case 8: return \"RuntimeFlowState::Settings\";\n"
        "case 9: return \"RuntimeFlowState::SaveLoad\"; } return \"\"; }\n",
    )
    write(
        root / "src/ps4_app/ps4_runtime_ports.cpp",
        "// ports reference the platform-side services\n"
        "// AssetRegistry, PersistenceService, VideoService, Ps4AudioRuntime, RuntimeInput, Renderer\n",
    )
    write(root / "tests/ps4_app/CMakeLists.txt", "add_executable(dg_ps4_runtime_engine_tests test_runtime_engine.cpp)\n")
    write(
        root / "tests/ps4_app/test_runtime_engine.cpp",
        "#include \"ps4_app/runtime_engine.h\"\n"
        "// drives RuntimeEngine through enter(RuntimeFlowState::Boot) ...\n"
        "void test() { enter(RuntimeFlowState::Boot); enter(RuntimeFlowState::Title); enter(RuntimeFlowState::Bar); }\n",
    )
    write(
        root / "tests/ps4_app/test_runtime_state_telemetry.cpp",
        "#include \"ps4_app/runtime_state_telemetry.h\"\n// telemetry observer test only\n",
    )
    doc_lines = [
        "# Runtime entry v2\n",
        "ps4_entry drives the real runtime engine through the full flow: "
        "Boot, Title, Menu, Bar, Search, Result, Pause, Settings, SaveLoad.\n",
        "The PS4 ELF builds with GNM ON through the runtime build script; host tests run via ctest.\n",
        "Remaining hardware items are PENDING (no console available); captured telemetry is host evidence only.\n",
    ]
    doc_lines.append(("Detailed subsystem wiring notes for render, audio, video, input, persistence and UI. " * 20) + "\n")
    write(root / "docs/ps4/runtime_entry_v2.md", "".join(doc_lines))


def state_line(seq: int, name: str, prev: str, visits: int, coverage: int, frame: int, elapsed: int) -> str:
    return (
        f"2026-12-30 00:00:00 [INFO] telemetry: STATE seq={seq} name={name} prev={prev} "
        f"trigger=t{seq} detail=d{seq} frame={frame} elapsed_ms={elapsed} dwell_ms=10 "
        f"visits={visits} coverage={coverage}/9"
    )


def make_good_log() -> str:
    flow = [
        ("boot", "none"),
        ("title", "boot"),
        ("menu", "title"),
        ("bar", "menu"),
        ("search", "bar"),
        ("result", "search"),
        ("pause", "result"),
        ("settings", "pause"),
        ("pause", "settings"),
        ("bar", "pause"),
        ("save_load", "bar"),
    ]
    visits: dict[str, int] = {}
    lines: list[str] = []
    for idx, (name, prev) in enumerate(flow, 1):
        visits[name] = visits.get(name, 0) + 1
        lines.append(state_line(idx, name, prev, visits[name], len(visits), idx * 60, idx * 1000))
    visits_text = ",".join(f"{k}:{v}" for k, v in sorted(visits.items()))
    lines.append(
        "2026-12-30 00:00:11 [INFO] telemetry: STATE_SUMMARY "
        f"transitions={len(flow)} coverage=9/9 missing=none current=save_load "
        f"elapsed_ms={len(flow) * 1000} visits={visits_text}"
    )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Minimal synthetic ELF64 builder
# ---------------------------------------------------------------------------


def make_synthetic_elf(
    defined: list[tuple[str, int, int]],
    undefined: list[str],
    needed: list[str],
    *,
    e_type: int = 3,
    e_machine: int = 62,
    entry: int = 0x1000,
) -> bytes:
    """Build a little-endian ELF64 with .symtab/.dynsym/.dynamic sections.

    defined entries are (name, bind, type) with shndx=1; undefined have shndx=0.
    """
    strtab = bytearray(b"\x00")
    symtab = bytearray(24)  # null symbol

    def add_str(blob: bytearray, text: str) -> int:
        off = len(blob)
        blob.extend(text.encode("utf-8") + b"\x00")
        return off

    for name, bind, stype in defined:
        off = add_str(strtab, name)
        symtab.extend(struct.pack("<IBBHQQ", off, (bind << 4) | stype, 0, 1, 0x1000, 16))

    dynstr = bytearray(b"\x00")
    dynsym = bytearray(24)
    for name in undefined:
        off = add_str(dynstr, name)
        dynsym.extend(struct.pack("<IBBHQQ", off, (1 << 4) | 2, 0, 0, 0, 0))
    needed_offsets = [add_str(dynstr, lib) for lib in needed]

    dynamic = bytearray()
    for off in needed_offsets:
        dynamic.extend(struct.pack("<qQ", 1, off))  # DT_NEEDED
    dynamic.extend(struct.pack("<qQ", 0, 0))

    shstrtab = bytearray(b"\x00")

    def add_shstr(name: str) -> int:
        return add_str(shstrtab, name)

    names = [
        "",
        ".strtab",
        ".symtab",
        ".dynstr",
        ".dynsym",
        ".dynamic",
        ".shstrtab",
    ]
    name_offsets = [add_shstr(n) if n else 0 for n in names]

    # Lay out section payloads after the 64-byte ELF header.
    blobs = [
        b"",  # NULL
        bytes(strtab),
        bytes(symtab),
        bytes(dynstr),
        bytes(dynsym),
        bytes(dynamic),
        bytes(shstrtab),
    ]
    offsets: list[int] = [0]
    cursor = 64
    for i in range(1, len(blobs)):
        cursor = (cursor + 7) & ~7
        offsets.append(cursor)
        cursor += len(blobs[i])
    shoff = (cursor + 7) & ~7

    header = struct.pack(
        "<16sHHIQQQIHHHHHH",
        b"\x7fELF\x02\x01\x01" + b"\x00" * 9,
        e_type,
        e_machine,
        1,
        entry,
        0,
        shoff,
        0,
        64,
        0,
        0,
        64,
        len(blobs),
        6,
    )
    out = bytearray(header)
    for i in range(1, len(blobs)):
        out.extend(b"\x00" * (offsets[i] - len(out)))
        out.extend(blobs[i])
    out.extend(b"\x00" * (shoff - len(out)))

    sh_types = [0, 3, 2, 3, 11, 6, 3]
    sh_links = [0, 0, 1, 0, 3, 3, 0]
    sh_entsizes = [0, 0, 24, 0, 24, 16, 0]
    for i in range(len(blobs)):
        out.extend(
            struct.pack(
                "<IIQQQQIIQQ",
                name_offsets[i],
                sh_types[i],
                0,
                0,
                offsets[i] if i else 0,
                len(blobs[i]),
                sh_links[i],
                0,
                8 if i in (2, 4) else 1,
                sh_entsizes[i],
            )
        )
    return bytes(out)


def full_good_elf_symbols() -> tuple[list[tuple[str, int, int]], list[str], list[str]]:
    defined = [
        ("main", 1, 2),
        ("createPs4GcmBackend", 1, 2),
        ("Ps4GnmBackend", 1, 2),
        ("Ps4GnmDevice", 1, 2),
        ("Ps4VideoPresenter", 1, 2),
        ("Ps4VideoPresentation", 1, 2),
        ("RuntimeStateTelemetry", 1, 2),
        ("BootFlow", 1, 2),
        ("MainGameSession", 1, 2),
        ("SearchRuntime", 1, 2),
        ("UiFlowRuntime", 1, 2),
        ("RealScreenRenderer", 1, 2),
        ("EventRuntime", 1, 2),
        ("PersistenceService", 1, 2),
        ("VideoService", 1, 2),
        ("Ps4AudioRuntime", 1, 2),
        ("RuntimeInput", 1, 2),
        ("Renderer", 1, 2),
        ("AssetRegistry", 1, 2),
    ]
    undefined = [
        "sceGnmSubmitAndFlipCommandBuffers",
        "sceGnmSubmitDone",
        "sceGnmFlushGarlic",
        "sceGnmDrawInitDefaultHardwareState350",
        "sceAudioOutOpen",
        "scePadOpen",
        "sceUserServiceInitialize",
        "sceVideoOutOpen",
    ]
    needed = ["libkernel.so", "libSceAudioOut.so", "libScePad.so", "libSceUserService.so",
              "libSceVideoOut.so", "libSceGnmDriver.so"]
    return defined, undefined, needed


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class SourceAuditTests(unittest.TestCase):
    def test_wired_tree_passes_all_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_good_tree(root)
            result = audit.audit_source(root)
            failed = [c for c in result["checks"] if not c["ok"]]
            self.assertTrue(result["passed"], msg=f"failed: {failed}")
            self.assertEqual(result["checks_total"], 10)
            self.assertEqual(result["details"]["entered_states"].get("Boot"), 1)
            self.assertEqual(result["details"]["doc_bytes"] > 1500, True)

    def test_legacy_shell_fails_strict_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_good_tree(root)
            # Replace the entry with the s12-style facade shell.
            write(
                root / "src/ps4_app/ps4_entry.cpp",
                r"""
                #include "ps4_app/runtime_facade.h"
                #include "core/app_telemetry.h"
                int main() {
                  dg::core::AppTelemetry telemetry;
                  dg::ps4app::Ps4RuntimePorts ports;
                  dg::ps4app::RuntimeFacade facade;
                  facade.run(dg::ps4app::RuntimeFacadeOptions{}, ports, nullptr);
                  telemetry.shutdown();
                  return 0;
                }
                """,
            )
            # Remove the real engine source; keep telemetry-only state names.
            (root / "src/ps4_app/runtime_engine.cpp").unlink()
            # Keep only service groups in ports.
            write(
                root / "src/ps4_app/ps4_runtime_ports.cpp",
                "// AssetRegistry PersistenceService VideoService Ps4AudioRuntime RuntimeInput Renderer\n",
            )
            result = audit.audit_source(root)
            by_name = {c["name"]: c for c in result["checks"]}
            self.assertFalse(result["passed"])
            for name in (
                "entry_real_engine_hook",
                "engine_driver_present",
                "flow_states_entered_in_flow_code",
                "all_subsystems_wired",
                "telemetry_bound_in_entry",
                "overlay_ui_rendered",
                "engine_frame_advance",
            ):
                self.assertFalse(by_name[name]["ok"], msg=f"{name} should fail")

    def test_telemetry_only_states_do_not_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_good_tree(root)
            (root / "src/ps4_app/runtime_engine.cpp").unlink()
            write(
                root / "src/ps4_app/runtime_state_telemetry.cpp",
                "const char* f(int s){ switch(s){ case 1: return \"RuntimeFlowState::Boot\";"
                " case 2: return \"RuntimeFlowState::Title\"; case 3: return \"RuntimeFlowState::Menu\";"
                " case 4: return \"RuntimeFlowState::Bar\"; case 5: return \"RuntimeFlowState::Search\";"
                " case 6: return \"RuntimeFlowState::Result\"; case 7: return \"RuntimeFlowState::Pause\";"
                " case 8: return \"RuntimeFlowState::Settings\"; case 9: return \"RuntimeFlowState::SaveLoad\";"
                " } return \"\"; }\n",
            )
            result = audit.audit_source(root)
            by_name = {c["name"]: c for c in result["checks"]}
            self.assertFalse(by_name["flow_states_entered_in_flow_code"]["ok"])
            self.assertIn("states=0/9", by_name["flow_states_entered_in_flow_code"]["detail"])

    def test_missing_doc_and_tests_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_good_tree(root)
            (root / "docs/ps4/runtime_entry_v2.md").unlink()
            (root / "tests/ps4_app/test_runtime_engine.cpp").unlink()
            result = audit.audit_source(root)
            by_name = {c["name"]: c for c in result["checks"]}
            self.assertFalse(by_name["runtime_entry_v2_doc"]["ok"])
            self.assertFalse(by_name["host_flow_tests"]["ok"])

    def test_placeholder_marker_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_good_tree(root)
            engine = (root / "src/ps4_app/runtime_engine.cpp").read_text(encoding="utf-8")
            engine += "\n// placeholder note in a comment is ignored\nint x = placeholder;\n"
            (root / "src/ps4_app/runtime_engine.cpp").write_text(engine, encoding="utf-8")
            result = audit.audit_source(root)
            by_name = {c["name"]: c for c in result["checks"]}
            self.assertFalse(by_name["no_placeholder_markers"]["ok"])


class StateAuditTests(unittest.TestCase):
    def run_state(self, text: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "telemetry.log"
            log.write_text(text, encoding="utf-8")
            return audit.audit_state(log)

    def test_good_log_passes(self) -> None:
        result = self.run_state(make_good_log())
        self.assertTrue(result["passed"], msg=[c for c in result["checks"] if not c["ok"]])
        self.assertEqual(result["details"]["visits"]["pause"], 2)
        self.assertEqual(result["details"]["summary"]["transitions"], 11)

    def test_missing_state_fails(self) -> None:
        lines = make_good_log().splitlines()
        # Drop the save_load record and fix sequence via recomputation.
        flow = [
            ("boot", "none"), ("title", "boot"), ("menu", "title"), ("bar", "menu"),
            ("search", "bar"), ("result", "search"), ("pause", "result"),
            ("settings", "pause"), ("bar", "settings"),
        ]
        visits: dict[str, int] = {}
        out = []
        for idx, (name, prev) in enumerate(flow, 1):
            visits[name] = visits.get(name, 0) + 1
            out.append(state_line(idx, name, prev, visits[name], len(visits), idx * 60, idx * 1000))
        out.append(
            f"STATE_SUMMARY transitions={len(flow)} coverage=8/9 missing=save_load "
            "current=bar elapsed_ms=9000 visits=bar:2,boot:1,menu:1,pause:1,result:1,search:1,settings:1,title:1"
        )
        result = self.run_state("\n".join(out) + "\n")
        by_name = {c["name"]: c for c in result["checks"]}
        self.assertFalse(by_name["state_coverage_9_of_9"]["ok"])
        self.assertFalse(by_name["state_summary_consistent"]["ok"])
        self.assertGreaterEqual(len(lines), 10)

    def test_broken_prev_chain_and_seq_fail(self) -> None:
        text = make_good_log().replace("seq=3 name=menu prev=title", "seq=4 name=menu prev=bar")
        result = self.run_state(text)
        by_name = {c["name"]: c for c in result["checks"]}
        self.assertFalse(by_name["state_sequence_consistent"]["ok"])

    def test_wrong_order_fails(self) -> None:
        flow = [("title", "none"), ("boot", "title"), ("menu", "boot"), ("bar", "menu"),
                ("search", "bar"), ("result", "search"), ("pause", "result"),
                ("settings", "pause"), ("saveload", "settings")]
        visits: dict[str, int] = {}
        out = []
        for idx, (name, prev) in enumerate(flow, 1):
            visits[name] = visits.get(name, 0) + 1
            out.append(state_line(idx, name, prev, visits[name], len(visits), idx * 60, idx * 1000))
        out.append(
            f"STATE_SUMMARY transitions=9 coverage=9/9 missing=none current=saveload "
            "elapsed_ms=9000 visits=bar:1,boot:1,menu:1,pause:1,result:1,saveload:1,search:1,settings:1,title:1"
        )
        result = self.run_state("\n".join(out) + "\n")
        by_name = {c["name"]: c for c in result["checks"]}
        self.assertFalse(by_name["state_order_boot_title_first"]["ok"])


class ElfAuditTests(unittest.TestCase):
    def audit_bytes(self, data: bytes) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.elf"
            path.write_bytes(data)
            return audit.audit_elf(path)

    def test_parser_roundtrip(self) -> None:
        defined, undefined, needed = full_good_elf_symbols()
        info = audit.parse_elf64(make_synthetic_elf(defined, undefined, needed))
        self.assertEqual(info.e_type, 3)
        self.assertEqual(info.e_machine, 62)
        self.assertEqual(sorted(info.needed), sorted(needed))
        self.assertIn("main", [s[0] for s in info.defined_symbols])
        self.assertIn("sceGnmSubmitDone", info.undefined_symbols)

    def test_full_flow_elf_passes(self) -> None:
        defined, undefined, needed = full_good_elf_symbols()
        result = self.audit_bytes(make_synthetic_elf(defined, undefined, needed))
        self.assertTrue(result["passed"], msg=[c for c in result["checks"] if not c["ok"]])
        self.assertEqual(result["checks_total"], 7)

    def test_service_shell_elf_fails_real_flow_symbols(self) -> None:
        defined, undefined, needed = full_good_elf_symbols()
        flow_markers = {"BootFlow", "MainGameSession", "SearchRuntime", "UiFlowRuntime",
                        "RealScreenRenderer", "EventRuntime"}
        shell_defined = [s for s in defined if s[0] not in flow_markers]
        result = self.audit_bytes(make_synthetic_elf(shell_defined, undefined, needed))
        by_name = {c["name"]: c for c in result["checks"]}
        self.assertTrue(by_name["p28_presenter_telemetry_symbols"]["ok"])
        self.assertFalse(by_name["real_flow_symbols"]["ok"])
        self.assertIn("missing_critical=boot,gameplay,ui,story_event", by_name["real_flow_symbols"]["detail"])

    def test_host_needed_lib_fails_ps4_check(self) -> None:
        defined, undefined, needed = full_good_elf_symbols()
        result = self.audit_bytes(make_synthetic_elf(defined, undefined, needed + ["libc.so.6"]))
        by_name = {c["name"]: c for c in result["checks"]}
        self.assertFalse(by_name["ps4_dt_needed"]["ok"])

    def test_bad_magic_raises(self) -> None:
        with self.assertRaises(audit.AuditError):
            audit.parse_elf64(b"MZ" + b"\x00" * 100)


if __name__ == "__main__":
    unittest.main(verbosity=2)
