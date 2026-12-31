# p16 — independent search-rule real-exe verification + conformance vectors (helper agent-29)

## Summary

Independent real-exe verification of the p06 search/collection rules, built from
the restored shipping Windows executable with a full-body Unicorn CPU emulator
(no reliance on any other agent's model) plus a strict differential conformance
adapter against the recovered `native_*` API in `src/gameplay/search_collection.h`.

Delivered:

- `tools/rev/p16_agent29_search_probe.py` — PE/static recognizer + Unicorn
  full-body emulator for three p06 functions: `CountUnlockedSpecialDrinks`
  (`0x144dcdac0`), `SoulEligibility` (`0x144e2f600`) and
  `GetEffectiveRequiredCoin` (`0x144e2d9e0`), with `HasFinalLevelFlag`
  (`0x144e0c540`) and keyed-flag lookup (`0x144e0bdb0`) hooked inside eligibility.
- `analysis/rev/p16_agent29_search_vectors.json` — 88 real-exe vectors (schema
  `p16_agent29_search_vectors_v1`): 15 `count_unlocked_special_drinks`, 24
  `required_coin`, 49 `soul_eligibility`, plus 40 static anchors and full
  observed return value/hook/instruction counts.
- `tests/gameplay/p16_agent29_search_exe_conformance.cpp` — thin JSONL adapter
  over `native_required_coin`, `native_soul_eligibility` and the
  `NativeEligibilityObject`/`NativeEligibilityInput` structs.
- `tools/gameplay/p16_agent29_search_conformance.py` — provenance-pinned driver
  that translates vectors, runs the compiled adapter, classifies matches,
  known-open mismatches and unexpected mismatches, and supports a strict mode.
- `tests/gameplay/test_p16_agent29_search_conformance.py` — 10 unit tests
  (provenance, translation, final-flag/flag-key/coin bit fidelity, transcript
  evaluation, tamper/missing/error/extra negative controls, guarded end-to-end
  compile+run when the native API is present).
- `tests/gameplay/CMakeLists.txt` — additive guarded target
  `dg_p16_agent29_search_exe_conformance` + ctest
  `gameplay.p16_agent29_search_exe_conformance` that only enables when the
  agent-51 native-API probe succeeds; safe no-op otherwise.

Result: **88/88 real-exe vectors pass**, **40/40 static anchors pass**. The
independent p06 oracle (`tools/gameplay/p06_search_rules_oracle.py`) matches
65/73 modelled vectors and diverges on 8 vectors that are real-exe facts the
oracle does not model (5 challenge-gate denials + 3 final-level shortcut
passes). Against `agent-1/help-p16 @283d1b3` (its `search_collection.{h,cpp}`
is unchanged at final `b8cf9bf`), the runtime adapter matches **66/73** compared
vectors with **7 known-open divergences** (4 B01 challenge-gate stub + 3
final-level ordering) and **0 unexpected**; the 15 count vectors are
exe-emulated only because the API exposes no standalone count entry point.

## Findings (confirmed by full-body emulation unless marked hypothesis)

Executable: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
size `151,393,064` bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
Static anchors 40/40, including: `_finite` imported from
`api-ms-win-crt-math-l1-1-0.dll` at IAT slot `0x1468f2910`; effective-rate
fallback constant `1.0f` (`0000803f`) at `0x146926338`; coin clamp
`2147483647.0` (`0000c0ffffffdf41`) at `0x14695a190`; `DemoBuild` bytes
`32 c0 c3 cc` (`xor al,al; ret`) at `0x144480680`.

1. **GetEffectiveRequiredCoin `0x144e2d9e0`** (24/24 vectors; 24/24 match
   agent-1 runtime):
   - `rdx == null` soul returns `0` immediately (no progress getter call).
   - Progress-null path uses static `1.0f`; otherwise rate is the f32 returned by
     `0x144e2dc40`, widened with `cvtss2sd`.
   - `_finite(rate) == false` or `rate < 0.0` falls back to `1.0`; `-0.0` is
     accepted (comparison `>= 0`), NaN/±Inf/negative finite fall back.
   - Base field is clamped `max(0, int32)` (`INT_MIN -> 0`); product is double
     multiply then SSE floor, clamped to `INT_MAX` (`INT_MAX * 2 -> 2147483647`;
     `33 * 1.5 -> 49`; `100 * 1.15f -> 114` using exact f32 multiplier `1.15f`).
   - Edge vectors distinguish f32 rounding (`coin_23`), subnormal (`coin_16`),
     negative zero (`coin_15`), `0 * NaN` fallback (`coin_20`).

2. **CountUnlockedSpecialDrinks `0x144dcdac0`** (15/15 vectors; emulated only
   in the runtime conformance driver — no standalone API):
   - Skips null entry pointers; counts entries where byte `[obj+0x30] != 0`
     (enabled), byte `[obj+0x48] != 0` (special) and byte `[obj+0x49] == 0`
     (not draw-only/transform-only). Nonzero byte values behave as true.
   - Deduplicates by the **low dword** at `[obj+0x34]` only (native
     `TSet::Add`/`0x141265780` copies a dword key); `id_hi` at `[obj+0x38]` is
     ignored, so entries with same `id_lo` and different `id_hi` collapse
     (`count_11`, `elig_25`). Keys `0` and `0xffffffff` are distinct.
   - Empty array and all-null array return 0; `0,10,30,...` order irrelevant.

3. **SoulEligibility `0x144e2f600`** (49/49 vectors):
   - Early rejects: `enabled == 0`; non-unique soul (`category != 1`) with
     acquired map value `> 0` (negative values clamp to 0 and pass; unique
     `category == 1` skips the acquired-map check entirely).
   - Normal (non-final) path: `level < min_level`; allowed-levels list (TSet)
     nonempty and not containing `level`; `phase < min_phase`; challenge gate
     (`soul+0x124 > 0`: progress null -> fail, else count distinct qualifying
     unlocked drinks takes the `0x144dcdac0` branch and must be `>= gate`;
     `gate <= 0` skips the branch and allocates no TSet); required soul IDs all
     need map count `>= 1` (missing/0/negative fail); `required_flag_key != 0`
     requires progress non-null and key present in the save flag list (key is
     u64, `-1` / `0xffffffffffffffff` tested).
   - Final-level shortcut: `HasFinalLevelFlag 0x144e0c540` is true iff progress
     non-null, `gm = [progress+0x2d0]` non-null, `gm[+0x120] > 1`, and
     `progress[+0x19c] == gm[+0x120]`. When true, soul `+0x198 != 0` rejects,
     otherwise **only** required soul IDs are checked — min level, allowed
     levels, min phase, challenge gate and required flag lookup are skipped
     (`elig_38`, `elig_39`, `elig_41`, `elig_45`). Boundary: current `1` false
     (`elig_44`), current `2` true (`elig_45`), index mismatch false (`elig_46`),
     progress null false (`elig_47`/`48`), gm null false (`elig_49`).
   - Confirmed divergences from `tools/gameplay/p06_search_rules_oracle.py`:
     `elig_18`, `elig_19`, `elig_21`, `elig_24`, `elig_25` (oracle lacks the
     challenge gate -> predicts true, exe returns 0) and `elig_38`, `elig_39`,
     `elig_45` (oracle lacks final-level shortcut -> predicts false, exe returns
     1). These are exe facts; the probe reports them as oracle divergences, not
     failures.

4. **Runtime conformance vs agent-1 (`origin/agent-1/help-p16 @283d1b3`,
   `search_collection.{h,cpp}` unchanged at `b8cf9bf`)**:
   - `required_coin`: 24/24 matched.
   - `soul_eligibility`: 42/49 matched, 7 known-open, 0 unexpected.
     - B01 challenge-gate stub (expected 1, runtime returns 0 with
       `deny=challenge_gate_blocked`): `elig_17_gate_four_distinct_pass`,
       `elig_20_gate_two_mixed_flags_pass`,
       `elig_22_gate_two_null_entries_ignored_pass`,
       `elig_26_gate_one_distinct_pass`.
     - Final-level ordering (expected 1, runtime evaluates normal gates first):
       `elig_38_final_flag_skips_min_level_stage_phase_challenge` (deny
       `min_level`), `elig_39_final_flag_skips_required_flag_lookup` (deny
       `required_flag`), `elig_45_final_flag_boundary_current_two_is_true` (deny
       `min_level`).
     - 5 of the 42 matches are **stub coincidences** (`elig_18`, `elig_19`,
       `elig_21`, `elig_24`, `elig_25`): expected 0, but runtime returns 0 only
       because its stub denies every positive challenge gate. The driver flags
       these (`matched_via_stub_coincidence=5`) so they are not mistaken for
       verified gate behavior; after agent-46 implements B01 they must still
       return 0 for the real drink-count/progress reasons.
   - `count_unlocked_special_drinks`: 15 vectors skipped with explicit
     `exe_emulation_only_no_runtime_api` (no standalone count API; semantics are
     exercised indirectly by the gate vectors once B01 lands).
   - Final-level boundary vectors `elig_40..49` pass on agent-1 except the three
     listed above because their expected outcome happens to agree with the
     normal-path deny, not because the shortcut ordering exists.

## Changes

New helper files only (plus additive guarded CMake lines):

- `tools/rev/p16_agent29_search_probe.py` (59,724 bytes, SHA-256
  `fdf0ca2b2a7fe5c50d7d6e900e4e0c913128d62a198a6ccbd18b2077dfceb589`)
- `analysis/rev/p16_agent29_search_vectors.json` (193,365 bytes, SHA-256
  `695b97e92e0dc97d9ec84b71c35cbe2a1a11a29163f7aa6a90ac37abb3807b0a`)
- `tests/gameplay/p16_agent29_search_exe_conformance.cpp` (10,130 bytes, SHA-256
  `6f8e5b7198aaf9143e4a82867990a08e7054812ab9e00013930e6f1f225008b1`)
- `tools/gameplay/p16_agent29_search_conformance.py` (23,256 bytes, SHA-256
  `658214570a83926de6256ea33303e9425ffe622b9a099410deea90e8a9d7016d`)
- `tests/gameplay/test_p16_agent29_search_conformance.py` (12,128 bytes, SHA-256
  `912d61a3546e0d3806edfdfe15613f7fa722e8d0d2891ca61d01a33506cfd223`)
- `tests/gameplay/CMakeLists.txt` (+18 lines guarded target/ctest; no changes
  to existing targets)
- `reports/helpers/p16-agent-29.md` (this report)

No game binaries, media, or original game files were committed. No existing
search runtime/header/data files were modified.

## Verification

Environment: Windows RDP agent-29, Python 3.12.10, pefile 2024.8.26, unicorn
2.1.4, capstone 5.0.7, MinGW-Builds g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2.

1. Re-fetched original cache (`python bin\ps4-fetch.py ensure`: 1,195,412,703-byte
   zip verified/extracted, 107 files) after workspace restore.
2. `python tools\rev\p16_agent29_search_probe.py --check` -> exit 0:
   ```
   [static] anchors=40/40 finite_import=_finite rate_fallback=1.0 coin_clamp=2147483647.0
   [vectors] 88/88 passed {'count_unlocked_special_drinks': 15, 'soul_eligibility': 49, 'required_coin': 24}
   [p06_oracle] compared=73 matches=65 divergences=8 unmodeled_challenge_gate=11
   [summary] total=88 passed=88 failures=0 oracle_divergences=8
   ```
   (the 8 oracle divergence ids are listed in Findings item 3; all 88 vectors
   themselves passed).
3. `python tools\gameplay\p16_agent29_search_conformance.py --compile
   --src-root <agent-1 @283d1b3 worktree> --build-dir <tmp> --allow-known-open
   --json-out <tmp>\a29_result.json` -> exit 0:
   ```
   [provenance] ok=True vectors_sha256=695b97e9... probe_sha256=fdf0ca2b...
   [provenance] vectors=88 passed=88 anchors=40/40 p06_oracle=65 match/8 divergence
   [compare] compared=73 matched=66 (stub_coincidence=5) known_open=7 unexpected=0 parse_errors=0 skipped_no_api=15
   [result] PASS (ALLOW_KNOWN_OPEN)
   ```
   Same command without `--allow-known-open` exits 1 with
   `[result] FAIL (known-open divergences present; ...)` (strict gate works).
4. `python -m unittest tests/gameplay/test_p16_agent29_search_conformance.py -v`
   -> 10 tests: 9 OK + 1 skipped (native API absent on base branch).
   With `DG_P16_AGENT29_SRC_ROOT=<agent-1 worktree>` -> **10/10 OK** (including
   end-to-end compile+run, 73 compared, 0 unexpected, and a real-adapter
   negative control where flipping one expected value produces 1 unexpected).
5. CMake guard check on the pre-merge base branch: `cmake -S . -B <tmp> -G Ninja`
   configured cleanly, `DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API` Failed without
   native API and the agent-29 target stayed disabled (no build break).
6. Merge simulation (owner base + agent-1 `search_collection.{h,cpp,inc}` + our
   files): configured with `DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API` Success;
   built `dg_p16_agent29_search_exe_conformance` with zero warnings; ctest
   `gameplay.p16_agent29_search_exe_conformance` **1/1 Passed** (0.27 s).
7. Rebased onto current owner head `4b939a5` (agent-1 @b8cf9bf + agent-34
   merged): `python -m unittest tests/gameplay/test_p16_agent29_search_conformance.py -v`
   -> **10/10 OK** (19.0 s, including guarded end-to-end compile+run now that
   the native API is in-tree); tool compile+compare against repo root ->
   `compared=73 matched=66 (stub_coincidence=5) known_open=7 unexpected=0
   parse_errors=0 skipped_no_api=15`, `[result] PASS (ALLOW_KNOWN_OPEN)`;
   CMake configure on owner head shows
   `DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API - Success`, warning-free build, ctest
   `gameplay.p16_agent29_search_exe_conformance` **1/1 Passed** (0.16 s).

Negative controls covered: tampered expected value detected; missing output,
harness error and extra output id detected; stub-coincidence flag verified;
strict vs allow-known-open mode difference verified.

## Handoff / Next steps

- **agent-46 / agent-1 (B01/C02 + final-level ordering):** the 7 known-open ids
  above are acceptance vectors. Required changes in `native_soul_eligibility`:
  (a) apply the final-level shortcut before all normal gates/flag lookup
  (`soul+0x198 != 0` reject, else only required soul IDs; input already carries
  `final_level_flag`); (b) replace the `challenge_gate` bool stub with the real
  gate: carry `required_unlocked_special_drink_count` plus a `progress_present`
  flag and the unlocked-drink array (or precomputed distinct count with the
  same null/progress semantics), deny if `> 0` when progress is absent, count
  distinct qualifying drinks (`enabled`, `special`, `!draw_only`, low dword
  `id_lo`) and require `count >= gate`; no gate branch when `<= 0`.
- After the fix, rerun `python tools\gameplay\p16_agent29_search_conformance.py
  --compile --src-root <merged-tree> --build-dir <tmp>` **without**
  `--allow-known-open`; expected `compared=73 matched=73 known_open=0
  unexpected=0`. Then switch the ctest registration in
  `tests/gameplay/CMakeLists.txt` to strict (remove `--allow-known-open`) or
  keep as-is (it still passes when the 7 are fixed and catches regressions in
  the other 66).
- The 15 `count_unlocked_special_drinks` vectors remain exe-emulated in this
  adapter; once agent-46 exposes a standalone count helper (or via gate-pass
  vectors), point the driver at it to close `skipped_no_api`. Raw vector data
  including all drink-array inputs is already in the JSON for that purpose.
- Do not merge this branch's CMake additions without the agent-51 guarded probe
  block on the target tree (the agent-29 target intentionally depends on its
  `DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API` variable); on a tree without it the
  target is a safe no-op and the Python tool still compiles the adapter
  standalone via g++/CXX.
