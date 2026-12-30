#!/usr/bin/env python3
"""Deterministic ELF wiring verifier for p92 helper agent-38.

Verifies, on the actual GNM-ON PS4 runtime ELF (not source text alone), that
the recovered scoring/session/entry-flow modules are linked and reachable by
real direct call sites:

  main -> main::$_3 (present/overlay callback) -> dispatchEntryFlowInput
       -> RuntimeEngine::{beginNewGame,launchGameplay,openSearch,
                          completeSearch,pauseGame,openSettings,openSaveLoad}
       -> RuntimeEngine::Impl::launch_gameplay -> run_full_round_scenario
       -> MainGameSession + scoring::recovered / evaluate_victory_coin_reward
  RuntimeEngine::Impl::* -> RuntimeStateTelemetry::enter (STATE records)
  Ps4RuntimePorts::* -> device_markers format_* (p29 marker call sites)

It also records an observation when p86's separate dg_scoring_ui library
(scoring_ui.cpp + recovered_result_composition.cpp) is not part of the
drunken_goddess link closure.

Requires llvm-nm and llvm-objdump (LLVM >= 14). No network, no repo writes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

NM_SUFFIX = ".exe" if os.name == "nt" else ""
FUNC_RE = re.compile(r"^([0-9a-f]{16}) <(.+)>:$")
INS_RE = re.compile(r"^\s*([0-9a-f]+):\s+(?:[0-9a-f]{2} )+\s*(\S+)\s*(.*)$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_tool(name: str, llvm_bin: str | None) -> str:
    candidates = []
    if llvm_bin:
        candidates.append(Path(llvm_bin) / (name + NM_SUFFIX))
    found = shutil.which(name + NM_SUFFIX) or shutil.which(name)
    if found:
        candidates.append(Path(found))
    for c in (Path(r"C:\Program Files\LLVM\bin") / (name + NM_SUFFIX),
              Path("/usr/bin") / name, Path("/usr/lib/llvm-18/bin") / name):
        candidates.append(c)
    for c in candidates:
        if c.exists():
            return str(c)
    raise SystemExit(f"error: {name} not found (use --llvm-bin)")


def load_symbols(elf: Path, nm: str) -> tuple[list[tuple[int, str, str]], dict[int, list[str]]]:
    out = subprocess.check_output(
        [nm, "--defined-only", "--demangle", str(elf)],
        text=True, errors="replace")
    syms: list[tuple[int, str, str]] = []
    addr_map: dict[int, list[str]] = {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) != 3:
            continue
        addr_s, typ, name = parts
        try:
            addr = int(addr_s, 16)
        except ValueError:
            continue
        syms.append((addr, typ, name))
        if typ.lower() in ("t", "w"):
            addr_map.setdefault(addr, []).append(name)
    return syms, addr_map


def find_symbol(syms: list[tuple[int, str, str]], needle: str, prefix: bool = False) -> list[tuple[int, str, str]]:
    out = []
    for addr, typ, name in syms:
        if typ.lower() not in ("t", "w"):
            continue
        if prefix and name.startswith(needle):
            out.append((addr, typ, name))
        elif not prefix and needle in name:
            out.append((addr, typ, name))
    return out


def collect_xrefs(elf: Path, objdump: str, addr_map: dict[int, list[str]],
                  watch: dict[int, str]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Return (callers, callees) keyed by watched label name."""
    callers: dict[str, set[str]] = {}
    callees: dict[str, set[str]] = {}
    proc = subprocess.Popen(
        [objdump, "-d", "--demangle", str(elf)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, errors="replace", bufsize=1 << 20)
    assert proc.stdout is not None
    cur_name: str | None = None
    cur_addr = -1
    watch_names = {name for names in addr_map.values() for name in names if name in watch.values()}
    for line in proc.stdout:
        m = FUNC_RE.match(line)
        if m:
            cur_addr = int(m.group(1), 16)
            cur_name = m.group(2)
            continue
        if cur_name is None:
            continue
        m = INS_RE.match(line)
        if not m:
            continue
        mnem = m.group(2)
        if not (mnem.startswith("call") or mnem.startswith("jmp")):
            continue
        mm = re.search(r"0x([0-9a-f]+) <", m.group(3))
        if not mm:
            continue
        target_addr = int(mm.group(1), 16)
        if target_addr in watch:
            label = watch[target_addr]
            callers.setdefault(label, set()).add(cur_name)
        # record callees only for the entry router and launch_gameplay
        if "dispatchEntryFlowInput" in cur_name or "Impl::launch_gameplay" in cur_name:
            tnames = addr_map.get(target_addr) or []
            if tnames:
                callees.setdefault(cur_name, set()).add(tnames[0])
    proc.stdout.close()
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"error: llvm-objdump exited {rc}")
    return (
        {k: sorted(v) for k, v in callers.items()},
        {k: sorted(v) for k, v in callees.items()},
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--elf", required=True)
    ap.add_argument("--llvm-bin", default=None)
    ap.add_argument("--out", required=True, help="JSON output path")
    ap.add_argument("--md", default=None, help="optional Markdown summary path")
    args = ap.parse_args()

    elf = Path(args.elf)
    if not elf.is_file():
        raise SystemExit(f"error: ELF not found: {elf}")
    nm = find_tool("llvm-nm", args.llvm_bin)
    objdump = find_tool("llvm-objdump", args.llvm_bin)
    elf_bytes = elf.stat().st_size
    elf_sha = sha256_file(elf)
    syms, addr_map = load_symbols(elf, nm)

    checks: list[dict] = []
    observations: list[str] = []

    def check(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "passed": bool(ok), "detail": detail})

    def need_all(cid: str, group: str, needles: list[str]) -> None:
        missing = []
        found = []
        for n in needles:
            hits = find_symbol(syms, n)
            if not hits:
                missing.append(n)
            else:
                found.append(f"{n}@{hits[0][0]:#x}")
        check(cid, not missing,
              f"{len(found)}/{len(needles)} {group} symbols"
              + (f" missing={missing}" if missing else ""))

    main_syms = [s for s in syms if s[2] == "main"]
    check("entry_main_symbol", bool(main_syms),
          f"main={'@%#x' % main_syms[0][0] if main_syms else 'missing'} type={main_syms[0][1] if main_syms else '-'}")

    need_all("entry_flow_router_symbols", "entry router", [
        "dg::ps4app::dispatchEntryFlowInput(",
        "dg::ps4app::selectEntryFlowCommand(",
        "dg::ps4app::Ps4RuntimePorts::inputState(",
        "dg::ps4app::Ps4RuntimePorts::inputError(",
        "dg::ps4app::Ps4RuntimePorts::stepFrame(",
        "dg::ps4app::Ps4RuntimePorts::exitRequested(",
    ])
    need_all("runtime_engine_symbols", "RuntimeEngine", [
        "dg::ps4app::RuntimeEngine::beginNewGame(",
        "dg::ps4app::RuntimeEngine::launchGameplay(",
        "dg::ps4app::RuntimeEngine::openSearch(",
        "dg::ps4app::RuntimeEngine::completeSearch(",
        "dg::ps4app::RuntimeEngine::pauseGame(",
        "dg::ps4app::RuntimeEngine::openSettings(",
        "dg::ps4app::RuntimeEngine::openSaveLoad(",
        "dg::ps4app::RuntimeEngine::renderOverlay(",
        "dg::ps4app::RuntimeEngine::attachTelemetry(",
        "dg::ps4app::RuntimeEngine::finishStateTelemetry(",
        "dg::ps4app::RuntimeEngine::tick(",
        "dg::ps4app::RuntimeEngine::Impl::launch_gameplay(",
        "dg::ps4app::RuntimeEngine::Impl::begin_new_game(",
        "dg::ps4app::RuntimeEngine::Impl::tick(",
    ])
    need_all("scoring_core_symbols", "scoring core", [
        "dg::gameplay::scoring::evaluate_victory_coin_reward(",
        "dg::event_runtime::apply_fam_overkill(",
        "dg::gameplay::scoring::ScoringHooks::",
    ])
    scoring_recovered_fns = [
        (a, n) for a, t, n in syms
        if t in ("T", "W") and "dg::gameplay::scoring::recovered::" in n
    ]
    scoring_core_fns = [
        (a, n) for a, t, n in syms
        if t in ("T", "W") and "dg::gameplay::scoring::" in n and "scoring::recovered::" not in n
    ]
    needed_recovered = [
        "result_flow_json()",
        "apply_level_row(",
        "apply_game_over_growth(",
        "build_rank_thresholds(",
        "add_battle_xp(",
        "get_effective_trick_rank(",
    ]
    missing_rec = []
    for needle in needed_recovered:
        if not any(needle in n for _, n in scoring_recovered_fns):
            missing_rec.append(needle)
    check("scoring_recovered_symbols",
          len(scoring_recovered_fns) >= 20 and not missing_rec,
          f"recovered_fns={len(scoring_recovered_fns)} scoring_core_fns={len(scoring_core_fns)}"
          + (f" missing={missing_rec}" if missing_rec else ""))

    need_all("session_symbols", "MainGameSession/session", [
        "dg::gameplay::session::MainGameSession::MainGameSession(",
        "dg::gameplay::session::MainGameSession::enter_from_map(",
        "dg::gameplay::session::MainGameSession::install(",
        "dg::gameplay::session::MainGameSession::pump(",
        "dg::gameplay::session::MainGameSession::enter_state(",
        "dg::gameplay::session::MainGameSession::enter_ending(",
        "dg::gameplay::session::MainGameSession::hash_trace(",
        "dg::gameplay::session::run_full_round_scenario(",
        "BustBartenderState::on_enter(",
    ])
    need_all("telemetry_symbols", "RuntimeStateTelemetry", [
        "dg::ps4app::RuntimeStateTelemetry::enter(",
        "dg::ps4app::RuntimeStateTelemetry::finish(",
        "dg::ps4app::RuntimeStateTelemetry::makeSummaryLine(",
        "dg::ps4app::RuntimeStateTelemetry::missingStates(",
    ])
    marker_names = [
        "dg::ps4app::format_audio_marker(",
        "dg::ps4app::audio_marker_passed(",
        "dg::ps4app::format_pad_marker(",
        "dg::ps4app::pad_marker_passed(",
        "dg::ps4app::format_video_marker(",
        "dg::ps4app::video_marker_passed(",
        "dg::ps4app::format_saves_marker(",
        "dg::ps4app::saves_marker_passed(",
        "dg::ps4app::format_cleanup_marker(",
        "dg::ps4app::cleanup_marker_passed(",
        "dg::ps4app::format_console_commands_payload(",
        "dg::ps4app::run_console_commands_checks(",
        "dg::ps4app::measure_file_bytes(",
    ]
    need_all("device_marker_and_p29_symbols", "device markers/p29", marker_names)

    # Build watch map: canonical label -> address for xref targets.
    watch: dict[int, str] = {}

    def watch_needed(needle: str, label: str) -> int | None:
        hits = find_symbol(syms, needle)
        if not hits:
            return None
        watch.setdefault(hits[0][0], label)
        return hits[0][0]

    watch_needed("dg::gameplay::scoring::evaluate_victory_coin_reward(", "evaluate_victory_coin_reward")
    watch_needed("dg::gameplay::session::run_full_round_scenario(", "run_full_round_scenario")
    watch_needed("dg::ps4app::RuntimeEngine::Impl::launch_gameplay(", "Impl::launch_gameplay")
    for fn in ("beginNewGame", "launchGameplay", "openSearch", "completeSearch",
               "pauseGame", "openSettings", "openSaveLoad"):
        watch_needed(f"dg::ps4app::RuntimeEngine::{fn}(", f"RuntimeEngine::{fn}")
    watch_needed("dg::ps4app::dispatchEntryFlowInput(", "dispatchEntryFlowInput")
    watch_needed("dg::ps4app::RuntimeStateTelemetry::enter(", "RuntimeStateTelemetry::enter")
    watch_needed("dg::gameplay::session::MainGameSession::MainGameSession(", "MainGameSession::ctor")
    watch_needed("dg::gameplay::session::MainGameSession::enter_from_map(", "MainGameSession::enter_from_map")
    watch_needed("dg::gameplay::session::MainGameSession::hash_trace(", "MainGameSession::hash_trace")
    watch_needed("dg::gameplay::scoring::recovered::apply_level_row(", "scoring_recovered::apply_level_row")
    watch_needed("dg::gameplay::scoring::recovered::build_rank_thresholds(", "scoring_recovered::build_rank_thresholds")
    for label in ("format_audio_marker", "format_pad_marker", "format_video_marker",
                  "format_saves_marker", "format_cleanup_marker"):
        watch_needed(f"dg::ps4app::{label}(", label)
    watch_needed("BustBartenderState::on_enter(", "BustBartenderState::on_enter")

    callers, callees = collect_xrefs(elf, objdump, addr_map, watch)

    def has_caller(label: str, substr: str) -> bool:
        return any(substr in c for c in callers.get(label, []))

    def xref_check(cid: str, label: str, required_substr: str) -> None:
        cs = callers.get(label, [])
        check(cid, any(required_substr in c for c in cs),
              f"{label} <- {len(cs)} caller(s)"
              + (f"; match={required_substr}" if any(required_substr in c for c in cs) else "; no match")
              + (f"; callers={[c[:95] for c in cs[:4]]}" if cs else ""))

    xref_check("xref_entry_to_router", "dispatchEntryFlowInput", "main::$_")
    for fn in ("beginNewGame", "launchGameplay", "openSearch", "completeSearch",
               "pauseGame", "openSettings", "openSaveLoad"):
        xref_check(f"xref_router_to_{fn}", f"RuntimeEngine::{fn}", "dispatchEntryFlowInput")
    router_callees = []
    for k, v in callees.items():
        if "dispatchEntryFlowInput" in k:
            router_callees = v
            break
    router_targets = [
        "RuntimeEngine::beginNewGame(", "RuntimeEngine::launchGameplay(",
        "RuntimeEngine::openSearch(", "RuntimeEngine::completeSearch(",
        "RuntimeEngine::pauseGame(", "RuntimeEngine::openSettings(",
        "RuntimeEngine::openSaveLoad(",
    ]
    missing_router = [t for t in router_targets if not any(t in c for c in router_callees)]
    check("router_callees_complete", not missing_router,
          f"dispatchEntryFlowInput direct callees={len(router_callees)}"
          + (f" missing={missing_router}" if missing_router else ""))

    xref_check("xref_launch_to_session", "run_full_round_scenario", "RuntimeEngine::Impl::launch_gameplay")
    xref_check("xref_launch_to_scoring", "evaluate_victory_coin_reward", "BustBartenderState::on_enter")
    xref_check("xref_launch_to_main_game_session", "MainGameSession::ctor", "run_full_round_scenario")
    xref_check("xref_launch_to_session_enter", "MainGameSession::enter_from_map", "run_full_round_scenario")
    xref_check("xref_launch_to_session_hash", "MainGameSession::hash_trace", "run_full_round_scenario")

    telemetry_callers = callers.get("RuntimeStateTelemetry::enter", [])
    engine_callers = [c for c in telemetry_callers if "RuntimeEngine::Impl::" in c]
    check("xref_engine_state_telemetry", len(engine_callers) >= 7,
          f"RuntimeStateTelemetry::enter <- {len(telemetry_callers)} callers, "
          f"{len(engine_callers)} RuntimeEngine::Impl state transitions: "
          f"{[c.split('::Impl::')[-1].split('(')[0] for c in engine_callers]}")

    marker_expected = {
        "format_audio_marker": "Ps4RuntimePorts::",
        "format_pad_marker": "Ps4RuntimePorts::",
        "format_video_marker": "Ps4RuntimePorts::",
        "format_saves_marker": "Ps4RuntimePorts::",
        "format_cleanup_marker": "Ps4RuntimePorts::",
    }
    marker_ok = True
    marker_detail = []
    for label, substr in marker_expected.items():
        cs = callers.get(label, [])
        ok = any(substr in c for c in cs)
        marker_ok = marker_ok and ok
        marker_detail.append(f"{label}={'yes' if ok else 'no'}({len(cs)})")
    check("xref_markers_in_ports", marker_ok, " ".join(marker_detail))

    xref_check("xref_scoring_recovered_chain", "scoring_recovered::apply_level_row", "add_battle_xp")
    build_cs = callers.get("scoring_recovered::build_rank_thresholds", [])
    check("xref_scoring_recovered_ranks",
          any("get_effective_trick_rank" in c or "trick_rank_thresholds" in c for c in build_cs),
          f"build_rank_thresholds <- {[c.split('(')[0] for c in build_cs[:4]]}")

    # Informational: separate dg_scoring_ui library status.
    scoring_ui_syms = [n for _, _, n in syms if "dg::scoring_ui::" in n]
    if scoring_ui_syms:
        observations.append(
            f"dg_scoring_ui symbols present in ELF: {len(scoring_ui_syms)}")
    else:
        observations.append(
            "dg_scoring_ui (scoring_ui.cpp + recovered_result_composition.cpp) has 0 "
            "symbols in this ELF: not in drunken_goddess link closure (separate CMake "
            "target dg_scoring_ui, linked only by scoring_ui tests/tools). Runtime "
            "scoring/session wiring in this ELF goes through dg_scoring "
            "(scoring.cpp + scoring_recovered.cpp) via run_full_round_scenario; "
            "recovered_result_composition is not exercised on the console ELF.")

    passed = sum(1 for c in checks if c["passed"])
    total = len(checks)
    result = {
        "tool": "tools/ps4/p92/agent38/verify_elf_wiring.py",
        "elf": str(elf),
        "elf_bytes": elf_bytes,
        "elf_sha256": elf_sha,
        "passed": passed == total,
        "checks_passed": passed,
        "checks_total": total,
        "checks": checks,
        "callers": callers,
        "observations": observations,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for c in checks:
        print(f"[{'PASS' if c['passed'] else 'FAIL'}] {c['id']}: {c['detail']}")
    for o in observations:
        print(f"[NOTE] {o}")
    print(f"summary: {passed}/{total} checks passed; elf_bytes={elf_bytes} elf_sha256={elf_sha}")
    if args.md:
        lines = [
            "# p92 ELF scoring/session wiring verification (agent-38)",
            "",
            f"- ELF: `{elf.name}` ({elf_bytes:,} bytes)",
            f"- SHA-256: `{elf_sha}`",
            f"- Result: **{passed}/{total} checks passed**",
            "",
            "| Check | Result | Detail |",
            "|---|---|---|",
        ]
        for c in checks:
            lines.append(f"| `{c['id']}` | {'PASS' if c['passed'] else 'FAIL'} | {c['detail'].replace('|', '/')} |")
        lines += ["", "## Observations", ""] + [f"- {o}" for o in observations] + [""]
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text("\n".join(lines), encoding="utf-8")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
