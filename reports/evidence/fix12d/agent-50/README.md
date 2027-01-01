# fix12d agent-50 evidence (F7 Retry/Title + F2 polarity, candidate `5c79c80c` + fix `1cd37630`)

All files are text/JSON/py/cpp/patch/log; no original game binaries or media are committed.
Candidate worktree: `C:\dgps4-a50\work\cand-fix12d`
(base `c73d1677` + `dc30afe6` a50 r2 + `f9bef2c1` a11 F7 timing + `5c79c80c` a49 R4 + `1cd37630` this fix).
Build dir: `C:\dgps4-a50\work\cand-fix12d-build` (MinGW g++ 15.2.0, CMake 4.5.0, Ninja 1.13.2).

| File | Purpose |
| --- | --- |
| `session_tests_cand_fixed.txt` | `bin\dg_gameplay_session_tests.exe` full output after `1cd37630`: `Summary: 52/54 tests passed, 12 failed checks`; all 5 F7/F2 tests PASS, 12 checks are inherited stale r15 pins. |
| `ctest_cand_fixed.txt` | `ctest --output-on-failure -j 4`: `97% tests passed, 7 tests failed out of 201` (6 inherited stale-pin tests + a49 raw `492fcb4c` pin at `test_story_event_bridge.cpp:320`, already fixed in a49 helper `72ea8a2f`). |
| `full_round_trace_cand_fixed.txt` | `dg_gameplay_session_trace.exe full_round`: 597 entries, 153 ticks, `hash=d4693f732f73531a` (unchanged by fix). |
| `full_round_trace_seed12345_cand_fixed.txt` | `--seed 12345`: 597 entries, 153 ticks, `hash=d0bde3b8aeb579cc` (unchanged). |
| `playthrough_run.txt`, `playthrough_summary.json` | `dg_playthrough.exe` on fixed candidate: `ok=1 records=769 body_records=767 final_tick=2795 final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`; summary sha256 `1dcc168ba05d7c7156702816fc96eb77a32306ecd493913a6db88a478b569d23`. |
| `p20_validate.txt` | `p20_trace_tool.py validate` PASS (769 records, 106311 B, sha256 `a419bbc5...`). |
| `p20_parity_validate.txt` | `run_parity.py validate`: VALID. |
| `p20_check_golden.txt` | `p20_trace_tool.py check-golden`: FAIL because committed golden is stale (748 records / 102233 B / `b4422c30...`; event 574 vs actual 595). |
| `build_after_fix.txt` | Incremental build after `1cd37630`: 23 targets, rc=0. |
| `fix_commit_1cd37630.patch.txt`, `fix_commit_1cd37630.stat.txt` | Full patch/stat of the code+test fix commit on helper branch (cherry-pick `1cd37630`). |
| `retry_stale_effect_probe.cpp` | Independent probe: Retry/Title navigation in Ending_01/Ending_02/GameOver, then next run on the same MainGameSession context for 161 ticks. |
| `retry_stale_effect_probe_before.txt` | Pre-fix: stale `hide_widget WB_Ending` after nav = 1 in Ending_01 Retry/Title and GameOver Retry/Title (0 in Ending_02 because its decoded effects are suppressed). |
| `retry_stale_effect_probe_after.txt` | Post-fix: stale hide = 0 in all 5 cases; next run emits only `camera_fade 0.60` + `show_widget WB_MainGame`. |
| `ending_timing_probe.cpp`, `ending_timing_probe.txt`, `ending_timing_probe_compare.txt` | a11 timeline probe on candidate: Ending_01 tick 1 WB_Ending shown + HideEnding WB_Ending once at tick 127; Ending_02 achieved=[2] no defeat overlay; GameOver WB_Ending + choice_dialog + HideEnding tick 127. LF-normalized output sha256 `bdd72325...` equals a11's file (raw fixed file CRLF sha256 `12569aef...`). |
| `lifecycle_probe.txt`, `lifecycle_probe.json` | a23 lifecycle probe v2 (`origin/agent-23/help-fix12:tools/gameplay/fix12_lifecycle_probe/`): `checks=61 passed=61 failed=0` (F5 8/8, F7 6/6, F1/F2 47/47); JSON sha256 `69ce2103...`. |
| `disasm_endings.py`, `disasm_endings.json`, `disasm_AchieveEnding.txt`, `disasm_ShowEnding.txt`, `disasm_HideEnding.txt` | Fresh capstone disassembly of the original exe (`9c657b78...`, 151393064 B): AchieveEnding `0x144e051a0`, ShowEnding `0x144d86610`, HideEnding `0x144d7f010`. |
| `SHA256SUMS.txt` | sha256 of every file in this directory (excluding itself). |
