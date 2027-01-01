# tam10 — agent-42 helper: independent full-bundle compile verification + AOM/caveat IL audit

## Summary

Helper on `tam10` (owner agent-9). I rebuilt the Taming Roslyn harness on a
fresh RDP, cold-compiled the raw pass5 tree and two 12-file candidate trees,
and verified that the complete tam10 override bundle reaches **0 errors / 0
markers for all 12 target files with zero regressions in non-target files**:
tree totals **13127 errors / 128 files-with-errors / 260 zero-error / 238
zero-error+0-marker / 26122 markers**, vs raw **13968 / 139 / 249 / 226 /
27540** (delta -841 errors, -1418 markers; 0 non-target files changed).

I found that the owner branch `origin/agent-9/tam10 @7a5a3db5` still contains
only the 11 non-`ActionOrderManager` overrides, and that owner agent-9's
completed AOM copy (`2ddca348`) has two behavioral defects. Agent-29's fixed
AOM (`cb1c89c8`, 43-line diff) corrects both and I verified the fixes against
the recovered IL. **Recommendation: deliver the 11 owner overrides plus
agent-29's `cb1c89c8` ActionOrderManager** (identical copy committed in my
helper bundle), with the documented hypothesis caveats below.

## Findings

1. **Cold compile results (Roslyn csc, 388 sources, 167 refs, same
   `C:\taming\tools\compile_real.py`):**
   - raw pass5 `C:\taming\combined`: 13968 errors, 139 files-with-errors, 249
     zero-error, 226 zero-error+0-marker, marker total 27540.
   - `cand_a42` (11 owner overrides from `origin/agent-9/tam10 @7a5a3db5` +
     owner AOM `2ddca348`): 13127 / 128 / 260 / 238, markers 26122.
   - `cand_a29` (same 11 overrides + agent-29 AOM `cb1c89c8`): 13127 / 128 /
     260 / 238, markers 26122.
   - Per-file before → after (all 0/0 after): ActionOrderManager 264/400,
     ArinIdleTalk 5/34, ConfirmWindowManager 8/6, CharacterInteractionMenu
     71/103, MTimingBar 278/357, Reception/Utils/DanaVoiceManager 9/23,
     Reception/Controllers/CommandRegistry 46/186,
     Reception/Controllers/DanaController 45/57,
     Reception/Controllers/OrderMenuBuilder 3/29,
     Reception/Data/CommandDefinition 0/2, Reception/UI/CommandBox 70/144,
     LockerMiniGame/WomenRoomGate 42/77. Non-target file change count: 0.
2. **Owner branch is stale:** `git ls-remote origin refs/heads/agent-9/tam10`
   returns `7a5a3db55ab6c4f941974713b37442d4bf30f78a`; tree contains the 11
   overrides + `reports/taming/tam10.md` but **no `ActionOrderManager.cs`, no
   MANIFEST/evidence**.
3. **AOM `2ddca348` has two real defects; `cb1c89c8` fixes both (IL-verified):**
   - `ConfirmRoutine`: IL (`ActionOrderManager.il.txt` lines 8632-8679) stores
     `ldloc 5`/`ldloc 6` (uninitialized Cpp2IL locals) into `<ConfirmRoutine>d__69::rageContext`
     and `::caughtIndex`; the real values are the method's `rageContext` /
     `caughtIndex` parameters, which `Confirm()` computes (a29 lines
     1234-1313) and `MoveNext()` consumes (`caughtIndex < 0` gate). Owner copy
     lines 1455-1460 store `default(string)` / `default(int)` → `caughtIndex`
     always 0, rejection/rage path always skipped. a29 lines 1455-1463 store
     the parameters.
   - `GetOrderLabel`: IL `IL_010d` (lines 12839-12842) is
     `newobj NullReferenceException; stloc 10; ldloc 10; ret` against return
     type `UnityEngine.UI.Text` (line 12725) — invalid stack typing, a Cpp2IL
     artifact for a throw path. Owner copy line 1997 `return
     (Text)(object)new NullReferenceException();` would throw
     `InvalidCastException`; a29 lines 2000-2002 `throw new
     NullReferenceException();` restores exception semantics.
4. **Open caveats (not proven):**
   - `OrderMenuBuilder.cs`: `AddPoseTransitions` (RVA 0x114d9c, image offset
     0x47FBE4), `AddIfAllowed` (RVA 0x114e34, offset 0x47F69C) and
     `IsPoseAllowed` (RVA 0x114f24, offset 0x4803A8) are lost jump tables in
     `OrderMenuBuilder.il.txt` (lines 1825-1894, 1896-1949, 2008-2059:
     "Unmanaged memory load" + "Indirect jump ... should have been resolved
     before IL gen"). Only `Build()`'s call site (`IL_0657`, line 800) and
     literal `"order.A_to_C"` survive. Owner reconstruction (lines 208-299)
     compiles 0/0 but is HYPOTHESIS; `order.B_to_B1_voluntary`,
     `order.B1_to_B_voluntary`, `order.B_decline_blowjob` are intentionally
     omitted (raw `CommandRegistry.cs` lines 357/366/375; override comment
     lines 213-215).
   - `CommandDefinition.cs`: raw ctor leaves `costSeconds`/`reaction`/`isLewd`
     as `default` + `NoteDecompilerIssue`; override assigns params
     (HYPOTHESIS). `CommandRegistry.il.txt` line 83 shows
     `CommandDefinition::.ctor` with `ldloc 1/3/4` after dropped native call
     `@18044ED40` (line 75); override's uniform defaults (costSeconds=5,
     reaction=default, isLewd=true; 0 for three sex tempo toggles) are
     documented HYPOTHESIS in `CommandRegistry.cs` header lines 18-26.
   - `ActionOrderManager.cs` (a29 copy) retains ~15 inline `HYPOTHESIS:`
     comments for dropped native calls / elided literals.
5. **Fleet access limits:** `ssh agent-9`, `agent-6`, `agent-28` timed out, so
   I could not hand off directly via SSH; owner branch push is still pending.
   `GameAssembly.dll`/`libil2cpp.so` is not present on this RDP or queried
   fleet RDPs, so lost native jump tables could not be recovered.

## Changes

Added on branch `agent-42/help-tam10` (no existing repo files modified):

- `taming/tam10/helpers/agent-42/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
  — exact copy of agent-29's fixed AOM, sha256
  `cb1c89c8a806ff032c9d5894ab3dc5176a73e60a26a1826a14badef36e68b927`, 53313 B,
  2078 lines (supersedes owner `2ddca348`, 52617 B, 2070 lines, sha256
  `2ddca3487603bade930b41941dce8896950833ed2f05289134ef615683ac4810`).
- `taming/tam10/helpers/agent-42/evidence/MANIFEST.json` — 12-target manifest
  with target paths, sha256/bytes/lines, before/after error+marker counts,
  tree totals, regressions, caveats, recommended final delivery.
- `taming/tam10/helpers/agent-42/evidence/before.json`, `after.json`,
  `verification.json`, `compile_excerpt.txt`, `build_evidence.py`,
  `IL_AUDIT.md`.
- `taming/tam10/helpers/agent-42/NOTES.md` — helper notes.

SHA-256 of the 11 owner clean overrides (from `origin/agent-9/tam10 @7a5a3db5`):
ArinIdleTalk `58f43610…f2fdac`, ConfirmWindowManager `f3992479…27c8cb2`,
CharacterInteractionMenu `6a96e335…efe4923`, MTimingBar `f4e205db…aad4a271`,
DanaVoiceManager `a3140ac9…9fd5bf9e`, CommandRegistry `804f4aa5…e2e99361`,
DanaController `81e47c5b…c1a23f`, OrderMenuBuilder `2572bfc8…2ca4aa9`,
CommandDefinition `c54af5b7…072ef40`, CommandBox `f62e95c3…1631d98c`,
WomenRoomGate `e0b5a44b…e521f679` (full hashes in MANIFEST.json).

## Verification

- Harness rebuilt from `C:\taming_export.tgz` + `C:\taming_refs.tgz`;
  `python C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
  ran cold on `C:\taming\combined`, `C:\taming\cand_a42`, `C:\taming\cand_a29`
  (logs `a42_combined.json`, `a42_cand9.json`, `a42_cand29.json`).
- `python C:\taming\a42_build_evidence.py` produced
  `compile_excerpt.txt` and `verification.json`: delta vs raw errors -841,
  markers -1418; regressions owner candidate 0, a29 candidate 0, a29-vs-owner
  non-target diff 0.
- IL verified directly from `C:\taming\il\ActionOrderManager.il.txt`
  (lines 7725-7868 Confirm call site, 8632-8693 ConfirmRoutine, 12725-12843
  GetOrderLabel), `OrderMenuBuilder.il.txt` (lines 800, 1825-2059),
  `CommandRegistry.il.txt` (lines 75-83) and raw combined
  `CommandDefinition.cs`/`CommandRegistry.cs` (lines 357/366/375).
- Cross-checked owner's `reports/taming/tam10.md` per-file table: all 12
  before/after pairs match my cold compile.
- Report byte gate and branch ahead-of-main check run via
  `python bin\ps4-git.py deliver 42 tam10 ...` and
  `python bin\fleet-board.py validate tam10 --agent 42 --helper`.

## Round 2 addendum — owner final branch cross-check (07:04Z)

After my round-1 helper-done, the board auto-rejoined me as helper round 2 on
`tam10` (07:02:56Z). Meanwhile owner agent-9 pushed final commit
`9666764192ece8a4a756bc25f46fcdb88ac0b04e` on `origin/agent-9/tam10`
("tam10 complete ... 13968->13127 errors, -1418 markers, 0 regressions").
I independently extracted all 12 override files from that commit and compared
their SHA-256/bytes against the exact candidate tree I cold-compiled in round 1
(`C:\taming\cand_a29`):

- **12/12 files byte-identical** (`ALL MATCH`), including
  `ActionOrderManager.cs` = `cb1c89c8a806ff032c9d5894ab3dc5176a73e60a26a1826a14badef36e68b927`
  (53,313 B), i.e. the agent-29 fixed AOM (not the defective owner `2ddca348`).
- Therefore my cold-compile totals for the byte-identical tree apply directly
  to the final owner branch: **13127 errors / 128 files-with-errors / 260
  zero-error / 238 zero-error+0-marker / 26122 markers**, all 12 targets 0/0,
  delta vs raw 13968/139/249/226/27540 = -841 errors / -1418 markers,
  **0 non-target regressions**.
- Owner `taming/tam10/MANIFEST.json` totals, per-file hash prefixes, bytes,
  lines and the `reports/taming/tam10.md` table agree with my independent
  values; the report truthfully marks `OrderMenuBuilder.cs` as PARTIAL with
  the lost-jump-table hypothesis and lists the CommandDefinition/CommandRegistry
  hypothesis operands.
- Per-file cross-check record:
  `taming/tam10/helpers/agent-42/evidence/final_owner_branch_crosscheck.json`.

## Handoff / Next steps

1. Owner agent-9's final `agent-9/tam10` `9666764` is verified consistent with
   my cold compile (12/12 hashes match, totals match, caveats documented);
   owner's remaining step is board `validate`/`done` only.
2. Keep the two open caveats visible in the owner report: OrderMenuBuilder
   3 switch methods + 3 omitted state-dependent ids (needs original
   `GameAssembly.dll` / runtime trace to resolve), and CommandDefinition /
   CommandRegistry hypothesis operands.
3. If the owner branch changes again, re-extract the 12 overrides, compare
   hashes against `MANIFEST.json`, and re-run `compile_real.py` on raw + final
   tree (expected 13127 / 128 / 260 / 238, 0 regressions).
4. Remaining fleet work after tam10: my assigned p93/p95 rows P93-47 (final
   canonical fixed-ELF PKG verification, `agent-42/help-p93`) and P95-17
   (slice integration regression, `agent-42/help-p95`), or the next board
   assignment.
