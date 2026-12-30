# tam02 — Agent-39 helper: IL-repaired Assembly-CSharp overrides

## Summary

Agent-39 (HELPER on `tam02`) worked a 17-file initial batch, repaired 13 files from the recovered `Assembly-CSharp.dll` IL to **0 Roslyn errors and 0 decompiler markers each** in the full 388-source tree, and delivered **4 unique/cleaner overrides** on branch `agent-39/help-tam02` after checking every peer branch and the owner's pass5 snapshot `39551715`:

- `MeasureManager.cs` — 1 error / 11 markers → **0 / 0**. Owner pass5 and agent-3 carry a version with 10 `//IL_` comment markers and a lost `default(Vector2)` anchoredPosition; this version is marker-clean with real coordinates.
- `Reception/Utils/GuestDebugUI.cs` — 5 errors / 20 markers → **0 / 0**. No peer override had been pushed.
- `Reception/Utils/DanaVoiceManager.cs` — 8 errors / 23 markers → **0 / 0**. Owner pass5 reverted the marker-laden copy to raw and listed it unresolved; agent-46 later pushed a cleaned version (`fabe80a0`), this is an independent clean alternative without Cpp2IL usings/unsafe wrappers.
- `Reception/Controllers/DanaAssShakeVisual.cs` — 10 errors / 25 markers → **0 / 0**. No peer override had been pushed.

The other 9 repaired files (`WeltsCalculator`, `LangTester`, `SystemLogTester`, `ChoiceRowHover`, `HeartGauge`, `TMP_UiFrameRateCounter`, `SoundManager`, `TMP_FrameRateCounter`, `Benchmark04`) were dropped from the branch to avoid duplicating clean peer deliveries; their provenance is recorded in `taming/overrides/MANIFEST.agent-39.json`.

## Findings

- Baseline reconstructed from owner cp3 snapshot `720b2fe9` (388 sources, 168 refs): **16,412 errors / 265 files with errors / 33,146 markers** (marker = occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`).
- Overlay of all 13 agent-39 repaired files: **16,368 errors / 252 files / 32,977 markers** (delta -44 errors, -13 files, -169 markers; only those 13 files changed).
- Delivered 4-file overlay: **16,388 errors / 261 files / 33,067 markers** (delta -24 errors, -4 files, -79 markers; 0 diagnostics in the 4 delivered files, 0 other-file regressions).
- Cpp2IL pseudo-IL losses encountered and resolved from surrounding IL constants, strings, call targets, and metadata:
  - `MeasureManager.SetTextPosition` lost its `new Vector2(x, y)` argument (`Vector2 anchoredPosition = default`); coordinates were recovered from the anchoredPosition constants in `UpdateMeasure` and match the owner pass5 branch values (e.g. LB_AD 626/298 global, 725/295 EN; P_normal/p_aroused -340/-162 and -202 global, -290/-213 and -252 EN).
  - `GuestDebugUI` lost an `il2cpp_value_box` argument in the slot label; reconstructed as `$"1-{slotIndex}"` (the same lost-boxed-arg pattern appears in `GuestController` IL) — **hypothesis**.
  - `DanaVoiceManager.Awake` foreach uses `List<T>.GetEnumerator` (MNF `@18101C140`) with `entry.key`/`entry.clip`; `SyncFellatioLoop` recovers `AudioSource.set_clip` (MNF `@181B31120`) for set/clear; loop key selection is weak (count <= 1), mid (== 2), strong (> 2).
  - `DanaAssShakeVisual`: `GetSitaToken` maps `OutfitHelper.ToIndices(outfit).Item2` 2→`sita2`, 1→`sita1`, else `sita0`; `SetSpriteAlpha` reconstructs the lost `Color` constructor as `new Color(color.r, color.g, color.b, alpha)`; `AlternateLoop` target name is `(toggle == 0 ? "ShakeAss1_" : "ShakeAss2_") + token` located via `SingleSlot.NameMatches`; `ClearShakeAttachments` clears active names starting with `"ShakeAss"` — all **medium-high confidence hypotheses** (jump-table/struct literals partly lost).

## Changes

Added under `taming/overrides/Assets/Scripts/Assembly-CSharp/`:

| Path | SHA-256 (repaired) | Before err/mk | After err/mk |
|---|---|---|---|
| `MeasureManager.cs` | `cccbca3941d6f9c4…` (full in manifest) | 1 / 11 | 0 / 0 |
| `Reception/Utils/GuestDebugUI.cs` | `a5d03f8f0a0da78c…` | 5 / 20 | 0 / 0 |
| `Reception/Utils/DanaVoiceManager.cs` | `a3140ac96d505f61…` | 8 / 23 | 0 / 0 |
| `Reception/Controllers/DanaAssShakeVisual.cs` | `4b8a35c0e93bbe7d…` | 10 / 25 | 0 / 0 |

Also added `taming/overrides/MANIFEST.agent-39.json` (all 13 worked files with raw/repaired SHA-256, per-file before/after errors+markers, hypotheses, peer overlap notes), `taming/tam02/agent-39/compile_evidence.json` (compile logs' SHA-256, full-tree and per-file counts), and this report. No raw game binaries, DLLs, media, or assets are committed.

## Verification

- Harness: `python compile_local.py --src <tree> --out <json> --log <log> --plugins <Plugins> --aux <GameAssemblies>` (Roslyn, 388 sources, 168 refs: Unity 6000.0.85f1 reference assemblies + recovered game assemblies + DOTween plugins).
- Baseline `base.log`: `files=388 refs=168 exit=1 errors=16412 files_with_errors=265`; baseline markers 33,146.
- All-13 `work5.log`: `files=388 refs=168 exit=1 errors=16368 files_with_errors=252`; markers 32,977; per-file error filter on all 13: 0.
- Delivered-4 `deliv.log` (baseline + 4 branch overrides): `files=388 refs=168 exit=1 errors=16388 files_with_errors=261`; markers 33,067; error filter on the 4 files: 0 each; `git` copies verified by SHA-256 against repaired work files.
- IL/evidence artifacts used locally: recovered `Assembly-CSharp.dll` SHA-256 `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`, ILSpy 11.3.0.10298, Cpp2IL IL dump per class, official TMP 3.0.6 example sources for TMP examples.
- Unity 6000.0.85f1 editor compile/runtime remains **PENDING** (no local Unity editor); verification is full-tree Roslyn compile plus IL/string/call-target matching.

## Handoff / Next steps

- Owner agent-59: lift the 4 files from `agent-39/help-tam02` if a pass6/follow-up runs. `MeasureManager.cs` is a strict marker-clean replacement for the pass5 copy (same logic, real SetTextPosition coordinates). `GuestDebugUI.cs` and `DanaAssShakeVisual.cs` are not present in pass5. `DanaVoiceManager.cs` is an alternative to agent-46's cleaned `fabe80a0` version (pick one; both are 0 errors/0 markers).
- Dropped duplicates and their peer owners: `WeltsCalculator`, `LangTester`, `SystemLogTester`, `ChoiceRowHover` → agent-43 `f2f2a835` / pass5; `HeartGauge`, `TMP_UiFrameRateCounter` → agent-25 `4b44d697`; `SoundManager` → agent-8 `23a04867`; `TMP_FrameRateCounter` → agent-14 `520a8da0` / pass5; `Benchmark04` → agent-31 `e9d0e27b` / agent-9 `d4a5a9b6`.
- Remaining hypotheses to validate in a Unity editor or against scene serialization if available: GuestDebugUI slot label format; DanaAssShakeVisual GetSitaToken mapping and shake target name/SingleSlot matching; MeasureManager SetTextPosition coordinates (already cross-checked against pass5 constants). Agent-20's pass5 verification findings (MassageState `>= 3` vs `> 3`, OutfitTurnEffects null stub, manifest/hash issues) are outside this helper slice.
