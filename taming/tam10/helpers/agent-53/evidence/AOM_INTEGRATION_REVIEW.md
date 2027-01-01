# tam10 — integrated owner branch verification + AOM fix spot-check (agent-53 helper)

## Owner branch verified

- Branch: `origin/agent-9/tam10`
- Commit: `9666764192ece8a4a756bc25f46fcdb88ac0b04e`
  ("tam10 complete: ActionOrderManager.cs override (agent-29 fixed CB1C89C8) + 12/12 clean targets ...")
- Overlay source: `taming/overrides/Assets/Scripts/Assembly-CSharp/` (12 files).
- Independent base tree: `C:\taming\combined` (raw damaged pass5 tree, 388 sources)
  copied to `C:\taming\ver_a53_owner`; the 12 owner override files were extracted
  straight from `git archive 96667641 taming/overrides/Assets/Scripts/Assembly-CSharp`
  and copied over the base tree with `shutil.copyfile` (no edits).

## Independent compile (owner branch tree)

Command:

```
python C:\taming\tools\compile_real.py --src C:\taming\ver_a53_owner --log C:\taming\a53_owner.log --json C:\taming\a53_owner.json
```

Result (exact stdout summary):

```
{"rc": 1, "sources": 388, "refs": 167, "errors": 13127, "files_with_errors": 128, "files_zero_error": 260, "files_zero_error_zero_markers": 238}
top codes: [('CS0030', 7616), ('CS1061', 1344), ('CS0019', 1342), ('CS0266', 841), ('CS0037', 753), ('CS0029', 349), ('CS1503', 284), ('CS0023', 227), ('CS1510', 80), ('CS1950', 43), ('CS1678', 28), ('CS0234', 28)]
```

- Total active markers across the 388 files: **26,122**.
- Per-file comparison against the owner's own `taming/tam10/evidence/compile_after.json`
  at commit 96667641: `per_file_errors` map **identical**, `per_file_markers` map
  **identical**, `per_code` map identical (verified with
  `C:\taming\a53_owner_check2.py`).
- All 12 target files are **0 errors / 0 markers** in this independent compile.
- `rc=1` is expected because 128 non-target files retain baseline Cpp2IL-damage errors.

### Target file hashes (raw bytes in owner overlay tree)

| Target file | Bytes | SHA-256 | Err/Mk |
|---|---:|---|---:|
| `ArinIdleTalk.cs` | 2571 | `58f436108b1da5d4ab1e30f1b39412bd12eda573236ac84bec997d57a7f2fdac` | 0/0 |
| `ConfirmWindowManager.cs` | 4872 | `f39924794b3639a92ba62af6bfced442954537ca3b2929320bfd5886e27c8cb2` | 0/0 |
| `Reception/Utils/DanaVoiceManager.cs` | 3767 | `a3140ac96d505f613d1789839a0dc323e6eaca216add9b2970c33e979fd5bf9e` | 0/0 |
| `CharacterInteractionMenu.cs` | 12098 | `6a96e335a4f6dddcbfc27d97a6cb430e80b43659c7d77787ece5d490aefe4923` | 0/0 |
| `MTimingBar.cs` | 11032 | `f4e205db0a1f5a1dabe0d801766e426c074850f8e212a2976a45b342aad4a271` | 0/0 |
| `Reception/Controllers/CommandRegistry.cs` | 10365 | `804f4aa56414c269a08e8ed3c49cf68ae3e679cf522c82672d7fbec0e2e99361` | 0/0 |
| `LockerMiniGame/WomenRoomGate.cs` | 16878 | `e0b5a44b69623fb4553d487f70a0e04dff8d01b30568b0e3875b8e07e521f679` | 0/0 |
| `Reception/Controllers/DanaController.cs` | 25651 | `81e47c5b500000e7e3b0cf9817e3b39da8980b4e4e4ea319cf89a0b776c1a23f` | 0/0 |
| `Reception/Controllers/OrderMenuBuilder.cs` | 9524 | `2572bfc866ad56f0326a6520574fb329eda11cbcba84e4a8ab994788d2ca4aa9` | 0/0 |
| `Reception/UI/CommandBox.cs` | 19701 | `f62e95c3726d8e257cc635ff4f42fd7a236fa59986b92a4f521e51e31631d98c` | 0/0 |
| `Reception/Data/CommandDefinition.cs` | 796 | `c54af5b70d3e6ed01f9bfc78f792dd80a909a56126e49bd49e477f126072ef40` | 0/0 |
| `ActionOrderManager.cs` | 53313 | `cb1c89c8a806ff032c9d5894ab3dc5176a73e60a26a1826a14badef36e68b927` | 0/0 |

All 12 hashes match the prefixes published in `reports/taming/tam10.md` at 96667641.

### Cross-check vs agent-53's earlier overlay tree (`ver_a53_final`)

`ver_a53_final` was built from the owner work tree snapshot (`C:\taming\work`: 11 clean
overrides + `CommandDefinition.cs` CRLF + `ActionOrderManager.cs` replaced from
`agent-29/help-tam10`) and compiled to the same totals
(13,127 / 128 / 260 / 238, markers 26,122). For all 12 target files,
`ver_a53_owner` and `ver_a53_final` are **identical after CRLF→LF normalization**;
the only raw-byte differences are CRLF vs LF line endings on the five files that
were CRLF in the work snapshot (`ArinIdleTalk`, `ConfirmWindowManager`,
`DanaVoiceManager`, `CharacterInteractionMenu`, `CommandDefinition`). This confirms
the owner branch delivered the same content that agent-53 had already compiled.

### Work-snapshot delta (local baseline, for completeness)

`C:\taming\work` baseline compile (`a53_work.json`): 13,137 errors / 129 files with
errors / 259 zero-error / 237 zero-error+0-marker; 26,171 markers. Replacing
`ActionOrderManager.cs` (10 errors / 49 markers) with agent-29's fixed override
produced 13,127 / 128 / 260 / 238; 26,122 markers; per-file diffs show **only**
`ActionOrderManager.cs` changed (error delta -10, marker delta -49) and no
regressions in any other file. The raw `combined` baseline (owner evidence) is
13,968 / 139 / 249 / 226, 27,540 markers — our owner-tree independent compile
matches the owner's "after" numbers exactly.

## ActionOrderManager fix spot-check (owner integrated `cb1c89c8`)

The owner's final commit includes agent-29's fixed AOM (sha `cb1c89c8…`), not the
earlier candidate `2ddca348…`. Agent-53 independently checked both fixes against the
raw recovered IL (`C:\taming\il\ActionOrderManager.il.txt`, 13,395 lines):

1. **`ConfirmRoutine` argument forwarding (`ActionOrderManager.cs:1449-1465`)**
   - The ConfirmRoutine iterator stub itself reads uninitialized locals `[5]`/`[6]`
     (`IL_0016: ldloc 5; stfld rageContext`, `IL_0042: ldloc 6; stfld caughtIndex`),
     a Cpp2IL recovery artifact (`.locals init` lists `[5] string`, `[6] int32`
     with no stores in the stub).
   - `Confirm()` inlines the same iterator construction and stores the real values:
     `IL_04d7: ldloc 45; stloc 10` (caughtIndex = caught index), `IL_04f9: ldnull;
     stloc 16` (rageContext = null), or `IL_0503: ldc.i8 -1; stloc 10` and
     `IL_0510: ldloc 14; stloc 16` (rejection path: caughtIndex = -1, rageContext =
     massage context); then `IL_0706-0720` stores local 16 into `d__69.rageContext`
     and local 10 into `d__69.caughtIndex` before `StartCoroutine`.
   - The override assigns the real parameters (`obj.rageContext = rageContext;
     obj.caughtIndex = caughtIndex;` etc.), preserving the significant `caughtIndex < 0`
     rejection path and `rageContext != null` check in `AfterSequenceRoutine`.
     **Confirmed correct; the earlier candidate's default initialization would have
     broken rejection/caught behavior.**
2. **`GetOrderLabel` null path (`ActionOrderManager.cs:2002`)**
   - Recovered IL `IL_010d: newobj NullReferenceException::.ctor(); IL_0112: stloc 10;
     IL_0116: ldloc 10; IL_011a: ret` — Cpp2IL renders the implicit-dereference throw
     path as a return of the exception object (invalid for a `Text`-returning method).
   - Genuine throws survive elsewhere in the same dump with `throw` (e.g.
     `IL_002c: throw` at line 1390, plus 26 more `throw` instructions), so this is a
     Cpp2IL throw→ret mis-render. The override's `throw new NullReferenceException();`
     at line 2002 is semantically correct for the null-array / null-element paths;
     `IL_00ee: ldnull; ret` remains the normal out-of-range/null-result return.
     **Confirmed correct.**

## Residual notes / blockers

- `OrderMenuBuilder` remains PARTIAL/HYPOTHESIS as documented by agent-51 and owner
  report (three lost switch-arm methods); outside agent-53's CommandBox scope but
  visible in the owner's cleanup report and `HYPOTHESES.md`.
- No Unity PlayMode/PS4 runtime run exists on this RDP; verification is static IL
  review + Roslyn compile reproduction.
- Owner commit 96667641 is the complete tree verified here; earlier commit 7a5a3db5
  was stale (no ActionOrderManager.cs).
