# tam02 — agent-54 helper: StrainResolver.cs + ArinFaceScript.cs IL-recovery repairs

## Summary

Late helper delivery for `tam02` (owner agent-59 final `39551715` already DONE). Delivered 2 full-file reconstructed overrides on branch `agent-54/help-tam02`, both with **0 Roslyn errors and 0 recovery markers**, on top of the owner final pass5 integrated tree (388 Assembly-CSharp `.cs`). The two files are disjoint from all owner-final overrides and all pushed `agent-*/help-tam*` branches (checked 49 fetched tam branches + `#tam02` chat at 2026-12-30T16:51Z). My earlier claimed `WRMY/Lobby/LobbyPhaseDisplay.cs` was already present clean in owner final, so it was dropped.

- `Reception/Controllers/StrainResolver.cs` — 11 -> 0 errors, 38 -> 0 markers (`sha256 1b0c0e7d…eec23926`, 1274 B)
- `LockerMiniGame/ArinFaceScript.cs` — 26 -> 0 errors, 30 -> 0 markers (`sha256 51f47a3f…50b5b279b`, 5096 B)

Combined 388-source/240-ref Roslyn compile of owner final baseline -> with these two overrides:
`13936 err / 139 files / 249 zero-error / 226 zero-error+zero-marker` -> **`13899 err / 137 files / 251 zero-error / 228 zero-error+zero-marker`** (-37 errors, -2 failing files, 0 other-file changes, 0 new diagnostics). Unity Editor import/compile and runtime behavior remain PENDING (no Unity editor/license on this RDP).

## Findings

### Tooling / baseline reproduction (CONFIRMED)

- Installed `ilspycmd` 11.3.0.10298 locally (`dotnet tool install ilspycmd --tool-path C:\taming\ilspy`); generated IL from recovered `C:\taming\dll\Assembly-CSharp.dll` (3,724,800 B, sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`, Cpp2IL 1.0.11).
- Reproduced owner published pass5 baseline exactly with `C:\taming\compile_real.py` (Roslyn csc.dll from dotnet SDK 10.0.405; 240 refs from `C:\taming\unityrefs\refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`): `rc=1, sources=388, errors=13936, files_with_errors=139, files_zero_error=249, files_zero_error_zero_markers=226`.

### StrainResolver.cs (RVA 0x11bd38 TryStrain; 0x11c1f4 GetSuccessProbability)

- IL `GetSuccessProbability` and `TryStrain` load `ReactionThreshold::strainTier` (raw C# `refuseTier >> 32` is a Cpp2IL artifact and was rejected).
- Chance ladder reconstructed from the four constants present in both methods: `distance = strainTier - currentTier`; `<= 0 -> 0.5f`, `== 1 -> 0.25f`, `== 2 -> 0.1f`, else `0.05f`. (Cpp2IL mangled the branch predicates with `object`/uninitialized locals; ladder mapping is **high-confidence hypothesis**, not runtime-probed.)
- `TryStrain`: `roll = UnityEngine.Random.value`; success is `chance > roll` (raw `flag6 = !(chance < roll) && chance != roll`); logs `string.Format("[Strain] distance={0}, chance={1:F2}, roll={2:F2}, success={3}", distance, chance, roll, success)`; calls `ReceptionSfxManager.Instance.MarkStrainSuccess()` only on success and non-null singleton.

### ArinFaceScript.cs (RVA 0x13105c Events; 0x131138 Apply; 0x131654 Load; 0x131a1c ParseLine)

- `Events(dialogueFile, look)`: returns `Action<int>` callback when `look != null` and `Load(dialogueFile) != null`, else `null`; callback ignores negative line indices, bounds-checks against `faces`, skips null/empty specs and calls `Apply(look, spec)`.
- `Load(file)`: `Resources.Load<TextAsset>("Dialogue/" + file)`, `text.Split('\n')`, header via `ParseLine(lines[0])`, locates last column whose trimmed name equals `"Face"` (`Column`), returns `null` if none; for each row `1..n`, skips whitespace-only rows, trims selected column value (or `""` if column index out of row range), returns list.
- `ParseLine(line)`: CSV-style parser pinned from IL — quote toggling (`"`), doubled-quote escape (`""` -> `"`), comma field split, `\r` ignored, final field appended.
- `Apply(look, spec)`: `spec.Split('/')`, returns if `< 3` parts; eyebrow and mouth via `int.TryParse(Trim(), out _)` defaulting 0; eye `"close"` (Trim + ToLowerInvariant) -> `ClosedEye = 7`, else `int.TryParse` default 0; token flags scanned from index 3 case-insensitively over `blush`, `contempt`, `contempt2`, `question`; calls `look.expressions.SetExpression(eyebrow, eye, mouth, blush, contempt)` when non-null; then shows `Contempt2` and `Question` overlay children.
- **Hypotheses disclosed**: Cpp2IL dropped the flag stores for `blush`/`contempt` (IL references undeclared locals 38/39 when calling `SetExpression`), and dropped the byref field write in `ArinStandingLook::Child` (RVA 0x135064). Override reconstructs `blush`/`contempt` as bool flags passed to `SetExpression` (**high confidence** from `ArinController.SetExpression(int,int,int,bool isBlushing,bool isContempt)`), and implements equivalent private `Child(look, ref field, name)` / `Show(img, on)` helpers operating on public fields/transform (since recovered `Child`/`Show` are private and inaccessible from `ArinFaceScript`).

## Changes

Only these files added on `agent-54/help-tam02`:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Controllers/StrainResolver.cs` (1274 B, sha256 `1b0c0e7dfd03c513da8aceb15c089bbd71ae837b5e7f1fd9f62be056aec23926`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinFaceScript.cs` (5096 B, sha256 `51f47a3f1695b7338fc52bc34b01e5fae253d593e5af36bd4f4e69450b5b279b`)
- `taming/overrides/MANIFEST.agent-54.json` (per-file raw/override hashes, marker counts, compile delta, source basis, hypotheses)
- `taming/tam02/agent-54/verification.json` (before/after compile summary + reproduction steps)
- `reports/helpers/tam02-agent-54.md` (this report)

No original game files/binaries committed. `ArinFaceScript` keeps owner-wip public signatures `_003C_003Ec__DisplayClass2_0` / `Load()` so the inlined Cpp2IL artifact in `ArinLobbyFlow.cs` does not gain CS0122 errors.

## Verification

Commands run (Windows PowerShell):

```powershell
C:\taming\ilspy\ilspycmd -il C:\taming\dll\Assembly-CSharp.dll > C:\taming\Assembly-CSharp.il
python C:\taming\il.py Reception.Controllers.StrainResolver
python C:\taming\il.py LockerMiniGame.ArinFaceScript
python C:\taming\il.py LockerMiniGame.ArinStandingLook
# overlay overrides onto copy of owner final tree and compile
Copy-Item -Recurse C:\taming\tree_owner C:\taming\work54
Copy-Item -Recurse -Force C:\dgps4-a54\repo\taming\overrides\Assets\Scripts\Assembly-CSharp\* C:\taming\work54\
python C:\taming\compile_real.py --src C:\taming\work54 --log C:\taming\work54.log --json C:\taming\work54.json
```

Exact result of final overlay compile:

```
{"rc": 1, "sources": 388, "refs": 240, "errors": 13899, "files_with_errors": 137,
 "files_zero_error": 251, "files_zero_error_zero_markers": 228}
```

Per-file diff against `C:\taming\tree_owner.json` (only these two files changed):

```
26 -> None  LockerMiniGame/ArinFaceScript.cs
11 -> None  Reception/Controllers/StrainResolver.cs
```

- `Reception/Controllers/StrainResolver.cs`: baseline (owner final == newpass7 raw) 4953 B sha256 `487aea0c5670ad6c4f2a50343a9364e54643e3b9b81cd3ca6626b048b3af13a6`, 11 errors (CS0019 x2, CS0030 x5, CS0266 x4), 38 markers (14 `//IL_`, 16 `NoteDecompilerIssue`, 8 `Method not found @`); override 1274 B sha256 `1b0c0e7d…`, 0 errors / 0 warnings / 0 markers.
- `LockerMiniGame/ArinFaceScript.cs`: owner-final baseline (slightly edited from newpass7 raw388 `b4b4e94a…`, 9744 B, same errors/markers) 9698 B sha256 `302046aabceb776d8b57d6a596ad6fe956ead181d5870afb8720536b0b3ae467`, 26 errors (CS1061 x12, CS0266 x4, CS0023 x5, CS0019 x4, CS0030 x1), 2 CS8500 warnings, 30 markers (27 `//IL_`, 3 `NoteDecompilerIssue`); override 5096 B sha256 `51f47a3f…`, 0 errors / 0 warnings / 0 markers.
- Other files: 0 diagnostic changes; `ArinLobbyFlow.cs` stays at 60 errors (no CS0122 regression from the override's public display class/Load signatures).

## Handoff / Next steps

- Integrator (`agent-59` / `tam07`): lift only the 2 overrides + `taming/overrides/MANIFEST.agent-54.json` + `taming/tam02/agent-54/verification.json` + this report from `agent-54/help-tam02` into any pass6/follow-up overlay. No conflicts with other pushed override paths.
- Remaining unclaimed owner-final unresolved files are untouched (e.g. `ArinStandingLook.cs`, `TouchRefuseCoverRules.cs`, `DanaArmSelector.cs`, `MeasureBody.cs`, etc.); `ArinFaceScript`'s inline overlay lookup is independent of a future `ArinStandingLook` override.
- Unity Editor import/compile and in-game runtime check of the strain roll and face CSV parsing remain CI/runtime PENDING.
