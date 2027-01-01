#!/usr/bin/env python3
"""p20 helper agent-21 — independent host reference-flow oracle (split 1/4).

This tool builds and drives a deterministic full-playthrough host trace in the
canonical ``dg-parity-trace-v1`` JSONL schema (``tools/parity/schema.py``):

  boot/title/video/pause/settings
      real ``dg_boot_harness_cli --scenario replay_boot_flow --fresh
      --persistence-boot-save`` trace (fixed 60 Hz).  The sub-trace finishes at
      Title with ``summary.result == "quit"``; its summary is dropped and the
      driver stages below are appended with a tick offset after its last tick.

  menu
      ``dg::gameplay::menu::GameMenuFlow`` (WB_GameMenu native p05 Q6 flow) in
      ``reference_flow_driver.cpp``: Title confirm cancel/reopen/OK -> OpenLevel,
      Quit confirm -> console "quit", Back -> exit animation -> RequestClose.

  audio
      ``dg::audio::CueManifest`` + ``CueController`` over the committed
      ``data/audio/audio_cue_manifest.json``: lookup-only ``CS_Menu_Exit``
      resolution and a real ``playSe`` dispatch of
      ``SC_MainGame_Board_Count_Down``.  Converted original PCM clips are not
      present on the build host, so a test-only 1-frame silence clip is
      supplied through ``MemoryCueAssetProvider`` to exercise the real
      resolve/pool/mixer dispatch path (labelled in the trace event).

  bar_round
      ``dg::gameplay::session::run_full_round_scenario(seed)`` structured rows.

  search
      ``dg::gameplay::search_runtime::SearchRuntime`` over
      ``search::default_catalog()``: win start, spot interactions, fixed-spot
      soul ``SOULS_SPECIAL_SILVER01`` -> ``KEY_SILVER``, rabbit +50 coins, bar
      drink, level win/advance, real event log + progress snapshot.

  result
      recovered scoring: ``calc_victory_coin_reward`` (U08/H7 vector -> 90),
      ``calc_drink_deck_bonus`` (H8/U09 vector -> 43), ``is_fam_overkill`` and
      ``make_signed_number_text`` UI text.

  save/load
      ``dg::persistence::PersistenceService`` slot 2 create on a fresh save
      root, then a fresh service instance load verified field-equal.  The
      Python composer computes the real ``slot_2.sav`` SHA-256/size and
      enriches the save/load records.

The runner never touches any file owned by the p20 owner or sibling helpers;
all artifacts are new files under
``tools/parity/p20_agent21_reference_flow/``, ``tests/parity/`` and
``analysis/parity/`` (small derived evidence only; raw traces stay outside the
repository).

Usage::

    python tools/parity/p20_agent21_reference_flow/run_reference_flow.py \\
        --build-dir ../build-p20 \\
        --output /path/to/trace.jsonl \\
        --evidence analysis/parity/p20_agent21_reference_flow_evidence.json
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from tools.parity import schema as parity_schema  # noqa: E402

TOOL_NAME = "p20_agent21_reference_flow"
EVIDENCE_SCHEMA = "dg-p20-agent21-reference-flow-evidence-v1"
SCENARIO = "p20_agent21_full_playthrough"
BOOT_SCENARIO = "replay_boot_flow"
SEED = 20261229
SLOT = "2"
SLOT_FILE_NAME = "slot_2.sav"
TICK_RATE = 60

#: p20 acceptance screens (same profile exercised by the p20 trace tool).
REQUIRED_SCREENS: Tuple[str, ...] = (
    "boot",
    "title",
    "menu",
    "bar_round",
    "search",
    "result",
    "pause",
    "settings",
    "save",
    "load",
)
REQUIRED_CUE_TYPES: Tuple[str, ...] = (
    "input",
    "event",
    "audio",
    "video",
    "ui",
    "save",
)

#: Host build static libraries linked into the standalone driver (no root
#: CMakeLists.txt change; owner agent-44 owns the repo build configuration).
DRIVER_LIBS: Tuple[str, ...] = (
    "libdg_gameplay_session.a",
    # fix12: main_game_session links the recovered story bundle/runtime state
    # (a49 R2-3 bridge + a16/a13 decoded scripts); the standalone driver must
    # provide these static archives inside the --start-group as well.
    "libdg_story.a",
    "libdg_event_runtime.a",
    "libdg_gameplay_rules.a",
    "libdg_bar_rules.a",
    "libdg_scoring.a",
    "libdg_gameplay_data.a",
    "libdg_fam_runtime.a",
    "libdg_avsync.a",
    "libdg_core_state.a",
    "libdg_render.a",
    "libdg_video.a",
    "libdg_platform.a",
    "libdg_audio.a",
    "libdg_text.a",
    "libdg_search_runtime.a",
    # p16 merged search placement bridge (dg_search_runtime links it PUBLIC).
    "libdg_search_native_placement.a",
    "libdg_search_p16_agent39.a",
    "libdg_save.a",
    "libdg_persistence.a",
    "libdg_search_collection.a",
    "libdg_boot_sequence.a",
    "libdg_game_menu_flow.a",
    "libdg_scoring_ui.a",
    "libdg_ui.a",
    "libdgpack.a",
    "libdg_core.a",
)
DRIVER_INCLUDES: Tuple[str, ...] = (
    "src",
    "src/save/include",
    "src/persistence/include",
    "src/audio/include",
)
SYSTEM_LIBS: Tuple[str, ...] = (
    "-lwinmm",
    "-luser32",
    "-lgdi32",
    "-lwinspool",
    "-lshell32",
    "-lole32",
    "-loleaut32",
    "-luuid",
    "-lcomdlg32",
    "-ladvapi32",
)


class ReferenceFlowError(RuntimeError):
    """Raised when any stage of the reference flow fails."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> Tuple[str, int]:
    target = Path(path)
    if not target.is_file():
        raise ReferenceFlowError(f"file not found for digest: {target}")
    data = target.read_bytes()
    return sha256_bytes(data), len(data)


def _run(
    cmd: Sequence[str],
    *,
    cwd: Optional[Path] = None,
    timeout: int = 900,
    what: str = "command",
) -> subprocess.CompletedProcess:
    try:
        proc = subprocess.run(
            [str(part) for part in cmd],
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ReferenceFlowError(f"{what}: executable not found: {exc}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ReferenceFlowError(f"{what}: timed out after {timeout}s") from exc
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        stdout = proc.stdout.decode("utf-8", errors="replace").strip()
        tail = (stderr or stdout)[-2000:]
        raise ReferenceFlowError(
            f"{what} failed with exit code {proc.returncode}: {tail}"
        )
    return proc


def default_compiler(build_dir: Path) -> str:
    env = os.environ.get("CXX") or os.environ.get("DG_P20_21_CXX")
    if env:
        return env
    cached = build_dir / "CMakeCache.txt"
    if cached.is_file():
        for line in cached.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("CMAKE_CXX_COMPILER:") and "=" in line:
                value = line.split("=", 1)[1].strip()
                if value:
                    return value
    if os.name == "nt":
        mingw = Path("C:/mingw64/bin/g++.exe")
        if mingw.is_file():
            return str(mingw)
    found = shutil.which("g++") or shutil.which("c++")
    if not found:
        raise ReferenceFlowError("no C++ compiler found (set CXX or pass --cxx)")
    return found


def build_driver(
    repo_root: Path,
    build_dir: Path,
    out_exe: Path,
    *,
    compiler: Optional[str] = None,
    timeout: int = 900,
) -> Path:
    """Compile the standalone driver against the host build static libraries."""
    repo_root = Path(repo_root).resolve()
    build_dir = Path(build_dir).resolve()
    out_exe = Path(out_exe).resolve()
    source = repo_root / "tools" / "parity" / "p20_agent21_reference_flow" / "reference_flow_driver.cpp"
    if not source.is_file():
        raise ReferenceFlowError(f"driver source missing: {source}")
    lib_dir = build_dir / "lib"
    missing = [name for name in DRIVER_LIBS if not (lib_dir / name).is_file()]
    if missing:
        raise ReferenceFlowError(
            "host build static libraries missing from "
            f"{lib_dir}: {', '.join(missing)} (build the CMake tree first)"
        )
    cxx = compiler or default_compiler(build_dir)
    out_exe.parent.mkdir(parents=True, exist_ok=True)
    cmd: List[str] = [
        cxx,
        "-std=c++20",
        "-O2",
        "-DNDEBUG",
        "-DDG_PLATFORM_WINDOWS=1",
        "-DDG_PLATFORM_LINUX=0",
        "-DDG_PLATFORM_PS4=0",
    ]
    cmd += [f"-I{(repo_root / inc).as_posix()}" for inc in DRIVER_INCLUDES]
    cmd += [source.as_posix(), "-o", out_exe.as_posix(), "-Wl,--start-group"]
    cmd += [(lib_dir / lib).as_posix() for lib in DRIVER_LIBS]
    cmd += ["-Wl,--end-group"]
    cmd += list(SYSTEM_LIBS)
    _run(cmd, what="driver compile")
    if not out_exe.is_file():
        raise ReferenceFlowError(f"driver compile produced no binary at {out_exe}")
    return out_exe


def boot_harness_exe(build_dir: Path) -> Path:
    build_dir = Path(build_dir).resolve()
    candidates = [
        build_dir / "bin" / "dg_boot_harness_cli.exe",
        build_dir / "bin" / "dg_boot_harness_cli",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ReferenceFlowError(
        f"dg_boot_harness_cli not found under {build_dir / 'bin'}"
    )


def run_boot_harness(
    build_dir: Path,
    repo_root: Path,
    out_dir: Path,
    scenario: str = BOOT_SCENARIO,
    *,
    timeout: int = 300,
) -> Tuple[List[Dict[str, Any]], str, Dict[str, Any]]:
    """Run the real boot harness scenario and return (records, raw_sha, meta)."""
    out_dir = Path(out_dir).resolve()
    cli = boot_harness_exe(build_dir)
    cmd = [
        str(cli),
        "--repo-root",
        Path(repo_root).resolve().as_posix(),
        "--output-dir",
        out_dir.as_posix(),
        "--scenario",
        scenario,
        "--fresh",
        "--persistence-boot-save",
    ]
    _run(cmd, what="boot harness")
    trace_path = out_dir / "trace.jsonl"
    if not trace_path.is_file():
        raise ReferenceFlowError(f"boot harness produced no trace at {trace_path}")
    raw = trace_path.read_bytes()
    records = parity_schema.parse_trace_file(trace_path)
    summary = records[-1]
    meta = {
        "scenario": scenario,
        "flags": ["--fresh", "--persistence-boot-save"],
        "records": len(records),
        "raw_sha256": sha256_bytes(raw),
        "raw_bytes": len(raw),
        "summary_result": summary.get("result"),
        "summary_final_screen": summary.get("final_screen"),
        "summary_tick": summary.get("tick"),
        "ticks": summary.get("counters", {}).get("ticks"),
    }
    return records, sha256_bytes(raw), meta


def run_driver(
    driver: Path,
    repo_root: Path,
    save_root: Path,
    seed: int = SEED,
    *,
    timeout: int = 300,
) -> List[Dict[str, Any]]:
    """Run the compiled reference-flow driver and parse its JSONL records."""
    cmd = [
        str(Path(driver).resolve()),
        "--repo-root",
        Path(repo_root).resolve().as_posix(),
        "--save-root",
        Path(save_root).resolve().as_posix(),
        "--seed",
        str(seed),
    ]
    proc = _run(cmd, what="reference_flow_driver")
    try:
        text = proc.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ReferenceFlowError(f"driver stdout is not UTF-8: {exc}") from exc
    # std::cout in text mode on Windows emits CRLF line endings; normalize to
    # LF (the trace file itself is written LF-only by write_trace_file).
    text = text.replace("\r\n", "\n")
    if "\r" in text:
        raise ReferenceFlowError("driver stdout contains stray CR characters")
    records: List[Dict[str, Any]] = []
    for lineno, line in enumerate(text.split("\n"), 1):
        if not line:
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ReferenceFlowError(
                f"driver stdout line {lineno} is not valid JSON: {exc}"
            ) from exc
        if not isinstance(value, dict):
            raise ReferenceFlowError(f"driver stdout line {lineno} is not an object")
        records.append(value)
    if not records:
        raise ReferenceFlowError("driver produced no records")
    return records


def locate_slot_file(save_root: Path, slot: int = 2) -> Path:
    save_root = Path(save_root).resolve()
    expected = save_root / "save" / "slots" / f"slot_{slot}.sav"
    if expected.is_file():
        return expected
    fallback = save_root / "slots" / f"slot_{slot}.sav"
    if fallback.is_file():
        return fallback
    matches = sorted(save_root.rglob(f"slot_{slot}.sav"))
    if matches:
        return matches[0]
    raise ReferenceFlowError(f"slot {slot} save file not found under {save_root}")


def _events(
    body: Sequence[Dict[str, Any]], name: str, **want: Any
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for record in body:
        if record.get("type") != "event" or record.get("name") != name:
            continue
        data = record.get("data", {})
        if all(data.get(key) == value for key, value in want.items()):
            out.append(record)
    return out


def _first_event(body: Sequence[Dict[str, Any]], name: str, **want: Any) -> Dict[str, Any]:
    found = _events(body, name, **want)
    if not found:
        raise ReferenceFlowError(f"driver record missing event {name} {want}")
    return found[0]


def _states(body: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [r for r in body if r.get("type") == "state"]


# ---------------------------------------------------------------------------
# Composition: boot sub-trace + driver stages -> canonical dg-parity-trace-v1
# ---------------------------------------------------------------------------


def compose_trace(
    boot_records: Sequence[Dict[str, Any]],
    driver_records: Sequence[Dict[str, Any]],
    slot_path: Path,
    *,
    seed: int = SEED,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Merge the boot harness trace and driver records into one trace."""
    if len(boot_records) < 3:
        raise ReferenceFlowError("boot trace is too short")
    if boot_records[0].get("type") != "header" or boot_records[-1].get("type") != "summary":
        raise ReferenceFlowError("boot trace must have header first and summary last")
    boot_header = boot_records[0]
    boot_summary = boot_records[-1]
    boot_body = [copy.deepcopy(r) for r in boot_records[1:-1]]

    save_sha, save_size = sha256_file(slot_path)

    driver_copy = [copy.deepcopy(r) for r in driver_records]
    prev_tick = -1
    for record in driver_copy:
        tick = record.get("tick")
        if not isinstance(tick, int) or isinstance(tick, bool) or tick < 0:
            raise ReferenceFlowError(f"driver record has invalid tick: {record!r}")
        if tick < prev_tick:
            raise ReferenceFlowError("driver records are not in non-decreasing tick order")
        prev_tick = tick
    if boot_body:
        last_boot_tick = max(int(r.get("tick", 0)) for r in boot_body)
        if last_boot_tick > boot_summary["tick"]:
            raise ReferenceFlowError("boot body tick exceeds boot summary tick")

    # Driver-relative events used for metrics (before offsetting).
    bar_done = _first_event(driver_copy, "bar_round.completed")
    search_log = _first_event(driver_copy, "search.event_log")
    search_progress = _first_event(driver_copy, "search.progress")
    rabbit = _first_event(driver_copy, "search.rabbit_resolved")
    reward = _first_event(driver_copy, "result.victory_reward")
    bonus = _first_event(driver_copy, "result.drink_deck_bonus")

    # Enrich the driver's single slot-2 save/load pair with the real saved
    # file digest and size, and refuse inconsistent driver state.
    saves = [
        r for r in driver_copy
        if r.get("type") == "save" and r.get("action") == "save"
    ]
    loads = [
        r for r in driver_copy
        if r.get("type") == "save" and r.get("action") == "load"
    ]
    if len(saves) != 1 or len(loads) != 1:
        raise ReferenceFlowError(
            f"expected exactly one driver save and one load record, got {len(saves)}/{len(loads)}"
        )
    for record in saves + loads:
        if record.get("slot") != SLOT or record.get("result") != "ok":
            raise ReferenceFlowError(f"unexpected driver save record: {record!r}")
        record["sha256"] = save_sha
        record["size"] = save_size
    if saves[0]["tick"] > loads[0]["tick"]:
        raise ReferenceFlowError("driver load recorded before save")
    if _first_event(driver_copy, "save.slot_created", slot=2).get("data", {}).get("coins") != 550:
        raise ReferenceFlowError("driver save.slot_created coins mismatch")
    verified = _first_event(driver_copy, "load.slot_verified")
    if verified.get("data", {}).get("equal") != 1 or verified.get("data", {}).get("usable") != 1:
        raise ReferenceFlowError("driver load.slot_verified did not confirm equal/usable")

    offset = int(boot_summary["tick"]) + 1
    for record in driver_copy:
        record["tick"] = int(record["tick"]) + offset

    body: List[Dict[str, Any]] = boot_body + driver_copy

    # Referenced screens (state screen/from, ui screen, summary final_screen).
    final_screen = ""
    last_state = _states(body)[-1] if _states(body) else None
    if last_state is not None:
        final_screen = last_state["screen"]
    if final_screen not in parity_schema.SCREENS:
        raise ReferenceFlowError(f"invalid final screen {final_screen!r}")
    referenced: set = set()
    for record in body:
        rtype = record.get("type")
        if rtype == "state":
            referenced.add(record.get("screen"))
            if "from" in record:
                referenced.add(record.get("from"))
        elif rtype == "ui" and "screen" in record:
            referenced.add(record.get("screen"))
    referenced.add(final_screen)
    screens = [screen for screen in parity_schema.SCREENS if screen in referenced]
    missing_screens = [s for s in REQUIRED_SCREENS if s not in screens]
    if missing_screens:
        raise ReferenceFlowError(f"composed trace misses required screens: {missing_screens}")

    type_counts: Dict[str, int] = {}
    for record in body:
        type_counts[record["type"]] = type_counts.get(record["type"], 0) + 1

    metrics: Dict[str, Any] = {
        "seed": seed,
        "slot": SLOT,
        "save_sha256": save_sha,
        "save_size": save_size,
        "tick_offset": offset,
        # fix12 helper a29: publish the save/load tick deltas so the pin audit
        # can check the slot 2 tick pins (627/629 on the final tree) against
        # fresh evidence instead of relying on untracked literals.
        "save_tick_delta": int(saves[0]["tick"]) - offset,
        "load_tick_delta": int(loads[0]["tick"]) - offset,
        "boot": {
            "scenario": BOOT_SCENARIO,
            "records": len(boot_records),
            "body_records": len(boot_body),
            "summary_result": boot_summary.get("result"),
            "summary_final_screen": boot_summary.get("final_screen"),
            "ticks": boot_summary.get("counters", {}).get("ticks"),
            "last_tick": boot_summary.get("tick"),
        },
        "driver": {
            "records": len(driver_copy),
            "local_ticks": prev_tick + 1,
            "first_global_tick": offset,
            "last_global_tick": offset + prev_tick,
        },
        "bar_round": {
            "entries": bar_done.get("data", {}).get("entries"),
            "ticks": bar_done.get("data", {}).get("ticks"),
            "visited_states": bar_done.get("data", {}).get("visited_states"),
            "trace_hash": bar_done.get("data", {}).get("trace_hash"),
        },
        "search": {
            "events": search_log.get("data", {}).get("events"),
            "event_log_hash": search_log.get("data", {}).get("hash"),
            "coins": search_progress.get("data", {}).get("coins"),
            "rabbit_coin_awarded": rabbit.get("data", {}).get("coin_awarded"),
        },
        "result": {
            "victory_coin_reward": reward.get("data", {}).get("reward"),
            "drink_deck_bonus": bonus.get("data", {}).get("bonus"),
        },
        "body_type_counts": type_counts,
        "driver_stage_events": {
            "menu_actions": len([
                r for r in driver_copy
                if r.get("type") == "event" and str(r.get("name", "")).startswith("menu.action.")
            ]),
            "bar_round_steps": len([
                r for r in driver_copy
                if r.get("type") == "event" and str(r.get("name", "")).startswith("bar_round.step.")
            ]),
            "search_events": len([
                r for r in driver_copy
                if r.get("type") == "event" and str(r.get("name", "")).startswith("search.event.")
            ]),
        },
    }

    provenance = (
        "Port host reference-flow oracle from real recovered port modules: "
        "dg_boot_harness_cli replay_boot_flow + reference_flow_driver "
        "(GameMenuFlow p05 Q6, CueManifest/CueController, "
        "gameplay::session::run_full_round_scenario, SearchRuntime, "
        "scoring_recovered + recovered_result_composition, PersistenceService). "
        "No original exe golden captured (originals absent on build host)."
    )
    description = (
        "Deterministic p20 helper agent-21 host full-playthrough reference trace: "
        "boot notice + EN logo video T_PRERENDER_OP_EN (2433 ticks) -> title; "
        "WB_GameMenu confirm/quit/back flow; cue manifest resolve + SoundCue "
        "dispatch; bar_round full round seed 20261229 (598 structured entries, "
        "trace_hash 84d8b725fc947348); search win start -> Gramophone/BookPile -> "
        "WallMirror SOULS_SPECIAL_SILVER01 -> KEY_SILVER -> RabbitBarTable +50 "
        "-> bar drink -> level win/advance 1->2; result victory reward +90 / "
        "deck bonus +43; PersistenceService slot 2 DGRS save + fresh-instance "
        "load verified -> title."
    )
    evidence = (
        "Stage provenance. boot/title/video/pause/settings: dg_boot_harness_cli "
        "--scenario replay_boot_flow --fresh --persistence-boot-save at fixed 60 Hz "
        "(Boot.umap ExecuteUbergraph order and BCS VAs from task p48, e.g. "
        "ShouldPlayBootFlow 0x144cd22d0; logo media_end 40.541667 s = 2433 ticks; "
        "sub-trace summary result=quit at title is replaced by the composite "
        "summary after continuation; its system save load/save pair matches). "
        "menu: dg::gameplay::menu::GameMenuFlow (WB_GameMenu Q6: ctor 0x144e5e450, "
        "deferred confirm 0x144e5e7e0, TitleButton 0x144e617d0, QuitButton "
        "0x144e617b0, BackButton 0x144e5fc80; SYS_05BTN_MNU_040/041, "
        "OpenLevel Boot.Boot From=Menu?, console quit). audio: real "
        "data/audio/audio_cue_manifest.json via CueManifest+CueController; "
        "CS_Menu_Exit lookup-only resolution (me/me007 + SYS_EXIT_000/010/020); "
        "SC_MainGame_Board_Count_Down playSe status Ok (9 variants) using a "
        "host test-only 1-frame silence provider clip because converted original "
        "PCM is absent on this host. bar_round: run_full_round_scenario(seed=20261229). "
        "search: SearchRuntime over search::default_catalog() (14 real events, "
        "event_log_hash ee348ba7ab83a6e8, level 1->2). result: scoring_recovered "
        "calc_victory_coin_reward -> 90, calc_drink_deck_bonus -> 43, "
        "make_signed_number_text '+90'/'+ 43', is_fam_overkill false. "
        "save/load: PersistenceService slot 2 created and reloaded by a fresh "
        f"service instance with equal fields; slot_2.sav sha256={save_sha} "
        f"size={save_size}; driver ticks offset by {offset} after the boot section."
    )
    if len(provenance) > 512 or len(description) > 2000 or len(evidence) > 4000:
        raise ReferenceFlowError(
            "header metadata exceeds schema limits: "
            f"provenance={len(provenance)} description={len(description)} evidence={len(evidence)}"
        )

    header: Dict[str, Any] = {
        "type": "header",
        "schema": parity_schema.TRACE_SCHEMA,
        "scenario": SCENARIO,
        "source": "port",
        "provenance": provenance,
        "screens": screens,
        "tick_rate": TICK_RATE,
        "session": "p20-agent21-reference-flow",
        "capture_tool": "p20_agent21_reference_flow (dg_boot_harness_cli + reference_flow_driver)",
        "description": description,
        "evidence": evidence,
    }

    body_counts: Dict[str, int] = dict(type_counts)
    counters: Dict[str, Any] = {
        "records.total": len(body) + 2,
        "records.body": len(body),
        "records.boot": len(boot_body),
        "records.driver": len(driver_copy),
        "counts.input": body_counts.get("input", 0),
        "counts.state": body_counts.get("state", 0),
        "counts.event": body_counts.get("event", 0),
        "counts.score": body_counts.get("score", 0),
        "counts.ui": body_counts.get("ui", 0),
        "counts.audio": body_counts.get("audio", 0),
        "counts.video": body_counts.get("video", 0),
        "counts.save": body_counts.get("save", 0),
        "ticks.total": offset + prev_tick + 1,
        "tick.offset": offset,
        "seed": seed,
        "slot": 2,
        "save.bytes": save_size,
        "save.sha256": save_sha,
        "bar_round.entries": bar_done["data"]["entries"],
        "bar_round.ticks": bar_done["data"]["ticks"],
        "bar_round.trace_hash": bar_done["data"]["trace_hash"],
        "search.events": search_log["data"]["events"],
        "search.event_log_hash": search_log["data"]["hash"],
        "search.coins": search_progress["data"]["coins"],
        "rabbit.coin_awarded": rabbit["data"]["coin_awarded"],
        "result.victory_coin_reward": reward["data"]["reward"],
        "result.drink_deck_bonus": bonus["data"]["bonus"],
    }
    summary_tick = max(int(r.get("tick", 0)) for r in body)
    summary: Dict[str, Any] = {
        "type": "summary",
        "tick": summary_tick,
        "result": "ok",
        "final_screen": final_screen,
        "counters": counters,
    }

    records: List[Dict[str, Any]] = [header] + body + [summary]
    errors = parity_schema.validate_trace(records)
    if errors:
        raise ReferenceFlowError(
            "composed trace failed schema validation: " + "; ".join(errors[:8])
        )
    metrics["boot_header_description"] = boot_header.get("description", "")[:120]
    metrics["screens"] = screens
    metrics["final_screen"] = final_screen
    metrics["total_records"] = len(records)
    metrics["total_ticks"] = summary_tick + 1
    metrics["record_counts"] = _count_types(records)
    return records, metrics


def _count_types(records: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for record in records:
        rtype = str(record.get("type"))
        counts[rtype] = counts.get(rtype, 0) + 1
    return counts


# ---------------------------------------------------------------------------
# Oracle assertions over the composed trace
# ---------------------------------------------------------------------------


class Oracle:
    def __init__(self, records: Sequence[Dict[str, Any]]) -> None:
        self.records = list(records)
        self.header = self.records[0]
        self.summary = self.records[-1]
        self.body = self.records[1:-1]
        self.states = _states(self.body)
        self.checks: Dict[str, bool] = {}
        self.failures: List[str] = []

    def check(self, check_id: str, condition: Any, detail: str = "") -> bool:
        ok = bool(condition)
        if check_id in self.checks:
            self.checks[check_id] = self.checks[check_id] and ok
        else:
            self.checks[check_id] = ok
        if not ok:
            self.failures.append(f"{check_id}: {detail or 'check failed'}")
        return ok

    def events(self, name: str, **want: Any) -> List[Dict[str, Any]]:
        return _events(self.body, name, **want)

    def ev(self, check_id: str, name: str, **want: Any) -> bool:
        return self.check(
            check_id, bool(self.events(name, **want)), f"missing event {name} {want}"
        )

    def data(self, name: str, **want: Any) -> Dict[str, Any]:
        found = self.events(name, **want)
        if not found:
            self.failures.append(f"event missing for data lookup: {name} {want}")
            return {}
        return found[0].get("data", {})

    def saves(self, action: Optional[str] = None) -> List[Dict[str, Any]]:
        out = [r for r in self.body if r.get("type") == "save"]
        if action is not None:
            out = [r for r in out if r.get("action") == action]
        return out


def verify_oracle(
    records: Sequence[Dict[str, Any]], metrics: Dict[str, Any]
) -> Tuple[Dict[str, bool], List[str]]:
    """Run the reference-flow oracle assertions; returns (checks, failures)."""
    o = Oracle(records)
    header = o.header
    body = o.body

    # --- header / coverage / ticks ---------------------------------------
    o.check("trace.schema_header", header.get("schema") == parity_schema.TRACE_SCHEMA)
    o.check("trace.source_port", header.get("source") == "port")
    o.check("trace.scenario", header.get("scenario") == SCENARIO)
    o.check("trace.tick_rate", header.get("tick_rate") == TICK_RATE)
    o.check(
        "trace.summary_ok",
        o.summary.get("result") == "ok" and o.summary.get("final_screen") == "title",
        f"summary={o.summary.get('result')}/{o.summary.get('final_screen')}",
    )
    header_screens = list(header.get("screens", []))
    state_screens = [r["screen"] for r in o.states]
    o.check(
        "screens.header_coverage",
        all(s in header_screens for s in REQUIRED_SCREENS),
        f"header screens={header_screens}",
    )
    o.check(
        "screens.state_coverage",
        all(s in state_screens for s in REQUIRED_SCREENS),
        f"state screens={sorted(set(state_screens))}",
    )
    o.check(
        "screens.first_state_boot",
        bool(o.states) and o.states[0]["screen"] == "boot" and o.states[0]["phase"] == "enter",
        "first state must enter boot",
    )
    o.check(
        "screens.final_state_title_after_load",
        bool(o.states)
        and o.states[-1]["screen"] == "title"
        and o.states[-1]["phase"] == "replace"
        and o.states[-1].get("from") == "load",
        f"last state={o.states[-1] if o.states else None}",
    )
    # Cue coverage is computed from the records being verified (not from
    # compose metrics) so a trace missing a record type is caught even if the
    # metrics sidecar still claims the original counts.
    body_counts = _count_types(body)
    missing_cues = [t for t in REQUIRED_CUE_TYPES if body_counts.get(t, 0) < 1]
    o.check("cues.coverage", not missing_cues, f"missing cues={missing_cues}")
    ticks = [int(r["tick"]) for r in body]
    o.check(
        "ticks.monotonic",
        bool(ticks) and all(b >= a for a, b in zip(ticks, ticks[1:])),
    )
    o.check("ticks.start_boot_zero", bool(ticks) and ticks[0] == 0 and body[0].get("type") == "state")
    menu_ticks = [int(r["tick"]) for r in body if r["type"] == "state" and r["screen"] == "menu"]
    o.check(
        "ticks.offset_after_boot",
        metrics["tick_offset"] == metrics["boot"]["last_tick"] + 1
        and bool(menu_ticks)
        and min(menu_ticks) == metrics["tick_offset"],
    )

    # --- boot / video geometry -------------------------------------------
    boot_video_play = [
        r for r in body
        if r.get("type") == "video" and r.get("action") == "play"
        and r.get("asset") == "T_PRERENDER_OP_EN"
    ]
    boot_video_end = [
        r for r in body
        if r.get("type") == "video" and r.get("action") == "end"
        and r.get("asset") == "T_PRERENDER_OP_EN"
    ]
    o.check(
        "video.logo_play_end",
        len(boot_video_play) == 1
        and len(boot_video_end) == 1
        and boot_video_play[0].get("duration_ticks") == 2433
        and boot_video_play[0].get("loop") is False
        and boot_video_end[0].get("duration_ticks") == 2433,
        "T_PRERENDER_OP_EN play/end with duration_ticks=2433",
    )
    system_loads = [r for r in o.saves("load") if r.get("slot") == "system"]
    system_saves = [r for r in o.saves("save") if r.get("slot") == "system"]
    o.check(
        "boot.system_save_roundtrip",
        len(system_loads) == 1
        and len(system_saves) == 1
        and system_loads[0].get("sha256") == system_saves[0].get("sha256")
        and system_loads[0].get("size") == system_saves[0].get("size") == 172,
        "boot system load/save pair sha256/size match",
    )

    # --- menu (WB_GameMenu native flow) ----------------------------------
    o.ev("menu.confirm_dialog_title", "menu.action.ShowConfirmDialog", mode="Title", text_key="SYS_05BTN_MNU_040", z_order=120)
    o.ev("menu.confirm_dialog_quit", "menu.action.ShowConfirmDialog", mode="Quit", text_key="SYS_05BTN_MNU_041", z_order=120)
    o.ev("menu.deferred_title", "menu.action.ScheduleDeferredConfirm", mode="Title")
    o.ev("menu.deferred_quit", "menu.action.ScheduleDeferredConfirm", mode="Quit")
    o.ev(
        "menu.title_open_level",
        "menu.action.OpenLevel",
        level="/Game/Bacchus/Maps/Boot.Boot",
        options="From=Menu?",
        absolute=1,
    )
    title_ok = _events(body, "menu.confirm_result", mode="Title", confirmed=1)
    title_cancel = _events(body, "menu.confirm_result", mode="Title", confirmed=0)
    o.check(
        "menu.title_confirm_cancel_then_ok",
        len(title_cancel) == 1
        and len(title_ok) == 1
        and title_ok[0]["data"].get("deferred_pending") == 1,
    )
    o.ev("menu.title_deferred_executed", "menu.deferred_result", mode="Title", executed=1, title_travel_requested=1)
    o.ev("menu.quit_cue_q", "menu.action.PlayMenuCue", cue_key="Q")
    o.ev("menu.quit_transition_widget", "menu.action.CreateQuitTransitionWidget", z_order=3)
    o.ev("menu.quit_request_close", "menu.action.RequestClose", arg0=1, arg1=0)
    o.ev("menu.quit_console_command", "menu.action.ExecuteConsoleCommand", command="quit")
    o.ev("menu.quit_deferred_executed", "menu.deferred_result", mode="Quit", executed=1, console_quit_requested=1)
    o.ev("menu.back_cue_c", "menu.action.PlayMenuCue", cue_key="C")
    o.ev("menu.back_exit_animation", "menu.action.PlayExitAnimation")
    o.ev("menu.back_request_close", "menu.action.RequestClose", arg0=0, arg1=0)
    o.ev("menu.back_finished", "menu.back_finished", started=1, closed=1, close_requested=1)
    menu_ui = [
        r for r in body
        if r.get("type") == "ui" and r.get("screen") == "menu"
        and r.get("widget") == "WB_GameMenu/ConfirmDialog"
        and r.get("visible") is True
        and r.get("text") in ("SYS_05BTN_MNU_040", "SYS_05BTN_MNU_041")
    ]
    o.check(
        "menu.confirm_dialog_ui",
        len(menu_ui) == 3
        and [r["text"] for r in menu_ui] == [
            "SYS_05BTN_MNU_040", "SYS_05BTN_MNU_040", "SYS_05BTN_MNU_041"
        ],
    )

    # --- audio cue manifest / controller ----------------------------------
    o.ev(
        "audio.cs_cue_resolution",
        "audio.cue_resolved",
        cue="CS_Menu_Exit",
        source="CS",
        category="mixed",
        resolved_count=4,
        resolved_assets="me/me007,voice/SYS_EXIT_000,voice/SYS_EXIT_010,voice/SYS_EXIT_020",
        playback="lookup_only_cs_script_cue",
    )
    dispatched = _events(
        body,
        "audio.cue_dispatched",
        cue="SC_MainGame_Board_Count_Down",
        status="Ok",
        ok=1,
        resolved_count=9,
        variant_index=5,
        resolved_cue_name="SC_MainGame_Board_Count_Down",
        provider_pcm="host_test_silence_1frame_no_converted_pcm_on_host",
    )
    o.check(
        "audio.soundcue_dispatch",
        len(dispatched) == 1
        and str(dispatched[0]["data"].get("resolved_asset_id", "")).startswith(
            "se/Baccuhs_NumberDown_"
        ),
        f"dispatched={dispatched[0]['data'] if dispatched else None}",
    )
    audio_records = [r for r in body if r.get("type") == "audio"]
    o.check(
        "audio.trace_record",
        len(audio_records) == 1
        and audio_records[0].get("action") == "play"
        and audio_records[0].get("cue") == "SC_MainGame_Board_Count_Down"
        and audio_records[0].get("channel") == "SFX"
        and audio_records[0].get("loop") is False,
        f"audio_records={audio_records}",
    )

    # --- bar round --------------------------------------------------------
    bar_state_enter = [r for r in o.states if r["screen"] == "bar_round" and r["phase"] == "enter"]
    bar_state_exit = [r for r in o.states if r["screen"] == "bar_round" and r["phase"] == "exit"]
    bar_done = o.events("bar_round.completed")
    o.check(
        "bar_round.completed",
        len(bar_state_enter) == 1
        and len(bar_state_exit) == 1
        and bar_state_enter[0].get("from") == "menu"
        and len(bar_done) == 1
        and bar_done[0]["data"].get("entries") == 598
        and bar_done[0]["data"].get("ticks") == 153
        and bar_done[0]["data"].get("visited_states") == 15
        and bar_done[0]["data"].get("trace_hash") == "84d8b725fc947348"
        and bar_done[0]["data"].get("name") == "full_round",
        f"bar_done={bar_done[0]['data'] if bar_done else None}",
    )
    bar_steps = [r for r in body if r.get("type") == "event" and str(r.get("name", "")).startswith("bar_round.step.")]
    o.check("bar_round.step_events", len(bar_steps) == 598, f"steps={len(bar_steps)}")
    o.check(
        "bar_round.seed_input",
        bool(_events(body, "bar_round.started", seed=SEED))
        or any(
            r.get("type") == "input" and r.get("action") == "bar_round.start" and r.get("value") == SEED
            for r in body
        ),
    )

    # --- search -----------------------------------------------------------
    # p16 merged recovered search catalog placement: 4 souls + 8 rabbits.
    o.ev("search.start", "search.start_result", import_ok=1, ok=1, result="Win", resumed=0, soul_assignments=4, rabbit_assignments=8)
    o.ev("search.interaction_gramophone", "search.interaction", spot="Gramophone", ok=1, flow=12, deny=0)
    o.ev("search.interaction_bookpile", "search.interaction", spot="BookPile", ok=1, flow=10, deny=0)
    o.ev(
        "search.soul_acquired",
        "search.soul_acquired",
        ok=1,
        spot="WallMirror",
        soul="SOULS_SPECIAL_SILVER01",
        coin_spent=0,
        first_key_grant=1,
        key_items="KEY_SILVER",
    )
    o.ev("search.ui_soul_acquired", "search.soul_acquired", ok=1)
    o.check(
        "search.ui_soul_record",
        any(
            r.get("type") == "ui" and r.get("screen") == "search"
            and r.get("widget") == "WB_Search/SoulAcquire"
            and r.get("tag") == "soul_acquired"
            and r.get("text") == "SOULS_SPECIAL_SILVER01"
            for r in body
        ),
    )
    o.ev(
        "search.rabbit_resolved",
        "search.rabbit_resolved",
        ok=1,
        spot="RabbitBarTable",
        rabbit_spot_index=21,
        coin_awarded=50,
        coins_after=550,
    )
    o.ev("search.bar_drink", "search.bar_drink", glass_drink_id=10, already_used_before=0, bar_drink_count=1)
    o.ev("search.level_win", "search.level_win", level=1, level_win_count=4, returned_keys=0)
    o.ev("search.level_advance_check", "search.level_advance_check", can_advance=1, reason="None", missing_keys="", next_level=2)
    o.ev("search.level_advance", "search.level_advance", ok=1, deny="None", from_level=1, to_level=2, lost_keys=0)
    o.ev(
        "search.progress",
        "search.progress",
        game_level=2,
        current_round_index=0,
        level_win_count=0,
        wins_total=1,
        soul_acquisitions_total=1,
        remaining_search_count=4,
        max_search_count=4,
        coins=550,
        search_in_progress=1,
        rabbit_found=1,
        endings_achieved=0,
        soul_assignments=4,
        rabbit_assignments=8,
    )
    search_log = o.events("search.event_log")
    search_events = [
        r for r in body
        if r.get("type") == "event" and str(r.get("name", "")).startswith("search.event.")
    ]
    search_names = {r["name"] for r in search_events}
    required_search_events = {
        "search.event.SearchModeStarted",
        "search.event.InteractResolved",
        "search.event.SoulAcquired",
        "search.event.KeyItemGranted",
        "search.event.RabbitFound",
        "search.event.CoinAdded",
        "search.event.BarDrinkConsumed",
        "search.event.LevelWinRecorded",
        "search.event.LevelAdvanced",
    }
    o.check(
        "search.event_log",
        len(search_log) == 1
        and search_log[0]["data"].get("events") == 14
        and search_log[0]["data"].get("hash") == "ee348ba7ab83a6e8"
        and len(search_events) == 14
        and required_search_events <= search_names
        and all(
            isinstance(r.get("data", {}).get("rule"), str)
            and r["data"]["rule"]
            and isinstance(r["data"].get("confidence"), str)
            and r["data"]["confidence"]
            for r in search_events
        ),
        f"search_events={len(search_events)} names={sorted(search_names)}",
    )
    score_search = [
        r for r in body
        if r.get("type") == "score" and r.get("target") == "search.coins"
    ]
    o.check(
        "search.coin_scores",
        len(score_search) == 2
        and score_search[0].get("value") == 500
        and score_search[1].get("value") == 550
        and score_search[1].get("delta") == 50,
        f"score_search={score_search}",
    )

    # --- result (recovered scoring) --------------------------------------
    o.ev(
        "result.victory_reward",
        "result.victory_reward",
        multiplier=3,
        alcohol_sum=30,
        base=90,
        overkill=0,
        pre_multiplier_reward=90,
        reward=90,
    )
    o.ev(
        "result.drink_deck_bonus",
        "result.drink_deck_bonus",
        sum_alcohol=19,
        special_count=2,
        same_alcohol_count=2,
        bonus=43,
    )
    o.ev(
        "result.overkill_predicate",
        "result.overkill_predicate",
        fam_alcohol=20,
        fam_alcohol_max=50,
        overkill_margin=10,
        overkill=0,
    )
    o.ev(
        "result.composed",
        "result.composed",
        reward=90,
        reward_text="+90",
        bonus=43,
        bonus_text="+ 43",
        overkill=0,
    )
    result_scores = {
        r.get("target"): r
        for r in body
        if r.get("type") == "score" and r.get("target") in ("result.victory_coin_reward", "result.drink_deck_bonus")
    }
    o.check(
        "result.score_records",
        len(result_scores) == 2
        and result_scores["result.victory_coin_reward"].get("value") == 90
        and result_scores["result.victory_coin_reward"].get("delta") == 90
        and result_scores["result.victory_coin_reward"].get("reason") == "calc_victory_coin_reward"
        and result_scores["result.drink_deck_bonus"].get("value") == 43
        and result_scores["result.drink_deck_bonus"].get("delta") == 43
        and result_scores["result.drink_deck_bonus"].get("reason") == "calc_drink_deck_bonus",
    )
    result_ui = {
        r.get("widget"): r
        for r in body
        if r.get("type") == "ui" and r.get("screen") == "result"
    }
    o.check(
        "result.ui_text",
        result_ui.get("WB_Result/VictoryCoinReward", {}).get("text") == "+90"
        and result_ui.get("WB_Result/VictoryCoinReward", {}).get("tag") == "coin_reward"
        and result_ui.get("WB_Result/DrinkDeckBonus", {}).get("text") == "+ 43"
        and result_ui.get("WB_Result/DrinkDeckBonus", {}).get("tag") == "deck_bonus",
    )

    # --- save / load (real DGRS slot 2 roundtrip) ------------------------
    save_sha = metrics["save_sha256"]
    save_size = metrics["save_size"]
    o.ev(
        "save.slot_created",
        "save.slot_created",
        slot=2,
        play_time_seconds=1234,
        player_level=2,
        coins=550,
        total_xp=640,
        clear_round_index=1,
        acquired_soul_total=1,
        acquired_soul_kinds=1,
        owned_key_items="KEY_SILVER",
        saved_at="2026-12-30T00:00:00Z",
    )
    o.ev(
        "load.slot_verified",
        "load.slot_verified",
        slot=2,
        usable=1,
        equal=1,
        play_time_seconds=1234,
        player_level=2,
        coins=550,
        total_xp=640,
        clear_round_index=1,
        saved_at="2026-12-30T00:00:00Z",
        label="p20-agent21-reference",
    )
    slot_saves = [
        r for r in body
        if r.get("type") == "save" and r.get("action") == "save" and r.get("slot") == SLOT
    ]
    slot_loads = [
        r for r in body
        if r.get("type") == "save" and r.get("action") == "load" and r.get("slot") == SLOT
    ]
    o.check(
        "save_load.digest_roundtrip",
        len(slot_saves) == 1
        and len(slot_loads) == 1
        and slot_saves[0].get("result") == "ok"
        and slot_loads[0].get("result") == "ok"
        and slot_saves[0].get("sha256") == save_sha
        and slot_loads[0].get("sha256") == save_sha
        and slot_saves[0].get("size") == save_size
        and slot_loads[0].get("size") == save_size
        and save_size > 0
        and len(save_sha) == 64,
        f"save={slot_saves} load={slot_loads}",
    )
    save_states = [r for r in o.states if r["screen"] == "save"]
    load_states = [r for r in o.states if r["screen"] == "load"]
    o.check(
        "save_load.states",
        [r["phase"] for r in save_states] == ["enter", "exit"]
        and save_states[0].get("from") == "result"
        and [r["phase"] for r in load_states] == ["enter", "exit"]
        and load_states[0].get("from") == "save",
        f"save_states={save_states} load_states={load_states}",
    )
    o.check(
        "save_load.load_ui",
        any(
            r.get("type") == "ui" and r.get("screen") == "load"
            and r.get("widget") == "WB_Title/ContinueSlot2"
            and r.get("tag") == "slot_loaded"
            and r.get("text") == "p20-agent21-reference"
            for r in body
        ),
    )

    return o.checks, o.failures


# ---------------------------------------------------------------------------
# Pipeline + evidence
# ---------------------------------------------------------------------------


def run_reference_flow(
    *,
    repo_root: Path,
    build_dir: Path,
    work_dir: Path,
    driver: Optional[Path] = None,
    seed: int = SEED,
    runs: int = 2,
    boot_scenario: str = BOOT_SCENARIO,
    compiler: Optional[str] = None,
) -> Dict[str, Any]:
    """Build (if needed) and run the full reference-flow pipeline."""
    repo_root = Path(repo_root).resolve()
    build_dir = Path(build_dir).resolve()
    work_dir = Path(work_dir).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    if not (repo_root / "tools" / "parity" / "schema.py").is_file():
        raise ReferenceFlowError(f"not a repo root: {repo_root}")

    if driver is None:
        suffix = ".exe" if os.name == "nt" else ""
        driver = work_dir / f"reference_flow_driver{suffix}"
        build_driver(repo_root, build_dir, driver, compiler=compiler)
    else:
        driver = Path(driver).resolve()
        if not driver.is_file():
            raise ReferenceFlowError(f"driver binary not found: {driver}")

    run_entries: List[Dict[str, Any]] = []
    first_records: Optional[List[Dict[str, Any]]] = None
    first_metrics: Optional[Dict[str, Any]] = None
    first_bytes: Optional[bytes] = None
    for idx in range(1, runs + 1):
        run_dir = work_dir / f"run{idx}"
        if run_dir.exists():
            shutil.rmtree(run_dir)
        run_dir.mkdir(parents=True)
        boot_records, boot_raw_sha, boot_meta = run_boot_harness(
            build_dir, repo_root, run_dir / "boot", boot_scenario
        )
        save_root = run_dir / "save_root"
        driver_records = run_driver(driver, repo_root, save_root, seed)
        slot_path = locate_slot_file(save_root, 2)
        records, metrics = compose_trace(boot_records, driver_records, slot_path, seed=seed)
        trace_bytes = parity_schema.canonical_trace_text(records).encode("utf-8")
        trace_sha = sha256_bytes(trace_bytes)
        (run_dir / "trace.jsonl").write_bytes(trace_bytes)
        run_entries.append({
            "index": idx,
            "sha256": trace_sha,
            "bytes": len(trace_bytes),
            "records": len(records),
            "boot_trace_sha256": boot_raw_sha,
            "boot_raw_bytes": boot_meta["raw_bytes"],
            "boot_records": boot_meta["records"],
            "boot_summary_result": boot_meta["summary_result"],
            "save_sha256": metrics["save_sha256"],
            "save_size": metrics["save_size"],
            "driver_records": metrics["driver"]["records"],
            "tick_offset": metrics["tick_offset"],
        })
        if first_records is None:
            first_records = records
            first_metrics = metrics
            first_bytes = trace_bytes
        else:
            if records != first_records:
                raise ReferenceFlowError(
                    f"run {idx} records differ from run 1 (determinism failure)"
                )

    assert first_records is not None and first_metrics is not None and first_bytes is not None
    shas = [entry["sha256"] for entry in run_entries]
    boot_shas = [entry["boot_trace_sha256"] for entry in run_entries]
    save_shas = [entry["save_sha256"] for entry in run_entries]
    deterministic = len(set(shas)) == 1 and len(set(boot_shas)) == 1 and len(set(save_shas)) == 1
    if runs >= 2 and not deterministic:
        raise ReferenceFlowError(
            f"non-deterministic reference flow: trace={shas} boot={boot_shas} save={save_shas}"
        )

    checks, failures = verify_oracle(first_records, first_metrics)
    if failures:
        raise ReferenceFlowError(
            f"oracle assertions failed ({len(failures)}): " + "; ".join(failures[:8])
        )

    return {
        "schema": EVIDENCE_SCHEMA,
        "tool": TOOL_NAME,
        "records": first_records,
        "trace_bytes": first_bytes,
        "trace_sha256": sha256_bytes(first_bytes),
        "trace_bytes_len": len(first_bytes),
        "record_counts": _count_types(first_records),
        "metrics": first_metrics,
        "runs": run_entries,
        "deterministic": deterministic,
        "oracle_checks": checks,
        "oracle_failures": failures,
        "seed": seed,
    }


def build_evidence(result: Dict[str, Any]) -> Dict[str, Any]:
    """Build the small deterministic evidence JSON (no paths/timestamps)."""
    records = result["records"]
    header = records[0]
    summary = records[-1]
    metrics = result["metrics"]
    runs = result["runs"]
    checks = result["oracle_checks"]
    evidence = {
        "schema": EVIDENCE_SCHEMA,
        "tool": {
            "name": TOOL_NAME,
            "runner": "tools/parity/p20_agent21_reference_flow/run_reference_flow.py",
            "driver_source": "tools/parity/p20_agent21_reference_flow/reference_flow_driver.cpp",
            "schema_validator": "tools/parity/schema.py",
        },
        "trace": {
            "schema": header["schema"],
            "scenario": header["scenario"],
            "source": header["source"],
            "tick_rate": header["tick_rate"],
            "screens": header["screens"],
            "final_screen": summary["final_screen"],
            "summary_result": summary["result"],
            "sha256": result["trace_sha256"],
            "bytes": result["trace_bytes_len"],
            "records": len(records),
            "record_counts": result["record_counts"],
            "body_type_counts": metrics["body_type_counts"],
            "deterministic": result["deterministic"],
            "runs": [
                {key: entry[key] for key in sorted(entry)}
                for entry in runs
            ],
        },
        "stages": {
            "seed": metrics["seed"],
            "slot": metrics["slot"],
            "save_sha256": metrics["save_sha256"],
            "save_size": metrics["save_size"],
            "tick_offset": metrics["tick_offset"],
            "save_tick_delta": metrics["save_tick_delta"],
            "load_tick_delta": metrics["load_tick_delta"],
            "boot": metrics["boot"],
            "driver": metrics["driver"],
            "bar_round": metrics["bar_round"],
            "search": metrics["search"],
            "result": metrics["result"],
            "driver_stage_events": metrics["driver_stage_events"],
        },
        "oracle_checks": {key: bool(value) for key, value in sorted(checks.items())},
        "oracle_check_count": len(checks),
        "oracle_all_passed": all(bool(v) for v in checks.values()),
        "provenance": {
            "modules": [
                "dg_boot_harness_cli replay_boot_flow --fresh --persistence-boot-save (fixed 60 Hz)",
                "dg::gameplay::menu::GameMenuFlow (WB_GameMenu p05 Q6 native confirm/quit/back flow)",
                "dg::audio::CueManifest + CueController over data/audio/audio_cue_manifest.json",
                "dg::gameplay::session::run_full_round_scenario(20261229)",
                "dg::gameplay::search_runtime::SearchRuntime over search::default_catalog()",
                "dg::gameplay::scoring::recovered calc_victory_coin_reward / calc_drink_deck_bonus / make_signed_number_text",
                "dg::scoring_ui::recovered::is_fam_overkill",
                "dg::persistence::PersistenceService slot 2 create_slot + fresh-service load_slot",
            ],
            "original_game_files_available_on_host": False,
            "caveats": [
                "No original shipping exe or cooked-data golden trace is present on the build host (the original game cache is absent); this oracle asserts recovered host module behaviour, not original runtime capture parity.",
                "Audio cue dispatch uses a test-only 1-frame silence clip in MemoryCueAssetProvider because converted original PCM assets are not present (data/audio holds only manifest/catalog JSON); the audio record asserts cue manifest resolution and CueController/Mixer dispatch metadata, not original PCM sample parity.",
                "The boot harness sub-trace terminates at Title with summary.result=quit; its summary is replaced by the composite summary (result=ok) after the menu/bar_round/search/result/save/load stages are appended with a tick offset.",
                "menu/search/result/save/load stages are driven directly through recovered host modules in reference_flow_driver rather than through the owner's src/playthrough/** runtime; this is an independent reference oracle for cross-checking that runtime.",
            ],
        },
        "reproduce": {
            "command": (
                "python tools/parity/p20_agent21_reference_flow/run_reference_flow.py "
                "--build-dir <host-build-dir> --output <trace.jsonl> "
                "--evidence analysis/parity/p20_agent21_reference_flow_evidence.json"
            ),
            "requires": [
                "built host CMake tree (dg_boot_harness_cli + static libraries)",
                "C++20 compiler (MinGW g++ 14.2 on Windows or CXX env)",
                "Python 3.10+ (no third-party packages)",
            ],
        },
    }
    return evidence


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _default_build_dir(repo_root: Path) -> Path:
    sibling = repo_root.parent / "build-p20"
    if sibling.is_dir():
        return sibling
    return repo_root / "build"


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="p20 agent-21 deterministic host reference-flow trace generator"
    )
    parser.add_argument(
        "--repo-root",
        default=str(REPO_ROOT_DEFAULT),
        help="repository root (default: inferred from this script)",
    )
    parser.add_argument(
        "--build-dir",
        default=None,
        help="host CMake build directory (default: <repo-parent>/build-p20 if present)",
    )
    parser.add_argument("--driver", default=None, help="prebuilt driver executable")
    parser.add_argument(
        "--work-dir",
        default=None,
        help="directory for fresh boot/save runs (default: temporary directory)",
    )
    parser.add_argument("--output", default=None, help="write canonical trace JSONL here")
    parser.add_argument("--evidence", default=None, help="write small evidence JSON here")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--boot-scenario", default=BOOT_SCENARIO)
    parser.add_argument("--runs", type=int, default=2, help="fresh-run count for determinism")
    parser.add_argument("--cxx", default=None, help="C++ compiler for driver build")
    parser.add_argument(
        "--keep-work-dir",
        action="store_true",
        help="keep the temporary work directory after the run",
    )
    parser.add_argument("--quiet", action="store_true")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    repo_root = Path(args.repo_root).resolve()
    build_dir = Path(args.build_dir).resolve() if args.build_dir else _default_build_dir(repo_root)
    temp_work: Optional[Path] = None
    if args.work_dir:
        work_dir = Path(args.work_dir).resolve()
    else:
        temp_work = Path(tempfile.mkdtemp(prefix="p20_agent21_ref_"))
        work_dir = temp_work
    try:
        result = run_reference_flow(
            repo_root=repo_root,
            build_dir=build_dir,
            work_dir=work_dir,
            driver=Path(args.driver) if args.driver else None,
            seed=args.seed,
            runs=max(1, args.runs),
            boot_scenario=args.boot_scenario,
            compiler=args.cxx,
        )
        if args.output:
            out_path = Path(args.output)
            written_sha = parity_schema.write_trace_file(out_path, result["records"])
            if written_sha != result["trace_sha256"]:
                raise ReferenceFlowError(
                    "written trace sha256 mismatch: "
                    f"{written_sha} != {result['trace_sha256']}"
                )
        if args.evidence:
            ev_path = Path(args.evidence)
            ev_path.parent.mkdir(parents=True, exist_ok=True)
            evidence = build_evidence(result)
            ev_path.write_bytes(
                (json.dumps(evidence, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
            )
        if not args.quiet:
            print(
                "reference_flow scenario={} records={} bytes={} sha256={} runs={} deterministic={} checks={} passed".format(
                    result["records"][0]["scenario"],
                    len(result["records"]),
                    result["trace_bytes_len"],
                    result["trace_sha256"],
                    len(result["runs"]),
                    str(result["deterministic"]).lower(),
                    len(result["oracle_checks"]),
                )
            )
        return 0
    except ReferenceFlowError as exc:
        print(f"reference_flow error: {exc}", file=sys.stderr)
        return 1
    finally:
        if temp_work is not None and not args.keep_work_dir:
            shutil.rmtree(temp_work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
