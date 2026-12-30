# tam02 — Assembly-CSharp IL-recovery helper report (agent-8)

## Summary

HELPER slice on branch `agent-8/help-tam02`. Delivered **1 full-file IL-reconstructed override**:
`taming/overrides/Assets/Scripts/Assembly-CSharp/SoundManager.cs` + `taming/overrides/MANIFEST.agent-8.json`
+ `taming/tam02/helpers/agent-8/compile_evidence.json`.

`SoundManager.cs` baseline (owner checkpoint 3 integrated tree `C:\taming\integ`, NEW export run
`52768422933` / scripts `18248389564`, recovered `Assembly-CSharp.dll` sha256
`2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`): **2 Roslyn errors (CS0019 x1,
CS1510 x1) and 18 recovery markers** (5 `//IL_`, 8 `NoteDecompilerIssue`, 5 `Method not found @`, including
3 `Unmanaged memory load:` notes). After override: **0 errors / 0 markers**.

My original claim listed 12 files. While I was decoding them from IL, the other 11 were delivered first by
peers and verified clean on their branches, so I did **not** duplicate them:

- `origin/agent-37/help-tam02`: `TMPro/TMP_DigitValidator.cs`, `TMPro/Examples/TMP_ExampleScript_01.cs`,
  `MSGInfoController.cs`, `LockerMiniGame/LockerTexts.cs`, `TMPro/Examples/TMPro_InstructionOverlay.cs`,
  `MassageStateManager.cs`.
- `origin/agent-21/help-tam02`: `Reception/Controllers/LangManager.cs`, `Reception/Controllers/OutfitTurnEffects.cs`,
  `Reception/UI/HoverHintIcon.cs`, `LockerMiniGame/HintBubble.cs`, `OpeningManager.cs`.

Only `SoundManager.cs` had no override in any pushed branch or owner checkpoint 3 at delivery time.

## Findings

`SoundManager` IL (`C:\taming\work\SoundManager.il`, `ilspycmd 11.3.0.10298 -il`) shows:

- `Start`: reads `PlayerPrefs.GetFloat("BGM"|"SE"|"Voice", 0.5f)` and assigns to `bgmVolume`, `BGM.volume`,
  `SE.volume`, `Voice.volume` (junk `if ((nint)0 == 0) _ = 1;` NoteDecompilerIssue block in raw is a
  decompiler artifact, not game logic).
- `Update`: returns when `BGM == null`; if `Voice != null && Voice.isPlaying` target=0.5f, speed=3.3333333f else
  target=1f, speed=1.25f; `step = Time.unscaledDeltaTime * speed`; `Mathf.MoveTowards(duck, target, step)`;
  `BGM.volume = duck * bgmVolume * bgmFade`. The Cpp2IL-decompiled `num6 & 0`, `Unsafe.As<object, UIntPtr>`
  pointer comparison and `NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]")` are the corrupted form
  of `MoveTowards` (delta, abs, snap-vs-move branches are all present in IL).
- `SetBgmVolume`: `bgmVolume = volume; BGM.volume = volume * duck * bgmFade;`. `SetSeVolume`/`SetVoiceVolume`
  assign `SE.volume`/`Voice.volume`.
- `PlayBGM(int)`: bounds check `index >= 0 && index < bgmClips.Length` then `BGM.clip = bgmClips[index]; BGM.Play();`.
  `PlayBGM(AudioClip)`: `BGM.clip = newClip; BGM.Play();`.
- `PlaySE(int)`: bounds check against `seClips.Length` then `SE.clip = seClips[index]; SE.Play();`.
- `PlayComputerBGM`: `if (bgmClips.Length > 7) { BGM.clip = bgmClips[7]; BGM.Play(); }` (IL has `cgt` against 7,
  then reloads `bgmClips` into a local before the dropped `set_clip` call).
- `PlayLobbyBGM`: `index = (DataManager.instance.nowPlayer._shopState == 2) ? 1 : 2`; if `index < bgmClips.Length`
  then `BGM.clip = bgmClips[index]; BGM.Play();`. IL comparison is `(_shopState - 2) == 0` with
  `(flag ? 0 : 1) + 1` yielding 1 when equal, else 2.
- `OnConfirmButtonClick`: `PlayerPrefs.SetFloat("BGM", bgmVolume)`; then SE/Voice current volumes;
  `PlayerPrefs.Save()`.
- `StopBGM`/`PauseBGM`/`ResumeBGM`: `BGM.Stop()`/`Pause()`/`UnPause()`.

### Hypotheses / IL loss (explicit)

1. Missing call target `@181B31120` in `PlayBGM`, `PlaySE`, `PlayComputerBGM`, `PlayLobbyBGM` is
   `AudioSource.set_clip`; Cpp2IL dropped both the call and its clip operand. The operands are inferred from
   surrounding IL: the bounds-checked array locals (`bgmClips`/`seClips` loaded into locals immediately before
   the dropped call), the only parameter `newClip` in `PlayBGM(AudioClip)`, the computed `index` local in
   `PlayLobbyBGM`, and `Length > 7` + array reload in `PlayComputerBGM`. **Media confidence**: high for the first
   four, medium-high for the literal index `7` in `PlayComputerBGM` (the constant itself is not in the eroded IL).
2. `Update`'s `Mathf.MoveTowards` call was reconstructed from the surviving branch skeleton (`step`,
   `target - duck`, sign selection, snap when `step >= |delta|`); field semantics match Unity's
   `Mathf.MoveTowards`. Confidence high.
3. `PlayLobbyBGM` and `Update` do not add null guards for `DataManager.instance`/`nowPlayer`/`BGM` beyond what
   IL shows (no guard exists in IL); `AudioSource` assignments match IL field loads.

No files owned by other helpers/owner were edited or duplicated. No raw game assets/DLLs/binaries were committed.

## Changes

Added on `agent-8/help-tam02`:

- `taming/overrides/Assets/Scripts/Assembly-CSharp/SoundManager.cs` (fixed, 2494 bytes, sha256
  `a270482c725b4409108ae6d3afb48bf980c334640998d482265168b8f32d5888`; baseline 4152 bytes, sha256
  `76cd9dcf0d63f12d6d0a45457eff076e75f9460802fae4ce22b333c9651d52f7`, byte-identical to raw new export).
- `taming/overrides/MANIFEST.agent-8.json` (schema `tam02-slice-manifest-v1`).
- `taming/tam02/helpers/agent-8/compile_evidence.json`.
- `reports/helpers/tam02-agent-8.md` (this report).

## Verification

1. Baseline (owner cp3 integrated tree `C:\taming\integ`, raw SoundManager):
   `python C:\taming\owner\taming\tam02\compile_real.py --src C:\taming\integ --log C:\taming\work\integ_base.log --json C:\taming\work\integ_base.json`
   -> `{"rc": 1, "sources": 388, "refs": 239, "errors": 16424, "files_with_errors": 265, "files_zero_error": 123, "files_zero_error_zero_markers": 96}`.
   Baseline SoundManager diagnostics: `integ\SoundManager.cs(74,16): error CS0019` and
   `integ\SoundManager.cs(76,70): error CS1510` (2 errors); markers 18 (`//IL_` 5, `NoteDecompilerIssue` 8,
   `Method not found @` 5).
2. After replacing only `C:\taming\integ\SoundManager.cs` with the fixed override and re-running the same
   harness (`--log C:\taming\work\integ_after.log --json C:\taming\work\integ_after.json`):
   `{"rc": 1, "sources": 388, "refs": 239, "errors": 16422, "files_with_errors": 264, "files_zero_error": 124, "files_zero_error_zero_markers": 96}`.
   Delta: **-2 errors, -1 errored file**; `per_file_errors` contains no `SoundManager.cs`; `per_file_markers["SoundManager.cs"] == 0`.
3. Repo override byte-identical to compiled `C:\taming\integ\SoundManager.cs` (sha256 match, re-checked after copy);
   marker grep on the override returns 0 hits for `//IL_`, `NoteDecompilerIssue`, `Method not found`, `Cpp2IL`,
   `Unmanaged memory load:`.

## Handoff / Next steps

- Owner agent-59: merge `agent-8/help-tam02` (single new override `SoundManager.cs` + manifest/evidence/report).
  It is disjoint from `agent-21/help-tam02` (which does not contain SoundManager) and from checkpoint 3.
- Note the 11 other files originally in my claim are already delivered by `agent-21`/`agent-37`; my independent
  IL reading of them agrees with their delivered semantics. `OutfitTurnEffects.Get` jump table loss is already
  documented as unresolved in agent-21's report; no duplicate override was added here.
- Residual risk: only `PlayComputerBGM` clip index 7 is a medium-high inference (see Findings). No Unity
  Editor/player runtime execution was possible here; verification is Roslyn compile + marker scan + IL evidence.
