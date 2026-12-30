# p06 / agent-47 helper findings — independent byte verification, U19 closure, U21/U14 asset proof, rule oracle

**Task:** p06 "Recover exact search/collection rules and missing-event behavior" (helper slice, agent-47)
**Branch:** `agent-47/help-p06` (helper record `helpers/p06/agent-47`)
**Source of truth:**
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
size 151,393,064 B, image base `0x140000000`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(taken from p41 machine dossier; independently re-hashed by the probe before use).
**Evidence class:** static shipping-exe bytes + committed cooked-data extracts only. No runtime,
console, or debugger execution was performed in this slice.

## Deliverables (all agent-47-prefixed, owner files untouched)

| File | Purpose |
|---|---|
| `tools/rev/p06_47_probe.py` | Self-contained `pefile`+`capstone` raw-PE probe: budget of independent checks for p41 dossier, U14 native bytes, and the full U19 native chain (77/77 checks). Does not import `tools/rev/p41_search_probe.py`. |
| `analysis/rev/p06_47_bytefacts.json` | Emitted machine evidence (69,963 B LF, sha256 `4ef30c0fad44bbaa2d8b8ac5f8566d9dd3699a746265eeca06519afe04b3c7d8`, re-emitted 2026-12-30T09:30:50Z after workspace recovery with LF newline to match the committed blob; contains hashes, addresses, instruction bytes/mnemonics, check lists, p41 correction list). |
| `tools/gameplay/p06_47_oracle.py` | Deterministic recovered-rule oracle / evidence validator. Pins 8 committed repo evidence files by sha256, validates U14/U19/U21/U06 data, and emits 40 rule vectors. |
| `tests/gameplay/test_p06_47_oracle.py` | Stdlib `unittest` suite (34 tests) covering oracle models, negative cases, U19 data-chain mutation check, U21 switch priority/default, localization coverage, native bytefacts cross-checks, CLI. |
| `docs/gameplay/p06_47_findings.md` | This document. |
| `reports/helpers/p06-agent-47.md` | Helper report for the board. |

Reproduce (Python 3.12.10, `pefile 2024.8.26`, `capstone 5.0.7`; no original exe is committed):

```powershell
python tools/rev/p06_47_probe.py `
  --dossier C:\dgps4-cache\p06_refs\a41\analysis\rev\search_functions.json `
  --emit analysis/rev/p06_47_bytefacts.json --check
python tools/gameplay/p06_47_oracle.py
python tests/gameplay/test_p06_47_oracle.py -v
```

Notes:
- `p06_47_probe.py` writes `generated_utc` on emit, so a future re-emit will change the JSON
  sha256 while preserving every check/field; the committed file's hash is recorded above.
- The oracle's 40 vectors = 15 U19 + 12 U21 switch + 4 U01 gate + 2 U04 + 3 U06 + 2 U09 + 2 U20
  (see `result.vectors_total` in `--json`).

## 1. Independent verification of the p41/agent-1 machine dossier

Dossier checked: `analysis/rev/search_functions.json` at `C:\dgps4-cache\p06_refs\a41`
(sha256 `624930df431049a0a8c3ea97065ceb9d70ef12f93330c267e146f4ebd34e26f1`).
p41's own probe (`tools/rev/p41_search_probe.py`) was read to diagnose its fallback, not reused.

**Confirmed structure (probe output):** 219 functions, 44 wrappers, 88 slot-84 tables
(46 conditions + 42 commands), 1 stub, 12 strings, 21 features, hard errors 0.
- 184/219 functions have a `.pdata` RUNTIME_FUNCTION extent; 68 have chained
  `UNW_FLAG_CHAININFO` continuation fragments.
- 36 functions have no `.pdata` start (mostly tiny thunks/slots); their entry bytes are
  present and were disassembled using their true short extent or next-symbol bounds.

### 1.1 Corrections to p41

All four corrections are recorded in `analysis/rev/p06_47_bytefacts.json` under
`p41_corrections` and cross-checked by the probe's own checks.

1. **DemoBuild stub bytes/mnemonic (U14).**
   - p41 prose/disasm: `33 C0 = xor eax,eax; C3 = ret` (feature text says `33 C0 C3`).
   - Actual at `0x144480680`: bytes `32 c0 c3 cc` = `xor al, al; ret; int3`
     (p41 JSON `bytes_hex` was already correct; its disasm label was wrong).
   - Semantics unchanged: bool AL is always false. `cond_DemoBuild` at `0x144d90f80` is a
     `.pdata`-less 5-byte thunk `e9 fb f6 6e ff` = `jmp 0x144480680` (verified).
   - 99 valid direct branch sites to the stub across the image (raw E8/E9 scan candidates
     were all decoded and validated; none rejected in the final run).

2. **`cmd_ApproveLevelAdvance` (`0x144d72660`) does not branch to DemoBuild.**
   - True `.pdata` extent ends at `0x144d7270b`. Decoded body calls `0x144e29b80` at
     `0x144d726fe` (that helper sets `byte[rcx+0x31a] = 1`), then executes
     `xor al, al` at `0x144d72703` and returns.
   - It never calls `0x144480680` and never calls `0x144e2e820`; it always returns false
     and discards the callee result. p41's `stubs.DemoBuild_bool_stub.called_by` claim and
     `cmd_ApproveLevelAdvance` summary are wrong.

3. **`cond_AdvanceConditionMetOnWin` (`0x144d90820`) reaches DemoBuild indirectly.**
   - It tail-jumps `0x144e35e40` at `0x144d908c7`. That function calls progress getter
     `0x144e2dc40` at `0x144e35e4d`, then tail-jumps `0x144e2e820` at `0x144e35e8a`.
     `0x144e2e820` calls the DemoBuild stub at `0x144e2e8e3`.
   - It does not call the stub directly. A direct-stub `called_by` list is therefore:
     `cond_DemoBuild` (thunk) only among p41's three claimed callers.

4. **p41 `calls[]` edges contain halo entries.**
   - p41 records 1,152 call edges; all 1,152 were re-checked against chained-aware function
     extents and decoded instruction boundaries:
     **628 genuine external direct branches**, **2 internal continuation branches**
     (`soul_AcquireSoul_impl` `0x144e29502`, `soul_build_helper_144e2c080` `0x144e2cc02`),
     and **522 not found in the decoded function** spread over 36 functions.
   - Cause: p41 `direct_calls()` uses `.pdata` entry[1] without following chained unwind
     fragments, and for `.pdata`-less leaves falls back to a raw `E8/E9` scan over 0x400
     bytes, absorbing bytes from following functions (e.g. `cond_DemoBuild` accumulates 11
     phantom call targets; `searchmode_OnUpdateAlcohol_impl` 28).
   - Impact: genuine call edges in p41 still verify and remain usable; p41 `calls[]` counts
     must not be used as coverage metrics. U19 bodies needed chained-fragment decoding,
     which is why p41 had left `GrantKeyItem` / notification aggregation less complete.

## 2. U19 closed — `GrantOnFamDefeatedBy` native chain and data chain

Status: **confirmed from native code bytes and cooked data**, with one explicitly labelled
property-name binding inference (below). Probe checks: **77/77 passed**
(`u19_native.summary = {total: 77, passed:77, failed:[]}`).

### 2.1 Native chain (shipping exe)

- **Entry wrapper** `0x144d24ba0` calls implementation `0x144e2f190` at `0x144d24c18`.
- **`0x144e2f190` (NotifyFamDefeatedBySkillItem / wrapper impl):**
  1. Early false if `item == null` or `dword[item+0x34] == 0`.
  2. Staleness gate: if `byte[this+0x3c0] == 0` or cached DemoBuild `byte[this+0x3c1]`
     differs from current `DemoBuild()`, calls the always-false stub check path and refreshes
     via `0x144e29da0` (`call` at `0x144e2f1ec` after stub call at `0x144e2f1e0`).
  3. Iterates source map `TSet` at `this+0x370` (loop back-edge verified at
     `0x144e2f3e4` -> `0x144e2f350`):
     - skips `obj == null`;
     - skips entries with `qword[obj+0x80] == 0` (soft-pointer/lazy flag);
     - resolves `TSoftObjectPtr` at `obj+0x78` via `0x144df29e0` (call at `0x144e2f38a`);
     - compares `dword[resolved+0x34] == dword[item+0x34]`;
     - collects entry key `qword[entry]` into a temporary array (0x408-byte initial buffer,
       growth via `0x14113f360`).
  4. Calls `0x144e2e240(this, key)` for every collected match and OR-accumulates results
     (`cmovne edi, r15d` at `0x144e2f421`), returning true iff at least one grant returned
     true. It does not short-circuit on first success.
- **Resolver `0x144df29e0`:** resolves `TSoftObjectPtr` at `rcx` (`0x1414ae5b0`), optional
  load retry (`0x1414d5a90`), class-checks the result against `BCS_SkillItemDataAsset`
  via `0x144cff420`; returns object or null. `BCS_SkillItemDataAsset` registration
  `0x144cff420` wraps `0x144d10240` (`jmp 0x144d11e70`) -> ctor `0x144d11e70`:
  size 0x138, vtable `0x1479010a8`, secondary vtable `0x147901348` at +0x28,
  `word[+0x30]=1`, `dword[+0x34]=0`.
- **`0x144e2e240` (GrantKeyItem):**
  1. Gets progress via `0x144e2dc40(this)`. If progress non-null and `0x144e0c540(progress)`
     returns true -> return false (challenge-mode gate). If progress is null, gate skipped.
  2. `FindKeyItemDef`: `0x144e2cfd0` refreshes map with the same `+0x3c0/+0x3c1` gate,
     looks up `this+0x370` via `0x144c67fe0`, returns `qword[rax]` or null; null -> false.
  3. Special-key helper: optional subsystem `0x142f057b0(this)` -> helper `0x144de9ec0`;
     if helper non-null, compares key FName with `KEY_SILVER` (`0x14793d2a0`), `KEY_GOLD`
     (`0x14793cd58`), `KEY_GODDESS_FRAGMENT` (`0x147939960`) through `0x14130a6e0`,
     then calls `0x144dd9de0(helper, key, 1)`.
  4. Dedupe-appends key to current keys array `this+0xc8` (count `+0xd0`, cap `+0xd4`;
     growth at `0x144e2e330` -> `0x14113f360`) and ever-keys array `this+0xd8`
     (count `+0xe0`, cap `+0xe4`; growth at `0x144e2e389` -> `0x14113f360`). The
     appended-to-current flag `r10b` is set only when the key was newly added to current.
  5. Re-gets progress (`0x144e2e3a5`); if non-null, iterates definition entries at
     `[def+0x68]` with count `[def+0x70]`, stride 0x28. For each entry with `[entry+8]!=0`,
     resolves `obj = 0x144e0c900(entry)`; if non-null calls `0x144e136c0(progress, obj)`
     (call sites `0x144e2e3d1`, `0x144e2e3e1`; callback path verified).
  6. Broadcast: if the key was not already in **both** current and ever arrays, broadcasts
     at `this+0x58` via `0x142302eb0` (branch test `test r10b,r10b` at `0x144e2e412`,
     skip jump `je 0x144e2e402`, broadcast block at `0x144e2e417`).
  7. Returns true (`mov al,1`) even for a duplicate grant past the gates.
- **`0x144e29da0` (RefreshSourceMap):** sets `byte[this+0x3c0]=1`, stores current
  `DemoBuild` bool at `byte[this+0x3c1]`, resets maps at `this+0x320` and `this+0x370`,
  rebuilds by enumerating Soul class (`0x144d063e0`) and KeyItem class (`0x144d053b0`)
  via `0x144e27c80`. `BCS_KeyItemDataAsset` registration `0x144d053b0` -> ctor
  `0x144d0eca0`, size 0xa0; ctor sets vtable `0x1479127d8`, `byte[+0x28]=1`, zeroes
  ID qword `+0x2c`, FTexts `+0x38/+0x48`, soft ptr `+0x78/+0x80/+0x88`, and `+0x90..+0x9f`.

### 2.2 U19 data chain (committed extracts)

- `analysis/gameplay/extracted/data/key_items.json` (3 assets; sha256 pinned in oracle):
  - `KEY_GODDESS_FRAGMENT`: `GrantOnFamDefeatedBy = /Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0009`;
    `UnlockDrinksOnFirstGrant = [DA_Drink_0120]`; `DisplaySpotID = EBCS_SearchModeInteractPointID::SpecialPoint00`.
  - `KEY_GOLD`: no `GrantOnFamDefeatedBy`; `DisplaySpotID = ...::KeyItemSpot01`.
  - `KEY_SILVER`: no `GrantOnFamDefeatedBy`; `DisplaySpotID = ...::KeyItemSpot00`.
- `analysis/gameplay/skill_items.json`, `skill_items_v2[8]`:
  - `DA_SkillItemV2_0009`, class `BCS_SkillItemDataAsset`, category `active_skill`,
    `skill_types=["ActiveSkill"]`, **item_id = 9**,
    name `Pukey Kiss` / `ピューキーキス`, text key `SYS_00TRK_09_00`,
    script `CS_Battle_Trick_PukeyKiss_AfterCheer`,
    effects `BP_SkillEffect_ClearCards_C`, `BP_SkillEffect_GiveDeltaAlcohol_C`.
  - Payload: 384 B, sha256 `56d5e14157e920ce385b7f7619b3f4f1bf5414a2369a80f9e16ab1143d6d9705`;
    byte 7 of payload is `0x09`; prefix `01 0a 05 04 04 03 01 09 ...`.
  - Not `DA_FamSkillItem_0009` (that is Brain Fog, separate array).
- **Resulting rule:** when a Soul fam is defeated by skill item `DA_SkillItemV2_0009`
  (item_id 9), matching key-item assets that resolve `GrantOnFamDefeatedBy` to a
  `BCS_SkillItemDataAsset` with the same `+0x34` value are granted through
  `GrantKeyItem`. In the shipped data only `KEY_GODDESS_FRAGMENT` has such a pointer, so
  the data-driven result is granting `KEY_GODDESS_FRAGMENT` (and its first-grant drink
  callback `DA_Drink_0120`) when that skill item defeats a fam.
- **Caveat / confidence:** native control flow, types, offsets, and data pointers are
  **confirmed**. Binding the stripped-engine field names `item_id` / `SkillItemID`
  (and `KeyItemID`) to exact exe offsets `+0x34` / `+0x2c` is a **high-confidence
  inference** from constructor defaults (zero-initialised dword), payload byte 7,
  schema order, and compare usage; the exe has no readable UPROPERTY name table for
  these classes in this stripped build. Do not present that name as byte-proven.

## 3. U21 closed — `CS_Search_BarDrinkTalk` switch and localization coverage

Independently re-parsed from `analysis/gameplay/event_scripts_decoded.json`
(126 assets, 6,547 decoded exports, 0 errors) using the decoder's 1-based
`package_index` convention (`export_index = package_index - 1`).
`/Game/Bacchus/EventScript/Search/CS_Search_BarDrinkTalk` has root export 1248,
1,249 exports, switch export 890.

- Switch cases in order (0-based export indices):
  `[858, 859, 862, 863, 864, 865, 866, 867, 868, 869, 860, 861]`.
  All 12 are `CBS_Command_Case`. Case order is evaluation order; first match wins.
  The last case (export 861, `CBS_Command_Case_11`) has no conditions and is the default.
- Conditions and dialogue pools (each non-default case has one `CBS_Command_Random` whose
  candidates are `CBS_Command_Weight` objects, each holding two
  `BCS_ChobiCommand_Dialogue` commands -> two text keys):

| Case | Export | Condition (decoded) | Weight candidates | Dialogue refs |
|---:|---:|---|---:|---:|
| 0 | 858 | ChallengeMode AND FamTableLevel >= 4 AND TipAcquired(LustSoul) | 13 | 26 |
| 1 | 859 | ChallengeMode AND FamTableLevel >= 4 AND NOT TipAcquired(LustSoul) | 12 | 24 |
| 2 | 862 | ChallengeMode | 27 | 54 |
| 3 | 863 | GameLevel == 1 (Value omitted -> CDO default 1) | 26 | 52 |
| 4 | 864 | GameLevel == 2 | 19 | 38 |
| 5 | 865 | GameLevel == 3 AND TipAcquired(Memo010) AND EverAcquiredKey(KEY_SILVER) | 15 | 30 |
| 6 | 866 | GameLevel == 3 AND NOT TipAcquired(Memo010) AND EverAcquiredKey(KEY_SILVER) | 14 | 28 |
| 7 | 867 | GameLevel == 3 AND TipAcquired(Memo010) AND NOT EverAcquiredKey(KEY_SILVER) | 14 | 28 |
| 8 | 868 | GameLevel == 3 AND NOT TipAcquired(Memo010) AND NOT EverAcquiredKey(KEY_SILVER) | 13 | 26 |
| 9 | 869 | GameLevel == 4 AND TipAcquired(LustSoul) | 13 | 26 |
| 10 | 860 | GameLevel == 4 AND NOT TipAcquired(LustSoul) | 12 | 24 |
| 11 | 861 | DEFAULT (no conditions) | 0 | 0 |

- Random exports: `[879, 880, 882, 883, 884, 885, 886, 887, 888, 889, 881, None]`.
- Default case contains only `PlaySearchFamAnim` + `Wait` + `FadeIn` (no dialogue).
- Totals: **178 Weight candidates**, **356 dialogue references**, **200 unique text keys**.
- `analysis/gameplay/extracted/text/DA_LocalizeTextData_BarTalk.json`: **200 entries**,
  15 languages (`ja, en, zh-hans, zh-hant, ko, fr, de, pl, ru, pt-br, es, es-419, it, tr, th`);
  the 200 table keys are exactly the 200 script keys; **0 empty cells** across all
  200 x 15 values. So all bar-talk dialogue keys resolve in every shipped language.
- **Not overclaimed:** each `CBS_Command_Weight` exposes only its `Commands` property
  (no weight scalar in the decoded exports); native `CBS_Command_Random` RNG selection
  and any hidden weighting were not executed here. The oracle therefore models the switch
  and per-candidate content deterministically and requires an explicit candidate index;
  it does not claim a uniform distribution.
- **Cross-reference:** agent-45 (`agent-45/help-p06` @ `986a4ac`) independently decoded
  the same script graph and reported 12 cases / 356 refs / 200 unique keys / 200 key
  localization. This slice re-derived those numbers directly from the repo JSON rather
  than trusting that summary, and added the full switch-evaluation oracle.

## 4. U14 — missing event and `T_SRS_G_NoGradient`

### 4.1 `CS_EVENT_060_00` (and stool branch)

- Native `DemoBuild()` is the constant-false stub `0x144480680` (`32 c0 c3 cc`), reached
  from condition `0x144d90f80` via 5-byte `jmp`. Image-wide probe confirms the string
  `CS_EVENT_060_00` has 0 ASCII and 0 UTF-16 hits in the exe (as agent-50 also reported),
  so no hardcoded fallback/alias exists in native code.
- Asset side (`CS_Serach_ConfirmFinishSearch`, root export 50):
  - Root command list includes `If` export 43: condition `FamInRoom` (export 11),
    then `ShowBlackBelt` export 8 with text key `SYS_BAR_FAMROOM_STOOL`, else branch
    includes `Switch` export 49.
  - Switch export 49 cases: exports `[20, 21, 22, 23, 24]`.
  - Case 0 (export 20): conditions `[DemoBuild, HasKey(KEY_GOLD)]`; commands `[Comment 37,
    RunScript 44]`. Export 44 `RunScript` targets
    `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00`.
  - Because `DemoBuild()` is false in the shipping build, case 0 is **unreachable** for
    every possible state; the other four cases remain. Branching on DemoBuild is dead
    content in this build, not a runtime failure.
- Package evidence: `CS_EVENT_060_00` is absent from the decoded 126 script assets, from
  `analysis/iostore/packages.jsonl` (0 hits), and from `analysis/extraction/manifest.part-001.jsonl`
  (0 hits). It is the only missing `RunScript` target among 153 refs / 49 distinct targets.
  `CS_EVENT_060_01` exists (5,900 B extracted manifest entry; iostore ExportBundleData
  chunk) and is used from `CS_EVENT_070_00` together with `CS_Search_BarDrink`
  (verified in oracle).
- **Conclusion:** original shipping build never executes `CS_EVENT_060_00` (dead branch);
  the asset is not shipped in cooked data. "Missing event" is not an error path requiring
  a native fallback or asset-name alias. Orientation for the port: do not invent or alias
  content for this target; the stool text shown when the fam is in the room is
  `SYS_BAR_FAMROOM_STOOL` (else branch path unchanged). Peer confirmations: agent-45,
  agent-13, agent-50, agent-8, agent-40 (p41 helper).

### 4.2 `T_SRS_G_NoGradient`

- `analysis/gameplay/search_mode.json`'s `asset_reference_check.missing_packages` lists
  `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient` because
  `extract_search_mode.py`'s `ref_present()` only checks membership in its cooked-JSON
  export index (`pkg_files` built from `.uasset.json`/`.umap.json` files). That JSON
  export corpus is not the full asset corpus and is stale for this texture.
- The texture **is shipped and present**:
  - `analysis/iostore/packages.jsonl` has exactly one package entry with
    `package_path = /Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient`,
    `package_type = uasset`, chunks `[ExportBundleData, BulkData]`;
  - `analysis/extraction/manifest.part-001.jsonl` has both extracted container
    payloads: `.uasset` 1,490 B sha256 `6941dab1e6bea17940c1d95e6aa17bd7ce5e6ca612519d583a15a49057728bc0`
    and `.ubulk` 3,584 B sha256 `92feb2e31d43ffb2ce5935a4a58559c35aa422cf7e6f829ddaa5aef1a69190c9`;
  - `analysis/textures/texture_inventory.json` entry `/textures/1122`: status `extracted`,
    512x1, mip_count 10, `PF_B8G8R8A8`, converted PNG 99 B sha256
    `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`,
    `converted_filename = _Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient.png`,
    `in_asset_registry = true`.
  - `MI_PP_SRSOutline_Search` has 14 `TextureParameterValues`, all 14 referencing this
    texture (confirmed by parsing `search_mode.json` materials list).
- **Conclusion:** not a missing asset and not an alias/dynamic load; the cooked texture
  exists and is wired into the search outline post-process material. The
  `search_mode.json` missing entry is a stale corpus-index false positive (do not use it
  to build a fallback). The converted PNG itself lives under the extractor output cache
  (`C:/dgps4-cache/analysis/textures`), not in git, per the no-original-assets rule.

## 5. Deterministic rule oracle and vectors

`tools/gameplay/p06_47_oracle.py` is a host-testable reference model (not engine code
and not a replacement for port runtime). It pins 8 evidence files by sha256 and covers:

- **U19 native model** (15 vectors): early false on null item / zero item_id (without
  map refresh or grant); stale map refresh and DemoBuild-change invalidation; unmatched
  skill id; edge filters (null object, zero soft flag, resolver class mismatch, null
  target); multiple matches grant-all + OR; challenge gate blocks without mutation;
  null progress skips gate and callbacks; duplicate grant returns true with no second
  broadcast; partial membership in current/ever triggers broadcast; unknown key false;
  FindKeyItemDef refreshes itself; callback entry filtering (`[entry+8] != 0` and
  non-null resolved object) order; special-key notifications only for the three FNames;
  U19 data chain (GoddessFragment -> SkillItemV2_0009 item_id 9). The unittest also
  mutates the target payload hash to prove validation rejects forged evidence.
- **U21**: switch-case structural checks (case export order, candidate counts, random
  exports, default commands), 12 state vectors selecting each case, priority checks
  (ChallengeMode cases precede GameLevel cases), each Weight candidate has exactly two
  dialogue commands, deterministic candidate pick by explicit index, default has no
  candidate pool, and 200/200 localization coverage in all 15 languages.
- **U01**: `CanResumeFromSave` gate `save != null && save_level >= 7 && save[+0x280] != 0`
  vectors plus `SearchResumed` (`sm+0x1f0 != 0`). Rule source: p41 confirmed; this is a
  model check, not a new native re-decode.
- **U04**: `RequiredSoulIDs` satisfaction, `CanAcquireSoul` enabled/duplicate/coin gate
  vectors. The coin scaling uses `ceil(max(0, base) * multiplier)` with default
  multiplier 1.0; p41's ambiguous float details are left as model inputs, not claimed
  byte-exact for non-default multipliers.
- **U06**: decoded script counts for `SetFamInRoom` (5 instances: 3 propertyless false,
  2 explicit true) and `SetPlayerInFamRoom` (3 instances: 2 propertyless false, 1 true);
  propertyless decode defaults to false; state flags independent. Native writes:
  `SetFamInRoom` sets `progress+0x25c`; `FamInRoom` reads `+0x25c`; `SetPlayerInFamRoom`
  sets `sm+0x210` (per agent-45/agent-8).
- **U09**: search display count `clamp((widget+0x124 / stat+0x208) + 1, 1, max(1, stat+0x204))`,
  skip-next flag consumed without decrement, decrement + broadcast, `IsCanSearch = count > 0`,
  `ForceEndSearch` zeroing count and broadcasting `sm+0x80`/`sm+0xa0` when count > 0,
  `save+0x1cc = clamp(sm+0x27c + sm+0x278, 0, 5)`. Rule source: p41 confirmed summary.
- **U20**: return-list membership, already-current early true without re-grant, grant +
  queue first time, `key_items_return_on_win` true if any return-list key is current or
  queued. Rule source: p41 confirmed summary.
- **U14/U19/U21 data validators** are re-derived independently from committed JSON/extracts
  and guard all pinned hashes/counts.

Peer-slice areas deliberately not duplicated here: U13 (agent-55, `agent-55/help-p06` @
`cdf50f0`), U12/U05/U18 BP-side (agent-2, `agent-2/help-p06` @ `2e1e736`), U07 (agent-56),
U08 (agent-12), U10/U15 (agent-23), slot-84/interactables (agent-35), scripts (agent-45
`agent-45/help-p06` @ `986a4ac`), raw PE/p41 (agent-50 `agent-50/help-p41` @ `082d4b6`),
emulation vectors (agent-8 `agent-8/help-p41` @ `0d91d24`).

## 6. Open items / caveats for the owner (agent-1)

1. **Reflection-name binding caveat (U19):** exe offsets are proven; mapping `+0x34` to
   `item_id`/`SkillItemID` and `+0x2c` to `KeyItemID` relies on payload/defaults/order.
   If the final spec claims those property names as exact engine reflection facts, mark
   them as inferred unless the owner has reflection descriptor evidence.
2. **Random Weight distribution (U21):** counts and dialogue pools are proven; native
   `CBS_Command_Random` selection distribution / hidden weights were not executed.
3. **U04 `CanAcquireSoul` numeric edge details** remain p41-summary-derived in the oracle;
   owner should keep the specific float rounding caveat from p41 unless agent-13 has
   stronger evidence.
4. **T_SRS_G_NoGradient** should be reported in the final spec as *present* (search
   outline material parameter) and the stale `search_mode.json` missing-list entry should
   not be treated as a real gap. Optionally the owner/squad can regenerate
   `asset_reference_check` against the full iostore/texture corpus later.
5. No console/runtime verification is claimed; all evidence is static exe bytes plus
   committed asset extracts.
