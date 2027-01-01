# fix12 — helper agent-28: final independent verification of owner tree `e4803e4d` (source `168120a5`)

## Summary

Independent final-round verification of the owner fix12 tree
`origin/agent-20/fix12` @ `e4803e4d575538a8bf11ecc4c0193ae2850bd9c5`
(source content `168120a5f6b9ec46497091e4d248b481722fbfdc`) on a fresh RDP
with the original shipping game cache restored
(`C:\dgps4-cache\original`, exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B) and a from-scratch Release Ninja build in
`C:\dgps4-a28\work\build_a28_final` (CMake 3.31.6, Ninja 1.13.2, g++ 14.2.0).

All host verification claims in the owner final report `reports/tasks/fix12.md`
were reproduced independently with real commands and match: build rc=0
(675 targets), ctest 206/206, session 71/71, pins 54 checked / 0 stale,
r15 `598/153/84d8b725fc947348` (seed 12345 `e8295db5d337a882`), p20
`770/768/106429/a079ce1b...` fresh x2 byte-identical + validate/determinism/
golden/agent31/agent47/agent9/agent35 PASS, reference flow
`818/e11f4bbe.../63 checks` deterministic, par03 boundary 171/171 + 7/7,
par03 independent exe audit 216/216 on the restored original exe, p07
OVERALL PASS (476/476 vectors, 111/111 constants), lifecycle probe 61/61,
growth-widget tests 4/4 + a37 audit 59/59, a16 overkill-busted audit 40/40,
a49 retry-gating audit 72/72, a28 abort audit 45/45 (refreshed 6-arg
`on_done` at `main_game_session.cpp:3187`), a57 exe/branch/event-id audits
PASS, a6 93/93, a9 26/26, a52 42/42, a53 36/36, a19 7 checks 0 mismatches,
script spec 81/81+7/7, condition probe 11/11+7/7, duplicate-DG guard 144
files / 466 tests / 0 duplicates, parity unittests 410 OK (skipped=3 in this
run).

**One confirmed defect remains OPEN on the final tree and is not mentioned in
the owner report or done note: `FIX12-A8-R3-01`** — `tools/assets/compile_story.py
--check` fails on a clean LF checkout because the tracked schema
(`analysis/gameplay/event_command_schema.json`, LF, sha256 `d53eb1ef...`)
hashes differently from the CRLF schema (`553d6405...`) that produced the
committed `story_bundle.json` / `story_index.json` and that
`src/story/src/bundle.cpp:38` pins at runtime. It is a tooling/reproducibility
defect, not a runtime bundle mismatch (the committed bundle carries
`553d6405...`, matching the C++ guard), and no test invokes `compile_story`.
It is therefore not a blocker for the host runtime parity claims, but the
documented `--check` gate cannot pass on a clean checkout and should be
followed up.

The earlier round-1 contribution of agent-28 on this branch (abort/fail
handlers for `BustBoth`/`BustBartender` that avoid executing decoded commands,
coin awards, UI hide, `Turn.End`, restart or transitions on abort/fault,
commit `8d488152`) is integrated in the final tree: both states show distinct
`on_script_aborted` handlers, and the a28 abort audit passes 45/45 live against
the refreshed committed evidence. No source change is needed from agent-28 in
this round; this branch carries the verification report and evidence only.

Owner had already recorded `done/fix12` (`069b645b`, 12:23:52Z) on `e4803e4d`
before this round finished; this report is the independent helper
verification for the record.

## Findings

### Tree identity and build

- `git -C repo diff --stat 168120a5 e4803e4d -- src tests tools analysis`
  shows no source/test/tool change after `168120a5` (only three
  `analysis/parity/p20_*.json` evidence files); the final commit rewrites the
  owner report.
- Fresh configure (`cmake -G Ninja -S work\wt_a28_final -B
  work\build_a28_final -DCMAKE_BUILD_TYPE=Release`) exited 0; fresh `ninja -j 8`
  exited 0 with 675 targets.
- Worktree was detached at `e4803e4d`; evidence tooling wrote nothing into the
  repo that was committed.

### Independent original-exe disassembly (own PE parser + capstone 5.0.7)

To avoid relying on owner tools, `exe_check.py` / `exe_seq.py` parse the PE
headers directly and disassemble sequentially from known function entries
(evidence: `reports/evidence/fix12/agent-28/final/exe_anchors.txt`):

- `IsFamOverkill 0x144df26b0`: `0x144df273c cmp byte ptr [rdx + 0x120], 0`
  followed by `je 0x144df2749` / `mov dl,1` / `jmp 0x144df274b` / `xor dl,dl`,
  then `0x144df2763 test dl,dl` / `0x144df2765 jne 0x144df2779` (returns false
  when player status byte `+0x120` is non-zero; the overkill predicate also
  requires Fam present, excess >= margin). `CalcVictoryCoinReward 0x144ded2b0`
  calls `0x144df26b0` at `0x144ded350`, so the player-busted gate controls the
  victory-coin overkill bonus. This matches the owner's recovered F2 gate and
  the `a16` audit (40/40).
- `ResetProgressForNewGame 0x144e106f0`: Challenge tail path
  `0x144e10711 cmp byte ptr [rdi+0x3f0],1` / `jmp 0x144e0e970`; early-return
  guards `0x144e1072c cmp [rdi+0x418],sil` / `jne 0x144e1152d` and
  `0x144e10739 cmp [rdi+0x419],sil` / `jne 0x144e1152d` (target `0x144e1152d`
  is `xor al,al; ... ret`), `[rdi+0x1b0]` early path returning at
  `0x144e1077f`, and `0x144e10852 cmp byte ptr [rdi+0x1b4],sil` / `je
  0x144e10ca9` before the rebuild; `0x144e10843 ret`. This matches the owner's
  a49 retry-branch gating (audit 72/72).
- Challenge tail `0x144e0e970`: `0x144e0e99f cmp byte ptr [rbx+0x419],al`
  guard and `0x144e0ea8a mov byte ptr [rax+0x1b8],cl` (marks `fam_won=1`),
  `0x144e0eb33 ret`; `DeleteOldSave 0x144e11540` prologue present.

### Verification matrix (all fresh on this RDP)

| gate | observed result |
| --- | --- |
| fresh Release build | rc 0, 675 targets |
| ctest | 100% tests passed, 0 failed out of 206 (25.15 s) |
| `dg_gameplay_session_tests` | 71/71, 0 failed |
| pin consistency audit | PASS; 54 checked / 0 stale; r15 `598/153/84d8b725fc947348` + seed12345 `e8295db5d337a882`; p20 `770/768/106429/a079ce1b...`, final_tick 2795, deterministic |
| fresh `dg_playthrough` x2 | both `ok=1 records=770 body=768 final_tick=2795 final_screen=load sha256=a079ce1b...`; files byte-identical (106,429 B) |
| p20 trace validate / determinism / check-golden | PASS / PASS identical_true / PASS |
| p20 agent31 / agent47 / agent9 / agent35 | PASS / 79/79 PASS / checks=10 PASS / verdict PASS |
| reference flow (p20 agent21) | 818 records, 146,463 B, `e11f4bbe...`, 2 deterministic runs, 63/63 checks |
| par03 boundary audit | 171/171, defect probes 7/7, open=0, BOUNDARY_PASS |
| par03 independent exe audit | 216/216 PASS (original exe sha256 `9c657b78...`) |
| p07 validate | data 5/5, vectors 476/476, dossier 30/30, constants 111/111, OVERALL PASS |
| lifecycle probe (a23 v2) | 61/61, 0 failed |
| growth widget tests / a37 audit | 4/4 / 59/59 |
| a16 overkill-busted audit | 40/40 |
| a28 abort audit (live) | 45/45; matches refreshed committed JSON (GameOver line 3187, args=6, `on_done` x3) |
| a49 retry-branch progress audit | 72/72 PASS |
| a57 overkill exe / event id / overkill branch | exit 0 / 7/7 / 17/17 |
| a6 coin-flow / a9 save-load / a52 / a53 | 93/93 / 26/26 / 42/42 / 36/36 |
| a19 result-command / script spec / condition probe | 7 checks 0 mismatches / 81+7 / 11+7 |
| parity unittest discovery (`tests/parity`) | Ran 410 tests in 162.173 s, OK (skipped=3) |
| duplicate-DG guard | 144 files, 466 tests, 466 distinct, 0 duplicates, PASS |
| a54 parity tests | 9 tests OK |
| bridge/test binaries | agent20_r23 3/3, agent12 6/6, agent51 PASS, agent9 PASS, runtime_app 26/26, event_runtime exit 0 |

Per-command outputs are recorded in
`reports/evidence/fix12/agent-28/final/verification_matrix.txt`.

### CONFIRMED OPEN DEFECT — `FIX12-A8-R3-01` (`compile_story.py --check` EOL mismatch)

Reproduced directly on the final tree:

- `python tools\assets\compile_story.py --check --json` from the clean
  worktree exits 1 with `ok=false`, `bundle_sha256=1292aaaa...`,
  `index_sha256=b90cff5c...`, and mismatches for `story_bundle.json`
  (expected 1292aaaa, got 07185bc0) and `story_index.json` (expected
  b90cff5c, got b587603b).
- `analysis/gameplay/event_command_schema.json` as tracked is LF only
  (`crlf=0`, 689,679 B, sha256 `d53eb1efd5288e851e36fd23f90c570bae8dbea51630879dee8689a80b257ed2`).
- Converting that schema to CRLF gives sha256
  `553d6405eecd18e046774656d1680e8a3a84c010d318a034d9f13e8ebfdab7ad`, which is
  exactly `src/story/src/bundle.cpp:38` `kCommandSchemaSha256`.
- `python tools\assets\compile_story.py --check --schema <CRLF copy> --json`
  exits 0, `ok=true`, and reproduces the committed bundle/index hashes
  `07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70` /
  `b587603b503f92cd66dabf75470ac3494784f61a11828e56a2deffaf665be7f8`.
- The committed `analysis/gameplay/story_bundle.json` records
  `source.command_schema_sha256 = 553d6405...` and
  `source.source_schema_sha256 = 553d6405...`; it contains no `d53eb1ef`.
- `git grep -n compile_story -- tests tools/qa` finds no test invoking
  `compile_story.py`.
- Root cause: the tracked schema bytes were normalized to LF by the repo's
  `.gitattributes` policy, while the generated story artifacts and the C++
  runtime pin were produced from a CRLF copy of the same schema. The owner
  report and done note do not mention this defect (agent-8 reported it earlier
  against `af2ddd78`; it is still present on `e4803e4d`).
- Suggested fix (owner/integrator follow-up, not applied here): make the schema
  hash canonical/EOL-insensitive (e.g. normalize CRLF in `compile_story.py`
  before hashing to match the generated artifacts, or regenerate bundle +
  `bundle.cpp` pin + index from LF bytes in one coordinated refresh and update
  all schema pins), then re-run `compile_story.py --check` in CI. Alternately
  mark the schema `-text` with CRLF bytes, but note several existing artifacts
  (`cbs_control_recovered.json`, `eventscript_vm_inputs.json`,
  `eventscript_vm_recovered.json`, docs) pin the LF hash `d53eb1ef...`, so a
  coordinated normalization is safer.

### Residuals / not claimed

- Ending_02 `CS_EVENT_100_00` optional follow-up remains OPEN per owner report.
- `B_RUNTIME_CAPTURE` (live original runtime capture), `B_BP_BYTECODE`,
  `B_RETRY_OPTION_BYTES`, and PS4 console hardware gates (0/12) remain
  truthfully BLOCKED; this helper round did not run PS4 hardware or live
  original capture and claims none.
- No placeholders or fake passes observed in the gates reproduced here.

## Changes

- Rewrote `reports/helpers/fix12-agent-28.md` (this report) for the final tree
  verification; preserved the prior round-1 description in the summary above.
- Added `reports/evidence/fix12/agent-28/final/`:
  - `verification_matrix.txt` — commands and observed outputs for every gate.
  - `exe_anchors.txt`, `exe_check.py`, `exe_seq.py` — independent PE +
    capstone disassembly anchors for `IsFamOverkill`, `CalcVictoryCoinReward`,
    `ResetProgressForNewGame`, Challenge tail and `DeleteOldSave`.
  - `compile_story_check_lf_default.txt`,
    `compile_story_check_crlf_schema.txt` — raw outputs for FIX12-A8-R3-01.
- No `src/`, `tests/`, `tools/` or pin changes were made on this branch.

## Verification

All commands were run from `C:\dgps4-a28\work\wt_a28_final` (detached `e4803e4d`)
against `C:\dgps4-a28\work\build_a28_final`; logs are summarized in
`reports/evidence/fix12/agent-28/final/verification_matrix.txt`. Highlights:

- `ctest --test-dir work\build_a28_final --output-on-failure -j 4` →
  `100% tests passed, 0 tests failed out of 206`.
- `dg_gameplay_session_tests.exe` → `Summary: 71/71 tests passed, 0 failed checks`.
- `fix12_pin_consistency_audit.py --repo-root work\wt_a28_final --build-dir
  work\build_a28_final` → `verdict=PASS`, `pins: 54 checked, 0 stale/missing`,
  p20 `sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`.
- fresh `dg_playthrough.exe` run twice → both
  `records=770 ... sha256=a079ce1b...`; `p20_trace_tool.py validate`,
  `determinism`, `check-golden` all PASS.
- `par03_boundary_audit.py --harness .../dg_p16_agent5_scoring_conformance.exe`
  → `boundary=171/171 pass ... defect_probes_fixed=7/7 ... BOUNDARY_PASS`.
- `par03_independent_exe_audit.py --exe <original> --candidate-root .
  --data-dir analysis\gameplay\extracted\data` → `checks=216 passed=216
  failed=0 verdict=PASS`.
- `fix12_agent49_retry_branch_progress_audit.py --repo-root .` → `72/72 checks
  passed`, `VERDICT: PASS`.
- `fix12a_agent28_abort_callback_audit.py` → `45/45 checks passed`; committed
  `reports/evidence/fix12a/agent-25/a28_abort_audit.json` has 45/45 with
  GameOver `line=3187 n_args=6`.
- `fix12a_agent16_overkill_busted_audit.py` → `40/40 checks passed`;
  `fix12_agent37_growth_widget_audit.py` → `59/59`; lifecycle probe `61/61`.
- `python tools\assets\compile_story.py --check --json` → exit 1 (defect
  above); with CRLF schema → exit 0.
- `python -m unittest discover -s tests/parity -p "test_*.py"` → `Ran 410
  tests in 162.173s, OK (skipped=3)`.

## Handoff / Next steps

- Host runtime parity claims for `e4803e4d` / `168120a5` are independently
  verified; no source regression found. `done/fix12` is already recorded by
  the owner on this tree.
- Open follow-up for owner/integrator: fix `FIX12-A8-R3-01`
  (`compile_story.py --check` on clean LF checkout) with a coordinated schema
  hash normalization/refresh as described above, add it to a CI/test gate, and
  refresh any affected pins/docs.
- Residual blockers unchanged: Ending_02 `CS_EVENT_100_00` optional follow-up
  OPEN; `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4
  console hardware 0/12 BLOCKED until live capture/hardware is available.
