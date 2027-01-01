# par03-agent-57 — P03-E independent formula/constant re-derivation from original exe + cooked data

## Summary

- **Task/row**: board `par03` helper, row **P03-E** (independent scoring formula/constant
  re-derivation from `C:\dgps4-cache\original`, compare against the candidate port;
  also cross-referenced by owner agent-60's P03-E consolidation). This report also
  notes the P95 big-team row P95-21 (p87 exhaustive verification) as a separate
  follow-up, not claimed complete here.
- **Pinned candidate**: `origin/agent-2/p95 @ a520f1f10b4615923f5560f90e2937974afea171`
  (worktree `work\cand_par03e2`, clean at that commit; Python model sha256
  `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264`).
- **Original input**: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  151,393,064 B, image base `0x140000000`; original IoStore pak files
  `pak0.utoc` sha256 `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0`
  (849,459 B) and `pak0.ucas` sha256
  `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b`
  (390,163,568 B).
- **Method (independent of candidate extractors/mocks)**: own PE parser (`pe_lib.py`,
  `pefile 2024.8.26`), own Capstone 5.0.7 disassembly + Unicorn 2.1.4 emulation of
  12 unmodified shipping-exe scoring functions (`emu_lib.py`, `emu_scoring.py`),
  own IoStore v8 parser (`fresh_iostore.py`, `extract_scoring_packages.py`) that
  freshly extracted 31 raw `.uasset` packages from the original containers
  (`fresh_extract_manifest.json`) and audited them without candidate code
  (`audit_rawdata.py`), plus a separate native-hardware SSE probe and a C++ Rule
  probe.
- **Verdict on a520f1f1 (host/static/emulation only)**:
  1. **In-range 12-function differential: PASS** — 12,079 vectors, **0 real
     mismatches**; 200/12,079 mismatches are all `rank_req_value` out-of-int32
     `cvtss2si` synthetic-edge caveats (explained below).
  2. **ABI edge probe: MISMATCH at two known defect classes** — 61 edge cases,
     49 match / **12 mismatch**: difficulty `uint8` truncation (M1: 10 rows) and
     `CalcDrinkDeckBonus` `is_special` low-byte test (M6: 2 rows). This
     independently reproduces the M1/M6 classes reported by helper agent-43 on
     the same pin using a separate emulator.
  3. **Not parity-closed overall**: M1/M6 below plus M2 (ApplyLevelRow state/
     broadcasts), M3 (AddBattleXP broadcast order), M5 (`COIN_ZERO` payload
     1 vs 0) from agent-43 remain open on a520f1f1; the separate `fix03` branch
     is not merged and has an open `+inf` XPMultiplier regression (agent-43).
  4. **Console/live runtime: BLOCKED** — no PS4/PKG console run and no live
     original-game capture was possible; `p07_validate.py --exe` PASS is corpus
     self-consistency, and the 12 partial dossier items / 15 named blockers
     remain. See "Blocked / caveats".

## Findings

### 1. Independent static exe audit — 0 mismatches

`audit_static.py` -> `static_audit.json` (schema `dgps4.par03e.static_audit/1`):

- 10/10 top-level checks pass; 0 mismatches.
- 88/88 function-entry fingerprints match the unmodified original bytes.
- 14/14 data checks match: default difficulty-modifier float block
  `0x14874f600` (3 empty TArrays + 7 x `1.0f`), `INT_MAX` double constant,
  `%`-format fallback constants, 96-byte level-param descriptor table,
  `SYS_05BTN_MNU_020/022/023/021` keys, 4 signed-number literals.
- Rule/level constructors: 38 constructor stores examined; the 3 stores that
  differ from the shipped serialized asset values are expected overrides —
  `+0x88` CDO default `1.0f` -> serialized `1.5f`, `+0xF4` `10` -> `14`,
  `+0x120` `0` -> `5`.
- Anchors confirm `GetEffectiveTotalXP` reads rule `+0x84` and calls `_finite`
  through IAT `0x1468f2910`; `CalcVictoryCoinReward` reads level asset `+0x54`
  with `mov eax, 2` fallback (`0x144ded330` / `0x144ded335`); `GetMaxPlayerLevel`
  reads rule `+0x180`; `ShippingDemoFlag` at `0x144480680` is `xor al,al; ret`.
- `static_audit.json` also records the `BCS_GameLevelDataAsset` ctor window
  around `0x144de68b6` (`mov dword ptr [rbx + 0x54], 2`).

### 2. Fresh raw-data audit — 45/45 checks, 0 mismatches

`audit_rawdata.py` -> `rawdata_audit.json` (schema
`dgps4.par03e.rawdata_audit/1`). Source container hashes/sizes re-verified
against `fresh_extract_manifest.json`; 31/31 raw uassets match manifest sha256/
size (file set identical to manifest, 0 missing/extra); IoStore TOC v8, 5970
entries, 24,930 blocks, 64 KiB blocks, methods `[None, Oodle]`.

- **DT_PlayerLevelStatus** (`1395 B`): re-derived the FName table (20 BE u16
  lengths at `0xfc..0x123` = `[1,2,2,2,2,2,2,2,2,2,2,2,2,1,2,1,1,1,1,1]`,
  BE u16 count 20 at `0x124`, name pool 31 bytes at `0x128..0x146`
  = `1101112131415161718192203456789`) and parsed all 20 rows from their
  key positions (`0x246,0x261,0x284,0x2ab,0x2d2,0x2f9,0x323,0x34d,0x377,
  0x3a1,0x3cb,0x3f5,0x41f,0x449,0x473,0x49d,0x4c7,0x4f1,0x51b,0x545`).
  Rows `1..20` decoded as contiguous nonzero u32 fields (XPToThisLevel,
  XPToThisLevelHard, AlcoholMax, TrickCount, HandLimit, LP, SoulCapacity,
  SoulVariety) with exact next-key alignment; **20/20 rows match the candidate
  `DT_PlayerLevelStatus.json`**; trailer `c1 83 2a 9e`.
- **Skill assets**: 21 total (`DA_SkillItemV2_0001..0010`, `V2_0101..0104`,
  `V2_0201..0204`, legacy `DA_SkillItem_0006..0008`). **10 assets** have a
  `RankRequiredAlcohol` array (`V2_0001..0010`, each count u32 = 4 at
  `arr-4`, RequiredAlcohol u32 at `arr-8`, array values exact match to JSON);
  **11 assets have no array** (the 4 `V2_0101..0104`, the 4 `V2_0201..0204`,
  and the 3 legacy items) — note this corrects the earlier "12" phrasing to
  **11 of 21 without array**. `V2_0001` block: `0.68f @0x7be`, rate 70 @0x7c2,
  RequiredAlcohol 1 @0x7c6, count 4 @0x7ca, array `[1,13,25,37]` @0x7ce.
  `V2_0002`: `0.68f @0x9da`, rate 20, `HandCountDrawDecay 0.7f @0x9e2`,
  RequiredAlcohol 2, count 4, array @0x9ee. `V2_0003`: `0.68f @0xa52`,
  rate 10, decay 0.7f @0xa5a, array @0xa66. `V2_0009` array `[-4,-3,-2,-1]`
  @0x9fe, raw RequiredAlcohol 0 at `0x9f6` (field omitted in JSON).
  Post-array bytes of the 8 fixed-mode items share the same tail
  (`00 00 00 00 01 00 00 00 02 00 00 00 ...`); `V2_0001` and `V2_0009` each
  have one extra leading `0x01` byte, consistent with one non-zero 1-byte
  property immediately after the array (`V2_0001` `bRequiresUnopenedGlass`,
  `V2_0009` `RankRequiredAlcoholMode=OffsetFromAlcoholMax`). The raw uassets
  carry **no property-name ASCII strings** (checked 10 names including
  `RankRequiredAlcohol`, `RequiredAlcohol`, `bRequiredAlcoholIsPercentage`,
  `OffsetFromAlcoholMax`: 0 hits); the exact property names and the absence of
  `bRequiredAlcoholIsPercentage` are cross-checked against candidate JSON/exe
  defaults, not asserted from raw ASCII.
- **DA_MainGameRule** (`5244 B`): `1.5f` occurs only at `0x111a`; `2.0f` at
  `0x1116`, `0x1144`, `0x1439`; **no `1.0f` anywhere** in the asset; `int 14`
  at `0x114a`/`0x12ac`, `int 2` at 6 offsets incl. `0x114e`, `int 5` at
  `0x117a`, `int 4`/`int 3` present; strings for `DA_GameLevel_01..05`
  (`0x45c..0x530`), `DT_PlayerLevelStatus` (`0x422`), `DA_FamSkillItem_0006`
  (`0x74f`), `DA_NegaPulse` (`0x10a2`); **no `VictoryCoinMultiplier` ASCII**.
  These correlate with candidate JSON: `HardModifiers.FamAlcoholMaxMultiplier
  = 1.5`, `FamSkillComboWeightMultipliers[0006].Multiplier = 2.0`,
  `FamSkillsIgnoringFamAlcoholCondition = [0006]`, `InitialAlcoholMax = 14`,
  `GameLevelDatas` len 5, `InitialUnlockedDrinks` len 2, `DrinkTransformRules`
  len 2, `DrinkDeckPatterns` len 4 (weights 45,45,5...),
  `MaxSearchAvailableCount = 4`, `SearchAvailableCountDenominator = 5`,
  `SelfDestructUseCount = 3`, `TrickCancelButtonOffset = (-190,-170)`.
- **DA_GameLevel_01..05**: no asset contains `VictoryCoinMultiplier` (or
  `LevelIndex`/`RerollCostBase`) ASCII, and candidate JSON omits
  `VictoryCoinMultiplier` for all 5. Round records verified positionally:
  GL01 (1534 B) count u32 3 at `0x4be`, first-3 `FamAlcoholMax` `[6,12,18]`
  stride 7 at `0x4c5`; GL02 (2259 B) `[36,42,48]` @`0x60d`, RerollCostBase 20
  at `0x61f/0x780/0x821`; GL03 (3288 B) `[66,72,78]` @`0x895`, base 30 at 4
  offsets; GL04 (3736 B) `[108,138,168]` @`0x92b`, base 40 at `0x93d/0x9b5`;
  GL05 (4310 B) round count 99 at `0x7cc`, first-3 `[6,7,8]` stride 15 @`0x7db`,
  last two `238`/`258` at `0xe8e`/`0xea0` (stride 18), base 50 at
  `0x97e/0xea8/0x10ab`. GL01 omits LevelIndex/RerollCostBase in JSON (model
  defaults `level_index=1`, `reroll_cost_base=0`). Full per-field raw decode of
  all 99 GL05 rounds is **not** claimed (only count + first/last patterns +
  base offsets + no VictoryCoinMultiplier ASCII); the fallback `2` is anchored
  in exe code (`+0x54` read / `mov eax,2` at `0x144ded335`).

### 3. Unicorn differential of 12 scoring functions vs Python model — 12,079 vectors

`diff_test.py` -> `differential_results.json` (schema
`dgps4.par03e.differential_results/2`, log `diff_run.log` sha256
`e578f9a892379f47641036aa5528a322a1fb78c899cd97df421e9fba71310385`).
Method: emulate unmodified exe functions in Unicorn 2.1.4 with real CRT hooks
(`_finite` through IAT `0x1468f2910`, QVM/stack handling, level-table lookup
callbacks, real 23-arg/broadcast-independent code paths as needed), compare to
`p07_scoring_model.py` (loaded read-only from `work\cand_par03e2`);
`model_path` in the JSON is that pinned worktree.

| group | vectors | mismatches | note |
|---|---:|---:|---|
| apply_coin_gained_multiplier | 140 | 0 | includes NaN/±inf/negative/huge multipliers |
| get_excess_alcohol | 13 | 0 | includes INT_MIN/INT_MAX pairs |
| effective_total_xp | 312 | 0 | incl. rule absent, ~/NaN/inf mults (range-valid difficulty 0/1/2) |
| get_difficulty | 160 | 0 | state byte 0/1/2/255, level count/current variants |
| rank_req_value | 2275 | 200 | **all 200 synthetic out-of-int32 `cvtss2si` caveats** |
| build_rank_thresholds | 145 | 0 | shipped skills + synthetic percent/offset/empty cases |
| is_fam_overkill | 168 | 0 | includes missing component/null-rule/margin cases |
| calc_victory_coin_reward | 7782 | 0 | fam/player/level/rule/multiplier combos, missing asset fallback |
| calc_drink_deck_bonus | 112 | 0 | 16 component patterns x 7 multiplier pairs (is_special values 0/1/2 only) |
| max_player_level | 27 | 0 | rows20/synth/none x rule override presence |
| calc_level_for_xp | 900 | 0 | rows20/synth/none x difficulty 0/1/2 x rule variants x 20 XP values |
| get_cumulative_xp_table | 45 | 0 | rows20/synth/none x difficulty x rule variants |
| **total** | **12079** | **200** | **0 real mismatches; 200 classified synthetic caveats** |

**`rank_req_value` 200 synthetic caveat detail**: the exe
(`0x144df1890`) computes `x = f32(-0.5 - f32(f32(thr)*f32(scale+scale)))` then
`cvtss2si eax, x; sar eax,1; sub r8d,eax` (+ optional adj clamp). When
`|x|` exceeds int32, x86 `cvtss2si` returns the integer-indefinite value
`0x80000000`, so the exe returns e.g. `1073741809` for
`(thr=2147483647, scale=0.68, base=-5, adj=-10)`, while the Python model's
unbounded `round()` returns `1460288881`. All 200 mismatches have this exact
cause (`classification.kind == out_of_int32_cvtss2si_indefinite`,
`matches_x86_indefinite_model == true`, verified for each row); 0 unexplained.
Unreachable by shipped data (shipped thresholds max 46, scales 0.68/0.4/etc.,
base/adj small) — classified as **synthetic-edge caveat**, not a shipped-range
port bug. Native hardware confirmation: `native_cvt_check.cpp` compiled with
`C:\mingw64\bin\g++.exe -O2 -msse2` -> `native_cvt_check.txt`: out-of-range
`_mm_cvtss_si32` yields INT_MIN -> results `1073741809` / `1073741819` /
`1073741824` matching emu, while normal values `(thr 0->0, 1->2, 37->27)`
match both.

### 4. Edge probe on a520f1f1 — 61 cases, 12 mismatches (M1 + M6 independently reproduced)

Because the 12,079-vector corpus used in-range difficulty values
`{0,1,2}`/state byte and `is_special` values only `{0,1,2}`, it cannot see
the uint8 ABI edges or low-byte tests. `edge_probe.py` (own emulator, same pin)
tests input edges -> `edge_probe_results.json` (61 cases, 49 match, 12
mismatch; 2 in-range controls match):

- **M1 — difficulty is `uint8` at the function ABI (10 mismatch rows)**:
  - `effective_total_xp(37, 0x101, Rule{0x84:1.5})` and diff `0xFFFFFF01`:
    model `37` vs exe `55` (exe reads low byte 1 = Hard and applies 1.5;
    model compares full int to `DIFFICULTY_HARD=1` and treats it as Normal).
  - `calc_level_for_xp(30, 0x101/0xFFFFFF01, rows20|synth)`:
    model `2` vs exe `1` (4 rows).
  - `get_cumulative_xp_table(rows20, 0x101/0xFFFFFF01)`:
    model Normal `[0,30,63,100,...,1372]` vs exe Hard
    `[0,33,71,115,...,1934]` (2 rows); synth `[10,30,60]` vs `[12,47,47]`
    (2 rows).
  - Other edge values `0x102,0x1FE,0x1FF,0xFFFFFF02,-1,256,258` match because
    both sides treat them as Normal; 0x101/0xFFFFFF01 are precisely low byte 1.
- **M6 — `CalcDrinkDeckBonus` tests `is_special` low byte only (2 mismatch rows)**:
  components `[alcohol 10, (alcohol 20, is_special 256 or 512)]`:
  model `{sum 30, special_count 1, same 1, bonus 35}` vs exe
  `{sum 30, special_count 0, same 1, bonus 30}` (exe `cmp byte ptr [rsi+0x48],0`
  at `0x144deceb6` sees low byte 0). `is_special 0x101/0x1FF/255` match
  (low byte nonzero). Note `emu_scoring.py` was corrected to write
  `is_special & 0xFF` (it previously normalized truthiness), which is what
  exposed this; the 112 in-range deck cases were re-run after the fix with
  unchanged 0 mismatches.
- **Out of this harness's 12-function scope**: agent-43's M2 (`ApplyLevelRow`
  state/broadcast semantics), M3 (`AddBattleXP` broadcast order), and M5
  (`COIN_ZERO` save-stat value 1 vs 0 in `AddCoinHelper`/`SetCoin`) were not
  independently executed here (those functions are not in the 12-function
  emulator). Agent-43's evidence on the same pin is consistent with this
  probe's M1/M6 results; owner should cite both.

### 5. Rule CDO vs serialized asset (no scoring mismatch)

`cpp_rule_probe.cpp` links the candidate `scoring_recovered.cpp` + `data/json.cpp`
and probes `Rule()`: `values[0x88]=1`, `values[0xF4]=14`, `i32(0x88)=1`,
`xp_multiplier=1`, `initial_alcohol=14`, `game_levels=5`,
`float_modifiers FamAlcoholMaxMultiplier=1 XPMultiplier=1`
(`cpp_rule_probe.txt`). Exe CDO ctor defaults are `0x88=1.0f`, `0xF4=10`,
`0x120=0`; the shipped `DA_MainGameRule` serializes `1.5f`, `14`, `5`, which
the Python `Rule({...})`/JSON override path applies (and `p07_validate`
checks JSON `FamAlcoholMaxMultiplier=1.5` / combo `2.0`). Scoring functions
sampled read `0x84/0xEC/0xF0/0xF4/0x120/0x180`, not the default `0x88`;
the `1.5` override path works. Minor informational note: candidate
`src/gameplay/p87_agent43_fam_level_state.cpp` hardcodes `1.5f` rather than
going through the rule override, while the scoring model/facade exposes the
override — no mismatch observed in the audited scoring functions, flagged
only for the owner's awareness.

### 6. Candidate-side validation on a520f1f1 (for contrast, not a substitute)

- `python tools\gameplay\p07_validate.py --exe` (worktree `work\cand_par03e2`):
  `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
  `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS`,
  `[constants] 111/111 PASS`, `[exe] sha256/size + image_base + fingerprints
  88/88 + data_checks 14/14 PASS`, `OVERALL PASS`
  (`reports/evidence/par03/agent-57/p07_validate_a520f1f1.txt`, sha256
  `b1465a75a585a8b6f921d6d25d6a9c6441d0b9ce3b145dd36ad3d1757aec391d`).
  This verifies corpus self-consistency to the candidate model; it does NOT
  exercise the exe and does not catch M1/M6 (its vectors contain no
  `0x101`-style difficulty or `is_special=256`).
- CMake/Ninja build in `work\par03_e\build_gp` (candidate tree):
  `dg_scoring_tests.exe` **17/17**; `dg_scoring_recovered_tests.exe`
  **414/414** + **19/19** NaN/SSE; `dg_p16_agent47_scoring_facade_tests.exe`
  **8/8**; `dg_p16_agent39_level_data_tests.exe` **8/8** (logs in evidence).
- `python tools\gameplay\p16_agent5_scoring_conformance.py --self-reference`:
  `ok=true`, `414/414` (`agent5_conformance.json`); extra corpus
  `p16_agent5_extra_vectors.json`: `72/72` (`agent5_extra_conformance.json`).
- `dossier` partial items (12) and blockers (15 named, e.g. `B_RULE_UNSERIALIZED`,
  `B_COIN_END_SEMANTIC`, `B_OVERKILL_RUNTIME`, `B_RANK_HELPER`,
  `B_BP_BYTECODE`, `B_RUNTIME_CAPTURE`, ...) remain by design; no console
  capture exists in this environment.

## Changes

- Added helper report `reports/helpers/par03-agent-57.md` (this file).
- Added self-contained evidence `reports/evidence/par03/agent-57/` (32 files +
  `SHA256SUMS.txt`, ~447 KB total; only derived scripts/JSON/tiny text logs, **no
  original binaries, raw assets, or media**):
  - scripts: `pe_lib.py`, `emu_lib.py`, `emu_scoring.py`, `fresh_iostore.py`,
    `extract_scoring_packages.py`, `diff_test.py`, `edge_probe.py`,
    `audit_static.py`, `audit_rawdata.py`, `native_cvt_check.cpp`,
    `cpp_rule_probe.cpp`, `probe_*.py`;
  - results: `static_audit.json`, `rawdata_audit.json`,
    `differential_results.json`, `edge_probe_results.json`,
    `fresh_extract_manifest.json`, `native_cvt_check.txt`,
    `cpp_rule_probe.txt`, `diff_run.log`, `agent5_conformance.json`,
    `agent5_extra_conformance.json`, `p07_validate_a520f1f1.txt`,
    `test_*.txt`.
- **No candidate port source, model, vectors, or board files were modified** by
  this helper. Work products live in `work\par03_e\` on the RDP; durable copies
  are in the evidence directory above.
- Progress note written to `.agent\progress\par03-agent-57.md`.

## Verification

All commands run on this RDP (Windows, PowerShell) on 2027-01-01; paths:

1. Candidate pin check:
   `git -C C:\dgps4-a57\work\cand_par03e2 rev-parse HEAD` ->
   `a520f1f10b4615923f5560f90e2937974afea171`; worktree status clean.
   Model sha256 cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264.
2. Static audit: `cd C:\dgps4-a57\work\par03_e; python -X utf8 audit_static.py`
   -> 88/88 fingerprints, 14/14 data checks, 38 ctor stores (3 expected
   override diffs), 0 mismatches (`static_audit.json` sha256
   `95e04146199ef0d2f43d158f4fe60708015f699efa0a00334471c72952a7329d`).
3. Fresh IoStore extract: `python -X utf8 fresh_iostore.py` /
   `python -X utf8 extract_scoring_packages.py` -> 31/31 raw packages,
   manifest `fresh_extract_manifest.json` sha256
   `b55fff6274a43407578ed6aa4ef90a166a3533c68a0d28dc1af3ade23775acf3`.
4. Raw-data audit: `python -X utf8 audit_rawdata.py` -> **45/45 checks,
   0 mismatches** (`rawdata_audit.json` sha256
   `54a9b65d22f449dc463984e9ddddc5963949f46e3ddad6325ec4ff6ee973f114`).
5. Differential: `python -X utf8 diff_test.py` -> exit 0, `total_vectors
   12079`, `total_mismatches 200`, `real_mismatches 0`,
   `synthetic_edge_caveats 200` (`differential_results.json` sha256
   `b2af3ae7ee6a9b6357196c7256bf08885814ad746f8a87ce2c09ab93e575c9d8`,
   `diff_run.log` sha256
   `e578f9a892379f47641036aa5528a322a1fb78c899cd97df421e9fba71310385`).
6. Edge probe: `python -X utf8 edge_probe.py` -> 61 cases, 49 match,
   12 mismatch (M1 10, M6 2) (`edge_probe_results.json` sha256
   `7dc4697150aba05eb1d4a95fe24d2d0feb008bf27851047625c7166679812c66`).
7. Native SSE: `g++ -O2 -msse2 native_cvt_check.cpp -o native_cvt_check.exe`
   then `.\native_cvt_check.exe` -> 12 rows in `native_cvt_check.txt` sha256
   `1eca9faf5950568642fae70d82c89038609f4222c1ce029a548ffbd09ff79b20`.
8. C++ Rule probe: `cpp_rule_probe.exe` -> `cpp_rule_probe.txt` sha256
   `4c54b8dcbf82b79b1bcdb0ab2867b0b94fc38ad37ec0e0ef94dd1470eb325d88`.
9. Candidate checks: `p07_validate.py --exe` log sha256
   `b1465a75...` (OVERALL PASS); test exes 17/17, 414/414+19/19, 8/8, 8/8;
   conformance 414/414 self-reference and 72/72 extra.
10. Evidence integrity: `reports/evidence/par03/agent-57/SHA256SUMS.txt`
   lists 32 files and hashes (447,492 bytes total).

### Mismatch / caveat list (for owner consolidation)

- **OPEN/MISMATCH on a520f1f1 (confirmed by this probe)**: M1 difficulty ABI
  width (`uint8` low byte in exe vs full int in model) — 10 edge rows; fix:
  mask difficulty to 8 bits at model entry points (`effective_total_xp`,
  `calc_level_for_xp`, `get_cumulative_xp_table`, preview path). Reachability
  from shipped Blueprints is unproven (needs runtime capture), but function
  ABI is exact.
- **OPEN/MISMATCH on a520f1f1 (confirmed by this probe)**: M6
  `CalcDrinkDeckBonus` `is_special` low-byte test — 2 edge rows; fix:
  `(int(is_special) & 0xFF) != 0`; add `is_special=256` vector.
- **OPEN per agent-43, not executed in this 12-function harness**: M2
  `ApplyLevelRow` state/broadcasts, M3 `AddBattleXP` broadcast order, M5
  `COIN_ZERO` payload 1 vs 0 (5 rows); plus agent-43's note that the separate
  `fix03 @ fa616d3c` still leaves M5/M6 open and adds a `+inf` XPMultiplier
  regression.
- **Synthetic edge caveat (not shipped-range)**: 200 `rank_req_value`
  out-of-int32 `cvtss2si` indefinite rows (model unbounded round returns
  1,460,288,8xx vs exe 1,073,741,8xx); optional robustness fix if model is
  expected to match x86 at all int32 inputs.
- **BLOCKED (no evidence available here)**: PS4/PKG console execution and
  live original-game capture; runtime Blueprint/VM/session flow; 12 partial
  dossier items and 15 named blockers remain open (no console PASS is claimed).
  Raw uassets lack property-name ASCII, so raw audit uses positional
  decode/correlations plus candidate JSON and exe ctor anchors; GL05 full
  per-field raw decode is not claimed.
- **Unrelated stale test noted while building**: `tests/gameplay/
  test_p16_agent52_generated_data_literals.py` still expects 6 `*_data.inc`
  files while the tree has 7 (3/20 fail; matches owner/helper agent-15
  observation). Not touched by this helper.

## Handoff / Next steps

- **Owner agent-60 (par03 consolidation)**: incorporate this report as
  P03-E independent evidence on a520f1f1:
  - 12-function in-range differential PASS (12,079 vectors, 0 real mismatches,
    200 classified out-of-int32 `rank_req_value` synthetic caveats);
  - independent reproduction of M1 (10 edge rows) and M6 (2 edge rows) with a
    separate Unicorn emulator; cite agent-43 for M2/M3/M5 and fix03 status;
  - fresh raw-data audit 45/45 checks: DT 20/20 rows, 10/21 skill arrays
    present and **11/21 absent**, rule 1.5f override/2.0f/14/5/4/3/2 and
    no 1.0f or `VictoryCoinMultiplier` ASCII, 5 level assets with no
    `VictoryCoinMultiplier` property, `+0x54` fallback 2 in exe.
- **Fix owners (fix03 / next candidate)**: apply M1 low-byte masks and M6
  low-byte test in `p07_scoring_model.py` + `scoring_recovered.cpp` and update
  vectors; add edge vectors `difficulty=0x101/0xFFFFFF01` and
  `is_special=256`; fix M5 (`COIN_ZERO`=1) and the fix03 `+inf` regression
  identified by agent-43; re-run `p07_validate --exe` and this differential
  (`diff_test.py` + `edge_probe.py`) after fixes — expected in-range 0 real
  mismatches and edge-probe 0 mismatches once M1/M6 are fixed.
- **Console/verification**: PS4 console/PKG and live original capture remain
  BLOCKED here; do not cite this report as runtime/console parity.
- **Secondary row P95-21 (p87 exhaustive vector/harness verification)**: not
  performed in this session; remaining time/next board turn should run the p87
  harness/vectors (candidate has `tools/gameplay/p87_*.py`,
  `tools/rev/p87_*.py`, `analysis/gameplay/p87_*.json`, and a prior
  `reports/helpers/p87-agent-57.md`) against original outputs and report exact
  counts. This P03-E deliverable is complete and ready to validate.
