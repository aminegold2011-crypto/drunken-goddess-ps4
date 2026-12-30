#!/usr/bin/env python3
"""Unit tests for tools/ps4/p91/verify_p91_entry.py (stdlib unittest).

Covers positive fixtures, the legacy s12 shell negative control, each wiring
check, doc/test registration, STATE/STATE_SUMMARY grammar, synthetic ELF64
real-flow symbol parsing and CLI exit codes.
"""

from __future__ import annotations

import io
import json
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import verify_p91_entry as v  # noqa: E402


GOOD_DOC = """# PS4 runtime entry v2 (p91)

## Entry flow

`src/ps4_app/ps4_entry.cpp` parses the CLI, creates the logger and
`AppTelemetry`, constructs the p28 `RuntimeEngine` and the `Ps4RuntimePorts`,
binds the `RuntimeStateTelemetry` observer with `attachTelemetry`, and submits
the recovered flow through `RuntimeFacade`. The engine drives the real
recovered screen flow in order: boot, title, menu, bar, search, result, pause,
settings and save/load (`SaveLoad`). Every frame the engine advances via `engine.tick(dt)`,
the ports present the recovered UI through the GNM `overlay_callback` seam
using `RealScreenRenderer` + `UiFlowRuntime`, and on shutdown
`finishStateTelemetry` emits the single `STATE_SUMMARY` record before
`AppTelemetry::shutdown()`.

## Wiring and removed service shell

The previous s12 service shell only stepped black frames through
`RuntimeFacade` and `Ps4RuntimePorts`; it did not drive boot/gameplay/UI or
story-event modules, had no real state telemetry, and silently continued on
asset/audio/input failures. The p91 wiring replaces that with RuntimeEngine
(boot + `MainGameSession` + `SearchRuntime` + `UiFlowRuntime` +
`RealScreenRenderer` + `EventRuntime`), hard startup errors for required
subsystems, and structured STATE records emitted through `dg::core::Telemetry`.

## Build and test commands

Build host tests with cmake + ninja (or the preset used by CI), then run
`ctest --output-on-failure -R dg_ps4`. The PS4 GNM ELF is built by
`scripts/ps4/ci/build-ps4-runtime.sh` with `DG_RENDER_PS4_GNM=ON`.

## Hardware status

PS4 console launch, video/audio output and telemetry capture on real hardware
remain PENDING (unverified; no console attached to this fleet). Host build,
host flow tests and the strict source audit are the current evidence.
"""

GOOD_ENTRY = r'''
#include "ps4_app/runtime_facade.h"
#include "ps4_app/runtime_engine.h"
#include "ps4_app/ps4_runtime_ports.h"
#include "core/app_telemetry.h"

int main(int argc, char** argv) {
  (void)argc; (void)argv;
  dg::core::AppTelemetry telemetry;
  dg::ps4app::Ps4RuntimeConfig runtime_config;
  dg::ps4app::RuntimeEngine engine;
  runtime_config.overlay_callback = [&engine](dg::render::Renderer& renderer,
                                              const dg::render::ps4::Ps4VideoPresentContext& ctx,
                                              std::string* error) {
    return engine.renderOverlay(renderer, ctx, error);
  };
  dg::ps4app::Ps4RuntimePorts ports(std::move(runtime_config));
  ports.attachTelemetry(telemetry.telemetry());
  ports.setOverlayCallback(&engine);
  dg::ps4app::RuntimeFacade facade;
  facade.setMilestoneSink([](dg::core::StartupMilestone) {});
  facade.start(ports, nullptr);
  engine.tick(1.0 / 60.0);
  ports.finishStateTelemetry(1);
  telemetry.flush();
  telemetry.shutdown();
  return 0;
}
'''

GOOD_ENGINE_H = r'''
#pragma once
#include <string>
#include "core/telemetry.h"
#include "ps4_app/runtime_state_telemetry.h"
namespace dg::ps4app {
class RuntimeEngine {
 public:
  RuntimeEngine();
  void tick(double deltaSeconds);
  bool renderOverlay(dg::render::Renderer& renderer,
                     const dg::render::ps4::Ps4VideoPresentContext& ctx,
                     std::string* error);
  void attachTelemetry(dg::core::Telemetry* telemetry);
 private:
  RuntimeStateTelemetry stateTelemetry_;
};
}  // namespace dg::ps4app
'''

GOOD_ENGINE_CPP = r'''
#include "ps4_app/runtime_engine.h"
#include "gameplay/main_game_session.h"
#include "gameplay/search_runtime.h"
#include "ui/flow/ui_flow_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "event_runtime/event_router.h"
#include "persistence/service.hpp"
#include "assets/asset_registry.h"
#include "runtime/video_service.h"
#include "audio/mixer.hpp"
#include "input/runtime_input.hpp"

namespace dg::ps4app {
RuntimeEngine::RuntimeEngine() {}
void RuntimeEngine::tick(double deltaSeconds) {
  (void)deltaSeconds;
  stateTelemetry_.enter(RuntimeFlowState::Boot, "boot", "start", 0);
  stateTelemetry_.enter(RuntimeFlowState::Title, "title", "loaded", 1);
  stateTelemetry_.enter(RuntimeFlowState::Menu, "title.new_game", "difficulty", 2);
  stateTelemetry_.enter(RuntimeFlowState::Bar, "bar.enter", "round", 3);
  stateTelemetry_.enter(RuntimeFlowState::Search, "bar.win", "search", 4);
  stateTelemetry_.enter(RuntimeFlowState::Result, "search.complete", "result", 5);
  stateTelemetry_.enter(RuntimeFlowState::Pause, "pause.open", "pause", 6);
  stateTelemetry_.enter(RuntimeFlowState::Settings, "pause.settings", "settings", 7);
  stateTelemetry_.enter(RuntimeFlowState::SaveLoad, "save.write", "slot0", 8);
  BootFlow boot;
  MainGameSession session;
  SearchRuntime search;
  UiFlowRuntime flow;
  RealScreenRenderer ui_renderer;
  EventRuntime events;
  AssetRegistry assets;
  VideoService video;
  Mixer mixer;
  RuntimeInput input;
  (void)boot; (void)session; (void)search; (void)flow;
  (void)ui_renderer; (void)events; (void)assets; (void)video;
  (void)mixer; (void)input;
}
bool RuntimeEngine::renderOverlay(dg::render::Renderer& renderer,
                                  const dg::render::ps4::Ps4VideoPresentContext& ctx,
                                  std::string* error) {
  (void)renderer; (void)ctx; (void)error;
  return true;
}
void RuntimeEngine::attachTelemetry(dg::core::Telemetry* telemetry) {
  stateTelemetry_.bindTelemetry(telemetry);
}
}  // namespace dg::ps4app
'''

GOOD_PORTS = r'''
#include "ps4_app/ps4_runtime_ports.h"
namespace dg::ps4app {
void Ps4RuntimePorts::stepFrame(double deltaSeconds) {
  // Real presenter path; no black-frame-only shell.
  if (presenter_) {
    presentation_->tick(deltaSeconds, config_.overlay_callback);
  }
  if (config_.overlay_callback) {
    config_.overlay_callback(renderer_, context_, nullptr);
  }
  if (engine_) {
    engine_->tick(deltaSeconds);
  }
}
}
'''

GOOD_TEST = r'''
#include "ps4_app/runtime_engine.h"
#include "ps4_app/runtime_state_telemetry.h"
int main() {
  dg::ps4app::RuntimeEngine engine;
  engine.tick(1.0 / 60.0);
  return 0;
}
'''

GOOD_CMAKE = r'''
add_library(dg_ps4_app STATIC
  runtime_facade.cpp
  replay_runtime_input.cpp
  runtime_state_telemetry.cpp
  runtime_engine.cpp
)
'''
GOOD_TESTS_CMAKE = r'''
add_executable(dg_p91_entry_flow_tests test_p91_entry_flow.cpp)
add_test(NAME dg_p91_entry_flow_tests COMMAND dg_p91_entry_flow_tests)
'''


def write_files(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def good_tree_files() -> dict[str, str]:
    return {
        "src/ps4_app/CMakeLists.txt": GOOD_CMAKE,
        "src/ps4_app/runtime_engine.h": GOOD_ENGINE_H,
        "src/ps4_app/runtime_engine.cpp": GOOD_ENGINE_CPP,
        "src/ps4_app/ps4_entry.cpp": GOOD_ENTRY,
        "src/ps4_app/ps4_runtime_ports.cpp": GOOD_PORTS,
        "src/ps4_app/runtime_state_telemetry.h": "// telemetry only\n",
        "src/ps4_app/runtime_facade.h": "// facade\n",
        "tests/ps4_app/CMakeLists.txt": GOOD_TESTS_CMAKE,
        "tests/ps4_app/test_p91_entry_flow.cpp": GOOD_TEST,
        "docs/ps4/runtime_entry_v2.md": GOOD_DOC,
    }


SHELL_ENTRY = r'''
#include "ps4_app/runtime_facade.h"
#include "ps4_app/ps4_runtime_ports.h"
int main() {
  dg::ps4app::Ps4RuntimePorts ports;
  dg::ps4app::RuntimeFacade facade;
  dg::ps4app::RuntimeFacadeOptions options;
  std::string error;
  return facade.run(options, ports, &error) ? 0 : 1;
}
'''

SHELL_PORTS = r'''
#include "ps4_app/ps4_runtime_ports.h"
namespace dg::ps4app {
void Ps4RuntimePorts::stepFrame(double deltaSeconds) {
  (void)deltaSeconds;
  renderer_.beginFrame(dg::render::Color::black(), nullptr);
  renderer_.endFrame(nullptr);
}
}
'''


def make_tree(files: dict[str, str]) -> tempfile.TemporaryDirectory:
    tmp = tempfile.TemporaryDirectory()
    write_files(Path(tmp.name), files)
    return tmp


def check_map(result: dict) -> dict[str, bool]:
    return {c["name"]: c["ok"] for c in result["checks"]}


def state_line(seq, name, prev, visits, coverage, frame):
    return (
        f"STATE seq={seq} name={name} prev={prev} trigger=t{seq} detail=- "
        f"frame={frame} elapsed_ms={seq * 10} dwell_ms={0 if seq == 1 else 5} "
        f"visits={visits} coverage={coverage}"
    )


def valid_telemetry_log() -> str:
    order = list(v.FLOW_RECORD_NAMES)
    lines = ["[INFO ] telemetry: MILESTONE name=startup_complete seq=6"]
    visits = {}
    for idx, name in enumerate(order, 1):
        visits[name] = 1
        prev = "none" if idx == 1 else order[idx - 2]
        lines.append(
            f"2026-12-30T00:00:00Z [INFO ] telemetry: "
            + state_line(idx, name, prev, 1, f"{idx}/9", idx * 4)
        )
    lines.append(
        "2026-12-30T00:00:01Z [INFO ] telemetry: "
        "STATE_SUMMARY transitions=9 coverage=9/9 missing=none current=save_load "
        "frame=36 elapsed_ms=90 visits=boot:1,title:1,menu:1,bar:1,search:1,"
        "result:1,pause:1,settings:1,save_load:1"
    )
    return "\n".join(lines) + "\n"


def build_elf(symbols: list[str]) -> bytes:
    """Minimal little-endian ELF64 ET_DYN with a symtab + strtab + shstrtab."""
    strtab = bytearray(b"\x00")
    symtab = bytearray(24)  # null symbol
    for name in symbols:
        off = len(strtab)
        strtab += name.encode("utf-8") + b"\x00"
        # Elf64_Sym: st_name, st_info (GLOBAL FUNC = 0x12), st_other, st_shndx=1,
        # st_value, st_size
        symtab += struct.pack("<IBBHQQ", off, 0x12, 0, 1, 0x1000, 16)
    shstrtab = b"\x00.strtab\x00.symtab\x00.shstrtab\x00"
    data = bytearray(64)  # ELF header placeholder
    strtab_off = len(data)
    data += strtab
    symtab_off = len(data)
    data += symtab
    shstr_off = len(data)
    data += shstrtab
    while len(data) % 8:
        data += b"\x00"
    shoff = len(data)
    shstr_name = shstrtab.index(b".strtab")
    symtab_name = shstrtab.index(b".symtab")
    shstrtab_name = shstrtab.index(b".shstrtab")
    shdrs = [
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        # name, type, flags, addr, offset, size, link, info, addralign, entsize
        (shstr_name, 3, 0, 0, strtab_off, len(strtab), 0, 0, 1, 0),
        (symtab_name, 2, 0, 0, symtab_off, len(symtab), 1, 1, 8, 24),
        (shstrtab_name, 3, 0, 0, shstr_off, len(shstrtab), 0, 0, 1, 0),
    ]
    for sh in shdrs:
        data += struct.pack("<IIQQQQIIQQ", *sh)
    # ELF header
    e_ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
    header = e_ident + struct.pack(
        "<HHIQQQIHHHHHH",
        3,  # ET_DYN
        62,  # EM_X86_64
        1,
        0x1000,
        0,  # e_phoff
        shoff,
        0,
        64,
        56,
        0,
        64,
        len(shdrs),
        3,
    )
    data[:64] = header
    return bytes(data)


class WiringAuditTests(unittest.TestCase):
    def test_good_tree_passes_all_checks(self):
        with make_tree(good_tree_files()) as tmp:
            result = v.audit_wiring(Path(tmp))
            self.assertTrue(result["passed"], result["checks"])
            self.assertEqual(result["checks_total"], 12)
            self.assertEqual(result["checks_passed"], 12)

    def test_legacy_shell_tree_fails_expected_checks(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_entry.cpp"] = SHELL_ENTRY
        files["src/ps4_app/ps4_runtime_ports.cpp"] = SHELL_PORTS
        files.pop("src/ps4_app/runtime_engine.h")
        files.pop("src/ps4_app/runtime_engine.cpp")
        files.pop("tests/ps4_app/test_p91_entry_flow.cpp")
        files.pop("docs/ps4/runtime_entry_v2.md")
        with make_tree(files) as tmp:
            result = v.audit_wiring(Path(tmp))
            self.assertFalse(result["passed"])
            cm = check_map(result)
            for name in (
                "runtime_engine_module",
                "entry_wires_runtime_engine",
                "engine_frame_advance",
                "flow_states_entered_in_flow_code",
                "all_subsystems_wired",
                "telemetry_bound_and_finished_in_entry",
                "overlay_ui_rendered",
                "ports_no_black_frame_shell",
                "runtime_entry_v2_doc",
                "host_flow_test_registered",
            ):
                self.assertFalse(cm[name], name)
            # Only placeholder-free code passes in the untouched shell.
            self.assertTrue(cm["no_placeholder_markers"])

    def test_missing_one_flow_state_fails(self):
        files = good_tree_files()
        files["src/ps4_app/runtime_engine.cpp"] = files[
            "src/ps4_app/runtime_engine.cpp"
        ].replace(
            "stateTelemetry_.enter(RuntimeFlowState::Settings, "
            '"pause.settings", "settings", 7);',
            "",
        )
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["flow_states_entered_in_flow_code"])
            detail = next(
                c["detail"]
                for c in v.audit_wiring(Path(tmp))["checks"]
                if c["name"] == "flow_states_entered_in_flow_code"
            )
            self.assertIn("Settings", detail)
            self.assertIn("8/9", detail)

    def test_placeholder_markers_ignore_comments_but_catch_code(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_entry.cpp"] = (
            "// TODO: comment marker is ignored\n"
            + files["src/ps4_app/ps4_entry.cpp"]
        )
        with make_tree(files) as tmp:
            self.assertTrue(
                check_map(v.audit_wiring(Path(tmp)))["no_placeholder_markers"]
            )
        files["src/ps4_app/ps4_entry.cpp"] += '\nconst char* x = "placeholder";\n'
        with make_tree(files) as tmp:
            result = v.audit_wiring(Path(tmp))
            self.assertFalse(check_map(result)["no_placeholder_markers"])
            self.assertIn("ps4_entry.cpp:", result["details"]["placeholder_hits"][0])

    def test_missing_engine_tick_fails(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_entry.cpp"] = files[
            "src/ps4_app/ps4_entry.cpp"
        ].replace("engine.tick(1.0 / 60.0);", "")
        files["src/ps4_app/runtime_engine.cpp"] = files[
            "src/ps4_app/runtime_engine.cpp"
        ].replace("void RuntimeEngine::tick(double deltaSeconds) {",
                  "void RuntimeEngine::tick(double deltaSeconds) { // no calls")
        files["src/ps4_app/ps4_runtime_ports.cpp"] = SHELL_PORTS.replace(
            "beginFrame(dg::render::Color::black(), nullptr);",
            "beginFrame(dg::render::Color::black(), nullptr);",
        )
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["engine_frame_advance"])
            self.assertFalse(cm["ports_no_black_frame_shell"])

    def test_fallback_wording_fails(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_runtime_ports.cpp"] += (
            '\nstatic const char* kMsg = "PS4 audio runtime open failed '
            '(continuing without audio)";\n'
        )
        with make_tree(files) as tmp:
            result = v.audit_wiring(Path(tmp))
            self.assertFalse(check_map(result)["fallback_paths_removed"])
            self.assertTrue(
                any("continuing without" in h for h in result["details"]["fallback_hits"])
            )

    def test_black_frame_only_ports_fails(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_runtime_ports.cpp"] = SHELL_PORTS
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["ports_no_black_frame_shell"])

    def test_telemetry_binding_and_finish_required(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_entry.cpp"] = files[
            "src/ps4_app/ps4_entry.cpp"
        ].replace("ports.attachTelemetry(telemetry.telemetry());", "")
        files["src/ps4_app/ps4_entry.cpp"] = files[
            "src/ps4_app/ps4_entry.cpp"
        ].replace("runtime_config.telemetry", "runtime_config.unused")
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["telemetry_bound_and_finished_in_entry"])
        files = good_tree_files()
        files["src/ps4_app/ps4_entry.cpp"] = files[
            "src/ps4_app/ps4_entry.cpp"
        ].replace("ports.finishStateTelemetry(1);", "")
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["telemetry_bound_and_finished_in_entry"])

    def test_overlay_callback_required(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_entry.cpp"] = files[
            "src/ps4_app/ps4_entry.cpp"
        ].replace("runtime_config.overlay_callback", "runtime_config.other").replace(
            "ports.setOverlayCallback(&engine);", ""
        )
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["overlay_ui_rendered"])

    def test_doc_contract_failures(self):
        files = good_tree_files()
        files["docs/ps4/runtime_entry_v2.md"] = "too short ps4_entry gnm build test hardware"
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["runtime_entry_v2_doc"])
        files = good_tree_files()
        files["docs/ps4/runtime_entry_v2.md"] = GOOD_DOC.replace("SaveLoad", "Save")
        with make_tree(files) as tmp:
            result = v.audit_wiring(Path(tmp))
            self.assertFalse(check_map(result)["runtime_entry_v2_doc"])
            self.assertIn("SaveLoad", result["details"]["doc"]["missing_states"])
        files = good_tree_files()
        files["docs/ps4/runtime_entry_v2.md"] = GOOD_DOC.replace("GNM", "gpu")
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["runtime_entry_v2_doc"])

    def test_host_flow_test_registration_required(self):
        files = good_tree_files()
        files["tests/ps4_app/CMakeLists.txt"] = "# empty\n"
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["host_flow_test_registered"])
        # telemetry-only test must not satisfy the check.
        files = good_tree_files()
        files["tests/ps4_app/CMakeLists.txt"] = (
            "add_executable(dg_ps4_state_telemetry_tests "
            "test_runtime_state_telemetry.cpp)\n"
        )
        files.pop("tests/ps4_app/test_p91_entry_flow.cpp")
        files["tests/ps4_app/test_runtime_state_telemetry.cpp"] = (
            "#include \"ps4_app/runtime_state_telemetry.h\"\n"
            "void x() { dg::ps4app::RuntimeStateTelemetry t; }\n"
        )
        with make_tree(files) as tmp:
            cm = check_map(v.audit_wiring(Path(tmp)))
            self.assertFalse(cm["host_flow_test_registered"])

    def test_real_flow_engine_naming_accepted(self):
        files = good_tree_files()
        files["src/ps4_app/ps4_real_flow.h"] = files.pop(
            "src/ps4_app/runtime_engine.h"
        ).replace("RuntimeEngine", "RealFlowEngine")
        files["src/ps4_app/ps4_real_flow.cpp"] = files.pop(
            "src/ps4_app/runtime_engine.cpp"
        ).replace("RuntimeEngine", "RealFlowEngine").replace(
            "runtime_engine.h", "ps4_real_flow.h"
        )
        files["src/ps4_app/ps4_entry.cpp"] = files[
            "src/ps4_app/ps4_entry.cpp"
        ].replace("runtime_engine.h", "ps4_real_flow.h").replace(
            "RuntimeEngine", "RealFlowEngine"
        )
        files["src/ps4_app/CMakeLists.txt"] = files[
            "src/ps4_app/CMakeLists.txt"
        ].replace("runtime_engine.cpp", "ps4_real_flow.cpp")
        with make_tree(files) as tmp:
            result = v.audit_wiring(Path(tmp))
            self.assertTrue(result["passed"], result["checks"])
            self.assertEqual(
                result["details"]["runtime_engine"]["chosen"], "ps4_real_flow"
            )

    def test_engine_module_requires_cmake_and_advance_decl(self):
        files = good_tree_files()
        files["src/ps4_app/CMakeLists.txt"] = GOOD_CMAKE.replace(
            "  runtime_engine.cpp\n", ""
        )
        with make_tree(files) as tmp:
            self.assertFalse(
                check_map(v.audit_wiring(Path(tmp)))["runtime_engine_module"]
            )
        files = good_tree_files()
        files["src/ps4_app/runtime_engine.h"] = files[
            "src/ps4_app/runtime_engine.h"
        ].replace("void tick(double deltaSeconds);", "")
        with make_tree(files) as tmp:
            self.assertFalse(
                check_map(v.audit_wiring(Path(tmp)))["runtime_engine_module"]
            )


GOOD_P95_CMAKE = r'''
add_library(dg_ps4_app STATIC
  runtime_facade.cpp
  device_markers.cpp
  replay_runtime_input.cpp
  runtime_state_telemetry.cpp
  runtime_engine.cpp
)
'''

GOOD_DEVICE_MARKERS_H = r'''
#pragma once
namespace dg::ps4app {
inline constexpr const char* kSimulatedFatalMessage = "simulated fatal: --simulate-fatal";
std::string sanitize_marker_reason(std::string_view reason);
std::string format_audio_marker(const AudioMarkerObservation& o);
std::string format_pad_marker(const PadMarkerObservation& o);
std::string format_video_marker(const VideoMarkerObservation& o);
std::string format_saves_marker(const SavesMarkerObservation& o);
std::string format_cleanup_marker(const CleanupMarkerObservation& o);
}
'''

GOOD_DEVICE_MARKERS_CPP = r'''
#include "ps4_app/device_markers.h"
namespace dg::ps4app {
std::string sanitize_marker_reason(std::string_view reason) { return std::string(reason); }
}
'''

GOOD_P29_ENTRY = GOOD_ENTRY.replace(
    '#include "ps4_app/runtime_engine.h"',
    '#include "ps4_app/runtime_engine.h"\n#include "ps4_app/device_markers.h"\n'
    '#include "platform/fatal.h"\n#include "platform/paths.h"',
) + r'''
int entry_p29_hooks(const dg::core::CliOptions& options,
                    dg::core::AppTelemetry& telemetry) {
  if (options.console_commands_check) {
    return dg::ps4app::run_console_commands_check_cli(options.log_file);
  }
  if (options.simulate_fatal) {
    dg::platform::fatalError(dg::ps4app::kSimulatedFatalMessage);
  }
  const std::uint64_t bytes =
      dg::ps4app::measure_file_bytes(dg::platform::executablePath());
  telemetry.set_memory_usage(dg::core::MemoryCategory::Executable, bytes);
  telemetry.log_memory_snapshot();
  return 0;
}
'''

GOOD_P95_PORTS = GOOD_PORTS.replace(
    '#include "ps4_app/ps4_runtime_ports.h"',
    '#include "ps4_app/ps4_runtime_ports.h"\n#include "ps4_app/device_markers.h"',
) + r'''
namespace dg::ps4app {
void emit_markers() {
  dg::core::log_info(kAudioMarkerCategory, format_audio_marker({}));
  dg::core::log_info(kPadMarkerCategory, format_pad_marker({}));
  dg::core::log_info(kVideoMarkerCategory, format_video_marker({}));
  dg::core::log_info(kSavesMarkerCategory, format_saves_marker({}));
  dg::core::log_info(kCleanupMarkerCategory, format_cleanup_marker({}));
}
}
'''

P95_TEST_FILES = (
    "test_device_markers.cpp",
    "test_runtime_state_telemetry.cpp",
    "test_replay_runtime_input.cpp",
    "test_runtime_engine.cpp",
    "test_runtime_real_flow.cpp",
)


def good_p95_tree_files() -> dict[str, str]:
    files = good_tree_files()
    files["src/ps4_app/CMakeLists.txt"] = GOOD_P95_CMAKE
    files["src/ps4_app/device_markers.h"] = GOOD_DEVICE_MARKERS_H
    files["src/ps4_app/device_markers.cpp"] = GOOD_DEVICE_MARKERS_CPP
    files["src/ps4_app/ps4_entry.cpp"] = GOOD_P29_ENTRY
    files["src/ps4_app/ps4_runtime_ports.cpp"] = GOOD_P95_PORTS
    files["src/ps4_app/replay_runtime_input.hpp"] = "// replay input header\n"
    files["src/ps4_app/replay_runtime_input.cpp"] = "// replay input impl\n"
    files["src/ps4_app/runtime_state_telemetry.cpp"] = "// telemetry observer impl\n"
    cmake_lines = [
        "add_executable(dg_device_markers_tests test_device_markers.cpp)",
        "add_executable(dg_p91_entry_flow_tests test_p91_entry_flow.cpp)",
    ]
    for name in P95_TEST_FILES:
        files[f"tests/ps4_app/{name}"] = "int main() { return 0; }\n"
        cmake_lines.append(f"add_executable(x_{name} {name})")
    files["tests/ps4_app/CMakeLists.txt"] = "\n".join(cmake_lines) + "\n"
    return files


class P95PreservationAuditTests(unittest.TestCase):
    def test_good_p95_tree_passes_all_checks(self):
        with make_tree(good_p95_tree_files()) as tmp:
            result = v.audit_p95_preservation(Path(tmp))
            self.assertTrue(result["passed"], result["checks"])
            self.assertEqual(result["checks_total"], 8)
            self.assertEqual(result["checks_passed"], 8)

    def test_p28_only_tree_fails_p95_preservation(self):
        with make_tree(good_tree_files()) as tmp:
            result = v.audit_p95_preservation(Path(tmp))
            self.assertFalse(result["passed"])
            cm = check_map(result)
            self.assertFalse(cm["device_markers_module"])
            self.assertFalse(cm["device_markers_in_entry_and_ports"])
            self.assertFalse(cm["device_markers_tests_registered"])
            self.assertFalse(cm["p29_console_commands_hook"])
            self.assertFalse(cm["p29_simulate_fatal_hook"])
            self.assertFalse(cm["p29_memory_telemetry_hooks"])

    def test_dropping_device_markers_cpp_from_cmake_fails(self):
        files = good_p95_tree_files()
        files["src/ps4_app/CMakeLists.txt"] = GOOD_P95_CMAKE.replace(
            "  device_markers.cpp\n", ""
        )
        with make_tree(files) as tmp:
            result = v.audit_p95_preservation(Path(tmp))
            self.assertFalse(check_map(result)["device_markers_module"])

    def test_dropping_one_marker_formatter_fails(self):
        files = good_p95_tree_files()
        files["src/ps4_app/ps4_runtime_ports.cpp"] = files[
            "src/ps4_app/ps4_runtime_ports.cpp"
        ].replace("format_video_marker({})", "std::string()")
        with make_tree(files) as tmp:
            result = v.audit_p95_preservation(Path(tmp))
            self.assertFalse(check_map(result)["device_markers_in_entry_and_ports"])
            detail = next(
                c["detail"]
                for c in result["checks"]
                if c["name"] == "device_markers_in_entry_and_ports"
            )
            self.assertIn("formatters=4/5", detail)

    def test_dropping_p29_entry_hooks_fails(self):
        files = good_p95_tree_files()
        files["src/ps4_app/ps4_entry.cpp"] = GOOD_ENTRY
        with make_tree(files) as tmp:
            cm = check_map(v.audit_p95_preservation(Path(tmp)))
            self.assertFalse(cm["p29_console_commands_hook"])
            self.assertFalse(cm["p29_simulate_fatal_hook"])
            self.assertFalse(cm["p29_memory_telemetry_hooks"])

    def test_missing_device_marker_test_fails(self):
        files = good_p95_tree_files()
        files.pop("tests/ps4_app/test_device_markers.cpp")
        with make_tree(files) as tmp:
            self.assertFalse(
                check_map(v.audit_p95_preservation(Path(tmp)))[
                    "device_markers_tests_registered"
                ]
            )

    def test_missing_engine_real_flow_test_fails(self):
        files = good_p95_tree_files()
        files.pop("tests/ps4_app/test_runtime_engine.cpp")
        with make_tree(files) as tmp:
            result = v.audit_p95_preservation(Path(tmp))
            self.assertFalse(check_map(result)["p28_platform_tests_registered"])
            detail = next(
                c["detail"]
                for c in result["checks"]
                if c["name"] == "p28_platform_tests_registered"
            )
            self.assertIn("missing=test_runtime_engine.cpp", detail)

    def test_cli_p95_and_verify_p95_flag(self):
        with make_tree(good_p95_tree_files()) as tmp:
            out = Path(tmp) / "p95.json"
            with redirect_stdout(io.StringIO()):
                rc = v.main(["p95", "--repo-root", tmp, "--out", str(out)])
            self.assertEqual(rc, 0)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(data["passed"])
            log = Path(tmp) / "telemetry.log"
            log.write_text(valid_telemetry_log(), encoding="utf-8")
            out2 = Path(tmp) / "verify.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = v.main([
                    "verify", "--repo-root", tmp, "--log", str(log),
                    "--p95", "--out", str(out2),
                ])
            self.assertEqual(rc, 0, buf.getvalue())
            vdata = json.loads(out2.read_text(encoding="utf-8"))
            self.assertEqual(vdata["checks_total"], 12 + 5 + 8)
            self.assertTrue(vdata["passed"])


class TelemetryAuditTests(unittest.TestCase):
    def _audit(self, text: str) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "telemetry.log"
            log.write_text(text, encoding="utf-8")
            return v.audit_telemetry_log(log)

    def test_valid_log_passes(self):
        result = self._audit(valid_telemetry_log())
        self.assertTrue(result["passed"], result["checks"])
        self.assertEqual(result["details"]["state_records"], 9)
        self.assertEqual(result["details"]["summary"]["coverage"], "9/9")

    def test_bad_sequence_fails(self):
        text = valid_telemetry_log().replace("STATE seq=3 ", "STATE seq=99 ")
        cm = check_map(self._audit(text))
        self.assertFalse(cm["state_sequence_consistent"])

    def test_missing_state_fails_coverage(self):
        text = valid_telemetry_log().replace(
            "name=settings prev=pause", "name=pause prev=pause"
        )
        result = self._audit(text)
        cm = check_map(result)
        self.assertFalse(cm["state_coverage_9_of_9"])
        self.assertFalse(cm["state_summary_consistent"])

    def test_duplicate_summary_fails(self):
        text = valid_telemetry_log()
        summary = [ln for ln in text.splitlines() if "STATE_SUMMARY" in ln][0]
        cm = check_map(self._audit(text + summary + "\n"))
        self.assertFalse(cm["state_summary_consistent"])

    def test_wrong_order_fails(self):
        text = valid_telemetry_log().replace(
            "STATE seq=1 name=boot prev=none", "STATE seq=1 name=title prev=none", 1
        )
        cm = check_map(self._audit(text))
        self.assertFalse(cm["state_sequence_consistent"])
        self.assertFalse(cm["state_order_boot_title_first"])

    def test_empty_log_fails(self):
        result = self._audit("")
        self.assertFalse(result["passed"])
        self.assertFalse(check_map(result)["state_records_present"])


class ElfAuditTests(unittest.TestCase):
    def _audit(self, symbols: list[str]) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            elf = Path(tmp) / "drunken_goddess.elf"
            elf.write_bytes(build_elf(symbols))
            return v.audit_elf(elf)

    def test_full_flow_symbols_pass(self):
        symbols = [
            "main", "BootFlow", "MainGameSession", "SearchRuntime",
            "UiFlowRuntime", "RealScreenRenderer", "EventRuntime", "EventScript",
            "PersistenceService", "VideoService", "Ps4AudioRuntime", "RuntimeInput",
            "Renderer", "Ps4VideoPresenter", "AssetRegistry",
        ]
        result = self._audit(symbols)
        self.assertTrue(result["passed"], result["checks"])
        self.assertEqual(len(result["details"]["flow_groups"]), 10)

    def test_service_shell_elf_fails_critical_groups(self):
        symbols = [
            "main", "Ps4VideoPresenter", "RuntimeStateTelemetry",
            "PersistenceService", "AssetRegistry", "VideoService",
            "Ps4AudioRuntime", "ReplayRuntimeInput", "Renderer",
        ]
        result = self._audit(symbols)
        self.assertFalse(result["passed"])
        detail = result["checks"][1]["detail"]
        self.assertIn("missing_critical=boot,gameplay,ui,story_event", detail)

    def test_bad_magic_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            elf = Path(tmp) / "bad.elf"
            elf.write_bytes(b"not an elf")
            with self.assertRaises(v.AuditError):
                v.audit_elf(elf)


class CliTests(unittest.TestCase):
    def test_cli_exit_codes_and_json(self):
        with make_tree(good_tree_files()) as tmp:
            out = Path(tmp) / "evidence.json"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = v.main(["wiring", "--repo-root", tmp, "--out", str(out)])
            self.assertEqual(rc, 0)
            self.assertIn("[PASS] wiring: 12/12", buf.getvalue())
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(data["passed"])

            bad = Path(tmp) / "src" / "ps4_app" / "ps4_entry.cpp"
            bad.write_text(SHELL_ENTRY, encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                rc = v.main(["wiring", "--repo-root", tmp])
            self.assertEqual(rc, 2)

            rc = v.main(["wiring", "--repo-root", str(Path(tmp) / "missing")])
            self.assertEqual(rc, 1)

    def test_cli_verify_with_log_and_elf(self):
        with make_tree(good_tree_files()) as tmp:
            log = Path(tmp) / "telemetry.log"
            log.write_text(valid_telemetry_log(), encoding="utf-8")
            elf = Path(tmp) / "good.elf"
            elf.write_bytes(build_elf([
                "main", "BootFlow", "MainGameSession", "SearchRuntime",
                "UiFlowRuntime", "RealScreenRenderer", "EventRuntime",
                "PersistenceService", "VideoService", "Ps4AudioRuntime",
                "ReplayRuntimeInput", "Renderer", "AssetRegistry",
            ]))
            out = Path(tmp) / "verify.json"
            with redirect_stdout(io.StringIO()):
                rc = v.main([
                    "verify", "--repo-root", tmp, "--log", str(log),
                    "--elf", str(elf), "--out", str(out),
                ])
            self.assertEqual(rc, 0)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertTrue(data["passed"])
            self.assertEqual(data["checks_total"], 12 + 5 + 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
