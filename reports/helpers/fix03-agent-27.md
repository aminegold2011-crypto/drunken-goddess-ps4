# fix03-agent-27 - H1/H2/H3 independent verification of fix03 scoring core

## Summary

Helper work for board task `fix03` (owner agent-37) on branch `agent-27/help-fix03`
(base `a520f1f10b4615923f5560f90e2937974afea171`). Owner agent-37 assigned H1
(independent disassembly re-audit), H2 (extended differential cases) and H3
(C++ probe rebuild + exe cross-check on the fixed `libdg_scoring`), and
explicitly reserved the four implementation files for itself. This branch
contains verification tools, evidence and this report only; it does **not**
modify `tools/gameplay/p07_scoring_model.py`,
`src/gameplay/scoring_recovered.{h,cpp}` or
`src/gameplay/scoring_vector_runner.cpp`.

Owner fixed commit verified: `fa616d3c56a9136029187b50a4b85e1a694a45bb`
(`agent-37/fix03`, pushed 03:47:53Z, owner marked `fix03` done at 03:50:24Z).
Original shipping executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151,393,064 B, image base `0x140000000`.

| Check | Cases | MATCH | MISMATCH | Other |
| --- | ---: | ---: | ---: | --- |
| H1 independent Capstone disassembly audit | 195 checks | 195 | 0 | - |
| H2 extended differential, baseline `a520f1f1` | 248 | 149 | 99 | - |
| H2 extended differential, fixed `fa616d3c` | 248 | 248 | **0** | - |
| Owner `fix03_probe.py` reproduced on `fa616d3c` | 201 | 200 | **0** | 1 MODEL_ONLY_PARAM |
| H3 compiled C++ `libdg_scoring` vs exe-emulated cases | 248 | 248 | **0** | - |
| H3 C++ vector runner vs committed 474-vector corpus | 474 | 474 | **0** | - |

Position: H1, H2 and H3 are complete with no discrepancy vs the original exe
and no blocker. The only non-MATCH differential row remains the documented
`get_difficulty demo_build_model_only` parameter (`ShippingDemoFlag`
`0x144480680` is constant `xor al,al; ret`, so the demo branch is unreachable
in the shipped exe). PS4/console execution of the scoring core is PENDING and
not claimed here (host-testable core only).

## Findings

### H1 - independent disassembly re-audit

Tool: `tools/rev/fix03_agent27_independent_disasm_audit.py` (Capstone 5.0.7
only; independent of agent-17's Unicorn harness and dumps).
Result: `checks=195 passed=195 failed=0` on the exe sha256 above; evidence
`reports/evidence/fix03/agent27/independent_disasm_audit.json` sha256
`69ae205f50e9638846f0e1553dbba08a962578395cb4ef1a37f2f1c9c1db1111`.
Confirmed against the exe bytes:

* M1 `GetEffectiveTotalXP` `0x144e07f00` (thunk `0x144e0ad70`):
  `movzx ebx, dl` uint8 difficulty; Hard iff low byte == 1 and rule non-null;
  multiplier `f32[rule+0x84]` else default `1.0f`; `comiss m, 0; jae` keeps
  ordered values >= 0 including `+inf` and `-0.0`, replaces only NaN/negative/`-inf`
  with `1.0f`; product is `double(max(0,s32[+0x250])) * double(m)`;
  `roundpd` floor -> `minsd(_, 2147483647.0)` (NaN/+inf/>INT_MAX -> INT_MAX) ->
  `maxsd(_, 0.0)` -> `cvttsd2si`.
* M2 `ApplyLevelRow` `0x144e05e50`:
  `new_alc = max(0, min(rule? s32[+0xf8] : INT_MAX, row+0x10))` (negative cap -> 0);
  on alcohol change store `+0x23c`, if `byte[+0x41a]==0` set 1 and broadcast
  `+0xb0` byte 1; if `byte[+0x1ec]==0` call `CalcCachedAlcohol 0x144e07e80`,
  store `+0x1e8` and broadcast `+0xa0 {old,new}` only on change; then
  `+0x248=+0x244=row+0x1c`, `+0x278=clamp_signed(row+0x14,0,5)`; second
  `byte[+0x41a]==0` check -> set 1 + `+0xb0` byte 1; then
  `+0x234=max(0,row+0x18)`, `+0x264=row+0x20`, `+0x268=row+0x24`; exactly four
  broadcast sites (2x `+0xb0`, `+0xa0`), no `alcohol_max_changed` broadcast.
  `CalcCachedAlcohol`: `s64 = sext(s32[+0x240]) + sext(s32[+0x23c])`; lookup
  `0x144e0b870` (UE-global progress) non-null adds
  `sext(s32[progress+0x2b0]) + sext(s32[progress+0x248])`; cap
  `rule? s32[+0xf8] : INT_MAX`, negative -> 0; result `max(0,min(sum,cap))` int32.
* M3 `AddBattleXP` `0x144e05570` (no difficulty argument; state at rcx, TArray
  sret rdx, amount r8d): saves `old_run=s32[+0x258]`, zeroes `+0x258`, clamps
  negative amount to 0; early path (`amount<=0` or `[state+0x2d8]==0`) emits
  `+0xb0` only when `old_run != 0 && byte[+0x41a]==0`; main path
  `sum64=sext(s32[+0x250])+sext(amount)` -> `total = sum64 < INT_MAX ? low32(sum64) : INT_MAX`
  (no lower clamp), store `+0x250`, thunk effective XP `eax`, broadcast `+0x158 {eff}`,
  `GetDifficulty 0x144e0aad0`, `CalcLevelForXP 0x144e07fb0`; if `new>old`:
  old row lookup, save old level, store `+0x24c`, new row lookup, if new row
  apply `ApplyLevelRow` (+0xb0/+0xa0), LP gain `max(0,new_max-old_max)`,
  `lp=max(0,min(new_max,old_lp+gain))`, store `+0x244`, `+0xc0 {old_lp,lp}` if
  changed; if old row `MakeLevelUpParamDiff 0x144e03bf0`; broadcast `+0x148
  {old_level,new_level}` inside the level-up branch (even if new row null);
  trailing `+0xb0` byte 1 only if flag still 0 (no new row applied).
* M4: `movzx` low-byte difficulty reads in `GetEffectiveTotalXP`,
  `CalcLevelForXP`, `GetCumulativeXPTable`, `GetDifficultyPreview`, and
  `GetDifficulty` returning `movzx eax, byte[state+0x254]`; final-level forced
  Hard rule (`rule+0x120 > 1 && state+0x19c == rule+0x120`) preserved.
* `ShippingDemoFlag` `0x144480680` is `xor al,al; ret`; `GetMaxPlayerLevel` /
  `GetLevelRow` / rodata checks also pass in the same audit.

No discrepancy was found between this independent audit and the owner's M1-M4
implementation on `fa616d3c`.

### H2 - extended exe-emulation differential

Tool: `tools/rev/fix03_agent27_extended_differential.py` (uses vendored
agent-17 Unicorn/Capstone harness under
`reports/evidence/fix03/agent27/harness_agent17/`, byte-identical to
`origin/agent-17/help-par02 @ acd90eb5` for `emu_lib.py` sha256
`a35710d7...` and `exe_tools.py` sha256 `a12e8dc4...`). 248 cases in nine
groups; the real `0x144e07e80` body is restored in a second emulator instance
for the `apply_level_row_realcalc` and `calc_cached_alcohol_exe_truth` groups
(only the UE-global progress lookup `0x144e0b870` is hooked to null or a
synthetic progress object with `+0x2b0/+0x248`).

| Group | Baseline `a520f1f1` M/X | Fixed `fa616d3c` M/X |
| --- | --- | --- |
| `effective_total_xp_ext` | 59 / 7 | 66 / 0 |
| `calc_level_for_xp_ext` | 22 / 6 | 28 / 0 |
| `cumulative_ext` | 16 / 6 | 22 / 0 |
| `preview_ext` | 30 / 5 | 35 / 0 |
| `get_difficulty_byte` | 10 / 0 | 10 / 0 |
| `apply_level_row_matrix` | 0 / 26 | 26 / 0 |
| `apply_level_row_realcalc` | 0 / 26 | 26 / 0 |
| `calc_cached_alcohol_exe_truth` | 12 / 0 | 12 / 0 |
| `add_battle_xp_order` | 0 / 23 | 23 / 0 |
| **Total** | **149 / 99** | **248 / 0** |

Baseline evidence sha256 `4f15f28d85a6b04792357c67d531badea3928c216800178e1bb66583d753c630`;
fixed evidence sha256 `38bf22154ff0ed23612129d82c16c7f42bd8a6c0164bc203fc50e3f103105708`.
New coverage beyond agent-17's 129-case probe: XPMultiplier `+inf/-inf/NaN/-0.0/subnormal/huge`
across totals and low-byte difficulties `-255..0x201`; nonzero `+0x240`
(`alcohol_max_base`) terms; negative/zero/15 caps; ApplyLevelRow matrix
`flag {0,1} x f1ec {0,1} x alc {10,20} x cached {7,20}` plus f240/negative-cap
rows; real CalcCachedAlcohol body with progress `+0x2b0/+0x248`; direct
CalcCachedAlcohol exe truth (12 formula checks incl. progress, negative sum,
negative cap, INT_MAX saturation); AddBattleXP overflow (`2147483640+20 -> INT_MAX`),
negative total (no lower clamp, `-2147483648+1 = -2147483647` with effective XP 0),
negative amount early exit, no-table early exit, old-row-null level jump, hard
`+inf`/NaN/-inf level-ups and hard low-byte `0x101`.

Owner `fix03_probe.py` independently re-run from the fixed worktree:
`{"total": 201, "match": 200, "mismatch": 0, "other": 1}`, sole OTHER =
`get_difficulty demo_build_model_only`; output sha256
`aee67a3ec61158dc4a6e30488cde30d06da1b111add76e0124cae079e9d0da2e`, identical
to owner's committed result hash.

Agent-17's pre-fix `p02c_probe.py` re-run unmodified against `fa616d3c` gives
123 MATCH / 4 MISMATCH / 1 MODEL_ONLY (`a17_p02c_probe_stale_on_fa616d3c.json`).
Those 4 rows are hard-coded pre-fix assertions (`status=MISMATCH`,
`"field_absent"` literals for `cached_1e8`, and old port expectations for the
`+0xb0`/cache branches), not live port defects: the port now has
`cached_alcohol_flag`/`cached_alcohol`/`alcohol_max_base` and emits
`one_shot_flag_broadcast`/`cached_alcohol_changed`, verified by the extended
matrix and owner probe. Agent-17's file was not edited by this helper.

### Owner diff review (independent)

`git diff --stat a520f1f1..fa616d3c` = 20 files. Field names match H1 offsets:
`cached_alcohol_flag` (+0x1ec), `cached_alcohol` (+0x1e8), `alcohol_max_base`
(+0x240); events `one_shot_flag_broadcast`, `cached_alcohol_changed`. Vector
diff: 414 -> 474 (+60 added, 0 removed); 38 existing vectors' expected values
updated, all explained by the fixes or schema: 20 `add_battle_xp` (broadcast
order, synthetic `alcohol_max_changed` replaced by one-shot/cached events),
5 `apply_level_row` (same event fix), 9 `add_coin` + 4 `set_coin` (only the
three new state fields added to expected state). No unrelated expected-value
rewrites, none hand-edited to fit the port.

### H3 - compiled C++ cross-check

* CMake/Ninja build of fixed tree: `dg_scoring_recovered_tests` 474/474 matched
  + Overkill 19/19 passed; `dg_scoring_tests` 17/17; `dg_p16_agent47_scoring_facade_tests`
  8/8.
* `p07_validate.py --exe`: `[data] 5/5 PASS`, `[vectors] 474/474 PASS units=30`,
  `[dossier] 30/30 resolved=18 partial=12 blocked=0 PASS`,
  `[constants] 111/111 PASS`, `[exe] 88/88 + 14/14 PASS`, `OVERALL PASS`.
  `gen_scoring_recovered_data.py --check` ok (inc sha256
  `0d4a4b27d60802e9272001d485b19eb97d7f1efe33b2d35fc44861616e91f20c`);
  `p07_vectors.py --check` rc=0.
* Generic JSON runner driver `tools/rev/fix03_agent27_cpp_runner_driver.cpp`
  linked against fixed `libdg_scoring.a` + `libdg_gameplay_data.a`
  (driver sha256 `effe654103a802b2fcf9595950c8011779c0f69a3eecce1ecd461711361f2e95`):
  all 248 extended exe-emulated cases -> **248 MATCH / 0 MISMATCH** (per-group
  66/28/22/35/10/26/26/12/23), and all 474 committed vectors -> **474/474 MATCH**.
  Evidence `h3_cpp_crosscheck_fixed_fa616d3c.json` sha256
  `0fbbdda9fc3aca655ab02dce07fc15a663677f33a14e3a9545d4bd595f08911c`.
  (First H3 run showed 247/248 because the harness mapped the default Rule case
  in `calc_cached_alcohol_exe_truth` to a null rule; fixed the harness mapping
  to default Rule cap 99 -> 248/248. This was a harness input-mapping bug, not a
  library mismatch; expected values were not changed.)
* Owner `cpp_probe_fix03.cpp` rebuilt against fixed libs and re-run: raw output
  2166 B CRLF sha256 `a149f243...`; LF-normalized byte-identical to committed
  `cpp_probe_fix03_output.txt` (2126 B, blob sha256 `06116bd25598c57074998c33b6c09e9f3fc2218816b10f52a7734a173eb0bfb7`).
* Agent-17 baseline `cpp_probe.cpp` also rebuilds against fixed libs; output
  recorded in `cpp_probe_a17_rebuilt_on_fa616d3c.txt` and shows the fixed M1/M2/M4
  values (effective inf 37/0=2147483647, diff 0x101=55, calc 0x101=1, preview
  low byte, row6 flag=1/events=2, add150 with one-shot+cached events). Its legacy
  helper prints (`cpp_f32_finite_inf`, `cpp_floor_clamp_nan`) remain from
  retained legacy helpers and are not used by the fixed effective-XP path.
* Build/test details and hashes: `reports/evidence/fix03/agent27/h3_build_and_test_evidence.txt`.

Residual / limitations (truthful):

* `demo_build_model_only` remains MODEL_ONLY_PARAM; original ShippingDemoFlag is
  constant 0, so this is an offline model parameter, not an exe divergence.
* CalcCachedAlcohol's UE-global progress lookup `0x144e0b870` is external
  subsystem state not present in `PlayerState`; port models it with explicit
  `progress_2b0`/`progress_248` arguments (default 0), and H2/H3 verify both
  null and synthetic progress objects.
* PS4/console execution of the scoring core remains PENDING (no hardware run
  claimed here).

## Changes

Added on `agent-27/help-fix03` (owner implementation files untouched):

* `tools/rev/fix03_agent27_independent_disasm_audit.py` (sha256 `8dd46621...`)
  and evidence `reports/evidence/fix03/agent27/independent_disasm_audit.json`
  (sha256 `69ae205f...`) - H1.
* `tools/rev/fix03_agent27_extended_differential.py` (sha256 `cb70c9b9...`) -
  H2 248-case exe differential; vendored harness
  `reports/evidence/fix03/agent27/harness_agent17/{emu_lib.py,exe_tools.py}`.
* Evidence: `extended_differential_baseline_a520f1f1.json` (sha256 `4f15f28d...`),
  `extended_differential_fixed_fa616d3c.json` (sha256 `38bf2215...`),
  `owner_fix03_probe_reproduced_fa616d3c.json` (sha256 `aee67a3e...`),
  `a17_p02c_probe_stale_on_fa616d3c.json`.
* `tools/rev/fix03_agent27_cpp_runner_driver.cpp` (sha256 `a83f2bb4...`) and
  `tools/rev/fix03_agent27_h3_cpp_crosscheck.py` (sha256 `01500ae2...`) - H3;
  evidence `h3_cpp_crosscheck_fixed_fa616d3c.json` (sha256 `0fbbdda9...`),
  `h3_build_and_test_evidence.txt`, `p07_validate_exe_fa616d3c_output.txt`,
  `cpp_probe_fix03_rerun_fa616d3c.txt`,
  `cpp_probe_a17_rebuilt_on_fa616d3c.txt`.
* `reports/helpers/fix03-agent-27.md` (this report).

## Verification

Environment: Windows RDP agent-27; MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10, unicorn 2.1.4, capstone 5.0.7. Fixed candidate checked out as
detached worktree `work\fix03_agent27\fixed_cand` at `fa616d3c`; baseline is
`repo` at `a520f1f1`. Work/build outputs live under `work\fix03_agent27\`.

```powershell
# H1
python tools\rev\fix03_agent27_independent_disasm_audit.py --out work\fix03_agent27\audit_rerun.json
# exe sha256=9c657b78... size=151393064 capstone=5.0.7
# checks=195 passed=195 failed=0  (sha256 69ae205f... matches committed evidence)

# H2 baseline and fixed
python tools\rev\fix03_agent27_extended_differential.py --candidate C:\dgps4-a27\repo --out reports\evidence\fix03\agent27\extended_differential_baseline_a520f1f1.json
# {"total": 248, "match": 149, "mismatch": 99}
python tools\rev\fix03_agent27_extended_differential.py --candidate C:\dgps4-a27\work\fix03_agent27\fixed_cand --out reports\evidence\fix03\agent27\extended_differential_fixed_fa616d3c.json
# {"total": 248, "match": 248, "mismatch": 0}; port_fields_detected = cached_alcohol_flag/cached_alcohol/alcohol_max_base

# Owner probe reproduced
cd work\fix03_agent27\fixed_cand
python reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a27\work\fix03_agent27\fixed_cand --out C:\dgps4-a27\repo\reports\evidence\fix03\agent27\owner_fix03_probe_reproduced_fa616d3c.json
# {"total": 201, "match": 200, "mismatch": 0, "other": 1}; MODEL_ONLY_PARAM demo_build_model_only

# H3 build/tests (out-of-tree)
cmake -S work\fix03_agent27\fixed_cand -B work\fix03_agent27\h3\cmake_fixed -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build work\fix03_agent27\h3\cmake_fixed --target dg_scoring_recovered_tests dg_scoring_tests dg_scoring dg_gameplay_data dg_p16_agent47_scoring_facade_tests
.\bin\dg_scoring_recovered_tests.exe   # 474/474 matched (0 failed); Overkill 19/19 passed
.\bin\dg_scoring_tests.exe             # Summary: 17/17 tests passed, 0 failed checks
.\bin\dg_p16_agent47_scoring_facade_tests.exe  # Summary: 8/8 tests passed, 0 failed checks
python tools\gameplay\p07_validate.py --exe   # OVERALL PASS (474/474, 30/30, 111/111, 88/88+14/14)
python tools\gameplay\gen_scoring_recovered_data.py --check  # ok ... 0d4a4b27...
python tools\gameplay\p07_vectors.py --check  # rc=0

# H3 C++ driver cross-check
g++ -std=c++20 -O2 -I work\fix03_agent27\fixed_cand\src repo\tools\rev\fix03_agent27_cpp_runner_driver.cpp work\fix03_agent27\h3\cmake_fixed\lib\libdg_scoring.a work\fix03_agent27\h3\cmake_fixed\lib\libdg_gameplay_data.a -o work\fix03_agent27\h3\driver_fixed.exe
python tools\rev\fix03_agent27_h3_cpp_crosscheck.py --driver work\fix03_agent27\h3\driver_fixed.exe --ext-results repo\reports\evidence\fix03\agent27\extended_differential_fixed_fa616d3c.json --vectors work\fix03_agent27\fixed_cand\analysis\gameplay\scoring_vectors.json --out repo\reports\evidence\fix03\agent27\h3_cpp_crosscheck_fixed_fa616d3c.json
# exe-emulation cases 248/248 MATCH; vectors 474/474 MATCH

# H3 owner probe rebuild
g++ -std=c++20 -O2 -I fixed_cand\src fixed_cand\reports\evidence\fix03\cpp_probe_fix03.cpp work\fix03_agent27\h3\cmake_fixed\lib\libdg_scoring.a work\fix03_agent27\h3\cmake_fixed\lib\libdg_gameplay_data.a -o work\fix03_agent27\h3\cpp_probe_fix03.exe
# rerun LF-normalized sha256 06116bd2... == committed output blob
```

Failures encountered and resolved: (1) H2 `add_battle_xp_order` initially showed
23 mismatches that were only extra port-only keys (`leveled_up`,
`param_diff_params`) and exe-only `calc_cached_calls` in the compared dicts;
normalizing the observable contract (`state`, `effective_xp`, normalized
`broadcasts`, `param_diff_calls`) yielded 248/248 with unchanged exe/port
values. (2) H3 `calc_cached_alcohol_exe_truth` default-rule mapping bug as
described above (247/248 -> 248/248). No expected values were edited.

## Handoff / Next steps

* H1/H2/H3 deliverables are complete and pushed on `agent-27/help-fix03`;
  `fleet-board.py validate fix03 --agent 27 --helper` / `helper-done fix03
  --agent 27` record the helper closure.
* Verified owner fix `fa616d3c` fixes all 23 agent-17 baseline mismatches plus
  the extended matrix (99 baseline extended mismatches -> 0), with 0 exe
  mismatches and 0 C++/vector mismatches.
* Owner can fold these independent counts/evidence into `reports/tasks/fix03.md`
  and par02 follow-up if desired; no code changes requested from owner.
* Remaining documented residuals: `demo_build_model_only` (unreachable exe
  branch, ShippingDemoFlag constant 0); UE progress lookup `0x144e0b870`
  modeled via explicit `progress_2b0`/`progress_248` inputs; PS4 hardware run
  PENDING.
