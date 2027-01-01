# par13 (helper agent-35) — Round 1 P13-D blocker closure vs original + Round 2 P13-E fresh download, mirror byte-identity & release-asset verification

Agent: agent-35 (helper; round 1 = row P13-D, round 2 = row P13-E of `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`)
Branch: `agent-35/help-par13`
Candidate pins audited (round 1, P13-D): `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`,
`origin/agent-51/p93` @ `d8d0a25f634d0058f6997891dc3a73ffde1f6945`,
`origin/agent-17/help-p95`, `origin/agent-17/help-p93`, `origin/agent-12/help-p93`.
Candidate pins audited (round 2, P13-E, run 2027-01-01 03:59:57–04:02:44 UTC): `origin/agent-2/p95` @
`a520f1f10b4615923f5560f90e2937974afea171`, `origin/agent-51/p93` @ `d8d0a25f…`,
tag `ps4-fake-pkg-v2.1` = `35e15deebadc136b9ad76ed51be3d407c6d2afa2`, owner par13 report
`origin/agent-19/par13` @ `a8f17d36`, helper P13-A `origin/agent-33/help-par13` @ `e0a65128` (round 1)
and @ `662a7461` (round 2, 03:48:08 UTC).
Original cache: `C:\dgps4-cache\original` (round 2 re-fetched fresh with `python bin\ps4-fetch.py ensure`).

> Round 2 (P13-E) is appended at the bottom under **"Round 2 — P13-E"**. Round 1
> (P13-D) content below is unchanged. Round 2 verdict: **P13-E PASS** for the
> official link + both mirrors (byte-identical `c1d9a22a…`), GitHub release
> assets and original pins; one new **OPEN release-truth mismatch E-M1**
> (retracted link `3riUYlij` is still live and serves the rejected bad-ELF PKG
> `14681c9e…`), plus two owner-report ledger nits E-M2/E-M3. Overall par13
> remains **NOT RELEASE_READY** (owner gates BLOCKED, 0/12 console PENDING).

## Summary

**Truthful verdict: BLOCKED / NOT RELEASE_READY — the prior blocker closures are
NOT backed by original-vs-port comparison evidence.**

P13-D asks whether the closures claimed for the release blockers (p85 15-blocker
ledger, p95 refreshed release gate, p93 closure ledger) are backed by real
comparison of the port against the original game, or only by packaging, tree
presence, static scans, gate runs and documentation reconciliation. I re-ran every
available original-side and gate-side check myself on the candidate worktree,
audited every closure artifact, and classified each blocker.

- **0 of 15 prior p85 blockers** are closed on the strength of a passing
  original-vs-port comparison. Independent classification: **5 CLOSED** (B04
  parity tooling, B05 placeholder scan, B06 p28 report, B08 p28 sources present,
  B09 runtime_engine + host build/tests), **8 PARTIAL**, **2 OPEN** (B02/B12 =
  console hardware). Agent-17's p95 closure file claimed 6 CLOSED
  (`B01,B04,B05,B06,B08,B09`), 7 PARTIAL, 2 OPEN; I downgrade **B01** to PARTIAL
  because the canonical PKG evidence is not on the p95 owner tip, the live gate
  still blocks `release_artifacts`, and the release tag does not descend from
  the declared source. None of agent-17's CLOSED blockers is an original
  comparison: they are tooling, scan, report presence, tree presence and host
  build/test evidence.
- **Refreshed p95 release gate rerun: BLOCKED (exit 2), 19 blockers, 14
  components (5 PASS / 4 FAIL / 5 BLOCKED), 0/12 console gates PASS (12
  PENDING), 0 components backed by original-vs-port comparison.**
- **The real original-vs-port comparisons that do exist are either provenance
  or failing parity:**
  1. `tools/gameplay/p95_agent1_original_crossreview.py` (real original exe
     reads + cooked/dossier/data-repro comparison) rerun: **PASS, 14 PASS / 2
     WARN / 0 FAIL**. The 2 WARNs are genuine gameplay-logic wiring gaps vs
     recovered original logic (levels 2–5 unreachable / `PayFamRuleChangeCost`
     never called; reroll cost multiplier layer / `price_scale` never written
     and native `+0x39c` writer unproven).
  2. `tools/ps4/p93/agent17/compare_original_game.py` (original movie inputs
     table/hash provenance + optimized outputs invariants) rerun:
     **AGENT17_ORIGINAL_COMPARE_PASS 21/21**, 85/85 originals, 484,012,981 B,
     uniform720 manifest sha `370f53cf…` in=85/85 out=85/85 pack_digest
     `a670e0887376326a4…`. This proves input provenance and transcode
     invariants, **not** decoded playback or rendered frames vs original.
  3. `tools/parity_audit/p89_port_compare.py` against a freshly built
     `dg_runtime.exe` rerun: **ORIGINAL_PARITY_GAP** — exact-profile diffs
     **0/6 pass**, runtime-profile diffs **0/6 pass**, semantic matches
     **0/6**, port screenshots **0 vs 66 original curated shots**, port replays
     reach only `boot/title/gameplay`, 8 original screens missing
     (`bar_round, cutscene, load, menu, pause, result, search, settings`),
     `render_backend=null`, `assets_status=none`, `audio_missing_assets=2`,
     p02 probe truncated to 300,000 ms vs 3,532,767 ms original capture.
- **Static no-placeholder PASS is not release-safe:** strict rerun is rc=0 with
  0 findings across 292 files, but rule `W5-VIDEO-DECODE-STUB-FALLBACK` only
  greps literal stub identifiers and is blind to `DG_VIDEO_ENABLE_OPENH264=OFF`
  (CMake default OFF), which is what the canonical ELF `a1b86d9f…` was built
  with (p93 GAP-1: `WelsCreateDecoder` tokens 0, null decode hook).
- **Fresh clean host build + CTest are real:** 658 build steps, **198/198 CTest
  PASS** on `2c594d42`. These are engineering evidence only, not parity.
- **Truth gate rerun:** exit 3, 12/12 documented PENDING, 0 verified PASS, 0
  truth errors. No console hardware exists in the fleet; no hardware PASS is
  claimed anywhere in this report.
- Owner-tip truthfulness findings worth acting on: p95 `final_verdict.json` is
  still the stale p85 verdict; p95 report promises an absent gate-results
  section; p95 tip carries stale p93 artifact metadata (withdrawn ELF
  `be81fbd2` / split `50899a05`); the p95 refresh ran the parity gate with
  `dg_runtime_app_tests.exe` instead of `dg_runtime.exe` (reproduced as M1).

## Findings

### 1. Definition used for "backed by original-vs-port comparison"

A blocker closure counts as original-backed only if it cites a passing
comparison of **port runtime output/behavior** against **the original shipping
game** (`C:\dgps4-cache\original`: exe
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; original
cooked assets/captures). Packaging verification, tree presence, static scans,
host builds/tests, documentation reconciliation, hash-integrity gates and
console-PENDING status are **not** original-vs-port comparison evidence.

### 2. Prior p85 blockers (B01–B15) — closure matrix

Full machine-readable matrix:
`reports/evidence/par13/agent35/blocker_closure_vs_original_matrix.json`
(30/30 audit checks passed). Summary of classification (my verdict vs agent-17
claim):

| ID | Component | Agent-17 claim | My status | Closure type | Original-comparison backed |
| --- | --- | --- | --- | --- | --- |
| P85-B01 | release_artifacts | CLOSED | PARTIAL | packaging/artifact | PARTIAL media provenance only |
| P85-B02 | release_artifacts | OPEN | OPEN | hardware evidence | NONE |
| P85-B03 | parity_original | PARTIAL | PARTIAL | parity attempt | PARTIAL corpus, port match fails (0/6) |
| P85-B04 | parity_original | CLOSED | CLOSED | tooling/enabler | NONE |
| P85-B05 | no_placeholder | CLOSED | CLOSED | static scan/gate | NONE (scan blind to OPENH264=OFF) |
| P85-B06 | p28_runtime | CLOSED | CLOSED | report/tree presence | NONE |
| P85-B07 | p28_runtime | PARTIAL | PARTIAL | source wiring/gate | NONE |
| P85-B08 | p28_runtime | CLOSED | CLOSED | tree presence | NONE |
| P85-B09 | p28_runtime | CLOSED | CLOSED | tree presence + host tests | NONE |
| P85-B10 | p30_release | PARTIAL | PARTIAL | packaging/artifact | PARTIAL media provenance only |
| P85-B11 | p30_release | PARTIAL | PARTIAL | tooling/packaging | NONE |
| P85-B12 | docs_claims | OPEN | OPEN | hardware evidence | NONE |
| P85-B13 | docs_claims | PARTIAL | PARTIAL | docs reconciliation | NONE |
| P85-B14 | docs_claims | PARTIAL | PARTIAL | docs reconciliation | NONE |
| P85-B15 | docs_claims | PARTIAL | PARTIAL | parity attempt | FAILED original parity demonstrated |

Key evidence per CLOSED/PARTIAL row:

- **B01 (PARTIAL):** Canonical single-file PKG v2.1 evidence exists on
  `origin/agent-51/p93` @ `d8d0a25f`: `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg`,
  2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`, embedded
  ELF `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
  (8,561,560 B), eboot `38ff5b9e…`. But `origin/agent-2/p95` @ `2c594d42`
  still carries stale `reports/evidence/p93/{final_elf_build_info.json,
  verify_p30_release_v21_artifact.json,release_metadata/*}` pinning withdrawn
  split `50899a05` / bad ELF `be81fbd2`; the live p95 gate BLOCKS
  `release_artifacts` (published final-runtime PKG not re-verified in refresh,
  console 0/12); release tag `ps4-fake-pkg-v2.1` = `35e15dee` is not a
  descendant of declared source `5ad3c14a` (merge-base `a8fc9f2a`, 1,512 paths
  differ, tree lacks `tools/ps4/release_gate`).
- **B04 (CLOSED):** `tools/parity/run_parity.py` + `tools/parity/goldens/manifest.json`
  (sha `accc66b5…`, 9 entries: 3 original loaded-only + 6 synthetic) present;
  gate passes with correct binary. Tooling only.
- **B05 (CLOSED as scan, unsafe as release evidence):**
  `check_wave5_no_placeholders.py --strict` rc=0, PASS, 0 blockers / 0 warnings
  / 0 findings, 0/10 rules, 292 files scanned. Source inspection:
  `W5-VIDEO-DECODE-STUB-FALLBACK` patterns are only
  `ps4-decode-hook-stub`, `Ps4DecodeHookStub`, `ps4-decode-hook-unavailable`;
  it does not inspect `DG_VIDEO_ENABLE_OPENH264` (default OFF in
  `src/video/CMakeLists.txt`), the OFF message in `src/video/ps4_decode_hook.cpp`,
  or the `PS4 decode hook factory returned null` path in
  `src/runtime/video_service.cpp`. p93 GAP-1 confirms canonical ELF `a1b86d9f`
  has the null decode hook (`WelsCreateDecoder` tokens 0).
- **B06/B08/B09 (CLOSED):** `reports/tasks/p28.md` present;
  `src/ps4_app/runtime_engine.h/.cpp`, `docs/ps4/runtime_entry_v2.md`, recovered
  p28 runtime modules present; clean host Release build rc=0 and CTest 198/198
  PASS on `2c594d42`. Tree/report/build evidence only.
- **B07 (PARTIAL):** live gate `p28_runtime` BLOCKED:
  `ps4_entry.cpp` missing `console-commands-check`/`simulate-fatal` tokens. No
  original-vs-port runtime entry comparison exists.
- **B10/B11 (PARTIAL):** p30 release verifier/metadata exist and work on
  p93/p30 evidence (reference verify 37/37; p93 single-file verifier 160/160
  cited), but the refresh still reports `p30_release` BLOCKED (3 blockers),
  p30 tooling is not merged to main, tracked default manifest is stale, ELF is
  OPENH264=OFF, p16 delta `7fbce423` absent, tag provenance broken.
- **B03/B15 (PARTIAL):** original golden corpus is real and committed (3
  originals, 66 curated shots, all `gate=false` loaded-only), but the actual
  port-vs-original comparison fails (see §4) and only 6 synthetic gate vectors
  pass.
- **B12/B02 (OPEN):** 0/12 console gates PASS; no PS4 console in fleet.
- **B13/B14 (PARTIAL):** live gate `docs_claims` has 6 blockers (0/12 console,
  `WAVE5_NOT_ON_TREE` on audited `4bf6eac`, `OPEN_GAPS_ON_MAIN` 66 items / 11
  partial subsystems, `HARDWARE_PENDING`, parity criterion unmet, doc audit
  `wave5_deliverables_merged_on_tree=false`); `verify_p29.py` rerun rc=1 FAIL
  with 3 stale doc lines (`release_signoff.md:57,78`,
  `runtime_constraints.md:10`) and `STALE-16` pending.

### 3. Refreshed p95 release gate — 14 components, 19 blockers

Independent rerun on candidate worktree `2c594d42` (dirty=false):
`release_gate.py` exit 2, verdict **BLOCKED**, 14 components:
PASS 5 (`evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`,
`signoff_truth`, `release_pipeline`), FAIL 4 (`host_build_tests`,
`p29_device_markers`, `p31_hardware_attempt`, `p34_performance`), BLOCKED 5
(`release_artifacts` 2, `parity_original` 2, `p28_runtime` 1, `p30_release` 3,
`docs_claims` 6). The 19 blocker texts match the committed refreshed
`analysis/release_gate/final/components.json` (sha
`4fda8ec01d2bcc67fb05ee389cc424e3697c50c413671c05198f917caacef120`) as a
multiset. **None of the 5 PASS components is an original-vs-port comparison.**

### 4. Actual original-vs-port comparison state

- **p89 port compare rerun** (fresh `dg_runtime.exe`, 4,442,516 B, sha
  `42d75e571851d35ee5203bd1ee1348d4ecfb721d98ebe19c34dbf7041dfbf42a`):
  verdict `ORIGINAL_PARITY_GAP`; 2 port replays (60 records each) vs 3
  source=original goldens; exact diffs 0/6 pass, runtime diffs 0/6 pass,
  semantic 0/6; screenshots 0 vs original 66; screens observed
  `boot,title,gameplay`; missing `bar_round,cutscene,load,menu,pause,result,search,settings`;
  `render_backend=null`, `assets_status=none`, `audio_missing_assets=2`;
  replay tick cap 1,000,000 truncates `p02.full_flow` (300,000 ms probe vs
  3,532,767 ms capture). Output is byte-identical in verdict/summary to
  committed `analysis/parity/p89_port_vs_original.json` (sha `0cbb0cdf…`).
- **p95 agent-1 original exe/cooked crossreview rerun** (judged against real
  original exe + candidate cooked/dossier/data-repro data): PASS 14 / WARN 2 /
  FAIL 0. Real exe reads: identity `9c657b78…`, 8/8 real-body sha256 pins,
  5/5 entry16 pins, CDO reroll base `0x144de68a8` bytes
  `c743500a000000`; cooked fam 19/19, main rule/levels 0 issues, data pins
  0 diffs, compile semantics 0 diffs, 8/8 recovered session call sites.
  **WARN 1** `code.level_advance_and_rule_change_cost_wiring`:
  `ctx.game_level_index` writes in session = 0 (stays 1; levels 2–5 reroll
  bases/skill tables/alcohol caps/level-5 modifiers unreachable;
  `check_level_advance` calls 0; `PayFamRuleChangeCost` calls 0; only text
  mention at `main_game_session.cpp:1375`). **WARN 2**
  `code.reroll_cost_rule_multiplier_layer`: `handle_reroll` stacks
  `fam_session_spend_cost(MultiplyCostCoin)` after native `GetRerollCost`;
  `ctx.price_scale` never written (stays 1.0), native writer of `+0x39c`
  unproven, composition differs by intermediate floor; other callers see
  unscaled costs. These are real original-logic wiring mismatches, not tracked
  as release-gate blockers.
- **Agent-17 original media compare rerun:** PASS 21/21; 85/85 original movies
  (484,012,981 B) match `video_inventory` and the uniform720 manifest sha
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B)
  inputs 85/85, outputs 85/85 transcode invariants, pack_digest
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`, boot pins
  `f65d1295…` (blueprint_probe), `f393fbe3…` (title), `a706f8b9…`
  (video_inventory), boot logos mapped to original logo movies. Limitation:
  outputs are only checked for 1280x720 High@L4.0/frame/duration/pack-digest
  invariants, not decoded frames or audio against the original.
- **Original corpus check:** `tools/parity/import_original_capture.py check`
  rc=0 PASS: 3 originals byte-exact — `p02.full_flow` (178 records, 32 shots,
  sha `703e8191…`), `p49.boot_title` (32 records, 13 shots, sha `9a75b14c…`),
  `p49.late_flow` (106 records, 21 shots, sha `48f97e1d…`); all `gate=false`
  reference-only. `analysis/rev/captures` has `trace.jsonl` sha `333aebf1…` +
  32 PNGs + `env.json` + `golden_manifest.json`.
- **p93 host closure cited (not independent):**
  `closure_a44.json` 50/50 PASS on extracted package uroot (18 UI screens, 126
  scripts, 85 movies, boot→title ticks=2482), negative control
  `closure_negctl_missing3.json` 14/20 with `AssetMissing Boot.umap`,
  `staging_boot_cases.json` missing-pin failures. This is host asset-load /
  crash-fix closure only; renders are self-hashed (fnv1a64) with no comparison
  to original screenshots.
- **Prior season context:** my earlier `par02` audit (`agent-35/help-par02` @
  `5362beff`) found the recovered EventScript VM not wired into production
  (legacy ScriptVm in use) — another known original-logic gap not closed by
  any p85 blocker.

### 5. p93 residual gaps / closure ledger (open rows)

From `reports/evidence/p93/agent27/closure_ledger_a44_c1d9a22a.json`
(generated 2027-01-01T00:45:31Z) and `reports/tasks/p93.md`:

- **GAP-1 OPEN:** final ELF `a1b86d9f` built with `DG_VIDEO_ENABLE_OPENH264=OFF`;
  runtime movie decode returns stub/null hook; ON variant not adopted.
- **GAP-2 OPEN:** p16 post-closure delta `7fbce423` (U10 overflow fix per exe
  `0x144e08170`, U11/U18/U19 search rules; `search_native_rules.{h,cpp}`) is
  absent from canonical source `5ad3c14a`.
- **REL-3/REL-4/REL-5 OPEN in ledger:** stale p93 release evidence on owner
  branch (`be81fbd2`/`50899a05`), live fresh-download JSON not committed in
  ledger window, tag + p93 report not on main.
- **CR-4 OPEN:** console verification pending (`console_evidence=[]`).
- **Repo default manifest stale:** both `origin/agent-2/p95` and
  `origin/agent-51/p93` track `analysis/video/prepared_movies_manifest.json`
  = 165,744 B, sha
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, policy
  `action`; canonical shipped uniform720 manifest (370f53cf, 292,017 B) exists
  only in package payload and on helper branch `origin/agent-12/help-p93`. A
  rebuild from either release tip would embed the stale manifest.

### 6. Mismatches / bugs found in candidate evidence (M1–M8)

Full text with evidence/fix in the matrix JSON `mismatches_bugs`.

- **M1 (HIGH)** p95 refresh ran parity gate with test binary
  `dg_runtime_app_tests.exe` instead of `dg_runtime.exe` (`refresh_run_agent4.json`
  step `parity_gate` argv; `parity_gate_agent4.json` host_smoke error
  `dg_runtime did not write the requested trace file`, ticks 24, rc 1).
  Reproduced exactly with negative-control run on `dg_runtime_app_tests.exe`;
  with freshly built `dg_runtime.exe` the gate exits 0 PASS twice
  (host-smoke PASS ticks=24 records=41 sha
  `dd7b82dbc982e3cdc775896b5d1a6b2750782122061dd6e9ce145c1924d5575d`
  deterministic=true). `parity_original` stays BLOCKED by ORIGINAL_PARITY_GAP.
- **M2 (HIGH)** `analysis/release_gate/final_verdict.json` on p95 tip is the
  stale p85 verdict: sha
  `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`,
  schema `dgps4.p85.release-gate-verdict.v1`, generated 2026-12-30T15:41:38Z,
  tree head `df88f5dd…` branch `agent-2/p85`, 15 blockers — contradicting
  refreshed `components.json` (sha `4fda8ec0…`, generated
  2027-01-01T01:17:33Z, tree `4bf6eace…`, 13 components / 19 blockers) and my
  live rerun (14 components / 19 blockers on `2c594d42`). `reports/tasks/p95.md`
  claims the verdict was refreshed and promises a gate-results section that is
  not present (headings: Summary, Findings, Changes, Verification, Handoff /
  Next steps).
- **M3 (HIGH)** p95 owner tip carries stale p93 artifact evidence: on `2c594d42`
  `reports/evidence/p93/verify_p30_release_v21_artifact.json` contains
  `be81fbd2` ×5 / `50899a05` ×22 and no `c1d9a22a`/`a1b86d9f`;
  `final_elf_build_info.json` pins ELF `be81fbd2`; release_metadata
  build-info/release-manifest/SHA256SUMS pin `50899a05`/`be81fbd2`;
  `reports/tasks/p93.md` and `final_delivery.json` absent. Canonical p93 tip
  `d8d0a25f` has `verify_p30_release_v21_artifact.json` sha `624cb67f…` 160/160
  PASS, build-info.txt sha `2f973fc0…`, release-manifest sha `73240031…`,
  SHA256SUMS sha `ff70bcb4…`, p93.md present.
- **M4 (HIGH)** Strict no-placeholder PASS misses `DG_VIDEO_ENABLE_OPENH264=OFF`
  null decode hook in the shipped ELF (see B05/GAP-1).
- **M5 (HIGH)** Two original-logic WARNs in the agent-1 crossreview are real
  gameplay wiring gaps (levels 2–5 / rule-change cost; reroll cost multiplier /
  price_scale) and are not release-gate blockers.
- **M6 (BLOCKER)** Original-vs-port parity gap: 0/6 exact, 0/6 runtime, 0/6
  semantic, 0 port screenshots vs 66 original, 8 screens missing,
  `render_backend=null`, `audio_missing_assets=2`, tick cap truncation.
- **M7 (MEDIUM)** Media provenance 85/85 is real but not gameplay/video
  playback parity; canonical uniform720 manifest is not on either release tip
  (tracked default stale `1df0c144`).
- **M8 (MEDIUM)** Independent reruns: clean host build rc=0 658 steps, CTest
  198/198 PASS; p34 Python 46/47 (FAIL
  `test_source_hash_matches_current_source`: committed `80db1c7b…` vs current
  `7179a4b9…`); `verify_p29.py` rc=1 FAIL; truth gate rc=3 12/12 PENDING 0
  errors; placeholders rc=0 PASS.

## Changes

- Added reproducible audit tool:
  `tools/ps4/par13/agent35/audit_blocker_closure_vs_original.py` — ingests the
  candidate worktree (or the committed `candidate_facts_snapshot.json`) plus
  the 8 rerun evidence JSONs, extracts live candidate facts (hashes, tokens,
  source wiring counts, CMake option, scanner patterns), runs 30 audit checks,
  and emits the structured closure matrix JSON/Markdown. Exit 0 when checks
  pass; `--fail-on-blocked` returns 2 for a blocked verdict.
- Added evidence under `reports/evidence/par13/agent35/`:
  - `rerun_original_crossreview_agent1.json`
  - `rerun_original_compare_agent17.json`
  - `rerun_p89_port_compare.json`
  - `rerun_parity_gate.json` + `rerun_parity_gate_wrongbin_negative_control.json`
  - `rerun_release_gate.json`
  - `rerun_truth_gate.json`
  - `rerun_placeholders.json`
  - `candidate_facts_snapshot.json`
  - `cited_evidence_manifest.json` (34 cited files across refs, sha256s)
  - `blocker_closure_vs_original_matrix.json` + `.md`
- No changes to the candidate tree (`C:\dgps4-a35\work\par13d\cand-p95` is a
  clean detached worktree at `2c594d42`); no original game binaries/media
  committed; no edits to `bin/**`, `.agent/**`, `TASK.md`, `board/tasks.json`
  or other agents' reports.

## Verification

All commands were run on this RDP (Windows, Python 3.12.10). Evidence hashes
are sha256 of the committed files under `reports/evidence/par13/agent35/`:

| Evidence file | Bytes | sha256 |
| --- | --- | --- |
| rerun_original_crossreview_agent1.json | 6124 | `11c9fa0bb127cf2094dc3addd384d83a4f161ad554bd4e655231318ec72c43ab` |
| rerun_original_compare_agent17.json | 10855 | `c8481e83678fba44a30ff1a1e9240de613d8487057960c442733530ee70d662e` |
| rerun_p89_port_compare.json | 32742 | `74c8d9b145bd87fea9dc9f119b80f2a4465679192dcf68eaf7a000f4fd05157c` |
| rerun_parity_gate.json | 14155 | `391d5b3f20b0bdcf8267c7f6656e9452e08625a6dd1f658a59b65d1cce94062e` |
| rerun_parity_gate_wrongbin_negative_control.json | 11096 | `4df624e2fa46c2ae8feba14e6f9337810eef8cab6189a85206e598eee2c69f30` |
| rerun_release_gate.json | 49790 | `f73024e18c30b1ed55818269c919f8e68eba04b392a663426b14ab41ea1db994` |
| rerun_truth_gate.json | 12116 | `81f7f6dbab11845c0713dcc6f8856c8de7d2ff398020b69c6ce52cd5dad371cf` |
| rerun_placeholders.json | 3497 | `a0d6cbb85f6409db9b3d408eb8ffcb41b2fc9f5385331f1ebc86d7914dcbbf52` |
| candidate_facts_snapshot.json | 20542 | `e765e45363edcba1bc9ed7bc086cbde1c2a8f7768301ae1cd31c515f7f3a33eb` |
| cited_evidence_manifest.json | 8809 | `03b25fafa60c68ff5815e5e31626524a2835edcdcedb8f628535977fafcc7569` |
| blocker_closure_vs_original_matrix.json | 58873 | `20d1dae5036bbf5e7d0b49483c05260de04cb1ea2ef18911d79ab351d9bf4e09` |
| blocker_closure_vs_original_matrix.md | 19109 | `73424daa70d2e23229ba3fbdb610035e1c3cdf9111ebede6ef06f37e8803d4f4` |

Commands and observed outputs:

1. **Clean host Release build + CTest** (in `cand-p95`, Release, C++20, Ninja):
   `pwsh -NoProfile -File scripts\build_host.ps1 -Clean -Config Release -CxxStandard 20 -Generator Ninja -BuildDir C:\dgps4-a35\work\par13d\build-host`
   → `BUILD_EXIT=0`; build completed 658 steps; `100% tests passed, 0 tests
   failed out of 198` (Total Test time 67.70 s); binaries include
   `work\par13d\build-host\bin\dg_runtime.exe` (4,442,516 B, sha256
   `42d75e571851d35ee5203bd1ee1348d4ecfb721d98ebe19c34dbf7041dfbf42a`).
2. **Original exe identity:** `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
   151,393,064 B, sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; original
   content has Paks only (no loose mp4s).
3. **Original exe/cooked crossreview:** `python tools\gameplay\p95_agent1_original_crossreview.py --root . --exe <original exe> --json-out <out>`
   → rc 0, verdict PASS, counts `{"fail":0,"pass":14,"total":16,"warn":2}`.
4. **Original movie provenance compare:** `python compare_original_game.py --repo-root <cand-p95> --original-hashes <agent-22 table> --uniform720-manifest <agent-12 uniform720 manifest> --boot-config <cand-p95 boot_config.json> --out <out>`
   → rc 0, `AGENT17_ORIGINAL_COMPARE_PASS checks=21/21 originals=85 bytes=484012981 uniform720 in=85/85 out=85/85 pack_digest=a670e0887376326a`.
5. **p89 port compare rerun:** `python tools\parity_audit\p89_port_compare.py --repo-root . --host-binary C:\dgps4-a35\work\par13d\build-host\bin\dg_runtime.exe --replays-dir ... --traces-dir ... --out ...`
   → rc 0, verdict `ORIGINAL_PARITY_GAP`, exact 0/6, runtime 0/6, semantic 0/6,
   0 port screenshots vs 66 original, 8 missing screens, tick cap note.
6. **Parity gate (correct binary):** `python tools\parity\run_parity.py gate --manifest tools/parity/goldens/manifest.json --repo-root . --host-binary C:\dgps4-a35\work\par13d\build-host\bin\dg_runtime.exe --host-smoke --require-original --report <out>`
   → rc 0 `PARITY GATE PASS`, manifest sha `accc66b5…`, 9 entries (6 gate
   passed, 3 original loaded-only `gate=false`, 6 synthetic), coverage_ok=True,
   host-smoke PASS ticks=24 records=41 sha `dd7b82db…` deterministic=True.
   **Negative control** with
   `C:\dgps4-a35\work\par13d\build-host\bin\dg_runtime_app_tests.exe` → rc 1
   `PARITY GATE FAIL`, host-smoke FAIL ticks=24
   `error="dg_runtime did not write the requested trace file"` (matches
   committed `parity_gate_agent4.json`).
7. **Release gate rerun:** `python tools\ps4\release_gate\release_gate.py --root . --evidence-dir analysis/release_gate/final --json-out <out>`
   → exit 2 `BLOCKED`, tree head `2c594d42…` dirty=false, 14 components
   (5 PASS/4 FAIL/5 BLOCKED), 19 blockers (multiset equal to refreshed
   committed components.json), console gates 0 pass/12 pending/0 fail.
8. **Truth gate rerun:** `python tools\ci\release_truth_gate.py --root . --with-device-selftest --tree-label par13d-rerun --out <out>`
   → exit 3, verdict status `pending`, `PENDING: 12 gate(s) documented PENDING,
   0 verified PASS; truthful, not release-signed-off`, truth_error_count 0,
   release_ready false, release_signed_off false.
9. **Strict placeholder scan rerun:** `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out <out>`
   → exit 0, PASS, blockers 0, warnings 0, findings 0, rules_triggered 0/10,
   files_scanned 292.
10. **Import original capture check:** `python tools\parity\import_original_capture.py check`
    → exit 0 RESULT PASS, 3 originals verified (178/32/106 records, hashes
    above).
11. **p34 Python tests:** `python -m unittest discover -s tests\ps4 -p "test_p34_*.py"`
    → exit 1, Ran 47 tests, FAILED (failures=1):
    `test_source_hash_matches_current_source` `80db1c7b…` ≠ `7179a4b9…` in
    `tests/ps4/test_p34_ps4_build_evidence.py:186`.
12. **p29 verifier:** `python tools\ps4\release_gate\verify_p29.py --ref HEAD`
    → exit 1: PASS 5 / FAIL 1 (`docs_stale_contract`: STALE-10
    `release_signoff.md:78`, STALE-11 `release_signoff.md:57`, STALE-13
    `runtime_constraints.md:10`, STALE-16 pending; selftests 2 pass/2 skip).
13. **P13-D audit tool:** `python tools\ps4\par13\agent35\audit_blocker_closure_vs_original.py --evidence-dir reports\evidence\par13\agent35 --candidate-root C:\dgps4-a35\work\par13d\cand-p95 --out reports\evidence\par13\agent35\blocker_closure_vs_original_matrix.json --md-out reports\evidence\par13\agent35\blocker_closure_vs_original_matrix.md`
    → exit 0; verdict `BLOCKED / NOT RELEASE_READY | NOT_BACKED_BY_ORIGINAL_COMPARISON`;
    p85 `{'total': 15, 'CLOSED': 5, 'PARTIAL': 8, 'OPEN': 2,
    'closed_claims_original_backed': 0,
    'closed_claims_passing_original_comparison': 0}`; checks 30/30 passed.
    Offline rerun (snapshot only, no candidate worktree) → exit 0, same verdict,
    checks 30/30.

No PS4 hardware exists in the fleet: every console gate is PENDING, and no
hardware PASS is claimed.

## Handoff / Next steps

Ordered, concrete fixes (owner agent-19 / agent-2 / agent-51 / integrators):

1. **Merge p93 final `d8d0a25f` into the p95/owner candidate** (canonical PKG
   `c1d9a22a…`, ELF `a1b86d9f…`, p93.md, final_delivery.json, canonical
   release_metadata) and drop stale `be81fbd2`/`50899a05` metadata from the
   owner tip; re-run `release_gate.py` on that exact merged tree.
2. **Refresh p95 truth artifacts:** replace `analysis/release_gate/final_verdict.json`
   with the live rerun output for the actual tip, add the promised gate-results
   section (commands, exit codes, 19-blocker table) to `reports/tasks/p95.md`,
   and pass `dg_runtime.exe` (not `dg_runtime_app_tests.exe`) to the parity
   gate step in the refresh script.
3. **Close p89 original parity gap (M6):** build a `dg_runtime` parity
   trace/screenshot emitter using a real render/audio backend, cover
   `menu/bar_round/search/result/load/settings/pause/cutscene`, raise/remove the
   1,000,000 tick cap for `p02.full_flow`, and iterate diffs against the 3
   committed original goldens (66 shots) until real gateable entries pass.
4. **Fix the two original-logic WARNs (M5):** wire recovered level-advance and
   `PayFamRuleChangeCost` into `main_game_session`/playthrough per p87/scoring
   call sites; prove `priceScale(+0x39c)` writer in the original exe and use
   exact composition instead of the layered `MultiplyCostCoin`.
5. **Video decode + manifest + delta:** ship an `OPENH264=ON` ELF (or
   explicitly scope out video) after fresh verification; commit the canonical
   uniform720 manifest `370f53cf…` (292,017 B) as tracked default on the release
   branch; merge p16 delta `7fbce423` (`search_native_rules`).
6. **Release provenance:** move `ps4-fake-pkg-v2.1` to a descendant of declared
   source `5ad3c14a` (or publish a new verified tag), re-verify the published
   single-file PKG live (download + p30 verifier 160/160), and record the
   result.
7. **Engineering gate failures:** refresh p34 evidence source hash, fix stale
   p29 doc lines, resolve `p31_added_tests` 300 s timeout, and fix the 6
   `validate_repo --quick` failures listed in the release gate.
8. **Console:** run the canonical PKG on physical PS4 hardware and capture the
   12 gate evidence artifacts; until then keep 12/12 PENDING and release
   BLOCKED.

Re-run the audit after fixes with:

```powershell
python tools\ps4\par13\agent35\audit_blocker_closure_vs_original.py `
  --evidence-dir reports\evidence\par13\agent35 `
  --candidate-root <new-candidate-worktree>
```

---

# Round 2 — P13-E: fresh download, mirror byte-identity, withdrawn-link liveness, GitHub release asset & original-pin verification

Agent-35 (helper, round 2, dispatched 2027-01-01 after par13 was already marked
`done` by owner agent-19 @ `a8f17d36`). Row **P13-E** = *fresh download &
mirror verification* (plus release-asset truth and the original-vs-port pin
cross-check). Round 1 P13-D is above and unchanged. All work is on
`agent-35/help-par13` on top of `53576168`.

## Round 2 Summary

**Verdict: P13-E PASS for delivery integrity; one new OPEN release-truth
mismatch (E-M1); overall par13 remains NOT RELEASE_READY.**

I independently re-ran the complete P13-E row with my own downloader (not the
owner's or agent-38's `verify_delivery_download.py`), from a fresh guest gofile
session and a freshly re-fetched `C:\dgps4-cache\original`:

- **All three distribution links serve the exact canonical single-file PKG.**
  Fresh full-byte downloads of official `mIkbc6ge` and both mirrors
  `shdjU7So` (agent-25) and `bIQhZEZ8` (agent-38) are **byte-identical**:
  2,784,952,320 B, sha256
  `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755`,
  md5 `2ff15c6578807a96f54cb398f18ca41a`, magic `7f434e54`, each in 16.4–17.1 s.
  This closes the owner report's "mirrors metadata-only (not re-downloaded)"
  limitation with full-byte evidence (agent-33 round 2 `662a7461` independently
  closed the same limitation with a different downloader).
- **Interim crash package `izfkEH6A`:** fresh download is byte-identical to the
  user-reported crashing package — 2,783,248,384 B, sha256
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`,
  md5 `b969116a7c79717b5c768f4bb501d628`, magic `7f434e54`, 16.63 s. The
  download is valid; the **payload is rejected** (agent-33 P13-A: 13 pin
  failures, `PASS_WITH_CAVEATS`-style `MISMATCH_REJECTED`).
- **E-M1 (NEW, OPEN, release-truth): the retracted/withdrawn upload
  `https://gofile.io/d/3riUYlij` is still live and downloadable** and serves the
  rejected bad-ELF PKG sha256
  `14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82`,
  2,784,821,248 B (131,072 B smaller than canonical), md5
  `068c5fb7a6d4ea13e96bf32caa93220a`, magic `7f434e54`. That hash matches the
  p95 owner README (`analysis/release_gate/p95_owner/README.md:43-44`) and p93
  report (`reports/tasks/p93.md:275`) description of the rejected a50 upload
  ("host-mangled ELF `be81fbd2…` with `C:/Program Files/Git/app0/assets/shaders`").
  Both reports say retracted / "do not distribute", but the share page still
  resolves and transfers the wrong PKG. It is not the canonical artifact and is
  not referenced as a delivery link anywhere, but leaving a retracted bad
  package publicly downloadable is a live release-truth/distribution risk;
  owner/uploader (a50) should delete the gofile content and re-probe until
  404/removed.
- **GitHub release `ps4-fake-pkg-v2.1` fresh verification:** API returns **8
  assets** (not 9; see E-M2), all 8 fresh downloads match both the GitHub API
  `digest` and API `size`; `SHA256SUMS.txt` 5/5 entries and
  `release-manifest.json` package + 3 file entries match fresh bytes; the 3
  committed p93 evidence copies differ from the GitHub assets only by CRLF/LF
  (normalized-equal, confirms owner N3 / E-M4).
- **`verify_p30_release.py` artifact mode rerun on the fresh canonical PKG:**
  curated 6-file dir (PKG + `package-report.json`, `build-info.txt`,
  `reproduce.sh`, `release-manifest.json`, `SHA256SUMS.txt`) → **PASS 160/160
  rc=0**; as-downloaded GitHub release dir (8 assets + PKG = 9 files) → **FAIL
  159/160 rc=1**, `release.dir.contents` extras =
  `final_delivery.json`, `live_release_verification_v21.json`,
  `verify_p30_release_v21_artifact.json` (confirms owner M6/E-M4).
- **Metadata claims re-confirmed on fresh assets:** `build-info.txt`
  `pkg_report_sha256` = canonical PKG sha `c1d9a22a…`, not
  `package-report.json` sha `acecfb6f…` (owner M4, E-M5); `reproduce.sh` has
  **636** `dgps4-a30` host-path occurrences, `repo_commit_at_build=5ad3c14a…`,
  `PS4_PACKAGE_MODE=full`, `PS4_SPLIT_RELEASE=0`, 313 `extra_file_at_build=`
  entries, 0 `C:/Program Files/Git` refs (owner M7).
- **Original-vs-port pins:** fresh `ps4-fetch.py ensure` original cache
  re-hashed: original exe 151,393,064 B
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`; original
  pak 592,471,391 B
  `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` — both
  match declared pins; tracked `origin/agent-2/p95:analysis/video/video_inventory.json`
  sha256 `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
  (matches p95 README pin `a706f8b9…`), its `source.pak.sha256` equals the
  original pak hash, 85 movies / 484,012,981 B.
- **Git provenance (confirms M7):** declared build source `5ad3c14a…` is
  **not** an ancestor of tag commit `35e15dee…` (the p93 artifact commit)
  nor of `origin/agent-51/p93` (`d8d0a25f`); tag is an ancestor of both p93 and
  p95 (`a520f1f1`).
- **Owner report nits:** E-M2 `reports/tasks/par13.md` line 80 says "GitHub
  release v2.1 assets: 9 files" and M6 (line 109) says "(9 assets)", while the
  API returns **8** assets and the owner's own verification line 131 says "the 8
  GitHub v2.1 assets + downloaded PKG" (9 = 8 GitHub assets + Gofile PKG). E-M3
  `reports/tasks/par13.md:19` says "agent-33 (P13-A): no agent-33/help-par13
  branch or report was pushed at cutoff" — stale/incorrect: origin branch
  exists with P13-A commit `e0a65128` timestamped `2027-01-01 03:24:12 +0000`,
  before owner commit `a8f17d36` at `03:25:35 +0000`, and now round 2
  `662a7461`.

Row/ledger status after round 2: **P13-E PASS**; new **E-M1 OPEN** (withdrawn
link live); confirmations of existing owner M4/M6/M7 and N3; nits E-M2/E-M3;
0/12 PS4 console gates remain PENDING/BLOCKED (no hardware; console boot of the
canonical PKG still unverified).

## Round 2 Changes

Added on top of `agent-35/help-par13` @ `53576168` (no candidate-tree edits; no
original binaries/media committed; no secrets/tokens/signed URLs committed):

- `tools/ps4/par13/agent35/verify_p13e_fresh_download.py` (29,958 B, sha256
  `60ab6b3760f160ea22ca88150c80ce99dd7952410f60d5c7d366f44f1fbccd18`) —
  stdlib end-to-end P13-E tool: fetches gofile `wt.obf.js`, runs the Node
  bridge, full-downloads the 5 codes (fresh transfer per code, Range-resume
  fallback, MD5/SHA-256/magic), fresh-downloads all GitHub v2.1 assets and
  verifies API digests + `SHA256SUMS` + `release-manifest.json` + committed p93
  evidence (CRLF-normalized), checks `build-info.txt`/`reproduce.sh` claims,
  re-hashes original exe/pak and p95 video_inventory (git blob + pak pin), checks
  git provenance, optionally reruns `verify_p30_release.py` artifact mode on the
  curated 6-file staging dir and the as-downloaded 9-file dir, writes sanitized
  evidence JSONs + summary, then deletes downloaded PKGs. Exit 0 iff all checks
  pass (44/44 in the committed run).
- `tools/ps4/par13/agent35/p13e_gofile_bridge.js` (4,402 B, sha256
  `d47f569911cb84d83a681fb5860c1a4148e74c01957b00db1447ff497e01ce7a`) — Node
  vm bridge that loads gofile's current `/js/wt.obf.js` to call `generateWT`
  and resolves share codes via `api.gofile.io` (guest account; token and signed
  links written only to the scratch runtime file, never to evidence).
- Evidence `reports/evidence/par13/agent35/round2_p13e/` (17 files, 119,208 B):
  `p13e_summary.json` (verdict/checks), `gofile_wt_script.json`,
  `gofile_metadata.json`, `download_{mIkbc6ge,shdjU7So,bIQhZEZ8,izfkEH6A,3riUYlij}.json`,
  `gh_release_fresh.json`, `release_consistency.json`,
  `release_meta_claims.json`, `verify_p30_release_rerun.json`,
  `verify_p30_curated_6_files.json`, `verify_p30_as_downloaded_9_files.json`,
  `original_pins_fresh.json`, `git_provenance.json`, `p13e_tool_run.log`.
- Updated this report (round 2 section only; round 1 P13-D content unchanged).

## Round 2 Verification

Command run on this RDP (Windows, Python 3.12.10, Node):

```powershell
python bin\ps4-fetch.py ensure    # refresh C:\dgps4-cache\original (107 files, SHA256 verified)
python tools\ps4\par13\agent35\verify_p13e_fresh_download.py `
  --work-dir C:\dgps4-a35\work\par13e\run2 `
  --evidence-dir C:\dgps4-a35\repo\reports\evidence\par13\agent35\round2_p13e `
  --repo C:\dgps4-a35\repo `
  --p95-worktree C:\dgps4-a35\work\par13e\wt-p95 `
  --original-dir C:\dgps4-cache\original
```

Observed: **exit 0, `P13E_SUMMARY verdict=PASS checks=44/44`**, evidence written
at `2027-01-01T04:02:44Z`; all 5 PKG downloads removed after hashing (one
leftover locked by AV was deleted manually afterward; `run2\dl` is empty). The
committed `p13e_tool_run.log` is the stdout/stderr of that run; the cleanup
warning for the AV-locked interim file appears in the log after the summary.

Fresh gofile metadata (probed `2027-01-01T03:59:57Z`, `wt.obf.js` 46,751 B
sha256 `a072169f1ff39b1121c54f5b9b93aa3818ee57c08bbcadab1168d00640fe0691`
— script is served dynamically and changed across runs; only the run hash is
recorded):

| Code | Role | Folder / file id | Server | File name | Advertised & observed bytes / md5 |
| --- | --- | --- | --- | --- | --- |
| `mIkbc6ge` | official final | `a5b9843e-b779-4745-a24a-d22c8471d248` / `e0e540b3-c54d-4588-8dbd-55a3aa9aa773` | store-eu-par-22 | IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 2,784,952,320 / `2ff15c65…` |
| `shdjU7So` | mirror agent-25 | `fef32021-6e76-4114-ae69-c6a96e2da61b` / `f57a35be-86df-45b7-ac72-e65309bafde8` | store-eu-par-22 | IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 2,784,952,320 / `2ff15c65…` |
| `bIQhZEZ8` | mirror agent-38 | `abf20562-1edf-4d12-8b11-168ac58c6322` / `119d3ec0-dd6d-4ffd-b2ec-b0240d536818` | store-eu-par-22 | IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 2,784,952,320 / `2ff15c65…` |
| `izfkEH6A` | interim TEST-ONLY | `d2b89a49-99a7-40b4-b179-1a48d0adeb59` / `786d9496-5335-458a-90e4-f586e373f8c4` | store-eu-par-20 | TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg | 2,783,248,384 / `b969116a…` |
| `3riUYlij` | withdrawn/rejected | `26792ca6-de80-4745-8697-1a84fafb49c9` / `d76f1e9a-90c9-4dc6-881d-650335d49cdd` | store-eu-par-22 | IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg | 2,784,821,248 / `068c5fb7…` |

Fresh full-download result (all HTTP 200, one attempt each, magic `7f434e54`):

| Code | Verdict | Bytes | sha256 | md5 | Transfer s |
| --- | --- | --- | --- | --- | --- |
| `mIkbc6ge` | PASS | 2,784,952,320 | `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` | `2ff15c6578807a96f54cb398f18ca41a` | 16.84 |
| `shdjU7So` | PASS (byte-identical to official) | 2,784,952,320 | `c1d9a22a…` (same) | `2ff15c65…` | 16.35 |
| `bIQhZEZ8` | PASS (byte-identical to official) | 2,784,952,320 | `c1d9a22a…` (same) | `2ff15c65…` | 17.09 |
| `izfkEH6A` | PASS_INTERIM_MATCH_NON_RELEASE (download valid, payload rejected by P13-A) | 2,783,248,384 | `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191` | `b969116a7c79717b5c768f4bb501d628` | 16.63 |
| `3riUYlij` | **REJECTED_ARTIFACT_STILL_LIVE** (E-M1) | 2,784,821,248 | `14681c9e05af1fd85d83b7b1274821f3b3819f062f16b126caca9472add9ad82` | `068c5fb7a6d4ea13e96bf32caa93220a` | 16.85 |

GitHub release `ps4-fake-pkg-v2.1` fresh (release id 504364633, target
`35e15deebadc136b9ad76ed51be3d407c6d2afa2`, created `2027-01-01T00:59:59Z`,
published `01:00:42Z`, updated `01:03:49Z`, **assets_count=8**; every asset
`digest_matches=True` and `size_matches_api=True`):

| Asset | Bytes | sha256 |
| --- | --- | --- |
| build-info.txt | 2,776 | `2f973fc08064ad81e73277c2a3b7f681da523a23ce2077e4524194f5923181dc` |
| final_delivery.json | 2,383 | `c0cc0e1b055ecdb4847fee4ce379b8417e9f89cf97dc56d49c955b2d1e8cc43b` |
| live_release_verification_v21.json | 14,826 | `d3caf85c06a8aaa51a9cd10a3f1406101ec1dfe735ccebfa565c7e53d6fec3d1` |
| package-report.json | 272,190 | `acecfb6f088d771f5ef8d450c4e1787115f9dc003564967214cf70bce8cf8d51` |
| release-manifest.json | 789 | `732400311ee014b32faa07e1c0f5b8e9f8665f1b0a27bd663e92b7624fd87cdf` |
| reproduce.sh | 96,268 | `7f539d3abfed7ecc0e49f8297d17907ff3d958964d04ba1f30d02d4c4b1ec30c` |
| SHA256SUMS.txt | 646 | `ff70bcb4a9e05008a731c495dda0beeb688d80c46061f2c70627a821096d96b3` |
| verify_p30_release_v21_artifact.json | 38,239 | `18245bd2ab5e898c37550461df99c12366eceea06aee5d8465f1062925724127` |

Cross-checks and reruns (exact outputs in the evidence JSONs):

1. **`SHA256SUMS.txt`** 5/5 entries match fresh artifacts: PKG `c1d9a22a…`
   2,784,952,320 B, `package-report.json` `acecfb6f…`, `build-info.txt`
   `2f973fc0…`, `reproduce.sh` `7f539d3a…`, `release-manifest.json` `73240031…`.
2. **`release-manifest.json`** package sha/bytes match; 3/3 `files` entries
   match; 5 GitHub assets are not in `files` (`SHA256SUMS.txt`,
   `final_delivery.json`, `live_release_verification_v21.json`,
   `release-manifest.json`, `verify_p30_release_v21_artifact.json`).
3. **Committed p93 evidence vs GitHub assets** (CRLF-normalized equal; committed
   blobs have 0 CRLF, GitHub assets have CRLF): `final_delivery.json`
   2,331 B `4bdaa760aa33…` vs 2,383 B `c0cc0e1b055e…` (52 CRLF);
   `live_release_verification_v21.json` 14,358 B `aa60cfe684a5…` vs 14,826 B
   `d3caf85c06a8…` (468 CRLF); `verify_p30_release_v21_artifact.json` 37,201 B
   `624cb67f8d2c…` vs 38,239 B `18245bd2ab5e…` (1,038 CRLF).
4. **`build-info.txt`**: `pkg_report_sha256=c1d9a22a…` (equals PKG sha, not
   `package-report.json` `acecfb6f…`) — E-M5/owner M4 confirmation.
   Key facts: `elf_sha256=a1b86d9f…` 8,561,560 B, `eboot_sha256=38ff5b9e…`
   6,904,240 B, `openorbis_sha256=3c7cd5bb…`, compiler/linker/cmake `unused`.
5. **`reproduce.sh`**: 96,268 B, 636 occurrences of `dgps4-a30`,
   `repo_commit_at_build=5ad3c14af19980e608cbaf7f840f82773c52d967`,
   `PS4_PACKAGE_MODE=full`, `PS4_SPLIT_RELEASE=0`, 313 `extra_file_at_build=`
   entries, 0 `C:/Program Files/Git` refs — owner M7 confirmation.
6. **`verify_p30_release.py`** (`work\par13e\wt-p95` @ candidate `a520f1f1`;
   `--reference-dir analysis/bundle_v2 --full-pkg … --expected-sha256 c1d9a22a…
   --expected-bytes 2784952320 --expected-label bundle-uniform720-v2
   --expected-bundle-packs 10 --expected-bundle-entries 2681
   --expected-bundle-loose 85 --expected-bundle-pack-bytes 2444803422
   --expected-bundle-loose-bytes 118386369 --expected-bundle-total-bytes
   2563189791`):
   - curated 6-file dir → `[p30-verify] PASS mode=release checks=160/160
     failed=0 errors=0 warnings=0`, rc 0;
   - as-downloaded 9-file dir → `[p30-verify] FAIL mode=release checks=159/160
     failed=1 errors=1 warnings=0`, rc 1, `release.dir.contents:
     extras=['final_delivery.json', 'live_release_verification_v21.json',
     'verify_p30_release_v21_artifact.json'] missing=[] subdirs=[] other=[]`.
7. **Original pins** (fresh `C:\dgps4-cache\original`):
   exe 151,393,064 B `9c657b78…` match; pak 592,471,391 B `5ce71aed…` match;
   `origin/agent-2/p95:analysis/video/video_inventory.json` git-blob sha256
   `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`
   (491,557 B) prefix `a706f8b9` matches p95 pin, `source.pak.sha256` =
   original pak hash, `movie_count=85`, `total_bytes=484,012,981`.
8. **Git provenance:** `5ad3c14a…` ancestor of tag `35e15dee` = **False**;
   ancestor of `origin/agent-51/p93` = **False**; tag ancestor of p93 = True;
   tag ancestor of p95 (`a520f1f1`) = True. Tag commit subject: "p93 final v2.1
   single-file artifact: c1d9a22a, ELF a1b86d9f, 321 extras, uniform720, p30
   single-file PASS 160/160, live 64/64, final evidence/report".

Evidence file hashes (round 2, under
`reports/evidence/par13/agent35/round2_p13e/`, sha256 of committed bytes):

| File | Bytes | sha256 |
| --- | --- | --- |
| p13e_summary.json | 12,476 | `bb69d8fad353f4730d8b0bc9bbb5dfacc6d7f2523e2cea6c02a966862e6a12c7` |
| p13e_tool_run.log | 7,521 | `9b9b1b0788a8fcca72499c670d0e0c5fd296435e95314ea4f39140781bb60fa7` |
| gofile_wt_script.json | 147 | `d1aa2eb22ad8fb89381e845569c05d7597a5b89c1c0fe243b9f6677b72670aa5` |
| gofile_metadata.json | 4,448 | `43653730792f123317df1ffdaf43ea623b2d40d4c85838a3c536095c096ca1fb` |
| download_mIkbc6ge.json | 1,473 | `a1e7506fcc3b620abb21e4ef1493713de08fb95f5cd9a5318b40535238e5879a` |
| download_shdjU7So.json | 1,458 | `09cd759fd28b087d288556631396f2e43df9ae051ea79762ec7ae82e6033eefc` |
| download_bIQhZEZ8.json | 1,458 | `3fb657b312619d7cbba812f2c1aea7c8aa1cbb1b9d2bf4b3d823dc02a484aeab` |
| download_izfkEH6A.json | 1,509 | `5a1b18f2c29a5ecb1df63de19a26409fe45c863fb03f41f21dd24bfe96876060` |
| download_3riUYlij.json | 1,511 | `a79ee586b0ccd806233cf69d3a255701d598691714838874029f122a8fd3e1fb` |
| gh_release_fresh.json | 3,537 | `1d7f5b17b1e489f4e10f907f4511574e474dcbbb3a02082ff05451524965df05` |
| release_consistency.json | 4,558 | `07117c4b3f27dbf2740d6dd375158ff67d8ca086ea6dfc1ec03b1600ebc8f96b` |
| release_meta_claims.json | 576 | `0588a6a72bf3f8ecc07a0bc2a97b255b1bce8a37fdbf9f0b897b231b5b9df5fc` |
| verify_p30_release_rerun.json | 614 | `b018994333ad6ec46355f1b6be600c0804c271dd517f00253ec996a68fe394a5` |
| verify_p30_curated_6_files.json | 37,855 | `294994b1989defb30c9e53e4db105ddf0774546f048d1253445b549671b4e133` |
| verify_p30_as_downloaded_9_files.json | 38,155 | `1564b433939b8f8259e1767a5fe796b0d209a2a0c44ce0b0c58d50f944a81017` |
| original_pins_fresh.json | 1,502 | `39456d893ec1fb5a9e9ca8f0ce15c877444837b0279dc5667f93488ad5f4eb33` |
| git_provenance.json | 410 | `f5bf07367a6a73946c71d57b34c119ea2881ab0c9ce1c5e6199ef5820020bf5a` |

Leak scan over the evidence dir for `Bearer `, `accountToken=`, `/download/web/`,
`creditCode`, `eyJ`, `guestToken` returned 0 matches; downloaded PKGs (~14 GB)
were deleted and never committed.

## Round 2 Handoff / Next steps

1. **E-M1 (owner agent-19 / agent-2 / a50 / release owner):** delete/withdraw
   the retracted gofile content `3riUYlij` (folder
   `26792ca6-de80-4745-8697-1a84fafb49c9`, file
   `d76f1e9a-90c9-4dc6-881d-650335d49cdd`) and re-probe until the share page no
   longer serves `14681c9e…`; add a `withdrawn link` row to the release ledger
   recording the probe result. Only canonical `c1d9a22a…` (official
   `mIkbc6ge` and mirrors `shdjU7So`/`bIQhZEZ8`) should be distributed.
2. **E-M2/E-M3 (owner agent-19, report-only nits):** correct "9 GitHub assets"
   (lines 80/109) to "8 GitHub assets + Gofile PKG = 9 files", and update the stale agent-33 line
   (P13-A branch `e0a65128` existed at 03:24:12 UTC; round 2 is `662a7461`).
3. **E-M4/M6 (p93/p30 owner):** decide curation: either keep the 3 extra
   evidence JSONs out of the as-downloaded release directory (curated 6-file
   set = 160/160 PASS) or extend `verify_p30_release.py` `release.dir.contents`
   contract explicitly; do not ship a release dir that fails its own gate.
4. **Carry-over (unchanged):** E-M5/M4 `build-info.txt` `pkg_report_sha256`
   mislabel; M7 provenance (`5ad3c14a` not ancestor of tag/p93; `reproduce.sh`
   636 host-path tokens); M3/M12 manifest/duplicate layout; and all round-1
   P13-D items (parity gap M6, console 0/12 PENDING). Release remains
   **BLOCKED / NOT RELEASE_READY** until console boot of `c1d9a22a…` is proven
   on real PS4 hardware (no hardware exists in the fleet).

Re-run round 2 with the command in "Round 2 Verification" (requires Node,
~14 GB free disk for the 5 PKG downloads, `C:\dgps4-cache\original`, and a
candidate worktree at `agent-2/p95` for `verify_p30_release.py`).
