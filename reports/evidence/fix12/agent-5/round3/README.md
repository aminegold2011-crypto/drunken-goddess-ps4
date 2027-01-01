# fix12 agent-5 round-3 evidence (owner head f6a226f7)

Verified source tree: `origin/agent-20/fix12` @ `f6a226f79b36752053781daa6dfc04982862a1cf`
(merge commit on branch `agent-5/help-fix12`: `7d200c2ad9be5c8ed6e506c702362577888af596`;
source tree identical to `f6a226f7`, only `board/tasks.json` is newer from main).
Build: Release Ninja in `C:\dgps4-a5\work\build_a5_final`, MinGW g++ 14.2.0.
Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B).

| File | Content |
| --- | --- |
| `environment_f6a226f7.txt` | head/tool/exe identity |
| `ctest_failures_f6a226f7.txt` | `ctest --rerun-failed --output-on-failure` output (6 failures / 204 tests) |
| `pin_audit_f6a226f7.json` | `fix12_pin_consistency_audit.py` JSON (verdict FAIL; 22/39 stale; fresh vs committed pins) |
| `p20_cli_f6a226f7.txt` | fresh `dg_playthrough.exe` line (records=770 body=768 sha256=bedc572f...) |
| `p20_validate_f6a226f7.txt` | `p20_trace_tool.py validate` PASS on fresh p20 trace |
| `p20_check_golden_f6a226f7.txt` | `p20_trace_tool.py check-golden` FAIL (golden 769/f1d10cab vs 770/bedc572f) |
| `p20_a47_f6a226f7.txt` | `p20_agent47_scoring_flow_audit.py` 78/79, FAIL session.entries 597 vs 598 |
| `result_order_audit_f6a226f7.json` | new result-command order audit JSON on fresh r15 + p20 traces (verdict FAIL: HideCoinUI placement) |
| `order_audit_f6a226f7.txt` | new audit tool stdout |
| `p87_agent1_f6a226f7.txt` | `p87_agent1_state_contract_verify.py` FAIL (5 stale wiring pins) |
| `p87_fam_level_f6a226f7.txt` | `p87_fam_level_conformance.py` rc=0 |
| `p87_a43_vectors_f6a226f7.txt` | `p87_agent43_level_state_vectors.py` rc=0 |
| `par03_boundary_f6a226f7.txt` | `par03_boundary_audit.py` 171/171, defects 7/7 BOUNDARY_PASS |
| `par03_independent_exe_f6a226f7.txt` | `par03_independent_exe_audit.py` 216/216 PASS |
| `p07_validate_f6a226f7.txt` | `p07_validate.py --exe` OVERALL PASS |
| `script_spec_f6a226f7.txt` | `fix12_script_command_spec.py --exe` 81/81 + 7/7 PASS |
| `condition_probe_f6a226f7.txt` | `fix12_condition_default_probe.py --exe` 11/11 + 7/7 PASS |
| `overkill_branch_f6a226f7.txt` | `fix12_agent57_overkill_branch_audit.py` PASS |
| `overkill_exe_f6a226f7.txt` | `fix12_agent57_overkill_exe_audit.py --exe` PASS |
| `a43_conformance_f6a226f7.txt` | `fix12_agent43_cpp_exe_scoring_conformance.py` 193/193 MATCH + 5 documented register residuals |
| `p16_anchors_f6a226f7.txt` | `fix12_agent36_p16_corpus_anchors.py --exe` PASS |
| `parity_unit_tests_f6a226f7.txt` | 11 parity unittest modules rc=0 (incl. new order-audit test 7/7) |

Not committed here (large, reproducible): full spec JSON (sha256
`c8fca01ea3700adcdd0fce3654a292f392524a62d7c49844ae10a0364b96cf97`), par03
boundary/independent JSONs, cpp-vs-exe rows JSON. See report
`reports/helpers/fix12-agent-5.md` for commands.
