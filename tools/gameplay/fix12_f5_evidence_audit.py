#!/usr/bin/env python3
"""Independent evidence audit for fix12 F5 (GameOver enter / WB_GameOver lifecycle).

Cross-checks the shipping-asset evidence against the candidate implementation
and tests, so a reviewer does not have to trust the helper report prose:

  1. analysis/ui/umg_bytecode_lift.json (WB_GameOver uasset bytecode lift):
     every lifecycle offset/statement cited by F5 must exist with the cited
     semantics (Construct skip-disable, @2371 challenge branch, Gauge.Init,
     Delay(0.2) @2660, entry 85 GetLevelParams/Add Status Up Item @611,
     AddBattleXP @760, Start Update @846, delegate binds @882/905/946/969,
     AsyncSaveData @1010/1040, ResetSkip @1082, SetSkipAvailable(true) @1114,
     IsLevelUpOnly @1650 -> NotifyGrowthFinished @1684 vs ShowChoiseUI @1695,
     ShowChoiseUI @2771 UseMoney=false @3095, On Retry @3956 / On Title @4116
     FadeOut 0.5 -> Delay(0.6), OnFinishUpdate @4367 / Delay(0.2) @4400,
     SkipGrowth @4460, Init Gauge.Init(GetTotalXP, GetPlayerLevel)).
  2. reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json
     (raw Kismet dump of GA_MainGameState_GameOver.uasset made by agent-23;
     read via --kismet-json or `git show origin/agent-23/help-fix12:...` when
     the file is not in the working tree): OnStarted @736 -> @755 -> @780 is a
     no-op; OnCompleted @712/@731, OnAborted @688/@707 and OnFailed @489 reach
     the shared completion block @508 (create WB_GameOver_C, @561
     SetupChallengeGameOver, @603 EX_False bPlayFadeIn, @636
     AddToPlayerScreen(0)).
  3. src/gameplay/main_game_session.cpp: the candidate records/implements the
     citations above and lives in GameOverState.
  4. tests/gameplay/test_main_game_session_results.cpp: the six fix12_f5_*
     DG_TEST cases exist.

The tool is read-only and stdlib-only. Exit 0 when every checked rule passes,
1 on any failed rule, 2 on missing input files.

Usage:
  python tools/gameplay/fix12_f5_evidence_audit.py
  python tools/gameplay/fix12_f5_evidence_audit.py --json reports/evidence/fix12/agent-58/f5_evidence_audit.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

SCHEMA = "fix12.agent58.f5_evidence_audit.v1"

# (id, offset label, window lines, required tokens)
WB_GAMEOVER_RULES = [
    ("construct_skip_disable", 2338, 1, ["SetSkipAvailable(false)"]),
    ("construct_challenge_branch", 2371, 1, ["goto L2466"]),
    ("construct_collapse_box", 2385, 1, ["VerticalBox_67.SetVisibility(1)"]),
    ("construct_collapse_skip", 2423, 1, ["SkipButton.SetVisibility(1)"]),
    ("construct_challenge_delay", 15, 1, ["Delay(self, 0.2", "skip(70)"]),
    ("construct_challenge_show_choice", 70, 1, ["Show Choise UI()"]),
    ("construct_init_call", 2466, 4, ["Init()"]),
    ("construct_fadein_gate", 2486, 1, ["if (!bPlayFadeIn) goto L2660"]),
    ("construct_delay", 2660, 1, ["Delay(self, 0.2", "skip(85)"]),
    ("entry85_get_level_params", 131, 5, ["GetPlayerLevel", "GetLevelParams"]),
    ("entry85_add_status_up_item", 611, 1, ["Add Status Up Item(", ".OldValue", ".NewValue"]),
    ("entry85_get_run_alcohol", 680, 4, ["GetRunAlcoholConsumed"]),
    ("entry85_add_battle_xp", 760, 1, ["AddBattleXP"]),
    ("entry85_status_up_param", 819, 1, ["Status Up Param = CallFunc_AddBattleXP_ReturnValue"]),
    ("entry85_gauge_start_update", 846, 1, ["WB_GameOver_Gauge.Start Update()"]),
    ("entry85_bind_finish_update_factory", 882, 2, ["BindDelegate", "On Finish Update"]),
    ("entry85_bind_finish_update_add", 905, 2, ["AddDelegate", "WB_GameOver_Gauge.OnFinishUpdate"]),
    ("entry85_bind_levelup_factory", 946, 2, ["BindDelegate", "On LevelUp"]),
    ("entry85_bind_levelup_add", 969, 2, ["AddDelegate", "WB_GameOver_Gauge.OnLevelUp"]),
    ("entry85_async_save", 1010, 4, ["AsyncSaveData"]),
    ("entry85_async_save_call", 1040, 1, ["AsyncSaveData"]),
    ("entry85_reset_skip", 1082, 1, ["ResetSkip()"]),
    ("entry85_skip_available_true", 1114, 1, ["SetSkipAvailable(true)"]),
    ("on_levelup_goto", 4455, 1, ["goto L2715"]),
    ("on_levelup_get_diff", 1836, 1,
     ["GetLevelUpParamDiff", "K2Node_CustomEvent_Old_Level", "K2Node_CustomEvent_New_Level"]),
    ("on_levelup_add_status_up_item", 1963, 1, ["Add Status Up Item("]),
    ("on_levelup_loop", 2101, 4, ["GetLevelUpParamDiff"]),
    ("on_finish_update_skip_disable", 4367, 1, ["SetSkipAvailable(false)"]),
    ("on_finish_update_delay", 4400, 1, ["Delay(self, 0.2", "skip(1650)"]),
    ("finish_is_level_up_only", 1650, 1, ["IsLevelUpOnly"]),
    ("finish_levelup_only_jump", 1670, 1, ["goto L1695"]),
    ("finish_notify_growth_finished", 1684, 1, ["NotifyGrowthFinished"]),
    ("finish_show_choice_ui", 1695, 1, ["Show Choise UI()"]),
    ("skip_growth_entry", 4460, 1, ["SkipGrowth()"]),
    ("show_choice_create_widget", 2771, 1,
     ["WidgetBlueprintGeneratedClass'WB_Choise_C'"]),
    ("show_choice_left_text", 2824, 1, ["SYS_05BTN_END_000"]),
    ("show_choice_left_set", 2895, 1, ["SetTextPropertyByName", "Text_Left"]),
    ("show_choice_retry_literal", 2936, 1, ["MakeLiteralText", "SYS_05BTN_TTL_000"]),
    ("show_choice_resolve_retry", 3017, 1,
     ["ResolveRetryButtonText", "CallFunc_MakeLiteralText_ReturnValue"]),
    ("show_choice_right_set", 3054, 1, ["SetTextPropertyByName", "Text_Right"]),
    ("show_choice_use_money_false", 3095, 1, ["SetBoolPropertyByName", "UseMoney", "false"]),
    ("show_choice_bind_title", 3147, 4, ["BindDelegate", "On Title"]),
    ("show_choice_add_title", 3170, 4, ["AddDelegate", "OnPressedLeftFast"]),
    ("show_choice_bind_retry", 3211, 4, ["BindDelegate", "On Retry"]),
    ("show_choice_add_retry", 3234, 4, ["AddDelegate", "OnPressedRightFast"]),
    ("show_choice_add_player_screen", 3275, 1, ["AddToPlayerScreen(0)"]),
    ("on_retry_fadeout_0_5", 3956, 1, ["NewPlayAnimationProxyObject", "FadeOut", "0.5"]),
    ("on_title_fadeout_0_5", 4116, 1, ["NewPlayAnimationProxyObject", "FadeOut", "0.5"]),
    ("on_retry_choice_fade_out", 4276, 1, ["WB Choise.Fade Out()"]),
    ("on_retry_delay_0_6", 4312, 1, ["Delay(self, 0.6", "skip(1222)"]),
    ("on_retry_reset_progress", 1252, 1, ["ResetProgressForNewGame"]),
    ("on_retry_async_save", 1324, 1, ["AsyncSaveData"]),
    ("on_retry_not_challenge", 1396, 1, ["Not_PreBool"]),
    ("on_retry_options", 1466, 1, ["GetRetryOpenLevelOptions"]),
    ("on_retry_open_map", 1494, 1,
     ["OpenLevelBySoftObjectPtr", "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame"]),
    ("on_title_fade_out", 1710, 1, ["WB Choise.Fade Out()"]),
    ("on_title_delay_0_6", 1746, 1, ["Delay(self, 0.6", "skip(1594)"]),
    ("on_title_open_boot", 1594, 1,
     ["OpenLevelBySoftObjectPtr", "/Game/Bacchus/Maps/Boot.Boot", "From=Menu?"]),
]

WB_GAMEOVER_FUNCTIONS = {
    "Construct": [2338],
    "On Finish Update": [4367],
    "On LevelUp": [4455],
    "On Retry": [3956],
    "On Title": [4116],
    "Show Choise UI": [2771],
}

# GA_MainGameState_GameOver Kismet (agent-23 raw dump summary).
GAMEOVER_FUNCTION_ENTRIES = {
    "K2_ActivateAbility": 775,
    "OnAborted_8AC13DF9477DCD07D111A5ABE76AAB6B": 688,
    "OnCompleted_8AC13DF9477DCD07D111A5ABE76AAB6B": 712,
    "OnFailed_8AC13DF9477DCD07D111A5ABE76AAB6B": 489,
    "OnStarted_8AC13DF9477DCD07D111A5ABE76AAB6B": 736,
}

# offset -> (required tokens in "meaning" + "excerpt")
GAMEOVER_STATEMENT_RULES = {
    108: ["RunScriptAsync", "CS_Battle_GameOver"],
    149: ["IsValid", "RunScriptAsync"],
    178: ["@780"],
    192: ["BindDelegate", "OnStarted_"],
    215: ["AddMulticastDelegate", "OnStarted"],
    256: ["BindDelegate", "OnCompleted_"],
    279: ["AddMulticastDelegate", "OnCompleted"],
    320: ["BindDelegate", "OnAborted_"],
    343: ["AddMulticastDelegate", "OnAborted"],
    384: ["BindDelegate", "OnFailed_"],
    407: ["AddMulticastDelegate", "OnFailed"],
    448: ["Activate"],
    489: ["OnFailed", "@508"],
    508: ["WB_GameOver_C"],
    561: ["SetupChallengeGameOver"],
    603: ["bPlayFadeIn", "false"],
    636: ["AddToPlayerScreen"],
    688: ["OnAborted"],
    707: ["@508"],
    712: ["OnCompleted"],
    731: ["@508"],
    736: ["OnStarted", "NO-OP", "@780"],
    755: ["@780"],
    780: [],
}

# WB_GameOver Kismet statements confirmed in the same agent-23 dump.
WB_GAMEOVER_KISMET_RULES = {
    710: ["GetRunAlcoholConsumed"],
    760: ["AddBattleXP"],
    819: ["Status Up Param"],
    1040: ["AsyncSaveData"],
    1114: ["SetSkipAvailable(true)"],
    1252: ["ResetProgressForNewGame"],
    1324: ["AsyncSaveData"],
    1396: ["Not_PreBool", "bChallengeChoiceOnly"],
    1425: ["bStartNewGame"],
    1466: ["GetRetryOpenLevelOptions"],
    1494: ["OpenLevelBySoftObjectPtr", "LV_Sandbox_MainGame"],
    1594: ["Boot", "From=Menu?"],
    2371: ["bChallengeChoiceOnly"],
    2423: ["SkipButton"],
    2771: ["WB_Choise_C"],
    4312: ["Delay(0.6)"],
    4460: ["SkipGrowth"],
}

# Candidate source citations that must exist in GameOverState.
SOURCE_REQUIRED = [
    "RunScriptAsync(CS_Battle_GameOver)",
    "OnStarted",
    "OnCompleted",
    "OnAborted",
    "OnFailed",
    "K@508 Create WB_GameOver_C SetupChallengeGameOver@561",
    "bPlayFadeIn=false K@603 EX_False AddToPlayerScreen(0) @636",
    "K@2338",
    "K@2371",
    "VerticalBox_67.SetVisibility(Collapsed) @2385",
    "SkipButton.SetVisibility(Collapsed) @2423",
    "K@2660 Delay(self,0.2)",
    "phase=GetLevelParams@131 AddStatusUpItem@611",
    "AddBattleXP",
    "Start Update() @846",
    "K[32] AsyncSaveData",
    "ResetSkip @1082 SetSkipAvailable(true) @1114",
    "phase=OnLevelUp@4455 GetLevelUpParamDiff@2101",
    "OnFinishUpdate @4367",
    "Delay(self,0.2) @4400",
    "K@1650 IsLevelUpOnly=true",
    "K@1684 NotifyGrowthFinished",
    "K@1695 ShowChoiseUI @2771",
    "UseMoney",
    "K@3095",
    "fade_out_choice",
    "K@3956",
    "K@4276",
    "K@4312",
    "K@4116",
    "K@1710",
    "K@1746",
    "SkipToEnd",
]

TEST_REQUIRED = [
    "fix12_f5_gameover_waits_for_script_completion",
    "fix12_f5_gameover_growth_lifecycle_order_and_level_up",
    "fix12_f5_gameover_level_up_only_notifies_without_choice",
    "fix12_f5_gameover_challenge_choice_only_lifecycle",
    "fix12_f5_gameover_skip_growth_event",
    "fix12_f5_gameover_retry_title_use_both_fade_fields",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_kismet_evidence(repo_root: Path, explicit: str | None):
    """Returns (dict, provenance_str, sha256_hex) or (None, reason, None)."""
    candidates = []
    if explicit:
        candidates.append(("explicit", Path(explicit)))
    candidates.append((
        "worktree",
        repo_root / "reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json",
    ))
    for origin, path in candidates:
        if path.is_file():
            raw = path.read_bytes()
            return json.loads(raw.decode("utf-8")), f"{origin}:{path.name}", sha256_bytes(raw)
    # Fall back to the pushing branch's committed blob without checking it out.
    rel = "reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json"
    for ref in ("origin/agent-23/help-fix12", "agent-23/help-fix12"):
        try:
            raw = subprocess.check_output(
                ["git", "-C", str(repo_root), "show", f"{ref}:{rel}"],
                stderr=subprocess.DEVNULL,
            )
            return json.loads(raw.decode("utf-8")), f"git:{ref}:{rel}", sha256_bytes(raw)
        except Exception:
            continue
    return None, "agent-23 original_kismet_lifecycle_evidence.json not found", None


def check_bytecode_lift(lift_path: Path):
    failures = []
    passed = 0
    if not lift_path.is_file():
        return {"status": "failed", "error": f"missing {lift_path}"}, 0, 0
    raw = lift_path.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    pkg = data.get("packages", {}).get("WB_GameOver")
    if not isinstance(pkg, dict):
        return {"status": "failed", "error": "WB_GameOver package missing"}, 0, 0
    functions = {f["name"]: f for f in pkg.get("functions", [])}
    total = 0

    # Function entry points.
    for name, entries in WB_GAMEOVER_FUNCTIONS.items():
        total += 1
        fn = functions.get(name)
        if fn is None:
            failures.append(f"function {name} missing")
        elif entries and fn.get("ubergraph_entries") != entries:
            failures.append(
                f"function {name} ubergraph_entries {fn.get('ubergraph_entries')} != {entries}"
            )
        else:
            passed += 1

    # Init() and SkipGrowth() bodies.
    init = functions.get("Init")
    total += 1
    init_text = "\n".join(init.get("pseudocode", [])) if init else ""
    if ("WB_GameOver_Gauge.Init(" in init_text and "GetTotalXP" in init_text
            and "GetPlayerLevel" in init_text):
        passed += 1
    else:
        failures.append("Init() does not call WB_GameOver_Gauge.Init(GetTotalXP, GetPlayerLevel)")
    skip = functions.get("SkipGrowth")
    total += 1
    skip_text = "\n".join(skip.get("pseudocode", [])) if skip else ""
    if "WB_GameOver_Gauge.SkipToEnd()" in skip_text and "SetSkipAvailable(false)" in skip_text:
        passed += 1
    else:
        failures.append("SkipGrowth() does not call SkipToEnd + SetSkipAvailable(false)")

    # ExecuteUbergraph statements.
    ubergraph = functions.get("ExecuteUbergraph_WB_GameOver", {}).get("pseudocode", [])
    labels = {}
    for idx, line in enumerate(ubergraph):
        if isinstance(line, str) and line.startswith("L") and line.endswith(":"):
            try:
                labels[int(line[1:-1])] = idx
            except ValueError:
                continue
    for rule_id, offset, span, tokens in WB_GAMEOVER_RULES:
        total += 1
        idx = labels.get(offset)
        if idx is None:
            failures.append(f"{rule_id}: label L{offset} missing")
            continue
        # Skip the "L<offset>:" label itself; check the following span lines.
        window = "\n".join(str(x) for x in ubergraph[idx + 1: idx + 1 + span])
        missing = [tok for tok in tokens if tok not in window]
        if missing:
            failures.append(f"{rule_id}: L{offset} window missing {missing}")
        else:
            passed += 1

    return {
        "status": "passed" if passed == total else "failed",
        "checks": total,
        "passed": passed,
        "failed": total - passed,
        "failures": failures,
        "package_sha256": sha256_bytes(raw),
    }, passed, total


def _find_function(findings: dict, prefix: str):
    for name, value in findings.items():
        if name.startswith(prefix):
            return name, value
    return None, None


def check_kismet(evidence: dict):
    failures = []
    passed = 0
    total = 0
    findings = evidence.get("findings", {})

    go_name, go = _find_function(findings, "GA_MainGameState_GameOver")
    total += 1
    if go is None:
        failures.append("GA_MainGameState_GameOver findings missing")
    else:
        passed += 1

    if go is not None:
        funcs = go.get("functions", {})
        for name, entry in GAMEOVER_FUNCTION_ENTRIES.items():
            total += 1
            got = funcs.get(name, {}).get("entry_offset")
            if got == entry:
                passed += 1
            else:
                failures.append(f"GA_MainGameState_GameOver function {name} entry {got} != {entry}")

        stmts = {int(s.get("offset", -1)): s for s in go.get("ubergraph", {}).get("statements", [])}
        for offset, tokens in GAMEOVER_STATEMENT_RULES.items():
            total += 1
            stmt = stmts.get(offset)
            if stmt is None:
                failures.append(f"GA_MainGameState_GameOver statement @{offset} missing")
                continue
            text = str(stmt.get("meaning", "")) + " " + str(stmt.get("excerpt", ""))
            missing = [tok for tok in tokens if tok not in text]
            if missing:
                failures.append(f"GA_MainGameState_GameOver @{offset} missing {missing}")
            else:
                passed += 1
        # Shared completion block: OnFailed 489, OnAborted 707, OnCompleted 731 all jump to 508
        # and @508 is the only WB_GameOver_C creation statement in the dump.
        total += 1
        create_count = sum(
            1 for s in stmts.values()
            if "WB_GameOver_C" in str(s.get("meaning", ""))
            and "Create" in str(s.get("meaning", ""))
        )
        if create_count == 1:
            passed += 1
        else:
            failures.append(f"expected exactly 1 WB_GameOver_C create statement, got {create_count}")

    wb_name, wb = _find_function(findings, "WB_GameOver")
    total += 1
    if wb is None:
        failures.append("WB_GameOver findings missing")
    else:
        passed += 1
        wb_stmts = {int(s.get("offset", -1)): s for s in wb.get("ubergraph", {}).get("statements", [])}
        for offset, tokens in WB_GAMEOVER_KISMET_RULES.items():
            total += 1
            stmt = wb_stmts.get(offset)
            if stmt is None:
                failures.append(f"WB_GameOver Kismet statement @{offset} missing")
                continue
            text = str(stmt.get("meaning", "")) + " " + str(stmt.get("excerpt", ""))
            missing = [tok for tok in tokens if tok not in text]
            if missing:
                failures.append(f"WB_GameOver Kismet @{offset} missing {missing}")
            else:
                passed += 1

    return {
        "status": "passed" if passed == total else "failed",
        "checks": total,
        "passed": passed,
        "failed": total - passed,
        "failures": failures,
        "assets_checked": len(evidence.get("assets", [])),
        "raw_probe_sha256": evidence.get("provenance", {}).get("raw_probe_json_sha256"),
        "verification": evidence.get("verification"),
    }, passed, total


def check_source_text(path: Path, required, label: str):
    if not path.is_file():
        return {"status": "failed", "error": f"missing {path}"}, 0, len(required)
    text = path.read_text(encoding="utf-8", errors="replace")
    raw = path.read_bytes()
    failures = [tok for tok in required if tok not in text]
    passed = len(required) - len(failures)
    return {
        "status": "passed" if not failures else "failed",
        "checks": len(required),
        "passed": passed,
        "failed": len(failures),
        "failures": failures,
        "file": label,
        "sha256": sha256_bytes(raw),
    }, passed, len(required)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--kismet-json", default=None)
    parser.add_argument("--json", default=None, help="write JSON result to this path")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[2]
    lift = repo_root / "analysis/ui/umg_bytecode_lift.json"
    session_cpp = repo_root / "src/gameplay/main_game_session.cpp"
    tests_cpp = repo_root / "tests/gameplay/test_main_game_session_results.cpp"

    sections = {}
    passed_total = 0
    checks_total = 0
    skipped = []

    section, p, t = check_bytecode_lift(lift)
    sections["wb_gameover_bytecode_lift"] = section
    passed_total += p
    checks_total += t

    evidence, provenance, evidence_sha = load_kismet_evidence(repo_root, args.kismet_json)
    if evidence is None:
        sections["gameover_kismet_agent23"] = {
            "status": "skipped",
            "reason": provenance,
            "hint": "pass --kismet-json or fetch origin/agent-23/help-fix12",
        }
        skipped.append("gameover_kismet_agent23")
    else:
        section, p, t = check_kismet(evidence)
        section["provenance"] = provenance
        section["sha256"] = evidence_sha
        sections["gameover_kismet_agent23"] = section
        passed_total += p
        checks_total += t

    section, p, t = check_source_text(session_cpp, SOURCE_REQUIRED,
                                      "src/gameplay/main_game_session.cpp")
    sections["candidate_implementation"] = section
    passed_total += p
    checks_total += t

    section, p, t = check_source_text(tests_cpp, TEST_REQUIRED,
                                      "tests/gameplay/test_main_game_session_results.cpp")
    sections["candidate_tests"] = section
    passed_total += p
    checks_total += t

    failed_total = checks_total - passed_total
    result = {
        "schema": SCHEMA,
        "generated_by": "tools/gameplay/fix12_f5_evidence_audit.py",
        "repo_root_relative_inputs": True,
        "summary": {
            "checks": checks_total,
            "passed": passed_total,
            "failed": failed_total,
            "skipped_sections": skipped,
            "verdict": "PASS" if failed_total == 0 and not skipped else (
                "PASS_WITH_SKIPS" if failed_total == 0 else "FAIL"),
        },
        "sections": sections,
        "notes": [
            "Static audit of committed original-asset extractions plus candidate source/tests.",
            "Does not replace runtime probe/ctest execution or console capture; see "
            "reports/evidence/fix12/agent-58/f5_verification.json.",
        ],
    }

    if args.json:
        out = Path(args.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8", newline="\n")

    print(f"schema={SCHEMA}")
    for name, section in sections.items():
        print(f"  {name}: {section.get('status')} "
              f"{section.get('passed', 0)}/{section.get('checks', 0)}")
        for failure in section.get("failures", []):
            if isinstance(failure, str):
                print(f"    FAIL {failure}")
        if "reason" in section and section.get("status") == "skipped":
            print(f"    SKIP {section['reason']}")
    print(f"TOTAL {passed_total}/{checks_total} passed, {failed_total} failed, "
          f"skipped={skipped}")
    print(f"VERDICT {result['summary']['verdict']}")
    if failed_total:
        return 1
    if skipped:
        return 1  # a skipped evidence section is not a full pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
