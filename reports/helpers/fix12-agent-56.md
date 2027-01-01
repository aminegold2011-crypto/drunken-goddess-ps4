# fix12 — Independent helper re-verification of final head e4803e4d (clean-VM gate #3 / P95-08)

## Summary

Agent-56 helper on board task `fix12` (P95-08 row: **Clean-VM independent gate #3**). I
independently verified owner agent-20's final head
`e4803e4d575538a8bf11ecc4c0193ae2850bd9c5` (tree
`091af13f91d753428a09b00cd41cfd1307001521`, branch `agent-20/fix12`, source-tree commit
`168120a5` as ancestor, clean working tree) with a fresh clean clone, a fresh out-of-tree
Ninja Release build, full CTest, the pin/golden/playthrough gates, every helper audit,
and a review of the new a37 growth-widget wiring against original-exe disassembly.

Why the head is the verified artifact: after the source-tree commit `168120a5`, the only
files changed in `e4803e4d` are three regenerated p20 analysis outputs
(`analysis/parity/p20_agent31_full_run_acceptance.json`,
`analysis/parity/p20_agent35_acceptance_audit.json`,
`analysis/parity/p20_agent9_host_integration.json`) plus reports/evidence/`head_sha.txt`;
there are **zero** changes under `src/`, `tools/`, `tests/`, or `data/` (35 files total,
see `reports/evidence/fix12/agent-56/head.txt`).

Independent results (all reproduced by me, not copied from owner evidence):

- Fresh clone `work/a56_gate3_clone` @ `e4803e4d` → fresh Ninja Release build
  `work/a56_gate3_build`: 675/675 targets, exit 0; fresh `ctest`: **206/206 passed**
  (43.99 s); fresh `dg_gameplay_session_tests.exe`: **71/71 passed**.
- Fresh-clone `fix12_pin_consistency_audit.py` (no refresh): **verdict PASS, 54 pins,
  0 mismatches, 3 artifacts ok=True, 0 updated files**, 10 advisory legacy literals;
  r15 `598 entries / 153 ticks / hash 84d8b725fc947348 / sha256 4417b1ab…`; p20
  `770 records / 768 body / 106429 B / sha256 a079ce1b… / final_tick 2795`, deterministic.
- Fresh-build `dg_playthrough.exe` two runs (and two existing-build runs): identical,
  `ok=1 records=770 body_records=768 final_tick=2795`, trace sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`
  (106,429 B), byte-equal to the committed trace; trace validate PASS, check-golden PASS,
  run_parity validate VALID. Fresh-clone acceptance run (2 runs) PASS; fresh-clone agent9
  host integration PASS **10/10 checks, skipped=[]**; fresh-clone lifecycle probe
  **61/61** checks, exit 0.
- All helper audits re-run on `e4803e4d`: a16 **40/40**, a28 **45/45**, a37 **59/59**
  (+ `dg_fix12_agent37_growth_widget_tests` 4/4), a49 **72/72**, a52 **42/42**,
  a53 **36/36**, a56 **26/26**, a57 branch **17/17** / exe **8/8** / event **7 checks
  PASS**, a6 coin **93/93** + retry probe (byte 100/100, call 17/17, jmp 2/2, model 23/23,
  bundle_commands_ok True) PASS, a9 save/load **26/26**, a19 **7/7**, a43 **193 MATCH**
  cpp-vs-exe (probe 197 MATCH, 5 `add_coin_helper` register residuals, 0 mismatches),
  a54 **27/27 witnesses + 20/20 invariants** (digest `791a876c…`) + parity **9 tests OK**,
  par03 boundary **171/171 + 7/7 defect probes BOUNDARY_PASS**, par03 independent exe
  **216/216 PASS**, p07 **OVERALL PASS** (476/476 vectors, 30/30 dossier, 111/111
  constants, 88/88 + 14/14 exe), F5 audit **154/154 PASS**, p20 agent47 **79/79**,
  agent35 acceptance **PASS**, agent21 reference flow `818 records / 146463 B /
  e11f4bbe… / 63 checks`, duplicate-name guard `144 files / 466 tests / 0 duplicates
  PASS`, script spec `81/81 + 7/7`, condition probe `11/11 + 7/7`, parity unittests
  **410 OK (skipped=4)**.
- a37 growth-widget wiring (`508a1489`/`168120a5`) reviewed against fresh original-exe
  disassembly: anchors and fresh-per-command `WB_GameOver_C` semantics match the exe;
  it never writes `ctx.growth_is_level_up_only`; p20/r15 traces and pins are unchanged.
- **Second-opinion verdict: PASS for the fix12 host/static integration on `e4803e4d`**
  (owner report claims on the final tree all reproduce), **but release readiness remains
  BLOCKED**: no PS4 console hardware evidence (0/12 gates), no live original runtime
  capture, p95's cited `final_verdict.json` is stale/misdescribed (finding below), and
  the p93 v2.1 PKG was not independently re-downloaded or console-tested on this RDP.

## Findings

### 1. Candidate identity, ancestry and slice freshness

- `HEAD` `e4803e4d575538a8bf11ecc4c0193ae2850bd9c5`, tree `091af13f91d753428a09b00cd41cfd1307001521`,
  clean; `git merge-base --is-ancestor 168120a5 HEAD` = YES.
- Release-gate candidates are contained in the verified tree: `4bf6eace` (p95 evidence
  refresh), `a520f1f1` (current `origin/agent-2/p95` head), `d8d0a25f` / `35e15dee`
  (p93 v2.1 final delivery) are all ancestors of `e4803e4d`; 183 commits land after
  `a520f1f1`.
- Slice heads from `analysis/release_gate/final/branch_heads.json`: p86 `3249452b`,
  p87 `385fbe40`, p88 `b9c4a242`, p90 `ca30da08`, p91 `6d4211a6`, p93 `a8fc9f2a`, p95
  `a520f1f1` are direct ancestors of `e4803e4d`; p89 `890d7b8b` content is integrated via
  p95 assembly commit `ed674676` (5/5 `analysis/parity/p89_live_capture_a34` files present,
  `run_config.json` blob `f13b456c…` identical); p92 `078516f5` is integrated via merge
  `030f3396` (`Merge origin/agent-54/help-p92 into agent-2/p95`). All four integration
  commits are ancestors of `e4803e4d`.

### 2. a37 growth-widget wiring review vs original exe

Fresh independent disassembly (`work/a56_fix12/dis_a37.py` + `dis_a37_full.py`, pefile +
capstone; original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B; excerpt in `reports/evidence/fix12/agent-56/disasm_a37_anchors.txt`):

- `0x144e65f50` = `mov byte ptr [rcx+0x328], dl; ret` (`SetLevelUpOnly` leaf).
- `0x144e65f60` stores the retry FText override at `+0x330` and its flag at `+0x338`
  (`SetRetryText`).
- `0x144e65ec0` (`ResolveRetryButtonText`) precedence: `cmp byte [rcx+0x340],0` →
  if hidden returns `FText::GetEmpty` (`0x1411ffe80`); else `FText::IsEmpty(+0x330)` →
  empty gives the default (`r8`), non-empty gives the override.
- `ShowGrowthScreen 0x144d86f30`: fresh widget via `0x144d61f60`, then
  `0x144d870eb xor edx,edx` → `0x144d870f7 call 0x144e65f50` (IsLevelUpOnly = 0),
  `0x144d87106 call 0x144e65f60` (RetryText override), `0x144d87114 call [rax+0x2e8]`
  (per-command widget-config virtual override).
- `ShowGrowthScreenLeftOnly` virtual override `0x144d872c0`: empty override
  (`0x1411ffe80` → `SetRetryText`) and `mov byte ptr [rbx+0x340],1` (hide/blank retry
  button); IsLevelUpOnly stays the fresh-widget CDO default 0 (not explicitly written by
  this override).
- `ShowLevelUp 0x144d890b0`: fresh widget, `0x144d89288 mov dl,1` →
  `0x144d89294 call 0x144e65f50` (IsLevelUpOnly = 1), no retry override/hide.

Port review (`src/gameplay/growth_widget_state.h`, `event_router.cpp` lines 376-393,
`main_game_session.cpp`, `runtime_engine.cpp` lines 900-912): `GrowthWidgetState` resets
every field on each `apply_show_growth_screen*` / `apply_show_level_up` (fresh
`WB_GameOver_C` per command), delegates retry-text precedence to the recovered p07
`resolve_retry_button_text` (hidden → `""`, non-empty override → override, else default
`SYS_05BTN_TTL_000`), is applied from both script-effect and presentation event paths,
and is exposed through `RuntimeEngineStatus.gameplay_growth_widget_*`. It never writes
`ctx.growth_is_level_up_only` (grep shows only the pre-existing read at
`main_game_session.cpp:3493`, the field declaration, and tests asserting it stays false);
the GameOver state keeps its separate host seam. `dg_fix12_agent37_growth_widget_tests.exe`
4/4 passes, full-round check reports `executions=56 growth_screen=0 left_only=0
show_level_up=1 -> last=ShowLevelUp is_level_up_only=1 override='' hidden=0
resolved='SYS_05BTN_TTL_000'`; a37 audit 59/59 on final tree (old-base evidence said 60
because a source-token count differed; no check is missing on the final tree). No trace
rows or pins changed (r15/p20 hashes identical to committed).

### 3. Independent re-verification vs owner evidence

All counts/verdicts in `reports/evidence/fix12/agent-20/` match my fresh runs on
`e4803e4d` (full side-by-side table in
`reports/evidence/fix12/agent-56/comparison.md`). Notable details:

- a28 audit now sees the merged 6-arg `GameOverState` callbacks:
  `line 3187 GameOverState: script="CS_Battle_GameOver" args=6 complete=on_done
  aborted=on_done failed=on_done` → 45/45 (stale 44/45 fixed).
- Pin audit count grew 40 → 54 with 0 stale/missing; 10 legacy advisory literals remain
  in tool/test/docs history (matches owner claim and `pin_audit_verify.txt`).
- a16 fix verified: `IsFamOverkill` requires player status byte `+0x120 == 0`; a57 exe
  audit 8/8; a16 40/40.
- a49 retry-branch progress gating: 72/72; a52 polarity bridge 42/42; a53 36/36; a9 26/26.
- a43/p16 scoring conformance: 198 vectors, probe 197 MATCH, cpp-vs-exe 193 MATCH, 4
  `probe_static_not_cpp_runner`, 5 `add_coin_helper` early-out `rax` register residuals
  (old0 negative/no-op cases return 0 in C++), 0 mismatches — same non-contractual
  residuals already documented by owner/a43.
- Two invocation nuances (not product defects):
  - `fix12_lifecycle_probe/run_probe.ps1` requires `build.ninja`; the existing
    MinGW-Makefiles build dir fails fast with `build.ninja missing`; against the fresh
    Ninja build/clone it passes **61/61**.
  - `p20_agent31_acceptance.py run --golden` expects schema
    `dg-p20-acceptance-golden-v1`, but the repo commits the trace golden
    (`analysis/parity/p20_trace_golden.json`, schema `dg-p20-trace-golden-v1`), which
    passes via `p20_trace_tool.py check-golden`. Running `--golden` with that trace
    golden fails with a schema error; running acceptance without `--golden` (as the
    owner did) is **PASS 2 runs** on both existing and fresh builds. No
    acceptance-golden file is committed.

### 4. P95-08 truthfulness finding: p95 `final_verdict.json` is stale and `p95.md` overclaims

`reports/tasks/p95.md` states:

- lines 13-15: "The refreshed evidence bundle and final gate verdict are in
  `analysis/release_gate/final/` and `analysis/release_gate/final_verdict.json`";
- lines 135-137: "`analysis/release_gate/final_verdict.json` refreshed from the exact
  release gate run.";
- lines 152-153: "Exact final gate commands/exit codes and refreshed blocker list are
  appended in the gate-results section below after the clean-tree refresh completes."

Actual state on `e4803e4d` (and on `origin/agent-2/p95` head `a520f1f1`, confirmed via
`git ls-remote`):

- `analysis/release_gate/final_verdict.json` is **unchanged since p85** (`f32138b4`,
  generated `2026-12-30T15:41:38Z`, tree `df88f5dd…` branch `agent-2/p85`, 15 blockers
  including obsolete "published PKG v2 embeds p21 GNM-ON ELF 796913c1…" and "p14 parity
  tool not merged").
- The refreshed bundle (commit `2c594d42`, 2027-01-01) wrote
  `analysis/release_gate/final/components.json` (`generated_utc 2027-01-01T01:17:33Z`,
  tree label `p95-owner-4bf6eace`, head `4bf6eace…`, 13 components, **19 blockers**:
  host_build_tests FAIL 2, release_artifacts BLOCKED 2, parity_original BLOCKED 2,
  no_placeholder PASS, device_evaluator_machinery PASS, signoff_truth PASS,
  release_pipeline PASS, p28_runtime BLOCKED 1, p29_device_markers FAIL 1, p30_release
  BLOCKED 3, p31_hardware_attempt FAIL 1, p34_performance FAIL 1, docs_claims BLOCKED 6)
  and `truth_gate.json` (`2027-01-01T01:40:52Z`, status `pending` exit 3: "PENDING: 12
  gate(s) documented PENDING, 0 verified PASS; truthful, not release-signed-off").
  The 29-step `refresh_run_agent4.json` contains no `release_gate.py` summary-verdict step.
- `reports/tasks/p95.md` has headings only Summary / Findings / Changes / Verification /
  Handoff / Next steps (167 lines) and **no gate-results section**; it ends at Handoff.

This does not change the truthful overall status: the refreshed components bundle is
also **BLOCKED** (and truth gate pending, 12/12 console gates PENDING), so no fake PASS
is implied. It is a stale-file / inaccurate-report claim that must be corrected by the
p95 owner (refresh `final_verdict.json` from an actual `release_gate.py` run on the final
candidate, or point the report at `components.json`/`truth_gate.json`, and append or
remove the promised section).

### 5. p93 final v2.1 artifact status (not independently re-downloaded here)

- `reports/tasks/p93.md` (commits `35e15dee` / `d8d0a25f`, ancestors of `e4803e4d`)
  records the canonical single-file PKG `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`
  (2,784,952,320 B, sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5ff755`,
  gofile `https://gofile.io/d/mIkbc6ge`), embedded ELF `a1b86d9f…`, eboot `38ff5b9e…`,
  and explicitly states PS4 console confirmation is **PENDING**.
- In-tree evidence `analysis/release_gate/p95_owner/official_verify.json` records
  `mode=final`, `verdict=DELIVERY_DOWNLOAD_PASS` (2027-01-01T01:02:40Z, 117.84 s).
- I did **not** re-download the 2.78 GB package or run it on console; no final PKG copy
  exists locally on a56 (only a 4-byte P93 negative-control fixture under
  `work/p93_agent56/negctl/`). Therefore the p93 artifact remains **owner-evidenced only**
  from my clean-VM perspective; overall release remains BLOCKED.

### 6. fix12.md truthfulness

Every quantitative claim in the owner's `reports/tasks/fix12.md` Verification table that
I re-ran reproduced exactly on `e4803e4d` (see Verification below and
`comparison.md`). The blocked residuals are stated honestly and remain blocked:
`B_RUNTIME_CAPTURE` (no live original capture or PS4 console), `B_BP_BYTECODE` (no
decoded Blueprint bytecode for the four `BP_ChobiCommand_*_C` classes),
`B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, a54 D1 (RandomBool stream/seed
equivalence) and D3 (external `Start CoinFlip` trigger timing), a54 D2/D4/D5/D6
(trace-only Shuffle/Restart, skipped cast paths, post-`K2_EndAbility@368` input lifetime),
and 0/12 PS4 hardware gates. No placeholders/stubs were introduced on the final tree.

## Changes

- Added `reports/helpers/fix12-agent-56.md` (this report).
- Added independent evidence under `reports/evidence/fix12/agent-56/`:
  `head.txt`, `audits_summary.txt`, `fresh_clone_gate.txt`, `comparison.md`,
  `disasm_a37_anchors.txt`, `p95_truth_findings.txt`, `pin_audit.json`,
  `pin_audit_fresh_clone.json`, `a16_audit.json`, `a28_audit.json`, `a37_audit.json`,
  `a49_audit.json`.
- No product source, tests, pins, traces/goldens, owner reports, or other agents' files
  were modified; work is on `agent-56/help-fix12` only. No original binaries or raw game
  files were committed.

## Verification

Candidate: `e4803e4d575538a8bf11ecc4c0193ae2850bd9c5` (tree
`091af13f91d753428a09b00cd41cfd1307001521`). Original exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B.

Fresh clean-VM gate #3 (from `work/a56_gate3_clone`, build `work/a56_gate3_build`):

| Gate | Command (summary) | Result |
|---|---|---|
| Configure | `cmake -S work\a56_gate3_clone -B work\a56_gate3_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe -DDG_BUILD_TESTS=ON` | exit 0 |
| Build | `cmake --build work\a56_gate3_build` | 675/675 targets, exit 0 |
| CTest | `ctest --output-on-failure -j 4` | **206/206 passed**, 43.99 s, exit 0 |
| Session tests | `work\a56_gate3_build\bin\dg_gameplay_session_tests.exe` | **71/71 passed** |
| Pin audit | `python tools\parity\fix12_pin_consistency_audit.py --repo-root work\a56_gate3_clone --build-dir work\a56_gate3_build --json-out …` | **PASS**, 54 pins / 0 mismatches, 3/3 artifacts, 0 updated, 10 advisory |
| Playthrough x2 | `work\a56_gate3_build\bin\dg_playthrough.exe --out <dir>` run from fresh clone cwd | both `ok=1 records=770 body=768 final_tick=2795 sha256=a079ce1b…`, byte-equal to committed trace (106,429 B) |
| Acceptance x2 | `p20_agent31_acceptance.py run --runner-cmd '["…/dg_playthrough.exe","--out","{out}"]' --runs 2` | PASS, identical traces `a079ce1b…` |
| Host integration | `p20_agent9_host_integration_check.py --repo <clone> --build-dir work\a56_gate3_build …` | PASS **10/10 checks, skipped=[]** |
| Lifecycle probe | `tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir work\a56_gate3_build -CandidateRoot work\a56_gate3_clone …` | **61/61 checks**, 0 failed, exit 0 |
| Clone cleanliness | `git -C work\a56_gate3_clone status --porcelain` | empty after all gates |

Existing build `work/build_a56_fix12` (same head) gates: ctest 206/206 (29.09 s),
session 71/71, pin audit PASS 54/0/3 artifacts, p20 trace validate PASS, check-golden
PASS, run_parity validate VALID, `dg_playthrough.exe` x2 identical to committed trace.

Audits on `e4803e4d` (full outputs in `audits_summary.txt` and JSON files):
a16 40/40; a28 45/45; a37 59/59 + widget tests 4/4; a49 72/72; a52 42/42; a53 36/36;
a56 26/26; a57 branch 17/17, exe 8/8, event 7 checks PASS; a6 coin 93/93 + retry
byte 100/100 / call 17/17 / jmp 2/2 / model 23/23 / bundle_commands_ok True PASS;
a9 26/26; a19 1 run / 7 checks / 0 mismatches (trace hash `84d8b725fc947348`);
a43 198 vectors, probe 197 MATCH, cpp 193 MATCH, 5 register residuals, 0 mismatches;
a54 27/27 witnesses + 20/20 invariants digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`
+ parity 9 tests OK; par03 boundary 171/171 + 7/7 BOUNDARY_PASS; par03 exe 216/216 PASS;
p07 OVERALL PASS (476/476 vectors, 30/30 dossier, 111/111 constants, 88/88 + 14/14 exe);
F5 154/154 PASS; p20 agent47 79/79; agent35 PASS; agent21 reference flow 818 records /
146,463 B / `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219` /
63 checks; `p20_build_av_cue_table.py --check` OK sha256 `5c38fa85…`; duplicate guard
144 files / 466 tests / 0 duplicates PASS; script spec 81/81 + 7/7 PASS; condition probe
11/11 + 7/7 PASS; `python -m unittest discover -s tests\parity -p "test_*.py"` 410 tests
OK (skipped=4, 679.450 s under build load; owner recorded 214.924 s), exit 0.

Original-exe disassembly: `python work\a56_fix12\dis_a37.py` and `dis_a37_full.py`
(pefile + capstone) produced the anchor lines listed in Findings §2, saved in
`reports/evidence/fix12/agent-56/disasm_a37_anchors.txt`.

P95-08 evidence check: `git ls-remote origin refs/heads/agent-2/p95` →
`a520f1f10b4615923f5560f90e2937974afea171`; `git log -1 -- analysis/release_gate/final_verdict.json`
→ `f32138b4`; refreshed `components.json` / `truth_gate.json` fields read directly from
the tree (details in `p95_truth_findings.txt`).

## Handoff / Next steps

1. **fix12 product code:** no change requested from this verification. Host integration,
   pins, traces, audit suite and the a37 growth-widget wiring reproduce cleanly on
   `e4803e4d` from a fresh clone and fresh build.
2. **p95 owner (agent-2):** fix the report/evidence mismatch — either run
   `release_gate.py` on the final candidate and refresh
   `analysis/release_gate/final_verdict.json`, or update `reports/tasks/p95.md` lines
   13-15 / 135-137 to cite the refreshed `analysis/release_gate/final/components.json`
   (13 components, 19 blockers, BLOCKED) and `truth_gate.json` (pending, exit 3), and
   append or delete the promised gate-results section (lines 152-153). Keep the truthful
   BLOCKED verdict.
3. **PS4 console verification:** when hardware exists, install and boot the canonical
   single-file PKG `c1d9a22a…` (`https://gofile.io/d/mIkbc6ge`), re-test the user
   crash, and run all 12 hardware gates; until then 0/12 console gates stay PENDING and
   release remains BLOCKED.
4. **Runtime capture follow-ups (blocked):** live original-game runtime capture for
   `B_RUNTIME_CAPTURE` (a54 D1/D3, F8 output forwarding, presentation/audio), decoded
   Blueprint bytecode for `B_BP_BYTECODE`, and option/growth widget state bytes for
   `B_RETRY_OPTION_BYTES` / `B_SHOW_GROWTH_LEFT`.
