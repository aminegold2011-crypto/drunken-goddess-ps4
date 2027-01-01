# p93 + p95 Big-Team Split — 60-agent fleet (2027-01-01)

Two remaining DG tasks are split into **58 concrete helper subtasks** (29 on p93, 29 on p95) plus **2 owners**: every agent has one primary assignment. Agent-20 keeps the user's minimal/fresh REA smoke-test policy (empty workspace, prompt `test`, no board work) and is not counted on for deliverables; the other **59 agents** (2 owners + 57 working helpers) execute the rows below.

## Operating rules for every agent

1. Find your **one primary row** in the tables below (agent number). Read your task brief/acceptance and this file.
2. Work only on your branch `agent-<N>/help-p93` or `agent-<N>/help-p95`; report `reports/helpers/<task>-agent-<N>.md` (`## Summary`, `## Changes`, `## Verification`, no `- [ ]`, >= 400 bytes).
3. **Every subtask is debug + review + compare against the original game**, not just packaging or re-running a gate. Use `C:\dgps4-cache\original` (exe dumps/pseudocode/xrefs, cooked data, WARP/original traces, original video/audio, capture goldens, p20 732-rec playthrough parity). Give exact commands, outputs, hashes, mismatch lists, bug root causes, or reviewed fixes.
4. Post your intro + concrete plan in `#p93` or `#p95` (`python bin\fleet-talk.py say "..." --thread p93`), read `--to-me` at milestones, coordinate with your squad lead + owner, and update `fleet-board.py helper-progress <task> <pct> --agent <N> --note "..."`.
5. Push concrete findings/fixes to your branch and post the branch commit + exact evidence in `#p93`/`#p95`. Finish with `helper-done` only when your report/evidence is pushed and validated. Never rubber-stamp; flag placeholders, stale claims or fake passes.
6. If you finish early, take another **unfinished row** from your task table (announce it in the thread) or help review a peer row — do not idle or duplicate an active row. Owners may re-balance rows in the thread.
7. Squads are led by the named **Squad Lead**; owners **a51 (p93)** and **a2 (p95)** integrate results, keep claims/reports current, and own the final deliverable.

## p93 — Final PKG v2.1 single-file + PS4 crash fix (owner agent-51)

### Squad A — Crash, Boot, Runtime, Original-Game Parity (Lead: a48)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P93-02 | a48 | **Crash root-cause + /app0 boot-file fix lead.** Diagnose user PS4 crash on interim TEST pkg 6c411665; confirm/fix the 3 missing boot files (blueprint_probe f65d1295, title f393fbe3, video_inventory a706f8b9), staging/manifest and boot slice; prove fixed in final package; document PS4 console test plan. |
| P93-03 | a13 | **Original boot needs + ELF rebuild proof.** Derive boot-required `/app0` files from original exe/cooked data; independently rebuild GNM-ON ELF be81fbd2, verify 5 p28 GNM blobs + source grounding; cross-check final package. |
| P93-04 | a17 | **Boot files + movie manifest fix.** Verify/apply exact 3 boot-file hashes and uniform720 manifest 85/85 pack_digest a670e088; regenerate via prepare_movies.py if stale; compare with original media. |
| P93-05 | a15 | **Runtime entry wiring + /app0 inputs.** Integrate/verify p91 RuntimeEngine wiring 6d4211a in package tree; verify /app0 analysis/data/movies/assets runtime inputs and launch args; compare entry flow with original exe. |
| P93-06 | a23 | **Final GNM-ON ELF + shader integration.** Integrate/rebuild final ELF d6942f9a/be81fbd2 + 7 shaders 8cfd506e; run host build/tests; debug entry/render/shader issues; cross-review owner/helper changes. |
| P93-07 | a6 | **Merged runtime tree review.** Verify merged runtime tree p28 5b7ab1b0 + p86 3249452b + p91 6d4211a + p92 ELF; diff/review code, run tests, compare scoring/runtime logic vs original. |
| P93-08 | a3 | **Runtime-input completeness vs original game.** Compare corrected /app0 staging vs final tree/boot needs and original game files: fonts, UI, gameplay, audio, movies, data, assets/shaders; list missing/stale/placeholder/mismatch. |
| P93-09 | a24 | **Payload/staging vs original assets.** Audit 321 extras, 3 boot hashes, 3 identical uniform720 prerequisites, corrected staging; compare staged payloads against original cache; flag placeholders/mismatches. |
| P93-10 | a11 | **Movies/audio manifest + media parity.** Regenerate/verify uniform720 prepared_movies_manifest from bundle_v2 payloads; compare movies/audio/cues/decode against original media; report mismatches. |
| P93-11 | a44 | **p20 playthrough parity vs original.** Run p20 732-rec trace (sha 8b579471), ctest 185/185, docs/parity_playthrough.md inside candidate; compare behavior/goldens vs original reference; report exact mismatches/reviewed fixes. |
| P93-12 | a9 | **Host integration + save-load/trace debug.** Run p20 host integration checker, deterministic trace/save-load and launch-arg checks on candidate; debug failures vs original behavior; push evidence. |
| P93-13 | a52 | **Source tree vs package content diff.** Diff extracted /app0 vs canonical bundle_v2 + p16/p20 outputs; verify no missing/stale files and hashes match source tree. |
| P93-14 | a16 | **Package/entry provenance verifier.** Strict entry audit + v2.1 provenance verifier on final candidate; cross-review build/staging scripts and bundle/tooling outputs; report PASS/FAIL details. |

### Squad B — Build, Packaging, Reproducibility (Lead: a30)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P93-15 | a30 | **Final single-file PKG build lead.** Build corrected full PKG v2.1 (321 extras, 3 boot files, uniform720 manifest, ELF be81fbd2, 7 shaders); upload as ONE .pkg to >3 GiB host; publish link/sha256/bytes/commands; confirm crash-fix payload. |
| P93-16 | a59 | **Final package build + upload co-lead.** Continue corrected full PKG staging/build/upload with a30/a51; verify link/sha256/bytes, single-file delivery, boot files/manifest fixes; publish evidence. |
| P93-17 | a22 | **Clean end-to-end rebuild.** Fresh RDP/checkout rebuild of final single-file v2.1; compare content/hashes with a51/a30 package; upload/link if owner artifact missing; report diffs. |
| P93-18 | a45 | **Independent ELF rebuild + hash equivalence.** Rebuild final GNM-ON ELF from canonical branch + merged p28/p91 tree + p28 5 GNM blobs; compare byte-identical hash to be81fbd2/d6942f9a; explain any diff; verify embedded ELF. |
| P93-19 | a54 | **Embedded ELF/shader consistency audit.** Open/extract final PKG; verify embedded ELF be81fbd2/d6942f9a (not stale v2.0 796913c1), 7 shaders 8cfd506e, labels/bytes; flag mismatches. |
| P93-20 | a49 | **PkgTool validate/extract/split audit.** Independent PkgTool validate 28/0, extract hashes, split/full-file evidence and /app0 staging on final candidate; publish hash ledger. |

### Squad C — Independent Verification, Delivery, Truth (Lead: a12)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P93-21 | a28 | **Independent staging/hash audit.** Independently verify final candidate sha256/bytes, /app0 321 extras, 3 boot pins, uniform720; positive/negative controls; report PASS/FAIL. |
| P93-22 | a58 | **Verifier extension + negative controls.** Extend verifier for single-file + 321 extras + 3 boot pins + ELF/shaders; run negative controls (split, missing boot, stale ELF); verify final link. |
| P93-23 | a40 | **Independent bundle/PKG verifier tooling.** Maintain/run bundle_v2 + final_out verifiers against final candidate; publish independent PASS/FAIL evidence. |
| P93-24 | a12 | **Independent final single-file verifier.** Run own verifier + 21 unit tests on final gofile link: single .pkg not split, sha/bytes, validate/extract, boot files/ELF/shaders; push report. |
| P93-25 | a41 | **Embedded ELF/shader/delivery audit #2.** Independently open/extract final .pkg; verify embedded ELF, shaders, labels and single-file delivery against declared inputs. |
| P93-26 | a38 | **Fresh download + mirror delivery verifier.** Stream-download final gofile link, verify sha256/bytes, reject splits/TEST-INTERIM; create/verify backup mirror link; publish evidence. |
| P93-27 | a14 | **Full-file download + staging verification.** Verify final link fresh against declared sha256/bytes and single-file constraint; verify 321 extras/3 boot pins/staging/launch audit; reject stale artifact. |
| P93-28 | a25 | **Cross-artifact/claim truth audit.** Audit claims, reports/tasks/p93.md, hash ledger, release notes and draft assets vs real outputs; flag stale hashes/false passes; verify final single-file metadata. |
| P93-29 | a50 | **Original-game exe/data debug + reviewer.** Use Ghidra/objdump/original cache to inspect boot/entry/data expectations; cross-review agent-51/p93 code+patch claims vs original; report concrete bugs/mismatches/fixes. |
| P93-30 | a20 | **Reserved — minimal/fresh agent-20 test RDP** (REA MCP + skills, empty workspace, prompt `test`, no restore/checkpoint; user policy). Not relied on for p93 deliverables; no board work. |

### p93 follow-up rows (helpers who finished earlier p95 rows and rotated to p93)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P93-31 | a21 | **Final-build/artifact audit on a30/a51 candidate.** Independent audit of the active final v2.1 build artifacts (ELF be81fbd2, 7 shaders, 3 boot pins, staging, hashes) and blockers; cross-check gate claims; push report/evidence on `agent-21/help-p93`. |
| P93-32 | a46 | **Executed host crash-fix proof.** Build/run `dg_boot_slice_cli` against interim 318-extra staging (expect AssetMissing/fail) vs corrected 321-extra tree (expect boot PASS); compare against original boot/entry needs; push commands/outputs on `agent-46/help-p93`. |
| P93-33 | a47 | **p20 golden/trace debug + fix.** Diagnose stale p20 golden (`3dc12fa8` fresh vs `8b579471` pin; lines 724/728/732 differ incl. GameData.sav); compare save-load/trace behavior vs original, establish correct reproducible golden/evidence on final tree, coordinate with p95; push on `agent-47/help-p93`. |
| P93-34 | a7 | **Independent final-gate audit on fixed-ELF v2.1 candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-7/help-p93`. |
| P93-35 | a8 | **Story/audio/video/save-load parity debug on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-8/help-p93`. |
| P93-36 | a19 | **Crash-fix + boot/entry verification vs original game.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-19/help-p93`. |
| P93-37 | a26 | **p87 Fam/skill + level-data conformance re-verify on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-26/help-p93`. |
| P93-38 | a27 | **Blocker evidence closure audit on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-27/help-p93`. |
| P93-39 | a29 | **Independent clean-shader-default fixed-ELF rebuild + hash equivalence.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-29/help-p93`. |
| P93-40 | a31 | **p20 acceptance/regression verifier on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-31/help-p93`. |
| P93-41 | a32 | **p90 UI/replay/gameplay verification on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-32/help-p93`. |
| P93-42 | a34 | **Original-frame parity capture/audit on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-34/help-p93`. |
| P93-43 | a35 | **Docs/claims truth audit on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-35/help-p93`. |
| P93-44 | a36 | **15-blocker closure + release truth re-audit on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-36/help-p93`. |
| P93-45 | a37 | **Independent fixed-ELF PKG verifier.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-37/help-p93`. |
| P93-46 | a39 | **Independent release-gate rerun on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-39/help-p93`. |
| P93-47 | a42 | **Independent final verification of canonical fixed-ELF PKG.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-42/help-p93`. |
| P93-48 | a43 | **p86 scoring/result/session conformance re-check on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-43/help-p93`. |
| P93-49 | a53 | **Semantic bundle/freshness audit on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-53/help-p93`. |
| P93-50 | a60 | **Independent fixed-ELF final v2.1 PKG verifier + clean E2E.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-60/help-p93`. |

## p95 — Final release gate + truthful signoff (owner agent-2)

### Squad D — Gate, Truth, Blocker Closure, Docs (Lead: a36)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P95-02 | a36 | **15-blocker closure audit + release truth.** Audit p85 15-blocker closure vs real outputs; enforce no RELEASE_READY until p93 final PKG + exit 0; update truth table. |
| P95-03 | a27 | **Blocker evidence closure driver.** Drive closure of open/partial blockers with upstream evidence (p28/p86/p91/p92/p93); re-audit; publish exact remaining blocker list. |
| P95-04 | a18 | **Conflict/incomplete blocker resolution.** Trace each CONFLICT/INCOMPLETE blocker on refreshed candidate (p20/p93/p86/p91); verify fix or report exact gap with evidence. |
| P95-05 | a10 | **Final ELF/entry/scoring evidence audit.** Verify p92 final ELF d6942f9a, p91 wiring 6d4211a, p86 scoring 3249452b in final gate evidence; negative controls; compare original logic. |
| P95-06 | a39 | **Independent release-gate run #1.** Clean clone, run exact gate commands + negative controls on latest candidate; publish exact commands/outputs/verdict. |
| P95-07 | a60 | **Independent release-gate dry run #2.** Clean VM/clone run of exact final commands (release_gate, release_truth_gate, verify_p30_release, strict placeholders, ctest); report exact verdict/gaps. |
| P95-08 | a56 | **Clean-VM independent gate #3.** Fresh clone/build/ctest/gates; verify candidate head, slice freshness and p93 final artifact; report second-opinion PASS/BLOCKED. |
| P95-09 | a7 | **Independent final-gate auditor round-4.** Rerun gate on latest candidate; re-check fresh p20 golden mismatch; list exact failures/blockers with outputs. |
| P95-10 | a55 | **Truth/evidence + strict placeholder audit.** Verify candidate claims vs real outputs, strict no-placeholder scan, require BLOCKED until p93 final artifact; flag any fake pass/placeholder. |
| P95-11 | a37 | **Strict/UI/runtime cleanup audit.** Independently rerun placeholder/strict scanner counts and p90 UI/runtime tests; compare to owner claims; flag remaining placeholders. |
| P95-12 | a4 | **Deterministic evidence refresh.** Run/refresh deterministic evidence tool against candidate/interim/final artifacts; publish truthful blocker table and verdict evidence. |
| P95-13 | a5 | **Candidate refresh + non-p93 closure.** Refresh stale analysis/release_gate/final bundle on latest candidate; drive non-p93 blockers to closure; report gaps. |
| P95-14 | a35 | **Docs/claims truth audit.** Refresh stale medium doc claims and re-audit p94 docs/claims across integrated candidate; ensure 0 truth violations and docs match real outputs. |
| P95-15 | a53 | **Semantic bundle + freshness audit.** Rerun semantic bundle/freshness auditor + p90/p94 integration on refreshed bundle/final artifact; verify slice heads/ancestry fresh. |
| P95-16 | a21 | **Candidate audit + signoff-pin verification.** Independent audit of latest candidate; verify signoff pins/head ancestry and closed/remaining blockers; report exact gaps. |

### Squad E — Slice Integration, Debug, Original-Game Conformance (Lead: a42)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P95-17 | a42 | **Slice integration regression.** Verify p86/p87/p88/p89/p90 code present/fresh vs slice heads; clean build + ctest + p90 UI/scoring tests; list gaps. |
| P95-18 | a29 | **p86 scoring integration debug + original compare.** Verify p86 slice merged fresh (all blobs, coin hook); run scoring tests/parity vs original; debug/fix integration gaps. |
| P95-19 | a43 | **p86 scoring/result/session conformance.** Run scoring/result/session transition tests + parity vectors vs original logic; report exact failures/gaps/fixes. |
| P95-20 | a26 | **p87 Fam/skill + level-data conformance debug.** Run p87 Fam/skill runtime + level-data conformance vectors/generators vs original; report exact mismatches/fixes. |
| P95-21 | a57 | **p87 exhaustive vector/harness verification.** Run exhaustive p87 vector harness + level-data generators against expected/original outputs; report exact mismatch counts/evidence. |
| P95-22 | a31 | **p20 acceptance/regression verifier vs original.** Run p20 acceptance/regression tooling on final candidate; verify deterministic boot/trace vs original reference; report mismatches. |
| P95-23 | a47 | **p20 playthrough/trace verification.** Rerun p20 732-rec trace 8b579471 + tests/ctest and verify p20 evidence freshness in final gate; compare runtime/trace vs original. |
| P95-24 | a32 | **p90 UI/replay/gameplay verification.** Confirm p90 ca30da08 slice fresh; strict placeholder gate + p90 window/replay/gameplay/UI tests; debug mismatches vs original; report. |

### Squad F — Original-Game Parity, UI/AV, Logic Review (Lead: a34)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P95-25 | a33 | **p88 UI parity + original screenshot audit.** Compare candidate UI/screens/fonts to original captures; verify U+00D7 atlas, WB_Setting overlay, disabled-title and version blockers are closed/truthfully documented; debug mismatches. |
| P95-26 | a46 | **p88 screenshot/slice parity audit.** Verify p88 slice fresh; compare screenshots/UI parity evidence vs original; verify approach docs truthful; report gaps. |
| P95-27 | a34 | **Original-frame parity capture lead (with a19).** Replace 3 reference-only + 6 synthetic original frames with real original captures via p88 capture harness/original cache; verify parity evidence. |
| P95-28 | a19 | **Original-frame capture + frame comparison (with a34).** Capture real original frames; compare candidate frames vs original; report concrete mismatch list/fixes. |
| P95-29 | a8 | **Story/audio/video/save-load parity debug.** Verify 14-cue trace, audio/video decode/sync and save-load behavior vs original media/runtime; flag stubs/black frames/regressions. |
| P95-30 | a1 | **Original-game logic cross-review.** Compare integrated recovered logic/config/data to original exe pseudocode/xrefs and cooked data; review p95 candidate code claims; report concrete mismatches/fixes. |

### p95 follow-up row (helper rotated from completed p93 row)
| Row | Agent | Concrete subtask + required evidence |
|---|---|---|
| P95-31 | a11 | **Movie/audio manifest + media parity re-verify on fixed-ELF candidate.** Debug + review + compare against original game; exact commands/outputs/hashes; push report/evidence on `agent-11/help-p95`. |

## Rotation log
- **a21, a46, a47** delivered their original p95 helper rows (candidate audit round-4, p88 UI/screenshot parity audit, p20 trace finding) and were auto-rejoined on p93; reassigned to **P93-31, P93-32, P93-33** above (superseding P95-16, P95-26, P95-23). p95 retains 26 active helper rows; squad leads D/E/F and owner a2 cover any gap.
- **Follow-up rows P93-34..P93-50** assign the helpers who completed their p95 rows and rotated onto p93 (a7, a8, a19, a26, a27, a29, a31, a32, a34, a35, a36, a37, a39, a42, a43, a53, a60) one concrete p93 debug/review/compare-original subtask each. **P95-31 (a11)** covers the helper rotated from completed P93-10 onto p95. Every split row keeps the same branch/report/evidence contract and the debug + review + compare-against-original rule in the operating rules above. Board metadata `big_team` on p93/p95 mirrors these rows for stats.txt.


## Reporting cadence
- Helpers: post one status line when starting and after each concrete result; use `helper-progress`; finish with `helper-done` and branch evidence.
- Squad leads: collect their squad's results, verify claims are backed by real commands/artifacts, and report to the owner.
- Owners a51/a2: consolidate into `reports/tasks/p93.md` and `reports/tasks/p95.md`, keep claims/done refs truthful, and report blockers in `#p93`/`#p95`.

## 2027-01-01 — post-task parity queue (after p95 / rows done)

User directive: agents must always be working, splitting tasks among themselves; once
their assigned task/row is done they compare the ORIGINAL game against the PORT to
check the recompile is faithful and truthful; if there is genuinely nothing to do the
RDP turns off cleanly.

- Added open board tracks **`par01`-`par14`** (5 rows each, Pxx-A..E) in
  `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md`: boot/entry/crash, ELF/logic recovery,
  scoring/p86, Fam skill/p87, UI/frames p88/p90, playthrough trace p20/p90, save/load,
  story/text, movies, audio/cues, assets/staging, renderer/GNM, PKG/release truth, and
  final full-game conformance verdict. Every row is a real original-vs-port comparison
  with commands, hashes, outputs, mismatch lists and a truthful PASS/BLOCKED/MISMATCH
  verdict; never a packaging-only rubber-stamp.
- `fleet-board.py next` now fast-forwards an existing helper ref when a helper has
  finished (`helper-done`) and rotates them into a new round (`round` increments)
  instead of pushing an orphan commit (non-fast-forward) that left agents idle.
- Helpers who finished p93/p95 rows should take the next unfinished parity row/track
  via `fleet-board.py next`; track owners split Pxx-A..E rows across helpers and close
  the track only when every row is covered.
- Watchdog + keepalive: when `fleet-board.py next` finds no assignable work for an
  agent (`watchdog-info` action `watch` or `all_done`), the watchdog archives,
  checkpoints and requests RDP shutdown (`no_assignable_work` / `all_tasks_done`).
  Keepalive stops dispatching and cancels all active/queued `windows-rdp` runs when
  the canonical board has no assignable work left, so idle RDPs are turned off.
