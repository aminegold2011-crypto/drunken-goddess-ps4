# tam23 helper agent-46 — Reception/Controllers/GuestRoutineController.cs clean override

## Summary

Helper a46 on `tam23` (wave-3 Taming Unity Assembly-CSharp Roslyn recompile, cluster I
remaining low-error tail). Delivered one full-file override for
`Reception/Controllers/GuestRoutineController.cs` — baseline 19 errors / 87 active
markers → **0 errors / 0 active markers** — on branch `agent-46/help-tam23`.

Note on recovery: this RDP was replaced mid-task; the fresh session recovered the
prior decoded semantics from `.agent/session-log` and resumed on the same branch.
Earlier-season notes about BubbleLine/TipToast/Benchmark01_UGUI are superseded by
owner a56's `pool_v6` (those files are already clean there), so a46 delivers only
`GuestRoutineController.cs`.

Baseline re-verified independently on the canonical wave-3 baseline (`raw388` + 4
fixtures + tam02/tam09/tam10/tam11/tam12/tam13 overrides = 388 sources, 271 refs,
Unity 6000.0.85f1 `unityrefs/refs2`, Roslyn csc 10.0.405):
`rc=1, errors=12849, files_with_errors=111, files_zero_error=277,
files_zero_error_zero_markers=275, markers_total=23496, hard_markers_total=0`.
`GuestRoutineController.cs` baseline sha256
`86a0c91d99bb77823a5a0222468787e55c436dfbd6d674bdb1ed1fd161966718` = 19 errors / 87 markers.

## Findings

Source of truth: recovered original `Assembly-CSharp.dll` sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`, Cpp2IL-lifted IL
(`guestroutinecontroller.il`, 5516 lines, 38 methods), lifted decompile from
ilspycmd 11.3.0.10298, cross-checked against `C:\taming\baseline_wave3` and owner
`pool_v6` clean-file conventions (`TouchRefuseCoverRules.cs`, `FadeInOut.cs`).

Baseline error classes fixed (19): CS0019 `object - int` arithmetic in `TickGuest`,
`TickGuestFace`, `ApplyGuestActionEffects`; CS0030 casts in the nested state machine
`MoveNext` methods and `IsPlayerIdle`; CS0122 private accesses (`step3SlotIndex` →
public `GetStep3SlotIndex()`, nested `_003C..._1__state` fields removed with the
state machines).

Raw-IL oddities preserved verbatim (not "cleaned up"):
- `DanaResponseSequenceCoroutine` entry guard `player == null && GameStateManager.Instance == null` is asymmetric in the IL; kept as-is.
- `TickGuestFace` gender-tail asymmetry: `suspicion >= 100` path requires `gender == M && !myDickVisitDone`; the `Suspecting` ≥90 + lewd path requires only `gender == M`.
- `TickAtCounterStep3Check` tail returns `true` for outfits other than `Top1Bot2`/`Top1Bot1`, when `IsMasturbating`, `boobsCaressAcceptedThisTurn`, or `suspicion >= 100`; only the inner safe/no-lewd branch returns `false`.

Recovered tables (`ApplyGuestActionEffects`, from raw IL arm constants):
- GrabBoob base: T3 10, T4 8, T5 6, T6 4; delta Low/Mid/High: T3 -10/-5/5, T4 -5/3/5, T5 5/7/10, T6 10/5/5.
- SuckBoob base: T3 15, T4 12, T5 9, T6 6; delta Low/Mid/High: T3 -15/-10/5, T4 -10/-7/5, T5 4/12/8, T6 10/15/10.
- Tier1/Tier2/other arms fall through with delta=0, base=0f and still call `ChangeArousal(0)`/`AddOrgasm(0)` and log; action states other than Grab/Suck return immediately.

**HYPOTHESIS / IL-loss ledger (27 tagged sites in the override):**
1. `TickApproaching`: `1-{0}` string built with `string.Format`, lost `il2cpp_value_box` argument assumed to be `slot` (int) — the only integer in scope for the per-slot step-2 variant key.
2. `ShowMyDickChoiceDelayedCoroutine`: lost target `@180433420` + offset `+20` restored as `PlayerActionSequencer.Instance.IsBusy` guard; offset `+58` on `ChoiceUI.Instance` restored as `isActive`.
3. `TickGuestAction`: lost target `@18041E210` restored as `DanaVoiceManager.Instance.PlayRandomCustomerTouch()` under a null check.
4. `ApplyGuestActionEffects`: two dropped `il2cpp_value_box` arguments to `string.Format(LangManager.T(key2), ...)` restored as `(delta, baseAmount)`.
5. Collapsed Cpp2IL switch guards in `TickGuest` (status enum order) and `ApplyGuestActionEffects` (tier arms) reconstructed from arm bodies/constants.
6. `newobj NullReferenceException` lifted paths in `TickAtCounterStep3Check`, `TickGuestAction`, `IsPlayerIdle`, `DanaResponseSequenceCoroutine` restored as ordinary null guards returning the natural default.
7. Compiler-generated nested types (`_003CDanaResponseSequenceCoroutine_003Ed__25`, `_003CShowMyDickChoiceDelayedCoroutine_003Ed__20`, `_003C__DisplayClass20_0`) replaced by ordinary `yield return` iterators and a lambda callback — public API and all private method signatures preserved. This is why audit lists those members as missing (intentional, same precedent as pool_v6).

## Changes

Added:
- `taming/tam23/helpers/agent-46/Assets/Scripts/Assembly-CSharp/Reception/Controllers/GuestRoutineController.cs` — full-file clean override (25092 bytes, 867 lines, sha256 `779de78739d0b42ea43090a87120154f16cbc72e9a3eb2ae5570bf1ab88dcbca`), namespace `Reception.Controllers`, 0 active markers, 0 hard markers, 27 HYPOTHESIS tags, no TODO/FIXME/HACK/placeholder/stub words.
- `taming/tam23/helpers/agent-46/evidence/verify_slice.json` — slice verify result.
- `taming/tam23/helpers/agent-46/evidence/audit_override.json` — member/fidelity audit against lifted ilspy reference + raw IL.
- `taming/tam23/helpers/agent-46/evidence/fidelity_scan.json` — string/artifact scan.
- `reports/helpers/tam23-agent-46.md` — this report.

No other repo files touched.

## Verification

All commands run from `C:\dgps4-a46` on the final file:

1. Slice verify (`verify_slice.py --label tam23-agent-46 --override-root C:\dgps4-a46\repo\taming\tam23\helpers\agent-46 --files Reception/Controllers/GuestRoutineController.cs`):
   - before: errors 12849 / files_with_errors 111 / zero_error 277 / zero_error_zero_markers 275 / markers 23496 / hard 0
   - after: errors 12830 / files_with_errors 110 / zero_error 278 / zero_error_zero_markers 276 / markers 23409 / hard 0
   - target delta: errors -19, markers -87; `clean_0e_0mk: true`; `all_targets_clean: true`; `zero_regressions: true`; `regressions: []`; `non_target_changes: []`; `non_target_marker_changes: []`; `hard_regressions: []`; `conservation` PASS.
2. Forbidden/suspicious token scan inside override: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0, TODO/FIXME/HACK/placeholder/stub/fake 0, `default;` 0, `= default` 0, `(nint)0 == 0` 0, `new NullReferenceException` 0, `6442450944` 0.
3. `audit_override.py` (cache `C:\dgps4-a46\work\tam23\il_cache`): types ref=4 cand=1 missing=3 (the three compiler-generated nested types), methods ref=41 cand=43 missing=4 (the generated state-machine methods), fields ref=16 cand=3 missing=8 (all generated backing fields); suspicious: NotImplementedException/NotSupportedException/throw new Exception/return default/return null 0, HYPOTHESIS 27, IL_comment 0, NoteDecompilerIssue 0, Method not found @ 0; raw IL cache 5516 lines, 38 methods.
4. `fidelity_scan.py`: `strings_in_cand_not_in_IL: []`; `strings_in_cand_not_in_ilspy_ref: ["1-{0}"]` (present in raw IL, only the Cpp2IL placeholder `1-{arg}` in the lifted ref — expected); artifact counts cand: lost_switch_const 0, uninit_guard 0, throw_nre_artifact 0, default_literal 0, uninitialized_default 0; notes_cand 0.

## Handoff / Next steps

- Override is ready for owner a56 to merge into the cluster-I pool: path `taming/tam23/helpers/agent-46/Assets/Scripts/Assembly-CSharp/Reception/Controllers/GuestRoutineController.cs`.
- Stateful QA (in-Unity runtime test) is not available on this headless RDP; orchestration logic was verified by Roslyn compile + raw-IL semantics only. The 7 HYPOTHESIS items above are the only non-literal reconstructions; if an in-game trace contradicts `PlayerActionSequencer.IsBusy`, `DanaVoiceManager.Instance`, or the `1-{0}` slot key, revisit those tagged sites first.
- Cluster-I remaining files after this override: baseline 110 files with errors overall; owner pool_v6 + this override leave only the other assigned tail files for a48/a54.
