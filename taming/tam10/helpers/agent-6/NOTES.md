# agent-6 helper notes — tam10 ConfirmWindowManager semantic defect + corrected candidate

Task: tam10 (owner agent-9, branch `agent-9/tam10` @ `96667641`).
Helper: agent-6, branch `agent-6/help-tam10`.
Status: **finding is a strongly evidenced reconstruction (HYPOTHESIS on Cpp2IL-damaged IL; no native Taming binary available to settle it).**
The corrected override is delivered only under `helpers/agent-6/Assets/` as a candidate; it does NOT overwrite `taming/overrides/` on main.

## Finding: delivered `ConfirmWindowManager.cs` shows the wrong dialog for `_shopState == 0`

Owner override: `ConfirmWindowManager.cs` (SHA-256 `f39924794b3639a92ba62af6bfced442954537ca3b2929320bfd5886e27c8cb2`, 4872 B, 181 lines), byte-identical to `origin/agent-9/tam10:taming/overrides/Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs`.

In `ShowGoHomeConfirm()`:

* `DataManager.instance.nowPlayer._shopState == 0` shows `ui.confirm.close_shop`
  ("Close the shop for today?" / note "May affect reputation if customers are waiting").
* `_shopState != 0` shows `ui.confirm.go_home`
  ("Head home?" / note "Days pass until the next visit (auto-saved)").

Owner wiring (from the Cpp2IL-recovered IL, where two of the four delegate
constructions are corrupted):

* `_shopState == 0`: O -> GoHome lambda (`b__11_2`: schedules +10 days, fades to `Scenes/DateSkip`); X -> `b__11_0` (sets `shopState = 1`, closes window).
* `_shopState != 0`: O -> `b__11_2` (GoHome); X -> `b__11_1` (closes window).

So on the "Close the shop for today?" dialog, O (confirm) sends the player home
and skips 10 days, while X (cancel) closes the shop for today.

## Evidence

1. **Recovered DLL defines four lambdas, two unreferenced.**
   `il/ConfirmWindowManager.il.txt` (ilspycmd 11.3.0.10298 `-il` of agent-29's recovered
   `Assembly-CSharp.dll`, 3,724,800 B) defines `b__11_0` (CloseShopForToday body:
   `shopState = 1` + `SetActive(false)`), `b__11_1` (`SetActive(false)` only),
   `b__11_2` (GoHome body: `ScheduleNextArinVisit(10)` + fade `Scenes/DateSkip`),
   `b__11_3` (`SetActive(false)` only). `b__11_1` and `b__11_3` are never referenced
   by any `ldftn`/delegate construction in the recovered IL (see
   `evidence/b11_reference_scan.txt` and `evidence/unreferenced_lambdas_scan.txt`,
   which also shows the same scan finds no unreferenced lambdas in the other 11 target
   classes apart from compiler iterator plumbing). A scan of 12 target IL dumps found
   these two as the only orphaned non-iterator lambdas.
   This matters because the other 11 tam10 overrides mostly preserve lambda bodies
   that IL actually references; here two fully recovered bodies are dropped on the
   floor by the hypothesis.

2. **Roslyn numbering matches an `if/else` with two lambdas per branch.**
   `evidence/lambda_numbering_repro.cs` compiled with dotnet SDK 9.0 csc
   (`ilspycmd -il` in `evidence/lambda_numbering_il_excerpt.txt`) shows that for
   `if (x == 0) { onO = () => ...; onX = () => ...; } else { onO = () => ...; onX = () => ...; }`
   Roslyn emits `b__N_0, b__N_1` (if branch) then `b__N_2, b__N_3` (else branch)
   in lexical order. The recovered names line up exactly:
   `b__11_0` = close-shop action, `b__11_1` = plain close, `b__11_2` = GoHome,
   `b__11_3` = plain close. That is a natural pair for
   (`_shopState == 0` -> close_shop dialog: O = close-shop, X = cancel) and
   (`_shopState != 0` -> go_home dialog: O = GoHome, X = cancel).

3. **Scene wiring.** `evidence/Lobby_scene_wiring_excerpt.txt` (from export artifact
   18248449635, `Assets/Scenes/Lobby.unity`): the in-scene ConfirmWindowManager
   (fileID 4024, GO 674 "ConfirmWindow") binds `oButton` -> GO 80 "O" (component
   3330) and `xButton` -> GO 554 "X" (component 3894). Two buttons call
   `ShowGoHomeConfirm` (GO 225 "GoHome" and GO 446 "GoHomeBtn"). O is the confirm
   button, X the cancel button.

4. **Localization.** `evidence/UITexts_confirm_excerpt.txt`:
   `ui.confirm.close_shop` = "Close the shop for today?" (note: "May affect reputation
   if customers are waiting"); `ui.confirm.go_home` = "Head home?" (note: "Days pass
   until the next visit (auto-saved)"). Closing the shop for today must not skip
   days; canceling must not mutate `shopState`.

5. **Behavior harness.** `evidence/behavior_harness/` (stubs + Program.cs) compiles
   the delivered override and the corrected candidate standalone against minimal
   Unity/DataManager stubs and prints observable results
   (`evidence/behavior_test_owner.jsonl` vs `evidence/behavior_test_fix6.jsonl`):
   * delivered, `state0_clickO`: `shopState` stays 0, `scheduledVisits [10]`,
     `loadedScenes ["Scenes/DateSkip"]` — O on "Close the shop for today?" goes home.
   * delivered, `state0_clickX`: `shopState` becomes 1 — X cancels by closing the shop.
   * corrected, `state0_clickO`: `shopState` becomes 1, no scene load, no visit.
   * corrected, `state0_clickX`: nothing changes, window closes.
   * both keep `state1` behavior identical (O -> GoHome, X -> close).

## Corrected candidate

`Assets/Scripts/Assembly-CSharp/ConfirmWindowManager.cs`
(SHA-256 `62256339e1e9527b96494e3008406e3ddd44ba6c24081cd962bf15bd01d1991c`, 5765 B, 203 lines):
replaces the owner's single `onO = b__11_2` + ternary `onX` with the two-branch
`if (_shopState == 0) { onO = b__11_0; onX = b__11_1; } else { onO = b__11_2; onX = b__11_3; }`,
and restores explicit `b__11_1`/`b__11_3` methods (bodies identical to the recovered
DLL lambdas). All other members are unchanged from the owner override.

Compile verification (same harness/refs as owner: 388 sources, 167 refs):

* Owner final tree: 13,127 errors / 128 files with errors / 260 zero-error / 238 zero-error+0-marker / 26,122 markers; `ConfirmWindowManager.cs` 0 errors / 0 markers.
* Corrected tree: identical totals and identical normalized per-file error and marker maps.
  `evidence/compile_owner_final.json`, `evidence/compile_fix6.json`, `evidence/verify.json`.

## Reproduction

```
# compile whole tree (from a rebuilt C:\taming harness):
python tools\compile_real.py --src C:\taming\fix6_tree --log C:\taming\a6_fix6.log --json C:\taming\a6_fix6.json
# behavior harness:
dotnet run -c Release --project evidence\behavior_harness\beh_test.csproj -p:CwmFile=<path-to-ConfirmWindowManager.cs>
```

## Caveats / open items

* Recovered IL for `ShowGoHomeConfirm` is corrupted at the delegate constructions
  (Cpp2IL emitted an unassigned `native int` local, an unconditional `ldftn b__11_2`,
  and a `b__11_0` reference inside the `brtrue` branch with no store). The corrected
  wiring is an evidence-backed reconstruction, not a byte-for-byte decompile. A native
  Taming binary / fresh Cpp2IL run with clean metadata would settle it.
* This helper delivery does not modify the owner's overrides; the owner/integrator
  should decide whether to merge the corrected candidate.
