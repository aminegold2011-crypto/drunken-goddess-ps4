# fix03 helper agent-38 evidence (independent par03 re-verification)

Derived evidence only (no exe bytes, no original game media). All JSON runs record
the original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B, base `0x140000000`). Baseline = owner `fa616d3c`; candidate = agent-60
`agent-60/help-fix03` @ `04653811`.

| File | What it is |
| --- | --- |
| `par03_probe43_agent38.py` | Agent-38 adapted copy of agent-43's 197-case original-exe-emulation differential probe |
| `par03_emu43.py` | Emulator used by the probe with real CRT `_finite` IAT hook (`0x1468f2910`) |
| `a43_197_baseline_fa616d3c.json` | 197-case run on baseline `fa616d3c`: 186 MATCH / 11 MISMATCH |
| `a43_197_cand_04653811.json` | 197-case run on candidate `04653811`: 197 MATCH / 0 MISMATCH |
| `fix03_agent38_exe_anchors.py` | Independent PE/import/capstone anchor audit script |
| `exe_anchors_04653811.json` | Anchor audit result: 8/8 PASS |
| `fix03_agent38_extra_probe.py` | Agent-38 67-case edge probe (±inf/NaN/-0.0, `is_special` byte boundaries, COIN_ZERO) |
| `extra_67_baseline_fa616d3c.json` | Edge probe on baseline: 43 MATCH / 24 MISMATCH |
| `extra_67_cand_04653811.json` | Edge probe on candidate: 67/67 MATCH |
| `owner_probe_04653811.json` | Agent-38 rerun of owner `fix03_probe.py` on candidate with real `_finite` hook: 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY |
| `p07_validate_exe_04653811.txt` | `p07_validate.py --exe` captured output: OVERALL PASS, 476/476 vectors |
| `gen_scoring_data_check_04653811.txt` | `gen_scoring_recovered_data.py --check` output |
| `conformance_baseline_fa616d3c.txt` | Baseline (`fa616d3c`, 474 vectors) conformance harness output: 474/474 but extra 15/72 failed |
| `conformance_04653811.txt` | Candidate C++ conformance harness output: 476/476 + extra 72/72 PASS |
| `ctest_04653811.txt` | `ctest -R scoring` output: 4/4 PASS |
| `tests_recovered_04653811.txt` | `dg_scoring_recovered_tests.exe` output: 476/476 + 19/19 |
| `tests_scoring_04653811.txt` | `dg_scoring_tests.exe` output: 17/17 |
| `tests_facade_04653811.txt` | `dg_p16_agent47_scoring_facade_tests.exe` output: 8/8 |

See `reports/helpers/fix03-agent-38.md` for the full report.
