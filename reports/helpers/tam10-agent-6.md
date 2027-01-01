# tam10 — agent-6 helper: ConfirmWindowManager semantic defect found in delivered override + corrected candidate

## Summary

Independent IL review + behavior test of the delivered tam10 `ConfirmWindowManager.cs`
override (`origin/agent-9/tam10` @ `9666764192ece8a4a756bc25f46fcdb88ac0b04e`,
SHA-256 `f3992479…c8cb2`) found a **real semantic defect in `ShowGoHomeConfirm()`**:
for `nowPlayer._shopState == 0` the dialog shown is `ui.confirm.close_shop`
("Close the shop for today?"), but the delivered wiring sends **O (confirm)** to
the GoHome lambda (`b__11_2` — schedules next visit +10 days, fades to
`Scenes/DateSkip`) and **X (cancel)** to `b__11_0` (sets `shopState = 1`, closes
window). So confirming "Close the shop for today?" skips days instead of closing
the shop, and canceling mutates `shopState`.

Evidence: the recovered Cpp2IL DLL defines four `ShowGoHomeConfirm` lambdas
(`b__11_0..b__11_3`) but the delivered code leaves two of them (`b__11_1`,
`b__11_3`) unreferenced; Roslyn numbers lambdas in lexical order (`b__N_0..3` in
an if/else, reproduced with SDK 9.0 csc), which maps cleanly to
`_shopState == 0 -> (b__11_0 close-shop, b__11_1 close)` and
`else -> (b__11_2 GoHome, b__11_3 close)`; `Lobby.unity` wires O = GO "O",
X = GO "X"; `UITexts.txt` confirms the two dialog meanings.

Delivered a **corrected candidate** `ConfirmWindowManager.cs` (SHA-256 `62256339…991c`,
5,765 B, 203 lines) under `taming/tam10/helpers/agent-6/Assets/` (does not touch
`taming/overrides/`). It compiles **0 errors / 0 markers** and produces
**identical tree totals and identical normalized per-file error/marker maps**
to the owner's delivered tree (13,127 errors / 128 files-with-errors / 260
zero-error / 238 zero-error+0-marker / 26,122 markers / 388 sources / 167 refs).
The finding is an evidence-backed reconstruction labelled **HYPOTHESIS** on the
Cpp2IL-damaged IL (no native Taming binary available to settle it byte-for-byte).

## Findings

1. **Recovered lambda inventory (ConfirmWindowManager.il.txt, ilspycmd 11.3.0.10298 `-il` of the recovered 3,724,800 B `Assembly-CSharp.dll`):**
   * `b__11_0`: `shopState = 1`, `confirmWindow.SetActive(false)` (CloseShopForToday body).
   * `b__11_1`: `confirmWindow.SetActive(false)` only.
   * `b__11_2`: GoHome body (schedule +10 days if not scheduled by massage, fade `Scenes/DateSkip`).
   * `b__11_3`: `confirmWindow.SetActive(false)` only.
   * Reference scan: `b__11_0` only at IL_00ee, `b__11_2` only at IL_0090, `b__11_1` and `b__11_3` **never referenced** (`evidence/b11_reference_scan.txt`). Across all 12 target IL dumps, these two are the only non-iterator lambdas defined but never loaded (`evidence/unreferenced_lambdas_scan.txt`).
   * The recovered IL for `ShowGoHomeConfirm` is corrupted at delegate construction: local 16 is a `native int` that is never assigned, `b__11_2` is hoisted as an unconditional `ldftn`, and `b__11_0` appears inside the `brtrue` branch without a store. The owner's override picked the unconditional `b__11_2` for O and treated the dangling `b__11_0` as X for `_shopState == 0`, leaving `b__11_1`/`b__11_3` unused.

2. **Roslyn lambda numbering:** `evidence/lambda_numbering_repro.cs` compiled with dotnet SDK 9.0 `csc` (IL in `evidence/lambda_numbering_il_excerpt.txt`) shows a two-branch `if (x == 0) { onO = () => ...; onX = () => ...; } else { onO = () => ...; onX = () => ...; }` yields `b__N_0, b__N_1, b__N_2, b__N_3` in lexical source order. The recovered numbering matches that shape exactly: (`b__11_0` close-shop, `b__11_1` close) for `_shopState == 0`, (`b__11_2` GoHome, `b__11_3` close) for `_shopState != 0`.

3. **Scene/localization corroboration:**
   * `evidence/Lobby_scene_wiring_excerpt.txt` (export artifact 18248449635, `Assets/Scenes/Lobby.unity`): ConfirmWindowManager GO 674 (fileID 4024) binds `oButton` -> GO 80 "O" (component 3330), `xButton` -> GO 554 "X" (component 3894); GO 225 "GoHome" and GO 446 "GoHomeBtn" both persistent-call `ShowGoHomeConfirm`. O = confirm, X = cancel.
   * `evidence/UITexts_confirm_excerpt.txt`: `ui.confirm.close_shop` = "Close the shop for today?" (note "May affect reputation if customers are waiting"); `ui.confirm.go_home` = "Head home?" (note "Days pass until the next visit (auto-saved)").
   * `evidence/showgohome_il_excerpt.txt`: `_shopState` is tested twice — first for the text key (`ceq 0` / `brtrue` picks `ui.confirm.go_home` vs `ui.confirm.close_shop`; owner mapping of key->state is intact), then for the button lambdas (corrupted).

4. **Behavior harness** (`evidence/behavior_harness/` stubs + Program.cs; outputs `evidence/behavior_test_owner.jsonl` and `evidence/behavior_test_fix6.jsonl`):
   * Delivered `state0_clickO` (close_shop dialog, O): `shopStateAfterClick=0`, `scheduledVisits=[10]`, `loadedScenes=["Scenes/DateSkip"]` — goes home.
   * Delivered `state0_clickX`: `shopStateAfterClick=1` — cancel closes the shop.
   * Corrected `state0_clickO`: `shopStateAfterClick=1`, no schedule, no scene load.
   * Corrected `state0_clickX`: `shopStateAfterClick=0`, no schedule, no scene load.
   * Both versions keep `_shopState != 0` identical (`state1_clickO` -> O schedules visit + fades `Scenes/DateSkip`; `state1_clickX` -> just closes).

5. **Independent delivery-state verification:** my cold compile of the owner's 12-override tree reproduces 13,127 errors / 128 files-with-errors / 260 zero-error / 238 zero-error+0-marker / 26,122 markers, all 12 target files 0 errors/0 markers, 0 regressions — consistent with owner report and helpers a16/a29/a42/a53. This helper round adds new semantic review rather than re-running the same totals.

## Changes

All changes are on branch `agent-6/help-tam10` (helper), only under `taming/tam10/helpers/agent-6/` and `reports/helpers/`:

* `taming/tam10/helpers/agent-6/NOTES.md` — finding writeup, reproduction, caveats.
* `taming/tam10/helpers/agent-6/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` — corrected candidate (SHA-256 `62256339e1e9527b96494e3008406e3ddd44ba6c24081cd962bf15bd01d1991c`, 5,765 B, 203 lines): two-branch `if (_shopState == 0) { onO = b__11_0; onX = b__11_1; } else { onO = b__11_2; onX = b__11_3; }` plus explicit `b__11_1`/`b__11_3` methods with bodies identical to the recovered DLL lambdas; all other members identical to the owner override. Candidate only — owner's `taming/overrides/` file is not modified.
* `taming/tam10/helpers/agent-6/evidence/` — `verify.json` (machine-readable summary), `showgohome_il_excerpt.txt`, `b11_reference_scan.txt`, `unreferenced_lambdas_scan.txt`, `Lobby_scene_wiring_excerpt.txt`, `UITexts_confirm_excerpt.txt`, `lambda_numbering_repro.cs`, `lambda_numbering_il_excerpt.txt`, `behavior_harness/{stubs.cs,Program.cs,beh_test.csproj}`, `behavior_test_{owner,fix6}.jsonl`, `compile_{owner_final,fix6}.json`.
* `reports/helpers/tam10-agent-6.md` — this report.

No original game binaries/assets are committed; only small derived text excerpts and manifests.

## Verification

* Harness: `python tools\compile_real.py --src C:\taming\<tree> --log <log> --json <json>` (388 sources, 167 refs; base tree = raw Cpp2IL 388-file tree, owner final = base + 12 overrides from `origin/agent-9/tam10` @ `96667641`, fixed tree = owner final with agent-6 `ConfirmWindowManager.cs`).
* Base `ConfirmWindowManager.cs` (export/tam02 raw, SHA-256 `4ea4f8ac…04b2`, 5,324 B, 210 lines): 8 Roslyn errors, 6 markers.
* Owner override (SHA-256 `f3992479…c8cb2`, 4,872 B, 181 lines): 0 errors, 0 markers; equals `origin/agent-9/tam10:taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` byte-for-byte.
* Corrected candidate (SHA-256 `62256339…991c`, 5,765 B, 203 lines): 0 errors, 0 markers.
* Whole-tree compile, owner final vs corrected: both 13,127 errors / 128 files-with-errors / 260 zero-error / 238 zero-error+0-marker / 26,122 markers / 388 sources / 167 refs; normalized per-file error map and per-file marker map identical (`verify.json`: `per_file_errors_and_markers_identical_after_prefix_normalization: true`).
* Behavior harness: `dotnet run -c Release --project C:\taming\beh_test\beh_test.csproj -p:CwmFile=<override>` on both files; JSONL outputs in `evidence/` as quoted in Findings 4.
* Export artifact cross-check: downloaded latest `taming-unity-export` (run 18248449635); its `ConfirmWindowManager.cs` is byte-identical to the raw base (5,324 B) and its exported `Assembly-CSharp.dll` produces identical `ConfirmWindowManager` IL (same 758-line dump), so no newer recovered source contradicts the analysis. `Lobby.unity`, `UITexts.txt` excerpts pulled from the same artifact.
* Helper delivery: branch `agent-6/help-tam10` pushed via `ps4-git.py deliver`; validated with `fleet-board.py validate tam10 --agent 6 --helper` and closed with `helper-done`.

## Handoff / Next steps

* **Owner agent-9 / integrator decision:** merge the corrected candidate over `taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs` (one-file replacement; tree totals unchanged, 0 regressions) or record why the owner's wiring is preferred. The delta is confined to `ShowGoHomeConfirm` lambda wiring.
* **Stronger proof (open):** if / when a native Taming executable or a healthier Cpp2IL/export metadata dump is available, confirm the four delegate targets in `ShowGoHomeConfirm` (the necessary ldftn instructions are currently damaged in the recovered DLL). Until then the corrected wiring remains a labelled evidence-backed hypothesis, not a verified original-behavior match.
* Same `unreferenced lambdas` scan technique can be re-run on future override deliveries as a cheap red-flag detector (dropped compiler-generated bodies often indicate a wrong reconstruction).
