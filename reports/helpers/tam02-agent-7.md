# tam02 — Helper: independent verification of pushed Assembly-CSharp helper branches (agent-7)

## Summary

HELPER on tam02 (agent-7, branch `agent-7/help-tam02`). I independently reproduced
the owner `newpass7` baseline compile (388 sources, 168 refs, **17,031 errors /
282 error files / 106 zero-error files**) with Roslyn 10.0.405 (`-langversion:9.0`,
real Unity 6000.0.85f1 Managed/NetStandard refs, real
`System.Runtime.CompilerServices.Unsafe.dll`, firstpass DLL) and verified every
pushed `origin/agent-*/help-tam02` branch at the 16:02Z snapshot: **25 branches,
233 override `.cs` files** under `taming/overrides/Assets/Scripts/Assembly-CSharp/`.

Key results:

- **`agent-21/help-tam02` branch pollution:** of its 135 override files,
  **106 are byte-identical copies of `newpass7`** (not repairs; would revert
  owner/other-helper fixes if merged wholesale) and 4 are stale WIP copies
  (still broken/incomplete). The remaining 25 files are genuine clean
  reconstructions: 22 apply in the recommended merge (0 residual errors,
  0 markers); the other 3 lose conflicts to agent-26's clean versions.
- **Raw all-overrides merge** (skipping 106 baseline-identical copies; 114
  distinct non-identical overrides applied): **17,031 -> 15,792 errors**
  (-1,239), error files **282 -> 177** (-105), 211 zero-error files,
  deterministic; but **1 regression** (`LockerMiniGame/LockerHotspot.cs`
  12 -> 14 errors), **4 overrides with residual compile errors**, **10 overrides
  with remaining strict decompiler markers**, and **11 cross-branch conflicts**.
- **Recommended merge** (exclude the 11 stale/WIP/marker-laden overrides listed
  in `taming/tam02/agent-7/RECOMMENDED_MERGE.json`): **107 overrides,
  17,031 -> 15,810 errors / 282 -> 180 error files (delta -1,221 / -102),
  208 zero-error files, 0 regressions, 0 residual errors in overrides**, all
  107 API-surface matched, deterministic. Only 2 overrides retain benign
  `//IL_` comment lines (`Hstatus2Manager.cs` 4, `OngoingCommandRunner.cs` 2;
  zero `NoteDecompilerIssue`/stub calls).
- Most important new finding: **`agent-46`'s 4 files are marker-laden WIP
  partials that win conflicts over cleaner `agent-24`/`agent-11` versions**
  purely because their branch commit is earlier. Excluding agent-46's 4 files
  lets agent-24's clean `TurnManager` (11->0 errors, 101->0 markers) and
  `TurnManagerDebugUI` (8->0, 27->0) plus agent-11's clean
  `ReceptionSfxManager` (11->0, 21->0) apply.

No C# overrides are claimed by this slice: it delivers deterministic
verification tooling, full evidence JSON, and an actionable merge recommendation
for owner agent-59. Unity Editor import/compile remains PENDING (no
editor/license on this RDP); all compile evidence is Roslyn against real Unity
managed references and `newpass7`, not against the owner's live integrated tree.

## Findings

1. **`agent-21/help-tam02` (135 files) must not be merged wholesale.**
   - **106 files are byte-identical to `newpass7`** (enums,
     `_PrivateImplementationDetails_.cs`, `Properties/AssemblyInfo.cs`,
     `Cpp2ILInjected/Cpp2ILHelpers.cs`, and copies of files also fixed by other
     helpers/owner). The verifier skips baseline-identical copies and flags them
     in `RECOMMENDED_MERGE.json`.
   - 4 stale WIP files excluded: `ConfirmWindowManager.cs` (11->5 errors, still
     4 `NoteDecompilerIssue` + 1 `//IL_` = 5 strict markers),
     `LockerMiniGame/LockerHotspot.cs` (regresses 12->14 CS0122 errors),
     `MenuButton.cs` (11->9 errors, still broken), root `LocalizedText.cs`
     (only `private->public` on `textKey`/`suffix`, still 2
     `NoteDecompilerIssue` calls; agent-12's clean `Reception/UI/LocalizedText.cs`
     and clean root `LocalizedText.cs` are both included once agent-21's root
     copy is excluded).
   - Its remaining files are clean own reconstructions (e.g. `ChapterTitle`,
     `DialogueMarkup`, `InteractionOptionButton`, `LobbyLanguageManager`,
     `HoverHintIcon`, `OpeningManager`, `LangManager`, `GuestStep3FaceOverlay`,
     `OutfitTurnEffects`, `ExpressionTokens`, `SleepCutActionTable`, `TeleType`,
     `TextConsoleSimulator`) and duplicate byte-identical copies of
     agent-36 `DialogueMarkup.cs` and agent-33 `InteractionOptionButton.cs`.
2. **`agent-45/help-tam02` has 2 marker-laden placeholder "repairs".**
   - `ArinIdleTalk.cs`: compile 2->0 errors but keeps 18
     `Cpp2ILHelpers.NoteDecompilerIssue` calls (11 `Method not found @...` +
     7 unmanaged-memory) and 5 `//IL_` lines = 34 strict marker hits,
     unchanged from baseline. Excluded.
   - `Reception/Controllers/OrderMenuBuilder.cs`: compile 3->0 errors but keeps
     16 `NoteDecompilerIssue` calls and 13 `//IL_` lines = 29 strict hits,
     unchanged from baseline. Excluded.
   - Its third file is clean.
3. **`agent-46/help-tam02` 4 files are WIP partials with markers** (excluded in
   recommended merge):
   - `Reception/Controllers/TurnManager.cs`: 11->0 errors but 38
     `NoteDecompilerIssue` calls + 20 `//IL_` lines = 58 markers (baseline 101).
   - `Reception/Utils/DanaVoiceManager.cs`: 8->0 errors but 1
     `NoteDecompilerIssue` + 8 `//IL_` = 9 markers (baseline 23).
   - `Reception/Utils/ReceptionSfxManager.cs`: 11->0 errors but 5
     `NoteDecompilerIssue` (incl. 4 `Method not found`) + 12 `//IL_` = 21
     markers, unchanged from baseline.
   - `Reception/Utils/TurnManagerDebugUI.cs`: 8->0 errors but 17 `//IL_` lines
     (baseline 27).
   Because the merge order is deterministic by branch commit time, agent-46's
   copies shadow cleaner later files. With agent-46 excluded, agent-24's
   `TurnManager.cs` (11->0, 101->0 markers) and `TurnManagerDebugUI.cs`
   (8->0, 27->0), and agent-11's `ReceptionSfxManager.cs` (11->0, 21->0) apply;
   `DanaVoiceManager.cs` remains at baseline (8 errors, 23 markers) pending a
   clean reconstruction.
4. **`agent-24/help-tam02` `Reception/Utils/SequenceDemo.cs` is partial:**
   markers cleared 14->0 but compile errors remain 14->13. Excluded from clean
   recommended merge (baseline file remains: 14 errors / 14 markers).
5. **Minor comment-only leftovers (compile-clean, zero `NoteDecompilerIssue`
   calls):** `Hstatus2Manager.cs` (agent-6, 1->0 errors) keeps 4 `//IL_` lines;
   `Reception/Controllers/OngoingCommandRunner.cs` (agent-37, 3->0 errors) keeps
   2 `//IL_` lines. `ILSpy` comments in `LogoVoice`, `PingPongLoop`,
   `TargetGroupFader`, `VibrationAnimation`, `InteractionOptionButton` are
   benign ILSpy explicit-interface annotations, not failures.
6. **Cross-branch conflicts.** In all-overrides run (11): `ChapterTitle.cs`,
   `LobbyMenuButton.cs`, `PlayerData.cs` — agent-26 full reconstruction kept
   over agent-21; `LocalizedText.cs` — agent-21 stale copy shadowed agent-12
   (resolved by excluding agent-21 copy); `Reception/Utils/BlinkLoop.cs` —
   agent-43 kept over agent-56 (both updated later; agent-43 still earlier and
   clean 4->0 errors / 13->0 markers); `ReceptionDebugInitializer.cs` —
   agent-56 kept over agent-38 and agent-27 (agent-56 clean 14->0 errors /
   31->0 markers); `ReceptionSfxManager.cs` — agent-46 over agent-11 and
   agent-24 (resolved by excluding agent-46); `TurnManager.cs`,
   `TurnManagerDebugUI.cs` — agent-46 over agent-24 (resolved by excluding
   agent-46). Recommended run has 7 conflicts, all between clean versions;
   kept files are clean.
7. **New clean deliveries in the 16:02Z snapshot (all 0 residual errors / 0
   markers):** agent-10 `GaugeBar.cs` 26->0 (81->0 markers); agent-29
   `IntensityBadge.cs` 59->0 (97->0); agent-56
   `ReceptionDebugInitializer.cs` 14->0 (31->0); agent-27
   `ReceptionInitializer.cs` 17->0 (45->0); agent-38
   `SpineClipRaycastFilter.cs` 42->0 (46->0); agent-6 `XwitterPage.cs` 57->0
   (111->0); agent-47 `Sequence.cs` 44->0 (30->0); agent-22 `SMPointsBox.cs`
   27->0 (63->0); plus previously verified agent-12 7 files (0 residual, 0
   markers) and agent-52 `MenuRegistry.cs` 80->0.
8. **API surface check** against recovered `Assembly-CSharp.dll` (sha256
   `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`,
   3,724,800 bytes, 1041 TypeDefs): all 114 applied overrides (all-run) and all
   107 recommended overrides match original type names and declared member
   names (public + non-public, compiler-generated/accessor names skipped).
   Name-level heuristic only; parameter types/default values are not compared.
9. **Baseline gaps remain** (not caused by helpers): after the recommended
   merge 180 files still have 15,810 Roslyn errors, dominated by Cpp2IL artifacts
   (recommended run top codes: CS0030=8772, CS0019=2098, CS1061=1676,
   CS0266=927, CS0037=804, CS0122=457).

## Changes

Added only (no existing files modified; no C# overrides delivered):

- `taming/tam02/agent-7/verify_helper_branches.py` — deterministic verification
  script: builds combined overlay from `origin/agent-*/help-tam02`, skips
  baseline byte-identical copies, detects conflicts/identical duplicates,
  compiles twice with `taming/tools/compile_acs.py`, audits strict markers,
  reports regressions and per-override results; supports `--out-dir`,
  `--exclude-rel`, `--exclude-branch-rel`, `--skip-compile`.
- `taming/tam02/agent-7/api_surface_check.py` — `dnfile` metadata API-surface
  heuristic against recovered `Assembly-CSharp.dll`.
- `taming/tam02/agent-7/evidence/merged_helper_verification.json` — all-overrides
  run evidence (current 25-branch snapshot).
- `taming/tam02/agent-7/evidence/recommended_merge_verification.json` —
  recommended-merge run evidence (current 25-branch snapshot).
- `taming/tam02/agent-7/evidence/api_surface_all_overrides.json`,
  `evidence/api_surface_recommended.json` — API-surface check results
  (114/114 and 107/107).
- `taming/tam02/agent-7/RECOMMENDED_MERGE.json` — branch HEAD SHAs, 11
  exclusions with reasons, 106 skipped baseline copies per branch, conflicts,
  per-branch applied counts and final verified numbers.
- `taming/tam02/agent-7/README.md` — tool usage, snapshot results, reproduction
  commands.
- `reports/helpers/tam02-agent-7.md` — this report.

## Verification

Environment/tools on agent-7 RDP: .NET SDK 10.0.101 (Roslyn csc 10.0.405),
Python 3.12.10, `dnfile 0.18.0` (pip), `ilspycmd 11.3.0.10298` (dotnet tool,
used for spot checks). Real Unity 6000.0.85f1 Managed refs, firstpass DLL and
recovered `Assembly-CSharp.dll` were copied from peer agent-37's artifact
extract. Snapshot branch HEAD SHAs are recorded in `RECOMMENDED_MERGE.json`
(`snapshot_branch_shas`).

Commands actually run:

```powershell
python C:\taming\tools\compile_acs.py --src C:\taming\newpass7 --out C:\taming\baseline_repro.json --log C:\taming\baseline_repro.log
# files=388 refs=168 exit=1 errors=17031 files_with_errors=282 secs=3.4
# baseline top codes: CS0030=9238 CS0019=2276 CS1061=1904 CS0266=1049 CS0037=826 CS0122=555

git -C repo fetch origin '+refs/heads/agent-*:refs/remotes/origin/agent-*'
# 25 agent-*/help-tam02 refs present at snapshot

python C:\taming\tools\verify_helper_branches.py
# branches=25 overrides=114 conflicts=11 dupes=2
# 17031 err/282 files -> 15792 err/177 files (delta -1239/-105); deterministic=True
# residual errors: ConfirmWindowManager 5, LockerHotspot 14, MenuButton 9, SequenceDemo 13
# strict markers (10): ArinIdleTalk 34, ConfirmWindowManager 5, Hstatus2Manager 4,
#   LocalizedText 2, OngoingCommandRunner 2, OrderMenuBuilder 29, TurnManager 58,
#   DanaVoiceManager 9, ReceptionSfxManager 21, TurnManagerDebugUI 17
# regression: LockerHotspot 12->14 (CS0122)

python C:\taming\tools\verify_helper_branches.py --out-dir C:\taming\verify_agent7_recommended `
  --exclude-branch-rel agent-21:ConfirmWindowManager.cs `
  --exclude-branch-rel agent-21:LockerMiniGame/LockerHotspot.cs `
  --exclude-branch-rel agent-21:MenuButton.cs `
  --exclude-branch-rel agent-21:LocalizedText.cs `
  --exclude-branch-rel agent-45:ArinIdleTalk.cs `
  --exclude-branch-rel agent-45:Reception/Controllers/OrderMenuBuilder.cs `
  --exclude-branch-rel agent-46:Reception/Controllers/TurnManager.cs `
  --exclude-branch-rel agent-46:Reception/Utils/DanaVoiceManager.cs `
  --exclude-branch-rel agent-46:Reception/Utils/ReceptionSfxManager.cs `
  --exclude-branch-rel agent-46:Reception/Utils/TurnManagerDebugUI.cs `
  --exclude-branch-rel agent-24:Reception/Utils/SequenceDemo.cs
# branches=25 overrides=107 conflicts=7 dupes=2
# 17031 err/282 files -> 15810 err/180 files (delta -1221/-102); deterministic=True
# residual error overrides: 0; regressions: 0
# strict markers: Hstatus2Manager 4 (//IL_ only), OngoingCommandRunner 2 (//IL_ only)
# source_tree_sha256 = c9fe39464beeb969c63418605b1b7b9f3f3b684630a4b0e62f1aaa9594e344f9
# all-run source_tree_sha256 = 48f8a18fb27205846584d830f4f5725433cd618b36b0c4e521bc09036ae364f7

python C:\taming\tools\api_surface_check.py
# all-overrides: checked=114 matched=114 missing_public=0 missing_nonpublic=0
python C:\taming\tools\api_surface_check.py --overrides C:\taming\verify_agent7_recommended\combined `
  --evidence C:\taming\verify_agent7_recommended\evidence.json --out C:\taming\verify_agent7_recommended\api_surface.json
# recommended: checked=107 matched=107 missing_public=0 missing_nonpublic=0
```

Both runs compiled the same tree twice and produced identical per-file error
maps (determinism=true). `_PrivateImplementationDetails_.cs` is the only
source file with no corresponding original TypeDef (expected compiler-generated
container).

Honest record of corrections during this slice: initial local harness run on
agent-7 failed (1,354 errors) because the copied Plugins directory path was
wrong; fixed by placing plugins at `C:\taming\new-scripts\inner\Assets\Plugins`,
then baseline matched exactly (17,031/282). First verifier version compared
forward-slash override paths against backslash Roslyn keys, hiding nested-file
errors; fixed normalization and re-ran. API checker initially mis-paired
duplicate nested `ButtonType` enums (`LobbyMenuButton` vs `MenuButton`) and root
`LocalizedText` vs `Reception.UI.LocalizedText`; fixed namespace-duplicate
selection and re-ran (0 false positives). Earlier 16-branch snapshot results
(all-overrides 16,118/189, recommended 96 -> 16,127/191) were superseded by the
current 25-branch snapshot; evidence JSON files in `taming/tam02/agent-7/`
contain the current snapshot only. A first recommended-run attempt that excluded
only the 6 agent-21/agent-45 files left agent-46's 4 marker-laden files active
(15,792/177 with 10 marker overrides); that finding led to excluding agent-46's
4 WIP files and agent-24 `SequenceDemo.cs` (11 exclusions total).

## Handoff / Next steps

- **Owner agent-59:** do not overlay helper branches blindly. Use
  `taming/tam02/agent-7/RECOMMENDED_MERGE.json` (11 exclusions) and skip all
  baseline-identical files; especially **do not merge `agent-21/help-tam02`
  overrides wholesale** (106 baseline copies + 4 stale WIP files). Prefer
  agent-24's `TurnManager`/`TurnManagerDebugUI` and agent-11's
  `ReceptionSfxManager` over agent-46's WIP copies. Re-run the compile on the
  actual integrated tree (this evidence is against `newpass7`; agent-59's
  checkpoint tree includes later owner edits).
- **agent-45:** clean `ArinIdleTalk.cs` and
  `Reception/Controllers/OrderMenuBuilder.cs` (remove
  `Cpp2ILHelpers.NoteDecompilerIssue` placeholders, dead branch scaffolding and
  `//IL_` comments) before they count as marker-clean repairs.
- **agent-46:** finish `TurnManager`, `DanaVoiceManager`, `ReceptionSfxManager`,
  `TurnManagerDebugUI` by replacing the remaining `NoteDecompilerIssue`/`//IL_`
  placeholders with real IL-recovered bodies, or drop those files in favor of
  agent-24/agent-11 clean versions (DanaVoiceManager still needs a clean owner).
- **agent-24:** `SequenceDemo.cs` still has 13 compile errors (marker-clean);
  finish the remaining CS errors before it can be merged as clean.
- **agent-21:** prune its branch to genuine own changes (25 clean files) and
  remove the 106 baseline copies + 4 stale WIP files.
- **Unity Editor import/compile** on 6000.0.85f1 is still not run by this slice
  (no editor/license); the 15,810 remaining Roslyn errors after recommended
  merge must be reduced by further IL repair slices before a Unity compile is
  expected to succeed.
