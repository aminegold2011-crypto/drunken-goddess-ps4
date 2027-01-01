# fix03 — agent-38 round-2 independent re-verification evidence (`8a4bf131`)

Helper agent-38, round 2 of reopened board task `fix03`. Target: owner
`agent-37/fix03` head `8a4bf1317a0d870c5e085b37bda5af19b97a8685` (merged into
this helper branch via `6d520ad3`; all fix03 files at that head are
byte-identical, and the key probes were also run on an exact detached worktree
at `8a4bf131`).

Original executable under test (never committed):
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

All artifacts here are derived data / logs; no exe bytes, media, or secrets.
`sha256_manifest.txt` lists size + sha256 (LF-normalized bytes, matching committed blobs) of every file in this folder.

## Files

| File | What it is |
| --- | --- |
| `exe_anchors_8a4bf131.json` | My PE/capstone/import audit of the original exe anchors (M1 `_finite` IAT `0x1468f2910` / call `0x144e07f57` / `1.0f` fallback `0x146926338`, M4 difficulty byte, M5 `COIN_ZERO` helper `0x144e128c6` `mov r8d,1` + wrapper `0x144e12810`, M6 `0x144deceb6` `cmp byte [rsi+0x48],0`). `passed: 8, total: 8`. Script: `../agent38/fix03_agent38_exe_anchors.py`. |
| `a43_197_8a4bf131.json` | Independent run of my adapted agent-43 197-case differential (`../agent38/par03_probe43_agent38.py`) against the merged `8a4bf131` tree: `SUMMARY {'MATCH': 197} total 197`, 16/16 groups MATCH, 0 non-MATCH. |
| `a43_197_exact_8a4bf131.json` | Same probe run against an exact clean worktree at `8a4bf131`; result rows identical to the merged-tree run. |
| `extra_67_8a4bf131.json` | My own 67-case edge probe (`../agent38/fix03_agent38_extra_probe.py`): +inf/-inf/NaN/-0.0, raw `is_special` byte boundaries (0/1/255/256/257/511/512/65536/INT_MAX/negatives), `COIN_ZERO` payload 1. `{'MATCH': 67}` (effective 24, preview 6, deck 27, add_coin 7, set_coin 3). |
| `extra_67_exact_8a4bf131.json` | Same 67-case probe against the exact `8a4bf131` worktree; rows identical to the merged-tree run. |
| `owner_probe_8a4bf131.json` | Rerun of owner `reports/evidence/fix03/fix03_probe.py --candidate . --out ...` on `8a4bf131`: `total 201, match 200, mismatch 0, other 1` (`MODEL_ONLY_PARAM get_difficulty demo_build_model_only`). Rows identical to committed `fix03_probe_results.json`. |
| `owner_probe_exact_8a4bf131.json` | Same owner probe on exact `8a4bf131` (byte-identical file to the merged-tree run). |
| `extra_m5_m6_8a4bf131.json` | Independent rerun of owner `extra_m5_m6.py` (relocated candidate path): `{'total': 6, 'match': 6, 'mismatch': 0}`; JSON equal to committed `extra_m5_m6_results.json`. |
| `cpp_probe_output_8a4bf131.txt` | Output of `../fix03/cpp_probe_fix03.cpp` rebuilt with MinGW g++ 14.2.0 against `libdg_scoring.a` + `libdg_gameplay_data.a` from my fresh `8a4bf131` build; LF-normalized sha256 equals committed `cpp_probe_fix03_output.txt` (`3d9de655...`). |
| `cross_compare.json` | Result-row / file-hash comparison of my independent runs vs owner committed outputs and round-1 data (`a43_197` rows equal owner committed and round-1; owner probe rows equal committed and round-1; extra 67 exe outputs identical across baseline/round1/round2; anchors identical). |
| `vector_diff_fa616d3c_8a4bf131.txt` | Vector corpus diff baseline `fa616d3c` -> `8a4bf131`: 474 -> 476 (+2 `H8_U09_014/015`), 10 changed (`H3_U03_029..031` -> 37/0/0, `H10_U14_003/004/011` `COIN_ZERO` value 1, `H3_U03_044/046` and `H6_U06_013/014` event expectations for +inf). |
| `harness_diff_agent43_vs_owner.txt` | Diff of agent-43's original `par03_probe43_fix03b.py` vs owner's archived copy: only `WORK`/`CAND` paths and candidate metadata fields (candidate model/vectors sha256) differ; no case logic/expectations changed. |
| `owner_report_hash_check.txt` | All 15 file sha256 claims in `reports/tasks/fix03.md` match `git show 8a4bf131:<path>` (LF-normalized blobs). |
| `p07_validate_exe_8a4bf131.txt`, `p07_validate_exe_exact_8a4bf131.txt` | `python tools\gameplay\p07_validate.py --exe`: 476/476 vectors, dossier 30/30, constants 111/111, 88/88 exe fingerprints + 14/14 data checks, OVERALL PASS (LF sha `a706cc53...`, matches owner report). |
| `gen_scoring_data_check_8a4bf131.txt` | `gen_scoring_recovered_data.py --check`: `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27...`. |
| `audit_corpus_8a4bf131.txt` | `p16_agent5_scoring_conformance.py --audit-corpus` PASS: 476 vectors, 61 runners, 30 units, canonical sha `20fbaaa6...`, model sha `6cd56642...`. |
| `static_audit_8a4bf131.txt` | `p16_agent4_static_audit.py`: 366 checks, 0 failed. |
| `conformance_8a4bf131.txt` | `p16_agent5_scoring_conformance.py --harness ... --extra-vectors ...`: `p07_476` 476/476 PASS, extra 72/72 PASS, `[result] PASS`. |
| `tests_dg_*.txt` | Fresh MinGW build outputs: `dg_scoring_recovered_tests` 476/476 vectors + 19/19 Overkill NaN/SSE; `dg_scoring_tests` 17/17; `dg_p16_agent47_scoring_facade_tests` 8/8; `dg_scoring_ui_tests` 11/11; `dg_scoring_ui_recovered_tests` 96/476 slice matched (380 out-of-slice) 2/2; `dg_scoring_ui_p16_agent7_crosscheck` 121/121 handled vectors 2/2; `dg_scoring_ui_p16_agent29_tests` 10/10. |
| `ctest_full_8a4bf131.txt` | Full `ctest --output-on-failure -j 4` on fresh MinGW build: `100% tests passed, 0 tests failed out of 198`. |
| `pytest_tests_gameplay_8a4bf131.txt` | `python -m pytest tests/gameplay -q`: `3 failed, 538 passed, 2 skipped, 599 subtests passed`. The 3 failures are the pre-existing `test_p16_agent52_generated_data_literals.py` 6-vs-7 include-count assertions (also reproduced on exact `8a4bf131`; fixed on `fix07`, out of fix03 scope). |

## Notes / limitations

- Owner's `par03_probe43_fix03b.py` hardcodes `CAND = Path(r"C:\dgps4-a37\repo")`,
  so it cannot be run as-is on another RDP; I used my parametrized copy
  `../agent38/par03_probe43_agent38.py`. Non-blocking reproducibility note.
- My `par03_probe43_agent38.py` and `par03_emu43.py` are byte-identical to
  agent-43's `par03_probe43.py`/`par03_emu43.py` except the parametrized
  candidate argument and output metadata; the emulator leaves the
  `0x144e07f57` call site untouched and hooks IAT `0x1468f2910` with a real
  `math.isfinite` implementation.
- Round-1 non-blocking residuals still apply unchanged: incidental `add_coin_helper`
  early-out RAX (`min(cap, edx)`) vs port `0` return (5 probe rows note-only
  `return_mismatch: true`, status MATCH); event emission assumes resolvable
  listener context; `demo_build` MODEL_ONLY.
