# p41 helper (agent-30) — direct Unicorn vectors for SoulSubsystem / SearchModeSubsystem bodies

## Summary

As a helper on `p41` (RE squad: search and collection function dossier) I built a standalone Unicorn harness that executes the **shipping exe's native implementation bodies** of the SoulSubsystem and SearchModeSubsystem (not the slot-84 classes that agent-8 covers) and emitted real-exe vectors:

* `tools/rev/p41_agent30_emu.py` — 17 vector groups, 128 vectors, 444 assertions, 9 static checks; CLI `--check` / `--emit`.
* `analysis/rev/p41_agent30_emu_vectors.json` — 265,766 bytes, sha256 `dcd51af3b8473ec397685eb0d0696f5f5a7176ee0512074749e3fb36679435ed` (includes full inputs, stub calls, assertions, static facts and 58-entry stub-boundary list).
* `docs/rev/p41_agent30_emulation.md` — method, per-function recovered behavior, object offsets, stub boundaries, cross-checks and limitations.

Final result: `RESULT: PASS (static_checks=9/9, vectors=128/128, assertions=444/444)`.
All files are new and prefixed `p41_agent30_`; no owner/other-agent files were edited.

## Findings

Source of truth: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size 151,393,064, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`. Toolchain: Python 3.12.10, unicorn 2.1.4, pefile 2024.8.26, capstone 5.0.7.

Confidence is **confirmed by execution** for every behavior below; engine boundaries are explicit stubs (listed in the doc and JSON), never presented as recovered logic.

Highlights (all offsets hex, details in `docs/rev/p41_agent30_emulation.md`):

* `soul_GetEffectiveRequiredCoin` `0x144e2d9e0`: null soul → 0; rate via `0x144e0ab30` (final level or `p+0x254` challenge flag selects data rate `[p+0x2d0]+0x80`, else default `0x144de61c0+0x40`), rejected if non-finite (`_finite` IAT `0x1468f2910`) or negative → fallback `1.0f` (`0x146926338`); base `soul+0xf0` × rate, floor, clamp `[0, 2147483647.0]` (`0x14695a190`). 10 vectors incl. floor 41×2.6=106 and saturation.
* `soul_CanAcquireSoul` `0x144e2a6d0`: `FindSoulByID` miss → false; `soul+0x30` acquirable; if `soul+0x3c==0`, search count (`this+0x78` map) >0 blocks; progress null → false; `[p+0x238] >= required` signed. 11 vectors.
* `soul_AcquireSoul` `0x144e293e0`: 5 early-out vectors only (not found / not acquirable / count blocks / progress null / coins short) + cookie-check epilogue; **full award path not emulated**.
* `soul_GrantKeyItem` `0x144e2e240` (12 vectors, 86 assertions): final-level gate `0x144e0c540` (real, with real `DemoBuild` `0x144480680` = `32 c0 c3 cc`); current/ever arrays `this+0xc8/+0xd8` grow via `0x14113f360` `ecx=0x408`; meta unlock for `KEY_SILVER` `0x14793d2a0` / `KEY_GOLD` `0x14793cd58` / `KEY_GODDESS_FRAGMENT` `0x147939960` via `0x14130a6e0` + `0x144dd9de0`; keydef entries `+0x68/+0x70` stride `0x28` (resolver `0x144e0c900`, unlock `0x144e136c0`, callback `0x1412bc710`, broadcast `0x142302eb0`); duplicate/inconsistent-state branches covered.
* `soul_RemoveKeyItem` `0x144e342a0` (7): in-place compaction + `memmove`; returns true/broadcasts only if removed>0; **no null-key guard** (`rdx=0` filters NULL entries).
* `helper_soul_GatherReturnKeys` `0x144e2b060` (5) and `soul_ReturnKeyItemOnCurrentWin` `0x144e35a30` (6, incl. real gather integration): group index = `([p+0x270] < [p+0x26c]) + [p+0x274]`; active entries (`[entry+8]!=0`) resolve via `0x1414ae5b0`, weak retry `0x1414d5a90`, class check `0x144d053b0`, key `[R+0x2c]`, dedupe, append; return path frees out array, grants key, invokes callback `this+0xe8`, or skips if already current.
* `helper_soul_CanAdvanceLevelGate` `0x144e2e820` (14): `level=min(max,[p+0x19c])`; `L+0x90==0` → false; approval byte `L+0x91==0` → require `[p+0x274]+delta >= [L+0xa8]`, else require `[this+0x31a]!=0`; entries `L+0x98` stride `0x28`, active flag `[entry+8]`, key `[R+0x2c]` must be in current array.
* `soul_TryAdvanceGameLevelOnRoundStart` `0x144e35b20` (8, incl. integration with real gate): `[this+0x319]!=0` blocks and clears `+0x31a`; old>=max → false; gate(this,p,0); setter `0x144e12940(p,old+1)` must change `p+0x19c`; new level data entries `L+0x70` stride `0x28` via real `0x144e34710`; removed keys compacted + `memmove` (`0x1467d653b` → IAT `0x1468f2448`), broadcast `0x142302eb0(this+0x58, &local)` when removed; returns true.
* `soul_GetSpecialDrinkRateMultiplier` `0x144e2e120` (6), `soul_IsSoulAcquired` `0x144e2ea20` (5), `soul_HasKeyItem` `0x144e2e7e0` / `soul_HasEverAcquiredKeyItem` `0x144e2e7a0` (5+5), `soul_IsFinalLevelCleared` `0x144e2e9b0` (6), `soul_GetAssignedSoul` `0x144e2d9b0` (6, sparse byte map at `this+0x140` — 2 inline bucket dwords `map+0x38..0x3f`, external ptr `map+0x40`), `soul_GetRecentAcquiredSouls` `0x144e2dcd0` (4, output grow `ecx=0x808`, lazy init `0x144e29da0`).
* `searchmode_OnUpdateAlcohol` impl `0x144e1b430` (`E9` jmp verified → body `0x144e20da0`, 9 vectors): guards `+0x1f2`/`+0x213`; component `this+0x68` valid + owner `[owner+0x340]` cfg; `G=0x144e03a70`; `new=([cfg+0x124] idiv [G+0x208])+1` clamped `[1, [G+0x204]]`; writes `this+0x74` and `this+0x78`; broadcasts `+0x90 {old74,new}` then `+0x80 {old78,new}` on change. Negative idiv truncation (`-100/30=-3` → +1=-2 → clamp 1) and max/min clamps verified.
* `searchmode_ReduceSearchCount` `0x144e1b8d0` (4): `[this+0x159]!=0` → clear and return; else `old=[this+0x78]`, `new=old-1` (no lower clamp), broadcast `0x142302eb0(this+0x80,{old,new})`, `ptr=0x144e1a2a0(this)`; NULL → 0 else tail-jump `0x144e06500(ptr)`.

Cross-checks: the 18 wrapper/impl pairs in `FUNCS` match agent-41's `search_functions.json` `wrapper_map` 18/18 on both decimal `wrapper_va` and `impl_va`. Real executed helpers (never stubbed): `FindSoulByID` `0x144e2d440`, `FindKeyItemByID` `0x144e2cfd0`, `GetEffectiveRate` `0x144e0ab30`, `HasMaxLevelFlag` `0x144e0c540`, `ByteMapFind` `0x144e2cf60`, plus `0x144e0a880`, `0x144e0a7a0`, `0x144e34710`, the real gate in `advance_08`, and the real gather helper in `returnkey_06`.

Not covered here (explicit): full success path of `AcquireSoul` `0x144e293e0`; `ReadFromSaveData` `0x144e31ec0` / `WriteToSaveData` `0x144e35e90` are registered static facts only (persistence = agent-60's slice); UFunction wrappers in `0x144d…`; other `soul_*`/`searchmode_*` methods outside this slice (e.g. `BuildSearchAssignments`, `ResetRunState`, `Start`, `ResumeFromSave`).

## Changes

All new files, none existing modified:

* `tools/rev/p41_agent30_emu.py` (205,633 bytes): PE mapper, Unicorn emulator (scratch/stack/synthetic trampoline+sentinel), IAT/`_finite`/`memmove` trampolines, stub factories, label-aware assertions, 17 vector groups (`build_*_vectors`), static fact/check evaluation, `--check` / `--emit` / `--out` / `--exe` / `--quiet` CLI.
* `analysis/rev/p41_agent30_emu_vectors.json` (265,766 bytes): emitted evidence (schema `dgps4.rev.p41_agent30_emu_vectors/1`).
* `docs/rev/p41_agent30_emulation.md`: method, per-function recovered behavior, offsets, stub boundaries, cross-checks, limitations.
* `reports/helpers/p41-agent-30.md`: this report.

## Verification

Commands run from `C:\dgps4-a30\repo`:

```powershell
python tools/rev/p41_agent30_emu.py --check --emit
# EXE: ...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
# SIZE: 151393064  SHA256: 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082  IMAGE_BASE: 0x140000000
# STATIC CHECKS: exe_identity_size_sha256_base=PASS, all_impl_in_text=PASS, default_multiplier_f32_is_1_0=PASS,
#   max_required_double_is_2147483647=PASS, demo_build_stub_xor_al_ret=PASS, key_literals_silver_gold_goddess_fragment=PASS,
#   onupdatealcohol_thunk_jmp_rel32_to_body=PASS, acquire_earlyout_function_present=PASS, read_write_save_wrappers_present=PASS
# GROUPS: 17  VECTORS: 128/128 pass  ASSERTIONS: 444/444 pass
# WROTE: C:\dgps4-a30\repo\analysis\rev\p41_agent30_emu_vectors.json (265766 bytes)
# RESULT: PASS (static_checks=9/9, vectors=128/128, assertions=444/444)
```

Per-function vector/assertion counts: `GetEffectiveRequiredCoin` 10/19, `CanAcquireSoul` 11/19, `AcquireSoul` 5/9, `GrantKeyItem` 12/86, `RemoveKeyItem` 7/34, `ReturnKeyItemOnCurrentWin` 6/31, `TryAdvanceGameLevelOnRoundStart` 8/44, `GetSpecialDrinkRateMultiplier` 6/6, `IsSoulAcquired` 5/15, `HasKeyItem` 5/5, `HasEverAcquiredKeyItem` 5/5, `IsFinalLevelCleared` 6/16, `GetAssignedSoul` 6/14, `GetRecentAcquiredSouls` 4/21, `OnUpdateAlcohol` 9/39, `ReduceSearchCount` 4/21, `GatherReturnKeys` 5/24, `CanAdvanceLevelGate` 14/36.

JSON emitted sha256 `dcd51af3b8473ec397685eb0d0696f5f5a7176ee0512074749e3fb36679435ed`; `all_pass: true`. `git status --short` before commit showed only `?? tools/rev/` plus the new analysis/docs/report files.

## Handoff / Next steps

* Owner agent-28 can fold the per-function behaviors/offsets above and in `docs/rev/p41_agent30_emulation.md` into `analysis/rev/search_functions.json` / `docs/rev/search_dossier.md`; the vector IDs in `p41_agent30_emu_vectors.json` are stable citation handles.
* p06 owner agent-1: HUD/search consumers can rely on `OnUpdateAlcohol` (`+0x74/+0x78` write + `+0x80/+0x90` broadcasts) and `ReduceSearchCount` (`+0x78` decrement + `+0x80` broadcast + tail `0x144e06500`) semantics as emulated evidence; the 33 slot-84 classes remain agent-8's emulation.
* p59 / persistence (agent-40 / agent-60): `ReadFromSaveData` `0x144e31ec0` and `WriteToSaveData` `0x144e35e90` were **not** emulated here (only wrapper/impl identity in static facts); next probe is to extend `build_*_vectors` with a synthetic save object (stub the save get/put helpers and enumerate fields actually touched) and cross-check against agent-60's findings.
* Remaining coverage gap worth a follow-up: full success path of `AcquireSoul` `0x144e293e0` (award bookkeeping, broadcasts, award-map updates) and the unlisted `soul_*`/`searchmode_*` impls in `search_functions.json`.
* Re-run `python tools/rev/p41_agent30_emu.py --check` on Linux CI if desired (requires `pip install pefile capstone unicorn` and the original exe at `--exe`).
