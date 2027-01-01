#!/usr/bin/env python3
"""fix12 helper agent-9 (P93-12 host integration + save-load/trace debug):
saved-progress -> session bridge audit for F2 (BustBartender/T26 MarkFamWon
polarity) and F7 (ending dedupe) across Continue / save-load.

Confirmed gap on the integrated fix12 tree (before this slice): the port
persisted BCS_SaveGame.bHasWonAgainstFam [save+0x1b8] and AchievedEndingIDs
[save+0x168] through the recovered GVAS codec (GameData.sav) and the host
ProfileSave mirror (profile.sav), but no host/session code seeded the session
MemoryProgressService.fam_won / achieved_endings from a loaded save:

  * prepare_normal_continue_from_title() only flipped start_new_game and
    difficulty;
  * every run_full_round_scenario() constructed a fresh default
    MemoryProgressService (fam_won=false, achieved_endings empty);
  * RuntimeEngine::launch_gameplay had no way to receive saved progress.

Original behavior (derived evidence committed in the repo, since the original
shipping exe/cache is not present on every helper RDP):

  * MarkFamWon 0x144e0d530 (thunk 0x144d248f0) reads/writes the save byte
    +0x1b8 and returns TRUE only when it transitions 0->1;
  * BustBartender SwitchValue @4546 maps MarkFamWon true -> CS_EVENT_010_00
    (first win) and false -> CS_Battle_Win (repeat win);
  * ResetProgressForNewGame / StartNewGameWithDifficulty reset 0x144e106f0
    clears +0x1b8 at 0x144e1075a; Continue never resets it;
  * AchieveEnding 0x144e051a0 appends the ending id to the saved array only
    when absent (no duplicate), and endings survive the New Game reset.

Static checks (always):
  source.*    the bridge code exists with the required shape and is wired into
              RuntimeEngine launch_gameplay / begin_new_game and SearchRuntime;
  evidence.*  the committed original-exe derived evidence (a53 polarity audit,
              p16 StartNewGameWithDifficulty/ResetOrTransitionCore pseudocode,
              b20 BCS_SaveGame schema tokens) still backs the semantics;
  test.*      the regression test target is registered and pins the mapping.

Executable checks (unless --skip-exe):
  exe.bridge_tests        dg_fix12_agent9_saved_progress_bridge_tests exits 0
                          ("all passed");
  exe.session_trace_fresh dg_gameplay_session_trace full_round --seed 20261229
                          still ends with FRESH_TRACE_HASH (fresh profile
                          trace unchanged);
  exe.session_trace_12345 ALT_TRACE_HASH;
  exe.playthrough         dg_playthrough host full playthrough still reports
                          ok=1 with PLAYTHROUGH_RECORDS/BODY_RECORDS and
                          PLAYTHROUGH_SHA (fresh full-playthrough counters and
                          trace hash).

The pin constants and bridge-test literals are registered in
tools/parity/fix12_pin_consistency_audit.py so the single final-tree
``--refresh`` keeps them in sync.

The emitted JSON is path-free (tokens <repo>, <build_dir>, <bin>) and
deterministic for a given tree. Stdlib only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA = "dgps4.fix12-agent9-save-load-f2-f7-audit/1"
TOOL = "tools/parity/fix12_agent9_save_load_f2_f7_audit.py"

FRESH_TRACE_HASH = "84d8b725fc947348"
ALT_TRACE_HASH = "e8295db5d337a882"
PLAYTHROUGH_SHA = "a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77"
PLAYTHROUGH_RECORDS = 770
PLAYTHROUGH_BODY_RECORDS = 768
BRIDGE_TEST_BIN = "dg_fix12_agent9_saved_progress_bridge_tests"

A53_EVIDENCE = "reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json"
P16_EVIDENCE = "analysis/gameplay/p16_agent10_lp_start_evidence.json"
B20_EVIDENCE = "analysis/gameplay/b20_token_evidence.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def extract_function_body(text: str, signature_pattern: str) -> str | None:
    """Extracts the braced body of the first function matching the regex.

    The match starts at the signature; the body is taken from the first '{'
    after the signature end to its balancing '}' (braces inside string/char
    literals are not expected in the audited snippets; comments may contain
    braces but not in the anchored functions).
    """
    m = re.search(signature_pattern, text)
    if not m:
        return None
    depth = 0
    started = False
    body_start = -1
    i = m.end()
    while i < len(text):
        ch = text[i]
        if ch == "{":
            if not started:
                started = True
                body_start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if started and depth == 0:
                return text[body_start : i + 1]
        i += 1
    return None


def _anchor_result(errors: list[str], checks: list[dict[str, Any]]) -> dict[str, Any]:
    return {"pass": not errors, "errors": errors, "checks": checks}


def _check(checks: list[dict[str, Any]], errors: list[str], cid: str, ok: bool,
           detail: str, expected: Any = None, actual: Any = None) -> None:
    item: dict[str, Any] = {"id": cid, "pass": bool(ok), "detail": detail}
    if expected is not None:
        item["expected"] = expected
    if actual is not None:
        item["actual"] = actual
    checks.append(item)
    if not ok:
        errors.append(f"{cid}: {detail}")


def _regex_all(text: str, patterns: list[str]) -> list[str]:
    return [p for p in patterns if not re.search(p, text, re.S)]


def check_source(repo_root: Path) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    errors: list[str] = []

    def load(rel: str) -> str:
        text = read_text(repo_root / rel)
        if text is None:
            errors.append(f"missing source file: {rel}")
            return ""
        return text

    session_h = load("src/gameplay/main_game_session.h")
    session_cpp = load("src/gameplay/main_game_session.cpp")
    bridge_h = load("src/gameplay/saved_progress_bridge.h")
    engine_cpp = load("src/ps4_app/runtime_engine.cpp")
    engine_h = load("src/ps4_app/runtime_engine.h")
    search_h = load("src/gameplay/search_runtime.h")
    search_cpp = load("src/gameplay/search_runtime.cpp")
    playthrough_cpp = load("src/playthrough/playthrough.cpp")
    bcs_h = load("src/save/include/dg/save/bcs_save.hpp")

    # 1. MemoryProgressService::restore_saved_progress declaration + impl.
    decl = re.search(
        r"void\s+restore_saved_progress\s*\(\s*bool\s+saved_has_won_against_fam\s*,\s*"
        r"const\s+std::vector<int>&\s+saved_achieved_endings\s*\)\s*;",
        session_h,
    )
    _check(checks, errors, "source.restore_declared", decl is not None,
           "MemoryProgressService::restore_saved_progress(bool, const vector<int>&) declared")

    body = extract_function_body(
        session_cpp,
        r"void\s+MemoryProgressService::restore_saved_progress\s*\([^)]*\)",
    )
    _check(checks, errors, "source.restore_impl_found", body is not None,
           "MemoryProgressService::restore_saved_progress definition found")
    body_text = body or ""
    missing = _regex_all(body_text, [
        r"snapshot_\.fam_won\s*=\s*saved_has_won_against_fam\s*;",
        r"snapshot_\.achieved_endings\.clear\(\)\s*;",
        r"std::find\(\s*snapshot_\.achieved_endings\.begin\(\)\s*,\s*"
        r"snapshot_\.achieved_endings\.end\(\)\s*,",
        r"snapshot_\.achieved_endings\.push_back\(\s*ending_id\s*\)\s*;",
    ])
    _check(checks, errors, "source.restore_impl_semantics", not missing,
           "restore assigns fam_won and rebuilds achieved_endings with first-seen dedupe",
           actual=missing or None)

    # 2. Additive 4-arg scenario overload; 3-arg delegates with null progress.
    overload = re.search(
        r"ScenarioResult\s+run_full_round_scenario\s*\(\s*std::uint64_t\s+rng_seed\s*,\s*"
        r"std::shared_ptr<ScriptRunner>\s+script_runner\s*,\s*"
        r"SessionPolicies\s+policies\s*,\s*"
        r"std::shared_ptr<MemoryProgressService>\s+progress\s*\)\s*;",
        session_h,
    )
    _check(checks, errors, "source.scenario_overload_declared", overload is not None,
           "run_full_round_scenario(rng_seed, script_runner, policies, progress) declared")

    three_arg = extract_function_body(
        session_cpp,
        r"ScenarioResult\s+run_full_round_scenario\s*\(\s*std::uint64_t\s+rng_seed\s*,\s*"
        r"std::shared_ptr<ScriptRunner>\s+script_runner\s*,\s*"
        r"SessionPolicies\s+policies\s*\)",
    ) or ""
    missing = _regex_all(three_arg, [
        r"return\s+run_full_round_scenario\s*\(\s*rng_seed\s*,\s*std::move\(\s*script_runner\s*\)\s*,\s*"
        r"std::move\(\s*policies\s*\)\s*,\s*std::shared_ptr<MemoryProgressService>\s*\{\s*\}\s*\)\s*;",
    ])
    _check(checks, errors, "source.scenario_3arg_delegates", not missing,
           "3-arg run_full_round_scenario delegates with a null progress (fresh behavior)",
           actual=missing or None)

    four_arg = extract_function_body(
        session_cpp,
        r"ScenarioResult\s+run_full_round_scenario\s*\(\s*std::uint64_t\s+rng_seed\s*,\s*"
        r"std::shared_ptr<ScriptRunner>\s+script_runner\s*,\s*"
        r"SessionPolicies\s+policies\s*,\s*"
        r"std::shared_ptr<MemoryProgressService>\s+progress\s*\)",
    ) or ""
    missing = _regex_all(four_arg, [
        r"if\s*\(\s*!progress\s*\)\s*\{\s*progress\s*=\s*std::make_shared<MemoryProgressService>\(\)\s*;\s*\}",
        r"progress->set_lp\(\s*1\s*\)",
        r"deps\.progress\s*=\s*progress\s*;",
    ])
    _check(checks, errors, "source.scenario_4arg_uses_injected_progress", not missing,
           "4-arg scenario builds fresh progress only when null and keeps LP=1 host setup",
           actual=missing or None)

    # 3. Existing reset / continue semantics pinned (no accidental change).
    reset_body = extract_function_body(
        session_cpp, r"void\s+MemoryProgressService::reset_progress_for_new_game\s*\(\s*\)"
    ) or ""
    _check(checks, errors, "source.reset_clears_fam_won_only",
           bool(re.search(r"snapshot_\.fam_won\s*=\s*false\s*;", reset_body))
           and "achieved_endings" not in reset_body,
           "reset_progress_for_new_game clears fam_won and leaves achieved_endings")
    newgame_body = extract_function_body(
        session_cpp,
        r"void\s+MemoryProgressService::start_new_game_with_difficulty\s*\([^)]*\)",
    ) or ""
    _check(checks, errors, "source.newgame_clears_fam_won_only",
           bool(re.search(r"snapshot_\.fam_won\s*=\s*false\s*;", newgame_body))
           and "achieved_endings" not in newgame_body,
           "start_new_game_with_difficulty clears fam_won and leaves achieved_endings")
    continue_body = extract_function_body(
        session_cpp,
        r"void\s+MemoryProgressService::prepare_normal_continue_from_title\s*\(\s*\)",
    ) or ""
    _check(checks, errors, "source.continue_preserves_saved_fields",
           "fam_won" not in continue_body and "achieved_endings" not in continue_body,
           "prepare_normal_continue_from_title leaves fam_won / achieved_endings untouched")

    # 4. Saved-progress bridge header.
    missing = _regex_all(bridge_h, [
        r"struct\s+SavedProgressBridge",
        r"bool\s+has_won_against_fam\b",
        r"std::vector<int>\s+achieved_ending_ids\s*;",
        r"parse_saved_ending_token\s*\(\s*const\s+std::string&\s+token\s*,\s*int\*\s+out\s*\)",
        r"saved_progress_from_bcs_save\s*\(\s*const\s+dg::save::BcsSaveGame&\s+save\s*\)",
        r"save\.has_won_against_fam",
        r"save\.achieved_ending_ids",
        r"saved_progress_from_profile_save\s*\(\s*const\s+dg::save::ProfileSave&\s+profile\s*\)",
        r"profile\.has_won_against_fam",
        r"profile\.achieved_ending_ids",
        r"progress\.restore_saved_progress\(\s*saved\.has_won_against_fam\s*,\s*saved\.achieved_ending_ids\s*\)",
    ])
    _check(checks, errors, "source.bridge_header_contract", not missing,
           "SavedProgressBridge maps BCS_SaveGame + ProfileSave F2/F7 fields into restore_saved_progress",
           actual=missing or None)

    # 5. RuntimeEngine launch_gameplay seeds MemoryProgressService from the loaded profile.
    launch_body = extract_function_body(
        engine_cpp,
        r"bool\s+RuntimeEngine::Impl::launch_gameplay\s*\(\s*dg::gameplay::session::SessionPolicies\s+policies\s*,\s*"
        r"std::string\*\s+error\s*\)",
    )
    if launch_body is None:
        launch_body = extract_function_body(
            engine_cpp, r"\bImpl::launch_gameplay\s*\([^)]*\)"
        ) or ""
    missing = _regex_all(launch_body, [
        r"auto\s+session_progress\s*=\s*std::make_shared<dg::gameplay::session::MemoryProgressService>\(\)\s*;",
        r"search_runtime->export_profile\(\)",
        r"saved_progress_from_profile_save\(\s*saved_profile\s*\)",
        r"restore_saved_progress\(\s*\*session_progress\s*,\s*bridge\s*\)",
        r"status\.gameplay_progress_seeded_from_save\s*=\s*true\s*;",
        r"run_full_round_scenario\(\s*20261229\s*,\s*script_runner\s*,\s*std::move\(\s*session_policies\s*\)\s*,\s*"
        r"session_progress\s*\)",
    ])
    _check(checks, errors, "source.runtime_launch_seeds_progress", not missing,
           "RuntimeEngine launch_gameplay seeds session progress from export_profile() and passes it to the 4-arg scenario",
           actual=missing or None)

    missing = _regex_all(engine_h, [
        r"bool\s+gameplay_progress_seeded_from_save\s*=\s*false\s*;",
        r"bool\s+gameplay_saved_has_won_against_fam\s*=\s*false\s*;",
        r"int\s+gameplay_saved_achieved_ending_count\s*=\s*0\s*;",
    ])
    _check(checks, errors, "source.runtime_status_fields", not missing,
           "RuntimeEngineStatus exposes seeded-progress diagnostics",
           actual=missing or None)

    # 6. New Game reset of the persisted bHasWonAgainstFam mirror.
    newgame_engine = extract_function_body(
        engine_cpp, r"bool\s+RuntimeEngine::Impl::begin_new_game\s*\([^)]*\)"
    ) or ""
    reset_pos = newgame_engine.find("reset_saved_fam_won_for_new_game()")
    save_pos = newgame_engine.find("save_profile(profile)")
    story_pos = newgame_engine.find("story_state->profile.has_won_against_fam = false")
    _check(checks, errors, "source.runtime_newgame_resets_before_save",
           reset_pos != -1 and story_pos != -1 and save_pos != -1
           and reset_pos < save_pos and story_pos < save_pos,
           "begin_new_game resets saved bHasWonAgainstFam (search mirror + story_state) before saving the profile")

    _check(checks, errors, "source.search_reset_helper_declared",
           bool(re.search(r"void\s+reset_saved_fam_won_for_new_game\s*\(\s*\)\s*;", search_h)),
           "SearchRuntime::reset_saved_fam_won_for_new_game declared")
    sr_body = extract_function_body(
        search_cpp, r"void\s+SearchRuntime::reset_saved_fam_won_for_new_game\s*\(\s*\)"
    ) or ""
    _check(checks, errors, "source.search_reset_helper_impl",
           bool(re.search(r"base_profile_\.has_won_against_fam\s*=\s*false\s*;", sr_body))
           and "achieved_ending_ids" not in sr_body,
           "SearchRuntime reset clears base_profile_.has_won_against_fam only (endings persist)")

    # 7. Persistence path: BCS_SaveGame model + playthrough mapping + GVAS codec.
    missing = _regex_all(bcs_h, [
        r"std::vector<(?:std::)?int32_t>\s+achieved_ending_ids\s*;",
        r"bool\s+has_won_against_fam\s*=\s*false\s*;",
    ])
    _check(checks, errors, "source.bcs_savegame_fields", not missing,
           "BCS_SaveGame model carries AchievedEndingIDs + bHasWonAgainstFam",
           actual=missing or None)

    missing = _regex_all(playthrough_cpp, [
        r"game\.has_won_against_fam",
        r"game\.achieved_ending_ids",
    ])
    _check(checks, errors, "source.playthrough_gvas_mapping", not missing,
           "playthrough.cpp maps ProfileSave.has_won_against_fam / achieved_ending_ids into BCS_SaveGame",
           actual=missing or None)

    return _anchor_result(errors, checks)


def check_evidence(repo_root: Path) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    errors: list[str] = []

    a53_rel = A53_EVIDENCE
    a53_text = read_text(repo_root / a53_rel)
    a53_ok = False
    a53_detail: dict[str, Any] = {}
    if a53_text is not None:
        try:
            a53 = json.loads(a53_text)
        except json.JSONDecodeError as exc:
            errors.append(f"a53 evidence invalid JSON: {exc}")
            a53 = None
        if isinstance(a53, dict):
            exe = a53.get("original_exe", {})
            impl = exe.get("impl", {}) if isinstance(exe, dict) else {}
            reset = exe.get("reset", {}) if isinstance(exe, dict) else {}
            mapping = (a53.get("original_kismet", {}) or {}).get("mapping", {})
            audit_checks = a53.get("checks", [])
            audit_checks_pass = bool(audit_checks) and all(
                isinstance(c, dict) and c.get("pass") is True for c in audit_checks
            )
            a53_detail = {
                "impl_va": impl.get("va"),
                "mark_fam_won_true": mapping.get("mark_fam_won_true"),
                "mark_fam_won_false": mapping.get("mark_fam_won_false"),
                "reset_fn_va": reset.get("fn_va"),
                "reset_clear_0x1b8_va": reset.get("clear_0x1b8_va"),
                "embedded_checks": len(audit_checks),
                "embedded_checks_all_pass": audit_checks_pass,
            }
            a53_ok = (
                a53.get("schema") == "fix12-agent53-f2-markfamwon-polarity-audit-v1"
                and impl.get("va") == "0x144e0d530"
                and impl.get("returns_true_iff_newly_set_0x1b8") is True
                and reset.get("fn_va") == "0x144e106f0"
                and reset.get("clear_0x1b8_va") == "0x144e1075a"
                and mapping.get("mark_fam_won_true") == "CS_EVENT_010_00"
                and mapping.get("mark_fam_won_false") == "CS_Battle_Win"
                and audit_checks_pass
            )
            _check(checks, errors, "evidence.a53_markfamwon_polarity", a53_ok,
                   "committed a53 original-exe audit: MarkFamWon 0x144e0d530 true iff +0x1b8 0->1, "
                   "reset 0x144e106f0 clears 0x144e1075a, Kismet true->CS_EVENT_010_00 / false->CS_Battle_Win",
                   actual=None if a53_ok else a53_detail)
    else:
        _check(checks, errors, "evidence.a53_markfamwon_polarity", False,
               f"missing evidence file {a53_rel}")

    p16_text = read_text(repo_root / P16_EVIDENCE)
    p16_ok = False
    p16_detail: dict[str, Any] = {}
    if p16_text is not None:
        try:
            p16 = json.loads(p16_text)
        except json.JSONDecodeError as exc:
            errors.append(f"p16 evidence invalid JSON: {exc}")
            p16 = None
        if isinstance(p16, dict):
            pseudo = p16.get("pseudocode", {})
            funcs = p16.get("functions", {})
            impl_text = str(pseudo.get("StartNewGameWithDifficulty_impl_0x144e13350", ""))
            reset_text = str(pseudo.get("ResetOrTransitionCore_0x144e106f0_relevant_path", ""))
            p16_detail = {
                "has_reset_pseudocode": "ResetOrTransitionCore_0x144e106f0_relevant_path" in pseudo,
                "has_newgame_impl_pseudocode": "StartNewGameWithDifficulty_impl_0x144e13350" in pseudo,
                "impl_calls_reset": "ResetOrTransitionCore_0x144e106f0" in impl_text,
                "reset_allocates_new_save": "allocate new save object" in reset_text,
                "start_newgame_impl_key": "StartNewGameWithDifficulty_impl" in funcs,
            }
            p16_ok = (
                p16_detail["has_reset_pseudocode"]
                and p16_detail["has_newgame_impl_pseudocode"]
                and p16_detail["impl_calls_reset"]
                and p16_detail["reset_allocates_new_save"]
                and p16_detail["start_newgame_impl_key"]
            )
            _check(checks, errors, "evidence.p16_newgame_reset_path", p16_ok,
                   "p16 pseudocode: StartNewGameWithDifficulty_impl_0x144e13350 calls "
                   "ResetOrTransitionCore_0x144e106f0 which allocates a fresh save object",
                   actual=None if p16_ok else p16_detail)
    else:
        _check(checks, errors, "evidence.p16_newgame_reset_path", False,
               f"missing evidence file {P16_EVIDENCE}")

    b20_text = read_text(repo_root / B20_EVIDENCE)
    b20_ok = False
    if b20_text is not None:
        b20_ok = (
            '"name": "AchievedEndingIDs"' in b20_text
            and "ArrayProperty inner=IntProperty" in b20_text
            and "bHasWonAgainstFam" in b20_text
            and "BCS_SaveGame.bHasWonAgainstFam" in b20_text
        )
        _check(checks, errors, "evidence.b20_savegame_schema", b20_ok,
               "b20 token evidence lists BCS_SaveGame.AchievedEndingIDs (ArrayProperty int32) "
               "and bHasWonAgainstFam (BoolProperty)")
    else:
        _check(checks, errors, "evidence.b20_savegame_schema", False,
               f"missing evidence file {B20_EVIDENCE}")

    return _anchor_result(errors, checks)


def check_tests(repo_root: Path) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    errors: list[str] = []

    cmake = read_text(repo_root / "tests/ps4_app/CMakeLists.txt") or ""
    test_cpp = read_text(repo_root / "tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp") or ""

    _check(checks, errors, "test.target_registered",
           "add_executable(dg_fix12_agent9_saved_progress_bridge_tests" in cmake
           and "test_fix12_agent9_saved_progress_bridge.cpp" in cmake
           and "add_test(NAME dg_fix12_agent9_saved_progress_bridge_tests" in cmake,
           "tests/ps4_app/CMakeLists.txt registers the bridge regression test")

    missing = _regex_all(test_cpp, [
        r"restore_saved_progress",
        r"save_bcs_savegame_file",
        r"load_bcs_savegame_file",
        r"has_won_against_fam\s*=\s*true",
        r"achieved_ending_ids\s*=\s*\{1,\s*2,\s*1\}",
        r"CS_EVENT_010_00",
        r"CS_Battle_Win",
        re.escape(FRESH_TRACE_HASH),
        r"gameplay_progress_seeded_from_save",
        r"gameplay_saved_has_won_against_fam",
        r"reset_saved_fam_won_for_new_game|beginNewGame",
        r"MarkFamWon=false -> CS_Battle_Win",
    ])
    _check(checks, errors, "test.assertions_pin_f2_f7_bridge", not missing,
           "regression test pins GVAS roundtrip, seeded CS_Battle_Win vs fresh CS_EVENT_010_00, "
           f"fresh trace {FRESH_TRACE_HASH} and the RuntimeEngine Continue/New Game paths",
           actual=missing or None)

    return _anchor_result(errors, checks)


def _resolve_bin(build_dir: Path, name: str) -> Path | None:
    for sub in ("bin", ""):
        base = build_dir / sub if sub else build_dir
        for candidate in (base / f"{name}.exe", base / name):
            if candidate.is_file():
                return candidate
    return None


def _run(cmd: list[str], cwd: Path | None = None, timeout: int = 180) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True,
            timeout=timeout, encoding="utf-8", errors="replace",
        )
        return {"returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"returncode": -1, "stdout": "", "stderr": str(exc)}


def check_executables(repo_root: Path, build_dir: Path, work_dir: Path,
                      skip_exe: bool) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    errors: list[str] = []
    if skip_exe:
        checks.append({"id": "exe.bridge_tests", "pass": True, "skipped": True,
                       "detail": "--skip-exe: executable checks not run"})
        return {"pass": True, "skipped": True, "errors": errors, "checks": checks}

    bridge_bin = _resolve_bin(build_dir, BRIDGE_TEST_BIN)
    if bridge_bin is None:
        errors.append(f"missing binary {BRIDGE_TEST_BIN} under build bin dir")
        checks.append({"id": "exe.bridge_tests", "pass": False,
                       "detail": f"{BRIDGE_TEST_BIN} not found under <build_dir>[/bin]"})
    else:
        res = _run([str(bridge_bin)], cwd=repo_root)
        tail = [ln for ln in res["stdout"].splitlines() if ln.strip()][-20:]
        ok = res["returncode"] == 0 and "all passed" in res["stdout"]
        _check(checks, errors, "exe.bridge_tests", ok,
               "saved-progress bridge regression test exits 0 with 'all passed'",
               actual={"returncode": res["returncode"], "stdout_tail": tail,
                       "stderr_tail": res["stderr"].splitlines()[-10:]})

    trace_bin = _resolve_bin(build_dir, "dg_gameplay_session_trace")
    if trace_bin is None:
        errors.append("missing binary dg_gameplay_session_trace under build bin dir")
        checks.append({"id": "exe.session_trace_fresh", "pass": False,
                       "detail": "dg_gameplay_session_trace not found"})
    else:
        for cid, seed, expected_hash in (
            ("exe.session_trace_fresh", "20261229", FRESH_TRACE_HASH),
            ("exe.session_trace_12345", "12345", ALT_TRACE_HASH),
        ):
            res = _run([str(trace_bin), "full_round", "--seed", seed])
            lines = [ln for ln in res["stdout"].splitlines() if ln.strip()]
            hash_line = lines[-1] if lines else ""
            ok = res["returncode"] == 0 and hash_line == f"hash={expected_hash}"
            _check(checks, errors, cid, ok,
                   f"dg_gameplay_session_trace full_round --seed {seed} -> {hash_line}",
                   expected=f"hash={expected_hash}", actual=hash_line)

    play_bin = _resolve_bin(build_dir, "dg_playthrough")
    if play_bin is None:
        errors.append("missing binary dg_playthrough under build bin dir")
        checks.append({"id": "exe.playthrough", "pass": False,
                       "detail": "dg_playthrough not found"})
    else:
        out_dir = work_dir / "playthrough"
        res = _run([str(play_bin), "--repo-root", str(repo_root), "--out", str(out_dir),
                    "--trace", str(out_dir / "trace.jsonl"),
                    "--summary", str(out_dir / "summary.json")], cwd=repo_root, timeout=300)
        lines = [ln for ln in res["stdout"].splitlines() if ln.strip()]
        out_line = lines[-1] if lines else ""
        normalized = out_line.replace(str(out_dir), "<work>/playthrough")
        ok = (
            res["returncode"] == 0
            and "ok=1" in out_line
            and f"records={PLAYTHROUGH_RECORDS}" in out_line
            and f"body_records={PLAYTHROUGH_BODY_RECORDS}" in out_line
            and "final_screen=load" in out_line
            and PLAYTHROUGH_SHA in out_line
        )
        _check(checks, errors, "exe.playthrough", ok,
               f"dg_playthrough host full playthrough unchanged "
               f"({PLAYTHROUGH_RECORDS}/{PLAYTHROUGH_BODY_RECORDS} records, "
               "final_screen=load, sha256 "
               + PLAYTHROUGH_SHA[:16] + "...)",
               expected=f"sha256={PLAYTHROUGH_SHA}",
               actual={"returncode": res["returncode"], "stdout": normalized,
                       "stderr_tail": res["stderr"].splitlines()[-5:]})

    return {"pass": not errors, "skipped": False, "errors": errors, "checks": checks}


def _flatten_checks(groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for g in groups:
        for c in g.get("checks", []):
            item = {"id": c["id"], "pass": c["pass"]}
            if c.get("skipped"):
                item["skipped"] = True
            out.append(item)
    return out


def portable_evidence(payload: dict[str, Any]) -> dict[str, Any]:
    text = json.dumps(payload, ensure_ascii=True)
    leaks: list[str] = []
    for m in re.finditer(r"[A-Za-z]:\\\\[^\s\"']*|[A-Za-z]:/[^\s\"']*", text):
        leaks.append(m.group(0)[:120])
    for m in re.finditer(r"(?:/Users/|/home/)[^\s\"']*", text):
        leaks.append(m.group(0)[:120])
    leaks = sorted(set(leaks))
    return {"pass": not leaks, "leaks": leaks}


def run_audit(repo_root: Path, build_dir: Path | None, work_dir: Path | None,
              skip_exe: bool) -> dict[str, Any]:
    source = check_source(repo_root)
    evidence = check_evidence(repo_root)
    tests = check_tests(repo_root)
    if skip_exe:
        exe = check_executables(repo_root, build_dir or Path("."), work_dir or Path("."), True)
    else:
        if build_dir is None:
            exe = {"pass": False, "skipped": False,
                   "errors": ["--build-dir is required unless --skip-exe is passed"],
                   "checks": [{"id": "exe.bridge_tests", "pass": False,
                               "detail": "--build-dir not provided"}]}
        else:
            work = work_dir or (build_dir / "fix12_agent9_audit_work")
            work.mkdir(parents=True, exist_ok=True)
            exe = check_executables(repo_root, build_dir, work, False)

    groups = {"source": source, "evidence": evidence, "tests": tests, "executables": exe}
    checks = _flatten_checks(list(groups.values()))
    errors: list[str] = []
    for name, g in groups.items():
        for e in g.get("errors", []):
            errors.append(f"{name}: {e}")
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "tool": TOOL,
        "tool_sha256": sha256_file(Path(__file__)),
        "pass": all(c["pass"] for c in checks) and not errors,
        "summary": {
            "checks_total": len(checks),
            "checks_passed": sum(1 for c in checks if c["pass"] and not c.get("skipped")),
            "checks_failed": sum(1 for c in checks if not c["pass"]),
            "checks_skipped": sum(1 for c in checks if c.get("skipped")),
            "executable_checks_skipped": bool(skip_exe),
        },
        "groups": {
            name: {k: v for k, v in g.items() if k != "checks"} for name, g in groups.items()
        },
        "checks": groups,
        "errors": errors,
    }
    payload["portable_evidence"] = portable_evidence(payload)
    payload["pass"] = payload["pass"] and payload["portable_evidence"]["pass"]
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="fix12 agent-9 saved-progress F2/F7 bridge audit (static + executable)"
    )
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[2]),
                        help="repository root (default: derived from this script)")
    parser.add_argument("--build-dir", default=None,
                        help="CMake build directory containing bin/ (required unless --skip-exe)")
    parser.add_argument("--work-dir", default=None,
                        help="scratch dir for the playthrough run (default <build-dir>/fix12_agent9_audit_work)")
    parser.add_argument("--skip-exe", action="store_true",
                        help="only run static source/evidence/test checks")
    parser.add_argument("--out", default=None, help="write the JSON report to this path")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    build_dir = Path(args.build_dir).resolve() if args.build_dir else None
    work_dir = Path(args.work_dir).resolve() if args.work_dir else None
    payload = run_audit(repo_root, build_dir, work_dir, args.skip_exe)
    text = json.dumps(payload, sort_keys=True, indent=2) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    s = payload["summary"]
    print(f"{SCHEMA} pass={int(payload['pass'])} checks={s['checks_passed']}/{s['checks_total']} "
          f"skipped={s['checks_skipped']} errors={len(payload['errors'])}")
    for err in payload["errors"]:
        print(f"ERROR {err}")
    return 0 if payload["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
