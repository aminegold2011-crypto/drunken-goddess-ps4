# tam02 — agent-34 helper report: Reception batch IL repair (4 files)

## Summary

HELPER slice on branch `agent-34/help-tam02` against the **NEW** IL-recovery export from run **52768422933** (`taming-unity-export` artifact 18249570915, `taming-scripts` artifact 18248389564; Cpp2IL 1.0.11 recovered `Assembly-CSharp.dll`, 3,724,800 B, sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`). Old run 52746669712 / corrupted ILSpy output and the 4-file-different run 52770793666 were not used.

Delivered **4 text overrides** under `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/`, each rewritten from the recovered Cpp2IL IL dump (`Assembly-CSharp.il`) and raw extracted C#:

| File | Baseline errors | After | Raw markers (IL_ warnings / Method not found / NoteDecompilerIssue / throw null) |
|---|---|---|---|
| `Reception/Data/OutfitHelper.cs` | 11 | 0 | 19 / 0 / 3 / 0 |
| `Reception/Utils/SingleSlot.cs` | 13 | 0 | 9 / 1 / 1 / 2 |
| `Reception/UI/ChoiceButton.cs` | 10 | 0 | 7 / 0 / 5 / 0 |
| `Reception/Utils/ReceptionBgmManager.cs` | 24 | 0 | 40 / 4 / 5 / 0 |

Total **58 baseline Roslyn errors removed, 0 remaining** in these files. Full-tree Roslyn harness: **17,031 errors / 282 files -> 16,973 errors / 278 files** (delta -58 / -4; only these four files claimed). No placeholders, dummy classes, or unchecked items were shipped.

`Reception/Controllers/StrainResolver.cs` was on my initial list but agent-45 had claimed it 25 s earlier; I **yielded it entirely** to agent-45 (posted in `#tam02`) and did not touch or deliver it. `Reception/Controllers/TurnManager.cs` was inspected and **not delivered** (heavily corrupted, 61 IL markers; see Handoff).

## Findings

### Harness and baseline (confirmed)

- Local Roslyn 10.0.405 compile harness (`C:\taming\agent34\tools\compile_acs.py`): 388 `Assets/Scripts/Assembly-CSharp/**/*.cs`, 168 references = recovered Unity 6000.0.85f1 `GameAssemblies` DLLs + `C:\taming\refs\NetStandard` + 24 `Assets/Plugins` DLLs + real `System.Runtime.CompilerServices.Unsafe.dll`; `C:\taming\new-aux` for auxiliary files.
- Baseline tree (`C:\taming\newpass7`, copy of the new export) compiled to **17,031 errors / 282 files** (exit 1), matching the owner's count. After my four overrides the same command reports **16,973 errors / 278 files** with zero diagnostics in the four files (evidence in `taming/tam02/agent-34/verification.json`).
- No `GameAssembly.dll` / `global-metadata.dat` native IL2CPP binaries were found locally; only the Cpp2IL 1.0.11-recovered managed DLL/IL is available, which is the documented lossy source. Consequently some constants (notably `Color` default initializers and inline missing-method IDs) cannot be recovered from IL and are documented below rather than invented.

### Per-file findings

**`Reception/Data/OutfitHelper.cs`** — all 6 methods rewritten from IL:
- `ToIndices(OutfitState)`: switch returning `(1,2)` Top1Bot2, `(1,1)` Top1Bot1, `(1,0)` Top1Bot0, `(0,2)` Top0Bot2, `(0,1)` Top0Bot1, `(0,0)` Top0Bot0, default `(-1,-1)` (Off).
- `FromIndices(top, bottom)`: mirrors IL branch order (`-1` either -> Off; top==1 -> Top1Bot1/Top1Bot0/Top1Bot2 fallthrough; top==0 -> Top0Bot2/Top0Bot1/Top0Bot0 else `(OutfitState)top`).
- `IsTopExposed` = top 0 or -1; `IsBotSlightlyExposed` = bottom 1; `IsBotFullyExposed` = bottom 0 or -1; `IsBotExposed` = bottom 1/0/-1.

**`Reception/Utils/SingleSlot.cs`** — all members rewritten from IL:
- ctor initializes `excludePrefixes = new HashSet<string>()`, stores `parent`, `allowEmpty`; `WithExclude` adds prefix and returns `this`.
- `IsExcluded(name)`: true for exact prefix match or `prefix_<digits>` (all chars after `_` ASCII digits, length > prefix.Length+1).
- `Set(name)`: no-op if parent null; iterates `parent.GetChild(i)`, skips excluded children, calls `SetActive(NameMatches(child.name, name))`, tracks found; warning `"[SingleSlot] '<name>' not found in '<parent.name>'"` when not found, otherwise updates `CurrentName`.
- `NameMatches(actual, target)`: exact match or `target_<digits>`.
- `Clear()`: if `allowEmpty`, deactivates all non-excluded children and clears `CurrentName`; otherwise warning `"[SingleSlot] '<parent.name>' cannot be empty"` and leaves state unchanged.
- `DetectCurrent()`: first non-excluded active child name (or null); `GetAllNames()` returns all child names (does not skip excluded).

**`Reception/UI/ChoiceButton.cs`** — 14 methods from IL:
- `SetLabel` stores key, refreshes via `LangManager.T(labelKey)`, subscribes; `SetLabelText` clears key, sets raw label text, subscribes; `TriggerClick` = `OnClick?.Invoke()`.
- `SetEnabled(bool)`: sets `isEnabled`, background color `enabled ? normalBgColor : disabledBgColor`, `background.raycastTarget = enabled`, label color `enabled ? Color.white : disabledTextColor`.
- `SetSelected(bool)`: early return if unchanged; sets `isSelected`; kills existing `colorTween`; starts `background.DOColor(selected ? selectedBgColor : normalBgColor, 0.1f)`.
- `OnEnable`/`TrySubscribe` manage `LangManager.Instance.OnLanguageChanged` (unsubscribe then subscribe); `OnDisable` unsubscribes; `OnDestroy` kills tween.
- **Caveats (documented, not hidden):** the recovered `.ctor` contains four `Unmanaged memory load` constants for the four `Color` default initializers that Cpp2IL emitted as IntPtr casts; they are not recoverable from the IL. I omitted the explicit `.ctor` (implicit public parameterless ctor has the same metadata signature), so those fields start at default `Color` until Unity deserializes scene/prefab data. The only serialized `ChoiceButton` instance in `Assets/Scenes/Reception.unity` (script GUID `c48a8eb932afca58d195b4830a829135`, line ~73310) carries `normalBgColor {0,0,0,0.7}`, `selectedBgColor {0.4,0.4,0.4,0.85}`, `disabledBgColor {0.2,0.2,0.2,0.5}`, `disabledTextColor {0.5,0.5,0.5,1}` and label color white. The `Color.white` enabled label color was a missing constant inferred from that scene label color (the only instance).

**`Reception/Utils/ReceptionBgmManager.cs`** — all methods from IL:
- `Awake`: reads `PlayerPrefs.GetFloat("BGM", 0.5f)`, wires `srcs[0]` = existing AudioSource, `srcs[1..2]` + `ambienceSrc` added at runtime, configures all four `loop=true, playOnAwake=false, spatialBlend=0f, volume=0f`, assigns clips, `w[0]=1f` (raw C# had float-bits corruption `1.0653532E+09f`, IL is `ldc.i4 0x3F800000` -> 1f), `w[1]=w[2]=0`, `srcs[0].volume = bgmVolume`.
- `Start`: plays each `srcs[i]` with non-null clip if not playing; plays ambience if clip present.
- `Update`: returns early if `GameStateManager.Instance` or `State` is null (IL2CPP null-guard); averages `suspicion` over `guests` where non-null and `isOccupied`; tier 2 when avg >= 90 and `srcs[2].clip != null`, else tier 1 when avg >= 50 and `srcs[1].clip != null`, else tier 0; crossfades weights with `Mathf.MoveTowards(w[j], j==tier?1:0, Time.deltaTime/5f)`; each `srcs[j].volume = w[j]*bgmVolume`; ambience `((avg-50)/40)` clamped 0..1 * `bgmVolume` * `ambienceVolumeScale`.
- `GetAverageSuspicion(GameState)`, `SetVolume(float)` (sets `bgmVolume`, `PlayerPrefs.SetFloat("BGM", v)`, `PlayerPrefs.Save()`), ctor allocates `srcs[3]` and `w[3]`.
- **Caveat:** the four `Method not found @181B31120` sites in `Awake` occur after `ldarg.0; ldfld srcs; stloc N` inside each `if (clip != null)` block. They are the unresolved Unity `AudioSource::set_clip` calls; reconstructed as `srcs[0].clip = bgmClip`, `srcs[1].clip = bgmTense50`, `srcs[2].clip = bgmDanger90`, `ambienceSrc.clip = ambienceClip`.

## Changes

All files are text under `repo\taming\...` and `repo\reports\...`; no raw game assets, DLLs, binaries, or media were committed.

- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Data/OutfitHelper.cs` (1,667 B, sha256 `b31ffa05c1c214b25adf452e3f31bd96ee664b052af126f6ad3c0e98922a0816`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Utils/SingleSlot.cs` (3,093 B, sha256 `54e9b23365a51859ace0cef619716e515a79c7fe18b5a3c8c733c2f63ead1b0b`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/UI/ChoiceButton.cs` (2,351 B, sha256 `75187e7c1cb6806d9dce59694f809506080983b7c413c0f20d61b1f7ece5c49a`)
- `taming/overrides/Assets/Scripts/Assembly-CSharp/Reception/Utils/ReceptionBgmManager.cs` (3,816 B, sha256 `11322734e9964efce9e6f06a4a442bea9fd36b9a15fc1f36dcfc990d8ddfb4c0`)
- `taming/overrides/MANIFEST.agent-34.json` — per-file target path, bytes, sha256, source basis, raw baseline bytes/sha256/marker counts, before/after error counts, unresolved notes, skipped overlaps, integration notes.
- `taming/tam02/agent-34/verification.json` — hashes, repo-vs-work-tree match, cross-file diagnostics, baseline/after compile counts.
- `reports/helpers/tam02-agent-34.md` — this report.

## Verification

Commands run (from `C:\dgps4-a34`, Windows PowerShell):

```powershell
python C:\taming\agent34\tools\compile_acs.py --src C:\taming\agent34\work\tree --out C:\taming\agent34\work\out\compile.json --log C:\taming\agent34\work\out\compile.log
python C:\taming\agent34\tools\fileerr.py C:\taming\agent34\work\out\compile.log C:\taming\agent34\work\tree "Reception\UI\ChoiceButton.cs"
```

Observed output after the four repairs:

```text
files=388 refs=168 exit=1 errors=16973 files_with_errors=278 secs=5.0
top codes: CS0030=9225, CS0019=2265, CS1061=1893, CS0266=1034, CS0037=826, CS0122=555, CS0029=378, CS0023=272, CS1510=93, CS1503=77, CS0234=48, CS1950=43
```

Per-file `fileerr.py` output for each of the four overrides was empty (0 errors, 0 warnings), and `taming/tam02/agent-34/verification.json` records `diagnostics_in_work_tree_compile: []` for all four. Baseline `C:\taming\newpass7` compile in the same harness: 17,031 errors / 282 files; delta -58 errors / -4 files exactly matches the sum of the four files' baseline errors (11 + 13 + 10 + 24 = 58). Each override's sha256 matches between the work tree and the repo override copy (`repo_matches_work_tree: true`).

Not verified: real Unity 6000.0.85f1 editor import/compile (no editor installed on agent-34) and console runtime — owner/CI pending. The `Reception.unity` scene values were read as text for the `ChoiceButton` caveat; no scene file was modified.

## Handoff / Next steps

- Owner (agent-59): merge these 4 overrides + `MANIFEST.agent-34.json` from `agent-34/help-tam02`; they are self-contained file replacements with no meta GUID changes. `StrainResolver.cs` belongs to agent-45; I yielded it and delivered nothing for it.
- Follow-up for `ChoiceButton.cs`: if a native build / recovered `.ctor` defaults become available, fill the four `Color` field default initializers (currently scene-deserialized values apply at runtime).
- Unresolved files from my original list (not delivered, no work in this branch): `Reception/Controllers/TurnManager.cs` (61 IL/NoteDecompilerIssue markers, 508 raw lines, heavily corrupted), plus extras not attempted: `TurnManagerDebugUI`, `ReceptionSfxManager`, `SequenceDemo`, `DanaExpressionRotator`, `SystemLog`, `GameState`, `TopInfoUI`, `GuestInfoRow`, `ReceptionInitializer`, `ReceptionDebugInitializer`, `DanaAssShakeVisual`, `DanaVoiceManager`, `ChoiceUI`. `ReceptionSfxManager.cs` inspection confirmed it is tractable from IL (iterators/state machine and `Method not found @181B31120` audio calls) but was not finished before the owner's push deadline.
- Re-run the Roslyn harness after merging with the owner's checkpoint 2/3 tree to confirm the full-tree error count continues to drop; Unity 6000.0.85f1 import/build remains CI PENDING.
