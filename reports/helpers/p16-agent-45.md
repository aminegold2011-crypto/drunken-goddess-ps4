# p16 - agent-45 helper: resolve p07 U18 `MakeSignedNumberText` grouping (`B_SIGNED_ASNUMBER`)

## Summary

Resolved p07 blocker `B_SIGNED_ASNUMBER` (item U18, UI contract result-screen signed
numbers) from the original shipping executable and removed the placeholder from the
recovered runtime, Python model, result-UI oracle/adapters, vectors, dossier and
docs. Branch `agent-45/help-p16` sits on owner head `e9bfca6` with commits `e7fc42c`
(U18 grouping resolution) and `260dd2f` (ctest registration + C++ runtime boundary
assertions).

Recovered semantics: `MakeSignedNumberText(int32 value, bool leading_space)`
(`0x144e57270`) emits sign (`+`/`-`) + optional `' '` + `FText::AsNumber(abs64)`
with `Options=nullptr` and empty `TargetCulture`. The null-options path uses the
default culture formatter's embedded `FNumberFormattingOptions::Default`
(`UseGrouping=1`), so the default en/invariant number builder inserts `,` every 3
digits for `|N| >= 1000`:

- `1234` -> `+1,234`; `-1234`, `leading_space=true` -> `- 1,234`
- `999` -> `+999`; `1000` -> `+1,000`
- `INT32_MIN` -> `-2,147,483,648`; `INT32_MAX`, `leading_space=true` -> `+ 2,147,483,647`

## Findings

Confirmed from exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (size `151393064`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`):

- `MakeSignedNumberText` `0x144E57270`: `movsxd`/`neg`/`cmovns` computes
  `abs64(int32)`, zeroes `r8d` (`Options=nullptr` at `0x144E572AE`) and the 16-byte
  culture ptr, calls `FText::AsNumber` `0x1411F23C0` (`0x144E572B1`), then
  `FText::Format` `{0}{1}{2}`.
- `FText::AsNumber` `0x1411F23C0` -> i18n singleton `0x1411FE200`, default culture
  formatter `0x1411C7400`, copies 24 bytes from formatter `+0x8c`
  (`0x1411F2425`/`0x1411F2440`/`0x1411F244B`), calls number formatter
  `0x1411CC9F0` (`0x1411F246E`).
- Formatter ctor `0x1411B7960` calls `FNumberFormattingOptions::Default`
  `0x1411E52F0` (`0x1411B79B4`): `UseGrouping=1`, `MinIntegralDigits=1`,
  `MaxIntegralDigits=324`, `MinFractionalDigits=0`, `MaxFractionalDigits=3`
  (raw bytes `33c066c7010001894104488bc1c6410200c741080100000048c7410c44010000c7411403000000c3`).
- Culture formatter init `0x1411C10F0` installs fallback group separator `','`
  (`0x2c` at `0x1411C14AD`), decimal `'.'` (`0x2e`), primary/secondary group size
  `3/3` (`0x1411C1554`/`0x1411C1571`), min grouping `1`.
- `NumberFormatter` `0x1411CC9F0` tests `options+1` (`UseGrouping`) and forwards
  separator/group sizes to `NumberBuilder` `0x1411CCB50` (`0x1411CCAA6`), which
  inserts the separator every 3 digits and reverses the UTF-16 temp buffer.

Unicorn real-body emulation (`options_default`, `formatter_ctor`, 13 builder
scenarios / 15 ops, `failed_ops=0`) confirms: `999 -> "999"`, `1000 -> "1,000"`,
`1234 -> "1,234"`, `1234567 -> "1,234,567"`, `2147483648 -> "2,147,483,648"`,
`9223372036854775807 -> "9,223,372,036,854,775,807"`, negative control
`UseGrouping=0` on `1234 -> "1234"`.

Confidence: high for the default en/invariant culture path observed in the exe.
No live UI screenshot of a grouped coin label was captured; evidence is static
PE anchors/call targets plus real-body Unicorn emulation of the exe functions.
A forced non-English OS culture is not configured by the shipping build.

## Changes

- `src/gameplay/scoring_recovered.{h,cpp}`: `make_signed_number_text` now inserts
  `,` every 3 digits for `|value| >= 1000` (C++ recovered runtime; header comment).
- `src/scoring_ui/recovered_result_composition.{h,cpp}`: same grouping in the
  result-screen composition; removed `B_SIGNED_ASNUMBER` from header/comments.
- `tools/gameplay/p07_scoring_model.py`: grouped `make_signed_number_text`;
  removed `B_SIGNED_ASNUMBER` blocker (16 remaining).
- `tools/gameplay/p07_validate.py`: updated U18 constant checks, added
  999/1000/1234/INT_MAX-space expectations, blocker count 16.
- `analysis/gameplay/scoring_recovered.json`, `analysis/gameplay/scoring_vectors.json`:
  dossier U18 -> resolved, summary 16 resolved / 14 partial / 16 blockers,
  414 vectors; U18_007/008/009 expected grouped text.
- `tools/gameplay/p16_agent4_result_ui_oracle.py`,
  `tools/gameplay/p16_agent4_static_audit.py`,
  `analysis/gameplay/p16_agent4_result_ui_vectors.json`,
  `tests/gameplay/test_p16_agent4_result_ui_audit.py`: oracle grouping, removed
  blocker, refreshed hashes/vectors, 20 new signed checks (366 total static checks).
- `tools/gameplay/p16_agent57_cleanroom_audit.py`,
  `analysis/gameplay/p16_agent57_cleanroom_inventory.json` (sha256
  `6ebb4b2aedbe7961433683ec0c2a4c6321aae53df595c359be97b4c253cff354`),
  `docs/gameplay/p16_agent57_cleanroom_audit.md`,
  `tests/gameplay/test_p16_agent57_cleanroom_audit.py`: U18 findings resolved.
- `docs/gameplay/scoring_recovered.md`: U18 resolved documentation, updated
  validation snapshot (111 constants, 16 blockers) and probe command.
- `tests/scoring_ui/test_p16_agent48_result_composition.cpp`: grouped expectations
  and 999/1000/boundary/space cases.
- `tests/gameplay/test_scoring_recovered_vectors.cpp`: direct C++ runtime grouping
  boundary assertions (999, 1000, -1000, 1234, INT32 min/max, INT64 min/max).
- `tests/gameplay/CMakeLists.txt`: registers `gameplay.p16_agent45_signed_number`
  ctest (unittest, `PYTHONUTF8=1`).
- New: `tools/rev/p16_agent45_signed_number_exe_probe.py` (static PE + Unicorn
  probe), `analysis/gameplay/p16_agent45_signed_number_probe.json` (committed
  evidence, sha256 `9b2f852eac22d640cb1bee4694a405577400ce1e1a60fcbf6ec12b426d23bdc6`),
  `tests/gameplay/test_p16_agent45_signed_number.py` (8 tests).

## Verification

Environment restore: `C:\dgps4-cache` was absent on resume; `python bin\ps4-fetch.py ensure`
re-downloaded/verified the release asset and extracted 107 files into
`C:\dgps4-cache\original` (exe identity verified above). `unicorn 2.1.4` installed
with `python -m pip install unicorn`.

Commands and observed results:

- `python tools\rev\p16_agent45_signed_number_exe_probe.py --emulate --require-unicorn`
  -> `[static] fingerprints 7/7 + byte anchors 54/54 + literals 5/5 + call targets 7/7: PASS`;
  `[unicorn] options_default + formatter_ctor + 13 builder scenarios / 15 ops, failed_ops=0: PASS`;
  `PROBE PASS`.
- `python -X utf8 -m unittest tests.gameplay.test_p16_agent45_signed_number -v`
  -> `Ran 8 tests ... OK` (probe rerun matches committed evidence, 0 skipped with exe+unicorn).
- `python tools\gameplay\p07_validate.py --exe` -> hashes `5/5`, vectors `414/414`
  (`units=30`), dossier `30/30 resolved=16 partial=14 blocked=0 referenced_vectors=414`,
  constants `111/111`, exe `sha256/size + image_base + fingerprints 81/81 + data_checks 14/14`,
  `OVERALL PASS`.
- Generator checks: `gen_scoring_recovered_data.py --check` ok (`sha256=0d4a4b27...`),
  `gen_search_collection_data.py --check` up to date (133995 bytes),
  `gen_scoring_data.py --check` up to date (52699 bytes, sha256 `45ebc740...`).
- `python tools\gameplay\p16_agent4_static_audit.py --exe <original exe>` ->
  layout 99, dossier 83, exe 5, functions 33, ctor 20, overkill 75, signed 20,
  level 31; `total: 366 checks, 0 failed`.
- `python -X utf8 -m unittest tests.gameplay.test_p16_agent4_result_ui_audit` -> 20 tests OK.
- `python -X utf8 -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit` ->
  17 tests OK (1 skip: target-hash drift by design).
- `python tools\gameplay\p16_agent5_scoring_conformance.py --harness build-agent45\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json`
  -> 486/486 (p07_414 414/414 + extra 72/72), PASS.
- `python tools\gameplay\p16_agent29_search_conformance.py --harness build-agent45\bin\dg_p16_agent29_search_exe_conformance.exe`
  -> strict 88/88 matched, skipped_no_api=0, PASS.
- `python -X utf8 -m unittest tests.parity.test_p16_agent38_host tests.parity.test_p16_agent38_runner tests.parity.test_p16_agent38_parity`
  -> `Ran 37 tests ... OK`.
- C++ build: fresh g++ 14.2.0 (MinGW) Release Ninja build in
  `C:\dgps4-a45\build-agent45` (488 steps, no errors);
  `ctest --test-dir build-agent45 --output-on-failure -j 4` -> `100% tests passed,
  0 tests failed out of 155` (12.69s). `dg_scoring_recovered_tests` -> `414/414 matched
  (0 failed)`, `19/19` Overkill/grouping behavior checks; `dg_scoring_ui_recovered_tests`
  and `dg_scoring_ui_p16_agent7_crosscheck` 2/2 each.

Failures/notes encountered:

- The pre-existing `C:\dgps4-a45\build` directory is a stale MSVC Ninja config whose
  environment lacked the VS header include paths (`fatal error C1083: Cannot open
  include file: 'cstdint'`), so verification used a clean g++ 14.2 build instead;
  the MSVC build files were not modified.
- `pytest` was not installed in the Python 3.12 environment; stdlib `unittest` was
  used (all scripts are unittest-compatible).
- `tests/parity/test_p16_agent38_emit.py` is not a test module (no such file);
  the parity trio is host/runner/parity as run above.

## Handoff / Next steps

- Owner agent-60: merge `agent-45/help-p16` (commits `e7fc42c`, `260dd2f` on
  `e9bfca6`); no edits touch agent-25's U13/`B_BOARD_DURATION` regions or legacy
  `src/gameplay/scoring.{h,cpp}` (agent-24 slice).
- `B_SIGNED_ASNUMBER` is removed; remaining p07 blockers are 16
  (`B_OVERKILL_RUNTIME`, `B_COIN_END_SEMANTIC`, `B_BOARD_DURATION`, ...).
- Optional follow-up: a live in-game result-screen capture with a coin bonus >= 1000
  can visually confirm the `1,234` grouped label; no code blocker remains.
