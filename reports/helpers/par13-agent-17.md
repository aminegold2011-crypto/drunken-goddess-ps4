# par13-agent-17 — P13-D: Blocker closure vs original (audit of prior blocker closures)

## Summary

Independent audit of the candidate release-gate state against the **original-vs-port
comparison** criterion. Candidate pinned to `origin/agent-2/p95` @
`a520f1f10b4615923f5560f90e2937974afea171` (clean detached worktree
`C:\dgps4-a17\work\par13_cand`; `git ls-remote` at end of audit still returned
`a520f1f1` for `refs/heads/agent-2/p95`, `d8d0a25f634d0058f6997891dc3a73ffde1f6945` for
`agent-51/p93`, and `b2ebf335` for `main` — `main` advanced only by the board
`fix01-fix11` commit after `eb38eb2d`, wave-5 is still unmerged there).

A fresh `python tools/ps4/release_gate/release_gate.py --root . --json-out
C:\dgps4-a17\work\par13_out\release_gate_head.json` on `a520f1f1` returns **BLOCKED
(exit 2), 19 blockers, 0/12 console gates PASS (12 PENDING)**; 5 components PASS
(`evidence_integrity`, `no_placeholder`, `device_evaluator_machinery`, `signoff_truth`,
`release_pipeline`) and 9 are FAIL/BLOCKED. However, the gate evaluates the committed
`analysis/release_gate/final/*` evidence bundle that was generated on `4bf6eace`
(`refresh_run_agent4.json`, 2027-01-01T01:17:33Z), three commits before the candidate
tip; `analysis/release_gate/final_verdict.json` is still the p85 verdict from
`df88f5dd` (sha256 `8f615b4d…`, 2026-12-30T15:41:38Z, 15 blockers). The bundle is
therefore **stale relative to the candidate** and several component verdicts are
stale or brittle rather than fresh observations.

Blocker-closure verdict versus the original game:
- Of the 15 p85 blockers (`p94` baseline: 15/15 `OPEN_BLOCKED`, 0 closed), **5 are
  genuinely closed on the candidate** (B04 tooling, B05 no-placeholder, B06/B08/B09
  p28 runtime sources/docs), **5 are PARTIAL** (B01/B10 v2.1 repack and B13/B15 docs/
  no-placeholder-part-of-B15; B07 entry wiring functionally present but gate token
  check still blocks), and **5 remain OPEN** (B02/B12 console 0/12, B03 original
  parity, B11 not merged to main, B14 reconciliation dispositions).
- **No prior blocker closure is backed by a passing original-vs-port comparison.**
  The only artifact-vs-original evidence now in the candidate is: the p89 comparison
  itself (verdict **`ORIGINAL_PARITY_GAP`**: exact 0/6, runtime 0/6, semantic 0/6,
  0 port screenshots vs 66 original, 8 screens absent), the p95 agent-1 original
  cross-review (**14 PASS / 2 WARN / 0 FAIL**; both WARNs are real recovered-logic
  gaps), and the committed original capture goldens (3 `source=original` entries,
  all `gate=false` reference-only). The P02-C scoring review remains **MISMATCH
  (23/129 differential cases)** and the scoring sources are unchanged on `a520f1f1`.
- The p93/p95 crash-fix and v2.1 repack closures are **packaging/self-consistency
  evidence plus a host boot-slice run of the port**, not comparison against the
  original exe. They are additionally still blocked by 0/12 console gates and
  documented provenance/asset gaps (OpenH264 OFF in shipped ELF, p16 delta absent,
  stale default manifest, non-hermetic build path/source commit, unconfirmed tag).

## Findings

### 1. Original-vs-port comparison state on candidate `a520f1f1`

Original artifacts verified on disk (`C:\dgps4-cache\original`):
- Exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Pak: `PUKEY_GODDESS_SHOT_TRICK-Windows.pak`, 592,471,391 B, sha256
  `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`, matching the
  `analysis/video/video_inventory.json` declared source pak hash.
- `analysis/rev/captures/golden_manifest.json` declares the same exe sha256/bytes and
  WARP args `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash`.

Golden corpus (`tools/parity/goldens/manifest.json`, sha256
`accc66b57af0f76d2f32eeb885dea9c5d106abe2d64da3187efa5fee1f3f8400`): 9 entries —
- 3 `source=original`, all **`gate=false`** (reference-only): `p02.full_flow` (178
  records), `p49.boot_title` (32), `p49.late_flow` (106). First lines identify them
  as WARP captures of the shipping build (`dg_capture_interactive.py (p02)`,
  `p49_capture.py`).
- 6 `source=synthetic`, all `gate=true` (bar_round, boot_title_menu, result,
  save_load, search, settings). The parity gate passes only these synthetic entries;
  host-smoke fails: `run_parity.py gate --host-smoke --require-original` rc=1,
  `PARITY GATE FAIL`, `host-smoke: FAIL ticks=24 records=None sha256=None`.

Capture provenance nuance: `analysis/rev/captures/golden_manifest.json` declares
trace sha256 `7f344ddb89cf73524443eac1a7420bfce15f7569041bce119124f4053b302aa9`
(305,293 B, 1292 records) but the tracked `analysis/rev/captures/trace.jsonl` is
304,001 B, sha256 `333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620`
(LF, 1292 lines). CRLF-normalizing the tracked file reproduces the declared hash and
size exactly (305,293 B, `7f344ddb…`), i.e. git line-ending normalization; a naive
raw-hash check against the manifest will report a false mismatch.

p89 port-vs-original audit (`analysis/parity/p89_port_vs_original.json`):
- Verdict **`ORIGINAL_PARITY_GAP`**; 2 port replays (60 records each, generated with
  `--backend=null`, deterministic) vs 3 original goldens.
- Exact profile 0/6 pass; runtime profile 0/6 pass; semantic matches 0/6; port
  screenshots **0 vs 66 original**; missing port screens: `bar_round, cutscene,
  load, menu, pause, result, search, settings`.
- Exact-diff mismatch counts: `p02.full_flow` 238 mismatches (177 missing, 59 extra,
  0 compared pairs); `p49.boot_title` 193 (30 missing, 58 extra, 1 compared) and 92
  (31 missing, 59 extra, 0 compared) depending on replay; `p49.late_flow` 166 (105
  missing, 59 extra). Independent re-run of
  `python tools/parity/run_parity.py diff --golden tools/parity/goldens/originals/p49/p49.boot_title.jsonl --actual analysis/parity/p89_port_traces/p89.port.p49_boot_title.jsonl --profile exact --json`
  returned rc=1 with the same 193 mismatches / 58 extra / 30 missing / 1 compared.
- p89 limitations recorded in the file: `--backend=null` means no framebuffer/
  screenshot comparison is possible; the p89 replays are not listed in
  `tools/parity/goldens/manifest.json` and do not change gate pass counts.
- `analysis/parity/p20_full_playthrough.trace.jsonl` (99,102 B, sha256 `8b579471…`,
  732 lines) is **not an original capture** — its header says
  `"capture_tool":"dg_playthrough (p20 host composition)"`; `reports/tasks/p20.md`
  states it is host-composed and has no EventScript VM/pixels.

p95 agent-1 original cross-review (`tools/gameplay/p95_agent1_original_crossreview.py`
on the candidate, `analysis/release_gate/p95_agent1/original_crossreview.json`):
- Verdict PASS; counts `pass=14, warn=2, fail=0, total=16`; exe identity and 8/8
  real-body pins pass; cooked Fam skills / MainGameRule / GameLevels vs dossier and
  data-repro pin/compile checks pass.
- WARN `code.level_advance_and_rule_change_cost_wiring`: recovered p87/scoring
  level-advance and rule-change-cost APIs exist but are not called by
  `main_game_session.cpp` / `src/ps4_app` / playthrough; `game_level_index` writes
  in session are 0 (stays 1, so levels 2–5 base costs/tables/hard modifiers never
  reached); T13 rule change never charges `PayFamRuleChangeCost`;
  `search::check_level_advance` only wired in the event_runtime provider.
- WARN `code.reroll_cost_rule_multiplier_layer`: `handle_reroll` stacks
  `fam_session_spend_cost` (MultiplyCostCoin x2/x3) after native `GetRerollCost`,
  while `SessionContext::price_scale` is never written from `active_fam_rule_id`
  (stays 1.0); text-supported and numerically equal while
  `DrinkRerollCostMultiplier=1.0`, but native `priceScale(+0x39c)` writer unproven
  and other callers see unscaled costs.

Prior P02-C scoring audit (this agent, branch `agent-17/help-par02`, report
`reports/helpers/par02-agent-17.md`): **MISMATCH — 105 MATCH / 23 MISMATCH /
1 MODEL_ONLY_PARAM of 129 differential cases** in 4 root causes against the original
exe via Unicorn (M1 +inf XPMultiplier, M2 ApplyLevelRow side effects, M3 AddBattleXP
order, M4 difficulty low byte). `git diff 2c594d42 a520f1f1 -- src/gameplay/scoring_recovered.cpp
tools/gameplay/p07_scoring_model.py` is empty (blobs at `a520f1f1`:
`cb258610…` and `9a6e6921…`), so the mismatch is still live; `p07_validate --exe`
passing does not cover these cases.

### 2. Prior p85 15-blocker closure audit (baseline from `p94`, 0/15 closed)

Status key: CLOSED = candidate delivers the artifact/code/evidence and gate/independent
check agrees; PARTIAL = some closure evidence exists but gate still blocks or material
caveats remain; OPEN = unchanged.

| ID | Component | p85 blocker | Candidate status | Evidence vs original? | Verdict |
| --- | --- | --- | --- | --- | --- |
| B01 | release_artifacts | v2 published PKG embeds p21 ELF; v2.1 repack required | p93 final v2.1 single-file PKG `c1d9a22a…` (2,784,952,320 B), official link `https://gofile.io/d/mIkbc6ge`, ELF `a1b86d9f…`, eboot `38ff5b9e…`, 3 boot pins, uniform720 manifest `370f53cf…`, extract 421/421, pkg_validate 28/0, host boot slice reaches title ticks=2482 trace `f476557f2ade1144`, 3-pin-removed negative control fails `AssetMissing: missing asset: Boot.umap` ticks=1 (`reports/tasks/p93.md`, `p95_owner/official_verify.json`, `bootslice_positive.json`). Gate refresh did **not** live re-verify artifact (blocker: "no published v2.1 PKG/bundle … independently re-verified in this refresh"). | **No** — packaging + port host-boot slice only; pins derive from original assets (below) but no original-vs-port differential | **PARTIAL** |
| B02 | release_artifacts | 0/12 console gates PASS | Still 12/12 PENDING (`release_signoff.md`, gate verdict). No hardware. | n/a | **OPEN** |
| B03 | parity_original | 0 original goldens / 0 screenshot pairs | 3 original goldens committed (reference-only `gate=false`) + 32 curated original shots (15,366,996 B) + p02/p49 capture manifests. Port comparison exists but fails: `ORIGINAL_PARITY_GAP`, 0/6 exact, 0/6 runtime, 0/6 semantic, 0/66 screenshots, 8 screens missing, host-smoke FAIL. | Yes, but **failing** | **OPEN** (evidence gap fixed, parity not achieved) |
| B04 | parity_original | p14 parity tool not merged; original cache not present on p85 host | `tools/parity/run_parity.py` present and executable against original cache; p89 audit and goldens in tree. Gate returns rc=1 because parity fails, not because tool absent. | Tooling only | **CLOSED** |
| B05 | no_placeholder | 44 blockers + 41 warnings / 85 findings, 10/10 rules | Strict scan on candidate: `blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292`, rc=0. Scanner file diff vs p85 baseline `f32138b4` is 0 lines (single commit `10f22248`). Baseline had 30 files with findings: 2 deleted (`src/ui/bitmap_fallback_font.cpp/.h`, the 5x7 font), 28 modified substantively (`src/main.cpp` runs real `dg::app::run_runtime_session`; `src/video/CMakeLists.txt` FFmpeg default ON + OpenH264 option; `src/video/ps4_decode_hook.cpp` stub replaced by unresolved-error hook + decoder hooks; `src/ui/runtime/ui_screen_renderer.cpp` textured brush rendering replacing FNV placeholder colors; `bar_rules.cpp` +1782 lines, `ps4_runtime_ports.cpp` 551, `window_ps4.cpp` 260, `gnm_backend.cpp` 59). | **No** — source compliance scan, not original-vs-port comparison | **CLOSED** (source gate genuine; console video still affected by OpenH264 OFF) |
| B06 | p28_runtime | agent-13/p28 WIP, no report | `reports/tasks/p28.md` (11,758 B), `reports/tasks/p91.md`, `p92.md` present; `src/ps4_app/runtime_engine.{h,cpp}` (10,205 / 37,888 B), host tests `test_runtime_engine.cpp`, `test_runtime_real_flow.cpp`; audit `runtime_engine_sources` true, entry references RuntimeEngine true, telemetry bind true, runtime doc 14,105 B all 9 states. | No original comparison in audit (runtime composes recovered modules) | **CLOSED** |
| B07 | p28_runtime | ps4_entry.cpp does not wire RuntimeEngine / real-flow driver | Entry references/binds RuntimeEngine + telemetry; **but** p28_runtime gate still BLOCKED by `entry_has_console_command_support`: audit scans `ps4_entry.cpp` only for literal `console-commands-check` + `simulate-fatal`. Verified `--console-commands-check` is parsed in `src/core/cli.cpp:140`, `ps4_entry.cpp:331-335` calls `run_console_commands_check_cli(options)`, and `ps4_entry.cpp:383-385` logs `--simulate-fatal`. Functional wiring present; audit token location mismatch keeps gate red. | No | **PARTIAL** (functional closure, gate still BLOCKED) |
| B08 | p28_runtime | recovered runtime modules absent from p85 tree | `runtime_engine.*`, `bcs_runtime`, `scene3d`, `bcs_save` modules present on candidate (p28/p91/p92 integrated). | No | **CLOSED** |
| B09 | p28_runtime | no runtime_engine.* / runtime_entry_v2.md | Both present; doc 14,105 B covers 9 states. | No | **CLOSED** |
| B10 | p30_release | v2.1 repack with final runtime required | Same v2.1 PKG `c1d9a22a…` as B01; `p30_reference_verify.json` PASS 37/37 (reference mode); p93 reports p30 160/160 checks. Gate `p30_release` still BLOCKED with 3 blockers: 0/12 console, artifact not re-verified in refresh, v2.1 repack not verified/published in refresh (fail-closed). | **No** | **PARTIAL** |
| B11 | p30_release | agent-4/p30 unmerged to main | Still unmerged: `origin/main` @ `b2ebf335` has no `reports/tasks/p95.md`, `docs/ps4/runtime_entry_v2.md`, `docs/RELEASE_NOTES.md`, `RELEASE_NOTES.md` (`git ls-tree` empty). Candidate branch carries p93/p95. | n/a | **OPEN** |
| B12 | docs_claims | 0/12 console gates PASS | Still 12/12 PENDING, 0 PASS. | n/a | **OPEN** |
| B13 | docs_claims | canonical docs reconciliation branch-local; main retains stale wave-4 claims | Candidate `docs/ps4/release_signoff.md` reconciled to v2.1/p95; p94 reconciliations are branch-local; origin/main still lacks wave-5 docs. Gate docs_claims BLOCKED (6) — but see §3: its `WAVE5_NOT_ON_TREE` blocker text is factually wrong for the audited tree. | No | **PARTIAL** (candidate docs refreshed; main unmerged) |
| B14 | docs_claims | 66-item wave-5 reconciliation dispositions (37 partially, 7 open, 9 resolved on branch, 6 hardware pending, 7 limitation) | `analysis/release_gate/final/reconcile_release_gaps_agent11.json` (snapshot 2026-12-30T14:53:49Z): blockers `resolved_on_branch=0, partially_addressed_on_branch=6, still_open=1, hardware_pending=1`; items 37/7/9/6/7; `analysis/release_gaps.json` still registers 66 items/11 partial subsystems. No new reconciliation on candidate. | No | **OPEN** |
| B15 | docs_claims | wave-5 parity vs original and no-placeholder criteria unmet | No-placeholder PASS (B05); parity FAIL (`ORIGINAL_PARITY_GAP`, B03). | No-placeholder not original comparison; parity failing | **OPEN** (PARTIAL progress: placeholder half closed) |

### 3. Gate/evidence defects found (stale or misleading closure evidence)

1. **Stale evidence bundle / verdict.** `analysis/release_gate/final/refresh_run_agent4.json`
   is `generated_utc 2027-01-01T01:17:33Z`, tree `4bf6eace09bed2e67c4a5e47717a58f98bb63a49`;
   `components.json` is also tree `4bf6eace` (13 components, 19 blockers). Since then
   the candidate has `2c594d42` (refresh commit message says bundle is from 4bf6eace),
   `ee2d4d54` (p93 final merge `d8d0a25f`), and `a520f1f1` (signoff reconcile + p29 doc
   anchors). `analysis/release_gate/final_verdict.json` is **not** refreshed at all:
   sha256 `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`, tree
   `df88f5dd…` (`agent-2/p85`), generated 2026-12-30T15:41:38Z, 15 blockers, 13
   components (`no_placeholder FAIL`). It contradicts `reports/tasks/p95.md` /
   `release_signoff.md` statements that `final_verdict.json` was refreshed. The fresh
   `release_gate.py` run evaluates the committed `final/*` bundle plus
   `release_signoff.md`; it does not re-run p29/p34 tests or re-download artifacts.
2. **p29 stale FAIL in bundle vs live PASS_WITH_PENDING.** Committed
   `final/p29_verify.json` (tree `4bf6eace`, generated 01:42:59Z) is FAIL (5 PASS /
   1 FAIL; `docs_stale_contract` 12 resolved, 3 p29-owned failures at
   `release_signoff.md:57,78`, `runtime_constraints.md:10`). Live rerun on `a520f1f1`:
   `python tools/ps4/release_gate/verify_p29.py --repo . --ref HEAD --out … --json`
   → rc=0, **PASS_WITH_PENDING**, 5 PASS / 0 FAIL / 1 PENDING (`STALE-16`, shared
   p29/p30/p31, `scripts/ps4/device/device_run.py:58`). The gate still reports p29
   FAIL only because it reads the stale bundle.
3. **p34 failure is real on candidate.** `python -m unittest discover -s tests/ps4
   -p "test_p34_*.py"` → 47 tests, 1 failure:
   `test_p34_ps4_build_evidence.P34PS4CommittedEvidenceTests.test_source_hash_matches_current_source`
   — committed `analysis/perf/p34_ps4_build_evidence.json` `source.sha256`
   `80db1c7bc15528ef19d9bf92589a203bfac5efa41ade6d5348c01f057fb839cc` ≠ current
   `src/render/software_backend.cpp` sha256
   `7179a4b9bd1e7d489be555674b4c7bc6b2637055c674e2eb241871bbc5c929e8`. Stale pin,
   not a runtime regression, but gate FAIL until regenerated.
4. **p28 token check is location-brittle.** `p95_refresh_final_evidence_agent4.py:791`
   requires both literal strings in `src/ps4_app/ps4_entry.cpp`; the option string
   `--console-commands-check` lives in `src/core/cli.cpp`. Wiring exists
   (`options.console_commands_check` → `run_console_commands_check_cli`, line 335).
   Either add the literal to ps4_entry.cpp or fix the audit to follow CLI parsing,
   but do not mark p28_runtime PASS from the current check.
5. **doc_audit `WAVE5_NOT_ON_TREE` blocker is contradicted by the audited tree.**
   `final/doc_audit_agent8.json` audited tree `4bf6eace`; `p_task_reports_on_tree=53`;
   `wave5_expected_paths_tracked_on_tree` is true for `reports/tasks/p28..p34,p85.md`,
   `docs/ps4/runtime_entry_v2.md` and false **only** for root `RELEASE_NOTES.md`
   (actual file is `docs/RELEASE_NOTES.md`; `RELEASE_NOTES.md` root is absent). Yet
   the blocker text asserts "no p*.md wave-5 reports, docs/ps4/runtime_entry_v2.md,
   RELEASE_NOTES.md … are present on the audited tree (4bf6eac)". Verified with
   `git ls-tree 4bf6eace`: `reports/tasks/p95.md`, `reports/tasks/p28.md`,
   `docs/ps4/runtime_entry_v2.md`, `docs/RELEASE_NOTES.md`, `analysis/release_gaps.json`
   are all present at `4bf6eace`. The tool's `expected_wave5_paths` uses a root
   `RELEASE_NOTES.md` path; that single path mismatch sets
   `wave5_deliverables_merged_on_tree=false` and produces the misleading message.
   Real docs_claims issues remain: wave-5 not merged to `main` (origin/main has none
   of these files), 66-item gap register, 0/12 console, parity unmet.
6. **Other gate results observed:** `p31_hardware_attempt` FAIL from
   `test:p31_added_tests` timeout after 300 s in this environment (`p31_verify.txt`);
   `validate_repo.py --quick` committed run summary 45 checks, 27 PASS / 8 FAIL /
   10 SKIP (601 s); gate blocker lists 6 unexpected failures (`json-files`,
   `asset-pipeline-gate`, `asset-pipeline-unittest`, `ui-recovery-validate`,
   `parity-harness-tests`, `placeholder-gate`). Standalone strict placeholder scan
   passes 0/0/0; parity gate fails for real (host-smoke/parity); the other quick
   failures were not root-caused in this audit. Note `analysis/parity/p89_live_capture_a34/run_config.json`
   starts with a UTF-8 BOM (sha256 `f3fb2af3d8afb515…`).

### 4. p95 open items from reports (not closed by packaging)

Verified on candidate unless marked "reported":
- **OpenH264 OFF in shipped ELF `a1b86d9f…`** — reported in `p93.md` §1/p95:
  PS4 movie decode hook returns null; ON variant (9,092,056 B, prefix
  `8A3B199B…`) + `libdg_openh264.a` built but not adopted; `src/video/CMakeLists.txt`
  keeps `DG_VIDEO_ENABLE_OPENH264` default OFF (corroborating).
- **p16 post-closure delta `7fbce423` not in `5ad3c14a`** (evidence-gap fix reported
  in p93 §2; search fixes per exe `0x144e08170` etc. not in final source).
- **Repo default manifest still stale:** `analysis/video/prepared_movies_manifest.json`
  sha256 `1df0c14414401366…` (165,744 B, verified) instead of uniform720 `370f53cf…`
  used via external override; the canonical manifest/extra-file TSV live outside git.
- **Build provenance:** `reports/evidence/p93/release_metadata/reproduce.sh` records
  `repo_commit_at_build='5ad3c14af19980e608cbaf7f840f82773c52d967'`, while the
  packaging tree differs (referenced from p93/par02/agent-22/agent-31 findings:
  packaging tree not equal to `5ad3c14a`, canonical eboot embeds a staging path in
  PT_SCE_COMMENT; not re-downloaded/rebuilt in this audit).
- **Tag/release unconfirmed, console 12 gates PENDING, p87 WARNs/story EOL** —
  reported in p95/p93 reports; not hardware-verified.

## Changes

No source, gameplay, runtime, gate-tool, or docs files modified. Added derived,
small evidence under `reports/evidence/par13/agent17/` on branch `agent-17/help-par13`:
- `release_gate_head.json` (49,790 B) — full fresh gate JSON on `a520f1f1`.
- `gate_checks.json` (15,082 B) — candidate pins, component statuses/blockers,
  bundle staleness, p29 bundle-vs-live, p34 failing test, doc_audit tree/path
  contradiction, p28 token check, p31/validate_repo details.
- `no_placeholder_closure.json` (12,246 B) — p85 baseline 30 files/rules vs candidate
  strict 0/0/0, scanner diff 0, deleted/modified baseline files, diffstat, spot checks.
- `original_vs_port_facts.json` (20,701 B) — original exe/pak hashes, golden corpus
  entries, trace CRLF hash reconciliation, p89 summary/diff counts, crossreview
  counts/WARNs, par02 scoring status/blob hashes, 3 boot-pin provenance hashes.
- `reports/helpers/par13-agent-17.md` (this report).

## Verification

Commands run in `C:\dgps4-a17\work\par13_cand` (clean at `a520f1f1`; `git status
--porcelain` 0 lines):
- `python tools/ps4/release_gate/release_gate.py --root . --json-out C:\dgps4-a17\work\par13_out\release_gate_head.json`
  → exit 2, `BLOCKED`, 19 blockers, 0/12 console PENDING; components as in §Summary
  and `gate_checks.json`.
- `python tools/ps4/release_gate/verify_p29.py --repo . --ref HEAD --out C:\dgps4-a17\work\par13_out\p29_verify.json --json`
  → exit 0, `PASS_WITH_PENDING`, 5 PASS / 0 FAIL / 1 PENDING (STALE-16).
- `python -m unittest discover -s tests/ps4 -p "test_p34_*.py"` → ran 47, FAILED
  (failures=1: `test_source_hash_matches_current_source`, 80db1c7b… vs 7179a4b9…).
- `python tools/gameplay/p95_agent1_original_crossreview.py` → rc=0, PASS 14 / WARN 2
  / FAIL 0; exe identity matched 9c657b78….
- `python tools/ci/check_wave5_no_placeholders.py --strict` (candidate) → rc=0
  blockers=0 warnings=0 findings=0 rules_triggered=0/10 files_scanned=292; scanner
  diff vs `f32138b4` = 0 lines.
- `python tools/parity/run_parity.py diff --golden tools/parity/goldens/originals/p49/p49.boot_title.jsonl --actual analysis/parity/p89_port_traces/p89.port.p49_boot_title.jsonl --profile exact --json`
  → rc=1, pass false, 193 mismatches / 58 extra / 30 missing / 1 compared.
- Hash checks: original exe 151,393,064 B `9c657b78…`; original pak 592,471,391 B
  `5ce71aed…` = video_inventory source; boot pins `blueprint_probe.json`
  `f65d1295…`, `title.json` `f393fbe3…`, `video_inventory.json` `a706f8b9…`;
  `prepared_movies_manifest.json` `1df0c144…`; `p89_live_capture_a34/run_config.json`
  BOM; trace LF `333aebf1…` / CRLF `7f344ddb…` (matches manifest).
- `git ls-tree` at `4bf6eace`/`a520f1f1`/`origin/main` for wave-5 docs/reports;
  `git ls-remote` at end: `agent-2/p95=a520f1f1`, `agent-51/p93=d8d0a25f`,
  `main=b2ebf335`.
- Evidence construction and cross-checks rerun via
  `C:\Users\RDP\AppData\Local\Temp\opencode\build_par13_agent17_evidence.py`
  (derived outputs only committed).

## Handoff / Next steps

1. **Regenerate evidence at the true tip before any release claim:** rerun the full
   p95 refresh on the final integrated candidate (including p93 merge) and overwrite
   `analysis/release_gate/final_verdict.json` (currently stale p85 `8f615b4d…`),
   `components.json`/`p29_verify.json` from `4bf6eace`, and state the candidate tree
   in every summary. A gate run that reads a 3-commit-old bundle is not closure
   evidence.
2. **Fix p34 stale pin:** regenerate `analysis/perf/p34_ps4_build_evidence.json` so
   `source.sha256` matches `src/render/software_backend.cpp` (`7179a4b9…`), or
   explicitly re-pin and rerun `test_p34_*` (current 47 tests / 1 fail).
3. **Resolve p28 token blocker honestly:** either include the literal
   `--console-commands-check` handling/comment in `src/ps4_app/ps4_entry.cpp` or fix
   `entry_has_console_command_support` to follow `src/core/cli.cpp`; verify
   `--simulate-fatal` path with a host run before claiming p28_runtime PASS.
4. **Real original-vs-port parity remains the principal open blocker:** port replays
   must stop using `--backend=null` for screen comparison, add the 8 missing screens,
   implement/compare against the 3 original goldens (p02/p49) under exact/runtime
   profiles, and record real port screenshots vs the 66 original shots. The
   reference-only p02/p49 `gate=false` goldens and the host-composed p20 trace cannot
   close B03/B15. Also keep 0/12 console gates PENDING until a real PS4 run.
5. **Fix recovered-logic fidelity gaps flagged by original comparisons:** address
   crossreview WARNs (wire `check_level_advance` + `PayFamRuleChangeCost`; write
   `price_scale` from active Fam rule and correct MultiplyCostCoin layering) and the
   four P02-C scoring mismatch root causes (23/129 cases) with differential tests
   against the original exe; verify 30 a57 edge divergences if still live.
6. **Document/fix the audit-tool defects in this report:** doc_audit expected path
   root `RELEASE_NOTES.md` vs `docs/RELEASE_NOTES.md` (and stop emitting
   "no p*.md wave-5 reports" when 53 exist); p29 stale bundle; json-files BOM;
   trace CRLF-vs-LF hash note in golden manifest. These currently produce misleading
   blockers/verdicts even where code is fine.
7. **Packaging/provenance follow-ups (owner decision):** adopt OpenH264-ON ELF or
   document PS4 video decode blocker in sign-off; include p16 delta `7fbce423`;
   commit canonical uniform720 manifest `370f53cf…` + extra-file list and rebuild
   from repo defaults; produce a from-source rebuild of the final evidenced tree
   with reproducible `repo_commit_at_build`, clean PT_SCE_COMMENT path, and
   `repack`-verified single-file PKG/tag. Until then B01/B10 stay PARTIAL and the
   verdict stays BLOCKED.
