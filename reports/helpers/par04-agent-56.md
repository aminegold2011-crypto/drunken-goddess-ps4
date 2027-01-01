# par04-agent-56 — P04-B: Level-data generators vs original cooked data

Candidate audited: `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`
(owner agent-27 pin), clean detached worktree
`C:\dgps4-a56\work\wt_cand_par04`. Helper branch: `agent-56/help-par04`.

**Verdict: data parity PASS (0 field mismatches); candidate evidence
reproducibility MISMATCH (stale `levels.json` pins); downstream
WeightScaling consumer MISMATCH.**

## Summary

- `tools/gameplay/gen_p16_agent12_fam_levels.py` default check passes on the
  candidate: `bytes=6981 sha256=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816`,
  `levels=5 items=51 combos=30 random_pair_combos=3 dossier_defaults=9`.
  Running `--write` in a scratch repo copy produced a byte-identical include.
- Field-by-field diff of the generated include, the p08 runtime include, and
  compiled `data/gameplay/levels.json` against original cooked
  `analysis/gameplay/extracted/data/game_levels.json` plus the p08 dossier:
  **0 mismatches**. Counts: 5 levels, 111 rounds, 51 items, 30 combos
  (3 random-pair), 89 override rounds, 9 dossier-default fields, 15 BGM rows,
  3 LevelLooks, 1 return-condition level, 1 SearchFamTexture level;
  WeightScaling occurrences None=72, FamAlcoholHalfDouble=9.
- Fresh extraction from the original cache with a rebuilt `GameplayExtractor`
  reproduced all 59 committed extracted data files byte-for-byte; only
  `index.json` differs by CRLF/LF formatting (parsed JSON equal).
- **MISMATCH:** three p87 verification generators (`p87_fam_level_conformance.py`,
  `p87_agent43_level_state_vectors.py`, `p87_agent57_level_cost_native.py`)
  fail on `2c594d42` because they still pin the pre-`393df311` SHA-256
  `a5c8bc3e...` while `data/gameplay/levels.json` is now `51dc316c...`.
  Commit `393df311` changed only `source.censusSha256` and
  `source.extractedIndexSha256`; level content and 31,352-byte length are
  unchanged. Refreshing the pins in a scratch worktree makes all three pass;
  each regenerated evidence JSON differs from committed by exactly one leaf
  (the source SHA), with all counts/vectors unchanged.
- **MISMATCH:** original exe `UEnum EBCS_FamSkillWeightScaling` is
  `None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2` (VA `0x1478ea2c8`).
  The generator include and wired session adapter correctly use `2`, but
  `src/gameplay/data/model.h` + `loader.cpp` + `rules.cpp` assign
  `FamAlcoholHalfDouble` numeric value `1` and apply mode-1 ratio semantics
  (`0.5` at alcohol 6/max 12) instead of mode-2 half-double (`2.0`). Nine
  cooked entries (3 items + 6 combos in levels 03/04) are affected through the
  compiled-data/rules API; `tests/gameplay/test_rules.cpp:447-463` asserts the
  wrong expectation.

## Findings

### F1 PASS — generator include vs original cooked data

Command on candidate:

```text
python tools\gameplay\gen_p16_agent12_fam_levels.py
ok src/gameplay/p16_agent12_fam_levels_data.inc bytes=6981 sha256=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816
levels=5 items=51 combos=30 random_pair_combos=3 dossier_defaults=9:DA_GameLevel_01.LevelIndex<-dossier,DA_GameLevel_01.RerollCostBase<-dossier,DA_GameLevel_01.FamSkillComboBaseChance<-dossier,DA_GameLevel_01.RandomFamSkillPairCostPercent<-dossier,DA_GameLevel_02.RandomFamSkillPairCostPercent<-dossier,DA_GameLevel_03.RandomFamSkillPairCostPercent<-dossier,DA_GameLevel_04.RandomFamSkillPairCostPercent<-dossier,DA_GameLevel_05.FamSkillComboBaseChance<-dossier,DA_GameLevel_05.RandomFamSkillPairCostPercent<-dossier
```

All parsed fields of `CookedFamLevel` match raw cooked data (or dossier where
the property is absent) across:

| Level | Items | Combos | Random-pair | Chance | Pair % | Dossier LevelIndex | Raw Rounds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DA_GameLevel_01 | 5 | 0 | 0 | 0.0* | 100* | 1* | 3 |
| DA_GameLevel_02 | 7 | 6 | 1 | 0.4 | 100* | 2 | 3 |
| DA_GameLevel_03 | 11 | 9 | 1 | 0.7 | 100* | 3 | 3 |
| DA_GameLevel_04 | 14 | 15 | 1 | 1.0 | 100* | 4 | 3 |
| DA_GameLevel_05 | 14 | 0 | 0 | 0.0* | 100* | 5 | 99 |

`*` = value absent from raw cooked serialization, supplied by the p08 dossier
(9 fields total). Item IDs, float32 weight bits, weight-scaling mode, change
cost, combo pair/random-pair flag, and combo cost all match raw exactly.
`RerollCostBase` is validated against raw/dossier by the generator but not
emitted in `CookedFamLevel`; it lives in `fam_skill_runtime_data.inc` and
`data/gameplay/levels.json`.

The generator header comment says only "Fields absent from raw
DA_GameLevel_01 serialization take the p08 dossier value", but defaults are
also used for L02-L05 pair percent and L05 chance. This is a comment wording
inaccuracy only; the emitted `dossier_defaults=9:` list is accurate.

### F2 PASS — compiled `levels.json`, runtime include, and fresh extraction

- `data/gameplay/levels.json`: 31,352 bytes, SHA-256
  `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`.
  `data/gameplay/index.json` records the same bytes/SHA. Field diff vs raw:
  0 mismatches; raw-absent `LevelIndex`/`RerollCostBase`/combo fields remain
  `null` in L01, all rounds/items/combos/BGM/advance conditions/LevelLook/
  SearchFamTexture/key-item lists match raw.
- `src/gameplay/fam_skill_runtime_data.inc` recovered levels vs raw + dossier:
  0 mismatches (level index, reroll base, chance, item IDs, combo count,
  random-pair count, pair %, all 111 round tuples).
- `python tools\assets\compile_gameplay_data.py --check` rc0:
  `check ok: 25 datasets, index, and fragment match expected bytes (index ce1c8587cbdf, fragment 75ca8457adcf)`.
- `python tools\gameplay\validate_extracted.py` rc0:
  `checks passed: 11778 ... passed 11778 checks`.
- `python tools\gameplay\p16_agent59_fam_data_audit.py` rc0:
  `data audit: checks=22 failures=0`.
- Fresh extraction log `C:\dgps4-a56\work\par04_extractor_run.log`:
  `packages=3651 loadFailures=0 ... 59 data files + index.json; inScope=1294`.
  Comparing `work\par04_extracted_fresh` with committed
  `analysis/gameplay/extracted`: 60/60 file set equal; 59 data files byte-equal
  (including `data/game_levels.json` `d832d43a...`, `data/level_looks.json`
  `2315da3e...`, `inventory.tsv` `f7351d37...`); `index.json` only line-ending
  difference (fresh 25,199 B sha `6d350becf6a2...`, committed 24,409 B sha
  `1163b513fc5e...`; parsed JSON equal).

### F3 MISMATCH — stale `levels.json` hash pins break p87 generators on candidate

Candidate failures (rc1 each):

```text
python tools\gameplay\p87_fam_level_conformance.py
p87_fam_level_conformance: FAIL: source hash changed for data/gameplay/levels.json: expected a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c, got 51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e

python tools\gameplay\p87_agent43_level_state_vectors.py
data/gameplay/levels.json hash changed: 51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e != a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c

python tools\rev\p87_agent57_level_cost_native.py --check
pinned input changed: normalized levels.json C:\...\data\gameplay\levels.json: 51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e != a5c8bc3e...
```

Root cause: commit `393df311` ("refresh data/gameplay source pins ... content
unchanged") changed only `/source/censusSha256`
(`abc96512...` -> `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576`)
and `/source/extractedIndexSha256`
(`6d350bec...` -> `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`)
in all 26 `data/gameplay/*.json` files. `levels.json` length stays 31,352 B
and level content is identical; blob hash matches disk (`e0601ae5...`), no
CRLF artifact.

All remaining `a5c8bc3e...` occurrences found in the candidate tree:

- Functional pins:
  `tools/gameplay/p87_fam_level_conformance.py:72`,
  `tools/gameplay/p87_agent43_level_state_vectors.py:82`,
  `tools/rev/p87_agent57_level_cost_native.py:134`,
  `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`.
- Generated evidence JSON embedding the stale source SHA:
  `analysis/gameplay/p87_fam_level_conformance.json`,
  `analysis/gameplay/p87_agent57_level_cost_native.json`,
  `analysis/gameplay/p87_agent43_level_state_vectors.json`.
- Docs/history/reference metadata: `docs/formats/gameplay_data.md:107`,
  `reports/tasks/x05.md:50`, `reports/helpers/p87-agent-43.md:112`,
  `reports/helpers/p87-agent-41.md:61,299,342`,
  `analysis/bundle/manifest.json` and `analysis/bundle_v2/manifest.json`
  (reference bundle snapshots generated before `393df311`; entry
  `gameplay/levels` still records `a5c8bc3e...`).

Fix reproduced in scratch worktree `C:\dgps4-a56\work\wt_cand_patch`
(2c594d42 + `a5c8bc3e...` -> `51dc316c...` in the 3 tool constants, then
each tool's `--write`; C++ literal at test line 642 still needs the same
one-line update and was not compiled/run here):

```text
python tools\gameplay\p87_fam_level_conformance.py --write
p87_fam_level_conformance: wrote analysis/gameplay/p87_fam_level_conformance.json levels=5 rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132 change_vectors=84 sha256=9107e40a07431b71cc78c9b9947e43d9bdca981ebffd68f83b24b4cdfb12307b bytes=121741
python tools\gameplay\p87_agent43_level_state_vectors.py --write
wrote analysis/gameplay/p87_agent43_level_state_vectors.json: 261672 bytes sha256=543df830c51db4b929b5dde712929cdcd957b10ec0077166bad2d3d64bcdf22c
levels=5 rounds=111 items=51 combos=30 overrides=89 ... total vector entries: 720
python tools\rev\p87_agent57_level_cost_native.py --write
... sha256=287511b79b782ff5d5d3a04589accd5a462a7578ad428dcaf2caef066e2f66f7
```

After that, all three default/check modes pass rc0:
`p87_fam_level_conformance: verified ... sha256=9107e40a...`,
`levels=5 rounds=111 items=51 combos=30 overrides=89 ... total vector entries: 720`,
`p87_agent57_level_cost_native.py --check` rc0 with same counts
(cost_scaler 34, round_data 125, reroll_cost 263, etc.).
Recursive JSON diff candidate vs regenerated shows exactly 1 changed leaf in
each file: `/sources/levels_json/sha256`,
`/source/levels_data_sha256`, and
`/source_of_truth/source_files/normalized_levels_json/sha256` respectively.
Candidate vs regenerated file hashes:
conformance `4d01544b...` -> `9107e40a...`;
vectors `f4df8be3...` -> `543df830...`;
native `22f8ead5...` -> `287511b7...`.

### F4 MISMATCH — `EBCS_FamSkillWeightScaling` consumer enum mapping is wrong

Original shipping exe (`151,393,064 B`, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) static
`UEnum` entry array at VA `0x1478ea2c8` (3 records of `{char* name; int64 value}`,
verified by `tools/rev/par04_agent56_weight_scaling_enum_probe.py`):

| Index | VA of record | Value | Full name |
| ---: | --- | ---: | --- |
| 0 | `0x1478ea2c8` | 0 | `EBCS_FamSkillWeightScaling::None` |
| 1 | `0x1478ea2d8` | 1 | `EBCS_FamSkillWeightScaling::FamAlcoholRatio` |
| 2 | `0x1478ea2e8` | 2 | `EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble` |

The generator `tools/gameplay/gen_p16_agent12_fam_levels.py` maps
`None->0, FamAlcoholHalfDouble->2` (correct), and the wired session adapter
`p16_agent12_fam_session.cpp` -> `fam_skill_runtime.cpp:fam_weight_scaling`
implements mode 2 as `alcohol*2 >= max ? 2.0 : 1.0` (correct). The compiled
`data/gameplay/levels.json` stores the original enum strings (correct).

However, `src/gameplay/data/model.h:73-82` declares
`enum class WeightScaling { None = 0, FamAlcoholHalfDouble }`, making
`FamAlcoholHalfDouble` numeric value 1 and omitting `FamAlcoholRatio` (1).
`src/gameplay/data/loader.cpp:650-652` loads
`"EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble"` into that enum value 1,
and `src/gameplay/rules/rules.cpp:342-349` treats mode 1 as the ratio formula
(`clamp(alcohol/max,0,1)`), not the half-double threshold. Its comment at
`model.h:75-80` and `test_rules.cpp:447-463` claim mode 1 is the serialized
`FamAlcoholHalfDouble`; the exe table shows that is `FamAlcoholRatio=1`, while
the serialized enum value is `2`. For 6/12 this yields 0.5 through the
model/rules API where the original returns 2.0. The 9 affected entries are
`DA_GameLevel_03` item 8 and combos 2-4, `DA_GameLevel_04` item 7 and combos
8-10, `DA_GameLevel_05` item 7.

Required fix: model enum `None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2`;
loader accepts `FamAlcoholRatio` as well and maps each string to its true
value; `fam_weight_scaling_multiplier` keeps ratio for mode 1 and the existing
mode-2 branch for `FamAlcoholHalfDouble`; update `model.cpp` name switch,
comments, and `test_rules.cpp` expectations (tests currently assert 0.5/0.0
for `FamAlcoholHalfDouble` at 6/12 and 0/12).

### F5 Other verifier observations (outside P04-B value diff, evidence hygiene)

- `python tools\gameplay\p87_agent1_state_contract_verify.py --check` fails on
  candidate only because of stale wiring pins from baseline `168298e0`
  (`CMakeLists.txt`, `src/gameplay/CMakeLists.txt`,
  `main_game_session.cpp`, `main_game_session.h`,
  `tests/gameplay/CMakeLists.txt`). With
  `--compiler C:\mingw64\bin\g++.exe` the fresh harness compiled and ran all
  5,192 state rows with 0 mismatches in every group (selector 884, rule change
  2048, alcohol max 1257, gauge 376, bless 55, cost scaler 156, reroll 152);
  rc1 due to those wiring_pin strings only. Plain clang++ 20 failed to compile
  against MSVC STL 14.52 (`STL1000 expected Clang 22 or newer`).
- `python tests\gameplay\test_p16_agent52_generated_data_literals.py` fails
  3/20 because it asserts `files=6` while `src/gameplay/*_data.inc` now has 7
  files; the audit itself reports
  `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0`.
  `fam_skill_runtime_data.inc` was added by `2a0b3a4e` after `e9bfca62`
  refreshed the count to 6; this is pre-existing p16 test drift, not level-data
  content drift.

### F6 PASS — generator negative controls and static probes

Running `gen_p16_agent12_fam_levels.py --repo <scratch copy>` on controlled
mutations:

| Mutation | rc | Error |
| --- | ---: | --- |
| tampered raw `game_levels.json` (+space) | 3 | `sha256 mismatch: expected d832d43a... actual a2c6edb9...` |
| tampered dossier (+space) | 3 | `sha256 mismatch: expected cd39ced1... actual b65e8a9e...` |
| tampered include (`2.0f`->`3.0f`) | 1 | `stale ... existing sha256=c4fbb7c3... recomputed sha256=86d39866...` |
| missing include | 1 | `missing ... (run with --write)` |
| missing raw | 2 | `No such file or directory: ...game_levels.json` |
| missing dossier | 2 | `No such file or directory: ...fam_runtime_recovered.json` |
| malformed raw (`{}`) | 3 | `sha256 mismatch ... actual 44136fa3...` |

Static/unit probes on candidate: `p16_agent39_level_data_probe.py --check`
rc0 `OK 122/122 checks`; `python -m unittest
tests.rev.test_p16_agent39_level_data_probe -v` rc0 `Ran 8 tests ... OK`;
`p87_agent11_level_cost_probe.py --check` rc0 `checks=16 ... CHECK OK`;
`p87_agent39_level_cost_native.py` rc0 `levels=5 rounds=111 vectors=875
mismatches=0 ... CHECK OK`; `p87_agent41_verify.py --no-native` rc0
`check_calls=7 equal_assertions=118 failed_checks=0 vectors=0 failed_vectors=0`
(native mode not run because no candidate CMake build dir; `--no-native`
skips object harness).

## Changes

Added on helper branch `agent-56/help-par04` (based on `origin/main`; no
candidate files were modified in the candidate worktree or `repo` checkout of
candidate):

- `tools/gameplay/par04_agent56_level_data_diff.py` — deterministic stdlib
  diff of raw cooked `game_levels.json` + dossier vs generated session include,
  p08 runtime include, and compiled `levels.json`/index.
- `analysis/parity/par04_agent56_level_data_diff.json` — generated output
  (SHA-256 `35f0339410da4ca018b4b8927fe40650d93f8cf209024e73f72770d51c024179`),
  `ok=true`, 0 mismatches, counts as above.
- `tools/rev/par04_agent56_weight_scaling_enum_probe.py` — stdlib PE probe
  decoding `EBCS_FamSkillWeightScaling` UEnum from the original exe with
  exe size/SHA validation.
- `analysis/parity/par04_agent56_weight_scaling_enum.json` — generated output
  (SHA-256 `1878558a453403af7919264f86cf555477e50c66c470a831ce8b2992839087c9`),
  `None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2 ok=True`.
- `reports/helpers/par04-agent-56.md` — this report.

## Verification

Candidate `2c594d427ecd8ce812937b0572227aa940326d69`, worktree
`C:\dgps4-a56\work\wt_cand_par04`, helper branch
`C:\dgps4-a56\repo` (`agent-56/help-par04`).

```text
python tools\gameplay\gen_p16_agent12_fam_levels.py
-> rc0 bytes=6981 sha256=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816
python tools\gameplay\par04_agent56_level_data_diff.py --repo C:\dgps4-a56\work\wt_cand_par04 --json-out analysis\parity\par04_agent56_level_data_diff.json
-> rc0 ok=True levels=5 rounds=111 items=51 combos=30 random_pairs=3 override_rounds=89 defaults=9 mismatches=0 levels_sha256=51dc316c... include_sha256=86d39866...
python tools\assets\compile_gameplay_data.py --check
-> rc0 check ok: 25 datasets, index, and fragment match expected bytes (index ce1c8587cbdf, fragment 75ca8457adcf)
python tools\gameplay\validate_extracted.py
-> rc0 checks passed: 11778
python tools\gameplay\p16_agent59_fam_data_audit.py
-> rc0 data audit: checks=22 failures=0
python tools\gameplay\p87_agent41_verify.py --no-native
-> rc0 check_calls=7 equal_assertions=118 failed_checks=0
python tools\rev\p16_agent39_level_data_probe.py --check
-> rc0 p16 agent-39 probe: OK 122/122 checks
python -m unittest tests.rev.test_p16_agent39_level_data_probe -v
-> rc0 Ran 8 tests ... OK
python tools\rev\p87_agent11_level_cost_probe.py --check
-> rc0 checks=16 ... CHECK OK
python tools\rev\p87_agent39_level_cost_native.py
-> rc0 levels=5 rounds=111 vectors=875 mismatches=0 ... CHECK OK
python tools\rev\par04_agent56_weight_scaling_enum_probe.py --json-out analysis\parity\par04_agent56_weight_scaling_enum.json
-> rc0 None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2 ok=True
```

Candidate p87 failures (rc1) and scratch-patch passes (rc0) recorded in F3;
fresh extraction comparison recorded in F2; negative controls in F6.

## Handoff / Next steps

1. Apply F3 to the owner branch: change the 4 stale hash literals
   (3 Python tools + `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`)
   to `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`,
   run each generator's `--write`, update `docs/formats/gameplay_data.md:107`,
   and rerun `--check` modes plus the C++ test in a CMake build. Regenerated
   diffs are one source-SHA leaf each as verified in `work\wt_cand_patch`.
2. Fix F4 in `src/gameplay/data/model.h`, `model.cpp`, `loader.cpp`,
   `rules.cpp`, and `tests/gameplay/test_rules.cpp`: restore
   `FamAlcoholRatio=1`, `FamAlcoholHalfDouble=2`; keep mode-1 ratio and mode-2
   half-double; reject/accept enum strings explicitly. `data/gameplay/levels.json`
   itself needs no change (original enum names are already stored).
3. Refresh the five stale `p87_agent1_state_contract_verify.py` wiring pins
   (or record drift with owner approval) so its `--check` evidence is
   reproducible; use `--compiler C:\mingw64\bin\g++.exe` on this RDP.
4. Refresh `tests/gameplay/test_p16_agent52_generated_data_literals.py`
   file-count expectations (6 -> 7) so the p87/p16 suite does not carry a
   spurious failure; regenerate `analysis/bundle*/manifest.json` only if a
   fresh reference bundle is built from this tree.
5. P04-B row conclusion for owner agent-27: level-data **values/schema/counts
   PASS** against original cooked data on `2c594d42`; **candidate evidence is
   MISMATCH** until F3 pins/JSON are refreshed; **WeightScaling consumer
   MISMATCH** (F4) remains a real faithfulness bug in the data/rules path.
