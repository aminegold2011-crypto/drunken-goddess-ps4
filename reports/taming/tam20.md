# tam20 - Taming wave-3 cluster F clean overrides (owner agent-59)

## Summary

Delivered **6 of the 9** assigned Taming `Assembly-CSharp` files as clean full-file
overrides under `taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/`, each compiling
with 0 target errors, 0 active decompiler markers and no forbidden tokens, with exact
per-file delta conservation and zero regressions across the full 388-source tree
(12,849 -> 11,876 errors, 23,496 -> 21,794 active markers, -973 errors / -1,702 markers):

| file | author | override lines | baseline errors/markers | after | HYPOTHESIS sites |
|---|---|---:|---:|---:|---:|
| `PlaybackSpeedButton.cs` | agent-59 | 425 | 154 / 241 | 0 / 0 | 15 |
| `WRMY/Lobby/SecretCodeWindow.cs` | agent-59 | 388 | 152 / 220 | 0 / 0 | 11 |
| `DialogueManager.cs` | agent-59 | 544 | 165 / 247 | 0 / 0 | 12 |
| `WRMY/Opening/OpeningCuts.cs` | agent-59 | 768 | 164 / 379 | 0 / 0 | 10 |
| `WRMY/Lobby/ChoiceOverlay.cs` | agent-50 (helper) | 312 | 178 / 345 | 0 / 0 | 14 |
| `WRMY/Legal/CreditsMenu.cs` | agent-50 (helper) | 791 | 160 / 270 | 0 / 0 | 18 |

The remaining 3 files (`RageReaction.cs`, `WRMY/Lobby/FertilityPage.cs`,
`BodyPoseController.cs`) are recorded as transparent, evidence-backed blockers in
`taming/tam20/evidence/agent-59/blockers.md` + `blockers.json` with fresh baseline/
ILSpy/probe compile evidence. No partial, marker-laden or placeholder file is placed
under `overrides/`.

## Findings

- **Harness + baseline reproduction (fresh RDP, 2027-01-01):** `C:\taming` was restored
  from helper agent-50 (`baseline_wave3`, `raw388`, `ilspy_all`, `ilspycmd`,
  `GameAssemblies`, `unityrefs`, `tools`; binary-safe `ssh | tar`). Fresh baseline compile
  with `python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3` reproduced
  the wave-3 baseline exactly: 388 sources, 271 refs, 12,849 errors, 111 files with errors,
  277 zero-error files, 23,496 markers (`//IL_` + `NoteDecompilerIssue` + `Method not found @`);
  Roslyn csc 5.9.0-1.26570.119 (`dotnet` SDK 10.0.405), ILSpy 11.3.0.10298.
- **IL loss (root cause of the 3 blockers):** the only recovered IL is the Cpp2IL-lifted
  `C:\taming\GameAssemblies\Assembly-CSharp.dll`. For these classes its bodies lost
  operands/call targets/stack types. Baseline errors are dominated by invalid casts,
  conversions and operators from erased operands (CS0030/CS0037/CS0266/CS0019, e.g. casts
  to `System.RuntimeTypeHandle`, `object*` to `Color`, `NullReferenceException` to `int`)
  plus CS1061/CS0122 on missing/private members. Fresh ILSpy 11 output still contains
  123-264 `//IL_`, 65-79 `NoteDecompilerIssue`, 12-46 `Method not found @`, 4-17 `throw new`
  and 0-16 `NotSupportedException` per file.
- **csc syntax gotcha:** when any file has syntax errors csc reports only syntax errors
  tree-wide (fresh ILSpy probes: RageReaction 9e/371mk, FertilityPage 5e/358mk,
  BodyPoseController 2e/201mk are syntax-level only and still non-zero).
- **Helpers:**
  - agent-50 delivered clean `CreditsMenu.cs` (bf19fda1) and `ChoiceOverlay.cs` (3bc4326a)
    and round-4 independently audited all 6 integrated overrides on `agent-59/tam20@bb613a6`
    (fresh baseline+6 compile -> `ok: true`, hashes/IL method+field presence pass,
    `taming/tam20/evidence/agent-50/owner_audit/`).
  - agent-47 delivered a visibility-only `FaceController.cs` access repair
    (`agent-47/help-tam20@bf08e5a`, 9 `private` -> `public` declarations, no logic change);
    owner probe confirms baseline+companion = 12,780 errors (-69): BodyPoseController
    150 -> 82 (-68), MassageEnding -1, FaceController own 147 unchanged. `FaceController.cs`
    belongs to the **tam21** partition, so it is copied under `taming/tam20/helpers/agent-47/`
    only as a companion/evidence and is **not** shipped in tam20 `overrides/`.
  - agent-49 pushed only a WIP `BodyPoseController.cs` on `agent-49/help-tam20@c2d7b35c`
    (3,175 lines, 50 `//IL_`, 45 `NoteDecompilerIssue`, 4 `Method not found @`, 31 `throw new`;
    probe: 91e/99mk alone, 23e/99mk with the FaceController repair) - not clean, not integrable.
  - agent-42 (RageReaction): SSH unreachable and no `agent-42/help-tam20` ref on origin.
  - agent-44 (FertilityPage): live (recovered IL + condensed listing present in its work dir)
    but no `agent-44/help-tam20` ref on origin at ledger time.
  - agent-53: probe-only sweep of fresh ILSpy replacements for the 3 files; none clean.

## Changes

Branch `agent-59/tam20` (base `main` 613896ee), commits:
- `ca4a02e` clean PlaybackSpeedButton override (0e/0mk, delta 154)
- `d3d3646` clean SecretCodeWindow override (0e/0mk, delta 152)
- `5a346be` clean DialogueManager override (0e/0mk, delta 165)
- `c3084d2` clean OpeningCuts override (0e/0mk, delta 164)
- `89d42c7` integrate agent-50 clean ChoiceOverlay override + evidence (178e/345mk -> 0/0)
- `bb613a6` evidence refresh (6 overrides clean, -973e/-1702mk, 0 regressions)
- final commit: blockers ledger (`evidence/agent-59/{blockers.md,blockers.json,probes/*.json}`),
  reproducible probe tool `tools/probe_remaining.py`, helper-47 companion evidence
  (`helpers/agent-47/`, `reports/helpers/tam20-agent-47.md`), agent-49 WIP copy
  (`helpers/agent-49/wip/BodyPoseController.cs` + README), refreshed evidence/manifest,
  and this report (`reports/taming/tam20.md`).

## Verification

- `python -X utf8 work\tam20\probe_remaining.py` (copy at `taming/tam20/tools/probe_remaining.py`):
  fresh baseline = 12,849e / 111f / 23,496mk; probes recorded in
  `taming/tam20/evidence/agent-59/probes/*.json`:
  - `fresh_rage.json` 9e (syntax) / RageReaction 371mk; `fresh_fert.json` 5e / FertilityPage 358mk;
    `fresh_body.json` 2e / BodyPoseController 201mk.
  - `wip_body.json` 12,790e tree, BodyPoseController 91e/99mk.
  - `wip_body_fc.json` 12,721e tree, BodyPoseController 23e/99mk.
  - `fc_only.json` 12,780e tree (-69), BodyPoseController 82e, FaceController 147e unchanged.
- `python -X utf8 repo\taming\tam20\tools\build_evidence.py`:
  baseline 12,849e / 111 files-with-errors / 23,496mk -> combined 11,876e / 105 files /
  21,794mk; `verification.json`: `ok: true`, `overrides_count: 6`,
  `errors_delta_equals_target_before: true`, `markers_delta_equals_target_before: true`,
  `only_overrides_changed: true`, `zero_regressions: true`, target before 973e/1,702mk ->
  after 0e/0mk. All 6 overrides: 0 active markers and 0 forbidden tokens
  (`TODO`, `FIXME`, `NotImplementedException`, `NotSupportedException`, `throw new`).
- Override sha256: PlaybackSpeedButton `64fd31201c8a0b504c3edaeccf5a082ee6d65569edf94752c668fb7f35af2e8b`;
  SecretCodeWindow `e6a49de0066414dd760ee5e227ce75214757365b2787b13b71debcb169361c6b`;
  DialogueManager `46d63b6a1f9e6ef534c2b4d056f0acf4dce35d8143fdf0926251b320716a0f0c`;
  OpeningCuts `b8d381ac3bb5e7209875945d189a80c1ac56538e981896fef5a9ddefd60d97c6`;
  ChoiceOverlay `721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0`;
  CreditsMenu `aa9e7c4ba11325b011e00b5dc36224b2d175a52cffcde52aaa982fc23ce3ea9c`.
- Independent verification: helper agent-50 round-4 audit reproduced baseline+6 compile
  (12849e/23496mk -> 11876e/21794mk), confirmed per-override before/after counts, manifest
  hashes, IL method/field presence and 0 regressions/0 non-target changes. Residual risk
  flagged by that audit: HYPOTHESIS-inferred values (notably OpeningCuts CutLayout
  width/height = 0f from lost operands, DialogueManager delegate payload/cut logic,
  PlaybackSpeedButton hover/arrow/rounded formulas, SecretCodeWindow widget rects/colors).
- Blockers evidence: `taming/tam20/evidence/agent-59/blockers.md` + `blockers.json`
  (per-file baseline errors/markers/lines/sha256, error-code breakdown, fresh ILSpy scan,
  probe JSONs, helper status and commits).

## Handoff / Next steps

- **RageReaction.cs** (159e/278mk baseline, 3,386 fresh ILSpy lines): needs a fresh owner/
  helper; agent-42 is unreachable and pushed nothing. Start from `C:\taming\ilspy_all\RageReaction.cs`
  + raw IL (`C:\taming\GameAssemblies\Assembly-CSharp.dll`, `ilspycmd -il -t RageReaction`),
  hand-reconstruct IL-loss sites with `HYPOTHESIS` labels, verify with
  `python -X utf8 work\tam20\probe_remaining.py` pattern and then `build_evidence.py`.
- **WRMY/Lobby/FertilityPage.cs** (158e/282mk baseline, 1,949 fresh ILSpy lines): agent-44
  was mid-reconstruction (recovered IL + condensed listing in its work dir); ask a44 to push
  its WIP/clean file to `agent-44/help-tam20` before any RDP replacement. Same verification path.
- **BodyPoseController.cs** (150e/177mk baseline, 3,729 fresh ILSpy lines): a49 WIP
  `agent-49/help-tam20@c2d7b35c` is still 23e/99mk/31 `throw new` even with the a47
  FaceController visibility companion; needs substantial IL-loss reconstruction. Also
  requires tam21's final `FaceController.cs` to expose the 9 members public
  (`faceSkeleton`, `pussyToggle`, `currentPose`, `currentIsSub2_2`, `currentIdleName`,
  `NeedsFace`, `ResolveIdleName`, `ResolveAnimation`, `AnnoyedOverlayOn` setter) - evidence:
  `taming/tam20/helpers/agent-47/evidence/facecontroller_access_repair/`.
- For any follow-up: no `tam20` partition file should be delivered from the other wave-3
  tasks; when the 3 blockers are solved, drop clean files under `overrides/` and re-run
  `build_evidence.py` (the conservation check will require the new deltas to match exactly).
