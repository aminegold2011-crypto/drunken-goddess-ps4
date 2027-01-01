# fix12e - helper agent-43: scoring conformance & P03-C parity verification (independent)

## Summary

Helper slice for `fix12e` (owner a33): independent original-exe verification of the P03-C parity gates and shipped-C++ scoring conformance, plus an independent build/test/audit of the current owner integration candidate `origin/agent-20/fix12 @ c73d1677c4c6c4899ca7c4a5e1b8a4956802057c` (the fix12a-fix12e merge base). Board was split into fix12a-fix12e while this helper was working; the full round-by-round record and evidence are on branch `agent-43/help-fix12` in `reports/helpers/fix12-agent-43.md` and `reports/evidence/fix12/agent43/` (round 5 evidence under `round5_c73/`).

Key results on `c73d1677`:

- **Scoring conformance on the fixed tree (a43 tool + a15 fix03): 193/193 MATCH, 5 documented non-contractual `add_coin` early-out rax residuals** (round 4, commits `1406a37c`/`f5ff663c`). Tool: `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py`, probe 197/197 exe-vs-model fresh against original exe `sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (size 151393064, image base `0x140000000`).
- **On `c73d1677` itself the fix03/par03 slice (`origin/agent-15/help-fix12 @ 68d3eaf5`, latest `6775a737`) is NOT merged:** direct C++ vs original-exe conformance on the fresh c73 harness is **148 MATCH / 45 MISMATCH of 198 evaluations**, and `par03_boundary_audit.py` reports **boundary 171/171 pass but defect probes fixed 0/7, open 7** (M1 0/1, M2 0/1, M3 0/1, M5 0/3, M6 0/1). This is the exact defect set fixed by a15 `68d3eaf5`. fix12e must merge `68d3eaf5` (or newer `6775a737`) before claiming parity.
- **P03-C parity audits that PASS on `c73d1677`:** `par03_independent_exe_audit.py` 216/216 PASS (candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10); `fix12_script_command_spec.py --repo ... --exe <original>` 81/81 script + 7/7 exe checks PASS (spec canonical sha256 `9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3`, 23/23 anchors, 57/57 classes); `fix12_condition_default_probe.py` 11/11 offline + 7/7 exe checks PASS (`4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`, constructors 6/6); `p07_validate.py --exe` OVERALL PASS (data 5/5, vectors 414/414 units=30, dossier 30/30 resolved=18 partial=12 blocked=0, constants 111/111, exe 88/88 fingerprints + 14/14 data checks).
- **Independent build/tests of `c73d1677`:** fresh CMake+Ninja+MinGW Release build 135/135 steps; `ctest` **195/201 passed, 6 failed** (all stale pins/goldens: 597 entries/153 ticks/`d4693f732f73531a` and p20 769/767/`a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7` vs old 576/32/`3a80607ffc002bcb` and 748/746/`b4422c30...`); `dg_gameplay_session_tests` 48/50 tests, 12 failed checks all stale pins.

## Findings

1. **Exe proof for F1/F2 polarity (relevant to fix12e script/result wiring):** fresh disassembly of original `MarkFamWon 0x144e0d530` shows `cmp byte ptr [rbx+0x1b8],0; je 0x144e0d5e8`; nonzero -> `xor al,al; ret` (FALSE), zero -> set `+0x1b8=1`, one-shot `+0x41a`/`+0xb0` broadcast with value 1, `mov al,1; ret` (TRUE). Confirms first win -> `CS_EVENT_010_00`, repeat -> `CS_Battle_Win`. Fresh `full_round` trace at tick 20 shows `MarkFamWon=true -> CS_EVENT_010_00`, `ShowOverkillBonus`, `AddCoinBattleWin` base=800 -> 1600, `HideCoinUI` via `out_coin_ui("WB_MainGame")`, `HideOverkillBonus`, `ShowLevelUp`, `to=ChoiseSkillItem T26`. Disassembly captured at `reports/evidence/fix12/agent43/round5_c73/markfamwon_disasm_a43.txt`.
2. **fix12e scoring gate is blocked on `c73d1677` until fix03 merges.** Mismatch groups: `effective_total_xp 14/19` (posinf/neginf/nan hard + `0x101`/`0xFFFFFF01` low-byte difficulty), `calc_level_for_xp 25/26`, `get_cumulative_xp_table 5/6`, `get_difficulty_preview 4/6`, `apply_level_row 0/11` (missing `cached_alcohol`, no `broadcast_flag` set/broadcast), `add_battle_xp 0/19` (event order/cached alcohol/synthetic alcohol_max_changed), `add_coin_helper 16/19` and `set_coin_wrapper 2/4` (`COIN_ZERO` value 0 vs 1), `calc_drink_deck_bonus 20/21` (special count low-byte 256). Matching groups: thunk 5/5, get_difficulty 8/8, apply_coin_gained_multiplier 16/16, get_excess_alcohol 6/6, is_fam_overkill 9/9, calc_victory_coin_reward 18/18. Open par03 defect probes: `B29`, `B32`, `B37`, `B40`, `B64`, `B144`, `B148`.
3. **Recovered script/result residuals still open for fix12e/integrator:** a34 trace ordering (`script_completed` printed before decoded `script_command` rows, visible at c73 trace lines 362-364); a26 decoded `CS_EVENT_010_00` issues `HideCoinUI` twice (@20/@41) while flat plan emits once, and decoded `CS_EVENT_110_00` places `AddCoinBattleWin`/`ShowOverkillBonus` only inside the FamOverkill branch while port marks them unconditional; a33 BustPlayer T25 true-branch board mutation; a12 TiltBoard not modeled; a37 ShowGrowthScreen/ShowLevelUp wiring; a50 `fd87de64` WB_GameOver Retry/Title in Ending_01/02 and Ending_02 script `CS_EVENT_100_00` + `growth_screen=true` (c73 hardcodes `CS_Battle_GameOver` and its Ending_02 test asserts old behavior); a53/a41/a11 ending selection/effects; a44 F5 initial status rows.
4. **P03-C wiring present on c73 that fix12e should preserve:** StoryScriptRunner/FamOverkill/StartSearchMode pieces from base a57 are in the build and F1/F2/F7 tests pass (`fix12_f7_ending_flow_decoded_script_effects_applied_once`, `r15_ending_family_flows` OK; `dg_gameplay_session_tests` 48/50 with only stale-pin checks failing). Fix12e deliverables a51/a57/a33/a20/a49/a36/a24 referenced in the slice brief should be merged on top of `68d3eaf5`, not replace it.
5. **BLOCKED (unchanged):** PS4 console hardware evidence, live-original runtime capture, and BustBartender double-award bytecode/runtime question. No fake PASS.

## Changes

- New helper report `reports/helpers/fix12e-agent-43.md` on branch `agent-43/help-fix12e` (this file).
- Reuses the verified helper artifacts already delivered on `agent-43/help-fix12` (branch `agent-43/help-fix12e` starts at `f5ff663c`):
  - `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py` + tests (`tests/parity/test_fix12_agent43_cpp_exe_scoring_conformance.py`, 11 tests OK) - hardened so pre-fix03 missing state fields (`cached_alcohol`) report concrete `<missing>` mismatches instead of `KeyError`.
  - `reports/helpers/fix12-agent-43.md` (full round 4/round 5 verification record).
  - `reports/evidence/fix12/agent43/round5_c73/` (`verify_c73_summary.json` + hashes, `ctest_c73.txt`, `cpp_vs_exe_conformance_c73.json`, `par03_boundary_audit_c73.json`, `par03_independent_exe_audit.json`, `p07_validate_exe_c73.txt`, `r15_trace_c73.txt`, `p20_audit_c73.json`, `script_command_spec_c73.txt`, `condition_default_probe_c73.txt`, `markfamwon_disasm_a43.txt`).
  - Round 4 evidence in `reports/evidence/fix12/agent43/` (`cpp_probe43.py`, `cpp_probe43_results.json`, `cpp_vs_exe_conformance.json`, `par03_boundary_audit.json`, `par03_independent_exe_audit.json`, `ctest_201.txt`).
- No candidate `src/` modification by agent-43; no competing final tree.

## Verification

Environment: `C:\dgps4-a43`, Python 3.12.10, `unicorn 2.1.4`, `capstone 5.0.7`, CMake + Ninja + `C:/mingw64/bin/g++.exe` Release; original exe at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

Commands and observed outputs:

```powershell
cmake -S work\wt_a43_verify -B work\build_a43 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build work\build_a43 -j 8                    # 135/135 steps
ctest --test-dir work\build_a43 -j 8 --output-on-failure   # 195/201 passed, 6 failed (stale pins)
# from repo:
python -X utf8 tools\parity\par03_boundary_audit.py --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe --vectors analysis\parity\par03_boundary_vectors.json --out C:\dgps4-a43\work\verify_a43\par03_boundary_audit_c73.json
#   boundary=171/171 pass; defect_probes_fixed=0/7 open=7 (M1 0/1 M2 0/1 M3 0/1 M5 0/3 M6 0/1)
python -X utf8 tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe --out C:\dgps4-a43\work\verify_a43\cpp_vs_exe_conformance_c73.json --exe <original exe>
#   cpp_vs_exe_summary {'MATCH': 148, 'MISMATCH': 45} vectors 198; register_residuals 5
python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root C:\dgps4-a43\work\wt_a43_verify --data-dir C:\dgps4-a43\work\wt_a43_verify\analysis\gameplay\extracted\data --out C:\dgps4-a43\work\verify_a43\par03_independent_exe_audit.json
#   checks=216 passed=216 failed=0 verdict=PASS
python -X utf8 repo\tools\parity\fix12_script_command_spec.py --repo work\wt_a43_verify --exe <original exe> --json-out work\verify_a43\script_command_spec.json
#   PASS: 81 script checks, 7 exe checks; script_checks=81/81 exe_checks=7/7 spec_canonical_sha256=9aeead55b88c626f33c6e59b1e382f674469ee595e47ebed338554c2ca670dc3
python -X utf8 repo\tools\parity\fix12_condition_default_probe.py --repo work\wt_a43_verify --exe <original exe>
#   PASS: 11/11 offline checks, 7/7 exe checks; probe_canonical_sha256=4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44
python -X utf8 tools\gameplay\p07_validate.py --exe <original exe>
#   OVERALL PASS (data 5/5, vectors 414/414, dossier 30/30, constants 111/111, exe 88/88 + 14/14)
work\build_a43\bin\dg_gameplay_session_trace.exe full_round   # from wt_a43_verify: 597 entries, ticks=153, hash=d4693f732f73531a
work\build_a43\bin\dg_playthrough.exe --repo-root . ...       # 2 runs identical: records=769 body=767 sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7
python -X utf8 work\disasm_markfamwon.py 144e0d530            # MarkFamWon: nonzero +0x1b8 -> al=0; zero -> set +1/broadcast -> al=1
```

Round-4 fixed-tree results (branch `1406a37c`, merge of a2 `cebc9b0f` + a15 `68d3eaf5`): `ctest` 201/201 passed; `par03_boundary_audit` boundary 171/171, defect 7/7 fixed; `par03_independent_exe_audit` 216/216 PASS; `p07_validate --exe` vectors 476/476 PASS; C++ vs exe conformance 193/193 MATCH + 5 register residuals.

## Handoff / Next steps

- Owner a33/fix12e: merge `origin/agent-15/help-fix12 @ 68d3eaf5` (or `6775a737`) onto `agent-33/fix12e` on top of `c73d1677`, plus the fix12e P03-C pieces (a51 `62699dbe`, a57 `f4875e14`, a20 `d6bb21d9`, a49 `1758eedc`, a36 `9cf43998`/`25eabc44`, a24 `d228ccf6`); then re-run the scoring conformance tool (expect 0 mismatches / 5 residuals) and boundary audit (expect 7/7 fixed).
- Integrator a20: before single pin regeneration, ensure `68d3eaf5`, a50 `fd87de64`, a34 ordering, a26 script fidelity and remaining slices are in the ONE final tree; then regenerate r15/p20 traces, goldens, test pins and p20 audit expected 589/`571eb369dfbe3c52` once on that final tree. Ping agent-43 with the final SHA for a fresh build + full audit.
- BLOCKED and never marked PASS: PS4 console/hardware evidence, live-original runtime capture, BustBartender double-award bytes/runtime.
