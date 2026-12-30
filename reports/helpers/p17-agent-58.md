# p17 — agent-58 helper: independent Python EventScript VM conformance oracle

## Summary

Delivered an independent, Python-standard-library-only differential conformance
oracle and its unittest suite for the recovered p09 EventScript VM contract and
p17 host runtime. The oracle has two surfaces:

1. `--vectors` recomputes all **481** committed p09 vectors from the recovered
   contract, decoded 126-script asset corpus, command schema, handler
   classification and raw p54 anomaly inputs, then reports any mismatch. All
   **481/481** vectors match and all **21/21** source cross-checks pass.
2. `--host-trace` / `--compare` reproduces the C++ host harness JSONL
   byte-for-byte for six recorded configurations (default 126-script run,
   `--shared-state`, `--strict-unknown`, `--script CS_Battle_Win`, the combined
   options case and the multi-script case). All six generated traces equal the
   reference `dg_eventscript_harness.exe` traces byte-for-byte (including
   `records_sha256`, `suite_trace_hash`, line counts and exact file bytes).

Only two new files were added (`tools/gameplay/recovered_oracle.py`,
`tests/gameplay/test_eventscript_recovered_conformance.py`); no owner files
(`src/story/src/vm.cpp`, `vm.hpp`, `command_table.cpp`,
`command_handlers.hpp`, owner tests) were modified.

## Findings (confirmed by observed execution)

- **Vector corpus layout:** 481 vectors = 39 VM core + 173 command + 53
  condition + 42 serialization/default + 48 behavioral + 126 per-script.
  Recomputed category results: `vm_core 39/39`, `commands 173/173`,
  `conditions 53/53`, `serialization 42/42`, `behavioral 48/48`,
  `scripts 126/126`; failures `0`.
- **Decoded corpus cross-checks (recomputed from
  `event_scripts_decoded.json`):** 126 assets, 6547 exports, 6541 properties,
  6054 command exports, 367 condition exports; 6421 object references all
  resolved with 0 dangling, 0 unreachable non-root exports, 0 outer-chain errors
  and 0 execution-order errors.
- **RunScript recovery:** 153 RunScript exports, 152 resolved, 1 unresolved
  target `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00` referenced
  by `/Game/Bacchus/EventScript/Search/CS_Serach_ConfirmFinishSearch#44`
  (outer 20); no alias to the present sibling `CS_EVENT_060_01`, which is
  referenced by `/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_00#43`
  (outer 23); missing-return 0 and diagnostic VA `0x14756c310`.
- **Switch / jump recovery:** 57 switch exports recomputed into pattern counts
  (`other_conditions_with_default=37`, `result_index_only=8`,
  `result_index_with_default=6`, `mixed_result_index_and_other_conditions=4`,
  `other_conditions_only=2`); all 10 raw p54 `switch_case_anomalies` rows match
  the recomputed inventory. Backward jumps: 2 exports in
  `Event/EVENT_230/CS_EVENT_230_00` (exports `[126, 127]`, target index `75`).
- **Random constant:** the recovered contract prints the multiplier as
  `3.051851e-05`; materializing it as binary32 gives `0x38000100`
  (`3.0518509447574615e-05`), reproducing the vector behaviour for
  `rng=32767, Probability=1.0` (the unrounded decimal gives `1.00000001717`).
- **Leaf/VM core:** shared no-op handler `0x144480680` (`CBS_Command_Comment`,
  `Label`, `Log`) has execute size 3 and disassembly bytes `33 c0 c3`
  (`xor al,al; ret`), returns 0/`false`, and therefore triggers `post_exec`.
- **Six C++ harness reference traces:** byte-identical output was regenerated
  by the oracle for every recorded configuration:
  - `iso`: 126 scripts / 126 finished / 0 faulted / 3217 events / 60
    diagnostics / 4735 commands / 18 unknown / 3404 lines;
    `records_sha256=72d40e77d7725c9f5f84f68dc603f84cdbce706e5f1267f9309211fdfe224c37`,
    `suite=9638c7a5c062f99a`;
  - `shared`: 126/126/0/3137/60/4624/18 / 3324 lines;
    `records_sha256=e2051d27ae2d42f4adc6f223aab2185c08dd26c6ccfa8e9f015422c31655276e`,
    `suite=3b719ad0f943002a`;
  - `strict`: 126/116/10/2518/70/3740/10 / 2715 lines;
    `records_sha256=32a9b1af447979f522aad641845e0d6834a94f5ce01fa1df8ebea685ec8b7a74`,
    `suite=dc7e03e28703f147`;
  - `win`: 1/1/0/58/0/107/2 / 60 lines;
    `records_sha256=5ded65e0ca7662bdf7d6075790d3d1a5935cd88fdef6db854e673c985c925eba`,
    `suite=00a755ed169966a6`;
  - `opts`: 126/125/0/4641/60/6370/146 / 4828 lines;
    `records_sha256=f559052a2550a7ac7483f9473f3ae131e1248fd936047e9059d94c103836b11c`,
    `suite=9e410eb69afa5679`;
  - `multi`: 2/1/1/40/1/71/1 / 44 lines;
    `records_sha256=a574e6e18654d0c4bb8a330e0fdeab68ff4be4fbf9e2244abaa5aa17361e0ffb`,
    `suite=395209d3e2eb8ed7`.
- **Host trace compatibility:** `--compare` reports `exact_match: true` and
  `first_diff: null` for generated traces and `--trace-in` comparisons; a
  mutated trace produces `exact_match: false` and exit code 1.
- **Independent oracle implementation:** the oracle imports only Python
  standard-library modules (`argparse`, `collections`, `hashlib`, `json`,
  `math`, `pathlib`, `re`, `struct`, `sys`, `typing`) and neither imports nor
  loads `eventscript_vm_reference`, `vm_recovered_core`, `vm_recovered_vectors`
  or `verify_eventscript_vm_recovered` at runtime (checked by AST and isolated
  subprocess tests). Metadata recomputation produces identical results when
  constructed with an empty vector document, and behavioral outputs are
  unchanged when every vector's `expected` payload is replaced with a sentinel,
  confirming expected values are not used as inputs.

## Changes

- Added `tools/gameplay/recovered_oracle.py` (5804 lines, 233493 bytes,
  SHA-256 `f6fc942a3b8429d8b038fc3cd60134098ebed7d7ce5981495c8dd68058c04194`):
  - independent host-profile VM/runtime trace generator (JSONL serializer
    matching the C++ harness, FNV-1a/SHA-256 summaries, CLI option parity);
  - `VectorOracle` recomputing metadata, serialization/ctor-default encodings,
    behavioral outputs, per-script hashes and script-aggregate checks from the
    decoded assets and recovered contract;
  - CLI `--vectors` and optional `--vectors-out PATH` (exit 0 on all-pass, 1 on
    mismatch, 2 on argument errors), deterministic sorted JSON report;
  - preserved `--host-trace` / `--out`, `--compare`, `--trace-in`, `--bundle`,
    `--script` (repeatable), `--seed`, `--step-seconds`, `--default-choice`,
    `--max-steps`, `--shared-state`, `--strict-unknown`,
    `--stop-on-missing-script`, `--arg-bool`, `--arg-int`, `--arg-str`.
- Added `tests/gameplay/test_eventscript_recovered_conformance.py` (470 lines,
  18079 bytes, SHA-256
  `87553444f96e802fadcc81c5fc1b8cc563289cadc3d0a057f40b384cf5efc9af`):
  12 unittest cases covering all 481 vectors, vector independence/tampering,
  CLI determinism/standalone `--vectors` (no bundle required), exit codes,
  six golden C++ harness trace configurations, `--compare` exact/mismatch, and
  stdlib-only independence.
- Added this report `reports/helpers/p17-agent-58.md`.

## Verification

All commands were run from `C:\dgps4-a58\repo` with
`$env:PYTHONIOENCODING='utf-8'`.

- `python -m py_compile tools\gameplay\recovered_oracle.py tests\gameplay\test_eventscript_recovered_conformance.py`
  -> `py_compile_exit=0`.
- `python tools\gameplay\recovered_oracle.py --vectors --vectors-out "$env:TEMP\a58_vec1.json"`
  -> exit 0; JSON report has `ok: true`, `total: 481`, `passed: 481`,
  `failed: 0`, source checks `21/21`, category totals 39/173/53/42/48/126.
  A second run produced byte-identical output
  (`--vectors-out` SHA-256 `fa4e59dc538d46a663169abcf42a7786dc0aba7689eddee3813f6a6553f92f`
  at the time of check); `--vectors` stdout was identical across two runs.
- `python tools\gameplay\recovered_oracle.py --vectors-out ...` without
  `--vectors` -> exit 2 with `oracle: --vectors-out requires --vectors`.
- `python -m unittest tests.gameplay.test_eventscript_recovered_conformance -v`
  -> `Ran 12 tests in 6.801s`, `OK`.
- `python -m unittest tests.gameplay.test_eventscript_vm_recovered -v`
  -> `Ran 15 tests in 0.982s`, `OK` (existing p09 suite still passes unchanged).
- Differential C++ harness comparison (reference traces in
  `C:\Users\RDP\AppData\Local\Temp\opencode\p17_a58\harness_*.jsonl`, generated
  by `dg_eventscript_harness.exe` SHA-256
  `23ad6f6251f1ee01772a352939f54363f24376950dc2cda8d293b720b06581cf`):
  - `--compare` on iso/shared/strict/win/opts/multi all returned
    `"exact_match": true`; full regenerated files were byte-identical to all six
    reference files (line counts 3404, 3324, 2715, 60, 4828, 44; reference
    SHA-256s `a28fa687...`, `389330...`, `4ae854...`, `638926...`, `83a35e...`,
    `324998...` respectively). See `GOLDEN_HOST_TRACES` in the test file for
    exact counts/hashes.
- `git status --short` -> only the two new files plus this report; no owner
  files changed.

## Handoff / Next steps

- Owner agent-3 can cherry-pick/merge `agent-58/help-p17`; the oracle is
  additive and does not require build integration. Run
  `python tools/gameplay/recovered_oracle.py --vectors` for a standalone
  481-vector gate, or import `recovered_oracle.validate_vectors()` in CI.
- The unittest suite encodes the six recorded C++ harness trace summaries as
  golden constants so it remains runnable on CI hosts without the Windows
  harness binary or temp reference traces. If the C++ harness output schema or
  runtime semantics intentionally change, regenerate those six traces and
  update `GOLDEN_HOST_TRACES`.
- Known limits / honestly unmodelled gaps: the native vector models cover the
  recovered VM core, condition wrappers/predicates, CBS control flow, the four
  BP Kismet programs (`AddCoinBattleWin`, `HideCoinUI`,
  `Show/HideSelectGlassGuide`, unused `Show/HideLetterBox`) and script
  inventory/validation; individual BCS game-effect handler bodies are checked
  through recovered dispatch/return-class metadata rather than a full gameplay
  state simulator, and full 126-script execution is validated against the host
  profile (which mirrors the C++ host harness, not native game application).
  Four BP classes are recovered from Kismet bytecode (17 exports); 12 condition
  classes are unused/unmapped in schema; `CS_EVENT_060_00` is absent and must
  not be aliased to `CS_EVENT_060_01`; 7 layout-gap commands and 33 command + 12
  condition natively-known zero-export classes remain documented contract
  gaps, not stubs in the oracle.
