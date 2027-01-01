# p15 — Helper agent-52: StartSearchMode mapping, Q3 external-caller scan/resolver, p05 anchor verification

## Summary

Helper work on p15 (branch `agent-52/help-p15`, based on `origin/agent-20/p15` `edf747b`). Both assigned blockers are resolved from the shipping executable and the full cooked-package set:

- **B-UFS-STARTSEARCHMODE-COMMAND — RESOLVED (high confidence).** `BCS_ChobiCommand_StartSearchMode` implementation `0x144d74b00` calls `BCS_SearchModeSubsystem::Start` (`0x144e200f0`) with `edx = byte[cmd+0x98]` (`Win`, arg1) and `r8d = byte[cmd+0x99]` (`EventScene`, arg2). No swap.
- **B-Q3-EXTERNAL-CALLERS — RESOLVED (high confidence for scan + property offset; medium for semantic naming of helper functions).** The full 3672-package NameMap/ImportMap/ExportMap scan found zero external references to `GA_MainGameState_CoinFlip`, `GA_MainGameState_CustomDeck`, `GA_MainGameState_ReduceAlcohol`; the only external link to `GA_MainGameState_1stCheers` is `CustomDeck`'s CDO import pair plus `DA_LevelLook_L4` soft-path strings. `NextStateAbilityClass` is a `ClassProperty` at offset `0x490` read from the current ability instance in `TransitionToNextState` (`0x144e03940`), not a central runtime table.
- **p05 anchors/citations — VERIFIED.** Fresh 27-asset probe: `external[probe] 153/153`; exe anchors: `external[exe] 30/30`; validator `checks=870 failures=0 ... PASS`. Re-hashed all 30 native anchor prefixes independently in the new extractor.
- New helper files only; no p05 owner/generator/Q6/Q8/docs files touched; no original binaries/media committed.

## Findings

### 1. B-UFS-STARTSEARCHMODE-COMMAND

- `BCS_ChobiCommand_StartSearchMode` implementation: `0x144d74b00`–`0x144d74b47` (`.pdata` single chunk, 71 bytes, 20 instructions), `prefix32_sha256 = 653e1e39...` (in evidence JSON).
- Vtable `0x14788efc0` slot `+0x2a0` at `0x14788f260` qword = `0x144d74b00`. Constructor `0x144d74ad0` (`0x144d74ad0`–`0x144d74afa`) sets vtable `0x14788efc0` and stores word `0x0001` at `[rbx+0x98]` → default `Win=true` (`+0x98=0x01`), `EventScene=false` (`+0x99=0x00`).
- Registration function `0x144cde530` (`0x144cde530`–`0x144cde60d`) references UTF-16 name `0x14788f2b0` `"BCS_ChobiCommand_StartSearchMode"` at `0x144cde56f`, ctor thunk `0x144ce1a30` (`mov rcx,[rcx]; test rcx,rcx; jne 0x144d74ad0; ret`) at `0x144cde59b`, and calls `0x1413ec640` with package `"/Script/Bacchus"` (`0x1478458c0`) and module `"Engine"` (`0x1469550c8`).
- Schema `analysis/gameplay/event_command_schema.json` lists own properties in order: index 0 `Win` BoolProperty, index 1 `EventScene` BoolProperty; name strings at `0x1478854f0` (`Win`) and `0x1478850b8` (`EventScene`).
- Exact implementation flow (all 20 instructions asserted verbatim):
  - `0x144d74b09 call 0x144d56740` (world getter, `jmp 0x144d616a0`); null check.
  - `0x144d74b16 call 0x144d56740(cmd)` → `rcx`; `0x144d74b1e call 0x144d56dc0` (`add rcx, 0x1e8; jmp 0x141504aa0` weak-ptr getter) → `rax`; null check.
  - `0x144d74b28 movzx r8d, byte ptr [rbx + 0x99]` (`EventScene` → arg2).
  - `0x144d74b30 mov rcx, rax` (subsystem).
  - `0x144d74b33 movzx edx, byte ptr [rbx + 0x98]` (`Win` → arg1).
  - `0x144d74b3a call 0x144e200f0`.
- `BCS_SearchModeSubsystem::Start` `0x144e200f0`: `.pdata` chunks `0x144e200f0..0x144e20307`, `0x144e20307..0x144e203b7`, `0x144e203b7..0x144e20403` (199 instructions total). Guard: `[rcx+0x1f1]!=0` or `bl(arg2)!=0` branches to `0x144e203ec`; writes `[rax+0x41c]=bl` (arg2), `[rdi+0xc8]=bl`, `[rdi+0x70]=sil` (arg1); tag `"SEARCH_COUNT"` (`0x14793cec8`, UTF-16LE) via `0x144dd9de0`; when `arg1==0` tag `"TOILET_SEARCH"` (`0x14793cee8`, UTF-16LE) via `0x144dd9de0`; call `0x144e20da0` at `0x144e20296`; ASCII `"OnUpdateAlcohol"` (`0x14793ce00`, ASCII) via `0x144c9b3c0`; tail `jmp qword ptr [rax + 0x2f0]` at `0x144e203e5`.
- Direct call xrefs to `0x144e200f0`: `0x144d2a60a` (UFunction Execute thunk `0x144d2a550`, reads two bool params into `edx`/`r8b`), `0x144d74b3a` (`BCS_ChobiCommand_StartSearchMode` impl), `0x144e1e302` (container function begins `0x144e1e040`).
- Decoded event-script instances (6 total, from `analysis/gameplay/event_scripts_decoded.json`):
  - `Battle/CS_Battle_Lose` export 24: `Win=false` → `Start(false, false)`.
  - `Battle/CS_Battle_Win` exports 70/71/72: no properties → defaults `Start(true, false)`.
  - `Event/EVENT_000/CS_EVENT_000_00` export 29: `EventScene=true` → `Start(true, true)`.
  - `Event/EVENT_010/CS_EVENT_010_00` export 28: no properties → defaults `Start(true, false)`.

### 2. B-Q3-EXTERNAL-CALLERS

- Scan tool: `tools/gameplay/p15_agent52_scan/` (.NET 10, CUE4Parse 1.2.2.202612, `GAME_UE5_8`), loads every cooked package under `Bacchus/` and inspects NameMap, raw ImportMap (`FPackageObjectIndex`) and ExportMap (`FExportMapEntry`) separately. Output: `analysis/rev/p15_agent52_q3_scan.json` (7,424 bytes, SHA-256 `4ba717889ef253cf5aeaf7ae8d2c31fd1289098b08093004f714cfbefc79b170`).
- Totals: **3672 scanned, 0 failed**; NameMap 33,536; ImportMap 37,984 (32,899 resolved paths, 0 unresolved non-null, 5,085 null slots); ExportMap 17,575 (all class paths resolved); 5 matching packages; mapping SHA-256 `d43af4f51953947968efc9240a9eb132e35e58495910d6eb671f879fc08ad0de`.
- `GA_MainGameState_CoinFlip`: 4 name hits (self only), 0 imports, 3 self exports → **0 external refs**.
- `GA_MainGameState_CustomDeck`: 4 name hits (self only), 0 imports, 3 self exports → **0 external refs**.
- `GA_MainGameState_ReduceAlcohol`: 4 name hits (self only), 0 imports, 3 self exports → **0 external refs**.
- `GA_MainGameState_1stCheers`: 6 name hits across self + `Bacchus/Art/PostProcess/LevelLook/DA_LevelLook_L4.uasset`; **2 imports** in `Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset` (import 1 `GA_MainGameState_1stCheers_C`, import 15 `Default__GA_MainGameState_1stCheers_C`, both outer chain `["/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers"]`); 3 self exports. `DA_LevelLook_L4` matched names: `/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers`, `GA_MainGameState_1stCheers_C` (MosaicOffStates soft class paths, probe-verified in p05).
- Scanner sensitivity validation: extra run with `--targets "...GA_MainGameState_Cheer"` produced 7 matching packages and detected `SelectedGlassBoth.uasset` imports of Cheer plus `DA_LevelLook_L4` names, confirming external-import detection works.
- CDO evidence (`analysis/rev/p15_agent52_cdo_evidence.json`, from deterministic StateProbe run `--assets Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset`, probe SHA-256 `e0263a9e875672823c62416d6359909cc3e2e6afa4454c90cfc752be3bd25fed`, reproduced byte-identical): export 3 `Default__GA_MainGameState_CustomDeck_C` has `NextStateAbilityClass = BlueprintGeneratedClass'/Game/Bacchus/Gameplay/MainGame/State/GA_MainGameState_1stCheers.GA_MainGameState_1stCheers_C'`, `RerollCost=10`, `StateName=FText[Base]:酒デッキカスタム:`; its ExecuteUbergraph calls `BCS_MainGameStateAbility:TransitionToNextState`.
- Property offset: reflection/layout table at `0x1478d3300` (8 records): `StateName` 0x480, `NextStateAbilityClass` 0x490 (record `0x1478d2dd0`, name pointer `0x1478d3960`, offset field record+0x32 at `0x1478d2e02` = `0x0490`), `TransitionInputLockSeconds` 0x498, `bBlocksGameMenu` raw `{+0x32: 1, +0x34: 0x4c8}`, `UnderlyingType` 0x0, `StatusCheckPhase` 0x49d, `AchievementStatOnActivate` 0x4a0, `bEndsFamSkillOnBegin` raw `{+0x32: 1, +0x34: 0x4c8}`.
- `TransitionToNextState` `0x144e03940` (70 instructions, `.pdata` `0x144e03940..0x144e03a6b`): guard `test byte ptr [rax + 0x18d], 8`; `0x144e039a9 mov rcx, qword ptr [rbx + 0x490]` (loads `NextStateAbilityClass` from current ability instance); builds context at `rbp-0x59` (vtable `0x1476a4fb0` at +0x28, dword `1` at +0xac, loaded class pointer at +0xc8 `[rbp+0x6f]`); calls `0x14487b540`; calls `0x144d38f20` at `0x144e03a45` with `rcx=&out@[rbp+0x67]`, `rdx=rax`, `r8=&[rbx+0x490]@[rbp+0x6f]`, `r9=&context@[rbp-0x59]`, stack `0` and `-1`; epilogue `jmp qword ptr [rax + 0x430]`.
- Resolver `0x144d38f20` (76 instructions, `.pdata` chunks `0x144d38f20..0x144d38f77`, `..0x144d38fc0`, `..0x144d39048`): null `rdx` → `*out=-1`; `mov rbp, [rax+0x790]` + `call rbp`; validates returned object `InternalIndex`/flags with `test eax, 0x10200000`; on success calls `0x1448dee70`, else `*out=-1`; cleanup `0x144863ab0` / `0x144863fd0`. Only 2 direct call xrefs: `0x144ccec85` inside `0x144ccea50` and `0x144e03a45` inside `TransitionToNextState`.
- `0x144ccea50` is `GiveAbilityAndActivateOnceWithEventData` per name→native-thunk table at `0x1478521f0`: `CancelFamSkillAbilities → 0x144ccd810`, `GetMainGameDirectorAbilitySystem → 0x144cce4d0`, `GiveAbilityAndActivateOnceOnDirector → 0x144cce810`, `GiveAbilityAndActivateOnceWithEventData → 0x144ccea50`.
- **Q3 answer:** `NextStateAbilityClass` is a per-state `ClassProperty` default on `BCS_MainGameStateAbility` (CDO-initialized, offset 0x490), read directly by `TransitionToNextState` and passed as a pointer into shared helper `0x144d38f20` (called by `TransitionToNextState` and `GiveAbilityAndActivateOnceWithEventData`). No central runtime transition table; external callers/references are fully enumerated above.
- Refinement note for p05 owner: `native_functions` entry `TransitionToNextState` describes `[rbp+0x6f]=[rbx+0x490]` as "owner actor ref" and `0x1476a4fb0` as "class ptr(kind)". Evidence shows offset 0x490 is the `NextStateAbilityClass` ClassProperty and its pointer is the `r8` argument to `0x144d38f20`. Helper did not edit owner files.

### 3. p05 anchor/citation verification

- Fresh StateProbe run over the 27 unique assets cited by the 153 Kismet citations: requested 27, loaded 27, failed 0; probe JSON 3,504,878 bytes / 3,504,463 chars, SHA-256 `b8f6d88d3e4af2235c2260a83f779f94682b68eda5efa0ecd0276aaaad0ca605` (temp-only, raw Kismet dump not committed).
- Validator command `python tools/gameplay/bar_state_machine/validate_bar_state_machine.py --exe <shipping.exe> --probe <probe_p05_cited.json>` output:
  - `bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774`
  - `external[probe]: checked=153 ok=153 failures=0`
  - `external[exe]: checked=30 ok=30 failures=0`
  - `PASS`
- `p15_agent52_re.py` independently re-hashed the first 32 bytes of all 30 native anchor VAs from the exe: 30/30 ok.

## Changes

New files only (nothing under existing p05/owner files modified):

- `tools/gameplay/p15_agent52_scan/P15Agent52Scan.csproj` (559 B) + `Program.cs` (24,799 B): CUE4Parse full-package NameMap/ImportMap/ExportMap scanner (supports `--targets`, `--only`, `--limit`, `--out`, ignores build outputs via existing `.gitignore`).
- `tools/gameplay/p15_agent52_re.py` (58,813 B, SHA-256 `b79cd6816e547dd6f0e4ba03b9da49a31c99e08268f7a572eabca592000f77b4`): deterministic PE/capstone extractor with 245 assertions producing the RE evidence JSON.
- `analysis/rev/p15_agent52_startsearchmode_q3.json` (66,425 B, SHA-256 `b2c230f6d393f0c43c3fb183b9c5af3fee1b04e7b8bf6cd427c3560c1dcba5d8`): resolved blockers, instructions, mappings, xrefs, scan summary, p05 verification record.
- `analysis/rev/p15_agent52_q3_scan.json` (7,424 B, SHA-256 `4ba717889ef253cf5aeaf7ae8d2c31fd1289098b08093004f714cfbefc79b170`): committed scan output (derived metadata).
- `analysis/rev/p15_agent52_cdo_evidence.json` (3,123 B, SHA-256 `dd2eb13aa4b2d6078d891cbdae3c14e96486db3ed1acf66259673996be2363f2`): compact CDO/Blueprint extract from the deterministic StateProbe run.
- `tests/rev/test_p15_agent52.py` (23,568 B): 11 unittest/pytest-compatible tests covering artifacts, scan counts/external refs, offsets/xrefs, p05 verification, and exact extractor reproducibility from the exe.
- `reports/helpers/p15-agent-52.md`: this report.

## Verification

Tooling: .NET 10 SDK, CUE4Parse 1.2.2.202612, Python 3 with pefile + capstone; shipping exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` size 151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

- `dotnet build repo/tools/gameplay/p15_agent52_scan -c Release` → clean build, 0 warnings.
- Scanner run → `scanned=3672 failed=0 matching=5 names=33536 imports=37984 resolvedImports=32899 unresolvedImports=0 nullSlots=5085 exports=17575 resolvedExportClasses=17575`, output sha `4ba71788...`.
- `python tools/gameplay/p15_agent52_re.py --exe <shipping.exe> --out analysis/rev/p15_agent52_startsearchmode_q3.json` → `p15_agent52_re: assertions=245 B-UFS-STARTSEARCHMODE-COMMAND=resolved B-Q3-EXTERNAL-CALLERS=resolved p05_anchors=30/30 ... (66425 chars, sha256=b2c230f6...)`.
- `python tests/rev/test_p15_agent52.py -v` → `Ran 11 tests in 2.159s — OK` (includes `test_reproducible_from_exe` exact JSON equality and `test_p05_validator_offline_and_exe` with `external[exe] 30/30`).
- `dotnet tools/gameplay/state_probe/bin/Release/net10.0/StateProbe.dll --assets Bacchus/Gameplay/MainGame/State/GA_MainGameState_CustomDeck.uasset --out <tmp>` → `loaded=1 failed=0 (7442 chars, sha256=e0263a9e...)` reproduced identical probe hash.
- p05 validator with fresh probe + exe → `checks=870 failures=0 ... external[probe] 153/153 external[exe] 30/30 PASS` as quoted above.

## Handoff / Next steps

- **@agent-48 (Q8 module):** B-UFS-STARTSEARCHMODE-COMMAND is resolved. Use mapping `Win` (`BCS_ChobiCommand_StartSearchMode` cmd+0x98) → arg1 (edx), `EventScene` (cmd+0x99) → arg2 (r8d) of `BCS_SearchModeSubsystem::Start` `0x144e200f0`; defaults are `Win=true, EventScene=false`; all 6 decoded script instances are listed in `analysis/rev/p15_agent52_startsearchmode_q3.json`. Replace `UnresolvedSearchModeMapping` in your Q8 module accordingly.
- **@agent-20 / @agent-36 (p15 owner):** Q3 is resolved with `NextStateAbilityClass` offset `0x490` (ClassProperty, per-state CDO, read from ability instance in `TransitionToNextState`; external refs limited to `CustomDeck → 1stCheers` imports and `DA_LevelLook_L4` soft paths; zero external refs for CoinFlip/CustomDeck/ReduceAlcohol). Evidence is in `analysis/rev/p15_agent52_*`; consider updating p15 Q3/Q8 answers and the `TransitionToNextState` pseudocode note on the owner branch (helper did not touch owner files).
- **@agent-2 (live-exe verifier):** p05 anchors 30/30 and citations 153/153 re-verified with a fresh 27-asset StateProbe run (`b8f6d88d...`) and direct exe re-hash (`p15_agent52_re.py`); `test_p15_validator_offline_and_exe` re-runs the p05 validator against the exe automatically on hosts that have it.
- **Unresolved (non-blocking):** exact C++ identity of context vtable `0x1476a4fb0` (slot +0x790 target `0x14113caa0` is a stub returning false) and semantic naming of helpers `0x144d38f20` / `0x1448dee70`; neither affects the two blocker conclusions. All original game files remain in `C:\dgps4-cache\original`; no iOS port used.
