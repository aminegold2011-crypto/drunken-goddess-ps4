# par02-agent-17 - P02-C Recovered logic review (p07 scoring XP/level core)

## Summary

Row covered: **P02-C Recovered logic review** (assigned to agent-17 per par02 owner claim
note: "a17+a35 P02-C"). Verdict: **MISMATCH (partial fidelity - 23 of 129 differential cases
diverge in 4 root causes)**.

Subsystem audited: the recovered scoring XP/level core (p07) in
`src/gameplay/scoring_recovered.cpp` + `tools/gameplay/p07_scoring_model.py`, covering the
functions `GetEffectiveTotalXP` (`0x144e07f00` impl / `0x144e0ad70` thunk),
`GetCumulativeXPTable` (`0x144e0a7b0`), `CalcLevelForXP` (`0x144e07fb0`), `GetMaxPlayerLevel`
(`0x144e0b670`), `GetLevelRow` (`0x144e0b130`), `GetDifficulty` (`0x144e0aad0`),
`GetDifficultyPreview` (`0x144e0abb0`), `ApplyLevelRow` (`0x144e05e50`), `CalcCachedAlcohol`
(`0x144e07e80`) and `AddBattleXP` (`0x144e05570`).

- Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size 151,393,064 B, image base `0x140000000`.
- Candidate pin reviewed: `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`
  (snapshot worktree `C:\dgps4-a17\work\par02_cand`).
- Re-checked against current candidate head `a520f1f10b4615923f5560f90e2937974afea171`:
  `git diff --stat 2c594d42 origin/agent-2/p95 -- src/gameplay tools/gameplay src/ CMakeLists.txt data/ analysis/gameplay`
  is empty, and every reviewed file has the same blob id at both commits
  (`scoring_recovered.cpp` cb258610, `scoring_recovered.h` 643523f8,
  `tools/gameplay/p07_scoring_model.py` 9a6e6921, `tools/gameplay/p07_validate.py` 32581b6a,
  `analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json` 791bd2e4,
  `scoring_recovered_data.inc` 0e10a748, `test_scoring_recovered_vectors.cpp` d9566ab3).
  The result is current for the scoring core on the candidate head (not stale); the later
  candidate commits are p93 report/artifact merges and release_signoff doc edits.

Method: independent Capstone 5.0.7 disassembly of the shipping exe (every instruction/constant of
the audited functions) plus a Unicorn 2.1.4 x86-64 harness that maps the **unmodified** exe
function bodies and hooks only external UE callees (demo flag, default modifiers, row lookup,
TArray grow, delegate broadcast, cached-alcohol helper, param-diff helper, SSE-level check).
A 129-case differential matrix compares the emulated exe with the candidate Python reference
model, and an out-of-tree C++ probe links the candidate `libdg_scoring.a` + `libdg_gameplay_data.a`
to confirm the shipped C++ runtime has the same divergences.

Result: **105 MATCH, 23 MISMATCH, 1 MODEL_ONLY_PARAM** out of 129 cases.

Static checks that MATCH the candidate: default-modifier CDO floats at rodata `0x14874f600`
(all 7 multipliers 1.0; `XPMultiplier` at CDO+0x44 and the other field offsets equal), the 4
difficulty-preview descriptor rows at `0x14793c9e0` (row offsets +0x10/+0x14/+0x18/+0x1c, JP
fallback strings, SYS_05BTN_MNU_020/022/023/021 keys and string VAs all equal), and the
`DT_PlayerLevelStatus` contiguous keys 1..20. `ShippingDemoFlag` `0x144480680` is a constant
`xor al,al; ret`, so the port's `demo_build` parameter (`get_difficulty demo_build_model_only`,
exe=0/port=0) is unreachable in the shipped exe and is not a behavioral mismatch.

Candidate self-checks also pass but do not cover the mismatches: `python tools\gameplay\p07_validate.py --exe`
reports `OVERALL PASS` (414/414 vectors, 30/30 dossier, 111/111 constants, exe sha256/size/image_base
+ 88/88 fingerprints + 14/14 data_checks), and `dg_scoring_recovered_tests.exe` reports
414/414 vectors matched and 19/19 Overkill NaN/SSE checks passed.

## Findings

Group breakdown of the 129 differential cases:
`add_battle_xp` 18 MATCH / 10 MISMATCH; `apply_level_row` 1 MATCH / 5 MISMATCH;
`calc_level_for_xp` 27 MATCH / 1 MISMATCH; `effective_total_xp` 15 MATCH / 4 MISMATCH;
`get_cumulative_xp_table` 10 MATCH / 1 MISMATCH; `get_difficulty` 9 MATCH / 1 MODEL_ONLY_PARAM;
`get_difficulty_preview` 10 MATCH / 2 MISMATCH; `get_level_row` 7 MATCH; `get_max_player_level` 8 MATCH.

### M1 - +inf XPMultiplier: exe saturates to INT_MAX, port replaces +inf with 1.0

Severity: Medium (data-robustness; only reachable if a rule's `XPMultiplier` is non-finite +inf).
Instructions (`GetEffectiveTotalXP_impl` `0x144e07f00`):
`0x144e07f64 comiss xmm6, xmm0` / `0x144e07f67 jae 0x144e07f71` keeps `+inf` (CF=0); only NaN and
negative values fall through to `0x144e07f69 movss xmm6, [1.0f]`. Then `0x144e07f8a mulsd`,
`0x144e07f91 roundpd xmm3, xmm2, 1`, `0x144e07f97 minsd xmm3, [0x14695a190 = 2147483647.0]`,
`0x144e07f9f maxsd xmm3, 0`, `0x144e07fa3 cvttsd2si eax, xmm3`. For total=0, `0 * inf = NaN` and
`minsd(NaN, INT_MAX)` returns the source operand `INT_MAX`, so the exe still yields 2147483647.
Port: `f32_finite_nonneg_or_one` (`scoring_recovered.cpp:189`, `p07_scoring_model.py:484`) uses
`!std::isfinite(v) || v < 0.0`, replacing `+inf` with 1.0; `floor_clamp_i32` maps NaN to 0.

| Case | exe emulated | port model | C++ probe |
|---|---|---|---|
| `effective_total_xp hard_posinf_37` | 2147483647 | 37 | `cpp_effective_inf_37=37` |
| `effective_total_xp hard_posinf_0` | 2147483647 | 0 | `cpp_effective_inf_0=0` |
| `effective_total_xp hard_posinf_neg5` | 2147483647 | 0 | - |
| `get_difficulty_preview posinf_mult` | `[20,20,2147483647,50,34,3,2,7,19,3,2,5]` | `[2,20,37,50,16,0,0,3,1,0,0,1]` | - |
| `add_battle_xp posinf_mult_hard_result` | effective_xp 2147483647 | 47 | - |
| `add_battle_xp posinf_mult_hard_state` | level 20, lp/max_lp 3/3, alcohol_max 34, trick_count 2, hand_limit 7, soul_capacity 7, soul_variety 13 | level 1 (other fields differ) | - |
| `add_battle_xp posinf_mult_hard_broadcast_sequence` | `["0x158","0xb0","0xc0","0x148"]` | `["0x158","(port:synthetic_alc_event)","0x148","0xb0"]` | - |

NaN, -inf, -0.0, 1.5 and huge-finite multipliers match between exe and port.

### M2 - ApplyLevelRow omits side effects (+0x41a one-shot flag/+0xb0 broadcast, +0x1ec/+0x1e8 cached-alcohol branch/+0xa0 broadcast)

Severity: High for parity - executed on every level-up in normal play (broadcast flag starts 0).
Exe `ApplyLevelRow` `0x144e05e50`:
- On alcohol_max change: `0x144e05e9c cmp byte [rbx+0x41a], sil; jne ...; 0x144e05eac mov byte [rbx+0x41a],1; 0x144e05ebd call 0x142302eb0` - broadcasts the delegate at `+0xb0` with byte 1.
- `0x144e05ec2 cmp byte [rbx+0x1ec], sil; jne ...; 0x144e05ece call 0x144e07e80` (CalcCachedAlcohol); compares eax with dword `[rbx+0x1e8]`; if different stores `+0x1e8 = eax` and `0x144e05ef7 call 0x142302eb0` broadcasts delegate `+0xa0` with pair `{old, new}`.
- After storing `+0x248/+0x244` (lp/max_lp) and `+0x278` (trick_count clamped 0..5) there is a **second** check `0x144e05f27 cmp byte [rbx+0x41a], sil; jne; 0x144e05f37 mov byte [rbx+0x41a],1; 0x144e05f48 call 0x142302eb0` at `+0xb0`. So whenever the flag was 0, ApplyLevelRow always sets it to 1 and broadcasts `+0xb0` exactly once, even if alcohol_max is unchanged.

Port `apply_level_row` (`scoring_recovered.cpp:720`, `p07_scoring_model.py:933`) copies the row
fields but never touches `broadcast_flag`, has no `+0x1ec`/`+0x1e8` fields or branch, no `+0xa0`
broadcast and no `+0xb0` broadcast. Instead `add_battle_xp` emits `one_shot_flag_broadcast` at its
end, and emits a port-only `alcohol_max_changed` event that has no exe broadcast counterpart.

| Case | exe emulated | port model |
|---|---|---|
| `apply_level_row row6_fields_core` | fields + `broadcast_flag=1`, `cached_1e8=55` | fields + `broadcast_flag=0`, cached field absent |
| `apply_level_row exe_broadcast_flag_set` | 1 | 0 |
| `apply_level_row exe_cached_1e8_update` (f1ec 0, calc_ret 55) | 55 | `field_absent` |
| `apply_level_row alcohol_unchanged_still_sets_flag_broadcast` (alc 20, row 20, flag 0, f1ec 1) | `flag 1, broadcasts [["0xb0",[1,55],1]], calc_calls 0` | `flag 0, broadcasts [], calc_calls 0` |
| `apply_level_row flag1_calc_cached_unchanged` (flag 1, f1ec 0, f1e8 7, calc_ret 7) | `flag 1, broadcasts [], calc_calls 1, cached 7` | `flag 1, broadcasts [], calc_calls 0, cached field_absent` |

The C++ probe confirms the port runtime: `cpp_apply_row6_flag=0_events=1`.

### M3 - AddBattleXP broadcast/event ordering differs and +0xa0 event is not modelled

Severity: Medium (ordered observer/UI effects; final scalar fields match for normal finite inputs).
In exe `AddBattleXP` `0x144e05570`, when a level-up table exists the order is:
effective_xp_changed (`0x158`) -> ApplyLevelRow `+0xb0` -> LP `+0xc0` -> level `+0x148` (and
`+0xa0` when `+0x1ec == 0` and the cached value changes). The port emits `0x158`, the synthetic
`alcohol_max_changed` event, `0xc0`, `0x148`, and `one_shot_flag_broadcast` last. 10 `add_battle_xp`
cases mismatch on this sequence, e.g.:

| Case | exe emulated | port model |
|---|---|---|
| `xp50_level2_broadcast_sequence` | `["0x158","0xb0","0x148"]` | `["0x158","(port:synthetic_alc_event)","0x148","0xb0"]` |
| `xp150_level5_lp_gain_broadcast_sequence` | `["0x158","0xb0","0xc0","0x148"]` | `["0x158","(port:synthetic_alc_event)","0xc0","0x148","0xb0"]` |
| `huge_xp_saturate_broadcast_sequence` | `["0x158","0xb0","0xc0","0x148"]` | same port drift |
| `hard_mult1.5_broadcast_sequence` | `["0x158","0xb0","0xc0","0x148"]` | same port drift |
| `final_level_forces_hard_broadcast_sequence` | `["0x158","0xb0","0x148"]` | `["0x158","(port:synthetic_alc_event)","0x148","0xb0"]` |
| `max_level_override5_broadcast_sequence` | `["0x158","0xb0","0xc0","0x148"]` | same port drift |
| `levelup_with_1ec0_a0_extra_broadcast_sequence` (f1ec 0) | `["0x158","0xb0","0xa0","0x148"]` | `["0x158","(port:synthetic_alc_event)","0x148","0xb0"]` |

The C++ probe confirms the port event list for amount=150:
`effective_xp_changed(150)`, `alcohol_max_changed(15,19)`, `lp_changed(0,1)`,
`level_changed(1,5)`, `one_shot_flag_broadcast(true)`.

### M4 - difficulty argument is uint8 in exe, port compares the full integer == 1

Severity: Low/latent (API type width; normal callers pass 0/1).
Exe `GetEffectiveTotalXP_impl` `0x144e07f17 movzx ebx, dl` then `cmp dl, 1`; the other functions
read the low byte (`r8b`/`sil`). Port compares `difficulty == 1` on the full int/long long. With
`difficulty = 0x101` (257):

| Case | exe emulated | port model | C++ probe |
|---|---|---|---|
| `effective_total_xp difficulty_0x101_lowbyte` (total 37, mult 1.5) | 55 | 37 | `cpp_effective_0x101_37=37` |
| `calc_level_for_xp difficulty_0x101_xp30` | 1 | 2 | `cpp_calc_0x101_xp30=2` |
| `get_cumulative_xp_table difficulty_0x101_hard_lowbyte` | hard `[0,33,71,...,1934]` | normal `[0,30,63,...,1372]` | `cpp_cum_0x101_n=20_second=30` |
| `get_difficulty_preview difficulty_0x101` | `[1,20,30,50,15,0,0,2,0,0,0,0]` | `[2,20,30,50,16,0,0,3,1,0,0,1]` | `cpp_preview_0x101_lvl_alc_hand=2,16,3` |

`difficulty_0x201_xp33` happens to be equal (2/2) for both tables; `0x101` is the discriminating case.

## Changes

- Added `reports/helpers/par02-agent-17.md` (this report).
- Added evidence folder `reports/evidence/par02/agent17/`: `README.md`, `exe_tools.py`,
  `emu_lib.py`, `p02c_probe.py`, `p02c_results.json`, `cpp_probe.cpp`, `cpp_probe_output.txt`,
  `p07_validate_output.txt`, `cpp_scoring_recovered_tests_output.txt`, `make_disasm_evidence.py`,
  `disasm_excerpts.txt` and the per-function `*.dis.txt` derived instruction excerpts.
- No candidate source, main, or other agents' reports were modified. No original game binary or
  media is committed (scripts read the exe from `C:\dgps4-cache\original`; only short derived
  instruction listings and JSON results are in git). `cpp_probe.exe` and `__pycache__` are excluded.

## Verification

Environment on this RDP: Python with `unicorn 2.1.4` + `capstone 5.0.7` (`pip install unicorn capstone`),
MinGW g++ 14.2.0, original cache re-fetched with `python bin\ps4-fetch.py ensure`
(107 files; exe sha256 matched above).

Commands and outputs run on this fresh RDP:

```text
cd C:\dgps4-a17\work\par02_agent17
python make_disasm_evidence.py
  -> wrote C:\dgps4-a17\repo\reports\evidence\par02\agent17\disasm_excerpts.txt bytes=39560 lines=771
python p02c_probe.py --candidate C:\dgps4-a17\work\par02_cand --out %TEMP%\p02c_recheck.json
  -> summary {'total': 129, 'match': 105, 'mismatch': 23, 'other': 1}
  -> re-check JSON 'summary', 'results', 'static' all == committed p02c_results.json (True/True/True)
.\cpp_probe.exe
  -> cpp_f32_finite_inf=1.0
     cpp_floor_clamp_nan=0
     cpp_effective_inf_37=37
     cpp_effective_inf_0=0
     cpp_effective_0x101_37=37
     cpp_calc_0x101_xp30=2
     cpp_cum_0x101_n=20_second=30
     cpp_preview_0x101_lvl_alc_hand=2,16,3
     cpp_apply_row6_flag=0_events=1
     cpp_add150_total=150_level=5_lp=1_flag=1_events=...one_shot_flag_broadcast last
cd C:\dgps4-a17\work\par02_cand
python tools\gameplay\p07_validate.py --exe
  -> [data] 5/5 PASS; [vectors] 414/414 PASS; [dossier] 30/30 PASS; [constants] 111/111 PASS;
     [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS; OVERALL PASS
.\build-par02\bin\dg_scoring_recovered_tests.exe
  -> 414/414 matched (0 failed); 19/19 Overkill NaN/SSE checks passed
```

Stale-evidence note: the reviewed snapshot `2c594d42` is not the current `origin/agent-2/p95`
head `a520f1f1`, but the scoring source/model/data/tests blobs are identical at both commits
(see Summary), so the mismatch list is unchanged on the current head. The out-of-tree
`work\par02_cand\build-par02` build directory and `work\par02_cand\.git` gitfile are local
worktree artifacts only, not committed.

## Handoff / Next steps

For the p07 scoring owner (agent-31 / p07 maintainer) and the par02 owner (agent-31):

1. **Fix `effective_total_xp` multiplier predicate (M1).** Match the exe `comiss/jae` condition:
   replace only NaN/negative multipliers with 1.0 (`!(v >= 0.0)`), keep `+inf`. Then compute
   `double(total_clamped) * double(mult)`; if the product is NaN return INT_MAX (emulating
   `minsd(NaN, INT_MAX)`), else floor and clamp to `[0, INT_MAX]`. Apply in both
   `scoring_recovered.cpp` (`f32_finite_nonneg_or_one` / `effective_total_xp`) and
   `p07_scoring_model.py` (`_f32_finite_nonneg_or_one`). Expect `+inf` -> 2147483647 for any
   total_xp (including 0 and negative), NaN/-inf -> multiplier 1.0.
2. **Model ApplyLevelRow side effects (M2).** Add the `+0x1ec` flag and `+0x1e8` cached value
   (port state fields), call the cached-alcohol calculation (`0x144e07e80`) when `+0x1ec == 0`,
   store and emit the `+0xa0` broadcast `{old,new}` on change; set the `+0x41a` flag and emit
   `+0xb0` with byte 1 on alcohol_max change and again after the trick_count store if still 0
   (i.e. always once when the incoming flag is 0). Update the H5 vectors that assert
   `broadcast_flag 0` after direct apply_level_row calls.
3. **Fix AddBattleXP event order and counters (M3).** Emit `+0xb0` inside apply_level_row before
   the LP (`+0xc0`) and level (`+0x148`) broadcasts and before the `+0xa0` cached-alcohol broadcast;
   do not append one-shot broadcast at the end when a level row was applied; keep the end path
   only for the no-level-up branch. Align the port-only `alcohol_max_changed` event with exe
   delegate IDs (exe has no such broadcast; the `+0xb0` one-shot event is the only flag broadcast).
4. **Truncate difficulty to uint8 at the API boundary (M4).** Mask `difficulty & 0xFF` in
   `get_cumulative_xp_table`, `effective_total_xp`, `calc_level_for_xp`, `get_difficulty` and
   `get_difficulty_preview` (or document a strict 0/1 contract at all call sites).
5. **Add regression vectors** for: XPMultiplier `+inf` (total 0/37/-5), NaN/-inf/-0.0,
   `difficulty=0x101`, direct `apply_level_row` with flag 0/1 and `+0x1ec` 0/1, and full
   `add_battle_xp` broadcast order. Then rerun `python tools\gameplay\p07_validate.py --exe`,
   regenerate vectors, and rerun `python p02c_probe.py --candidate <fixed>` from the evidence
   folder; target is 0 MISMATCH (1 MODEL_ONLY demo param acceptable).
6. Ask the par02 owner to list P02-C as **MISMATCH** until the four fixes are merged and the
   probe re-run on the fixed candidate; link `reports/evidence/par02/agent17/p02c_results.json`.
