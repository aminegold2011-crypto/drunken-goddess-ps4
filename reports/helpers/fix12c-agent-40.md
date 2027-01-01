# fix12c — helper report (agent-40): independent original-exe F6/LP/XP witness ledger and host-execution capstone

## Summary

Agent-40 helper round on `fix12c` (owner a22, final head
`agent-22/fix12c` @ `04cb1fcfb038bd3a04a8756617349542908fcdfe`,
`reports/tasks/fix12c.md`). Earlier agent-40 F6 writer-probe evidence was
already integrated into the owner branch as commit `808420a3` (from
`4a3b7e1d`, branch `agent-40/help-fix12`). This round adds a **new,
independent capstone** on `agent-40/help-fix12c` and changes no production
code, owner tooling or owner evidence.

What this slice delivers (all additive):

1. `tools/parity/fix12c_agent40_host_witness.cpp` — standalone C++20 host
   harness that executes the final-head implementation
   (`rec_scoring`, `scoring_ui`, `ProgressSnapshot`,
   `MemoryProgressService`, `SessionPolicies`) and emits deterministic JSON.
   No expected F6/LP/XP value is hardcoded in the harness.
2. `tools/parity/fix12c_agent40_independent_witness_ledger.py` — an
   independent ledger generator that (a) pins and disassembles the original
   Shipping exe with pefile + Capstone (F6 thunk/impl/ChallengeCheck/
   ShippingDemoFlag + UTF-16LE strings, LP ctor/ApplyLevelRow/reset/new-game
   anchors), (b) loads `DT_PlayerLevelStatus.json` and the Rule CDO defaults,
   (c) re-derives F6, reset/new-game level/LP recompute and `add_battle_xp`
   semantics in Python from the original-exe/table decode, (d) compares the
   whole host witness JSON against that model, and (e) emits JSON + TXT
   ledgers. It also supports `--offline-verify` and arbitrary `--json-out` /
   `--txt-out` paths.
3. Committed evidence on the branch under
   `reports/evidence/fix12/agent-40/` (`host_witness.json`,
   `fix12c_witness_ledger.json`, `fix12c_witness_ledger.txt`).
4. `tests/parity/test_fix12c_agent40_independent_witness_ledger.py` —
   15 offline/tamper/exe-disasm unit tests.

Live re-runs on owner head `04cb1fcf` in this round all pass: fresh
Ninja/Release build (667/667 targets), `ctest` 201/201, session tests 51/51,
a22 F6 reader probe, a40 writer probe `--check`, `p07_validate.py`,
p20 audit/trace/golden, reference-flow determinism, and the new witness
ledger 111/111 checks (83/83 disasm anchors). Residuals remain truthfully
**BLOCKED** (see below); no PS4 console run was performed.

## Findings

### Original Shipping exe (independent decode, pinned)

Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`; tools Capstone 5.0.7, pefile 2024.8.26.

- **F6 `GetRetryOpenLevelOptions`**: thunk `0x144d208e0` calls impl
  `0x144e65a70` at `0x144d20905`. Impl calls GI getter `0x143d87310`,
  subsystem getter `0x144da8e20`, and `ChallengeCheck` `0x144e0c370`.
  Precedence observed in bytes:
  1. `!GI || !subsystem` -> `"From=NewGame?"` (UTF-16LE at `0x14793e988`).
  2. `ChallengeCheck` true -> empty string (FString length/ptr zeroed at
     `0x144e65ab6`/`0x144e65ab9`).
  3. `cmp byte [rbx+0x1b7], r14b` (`0x144e65ac2`) non-zero ->
     `"From=Continue?"` (UTF-16LE `0x14793e968`, `lea` at `0x144e65af3`).
  4. `byte [+0x1d4] != 0 || byte [+0x1b5] != 0` (`0x144e65ad9`/`0x144e65ae2`)
     -> empty string.
  5. else -> `"From=NewGame?"` (`lea` at `0x144e65b2c`).
- **`ChallengeCheck` `0x144e0c370`** calls `ShippingDemoFlag` `0x144480680`
  (bytes `32 c0 c3` = `xor al, al; ret`, always false in Shipping) and
  returns true iff demo is false and `cmp byte [rbx+0x3f0], 1`
  (`0x144e0c382`) matches. Byte equality matters: `0x100` does not
  challenge, `0x101` does; continue/block bytes test raw low-byte non-zero.
- **LP ctor** `0x144d11460`: `rdi` zeroed at `0x144d11472`;
  `mov qword [rbx+0x244], rdi` (`0x144d11683`) sets LP=MaxLP=0;
  `mov qword [rbx+0x24c], 1` (`0x144d1168a`) sets level=1, XP=0;
  `mov byte [rbx+0x254], dil` (`0x144d11695`) sets difficulty=0.
- **`ApplyLevelRow` `0x144e05e50`**: reads `row.LP` at `[rdi+0x1c]`
  (`0x144e05efc`/`0x144e05f0a`) and writes MaxLP `[rbx+0x248]`
  (`0x144e05f04`) and LP `[rbx+0x244]` (`0x144e05f0d`) unmodified.
- **Reset / new-game recompute**: `ResetProgressForNewGame` `0x144d273e0`
  delegates to `ResetOrTransitionCore` `0x144e106f0` at `0x144d273fe`.
  In the reset path (`0x144e10cb7`..`0x144e111ff`) the core saves
  level/XP/difficulty, calls `0x144e11540`, restores difficulty, clamps
  negative XP with `cmovs` (`0x144e1114e`), gets max level (`0x144e0b670`),
  forces effective Hard when `rule->+0x120 > 1` and
  `current_game_level ([rdi+0x19c]) == game_level_count`
  (`0x144e1118d`..`0x144e111a0`), calls `GetEffectiveTotalXP`
  (`0x144e0ad70`), `CalcLevelForXP` (`0x144e07fb0`), clamps to
  `[1, max_level]`, stores level (`0x144e111e9`), gets the level row
  (`0x144e0b130`) and makes exactly one `ApplyLevelRow` call
  (`0x144e111ff`). No direct writes to LP/MaxLP (`+0x244`/`+0x248`) occur
  in the reset path; LP is therefore always the DT row value.
  `StartNewGameWithDifficulty` `0x144e13350` clears `+0x1b0`/`+0x1d4`,
  writes the difficulty arg (or 0 when Shipping demo flag is true) into
  `+0x254` (`0x144e133b8`), calls `0x144e106f0` at `0x144e133c1`, and
  restores the old difficulty on failure (`0x144e133cf`).
- **DT `DT_PlayerLevelStatus.json`** sha256
  `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf`,
  20 rows. Cumulative Normal thresholds: L2=30, L3=63, L5=141, L6=186,
  L9=349, L10=413, L20=1372; Hard incremental rows: L2=33, L3=71, L4=115,
  L5=165, L6=222. LP bands: L1-2=0, L3-5=1, L6-9=2, L10-20=3.
- **Rule CDO defaults** (`src/gameplay/scoring_recovered_data.inc`, sha256
  `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`):
  `0x120` GameLevelCount=5, `0x84` XPMultiplier=1.0, `0x180`
  MaxPlayerLevelOverride=0 (host falls back to row count 20).

### Host witness vs independent Python model (owner head `04cb1fcf`)

- F6 base 64-row table (has_gi x 32 flag combinations):
  rec==ui==policy==expected, counts **49/4/11**
  (`From=NewGame?` 49, `From=Continue?` 4, empty 11), 0 disagreements.
  The `has_gi=1` half is 17/4/11, matching the a22 reader probe's 32-row
  table; the `has_gi=0` half adds 32 NewGame rows. Forced-choice policy
  differs only where `challenge_choice_only` is set, and still yields
  `"From=NewGame?"` when GI/subsystem is absent or demo flag is set.
- F6 raw-byte edge rows: 95 rows (10 raw values x 7 contexts + 25 block
  pairs), counts **40/16/39**, 0 rec/ui/policy disagreements after
  low-byte normalization; 40 `ChallengeCheck` rows (10 values x
  subsystem x demo) match the model; 17 precedence witnesses all match
  (including `0x101` challenges, `0x100` ignored for bytes, demo bypass,
  continue-before-block, challenge-over-continue).
- LP ctor defaults: snapshot and service are all zero except
  `player_level=1`, `current_game_level=1`, `difficulty=0`; LP=MaxLP=0.
  All 20 level rows mirror the DT exactly.
- 18 reset/new-game cases match: fresh reset/new-game L1 LP0; Normal XP29
  -> L1 LP0; XP30 -> L2 LP0; XP63 -> L3 LP1; Hard XP63 -> L2 LP0; Hard
  XP71 -> L3 LP1; XP141 -> L5 LP1; XP186 -> L6 LP2; XP349 -> L9 LP2;
  XP413 -> L10 LP3; XP1372 -> L20 LP3; XP-25 clamps to 0 -> L1 LP0;
  `current_game_level=5` Normal XP63 forces Hard -> L2 LP0; cgl=5 Hard
  XP71 -> L3 LP1; new-game Normal XP63 -> L3 LP1; new-game Hard XP63 ->
  L2 LP0; huge XP -> L20 LP3; reset/new-game counters and save_count=0
  as modeled.
- 16 `add_battle_xp` cases match: amount 0 clears `run_alcohol_consumed`
  and returns no effective XP; negative clamps to 0; 30 -> L2 LP0;
  63 -> L3 LP1; Hard 63 -> L2 LP0; Hard 71 -> L3 LP1; cgl=5 Normal 63 ->
  L2 LP0; cgl=5 Hard 141+81=222 -> L6 LP2; LP carry clamp (old LP3/max1
  -> L6 LP2) and gain (old LP0/max1 -> L6 LP1); 349+64=413 -> L10 LP3;
  max level 5000+100 does not lower or level up; stored L10 XP5 not
  lowered; positive amount clears run alcohol; INT_MAX clamp
  (`2147483647`) -> L20 LP3.
- Policy defaults: project policy present, default `SessionContext` ->
  `"From=NewGame?"`, forced default ctx -> `""`.

### Final-head verification reruns (this host, live)

- Worktree `C:\dgps4-a40\work\fix12c-a40\wt-final` detached at
  `04cb1fcf`; build `...\build-final` (CMake + Ninja Release, MinGW g++
  14.2.0): **667/667** build targets, exit 0.
- `ctest`: **201/201 passed**, 0 failed, 22.92 s
  (`...\evidence\final\ctest_final_04cb1fcf.txt`, 31,576 B, sha256
  `1b0e8573289631031325220a0ec1efab13fba72b7bb875687cd6462ffc5a1f76`).
- `dg_gameplay_session_tests.exe`: **51/51** tests, witness test prints
  `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4
  empty=11`; output 5,556 B sha256
  `2cad39ab039ca7230266e52c39f7861103efcff49dff016f83a68c6df862b4f0`
  (matches owner a22c ledger's recorded `cpp_verification.ctest_output`).
- a22 reader probe `fix12_agent22_retry_open_level_options.py` re-run:
  **PASS**, 65/65 bytes, 10/10 calls, 2/2 lea, 32-row truth counts
  `{From=NewGame?:17, From=Continue?:4, "":11}`, 10/10 u16 vectors;
  JSON 27,770 B sha256
  `6daf2cf84302d38700ca5f20aa46c61760dbf5c2186ecc2319334de4b4642533`.
- a40 writer probe `fix12_agent40_retry_writers_probe.py --check
  reports\evidence\fix12\agent-40\retry_writers_probe.json`: **PASS**
  7/7 entries, 115/115 anchors, 19/19 calls, 9/9 pdata, 10/10 xrefs,
  writer_scan 10/10, 35 writer sites, 15 decoys, 16 outcome rows,
  canonical sha256
  `bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`;
  probe unittest 10 tests OK; re-run JSON 79,921 B sha256
  `0f55aab7ef85077eee2a2ad38cefa45990c81353c64adf698bd6a64aa98f34ff`.
- `python tools\gameplay\p07_validate.py`: hashes 5/5, vectors 414/414
  (units=30), dossier 30/30 (resolved=18 partial=12 blocked=0), constants
  111/111, **OVERALL PASS**.
- p20: audit `p20_agent47_scoring_flow_audit.py --trace
  analysis\parity\p20_full_playthrough.trace.jsonl` ->
  `trace bytes=106311 sha256=f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12 records=769`,
  checks **79/79 PASS**; `p20_trace_tool.py validate` PASS;
  `p20_trace_tool.py check-golden --golden
  analysis\parity\p20_trace_golden.json` PASS.
- `run_reference_flow.py` against `build-final`: 2 runs,
  `deterministic=true`, 817 records, 146,282 B, sha256
  `f0c5b60007553506c10d9625bdb341284e18518f20c3feade9fabca0cb0fdcb5`,
  63/63 oracle checks, all passed.
- p20 unittests (`test_p20_agent21_reference_flow` +
  `test_p20_agent47_scoring_flow_audit`, `DG_P20_21_BUILD_DIR` pointing at
  `build-final`): 25 tests OK.

### Peer/owner evidence nuances (recorded, not hidden)

- Owner witness ledger `reports/evidence/fix12/agent22c/f6_witness_ledger.json`
  (sha256 `a5995d5967648f5d92598661ee449d5d7f2f76916396270db0bb2e948ad1f801`)
  and TXT (sha256
  `55b346c2c05129bf88617b25836e3c26955b2817393c9e6468a35b70513601c8`)
  pass on re-run. The JSON's `cpp_verification.ctest_output` records
  5,556 B sha256 `2cad39ab...b4f0` (the CRLF output from running the test
  binary, which we reproduced exactly), while the committed
  `reports/evidence/fix12/agent22c/f6_witness_ctest.txt` in the checkout is
  5,451 B LF sha256 `e02c0693...0faf`. That is a line-ending pin nuance only;
  the test line and 51/51 summary are identical. Helper a10
  (`agent-10/help-fix12c` @ `130a8c72`) updated the digest/pin and path
  handling; helper a38 (`agent-38/help-fix12c` @ `0ab15d04`) further
  hardened the a22c ledger CLI for default ctest output, `ctest -V` prefix
  and outside-repo paths.
- `fix12_agent22c_retry_witness_ledger.py` writes its outputs before
  crashing at its final print when `--out` is outside the repo
  (`Path.relative_to(REPO_ROOT)` at line 649). We did not modify owner
  tooling on this helper branch; it is fixed on the a10/a38 branches above.
- Peer helper a1 (`agent-1/help-fix12c` @ `77137034`,
  `reports/helpers/fix12c-agent-1.md`) added independent LP/reset anchor
  probe `tools/parity/fix12_agent1_lp_reset_probe.py` (live PASS 95/95
  anchors, 17/17 calls, 23/23 vectors) and noted the ledger CRLF/LF pin;
  a48 (`reports/helpers/fix12c-agent-48.md`) delivered LP reset grid/
  override/INT_MAX probes. Our slice is distinct: an independently written
  Python model + separately compiled C++ host witness harness + 111-check
  ledger with 83 own disasm anchors.

## Changes

All changes are additive on branch `agent-40/help-fix12c` (based on
`origin/main` @ `3db52d39`; no production C++/CMake/owner files touched):

- `tools/parity/fix12c_agent40_host_witness.cpp` (510 lines): deterministic
  host witness harness (F6 base/raw/challenge/precedence/policy scenarios,
  ctor defaults, DT level rows, 18 reset/new-game cases, 16
  `add_battle_xp` cases); accepts `--json-out <path>` or stdout; LF output.
  Built with MinGW g++ 14.2.0:
  `c++ -std=c++20 -O2 -DDG_EVENT_RUNTIME_HAVE_BAR_RULES=1 -DDG_EVENT_RUNTIME_HAVE_FAM_RUNTIME=1 -DDG_PLATFORM_LINUX=0 -DDG_PLATFORM_PS4=0 -DDG_PLATFORM_WINDOWS=1 -DDG_UI_HAVE_D04_RENDERER=1 -DDG_UI_HAVE_REAL_ASSETS=1 -I <wt-final>/src tools/parity/fix12c_agent40_host_witness.cpp @host_libs.rsp -o host_witness.exe`
  (host_libs.rsp = 20 static libs from `build-final/lib`, the same set the
  session test binary links).
- `tools/parity/fix12c_agent40_independent_witness_ledger.py`: independent
  ledger generator with exe disasm pins, DT/Rule-CDO loaders, Python model
  and witness verifier, `--offline-verify`, and safe arbitrary-path
  `--json-out`/`--txt-out`. Original-exe decode records **83/83**
  passing anchors (`anchor_checks`); the check groups are `f6_disasm`
  33/33 (instruction/byte anchors + ShippingDemoFlag bytes + 2 UTF-16LE
  string lookups) and `lp_disasm` 52/52 (50 instruction anchors + the
  computed single-`ApplyLevelRow`-call and no-direct-LP/MaxLP-write
  checks), plus `exe_pins` 3/3 (size, sha256, image base).
- `reports/evidence/fix12/agent-40/host_witness.json` (26,917 B, sha256
  `1df25627404b6b8f61ac22741288432427e4e0e6c5bce62cf10d3735922a63c4`,
  LF, deterministic across two runs).
- `reports/evidence/fix12/agent-40/fix12c_witness_ledger.json` (26,073 B,
  sha256 `3ec627677f357475c2c7264d54090f4b30ec12450b85cf91be6fbaa675e5d716`,
  LF) and `fix12c_witness_ledger.txt` (1,820 B, sha256
  `b4f818eb22c792a492a022d072a527d1f227ccc24786a0c1c15c582b5f639e64`,
  LF).
- `tests/parity/test_fix12c_agent40_independent_witness_ledger.py`:
  15 unit tests (F6 precedence/masking/counts, LP reset/new-game model,
  `add_battle_xp` model, DT match, LF checks, offline-verify tamper
  rejection, committed witness vs model, ledger contract, live original-exe
  disasm when cache present).
- `reports/helpers/fix12c-agent-40.md`: this report.

Ledger check groups: `host_witness_input` 1/1, `datatable` 4/4,
`exe_pins` 3/3, `f6_disasm` 33/33, `lp_disasm` 52/52, `f6_witness` 12/12,
`lp_witness` 6/6 => **111/111 PASS**, verdict `PASS`, `problems=[]`.

## Verification

Commands run from `C:\dgps4-a40\repo` (full paths in evidence copies):

```text
python tools\parity\fix12c_agent40_independent_witness_ledger.py \
  --host-witness-json reports\evidence\fix12\agent-40\host_witness.json \
  --source-root C:\dgps4-a40\work\fix12c-a40\wt-final \
  --json-out reports\evidence\fix12\agent-40\fix12c_witness_ledger.json \
  --txt-out reports\evidence\fix12\agent-40\fix12c_witness_ledger.txt
=> F6 disasm anchors: 83/83; F6 base 64/64 counts 49/4/11; raw 95/95
   counts 40/16/39; challenge 40/40; precedence 17/17; DT rows 20/20;
   reset 18/18; add_battle_xp 16/16; checks 111/111 PASS

python tools\parity\fix12c_agent40_independent_witness_ledger.py \
  --offline-verify reports\evidence\fix12\agent-40\fix12c_witness_ledger.json
=> offline-verify ...: PASS (exit 0)

python -m unittest tests.parity.test_fix12c_agent40_independent_witness_ledger -v
=> Ran 15 tests ... OK (exit 0)

host_witness.exe --json-out <temp>
=> 26,917 B, sha256 1df25627...a63c4 (identical to committed file, LF)
```

Final-head reruns (owner `04cb1fcf`, worktree
`C:\dgps4-a40\work\fix12c-a40\wt-final`, build
`...\build-final`) reproduced the results listed in Findings; evidence
files were saved under `C:\dgps4-a40\work\fix12c-a40\evidence\final\`
(not committed: `ctest_final_04cb1fcf.txt`,
`session_final.txt`, `f6_a22_probe_rerun.json\`, `writers_final_rerun.*`,
`p07_validate_final.txt`, `p20_audit_final.txt`,
`p20_trace_validate_final.txt`, `p20_golden_final.txt`,
`p20_unittest_final.txt`, `ref_flow.trace.jsonl`,
`ref_flow_evidence.json`, `ledger_rerun.*`, `ledger_unittest_final.txt`).
No original game binaries/media are committed.

## Residuals (BLOCKED — not invented, not claimed resolved)

- `B_RETRY_OPTION_BYTES`: host `SessionContext` retry flags are mirrors;
  live writer timing of subsystem `+0x3f0/+0x1b7/+0x1d4/+0x1b5` after
  reset/save transitions has no captured original runtime trace.
- `B_RUNTIME_CAPTURE`: no live original Shipping runtime capture or PS4
  console trace; F6/LP/XP evidence is static exe disassembly + host
  witness.
- `B_SHOW_GROWTH_LEFT`: `ShowGrowthScreenLeftOnly` body / unrecovered
  save-state names (`+0x1b0/+0x1b4/+0x1b6/+0x1c8`) remain outside fix12c
  scope and unresolved.
- `PS4_CONSOLE`: no PS4 hardware or emulator console run was performed for
  this helper deliverable; console validation remains PENDING.

## Handoff / Next steps

- Owner a22 (or integrator): cherry-pick/merge `agent-40/help-fix12c`
  (additive files only; no conflict expected with owner `04cb1fcf` or
  `reports/evidence/fix12/agent-40/` existing writer-probe evidence).
  Re-run the ledger after merge with `--source-root <fix12c worktree>` so
  Rule CDO remains read from `src/gameplay/scoring_recovered_data.inc`.
- Keep the four BLOCKED residuals in `reports/tasks/fix12c.md` and future
  final reports; only a real PS4/original runtime capture can close
  `B_RUNTIME_CAPTURE`/`B_RETRY_OPTION_BYTES`.
- Peers: a10/a38 ledger CLI fixes and a1/a48 LP/reset probes are already
  delivered on their helper branches; no further helper action needed on
  this slice unless the owner head advances past `04cb1fcf`.
