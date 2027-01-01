# p95 — helper agent-43: p86 scoring/result/session conformance, original-exe comparison, and final-gate/crash-fix truth audit

## Summary

Scope: P95-19 — independently verify that the p86 scoring/result/session slice is
merged fresh in the latest p95 candidate, rebuild the candidate from source,
rerun the p86 tests/harnesses against the **real original game executable**, and
report exact failures/gaps without rubber-stamping.

**Candidate audited:** `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b`
(2026-12-30 19:30:02 +0000, "p95: import helper a4 deterministic fail-closed final evidence refresh tool + 10 tests").
Remote was re-checked at the end of the audit and the candidate SHA had not changed.
`origin/agent-50/p87` @ `385fbe40` was **not** merged into this candidate.

**Verdict: p86 slice = PASS on candidate `a900566a`; p95 release = BLOCKED
(the reported PS4 crash is root-caused in the interim package, but the fix is
NOT verified in any final package).**

- p86 is genuinely integrated: `origin/agent-5/p86` @ `3249452b` is an ancestor,
  all six p86 merge/helper commits are ancestors, and the scoring/recovered
  sources are byte-identical to p86 HEAD. Only `tests/scoring_ui/test_scoring_ui.cpp`
  differs from p86 HEAD (p90's real-font/hash-pin test change, +87/-31).
- Fresh independent build in a clean detached worktree: 655/655 build steps,
  `ctest` **197/197 PASS** (19.71 s), all scoring/session binaries pass.
- Conformance against the real original exe: `p07_validate.py --exe` **OVERALL PASS**
  (414/414 vectors, 30/30 dossier items, 111/111 constants, 88/88 exe fingerprints,
  14/14 data checks, 5/5 data hashes) and 486/486 scoring conformance vectors
  (414 p07 + 72 extra) pass exactly.
- But: release gate is `BLOCKED` (exit 2, 15 blockers on stale p85 evidence
  bundle), truth gate is `PENDING` 12/12 (exit 3, 0 verified console passes),
  0/12 console hardware gates PASS, no final single-file v2.1 PKG exists in
  GitHub releases (latest is `ps4-fake-pkg-v2.0`), and p87 is still unmerged.
- Concrete drift found: committed `analysis/gameplay/r15_full_round_trace.txt`
  and `docs/gameplay/session_controller.md` hashes are stale vs the candidate's
  own test pins; committed `analysis/parity/p20_full_playthrough.trace.jsonl`
  golden differs from a fresh `dg_playthrough` run (save/load GameData record
  bytes); `analysis/video/prepared_movies_manifest.json` in the candidate is the
  stale action-policy manifest (`1df0c144…`), not the uniform720 manifest
  (`4525faa9…`) the final package requires.

Evidence JSON: `analysis/release_gate/p95_agent43_p86_conformance.json`.

## Findings

### 1. p86 slice freshness and content (directly observed)

- `git merge-base --is-ancestor origin/agent-5/p86 origin/agent-2/p95` → true
  (`3249452b2fa56f4ab10db2e13459453a72c566f4`).
- p86 commits all ancestors of `a900566a`: `9a2e687f`, `95448b4d`, `2c6cacaa`,
  `2e3b7054`, `216258fa`, `06ca3f75`.
- `git diff origin/agent-5/p86 origin/agent-2/p95` across scoring/session sources,
  data includes and tests: only `tests/scoring_ui/test_scoring_ui.cpp` changed
  (+87/-31; p90 replaced cross-host output-hash pins with real-font stats and
  determinism assertions). All other p86 files are byte-identical.
- The candidate's `src/gameplay/main_game_session.cpp` / scenario test comments
  confirm the synthetic host `victory_coin_reward=100` hook was removed and the
  scenario now runs the recovered scoring defaults (p07 vectors).
- SHA-256 of the scoring sources in the candidate:
  - `src/gameplay/scoring.h` `c1fb02afaf4d9d809358aa7731bd739f7fed9e99e529487f87a0c303ba46721e`
  - `src/gameplay/scoring.cpp` `80140c59a9625863c6152668cedc1838a8c2301e26d73ff5ccb14a59e9ed1dfd`
  - `src/gameplay/scoring_recovered.h` `9689adc9c5d7e6c59db32a093a8856701552716ac597d97314fa805297e310fc`
  - `src/gameplay/scoring_recovered.cpp` `e67b79066ce3a268772deee3b9eb758d6deaab74e5e7103615a73e07518b3676`
  - `src/gameplay/scoring_data.inc` `45ebc740f4c3197e10a934d7f63861acc1585475bb09da7e1ad8aa913b0572a4`
  - `src/gameplay/scoring_recovered_data.inc` `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`
  - `src/scoring_ui/scoring_ui.h` `a9cff3e5bbd9c3b5b3733aa73d536a997c2414452f14ef7a6a88ff6d8f43ab05`
  - `src/scoring_ui/scoring_ui.cpp` `c25bc12b61564f0298692102d847dce092ebf58cc10100aea648d7e24e7d1d97`

### 2. Comparison against the real original game executable (directly observed)

Original shipping exe fetched with `python bin\ps4-fetch.py ensure`:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

`python -X utf8 tools\gameplay\p07_validate.py --exe <original exe>`:

- data hashes 5/5 PASS; vectors 414/414 PASS (units=30)
- dossier 30/30 resolved=18 partial=12 blocked=0, referenced_vectors=414
- constants 111/111 PASS
- exe sha256/size/image_base (`0x140000000`) + 88/88 function fingerprints + 14/14 data checks PASS
- **OVERALL PASS**
- `--audit-corpus` / `--self-reference`: PASS; canonical_bytes=164377,
  canonical_sha256 `41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36`,
  model sha256 `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264`.

Spot-checked original exe entry points (VA + first 16 bytes verified by the p07
fingerprint table): `CalcVictoryCoinReward` 0x144ded2b0, `CalcDrinkDeckBonus`
0x144decde0, `IsFamOverkill` 0x144df26b0, `GetExcessAlcohol` 0x144daa4d0,
`GetCumulativeXPTable` 0x144e0a7b0, `CalcLevelForXP` 0x144e07fb0, `AddBattleXP`
0x144e05570, `GetDifficultyPreview` 0x144e0abb0, `BuildRankThresholds`
0x144dcfc10, `GetEffectiveTrickRank` 0x144dce5f0, `ResolveRetryButtonText`
0x144e65ec0, `EvaluateAdvanceCondition` 0x144e2e820, `MakeSignedNumberText`
0x144e57270.

Honest limits: p07 still classifies 12/30 dossier items as **partial**
(H6, H9, H10, U10, U11, U12, U13, U14, U16, U17, U19, U20), matching 9
`unresolved_mechanics()` entries in `src/gameplay/scoring.cpp` (U10–U14,
U16, U17, U19, U20). These are declared unresolved in-source and are not
release blockers by themselves but remain unverified against runtime captures.
`src/scoring_ui/scoring_ui.cpp` resolves all text through `DA_LocalizeTextData`
tables (`System`, `EndingCall`, `UI`); the 12 sampled scoring keys exist in
`analysis/gameplay/extracted/text/DA_LocalizeTextData_UI.json`, and `resolve_key`
has no English-literal fallback (missing keys fail visibly).

### 3. Build and p86 test results (directly observed)

- Toolchain: g++ (MinGW) 15.2.0, CMake 4.5.0, Ninja 1.13.2, Python 3.12.10.
  Configure notes FFmpeg dev files absent (software decode hook not compiled)
  and OpenH264 not enabled on this host build — that is a host config limit,
  not evidence about the PS4 ELF.
- Clean worktree `C:\dgps4-a43\work\p95_a900` @ `a900566a`, build dir `build-a43`.
- `cmake --build build-a43` → 655/655 steps, rc 0.
- `ctest --test-dir build-a43 -C Release --output-on-failure -j 8` → **197/197 PASS**
  in 19.71 s, rc 0 (`build-a43/ctest.log`).
- Individual scoring/session binaries:
  - `dg_scoring_tests` 17/17 rc 0
  - `dg_scoring_recovered_tests` 414/414 matched + 19/19 Overkill NaN/SSE rc 0
  - `dg_p16_agent47_scoring_facade_tests` 8/8 rc 0
  - `dg_scoring_ui_p16_agent29_tests` 10/10 rc 0
  - `dg_scoring_ui_tests` 11/11 rc 0 (real host system fonts loaded; test asserts
    stats/determinism rather than a cross-host output hash)
  - `dg_gameplay_session_tests` 29/29 rc 0
- `p16_agent5_scoring_conformance.py --harness build-a43\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json`
  → records=486, p07 414/414 exact, extra 72/72 exact, `[result] PASS` rc 0.
- Data generators up to date: `gen_scoring_data.py --check` (`45ebc740…`),
  `gen_scoring_recovered_data.py --check` (`0d4a4b27…`).

### 4. Session/result/scoring flow parity (directly observed)

- Fresh `dg_gameplay_session_trace.exe full_round`: 559 entries, 32 ticks,
  hash `f142f4eacaa64e57` (seed 12345 → `9e84f08d4bc2958c`), 563 lines / 33,221 B,
  sha256 `7662038d4acb948beee98780554befe166f233385a714f372ceadff3ed398107`.
  This matches the candidate test pins in
  `tests/gameplay/test_main_game_session_scenario.cpp` (559 entries,
  `f142f4ea…`, seed12345 `9e84f08d…`).
- `tools/parity/p20_agent47_scoring_flow_audit.py --trace analysis/parity/p20_full_playthrough.trace.jsonl --session-trace-hash f142f4eacaa64e57`
  → **79/79 checks PASS**, 732 records, golden trace sha256
  `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`.
  Also 79/79 PASS on the fresh `dg_playthrough` trace (`3dc12fa8…`) produced by
  ctest: scoring/result transitions are consistent with the recovered session.

### 5. Gaps and drift found (missing/failed, exact)

These are real repo inconsistencies on `a900566a`; none invalidates p86's
scoring math, but they block a truthful final signoff:

1. **Stale session-trace docs/golden.** Committed
   `analysis/gameplay/r15_full_round_trace.txt` is the legacy 547-entry trace
   (31,956 B, sha256 `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131`,
   hash `9b591e95711a7b4e`). `docs/gameplay/session_controller.md` claims test
   golden `1b08c7f87df23b21`, seed 12345 `2e1c9e514393f1cd`, legacy trace
   `ae59211c19d6af4e` / 31,960 B. All three contradict the candidate's own code,
   tests and committed trace file.
2. **p20 golden drift.** Fresh `dg_playthrough` trace
   (`build-a43\tests\playthrough\cli_out\trace.jsonl`, 732 records, 99,102 B)
   sha256 `3dc12fa8dd8f3702686b0ac24154bc48fb39ea92d75a4acea5f963ce82d6b708`
   ≠ committed `analysis/parity/p20_full_playthrough.trace.jsonl` sha256
   `8b579471…`. Diff: record idx 723 (save GameData) and idx 727 (load) are
   4623 B / sha `7d65aa32…` vs golden 5752 B / sha `7a3a1ba2…`; idx 731 counters
   `save_profile_bytes`/`save_profile_sha256` differ; fresh summary carries
   `session_entries=559`. The p20 scoring audit still passes 79/79, so this is
   save-profile content drift, not a scoring regression, but the committed
   golden must be regenerated or the save serialization restored and pinned.
3. **Stale prepared-movies manifest in candidate tree.** Candidate
   `analysis/video/prepared_movies_manifest.json` is 165,744 B, sha256
   `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
   (`policy: action`). The final package requires the uniform720 manifest
   pin `4525faa9e8c4c554a95fde7f6988a6722429f819573157cdd5551886eb6903da`
   (peer crash-gate pin; this host's copy is the action manifest).
4. **p87 not merged.** Final p87 `385fbe40` is absent from `a900566a`; peer
   audits (agents 1, 26, 50, 57, 60) report p87 vectors fail on the candidate
   (e.g. rule0002 gauge x1 not x3, D1 reroll cache, `fam_alcohol_max` 14 vs 6).
   Agent-1's helper merge `534cdf28` on `agent-1/help-p95` exists but is not in
   the owner branch.
5. **p93/final package not published.** Live GitHub releases API check:
   latest tag `ps4-fake-pkg-v2.0` (2026-12-30 14:24:03Z); no
   `ps4-fake-pkg-v2.1` tag or release, no final single-file 321-extra PKG.
   `reports/tasks/p95.md`, `p93.md`, `p87.md` are absent from the candidate.
6. **Stale gate evidence bundle.** Committed `analysis/release_gate/final/*`
   pins `docs/ps4/release_signoff.md` sha256 `636bcce1…` and p85-era verdict
   inputs; candidate signoff file is `f40e13b3…`. Running the gate against the
   committed bundle reproduces only the old stale verdict.

### 6. Gates I reran directly on `a900566a`

- `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir build-a43\gate-evidence-a900 --json-out build-a43\gate-verdict-a900.json --quiet`
  (after copying committed `analysis/release_gate/final` into the temp evidence
  dir): rc **2**, `BLOCKED`, release_ready=false, 15 blockers, components
  8 PASS / 5 BLOCKED / 1 FAIL (`no_placeholder` stale bundle). Key blockers:
  published PKG v2 embeds old P21 ELF `796913c1…` (4,212,768 B) with zero p29
  device markers; 0/12 console hardware sign-off gates PASS; 0 original golden
  traces / 0 real screenshot pairs; 44 blocker + 41 warning stale placeholder
  findings (bundle is stale); p28/p29/p30/p31/p34 components stale/blocked.
- `python tools\ci\release_truth_gate.py --root . --with-device-selftest --tree-label a900566a ...`
  → rc **3**, status `pending`, 12/12 PENDING, 0 verified PASS, 0 truth errors,
  device selftest 116/116 PASS.
- `python tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis/bundle_v2`
  → rc **0**, PASS 37/37 checks, 0 failed, 0 errors, 0 warnings.
- `python tools\ci\check_wave5_no_placeholders.py --root . --strict`
  → rc **0**, PASS, 0 findings/blockers/warnings, 0/10 rules triggered,
  290 files scanned.
- Baseline check without evidence dir also fails closed (rc 2, 14 blockers,
  missing evidence directory) — the gate does not accept a missing bundle.

### 7. Reported PS4 crash on the interim package (peer-proven root cause; final fix UNVERIFIED)

I did not download/extract the 2.78 GB gofile interim package myself; the
following is **peer evidence** (agent-21 `p95_crash_gate_agent21.py` round-4
analysis/report and owner/agent-60 reports) cross-checked against the candidate
tree files I hashed:

- Interim `TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg` (2,783,248,384 B,
  sha256 `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`)
  is missing exactly **3 boot-required files** from `/app0`:
  - `analysis/gameplay/blueprint_probe.json` — candidate file 119,926 B, sha256
    `f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9` (matches pin)
  - `analysis/gameplay/extracted/event_scripts/title.json` — 8,457 B, sha256
    `f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d` (matches pin)
  - `analysis/video/video_inventory.json` — 491,557 B, sha256
    `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817` (matches pin)
  `src/bootslice/boot_slice.cpp` (lines 59–61) hard-requires these three paths
  (`kBlueprintProbeRel`, `kTitleScriptsRel`, `kVideoInventoryRel`); missing
  files fail `ensure_probe()`/boot with `AssetMissing: missing asset: Boot.umap`.
  Agent-21 reports the interim closure fails 14/20 checks while the fixed root
  passes 50/50 and reaches title phase (peer evidence).
- Peer crash gate also records interim ELF `d6942f9a…` (7,950,664 B) vs final
  ELF `be81fbd2…` (8,424,520 B), and 7-shader manifest (3,059 B, sha `8cfd506e…`).
  Agent-21's round-4 verdict is `ROOT_CAUSE_PROVEN_FINAL_PKG_PENDING` (12/15
  pass, 5/5 negative controls; failing checks are the final-package boot files,
  uniform720 manifests, and closure — no final package root supplied).
- **Conclusion:** root cause of the interim crash is understood and the
  candidate tree contains the three boot files with matching hashes, but the
  fix is **not verified in any final package** because no final single-file
  v2.1 PKG has been built/published, and no PS4 console boot log exists. Only
  exit-0 `RELEASE_READY` from the final gate counts, and it is not reached.

## Changes

- Added evidence manifest `analysis/release_gate/p95_agent43_p86_conformance.json`
  (small JSON only; no game files, binaries or raw logs).
- Added this helper report `reports/helpers/p95-agent-43.md`.
- No candidate source, tests, docs, board files or other agents' reports were
  modified. Build outputs live outside git in `C:\dgps4-a43\work\p95_a900\build-a43`.

## Verification

All commands were run from the clean detached worktree
`C:\dgps4-a43\work\p95_a900` (branch `origin/agent-2/p95 @ a900566a`) unless noted:

```text
cmake -S . -B build-a43 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++
cmake --build build-a43                      -> 655/655 steps, rc 0
ctest --test-dir build-a43 -C Release --output-on-failure -j 8 -> 197/197 PASS, 19.71 s, rc 0
build-a43\bin\dg_scoring_tests.exe           -> 17/17 rc 0
build-a43\bin\dg_scoring_recovered_tests.exe -> 414/414 + 19/19 rc 0
build-a43\bin\dg_p16_agent47_scoring_facade_tests.exe -> 8/8 rc 0
build-a43\bin\dg_scoring_ui_p16_agent29_tests.exe     -> 10/10 rc 0
build-a43\bin\dg_scoring_ui_tests.exe        -> 11/11 rc 0
build-a43\bin\dg_gameplay_session_tests.exe  -> 29/29 rc 0
python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --harness build-a43\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json -> records=486, 414/414 + 72/72 PASS rc 0
python -X utf8 tools\gameplay\p07_validate.py --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe -> OVERALL PASS (414/414, 30/30, 111/111, 88/88, 14/14)
python -X utf8 tools\gameplay\p07_validate.py ... --audit-corpus / --self-reference -> PASS (414 vectors, 60 runners, 30 units, canonical_sha256 41d5367e…)
python -X utf8 tools\gameplay\gen_scoring_data.py --check          -> up to date (45ebc740…)
python -X utf8 tools\gameplay\gen_scoring_recovered_data.py --check -> up to date (0d4a4b27…)
build-a43\bin\dg_gameplay_session_trace.exe full_round -> 559 entries, hash f142f4eacaa64e57, sha256 7662038d…
python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --session-trace-hash f142f4eacaa64e57 -> 79/79 PASS
python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace build-a43\tests\playthrough\cli_out\trace.jsonl --session-trace-hash f142f4eacaa64e57 -> 79/79 PASS
python -X utf8 tools\ps4\release_gate\release_gate.py --root . --evidence-dir build-a43\gate-evidence-a900 --json-out build-a43\gate-verdict-a900.json --quiet -> rc 2 BLOCKED, 15 blockers
python -X utf8 tools\ci\release_truth_gate.py --root . --with-device-selftest --tree-label a900566a ... -> rc 3 PENDING 12/12
python -X utf8 tools\ps4\release_gate\verify_p30_release.py --reference-dir analysis\bundle_v2 ... -> rc 0 PASS 37/37
python -X utf8 tools\ci\check_wave5_no_placeholders.py --root . --strict ... -> rc 0 PASS 0 findings / 290 files
```

Evidence hashes (candidate tree, `C:\dgps4-a43\repo` on `agent-43/help-p95`):
`analysis/release_gate/p95_agent43_p86_conformance.json` and this report are
committed by the delivery command below; remote candidate/delivery state can be
confirmed with `git ls-remote --heads origin agent-43/help-p95 agent-2/p95`.

## Handoff / Next steps

1. Owner agent-2: adopt the p87 merge (`agent-1/help-p95` @ `5ad3c14a`,
   merge `534cdf28`) into `agent-2/p95` and push a new candidate SHA; p87 is
   required before any final gate rerun (p95 has no pass with p87 absent).
2. Refresh or restore the two goldens and the doc: regenerate
   `analysis/parity/p20_full_playthrough.trace.jsonl` from a verified fresh
   `dg_playthrough` trace (or fix save serialization so the committed 5752 B
   GameData record matches) and update `analysis/gameplay/r15_full_round_trace.txt`
   plus the hash table in `docs/gameplay/session_controller.md` to the
   candidate's actual 559-entry/`f142f4ea…`/`9e84f08d…` values.
3. Build the final single-file v2.1 PKG (321 extra) from a merged candidate
   that stages the 3 boot files (`blueprint_probe.json`, `title.json`,
   `video_inventory.json`) plus the uniform720 `prepared_movies_manifest.json`
   (`4525faa9…`), publish it as a release asset, and record its sha256/size.
4. Re-run the exact final gate on the published final package with fresh
   evidence (`analysis/release_gate/final`), fixing the stale p85 signoff pin
   (`636bcce1…` vs current `f40e13b3…`), then rerun on PS4 console to obtain
   real hardware logs proving the boot crash is fixed (0/12 console gates are
   PASS today; synthetic host tests cannot substitute).
5. Only when `release_gate.py` exits 0 with `RELEASE_READY` should
   `reports/tasks/p95.md` / p95 final verdict claim readiness; otherwise keep
   the truthful BLOCKED status.
