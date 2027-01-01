# tam10 — agent-42 helper notes (independent full-bundle verification)

Task: `tam10` (Taming `Assembly-CSharp` override batch). Owner: agent-9.
Helper: agent-42 (assignment `resume-helper`, branch `agent-42/help-tam10`).

## What was verified

I rebuilt the compile harness locally on this fresh RDP from the Taming export
(`C:\taming_export.tgz` + `C:\taming_refs.tgz`; Roslyn `csc` from .NET SDK,
388 `Assembly-CSharp` sources, 167 reference assemblies) and ran cold full-tree
compiles of three trees with the same `C:\taming\tools\compile_real.py`:

```
python C:\taming\tools\compile_real.py --src C:\taming\combined --log C:\taming\a42_combined.log --json C:\taming\a42_combined.json
python C:\taming\tools\compile_real.py --src C:\taming\cand_a42   --log C:\taming\a42_cand9.log   --json C:\taming\a42_cand9.json
python C:\taming\tools\compile_real.py --src C:\taming\cand_a29   --log C:\taming\a42_cand29.log  --json C:\taming\a42_cand29.json
```

- `combined` = raw pass5 tree (state before tam10 overrides).
- `cand_a42` = `combined` + the 11 override files from
  `origin/agent-9/tam10 @7a5a3db5` (`taming/overrides/Assets/Scripts/Assembly-CSharp/...`)
  + owner agent-9's latest `ActionOrderManager.cs` (work_o8 copy, sha256
  `2ddca3487603bade930b41941dce8896950833ed2f05289134ef615683ac4810`).
- `cand_a29` = same 11 overrides + agent-29's fixed `ActionOrderManager.cs`
  (sha256 `cb1c89c8a806ff032c9d5894ab3dc5176a73e60a26a1826a14badef36e68b927`).

### Totals (my cold compiles)

| tree | errors | files with errors | zero-error files | zero-error + 0 markers | marker total |
|---|---:|---:|---:|---:|---:|
| raw pass5 `combined` | 13968 | 139 | 249 | 226 | 27540 |
| 11 owner overrides + owner AOM `2ddca348` | 13127 | 128 | 260 | 238 | 26122 |
| 11 owner overrides + a29 AOM `cb1c89c8` | 13127 | 128 | 260 | 238 | 26122 |

Delta from raw: -841 errors, -11 files with errors, +11 zero-error files,
+12 zero-error/zero-marker files, -1418 markers. Non-target files changed
between raw and either candidate: **0**. Diff between `cand_a42` and `cand_a29`
outside `ActionOrderManager.cs`: **0** (only AOM differs).

### Per-file before/after (full details in `evidence/MANIFEST.json` / `before.json` / `after.json`)

| target file | before err/markers | after err/markers |
|---|---:|---:|
| ActionOrderManager.cs | 264 / 400 | 0 / 0 |
| ArinIdleTalk.cs | 5 / 34 | 0 / 0 |
| ConfirmWindowManager.cs | 8 / 6 | 0 / 0 |
| CharacterInteractionMenu.cs | 71 / 103 | 0 / 0 |
| MTimingBar.cs | 278 / 357 | 0 / 0 |
| Reception/Utils/DanaVoiceManager.cs | 9 / 23 | 0 / 0 |
| Reception/Controllers/CommandRegistry.cs | 46 / 186 | 0 / 0 |
| Reception/Controllers/DanaController.cs | 45 / 57 | 0 / 0 |
| Reception/Controllers/OrderMenuBuilder.cs | 3 / 29 | 0 / 0 |
| Reception/Data/CommandDefinition.cs | 0 / 2 | 0 / 0 |
| Reception/UI/CommandBox.cs | 70 / 144 | 0 / 0 |
| LockerMiniGame/WomenRoomGate.cs | 42 / 77 | 0 / 0 |

These before/after counts match the owner's report table
(`reports/taming/tam10.md` on `origin/agent-9/tam10 @7a5a3db5`) exactly.

## Recommendation: use agent-29's fixed ActionOrderManager (`cb1c89c8`)

`origin/agent-9/tam10` currently contains **only the 11 non-AOM overrides** (no
`ActionOrderManager.cs`, no MANIFEST/evidence). Agent-9's completed work copy
`2ddca348` compiles 0/0 but has two real behavioral defects that agent-29's
`cb1c89c8` fixes; I verified both against the recovered IL (details in
`evidence/IL_AUDIT.md`):

1. `ConfirmRoutine` (owner copy lines 1455-1460) stores
   `default(string)` / `default(int)` into the iterator state machine's
   `rageContext` / `caughtIndex` fields. The recovered IL shows those fields
   are assigned from `ldloc 5` / `ldloc 6` — uninitialized locals caused by
   Cpp2IL losing the parameter loads; the real values are the method's
   `rageContext` and `caughtIndex` parameters (computed in `Confirm()` and
   consumed by `MoveNext()`). With the owner copy, `caughtIndex` is always 0,
   so `if (caughtIndex < 0)` is always false and the rejection/rage path is
   skipped. Agent-29's lines 1455-1463 assign the parameters.
2. `GetOrderLabel` (owner copy line 1997) returns
   `(Text)(object)new NullReferenceException()`. The IL at `IL_010d`
   (`newobj NullReferenceException; stloc 10; ldloc 10; ret`) has invalid
   stack typing against the `Text` return type — a Cpp2IL artifact for a
   compiler-emitted throw. Agent-29's `throw new NullReferenceException();`
   (lines 2000-2002) keeps exception semantics; the owner's cast would throw
   `InvalidCastException` at runtime instead.

`cb1c89c8` is byte-identical to `2ddca348` apart from these two fixes and
their comments (43-line unified diff). I committed a copy of `cb1c89c8` at
`taming/tam10/helpers/agent-42/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
so the owner can merge a self-contained bundle. The owner should copy this
file (or `origin/agent-29/help-tam10`'s identical copy) as the final
`taming/overrides/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`.

## Open caveats (do not mark as proven)

- **OrderMenuBuilder.cs — 3 switch methods are HYPOTHESIS.** In
  `OrderMenuBuilder.il.txt` the jump tables for `AddPoseTransitions`
  (RVA 0x114d9c), `AddIfAllowed` (RVA 0x114e34) and `IsPoseAllowed`
  (RVA 0x114f24) were dropped by Cpp2IL (`Unmanaged memory load` +
  `Indirect jump ... should have been resolved before IL gen`; image offsets
  0x47FBE4 / 0x47F69C / 0x4803A8). Only the `Build()` call site
  (`IL_0657`, line 800) and the literal `"order.A_to_C"` survive. The owner's
  reconstruction (lines 208-299) compiles cleanly and is plausible from the
  registered command ids, but it is **not IL-proven**. The three
  state-dependent ids `order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`,
  `order.B_decline_blowjob` are intentionally omitted (documented in the file
  at lines 213-215; raw `CommandRegistry.cs` lines 357/366/375).
- **CommandDefinition.cs / CommandRegistry.cs — HYPOTHESIS operands.**
  `CommandDefinition` ctor's `costSeconds`/`reaction`/`isLewd` operands are
  `default` + `NoteDecompilerIssue` in the raw file; the owner override
  assigns the constructor parameters. In `CommandRegistry.il.txt` the
  `CommandDefinition::.ctor` call sites load `ldloc 1/3/4` after a dropped
  native call (`Method not found @18044ED40`), so the override's uniform
  defaults (`costSeconds=5`, `reaction=default`, `isLewd=true`; 0 for the
  three sex tempo toggles) are explicitly documented HYPOTHESIS values in the
  file header (lines 18-26). Ids, label keys, categories, touch values and
  `isContinuous` flags are IL-backed.
- **ActionOrderManager.cs — marked HYPOTHESIS sites.** The a29 copy retains
  ~15 inline `HYPOTHESIS:` comments for dropped native calls / elided
  literals (e.g. `ArinRequest.Instance`, `RageReaction.Instance`,
  `SMMassage.Instance`, Mathf/Color elisions, layout constants). These are
  code-level documented hypotheses, not proven behavior; the file compiles
  0/0 and the two a9 defects above are fixed.
- **IL cross-review of the other 10 clean overrides**: I did not re-do a
  line-by-line review of all of them; agent-51's independent IL review
  (`origin/agent-51/help-tam10`,
  `taming/tam10/helpers/agent-51/evidence/IL_REVIEW.md`) covers 8 of them
  plus the OrderMenuBuilder/CommandDefinition caveats. My checks here are
  compile evidence, hash identity against `origin/agent-9/tam10`, and the
  AOM/caveat audit above.

## Reproduction

- `evidence/build_evidence.py` is the exact script that generated
  `before.json`, `after.json`, `verification.json` and `compile_excerpt.txt`
  from the three compile JSONs (paths are the local RDP paths listed above).
- `evidence/before.json` / `after.json` contain normalized per-file error and
  marker maps for the raw and recommended trees;
  `evidence/verification.json` contains the full manifest data; the raw
  compile JSONs themselves are not committed (too large / machine-local) but
  their totals and per-file counts are included here and in MANIFEST.
