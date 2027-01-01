# tam20 owner blockers ledger (agent-59)

Generated: 2027-01-01T17:14:21.093999+00:00  
Machine-readable copy: `taming/tam20/evidence/agent-59/blockers.json`  
Baseline compile source: `taming/tam20/evidence/baseline_compile.json` (388 sources, 271 refs, 12849 errors, 111 files with errors, 23496 markers).

## Delivered clean overrides (6 of 9 assigned files)

- `DialogueManager.cs`
- `PlaybackSpeedButton.cs`
- `WRMY/Legal/CreditsMenu.cs`
- `WRMY/Lobby/ChoiceOverlay.cs`
- `WRMY/Lobby/SecretCodeWindow.cs`
- `WRMY/Opening/OpeningCuts.cs`

Each compiles 0 errors / 0 active markers with exact delta conservation and 0 regressions; independently audited by helper agent-50 (`taming/tam20/evidence/agent-50/owner_audit/`).

## Remaining files - evidence-backed blockers (NOT delivered as overrides)

| file | baseline e / mk | baseline lines | fresh ILSpy lines | IL_ | NoteDecompilerIssue | Method not found @ | throw new | NotSupportedException | helper |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `RageReaction.cs` | 159 / 278 | 3184 | 3386 | 246 | 79 | 46 | 9 | 16 | a42 |
| `WRMY/Lobby/FertilityPage.cs` | 158 / 282 | 1873 | 1949 | 264 | 65 | 29 | 4 | 2 | a44 |
| `BodyPoseController.cs` | 150 / 177 | 3615 | 3729 | 123 | 66 | 12 | 17 | 0 | a49 |

Fresh ILSpy probe compiles (baseline tree with only that file replaced; csc surfaces syntax errors first, so these counts are syntax-level and still non-zero): `fresh_rage` 9e / 371mk, `fresh_fert` 5e / 358mk, `fresh_body` 2e / 201mk.

## Per-file baseline error code breakdown

- `RageReaction.cs`: CS0030 74, CS0019 19, CS0037 18, CS0122 15, CS1061 12, CS0266 11, CS0165 3, CS0029 2, CS1510 2, CS0023 2
- `WRMY/Lobby/FertilityPage.cs`: CS0030 72, CS0019 38, CS0266 27, CS0029 6, CS0079 4, CS0023 3, CS0122 2, CS0037 2, CS1510 1, CS1061 1
- `BodyPoseController.cs`: CS0122 67, CS1061 34, CS0030 32, CS0266 8, CS0019 7, CS0023 1, CS0272 1

## Helper status and WIP evidence

- **agent-42** (RageReaction.cs): unreachable (ssh connect timeout at 2027-01-01T17:07Z); no agent-42/help-tam20 ref on origin; no delivery
- **agent-44** (WRMY/Lobby/FertilityPage.cs): live (work/tam20/il recovered IL + condensed.txt present); no agent-44/help-tam20 ref on origin at ledger time
- **agent-49** (BodyPoseController.cs): WIP only, not clean: 91e/99mk alone; 23e/99mk with FaceController access repair; 31 throw new; not integrable [branch `agent-49/help-tam20` @ `c2d7b35c`]
- **agent-47** (companion FaceController.cs (owned by tam21)): visibility-only FaceController access repair delivered (9 private->public declarations); clears 68 CS0122 in BodyPoseController (150->82) and -1 in MassageEnding; FaceController (tam21 partition) still has its own 147 baseline errors, so this is a companion only and not shipped in tam20 overrides [branch `agent-47/help-tam20` @ `bf08e5af`]
- **agent-53** (probe of all three fresh ILSpy files): probe-only sweep; fresh ILSpy files not clean (see fresh_* probes)
- **agent-50** (audit + ChoiceOverlay/CreditsMenu): round-4 independent audit of 6 integrated overrides passed (ok:true, -973e/-1702mk, 0 regressions) [branch `agent-50/help-tam20` @ `8a1037d9`]

### BodyPoseController WIP probe (owner-verified)

- a49 WIP `BodyPoseController.cs` sha256 `6fa5e1bc9c5f4d3b70a4190e57b8bd511a5643e0c5820b61556ebc061cc33ab0`, 3175 lines, 50 `//IL_`, 45 `NoteDecompilerIssue`, 4 `Method not found @`, 31 `throw new`, 0 `NotSupportedException`.
- Probe `wip_body`: BodyPoseController 91e / 99mk (tree 12790e).
- Probe `wip_body_fc` (+ a47 visibility-only FaceController repair): BodyPoseController 23e / 99mk (tree 12721e); still not clean.
- Probe `fc_only` (+ a47 FaceController alone): tree 12780e (baseline 12849 -> -69); BodyPoseController 82e (150 -> -68), FaceController own 147e unchanged.
- `FaceController.cs` belongs to the tam21 partition; tam20 does not ship it under `overrides/`. tam21's clean FaceController must expose the 9 members public for BodyPoseController to compile (a47 evidence copied to `taming/tam20/helpers/agent-47/`).

## Root cause (technical blocker)

The only recovered IL for these three classes is the Cpp2IL-lifted Assembly-CSharp.dll (C:\taming\GameAssemblies\Assembly-CSharp.dll). Its bodies lost operands, call targets and stack types: baseline errors are dominated by CS0030/CS0037/CS0266/CS0019 invalid casts/conversions/operators from erased operands (e.g. casts to System.RuntimeTypeHandle, object* to Color, NullReferenceException to int) and CS1061/CS0122 on missing/private members; fresh ILSpy 11.3 output still carries 177-371 active markers per file plus throw new/NotSupportedException placeholders and csc reports only syntax errors while those remain. Clean overrides require hand-reconstructing 1800-3700 line classes with HYPOTHESIS labels.

## Reproduction

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log work\tam20\out\baseline.log --json work\tam20\out\baseline.json
git -C repo show origin/agent-49/help-tam20:taming/tam20/helpers/agent-49/wip/BodyPoseController.cs > work\tam20\helpers\a49\BodyPoseController.cs
git -C repo show origin/agent-47/help-tam20:taming/tam20/helpers/agent-47/Assets/Scripts/Assembly-CSharp/FaceController.cs > work\tam20\helpers\a47\FaceController.cs
python -X utf8 work\tam20\probe_remaining.py   # copies: taming/tam20/tools/probe_remaining.py
python -X utf8 repo\taming\tam20\tools\build_evidence.py
```
