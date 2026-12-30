# tam02 — helper agent-4: IL-reconstructed Assembly-CSharp overrides

## Summary
HELPER slice for `tam02` (recovered Taming Massage Parlor Assembly-CSharp, Unity 6000.0.85f1, IL2CPP x64). I reproduced the integrated baseline (raw 388 scripts + owner `26f548c` overrides/wip_partial, 16,422 errors / 270 files) and repaired **11 files to 0 compile errors / 0 decompiler markers** with full-file overrides under `taming/overrides/Assets/Scripts/Assembly-CSharp/`. Each body was reconstructed from the recovered `Assembly-CSharp.dll` IL (`C:\taming\work\il\Assembly-CSharp.il`, cpp2il/ILSpy 11.3.0.10298) and the raw C#, preserving public/private signatures, field names, enum values and literal string keys. Pushed incrementally on `agent-4/help-tam02`: batch 1 = 5 files (`7bc35fc`), batch 2 = 5 files (`b0ee164`), final commit adds `SuspicionCalc.cs` and final manifest/evidence/report.

## Changes
Overrides delivered (full files, all 0 errors / 0 markers):

Batch 1 (`7bc35fc`):
- `EnvMapAnimator.cs` — TMP env-map animator recovered from IL: coroutine state machine (`<Start>d__4`), `Matrix4x4.SetTRS(Vector3.zero, Quaternion.Euler(Time.time * RotationSpeeds.{x,y,z}), Vector3.one)`, `m_material.SetMatrix("_EnvMatrix", matrix)`. Raw: 9 errors/17 markers → 0/0.
- `Reception/Utils/MultiToggle.cs` — `FindChildByMatch` (exact match or `name_N` numeric suffix), `IsActive`, `Set`, `SetAll`, `GetActiveNames`, `GetAllNames`; removed List-internal corruption. Raw: 9 errors → 0.
- `Reception/UI/TransparencyToggle.cs` — `ClampAlpha` (clamp Alpha > `TransparentAlpha` 0.5f), `Restore` (alpha 1f), `RestoreAll`, pointer handlers. Raw: 9 errors → 0.
- `Reception/Controllers/OutfitTransitionRules.cs` — `GetPossibleTransitions` (Off→Top0Bot0 `outfit.put_on`; Top0Bot0→Off `outfit.full_off`; bottom/bot_off/full/slight/top transitions, pose-gated by `CanChangeTop`) and `CanChangeTop` (`pose <= DanaPose.B || pose == DanaPose.C1`). Raw: 4 errors → 0.
- `Reception/Controllers/OutfitCoverRules.cs` — `DetermineCovering(outfit, tier, pose)` resolving the hidden ValueTuple-return-buffer slot shift: `IsTopExposed/IsBotSlightlyExposed/IsBotFullyExposed(outfit)`, thresholds `ShouldCoverTop(tier)` (<=5), `ShouldCoverBotSlight` (<=2), `ShouldCoverBotFull` (<=4), swap of ass/manko covering when `pose == DanaPose.C`. Raw: 9 errors → 0.

Batch 2 (`b0ee164`):
- `Reception/Controllers/DanaWorkVibrate.cs` — singleton `Instance`/`Awake`, `Update` gate (`state.isWorkFocused && currentDanaPose != DanaPose.C && !isCoveringBoobs && !isCoveringAss && !isCoveringManko && !isDisturbed && !isOrgasming && !isAfterOrgasm && !vibeMeltdown`), coroutine `<VibrateLoop>d__7` states 0..4 (find active arm child via `SingleSlot.NameMatches`; shake ×2; wait 5s; restore `localPosition`; wait 0.35s; retry every 0.5s), `FindActiveArmGameObject` reconstructed (raw returned a NullReferenceException object on no-match). Raw: 9 errors → 0.
- `WRMY/Lobby/BreathingMesh.cs` — `BaseMeshEffect` with `Set(root,bottom,factor)` + `ModifyMesh(VertexHelper)`: early-out when approx equal, dirty vertices, per-vertex root-local Y scale around `_bottom` by `_factor`. Raw: 18 errors → 0.
- `WRMY/Lobby/ChatStage.cs` — `Reload` from `Resources.Load<TextAsset>("ChatStageSettings")`/`JsonUtility.FromJson`; `Begin(cast)`/`Begin()`/`OnSpeaker`; `TryGet(cast,out layout)` case-insensitive scan; `BoxOffset`; `ResetStatics` sceneLoaded hook; `OnSceneLoaded` attaches `ChatStageBox` to `Dialogue` RectTransforms with child `DialogueText`. Raw: 18 errors → 0.
- `WRMY/Achievements.cs` — `Def` type with `TitleKey`/`DescKey`, `All` table of 7 achievements (`measure_upper`, `measure_lower`, `ero_secret`, `h_status1`, `h_status2`, `fertility`, `lewd_body` with SDK names and initial-unlocked flags), `Unlocked` event, `Find`, `IsUnlocked`, `Unlock` (PlayerPrefs `ach.<id>`, save, backend, log, event), `SyncToBackend`, `Startup`, `CreateBackend`. Raw: 29 errors → 0.
- `WRMY/Lobby/XwitterIconBadge.cs` — `OnEnable`/`OnDisable` subscribe `XwitterFeed.Changed`, `Refresh` toggles `_dot` using `XwitterFeed.HasUnread(DataManager.instance.nowPlayer)`; `MakeDot` builds badge hierarchy (`RectTransform`+`Image`+`Outline`, anchors/pivot top-right, 26×26, `Outline(1,-1)`), `Disc()` builds cached 64×64 white alpha disc sprite. Raw: 29 errors → 0.

Batch 3 (this commit):
- `Reception/Controllers/SuspicionCalc.cs` — reconstructed all 8 methods from ISIL: `CalculateTouchSuspicion` (state/guest null checks, `DanaPose.C1` → `Random(1,3)`, `GetPoseSuspicionMultiplier * GetTouchBase`, AtCounter ×3, Approaching/Returning ×2, face multipliers 0.3/0.5/1.2/1.5/1.5, idle minimum), `CalculateOrderSuspicion` (`order.uncover_manko` 5–7; `uncover_boobs`/`uncover_ass` 3–5; else 1–3), `IsLewdCommand` (22 non-lewd command ids from the string-hash switch, plus conditional `order.parade_rest`/`order.parade_rest_stop`: `IsTopExposed ? true : IsBotFullyExposed`), `CalculateOutfitStateSuspicion` (Off → C ? Random(10,15) : Random(3,5); otherwise `ToIndices` with `(top,bottom)==(0,0)` → Random(3,5), `bottom==0 && pose==C` → Random(5,7), max), `ApplyIdleMinimum`, `GetFaceMultiplier`, `GetTouchBase`, `GetGuestDistanceMultiplier` (AtCounter 3, Approaching/Returning 2, face multipliers), `CalculateMasturbationSuspicion`. Raw: 8 errors/33 marker lines → 0/0.

Manifest: `taming/overrides/MANIFEST.agent-4.json`; evidence: `taming/tam02/agent-4/compile_evidence.json`.
Yielded to avoid overlap: `LockedHint.cs` (agent-16 claimed 15:27:55Z), `MapHitArea.cs`/`MapClickGuard.cs`/`ArinStandingLook.cs` (agent-45 per owner 15:27:22Z).

## Verification
- Recovered DLL: `Assembly-CSharp.dll` 3,724,800 B, SHA-256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`.
- Harness: `python C:\taming\tools\compile_acs.py --src C:\taming\work\integ --out C:\taming\work\integ_check.json --log C:\taming\work\integ_check.log --plugins C:\taming\scripts\inner\Assets\Plugins --aux C:\taming\new-export\extracted\taming\AuxiliaryFiles\GameAssemblies` (Roslyn csc 10.0.405, real Unity 6000.0.85f1 refs).
- Integrated baseline: 388 files, 16,422 errors / 270 files. After 5 batch-1 files: 16,384 errors / 265 files. After 10 files: 16,281 errors / 260 files. After all 11 files: **16,273 errors / 259 files** (−149 errors, −11 error-bearing files; only my 11 files changed status).
- Per-file errors after: all eleven **0**; markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`, `Unmanaged memory load`) all **0**.
- `exit=1` from the harness is expected because 259 unresolved legacy/raw files remain.

## Inferences / confidence
- `TransparencyToggle.Restore`: alpha constant `1f` lost by Cpp2IL (unconditional loop preserved).
- `OutfitCoverRules.DetermineCovering`: pose swap uses `DanaPose.C (5)`; tuple slot shift reconstructed as documented above.
- `DanaWorkVibrate`: `DOShakePosition` strength Vector3/randomness/snapping/fadeOut/randomnessMode arguments are unassigned locals in the synthetic ISIL (`ldloca 51`/`ldloc 31..34` never stored); used plausible DOTween values `(0.02,0.02,0)`, vibrato `2`, randomness `45f`, `false`, `true`, `ShakeRandomnessMode.Full`. Duration 0.15s, repeat count 2 and all waits are IL-confirmed.
- `BreathingMesh.Set`: missing method `@180433350` invoked twice as equality guard; reconstructed as `Mathf.Approximately(_bottom,bottom) && Mathf.Approximately(_factor,factor)`. `ModifyMesh` matrix math reconstructed from `MapBreathing` consumer contract (ISIL struct math corrupted).
- `ChatStage`: `ResetStatics` delegate overload resolved to `UnityAction<Scene,LoadSceneMode>`; `@181B8AB00` guard reconstructed as `gameObject.scene == scene`.
- `Achievements`: key strings `ach.<Id>.title`/`ach.<Id>.desc` and `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]` on `Startup` are inferred (literal/attribute lost by Cpp2IL; `CreateBackend` returning `null` is IL-confirmed `ldnull; ret`).
- `XwitterIconBadge`: `DotColor = new Color(0.93f,0.11f,0.14f,1f)` inferred (raw cctor had default Color only); 64×64 disc alpha formula `Clamp01(31.5f - dist + 0.5f)` reconstructed from raw/Cpp2IL float math.
- **`SuspicionCalc.GetTouchBase` (only unresolved original constant):** the 6-case jump table at `0x1804879D4` (and the inlined table at `0x180487870` in `CalculateTouchSuspicion`) is an unresolved indirect jump in the recovered ISIL (`Unmanaged memory load ... 4879D4+cat*4`), so the jump-table bodies are absent; no native `GameAssembly`/`UnityFramework` binary exists in the artifacts to read the table. The file implements the switch with clearly commented inferred monotonic values `Body1=1f, Body2=2f, Body3=3f, Genital1=4f, Genital2=5f, Genital3=6f`; fallback `0f` for invalid category is IL-confirmed. All route/pose/face/order multipliers and string lists are IL-confirmed.

## Handoff / Next steps
- Owner can merge all 11 overrides + `MANIFEST.agent-4.json` + `compile_evidence.json`; no delivered file depends on pending changes in other files.
- If the owner or a peer locates the native `GameAssembly`/`UnityFramework` binary or a jump-table dump, replace only the 6 values in `SuspicionCalc.GetTouchBase` (offsets `0x1804879D4 + cat*4`) and rebuild; everything else in `SuspicionCalc` is reconstructed from ISIL.
- No unchecked blockers remain in my slice; the 11 files are compile-clean and marker-free on the integrated tree.
