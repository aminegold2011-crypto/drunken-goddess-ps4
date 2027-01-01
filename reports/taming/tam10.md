# tam10 — Taming reverted marker partials + remaining mid clusters (owner agent-9)

## Summary

All 11 named Taming `Assembly-CSharp` files plus `Reception/Data/CommandDefinition.cs`
now have clean full-file overrides on branch `agent-9/tam10` (12 overrides under
`taming/overrides/Assets/Scripts/Assembly-CSharp/`). A fresh full-tree Roslyn compile
on this RDP (after the previous RDP hit the provider free limit) proves each target
file at **0 errors / 0 active decompiler markers**:

- raw 388-file baseline tree: **13,968 errors / 139 files with errors / 249 zero-error /
  226 zero-error+0-marker; 27,540 markers**;
- raw tree + 12 overrides: **13,127 errors / 128 files with errors / 260 zero-error /
  238 zero-error+0-marker; 26,122 markers**;
- delta **-841 errors / -1,418 markers**, exactly equal to the sum of the 12 target
  files' baseline counts (conservation check true); **0 regressions** in the other
  376 files.

One file is explicitly PARTIAL and evidence-backed as such:
`Reception/Controllers/OrderMenuBuilder.cs` — three switch methods lost their native
jump tables in the recovered IL (`AddPoseTransitions`, `AddIfAllowed`,
`IsPoseAllowed`) and three state-dependent entries could not be recovered; its
reconstructed bodies are labelled HYPOTHESIS in source and in
`taming/tam10/HYPOTHESES.md`. Every other file is IL-derived with its remaining
Cpp2IL-damage inferences itemised in that ledger. Nothing is presented as runtime
verified: no Unity PlayMode/PS4 run was executed on this Windows RDP.

## Findings

Fresh compile on this replacement RDP (harness recovered from `agent-29`'s
`C:\taming`: `tools/compile_real.py`, `unityrefs/refs2` 166 DLLs +
`System.Runtime.CompilerServices.Unsafe.dll` 19,336 B = 167 refs, raw `combined`
388-source tree, IL dumps):

| Target file | Before err / markers | After err / markers | Override sha256 (12 hex prefix) | Bytes / lines | Provenance |
|---|---:|---:|---|---:|---|
| `ArinIdleTalk.cs` | 5 / 34 | 0 / 0 | `58f436108b1da5d4` | 2,571 / 125 | agent-45 tam02 override, IL-review a51 |
| `ConfirmWindowManager.cs` | 8 / 6 | 0 / 0 | `f39924794b3639a9` | 4,872 / 181 | agent-18 tam02 override, IL-review a51 |
| `Reception/Utils/DanaVoiceManager.cs` | 9 / 23 | 0 / 0 | `a3140ac96d505f61` | 3,767 / 178 | agent-39 tam02 override, IL-review a51 |
| `CharacterInteractionMenu.cs` | 71 / 103 | 0 / 0 | `6a96e335a4f6dddc` | 12,098 / 511 | agent-26 tam02 override, IL-review a51 |
| `MTimingBar.cs` | 278 / 357 | 0 / 0 | `f4e205db0a1f5a1d` | 11,032 / 400 | agent-34 `help-tam10` @18be8bc |
| `Reception/Controllers/CommandRegistry.cs` | 46 / 186 | 0 / 0 | `804f4aa56414c269` | 10,365 / 219 | agent-27 `help-tam10` @b0b57f5d |
| `LockerMiniGame/WomenRoomGate.cs` | 42 / 77 | 0 / 0 | `e0b5a44b69623fb4` | 16,878 / 634 | agent-27 `help-tam10` @b0b57f5d |
| `Reception/Controllers/DanaController.cs` | 45 / 57 | 0 / 0 | `81e47c5b500000e7` | 25,651 / 1,114 | agent-20 `help-tam10` @68a8a8f |
| `Reception/Controllers/OrderMenuBuilder.cs` | 3 / 29 | 0 / 0 | `2572bfc866ad56f0` | 9,524 / 317 | owner a9 — **PARTIAL** (see below) |
| `Reception/UI/CommandBox.cs` | 70 / 144 | 0 / 0 | `f62e95c3726d8e25` | 19,701 / 791 | owner a9 reconstruction |
| `Reception/Data/CommandDefinition.cs` | 0 / 2 | 0 / 0 | `c54af5b70d3e6ed0` | 796 / 43 | agent-27 round 2 ctor fix |
| `ActionOrderManager.cs` | 264 / 400 | 0 / 0 | `cb1c89c8a806ff03` | 53,313 / 2,078 | owner candidate `2ddca348` + agent-29 fixes |
| **Total** | **841 / 1,418** | **0 / 0** | | | 12/12 clean |

Full hashes, bytes, lines, per-file marker scans and provenance strings are in
`taming/tam10/MANIFEST.json` and `taming/tam10/evidence/verify.json`.

Key findings from the review cycle that changed code:

1. **ActionOrderManager — two real semantic defects in the earlier candidate were
   found and fixed by helper agent-29** (`agent-29/help-tam10` @f5370204, override
   sha256 `CB1C89C8A806FF032C9D5894AB3DC5176A73E60A26A1826A14BADEF36E68B927`):
   - `ConfirmRoutine` stored `default` for `rageContext`/`caughtIndex` (Cpp2IL stub
     locals `[5]`/`[6]` never assigned in the iterator stub; real values come from
     the inlined construction in `Confirm()` IL_070a/IL_071c and are forwarded by
     `d__69.MoveNext` into `DisplayClass69_0.b__2`). Fixed to direct parameter
     assignment; with `default`, `caughtIndex` was always 0 so `if (caughtIndex < 0)`
     never took the rejection path and `rageContext` was always null.
   - `GetOrderLabel` returned `(Text)(object)new NullReferenceException()` (Cpp2IL
     rendered the implicit null check's `throw` at IL_010d..IL_011a as `ret`); fixed
     to `throw new NullReferenceException();`.
   - Added a HYPOTHESIS comment for the 4 constructor `Color` initializers whose IL
     temp local `[3]` is uninitialized.
2. **CommandDefinition constructor** (helper agent-27 round 2, recommended by
   agent-51): the damaged IL discarded the ctor arguments and emitted a
   `NoteDecompilerIssue` marker; the override stores `costSeconds`, `reaction`,
   `isLewd` from the parameters (labelled HYPOTHESIS — strongly implied by the
   parameter list / `.param [6] = bool(true)`). Without it, all CommandRegistry and
   OrderMenuBuilder cost/reaction/isLewd values were silently reset to defaults.
3. **OrderMenuBuilder PARTIAL blocker** (agent-51 IL review): `AddPoseTransitions`
   (RVA 0x114d9c, native table image offset 0x47FBE4), `AddIfAllowed` (0x114e34,
   0x47F69C) and `IsPoseAllowed` (0x114f24, 0x4803A8) have all switch arms dropped
   from the recovered IL; the original native `GameAssembly.dll` is not present in
   the shipped artifacts/cache so the jump tables cannot be read. Those three bodies
   are explicitly labelled reconstructions, and state-dependent entries
   `order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`, `order.B_decline_blowjob`
   are omitted. The other six methods (`Build`, `AddAssShakeEntry`,
   `AddMasturbationStartEntries`, `AddMasturbationContinueEntries`,
   `AddUncoverCommands`, `AddById`) are IL-verified.
4. **No placeholder/marker residue**: across all 12 overrides `//IL_`,
   `NoteDecompilerIssue`, `Method not found @`, `_size`, `TODO`, `FIXME`,
   `NotImplemented`, `placeholder` are all 0. The only `NotSupportedException`
   occurrences are standard C# iterator `IEnumerator.Reset()` boilerplate.
5. **Helper reviews**: agent-51 independently cross-reviewed 10 overrides
   (`reports/helpers/tam10-agent-51.md`, `evidence/IL_REVIEW.md`); agent-16
   reconstructed the `OnActionStarted..AnnounceUnlocks` slice and independently
   compiled the owner overlay tree (`a6b9e2bf`), reproducing 13,127 / 128 / 260 /
   238 with all 12 targets 0/0; agent-29 independently compiled the owner candidate
   (`2ddca348`) and its fixed override (identical totals); agent-5 reconstructed the
   `TryEnterSMNow..ctor` slice and documented the `CreateSlotLevel` literal blocker.
6. **Fresh-RDP recovery**: the prior RDP was replaced at the free-limit boundary
   after the AOM file was finalised in `C:\taming\work` but before it was pushed.
   The harness was rebuilt from agent-29's copy; the AOM override was pulled from
   `origin/agent-29/help-tam10` and verified byte-identical to `a29_fixed_AOM.cs`
   (`CB1C89C8…`), so the lost local work is fully recovered.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs` — new
  full-file override (agent-29 fixed AOM `CB1C89C8…`).
- `taming/overrides/Assets/Scripts/Assembly-CSharp/{ArinIdleTalk.cs,
  CharacterInteractionMenu.cs, ConfirmWindowManager.cs, MTimingBar.cs,
  LockerMiniGame/WomenRoomGate.cs, Reception/Controllers/CommandRegistry.cs,
  Reception/Controllers/DanaController.cs, Reception/Controllers/OrderMenuBuilder.cs,
  Reception/Data/CommandDefinition.cs, Reception/UI/CommandBox.cs,
  Reception/Utils/DanaVoiceManager.cs}` — already on the branch (verified unchanged;
  hashes in manifest).
- `taming/tam10/MANIFEST.json` — hashes/bytes/lines/per-file before-after counts of
  all 12 overrides, evidence file hashes, toolchain, totals, regression check,
  supporting doc hashes.
- `taming/tam10/evidence/compile_before.json`, `compile_after.json` — raw
  `compile_real.py` summaries (per-file error and marker maps for 388 sources).
- `taming/tam10/evidence/per_file_logs/<file>.before.txt` / `.after.txt` — per-file
  before error lines (all 841 baseline diagnostics) and after logs (0 target lines).
- `taming/tam10/evidence/verify.json` — machine-checkable per-file ledger +
  conservation/regression verification result.
- `taming/tam10/evidence/compile_excerpt.txt` — commands + exact summary outputs.
- `taming/tam10/HYPOTHESES.md` — verified/partial/hypothesis evidence ledger for all
  12 files (sourced from helper NOTES and source comments).
- `taming/tam10/HELPERS.json` — helper branches, commits, roles.
- `taming/tam10/tools/verify_tam10.py` — deterministic generator for the evidence
  and manifest.
- `reports/taming/tam10.md` — this report.

## Verification

Commands run on this RDP (2027-01-01):

```
# harness restored from agent-29: C:\taming\{tools,unityrefs,combined,il}
# trees
Copy-Item -Recurse C:\taming\combined C:\taming\base
Copy-Item -Recurse C:\taming\combined C:\taming\final
Copy-Item -Recurse -Force repo\taming\overrides\Assets\Scripts\Assembly-CSharp\* C:\taming\final\
Copy-Item -Force C:\taming\overrides\ActionOrderManager.cs C:\taming\final\ActionOrderManager.cs

python C:\taming\tools\compile_real.py --src C:\taming\base  --log C:\taming\logs\base.log  --json C:\taming\logs\base.json
# {"rc": 1, "sources": 388, "refs": 167, "errors": 13968, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}

python C:\taming\tools\compile_real.py --src C:\taming\final --log C:\taming\logs\final.log --json C:\taming\logs\final.json
# {"rc": 1, "sources": 388, "refs": 167, "errors": 13127, "files_with_errors": 128, "files_zero_error": 260, "files_zero_error_zero_markers": 238}

python taming/tam10/tools/verify_tam10.py --before-json C:\taming\logs\base.json --after-json C:\taming\logs\final.json \
  --before-log C:\taming\logs\base.log --after-log C:\taming\logs\final.log \
  --before-root C:\taming\base --after-root C:\taming\final \
  --overrides taming/overrides/Assets/Scripts/Assembly-CSharp --aom C:\taming\overrides\ActionOrderManager.cs \
  --out-dir taming/tam10 --docs reports/taming/tam10.md taming/tam10/HYPOTHESES.md taming/tam10/HELPERS.json taming/tam10/tools/verify_tam10.py
# {"before_errors": 13968, "after_errors": 13127, "error_delta": 841, "marker_delta": 1418,
#  "targets_clean": 12, "target_count": 12, "other_file_diffs": 0, "conservation_ok": true}
```

- `rc=1` for both compiles is expected: the remaining 128 untouched files keep their
  baseline errors (CS0030 etc. from Cpp2IL damage).
- `other_file_diffs = 0`: all 376 non-target files have identical error and marker
  counts between baseline and final.
- `error_conservation_ok = true`, `marker_conservation_ok = true`: 841 = sum of
  target baseline errors, 1,418 = sum of target baseline markers.
- Independent same-feature reproductions by agent-16 (`a6b9e2bf`) and agent-29
  (`f5370204`) produced the same totals 13,127 / 128 / 260 / 238 with all 12 targets
  at 0/0 (their overlay trees differed only in earlier baseline contents).
- Expected failures/limits disclosed: OrderMenuBuilder is PARTIAL (native jump tables
  unavailable); all HYPOTHESIS items are runtime-pending; no Unity/PS4 runtime test
  was run here.

## Handoff / Next steps

- **Integrator**: merge `agent-9/tam10` — overrides are drop-in full files at the
  Taming project-relative paths under `taming/overrides/Assets/Scripts/Assembly-CSharp/`;
  evidence/ledger lives in `taming/tam10/`.
- **OrderMenuBuilder.cs blocker**: to promote from PARTIAL, recover the original
  native `GameAssembly.dll` jump tables at image offsets `0x47FBE4` (AddPoseTransitions),
  `0x47F69C` (AddIfAllowed), `0x4803A8` (IsPoseAllowed) and resolve the three omitted
  entries (`order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`,
  `order.B_decline_blowjob`).
- **Runtime checks pending**: verify HYPOTHESIS items in Unity/PS4 runtime (AOM
  `CreateSlotLevel` layout/outline literals and ctor Colors, fade colors,
  rejection-chance formatting/color, jump colors, SelfActions fallback lookup;
  MTimingBar easing/layout; DanaController log/inference items; WomenRoomGate IL-loss
  stores; CommandDefinition ctor assignment; CommandRegistry cost/reaction defaults).
- **Helpers still active at push**: agent-11 (early ActionOrderManager claim),
  agent-53 (independent IL review including CommandBox), and auto-joined
  a21/a27/a28/a29/a42/a6/a2 — their further evidence can be appended to their own
  `help-tam10` branches; no owner-blocking deliverable was outstanding when this
  branch was delivered.
- Re-run `taming/tam10/tools/verify_tam10.py` against any refreshed tree to
  regenerate `evidence/verify.json` and `MANIFEST.json`.
