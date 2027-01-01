# par06 — P06-C helper (agent-50): replay/gameplay parity checks, deterministic outputs/hashes vs original reference, p89 ORIGINAL_PARITY_GAP re-check, and p16 stale synthetic corpus fix

## Summary

Agent-50 helper row **P06-C** on `par06` (Original-vs-port parity: playthrough,
trace, replay & deterministic state, p20/p90). Branch `agent-50/help-par06`
(from `origin/main` `b4908bf5`). Candidate pinned at p95
`a520f1f1` + p93 `d8d0a25f`; candidate work tree `work\par01-cand` verified
blob-for-blob (2844/2844 tracked blobs present; only 2 stale p95 docs differ
from `a520f1f1`, matching `2c594d42`; all code/tools/tests/data identical).

Truthful verdicts:

| Area | Verdict | Evidence |
| --- | --- | --- |
| Replay/gameplay host determinism (p90/p46 replay + regression runner, p89 port replays, parity gate + host-smoke) | **PASS** | fresh runs on this RDP; hashes below |
| p95 P95-30 original cross-review | **PASS** (14 PASS / 2 WARN / 0 FAIL) | fresh JSON byte-identical to committed `11c9fa0b...` |
| Original-vs-port parity (p89 `p89_port_compare.py`) | **ORIGINAL_PARITY_GAP** | 0/6 exact, 0/6 runtime, 0/6 semantic; 8 port screens missing |
| `tests/parity` full suite on pinned candidate **before** fix | **MISMATCH** (309 tests, 4 failures, 4 skipped) | stale p16 synthetic corpus + emitter crash + latent host adapter divergence |
| Same suite **after** delivered patch (p16 corpus + host adapter refreshed to original-exe-faithful behavior) | **PASS** (309 tests, 0 failures, 4 skipped) | fresh run on this RDP; full log |

Root causes of the 4 failing parity tests are confirmed against the **original
shipping exe** (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B,
SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`):
`AdvanceChallengeRounds` inline gate `0x144e1364f` and `GetRerollCost` cache
no-store path `0x144df0c67..0x144df0c87`. The committed p16 goldens/manifest
predate the p16-52 (`3e870fa5`) and p87 (`04095f67`) recovered-logic fixes; the
recovered oracle/C++ runtime is faithful, the goldens + test pins were stale.
A verified patch is delivered (not committed to candidate source because
`origin/main` has no `tools/parity`): `reports/evidence/par06/agent50/p16_stale_corpus_fix.patch`.

## Findings

### 1. Candidate pin and identity

- Tips at verification time: `origin/main` `b4908bf5`, `origin/agent-2/p95`
  `a520f1f10b4615923f5560f90e2937974afea171`, p93
  `d8d0a25f634d0058f6997891dc3a73ffde1f6945`; `merge-base(a520f1f1, d8d0a25f)`
  = `d8d0a25f` and `2c594d42` is an ancestor of `a520f1f1`.
- `work\par01-cand` vs `a520f1f1` (`git ls-tree -r -z` + git blob SHA-1 per
  file, measured **before** the fix experiment): 2844 blobs, 0 missing,
  **2 modified**: `docs/ps4/release_signoff.md` (candidate blob
  `159693ab322f15ff` = `2c594d42`, vs `a520f1f1` `fa7b77aa500b231d`) and
  `docs/ps4/runtime_constraints.md` (`7e7b8a94f523e6ac` = `2c594d42`, vs
  `184c25586fc85081`). Both are stale pre-p93 doc text only. 57 untracked
  files = 52 `.pyc` + 5 prior `analysis/parity/par06_*` p89 outputs.
- Original artifacts freshly fetched (`python bin\ps4-fetch.py ensure`, RC=0;
  zip 1,195,412,703 B SHA-256 `221beba2...700f7` verified): exe SHA-256 above;
  `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` `5ce71aed856d5d41...`,
  `.ucas` `03a5b87ed0fb7629...`, `.utoc` `6a4290fe24af158d...`.
- Fresh host binaries (MinGW g++ 14.2, `work\par06-build\bin`): `dg_replay.exe`
  616,472 B `397551ed217d42b2...`, `dg_runtime.exe` 4,442,516 B
  `b24d4f60cc544bdd...`, `dg_regression_runner.exe` 890,630 B
  `f1691f3503c28a7b...`.

### 2. Replay / gameplay determinism — PASS (fresh on this RDP)

- `dg_replay.exe replay --in tests\replay\golden\boot_flow.replay.json --verbose`
  (twice, RC=0): `actual_trace_hash=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`
  == expected; `frames=69 ticks=94 events=19 transitions=7 renders=62 quit=1
  stack_empty=1`; both runs byte-identical.
- `dg_replay.exe record --format json --scenario boot_flow` twice: identical
  19,978 B replay JSON, SHA-256
  `b9318a8e0b2e982401df100441de74d45788806ea54838fdfff1b31150ec793d`;
  replaying each with `--trace-out` produced identical 42,024 B canonical traces
  SHA-256 `daa94841...` twice.
- `dg_replay.exe replay --in analysis\rev\vectors\p46_pause_frames.replay.json`:
  RC=0, actual == expected
  `d8ea74e016583c11829baf227a356e8673ec974e5630c3537bf86e2b1f77cd33`,
  frames=4 ticks=2 events=0 transitions=2 renders=1 quit=0 stack_empty=0.
- `dg_regression_runner.exe verify --manifest tests\replay\golden\manifest.json --verbose`:
  RC=0, `entries=2 checked=2 passed=2 failed=0 ok=yes`;
  `PASS boot_flow ... hash_ok=yes metrics_ok=yes codec_ok=yes
  live_record_ok=yes binary_bytes=4067 json_bytes=19977 expected=actual=daa94841...`;
  `PASS avsync_manual_scheduler hash_ok=yes metrics_ok=yes expected=actual=92342fcab34cb0dbc93b6eea80a9d8bb4da5eade302a736066dbd454fe8180b4`.
- `tools\rev\verify_input_dossier.py --cli dg_replay.exe`: RC=0,
  `checks: passed=1104 failed=0 skipped=3 total=1107` (the 3 skips are missing
  original `Config/*.ini` files not in the original cache; same as committed).
- `tests\gameplay\test_input_replay_recovered.py --cli dg_replay.exe`: RC=0,
  `PASS: 359 checks (input mapping + recovered UINav evidence + DGRP v1 CLI)`.
- `tools\parity\run_parity.py gate --repo-root . --host-binary <dg_runtime.exe>
  --host-smoke --require-original`: RC=0, **PARITY GATE PASS**; manifest
  `tools/parity/goldens/manifest.json` SHA-256 `accc66b5...f8400`; 9 entries
  (3 original loaded, 6 synthetic replayed, 0 mismatches); `coverage_ok=True`;
  `host-smoke: PASS ticks=24 records=41
  sha256=dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d deterministic=True`.
- `tools\gameplay\p95_agent1_original_crossreview.py --root . --json-out ...`:
  RC=0, `SUMMARY verdict=PASS pass=14 warn=2 fail=0 total=16`; fresh JSON
  6,124 B SHA-256 `11c9fa0bb127cf2094dc3addd384d83a4f161ad554bd4e655231318ec72c43ab`
  byte-identical to committed `analysis/release_gate/p95_agent1/original_crossreview.json`.
  WARNs (carried, not fixed here): `code.level_advance_and_rule_change_cost_wiring`,
  `code.reroll_cost_rule_multiplier_layer`.

### 3. p89 original-vs-port parity — ORIGINAL_PARITY_GAP (unchanged)

`python tools\parity_audit\p89_port_compare.py --repo-root . --host-binary
<dg_runtime.exe> --out ...`: RC=0, verdict `ORIGINAL_PARITY_GAP`,
`diffs_exact 0/6`, `diffs_runtime 0/6`, `semantic_matches 0/6`; port replays
deterministic: `p89.port.p49_boot_title` 60 records SHA-256 `ba36a83f...5e54`,
`p89.port.p02_full_flow` 60 records SHA-256 `98948815...4659` (identical to
committed `analysis/parity/par06_traces/*`); port screens only
`boot, gameplay, title`; missing `bar_round, cutscene, load, menu, pause,
result, search, settings`. Fresh JSON SHA-256 `ebc8cccd...` (committed
`538b4e1a...`; differences are the `--out` path and command-line paths only).
Original-vs-port parity therefore remains **NOT achieved** on this candidate;
do not report p89 as passing.

### 4. MISMATCH: p16 synthetic parity corpus stale after later recovered-logic fixes

Before-fix baseline on pinned candidate (`tests/parity`, 309 tests):
`FAILED (failures=4, skipped=4)` in 216.108 s, RC=1. Individually reproduced:
`tests.parity.test_p16_agent38_parity` 11 tests / 3 failures;
`tests.parity.test_p16_agent38_host::test_fam_binding_when_recovered_runtime_is_merged`
1 failure (host module 7 tests, 95.9 s).

**Failure 1+2 — stale `fam_flow` golden (test_replays_execute_byte_identically_to_goldens:215,
test_fam_binding_when_recovered_runtime_is_merged:429).**
Actual/recovered output SHA-256 `159be26820b3d3301327a5126c8cf5b13d9a56ec5c477739441714407986318d`
vs committed `0a69921fcd303de60f8296402e74e4c8173ea66846a2435e8f3d3e5fb7b00c96`;
the two mismatching records are 65/66 (tick 7, `epoch_match_count1_free1`,
`epoch_match_count2_free1`): committed golden expects `new_cached_max` 1/2,
recovered model + C++ runtime emit 0 (with `cached_max=0`).
Root cause: p87 commit `04095f67` ("fix D1 GetRerollCost cache no-store + D2
InternalLevel erratum") updated `tools/gameplay/fam_runtime_model.py::reroll_cost`
and `src/gameplay/fam_skill_runtime.cpp`; the golden (`tools/parity/p16_agent38_goldens/p16_agent38_fam_flow.jsonl`,
last touched `1bf630fa`), manifest pins and `tests/parity/test_p16_agent38_parity.py`
EXPECTED were not refreshed.
Independent original-exe confirmation (`reports/evidence/par06/agent50/orig_gate_disasm_agent50.py/.json`,
capstone 5.0.7 + pefile 2024.8.26): `GetRerollCost 0x144df0c30` compares
`[rdi+0x66c]` (cache epoch) with `[rdi+0x37c]`; on equality loads
`eax=[rdi+0x670]` (`cached_max`), `cmp ebx(count), eax` and `jge 0x144df0c87`
(`7d 0e` at `0x144df0c77`) **skips** both stores (`+0x66c` at `0x144df0c79`,
`+0x670` at `0x144df0c81`). So `new_cached_max` stays `cached_max=0` for
count=1/2 → recovered model/C++ is faithful, the golden is stale.

**Failure 3+4 — stale `search_flow` golden + emitter crash
(test_write_corpus_regenerates_committed_files_byte_for_byte:280,
test_separate_manifest_gate_passes_with_documented_coverage_gaps:243).**
`tools/parity/p16_agent38_emit.py` `build_search_flow` line 812 unconditionally
read `advanced_ch["coins"]`; after p16-52 commit `3e870fa5` tightened
`tools/gameplay/p06_search_rules_oracle.py` with the native inline gates,
the second `advance_challenge_rounds(challenge_player, challenge_data, 5, 400)`
returns `{"ok": False, "reason": "exceeds_required_wins"}` (no `coins` key) →
`KeyError: 'coins'` in `--write-corpus` and in the separate manifest gate.
Independent original-exe confirmation: `AdvanceChallengeRounds 0x144e13590`:
`0x144e1361a` loads `win_count [rbx+0x274]`, `0x144e13628 inc r9d`, `cmp
r9d,1 / jl reject`; `0x144e1364f cmp rcx, rdx` (`48 3b ca`) and `0x144e13652
jg 0x144e136a7` (`7f 53`) enforce `(int64)(win+1) + N <= required_wins`;
reject path `0x144e136a7 xor al,al`, success `0x144e136a3 mov al,1`; coin
store `0x144e1365d` only after the gate. Fixture win=5, N=5, required_wins=10
→ 11 > 10 → reject, player untouched (coins 600, win_count 5).
The committed `p16_agent38_search_flow.jsonl` still encodes the pre-p16-52
behavior (`ok` `[False,True,True]`, `win_count` `[0,5,10]`, `coins`
`[1000,600,200]`); `test_search_flow_edges` passed only because it reads the
stale committed golden.

**Latent Failure 5 — C++ host search adapter lacked the same gate
(tools/parity/p16_agent38_host.cpp).** After regenerating the golden to the
native-faithful oracle output, the host binding compiled from the recovered
C++ runtime (`src/gameplay/search_collection.cpp`) still accepted the second
`skip_5`, producing 8 mismatches (coins 200 vs 600, ok true vs false, reason
"" vs `exceeds_required_wins`, win_count 10 vs 5, plus 2 extra score records)
and 74 vs asserted 76 compared record pairs. Cause: the harness's local
`advance_challenge_rounds` helper only checked cost, although its sibling
`can_advance_challenge` already implemented the `required_wins` gate; the
pre-fix host test passed because host and stale golden agreed with each other.
Fixed to the full native gate order with no mutation on rejection and
conditional score emission.

**Stale pins/coverage gaps found:**
- `tests/parity/test_p16_agent38_parity.py`: fam `EXPECTED` sha `0a69921f...`
  and search sha `4e11974a...` + records 77, manifest sha pin `7ef15c8e...`,
  curated `test_search_flow_edges` expectations all stale.
- `tests/parity/test_p16_agent38_host.py`: line 497 compared pairs 76 hard-coded
  (search golden now 75 records / 74 pairs).
- `tools/parity/p16_agent38_manifest.json` is a **separate** manifest from
  `tools/parity/goldens/manifest.json` read by `run_parity.py gate`; the gate
  still reports PASS on the broken candidate because it never loads the p16
  corpus.
- The p95 CTest suite (198/198 on candidate, per p95 evidence) registers
  Python tests `dg_runtime_parity_trace_python_tests`
  (`tests/parity/test_trace_contract.py` only) and gameplay conformance
  scripts, but **not** `tests/parity/test_p16_agent38_parity.py` or
  `test_p16_agent38_host.py` (checked `work\par06-build\*\CTestTestfile.cmake`),
  so this stale corpus could stay hidden behind a green CTest run.

### 5. Delivered fix (patch, verified from pristine `a520f1f1` blobs)

`reports/evidence/par06/agent50/p16_stale_corpus_fix.patch` (13,667 B, SHA-256
`2b1f3b5644b8f8098c07c07b06894dff45951771894d1593eeda6829ad0166b8`).
`git -c core.autocrlf=false apply` from pristine `a520f1f1` copies reproduces
all 7 fixed files' SHA-256 exactly (verified in `work\par06-evidence\patchcheck`).

| File | Before (bytes / sha256) | After (bytes / sha256) |
| --- | --- | --- |
| `tools/parity/p16_agent38_emit.py` | 72,483 / `ff7f0ffd...` | 72,912 / `33459446...` |
| `tools/parity/p16_agent38_manifest.json` | 3,200 / `7ef15c8e...` | 3,200 / `15fc9611...` |
| `tools/parity/p16_agent38_goldens/p16_agent38_fam_flow.jsonl` | 11,299 / `0a69921f...` (77 rec) | 11,299 / `159be268...` (77 rec) |
| `tools/parity/p16_agent38_goldens/p16_agent38_search_flow.jsonl` | 10,937 / `4e11974a...` (77 rec) | 10,755 / `71312167...` (75 rec) |
| `tools/parity/p16_agent38_host.cpp` | 86,322 / `fd0045a6...` | 87,739 / `3c64b04e...` |
| `tests/parity/test_p16_agent38_parity.py` | 28,237 / `fa0abe0b...` | 28,525 / `aaec294c...` |
| `tests/parity/test_p16_agent38_host.py` | 19,208 / `d18f0d41...` | 19,361 / `336471ee...` |

`p16_agent38_scoring_flow.jsonl` is unchanged (169 records, 19,664 B,
SHA-256 `2db2e45e...`). Regenerated search flow differs only at the
`skip_5_second` event (0-based record index 73): now `{"ok": false, "reason":
"exceeds_required_wins", "coins": 600, "win_count": 5, "touched_41a": 1}`
(was `ok: true`, `coins: 200`, `win_count: 10`, `reason: ""`); the two
following score records (`-400 coin`, `+5 challenge_win_count`) are removed
and the summary becomes `body_records` 73, `challenge_advances` 1, `steps` 17
(was 75 / 2). Curated `test_search_flow_edges` now
asserts ok `[False, True, False]`, reason `["cost_mismatch", "",
"exceeds_required_wins"]`, win_count `[0, 5, 5]`, coins `[1000, 600, 600]`.

### 6. After-fix verification (fresh on this RDP)

- `python -m unittest tests.parity.test_p16_agent38_parity -v`: `Ran 11 tests
  in 1.754s`, `OK`.
- `python -m unittest tests.parity.test_p16_agent38_host -v`: `Ran 7 tests in
  95.891s`, `OK`.
- `python tools\parity\p16_agent38_emit.py --write-corpus --repo .`: RC=0,
  manifest sha `15fc96119375f5d5...`, 3 entries written (fam `159be268...`,
  search `71312167...`, scoring `2db2e45e...`).
- Compiled host search binding run via `p16_agent38_runner.py run --scenario
  p16_agent38_search_flow --host-binary ... --json`: RC=0, `pass: true`,
  `status: passed`, `mismatches: 0`, `golden_records: 75`,
  `actual_records: 75`, `compared_record_pairs: 74`, `extra_records: 0`,
  `missing_records: 0`.
- Full `python -m unittest discover -s tests/parity -p "test_*.py" --verbose`
  (fresh): `Ran 309 tests in 176.819s`, `OK (skipped=4)`, **RC=0**
  (305 ok + 4 skipped: p20_agent21 reference flow host build tree,
  p20_agent31 live harness env var, `test_parity` host smoke binary,
  `test_trace_contract` dg_runtime binary). Log summary:
  `reports/evidence/par06/agent50/p16_after_fix_full_suite_agent50.txt`.
- Work tree `work\par01-cand` restored to pre-fix `a520f1f1` file contents
  after the run; the fix lives in the delivered patch so the owner can apply
  it on the candidate branch.

## Changes

- Added `reports/helpers/par06-agent-50.md` (this report).
- Added `reports/evidence/par06/agent50/orig_gate_disasm_agent50.py` +
  `orig_gate_disasm_agent50.json`: reproducible capstone/pefile disassembly and
  16 byte-level checks of original-exe gates `0x144e13590` / `0x144df0c30`
  (`all_checks_pass: true`, exe SHA-256 verified).
- Added `reports/evidence/par06/agent50/p16_stale_corpus_fix.patch`: verified
  fix for the 4 failing + 1 latent parity test (7 files, details in table).
- Added `reports/evidence/par06/agent50/candidate_identity_agent50.txt`,
  `fresh_checks_agent50.txt`, `p16_before_fix_failures_agent50.txt`,
  `p16_after_fix_full_suite_agent50.txt`.
- No candidate source was committed to `repo/` because `origin/main` has no
  `tools/parity` tree and helper branches must stay main-based; no original
  binaries/media were committed (only derived text/JSON/patch evidence).

## Verification

All commands were run from `C:\dgps4-a50\work\par01-cand` (candidate tree) or
`C:\dgps4-a50` as noted, with `python -X utf8` (Python 3.12.10), MinGW g++
14.2 (`C:\mingw64\bin\g++.exe`) binaries from `work\par06-build\bin`, original
cache freshly fetched into `C:\dgps4-cache\original`. Exact outputs are in
`reports/evidence/par06/agent50/fresh_checks_agent50.txt` and
`p16_before_fix_failures_agent50.txt`; summaries and hashes are in Findings
§2–§6 above. Summary of pass/fail:

- Replay/gameplay checks: boot_flow replay 2/2 pass (trace `daa94841...`),
  record determinism 2/2 identical, pause vector pass (`d8ea74e0...`),
  regression runner 2/2 entries pass (`daa94841...`, `92342fca...`), dossier
  1104 pass / 0 fail / 3 skip, input/replay 359 checks pass, parity gate +
  host-smoke PASS 9/9 entries and host smoke `dd7b82db...`, p95 crossreview
  14/2/0 byte-identical to committed.
- p89 original-vs-port: ORIGINAL_PARITY_GAP (0/6 exact/runtime/semantic).
- p16 parity corpus: before fix 309 tests / 4 failures / 4 skipped;
  after patch 309 tests / 0 failures / 4 skipped (`Ran 309 tests in 176.819s`,
  `OK (skipped=4)`, RC=0).
- Patch apply check from pristine `a520f1f1`: `git apply --check` RC=0;
  apply with `core.autocrlf=false` reproduces all 7 after-fix SHA-256 values.

## Handoff / Next steps

1. **Owner (agent-2/p95, p93):** apply
   `reports/evidence/par06/agent50/p16_stale_corpus_fix.patch` on the
   integrated p95 candidate with `git -c core.autocrlf=false apply` (or apply
   the `emit.py` + `host.cpp` edits and run `python
   tools\parity\p16_agent38_emit.py --write-corpus --repo .` yourself), then
   run `python -m unittest discover -s tests/parity -p "test_*.py"` and
   confirm 309 tests / 0 failures / 4 skipped. Refresh the p95 evidence/ctest
   summary if any pinned report quotes the old p16 corpus hashes.
2. **Gate/CI hardening:** register `tests/parity/test_p16_agent38_parity.py`
   and `tests/parity/test_p16_agent38_host.py` (or add
   `tools/parity/p16_agent38_manifest.json` to the final gate) so a stale
   synthetic corpus cannot pass `run_parity.py gate` and CTest 198/198
   unnoticed. Consider adding `test_search_flow_edges` to derive expectations
   from the oracle instead of only reading the committed golden.
3. **Still open, not fixed by this row:** p89 `ORIGINAL_PARITY_GAP` (port lacks
   bar_round/cutscene/load/menu/pause/result/search/settings screens and still
   0/6 exact/runtime/semantic vs original captures); two p95 crossreview WARNs
   (`code.level_advance_and_rule_change_cost_wiring`,
   `code.reroll_cost_rule_multiplier_layer`); all console gates remain PENDING
   (no physical PS4 evidence).
4. Evidence paths:
   `reports/evidence/par06/agent50/` on branch `agent-50/help-par06`; scratch
   artefacts on this RDP under `work\par06-evidence\` and `work\par06-build\bin\`.
