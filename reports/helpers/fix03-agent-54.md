# fix03 — agent-54 independent verification of reopened scoring-core delivery (`8a4bf131`)

## Summary

Independent verification of owner agent-37's reopened `fix03` head
`8a4bf1317a0d870c5e085b37bda5af19b97a8685` (`origin/agent-37/fix03`,
worktree `C:\dgps4-a54\work\fix03_a54\wt_owner`, clean) is **PASS** for the
three reopened scoring-core corrections (real `_finite` IAT gate, M5
`COIN_ZERO` payload `1`, M6 `is_special & 0xFF`) and for the refreshed
476-vector corpus/tests. Re-run from a fresh worktree on this RDP against the
original shipping exe:

* Reopened 197-case adapted differential: **197/197 MATCH, 0 MISMATCH**
  (baseline `fa616d3c`: **186 MATCH / 11 MISMATCH**; same 11 mismatch set as
  agent-43's committed baseline). `results` SHA-256
  `c612e0a16e6b7c1ef6f93c80227e1034d70c6136adb012c4674806ccd0f6497c`.
* Owner 201-case `fix03_probe.py`: **201 total / 200 MATCH / 0 MISMATCH / 1
  `MODEL_ONLY_PARAM`** (`demo_build_model_only`, ShippingDemoFlag constant 0;
  baseline: 203 / 191 MATCH / 11 MISMATCH / 1 other, 203 because the probe
  appends `_result` subcases only on mismatch).
* Portable owner extra M5/M6 probe: **6/6 MATCH** (baseline 3/6, 3 MISMATCH).
* Agent-54 independent adversarial edge probe: **96/96 MATCH** (baseline 71
  MATCH / 25 MISMATCH), covering finite/non-finite float corners, difficulty
  low-byte truncation, `is_special` negative/high-bit/mixed components, and
  `COIN_ZERO` on all helper/wrapper paths.
* Independent PE/Capstone anchor verification: **12/12 checks ok**, including
  real IAT `0x1468F2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite`.
* `p07_validate.py --exe`: **OVERALL PASS** (476/476 vectors, dossier 30/30,
  constants 111/111, exe fingerprints 88/88, data checks 14/14).
* C++ (g++ 15.2.0, CMake 4.5.0, Ninja 1.13.2): all scoring targets build and
  pass (`dg_scoring_recovered_tests` 476/476 + Overkill 19/19,
  `dg_scoring_tests` 17/17, `dg_p16_agent47_scoring_facade_tests` 8/8,
  `dg_scoring_ui_recovered_tests` 96/476 slice, `dg_scoring_ui_p16_agent7_crosscheck`
  121/121, `dg_p16_agent5_scoring_conformance` harness 476/476 + extra
  72/72, `p16_agent5_scoring_conformance.py --audit-corpus` PASS).

No scoring-core defect was found on `8a4bf131`. One **non-scoring packaging
defect** was found in the owner's archived evidence scripts: they hardcode
`C:\dgps4-a37\repo` and `extra_m5_m6.py` imports `par03_probe43_fix03b`
directly, so unmodified execution on a different RDP fails with
`ModuleNotFoundError: No module named 'p07_scoring_model'`. See Findings.

## Findings

### Confirmed: reopened anchors are real and match the implementation

Independent script `reports/evidence/fix03/agent54/verify_anchors_a54.py`
(pefile 2024.8.26 + Capstone 5.0.7) read the original exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, image base `0x140000000`) and confirmed 12/12:

* `0x144E07F57` raw bytes `ff15b3a9ae01` -> RIP target `0x1468F2910`; PE
  import lookup resolves that slot to
  `api-ms-win-crt-math-l1-1-0.dll!_finite` (so `_finite(+inf/-inf/NaN)=0`).
* `0x144E07F5D` `85c07408` (`test eax,eax; je 0x144E07F69`) and
  `0x144E07F61` `0f57c00f2ff07308` (`xorps; comiss xmm6,xmm0; jae`) route
  non-finite/negative multipliers to the `1.0f` constant at `0x146926338`
  (`0000803f`); finite `>=0` keeps the multiplier; clamp constant
  `2147483647.0` double at `0x14695A190`; `0x144E07F17` `0fb6da`
  (`movzx ebx,dl`) confirms uint8 difficulty truncation.
* `0x144E12810` `41b001e9` = `mov r8b,1; jmp 0x144E12820` (SetCoin wrapper).
* `0x144E128B5` `488d151ca3b202` -> `0x14793CBD8` UTF-16 `"COIN_ZERO"`;
  `0x144E128C6` `41b801000000` = `mov r8d,1`; `0x144E128D2` `e80975fcff`
  calls `0x144DD9DE0` (AddSaveStat) with value 1 (M5).
* `0x144DECEB6` `807e48007403` = `cmp byte ptr [rsi+0x48],0; je +3`;
  `0x144DECEBC` `41ff07` = `inc dword ptr [r15]` (only low byte of
  `is_special` gates the special count; M6).

Code review of `fa616d3c..8a4bf131` confirmed `_f32_finite_nonneg_or_one` /
`f32_finite_nonneg_or_one` restored, `COIN_ZERO` emits value `1`, and
`is_special & 0xFF` used in both `tools/gameplay/p07_scoring_model.py`
(L1414) and `src/gameplay/scoring_recovered.cpp` (plus result-UI oracle
`p16_agent4_result_ui_oracle.py` L560). C++ `DeckDrinkComponent::is_special`
is a bool populated from the parsed low byte; no residual raw-int truthiness
issue found in `src/scoring_ui/recovered_result_composition.cpp`.

### Confirmed: reopened differential behavior (own worktrees, own RDP)

Worktrees: `wt_owner` @ `8a4bf131`, `wt_base` @ `fa616d3c`, probe source
`wt_a43` @ `1eb287ab`. The owner-archived adapted probe's only differences
from agent-43's are `WORK`/`CAND` paths and candidate metadata fields; I ran
a path-portable copy (`a54_probe43.py`, changes only `A54_CAND`/`A54_OUT`
hooks). Results:

* `a54_owner_197.json`: 197/197 MATCH; groups static 4, effective_total_xp
  19, thunk 5, get_difficulty 8, calc_level_for_xp 26,
  get_cumulative_xp_table 6, get_difficulty_preview 6, apply_level_row 11,
  add_battle_xp 19, apply_coin_gained_multiplier 16, get_excess_alcohol 6,
  is_fam_overkill 9, calc_victory_coin_reward 18, add_coin_helper 19,
  set_coin_wrapper 4, calc_drink_deck_bonus 21; non-MATCH list empty.
  LF-normalized file sha256
  `3c13b38ce56a3ba279166fe640acd5a9fa029b1602262213a5ad3ff9d2d96b3e`
  equals owner committed
  `reports/evidence/fix03/par03_agent43_results_fix03b.json`; canonical
  results-array digest
  `c612e0a16e6b7c1ef6f93c80227e1034d70c6136adb012c4674806ccd0f6497c`.
* `a54_base_197.json`: 186 MATCH / 11 MISMATCH; exact mismatches:
  `effective_total_xp hard_posinf_37/_0/_neg5` (port INT_MAX vs exe 37/0/0),
  `get_difficulty_preview posinf_mult`, `add_battle_xp
  posinf_mult_hard_broadcast_sequence`, `add_coin_helper
  old100_to_0/old100_neg10_to_0/old50_neg_cap_to_0` (COIN_ZERO 0 vs 1),
  `set_coin_wrapper set_0_from_300/set_neg5_clamp0` (0 vs 1),
  `calc_drink_deck_bonus special_raw_256_byte0` ([30,1,1,35] vs
  [30,0,1,30]). Canonical results digest
  `eca52d034cada524ab7b9a695c4f8592cab133844d5f97bd3bb5a6afa9d7e639`
  equals agent-43's committed baseline.
* Owner `fix03_probe.py --candidate <worktree>`: head `a54_owner_probe201.json`
  = 201 total / 200 MATCH / 0 MISMATCH / 1 `MODEL_ONLY_PARAM`
  (`demo_build_model_only`, ShippingDemoFlag `0x144480680` is `xor al,al; ret`
  in the shipping exe so the demo-build branch is port-parameter-only);
  baseline `a54_base_probe201.json` = 203 total / 191 MATCH / 11 MISMATCH /
  1 other. Head LF-normalized sha256
  `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125`
  equals owner committed `fix03_probe_results.json`.

### Confirmed: extra and independent edge probes

* Owner `extra_m5_m6.py` copied with only the import switched from
  `par03_probe43_fix03b` to `a54_probe43` (`a54_extra_m5_m6.py`): head 6/6
  MATCH (`special_raw_257/512/-1/65537`, `flag1_old50_to_0_coin_zero_payload`,
  `helper_old100_to_0_gain_false_coin_zero`); baseline 3/6 (mismatches:
  `special_raw_512_byte0`, both COIN_ZERO payload cases, port value 0 vs exe 1).
* Agent-54 `edge_probe_a54.py` (96 cases, exe Unicorn vs port model; all
  component lists <=3 distinct alcohol keys, see limitation below): head
  **96/96 MATCH**; baseline **71 MATCH / 25 MISMATCH**. Groups:
  effective_total_xp 27 (baseline 24/3; +inf mismatches only, -inf/NaN/sNaN/
  -0.0/subnormal/f32max/tiny-negative/0.5/2/intmax overflow all matched),
  get_difficulty_preview 12 (baseline 10/2; +inf total0 and diff 0x201),
  add_battle_xp 12 (baseline 11/1; +inf mult, all NaN/-inf/0.5 paths match),
  calc_drink_deck_bonus 29 (baseline 19/10; raw `is_special`
  0/2/3/255/256/257/258/511/512/513/65535/65536/65537/0x7FFFFFFF/0x80000000/
  0xFFFFFFFF/-1/-2/-255/-256/-257/0x01000001/0x1000000 and mixed 4-component
  combos all matched head; baseline mismatched all low-byte-zero values),
  add_coin_helper 10 (baseline 4/6), set_coin_wrapper 6 (baseline 3/3).
  Head canonical results-array digest
  `bedfe88896811b90eab4a28e5ad9805c23fb554952b99c265d81cb344991ca58`
  (baseline `1412d0c4f84fa006e32bdf176efac04333cd33dc0739597cb305f9d35c3552aa`);
  no mismatch found.
* Limitation found in the shared Unicorn TMap harness (not a game/port bug):
  `calc_drink_deck_bonus` emulation with **4 distinct** `alcohol` keys hits
  `UC_ERR_FETCH_UNMAPPED` in the TMap grow path; 4 components with <=3
  distinct keys emulate correctly and are included. This also affects the
  owner probe if extended past 3 distinct keys. Documented in evidence
  README.

### Confirmed: validator, static checks, C++ and Python suites

* `python tools\gameplay\p07_validate.py --exe` on `wt_owner`:
  `OVERALL PASS` (data hashes 5/5, vectors 476/476 units=30, dossier 30/30
  resolved=18 partial=12 blocked=0 referenced_vectors=476, constants 111/111,
  exe fingerprints 88/88, data_checks 14/14).
* `python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus`:
  PASS, 476 vectors / 476 unique IDs / 61 runners / 30 units, canonical
  sha256 `20fbaaa6d9215702d7150c9e5d1d5e0ddfd13c3acf925c7cb0b1c0e94c0033ec`.
* `python tools\gameplay\gen_scoring_recovered_data.py --check`: ok,
  `src\gameplay\scoring_recovered_data.inc` sha256
  `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
* `python tools\gameplay\p16_agent4_static_audit.py`: total 366 checks,
  0 failed. `python tools\gameplay\p16_agent4_result_ui_oracle.py --check`:
  crosschecked 109 p07 vectors, differences=0 known=0 unexpected=0, check OK.
* Owner report's 15 file sha256 values were compared against actual
  `wt_owner` files: all 15 matched (LF-normalized committed hashes).
* C++ build: `cmake -S wt_owner -B build_owner -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON`
  configured; scoring targets built cleanly. Test outputs:
  `dg_scoring_recovered_tests.exe`: 476/476 vectors, Overkill 19/19;
  `dg_scoring_tests.exe`: 17/17 (0 failed checks);
  `dg_p16_agent47_scoring_facade_tests.exe`: 8/8;
  `dg_scoring_ui_recovered_tests.exe`: 96/476 matched (deck=15; 380
  out-of-slice); `dg_scoring_ui_p16_agent7_crosscheck.exe`: 121/121 handled;
  `dg_scoring_ui_p16_agent29_tests.exe`: 10/10; `dg_scoring_ui_tests.exe`:
  11/11; `ctest -R "scoring|p16_agent47"`: 8/8 passed (after building
  `dg_scoring_ui_tests`, which was not in my first partial target list).
* `p16_agent5_scoring_conformance.py --harness build_owner/bin/dg_p16_agent5_scoring_conformance.exe
  --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json`:
  compare:p07_476 476/476 PASS, compare:extra 72/72 PASS, result PASS.
* Rebuilt owner `cpp_probe_fix03.cpp` against `build_owner` libs: output is
  byte-identical (LF-normalized) to owner's committed
  `cpp_probe_fix03_output.txt`, sha256
  `3d9de655a5e7a7d8c99f3aaf8a4b64cbb7ebd4cc88dc4f3f600dbdcfdcde01ec`;
  M1/M3/M4/M5/M6 lines all show expected head values (M1_inf_37=37,
  M1_inf_0=0, M1_inf_neg5=0, M3_posinf_hard total=47 eff=47 level=2,
  M5 COIN_ZERO value=1, M6 raw256 -> special=0 bonus=30, raw257 -> 1/35).
* Python: targeted `pytest tests/gameplay/test_p16_agent57_cleanroom_audit.py
  tests/gameplay/test_p16_agent45_signed_number.py
  tests/gameplay/test_p16_agent4_result_ui_audit.py -q` = 44 passed, 1 skipped,
  39 subtests passed. Full `pytest tests/gameplay -q` = 3 failed, 538 passed,
  2 skipped, 599 subtests passed; all 3 failures are in
  `tests/gameplay/test_p16_agent52_generated_data_literals.py` (expects 6
  `*_data.inc` files, audit reports 7). I reproduced the same 3 failures on
  baseline `wt_base` (3 failed, 17 passed in that file), confirming they are
  pre-existing and outside fix03 (owner notes fix exists on fix07 `86b62eb6`;
  not duplicated here).

### Non-blocking defect: archived probe/extra scripts are not portable

`reports/evidence/fix03/par03_probe43_fix03b.py` (and owner's
`extra_m5_m6.py`) contain `CAND = Path(r"C:\dgps4-a37\repo")` and
`extra_m5_m6.py` does `import par03_probe43_fix03b as P`. On this RDP,
running the archived `extra_m5_m6.py` directly raises
`ModuleNotFoundError: No module named 'p07_scoring_model'` because
`C:\dgps4-a37\repo` does not exist here; the probe likewise reads a
nonexistent path. I did not modify owner files; I ran portable copies
(`a54_probe43.py` with `A54_CAND`/`A54_OUT`, and `a54_extra_m5_m6.py` with
its import changed), preserving all case logic. Recommend owner make
`CAND`/output env-overridable and update extra's import in a follow-up (or
accept agent54 copies as the portability reference). This does not affect
scoring correctness.

### Branch ancestry note

`8a4bf131` has merge-base `f585f5dc9a8c41484d01be2769638dcebfec9efd` with
`origin/main` (`c51e213`, fix12), so the owner branch omits main commits after
that merge-base (including fix12). This is expected for a task branch and is
an integrator concern, not a fix03 finding; flagging so the integrator sees
the exact tested tree lacks post-merge main commits.

## Changes

Helper branch `agent-54/help-fix03` only; no production code, model, vectors,
or owner evidence were modified. Added:

* `reports/helpers/fix03-agent-54.md` (this report).
* `reports/evidence/fix03/agent54/README.md` and `SHA256SUMS.txt`.
* `reports/evidence/fix03/agent54/verify_anchors_a54.py` +
  `anchors_a54.json` (independent PE/Capstone anchor verifier and output).
* `reports/evidence/fix03/agent54/a54_probe43.py`,
  `par03_emu43.py`, `a54_extra_m5_m6.py`, `edge_probe_a54.py` (portable
  harness copies / independent edge probe).
* `reports/evidence/fix03/agent54/a54_owner_197.json`,
  `a54_base_197.json`, `a54_owner_probe201.json`,
  `a54_base_probe201.json`, `a54_extra_m5_m6_owner.json`,
  `a54_extra_m5_m6_base.json`, `a54_edge_owner.json`, `a54_edge_base.json`,
  `cpp_probe_a54_output.txt` (derived evidence only; no exe bytes).

## Verification

Commands run on `C:\dgps4-a54` (PowerShell, Python 3.12.10, g++ 15.2.0):

```powershell
cd C:\dgps4-a54\work\fix03_a54
python verify_anchors_a54.py
# 12/12 ok, all_checks_ok True (saved anchors_a54.json)

$env:A54_CAND='C:\dgps4-a54\work\fix03_a54\wt_owner'
$env:A54_OUT='...\evid\a54_owner_197.json'
python probe\a54_probe43.py
# SUMMARY {'MATCH': 197} total 197
$env:A54_CAND='C:\dgps4-a54\work\fix03_a54\wt_base'
$env:A54_OUT='...\evid\a54_base_197.json'
python probe\a54_probe43.py
# SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197

python probe\a54_extra_m5_m6.py   # with A54_CAND=wt_owner -> total 6 match 6
                                   # with A54_CAND=wt_base  -> match 3 mismatch 3
python edge_probe_a54.py          # wt_owner -> 96 MATCH; wt_base -> 71/25

cd C:\dgps4-a54\work\fix03_a54\wt_owner
python tools\gameplay\p07_validate.py --exe
python tools\gameplay\gen_scoring_recovered_data.py --check
python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus
python tools\gameplay\p16_agent4_static_audit.py
python tools\gameplay\p16_agent4_result_ui_oracle.py --check
python -m pytest tests\gameplay\test_p16_agent57_cleanroom_audit.py tests\gameplay\test_p16_agent45_signed_number.py tests\gameplay\test_p16_agent4_result_ui_audit.py -q
python -m pytest tests\gameplay -q

cmake -S C:\dgps4-a54\work\fix03_a54\wt_owner -B C:\dgps4-a54\work\fix03_a54\build_owner -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
ninja -C C:\dgps4-a54\work\fix03_a54\build_owner -j 4 <scoring test targets>
ctest --test-dir C:\dgps4-a54\work\fix03_a54\build_owner -R "scoring|p16_agent47" --output-on-failure -j 4
python tools\gameplay\p16_agent5_scoring_conformance.py --harness C:\dgps4-a54\work\fix03_a54\build_owner\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
```

All outputs/hashes/counts are recorded in the evidence JSONs and summarized
in Findings above. No PS4/Orbis hardware execution is claimed (host-only
scoring core verification, console hardware still PENDING).

## Handoff / Next steps

* Scoring-core closed: `8a4bf131` resolves all 11 baseline mismatches and adds
  no regressions across 197-case, owner 201-case, extra 6-case, and agent-54
  96-case exe differentials; C++/validator/tests pass. Recommend integrator
  merge once the reopened par03 helper confirmations are in.
* Owner follow-up (non-blocking): make
  `reports/evidence/fix03/par03_probe43_fix03b.py` and `extra_m5_m6.py`
  portable (env-overridable candidate/output paths and import of the adapted
  module), and consider documenting the Unicorn TMap >=4-distinct-key
  limitation for future probe authors.
* Integrator ancestry check: owner branch `8a4bf131` is based on `f585f5dc`
  and does not include post-merge main commits (e.g., fix12 `c51e213`); merge
  or rebase as required by the integration queue.
* Pre-existing `test_p16_agent52_generated_data_literals.py` 6-vs-7 failure
  remains outside fix03 scope (fix exists on fix07 `86b62eb6`); do not gate
  fix03 on it.
