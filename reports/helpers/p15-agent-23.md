# p15 helper (agent-23) — fold recovered T12/T13 Kismet predicate into p05, runtime, gate and parity goldens

## Summary

Helper slice on branch `agent-23/help-p15` (base `origin/agent-20/p15` @
`8deae2f`). Folded the agent-36 T12/T13 Kismet decode and the native
`IsFamRuleGaugeFull` body (`0x144df2790`) into the p05 recovered JSON, the
Python recovered model, the C++ session runtime and its scenario golden, the
p15 acceptance gate, the p04/p05 parity goldens and the gameplay docs.

T12 and T13 are now both `confirmed` in
`analysis/gameplay/bar_state_machine_recovered.json`: the SuggestChangeRules
guard is `BooleanOR(BCS_MainGameSubsystem::IsFamRuleGaugeFull(), this.ForceSuggest)`;
TRUE is the full suggestion/accept flow (T12, 18 ordered actions including
`ResetFamRuleGauge@234` and `TransitionToNextState@266`), FALSE is the Idle
skip (T13, 5 ordered actions, no glow/UI/scripts/activation/gauge reset). The
two T12/T13 `SessionPolicies` seams are removed; only the two genuinely
blocked seams remain (`retry_open_level_options` for G10,
`retry_text_override_key` for U16).

## Findings

- **Kismet evidence (`GA_MainGameState_SuggestChangeRules.uasset`)**:
  fresh single-asset StateProbe dump (`loaded_count=1`, `failed_count=0`,
  28 exports, 182,122 bytes, sha256
  `2b86906a461c049f08b4a983900b803c505b30c63fb950d6b36e2ca2160640e5`,
  temp-only `t12_probe.json`) confirms `K2_ActivateAbility` 5906->5673,
  `@5703 IsFamRuleGaugeFull()`, `@5745 BooleanOR(ReturnValue, ForceSuggest)`,
  `@5783 EX_JumpIfNot -> CodeOffset 2641`.
  - TRUE (`@5797`): `BeginFamTrickSuggestGlow` -> `@3002`
    `SelectRandomFamSkillItem` -> `@3093 MarkFamRuleSuggestSeen` -> `@3354`
    `RunScript(CS_Battle_FamRule_Suggest)` -> `@2321 PlayFamAnimaiton(Suggest)`
    -> `@5478 WB_MainGame_SuggestFamRule` / `@5638
    ShowSuggestPartnerDialog(244.0)` -> `@3954 WB_Choise`; accept
    `@5298`->`@1340`: `@940 Suggest.Yes`, `@1287 ApplyFamSkill`, `@1328
    PlayFamTrickActivateGlow`, `@1740 RunScriptAsync(CS_Battle_FamRule_CutIn)`,
    `@477 WaitDelay(0.9)`, `@234 ResetFamRuleGauge`, `@266
    TransitionToNextState`; OnEndAbility `@4941 AddCurrentTurn(1)`, `@5008
    CoolOff.Finish`, `@5201 EndFamTrickSuggestGlow`.
  - FALSE (`@2641`): `PlayFamAnimaiton(Idle)` -> `@2961
    TransitionToNextState` -> OnEndAbility (`AddCurrentTurn(1)`,
    `CoolOff.Finish`, `EndFamTrickSuggestGlow`).
- **Native `IsFamRuleGaugeFull` (`0x144df2790`)**: UFunction `0x147915b50` ->
  thunk `0x144d239a0` -> body `0x144df2790`; `rax=[rcx+0x2d0]` rule pointer;
  null -> max=3, else max=`[rax+0x1f8]` (`FamRuleGaugeMax`); clamps
  `max=max(max,1)`; returns `cmp dword[rcx+0x630], max; setge al` (gauge
  overflow is at `+0x634`). Recorded in T12/T13 `evidence.native_refs`,
  `status_note`, `provenance.t12_t13_kismet_decode` and docs.
- **`ForceSuggest` scan**: full 3672-package `--scan-refs`-style scan
  (`packages_scanned=3672`, `packages_failed=0`, errors=0) matches only
  `Bacchus/Gameplay/MainGame/State/GA_MainGameState_SuggestChangeRules.uasset`
  (NameMap only, no imports/exports; scan JSON temp-only sha256
  `4e4ab7e32c7ef0912b05354241b26c17e9f98a0923123be92de6c55c02366485`). No
  native writer was observed, so `SessionContext::force_suggest` is a plain
  host input consumed on SuggestChangeRules entry (default false).
- **Gauge retention correction**: the Cheer handler previously stored only the
  gauge overflow remainder, which could never satisfy the recovered
  `FamRuleGauge >= max` predicate. It now retains the full gauge
  (`ctx.fam_rule_gauge = gauge.trigger_due ? gauge_max : gauge.progress_after;`
  while `advance_fam_rule_gauge()` still reports overflow). As a result the
  deterministic full-round scenario naturally reaches T12 once on the third
  Cheer (gauge 3, which is reset by `ResetFamRuleGauge@234`) and T13 four
  times (turns 1, 2, 4, 5).
- **JSON compatibility**: `states[]` in the p05 JSON is byte-for-byte unchanged
  (validator b16 equality), `evidence.legacy_evidence` is preserved, and
  `native_functions` stays at 30. T12 keeps its b16 fields under
  `b16_resolution` and moves to `status: "confirmed"`; confidence summary is
  now 40 confirmed / 0 partial / 1 confirmed_dev_path (`G13`) / 1
  blocked_reclassified (`T29`).

## Changes

- `analysis/gameplay/bar_state_machine_recovered.json` — T12 (branch guard
  priority 1 TRUE, 18 actions, 21 Kismet decode cites, `0x144df2790` native
  ref, status `confirmed`), T13 (branch guard priority 2 FALSE, 5 actions,
  6 decode cites, status `confirmed`), updated V-T12/V-T13 trace vectors,
  confidence summary, provenance `t12_t13_kismet_decode` and methodology note.
  New size 341,299 bytes, sha256
  `4af0f78ee1744ea497a1eee52b5f17585e185e0e33da9d7818a4d37648f98faa`
  (was 328,429 bytes / `1608043810...`).
- `tools/gameplay/bar_state_machine/bar_state_machine_model.py` —
  SuggestChangeRules branch now `fam_rule_gauge_full or force_suggest -> T12`,
  elif `idle_skip_completed -> T13`, else stay.
- `src/gameplay/main_game_session.{h,cpp}` — removed the two T12/T13 policy
  seams, added `SessionContext::force_suggest`, rewrote
  `SuggestChangeRulesState::on_enter` for the recovered T12 full flow and T13
  Idle skip, kept `TransitionConfidence::ConfirmedCallPartialGuard` enum token
  for API compatibility while T12's spec row is `TransitionConfidence::Confirmed`
  (trigger/condition/evidence text preserved for b16 parity), retained full
  fam-rule gauge in Cheer, and updated scenario/driver comments.
- `tests/gameplay/test_main_game_session_flow.cpp`,
  `test_main_game_session_evidence.cpp`,
  `test_main_game_session_scenario.cpp` — T12/T13 branch coverage (T12 full
  flow, T13 Idle skip, `force_suggest` override), updated counts/policy
  assertions and new scenario golden (578 entries, 32 ticks, hash
  `77c022867095ddd8`, seed 12345 hash `9a91d1a37523e7cc`, T12=1/T13=4).
- `tools/gameplay/p15_agent56_acceptance_gate.py` +
  `tests/gameplay/test_p15_agent56_acceptance_gate.py` — status counts
  40/1/1, `BLOCKED_POLICY_SEAMS` reduced to G10/U16, T12 reclassified token
  check includes `IsFamRuleGaugeFull`/`ForceSuggest`, T12 token pin now
  `Confirmed`, fixture advisories 4 -> 2.
- `tests/gameplay/test_bar_state_machine.py` — 33 tests (partial-status
  assertions updated, `fam_rule_gauge_full` vector, T12/T13 predicate/Idle-skip
  tests).
- Frozen p05 hash/evidence pins refreshed: `tools/gameplay/verify_p15_agent48_q8.py`,
  `tools/gameplay/audit_rule_hooks_p15.py` (wording),
  `analysis/gameplay/p15_agent2_live_verify_evidence.json` (p05 input sha),
  `analysis/gameplay/p15_agent34_ending_closure.json` (input sha/size,
  `self_digest` `sha256:c6e7f3cfff78f6ed6dabcd071f61c198eefcba55511dd0ebf471a34e52d5d60e`,
  unchanged 128,488 bytes, new file sha256
  `b16a3d9a1624a61ca8db97258b9405549dbd46daa3072002041ecd87d3093446`),
  `analysis/rev/p15_agent52_startsearchmode_q3.json`
  (`p05_verification.recovered_artifact.sha256`) and
  `tests/rev/test_p15_agent52.py` (`EXPECTED_EVIDENCE_SHA256`
  `79cdacb1dabb48645465d26cee6477bff99588f9a196589e67b69cc14cf7c134`).
- `tools/parity/goldens/p15/{manifest.json,p05_state_machine.jsonl}` and
  `tests/parity/test_p15_bar_vectors.py` — regenerated p05 golden (48 records,
  21,280 bytes, sha256
  `0f45e0141aa5141238353f6981f847d04b2acf5c5820cda55c0b31aac909d72e`);
  updated bytes/sha pin.
- Docs: `docs/gameplay/bar_state_machine_recovered.md`,
  `session_controller.md`, `state_machine.md`, `bar_rules_refactor.md`,
  `bar_parity_p15.md`, `p15_agent34_ending_closure.md` — updated p05 sha/size,
  40/0/1/1 status, T12/T13 recovered mechanics, removed seams, Cheer gauge
  retention, scenario golden and verification outputs.

## Verification

All commands run from `C:\dgps4-a23\repo` unless noted; `PYTHONIOENCODING=utf-8`.

- `cmake --build build-p15 -j 8` (Ninja, g++ 14.2.0, `-DDG_CXX_STANDARD=20`,
  `-DCMAKE_BUILD_TYPE=Release`; build dir outside repo at
  `C:\dgps4-a23\build-p15`): 465 targets built OK.
- `ctest --test-dir build-p15 -j 8 --output-on-failure`:
  **100% tests passed, 0 tests failed out of 143**; session target
  `dg_gameplay_session_tests` 28/28 (scenario golden 578 entries / 32 ticks /
  hash `77c022867095ddd8`, seed 12345 `9a91d1a37523e7cc`, T12=1, T13=4).
- `..\build-p15\bin\dg_gameplay_session_trace.exe full_round`:
  34,676 bytes, sha256
  `1bfd17b13072fdacb66e6ad7ca80b87f4ec051503fa7be13407a9969f2f877d9`,
  last line `578|32|transition|GameOver|to=LV_Sandbox_MainGame G10 options=<empty>`.
- `python tools/gameplay/bar_state_machine/validate_bar_state_machine.py`:
  `checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774` + `PASS`.
  With `--exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
  `external[exe]: checked=30 ok=30 failures=0` + `PASS`.
- `python tools/gameplay/p15_agent56_acceptance_gate.py`:
  `SUMMARY checks=14 passed=14 failed=0 p05_failed=0 p04_failed=0 failure_messages=0 advisories=2 RESULT=PASS`
  (advisories: `retry_open_level_options`, `retry_text_override_key`);
  p05 sha `4af0f78ee174...`, SessionPolicies 3, RuleHooks 9/6/16.
- `python tools/gameplay/p15_bar_parity.py check`:
  `PASS drift=ok manifest=ok gate=PASS entries=2 passed=2 compared=520 mismatches=0`.
- `python tools/gameplay/p15_agent34_ending_closure.py --check`:
  `check OK self_digest=sha256:c6e7f3cfff78f6ed6dabcd071f61c198eefcba55511dd0ebf471a34e52d5d60e states=22 next_links=10 imports=54 ending_scripts=11`.
- `python tools/gameplay/p15_agent36_t12_ending_probe.py --check`:
  `SUMMARY checks=37 passed=37 failed=0 exe=live kismet=skipped RESULT=PASS`.
- `python tools/gameplay/verify_p15_agent48_q6.py`: PASS (p05 sha
  `4af0f78e...`, layout 83 widgets, q8 24 scripts/58 commands).
  `python tools/gameplay/verify_p15_agent48_q8.py`: PASS (318/0 anchors=12,
  p05 sha `4af0f78e...`). `python tools/gameplay/audit_rule_hooks_p15.py`:
  exit 0, failures=0 warnings=4.
- Python suites: `python -m unittest discover -s tests/gameplay -p "test_*.py"`
  **222 tests OK (skipped=1)**; `tests/parity` **61 tests OK (skipped=1)**;
  `tests/rev` **11 tests OK**.
- `git diff --check`: clean.

## Handoff / Next steps

- Residual advisory seams accepted by the gate are now only G10
  `retry_open_level_options` (disassemble `GetRetryOpenLevelOptions()`) and
  U16 `retry_text_override_key` (resolve `ResolveRetryButtonText` override).
- `ForceSuggest` has no static native writer in the 3672-package scan; if a
  later runtime trace or Blueprint decode finds a writer, mirror it in the
  host/r14 script bridge instead of adding a policy seam back.
- PS4 console execution remains PENDING (host-side verification only). No
  original game files, secrets, or iOS-port material were used or committed;
  other agents' historical reports were not modified.
