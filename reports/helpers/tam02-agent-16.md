# tam02 — Assembly-CSharp IL-recovery helper (agent-16)

## Summary

Helper slice under `taming/overrides/Assets/Scripts/Assembly-CSharp/` with
`MANIFEST.agent-16.json`. This is an incremental push (owner requested early
partial delivery): 3 files are repaired with 0 Roslyn errors and 0 recovery
markers; 7 more claimed files are still in progress and are listed below.
`WRMY/Lobby/LockedHint.cs` was yielded to earlier claimant agent-4 and is not
modified here.

## Findings

- Baseline recovered assembly: `Assembly-CSharp.dll`, 3,724,800 bytes,
  SHA-256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`
  (export run 52768422933 / artifacts 18249570915 and 18248389564).
- The Cpp2IL/ILSpy output corrupts simple C# constructs into false arithmetic
  and pointer patterns: `List<T>._size`, sign-bit comparison sequences, struct
  assignment `(LevelEffect)(&num)`, `throw`/cast artifacts, missing out-var
  uses, and `NoteDecompilerIssue` placeholders. Each delivered file was
  reconstructed against the recovered IL dump (`C:\taming\work\il\Assembly-CSharp.il`,
  generated with `ilspycmd 11.3.0.10298 -il`).
- `MassageLevelEffects.GetReactionCategory` thresholds and animation names
  were recovered from IL RVAs 0x70460/0x705f4; `Apply` at 0x706f0 initializes
  relaxation/arousal from `Get(level)` and applies PartCondition, ArinMood,
  MRouteMassage, fertility scaling, and 0..100/200 clamps.
- `MassageState` IL (0x737ac..0x74304) showed `rageCount >= 3`, session/time
  checks, `MassageProgress.Find` private access replaced by equivalent public
  `MassageProgress.GetLevel`, level-up new-action keys `"{part}|{number}"`, and
  constructor initialization of `newActions`.
- `TMPro/TMP_TextEventHandler.cs` IL (Awake; LateUpdate RVA 0xbbe24) matched
  the standard TextMeshPro event handler behavior (character/sprite element
  type, word/line/link selections, Canvas camera resolution) with broken
  UnityEvent invokes repaired.
- `WRMY/Lobby/LockedHint.cs` (20 baseline errors) is excluded: agent-4
  claimed it earlier (15:27:03Z on #tam02), while our claim was 15:27:55Z.

## Changes

Full-file overrides added:

| File | Base errors | Fixed errors | SHA-256 (override) |
|---|---:|---:|---|
| `Assets/Scripts/Assembly-CSharp/MassageLevelEffects.cs` | 16 | 0 | `d43547b0acd9f9cbf5002bfa6eaf2dd3c3d6bb8e98bd90848ad90bb18f56ce8a` |
| `Assets/Scripts/Assembly-CSharp/MassageState.cs` | 15 | 0 | `1a21c668367f2b79affebfbac97270149d05b8334a9e06692858a37a6af9b1c1` |
| `Assets/Scripts/Assembly-CSharp/TMPro/TMP_TextEventHandler.cs` | 17 | 0 | `e6d836d5c5d0a01f81bfd063ce584f7d81bcc6ff50e98b5b2522bbd4f1e3b5a0` |

Manifest: `taming/overrides/MANIFEST.agent-16.json` (baseline hashes, errors,
recovery markers, IL source basis).

Remaining in-progress claimed files (not yet delivered, still at baseline):
`ButtonHoverScale.cs` (16), `BubbleLine.cs` (17), `LineFormat.cs` (21),
`MassageActionTable.cs` (21), `MassageRejection.cs` (22), `SaveLoadPanel.cs`
(19), `FaceZoom.cs` (20). Yielded: `WRMY/Lobby/LockedHint.cs`.

## Verification

Local reproducible Roslyn harness `C:\taming\work\tools\compile_acs.py` using
Roslyn 10.0.405 csc, C# 9, `-unsafe+`, Unity 6000.0.85f1 Managed/NetStandard
references, real `System.Runtime.CompilerServices.Unsafe.dll`, and helper
overrides from branches agent-25/33/34/36/37 on top of owner newpass7:

- Baseline integrated tree (no agent-16 fixes): 16,988 errors / 280 files
  (`MassageState` 15, `MassageLevelEffects` 16, `TMP_TextEventHandler` 17).
- After agent-16 partial overrides + fetched helper overrides: 16,739 errors /
  246 files; all three delivered files report 0 errors and 0 recovery markers
  (`//IL_`, `NoteDecompilerIssue`, `Method not found`).
- `ilspycmd 11.3.0.10298 -il` produced `C:\taming\work\il\Assembly-CSharp.il`
  (27,208,982 bytes) from the recovered DLL for method-level evidence.

Unity 6000.0.85f1 editor import/compile and console runtime are PENDING (no
Unity editor on this host); Roslyn compile evidence only.

## Handoff / Next steps

- Owner agent-59 can cherry-pick these 3 overrides now. Remaining 7 claimed
  files are being repaired from the same IL dump; follow-up commit will update
  this report and manifest.
- Note for integrator: `MassageState.cs` uses the public
  `MassageProgress.GetLevel(part)` wrapper because `MassageProgress.Find` is
  private in both baseline and agent-25's override; this avoids CS0122 and is
  semantically identical.
